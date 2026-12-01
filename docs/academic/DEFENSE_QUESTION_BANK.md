# Ngân hàng 105 Câu hỏi Bảo vệ Đồ án (Defense Question Bank)

Mỗi câu hỏi gồm: **(1) Trả lời ngắn khi vấn đáp**, **(2) Giải thích chi tiết**, **(3) Bằng chứng mã nguồn / kiểm thử**, và **(4) Giới hạn liên quan (nếu có)**.

---

## Nhóm 1: Kiến thức Dự án Cơ bản (Q01–Q05)
1. **Q01: Pickleball SOA Arena giải quyết bài toán gì?**  
   - *Ngắn:* Quản lý đặt sân Pickleball đa chi nhánh, chống đặt trùng, thanh toán/hoàn tiền mô phỏng, vé QR check-in, email cục bộ và dự báo thời tiết.  
   - *Chi tiết:* Thay thế quy trình đặt sân thủ công hoặc monolith dễ xung đột bằng 5 microservices tự chủ, hỗ trợ 4 tác nhân (Guest, Customer, Staff, Admin).  
   - *Nguồn:* `README.md`, `docs/academic/CH01_PROJECT_OVERVIEW.md`.
2. **Q02: Dự án hỗ trợ những tác nhân nào?**  
   - *Ngắn:* Guest (không cần tài khoản), Customer, Staff và Admin.  
   - *Chi tiết:* Guest dùng `X-Guest-Token`; Customer dùng JWT `CUSTOMER`; Staff dùng `/staff/scanner`; Admin dùng `/admin`.  
   - *Nguồn:* `frontend/src/App.tsx`, `docs/diagrams/02-use-case/UC_OVERALL.puml`.
3. **Q03: Điểm khác biệt giữa nhánh `main` (Version A) và `upgrade/soa-complete` (Version B)?**  
   - *Ngắn:* Cả hai dùng chung Premium UI 2.0, nhưng `upgrade/soa-complete` bổ sung toàn bộ cơ chế tin cậy phân tán P01–B05.  
   - *Chi tiết:* Bao gồm Outbox/Inbox, Redis Lua lock + PG unique index, `X-Guest-Token`, `pkb-internal`, thanh toán/hoàn tiền/đối soát mô phỏng, đổi lịch/walk-in/bảo trì/no-show/complete, Open-Meteo, và sửa 3 lỗi HIGH ở B05.  
   - *Nguồn:* `docs/academic/CH01_PROJECT_OVERVIEW.md`.
4. **Q04: Giờ hoạt động và giới hạn đặt sân là gì?**  
   - *Ngắn:* `05:00–23:00` (giờ VN), tối đa 1–6 giờ liên tiếp, giữ chỗ 15 phút.  
   - *Chi tiết:* Chặn đặt giờ quá khứ theo `Asia/Ho_Chi_Minh` (trừ walk-in cho phép giờ hiện tại đang diễn ra).  
   - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`, `config.py`.
5. **Q05: Hệ thống có thu tiền thật hay gửi email thật không?**  
   - *Ngắn:* Không. Tiền là mô phỏng (`MOCK_DEMO`/`SIMULATED_CASH`), email chỉ gửi vào Mailpit cục bộ.  
   - *Giới hạn:* Đây là phạm vi học thuật có chủ đích.  
   - *Nguồn:* `services/payment-service/app/services/payment_service.py`, `services/notification-service/app/config.py`.

## Nhóm 2: Nguyên lý SOA Nền tảng (Q06–Q10)
6. **Q06: Tại sao đây là SOA chứ không phải chỉ 5 REST API rời rạc?**  
   - *Ngắn:* Vì có ranh giới dữ liệu Database-per-Service, hợp đồng sự kiện bất đồng bộ RabbitMQ, Saga/Outbox/Inbox và API Gateway thống nhất.  
   - *Chi tiết:* Các service giao tiếp qua hợp đồng chuẩn hóa (REST + Event) thay vì đọc chung bảng DB.  
   - *Nguồn:* `docs/academic/CH02_SOA_FUNDAMENTALS.md`.
7. **Q07: Dự án này là SOA hay Microservices?**  
   - *Ngắn:* Dùng phong cách triển khai Microservices để minh họa các nguyên lý SOA.  
   - *Chi tiết:* 5 container Python độc lập + Database-per-Service là đặc trưng Microservices, nhưng phục vụ đầy đủ Service Contract, Loose Coupling, Abstraction, Autonomy của SOA.  
   - *Nguồn:* `docs/academic/CH02_SOA_FUNDAMENTALS.md`.
8. **Q08: Loose Coupling thể hiện ở đâu trong code?**  
   - *Ngắn:* Qua RabbitMQ `pickleball.events` và tách biệt 5 DB.  
   - *Chi tiết:* `payment-service` khi thanh toán xong chỉ ghi `OutboxEvent(payment.succeeded)` chứ không sửa trực tiếp bảng `booking_orders`.  
   - *Nguồn:* `services/payment-service/app/services/payment_service.py`.
9. **Q09: Service Statelessness được đảm bảo như thế nào?**  
   - *Ngắn:* Server không lưu HTTP session trên RAM; mọi request mang JWT hoặc `X-Guest-Token`.  
   - *Chi tiết:* Trạng thái nghiệp vụ nằm ở PostgreSQL và Redis, nên có thể restart từng container service mà không mất phiên người dùng.  
   - *Nguồn:* `services/*/app/security.py`.
10. **Q10: Nguyên lý SOA nào dự án chưa làm mạnh nhất?**  
    - *Ngắn:* Service Discoverability động (hiện dùng Docker DNS tĩnh).  
    - *Chi tiết:* Chưa dùng Consul/Eureka; giao tiếp nội bộ dùng tên service trong Docker Compose (`http://auth-service:8001`).  
    - *Giới hạn:* Chấp nhận cho quy mô Docker Compose học thuật.

## Nhóm 3: Kiến trúc Hệ thống (Q11–Q15)
11. **Q11: Vai trò của Nginx API Gateway là gì?**  
    - *Ngắn:* Điểm vào duy nhất, reverse proxy `/api/*`, rate limit và chặn `/internal/*`.  
    - *Nguồn:* `infra/gateway/nginx.conf`.
12. **Q12: Tại sao không gọi thẳng `court-booking-service` từ Frontend mà phải qua Nginx?**  
    - *Ngắn:* Để che giấu topology nội bộ, thống nhất origin tránh lỗi CORS phức tạp, và áp dụng rate-limit + chặn route nội bộ ở một chỗ.  
    - *Nguồn:* `infra/gateway/nginx.conf`, `docker-compose.prod.yml`.
13. **Q13: `court-booking-service` đóng vai trò gì đặc biệt?**  
    - *Ngắn:* Là nguồn chân lý (authoritative source) về lịch sân, giá, giữ chỗ, đổi lịch và quyền vào sân (`claim-checkin`).  
    - *Nguồn:* `services/court-booking-service/app/routers/bookings.py`.
14. **Q14: Điều gì xảy ra nếu `notification-service` bị tắt?**  
    - *Ngắn:* Đặt sân, thanh toán, phát hành QR vẫn chạy bình thường; email sẽ được gửi bù khi service bật lại.  
    - *Chi tiết:* Nhờ RabbitMQ giữ message trong queue bền vững (`durable=True`).  
    - *Nguồn:* `services/notification-service/app/events/rabbitmq.py`.
15. **Q15: Điều gì xảy ra nếu `auth-service` bị tắt?**  
    - *Ngắn:* Không đăng nhập/đăng ký được; khách đã đăng nhập bị chặn tạo đơn mới khi Booking Service kiểm tra `is_active`, nhưng Guest booking vẫn hoạt động.  
    - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`.

## Nhóm 4: Lựa chọn Công nghệ (Q16–Q20)
16. **Q16: Tại sao chọn FastAPI + `asyncpg` thay vì Flask/Django?**  
    - *Ngắn:* Hỗ trợ `async/await` tự nhiên cho I/O bất đồng bộ (Postgres, Redis, RabbitMQ, Open-Meteo) và tự sinh OpenAPI/Pydantic v2.  
    - *Nguồn:* `services/*/requirements.txt`.
17. **Q17: Tại sao chọn RabbitMQ thay vì Apache Kafka?**  
    - *Ngắn:* RabbitMQ nhẹ, hỗ trợ sẵn Topic Exchange, Routing Key, Ack từng message và Dead-Letter Exchange (`pickleball.dlx`) phù hợp đồ án.  
    - *Nguồn:* `services/*/app/events/rabbitmq.py`.
18. **Q18: Tại sao chọn PostgreSQL 16 thay vì MySQL?**  
    - *Ngắn:* Hỗ trợ Partial Unique Index (`WHERE slot_status IN ('LOCKED', 'BOOKED')`) cho phép đặt lại slot đã `RELEASED`.  
    - *Nguồn:* `services/court-booking-service/app/main.py`.
19. **Q19: Frontend dùng thư viện gì để quét QR?**  
    - *Ngắn:* `html5-qrcode` trong React + TypeScript.  
    - *Nguồn:* `frontend/package.json`, `frontend/src/pages/StaffScannerPage.tsx`.
20. **Q20: `httpx` trong `open_meteo.py` cấu hình những gì để an toàn?**  
    - *Ngắn:* Timeout `connect=2.0s`, `read=3.0s`, `verify=True` (TLS), `follow_redirects=False`.  
    - *Nguồn:* `services/court-booking-service/app/providers/open_meteo.py`.

## Nhóm 5: Mã nguồn & Cấu trúc (Q21–Q25)
21. **Q21: Một request đặt sân đi qua những lớp code nào?**  
    - *Ngắn:* `routers/bookings.py` -> `security.py` -> `services/booking_service.py` -> `models.py` + `redis` + `outbox.py`.  
    - *Nguồn:* `services/court-booking-service/app/`.
22. **Q22: Cấu hình môi trường được kiểm tra an toàn lúc khởi động ở đâu?**  
    - *Ngắn:* Hàm `validate_production_settings()` trong `config.py` của các service.  
    - *Chi tiết:* Nếu `APP_ENV=production` mà `JWT_SECRET`/`INTERNAL_API_KEY` yếu hoặc mặc định -> ném `RuntimeError` chặn khởi động.  
    - *Nguồn:* `services/*/app/config.py`.
23. **Q23: Frontend tránh race condition khi đổi sân/giờ liên tục lúc gọi API thời tiết bằng cách nào?**  
    - *Ngắn:* Dùng debounce `150ms` kết hợp `seqRef.current` trong `WeatherAdvisoryCard.tsx`.  
    - *Nguồn:* `frontend/src/components/WeatherAdvisoryCard.tsx` (`WT25`).
24. **Q24: Dọn đơn hết hạn 15 phút chạy ở đâu?**  
    - *Ngắn:* Background worker `expire_due_bookings_batch` khởi động trong `lifespan` của `court-booking-service/app/main.py`.  
    - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`.
25. **Q25: Chế độ `APP_ENV=production` tắt Swagger bằng cách nào?**  
    - *Ngắn:* Truyền `docs_url=None, redoc_url=None` khi khởi tạo `FastAPI` trong `main.py` (`PROD_SWAGGER_BLOCKED=404`).  
    - *Nguồn:* `services/*/app/main.py`, `docs/verification/B05_DEPLOYMENT_ACCEPTANCE.md`.

## Nhóm 6: Thiết kế Cơ sở Dữ liệu (Q26–Q30)
26. **Q26: Tại sao dùng 5 database logic trên 1 PostgreSQL instance thay vì 1 database chung?**  
    - *Ngắn:* Để thực thi ranh giới Database-per-Service mà vẫn tiết kiệm RAM trên máy phát triển.  
    - *Chi tiết:* Mỗi service chỉ có chuỗi kết nối tới đúng DB của mình, không có FK hay JOIN chéo DB.  
    - *Nguồn:* `infra/postgres/init-multi-db.sql`, `docker-compose.yml`.
27. **Q27: Bảng nào trong hệ thống có Foreign Key vật lý?**  
    - *Ngắn:* Chỉ có trong `booking_db`: `locations`, `courts`, `booking_orders`, `booking_slots`, `maintenance_blocks`.  
    - *Nguồn:* `docs/diagrams/DIAGRAM_SOURCE_OF_TRUTH.md`.
28. **Q28: B04 và B05 có làm thay đổi schema PostgreSQL không?**  
    - *Ngắn:* Không (`POSTGRESQL_SCHEMA_CHANGED = NO`).  
    - *Chi tiết:* Đã đối chiếu `pg_dump --schema-only` cả 5 DB giữa B03 (`ddb64f9`) và B04/B05 — giống nhau 100%.  
    - *Nguồn:* `docs/verification/B05_MIGRATION_AND_DATA_INTEGRITY.md`.
29. **Q29: Dữ liệu thời tiết có lưu trong PostgreSQL không?**  
    - *Ngắn:* Không, lưu tạm trên Redis (`weather:v1:*`), không tạo bảng PostgreSQL.  
    - *Nguồn:* `services/court-booking-service/app/services/weather_service.py`.
30. **Q30: Tại sao bảng `notification_logs` lại bỏ constraint unique cũ `uq_notification_sent_booking` ở B03?**  
    - *Ngắn:* Vì từ B03 một đơn có thể nhận nhiều email hợp lệ (vé QR, đổi lịch, hoàn tiền, no-show, hoàn tất); chống trùng sự kiện chuyển sang `inbox_events`.  
    - *Nguồn:* `docs/diagrams/DIAGRAM_CHANGELOG.md`.

## Nhóm 7: REST APIs & Giao tiếp (Q31–Q35)
31. **Q31: Khi nào hệ thống gọi HTTP đồng bộ thay vì RabbitMQ?**  
    - *Ngắn:* Khi cần câu trả lời tức thời để quyết định cho phép hay từ chối thao tác người dùng.  
    - *Ví dụ:* `payment-service` gọi `/internal/{code}/authorize`; `checkin-qr-service` gọi `/internal/{code}/claim-checkin`; `court-booking-service` gọi `/internal/users/{id}/status`.
32. **Q32: Làm sao ngăn người ngoài gọi `/api/bookings/internal/*`?**  
    - *Ngắn:* Hai lớp: Nginx chặn `/internal/` trả `403`/`404`, và FastAPI `verify_internal_key` kiểm tra `X-Internal-Key`.  
    - *Nguồn:* `infra/gateway/nginx.conf`, `tests/test_b05_verification.py` (`B05-08`).
33. **Q33: Endpoint thời tiết nhận tọa độ từ client hay server?**  
    - *Ngắn:* Từ server (`_LOCATION_COORDS` theo `court_id` trong DB), client không truyền được tọa độ hay URL ngoài.  
    - *Nguồn:* `services/court-booking-service/app/routers/bookings.py`.
34. **Q34: Làm sao đảm bảo đổi lịch không bị ghi đè lẫn nhau (optimistic concurrency)?**  
    - *Ngắn:* Hỗ trợ `expected_revision` và khóa dòng `BookingOrder FOR UPDATE` trên server.  
    - *Nguồn:* `services/court-booking-service/app/services/operations_service.py`.
35. **Q35: API thanh toán mô phỏng tại quầy xử lý bấm trùng nút bằng cách nào?**  
    - *Ngắn:* Dùng `idempotency_key` trong `POST /api/payments/staff/cash-collect`.  
    - *Nguồn:* `tests/test_b03_business_operations.py` (`W06`).

## Nhóm 8: RabbitMQ & Messaging (Q36–Q40)
36. **Q36: Tại sao hệ thống cần RabbitMQ?**  
    - *Ngắn:* Để tách rời các service (loose coupling), chịu lỗi tạm thời của consumer, và điều phối Saga bất đồng bộ.  
    - *Nguồn:* `docs/academic/CH08_RABBITMQ_AND_EVENTS.md`.
37. **Q37: Điều gì xảy ra nếu RabbitMQ bị tắt giữa lúc khách thanh toán?**  
    - *Ngắn:* `payment-service` vẫn commit thanh toán + `OutboxEvent(PENDING)` vào `payment_db`; khi RabbitMQ bật lại, Outbox worker tự động phát sự kiện để xác nhận đơn và cấp QR.  
    - *Nguồn:* `tests/test_p01_reliability.py`, `tests/test_b03_business_operations.py` (`O11`).
38. **Q38: Poison-pill message (JSON hỏng) xử lý thế nào để không lặp vô tận?**  
    - *Ngắn:* Reject không requeue (`message.reject(requeue=False)`), RabbitMQ định tuyến qua `pickleball.dlx` vào `pickleball.dlq`.  
    - *Nguồn:* `services/*/app/events/rabbitmq.py`.
39. **Q39: Consumer retry bao nhiêu lần trước khi vào DLQ?**  
    - *Ngắn:* Tối đa `3` lần thử với exponential backoff (`0.5 * 2^(attempt-1)`).  
    - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`.
40. **Q40: Hàng đợi legacy trước P01 có tự chuyển sang hàng đợi có DLX được không?**  
    - *Ngắn:* Không tự động nếu broker cũ còn queue thiếu `x-dead-letter-exchange` (sẽ gây `PRECONDITION_FAILED`); cần drain hoặc tạo lại queue versioned.  
    - *Nguồn:* `docs/verification/B05_VERIFICATION_BACKLOG.md`.

## Nhóm 9: Saga & Giao dịch Phân tán (Q41–Q45)
41. **Q41: Hệ thống dùng Choreography Saga hay Orchestration Saga?**  
    - *Ngắn:* Choreography Saga — mỗi service tự phản ứng với sự kiện của service khác qua `pickleball.events`.  
    - *Nguồn:* `docs/diagrams/04-sequence/SEQ_BOOKING_PAYMENT_QR.puml`.
42. **Q42: Điều gì xảy ra nếu thanh toán thành công nhưng xác nhận đặt sân thất bại (ví dụ đơn đã hết hạn hoặc slot xung đột)?**  
    - *Ngắn:* `court-booking-service` ghi `BookingCompensation` và phát `booking.confirmation_failed`; `payment-service` tạo `PaymentCompensation(COMPENSATION_REQUIRED)` và mở `ReconciliationCase`.  
    - *Nguồn:* `docs/diagrams/04-sequence/SEQ_SAGA_AND_COMPENSATION.puml`.
43. **Q43: Điều gì xảy ra nếu một sự kiện thanh toán cũ (`v1`) đến trễ sau khi khách đã đổi lịch sang `v2` (`B05-DEF-02`)?**  
    - *Ngắn:* `confirm_booking_paid` phát hiện `ev_rev < order.booking_revision` (hoặc `ev_rev is None` trên đơn `v2+`), từ chối xác nhận `PAID` và đẩy sang `booking.confirmation_failed` -> `PaymentCompensation` + `ReconciliationCase`.  
    - *Nguồn:* `booking_service.py`, `tests/test_b05_v_acceptance.py` (`FV02`).
44. **Q44: Choreography Saga có đảm bảo ACID toàn cục không?**  
    - *Ngắn:* Không; nó đảm bảo **Eventual Consistency** (nhất quán cuối cùng) kèm cơ chế bù trừ.  
    - *Nguồn:* `docs/academic/CH09_SAGA_AND_DISTRIBUTED_TX.md`.
45. **Q45: Nếu hủy đơn sau khi đã thanh toán, luồng Saga chạy thế nào?**  
    - *Ngắn:* `court-booking-service` hủy đơn & nhả slot -> phát `booking.cancelled` -> `checkin-qr-service` thu hồi vé + lưu `CancelledBooking` -> `payment-service` tạo `RefundTransaction(REQUESTED)` theo chính sách.  
    - *Nguồn:* `SEQ_CANCEL_REFUND_SAGA`.

## Nhóm 10: Outbox & Inbox (Q46–Q50)
46. **Q46: Tại sao Transactional Outbox là bắt buộc?**  
    - *Ngắn:* Để giải quyết bài toán Dual-Write: đảm bảo cập nhật DB nghiệp vụ và lưu sự kiện xảy ra nguyên tử trong cùng 1 transaction PostgreSQL.  
    - *Nguồn:* `docs/academic/CH10_OUTBOX_AND_INBOX.md`.
47. **Q47: Hệ thống có đảm bảo *exactly-once delivery* không?**  
    - *Ngắn:* Không. Tầng truyền tải là **at-least-once delivery**, kết hợp `InboxEvent` để đạt **idempotent business effects** trong DB.  
    - *Nguồn:* `docs/verification/B05_FINAL_ACCEPTANCE.md`.
48. **Q48: Điều gì xảy ra nếu một sự kiện bị gửi trùng 2 lần?**  
    - *Ngắn:* `claim_inbox_event` thực hiện `INSERT ... ON CONFLICT DO NOTHING` với `(consumer_name, event_id)`; lần thứ 2 trả về `False` và bị bỏ qua.  
    - *Nguồn:* `*/app/events/outbox.py`.
49. **Q49: Nếu consumer crash TRƯỚC khi commit transaction DB thì sao?**  
    - *Ngắn:* PostgreSQL rollback cả `InboxEvent` lẫn thay đổi nghiệp vụ; khi RabbitMQ redeliver, consumer vẫn xử lý lại thành công (`FV04`).  
    - *Nguồn:* `tests/test_b05_v_acceptance.py`.
50. **Q50: Nếu consumer commit DB xong nhưng crash TRƯỚC khi `message.ack()` thì sao?**  
    - *Ngắn:* RabbitMQ redeliver message; `claim_inbox_event` thấy `event_id` đã tồn tại nên bỏ qua an toàn, không lặp lại nghiệp vụ.  
    - *Nguồn:* `docs/academic/CH10_OUTBOX_AND_INBOX.md`.

## Nhóm 11: Concurrency & Double-Booking (Q51–Q55)
51. **Q51: Hai khách hàng có thể đặt cùng 1 sân, 1 khung giờ đồng thời không?**  
    - *Ngắn:* Không. Chỉ 1 người thành công (`201`), người còn lại nhận `409 Conflict`.  
    - *Nguồn:* `tests/test_b01_concurrency_security.py`.
52. **Q52: Điều gì xảy ra nếu Redis bị tắt hoàn toàn?**  
    - *Ngắn:* Hệ thống vẫn chống double-booking an toàn nhờ `SELECT ... FOR UPDATE` và `uq_active_court_slot` trên PostgreSQL (`WT21`).  
    - *Nguồn:* `tests/test_b04_weather_integration.py`.
53. **Q53: Tại sao phải dùng Lua script khi mở khóa Redis?**  
    - *Ngắn:* Để kiểm tra nguyên tử `lock_token` trước khi `DEL`, tránh request chậm hết TTL xóa nhầm khóa của request khác.  
    - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`.
54. **Q54: Chỉ mục `uq_active_court_slot` có chặn đặt lại slot đã hủy không?**  
    - *Ngắn:* Không, vì nó là Partial Unique Index chỉ áp dụng `WHERE slot_status IN ('LOCKED', 'BOOKED')`; khi hủy/hết hạn slot chuyển thành `RELEASED`.  
    - *Nguồn:* `services/court-booking-service/app/main.py`.
55. **Q55: Khi đổi lịch giữa 2 sân khác nhau, làm sao tránh deadlock ở PostgreSQL?**  
    - *Ngắn:* Sắp xếp các `court_id` theo thứ tự tăng dần trước khi `SELECT ... FOR UPDATE`.  
    - *Nguồn:* `services/court-booking-service/app/services/operations_service.py`.

## Nhóm 12: Bảo mật & Dependency Audit (Q56–Q60)
56. **Q56: Khách vãng lai (Guest) được xác thực như thế nào để tránh lộ đơn của người khác (IDOR)?**  
    - *Ngắn:* Dùng `X-Guest-Token` ngẫu nhiên 1 lần; DB chỉ lưu `SHA-256` hash + hạn dùng + cờ thu hồi.  
    - *Nguồn:* `services/court-booking-service/app/services/booking_service.py`.
57. **Q57: Nếu Admin khóa tài khoản (`is_active=false`) của một Customer đang có JWT còn hạn thì sao?**  
    - *Ngắn:* `court-booking-service` gọi `/api/auth/internal/users/{id}/status` nên user bị khóa vẫn bị chặn tạo/sửa đơn (`403`).  
    - *Nguồn:* `tests/test_b01_concurrency_security.py`.
58. **Q58: Làm sao chống XSS khi gửi email có tên khách hàng nhập từ form?**  
    - *Ngắn:* Mọi trường chuỗi đều đi qua `html.escape(..., quote=True)` trong `email_service.py`.  
    - *Nguồn:* `tests/test_b05_verification.py` (`B05-08`).
59. **Q59: Kết quả `pip-audit` và `npm audit` có sạch 100% không?**  
    - *Ngắn:* Không. `npm audit` báo 2 moderate trên `react-router-dom 6.30.6` (non-SSR SPA); `pip-audit 2.10.1` báo advisory trên `pyjwt 2.10.1`, `starlette 0.41.3`, `pillow 11.0.0`.  
    - *Giới hạn:* Ghi nhận trung thực là `ACCEPTED_LIMITATION` trên bản đóng băng học thuật.  
    - *Nguồn:* `docs/verification/B05_SECURITY_REVIEW.md`.
60. **Q60: Tại sao không chạy `npm audit fix --force`?**  
    - *Ngắn:* Vì nó ép nâng cấp major lên `react-router-dom@7.18.7`, có nguy cơ phá vỡ routing của ứng dụng đã kiểm thử.  
    - *Nguồn:* `docs/verification/B05_SECURITY_REVIEW.md`.

## Nhóm 13: Vòng đời Tài chính Mô phỏng (Q61–Q65)
61. **Q61: Hai Admin có thể dùng chung 1 giao dịch hoàn tiền thành công để đóng 2 hồ sơ đối soát khác nhau không (`B05-DEF-03`)?**  
    - *Ngắn:* Không. Yêu cầu thứ hai bị chặn `409 Conflict` nhờ khóa cha `PaymentTransaction FOR UPDATE` và trừ `already_allocated`.  
    - *Nguồn:* `services/payment-service/app/services/payment_service.py`, `tests/test_b05_v_acceptance.py` (`FV03`).
62. **Q62: Nếu khách chuyển thiếu hoặc dư tiền trong mô phỏng thì sao?**  
    - *Ngắn:* Thiếu tiền -> giữ chưa thành công & mở `ReconciliationCase(UNDERPAYMENT)`; dư tiền -> vẫn cho `SUCCEEDED` vào sân nhưng mở `ReconciliationCase(OVERPAYMENT)` để hoàn phần dư.  
    - *Nguồn:* `tests/test_b02_financial_lifecycle.py`.
63. **Q63: Tổng số tiền hoàn có thể vượt quá số tiền đã trả không?**  
    - *Ngắn:* Không, luôn bị chặn dưới khóa dòng `PaymentTransaction FOR UPDATE` (`total_after > paid_cap` -> `409`).  
    - *Nguồn:* `create_refund_request` trong `payment_service.py`.
64. **Q64: Chính sách hủy đơn hoàn tiền tính như thế nào?**  
    - *Ngắn:* `>=24h` hoàn 100% (`FULL_24H`), `2h–24h` hoàn 50% (`PARTIAL_2H_24H`), `<2h` hoàn 0% (`NON_REFUNDABLE_LT_2H`), hoặc `ADMIN_EXCEPTION`.  
    - *Nguồn:* `court-booking-service` & `payment_service.py`.
65. **Q65: Thu tiền mặt tại quầy (`SIMULATED_CASH`) khác gì thanh toán online (`MOCK_DEMO`)?**  
    - *Ngắn:* Do `STAFF` thực hiện qua `/api/payments/staff/cash-collect` với `provider='SIMULATED_COUNTER'`, bắt buộc khớp đúng `total_amount` và có `idempotency_key`.  
    - *Nguồn:* `collect_simulated_cash` trong `payment_service.py`.

## Nhóm 14: Vé QR & Check-in (Q66–Q70)
66. **Q66: Điều gì đảm bảo vé QR không bị làm giả?**  
    - *Ngắn:* Chữ ký `HMAC-SHA256` bằng `QR_HMAC_SECRET` kiểm tra qua `hmac.compare_digest`.  
    - *Nguồn:* `services/checkin-qr-service/app/services/checkin_service.py`.
67. **Q67: Vé QR cũ có dùng được sau khi đổi lịch không?**  
    - *Ngắn:* Không. `booking_revision` tăng (`v1 -> v2`), vé `v1` bị từ chối `409` ở `claim-checkin`.  
    - *Nguồn:* `services/court-booking-service/app/routers/bookings.py`.
68. **Q68: Nếu `checkin-qr-service` crash ngay sau khi `court-booking-service` đã ghi `ADMITTED` thì sao (`B05-04`)?**  
    - *Ngắn:* Khi khởi động lại và quét lại đúng `ticket_id`, `claim-checkin` nhận ra `admission_ticket_id == ticket.id`, trả `200 OK (already_admitted_same_ticket=True)` để hoàn tất check-in sạch sẽ.  
    - *Nguồn:* `tests/test_b05_verification.py` (`B05-04`).
69. **Q69: Sau khi đã check-in (`ADMITTED`), khách có thể tự hủy để lấy tiền hoàn không?**  
    - *Ngắn:* Không (`409 Conflict`).  
    - *Nguồn:* `ACT_CANCELLATION_REFUND`, `booking_service.py`.
70. **Q70: Dự án đã quét QR bằng webcam vật lý chưa?**  
    - *Ngắn:* Chưa (`PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED`). Đã test đầy đủ API `/api/checkin/scan` và UI route.  
    - *Nguồn:* `docs/academic/MANUAL_QR_ACCEPTANCE.md`.

## Nhóm 15: Notification & Mailpit (Q71–Q75)
71. **Q71: Tại sao dùng Mailpit thay vì Gmail SMTP hay Brevo?**  
    - *Ngắn:* Để cô lập môi trường học thuật, không cần API key ngoài và không phát tán email thử nghiệm ra Internet.  
    - *Nguồn:* `docs/implementation/B04_NOTIFICATION_FINALIZATION.md`.
72. **Q72: Làm sao xem email vé QR sau khi thanh toán mô phỏng?**  
    - *Ngắn:* Mở Mailpit Web UI tại `http://localhost:8025`.  
    - *Nguồn:* `README.md`.
73. **Q73: Ảnh QR trong email được nhúng như thế nào?**  
    - *Ngắn:* Sinh PNG bằng `qrcode` + `Pillow` trong bộ nhớ và gắn dạng `CID` inline vào `EmailMessage`.  
    - *Nguồn:* `services/notification-service/app/services/email_service.py`.
74. **Q74: Nếu Mailpit dừng tạm thời rồi bật lại thì email có mất không?**  
    - *Ngắn:* Không, RabbitMQ retry và gửi lại khi Mailpit hoạt động (`NT06`).  
    - *Nguồn:* `tests/test_b04_weather_integration.py`.
75. **Q75: Có bao giờ bị gửi trùng 1 email trên Mailpit không?**  
    - *Ngắn:* Có thể xảy ra trong cửa sổ crash hiếm giữa lúc `aiosmtplib.send` thành công và lúc `commit()` `NotificationLog` (không đảm bảo exactly-once SMTP).  
    - *Nguồn:* `docs/academic/CH16_NOTIFICATION_AND_MAILPIT.md`.

## Nhóm 16: Open-Meteo External API (Q76–Q80)
76. **Q76: Lỗi Open-Meteo có làm khách không đặt được sân không?**  
    - *Ngắn:* Không bao giờ. Thời tiết chỉ mang tính tham khảo (`advisory-only`), lỗi mạng/timeout/429 trả HTTP `200` `UNAVAILABLE`.  
    - *Nguồn:* `tests/test_b04_weather_integration.py` (`WT26`, `WT27`).
77. **Q77: Lỗi off-by-one ở B04 được phát hiện và sửa ở B05 như thế nào (`B05-DEF-01`)?**  
    - *Ngắn:* Theo tài liệu Open-Meteo, cả `precipitation_probability` và `precipitation` đều là giá trị giờ liền trước, nên khung `16:00–17:00` phải lấy mẫu tại `17:00` (`(hr+1):00`) chứ không phải `16:00`, và không fallback về `16:00` khi thiếu mẫu cuối.  
    - *Nguồn:* `weather_service.py`, `tests/test_b04_weather_integration.py`.
78. **Q78: Tọa độ trong `weather_service.py` có phải tọa độ GPS thực địa không?**  
    - *Ngắn:* Không, là tọa độ đại diện học thuật cho 3 cơ sở TP.HCM.  
    - *Nguồn:* `services/court-booking-service/app/services/weather_service.py`.
79. **Q79: Cache thời tiết trên Redis hoạt động ra sao?**  
    - *Ngắn:* Fresh TTL `1800s` (`weather:v1:{loc}:days=7`), stale TTL `21600s` (`weather:v1:stale:...`), dùng chung cho mọi sân trong cùng cơ sở (`WT11`).  
    - *Nguồn:* `docs/implementation/B04_WEATHER_CACHE_AND_FAILURE_POLICY.md`.
80. **Q80: Nếu triển khai nhiều replica `court-booking-service`, `_FETCH_LOCKS` có chặn được gọi trùng giữa các replica không?**  
    - *Ngắn:* Không, `_FETCH_LOCKS` là `asyncio.Lock` process-local (đủ cho 1 replica hiện tại); đa replica cần distributed lock.  
    - *Nguồn:* `docs/academic/CH17_OPEN_METEO_WEATHER.md`.

## Nhóm 17: Deployment & Docker (Q81–Q85)
81. **Q81: `docker-compose.prod.yml` khác gì `docker-compose.yml`?**  
    - *Ngắn:* Cô lập trong `pkb-internal` (chỉ mở cổng `18081`), `APP_ENV=production` tắt Swagger & seed demo, `VITE_ENABLE_DEMO_CONTROLS=false`, Redis bật AOF.  
    - *Nguồn:* `docker-compose.prod.yml`.
82. **Q82: Lệnh nào dừng hệ thống mà không làm mất dữ liệu đặt sân?**  
    - *Ngắn:* `docker compose down` (tuyệt đối không thêm `-v`).  
    - *Nguồn:* `README.md`.
83. **Q83: Tại sao phải có `docker-compose.test.yml` riêng (`pkb-test`)?**  
    - *Ngắn:* Để mọi bài kiểm thử phá hoại/restart/fault-injection chạy trên cổng `18080` & volume riêng, bảo vệ 100% dữ liệu của owner.  
    - *Nguồn:* `scripts/verify-b05.ps1`.
84. **Q84: `docker-compose.prod.yml` đã sẵn sàng thương mại chưa?**  
    - *Ngắn:* Chưa; còn thiếu external TLS termination (HTTPS), managed DB/broker HA và cổng thanh toán/email thật.  
    - *Nguồn:* `docs/verification/B05_DEPLOYMENT_ACCEPTANCE.md`.
85. **Q85: Open-Meteo có phải là một container trong Docker Compose không?**  
    - *Ngắn:* Không, nó là dịch vụ REST HTTPS bên ngoài trên Internet.  
    - *Nguồn:* `docs/diagrams/05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml`.

## Nhóm 18: Giám sát (Observability) (Q86–Q90)
86. **Q86: Hệ thống thu thập metric bằng công cụ nào?**  
    - *Ngắn:* `prometheus-client` expose `/metrics` -> Prometheus scrape -> Grafana hiển thị.  
    - *Nguồn:* `infra/prometheus/prometheus.yml`, `*/app/metrics.py`.
87. **Q87: Có những metric nào cho tính năng thời tiết?**  
    - *Ngắn:* `pickleball_weather_requests_total`, `pickleball_weather_provider_requests_total`, `pickleball_weather_cache_hits_total`, `pickleball_weather_provider_failures_total`, `pickleball_weather_provider_duration_seconds`, `pickleball_weather_advisories_total`.  
    - *Nguồn:* `services/court-booking-service/app/metrics.py`.
88. **Q88: Truy vết một giao dịch đi qua nhiều service bằng cách nào?**  
    - *Ngắn:* Dùng `correlation_id` và `causation_id` lưu trong `outbox_events` và `inbox_events` kèm log ứng dụng.  
    - *Nguồn:* `*/app/events/outbox.py`.
89. **Q89: Dự án có dùng Jaeger / OpenTelemetry tracing không?**  
    - *Ngắn:* Không, chỉ dùng Prometheus + Grafana + structured logging.  
    - *Nguồn:* `docs/academic/CH19_OBSERVABILITY.md`.
90. **Q90: Làm sao biết Outbox/Inbox có sự kiện lỗi hoặc trùng lặp?**  
    - *Ngắn:* Theo dõi `EVENTS_RETRY_TOTAL`, `EVENTS_DLQ_TOTAL`, `EVENTS_DUPLICATE_TOTAL` trên Prometheus/Grafana và hàng đợi `pickleball.dlq` trên RabbitMQ `:15672`.  
    - *Nguồn:* `*/app/metrics.py`.

## Nhóm 19: Kiểm thử & Tình huống Lỗi (Q91–Q95)
91. **Q91: Nếu một sự kiện `booking.cancelled` đến `checkin-qr-service` TRƯỚC `booking.confirmed` (out-of-order) thì sao (`B05-06`)?**  
    - *Ngắn:* `revoke_ticket_by_booking` ghi vào `cancelled_bookings`; khi `booking.confirmed` đến sau, `issue_ticket_from_booking_confirmed` thấy đơn trong `cancelled_bookings` nên không cấp vé.  
    - *Nguồn:* `checkin_service.py`, `tests/test_b05_verification.py`.
92. **Q92: Nếu `booking.rescheduled(rev=3)` đến trước `rev=2` thì sao?**  
    - *Ngắn:* Kiểm tra đơn điệu `if ticket.booking_revision >= new_rev: return` sẽ bỏ qua bản `rev=2` cũ hơn.  
    - *Nguồn:* `checkin_service.py`.
93. **Q93: Dữ liệu 5 database có bị mất khi restart cả 5 microservices không (`FV05`)?**  
    - *Ngắn:* Không; đã xác minh số dòng + MD5 checksum 5 DB giống hệt trước và sau restart.  
    - *Nguồn:* `docs/verification/B05_MIGRATION_AND_DATA_INTEGRITY.md`.
94. **Q94: Bộ test Playwright kiểm tra những gì?**  
    - *Ngắn:* Luồng Guest đặt sân + thời tiết + checkout mô phỏng, Staff `/staff/scanner`, Admin `/admin`, và responsive mobile `390x844` không tràn ngang, không lỗi console.  
    - *Nguồn:* `verify_b04_ui.mjs`, `verify_b05_actors.mjs`.
95. **Q95: Tổng thời gian và lệnh tái lập toàn bộ kiểm thử là gì?**  
    - *Ngắn:* `powershell -ExecutionPolicy Bypass -File scripts/verify-b05.ps1` (trên `pkb-test` cô lập).  
    - *Nguồn:* `scripts/verify-b05.ps1`.

## Nhóm 20: Đánh đổi Kiến trúc & Giới hạn (Q96–Q105)
96. **Q96: Tại sao dùng Choreography Saga thay vì Orchestration Saga?**  
    - *Ngắn:* Tránh tạo thêm microservice điều phối thứ 6 (tăng độ phức tạp và SPOF) ở quy mô 5 dịch vụ.  
    - *Nguồn:* `docs/academic/CH09_SAGA_AND_DISTRIBUTED_TX.md`.
97. **Q97: Đánh đổi của Database-per-Service là gì?**  
    - *Ngắn:* Không JOIN SQL liên dịch vụ, phải dùng HTTP hoặc event và chấp nhận Eventual Consistency.  
    - *Nguồn:* `docs/academic/CH06_DATABASE_DESIGN_AND_ERD.md`.
98. **Q98: Đánh đổi của Cache-Aside 30 phút cho thời tiết?**  
    - *Ngắn:* Giảm mạnh số lần gọi Open-Meteo và tránh 429, đổi lại dự báo có thể trễ tối đa 30 phút so với cập nhật mới nhất.  
    - *Nguồn:* `docs/academic/CH17_OPEN_METEO_WEATHER.md`.
99. **Q99: Tại sao giữ `BookingSlot` tách khỏi `BookingOrder`?**  
    - *Ngắn:* Để đánh index duy nhất bán phần `uq_active_court_slot` trên từng `(court_id, play_date, start_hour)` khi một đơn đặt 1–6 giờ liên tiếp.  
    - *Nguồn:* `services/court-booking-service/app/models.py`.
100. **Q100: Tại sao không tự động hủy đơn ngoài trời khi Open-Meteo báo mưa?**  
     - *Ngắn:* Dự báo thời tiết có sai số; tự động hủy sẽ gây mất doanh thu và trải nghiệm xấu nếu trời không mưa hoặc khách vẫn muốn chơi.  
     - *Nguồn:* `docs/academic/CH17_OPEN_METEO_WEATHER.md`.
101. **Q101: Nếu `court-booking-service` không gọi được `sync-revision` sang `payment-service` lúc đổi lịch chưa thanh toán thì sao?**  
     - *Ngắn:* `payment-service` vẫn đồng bộ lại được nhờ consumer lắng nghe sự kiện `booking.rescheduled` qua RabbitMQ Outbox.  
     - *Nguồn:* `services/payment-service/app/services/payment_service.py`.
102. **Q102: Làm sao kiểm chứng không có dữ liệu cá nhân gửi sang Open-Meteo?**  
     - *Ngắn:* `open_meteo.py` chỉ truyền `latitude`, `longitude` cố định và `headers={"Accept": "application/json"}`; test `WT23` kiểm tra không có `Authorization`/`X-Guest-Token`.  
     - *Nguồn:* `tests/test_b04_weather_integration.py`.
103. **Q103: Hệ thống xử lý thế nào nếu khách bấm thanh toán 2 lần cùng lúc?**  
     - *Ngắn:* `uq_payment_provider_tx_id` và kiểm tra trạng thái dưới khóa dòng `PaymentTransaction FOR UPDATE` chống ghi nhận trùng.  
     - *Nguồn:* `tests/test_b02_financial_lifecycle.py`.
104. **Q104: Có thể dùng một tài khoản `STAFF` để gọi API duyệt hoàn tiền hoặc lập lịch bảo trì của `ADMIN` không?**  
     - *Ngắn:* Không, bị `require_roles("ADMIN")` chặn với HTTP `403 Forbidden`.  
     - *Nguồn:* `services/*/app/routers/*.py`.
105. **Q105: Dự án cần làm thêm gì nếu muốn đưa ra vận hành thương mại thật?**  
     - *Ngắn:* Tích hợp cổng thanh toán & email thật, TLS termination, nâng cấp thư viện `pip-audit`/`npm audit`, đa replica + distributed weather lock, đo GPS sân thật, và test webcam vật lý.  
     - *Nguồn:* `docs/academic/CH23_LIMITATIONS_AND_FUTURE.md`.


---

## Bổ sung Bảo vệ Đồ án v1.2 (P01–P04 — Feature Freeze `76c1b9b`)

1. **Tại sao Google Identity Services (OIDC) chỉ cấp quyền `CUSTOMER` và không tự động liên kết (auto-link) tài khoản mật khẩu sẵn có?**
   - Để chống chiếm đoạt tài khoản qua email trùng và giữ tách biệt hoàn toàn đặc quyền `STAFF`/`ADMIN` (chỉ đăng nhập bằng mật khẩu cục bộ `auth_provider='LOCAL'`). Khi phát hiện email đã tồn tại trên `LOCAL` hoặc gắn với `google_sub` khác, `auth-service` trả về `409 Conflict`.
2. **Nonce trong Google Login chống tấn công phát lại (replay) như thế nào?**
   - `GET /api/auth/google/challenge` sinh `nonce` ngẫu nhiên và đặt cookie `HttpOnly` `pkb_g_challenge`, lưu `nonce_hash` + `browser_binding_hash` + `expires_at` vào `google_auth_nonces` (`auth_db`). `POST /api/auth/google` kiểm tra chữ ký/JWKS Google ID token trên server và tiêu thụ nonce nguyên tử (`consumed_at IS NULL`); dùng lại hoặc thiếu cookie đều bị từ chối `401`.
3. **Tại sao `NOTIFICATION_MODE=GMAIL_SMTP` không tự động fallback sang Mailpit khi lỗi?**
   - Hai chế độ cấu hình loại trừ lẫn nhau để tránh ảo giác gửi thành công: khi bật Gmail SMTP, hệ thống kiểm tra `STARTTLS :587`, xác thực chứng chỉ TLS và `ALLOWED_EXTERNAL_RECIPIENTS`; lỗi người nhận ngoài allowlist hoặc lỗi xác thực SMTP được ghi nhận trung thực là `FAILED` và chuyển sang DLQ.
4. **Công suất sử dụng sân (`GET /api/bookings/admin/utilization`) xử lý `NO_SHOW`, `ADMITTED`, bảo trì trùng và mẫu số bằng 0 như thế nào?**
   - Giờ vận hành chuẩn là `05:00–22:00` (17 khung giờ/ngày, `Asia/Ho_Chi_Minh`). Các khoảng bảo trì chồng lấp được khử trùng bằng tập `(court_id, play_date, hour)`. `PAID`, `COMPLETED`, `NO_SHOW` đều tính vào `confirmed_reserved_hours`, nhưng `no_show_hours` được tách riêng (không tính hiện diện) và `admitted_scheduled_hours` ghi rõ là giờ đặt của đơn đã `ADMITTED` (không phải thời gian chơi thực đo). Khi `usable_hours == 0`, API trả về `null` và `utilization_status = "NOT_APPLICABLE"`.
5. **Tại sao `GET /api/payments/admin/financial-summary` tổng hợp từ `PaymentAttempt` thay vì chỉ `PaymentTransaction`?**
   - Vì `PaymentTransaction` chỉ giữ 1 bản ghi tổng hợp và 1 mốc `paid_at` cho mỗi đơn, nên không phản ánh chính xác các lần thu từng phần (`UNDERPAID`), thu trễ (`LATE`), hoặc các đợt thanh toán nhiều ngày khác nhau. Tổng hợp theo `PaymentAttempt` (`SUCCEEDED`, `OVERPAID`, `UNDERPAID`, `DUPLICATE`, `LATE`) giữ nguyên số nguyên VND, loại trừ `FAILED` và webhook replay trùng (`Step 0`), đồng thời hỗ trợ thu ròng âm khi hoàn tiền vượt tiền thu trong kỳ.
6. **Thuật toán gợi ý thay thế (`GET /api/bookings/recommendations`) có phải AI/ML và có giữ chỗ trước không?**
   - Không. Đây là thuật toán xếp hạng tất định 8 tầng (tối đa 5 phương án, chỉ mang tính tham khảo `is_advisory_only=true`, không tạo khóa Redis hay `BookingSlot`). Khi người dùng chọn một gợi ý, giao diện chỉ điền vào form đặt sân và vẫn phải đi qua kiểm tra đồng thời khi bấm đặt.
