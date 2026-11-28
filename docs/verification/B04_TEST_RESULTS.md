# B04 Verification & Regression Test Results

**Target Branch:** `upgrade/soa-complete` (uncommitted local B04 changes)  
**PostgreSQL Schema Changed:** `POSTGRESQL_SCHEMA_CHANGED = NO`  
**Isolated Runner:** `powershell -ExecutionPolicy Bypass -File scripts/verify-b04.ps1` (`pkb-test` via `docker-compose.test.yml`, torn down cleanly after execution)  
**Overall Exit Code:** `0`

---

## 1. Frontend Build & Static Checks

- **`npm run build` (`tsc && vite build`):** `EXIT=0` (TypeScript compilation and Vite production bundle succeeded cleanly).
- **`docker compose config --quiet`:** `EXIT=0`.
- **PlantUML Validation (`plantuml-1.2024.8.jar`):** `16` `.puml` files, `CHECKONLY_EXIT=0`, `RENDER_EXIT=0`, `41/41` SVG diagram blocks rendered.

---

## 2. B04 Weather & Notification Test Suite (`tests/test_b04_weather_integration.py`)

**Summary:** `36/36 PASSED` (`WT01`–`WT28`, `NT01`–`NT08`).

| ID Range | Coverage Area | Result | Notes |
|---|---|---|---|
| `WT01`–`WT02` | Live Open-Meteo HTTPS integration & server-side location mapping | **PASS** | `758 ms`, `Có mưa`, `27.4–28.6°C`, `73%` rain, `MISS_FETCHED` -> `FRESH` |
| `WT03`–`WT06` | Hourly normalization, Vietnam TZ + preceding-hour precipitation alignment, multi-hour aggregation, `<30 NONE / 30-59 CAUTION / >=60 RAIN_WARNING` thresholds | **PASS** | Unit + integration verified |
| `WT07`–`WT09` | Indoor court uncluttered behavior & maintenance-excluding indoor alternative recommendations | **PASS** | Maintenance-blocked indoor courts excluded |
| `WT10`–`WT14` | Redis fresh cache hit (`HIT_FRESH`), shared location cache, TTL expiration refresh, `STALE` fallback, `UNAVAILABLE` fallback | **PASS** | Verified with Redis + simulated provider failures |
| `WT15`–`WT20` | Bounded timeouts, HTTP 429 no uncontrolled retry, malformed payload rejection, `null` probability handling, out-of-horizon date, 404 unknown court | **PASS** | All negative/edge paths verified |
| `WT21`–`WT24` | Redis stopped degradation (booking still succeeds via PG lock), `weather_enabled=false`, upstream zero-PII/zero-auth headers, invalid hour range & locked upstream URL | **PASS** | Redis stopped & restarted inside `pkb-test` |
| `WT25`–`WT28` | Frontend sequence/debounce race protection, booking succeeds under weather/cache outage, rain warning causes zero auto-cancel/reschedule/refund/price change, Open-Meteo attribution & freshness | **PASS** | Verified end-to-end |
| `NT01`–`NT08` | Booking confirmation + QR emails in Mailpit (`35` messages), rescheduling, simulated refund, no-show & completion emails, `InboxEvent` deduplication, Mailpit stop/start resilience, Mailpit-only routing, zero raw token/JWT leakage | **PASS** | Mailpit stopped & restarted inside `pkb-test` |

---

## 3. Isolated Playwright Browser E2E (`verify_b04_ui.mjs`)

- **Command:** `node .../verify_b04_ui.mjs` against `pkb-test` (`http://localhost:18080`)
- **Result:** `B04_UI_VERIFICATION_OK` (`EXIT=0`, zero console errors, zero page errors)
- **Verified Flows:**
  1. **Flow A:** `/book` date & slot selection (`05:00–06:00`) -> live `GET /api/bookings/courts/{id}/weather` (`HTTP 200`) -> `WeatherAdvisoryCard` renders live Open-Meteo attribution.
  2. **Flow B:** `RAIN_WARNING` fixture -> renders rain warning banner & `Gợi ý sân trong nhà còn trống`.
  3. **Flow C:** Weather `UNAVAILABLE` outage -> booking form & `POST /api/bookings` + `POST /api/payments/create` succeed cleanly to `/checkout/{code}` (`THANH TOÁN GIẢ LẬP` QR rendered).
  4. **Flow D:** Mobile `390x844` viewport -> zero horizontal overflow (`scrollWidth <= innerWidth + 2`).

---

## 4. Prior Phase Regression Suites (Executed Inside `verify-b04.ps1`)

| Suite | Result |
|---|---|
| `tests/test_p01_reliability.py` | **PASS** |
| `tests/test_b01_concurrency_security.py` | **PASS (30/30)** |
| `tests/test_b02_financial_lifecycle.py` | **PASS (10/10 groups, 0 failed)** |
| `tests/test_b02_v_acceptance.py` | **PASS** |
| `tests/test_b03_business_operations.py` | **PASS (46/46 assertions, 0 failed)** |
| `tests/test_b03_v_acceptance.py` (`V01`, `V03`) | **PASS** |
