import logging
import re

import pytest
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.orm.complaints import Complaint
from app.models.orm.reference import Category, Department, ServiceStandard
from app.services.ingest import REQUIRED_COLUMNS, ingest_csv_bytes

HEADER = ",".join(REQUIRED_COLUMNS)


def _seed_ref(db: Session) -> tuple[Department, Category]:
    dept = Department(name="Water Supply")
    db.add(dept)
    db.flush()
    cat = Category(department_id=dept.id, name="No Water Supply")
    db.add(cat)
    db.flush()
    db.add(ServiceStandard(category_id=cat.id, standard_days=2))
    db.commit()
    return dept, cat


def _csv_bytes(*rows: str, header: str = HEADER) -> bytes:
    return ("\n".join([header, *rows]) + "\n").encode("utf-8")


def _make_row(
    ref: str,
    dept: str = "Water Supply",
    cat: str = "No Water Supply",
    text: str = "No water",
    created_at: str = "2026-01-01T10:00:00Z",
    closed_at: str = "",
    status: str = "open",
    reopen_count: str = "0",
    feedback: str = "",
    extra: str = "",
) -> str:
    cols = [
        ref,
        dept,
        cat,
        text,
        "Bhopal",
        "D1-B1",
        "D1-B1-W01",
        created_at,
        closed_at,
        status,
        reopen_count,
        feedback,
    ]
    if extra:
        cols.append(extra)
    return ",".join(cols)


def test_ingest_valid_row_redacts_and_stores_in_db(temp_db: Session) -> None:
    _seed_ref(temp_db)
    text = (
        '"No water in D1-B1-W01, call 9990011223, '
        'ID 9313 4908 7118, email a@b.org, my name is Rohan"'
    )
    row = _make_row(
        "REF-001",
        text=text,
        closed_at="2026-01-02T10:00:00Z",
        status="closed",
        feedback="4",
    )
    report = ingest_csv_bytes(db=temp_db, file_bytes=_csv_bytes(row))
    assert report.accepted == 1
    assert report.rejected == 0
    assert report.duplicates == 0
    assert report.pii_counts == {"phone": 1, "id": 1, "email": 1, "name": 1}

    stored = temp_db.query(Complaint).one()
    assert "[PHONE]" in stored.text_redacted
    assert "[ID]" in stored.text_redacted
    assert "[EMAIL]" in stored.text_redacted
    assert "[NAME]" in stored.text_redacted
    assert not re.search(r"\d{10,}", stored.text_redacted)
    assert "@" not in stored.text_redacted
    assert stored.language == "en"


def test_ingest_file_level_rejections(temp_db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_ref(temp_db)

    # Missing column
    bad_header = ",".join(c for c in REQUIRED_COLUMNS if c != "district")
    with pytest.raises(AppError) as exc:
        ingest_csv_bytes(db=temp_db, file_bytes=_csv_bytes(header=bad_header))
    assert exc.value.status_code == 400
    assert exc.value.code == "MISSING_COLUMNS"

    # Undecodable bytes
    with pytest.raises(AppError) as exc:
        ingest_csv_bytes(db=temp_db, file_bytes=b"\xff\xfe\x00\x01")
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_ENCODING"

    # Oversize file
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    oversize = b"a" * (1024 * 1024 + 1)
    with pytest.raises(AppError) as exc:
        ingest_csv_bytes(db=temp_db, file_bytes=oversize)
    assert exc.value.status_code == 413

    # Too many rows
    monkeypatch.setenv("MAX_ROWS", "2")
    get_settings.cache_clear()
    many = _csv_bytes(_make_row("REF-1"), _make_row("REF-2"), _make_row("REF-3"))
    with pytest.raises(AppError) as exc:
        ingest_csv_bytes(db=temp_db, file_bytes=many)
    assert exc.value.status_code == 400
    assert exc.value.code == "TOO_MANY_ROWS"
    get_settings.cache_clear()


def test_ingest_row_validations_and_no_cell_leak_in_logs_or_errors(
    temp_db: Session, caplog: pytest.LogCaptureFixture
) -> None:
    _seed_ref(temp_db)
    caplog.set_level(logging.DEBUG)

    secret = "SECRET_COMPLAINT_TEXT_SHOULD_NOT_LEAK"
    bad_rows = [
        _make_row("R1", text=secret, reopen_count="abc"),
        _make_row("R2", text=secret, created_at="not-a-date"),
        _make_row(
            "R3",
            text=secret,
            created_at="2026-01-05T10:00:00Z",
            closed_at="2026-01-01T10:00:00Z",
            status="closed",
        ),
        _make_row("R4", text=secret, closed_at="2026-01-02T10:00:00Z", status="open"),
        _make_row("R5", text=secret, closed_at="", status="closed"),
        _make_row("R6", text=secret, dept="Unknown Dept"),
        _make_row("R7", text=secret, cat="Unknown Cat"),
        _make_row(
            "R8",
            text=secret,
            closed_at="2026-01-02T10:00:00Z",
            status="closed",
            feedback="9",
        ),
    ]

    report = ingest_csv_bytes(db=temp_db, file_bytes=_csv_bytes(*bad_rows))
    assert report.accepted == 0
    assert report.rejected == 8
    reasons = [e.reason_code for e in report.row_errors]
    assert reasons == [
        "INVALID_INTEGER",
        "INVALID_DATETIME",
        "CLOSED_BEFORE_CREATED",
        "STATUS_CLOSED_AT_MISMATCH",
        "STATUS_CLOSED_AT_MISMATCH",
        "UNKNOWN_DEPARTMENT",
        "UNKNOWN_CATEGORY",
        "FEEDBACK_OUT_OF_RANGE",
    ]
    assert secret not in report.model_dump_json()
    assert secret not in caplog.text


def test_ingest_extra_columns_dropped_csv_injection_and_duplicates(temp_db: Session) -> None:
    _seed_ref(temp_db)
    header = HEADER + ",extra_col"
    rows = [
        _make_row("REF-1", text='"=CMD() +1-1 @SUM(A1) -evil"', extra="ignored"),
        _make_row("REF-1", text='"Duplicate ref"', extra="ignored"),
    ]
    report = ingest_csv_bytes(db=temp_db, file_bytes=_csv_bytes(*rows, header=header))
    assert report.accepted == 1
    assert report.duplicates == 1

    stored = temp_db.query(Complaint).one()
    assert stored.text_redacted == "=CMD() +1-1 @SUM(A1) -evil"

    # Re-upload same file -> all duplicates
    report2 = ingest_csv_bytes(db=temp_db, file_bytes=_csv_bytes(*rows, header=header))
    assert report2.accepted == 0
    assert report2.duplicates == 2
