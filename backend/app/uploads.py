import os
import uuid

from flask import current_app

from .validation import ValidationError

# Allowed image types, detected from file signatures (magic bytes), not from the file name.
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
READ_CHUNK = 64 * 1024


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



def save_image(file_storage, detected_ext):
    """Save the image under a random name and return the stored file name."""
    folder = current_app.config.get("UPLOAD_FOLDER") or os.path.join(current_app.root_path, "..", "uploads")
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{detected_ext}"
    file_storage.save(os.path.join(folder, filename))
    return filename


def delete_image(filename):
    """Delete an uploaded image. Only plain file names inside the upload folder are touched."""
    if not filename or os.path.basename(filename) != filename:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    if os.path.isfile(path):
        os.remove(path)


def image_url(filename):
    return f"/uploads/{filename}" if filename else None
