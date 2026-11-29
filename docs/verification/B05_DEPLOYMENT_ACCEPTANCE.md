# B05 Deployment Acceptance Report (Production-Like Profile)

**Compose Configuration Verified:**
- `docker compose config --quiet`: `EXIT=0`
- `docker compose -f docker-compose.prod.yml config --quiet`: `EXIT=0`

---

## 1. Isolated Production-Like Smoke Test (`pkb-prod-test`)

Executed against `docker-compose.prod.yml` with `APP_ENV=production`, strong synthetic secrets, and isolated project `pkb-prod-test` (torn down cleanly via `down -v --remove-orphans`):
- **Gateway Health (`http://localhost:18081/gateway-health`):** `@{status=ok; gateway=nginx}` (`200 OK`)
- **Network Isolation:** Only port `18081` exposed on host; all microservices, PostgreSQL, Redis, RabbitMQ, and Mailpit isolated inside `pkb-internal`.
- **Swagger Disabled:** `GET /api/bookings/docs` -> `404` (`PROD_SWAGGER_BLOCKED=404`).
- **Demo Users Not Seeded:** `POST /api/auth/login` with `admin@pickleball.vn` -> `401` (`PROD_DEMO_ADMIN_NOT_SEEDED=401`).
- **External Open-Meteo HTTPS (`APP_ENV=production`):** `GET /api/bookings/courts/{id}/weather` -> `provider=OPEN_METEO`, `forecast_available=True`, `cache_status=MISS_FETCHED`.
- **Financial & Email Scope:** Payments/refunds/counter cash remain simulated (`MOCK_DEMO` / `SIMULATED_CASH`); Mailpit remains local SMTP destination.

---

## 2. Academic vs Commercial Readiness Boundary
- `docker-compose.prod.yml` provides a production-like isolated academic topology; commercial production deployment would additionally require external TLS termination (reverse proxy / load balancer), managed PostgreSQL/Redis/RabbitMQ, real payment/email providers, and physical venue GPS coordinates.
