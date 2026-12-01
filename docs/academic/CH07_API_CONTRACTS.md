# Chương 07 — Hợp đồng REST API (API Contracts)

## Mục tiêu học tập
- Trình bày cấu trúc định tuyến Nginx API Gateway, các endpoint REST chính, và phân biệt giao tiếp đồng bộ vs bất đồng bộ.

## Định tuyến Nginx Gateway (`infra/gateway/nginx.conf`)
Mọi request từ client đi qua Nginx cổng `8080` (Dev) hoặc `18081` (Prod-like):
- `/api/auth/*` -> `auth-service:8001` (có `limit_req zone=auth_limit`)
- `/api/branches*`, `/api/locations*`, `/api/courts*`, `/api/pricing-rules*`, `/api/bookings*` -> `court-booking-service:8002`
- `/api/payments/*` -> `payment-service:8003`
- `/api/checkin/*` -> `checkin-qr-service:8004`
- `/api/notifications/*` -> `notification-service:8005`
- **Bảo vệ nội bộ:** Mọi đường dẫn `/api/*/internal/*` bị Nginx chặn `403/404` từ bên ngoài; chỉ các service trong Docker network gọi trực tiếp kèm header `X-Internal-Key`.

## Danh mục REST API trọng yếu
- **Auth (`auth-service`):** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/google/config`, `GET /api/auth/google/challenge`, `POST /api/auth/google`, `GET /api/auth/me`, `GET/POST /api/auth/users` (ADMIN), `GET /api/auth/internal/users/{id}/status` (Internal).
- **Booking, Weather & Analytics (`court-booking-service`):**
  - Public: `GET /api/courts/availability`, `GET /api/bookings/recommendations`, `GET /api/bookings/courts/{court_id}/weather`, `GET /api/bookings/maintenance`.
  - Guest/Owner: `POST /api/bookings`, `GET /api/bookings/lookup/{code}`, `POST /api/bookings/{code}/reschedule-quote`, `POST /api/bookings/{code}/reschedule`, `GET /api/bookings/{code}/cancellation-quote`, `POST /api/bookings/{code}/cancel`.
  - Staff/Admin: `POST /api/bookings/staff/walk-in`, `POST /api/bookings/staff/{code}/no-show`, `POST /api/bookings/staff/{code}/complete`, `GET /api/bookings/admin/utilization` (ADMIN), `POST /api/bookings/admin/maintenance`, `POST /api/bookings/admin/maintenance/{id}/cancel`.
  - Internal: `POST /api/bookings/internal/{code}/authorize`, `POST /api/bookings/internal/{code}/claim-checkin`.
- **Payment (`payment-service`):** `POST /api/payments/create`, `POST /api/payments/demo-checkout/{code}` (Customer owner / Guest token hợp lệ, chỉ `MOCK_DEMO` non-prod), `POST /api/payments/simulate/{code}` & `POST /api/payments/simulate-webhook/{code}` (STAFF/ADMIN), `POST /api/payments/webhook` (HMAC), `POST /api/payments/staff/cash-collect`, `GET /api/payments/admin/financial-summary` (ADMIN), `POST /api/payments/admin/refunds/{id}/approve|reject|execute`, `POST /api/payments/admin/reconciliation/{id}`, `POST /api/payments/internal/{code}/sync-revision`.
- **Check-in (`checkin-qr-service`):** `GET /api/checkin/ticket/{code}`, `POST /api/checkin/scan` (STAFF/ADMIN).
- **Notification (`notification-service`):** `GET /api/notifications/logs` (ADMIN).

## Khi nào dùng đồng bộ HTTP vs bất đồng bộ RabbitMQ?
- **Đồng bộ HTTP (REST):** Khi cần quyết định tức thời trước khi trả lời người dùng — ví dụ kiểm tra `is_active` user, xác thực quyền đơn `authorize`, hoặc khóa quyền vào sân `claim-checkin`.
- **Bất đồng bộ RabbitMQ:** Khi cập nhật lan tỏa sang service khác không cần chặn phản hồi người dùng — ví dụ phát hành vé QR, gửi email qua Mailpit/Gmail SMTP, tạo yêu cầu hoàn tiền sau khi hủy đơn.

## Tóm tắt ôn tập
Gateway che giấu nội bộ, chặn `/internal/*`, phân tách rõ API công khai (JWT/`X-Guest-Token`) và API nội bộ (`X-Internal-Key`).
