# Pickleball SOA Arena — Hệ thống Đặt sân & Vận hành Sân Pickleball theo Kiến trúc Hướng dịch vụ (SOA / Microservices)

> **Release v1.2** — Nền tảng đặt sân Pickleball đa chi nhánh theo kiến trúc **SOA / Microservices** (5 dịch vụ FastAPI độc lập, Nginx API Gateway, PostgreSQL 16 Database-per-Service, Redis 7, RabbitMQ 3.13), hỗ trợ kiểm soát đồng thời đặt chỗ, thanh toán & hoàn tiền **mô phỏng**, vé QR ký **HMAC-SHA256**, đăng nhập **Google Identity (OIDC)** tùy chọn, thông báo **Mailpit / Gmail SMTP** tùy chọn, dự báo thời tiết **Open-Meteo**, phân tích công suất & tài chính mô phỏng, và gợi ý sân/khung giờ thay thế.

---

## 1. Mục tiêu nghiệp vụ & Các tác nhân (Actors)

- **Guest (Khách vãng lai):** Xem chi nhánh/sân/giá, xem dự báo thời tiết Open-Meteo, nhận gợi ý sân/khung giờ thay thế khi khung giờ mong muốn không khả dụng, đặt sân nhanh không cần tài khoản (nhận `X-Guest-Token`), thanh toán mô phỏng, tra cứu vé QR, đổi lịch hoặc hủy đơn hợp lệ.
- **Customer (Khách hàng đăng ký):** Đăng ký tài khoản (`CUSTOMER`) hoặc đăng nhập cục bộ (JWT) / **Google Identity (OIDC)** (khi bật), quản lý lịch sử đơn (`/my-bookings`), đặt sân, thanh toán mô phỏng, đổi lịch, hủy & theo dõi hoàn tiền.
- **Staff (Nhân viên quầy):** Đăng nhập cục bộ, quét vé QR check-in (`/staff/scanner`), tạo đơn tại quầy (walk-in), thu tiền mặt mô phỏng (`SIMULATED_CASH`), đánh dấu `NO_SHOW`, hoàn tất đơn (`COMPLETED`).
- **Admin (Quản trị viên):** Đăng nhập cục bộ, quản lý chi nhánh/địa điểm/sân/bảng giá/tài khoản; lập/hủy lịch bảo trì sân; duyệt/từ chối/thực thi hoàn tiền mô phỏng; xử lý hồ sơ đối soát; xem phân tích công suất sử dụng sân & tổng hợp tài chính mô phỏng, nhật ký kiểm toán & email (`/admin`).

---

## 2. Chức năng chính & Phạm vi mô phỏng

- **Đặt sân & Chống đặt trùng (`05:00–22:00`, 17 khung giờ/ngày, múi giờ `Asia/Ho_Chi_Minh`):** Khóa phân tán Redis có token sở hữu (`NX PX` + Lua compare-and-delete) kết hợp khóa dòng PostgreSQL (`SELECT ... FOR UPDATE`) và chỉ mục duy nhất bán phần `uq_active_court_slot`. Worker tự động nhả đơn quá hạn thanh toán 15 phút.
- **Gợi ý sân & khung giờ thay thế (`GET /api/bookings/recommendations`):** Thuật toán xếp hạng tất định 8 tầng (không dùng AI/ML, hoàn toàn mang tính tham khảo `is_advisory_only=true`, không tự giữ chỗ), trả về tối đa 5 phương án khả dụng cùng thời lượng và giá niêm yết thực tế trên `BookingPage`.
- **Phân tích vận hành & tài chính mô phỏng (Admin):**
  - `GET /api/bookings/admin/utilization`: Công suất khả dụng sau khi trừ bảo trì không trùng lặp, tỷ lệ lấp đầy xác nhận, tách riêng giữ chỗ chờ thanh toán, `NO_SHOW`, giờ đặt của đơn đã `ADMITTED`, phân tích giờ cao điểm/thường và chi tiết theo sân/ngày/địa điểm (tối đa 31 ngày/truy vấn).
  - `GET /api/payments/admin/financial-summary`: Tổng hợp dòng tiền mô phỏng (số nguyên VND) từ `PaymentAttempt` hợp lệ và `RefundTransaction` đã `SUCCEEDED`, thu ròng mô phỏng (không phải lợi nhuận kế toán), và thống kê hồ sơ đối soát chưa xử lý (`OPEN` / `IN_REVIEW`).
- **Thanh toán, Đối soát & Hoàn tiền MÔ PHỎNG:** Sử dụng `SIMULATED_GATEWAY` (`MOCK_DEMO`) và `SIMULATED_COUNTER` (`SIMULATED_CASH`). Hỗ trợ Customer/Guest thực hiện thanh toán giả lập qua `POST /api/payments/demo-checkout/{booking_code}` (chỉ bật ở `MOCK_DEMO` non-prod). Mặc định hiển thị mã QR mô phỏng SVG cục bộ (`ENABLE_VIETQR_DEMO_IMAGE=false`, payload văn bản phi tài chính); có thể bật `ENABLE_VIETQR_DEMO_IMAGE=true` với `VIETQR_BANK_BIN`/`VIETQR_ACCOUNT_NO`/`VIETQR_ACCOUNT_NAME` để hiển thị ảnh VietQR `compact2.png` minh họa (kèm fallback SVG tự động khi ngoại tuyến). **Cảnh báo: Không chuyển tiền thật vào mã VietQR minh họa; hệ thống không kết nối ngân hàng và không thực hiện giao dịch tiền thật.**
- **Vé Check-in QR ký HMAC-SHA256:** `checkin-qr-service` ký payload vé bằng `QR_HMAC_SECRET` (`HMAC-SHA256`, không dùng chữ ký số khóa công khai PKI), đồng bộ `booking_revision` khi đổi lịch và kiểm soát vào sân nguyên tử (`claim-checkin`).
- **Thông báo Email (Mailpit mặc định / Gmail SMTP tùy chọn):** Mặc định `NOTIFICATION_MODE=MAILPIT` gửi tới Mailpit cục bộ (`http://localhost:8025`). Khi bật `NOTIFICATION_MODE=GMAIL_SMTP` (`ENABLE_EXTERNAL_EMAIL=true`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, App Password và `ALLOWED_EXTERNAL_RECIPIENTS`), chỉ gửi tới các địa chỉ nằm trong allowlist.
- **Google Identity (tùy chọn):** Mặc định `ENABLE_GOOGLE_AUTH=false`. Khi bật (`ENABLE_GOOGLE_AUTH=true`, `GOOGLE_CLIENT_ID`, `VITE_GOOGLE_CLIENT_ID`), khách hàng có thể đăng ký/đăng nhập bằng Google OIDC ID Token (xác thực server-side + nonce dùng 1 lần, chỉ cấp quyền `CUSTOMER`, không tự liên kết tài khoản mật khẩu sẵn có).
- **Dự báo thời tiết Open-Meteo:** `court-booking-service` gọi `https://api.open-meteo.com/v1/forecast` (`Asia/Ho_Chi_Minh`, không cần API key, không gửi dữ liệu cá nhân), cache trên Redis (`weather:v1:*`), gợi ý sân trong nhà khi xác suất mưa cao (mang tính tham khảo, không chặn đặt sân).

---

## 3. Kiến trúc 5 Microservices & Hạ tầng

| Thành phần | Cổng (Dev) | Database / Lưu trữ | Trách nhiệm chính |
|---|---:|---|---|
| `api-gateway` (Nginx) | `8080` | — | Reverse proxy duy nhất, rate limit, chặn `/internal/*` từ ngoài |
| `web-frontend` | nội bộ `80` | — | Giao diện React 18 + TypeScript + Vite + Tailwind CSS |
| `auth-service` | `8001` | `auth_db` | Đăng ký/đăng nhập cục bộ & Google OIDC, `bcrypt`, JWT, RBAC |
| `court-booking-service` | `8002` | `booking_db` + Redis | Sân/giá, giữ chỗ, đổi lịch, bảo trì, thời tiết, công suất & gợi ý thay thế |
| `payment-service` | `8003` | `payment_db` | Thanh toán mô phỏng, thu tiền quầy, đối soát, hoàn tiền, tổng hợp tài chính |
| `checkin-qr-service` | `8004` | `checkin_db` | Ký HMAC-SHA256 & phát hành vé QR, quét check-in, thu hồi theo revision |
| `notification-service` | `8005` | `notification_db` | Consumer sự kiện gửi email HTML + QR qua Mailpit hoặc Gmail SMTP |

Hạ tầng đi kèm: **PostgreSQL 16** (5 database logic độc lập), **Redis 7**, **RabbitMQ 3.13** (`pickleball.events` + retry + `pickleball.dlx`), **Mailpit**, **Prometheus**, **Grafana**.

---

## 4. Cấu trúc thư mục chính

```text
finalProjectSOA/
├── docker-compose.yml              # Cấu hình Development (mở cổng debug + Prometheus/Grafana)
├── docker-compose.prod.yml         # Cấu hình Production-like cô lập mạng (pkb-internal)
├── docker-compose.test.yml         # Môi trường kiểm thử cô lập (pkb-test, cổng 18080)
├── .env.example                    # Biến môi trường mẫu (an toàn mặc định)
├── infra/                          # Nginx gateway, init-multi-db.sql, Prometheus, Grafana
├── services/                       # 5 microservices FastAPI độc lập
├── frontend/                       # React + TypeScript + Vite SPA
├── tests/                          # Bộ kiểm thử B01–B05, P01, P02, P03
└── scripts/                        # Script kiểm thử tự động (verify-b01..b05.ps1, verify-p01.ps1)
```

---

## 5. Cài đặt & Khởi chạy trên Windows PowerShell

### Yêu cầu tiên quyết
- **Docker Desktop** (Docker Engine + Docker Compose v2) đang chạy.
- **Git**, **Python 3.11+** (kèm `httpx`: `pip install httpx` để chạy test), **Node.js 20+**.
- Dung lượng trống ổ `C:` khuyến nghị tối thiểu **5–10 GB**.

### Cài đặt mới từ bản clone sạch (Fresh Installation)
```powershell
git clone https://github.com/NguyenMinhDang-GD/finalProjectSOA.git
cd finalProjectSOA
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
```

### Cập nhật bản cài đặt sẵn có (Existing Installation — giữ nguyên `.env` và dữ liệu)
**Không** ghi đè tệp `.env` hiện có của bạn. Chỉ đồng bộ mã nguồn và build lại các dịch vụ:
```powershell
git pull
docker compose up -d --build
```

### Build Frontend độc lập trên máy mới (Host Build)
```powershell
cd frontend
npm ci
npm run build
cd ..
```

### Khởi chạy chế độ Production-like cô lập mạng (`pkb-internal`)
*(Lưu ý: cấu hình học thuật chưa kèm TLS termination HTTPS ở Nginx ngoài; cần đặt sau reverse proxy HTTPS nếu triển khai thực tế).*
Cung cấp các secret mạnh trong môi trường (`APP_ENV=production`, `POSTGRES_PASSWORD`, `JWT_SECRET` >= 24 ký tự, `INTERNAL_API_KEY`, `WEBHOOK_SECRET`, `QR_HMAC_SECRET`), sau đó chạy:
```powershell
docker compose -f docker-compose.prod.yml up -d --build
```

### URL & Cổng truy cập (Development)
| Giao diện / Dịch vụ | URL | Ghi chú |
|---|---|---|
| **Web App (Frontend qua Gateway)** | `http://localhost:8080` | Đặt sân, tra cứu, `/staff/scanner`, `/admin` |
| **Mailpit Web UI** | `http://localhost:8025` | Xem email khi `NOTIFICATION_MODE=MAILPIT` |
| **Grafana** | `http://localhost:3100` | User/Pass mặc định dev: `admin` / `admin` |
| **Prometheus** | `http://localhost:9090/targets` | Kiểm tra scrape `/metrics` |
| **RabbitMQ Management** | `http://localhost:15672` | User/Pass mặc định dev: `guest` / `guest` |
| **Swagger OpenAPI (Dev only)** | `http://localhost:8080/api/{auth,bookings,payments,checkin,notifications}/docs` | Tắt (`404`) khi `APP_ENV=production` |

### Tài khoản Demo mặc định (CHỈ dùng ở Development)
- **Admin:** `admin@pickleball.vn` / `Admin@123`
- **Staff:** `staff@pickleball.vn` / `Staff@123`
- **Customer:** Đăng ký mới qua `/register` hoặc dùng Google Sign-In (khi bật).
> **Cảnh báo bảo mật:** Các tài khoản mặc định và cổng debug (`5432`, `6379`, `8001–8005`, `15672`) chỉ dành cho môi trường phát triển cục bộ, không dùng cho vận hành công khai.

### Dừng an toàn (Bảo toàn dữ liệu)
```powershell
docker compose down
```
> **Cảnh báo:** Không chạy `docker compose down -v` hoặc `docker volume prune -a` nếu muốn giữ nguyên dữ liệu đặt sân và thanh toán trong PostgreSQL.

---

## 6. Cấu hình các tích hợp tùy chọn

1. **Google Identity (OIDC):**
   - Mặc định tắt: `ENABLE_GOOGLE_AUTH=false`.
   - Khi bật: đặt `ENABLE_GOOGLE_AUTH=true`, `GOOGLE_CLIENT_ID=<your-client-id>`, `VITE_GOOGLE_CLIENT_ID=<your-client-id>` trong `.env` và **rebuild** `auth-service` + `web-frontend` (`VITE_GOOGLE_CLIENT_ID` được nhúng lúc build Vite).
   - Trên Google Cloud Console -> OAuth 2.0 Client ID (Web application), khai báo **Authorized JavaScript origins**: `http://localhost:8080`, `http://localhost`, và `http://localhost:5173` (nếu chạy Vite dev server).
2. **Gmail SMTP (gửi email thật có kiểm soát) vs Mailpit (mặc định):**
   - Mặc định: `NOTIFICATION_MODE=MAILPIT`, `ENABLE_EXTERNAL_EMAIL=false`, `SMTP_HOST=mailpit`, `SMTP_PORT=1025`.
   - Khi bật Gmail SMTP: đặt `NOTIFICATION_MODE=GMAIL_SMTP`, `ENABLE_EXTERNAL_EMAIL=true`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USER=<your_email@gmail.com>`, `SMTP_PASSWORD=<16_char_app_password>`, `SMTP_FROM=<your_email@gmail.com>`, và bắt buộc khai báo `ALLOWED_EXTERNAL_RECIPIENTS=<comma-separated-emails>`.
   - **Lưu ý khi chuyển đổi giữa `MAILPIT` và `GMAIL_SMTP`:** Hãy chờ hàng đợi RabbitMQ (`notification-service` / outbox) xử lý xong các email tồn đọng trước khi đổi chế độ và khởi động lại `notification-service` để tránh thông báo cũ gửi nhầm kênh.
3. **VietQR Quick Link minh họa:**
   - Mặc định tắt: `ENABLE_VIETQR_DEMO_IMAGE=false` (dùng QR mô phỏng SVG cục bộ).
   - Khi bật: đặt `ENABLE_VIETQR_DEMO_IMAGE=true` cùng `VIETQR_BANK_BIN`, `VIETQR_ACCOUNT_NO`, `VIETQR_ACCOUNT_NAME`.

---

## 7. Kiểm thử tự động (Môi trường cô lập `pkb-test`)

Khởi tạo môi trường kiểm thử cô lập (cổng `18080`, luôn ghim `NOTIFICATION_MODE=MAILPIT`, không chạm dữ liệu dev):
```powershell
$env:ENABLE_GOOGLE_AUTH="false"; $env:GOOGLE_CLIENT_ID=""
docker compose -p pkb-test -f docker-compose.test.yml down -v
docker compose -p pkb-test -f docker-compose.test.yml up -d --build
```
Sau khi các container healthy, chạy kiểm thử:
```powershell
docker compose config --quiet
docker compose -f docker-compose.test.yml config --quiet
docker compose -f docker-compose.prod.yml config --quiet
git diff --check

python tests/test_p01_google_auth.py
python tests/test_p02_gmail_notifications.py
python tests/test_p03_analytics_recommendations.py
python tests/test_p01_reliability.py
python tests/test_b01_concurrency_security.py
python tests/test_b02_financial_lifecycle.py
python tests/test_b02_v_acceptance.py
python tests/test_b03_business_operations.py
python tests/test_b03_v_acceptance.py
python tests/test_b04_weather_integration.py
python tests/test_b05_verification.py
python tests/test_b05_v_acceptance.py
```

---

## 8. Giới hạn đã ghi nhận

- Thanh toán, thu tiền quầy và hoàn tiền hoàn toàn là **mô phỏng**; hệ thống không kết nối ngân hàng hay cổng thanh toán thật.
- Tọa độ Open-Meteo là tọa độ minh họa tại TP.HCM và chỉ mang tính tham khảo.
- Phân tích công suất lịch sử sử dụng cấu hình `Court.status` và `PricingRule` hiện hành; `admitted_scheduled_hours` phản ánh tổng giờ đặt của các đơn đã check-in (`ADMITTED`), không phải thời gian chơi thực đo bằng cổng ra.
- Giao thức SMTP không hỗ trợ 2PC với PostgreSQL nên vẫn tồn tại cửa sổ crash nhỏ giữa lúc SMTP chấp nhận và lúc commit `NotificationLog` / `InboxEvent`.
- Quét vé QR bằng **webcam vật lý** chưa kiểm thử tự động trong CI và cần kiểm thử thủ công trên trình duyệt có camera.
