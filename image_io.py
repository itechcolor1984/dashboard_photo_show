"""
Module hợp nhất việc đọc mọi định dạng ảnh: JPEG/PNG/... (Pillow lo),
HEIC/HEIF (ảnh iPhone, qua pillow-heif) và RAW máy ảnh (CR2, NEF, ARW,
DNG, ORF, RW2, RAF, PEF... qua rawpy/libraw).

Nếu máy chưa cài pillow-heif hoặc rawpy, app vẫn chạy bình thường với các
định dạng còn lại - chỉ ảnh HEIC/RAW sẽ bị bỏ qua khi quét (kèm cảnh báo).
"""

import io
import os
import logging
from datetime import datetime

from PIL import Image, ImageOps

logger = logging.getLogger("image_io")

RAW_EXT = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".orf", ".rw2", ".raf", ".pef", ".srw", ".sr2", ".raw"}
HEIC_EXT = {".heic", ".heif"}

HEIF_AVAILABLE = False
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except Exception:
    logger.warning("Chưa cài pillow-heif -> ảnh HEIC/HEIF (iPhone) sẽ bị bỏ qua. "
                    "Cài bằng: pip install pillow-heif")

RAWPY_AVAILABLE = False
try:
    import rawpy
    RAWPY_AVAILABLE = True
except Exception:
    logger.warning("Chưa cài rawpy -> ảnh RAW (CR2/NEF/ARW/DNG...) sẽ bị bỏ qua. "
                    "Cài bằng: pip install rawpy (cần libraw, xem README)")

EXIFREAD_AVAILABLE = False
try:
    import exifread
    EXIFREAD_AVAILABLE = True
except Exception:
    pass  # không bắt buộc, chỉ dùng để đọc ngày chụp cho file RAW


def is_raw(ext):
    return ext.lower() in RAW_EXT


def is_heic(ext):
    return ext.lower() in HEIC_EXT


def format_supported(ext):
    """File có đọc được với các thư viện hiện đang cài hay không."""
    ext = ext.lower()
    if is_raw(ext):
        return RAWPY_AVAILABLE
    if is_heic(ext):
        return HEIF_AVAILABLE
    return True


def open_image(path, ext):
    """Mở bất kỳ ảnh nào (thường/HEIC/RAW), trả về PIL.Image ở chế độ RGB, đã xoay đúng chiều."""
    ext = ext.lower()
    if is_raw(ext):
        img = _open_raw_preview(path)
    else:
        # JPEG/PNG/... và HEIC (nếu đã đăng ký opener) đều đi qua Pillow bình thường
        img = Image.open(path)
        img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def _open_raw_preview(path):
    """
    Lấy ảnh xem trước từ file RAW. Ưu tiên dùng preview JPEG nhúng sẵn trong
    file (rất nhanh, không cần giải mã cảm biến), chỉ giải mã toàn bộ RAW
    (chậm hơn) khi ảnh preview quá nhỏ hoặc không có.
    """
    with rawpy.imread(path) as raw:
        try:
            thumb = raw.extract_thumb()
            if thumb.format == rawpy.ThumbFormat.JPEG:
                img = Image.open(io.BytesIO(thumb.data))
                img.load()
                if max(img.size) >= 800:
                    return img
            elif thumb.format == rawpy.ThumbFormat.BITMAP:
                img = Image.fromarray(thumb.data)
                if max(img.size) >= 800:
                    return img
        except Exception:
            pass
        # fallback: giải mã toàn bộ ảnh RAW (chậm hơn nhưng luôn ra kết quả đúng)
        rgb = raw.postprocess(use_camera_wb=True)
        return Image.fromarray(rgb)


def get_raw_info(path):
    """Trả về (taken_date, width, height) cho file RAW."""
    width = height = None
    taken_date = None
    try:
        with rawpy.imread(path) as raw:
            width, height = raw.sizes.width, raw.sizes.height
    except Exception:
        pass
    if EXIFREAD_AVAILABLE:
        try:
            with open(path, "rb") as f:
                tags = exifread.process_file(f, details=False)
            for key in ("EXIF DateTimeOriginal", "Image DateTime", "EXIF DateTimeDigitized"):
                val = tags.get(key)
                if val:
                    dt = datetime.strptime(str(val), "%Y:%m:%d %H:%M:%S")
                    taken_date = dt.strftime("%Y-%m-%d %H:%M:%S")
                    break
        except Exception:
            pass
    return taken_date, width, height
