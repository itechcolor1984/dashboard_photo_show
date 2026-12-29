# Thư viện ảnh cá nhân (Flask + Raspberry Pi)

App Flask nhẹ để duyệt/tìm kiếm ảnh trong thư mục trên ổ SSD gắn vào Raspberry Pi,
nhóm ảnh tùy ý (album), và trình chiếu slideshow. Giao diện responsive, dùng tốt
trên điện thoại, iPad, laptop.

## 1. Cài đặt trên Ubuntu Server (Raspberry Pi)

```bash
# copy thư mục photo_app này lên Pi, ví dụ vào /home/pi/photo_app
cd /home/pi/photo_app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Nếu `pip install rawpy` báo lỗi biên dịch (thường do thiếu thư viện hệ thống
`libraw`), cài thêm rồi chạy lại:

```bash
sudo apt update
sudo apt install -y libraw-dev
pip install -r requirements.txt
```

> Ghi chú: `rawpy` và `pillow-heif` có sẵn file cài đặt dựng sẵn (wheel) cho
> cả kiến trúc 64-bit ARM (Raspberry Pi 64-bit OS) nên thường không cần biên
> dịch từ mã nguồn. Nếu Pi của bạn chạy hệ điều hành 32-bit, có thể sẽ phải
> cài `libraw-dev`/`libheif-dev` qua `apt` trước rồi pip mới build được.

Nếu vì lý do nào đó không cài được `rawpy`/`pillow-heif`, app **vẫn chạy
bình thường** với các định dạng ảnh còn lại — ảnh RAW/HEIC sẽ chỉ bị bỏ qua
khi quét (nút "Quét lại" sẽ báo rõ số ảnh bị bỏ qua và cách khắc phục).

## 2. Cấu hình đường dẫn ảnh

Sửa biến `PHOTO_ROOT` — có 2 cách:

**Cách 1 - sửa trực tiếp trong `config.py`:**
```python
PHOTO_ROOT = "/mnt/ssd/photos"   # đổi thành đường dẫn ổ SSD đã mount của bạn
```

**Cách 2 - dùng biến môi trường (không cần sửa code):**
```bash
export PHOTO_ROOT=/mnt/ssd/photos
python app.py
```

> Đảm bảo ổ SSD đã được mount (ví dụ trong `/etc/fstab`) trước khi chạy app,
> nếu không app sẽ báo lỗi "Không tìm thấy thư mục ảnh".

## 3. Chạy thử

```bash
python app.py
```

Mặc định server nghe ở `0.0.0.0:5000`. Truy cập từ điện thoại/máy tính khác trong
cùng mạng LAN: `http://<ip-cua-pi>:5000`

Lần chạy đầu tiên app sẽ tự quét toàn bộ thư mục ảnh (có thể mất vài phút nếu
thư viện lớn, vì phải đọc EXIF từng ảnh). Các lần sau chỉ quét phần thay đổi.

## 4. Chạy thường trực bằng systemd (khuyến nghị)

Tạo file `/etc/systemd/system/photo-app.service`:

```ini
[Unit]
Description=Photo Library Flask App
After=network.target

[Service]
User=pi
WorkingDirectory=/home/pi/photo_app
Environment=PHOTO_ROOT=/mnt/ssd/photos
ExecStart=/home/pi/photo_app/venv/bin/python /home/pi/photo_app/app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Kích hoạt:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now photo-app.service
sudo systemctl status photo-app.service
```

## 5. Tính năng

- **Tìm kiếm**: gõ vào ô tìm kiếm để lọc theo tên file hoặc tên thư mục.
- **Xem theo Thư mục / Theo tháng**: bấm vào tab tương ứng, chọn ở drawer bên trái.
- **Nhóm của tôi (album tùy ý)**: bấm nút ☑ để bật chế độ chọn nhiều ảnh, chọn ảnh
  rồi bấm "Thêm vào nhóm" → chọn nhóm có sẵn hoặc tạo nhóm mới. Có thể đổi tên/xóa
  nhóm trong drawer (xóa nhóm không xóa ảnh gốc).
- **Slideshow**: bấm vào 1 ảnh để mở toàn màn hình, bấm nút ▶ để tự động chuyển
  ảnh (chọn thời gian 2s/3s/5s/8s), vuốt trái/phải trên điện thoại hoặc dùng phím
  mũi tên trên máy tính, phím Space để play/pause, Esc để đóng.
- **Quét lại**: bấm nút ⟳ ở góc trên để quét ảnh mới thêm vào ổ SSD mà không cần
  khởi động lại server. Bạn cũng có thể đặt lịch tự động quét bằng crontab, ví dụ
  quét lại mỗi đêm lúc 2h sáng:

  ```
  0 2 * * * curl -s -X POST http://127.0.0.1:5000/api/scan >/dev/null
  ```

- **Tải xuống ảnh**:
  - Đang xem 1 ảnh (chế độ slideshow/lightbox) → bấm nút ⭳ ở góc trên để tải
    đúng ảnh gốc (không nén lại) về máy.
  - Bật chế độ chọn nhiều (☑), chọn vài ảnh → bấm "⭳ Tải xuống" trong thanh
    chọn để tải các ảnh đó gộp chung thành 1 file `.zip`.
  - Đang xem theo 1 thư mục / 1 tháng / 1 nhóm → bấm "⭳ Tải xuống mục này"
    ngay dưới thanh tìm kiếm để tải toàn bộ ảnh trong mục đó thành 1 file
    `.zip` (giới hạn 500 ảnh/lần để tránh quá tải RAM của Pi — nếu vượt quá,
    hãy lọc bớt hoặc chọn thủ công từng phần).
  - File tải về giữ nguyên bản gốc (kể cả RAW/HEIC), không bị nén lại hay
    giảm chất lượng.

## 6. Ghi chú hiệu năng trên Raspberry Pi

- Ảnh hiển thị (lưới + xem lớn) được resize và cache thành JPEG trong thư mục
  `cache/` (không đụng đến file gốc), nên chỉ tốn CPU ở lần xem đầu tiên của
  mỗi ảnh — các lần sau load rất nhanh.
- Có thể xóa thư mục `cache/` bất cứ lúc nào để giải phóng dung lượng, app sẽ
  tự tạo lại khi cần.
- Database `photo_app.db` (SQLite) lưu metadata + danh sách nhóm ảnh — nên sao
  lưu file này định kỳ nếu bạn đầu tư công sức tạo nhiều album.
- Định dạng ảnh hỗ trợ:
  - Ảnh thường: jpg, jpeg, png, gif, webp, bmp, tiff
  - Ảnh iPhone: heic, heif (cần `pillow-heif`, xem mục cài đặt bên trên)
  - Ảnh RAW máy ảnh: cr2, cr3, nef, arw, dng, orf, rw2, raf, pef, srw, sr2
    (cần `rawpy`, xem mục cài đặt bên trên). Để hiển thị nhanh trên Pi, app
    dùng ảnh xem trước (preview) nhúng sẵn trong file RAW thay vì giải mã lại
    toàn bộ cảm biến mỗi lần xem — chỉ khi tải xuống mới lấy đúng file RAW
    gốc 100% nguyên vẹn.

## 7. Cấu trúc thư mục

```
photo_app/
  app.py            # Flask app + toàn bộ route API
  config.py         # Cấu hình đường dẫn
  db.py             # Khởi tạo & kết nối SQLite
  scanner.py        # Quét thư mục ảnh, đọc EXIF
  image_io.py       # Đọc ảnh thường/HEIC/RAW (dùng chung)
  thumbnails.py     # Tạo & cache thumbnail / ảnh xem lớn
  templates/index.html
  static/css/style.css
  static/js/app.js
```
