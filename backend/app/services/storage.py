"""File storage: Cloudinary in production, local disk for development/tests.

Only the resulting URL is stored in the database.
Safe deletion and replacement checks ensure shared assets are never broken.
"""
import io
import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings

logger = logging.getLogger("dept_hub.storage")

IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}
FOLDER_RE = re.compile(r"^[a-z0-9-]{1,40}$")


@dataclass
class StoredFile:
    url: str
    public_id: str
    kind: str  # image | document
    bytes: int


def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"File is too large (max {max_bytes // (1024 * 1024)} MB)")
    if not data:
        raise HTTPException(400, "File is empty")
    return data


def _validate(upload: UploadFile, kind: str) -> tuple[bytes, str]:
    """Return (content, extension) after checking the real file type, not just its name."""
    settings = get_settings()
    if kind == "image":
        data = _read_limited(upload, settings.max_image_mb * 1024 * 1024)
        try:
            with Image.open(io.BytesIO(data)) as img:
                fmt = img.format
                img.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise HTTPException(400, "Unsupported or corrupt image. Use JPG, PNG, WEBP or GIF.") from None
        if fmt not in IMAGE_FORMATS:
            raise HTTPException(400, "Unsupported image type. Use JPG, PNG, WEBP or GIF.")
        return data, IMAGE_FORMATS[fmt]
    if kind == "document":
        data = _read_limited(upload, settings.max_document_mb * 1024 * 1024)
        if not data.startswith(b"%PDF-"):
            raise HTTPException(400, "Only PDF documents are allowed.")
        return data, "pdf"
    raise HTTPException(400, "Unknown upload kind")


def configure_cloudinary() -> None:
    """Configure the SDK from CLOUDINARY_URL (cloudinary://API_KEY:API_SECRET@CLOUD_NAME).

    Parsed explicitly: the SDK's config(cloudinary_url=...) keyword is ignored by some versions.
    """
    import cloudinary

    parsed = urlparse(get_settings().cloudinary_url)
    if parsed.scheme != "cloudinary" or not (parsed.username and parsed.password and parsed.hostname):
        raise RuntimeError("CLOUDINARY_URL must look like cloudinary://API_KEY:API_SECRET@CLOUD_NAME")
    cloudinary.config(cloud_name=parsed.hostname, api_key=parsed.username, api_secret=parsed.password, secure=True)


def store_upload(upload: UploadFile, kind: str, folder: str) -> StoredFile:
    if not FOLDER_RE.match(folder):
        raise HTTPException(400, "Invalid folder")
    data, ext = _validate(upload, kind)
    settings = get_settings()
    name = uuid.uuid4().hex

    if settings.use_cloudinary:
        import cloudinary
        import cloudinary.uploader

        configure_cloudinary()
        result = cloudinary.uploader.upload(
            io.BytesIO(data),
            folder=f"{settings.cloudinary_folder}/{folder}",
            public_id=name,
            resource_type="image" if kind == "image" else "raw",
            overwrite=False,
        )
        return StoredFile(url=result["secure_url"], public_id=result["public_id"], kind=kind, bytes=len(data))

    target_dir = Path(settings.media_dir) / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{name}.{ext}"
    (target_dir / filename).write_bytes(data)
    return StoredFile(url=f"/media/{folder}/{filename}", public_id=f"{folder}/{filename}", kind=kind, bytes=len(data))


def parse_cloudinary_url(url: str) -> tuple[str, str] | None:
    """Extract (public_id, resource_type) from a Cloudinary delivery URL."""
    if not url or "res.cloudinary.com" not in url:
        return None
    m = re.search(r"/(image|raw|video)/upload/(?:(?:[a-zA-Z0-9_,]+)/)?(?:v\d+/)?(.+)$", url)
    if not m:
        return None
    resource_type, rest = m.group(1), m.group(2)
    if resource_type == "image":
        public_id = re.sub(r"\.[a-zA-Z0-9]+$", "", rest)
    else:
        public_id = rest
    return public_id, resource_type


def _get_media_columns():
    """Lazily import models and return mapping of (ModelClass, [column_names])."""
    from app import models as M

    return [
        (M.Department, ["college_logo_url", "hero_image_url", "hod_photo_url"]),
        (M.Highlight, ["image_url"]),
        (M.Mou, ["logo_url", "document_url"]),
        (M.Faculty, ["photo_url"]),
        (M.Student, ["photo_url"]),
        (M.Alumnus, ["photo_url"]),
        (M.Laboratory, ["image_url"]),
        (M.AcademicDocument, ["file_url"]),
        (M.FacultyAchievement, ["image_url", "document_url"]),
        (M.StudentAchievement, ["image_url", "certificate_url"]),
        (M.Event, ["poster_url"]),
        (M.Opportunity, ["poster_url"]),
        (M.Recruiter, ["logo_url"]),
        (M.GalleryAlbum, ["cover_image_url"]),
        (M.GalleryImage, ["image_url"]),
    ]


def is_media_url_referenced(
    db: Session, target_url: str, exclude_model: Any = None, exclude_id: int | None = None
) -> bool:
    """Return True if target_url is referenced anywhere in the database."""
    if not target_url:
        return False
    for model_cls, cols in _get_media_columns():
        for col_name in cols:
            col_attr = getattr(model_cls, col_name)
            stmt = select(func.count()).select_from(model_cls).where(col_attr == target_url)
            if exclude_model is not None and model_cls == exclude_model and exclude_id is not None:
                stmt = stmt.where(model_cls.id != exclude_id)
            if (db.scalar(stmt) or 0) > 0:
                return True
    return False


def delete_media_asset(
    url: str | None, db: Session, exclude_model: Any = None, exclude_id: int | None = None
) -> bool:
    """Safely delete an asset if and only if no other database record references it.

    Supports both Cloudinary assets and local fallback media files.
    """
    if not url:
        return False

    # Guard: Check if the asset is still referenced elsewhere in SQLite
    if is_media_url_referenced(db, url, exclude_model=exclude_model, exclude_id=exclude_id):
        logger.info("Asset %s is still referenced by another record; skipping physical deletion.", url)
        return False

    # 1. Cloudinary Asset Cleanup
    cloudinary_info = parse_cloudinary_url(url)
    if cloudinary_info:
        settings = get_settings()
        if settings.use_cloudinary:
            public_id, resource_type = cloudinary_info
            try:
                import cloudinary.uploader

                configure_cloudinary()
                result = cloudinary.uploader.destroy(public_id, resource_type=resource_type)
                logger.info("Cloudinary asset %s destroyed: %s", public_id, result)
                return True
            except Exception as e:
                logger.warning("Failed to delete Cloudinary asset %s: %s", public_id, e)
                return False
        return False

    # 2. Local Fallback Media Cleanup
    if url.startswith("/media/"):
        settings = get_settings()
        rel_path = url[len("/media/") :]
        local_file = Path(settings.media_dir) / rel_path
        if local_file.exists() and local_file.is_file():
            try:
                local_file.unlink()
                logger.info("Local media file deleted: %s", local_file)
                return True
            except OSError as e:
                logger.warning("Failed to delete local media file %s: %s", local_file, e)
                return False

    return False
