# B04 — Weather Cache, Time Alignment & Failure Policy

## 1. Vietnam Timezone & Interval Alignment
- All timestamps are requested in `Asia/Ho_Chi_Minh`.
- For booking interval `[start_hour, end_hour)` on `play_date`:
  - Instantaneous variables (`temperature_2m`, `wind_speed_10m`, and `weather_code`) are sampled at `hr:00` across `hr in range(start_hour, end_hour)`.
  - Open-Meteo `precipitation` and `precipitation_probability` both refer to the preceding hour, so playing hour `[hr:00, (hr + 1):00)` samples `(hr + 1):00` (or next day `00:00` for `hr == 23`) without falling back to `hr:00` if the end-boundary sample is missing.
- Null `precipitation_probability` values are never treated as `0`; missing hours/out-of-horizon dates return `forecast_available=False`, `advisory_severity="UNAVAILABLE"`.

## 2. Redis Caching
- Fresh cache key: `weather:v1:{location_key}:days={forecast_days}` (`WEATHER_CACHE_TTL_SECONDS=1800`).
- Stale fallback key: `weather:v1:stale:{location_key}:days={forecast_days}` (`WEATHER_STALE_MAX_SECONDS=21600`).
- Shared by all courts at the same configured location; zero customer PII in keys; isolated from B01 slot lock keys (`lock:court:...`).
- Per-location `asyncio.Lock` prevents cache-stampede upstream calls.

## 3. Timeouts, Retries & Graceful Degradation
- Fixed trusted URL (`settings.weather_base_url`), `connect=2s`, `read=3s`, `follow_redirects=False`, max 1 retry on timeout/5xx, zero retries on `429` or `4xx`.
- Degradation order: Fresh cache (`HIT_FRESH`) → Live Open-Meteo (`MISS_FETCHED`) → Stale cache (`STALE_FALLBACK`) → Truthful `UNAVAILABLE` (booking CTA never blocked).
- Redis outages fall back to bounded direct fetch while PostgreSQL `Court` `FOR UPDATE` continues protecting booking concurrency.
