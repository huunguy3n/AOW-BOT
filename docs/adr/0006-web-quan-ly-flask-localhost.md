# ADR-0006: Web quản lý Flask, chỉ nghe localhost

- **Trạng thái:** Chấp nhận
- **Ngày:** 2026-11-16
- **Liên quan:** `web/server.py`, `web/index.html`, `web/options.py`, `run.bat`

## Bối cảnh
Người dùng cần bật/tắt auto, chạy ngay một máy, chỉnh tùy chọn và xem tài nguyên/hành quân mà không sửa file.

## Quyết định
Flask một tiến trình chung với Runner (runner chạy luồng nền), một trang HTML tĩnh gọi JSON API (`/api/state`, `/api/runner`…). Mặc định chỉ nghe `127.0.0.1:8080`. Danh sách tùy chọn khai báo dữ liệu trong `web/options.py` (`GROUPS`, cờ `ready` cho tính năng "sắp có").

## Hệ quả
- Tốt: không cần build frontend; thêm tùy chọn chỉ cần khai báo.
- Xấu: ở chế độ mặc định (`127.0.0.1`) **không có xác thực**. Không mở ra Internet.
- Web và runner chung tiến trình: tắt web là dừng bot.

## Sửa đổi 2026-11-28: mở trong mạng LAN
Chủ dự án cần mở web từ máy khác trong LAN. Cờ `--lan` (`run-lan.bat`) nghe `0.0.0.0` và **bắt buộc mật khẩu** (HTTP Basic, `data/web_password.txt`, tự sinh nếu chưa có; `serve()` từ chối nghe ra ngoài khi không có mật khẩu). Trình duyệt trên chính máy chạy bot (Host `localhost`) được miễn; POST có `Origin` khác địa chỉ web bị chặn ([web/auth.py](../../web/auth.py)). Không có `--lan` thì như cũ. HTTP không mã hóa: chỉ dùng trong mạng tin cậy.
