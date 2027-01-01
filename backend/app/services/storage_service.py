import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from ..core.config import settings

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
UPLOAD_DIR = BASE_DIR / "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _is_valid_image_bytes(content_type: str, data: bytes) -> bool:
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def _safe_guest_id(guest_id: str) -> str:
    try:
        return str(uuid.UUID(str(guest_id)))
    except (ValueError, AttributeError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid guest_id",
        ) from exc


def _sanitize_filename(filename: str | None, extension: str) -> str:
    name = (filename or "").replace("\\", "/").split("/")[-1]
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("._") or "image"
    stem = stem[:80]
    return f"{stem}{extension}"


async def save_upload_file(file: UploadFile, guest_id: str) -> str:
    """Valida y guarda una imagen en uploads/{guest_id}/ y devuelve su ruta relativa."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only JPEG, PNG and WEBP images are allowed.",
        )

    data = await file.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum size is 5MB.",
        )
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file",
        )
    if not _is_valid_image_bytes(content_type, data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content is not a valid JPEG, PNG or WEBP image.",
        )

    safe_guest_id = _safe_guest_id(guest_id)
    extension = ALLOWED_CONTENT_TYPES[content_type]
    safe_filename = _sanitize_filename(file.filename, extension)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

    relative_dir = Path("uploads") / safe_guest_id
    target_dir = BASE_DIR / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    relative_path = relative_dir / f"{timestamp}_{safe_filename}"
    (BASE_DIR / relative_path).write_bytes(data)

    return relative_path.as_posix()


def resolve_upload_path(relative_path: str) -> Path:
    """Resuelve una ruta relativa de uploads y evita path traversal."""
    candidate = (BASE_DIR / relative_path).resolve()
    upload_root = UPLOAD_DIR.resolve()
    try:
        candidate.relative_to(upload_root)
    except ValueError as exc:
        raise ValueError("Path is outside the uploads directory") from exc
    return candidate


def cleanup_expired_uploads(
    retention_days: int | None = None,
    *,
    now: datetime | None = None,
) -> dict:
    """Elimina archivos de uploads/ con antigüedad mayor a retention_days.

    Devuelve un resumen con archivos y directorios eliminados y bytes liberados.
    Los pedidos que referencian una imagen ya eliminada siguen funcionando:
    el endpoint de imagen responde 404 y la lectura generada permanece intacta.
    """
    days = settings.UPLOAD_RETENTION_DAYS if retention_days is None else retention_days
    if days < 0:
        raise ValueError("retention_days must be non-negative")

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)
    cutoff = current_time - timedelta(days=days)
    upload_root = UPLOAD_DIR.resolve()

    summary = {
        "deleted_files": 0,
        "deleted_dirs": 0,
        "freed_bytes": 0,
        "retention_days": days,
    }
    if not upload_root.is_dir():
        return summary

    for path in sorted(upload_root.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        try:
            resolved = path.resolve()
            resolved.relative_to(upload_root)
        except (OSError, ValueError):
            continue

        if path.is_symlink():
            continue

        if path.is_file():
            try:
                modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
            except OSError:
                continue
            if modified < cutoff:
                try:
                    size = path.stat().st_size
                    path.unlink()
                except OSError:
                    continue
                summary["deleted_files"] += 1
                summary["freed_bytes"] += size
        elif path.is_dir():
            try:
                if not any(path.iterdir()):
                    path.rmdir()
                    summary["deleted_dirs"] += 1
            except OSError:
                continue

    return summary
