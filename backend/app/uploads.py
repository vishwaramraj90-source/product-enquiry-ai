import hashlib
import logging
import os
import time
import uuid

import requests
from flask import current_app

from .validation import ValidationError

logger = logging.getLogger(__name__)

# Allowed image types, detected from file signatures (magic bytes), not from the file name.
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
READ_CHUNK = 64 * 1024
MIME_BY_EXT = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}


class ImageUploadError(RuntimeError):
    """Raised when uploading an image to external storage fails."""


def _detect_image_type(header):
    if header[:3] == b"\xff\xd8\xff":
        return "jpg"
    if header[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def validate_image_upload(file_storage):
    """Return the detected extension for a valid image, or raise ValidationError."""
    if file_storage is None or not file_storage.filename:
        raise ValidationError({"image": "Please choose an image file."})

    original_ext = os.path.splitext(file_storage.filename)[1].lower().lstrip(".")
    if original_ext not in ALLOWED_EXTENSIONS:
        raise ValidationError({"image": "Only JPG, JPEG, PNG and WEBP images are allowed."})

    max_bytes = current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024
    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size == 0:
        raise ValidationError({"image": "The image file is empty."})
    if size > max_bytes:
        raise ValidationError({"image": f"Image must be {current_app.config['MAX_UPLOAD_MB']} MB or smaller."})

    detected = _detect_image_type(stream.read(16))
    stream.seek(0)
    if detected is None:
        raise ValidationError({"image": "The file is not a valid JPG, PNG or WEBP image."})
    extension_matches = (detected == "jpg" and original_ext in ("jpg", "jpeg")) or (
        detected in ("png", "webp") and original_ext == detected
    )
    if not extension_matches:
        # The extension must match the real content, which blocks disguised files.
        raise ValidationError({"image": "The file extension does not match the image content."})
    return detected


def is_cloudinary_configured(config=None):
    cfg = config or current_app.config
    return bool(
        cfg.get("CLOUDINARY_CLOUD_NAME")
        and cfg.get("CLOUDINARY_API_KEY")
        and cfg.get("CLOUDINARY_API_SECRET")
    )


def _cloudinary_signature(params, api_secret):
    """Compute a signed Cloudinary API SHA-1 signature."""
    parts = [
        f"{key}={params[key]}"
        for key in sorted(params)
        if params[key] is not None and params[key] != ""
    ]
    payload = "&".join(parts) + api_secret
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def upload_to_cloudinary(file_storage, detected_ext):
    """Upload a validated image stream to Cloudinary and return (secure_url, public_id)."""
    cfg = current_app.config
    cloud_name = cfg["CLOUDINARY_CLOUD_NAME"]
    api_key = cfg["CLOUDINARY_API_KEY"]
    api_secret = cfg["CLOUDINARY_API_SECRET"]
    folder = cfg.get("CLOUDINARY_FOLDER", "").strip()

    timestamp = int(time.time())
    sign_params = {"timestamp": timestamp}
    if folder:
        sign_params["folder"] = folder

    signature = _cloudinary_signature(sign_params, api_secret)

    file_storage.stream.seek(0)
    filename = f"{uuid.uuid4().hex}.{detected_ext}"
    mime_type = MIME_BY_EXT.get(detected_ext, "application/octet-stream")

    data = {
        "api_key": api_key,
        "timestamp": str(timestamp),
        "signature": signature,
    }
    if folder:
        data["folder"] = folder

    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
    try:
        response = requests.post(
            endpoint,
            data=data,
            files={"file": (filename, file_storage.stream, mime_type)},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.exception("Cloudinary upload failed: %s", exc)
        raise ImageUploadError("Could not upload image to Cloudinary. Please try again.") from exc

    secure_url = payload.get("secure_url")
    public_id = payload.get("public_id")
    if not secure_url:
        logger.error("Cloudinary upload response missing secure_url.")
        raise ImageUploadError("Cloudinary did not return an image URL.")

    return secure_url, public_id


def delete_from_cloudinary(public_id):
    """Best-effort removal of an image from Cloudinary by public_id."""
    if not public_id or not is_cloudinary_configured():
        return
    cfg = current_app.config
    cloud_name = cfg["CLOUDINARY_CLOUD_NAME"]
    api_key = cfg["CLOUDINARY_API_KEY"]
    api_secret = cfg["CLOUDINARY_API_SECRET"]

    timestamp = int(time.time())
    signature = _cloudinary_signature(
        {"public_id": public_id, "timestamp": timestamp},
        api_secret,
    )
    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/destroy"
    try:
        response = requests.post(
            endpoint,
            data={
                "public_id": public_id,
                "api_key": api_key,
                "timestamp": str(timestamp),
                "signature": signature,
            },
            timeout=10,
        )
        if not response.ok:
            logger.warning("Cloudinary delete returned status %s for %s", response.status_code, public_id)
    except requests.RequestException as exc:
        logger.warning("Cloudinary delete failed for %s: %s", public_id, exc)


def save_image(file_storage, detected_ext):
    """Save the image under a random name and return the stored file name."""
    folder = current_app.config.get("UPLOAD_FOLDER") or os.path.join(current_app.root_path, "..", "uploads")
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{detected_ext}"
    file_storage.save(os.path.join(folder, filename))
    return filename


def store_image(file_storage, detected_ext):
    """Store image in Cloudinary when configured, otherwise in local upload storage."""
    if is_cloudinary_configured():
        secure_url, public_id = upload_to_cloudinary(file_storage, detected_ext)
        return {
            "image_url": secure_url,
            "cloudinary_public_id": public_id,
            "image_filename": None,
        }
    filename = save_image(file_storage, detected_ext)
    return {
        "image_url": None,
        "cloudinary_public_id": None,
        "image_filename": filename,
    }


def delete_image(filename):
    """Delete an uploaded image. Only plain file names inside the upload folder are touched."""
    if not filename or os.path.basename(filename) != filename:
        return
    folder = current_app.config.get("UPLOAD_FOLDER") or os.path.join(current_app.root_path, "..", "uploads")
    path = os.path.join(os.path.abspath(folder), filename)
    if os.path.isfile(path):
        os.remove(path)


def cleanup_image(filename=None, public_id=None):
    """Delete an image from local storage and/or Cloudinary."""
    if filename:
        delete_image(filename)
    if public_id:
        delete_from_cloudinary(public_id)


def local_image_exists(filename):
    """Return True if a plain filename exists inside the configured upload folder."""
    if not filename or os.path.basename(filename) != filename:
        return False
    folder = current_app.config.get("UPLOAD_FOLDER") or os.path.join(current_app.root_path, "..", "uploads")
    return os.path.isfile(os.path.join(os.path.abspath(folder), filename))


def image_url(filename):
    return f"/uploads/{filename}" if filename else None


def resolve_image_url(doc):
    """Return the canonical image URL for a product document."""
    if not doc:
        return None
    url = str(doc.get("image_url") or "").strip()
    if url:
        return url
    filename = doc.get("image_filename")
    if filename and local_image_exists(filename):
        return image_url(filename)
    return None
