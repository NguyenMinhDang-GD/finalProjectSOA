# Pickleball SOA Arena — Hệ thống Đặt sân & Vận hành Sân Pickleball theo Kiến trúc Hướng dịch vụ (SOA / Microservices)

> **Phiên bản học thuật hoàn chỉnh (`upgrade/soa-complete` • `soa-final-academic`)**
> Đồ án môn **Kiến trúc Hướng dịch vụ (Service-Oriented Architecture — SOA)** xây dựng nền tảng đặt sân Pickleball đa chi nhánh, kiểm soát đồng thời đặt chỗ, thanh toán & hoàn tiền **mô phỏng**, phát hành vé QR ký số, check-in tại sân, thông báo email cục bộ qua **Mailpit**, và dự báo thời tiết thực từ **Open-Meteo**.

---

## 1. Tổng quan & Bài toán nghiệp vụ

### Bài toán đặt ra
Trong thực tế vận hành cụm sân thể thao (Pickleball), việc đặt sân thủ công hoặc qua ứng dụng nguyên khối (monolith) dễ gặp các vấn đề:
- **Double-booking** khi nhiều người cùng chọn một khung giờ.
- **Mất nhất quán dữ liệu** giữa đặt chỗ, thanh toán, phát hành vé QR và gửi email thông báo.
- **Thiếu minh bạch vận hành** khi cần đổi lịch (rescheduling), đặt sân tại quầy (walk-in), bảo trì sân, ghi nhận vắng mặt (no-show), hoàn tiền theo chính sách, hoặc đối soát thanh toán lệch số tiền.
- **Không có thông tin thời tiết** hỗ trợ người chơi chọn sân ngoài trời hay sân trong nhà có mái che.

### Mục tiêu nghiệp vụ & Các tác nhân (Actors)
- **Guest (Khách vãng lai):** Xem chi nhánh/sân/giá, xem dự báo thời tiết Open-Meteo, đặt sân nhanh không cần tài khoản (nhận `X-Guest-Token`), thanh toán mô phỏng, tra cứu vé QR, đổi lịch hoặc hủy đơn hợp lệ.
- **Customer (Khách hàng đăng ký):** Đăng ký/đăng nhập JWT, quản lý danh sách đơn của mình (`/my-bookings`), đặt sân, thanh toán mô phỏng, đổi lịch, hủy & theo dõi hoàn tiền.
- **Staff (Nhân viên quầy):** Quét vé QR check-in (`/staff/scanner`), tạo đơn tại quầy (walk-in), thu tiền mặt mô phỏng (`SIMULATED_CASH`), đánh dấu `NO_SHOW`, hoàn tất đơn (`COMPLETED`).
- **Admin (Quản trị viên):** Quản lý chi nhánh, địa điểm, sân, bảng giá, tài khoản; lập/hủy lịch bảo trì sân; duyệt/từ chối/thực thi hoàn tiền; xử lý hồ sơ đối soát; xem nhật ký kiểm toán & email (`/admin`).

---

## 2. Chức năng chính & Phạm vi mô phỏng

- **Đặt sân & Chống đặt trùng:** Khóa phân tán Redis có token sở hữu (`NX PX` + Lua compare-and-delete) kết hợp khóa dòng PostgreSQL (`SELECT ... FOR UPDATE`) và chỉ mục duy nhất bán phần `uq_active_court_slot`. Worker tự động nhả đơn quá hạn thanh toán 15 phút.
- **Thanh toán, Đối soát & Hoàn tiền MÔ PHỎNG:** Sử dụng `SIMULATED_GATEWAY` (`MOCK_DEMO`) và `SIMULATED_COUNTER` (`SIMULATED_CASH`). Hỗ trợ Customer/Guest thực hiện thanh toán giả lập qua `POST /api/payments/demo-checkout/{booking_code}` (chỉ bật ở `MOCK_DEMO` non-prod, kiểm tra chủ sở hữu/guest token, số tiền & `booking_revision` lấy từ server), thử lại thanh toán, ghi nhận `PaymentAttempt`, phát hiện thanh toán thiếu/dư/trễ/trùng để mở `ReconciliationCase`, hoàn tiền toàn phần/một phần theo chính sách hủy (`FULL_24H` 100%, `PARTIAL_2H_24H` 50%, `NON_REFUNDABLE_LT_2H` 0%). Mặc định hiển thị mã QR mô phỏng cục bộ (`ENABLE_VIETQR_DEMO_IMAGE=false`); có thể bật tùy chọn `ENABLE_VIETQR_DEMO_IMAGE=true` với `VIETQR_BANK_BIN`/`VIETQR_ACCOUNT_NO`/`VIETQR_ACCOUNT_NAME` được chủ dự án cho phép để hiển thị ảnh VietQR `compact2.png` minh họa (kèm fallback ngoại tuyến tự động). **VietQR Quick Link chỉ sinh ảnh QR, không tự động xác nhận giao dịch ngân hàng và không phát sinh giao dịch tiền thật.**
- **Vận hành thực tế tại sân:** Đổi lịch kèm đồng bộ phiên bản (`booking_revision`) sang Payment & QR; đặt sân tại quầy; khóa bảo trì sân; đánh dấu no-show/completed; phát hành & kiểm soát vào sân nguyên tử (`claim-checkin`) chống dùng vé QR cũ hoặc quét trùng.
- **Thông báo cục bộ qua Mailpit (mặc định) & tùy chọn Gmail SMTP:** `notification-service` mặc định gửi email HTML (có escape XSS) kèm ảnh QR tới **Mailpit** (`NOTIFICATION_MODE=MAILPIT`, `mailpit:1025`). Có thể bật tùy chọn `NOTIFICATION_MODE=GMAIL_SMTP` (`ENABLE_EXTERNAL_EMAIL=true`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, App Password và `ALLOWED_EXTERNAL_RECIPIENTS`) để kiểm thử gửi email thật qua Gmail.
- **Đăng nhập Google Identity (tùy chọn):** Mặc định `ENABLE_GOOGLE_AUTH=false`; khi bật (`ENABLE_GOOGLE_AUTH=true`, `GOOGLE_CLIENT_ID`, `VITE_GOOGLE_CLIENT_ID`), khách hàng có thể đăng ký/đăng nhập bằng Google OIDC ID Token (xác thực server-side + nonce dùng 1 lần, không tự liên kết tài khoản mật khẩu sẵn có).
- **Dự báo thời tiết thực qua Open-Meteo:** `court-booking-service` gọi `https://api.open-meteo.com/v1/forecast` (múi giờ `Asia/Ho_Chi_Minh`, không cần API key, không gửi dữ liệu cá nhân), cache trên Redis (`weather:v1:*` TTL 30 phút, bản lưu tạm 6 giờ), gợi ý sân trong nhà còn trống khi xác suất mưa cao. **Hoàn toàn mang tính tham khảo (advisory-only), không bao giờ chặn đặt sân hay tự động hủy đơn.**

---

## 3. Công nghệ & Kiến trúc SOA tổng quan

- **Backend (5 FastAPI Microservices):** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`asyncpg`), `httpx`, `aio-pika`, `redis.asyncio`, `PyJWT`, `bcrypt`, `qrcode`, `Pillow`, `aiosmtplib`, `prometheus-client`.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, `react-router-dom`, `lucide-react`, `html5-qrcode` (Premium UI 2.0).
- **Hạ tầng:** Nginx (`api-gateway`), PostgreSQL 16 (Database-per-Service: `auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db`), Redis 7, RabbitMQ 3.13 (`pickleball.events` + retry + `pickleball.dlx`), Mailpit, Prometheus, Grafana, Open-Meteo HTTPS API.

| Thành phần | Cổng (Dev) | Database / Lưu trữ | Trách nhiệm chính |
|---|---:|---|---|
| `api-gateway` (Nginx) | `8080` | — | Reverse proxy duy nhất, rate limit, chặn route `/internal/*` từ ngoài |
| `web-frontend` | nội bộ `80` | — | Giao diện React SPA (Premium UI 2.0) |
| `auth-service` | `8001` | `auth_db` | Đăng ký, đăng nhập, `bcrypt`, JWT, RBAC, kiểm tra trạng thái tài khoản |
| `court-booking-service` | `8002` | `booking_db` + Redis | Danh mục sân/giá, giữ chỗ, đổi lịch, bảo trì, admission claim, Open-Meteo weather |
| `payment-service` | `8003` | `payment_db` | Thanh toán mô phỏng, thu tiền quầy, đối soát, hoàn tiền mô phỏng, financial audit |
| `checkin-qr-service` | `8004` | `checkin_db` | Ký & phát hành vé QR HMAC-SHA256, quét check-in, thu hồi/cấp lại theo revision |
| `notification-service` | `8005` | `notification_db` | Consumer sự kiện gửi email HTML + QR qua Mailpit SMTP, `NotificationLog` |

---

## 4. Cấu trúc thư mục chính

```text
finalProjectSOA/
├── docker-compose.yml              # Cấu hình Development (mở cổng debug + Prometheus/Grafana)
├── docker-compose.prod.yml         # Cấu hình Production-like cô lập mạng (pkb-internal)
├── docker-compose.test.yml         # Môi trường kiểm thử cô lập (pkb-test, cổng 18080)
├── .env.example                    # Biến môi trường mẫu (chỉ dùng giá trị dev/mẫu)
├── infra/
│   ├── gateway/nginx.conf          # Định tuyến Nginx API Gateway
│   ├── postgres/init-multi-db.sql  # Khởi tạo 5 database logic độc lập
│   ├── prometheus/prometheus.yml   # Cấu hình thu thập /metrics
│   └── grafana/                    # Provisioning & Dashboard JSON
├── services/                       # 5 microservices FastAPI độc lập
├── frontend/                       # React + TypeScript + Vite SPA
├── tests/                          # Bộ kiểm thử P01, B01–B05, B05-V
├── scripts/                        # verify-b04.ps1, verify-b05.ps1, ...
└── docs/
    ├── academic/                   # Sổ tay kiến thức 23 chương, Q&A 100+ câu, Demo script
    ├── diagrams/                   # 16 file PlantUML (41 diagram blocks) + tracker
    ├── implementation/             # Tài liệu thiết kế kỹ thuật B01–B04
    └── verification/               # Báo cáo kiểm thử, bảo mật, migration & backlog B05
```

---

## 5. Cài đặt & Khởi chạy trên Windows PowerShell

### Yêu cầu tiên quyết
- **Docker Desktop** (Docker Engine + Docker Compose v2) đang chạy.
- **Git**, **Python 3.11+**, **Node.js 20+** (nếu build frontend hoặc chạy script kiểm thử trên host).
- Dung lượng trống ổ `C:` khuyến nghị tối thiểu **5–10 GB** trước khi build/test.

### Bước 1: Chuẩn bị `.env`
```powershell
Copy-Item .env.example .env
```
*(Không đưa secret thật hay file `.env` lên Git. Mọi khóa trong `.env.example` chỉ dành cho môi trường phát triển cục bộ).*

- **Các tùy chọn mở rộng (mặc định đều tắt/cục bộ):**
  - **Google Identity (`ENABLE_GOOGLE_AUTH=false`):** Bật bằng `ENABLE_GOOGLE_AUTH=true`, `GOOGLE_CLIENT_ID`, `VITE_GOOGLE_CLIENT_ID`.
  - **Gmail SMTP (`NOTIFICATION_MODE=MAILPIT`, `ENABLE_EXTERNAL_EMAIL=false`):** Bật bằng `NOTIFICATION_MODE=GMAIL_SMTP`, `ENABLE_EXTERNAL_EMAIL=true`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USER`, `SMTP_PASSWORD` (App Password), `ALLOWED_EXTERNAL_RECIPIENTS`.
  - **VietQR minh họa (`ENABLE_VIETQR_DEMO_IMAGE=false`):** Bật bằng `ENABLE_VIETQR_DEMO_IMAGE=true` cùng `VIETQR_BANK_BIN`, `VIETQR_ACCOUNT_NO`, `VIETQR_ACCOUNT_NAME` hợp lệ (chỉ sinh ảnh QR, không xác nhận giao dịch thật).

### Bước 2: Khởi chạy chế độ Development
```powershell
docker compose up -d --build
docker compose ps
```
- **Chế độ Production-like cô lập mạng (`pkb-internal`, tắt Swagger & nút demo):**
  Cung cấp đầy đủ các biến môi trường bắt buộc (`APP_ENV=production`, `POSTGRES_PASSWORD`, `JWT_SECRET` >= 24 ký tự, `INTERNAL_API_KEY`, `WEBHOOK_SECRET`, `QR_HMAC_SECRET`), sau đó chạy:
  ```powershell
  docker compose -f docker-compose.prod.yml up -d --build
  ```
  *(Lưu ý: triển khai học thuật chưa gồm TLS termination ngoài; cần reverse proxy HTTPS phía trước nếu triển khai thực tế).*

### Bước 3: URL & Cổng truy cập (Development)
| Giao diện / Dịch vụ | URL | Ghi chú |
|---|---|---|
| **Web App (Frontend qua Gateway)** | `http://localhost:8080` | Đặt sân, tra cứu, `/staff/scanner`, `/admin` |
| **Mailpit Web UI** | `http://localhost:8025` | Xem toàn bộ email xác nhận, QR, đổi lịch, hoàn tiền |
| **Grafana** | `http://localhost:3100` | User/Pass mặc định dev: `admin` / `admin` |
| **Prometheus** | `http://localhost:9090/targets` | Kiểm tra trạng thái scrape `/metrics` |
| **RabbitMQ Management** | `http://localhost:15672` | User/Pass mặc định dev: `guest` / `guest` |
| **Swagger OpenAPI (Dev only)** | `http://localhost:8080/api/{auth,bookings,payments,checkin,notifications}/docs` | Bị tắt (`404`) ở `APP_ENV=production` |

### Tài khoản Demo mặc định (chỉ seed ở Development)
| Vai trò | Email | Mật khẩu |
|---|---|---|
| **Admin** | `admin@pickleball.vn` | `Admin@123` |
| **Staff** | `staff@pickleball.vn` | `Staff@123` |
| **Customer** | *(Đăng ký mới qua `/register`)* | — |

### Dừng & Khởi động lại an toàn (Bảo toàn dữ liệu)
```powershell
# Dừng container nhưng GIỮ NGUYÊN volume dữ liệu PostgreSQL/Prometheus/Grafana
docker compose down

# Khởi động lại hoặc đồng bộ code mới mà không xóa dữ liệu
docker compose up -d --build
```
> **Cảnh báo:** Không chạy `docker compose down -v` hoặc `docker volume prune -a` nếu muốn giữ lại dữ liệu đã đặt sân/thanh toán trong volume `finalprojectsoa_pg_data`.

---

## 6. Kiểm thử, Giám sát & Tài liệu học thuật

- **Chạy bộ kiểm thử tổng hợp cô lập (không chạm dữ liệu owner):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/verify-b05.ps1
  ```
- **Kiểm tra cấu hình & diff:**
  ```powershell
  docker compose config --quiet
  docker compose -f docker-compose.prod.yml config --quiet
  git diff --check
  ```
- **Tài liệu học thuật & Sơ đồ:**
  - Sổ tay kiến thức (23 chương + Ngân hàng 100+ câu hỏi + Kịch bản Demo): [docs/academic/README.md](docs/academic/README.md)
  - Sơ đồ PlantUML (16 file, 41 diagram blocks): [docs/diagrams/DIAGRAM_READINESS_TRACKER.md](docs/diagrams/DIAGRAM_READINESS_TRACKER.md)
  - Báo cáo chấp nhận kỹ thuật cuối cùng: [docs/verification/B05_FINAL_ACCEPTANCE.md](docs/verification/B05_FINAL_ACCEPTANCE.md)

---

## 7. Giới hạn học thuật & Xử lý sự cố

- **Giới hạn đã được ghi nhận rõ:** Thanh toán/tiền mặt/hoàn tiền là **mô phỏng**; email chỉ gửi tới **Mailpit** cục bộ (cửa sổ crash giữa SMTP và `NotificationLog` có thể gây trùng email khi redelivery); tọa độ Open-Meteo là tọa độ minh họa học thuật cho các cơ sở TP.HCM; lock cache thời tiết là process-local (1 replica); `pip-audit` và `npm audit` ghi nhận một số advisory trên phiên bản thư viện đóng băng cho môi trường học thuật; quét QR bằng **webcam vật lý** cần kiểm thử thủ công (`PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED`, xem [docs/academic/MANUAL_QR_ACCEPTANCE.md](docs/academic/MANUAL_QR_ACCEPTANCE.md)); chưa kiểm thử nâng cấp dữ liệu từ snapshot tiền B01.
- **Xử lý sự cố thường gặp:**
  - *Cổng 8080/5432 bị chiếm:* Kiểm tra `docker ps` hoặc dừng project Docker khác đang dùng cùng cổng.
  - *Email không xuất hiện ở Gmail:* Dự án cố ý chỉ gửi tới Mailpit cục bộ tại `http://localhost:8025`.
  - *Open-Meteo báo không khả dụng:* Kiểm tra kết nối Internet máy host; tính năng đặt sân vẫn hoạt động bình thường.
  - *Màn hình Demo thiếu nút giả lập thanh toán:* Kiểm tra `VITE_ENABLE_DEMO_CONTROLS=true` trong `docker-compose.yml` (cố ý tắt ở `docker-compose.prod.yml`).
