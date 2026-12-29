import os
import time
from datetime import datetime

from PIL import Image, ExifTags

from config import PHOTO_ROOT, ALLOWED_EXT, CACHE_DIR
from db import get_db
import image_io


def _get_exif_date(img):
    """Lấy ngày chụp từ EXIF (DateTimeOriginal ưu tiên, sau đó DateTime)."""
    exif = None
    try:
        exif = img._getexif()  # hoạt động tốt với JPEG
    except Exception:
        exif = None

    if not exif:
        try:
            exif = dict(img.getexif())
        except Exception:
            exif = None

    if exif:
        by_name = {}
        for tag_id, val in exif.items():
            tag = ExifTags.TAGS.get(tag_id, tag_id)
            by_name[tag] = val
        for key in ("DateTimeOriginal", "DateTime", "DateTimeDigitized"):
            val = by_name.get(key)
            if val and isinstance(val, str):
                try:
                    # định dạng EXIF: "YYYY:MM:DD HH:MM:SS"
                    dt = datetime.strptime(val, "%Y:%m:%d %H:%M:%S")
                    return dt.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    continue
    return None


def _read_image_info(path, ext):
    """Trả về (taken_date, width, height). Không lỗi nặng nếu ảnh hỏng/không đọc được EXIF."""
    if image_io.is_raw(ext):
        return image_io.get_raw_info(path)

    # định dạng thường và HEIC (opener HEIC đã được đăng ký nếu có pillow-heif)
    taken_date = None
    width = height = None
    try:
        with Image.open(path) as img:
            width, height = img.size
            taken_date = _get_exif_date(img)
    except Exception:
        pass
    return taken_date, width, height


def _is_inside_cache(path):
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(CACHE_DIR)]) == os.path.abspath(CACHE_DIR)
    except ValueError:
        return False


def scan_photos(root=None, progress_cb=None):
    """
    Quét đệ quy thư mục ảnh, thêm/cập nhật/xóa bản ghi trong DB.
    Trả về dict thống kê {added, updated, removed, total}.
    """
    root = root or PHOTO_ROOT
    conn = get_db()
    cur = conn.cursor()

    existing = {}
    for row in cur.execute("SELECT id, path, mtime FROM photos"):
        existing[row["path"]] = (row["id"], row["mtime"])

    found_paths = set()
    added = 0
    updated = 0
    scanned = 0
    skipped_unsupported = 0
    unsupported_exts_seen = set()

    if not os.path.isdir(root):
        conn.close()
        raise FileNotFoundError(f"Không tìm thấy thư mục ảnh: {root}")

    for dirpath, dirnames, filenames in os.walk(root):
        # bỏ qua thư mục ẩn và thư mục cache lỡ nằm trong PHOTO_ROOT
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        if _is_inside_cache(dirpath):
            continue

        for fname in filenames:
            ext = os.path.splitext(fname)[1].lower()
            if ext not in ALLOWED_EXT:
                continue
            if not image_io.format_supported(ext):
                skipped_unsupported += 1
                unsupported_exts_seen.add(ext)
                continue
            full_path = os.path.join(dirpath, fname)
            found_paths.add(full_path)

            try:
                stat = os.stat(full_path)
            except OSError:
                continue

            mtime = stat.st_mtime
            size = stat.st_size

            prev = existing.get(full_path)
            if prev and abs(prev[1] - mtime) < 1:
                scanned += 1
                continue  # không đổi, bỏ qua

            taken_date, width, height = _read_image_info(full_path, ext)
            if not taken_date:
                taken_date = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")

            folder = os.path.relpath(dirpath, root)
            if folder == ".":
                folder = "(gốc)"

            if prev:
                cur.execute(
                    """UPDATE photos SET folder=?, filename=?, size=?, mtime=?, taken_date=?, width=?, height=?
                       WHERE id=?""",
                    (folder, fname, size, mtime, taken_date, width, height, prev[0]),
                )
                updated += 1
            else:
                cur.execute(
                    """INSERT INTO photos (path, folder, filename, size, mtime, taken_date, width, height)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (full_path, folder, fname, size, mtime, taken_date, width, height),
                )
                added += 1

            scanned += 1
            if progress_cb and scanned % 50 == 0:
                progress_cb(scanned)

    removed = 0
    for path, (pid, _mtime) in existing.items():
        if path not in found_paths:
            cur.execute("DELETE FROM photos WHERE id=?", (pid,))
            removed += 1

    conn.commit()
    total = cur.execute("SELECT COUNT(*) AS c FROM photos").fetchone()["c"]
    conn.close()

    return {
        "added": added,
        "updated": updated,
        "removed": removed,
        "total": total,
        "scanned_at": time.time(),
        "skipped_unsupported": skipped_unsupported,
        "unsupported_exts": sorted(unsupported_exts_seen),
    }
