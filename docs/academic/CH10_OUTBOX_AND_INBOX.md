# Chương 10 — Transactional Outbox & Durable Inbox

## Mục tiêu học tập
- Hiểu bài toán **Dual-Write**, cách `OutboxEvent` và `InboxEvent` giải quyết mất sự kiện/trùng sự kiện, và các biên độ crash (crash boundaries).

## Bài toán Dual-Write
Nếu một service làm 2 việc tách biệt: (1) `COMMIT` vào PostgreSQL và (2) gọi `channel.basic_publish()` lên RabbitMQ:
- Nếu DB commit xong mà service crash trước khi publish -> **mất sự kiện vĩnh viễn** (ví dụ: đã thu tiền nhưng không bao giờ phát hành vé QR).
- Nếu publish xong mà DB rollback -> **sự kiện ma** (chưa lưu tiền nhưng vẫn phát hành vé).

## Giải pháp Transactional Outbox (`*/app/events/outbox.py`)
1. Trong **cùng một DB transaction** với nghiệp vụ (`PaymentTransaction`, `BookingOrder`, `CheckinTicket`), service gọi `enqueue_outbox_event(db, ...)` để ghi một dòng vào bảng `outbox_events` (`status='PENDING'`, `event_id` UUID cố định).
2. Background worker `start_outbox_dispatcher` định kỳ lấy các dòng `PENDING` (`SELECT ... FOR UPDATE SKIP LOCKED`), gửi lên RabbitMQ kèm Publisher Confirm, rồi mới cập nhật `status='PUBLISHED'`.
3. **Biên độ crash Outbox:**
   - Crash sau DB commit, trước khi publish -> Worker khởi động lại sẽ lấy dòng `PENDING` gửi bù.
   - Crash sau khi publish lên RabbitMQ thành công nhưng trước khi cập nhật `PUBLISHED` -> Worker gửi lại cùng `event_id` (trùng lặp ở tầng vận chuyển, được Inbox ở consumer lọc bỏ).

## Giải pháp Durable Inbox (`claim_inbox_event`)
1. Khi consumer nhận message, nó mở DB transaction và gọi `claim_inbox_event(db, consumer_name, event_id, ...)`: thực hiện `INSERT INTO inbox_events ... ON CONFLICT DO NOTHING RETURNING id`.
2. Nếu `claimed` là `False` -> sự kiện đã xử lý rồi -> bỏ qua (`EVENTS_DUPLICATE_TOTAL` tăng).
3. Nếu `claimed` là `True` -> thực hiện cập nhật nghiệp vụ trên **cùng DB session** -> `await db.commit()` -> cuối cùng mới `await message.ack()`.
4. **Biên độ crash Inbox (đã kiểm chứng trong `FV04`):**
   - Crash **trước** `db.commit()`: PostgreSQL rollback cả `inbox_events` lẫn nghiệp vụ -> RabbitMQ redeliver -> lần sau vẫn xử lý thành công!
   - Crash **sau** `db.commit()` nhưng **trước** `message.ack()`: RabbitMQ redeliver -> `claim_inbox_event` trả về `False` -> bỏ qua an toàn, không lặp lại tác dụng nghiệp vụ!

## Giới hạn trung thực
Cơ chế này đảm bảo **at-least-once delivery + idempotent database effects**. Riêng với `notification-service` (gửi SMTP ra Mailpit hoặc Gmail SMTP ngoài transaction PostgreSQL), nếu crash giữa lúc gửi SMTP thành công và lúc `commit()` `NotificationLog`, redelivery có thể gửi trùng 1 email.

## Tóm tắt ôn tập
Outbox chặn mất sự kiện; Inbox chặn xử lý trùng DB; cùng transaction DB là chìa khóa nguyên tử.
