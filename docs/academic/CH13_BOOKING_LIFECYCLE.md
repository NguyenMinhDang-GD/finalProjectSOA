# Chương 13 — Vòng đời Nghiệp vụ Đặt sân (Booking Business Lifecycle)

## Mục tiêu học tập
- Nắm vững máy trạng thái độc lập của `BookingOrder.status` và `BookingOrder.admission_status`, cùng các quy tắc giữ chỗ, hết hạn, đổi lịch, walk-in, bảo trì, no-show và hoàn tất.

## Hai trục trạng thái trực giao (`court-booking-service/app/models.py`)
1. **`BookingOrder.status`:** `PENDING_PAYMENT` -> `PAID` -> `COMPLETED` / `NO_SHOW`; hoặc `PENDING_PAYMENT` -> `EXPIRED`; hoặc `PENDING_PAYMENT`/`PAID` -> `CANCELLED`.
2. **`BookingOrder.admission_status`:** `NONE` -> `ADMITTED` (được khóa nguyên tử bởi `/internal/{code}/claim-checkin`).

## Các nghiệp vụ cốt lõi
- **Availability & Tính giá (`booking_service.py`):** Lọc giờ hoạt động (`05:00–23:00`), áp dụng `PricingRule` theo `court_id` + khung giờ thường/cao điểm + ngày thường/cuối tuần, gắn nhãn `MAINTENANCE` nếu trùng `MaintenanceBlock`.
- **Giữ chỗ & Hết hạn (`expire_due_bookings_batch`):** Tạo `BookingOrder(PENDING_PAYMENT, expires_at = now + 15p)` & `BookingSlot(LOCKED)`. Worker chạy định kỳ chuyển đơn quá hạn thành `EXPIRED`, `BookingSlot` thành `RELEASED`, giải phóng Redis lock, phát `booking.expired`.
- **Đổi lịch (`operations_service.py` -> `reschedule_booking`):**
  - Chặn nếu đơn ở trạng thái kết thúc hoặc đã `ADMITTED` (`409`).
  - Khách hàng bị chặn trong vòng 2 giờ trước giờ chơi (`400`), trừ khi có `staff_override`.
  - Đơn `PAID` bắt buộc đổi sang khung giờ có **cùng tổng tiền** (`400` nếu lệch giá); đơn `PENDING_PAYMENT` đồng bộ `expected_amount` & `booking_revision` (`v -> v+1`) sang `payment-service`.
  - Lưu `BookingRescheduleHistory`, `OperationalAuditLog`, phát `booking.rescheduled`.
- **Walk-in (`POST /api/bookings/staff/walk-in`):** Nhân viên tạo đơn tại quầy (`booking_source='WALK_IN'`), cho phép đặt giờ hiện tại đang diễn ra của hôm nay.
- **Bảo trì sân (`create_maintenance_block`):** Khóa dòng `Court FOR UPDATE`, từ chối nếu đã có `BookingSlot` đang `LOCKED`/`BOOKED` (`409`).
- **No-Show & Complete:** `mark_booking_no_show` chuyển đơn `PAID` (`admission_status='NONE'`) sau thời gian ân hạn thành `NO_SHOW`; `complete_booking` chuyển đơn `PAID` đã `ADMITTED` thành `COMPLETED` (hoàn tất sớm bắt buộc `early_completion=True` và lý do >= 5 ký tự).

## Tóm tắt ôn tập
Tách `status` và `admission_status`; đổi lịch tăng `booking_revision`; mọi thay đổi vận hành đều ghi `OperationalAuditLog` và phát sự kiện Outbox.
