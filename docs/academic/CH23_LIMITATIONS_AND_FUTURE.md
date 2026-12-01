# Chương 23 — Giới hạn Học thuật & Hướng Phát triển Tương lai

## Mục tiêu học tập
- Trình bày trung thực 10 giới hạn của hệ thống hiện tại để ghi điểm tính trung thực khoa học trước hội đồng bảo vệ.

## 10 Giới hạn đã được kiểm chứng và công bố rõ
1. **Thanh toán, thu tiền mặt & hoàn tiền mô phỏng:** Chỉ dùng `SIMULATED_GATEWAY` (`MOCK_DEMO`) và `SIMULATED_COUNTER` (`SIMULATED_CASH`), không kết nối cổng thanh toán thật. Ảnh VietQR Quick Link (`ENABLE_VIETQR_DEMO_IMAGE=true`) chỉ phục vụ hiển thị minh họa và không tự động xác nhận giao dịch ngân hàng.
2. **Email mặc định gửi tới Mailpit cục bộ (Gmail SMTP tùy chọn có allowlist):** Mặc định `NOTIFICATION_MODE=MAILPIT` chỉ gửi tới Mailpit; khi bật `GMAIL_SMTP`, hệ thống chỉ cho phép gửi tới các địa chỉ trong `ALLOWED_EXTERNAL_RECIPIENTS` (và chưa kết nối nhà cung cấp email thương mại quy mô lớn).
3. **Cửa sổ crash SMTP/DB & Giới hạn phân tích lịch sử:** Không đảm bảo *exactly-once SMTP*; crash giữa lúc gửi SMTP và `commit()` `NotificationLog` có thể gây gửi trùng 1 email khi redelivery. Ngoài ra, phân tích công suất lịch sử dùng cấu hình `Court.status` & `PricingRule` hiện hành, và `admitted_scheduled_hours` phản ánh giờ đặt chứ chưa đo thời gian chơi thực tế.
4. **Tọa độ thời tiết minh họa:** Tọa độ 3 cơ sở TP.HCM trong `_LOCATION_COORDS` là tọa độ đại diện học thuật, chưa phải tọa độ GPS đo thực địa; Open-Meteo miễn phí chỉ dùng cho mục đích phi thương mại/học thuật.
5. **Khóa cache thời tiết process-local (`asyncio.Lock`):** Đủ cho triển khai 1 replica hiện tại; nếu mở rộng nhiều replica `court-booking-service`, mỗi replica có thể gọi 1 lần khi cache lạnh.
6. **Chưa có External TLS Termination:** `docker-compose.prod.yml` mở HTTP `:18081`; triển khai thương mại cần reverse proxy HTTPS/TLS phía trước.
7. **Triển khai đơn nút (Single-node Docker Compose):** Chưa có auto-scaling Kubernetes hay multi-node PostgreSQL/RabbitMQ HA.
8. **Kiểm thử nâng cấp từ snapshot tiền B01 chưa chạy đầy đủ:** Đã chứng minh schema bất biến B03->B05 và restart idempotency 5 DB, nhưng chưa chạy dump/restore tuần tự từ B00->B05 do giới hạn dung lượng đĩa (~10 GB).
9. **Cảnh báo Dependency Audit còn tồn đọng (`FV06`):** `npm audit` (2 moderate `react-router` non-SSR) và `pip-audit` (`pyjwt`, `starlette`, `pillow`) được ghi nhận trên phiên bản đóng băng học thuật.
10. **Webcam vật lý chưa kiểm thử tự động:** `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED` (xem [MANUAL_QR_ACCEPTANCE.md](MANUAL_QR_ACCEPTANCE.md)).

## Hướng phát triển tương lai (Không triển khai trong đồ án)
- Tích hợp cổng thanh toán thật (VNPay/MoMo/PayOS) & nhà cung cấp email thật (SES/Brevo) với cấu hình TLS/KMS.
- Bổ sung OpenTelemetry + Jaeger distributed tracing.
- Nâng cấp `pyjwt`, `starlette`, `pillow`, `react-router-dom` và chạy kiểm thử camera thực tế trên thiết bị di động.

## Tóm tắt ôn tập
Trung thực về ranh giới mô phỏng và giới hạn học thuật là điểm mạnh lớn nhất khi trả lời hội đồng phản biện.
