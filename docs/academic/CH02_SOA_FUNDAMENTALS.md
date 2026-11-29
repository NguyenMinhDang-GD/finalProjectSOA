# Chương 02 — Nguyên lý SOA Nền tảng (SOA Fundamentals)

## Mục tiêu học tập
- Đánh giá trung thực mức độ áp dụng từng nguyên lý SOA trong mã nguồn Pickleball SOA Arena.
- Phân biệt rõ Monolithic, SOA và Microservices.

## Giải thích cơ bản
**Service-Oriented Architecture (SOA)** tổ chức hệ thống thành các dịch vụ nghiệp vụ độc lập, giao tiếp qua hợp đồng chuẩn hóa (REST/JSON và Event messages), giảm phụ thuộc chéo và tăng khả năng tái sử dụng.

## Đánh giá trung thực từng nguyên lý SOA trong dự án

| Nguyên lý SOA | Mức độ trong dự án | Bằng chứng cụ thể trong mã nguồn |
|---|---|---|
| **Service Contract** | **Rõ ràng (Clearly implemented)** | FastAPI Pydantic schemas (`app/schemas.py`), OpenAPI `/docs`, chuẩn sự kiện RabbitMQ (`event_id`, `event_type`, `booking_revision`). |
| **Loose Coupling** | **Rõ ràng (Clearly implemented)** | Giao tiếp bất đồng bộ qua RabbitMQ `pickleball.events`; `court-booking-service` không gọi trực tiếp DB của `payment-service`. |
| **High Cohesion** | **Rõ ràng (Clearly implemented)** | Mỗi service ôm trọn một miền nghiệp vụ: Auth, Booking, Payment, Check-in QR, Notification. |
| **Service Autonomy** | **Rõ ràng (Clearly implemented)** | Mỗi service có container, `requirements.txt`, DB logic riêng (`auth_db`..`notification_db`), vòng đời khởi động/restart độc lập. |
| **Service Abstraction** | **Rõ ràng (Clearly implemented)** | Client & các service khác không biết chi tiết ORM nội bộ hay thuật toán tính giá/tọa độ Open-Meteo bên trong `court-booking-service`. |
| **Service Statelessness** | **Rõ ràng (Clearly implemented)** | API xác thực bằng JWT (`HS256`) hoặc `X-Guest-Token`, không giữ HTTP session trên RAM server; trạng thái nằm ở PostgreSQL/Redis. |
| **Interoperability** | **Rõ ràng (Clearly implemented)** | Chuẩn HTTP/JSON + REST + AMQP 0-9-1 + SMTP chuẩn hóa, React SPA giao tiếp đồng nhất qua Nginx Gateway. |
| **Separation of Concerns** | **Rõ ràng (Clearly implemented)** | Tách lớp `routers/` -> `services/` -> `models.py` / `providers/` / `events/`. |
| **Service Reusability** | **Một phần (Partially demonstrated)** | `auth-service` (`/internal/users/{id}/status`), `notification-service` dùng chung cho nhiều sự kiện; chưa tách thành SDK thư viện dùng chung ngoài repo. |
| **Service Composability** | **Một phần (Partially demonstrated)** | Luồng đặt sân -> thanh toán -> vé QR -> email phối hợp qua Choreography Saga, chưa có Orchestrator tổng hợp động (BPEL/BPMN). |
| **Service Discoverability** | **Chưa triển khai tường minh (Not explicitly implemented)** | Dùng Docker Compose DNS tĩnh (`http://auth-service:8001`, `http://court-booking-service:8002`) và Nginx upstream tĩnh, chưa dùng Service Registry động như Consul/Eureka. |

## Monolithic vs SOA vs Microservices trong dự án này
Dự án dùng **phong cách triển khai Microservices** (5 FastAPI service nhỏ, container riêng, Database-per-Service) để **minh họa các nguyên lý SOA** (Service Contract, Loose Coupling, Autonomy, Abstraction) ở quy mô đồ án học thuật, không cần ESB nặng nề.

## Câu hỏi giảng viên có thể hỏi
- Tại sao gọi đây là SOA chứ không chỉ là 5 REST API rời rạc? (Trả lời: Có ranh giới sở hữu dữ liệu Database-per-Service, hợp đồng sự kiện bất đồng bộ RabbitMQ + Saga, Outbox/Inbox đảm bảo nhất quán cuối cùng, và API Gateway thống nhất).
- Nguyên lý nào dự án làm yếu nhất? (Trả lời thẳng thắn: *Service Discoverability* chỉ dùng DNS tĩnh của Docker Compose chứ không dùng Service Registry).

## Tóm tắt ôn tập
8 nguyên lý thể hiện rõ, 2 nguyên lý một phần, 1 nguyên lý không triển khai tường minh (Discoverability tĩnh).
