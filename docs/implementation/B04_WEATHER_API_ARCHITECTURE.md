# B04 — Weather API Architecture

## 1. Ownership & Placement
- Weather integration is implemented inside `court-booking-service` (`app/providers/open_meteo.py` and `app/services/weather_service.py`) without adding a sixth microservice.
- **No PostgreSQL schema changes** (`POSTGRESQL_SCHEMA_CHANGED = NO`): weather forecasts are ephemeral external data cached in Redis rather than persisted in relational tables.
- Core booking, payment, check-in, and notification flows never block on Open-Meteo availability.

## 2. Official Open-Meteo Integration
- Endpoint: `https://api.open-meteo.com/v1/forecast` (server-to-server HTTPS, TLS verified, `follow_redirects=False`).
- Requested hourly variables: `temperature_2m`, `precipitation_probability`, `precipitation`, `weather_code`, `wind_speed_10m`.
- Query parameters: `timezone=Asia/Ho_Chi_Minh`, `temperature_unit=celsius`, `wind_speed_unit=kmh`, `precipitation_unit=mm`, `forecast_days=7`.
- **Academic Non-Commercial Scope**: Intended for academic demonstration; Open-Meteo attribution is displayed in API responses and UI.

## 3. Location Coordinate Mapping
- Existing seeded HCMC locations (`Cơ sở Nguyễn Thị Thập`, `Cơ sở Phú Mỹ Hưng`, `Cơ sở Thảo Điền`, `Quận 7`, `Thủ Đức`) map on the server side to representative academic demo coordinates (`(10.7405, 106.7195)`, `(10.7289, 106.7218)`, `(10.8038, 106.7336)`).
- Unknown locations return `UNAVAILABLE` truthfully. Zero customer GPS or customer addresses are ever transmitted to Open-Meteo.
