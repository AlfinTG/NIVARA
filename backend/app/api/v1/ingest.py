"""Ingest API router: CSV upload for supervisors."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_db, require_role
from app.core.errors import AppError
from app.models.enums import UserRole
from app.models.orm.users import User
from app.models.schemas.ingest import IngestReport
from app.services.ingest import ingest_csv_bytes

router = APIRouter(prefix="/ingest", tags=["ingest"])

_ALLOWED_CONTENT_TYPES = frozenset(
    {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "text/plain",
        "application/octet-stream",
    }
)
_CHUNK_SIZE = 64 * 1024


@router.post("/upload", response_model=IngestReport)
async def upload_complaints_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> IngestReport:
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise AppError(
            code="INVALID_FILE_TYPE",
            message="Only .csv files are accepted",
            status_code=400,
        )

    if file.content_type:
        base_ct = file.content_type.split(";", 1)[0].strip().lower()
        if base_ct not in _ALLOWED_CONTENT_TYPES:
            raise AppError(
                code="INVALID_CONTENT_TYPE",
                message="Unsupported content type for CSV upload",
                status_code=400,
            )

    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    chunks: list[bytes] = []
    total_read = 0

    while True:
        chunk = await file.read(_CHUNK_SIZE)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise AppError(
                code="PAYLOAD_TOO_LARGE",
                message=f"File exceeds maximum upload size of {settings.MAX_UPLOAD_MB} MB",
                status_code=413,
            )
        chunks.append(chunk)

    file_bytes = b"".join(chunks)
    return ingest_csv_bytes(
        db=db,
        file_bytes=file_bytes,
        actor_id=current_user.id,
        allowed_department_id=current_user.department_scope,
    )
