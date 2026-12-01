# Chương 08 — RabbitMQ & Kiến trúc Hướng sự kiện (Event-Driven Architecture)

## Mục tiêu học tập
- Hiểu rõ cơ chế Topic Exchange, Queue, Retry, DLX/DLQ, Publisher Confirm và bảng Event Catalog thực tế của hệ thống.

## Cơ chế RabbitMQ trong dự án (`*/app/events/rabbitmq.py`)
- **Exchange chính:** `pickleball.events` (`TOPIC`, `durable=True`).
- **Dead-Letter Exchange & Queue:** `pickleball.dlx` -> `pickleball.dlq` (`x-dead-letter-exchange: pickleball.dlx` gắn trên mọi queue consumer).
- **Publisher Confirm:** Khi Outbox dispatcher publish message, `aio-pika` chờ broker ack (`delivery_mode=PERSISTENT`) trước khi đánh dấu `OutboxEvent.status = 'PUBLISHED'`.
- **Consumer Retry & DLQ:** Mỗi consumer thử tối đa `3` lần (`exponential backoff`); lỗi parse JSON hoặc hết 3 lần thử -> `message.reject(requeue=False)` đẩy vào `pickleball.dlq` để tránh kẹt hàng đợi (poison pill).
- **Đảm bảo giao nhận:** Hệ thống cung cấp **at-least-once delivery** kết hợp **idempotent consumer** (`InboxEvent`), **không** phải exactly-once transport.

## Event Catalog thực tế

| Event / Routing Key | Producer | Consumers | Payload chính | Tác dụng & Idempotency |
|---|---|---|---|---|
| `payment.succeeded` | `payment-service` | `court-booking-service`, `notification-service` | `booking_code`, `payment_id`, `provider_tx_id`, `expected_amount`, `received_amount`, **`booking_revision`** | Xác nhận `PAID` nếu khớp trạng thái & revision (B05-02); `InboxEvent` chống trùng. |
| `booking.confirmed` | `court-booking-service` | `checkin-qr-service`, `notification-service` | `booking_id`, `booking_code`, `booking_revision`, `play_date`, `start_hour`, `end_hour`, `total_amount` | Phát hành `CheckinTicket` (nếu chưa nằm trong `CancelledBooking`). |
| `booking.confirmation_failed` | `court-booking-service` | `payment-service`, `notification-service` | `booking_code`, `reason`, `payment_id`, `provider_tx_id` | Tạo `PaymentCompensation` + `ReconciliationCase` (`COMPENSATION_REQUIRED`). |
| `ticket.issued` | `checkin-qr-service` | `notification-service` | `booking_code`, `qr_payload`, `customer_email`, thông tin sân/giờ | Gửi email xác nhận kèm ảnh PNG QR qua Mailpit (mặc định) hoặc Gmail SMTP allowlist. |
| `booking.cancelled` | `court-booking-service` | `payment-service`, `checkin-qr-service`, `notification-service` | `booking_code`, `refund_amount_vnd`, `policy_tier`, `policy_percent` | Thu hồi vé & ghi `CancelledBooking`; tạo `RefundTransaction` nếu `PAID` & `refund_amount > 0`. |
| `booking.expired` | `court-booking-service` | `payment-service`, `notification-service` | `booking_code`, `reason` | Đánh dấu `PaymentTransaction` chưa trả thành `EXPIRED`. |
| `booking.rescheduled` | `court-booking-service` | `payment-service`, `checkin-qr-service`, `notification-service` | `booking_code`, `previous_revision`, `new_revision`, `total_amount`, lịch mới | Đồng bộ `booking_revision` & `expected_amount`; cấp lại QR `new_revision` (chỉ tăng đơn điệu). |
| `booking.no_show` / `booking.completed` | `court-booking-service` | `notification-service` | `booking_code`, `status`, thông tin khách | Gửi email thông báo trạng thái vận hành. |
| `refund.requested` / `refund.succeeded` / `refund.failed` | `payment-service` | `notification-service` | `refund_code`, `booking_code`, `refunded_amount`, `status` | Gửi email thông báo hoàn tiền mô phỏng. |
| `court.maintenance_scheduled` / `cancelled` | `court-booking-service` | `notification-service` (audit/log) | `court_id`, `play_date`, `start_hour`, `end_hour` | Ghi nhận sự kiện bảo trì sân. |

## Tóm tắt ôn tập
Topic Exchange `pickleball.events`, retry 3 lần + `pickleball.dlx`, at-least-once + `InboxEvent` idempotency, 14 loại sự kiện thực tế.
