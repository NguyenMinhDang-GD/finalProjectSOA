# Chương 15 — Vé QR & Kiểm soát Check-in (`checkin-qr-service`)

## Mục tiêu học tập
- Hiểu cách ký số vé QR bằng HMAC-SHA256, vô hiệu hóa vé cũ khi đổi lịch, và cơ chế khôi phục khi service check-in crash giữa chừng (`B05-04`).

## Cấu trúc & Bảo mật Vé QR (`checkin_service.py`)
- **Ký số (`sign_qr_payload`):** Payload có dạng `PKB1.<ticket_id>.<booking_code>.<hmac_hex>` (ký bằng `QR_HMAC_SECRET`). Khi quét, service kiểm tra chữ ký HMAC bằng `hmac.compare_digest` — chống giả mạo payload.
- **Vô hiệu hóa vé cũ sau Đổi lịch (`booking_revision`):** Khi đơn `PAID` đổi lịch (`rev 1 -> rev 2`), `reschedule_ticket_from_event` cập nhật `CheckinTicket.booking_revision = 2` và cấp `qr_payload` + `qr_signature` mới. Vé cũ `v1` bị từ chối khi quét hoặc khi gọi `claim-checkin` (`409`).
- **Khung giờ hợp lệ:** Cho phép vào sân sớm 30 phút trước `start_hour` cho tới hết `end_hour` theo múi giờ `Asia/Ho_Chi_Minh`.

## Quyền vào sân Nguyên tử & Khôi phục Crash (`claim-checkin` — B05-04)
1. Khi Staff quét QR (`POST /api/checkin/scan`), `checkin-qr-service` gọi đồng bộ sang `court-booking-service`: `POST /api/bookings/internal/{booking_code}/claim-checkin` kèm `ticket_id`, `staff_email`, `expected_revision`.
2. `court-booking-service` khóa `BookingOrder FOR UPDATE`:
   - Nếu đơn đã `CANCELLED`/`EXPIRED`, sai `booking_revision`, hoặc đã `ADMITTED` bởi `ticket_id` **khác** -> trả `409 Conflict`.
   - Nếu `admission_status == 'NONE'` -> cập nhật `ADMITTED`, lưu `admission_ticket_id = ticket_id`, `checked_in_at`, `checked_in_by`.
   - **Khôi phục sau crash (`already_admitted_same_ticket`):** Nếu `admission_status == 'ADMITTED'` và `admission_ticket_id == payload.ticket_id` (tức `checkin-qr-service` đã crash sau khi `claim-checkin` thành công nhưng trước khi cập nhật `checkin_tickets.status='CHECKED_IN'`), `court-booking-service` trả `200 OK` (`already_admitted_same_ticket=True`) để lần quét lại hoàn tất sạch sẽ!
3. Cuối cùng `checkin-qr-service` chạy câu lệnh nguyên tử `UPDATE checkin_tickets SET status='CHECKED_IN' WHERE id=:id AND status='VALID'` — chặn quét trùng từ 2 thiết bị đồng thời (`409`).

## Phân biệt các mức kiểm thử QR (Trung thực)
- Sinh payload QR & xác thực backend `/api/checkin/scan`: **Đã kiểm thử tự động** (`B03`, `B05-04`).
- Quét bằng **webcam vật lý thực tế**: `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED` (xem [MANUAL_QR_ACCEPTANCE.md](MANUAL_QR_ACCEPTANCE.md)).

## Tóm tắt ôn tập
QR ký HMAC-SHA256 + kiểm tra `booking_revision` + `claim-checkin` idempotent theo `ticket_id` + cập nhật nguyên tử `WHERE status='VALID'`.
