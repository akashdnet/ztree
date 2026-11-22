"""Encrypted Backup & Restore router (§14.2, T13.1)."""

from datetime import UTC, datetime
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, limiter
from app.models.user import User
from app.schemas.backup import BackupExportRequest, BackupRestoreResponse
from app.services.backup import export_backup_stream, restore_backup

router = APIRouter(prefix="/backup", tags=["backup"])


@router.post("/export")
@limiter.limit("5/minute")
def post_backup_export_endpoint(
    payload: BackupExportRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Stream an encrypted backup archive (.pgb) encrypted with Argon2id and AES-256-GCM (§14.2)."""
    timestamp_str = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    filename = f"personal-graph-{timestamp_str}.pgb"

    stream = export_backup_stream(password=payload.password, db=db)
    return StreamingResponse(
        stream,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache, no-store, must-revalidate",
        },
    )


@router.post("/restore", response_model=BackupRestoreResponse)
@limiter.limit("5/minute")
async def post_backup_restore_endpoint(
    request: Request,
    file: UploadFile = File(...),
    password: str = Form(...),
    owner_password: str = Form(...),
    mode: str = Form("replace"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BackupRestoreResponse:
    """Restore an encrypted backup archive (.pgb) in replace or merge mode (§14.2)."""
    file_bytes = await file.read()
    result = restore_backup(
        file_bytes=file_bytes,
        password=password,
        owner_password=owner_password,
        mode=mode,
        current_user=current_user,
        db=db,
    )
    return BackupRestoreResponse(**result)
