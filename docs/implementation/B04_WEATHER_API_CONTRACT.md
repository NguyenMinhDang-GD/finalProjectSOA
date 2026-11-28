# B04 — Weather API Contract

## Endpoint
`GET /api/bookings/courts/{court_id}/weather?play_date=YYYY-MM-DD&start_hour=16&end_hour=18`

- **Authorization**: Public read access matching `/api/courts/availability`, subject to Nginx `read_limit`.
- **Validation**: `court_id` (`UUID`), `6 <= start_hour < end_hour <= 22`.

## Response (`WeatherAdvisoryResponse`)
- `court_id`, `court_name`, `court_type` (`INDOOR` | `OUTDOOR`), `location_name`
- `play_date`, `start_hour`, `end_hour`
- `forecast_available` (`bool`)
- `weather_condition`, `temperature_min_c`, `temperature_max_c`, `max_precipitation_probability`, `total_precipitation_mm`, `max_wind_speed_kmh`
- `advisory_severity`: `NONE` | `CAUTION` | `RAIN_WARNING` | `UNAVAILABLE`
- `advisory_message` (probabilistic Vietnamese text; never forces cancellation or price changes)
- `provider` (`OPEN_METEO`), `retrieved_at`, `cache_status` (`HIT_FRESH` | `MISS_FETCHED` | `STALE_FALLBACK` | `UNAVAILABLE` | `OUT_OF_HORIZON` | `DISABLED`), `freshness_status` (`FRESH` | `STALE` | `UNAVAILABLE`)
- `attribution`: Open-Meteo academic attribution string
- `indoor_alternatives`: Up to 3 available `INDOOR` courts from `get_availability()` (excluding maintenance-blocked courts) when an `OUTDOOR` court receives `RAIN_WARNING`.
