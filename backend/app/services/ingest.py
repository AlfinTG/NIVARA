"""CSV ingest service: validation, redaction, language tagging, and storage.

Policy on bad rows:
Valid rows are stored and invalid rows are rejected individually and reported
in the upload report (capped at MAX_ROW_ERRORS), unless a file-level check fails
(oversize, wrong encoding, missing required columns, or exceeding MAX_ROWS).
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.enums import ComplaintStatus, LanguageTag
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog
from app.models.orm.reference import Category, Department
from app.models.schemas.ingest import IngestReport, RowError
from app.services.language import detect_language
from app.services.redaction import redact_pii

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "complaint_ref",
    "department",
    "category",
    "text",
    "district",
    "block",
    "ward",
    "created_at",
    "closed_at",
    "status",
    "reopen_count",
    "citizen_feedback",
)

MAX_ROW_ERRORS = 100
_VALID_STATUSES = {s.value for s in ComplaintStatus}


def compute_ref_hash(complaint_ref: str, salt_secret: str) -> str:
    """Compute salted HMAC-SHA256 hex digest for a complaint reference."""
    return hmac.new(
        salt_secret.encode("utf-8"),
        complaint_ref.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def compute_file_hash(file_bytes: bytes) -> str:
    """Compute SHA-256 hex digest of uploaded file bytes."""
    return hashlib.sha256(file_bytes).hexdigest()


def _parse_iso_datetime(value: str) -> datetime | None:
    """Parse an ISO-8601 datetime string into a timezone-aware UTC datetime."""
    text = value.strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _record_error(
    errors: list[RowError],
    line: int,
    column: str,
    reason_code: str,
) -> bool:
    """Append a RowError up to MAX_ROW_ERRORS. Returns True if truncated."""
    if len(errors) < MAX_ROW_ERRORS:
        errors.append(RowError(line=line, column=column, reason_code=reason_code))
        return False
    return True


def _validate_and_extract_row(
    *,
    raw_row: list[str],
    col_idx: dict[str, int],
    header_len: int,
    dept_map: dict[str, uuid.UUID],
    cat_map: dict[tuple[uuid.UUID, str], uuid.UUID],
    allowed_department_id: uuid.UUID | None,
    max_text_length: int,
) -> tuple[dict[str, object] | None, tuple[str, str] | None]:
    """Validate one CSV row. Returns (clean_fields, None) or (None, (column, reason_code))."""
    if len(raw_row) < header_len:
        return None, ("row", "MALFORMED_ROW")

    def cell(name: str) -> str:
        return raw_row[col_idx[name]]

    complaint_ref = cell("complaint_ref").strip()
    if not complaint_ref:
        return None, ("complaint_ref", "REQUIRED_FIELD_MISSING")

    dept_name = cell("department").strip()
    if not dept_name:
        return None, ("department", "REQUIRED_FIELD_MISSING")

    dept_id = dept_map.get(dept_name)
    if dept_id is None:
        return None, ("department", "UNKNOWN_DEPARTMENT")

    if allowed_department_id is not None and dept_id != allowed_department_id:
        return None, ("department", "DEPARTMENT_OUT_OF_SCOPE")

    cat_name = cell("category").strip()
    if not cat_name:
        return None, ("category", "REQUIRED_FIELD_MISSING")

    cat_id = cat_map.get((dept_id, cat_name))
    if cat_id is None:
        return None, ("category", "UNKNOWN_CATEGORY")

    raw_text = cell("text")
    if not raw_text or not raw_text.strip():
        return None, ("text", "REQUIRED_FIELD_MISSING")
    if len(raw_text) > max_text_length:
        return None, ("text", "TEXT_TOO_LONG")

    district = cell("district").strip()
    if not district:
        return None, ("district", "REQUIRED_FIELD_MISSING")

    block = cell("block").strip() or None
    ward = cell("ward").strip() or None

    created_raw = cell("created_at").strip()
    if not created_raw:
        return None, ("created_at", "REQUIRED_FIELD_MISSING")
    created_at = _parse_iso_datetime(created_raw)
    if created_at is None:
        return None, ("created_at", "INVALID_DATETIME")

    closed_raw = cell("closed_at").strip()
    closed_at: datetime | None = None
    if closed_raw:
        closed_at = _parse_iso_datetime(closed_raw)
        if closed_at is None:
            return None, ("closed_at", "INVALID_DATETIME")
        if closed_at < created_at:
            return None, ("closed_at", "CLOSED_BEFORE_CREATED")

    status = cell("status").strip()
    if not status:
        return None, ("status", "REQUIRED_FIELD_MISSING")
    if status not in _VALID_STATUSES:
        return None, ("status", "INVALID_STATUS")

    if status == ComplaintStatus.CLOSED.value and closed_at is None:
        return None, ("closed_at", "STATUS_CLOSED_AT_MISMATCH")
    if status != ComplaintStatus.CLOSED.value and closed_at is not None:
        return None, ("closed_at", "STATUS_CLOSED_AT_MISMATCH")

    reopen_raw = cell("reopen_count").strip()
    if not reopen_raw:
        return None, ("reopen_count", "REQUIRED_FIELD_MISSING")
    try:
        reopen_count = int(reopen_raw)
    except ValueError:
        return None, ("reopen_count", "INVALID_INTEGER")
    if reopen_count < 0:
        return None, ("reopen_count", "NEGATIVE_REOPEN_COUNT")

    feedback_raw = cell("citizen_feedback").strip()
    citizen_feedback: int | None = None
    if feedback_raw:
        try:
            citizen_feedback = int(feedback_raw)
        except ValueError:
            return None, ("citizen_feedback", "INVALID_INTEGER")
        if citizen_feedback < 1 or citizen_feedback > 5:
            return None, ("citizen_feedback", "FEEDBACK_OUT_OF_RANGE")

    return {
        "complaint_ref": complaint_ref,
        "department_id": dept_id,
        "category_id": cat_id,
        "raw_text": raw_text,
        "district": district,
        "block": block,
        "ward": ward,
        "created_at": created_at,
        "closed_at": closed_at,
        "status": status,
        "reopen_count": reopen_count,
        "citizen_feedback": citizen_feedback,
    }, None


def ingest_csv_bytes(
    *,
    db: Session,
    file_bytes: bytes,
    actor_id: uuid.UUID | None = None,
    allowed_department_id: uuid.UUID | None = None,
) -> IngestReport:
    """Validate, redact, language-tag, and store complaints from UTF-8 CSV bytes."""
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise AppError(
            code="PAYLOAD_TOO_LARGE",
            message=f"File exceeds maximum upload size of {settings.MAX_UPLOAD_MB} MB",
            status_code=413,
        )

    try:
        text_stream = io.StringIO(file_bytes.decode("utf-8-sig"), newline="")
    except UnicodeDecodeError:
        raise AppError(
            code="INVALID_ENCODING",
            message="Uploaded file must be valid UTF-8 encoded CSV",
            status_code=400,
        )

    reader = csv.reader(text_stream)
    try:
        raw_header = next(reader)
    except StopIteration:
        raise AppError(
            code="EMPTY_FILE",
            message="CSV file is empty",
            status_code=400,
        )

    header = [col.strip() for col in raw_header]
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in header]
    if missing_cols:
        raise AppError(
            code="MISSING_COLUMNS",
            message=f"Missing required CSV columns: {', '.join(missing_cols)}",
            status_code=400,
            details={"missing_columns": missing_cols},
        )

    col_idx = {col: header.index(col) for col in REQUIRED_COLUMNS}
    header_len = len(header)

    rows = list(reader)
    if len(rows) > settings.MAX_ROWS:
        raise AppError(
            code="TOO_MANY_ROWS",
            message=f"CSV contains {len(rows)} rows, exceeding limit of {settings.MAX_ROWS}",
            status_code=400,
            details={"max_rows": settings.MAX_ROWS},
        )

    dept_map = {d.name: d.id for d in db.query(Department).all()}
    cat_map = {(c.department_id, c.name): c.id for c in db.query(Category).all()}
    existing_hashes = {row[0] for row in db.query(Complaint.ref_hash).all()}
    batch_hashes: set[str] = set()

    accepted = 0
    rejected = 0
    duplicates = 0
    row_errors: list[RowError] = []
    truncated = False
    counts_by_language: dict[str, int] = {lang.value: 0 for lang in LanguageTag}
    pii_counts: dict[str, int] = {"phone": 0, "id": 0, "email": 0, "name": 0}
    new_complaints: list[Complaint] = []

    for line_num, raw_row in enumerate(rows, start=2):
        clean, err = _validate_and_extract_row(
            raw_row=raw_row,
            col_idx=col_idx,
            header_len=header_len,
            dept_map=dept_map,
            cat_map=cat_map,
            allowed_department_id=allowed_department_id,
            max_text_length=settings.MAX_TEXT_LENGTH,
        )
        if err is not None or clean is None:
            rejected += 1
            col, reason = err if err is not None else ("row", "INVALID_ROW")
            if _record_error(row_errors, line_num, col, reason):
                truncated = True
            continue

        # Order per row: validate -> redact -> tag language -> hash & dedup -> store
        redacted_text, found_pii = redact_pii(str(clean["raw_text"]))
        lang = detect_language(redacted_text)
        ref_hash = compute_ref_hash(str(clean["complaint_ref"]), settings.SALT_SECRET)

        if ref_hash in existing_hashes or ref_hash in batch_hashes:
            duplicates += 1
            continue

        batch_hashes.add(ref_hash)
        accepted += 1
        counts_by_language[lang.value] += 1
        for ptype in found_pii:
            pii_counts[ptype] = pii_counts.get(ptype, 0) + 1

        new_complaints.append(
            Complaint(
                ref_hash=ref_hash,
                department_id=clean["department_id"],  # type: ignore[arg-type]
                category_id=clean["category_id"],  # type: ignore[arg-type]
                text_redacted=redacted_text,
                language=lang.value,
                district=str(clean["district"]),
                block=clean["block"],  # type: ignore[arg-type]
                ward=clean["ward"],  # type: ignore[arg-type]
                created_at=clean["created_at"],  # type: ignore[arg-type]
                closed_at=clean["closed_at"],  # type: ignore[arg-type]
                status=str(clean["status"]),
                reopen_count=int(clean["reopen_count"]),  # type: ignore[arg-type]
                citizen_feedback=clean["citizen_feedback"],  # type: ignore[arg-type]
            )
        )

    file_hash = compute_file_hash(file_bytes)
    audit_entry = AuditLog(
        timestamp=datetime.now(UTC),
        actor_id=actor_id,
        action="ingest.upload",
        entity="complaints",
        entity_id=file_hash[:16],
        input_hash=file_hash,
        output_snapshot={
            "accepted": accepted,
            "rejected": rejected,
            "duplicates": duplicates,
            "counts_by_language": counts_by_language,
            "pii_counts": pii_counts,
        },
    )

    if new_complaints:
        db.add_all(new_complaints)
    db.add(audit_entry)
    db.commit()

    logger.info(
        "Ingest completed: accepted=%d rejected=%d duplicates=%d",
        accepted,
        rejected,
        duplicates,
    )

    return IngestReport(
        accepted=accepted,
        rejected=rejected,
        duplicates=duplicates,
        row_errors=row_errors,
        row_errors_truncated=truncated,
        counts_by_language=counts_by_language,
        pii_counts=pii_counts,
    )
