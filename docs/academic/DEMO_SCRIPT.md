# Kịch bản Trình diễn Hệ thống (Demo Script) — Pickleball SOA Arena

## Lưu ý An toàn Trước Khi Demo
- **Dữ liệu & Stack:** Chạy trên stack `docker-compose.yml` (`http://localhost:8080`, `http://localhost:8025`, `http://localhost:3100`). **Không** tắt/xóa volume `finalprojectsoa_pg_data` giữa chừng.
- **Tiền & Email:** Toàn bộ thanh toán là **MÔ PHỎNG** (`MOCK_DEMO`, `SIMULATED_CASH`); email chỉ vào **Mailpit** (`http://localhost:8025`).
- **Mạng Internet:** Chỉ bước **Open-Meteo** cần Internet; các bước lõi (đặt sân, thanh toán mô phỏng, QR, Mailpit) chạy offline 100%.
- **Fault-Injection (tùy chọn ở bản 15–20 phút):** Chỉ thực hiện trên môi trường cô lập `pkb-test` (`docker-compose.test.yml`), **không** dừng container DB/RMQ của môi trường demo chính nếu không cần thiết.

---

## Tổng quan 3 Phương án Thời lượng
- **Phương án A — Demo Nhanh (~5 phút):** Bước 1, 2, 3, 4, 5, 6, 7, 8, 12.
- **Phương án B — Demo Tiêu chuẩn (~10 phút):** Đầy đủ Bước 1 -> 9 + 11, 12.
- **Phương án C — Demo Kỹ thuật Chuyên sâu (~15–20 phút):** Đầy đủ 12 bước (kèm giải thích Outbox/Inbox, đổi lịch, hoàn tiền/đối soát, Prometheus/Grafana).

---

## Chi tiết 12 Bước Trình diễn

### Bước 1: Giới thiệu & Mục tiêu dự án
- **Route:** `http://localhost:8080/` (`HomePage`)
- **Actor:** Người trình bày | **Thao tác:** Mở trang chủ Premium UI 2.0, giới thiệu 2 chi nhánh, 3 địa điểm, 6 sân.
- **Lời dẫn:** *"Đây là Pickleball SOA Arena — hệ thống đặt sân theo kiến trúc 5 microservices độc lập, giải quyết bài toán chống đặt trùng, thanh toán/hoàn tiền mô phỏng, vé QR ký số, email cục bộ và dự báo thời tiết thực."*
- **Khái niệm SOA:** Service Abstraction & API Gateway.

### Bước 2: Kiến trúc hệ thống
- **Route:** Slide / `docs/diagrams/05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml`
- **Lời dẫn:** *"Mọi request đi qua Nginx Gateway `:8080` tới 5 FastAPI services với 5 PostgreSQL DB tách biệt, Redis khóa slot + cache thời tiết, RabbitMQ truyền sự kiện qua Outbox/Inbox."*
- **Khái niệm SOA:** Database-per-Service, Loose Coupling.

### Bước 3: Đặt sân (Guest / Customer)
- **Route:** `http://localhost:8080/book` | **Actor:** Guest (hoặc Customer đã đăng nhập)
- **Thao tác:** Chọn ngày mai, chọn 1–2 giờ liên tiếp trên một sân `OUTDOOR`.
- **Kết quả mong đợi:** Khung tóm tắt hiển thị giá tự động theo `PricingRule`.
- **Fallback:** Nếu slot đã có người đặt từ trước, chọn giờ khác còn trống.

### Bước 4: Dự báo Thời tiết Thực Open-Meteo *(Cần Internet)*
- **Route:** `http://localhost:8080/book` (`WeatherAdvisoryCard`)
- **Thao tác:** Chỉ vào thẻ `Thời tiết dự kiến` tự động tải từ `https://api.open-meteo.com/v1/forecast` (múi giờ `Asia/Ho_Chi_Minh`, nguồn Open-Meteo). Nếu có mưa >= 60%, chỉ nút gợi ý sân trong nhà còn trống.
- **Lời dẫn:** *"Dữ liệu thời tiết được cache 30 phút trên Redis; nếu mất mạng hoặc Open-Meteo lỗi, thẻ chuyển sang `Không khả dụng` nhưng nút đặt sân vẫn hoạt động bình thường."*
- **Fallback:** Nếu mất Internet, nhấn mạnh tính năng *Graceful Degradation* — tiếp tục đặt sân bình thường.

### Bước 5: Tạo giữ chỗ 15 phút & Thanh toán Mô phỏng
- **Route:** `http://localhost:8080/book` -> `/checkout/{bookingCode}`
- **Thao tác:** Nhập tên/SĐT/email (vd `demo@test.vn`), bấm `Giữ chỗ 15 phút & Thanh toán`. Tại trang Checkout, chỉ rõ 4 bước tiến trình (`01 Giữ chỗ` đang active), thẻ QR thanh toán mô phỏng (VietQR `compact2` minh họa hoặc QR cục bộ, kèm cảnh báo **`Không phát sinh giao dịch tiền thật`**), và bấm **`Giả lập đã thanh toán`** (`POST /api/payments/demo-checkout/{bookingCode}`).
- **Kết quả:** Đơn chuyển `PAID`, 4 bước tiến trình lần lượt hoàn tất kèm dấu tích xanh, tiến trình nhảy sang `Vé QR sẵn sàng`.
- **Khái niệm SOA:** Choreography Saga (`payment.succeeded` -> `booking.confirmed` -> `ticket.issued`).

### Bước 6: Phát hành Vé QR Ký số
- **Route:** `/checkout/{bookingCode}` hoặc `/lookup`
- **Thao tác:** Hiển thị mã QR (`PKB1.<id>.<code>.<hmac>`) và `booking_revision = 1`.
- **Lời dẫn:** *"Vé được checkin-qr-service ký HMAC-SHA256 và gắn version; nếu đổi lịch, vé cũ tự động vô hiệu."*

### Bước 7: Nhận Email Cục bộ trên Mailpit
- **Route:** `http://localhost:8025` (Mailpit Web UI)
- **Thao tác:** Mở email `[Pickleball SOA] Vé QR check-in sân - Mã đơn ...`, cho thấy ảnh QR đính kèm inline.
- **Lời dẫn:** *"notification-service nhận sự kiện ticket.issued qua RabbitMQ và gửi tới Mailpit cục bộ — không gửi email ra ngoài."*

### Bước 8: Nhân viên Quét / Vào sân tại Quầy
- **Route:** `http://localhost:8080/login` -> `/staff/scanner` | **Actor:** Staff (`staff@pickleball.vn` / `Staff@123`)
- **Thao tác:** Tạo nhanh 1 đơn Walk-in cho giờ hiện tại -> thu tiền mặt mô phỏng (`SIMULATED_CASH`) -> trình bày giao diện `/staff/scanner` (lưu ý trạng thái `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED` nếu chưa gắn camera thật; có thể minh họa check-in qua API hoặc camera nếu có sẵn).
- **Khái niệm SOA:** Authoritative Admission Claim (`claim-checkin`) chống quét trùng & khôi phục crash.

### Bước 9: Quản trị Admin (Bảo trì, Hoàn tiền, Đối soát) *(Demo 10–20p)*
- **Route:** `http://localhost:8080/admin` | **Actor:** Admin (`admin@pickleball.vn` / `Admin@123`)
- **Thao tác:** Xem tab Bảo trì sân (chặn trùng đặt chỗ), tab Hoàn tiền (duyệt & thực thi mô phỏng), tab Đối soát (`ReconciliationCase`), tab Nhật ký kiểm toán.

### Bước 10: Minh họa Độ tin cậy Phân tán *(Demo 15–20p, môi trường cô lập `pkb-test`)*
- **Thao tác:** Giải thích hoặc chạy `python tests/test_b05_v_acceptance.py` trên `pkb-test` để chứng minh: stale `v1` payment bị chặn khi đơn đã lên `v2`, và 2 admin không thể dùng trùng 1 khoản hoàn tiền (`[200, 409]`).

### Bước 11: Giám sát Prometheus & Grafana *(Demo 10–20p)*
- **Route:** `http://localhost:9090/targets` và `http://localhost:3100` (`admin`/`admin` -> `Pickleball SOA Overview`).
- **Thao tác:** Chỉ 5 target `UP` và biểu đồ request/booking/weather/Outbox metrics.

### Bước 12: Giới hạn Học thuật & Kết luận
- **Lời dẫn:** Nhắc lại trung thực: thanh toán mô phỏng, Mailpit cục bộ, tọa độ minh họa Open-Meteo, `pip-audit`/`npm audit` advisory đóng băng học thuật, và webcam vật lý là kiểm thử thủ công.


---

## Bổ sung Kịch bản Demo v1.2 (P01–P04)

1. **Google Sign-In (tùy chọn khi `ENABLE_GOOGLE_AUTH=true`):** Mở `/login`, nhấn nút Google Identity, đăng nhập tài khoản Google (chỉ tạo `CUSTOMER`), kiểm tra đặt sân bình thường.
2. **Mailpit (mặc định) / Gmail SMTP (khi bật):** Kiểm tra email xác nhận vé QR tại `http://localhost:8025` (Mailpit) hoặc hộp thư allowlisted (nếu bật `GMAIL_SMTP`).
3. **Gợi ý sân & khung giờ thay thế (`/book`):** Nhấn vào một khung giờ `Đã đặt` / `Giữ 15p` / `Bảo trì`, xem tối đa 5 gợi ý tất định kèm giá thực tế và lý do; nhấn **"Chọn phương án này"** để thấy form cập nhật mà chưa tạo đơn.
4. **Phân tích công suất & tài chính mô phỏng (`/admin` -> Công suất & Tài chính):** Lọc theo ngày/chi nhánh/địa điểm/sân, xem tỷ lệ lấp đầy (có bảo trì & Peak/Off-Peak), tổng thu/hoàn tiền/thu ròng mô phỏng (VND nguyên) và phân loại đối soát tồn đọng.
