# B04-V-PUBLISH — Final Weather Integration Acceptance Report

**Target Branch:** `upgrade/soa-complete`  
**B03 Accepted Baseline:** `ddb64f9cc31e2e32e152ddb6ce44b20ab1ee5ab3` (`soa-b03-checkpoint`)  
**Pre-Commit HEAD:** `666962975c28f92d1f3837c52a6f74a724d0f88c`  
**PostgreSQL Schema Changed:** `POSTGRESQL_SCHEMA_CHANGED = NO`  

---

## 1. Scope & Honesty Boundaries
- **Simulated Financial Operations:** All online payments (`MOCK_DEMO`), counter cash (`SIMULATED_CASH`), and full/partial refunds remain strictly simulated.
- **Local Notification Delivery:** Mailpit (`mailpit:1025`) remains the sole SMTP destination. Brevo and Gmail SMTP were cancelled; zero external emails are sent.
- **Real External API:** Open-Meteo (`https://api.open-meteo.com/v1/forecast`) is the sole external integration, owned by `court-booking-service` as a non-blocking, advisory-only feature.
- **Academic vs Commercial Readiness:** Demo venue coordinates are representative academic coordinates for seeded Ho Chi Minh City locations, not GPS-verified physical sports facilities.

---

## 2. Verification Results (V01–V09)

| Check | Area | Result | Evidence Summary |
|---|---|---|---|
| `V01` | Location Config & Privacy | **PASS** | Server-side `_LOCATION_COORDS` maps 6 bounded keys (`hcmc_q7_ntt` 10.7405/106.7195, `hcmc_q7_pmh` 10.7289/106.7218, `hcmc_thuduc_td` 10.8038/106.7336, `hcmc_q7_default` 10.7350/106.7200, `hcmc_thuduc_default` 10.8038/106.7336, `hcmc_center_demo` 10.7769/106.7009). Production mode enforces `https://api.open-meteo.com` (`verify=True`, `follow_redirects=False`, zero auth/PII headers). |
| `V02` | PostgreSQL Schema Freeze | **PASS** | `pg_dump -U pkb_test_user --schema-only` diffed B03 (`ddb64f9`) vs B04 across all 5 DBs (`auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db`): **0 schema differences** (`POSTGRESQL_SCHEMA_CHANGED = NO`). Weather forecasts live in Redis only. |
| `V03` | Forecast Interval Correctness | **PASS** | `Asia/Ho_Chi_Minh` alignment; `precipitation` shifted to `(hr+1):00` preceding-hour accumulation; `max(prob)`, `sum(precip)`, `min/max(temp)`, `max(wind)`; `None` remains unavailable; thresholds `<30 NONE`, `30–59 CAUTION`, `>=60 RAIN_WARNING`; `5..23` hour validation (`WT03`–`WT06`, `WT18`–`WT20`, `WT24`). |
| `V04` | Cache, Failure & Resource Bounds | **PASS** | Redis `weather:v1:{loc}:days=7` (TTL `1800s`) and `weather:v1:stale:...` (`21600s`); process-local `asyncio.Lock` bounded to 6 location keys (cross-replica lock deferred to B05); max 2 attempts (no retry on 429/4xx/invalid JSON); Redis outage & Open-Meteo outage degrade safely without blocking booking/payment/QR (`WT10`–`WT17`, `WT21`–`WT22`, `WT26`–`WT27`). |
| `V05` | Frontend & Real External API | **PASS** | Live `WT01` Open-Meteo HTTPS `200 OK` in `758 ms` (`Có mưa`, `27.4–28.6°C`, `73%`, `MISS_FETCHED`); `WeatherAdvisoryCard.tsx` uses 150ms debounce + `seqRef` race protection, Open-Meteo attribution, maintenance-filtered indoor alternatives, and non-blocking CTA (`verify_b04_ui.mjs` `B04_UI_VERIFICATION_OK`). |
| `V06` | Mailpit Notification Finalization | **PASS** | Mailpit (`mailpit:1025`) sole SMTP; HTML escaping (`html.escape(..., quote=True)`) preserved; `InboxEvent` dedup + Mailpit stop/start resilience (`NT01`–`NT08`); residual SMTP/DB crash window documented in `B05_VERIFICATION_BACKLOG.md` (not claimed as exactly-once SMTP). |
| `V07` | Diagram Semantic Accuracy | **PASS** | 5 physical ERDs unchanged; Brevo references removed; `SEQ_WEATHER_OPEN_METEO.puml` uses exact `HIT_FRESH`/`MISS_FETCHED`/`STALE_FALLBACK`/`UNAVAILABLE` statuses; Open-Meteo shown as external HTTPS API (not a Docker container). |
| `V08` | PlantUML Validation | **PASS** | `16` `.puml` files, `CHECKONLY_EXIT=0`, `RENDER_EXIT=0`, `41/41` SVG diagram blocks rendered locally via `plantuml-1.2024.8.jar`. |
| `V09` | Regression & Build Verification | **PASS** | `scripts/verify-b04.ps1` (`EXIT=0`), `npm run build` (`EXIT=0`), `docker compose config --quiet` (`EXIT=0`), `git diff --check` (`EXIT=0`), all P01/B01/B02/B02-V/B03/B03-V/B04 suites passed. Physical webcam scanning remains `NOT_RUN` (deferred to B05). |

---

## 3. Reproduction Commands
```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify-b04.ps1
docker compose config --quiet
git diff --check
```
