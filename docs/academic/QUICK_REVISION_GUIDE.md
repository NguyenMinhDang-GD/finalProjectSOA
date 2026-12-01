# Sổ tay Ôn tập Nhanh Trước Bảo vệ (Quick Revision Guide)

## 1. Tóm tắt 30 giây về Dự án
- **Pickleball SOA Arena:** 5 FastAPI microservices (`auth`, `court-booking`, `payment`, `checkin-qr`, `notification`), Nginx Gateway, 5 database PostgreSQL logic tách biệt, Redis, RabbitMQ (`Outbox` + `Inbox` + `Saga` + `DLQ`), Mailpit SMTP cục bộ, Open-Meteo REST API, Prometheus + Grafana, React + TypeScript Premium UI 2.0.
- **Phạm vi mô phỏng:** Thanh toán (`MOCK_DEMO` / `SIMULATED_CASH`) và hoàn tiền là **mô phỏng**; email chỉ gửi vào **Mailpit**.

## 2. Trách nhiệm 5 Service & 5 Database
- `auth-service` (`:8001`, `auth_db`): `users`, `bcrypt`, JWT `HS256`, RBAC, `/internal/users/{id}/status`.
- `court-booking-service` (`:8002`, `booking_db` + Redis): Sân/giá, giữ chỗ 15p, đổi lịch (`booking_revision`), bảo trì, `claim-checkin`, Open-Meteo weather.
- `payment-service` (`:8003`, `payment_db`): Thanh toán mô phỏng, thu tiền quầy, `PaymentAttempt`, `ReconciliationCase`, `RefundTransaction`.
- `checkin-qr-service` (`:8004`, `checkin_db`): Vé QR `HMAC-SHA256`, `CancelledBooking`, quét check-in.
- `notification-service` (`:8005`, `notification_db`): Gửi email HTML + QR qua Mailpit `:1025`, `NotificationLog`.

## 3. Quy tắc Nghiệp vụ & Cơ chế Tin cậy Cốt lõi
- **Chống Double-Booking 3 lớp:** Redis lock (`NX PX` + Lua token) -> PG `SELECT FOR UPDATE` -> PG Partial Unique Index `uq_active_court_slot`. Redis sập vẫn an toàn nhờ PostgreSQL.
- **Chống Dual-Write:** `OutboxEvent` ghi cùng transaction DB -> Worker publish kèm Publisher Confirm; Consumer dùng `claim_inbox_event` (`InboxEvent`) trong cùng transaction DB.
- **Chính sách hủy:** `>=24h` (100%), `2h–24h` (50%), `<2h` (0%), `ADMIN_EXCEPTION`. Đơn đã `ADMITTED` không được hủy/đổi lịch.
- **3 Lỗi HIGH đã sửa ở B05:**
  1. `B05-DEF-01`: Sửa `precipitation_probability` & `precipitation` cùng lấy mẫu `(hr+1):00` theo chuẩn Open-Meteo preceding-hour (không fallback về `hr:00`).
  2. `B05-DEF-02`: Gắn `booking_revision` vào `payment.succeeded`, chặn xác nhận đơn đã lên `v2` nếu sự kiện cũ/thiếu revision -> đẩy sang `PaymentCompensation`.
  3. `B05-DEF-03`: Khóa `PaymentTransaction FOR UPDATE` trước khi khóa `ReconciliationCase` và trừ `already_allocated`, chặn 2 admin dùng chung 1 khoản hoàn tiền (`[200, 409]`).

## 4. Top 10 Câu hỏi Chắc chắn Phải Thuộc
1. Vì sao đây là SOA chứ không phải 5 API rời rạc? -> Contract, Loose Coupling, DB-per-Service, Outbox/Inbox/Saga, Gateway.
2. Redis sập thì sao? -> Fallback sang `SELECT FOR UPDATE` + `uq_active_court_slot` trên PostgreSQL.
3. RabbitMQ sập thì sao? -> `OutboxEvent` giữ trong DB, tự phát bù khi RabbitMQ lên lại.
4. Open-Meteo sập thì sao? -> Trả `STALE` hoặc `UNAVAILABLE` (HTTP 200), không bao giờ chặn đặt sân.
5. Thanh toán xong mà booking confirmation lỗi thì sao? -> `booking.confirmation_failed` -> `PaymentCompensation` + `ReconciliationCase`.
6. Tại sao cần `Outbox` & `Inbox`? -> Giải quyết Dual-Write & trùng lặp at-least-once.
7. Hệ thống có đảm bảo exactly-once không? -> Không; đảm bảo at-least-once + idempotent DB effects (SMTP vẫn có cửa sổ trùng khi crash).
8. Đổi lịch xong vé QR cũ dùng được không? -> Không, `booking_revision` tăng làm vé cũ bị từ chối ở `claim-checkin`.
9. Tại sao dùng Mailpit thay vì Gmail/Brevo? -> Cô lập môi trường học thuật, không cần đăng ký dịch vụ trả phí/API key ngoài.
10. Giới hạn lớn nhất của đồ án là gì? -> Tiền mô phỏng, Mailpit cục bộ, tọa độ minh họa, single-replica, chưa TLS ngoài, webcam chưa test vật lý.

## 5. Thứ tự Ôn tập Đề xuất (90 phút)
- `0–20p`: Đọc `CH01`, `CH02`, `CH03`, `CH06`.
- `20–50p`: Đọc `CH09`, `CH10`, `CH11`, `CH14`, `CH17`.
- `50–90p`: Lướt `DEMO_SCRIPT.md` và ôn `DEFENSE_QUESTION_BANK.md`.


---

## Ôn tập nhanh v1.2 (P01–P04)
- **Giờ vận hành chuẩn:** `05:00–22:00` (`17` khung giờ/ngày, `Asia/Ho_Chi_Minh`), đặt tối đa `1–6` giờ liên tiếp.
- **CSDL v1.2:** Chỉ `auth_db` thay đổi ở P01 (`users.auth_provider`, `users.google_sub`, `password_hash` nullable + `google_auth_nonces`); 4 DB còn lại giữ nguyên hoàn toàn ở P02–P04.
- **Official ERD:** Duy nhất `ERD_CONCEPTUAL` trong báo cáo (`REPORT_ERD_COUNT = 1`).
- **Tài chính mô phỏng:** Tổng hợp mức biên lai `PaymentAttempt` trừ `RefundTransaction(SUCCEEDED)`; thu ròng mô phỏng không phải lợi nhuận kế toán.
