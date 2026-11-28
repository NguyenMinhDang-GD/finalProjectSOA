# B04 Live External API Evidence — Open-Meteo

**Integration Scope:** `court-booking-service` -> Open-Meteo Weather Forecast API (sole external integration in B04; zero API key, zero customer PII, advisory-only).  
**Target Branch:** `upgrade/soa-complete` (uncommitted local B04 changes)  
**Isolated Test Stack:** `pkb-test` (`docker-compose.test.yml`, `http://localhost:18080`)  

---

## 1. Live Backend-to-Open-Meteo Request Summary (`WT01`)

- **Captured At (UTC):** `2026-11-28T15:41:19.577266+00:00` (`2026-11-28T22:41:19+07:00`)
- **Gateway Request:** `GET http://localhost:18080/api/bookings/courts/0ae9ef1d-0ff7-4973-90fe-d06303f1dbb7/weather?play_date=2026-11-29&start_hour=16&end_hour=18`
- **Upstream Endpoint:** `https://api.open-meteo.com/v1/forecast`
- **Upstream Query Parameters:**
  - `latitude=10.7289`, `longitude=106.7218` (server-side mapped coordinates for `Cơ sở Phú Mỹ Hưng`)
  - `hourly=temperature_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m`
  - `timezone=Asia/Ho_Chi_Minh`
  - `forecast_days=7`
  - `temperature_unit=celsius`, `wind_speed_unit=kmh`, `precipitation_unit=mm`
- **Privacy & Security Checks (`WT23`):** Zero `Authorization`, `X-Guest-Token`, `X-Internal-Secret`, customer, or payment headers sent upstream. TLS verification enabled (`verify=True`), redirects disabled (`follow_redirects=False`).
- **HTTP Status:** `200 OK`
- **End-to-End Duration (Cold Cache Miss -> Live Open-Meteo -> Redis Store -> Indoor Court Query):** `758 ms`

---

## 2. Sanitized Live JSON Response (`WT01_LIVE_JSON`)

```json
{
  "court_id": "0ae9ef1d-0ff7-4973-90fe-d06303f1dbb7",
  "court_name": "Sân 03 - Ngoài trời A",
  "court_type": "OUTDOOR",
  "location_name": "Cơ sở Phú Mỹ Hưng — 45 Tân Phú, Khu đô thị Phú Mỹ Hưng, Quận 7, TP.HCM",
  "play_date": "2026-11-29",
  "start_hour": 16,
  "end_hour": 18,
  "forecast_available": true,
  "weather_condition": "Có mưa",
  "temperature_min_c": 27.4,
  "temperature_max_c": 28.6,
  "max_precipitation_probability": 73,
  "total_precipitation_mm": 0.4,
  "max_wind_speed_kmh": 10.5,
  "advisory_severity": "RAIN_WARNING",
  "advisory_message": "Có khả năng mưa trong khung giờ đã chọn (xác suất tối đa 73%). Quý khách có thể cân nhắc sân trong nhà nếu muốn tránh mưa.",
  "provider": "OPEN_METEO",
  "retrieved_at": "2026-11-28T15:41:19.577266+00:00",
  "cache_status": "MISS_FETCHED",
  "freshness_status": "FRESH",
  "attribution": "Dữ liệu thời tiết từ Open-Meteo (open-meteo.com) • Tọa độ minh họa học thuật",
  "indoor_alternatives": [
    {
      "court_id": "6ebbe565-33d8-439b-a448-6da792f1f03e",
      "court_name": "Sân 01 - Trong nhà VIP",
      "branch_name": "Chi nhánh 1 - Khu vực Nam Sài Gòn",
      "location_name": "Cơ sở Nguyễn Thị Thập",
      "total_price": 500000.0
    },
    {
      "court_id": "bc670132-8bb9-4d4f-a906-ad5c2074b097",
      "court_name": "Sân 02 - Trong nhà Tiêu chuẩn",
      "branch_name": "Chi nhánh 1 - Khu vực Nam Sài Gòn",
      "location_name": "Cơ sở Nguyễn Thị Thập",
      "total_price": 500000.0
    }
  ]
}
```

---

## 3. Subsequent Cache Hit & Live Browser Verification

- **`WT10` (Redis Cache Hit):** Immediate repeat query for the same location/date returned `cache_status="HIT_FRESH"`, `freshness_status="FRESH"` without hitting Open-Meteo again.
- **Playwright Live Browser Verification (`verify_b04_ui.mjs`):** Confirmed `/book` renders live Open-Meteo weather (`HTTP 200` on `/api/bookings/courts/{id}/weather?play_date=2026-11-29&start_hour=5&end_hour=6`), rain warning indoor suggestions, non-blocking outage behavior on `/checkout/{booking_code}`, and zero mobile horizontal overflow (`390x844`).
