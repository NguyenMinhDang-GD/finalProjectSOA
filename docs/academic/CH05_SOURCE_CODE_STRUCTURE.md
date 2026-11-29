# Chương 05 — Cấu trúc Mã nguồn (Source Code Structure)

## Mục tiêu học tập
- Nắm vững cấu trúc thư mục chuẩn của 5 microservices và Frontend để chỉ chính xác file/hàm khi bảo vệ.

## Cấu trúc chuẩn mỗi Microservice (`services/<service-name>/app/`)
1. `main.py`: Tạo `FastAPI(lifespan=...)`, chạy DDL khởi tạo bảng/chỉ mục (`Base.metadata.create_all` + additive `ALTER TABLE`), khởi động background workers (Outbox dispatcher, RabbitMQ consumers, expiry worker), đăng ký `/health`, `/metrics`, và routers.
2. `config.py`: `BaseSettings` nạp biến môi trường + `validate_production_settings()` chặn secret yếu khi `APP_ENV=production`.
3. `database.py`: Tạo `create_async_engine`, `AsyncSessionLocal`, `get_db` dependency.
4. `models.py`: Khai báo các bảng SQLAlchemy ORM (`OutboxEvent`, `InboxEvent`, bảng nghiệp vụ).
5. `schemas.py`: Khai báo Pydantic v2 Request/Response models.
6. `security.py`: Giải mã JWT (`PyJWT`), `require_roles(...)`, `verify_internal_key`, hash `X-Guest-Token`.
7. `routers/*.py`: Nhận HTTP request, validate input, kiểm tra phân quyền, gọi lớp `services/`.
8. `services/*.py`: Chứa toàn bộ logic nghiệp vụ, transaction `async with db.begin_nested()` / `with_for_update()`, `enqueue_outbox_event(...)`.
9. `events/`: `rabbitmq.py` (kết nối `aio-pika`, khai báo exchange/DLX, publisher confirm) và `outbox.py` (`claim_inbox_event`, `enqueue_outbox_event`, `start_outbox_dispatcher`).
10. `providers/` (riêng `court-booking-service`): `open_meteo.py` adapter gọi `https://api.open-meteo.com/v1/forecast`.
11. `metrics.py`: Khai báo Prometheus `Counter`, `Gauge`, `Histogram`.

## Cấu trúc Frontend (`frontend/src/`)
- `App.tsx`: Định tuyến `react-router-dom` (`/`, `/book`, `/checkout/:bookingCode`, `/lookup`, `/my-bookings`, `/login`, `/register`, `/staff/scanner`, `/admin`).
- `api/client.ts`: `apiRequest`, gắn `Authorization: Bearer` và `X-Guest-Token`, `formatVND`.
- `components/`: `WeatherAdvisoryCard.tsx` (150ms debounce + `seqRef` chống race), `Layout.tsx`, `StatusBadge.tsx`, `AlertBanner.tsx`.
- `pages/`: `HomePage.tsx`, `BookingPage.tsx`, `CheckoutPage.tsx`, `LookupPage.tsx`, `MyBookingsPage.tsx`, `StaffScannerPage.tsx`, `AdminDashboardPage.tsx`.

## Tóm tắt ôn tập
Mỗi service đều theo kiến trúc phân lớp rõ ràng: `routers` -> `services` -> `models` + `events/outbox` + `providers`.
