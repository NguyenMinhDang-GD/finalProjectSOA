# Chương 14 — Thanh toán, Hoàn tiền & Đối soát (Mô phỏng)

## Mục tiêu học tập
- Trình bày toàn bộ luồng thanh toán mô phỏng, xử lý lệch số tiền, chính sách hoàn tiền và cơ chế chống phân bổ trùng hoàn tiền (`B05-DEF-03`).

> **Công bố bắt buộc:** Toàn bộ giao dịch trong `payment-service` sử dụng `SIMULATED_GATEWAY` (`MOCK_DEMO`) và `SIMULATED_COUNTER` (`SIMULATED_CASH`). Không kết nối ngân hàng hay tiền thật.

## Vòng đời Thanh toán & Đối soát (`payment-service/app/services/payment_service.py`)
1. **Khởi tạo (`create_or_get_payment`) & Hiển thị QR (`SimulatedPaymentQRCard`):** Gọi `/api/bookings/internal/{code}/authorize` kiểm tra chủ sở hữu/guest token, tạo `PaymentTransaction(PENDING)` với `expected_amount` và `booking_revision`. Mặc định (`ENABLE_VIETQR_DEMO_IMAGE=false`) hiển thị mã QR mô phỏng cục bộ (`PKB-DEMO-PAYMENT|...`); khi bật `ENABLE_VIETQR_DEMO_IMAGE=true` (ở `MOCK_DEMO` non-prod với cấu hình hợp lệ) sẽ hiển thị ảnh VietQR Quick Link `compact2.png` từ `img.vietqr.io` kèm fallback tự động về QR cục bộ nếu mất mạng. VietQR Quick Link chỉ phục vụ hiển thị minh họa, **không** tự động xác nhận giao dịch ngân hàng.
2. **Thanh toán giả lập cho Customer/Guest (`execute_customer_demo_checkout` -> `POST /api/payments/demo-checkout/{code}`):** Chỉ bật khi `PAYMENT_MODE=MOCK_DEMO`, `ENABLE_DEMO_WEBHOOK=true`, `APP_ENV != production`. Xác thực chủ sở hữu hoặc `X-Guest-Token` (`require_owner=True`), từ chối đơn `EXPIRED`/`CANCELLED`, tự lấy `expected_amount` và `booking_revision` từ server rồi gọi `confirm_payment_idempotent` (`SIMULATED_GATEWAY`). Các kịch bản nâng cao (`UNDERPAID`/`OVERPAID`/`LATE`/`FAILED`) trên `/simulate/{code}` vẫn giới hạn cho `STAFF`/`ADMIN`.
3. **Webhook HMAC & Thử lại (`confirm_payment_idempotent`):**
   - Xác thực `X-Webhook-Signature` (`HMAC-SHA256` trên `booking_code:amount:provider_tx_id`).
   - Ghi nhận từng lần thử vào `PaymentAttempt`, cộng dồn `received_amount`.
   - **Thiếu tiền (`UNDERPAYMENT`):** Giữ trạng thái `FAILED`/`PENDING`, mở `ReconciliationCase(UNDERPAYMENT)`.
   - **Đủ tiền (`EXACT`):** Chuyển `SUCCEEDED`, phát `OutboxEvent(payment.succeeded)` kèm `booking_revision`.
   - **Dư tiền (`OVERPAYMENT`):** Vẫn cho `SUCCEEDED` để khách nhận sân, đồng thời mở `ReconciliationCase(OVERPAYMENT)` cho Admin hoàn phần dư (`OVERPAYMENT_EXCESS`).
   - **Thanh toán trễ / trùng (`LATE_PAYMENT` / `DUPLICATE_PAYMENT`):** Mở `PaymentCompensation` + `ReconciliationCase`.
3. **Thu tiền mặt tại quầy (`collect_simulated_cash`):** Staff thu `SIMULATED_CASH` đúng bằng `total_amount` cho đơn walk-in/online `PENDING_PAYMENT`, hỗ trợ `idempotency_key`.

## Chính sách Hoàn tiền & Chống phân bổ trùng (`B05-DEF-03`)
- **Chính sách hủy:** `FULL_24H` (100%), `PARTIAL_2H_24H` (50%), `NON_REFUNDABLE_LT_2H` (0%), `OVERPAYMENT_EXCESS`, `ADMIN_EXCEPTION` (bắt buộc `admin_override_reason`).
- **Quy trình:** `REQUESTED` -> Admin `approve_refund` -> `APPROVED` -> `execute_refund` -> `SUCCEEDED` (hoặc `FAILED` để thử lại). Tổng tiền hoàn (`REQUESTED`..`SUCCEEDED`) không bao giờ vượt quá `paid_cap` dưới khóa dòng `PaymentTransaction FOR UPDATE`.
- **Sửa lỗi B05-DEF-03 / FV03 (`update_reconciliation_case`):** Để tránh 2 Admin dùng cùng một `RefundTransaction(SUCCEEDED)` để đóng 2 `ReconciliationCase` độc lập cùng lúc, hàm luôn khóa `PaymentTransaction FOR UPDATE` **trước**, sau đó trừ đi `already_allocated` từ các `ReconciliationCase` đã `RESOLVED` trên cùng `booking_code`, chỉ cho phép đóng khi `unallocated_refunded >= required_refund` (ngược lại trả `409 Conflict`).

## Tóm tắt ôn tập
Thanh toán mô phỏng có `PaymentAttempt`, phát hiện lệch số tiền qua `ReconciliationCase`, khóa cha `PaymentTransaction` khi phân bổ hoàn tiền.
