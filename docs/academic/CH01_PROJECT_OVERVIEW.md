# Chương 01 — Tổng quan Dự án (Project Overview)

## Mục tiêu học tập
- Trình bày rõ bài toán thực tế, mục tiêu nghiệp vụ, 4 tác nhân và ranh giới phạm vi của **Pickleball SOA Arena**.
- Phân biệt rõ phiên bản gốc (`main`) và phiên bản nâng cao (`upgrade/soa-complete`).

## Giải thích cơ bản
**Pickleball SOA Arena** là hệ thống web đặt sân Pickleball đa chi nhánh (2 chi nhánh, 3 địa điểm, 6 sân trong nhà/ngoài trời) được thiết kế theo kiến trúc hướng dịch vụ với **5 microservices độc lập**. Người dùng có thể tra cứu lịch trống, xem dự báo thời tiết, đặt giữ chỗ, thanh toán mô phỏng, nhận vé QR qua email cục bộ và check-in tại sân.

## Triển khai thực tế trong dự án
- **Các tác nhân (Actors):**
  1. `Guest`: Không cần đăng nhập; xem sân, xem thời tiết, đặt sân (nhận `X-Guest-Token`), thanh toán mô phỏng, tra cứu vé, đổi lịch/hủy đơn hợp lệ.
  2. `Customer` (`CUSTOMER`): Đăng ký/đăng nhập JWT, quản lý `/my-bookings`.
  3. `Staff` (`STAFF`): Quét QR check-in (`/staff/scanner`), tạo đơn walk-in, thu tiền mặt mô phỏng (`SIMULATED_CASH`), đánh dấu `NO_SHOW` / `COMPLETED`.
  4. `Admin` (`ADMIN`): Quản trị chi nhánh/sân/giá/người dùng, lập/hủy bảo trì sân, xử lý hoàn tiền & đối soát, xem nhật ký kiểm toán (`/admin`).
- **Quy tắc nghiệp vụ cốt lõi:**
  - Giờ hoạt động `05:00–23:00`, đặt liên tiếp `1–6` giờ, chặn giờ quá khứ theo múi giờ `Asia/Ho_Chi_Minh`.
  - Giữ chỗ `PENDING_PAYMENT` tối đa 15 phút (`booking_hold_minutes = 15`).
  - Chính sách hủy hoàn tiền: `>= 24h` (`FULL_24H` 100%), `2h–24h` (`PARTIAL_2H_24H` 50%), `< 2h` (`NON_REFUNDABLE_LT_2H` 0%), ngoại lệ `ADMIN_EXCEPTION`.
  - Đổi lịch khách hàng bị chặn trong vòng 2 giờ trước giờ chơi (`reschedule_cutoff_hours = 2`), đơn `PAID` chỉ đổi sang khung giờ cùng tổng tiền.
- **So sánh Bản gốc (`main`) vs Bản nâng cao (`upgrade/soa-complete`):**
  - Bản `main` có 5 service cơ bản + Premium UI 2.0.
  - Bản `upgrade/soa-complete` bổ sung: Transactional Outbox & Durable Inbox (P01), khóa Redis có token sở hữu + `X-Guest-Token` SHA-256 + `pkb-internal` prod-like (B01), thanh toán/hoàn tiền/đối soát mô phỏng nâng cao (B02), đổi lịch/walk-in/bảo trì/no-show/complete (B03), thời tiết Open-Meteo thực tế (B04), và kiểm thử nhất quán phân tán & sửa 3 lỗi HIGH (B05).

## Tham chiếu mã nguồn
- `frontend/src/App.tsx`, `services/court-booking-service/app/services/booking_service.py`, `services/court-booking-service/app/services/operations_service.py`, `services/payment-service/app/services/payment_service.py`.

## Ví dụ thực tế
Khách đặt 2 giờ sân ngoài trời (`16:00–18:00`) ngày mai -> thấy cảnh báo mưa 73% từ Open-Meteo -> có thể chuyển sang sân trong nhà VIP hoặc vẫn đặt sân ngoài trời -> thanh toán mô phỏng -> nhận email vé QR trên Mailpit (`http://localhost:8025`).

## Hiểu lầm phổ biến
- *Nhầm lẫn:* Hệ thống kết nối ngân hàng VietQR/MoMo thật hoặc gửi Gmail thật. *Sự thật:* Toàn bộ thanh toán/hoàn tiền/thu tiền mặt là **mô phỏng**; email chỉ gửi vào **Mailpit** cục bộ.

## Câu hỏi giảng viên có thể hỏi
- Điểm khác biệt lớn nhất giữa bản gốc và bản nâng cao là gì? (Trả lời: Cơ chế tin cậy phân tán Outbox/Inbox/Saga, bảo mật guest token & internal key, vòng đời tài chính/vận hành hoàn chỉnh, và tích hợp Open-Meteo không chặn đặt sân).

## Tóm tắt ôn tập
5 microservices, 4 actors, Premium UI 2.0, thanh toán mô phỏng, Mailpit cục bộ, Open-Meteo advisory-only.
