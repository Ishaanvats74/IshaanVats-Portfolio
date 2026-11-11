import asyncio
import hashlib
import io
import warnings

from PIL import Image, UnidentifiedImageError

from app.config import get_settings
from app.errors import fail

TYPES = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}


def validate_image(data):
    settings = get_settings()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in TYPES or image.width * image.height > settings.max_image_pixels:
                    fail("invalid_image", "Use a JPEG, PNG or WebP within the pixel limit", 422)
                content_type, ext = TYPES[image.format]
                image.verify()
        return content_type, ext
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        fail("invalid_image", "Upload must contain a valid JPEG, PNG or WebP image", 422)


async def store_image(media_id, data):
    content_type, ext = await asyncio.to_thread(validate_image, data)
    directory = get_settings().upload_dir
    await asyncio.to_thread(directory.mkdir, parents=True, exist_ok=True)
    filename = media_id + ext
    await asyncio.to_thread((directory / filename).write_bytes, data)
    return filename, hashlib.sha256(data).hexdigest(), content_type
