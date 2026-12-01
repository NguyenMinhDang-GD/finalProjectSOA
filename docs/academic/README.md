# Sổ tay Kiến thức Toàn diện — Pickleball SOA Arena (`upgrade/soa-v1.2`)

Tài liệu học thuật tiếng Việt (giữ nguyên thuật ngữ kỹ thuật tiếng Anh) được đồng bộ với mã nguồn thực tế tại nhánh `upgrade/soa-v1.2` (Technical Freeze `76c1b9b980d2c6cbacd6a7e06bd2312b8741eaea`; bảo tồn v1.1 tại `soa-final-academic-v1.1`), giúp sinh viên hiểu sâu, trình bày và bảo vệ đồ án môn **Kiến trúc Hướng dịch vụ (SOA)**.

## Mục lục 23 Chương

| Phần | Chương | Nội dung |
|---|---|---|
| **I. Tổng quan & Kiến trúc** | [CH01 — Tổng quan Dự án](CH01_PROJECT_OVERVIEW.md) | Bài toán, tác nhân, yêu cầu chức năng/phi chức năng, bản gốc vs bản nâng cao |
| | [CH02 — Nguyên lý SOA nền tảng](CH02_SOA_FUNDAMENTALS.md) | Đánh giá trung thực từng nguyên lý SOA, Monolith vs SOA vs Microservices |
| | [CH03 — Kiến trúc Hệ thống Toàn phần](CH03_SYSTEM_ARCHITECTURE.md) | 5 microservices, Gateway, Postgres, Redis, RabbitMQ, Mailpit, Open-Meteo, Observability |
| | [CH04 — Ngăn xếp Công nghệ](CH04_TECHNOLOGY_STACK.md) | Lý do chọn FastAPI, SQLAlchemy, Pydantic, aio-pika, React, Vite, Nginx, Docker |
| | [CH05 — Cấu trúc Mã nguồn](CH05_SOURCE_CODE_STRUCTURE.md) | Trace startup, config, routers, models, schemas, services, events, metrics |
| **II. Dữ liệu & Giao tiếp** | [CH06 — Thiết kế CSDL & ERD](CH06_DATABASE_DESIGN_AND_ERD.md) | 5 database logic, Database-per-Service, FK vật lý vs tham chiếu logic, Redis |
| | [CH07 — Hợp đồng REST API](CH07_API_CONTRACTS.md) | Public vs Internal routes, Nginx routing, gọi đồng bộ liên dịch vụ |
| | [CH08 — RabbitMQ & Event-Driven](CH08_RABBITMQ_AND_EVENTS.md) | Topic Exchange, Queue, Routing Key, Ack, Confirm, Retry, DLX/DLQ, Event Catalog |
| | [CH09 — Saga & Giao dịch Phân tán](CH09_SAGA_AND_DISTRIBUTED_TX.md) | Choreography Saga, Compensation, Eventual Consistency, Revision mismatch |
| | [CH10 — Transactional Outbox & Durable Inbox](CH10_OUTBOX_AND_INBOX.md) | Dual-write problem, `OutboxEvent`, `InboxEvent`, crash boundaries |
| **III. Độ tin cậy & Bảo mật** | [CH11 — Xử lý Đồng thời & Chống Double-Booking](CH11_CONCURRENCY_AND_DOUBLE_BOOKING.md) | Redis NX PX + Lua ownership, `SELECT FOR UPDATE`, `uq_active_court_slot`, fallback |
| | [CH12 — Xác thực & Bảo mật](CH12_AUTHENTICATION_AND_SECURITY.md) | JWT, bcrypt, RBAC, `X-Guest-Token`, IDOR, `X-Internal-Key`, XSS, Dependency audit |
| **IV. Nghiệp vụ & Tích hợp** | [CH13 — Vòng đời Nghiệp vụ Đặt sân](CH13_BOOKING_LIFECYCLE.md) | Hold 15p, expiry worker, đổi lịch, walk-in, bảo trì, no-show, complete |
| | [CH14 — Thanh toán, Hoàn tiền & Đối soát (Mô phỏng)](CH14_PAYMENT_REFUND_RECONCILIATION.md) | `MOCK_DEMO`/`SIMULATED_CASH`, attempts, over/under/late payment, multi-case refund lock |
| | [CH15 — Vé QR & Kiểm soát Check-in](CH15_QR_TICKET_AND_CHECKIN.md) | HMAC-SHA256, `booking_revision`, `claim-checkin`, crash recovery, trạng thái webcam |
| | [CH16 — Notification Service & Mailpit](CH16_NOTIFICATION_AND_MAILPIT.md) | Email HTML + QR, Mailpit SMTP cục bộ, `InboxEvent`, giới hạn SMTP/DB |
| | [CH17 — Open-Meteo External REST API](CH17_OPEN_METEO_WEATHER.md) | Tọa độ minh họa, preceding-hour fix (B05-01), Redis cache, graceful degradation |
| **V. Hạ tầng, Kiểm thử & Tổng kết** | [CH18 — Docker & Triển khai](CH18_DOCKER_AND_DEPLOYMENT.md) | Dev vs Prod-like (`pkb-internal`), volumes, healthcheck, lưu ý dung lượng Windows |
| | [CH19 — Observability (Prometheus & Grafana)](CH19_OBSERVABILITY.md) | Metrics thực tế (`/metrics`), Counter/Gauge/Histogram, Grafana dashboards |
| | [CH20 — Kiểm thử & Xác minh (P01–B05)](CH20_TESTING_AND_VERIFICATION.md) | Unit, integration, concurrency, fault injection, 3 lỗi HIGH B05, phân loại kết quả |
| | [CH21 — UML & Sơ đồ Kiến trúc](CH21_UML_AND_DIAGRAMS.md) | Giải thích 16 file PlantUML / 41 diagram blocks và cách trình bày bảo vệ |
| | [CH22 — Design Patterns & Trade-offs](CH22_DESIGN_PATTERNS_AND_TRADEOFFS.md) | API Gateway, DB-per-Service, Saga, Outbox, Inbox, Cache-Aside, Adapter, Lock |
| | [CH23 — Giới hạn & Hướng phát triển](CH23_LIMITATIONS_AND_FUTURE.md) | 10 giới hạn học thuật trung thực và lộ trình nâng cấp thương mại giả định |

## Tài liệu Bổ trợ Bảo vệ & Demo
- [DEFENSE_QUESTION_BANK.md](DEFENSE_QUESTION_BANK.md) — Ngân hàng **105** câu hỏi bảo vệ (cơ bản đến nâng cao)
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — Kịch bản Demo 5 phút, 10 phút và 15–20 phút
- [MANUAL_QR_ACCEPTANCE.md](MANUAL_QR_ACCEPTANCE.md) — Checklist kiểm thử webcam vật lý tại `/staff/scanner`
- [QUICK_REVISION_GUIDE.md](QUICK_REVISION_GUIDE.md) — Tóm tắt ôn tập nhanh trước giờ bảo vệ
- [REPORT_CONSISTENCY_GUIDE.md](REPORT_CONSISTENCY_GUIDE.md) — Quy chuẩn thuật ngữ & chống viết sai sự thật trong báo cáo
- [REPORT_PREPARATION_GUIDE_V1.2.md](REPORT_PREPARATION_GUIDE_V1.2.md) — Hướng dẫn chuẩn bị báo cáo 9 chương (v1.2) & ma trận truy xuất yêu cầu
