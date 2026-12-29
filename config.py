import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Thư mục chứa ảnh gốc trên ổ SSD (SỬA đường dẫn này cho đúng máy của bạn,
# hoặc set biến môi trường PHOTO_ROOT trước khi chạy)
PHOTO_ROOT = os.environ.get("PHOTO_ROOT", "/mnt/nas/00.Private/PRIVATE PHOTO")

# Nơi lưu thumbnail/ảnh đã resize (cache) và database SQLite - không đụng vào ảnh gốc
CACHE_DIR = os.environ.get("PHOTO_APP_CACHE", os.path.join(BASE_DIR, "cache"))
DB_PATH = os.environ.get("PHOTO_APP_DB", os.path.join(BASE_DIR, "photo_app.db"))

THUMB_SIZE = 320      # kích thước ảnh trong lưới
DISPLAY_SIZE = 1600   # kích thước ảnh khi xem lớn/slideshow

# Số ảnh tối đa cho phép gộp vào 1 file zip khi tải hàng loạt (bảo vệ RAM cho Pi)
MAX_ZIP_PHOTOS = 500

from image_io import RAW_EXT, HEIC_EXT  # noqa: E402

_BASE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff", ".tif"}
ALLOWED_EXT = _BASE_EXT | RAW_EXT | HEIC_EXT

HOST = os.environ.get("PHOTO_APP_HOST", "0.0.0.0")
PORT = int(os.environ.get("PHOTO_APP_PORT", "4500"))
