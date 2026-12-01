# Chương 04 — Ngăn xếp Công nghệ (Technology Stack)

## Mục tiêu học tập
- Trình bày chính xác các công nghệ thực sự có trong mã nguồn, lý do lựa chọn và phương án thay thế.

## Bảng công nghệ thực tế trong repository

| Lớp | Công nghệ | Vai trò thực tế | Lý do chọn & Phương án thay thế |
|---|---|---|---|
| **Backend** | `Python 3.12`, `FastAPI`, `Uvicorn` | 5 REST microservices bất đồng bộ | Hiệu năng `async/await` cao, tự sinh OpenAPI; thay thế: Spring Boot, NestJS, Go Gin. |
| **ORM & Validation** | `SQLAlchemy 2.0 (asyncpg)`, `Pydantic v2` | Truy vấn async PostgreSQL, validate I/O & Settings | Kiểm soát chặt `SELECT ... FOR UPDATE`, type-safe; thay thế: Tortoise ORM, Prisma. |
| **Database & Cache** | `PostgreSQL 16`, `Redis 7` (`redis.asyncio`) | 5 DB logic + Distributed Lock + Weather Cache | PG hỗ trợ partial unique index `uq_active_court_slot`; Redis hỗ trợ Lua atomic unlock. |
| **Messaging** | `RabbitMQ 3.13`, `aio-pika` | Topic exchange, Publisher Confirm, DLX/DLQ | Nhẹ, hỗ trợ routing key + DLX sẵn; thay thế: Apache Kafka (nặng hơn cho quy mô đồ án). |
| **Security & QR** | `PyJWT`, `bcrypt`, `hmac`, `qrcode`, `Pillow` | JWT HS256, hash mật khẩu, ký & vẽ PNG QR | Chuẩn công nghiệp gọn nhẹ; thay thế: Argon2, RSA/JWKS. |
| **HTTP & Email** | `httpx`, `aiosmtplib` | Gọi nội bộ + Open-Meteo HTTPS; gửi Mailpit SMTP hoặc Gmail SMTP (STARTTLS :587) | `httpx` hỗ trợ async timeout chi tiết (`connect`/`read`) & `verify=True`. |
| **Frontend** | `React 18`, `TypeScript`, `Vite`, `Tailwind CSS`, `react-router-dom`, `lucide-react`, `html5-qrcode` | Premium UI 2.0 SPA + quét QR camera trình duyệt | Build nhanh, strict types; thay thế: Next.js (không cần SSR ở đây). |
| **Gateway & Infra** | `Nginx 1.27`, `Docker`, `Docker Compose` | Reverse proxy, rate limit, cô lập mạng `pkb-internal` | Nhẹ, cấu hình rõ ràng; thay thế: Traefik, Kong, Kubernetes. |
| **Observability** | `prometheus-client`, `Prometheus`, `Grafana` | Expose `/metrics` & dashboard tự động | Tích hợp trực tiếp FastAPI; thay thế: OpenTelemetry + Jaeger (chưa triển khai tracing phân tán). |
| **Testing & UML** | `Playwright`, `PlantUML`, `Python urllib/httpx` | E2E browser + kiểm thử tự động + 48 diagram blocks (17 file `.puml`) | Chạy tái lập hoàn toàn trên Windows/Docker. |

## Lưu ý trung thực
Dự án **không** sử dụng Kubernetes, Kafka, Jaeger distributed tracing, Brevo hay cổng thanh toán tiền thật (toàn bộ thanh toán/hoàn tiền là mô phỏng; Gmail SMTP chỉ bật tùy chọn với danh sách `ALLOWED_EXTERNAL_RECIPIENTS`).

## Tóm tắt ôn tập
Mọi công nghệ được chọn đều gọn nhẹ, phù hợp kiến trúc async Python + React + Docker Compose trên máy cá nhân.
