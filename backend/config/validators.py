"""Shared image upload and validation helpers."""
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image


def validate_uploaded_image(uploaded_file):
    """Validate uploaded image extension, size, and actual binary content via Pillow."""
    if not uploaded_file:
        return uploaded_file

    max_size = getattr(settings, "MAX_IMAGE_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024)
    if uploaded_file.size > max_size:
        raise ValidationError(f"Image size must not exceed {max_size // (1024 * 1024)} MB.")

    ext = Path(uploaded_file.name).suffix.lower()
    allowed = getattr(settings, "ALLOWED_IMAGE_EXTENSIONS", {".jpg", ".jpeg", ".png", ".webp"})
    if ext not in allowed:
        raise ValidationError(f"Unsupported image format '{ext}'. Allowed: {', '.join(sorted(allowed))}.")

    try:
        img = Image.open(uploaded_file)
        img.verify()
        uploaded_file.seek(0)
    except Exception:
        raise ValidationError("Uploaded file is not a valid image.")

    return uploaded_file
