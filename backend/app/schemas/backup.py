"""Pydantic schemas for Backup & Restore (§14.2, T13.1)."""

from pydantic import BaseModel, Field


class BackupExportRequest(BaseModel):
    password: str = Field(min_length=12, description="Password to encrypt backup with Argon2id and AES-256-GCM")


class BackupRestoreResponse(BaseModel):
    status: str = "success"
    mode: str
    rows_restored: int
    tables: dict[str, int]
    restored_at: str
