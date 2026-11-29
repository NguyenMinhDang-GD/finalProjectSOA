# Chương 17 — Tích hợp Open-Meteo External REST API

## Mục tiêu học tập
- Giải thích kiến trúc gọi API thời tiết ngoài thực tế, lỗi off-by-one B05-01 và cách sửa, chiến lược cache Redis, và nguyên tắc không bao giờ chặn đặt sân.

## Kiến trúc & Bảo mật (`open_meteo.py` & `weather_service.py`)
- **Endpoint duy nhất bên ngoài:** `https://api.open-meteo.com/v1/forecast` (miễn phí học thuật/phi thương mại, không cần API key).
- **Ánh xạ tọa độ phía server (`_LOCATION_COORDS`):** Chỉ 6 khóa địa điểm TP.HCM cố định (tọa độ minh họa học thuật, không phải tọa độ GPS đo đạc thực địa). Không phụ thuộc GPS của khách hàng và không gửi bất kỳ địa chỉ khách hàng, JWT, guest token hay mã đơn nào ra ngoài (`WT23`).
- **Khóa URL & TLS:** Khi `APP_ENV=production`, `_validate_provider_url` bắt buộc `https://api.open-meteo.com`, bật `verify=True`, tắt `follow_redirects`, timeout kết nối `2.0s` / đọc `3.0s`, tối đa 1 lần retry (chỉ cho 5xx/timeout/network error, không retry 429/4xx).

## Sửa lỗi B05-01: Ngữ nghĩa Preceding-Hour của Open-Meteo
- Theo tài liệu chính thức Open-Meteo, `temperature_2m`, `wind_speed_10m`, `weather_code` là giá trị **tức thời** tại `hr:00`; còn cả **`precipitation` VÀ `precipitation_probability`** đều biểu thị **giờ liền trước** (preceding hour).
- **Lỗi cũ ở B04:** `precipitation_probability` lấy nhầm ở `hr:00` và `hourly.get(next_key) or entry` tự lùi về `hr:00` nếu thiếu mốc cuối.
- **Bản sửa B05-01:** Cho khung `[hr:00, (hr+1):00)`, cả `precipitation` và `precipitation_probability` đều lấy từ `(hr+1):00` (`next_key`, hoặc ngày hôm sau `00:00` nếu `hr==23`) và **không fallback về `hr:00`** nếu thiếu mẫu biên cuối.
- **Ngưỡng cảnh báo:** `< 30%` -> `NONE`; `30–59%` -> `CAUTION`; `>= 60%` -> `RAIN_WARNING` (kèm gợi ý sân `INDOOR` còn trống, loại trừ sân đang `MaintenanceBlock`). Giá trị `None` giữ nguyên không khả dụng, không biến thành `0`.

## Cache Redis & Suy giảm duyên dáng (Graceful Degradation)
- Fresh key `weather:v1:{loc}:days=7` (`1800s`), stale key `weather:v1:stale:{loc}:days=7` (`21600s`), khóa `asyncio.Lock` theo `location_key` (giới hạn 1 replica).
- Nếu Open-Meteo lỗi hoặc Redis tắt: trả `STALE` hoặc `UNAVAILABLE` (`HTTP 200`, `forecast_available=false`). **Đặt sân, thanh toán, đổi lịch vẫn hoạt động 100%.**

## Tóm tắt ôn tập
Open-Meteo HTTPS không PII, fix `B05-01` `(hr+1):00` cho cả xác suất mưa & lượng mưa, Redis fresh/stale cache, advisory-only không bao giờ chặn đặt sân.
