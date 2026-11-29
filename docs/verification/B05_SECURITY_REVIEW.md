# B05 Security and Dependency Review

**Scope:** Local Pickleball SOA Arena (`upgrade/soa-complete`) — 5 FastAPI microservices, Nginx `api-gateway`, and React/Vite `web-frontend`.

---

## 1. Application Security Controls Verified (`VERIFIED`)

| Control Area | Implementation | Verification Evidence | Status |
|---|---|---|---|
| **JWT & RBAC** | `HS256` JWT validation, `require_roles(...)`, active-user check via `/internal/users/{id}/status` | `test_b01_concurrency_security.py` (30/30), `test_b05_verification.py` (`B05-08` 401/403) | **VERIFIED** |
| **IDOR & Guest Token** | `X-Guest-Token` SHA-256 hash + expiry + revocation; owner `user_id` check on bookings/payments/tickets | `test_b01_concurrency_security.py`, `test_b05_verification.py` (`B05-08` 403) | **VERIFIED** |
| **Internal Route Isolation** | `X-Internal-Key` required on `/internal/*`; Nginx gateway blocks external `/api/*/internal/*` | `test_b05_verification.py` (`B05-08` 403/404) | **VERIFIED** |
| **Webhook & QR Integrity** | HMAC-SHA256 `X-Webhook-Signature` & `QR_HMAC_SECRET` + `booking_revision` enforcement | `test_b02_financial_lifecycle.py`, `test_b03_business_operations.py` | **VERIFIED** |
| **XSS / HTML Escaping** | `html.escape(..., quote=True)` on customer/venue fields in `email_service.py` | `test_b05_verification.py` (`B05-08` + Mailpit) | **VERIFIED** |
| **Weather Upstream Privacy & SSRF** | `_validate_provider_url` locks `https://api.open-meteo.com` in `production`; `verify=True`, `follow_redirects=False`, zero auth/PII headers | `test_b04_weather_integration.py` (`WT23`, `WT24`), `B05-09` prod smoke | **VERIFIED** |
| **Production-Like Hardening** | `APP_ENV=production` rejects weak secrets, disables Swagger `/docs`, disables `SEED_DEMO_USERS`, `VITE_ENABLE_DEMO_CONTROLS=false` | `B05-09` (`pkb-prod-test`: Swagger `404`, demo admin `401`) | **VERIFIED** |

---

## 2. Dependency Audit Results (`ACCEPTED_LIMITATION`)

### Frontend (`npm audit --omit=dev` in `frontend/`)
- **Installed Versions:** `react-router-dom@6.30.6`, `react-router@6.30.6`
- **Command & Exit Code:** `npm audit --omit=dev` -> `EXIT=1`
- **Findings:** `2 moderate` vulnerabilities (`GHSA-wrjc-x8rr-h8h6` open redirect via backslash in `<Link>`/`useNavigate`; `GHSA-337j-9hxr-rhxg` SSR hydration `deserializeErrors()`).
- **Applicability & Disposition:** Application is a pure client-side Vite SPA (no SSR hydration; internal routes only). Suggested remediation (`npm audit fix --force` -> `react-router-dom@7.18.7`) is a breaking major upgrade and was intentionally not forced.

### Python Backend Services (`pip-audit 2.10.1` in isolated temporary venv)
- **Command & Exit Code:** `pip-audit -r services/<svc>/requirements.txt` -> `EXIT=1` for all 5 services (temporary venv removed after audit).
- **Affected Packages:**
  - `pyjwt 2.10.1` (all 5 services): `PYSEC-2026-120`, `PYSEC-2025-183`, `PYSEC-2026-175`–`179`, `PYSEC-2026-4140`–`4183`, `GHSA-pxh4-856f-4h89` (fix versions `2.12.0`–`2.15.0`). Services pin `algorithms=["HS256"]` and validate `exp`/`sub`/`role`.
  - `starlette 0.41.3` (all 5 services via `fastapi`): `PYSEC-2026-1941`, `PYSEC-2026-1942`, `PYSEC-2026-161`, `PYSEC-2026-2280`, `PYSEC-2026-2281`, `PYSEC-2026-248`, `PYSEC-2026-249` (fix versions `0.47.2`–`1.3.1`).
  - `pillow 11.0.0` (`checkin-qr-service`, `notification-service`): `PYSEC-2026-165`, `PYSEC-2026-2249`–`4363`, `CVE-2026-*` (fix versions `12.1.1`–`13.0.0`). Pillow is used solely to *encode* trusted internal QR PNGs (`qrcode.make(...).save(...)`), never to decode untrusted user-uploaded images.
- **Residual Risk:** Accepted academic baseline freeze; compatible upgrades (`pyjwt>=2.15.0`, `fastapi`/`starlette`, `pillow>=13.0.0`) should be applied before any commercial deployment.
