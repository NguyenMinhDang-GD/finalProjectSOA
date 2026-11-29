# Chương 11 — Xử lý Đồng thời & Chống Double-Booking

## Mục tiêu học tập
- Trình bày cơ chế bảo vệ 3 lớp chống đặt trùng sân, token sở hữu khóa Redis, Lua compare-and-delete, và fallback khi Redis sập.

## Tại sao không thể chỉ kiểm tra `SELECT` rồi `INSERT`?
Nếu 2 khách hàng A và B cùng bấm đặt Sân 01 lúc `18:00` tại một thời điểm (race condition), cả hai request đều đọc thấy slot còn trống rồi cùng chèn `BookingSlot` -> gây **double-booking**.

## Cơ chế bảo vệ 3 lớp trong `court-booking-service`

### Lớp 1: Redis Distributed Lock với Ownership Token (`app/services/booking_service.py`)
- Mỗi giờ chơi tạo khóa `lock:slot:{court_id}:{play_date}:{hour}` với giá trị là `lock_token` (UUID riêng của request) và TTL 15 giây (`SET key token NX PX 15000`).
- **Tại sao cần Lua script khi mở khóa?** Nếu request A bị treo quá 15s (TTL hết hạn, request B đã chiếm khóa mới), khi A tỉnh dậy mà gọi `DEL key` thẳng thì A sẽ xóa nhầm khóa của B! Do đó hệ thống dùng Lua script so sánh `redis.call("get", KEYS[1]) == ARGV[1]` trước khi `del`.

### Lớp 2: PostgreSQL Row-Level Locking (`SELECT ... FOR UPDATE`)
- Trong DB transaction, service khóa dòng `Court` (`SELECT ... FROM courts WHERE id = :court_id FOR UPDATE`) theo thứ tự xác định (tránh deadlock khi đổi lịch 2 sân khác nhau), kiểm tra `MaintenanceBlock` và `BookingSlot` đang `LOCKED`/`BOOKED`.
- **Fallback khi Redis sập:** Nếu Redis không kết nối được (`RedisError`), hệ thống ghi nhận `redis_degraded` và vẫn tiếp tục dựa vào khóa dòng PostgreSQL + Lớp 3 (`WT21`, `test_b01`).

### Lớp 3: PostgreSQL Partial Unique Index (`uq_active_court_slot`)
- Đây là **tuyến phòng thủ cuối cùng ở tầng CSDL**:
  `CREATE UNIQUE INDEX uq_active_court_slot ON booking_slots (court_id, play_date, start_hour) WHERE slot_status IN ('LOCKED', 'BOOKED');`
- Mọi giao dịch chèn trùng slot đang hoạt động đều bị PostgreSQL từ chối bằng `IntegrityError` -> service rollback và trả `409 Conflict` (cho phép slot `RELEASED` sau khi hủy/hết hạn được đặt lại).

## Áp dụng cho Đổi lịch & Bảo trì (B03)
- `reschedule_booking` khóa `BookingOrder FOR UPDATE`, khóa các `Court` liên quan theo thứ tự ID tăng dần, xin Redis lock cho các slot mới, và giữ nguyên `uq_active_court_slot` trên `booking_slots`.
- `create_maintenance_block` khóa `Court FOR UPDATE`, chặn mọi `BookingSlot` trùng lịch và ngược lại `create_booking` chặn mọi `MaintenanceBlock` trùng giờ.

## Tóm tắt ôn tập
Redis lock giảm xung đột sớm (có Lua ownership); PostgreSQL `FOR UPDATE` + `uq_active_court_slot` là bảo chứng cuối cùng ngay cả khi Redis tắt.
