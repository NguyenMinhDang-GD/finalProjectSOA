# Chương 22 — Design Patterns & Architectural Trade-offs

## Mục tiêu học tập
- Giải thích đúng các mẫu thiết kế thực sự được triển khai trong mã nguồn, ưu/nhược điểm và đánh đổi kiến trúc.

## Bảng các Pattern thực tế trong Pickleball SOA Arena

| Pattern | Vấn đề giải quyết | Vị trí mã nguồn | Ưu điểm / Đánh đổi (Trade-off) |
|---|---|---|---|
| **API Gateway** (`Nginx`) | Một điểm vào duy nhất, rate limit, chặn `/internal/*` | `infra/gateway/nginx.conf` | Giấu topology nội bộ; *trade-off:* thêm 1 hop mạng và điểm nghẽn đơn nếu không nhân bản. |
| **Database per Service** | Tự chủ dữ liệu cho 5 microservices | `infra/postgres/init-multi-db.sql`, `*/models.py` | Tách biệt miền nghiệp vụ; *trade-off:* không JOIN SQL trực tiếp được, phải dùng API hoặc event. |
| **Choreography Saga** | Giao dịch phân tán qua nhiều DB | `payment_service.py`, `booking_service.py`, `checkin_service.py` | Loose coupling, không cần Orchestrator tập trung; *trade-off:* khó theo dõi luồng tổng thể hơn Orchestration. |
| **Transactional Outbox** | Chống Dual-Write mất sự kiện | `*/app/events/outbox.py` (`OutboxEvent`) | Đảm bảo lưu sự kiện nguyên tử với DB; *trade-off:* tăng độ trễ nhẹ theo chu kỳ worker polling. |
| **Durable Inbox / Idempotent Consumer** | Chống xử lý trùng lặp khi at-least-once | `claim_inbox_event` (`InboxEvent`) | An toàn khi RabbitMQ redeliver; *trade-off:* tốn thêm bảng `inbox_events` và index. |
| **Distributed Lock + DB Fallback** | Giảm xung đột đặt sân đồng thời | `booking_service.py` (Redis Lua + `uq_active_court_slot`) | Nhanh ở tầng Redis, an toàn tuyệt đối ở PG; *trade-off:* phức tạp hơn khóa đơn lẻ. |
| **Adapter** | Cô lập API thời tiết ngoài Open-Meteo | `services/court-booking-service/app/providers/open_meteo.py` | Dễ thay nhà cung cấp mà không sửa router/UI; *trade-off:* thêm lớp ánh xạ dữ liệu. |
| **Cache-Aside (Fresh + Stale)** | Giảm gọi Open-Meteo, tăng chịu lỗi | `weather_service.py` (`weather:v1:*`) | Nhanh & chống rate limit 429; *trade-off:* dữ liệu lưu tạm có thể trễ tối đa 30p (fresh) / 6h (stale). |
| **Graceful Degradation** | Không để lỗi thời tiết/Redis/Mailpit chặn đặt sân | `weather_service.py`, `booking_service.py` | Hệ thống lõi luôn sẵn sàng; *trade-off:* người dùng có thể không thấy dự báo khi Open-Meteo sập. |
| **Retry & Dead-Letter Queue** | Xử lý lỗi tạm thời và cô lập message hỏng | `*/events/rabbitmq.py` (`pickleball.dlx`) | Tránh kẹt consumer vô hạn; *trade-off:* cần giám sát hàng đợi `pickleball.dlq`. |

## Tóm tắt ôn tập
Mỗi pattern đều giải quyết một vấn đề cụ thể trong phân tán và đều đi kèm đánh đổi rõ ràng về độ phức tạp.
