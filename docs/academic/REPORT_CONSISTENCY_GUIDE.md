# Quy chuẩn Nhất quán Báo cáo Học thuật (Report Consistency Guide)

Tài liệu này đảm bảo **không có sự mâu thuẫn** giữa báo cáo Word/PDF của nhóm và mã nguồn thực tế trên `upgrade/soa-complete`.

## 1. Thuật ngữ Chuẩn hóa
- **Tên hệ thống:** Pickleball SOA Arena.
- **5 Microservices:** `auth-service`, `court-booking-service`, `payment-service`, `checkin-qr-service`, `notification-service`.
- **5 Database logic:** `auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db` (trên 1 PostgreSQL 16 instance, **không** có FK vật lý chéo DB).
- **Cơ chế thanh toán:** Thanh toán & hoàn tiền **mô phỏng** (`SIMULATED_GATEWAY` / `MOCK_DEMO` và `SIMULATED_COUNTER` / `SIMULATED_CASH`).
- **Thông báo email:** SMTP cục bộ qua **Mailpit** (`mailpit:1025`, Web UI `:8025`).
- **Thời tiết:** External REST API **Open-Meteo** (`https://api.open-meteo.com/v1/forecast`, `Asia/Ho_Chi_Minh`, dữ liệu tham khảo không chặn đặt sân, tọa độ minh họa học thuật).
- **Kho sơ đồ:** 16 file PlantUML, **41 diagram blocks** (`READY_TO_DRAW`, `POSTGRESQL_SCHEMA_CHANGED = NO` từ B03 -> B05).

## 2. Những Tuyên bố TUYỆT ĐỐI KHÔNG ĐƯỢC VIẾT trong Báo cáo
- ❌ *"Hệ thống tích hợp thanh toán thật qua VietQR / MoMo / Stripe / payOS."* -> **Sai.** Chỉ là mô phỏng.
- ❌ *"Hệ thống gửi email xác nhận tới Gmail thật của khách hàng qua Brevo / Gmail SMTP."* -> **Sai.** Chỉ gửi vào Mailpit cục bộ.
- ❌ *"RabbitMQ và hệ thống đảm bảo giao nhận exactly-once (chính xác một lần)."* -> **Sai.** Chỉ đảm bảo **at-least-once delivery** + **idempotent business effects**; SMTP/DB còn cửa sổ crash có thể trùng email cục bộ.
- ❌ *"Đã kiểm thử nâng cấp dữ liệu từ mọi phiên bản lịch sử B00 đến B05."* -> **Sai.** Đã chứng minh schema bất biến B03->B05 và restart idempotency 5 DB, nhưng chưa chạy dump/restore từ B00.
- ❌ *"Hệ thống không có bất kỳ lỗ hổng bảo mật nào (vulnerability-free)."* -> **Sai.** `npm audit` và `pip-audit 2.10.1` vẫn ghi nhận các advisory trên `react-router-dom 6.30.6`, `pyjwt 2.10.1`, `starlette 0.41.3`, `pillow 11.0.0`.
- ❌ *"Hệ thống sẵn sàng triển khai thương mại (production-ready)."* -> **Sai.** Đây là đồ án học thuật, chưa có TLS termination ngoài, chưa multi-node HA, và dùng thanh toán mô phỏng.
- ❌ *"Đã kiểm thử quét mã QR thành công bằng webcam vật lý."* -> **Sai** (trừ khi chủ sở hữu tự chạy checklist và bổ sung bằng chứng). Trạng thái hiện tại: `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED`.


---

## Quy chuẩn Nhất quán Báo cáo v1.2 (P05)
- **KHÔNG** viết rằng email luôn chỉ gửi cục bộ qua Mailpit — nêu rõ `MAILPIT` là mặc định, `GMAIL_SMTP` là tùy chọn có `STARTTLS` và allowlist.
- **KHÔNG** gọi thuật toán gợi ý thay thế là AI hay Machine Learning — gọi đúng là **thuật toán xếp hạng tất định 8 tầng (deterministic heuristic)**, chỉ mang tính tham khảo (`is_advisory_only=true`).
- **KHÔNG** mô tả `admitted_scheduled_hours` là thời gian chơi thực đo, và **KHÔNG** mô tả `net_collected_vnd` là lợi nhuận kế toán (đây là dòng tiền thu ròng **mô phỏng**).
- **KHÔNG** đưa quá 1 Distributed ERD vào Chương 3 — chỉ dùng `ERD_CONCEPTUAL`.
- **Giờ vận hành:** Luôn ghi thống nhất `05:00–22:00` (17 khung giờ/ngày), không ghi `05:00–23:00`.
