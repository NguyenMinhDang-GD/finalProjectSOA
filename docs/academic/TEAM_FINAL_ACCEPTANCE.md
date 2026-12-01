# Hướng dẫn Nghiệm thu Cuối cùng cho Nhóm (Team Final Acceptance v1.1)

- **Nhánh Git chính thức (Enhanced SOA):** `upgrade/soa-complete`
- **Release Tag:** `soa-final-academic-v1.1` *(không chỉnh sửa `main` và không ghi đè các tag `soa-b05-checkpoint`, `soa-final-academic`)*
- **Trạng thái:** `FEATURE_FREEZE = ACTIVE` (chỉ nghiệm thu & hoàn thiện báo cáo/sơ đồ, không thêm tính năng mới)

---

## 1. Tải mã nguồn hoặc cập nhật bản clone hiện có (Windows PowerShell)

### Clone mới:
```powershell
git clone --branch upgrade/soa-complete https://github.com/<owner>/<repo>.git finalProjectSOA
cd finalProjectSOA
git checkout soa-final-academic-v1.1
```

### Cập nhật bản clone đã có:
```powershell
git fetch origin --tags
git checkout upgrade/soa-complete
git pull --ff-only origin upgrade/soa-complete
git checkout soa-final-academic-v1.1
```

---

## 2. Cấu hình môi trường & Tùy chọn VietQR an toàn

1. Tạo file `.env` từ mẫu:
   ```powershell
   Copy-Item .env.example .env
   ```
2. **Mặc định an toàn (`ENABLE_VIETQR_DEMO_IMAGE=false`):** Checkout hiển thị mã QR mô phỏng cục bộ (`PKB-DEMO-PAYMENT|<booking_code>|<amount>`), không gọi dịch vụ ảnh bên ngoài.
3. **Bật hiển thị ảnh VietQR `compact2` minh họa (tùy chọn):** Chỉ bật khi dùng cấu hình demo được chủ dự án cho phép:
   ```env
   PAYMENT_MODE=MOCK_DEMO
   ENABLE_VIETQR_DEMO_IMAGE=true
   VIETQR_BANK_BIN=970422
   VIETQR_ACCOUNT_NO=0123456789
   VIETQR_ACCOUNT_NAME=SAN PICKLEBALL SOA
   ENABLE_DEMO_WEBHOOK=true
   ```
   > **Cảnh báo:** Ảnh VietQR Quick Link (`img.vietqr.io`) chỉ phục vụ hiển thị minh họa. **Không** thực hiện chuyển khoản thật; hệ thống không tự động xác nhận giao dịch ngân hàng. Nếu mất mạng, UI tự động fallback về QR cục bộ.

---

## 3. Khởi động hệ thống bằng Docker Compose

```powershell
docker compose up -d --build
docker compose ps
```
Chờ tất cả container ở trạng thái `healthy`.

### Tài khoản Demo & URLs:
- **Web App:** `http://localhost:8080`
- **Mailpit (SMTP cục bộ):** `http://localhost:8025`
- **Prometheus:** `http://localhost:9090` | **Grafana:** `http://localhost:3000`
- **Customer:** `khachhang@pickleball.vn` / `Customer@123`
- **Staff:** `staff@pickleball.vn` / `Staff@123`
- **Admin:** `admin@pickleball.vn` / `Admin@123`

---

## 4. Kịch bản Nghiệm thu Bắt buộc cho Thành viên Nhóm

1. **Customer Checkout (`MOCK_DEMO`):**
   - Đăng nhập `khachhang@pickleball.vn` -> `/book` -> chọn sân/giờ trống -> `Giữ chỗ 15 phút & Thanh toán`.
   - **Kết quả kỳ vọng:** Trang `/checkout/{code}` hiển thị stepper `01 Giữ chỗ` active, thẻ QR mô phỏng (hoặc VietQR `compact2` nếu bật) + nút **`Giả lập đã thanh toán`**. Bấm nút -> gọi `POST /api/payments/demo-checkout/{code}` (`200`) -> đơn chuyển `PAID`, cả 4 bước stepper hiện dấu tích xanh `completed`, hiển thị vé Check-in QR `PKB1...`.
2. **Guest Checkout (`X-Guest-Token`):**
   - Mở trình duyệt ẩn danh (không đăng nhập) -> `/book` -> điền tên/SĐT/email -> đặt sân -> bấm **`Giả lập đã thanh toán`** -> đơn `PAID`, nhận vé Check-in QR.
3. **Weather Advisory (Open-Meteo):**
   - Tại `/book`, kiểm tra thẻ dự báo thời tiết (`WeatherAdvisoryCard`) hiển thị dữ liệu thực hoặc fallback an toàn khi offline; không bao giờ chặn nút đặt sân.
4. **Phát hành Vé QR & Mailpit:**
   - Mở `http://localhost:8025` -> xác nhận có email `[Pickleball SOA] Vé QR check-in sân` kèm mã QR cho cả đơn Customer và Guest.
5. **Staff Walk-in & Check-in:**
   - Đăng nhập `staff@pickleball.vn` -> `/staff/scanner` -> tạo đơn tại quầy + thu tiền mặt mô phỏng (`SIMULATED_CASH`) -> kiểm tra giao diện quét vé (hoặc kiểm tra qua API `/api/checkin/scan` với `qr_payload`).
6. **Admin Operations:**
   - Đăng nhập `admin@pickleball.vn` -> `/admin` -> kiểm tra danh sách giao dịch, hồ sơ đối soát, duyệt/từ chối hoàn tiền và bảo trì sân.
7. **Prometheus & Grafana:**
   - Mở `http://localhost:9090/targets` (các microservice `UP`) và `http://localhost:3000`.

### Nghiệm thu Tùy chọn (Không bắt buộc với toàn bộ nhóm):
- **Physical Webcam Check-in:** Phụ thuộc phần cứng camera thực tế của từng máy (`PHYSICAL_WEBCAM = NOT_RUN` trong môi trường headless CI; xem `MANUAL_QR_ACCEPTANCE.md`).

---

## 5. Giới hạn đã công bố & Cách báo cáo lỗi thực tế
- Thanh toán, thu tiền mặt, hoàn tiền hoàn toàn mô phỏng; email chỉ vào Mailpit cục bộ; tọa độ thời tiết mang tính đại diện học thuật; chưa bật TLS ngoài.
- Nếu phát hiện lỗi thực tế, ghi rõ: bước tái hiện, URL/endpoint, HTTP status code, log `docker compose logs <service>`, và ảnh chụp màn hình để đối chiếu trên nhánh `upgrade/soa-complete`.


---

## Cập nhật Chấp nhận Học thuật v1.2 (P04 Feature Freeze `76c1b9b`)
- **P01 Google Identity:** Đã nghiệm thu (`test_p01_google_auth.py` PASS + kiểm thử thực tế của chủ dự án).
- **P02 Gmail SMTP & Mailpit:** Đã nghiệm thu (`test_p02_gmail_notifications.py` `N01–N18` PASS + bằng chứng email Gmail thực tế của chủ dự án).
- **P03 Analytics & Recommendations:** Đã nghiệm thu (`test_p03_analytics_recommendations.py` + Playwright UI desktop/mobile PASS).
- **P04 Feature Freeze:** Toàn bộ 12 bộ kiểm thử trong `tests/` (`B01–B05`, `P01–P03`) và `npm run build` đều PASS (`test_v11_gaps.py` không tồn tại trong `tests/`; quét webcam QR vật lý vẫn là bước kiểm thử thủ công).
