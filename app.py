import os
import io
import time
import zipfile
from datetime import datetime

from flask import Flask, request, jsonify, send_file, render_template, abort

from config import HOST, PORT, PHOTO_ROOT, MAX_ZIP_PHOTOS
from db import get_db, init_db
from scanner import scan_photos
import thumbnails as th

app = Flask(__name__)

_last_scan_stats = {"added": 0, "updated": 0, "removed": 0, "total": 0, "scanned_at": None}


def _photo_to_dict(row):
    return {
        "id": row["id"],
        "filename": row["filename"],
        "folder": row["folder"],
        "taken_date": row["taken_date"],
        "width": row["width"],
        "height": row["height"],
        "thumb_url": f"/thumb/{row['id']}",
        "display_url": f"/display/{row['id']}",
        "original_url": f"/original/{row['id']}",
    }


@app.route("/")
def index():
    return render_template("index.html")


# ---------- Danh sách / tìm kiếm ảnh ----------

def build_filter_where(args):
    """Dựng mệnh đề WHERE dùng chung cho liệt kê ảnh và tải zip hàng loạt."""
    where = []
    params = []

    group_id = args.get("group_id", "").strip()
    folder = args.get("folder", "").strip()
    ym = args.get("ym", "").strip()
    date_from = args.get("date_from", "").strip()
    date_to = args.get("date_to", "").strip()
    q = args.get("q", "").strip()

    if group_id:
        where.append("p.id IN (SELECT photo_id FROM group_photos WHERE group_id = ?)")
        params.append(group_id)
    if folder:
        where.append("p.folder = ?")
        params.append(folder)
    if ym:
        where.append("substr(p.taken_date, 1, 7) = ?")
        params.append(ym)
    if date_from:
        where.append("p.taken_date >= ?")
        params.append(date_from)
    if date_to:
        where.append("p.taken_date <= ?")
        params.append(date_to + " 23:59:59")
    if q:
        where.append("(p.filename LIKE ? OR p.folder LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    return where_sql, params


@app.route("/api/photos")
def api_photos():
    conn = get_db()
    sort = request.args.get("sort", "date_desc")
    page = max(int(request.args.get("page", 1)), 1)
    per_page = min(max(int(request.args.get("per_page", 60)), 1), 300)

    where_sql, params = build_filter_where(request.args)
    order_sql = "ORDER BY p.taken_date DESC, p.id DESC" if sort == "date_desc" else "ORDER BY p.taken_date ASC, p.id ASC"

    total = conn.execute(f"SELECT COUNT(*) AS c FROM photos p {where_sql}", params).fetchone()["c"]
    offset = (page - 1) * per_page
    rows = conn.execute(
        f"SELECT p.* FROM photos p {where_sql} {order_sql} LIMIT ? OFFSET ?",
        params + [per_page, offset],
    ).fetchall()
    conn.close()

    return jsonify({
        "items": [_photo_to_dict(r) for r in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
    })


@app.route("/api/folders")
def api_folders():
    conn = get_db()
    rows = conn.execute(
        "SELECT folder, COUNT(*) as c FROM photos GROUP BY folder ORDER BY folder"
    ).fetchall()
    conn.close()
    return jsonify([{"folder": r["folder"], "count": r["c"]} for r in rows])


@app.route("/api/months")
def api_months():
    conn = get_db()
    rows = conn.execute(
        """SELECT substr(taken_date,1,7) as ym, COUNT(*) as c
           FROM photos WHERE taken_date IS NOT NULL
           GROUP BY ym ORDER BY ym DESC"""
    ).fetchall()
    conn.close()
    return jsonify([{"ym": r["ym"], "count": r["c"]} for r in rows])


# ---------- Nhóm ảnh (album) tùy chỉnh ----------

@app.route("/api/groups", methods=["GET"])
def api_groups_list():
    conn = get_db()
    rows = conn.execute(
        """SELECT g.id, g.name, g.created_at, COUNT(gp.photo_id) as count
           FROM groups g LEFT JOIN group_photos gp ON gp.group_id = g.id
           GROUP BY g.id ORDER BY g.created_at DESC"""
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/groups", methods=["POST"])
def api_groups_create():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Tên nhóm không được để trống"}), 400
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO groups (name, created_at) VALUES (?, ?)",
            (name, datetime.now().isoformat()),
        )
        conn.commit()
        gid = cur.lastrowid
    except Exception as e:
        conn.close()
        return jsonify({"error": "Tên nhóm đã tồn tại"}), 400
    conn.close()
    return jsonify({"id": gid, "name": name})


@app.route("/api/groups/<int:group_id>", methods=["PATCH"])
def api_groups_rename(group_id):
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Tên nhóm không được để trống"}), 400
    conn = get_db()
    conn.execute("UPDATE groups SET name=? WHERE id=?", (name, group_id))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/groups/<int:group_id>", methods=["DELETE"])
def api_groups_delete(group_id):
    conn = get_db()
    conn.execute("DELETE FROM groups WHERE id=?", (group_id,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/groups/<int:group_id>/photos", methods=["POST"])
def api_groups_add_photos(group_id):
    data = request.get_json(force=True) or {}
    photo_ids = data.get("photo_ids") or []
    conn = get_db()
    for pid in photo_ids:
        conn.execute(
            "INSERT OR IGNORE INTO group_photos (group_id, photo_id) VALUES (?, ?)",
            (group_id, pid),
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "added": len(photo_ids)})


@app.route("/api/groups/<int:group_id>/photos", methods=["DELETE"])
def api_groups_remove_photos(group_id):
    data = request.get_json(force=True) or {}
    photo_ids = data.get("photo_ids") or []
    conn = get_db()
    for pid in photo_ids:
        conn.execute(
            "DELETE FROM group_photos WHERE group_id=? AND photo_id=?", (group_id, pid)
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ---------- Ảnh: thumbnail / display / gốc ----------

def _get_photo_row(photo_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM photos WHERE id=?", (photo_id,)).fetchone()
    conn.close()
    return row


@app.route("/thumb/<int:photo_id>")
def thumb(photo_id):
    row = _get_photo_row(photo_id)
    if not row or not os.path.exists(row["path"]):
        abort(404)
    ext = os.path.splitext(row["path"])[1].lower()
    try:
        path = th.ensure_thumb(photo_id, row["path"], row["mtime"], ext)
    except Exception:
        abort(404)
    return send_file(path, mimetype="image/jpeg")


@app.route("/display/<int:photo_id>")
def display(photo_id):
    row = _get_photo_row(photo_id)
    if not row or not os.path.exists(row["path"]):
        abort(404)
    ext = os.path.splitext(row["path"])[1].lower()
    try:
        path = th.ensure_display(photo_id, row["path"], row["mtime"], ext)
    except Exception:
        abort(404)
    return send_file(path, mimetype="image/jpeg")


@app.route("/original/<int:photo_id>")
def original(photo_id):
    """Tải ảnh gốc (nguyên bản, không nén lại) - dùng cho nút Tải xuống.
    Luôn ép trình duyệt tải file (as_attachment) để chạy ổn định trên cả
    điện thoại (Android/iPhone) lẫn máy tính."""
    row = _get_photo_row(photo_id)
    if not row or not os.path.exists(row["path"]):
        abort(404)
    return send_file(row["path"], as_attachment=True, download_name=row["filename"])


@app.route("/api/download-zip", methods=["GET", "POST"])
def api_download_zip():
    """
    Tải nhiều ảnh cùng lúc dưới dạng 1 file .zip (ảnh gốc, không xử lý lại).
    - POST {"photo_ids": [...]}: tải đúng danh sách ảnh đã chọn.
    - GET với các tham số lọc giống /api/photos (folder/ym/group_id/q):
      tải toàn bộ ảnh khớp bộ lọc hiện tại.
    """
    conn = get_db()
    zip_name = "anh.zip"

    if request.method == "POST":
        data = request.get_json(force=True) or {}
        photo_ids = data.get("photo_ids") or []
        if not photo_ids:
            conn.close()
            return jsonify({"error": "Không có ảnh nào để tải"}), 400
        placeholders = ",".join("?" for _ in photo_ids)
        rows = conn.execute(f"SELECT * FROM photos WHERE id IN ({placeholders})", photo_ids).fetchall()
        zip_name = "anh_da_chon.zip"
    else:
        where_sql, params = build_filter_where(request.args)
        rows = conn.execute(f"SELECT p.* FROM photos p {where_sql}", params).fetchall()
        group_id = request.args.get("group_id", "").strip()
        if group_id:
            g = conn.execute("SELECT name FROM groups WHERE id=?", (group_id,)).fetchone()
            if g:
                zip_name = f"{g['name']}.zip"

    conn.close()

    if not rows:
        return jsonify({"error": "Không có ảnh nào để tải"}), 400
    if len(rows) > MAX_ZIP_PHOTOS:
        return jsonify({
            "error": f"Có {len(rows)} ảnh, vượt quá giới hạn {MAX_ZIP_PHOTOS} ảnh/lần tải "
                     f"(để tránh quá tải bộ nhớ trên Raspberry Pi). Hãy lọc bớt hoặc chọn ít ảnh hơn."
        }), 400

    mem = io.BytesIO()
    used_names = set()
    with zipfile.ZipFile(mem, "w", zipfile.ZIP_STORED) as zf:
        for row in rows:
            if not os.path.exists(row["path"]):
                continue
            arcname = row["filename"]
            base, ext = os.path.splitext(arcname)
            n = 1
            while arcname in used_names:
                arcname = f"{base}_{n}{ext}"
                n += 1
            used_names.add(arcname)
            zf.write(row["path"], arcname=arcname)
    mem.seek(0)
    return send_file(mem, mimetype="application/zip", as_attachment=True, download_name=zip_name)


# ---------- Quét lại thư viện ảnh ----------

@app.route("/api/scan", methods=["POST"])
def api_scan():
    global _last_scan_stats
    try:
        stats = scan_photos()
        _last_scan_stats = stats
        return jsonify(stats)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/scan/status")
def api_scan_status():
    return jsonify({"photo_root": PHOTO_ROOT, "last_scan": _last_scan_stats})


if __name__ == "__main__":
    init_db()
    # quét thư viện lần đầu khi khởi động server
    try:
        _last_scan_stats = scan_photos()
        print("Quét ảnh xong:", _last_scan_stats)
    except FileNotFoundError as e:
        print("CẢNH BÁO:", e)
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
