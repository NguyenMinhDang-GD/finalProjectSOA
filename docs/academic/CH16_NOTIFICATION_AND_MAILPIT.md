# Chương 16 — Notification Service: Mailpit (Mặc định) & Gmail SMTP (Tùy chọn)

## Mục tiêu học tập
- Hiểu cách `notification-service` tiêu thụ sự kiện RabbitMQ gửi email HTML kèm ảnh PNG QR qua **Mailpit** (mặc định dev/test) hoặc **Gmail SMTP** (tùy chọn P02 có kiểm soát), đồng thời ghi nhận trung thực trạng thái `SENT`/`FAILED` và giới hạn crash SMTP/DB.

## Cơ chế hoạt động (`services/notification-service/app/services/email_service.py`)
- **Hai chế độ cấu hình loại trừ lẫn nhau (`NOTIFICATION_MODE`):**
  1. **`MAILPIT` (Mặc định):** `smtp_host = "mailpit"`, `smtp_port = 1025`, `enable_external_email = false`. Mọi email được thu gom tại Mailpit Web UI (`http://localhost:8025`), không gửi ra Internet.
  2. **`GMAIL_SMTP` (Tùy chọn P02):** Yêu cầu bật tường minh `ENABLE_EXTERNAL_EMAIL=true`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true` (STARTTLS kèm xác thực chứng chỉ TLS), App Password và danh sách người nhận cho phép `ALLOWED_EXTERNAL_RECIPIENTS`. **Không tự động fallback im lặng về Mailpit** nếu cấu hình Gmail SMTP lỗi hoặc người nhận nằm ngoài allowlist.
- **Template & Bảo mật:**
  - Sinh ảnh QR PNG trong bộ nhớ (`qrcode.make` + `Pillow` `BytesIO`) đính kèm inline vào email vé.
  - Mọi dữ liệu người dùng/sân đều đi qua `html.escape(..., quote=True)` chống chèn HTML/XSS.
  - Tuyệt đối không đưa JWT, `X-Guest-Token`, hay `SMTP_PASSWORD` vào log/lỗi trả về (`_sanitize_error_message`).
- **Các sự kiện hỗ trợ:** `ticket.issued`, `booking.rescheduled`, `booking.cancelled`, `booking.no_show`, `booking.completed`, `refund.requested` / `succeeded` / `failed`.
- **Chống trùng, Retry & DLQ (`N01–N18`):**
  - Dùng `InboxEvent` + `NotificationLog` chống trùng sự kiện.
  - Người nhận ngoài allowlist bị từ chối không gọi SMTP, ghi `NotificationLog(status="FAILED")` và đẩy DLQ ngay.
  - Lỗi mạng/SMTP tạm thời thử lại tối đa 3 lần; lỗi xác thực/5xx vĩnh viễn dừng ngay, ghi `FAILED` và đẩy `pickleball.dlq`. Không ghi `SENT` nếu SMTP chưa chấp nhận.
  - Giao diện `CheckoutPage` không hiển thị sai sự thật rằng email chắc chắn đã tới hộp thư khách hàng.

## Giới hạn trung thực (Non-Atomic SMTP vs DB Commit)
Vì giao thức SMTP bên ngoài không hỗ trợ Two-Phase Commit với PostgreSQL, vẫn tồn tại **cửa sổ crash nhỏ** nếu `notification-service` gửi SMTP thành công nhưng crash ngay trước `db.commit()` (`InboxEvent`/`NotificationLog`): RabbitMQ sẽ redeliver và có thể gửi lại 1 email trùng. Hệ thống cũng phân biệt rõ bằng chứng gửi Gmail thật do chủ dự án thực hiện thủ công với kiểm thử tự động `test_p02_gmail_notifications.py` (dùng Mailpit + test double cho SMTP).

## Tóm tắt ôn tập
Mailpit mặc định, Gmail SMTP tùy chọn có STARTTLS + allowlist, không fallback im lặng, `SENT`/`FAILED` trung thực, trung thực về ranh giới SMTP/DB.
