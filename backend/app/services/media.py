import io
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.constants import (
    PHOTO_MAX_BYTES,
    PHOTO_MAX_SIZE_PX,
    PHOTO_THUMB_SIZE_PX,
    PHOTO_WEBP_QUALITY,
    PRESIGNED_URL_EXPIRY_HOURS,
)
from app.core.errors import BadRequestError, ValidationError
from app.models.person import Person


class StorageBackend(Protocol):
    """Abstract storage backend protocol (§1697, T3.6)."""

    def save(self, key: str, data: bytes, content_type: str = "image/webp") -> str:
        ...

    def delete(self, key: str) -> bool:
        ...

    def get_url(self, key: str, expires_in_hours: int = PRESIGNED_URL_EXPIRY_HOURS) -> str:
        ...

    def read(self, key: str) -> bytes | None:
        ...


class LocalStorageBackend:
    """Local disk storage backend for development and testing."""

    def __init__(self, base_dir: str | Path | None = None, base_url: str = "/media"):
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.LOCAL_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.base_url = base_url.rstrip("/")

    def _resolve_path(self, key: str) -> Path:
        # Prevent path traversal
        clean_key = Path(key.lstrip("/\\"))
        full_path = (self.base_dir / clean_key).resolve()
        if not str(full_path).startswith(str(self.base_dir)):
            raise ValidationError("Invalid storage path key", code="invalid_storage_key")
        return full_path

    def save(self, key: str, data: bytes, content_type: str = "image/webp") -> str:
        target_path = self._resolve_path(key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        return key

    def delete(self, key: str) -> bool:
        target_path = self._resolve_path(key)
        if target_path.exists():
            target_path.unlink()
            return True
        return False

    def get_url(self, key: str, expires_in_hours: int = PRESIGNED_URL_EXPIRY_HOURS) -> str:
        # Clean relative key for URL
        clean_key = key.replace("\\", "/").lstrip("/")
        return f"{self.base_url}/{clean_key}"

    def read(self, key: str) -> bytes | None:
        target_path = self._resolve_path(key)
        if target_path.exists():
            return target_path.read_bytes()
        return None


class R2StorageBackend:
    """Cloudflare R2 storage backend using boto3 S3 API (§17.3)."""

    def __init__(self):
        settings = get_settings()
        import boto3
        from botocore.config import Config

        self.bucket = settings.R2_BUCKET
        self.account_id = settings.R2_ACCOUNT_ID
        endpoint_url = f"https://{self.account_id}.r2.cloudflarestorage.com"

        self.s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=settings.R2_ACCESS_KEY_ID,
            aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )

    def save(self, key: str, data: bytes, content_type: str = "image/webp") -> str:
        self.s3_client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return key

    def delete(self, key: str) -> bool:
        try:
            self.s3_client.delete_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def get_url(self, key: str, expires_in_hours: int = PRESIGNED_URL_EXPIRY_HOURS) -> str:
        """Generate presigned GET URL with expiry aligned to 6-hour cache buckets (§8.1)."""
        now = int(time.time())
        bucket_seconds = expires_in_hours * 3600
        # Align next boundary
        next_boundary = ((now // bucket_seconds) + 1) * bucket_seconds
        expires_in = next_boundary - now
        if expires_in < 1800:
            expires_in += bucket_seconds

        url = self.s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
        )
        return url

    def read(self, key: str) -> bytes | None:
        try:
            resp = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            return resp["Body"].read()
        except Exception:
            return None


def get_storage_backend() -> StorageBackend:
    """Factory to get configured storage backend."""
    settings = get_settings()
    if settings.STORAGE_BACKEND == "r2" and settings.R2_ACCOUNT_ID:
        return R2StorageBackend()
    return LocalStorageBackend()


def process_image_to_webp(
    image_bytes: bytes,
    max_size: int,
    quality: int = PHOTO_WEBP_QUALITY,
) -> bytes:
    """Strip EXIF, transpose orientation, resize to max dimension, and encode to WebP."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
    except Exception as exc:
        raise BadRequestError("Uploaded file is not a valid image") from exc

    if img.format not in ("JPEG", "PNG", "WEBP"):
        raise BadRequestError("Only JPEG, PNG, and WebP images are supported")

    # Correct orientation from EXIF before stripping
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass

    # Convert modes
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "transparency" in img.info or img.mode == "P" else "RGB")

    # Resize preserving aspect ratio (longest side <= max_size)
    img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

    out_buf = io.BytesIO()
    # Save as WebP without any EXIF data
    img.save(out_buf, format="WEBP", quality=quality, method=6)
    return out_buf.getvalue()


def process_person_photo(image_bytes: bytes) -> tuple[bytes, bytes]:
    """Process uploaded photo into main (512px) and thumb (128px) WebP images."""
    if len(image_bytes) > PHOTO_MAX_BYTES:
        raise BadRequestError(f"Image size exceeds maximum limit of {PHOTO_MAX_BYTES // (1024 * 1024)} MB")

    main_webp = process_image_to_webp(image_bytes, max_size=PHOTO_MAX_SIZE_PX)
    thumb_webp = process_image_to_webp(image_bytes, max_size=PHOTO_THUMB_SIZE_PX)
    return main_webp, thumb_webp


def upload_person_photo(
    person: Person,
    image_bytes: bytes,
    db: Session,
    storage: StorageBackend | None = None,
) -> Person:
    """Upload and process a photo for a person (§8.1, T3.6)."""
    storage = storage or get_storage_backend()
    main_bytes, thumb_bytes = process_person_photo(image_bytes)

    # Delete previous objects if present
    if person.photo_key:
        storage.delete(person.photo_key)
    if person.photo_thumb_key:
        storage.delete(person.photo_thumb_key)

    token = uuid.uuid4().hex[:12]
    photo_key = f"photos/{person.id}/{token}.webp"
    photo_thumb_key = f"thumbs/{person.id}/{token}.webp"

    storage.save(photo_key, main_bytes, "image/webp")
    storage.save(photo_thumb_key, thumb_bytes, "image/webp")

    person.photo_key = photo_key
    person.photo_thumb_key = photo_thumb_key
    person.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(person)
    return person


def delete_person_photo(
    person: Person,
    db: Session,
    storage: StorageBackend | None = None,
) -> Person:
    """Delete a person's photo and thumbnail (§8.1, T3.6)."""
    storage = storage or get_storage_backend()

    if person.photo_key:
        storage.delete(person.photo_key)
        person.photo_key = None
    if person.photo_thumb_key:
        storage.delete(person.photo_thumb_key)
        person.photo_thumb_key = None

    person.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(person)
    return person


def get_person_photo_urls(
    person: Person,
    storage: StorageBackend | None = None,
) -> tuple[str | None, str | None]:
    """Get stable presigned or local URLs for person photo and thumb."""
    storage = storage or get_storage_backend()
    photo_url = storage.get_url(person.photo_key) if person.photo_key else None
    photo_thumb_url = storage.get_url(person.photo_thumb_key) if person.photo_thumb_key else None
    return photo_url, photo_thumb_url
