# Chương 16 — Notification Service & Mailpit

## Mục tiêu học tập
- Hiểu cách `notification-service` tiêu thụ sự kiện gửi email HTML kèm ảnh PNG QR tới Mailpit cục bộ và giới hạn crash giữa SMTP với PostgreSQL.

## Cơ chế hoạt động (`services/notification-service/app/services/email_service.py`)
- **Đích SMTP cố định cục bộ:** `settings.smtp_host = "mailpit"`, `settings.smtp_port = 1025`, `smtp_use_tls = False`. Mọi email được thu gom tại Mailpit Web UI (`http://localhost:8025`), **không gửi ra Internet** (Brevo và Gmail SMTP đã bị hủy khỏi phạm vi dự án).
- **Template & Bảo mật:**
  - Sinh ảnh QR PNG trong bộ nhớ (`qrcode.make` + `Pillow` `BytesIO`) đính kèm dạng `CID` inline vào email vé.
  - Mọi dữ liệu người dùng/sân (`customer_name`, `branch_name`, `location_name`, `court_name`) đều đi qua `html.escape(..., quote=True)` chống chèn HTML/XSS.
  - Tuyệt đối không đưa JWT hay `X-Guest-Token` thô vào tiêu đề/nội dung log thông báo (`NT08`).
- **Các sự kiện hỗ trợ:** `ticket.issued` (vé QR), `booking.rescheduled`, `booking.cancelled`, `booking.no_show`, `booking.completed`, `refund.requested` / `succeeded` / `failed`.
- **Chống trùng & Phục hồi khi Mailpit tắt (`NT05`, `NT06`):**
  - Dùng `claim_inbox_event` trong transaction DB và ghi `NotificationLog`.
  - Khi Mailpit tạm dừng, `aiosmtplib.send` lỗi -> RabbitMQ retry 3 lần -> đẩy sang DLQ nếu vẫn lỗi; khi Mailpit chạy lại, message được xử lý bình thường.

## Giới hạn trung thực (Non-Atomic SMTP vs DB Commit)
Vì giao thức SMTP bên ngoài không hỗ trợ Two-Phase Commit với PostgreSQL, nếu `notification-service` gửi SMTP tới Mailpit thành công nhưng crash ngay trước `await db.commit()`, RabbitMQ sẽ redeliver và có thể sinh 1 email trùng trên Mailpit. Hệ thống chấp nhận giới hạn học thuật này vì trạng thái đặt sân và tài chính không bị ảnh hưởng.

## Tóm tắt ôn tập
Mailpit cục bộ, HTML escaped, ảnh QR inline, `InboxEvent` chống trùng, trung thực về ranh giới SMTP/DB.
