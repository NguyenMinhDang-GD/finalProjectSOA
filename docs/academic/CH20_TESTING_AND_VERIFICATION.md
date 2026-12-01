# Chương 20 — Kiểm thử & Xác minh Hệ thống (Testing & Verification)

## Mục tiêu học tập
- Trình bày hệ thống kiểm thử từ P01 đến B05-V, 3 lỗi HIGH phát hiện & sửa trong B05, và phân biệt trung thực `PASS`, `PARTIAL`, `NOT RUN`, `ACCEPTED LIMITATION`.

## Hệ thống bộ kiểm thử tự động (`scripts/verify-b05.ps1`)
Chạy cô lập trên `pkb-test` (`docker-compose.test.yml`, không chạm dữ liệu owner):
1. `npm run build` (`tsc && vite build`): Biên dịch TypeScript & bundle Vite.
2. `tests/test_p01_reliability.py`: Outbox/Inbox, RabbitMQ restart, retry & DLQ.
3. `tests/test_b01_concurrency_security.py` (**30/30**): Chống double-booking đồng thời, Redis lock ownership, RBAC, IDOR, `X-Guest-Token`.
4. `tests/test_b02_financial_lifecycle.py` (**10/10 nhóm**) & `test_b02_v_acceptance.py`: Thanh toán mô phỏng, partial/over/late payment, hoàn tiền & đối soát.
5. `tests/test_b03_business_operations.py` (**46/46**) & `test_b03_v_acceptance.py`: Đổi lịch, walk-in, bảo trì, no-show, complete, `claim-checkin`.
6. `tests/test_b04_weather_integration.py` (**36/36**): Open-Meteo HTTPS live (`WT01`), off-by-one `B05-01` (`WT04`/`WT05`), Redis cache/outage, Mailpit (`NT01`–`NT08`).
7. `tests/test_b05_verification.py` (**7/7**) & `tests/test_b05_v_acceptance.py` (`FV02`, `FV03`, `FV04`): Stale `v1` & legacy missing-revision guard, concurrent refund allocation `[200, 409]`, `checkin-qr-service` crash recovery, out-of-order events, 8-luồng weather concurrency.
8. `tests/test_p01_google_auth.py` (**Migration + `G01–G20`**): Google OIDC `CUSTOMER`-only, nonce replay, email collision, RBAC.
9. `tests/test_p02_gmail_notifications.py` (**`N01–N18`**): Mailpit mặc định, cấu hình Gmail SMTP STARTTLS + allowlist, retry & trạng thái `SENT`/`FAILED`.
10. `tests/test_p03_analytics_recommendations.py` (**`U01–U14`, `R01–R12`, `F01–F10`**): Công suất sử dụng sân (`05:00–22:00`), gợi ý thay thế tất định, tổng hợp tài chính mức `PaymentAttempt`.
11. Playwright E2E (`verify_b04_ui.mjs`, `verify_b05_actors.mjs`, `verify_p03_ui.mjs`): Desktop & Mobile `390x844` với Guest, Staff, Admin.

## 3 Lỗi HIGH phát hiện & sửa trong B05
1. **`B05-DEF-01`:** `precipitation_probability` lấy sai `hr:00` thay vì `(hr+1):00` và fallback sai khi thiếu mẫu cuối -> đã sửa và thêm unit test chặn off-by-one.
2. **`B05-DEF-02`:** `payment.succeeded` trễ (`v1` hoặc thiếu revision) có thể xác nhận nhầm đơn đã đổi lịch `v2` -> đã thêm `booking_revision` và chặn ở `confirm_booking_paid` để đẩy sang `PaymentCompensation`.
3. **`B05-DEF-03`:** Hai admin có thể dùng chung 1 `RefundTransaction(SUCCEEDED)` để đóng 2 `ReconciliationCase` đồng thời -> đã khóa `PaymentTransaction FOR UPDATE` trước và trừ phần `already_allocated`.

## Phân loại trạng thái trung thực
- **PASS:** Toàn bộ suite P01–B05-V trên `pkb-test`, `B05-09` prod smoke (`pkb-prod-test`), Playwright E2E.
- **PARTIAL:** Kiểm thử nâng cấp dữ liệu từ snapshot tiền B01 chưa chạy vì giới hạn dung lượng đĩa; đã xác minh `POSTGRESQL_SCHEMA_CHANGED = NO` + MD5 checksum 5 DB qua restart.
- **NOT RUN:** `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED`.
- **ACCEPTED LIMITATION:** Advisory của `pip-audit 2.10.1` (`pyjwt`, `starlette`, `pillow`) và `npm audit` (`react-router-dom 6.30.6`).

## Tóm tắt ôn tập
Không cộng dồn số assertion một cách gây hiểu nhầm; nêu từng suite, 3 lỗi HIGH B05 đã sửa, và phân loại trung thực PASS/PARTIAL/NOT RUN.
