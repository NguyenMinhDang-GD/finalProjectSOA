# Chương 19 — Observability (Prometheus & Grafana)

## Mục tiêu học tập
- Trình bày chính xác các metric Prometheus thực sự được expose, cấu trúc `correlation_id` trong log/Outbox/Inbox, và ranh giới observability hiện tại.

## Triển khai thực tế trong mã nguồn
- **Prometheus (`infra/prometheus/prometheus.yml`):** Scrape định kỳ `/metrics` của cả 5 microservices (`auth-service:8001`..`notification-service:8005`).
- **Metrics thực tế (`*/app/metrics.py`):**
  - `court-booking-service`: `pickleball_bookings_created_total`, `pickleball_bookings_paid_total`, `pickleball_booking_conflicts_total`, `pickleball_bookings_rescheduled_total`, `pickleball_weather_requests_total`, `pickleball_weather_provider_requests_total`, `pickleball_weather_cache_hits_total`, `pickleball_weather_provider_failures_total`, `pickleball_weather_provider_duration_seconds` (Histogram), `pickleball_weather_advisories_total`.
  - `payment-service`: `pickleball_payments_total`, `pickleball_refunds_total`, `pickleball_cash_collections_total`, `pickleball_reconciliation_cases_total`.
  - `checkin-qr-service`: `pickleball_qr_scans_total`.
  - `notification-service`: `pickleball_emails_sent_total`.
  - Chung Outbox/Inbox: `EVENTS_RETRY_TOTAL`, `EVENTS_DLQ_TOTAL`, `EVENTS_DUPLICATE_TOTAL`.
- **Grafana (`:3100`):** Tự động nạp datasource Prometheus và dashboard `Pickleball SOA Overview` (`infra/grafana/`).
- **Correlation ID:** Các bảng `OutboxEvent` và `InboxEvent` lưu `correlation_id` và `causation_id` để truy vết chuỗi sự kiện từ thanh toán -> đặt sân -> vé QR -> email.

## Lưu ý trung thực
Hệ thống chưa triển khai OpenTelemetry + Jaeger distributed tracing hay ELK log aggregation tập trung; hiện quan sát qua Prometheus metrics, Grafana dashboard và `docker compose logs`.

## Tóm tắt ôn tập
5 service expose `/metrics`, Prometheus scrape -> Grafana hiển thị, `correlation_id` gắn trong Outbox/Inbox.
