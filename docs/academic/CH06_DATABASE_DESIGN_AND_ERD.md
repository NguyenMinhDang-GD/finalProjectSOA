# Chương 06 — Thiết kế CSDL & ERD (Database Design & ERD)

## Mục tiêu học tập
- Trình bày chính xác 5 database logic, từng bảng, khóa chính/ngoại vật lý vs tham chiếu logic chéo dịch vụ, và dữ liệu trên Redis.

## Nguyên tắc Database-per-Service trên 1 PostgreSQL Instance
Hệ thống chạy 1 container `postgres:16-alpine` nhưng khởi tạo **5 database logic tách biệt** (`infra/postgres/init-multi-db.sql`). Mỗi service chỉ kết nối đúng 1 DB qua `DATABASE_URL` riêng, **tuyệt đối không có PostgreSQL Foreign Key hay SQL JOIN chéo giữa 2 database**.
*(Trong v1.2, chỉ `auth_db` có migration idempotent ở P01; `booking_db`, `payment_db`, `checkin_db` và `notification_db` không đổi schema ở P02–P04. Tài liệu báo cáo chính thức chỉ sử dụng **1 Distributed ERD duy nhất**: `ERD_CONCEPTUAL`).*

## Chi tiết 5 Database Logic

1. **`auth_db` (`auth-service`)**:
   - `users`: `id` (PK UUID), `email` (UNIQUE), `password_hash` (NULLABLE cho `GOOGLE`), `auth_provider` (`LOCAL` | `GOOGLE`), `google_sub` (UNIQUE, NULLABLE), `full_name`, `phone`, `role` (`CUSTOMER`/`STAFF`/`ADMIN`), `is_active`, `created_at`.
   - `google_auth_nonces`: `id` (PK UUID), `nonce_hash` (UNIQUE), `browser_binding_hash`, `expires_at`, `consumed_at` (NULLABLE), `created_at` *(không có FK tới `users`)*.
2. **`booking_db` (`court-booking-service`)**:
   - **Có FK vật lý nội bộ:** `branches` <- `locations` (`branch_id` FK) <- `courts` (`location_id` FK) <- `booking_orders` (`court_id` FK) <- `booking_slots` (`booking_id` FK `ON DELETE CASCADE`, `court_id` FK); `maintenance_blocks` (`court_id` FK).
   - **Chỉ mục chống double-booking:** `uq_active_court_slot` trên `booking_slots(court_id, play_date, start_hour) WHERE slot_status IN ('LOCKED', 'BOOKED')`.
   - **Các bảng khác:** `pricing_rules`, `booking_reschedule_history`, `operational_audit_logs`, `booking_compensations`, `outbox_events`, `inbox_events`.
   - **Tham chiếu logic chéo:** `booking_orders.user_id` -> `auth_db.users.id`.
3. **`payment_db` (`payment-service`)**:
   - `payment_transactions` (có `uq_payment_provider_tx_id` bán phần), `payment_attempts`, `reconciliation_cases`, `refund_transactions`, `financial_audit_logs`, `payment_compensations`, `outbox_events`, `inbox_events`.
   - **Tham chiếu logic chéo:** `booking_id`, `booking_code` -> `booking_db.booking_orders`.
4. **`checkin_db` (`checkin-qr-service`)**:
   - `checkin_tickets` (`booking_code` UNIQUE, `booking_revision`, `qr_payload`, `qr_signature`, `status`), `cancelled_bookings`, `outbox_events`, `inbox_events`.
5. **`notification_db` (`notification-service`)**:
   - `notification_logs` (lưu lịch sử gửi email tới Mailpit hoặc Gmail SMTP, `SENT`/`FAILED`), `inbox_events`.

## Dữ liệu trên Redis (Không phải bảng PostgreSQL)
- **Slot locks:** `lock:slot:{court_id}:{play_date}:{hour}` (String token sở hữu, TTL 15s, xóa nguyên tử bằng Lua script).
- **Weather cache:** `weather:v1:{location_key}:days={n}` (TTL 1800s) và `weather:v1:stale:{location_key}:days={n}` (TTL 21600s).

## Câu hỏi giảng viên có thể hỏi
- Tại sao `booking_orders.user_id` không đặt Foreign Key tới `users.id`? (Trả lời: Vì nằm ở 2 database khác nhau; nếu đặt FK vật lý sẽ phá vỡ tính tự chủ Database-per-Service).

## Tóm tắt ôn tập
5 DB tách biệt, FK vật lý chỉ nằm trong `booking_db`, liên kết giữa các service là tham chiếu logic, cache/lock nằm ở Redis.
