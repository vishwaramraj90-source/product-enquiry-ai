"""Safe, repeatable product image audit & synchronization script.

By default, runs in READ-ONLY DRY-RUN mode and makes NO changes to MongoDB or
Cloudinary. Pass `--apply` to persist updates.

Features:
- Preserves ALL products that already have a valid http(s) `image_url`.
- Checks if missing-image products have a recoverable local file in
  `UPLOAD_FOLDER` and uploads it to Cloudinary when `--apply` is passed.
- Optionally accepts `--manifest <path.json>` mapping exact product names to
  verified local image file paths or `https://` image URLs for products that
  are missing images.

Usage (from backend/):
    python scripts/sync_product_images.py
    python scripts/sync_product_images.py --manifest replacements.json
    python scripts/sync_product_images.py --manifest replacements.json --apply
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.datastructures import FileStorage  # noqa: E402

from app import create_app  # noqa: E402
from app.db import get_db  # noqa: E402
from app.uploads import (  # noqa: E402
    is_cloudinary_configured,
    local_image_exists,
    upload_to_cloudinary,
    validate_image_upload,
)
from app.validation import clean_image_url  # noqa: E402


def _has_valid_url(doc):
    url = str(doc.get("image_url") or "").strip()
    return url.startswith("http://") or url.startswith("https://")


def _load_manifest(manifest_path):
    if not manifest_path:
        return {}
    with open(manifest_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("Manifest JSON must be an object mapping product name -> file path or URL.")
    return {str(k).strip(): str(v).strip() for k, v in data.items() if str(k).strip() and str(v).strip()}


def sync_images(db, upload_folder, apply=False, manifest=None):
    manifest = manifest or {}
    docs = list(db.products.find({}).sort("name", 1))
    cloudinary_ready = is_cloudinary_configured()

    summary = {
        "total": len(docs),
        "preserved": 0,
        "updated": 0,
        "would_update": 0,
        "missing_unrecovered": 0,
        "errors": 0,
    }

    for doc in docs:
        name = doc.get("name", "<unnamed>")
        if _has_valid_url(doc):
            summary["preserved"] += 1
            print(f"[VALID]     {name} -> preserving existing image_url")
            continue

        filename = doc.get("image_filename")
        source_type = None
        source_value = None

        if filename and local_image_exists(filename):
            source_type = "local"
            source_value = os.path.join(upload_folder, os.path.basename(filename))
        elif name in manifest:
            target = manifest[name]
            if target.startswith("http://") or target.startswith("https://"):
                source_type = "url"
                source_value = target
            else:
                source_type = "local"
                source_value = os.path.abspath(target)

        if not source_type:
            summary["missing_unrecovered"] += 1
            print(f"[MISSING]   {name} (referenced file: {filename or 'none'}) -> original image not found")
            continue

        if source_type == "local" and not os.path.isfile(source_value):
            summary["errors"] += 1
            print(f"[ERROR]     {name} -> manifest file does not exist: {source_value}")
            continue

        if source_type == "local" and not cloudinary_ready:
            summary["errors"] += 1
            print(f"[BLOCKED]   {name} -> Cloudinary credentials are required to upload {source_value}")
            continue

        if not apply:
            summary["would_update"] += 1
            print(f"[DRY-RUN]   {name} -> would update from {source_type}: {source_value}")
            continue

        try:
            if source_type == "url":
                secure_url = clean_image_url(source_value)
                public_id = None
            else:
                with open(source_value, "rb") as fh:
                    fs = FileStorage(stream=fh, filename=os.path.basename(source_value))
                    ext = validate_image_upload(fs)
                    secure_url, public_id = upload_to_cloudinary(fs, ext)

            db.products.update_one(
                {"_id": doc["_id"]},
                {
                    "$set": {
                        "image_url": secure_url,
                        "cloudinary_public_id": public_id,
                        "image_filename": None,
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            summary["updated"] += 1
            print(f"[UPDATED]   {name} -> {secure_url}")
        except Exception as exc:
            summary["errors"] += 1
            print(f"[ERROR]     {name} -> failed: {exc}")

    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit and safely sync Product Enquiry AI product images.")
    parser.add_argument("--apply", action="store_true", help="Apply updates to Cloudinary and MongoDB (default is dry-run).")
    parser.add_argument("--manifest", help="Optional JSON file mapping product names to local image paths or HTTPS URLs.")
    args = parser.parse_args(argv)

    manifest = _load_manifest(args.manifest)
    app = create_app()

    with app.app_context():
        db = get_db()
        upload_folder = os.path.abspath(app.config["UPLOAD_FOLDER"])
        mode = "APPLY" if args.apply else "DRY-RUN (no DB/Cloudinary writes)"
        print(f"=== Product Image Sync [{mode}] ===")
        summary = sync_images(db, upload_folder, apply=args.apply, manifest=manifest)
        print("=== Summary ===", summary)

    return 1 if summary["errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
