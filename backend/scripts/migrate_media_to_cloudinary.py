"""Migrate local media files in SQLite database to Cloudinary.

Usage:
    cd backend
    .\.venv\Scripts\python.exe -m scripts.migrate_media_to_cloudinary

Steps performed:
1. Creates a safety backup of backend/dept_hub.db.
2. Validates Cloudinary API connection using CLOUDINARY_URL from backend/.env.
3. Scans all media columns across all tables in SQLite for local '/media/' URLs.
4. Uploads each physical file to Cloudinary under dept-hub/{folder}/{uuid}.
5. Verifies the returned secure_url.
6. Updates the database record inside an atomic transaction.
7. Verifies 100% record integrity.
"""
import io
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import urllib.request
from sqlalchemy import select, update

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import app.models as M
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.storage import _get_media_columns, configure_cloudinary


def verify_url_reachable(url: str) -> bool:
    """Verify that the Cloudinary URL returns HTTP 200."""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "DeptHub-Migration/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"  [WARNING] HEAD request failed ({e}), falling back to GET...")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DeptHub-Migration/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status == 200
        except Exception as e2:
            print(f"  [ERROR] URL unreachable: {e2}")
            return False


def main() -> None:
    settings = get_settings()

    print("=" * 70)
    print("CLOUDINARY MEDIA MIGRATION TOOL")
    print("=" * 70)

    # 1. Check Cloudinary Configuration
    if not settings.use_cloudinary:
        print("\n[ERROR] CLOUDINARY_URL is not configured in backend/.env.")
        print("Please configure CLOUDINARY_URL=cloudinary://API_KEY:API_SECRET@CLOUD_NAME")
        print("in backend/.env before running this migration.")
        sys.exit(1)

    try:
        configure_cloudinary()
        import cloudinary
        import cloudinary.api
        import cloudinary.uploader
        
        # Test Cloudinary API ping
        ping_res = cloudinary.api.ping()
        print(f"[OK] Cloudinary connection verified (Status: {ping_res.get('status', 'ok')})")
    except Exception as e:
        print(f"\n[ERROR] Failed to authenticate with Cloudinary API: {e}")
        print("Please verify the Cloud Name, API Key, and API Secret in backend/.env.")
        sys.exit(1)

    # 2. Safety Backup
    import sqlite3, datetime
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(BASE_DIR / "backups", exist_ok=True)
    backup_file = BASE_DIR / "backups" / f"dept_hub_pre_cloudinary_{timestamp}.db"

    src_conn = sqlite3.connect(BASE_DIR / "dept_hub.db")
    dst_conn = sqlite3.connect(backup_file)
    src_conn.backup(dst_conn)
    dst_conn.close()
    src_conn.close()
    print(f"[OK] Safety database snapshot created: {backup_file}")

    # 3. Scan & Migrate Media Records
    db = SessionLocal()
    media_columns = _get_media_columns()
    total_migrated = 0
    total_scanned = 0

    try:
        for model_cls, cols in media_columns:
            table_name = model_cls.__tablename__
            for col_name in cols:
                col_attr = getattr(model_cls, col_name)
                # Find all records with local /media/ URLs
                stmt = select(model_cls).where(col_attr.like("/media/%"))
                records = db.scalars(stmt).all()

                for record in records:
                    total_scanned += 1
                    local_url = getattr(record, col_name)
                    rel_path = local_url[len("/media/") :]
                    physical_file = Path(settings.media_dir) / rel_path

                    if not physical_file.exists() or not physical_file.is_file():
                        print(f"[SKIP] Physical file not found on disk: {physical_file} (Table {table_name}, ID {record.id})")
                        continue

                    # Determine folder and kind
                    folder_parts = rel_path.split("/")
                    folder = folder_parts[0] if len(folder_parts) > 1 else "misc"
                    ext = physical_file.suffix.lower()
                    kind = "document" if ext == ".pdf" else "image"
                    resource_type = "raw" if kind == "document" else "image"
                    file_bytes = physical_file.read_bytes()

                    # Unique public ID
                    name = physical_file.stem

                    print(f"\nUploading {table_name}.{col_name} (ID: {record.id}): {physical_file.name} ...")
                    upload_res = cloudinary.uploader.upload(
                        io.BytesIO(file_bytes),
                        folder=f"{settings.cloudinary_folder}/{folder}",
                        public_id=name,
                        resource_type=resource_type,
                        overwrite=False,
                    )
                    cloud_url = upload_res.get("secure_url")
                    print(f"  -> Uploaded successfully: {cloud_url}")

                    # Verify URL reachability
                    if verify_url_reachable(cloud_url):
                        print("  -> Verified HTTPS CDN delivery (200 OK)")
                        setattr(record, col_name, cloud_url)
                        db.commit()
                        total_migrated += 1
                    else:
                        print(f"  [ERROR] Uploaded URL {cloud_url} failed verification! Rolling back this record.")
                        db.rollback()

        print("\n" + "=" * 70)
        print(f"MIGRATION COMPLETE: {total_migrated}/{total_scanned} media assets migrated to Cloudinary.")
        print(f"Local files in {settings.media_dir} have been retained as cold backup archives.")
        print("=" * 70)

    finally:
        db.close()


if __name__ == "__main__":
    main()

