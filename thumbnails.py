import os

from config import CACHE_DIR, THUMB_SIZE, DISPLAY_SIZE
from image_io import open_image

THUMB_DIR = os.path.join(CACHE_DIR, "thumb")
DISPLAY_DIR = os.path.join(CACHE_DIR, "display")

os.makedirs(THUMB_DIR, exist_ok=True)
os.makedirs(DISPLAY_DIR, exist_ok=True)


def thumb_path(photo_id):
    return os.path.join(THUMB_DIR, f"{photo_id}.jpg")


def display_path(photo_id):
    return os.path.join(DISPLAY_DIR, f"{photo_id}.jpg")


def _build_cached(src_path, cache_path, max_size, src_mtime, ext):
    if os.path.exists(cache_path) and os.path.getmtime(cache_path) >= src_mtime - 1:
        return cache_path
    img = open_image(src_path, ext)  # xu ly JPEG/PNG thuong, HEIC, va RAW
    img.thumbnail((max_size, max_size))
    img.save(cache_path, "JPEG", quality=85, optimize=True)
    return cache_path


def ensure_thumb(photo_id, src_path, src_mtime, ext):
    return _build_cached(src_path, thumb_path(photo_id), THUMB_SIZE, src_mtime, ext)


def ensure_display(photo_id, src_path, src_mtime, ext):
    return _build_cached(src_path, display_path(photo_id), DISPLAY_SIZE, src_mtime, ext)
