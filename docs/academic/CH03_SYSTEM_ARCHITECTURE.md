# Chương 03 — Kiến trúc Hệ thống Toàn phần (Complete System Architecture)

## Mục tiêu học tập
- Giải thích vai trò, giao tiếp, dữ liệu sở hữu, chế độ lỗi và đánh đổi (trade-offs) của tất cả 15 thành phần trong hệ thống.

## Phân tích từng thành phần thực tế

1. **`web-frontend` (React + Vite + Nginx static)**: SPA giao diện người dùng Premium UI 2.0. Nếu lỗi, API vẫn hoạt động qua curl/Swagger nhưng người dùng mất UI.
2. **`api-gateway` (`infra/gateway/nginx.conf`, cổng 8080/18081)**: Điểm vào duy nhất, định tuyến `/api/*`, giới hạn tốc độ (`auth_limit`), chặn `/api/*/internal/*` từ bên ngoài. Nếu chết, toàn bộ traffic ngoài bị gián đoạn.
3. **`auth-service` (`:8001`, `auth_db`)**: Quản lý `users` và `google_auth_nonces`, đăng ký/đăng nhập JWT cục bộ và Google OIDC (`CUSTOMER` only), kiểm tra `is_active` qua `/internal/users/{id}/status`.
4. **`court-booking-service` (`:8002`, `booking_db`)**: Quản lý chi nhánh, địa điểm, sân, bảng giá, giữ chỗ, đổi lịch, bảo trì, admission claim, Open-Meteo weather, phân tích công suất sân và gợi ý thay thế. Là **nguồn chân lý (source of truth)** về lịch sân và quyền vào sân.
5. **`payment-service` (`:8003`, `payment_db`)**: Thanh toán mô phỏng, thu tiền mặt quầy, đối soát (`ReconciliationCase`), hoàn tiền mô phỏng (`RefundTransaction`), tổng hợp tài chính mô phỏng (`PaymentAttempt`), kiểm toán tài chính.
6. **`checkin-qr-service` (`:8004`, `checkin_db`)**: Sinh & ký HMAC-SHA256 cho vé QR (`CheckinTicket`), xác thực quét QR và gọi `claim-checkin` sang Booking Service.
7. **`notification-service` (`:8005`, `notification_db`)**: Tiêu thụ sự kiện RabbitMQ gửi email HTML + QR qua Mailpit (mặc định) hoặc Gmail SMTP STARTTLS (tùy chọn allowlist), lưu `NotificationLog`. Nếu chết, đơn đặt sân và thanh toán vẫn thành công, email sẽ được gửi bù khi service sống lại.
8. **`PostgreSQL 16` (`postgres`)**: Chứa 5 database logic tách biệt (`init-multi-db.sql`). Trade-off: dùng 1 instance Postgres tiết kiệm RAM trên máy cá nhân nhưng vẫn giữ ranh giới logic nghiêm ngặt (không JOIN/FK chéo DB).
9. **`Redis 7` (`redis`)**: Giữ slot lock phân tán (`NX PX`) và cache dự báo thời tiết (`weather:v1:*`). Nếu Redis chết: đặt sân vẫn an toàn nhờ fallback sang khóa dòng + unique index PostgreSQL; thời tiết vẫn suy giảm an toàn (`UNAVAILABLE`).
10. **`RabbitMQ 3.13` (`rabbitmq`)**: Broker sự kiện (`pickleball.events` + retry + `pickleball.dlx`). Nếu RabbitMQ tạm tắt: `OutboxEvent` giữ sự kiện trong DB và tự phát bù khi RabbitMQ chạy lại.
11. **`Mailpit` (`mailpit:1025/8025`)**: SMTP server cục bộ bắt mọi email demo. Nếu Mailpit tắt: `notification-service` retry và đưa vào DLQ nếu quá số lần, không làm hỏng giao dịch đặt sân/thanh toán.
12. **`Open-Meteo API` (`https://api.open-meteo.com/v1/forecast`)**: Dịch vụ HTTPS bên ngoài (không nằm trong Docker). Nếu mất mạng/429/timeout: dùng stale cache Redis hoặc trả `UNAVAILABLE` (HTTP 200), **không bao giờ chặn đặt sân**.
13. **`Prometheus` (`:9090`) & `Grafana` (`:3100`)**: Thu thập `/metrics` và hiển thị dashboard. Nếu tắt, nghiệp vụ cốt lõi vẫn chạy bình thường.
14. **`Docker Compose`**: Điều phối mạng (`pkb-net` / `pkb-internal`), healthcheck và volume.

## Câu hỏi giảng viên có thể hỏi
- Nếu Redis hoặc Mailpit hoặc Open-Meteo sập trong lúc demo, hệ thống có sập theo không? (Trả lời: Không, cả 3 đều có cơ chế fallback/degradation độc lập, đã kiểm chứng bằng fault-injection trong `test_b01`, `test_b04`, `test_b05`).

## Tóm tắt ôn tập
5 services + 1 Gateway + 1 SPA + 4 hạ tầng lõi (PG, Redis, RMQ, Mailpit) + 1 API ngoài (Open-Meteo) + 2 công cụ giám sát.
