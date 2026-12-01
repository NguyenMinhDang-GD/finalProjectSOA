# Chương 09 — Saga & Giao dịch Phân tán (Saga & Distributed Transactions)

## Mục tiêu học tập
- Giải thích vì sao không thể dùng 1 ACID transaction cho 5 database, cách hoạt động của Choreography Saga, Compensation và kiểm soát `booking_revision` (B05-02).

## Tại sao không dùng 1 giao dịch ACID hay 2PC?
Mỗi microservice sở hữu một database riêng (`auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db`). Giao dịch 2-Phase Commit (2PC) gây khóa tài nguyên kéo dài, dễ kẹt khi một service mất kết nối và làm mất tính tự chủ của SOA. Do đó hệ thống chọn **Choreography Saga** để đạt **Eventual Consistency** (nhất quán cuối cùng).

## Hai luồng Saga chính trong mã nguồn

### 1. Luồng Đặt sân -> Thanh toán -> Phát hành Vé QR -> Email
1. `court-booking-service`: Tạo `BookingOrder` (`PENDING_PAYMENT`, `rev=1`) & `BookingSlot` (`LOCKED`).
2. `payment-service`: Nhận webhook HMAC `SUCCEEDED` -> cập nhật `PaymentTransaction` (`SUCCEEDED`) + `OutboxEvent(payment.succeeded)` (gồm `booking_revision`).
3. `court-booking-service`: Tiêu thụ `payment.succeeded`:
   - Nếu hợp lệ: cập nhật `PAID`, `BookingSlot=BOOKED`, phát `booking.confirmed`.
   - **B05-02 (Stale/Missing Revision Guard):** Nếu `ev_rev < order.booking_revision` hoặc `ev_rev is None` trên đơn `v2+`, hoặc đơn đã `CANCELLED`/`EXPIRED`, hoặc xung đột slot: **không** xác nhận `PAID`, mà gọi `_record_confirmation_failure` -> ghi `BookingCompensation` + phát `booking.confirmation_failed`.
4. `checkin-qr-service`: Nhận `booking.confirmed` -> kiểm tra `CancelledBooking` -> phát hành `CheckinTicket` + phát `ticket.issued`.
5. `notification-service`: Nhận `ticket.issued` -> gửi email HTML + QR qua Mailpit (mặc định) hoặc Gmail SMTP tùy chọn.

### 2. Luồng Bù trừ (Compensation) & Hủy hoàn tiền
- **Thanh toán trễ / lệch phiên bản (`booking.confirmation_failed`):** `payment-service` tiêu thụ sự kiện, tạo `PaymentCompensation(COMPENSATION_REQUIRED)` và `ReconciliationCase(CONFIRMATION_FAILED)` để Admin đối soát hoàn tiền mô phỏng.
- **Hủy đơn đã thanh toán (`booking.cancelled`):** `court-booking-service` tính chính sách hoàn tiền và phát `booking.cancelled`; `checkin-qr-service` thu hồi vé + ghi `CancelledBooking`; `payment-service` tạo `RefundTransaction(REQUESTED)`.

## Lưu ý trung thực
Saga **không** cung cấp tính cô lập ACID toàn cục tức thời (trong vài trăm ms chuyển tiếp giữa `payment.succeeded` và `booking.confirmed`, trạng thái đang hội tụ dần).

## Tóm tắt ôn tập
Choreography Saga qua RabbitMQ Outbox/Inbox, bù trừ tự động qua `booking.confirmation_failed` & `booking.cancelled`, bảo vệ revision ở `confirm_booking_paid`.
