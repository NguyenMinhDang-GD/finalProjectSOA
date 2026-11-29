# Hướng dẫn Kiểm thử Thủ công Webcam Vật lý (Manual QR Acceptance)

**Trạng thái hiện tại:** `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED`

> Hệ thống đã kiểm thử tự động sinh payload QR (`HMAC-SHA256`), xác thực chữ ký và kiểm soát vào sân `POST /api/checkin/scan` ở tầng API (`B03`, `B05-04`), nhưng **chưa** kiểm thử bằng camera/webcam vật lý thực tế. Không được ghi nhận là đã kiểm thử webcam nếu chưa thực hiện trực tiếp quy trình dưới đây.

## 1. Điều kiện tiên quyết
- **Route giao diện quét QR:** `http://localhost:8080/staff/scanner` (hoặc qua HTTPS tunnel nếu quét trên điện thoại, vì trình duyệt di động yêu cầu HTTPS cho `navigator.mediaDevices.getUserMedia`).
- **Tài khoản đăng nhập:** `staff@pickleball.vn` / `Staff@123` (hoặc `admin@pickleball.vn` / `Admin@123`).
- **Đơn đặt sân hợp lệ:** Đơn ở trạng thái `PAID`, khung giờ chơi đang hoạt động (cho phép vào sân sớm **30 phút** trước `start_hour` đến hết `end_hour` theo múi giờ `Asia/Ho_Chi_Minh`).
- **Phần cứng:** Laptop có webcam hoặc điện thoại có camera + một màn hình thứ 2 hiển thị ảnh QR vé.

## 2. Checklist Kiểm thử Thủ công
1. [ ] Đăng nhập với tài khoản `STAFF` và mở `/staff/scanner`.
2. [ ] Cấp quyền truy cập Camera (`Allow`) khi trình duyệt hỏi.
3. [ ] Tạo một đơn `PAID` cho khung giờ hiện tại (hoặc walk-in + thu tiền mặt mô phỏng) và mở ảnh QR vé ở thiết bị khác (từ `/checkout/{code}` hoặc email Mailpit `http://localhost:8025`).
4. [ ] Đưa mã QR vào khung quét của webcam vật lý -> xác nhận UI báo **`Check-in thành công`** (`CHECKED_IN`).
5. [ ] Đưa lại đúng mã QR đó vào webcam lần 2 -> xác nhận bị từ chối với thông báo vé đã sử dụng (`409 Conflict`).
6. [ ] Đổi lịch một đơn `PAID` khác (tạo vé `v2`) và đưa mã QR cũ (`v1`) hoặc mã QR của đơn đã hủy (`CANCELLED`) vào webcam -> xác nhận bị từ chối.

## 3. Phương án Minh họa Dự phòng (Không cần Camera)
- Trong phần mềm hiện tại **không** có ô nhập tay payload QR trên giao diện `/staff/scanner` (chỉ quét qua `html5-qrcode`). Nếu phòng bảo vệ không có camera hoặc thiếu HTTPS trên di động, sinh viên có thể minh họa phần xác thực vé của `checkin-qr-service` qua **Swagger UI** (`http://localhost:8080/api/checkin/docs` -> `POST /api/checkin/scan` với `qr_data` sao chép từ ticket), đồng thời nêu rõ đây là kiểm thử API chứ không thay thế webcam vật lý.
