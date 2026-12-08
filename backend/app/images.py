"""Safe image upload handling: validate with Pillow, never trust client filename/content-type."""
import io
import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import cfg

Image.MAX_IMAGE_PIXELS = 120_000_000
ALLOWED = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def read_upload(file: UploadFile) -> bytes:
    limit = cfg.max_upload_mb * 1024 * 1024
    data = bytearray()
    while True:
        chunk = file.file.read(1024 * 1024)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > limit:
            raise HTTPException(413, f"'{file.filename}' is larger than {cfg.max_upload_mb} MB.")
    if not data:
        raise HTTPException(400, f"'{file.filename}' is empty.")
    return bytes(data)


def open_image(data: bytes, name: str) -> Image.Image:
    try:
        Image.open(io.BytesIO(data)).verify()
        img = Image.open(io.BytesIO(data))
        if img.format not in ALLOWED:
            raise HTTPException(400, f"'{name}' must be a JPEG, PNG or WebP image.")
        img.load()
        return img
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise HTTPException(400, f"'{name}' is not a valid image.")


def _save(img: Image.Image, path: Path, max_side: int, quality: int):
    im = ImageOps.exif_transpose(img)
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=quality, optimize=True, progressive=True)  # re-encode drops EXIF/GPS
    return im.size


def save_public_image(data: bytes, name: str) -> str:
    """Portfolio image: re-encoded (EXIF stripped) full + thumb. Returns the stored base filename."""
    img = open_image(data, name)
    base = secrets.token_hex(12) + ".jpg"
    _save(img, cfg.public_upload_dir / base, 2400, 88)
    _save(img, cfg.public_upload_dir / "thumb" / base, 900, 82)
    return base


def save_gallery_image(gid: int, data: bytes, name: str):
    """Client gallery image: untouched original kept for permitted downloads + web/thumb derivatives."""
    img = open_image(data, name)
    ext = ALLOWED[img.format]
    base = secrets.token_hex(12)
    d = cfg.private_gallery_dir / str(gid)
    d.mkdir(parents=True, exist_ok=True)
    (d / (base + ext)).write_bytes(data)
    w, h = _save(img, d / (base + "_web.jpg"), 2000, 86)
    _save(img, d / (base + "_thumb.jpg"), 720, 80)
    return base + ext, w, h
