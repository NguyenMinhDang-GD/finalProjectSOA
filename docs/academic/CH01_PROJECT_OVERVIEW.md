# Chương 01 — Tổng quan Dự án (Project Overview)

## Mục tiêu học tập
- Trình bày rõ bài toán thực tế, mục tiêu nghiệp vụ, 4 tác nhân và ranh giới phạm vi của **Pickleball SOA Arena**.
- Phân biệt rõ phiên bản gốc (`main` v1.0), bản hoàn thiện học thuật v1.1 (`upgrade/soa-complete`) và bản phát hành v1.2 (`upgrade/soa-v1.2`).

## Giải thích cơ bản
**Pickleball SOA Arena** là hệ thống web đặt sân Pickleball đa chi nhánh được thiết kế theo kiến trúc hướng dịch vụ với **5 microservices độc lập**. Người dùng có thể tra cứu lịch trống, xem dự báo thời tiết, nhận gợi ý sân/khung giờ thay thế, đặt giữ chỗ, thanh toán mô phỏng, nhận vé QR qua email (Mailpit mặc định hoặc Gmail SMTP tùy chọn) và check-in tại sân.

## Triển khai thực tế trong dự án
- **Các tác nhân (Actors):**
  1. `Guest`: Không cần đăng nhập; xem sân, xem thời tiết, xem gợi ý thay thế, đặt sân (nhận `X-Guest-Token`), thanh toán mô phỏng, tra cứu vé, đổi lịch/hủy đơn hợp lệ.
  2. `Customer` (`CUSTOMER`): Đăng ký/đăng nhập JWT cục bộ hoặc Google Identity Services (OIDC, `CUSTOMER` only), quản lý `/my-bookings`.
  3. `Staff` (`STAFF`): Quét QR check-in (`/staff/scanner`), tạo đơn walk-in, thu tiền mặt mô phỏng (`SIMULATED_CASH`), đánh dấu `NO_SHOW` / `COMPLETED`.
  4. `Admin` (`ADMIN`): Quản trị chi nhánh/sân/giá/người dùng, lập/hủy bảo trì sân, xử lý hoàn tiền & đối soát, xem phân tích công suất & tài chính mô phỏng, nhật ký kiểm toán (`/admin`).
- **Quy tắc nghiệp vụ cốt lõi:**
  - Giờ hoạt động `05:00–22:00` (17 khung giờ/ngày), đặt liên tiếp `1–6` giờ, chặn giờ quá khứ theo múi giờ `Asia/Ho_Chi_Minh`.
  - Giữ chỗ `PENDING_PAYMENT` tối đa 15 phút (`booking_hold_minutes = 15`).
  - Chính sách hủy hoàn tiền: `>= 24h` (`FULL_24H` 100%), `2h–24h` (`PARTIAL_2H_24H` 50%), `< 2h` (`NON_REFUNDABLE_LT_2H` 0%), ngoại lệ `ADMIN_EXCEPTION`.
  - Đổi lịch khách hàng bị chặn trong vòng 2 giờ trước giờ chơi (`reschedule_cutoff_hours = 2`), đơn `PAID` chỉ đổi sang khung giờ cùng tổng tiền.
- **So sánh Bản gốc v1.0 vs Nâng cấp v1.1 (`upgrade/soa-complete`) vs v1.2 (`upgrade/soa-v1.2`):**
  - Bản `v1.1` bổ sung: Outbox/Inbox, khóa Redis có token sở hữu + `X-Guest-Token`, thanh toán/hoàn tiền/đối soát mô phỏng, đổi lịch/walk-in/bảo trì/no-show/complete, và thời tiết Open-Meteo.
  - Bản `v1.2` (`upgrade/soa-v1.2`) bổ sung: Google Identity Services OIDC (`CUSTOMER` only, `google_auth_nonces`), chế độ Gmail SMTP tùy chọn có allowlist (giữ Mailpit mặc định), phân tích công suất sử dụng sân (`05:00–22:00`), gợi ý sân/khung giờ thay thế tất định, và tổng hợp tài chính mô phỏng mức `PaymentAttempt`.

## Tham chiếu mã nguồn
- `frontend/src/App.tsx`, `services/court-booking-service/app/services/booking_service.py`, `services/court-booking-service/app/services/operations_service.py`, `services/payment-service/app/services/payment_service.py`.

## Ví dụ thực tế
Khách đặt 2 giờ sân ngoài trời (`16:00–18:00`) ngày mai -> thấy cảnh báo mưa 73% từ Open-Meteo -> có thể chuyển sang sân trong nhà VIP hoặc vẫn đặt sân ngoài trời -> thanh toán mô phỏng -> nhận email vé QR trên Mailpit (`http://localhost:8025`).

## Hiểu lầm phổ biến
- *Nhầm lẫn:* Hệ thống kết nối ngân hàng VietQR/MoMo thật. *Sự thật:* Toàn bộ thanh toán/hoàn tiền/thu tiền mặt là **mô phỏng**; email mặc định gửi vào **Mailpit** cục bộ (`NOTIFICATION_MODE=MAILPIT`) và chỉ gửi Gmail khi bật tường minh `NOTIFICATION_MODE=GMAIL_SMTP` + `ALLOWED_EXTERNAL_RECIPIENTS`.

## Câu hỏi giảng viên có thể hỏi
- Điểm khác biệt lớn nhất giữa bản gốc và bản nâng cao v1.2 là gì? (Trả lời: Cơ chế tin cậy phân tán Outbox/Inbox/Saga, bảo mật guest token & Google OIDC, vòng đời tài chính/vận hành hoàn chỉnh, tích hợp Open-Meteo, gợi ý thay thế tất định và phân tích công suất/tài chính).

## Tóm tắt ôn tập
5 microservices, 4 actors, Premium UI 2.0, thanh toán mô phỏng, Google OIDC tùy chọn, Mailpit mặc định / Gmail SMTP tùy chọn, Open-Meteo, phân tích vận hành & gợi ý thay thế.
