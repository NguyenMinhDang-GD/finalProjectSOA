# Diagram Changelog & Future Impact Convention

## Purpose
This changelog tracks structural, behavioral, and contract changes across phases on `upgrade/soa-complete` so team members only update affected diagrams instead of redrawing the entire system.

---

## Baseline: B03 (v1.0-b03-verified)
- **Target Branch:** `upgrade/soa-complete`
- **Accepted B03 Baseline Commit:** `ddb64f9cc31e2e32e152ddb6ce44b20ab1ee5ab3` (`soa-b03-checkpoint`)
- **Added Diagrams:**
  - `01-erd/ERD_CONCEPTUAL.puml`, `ERD_AUTH_DB.puml`, `ERD_BOOKING_DB.puml`, `ERD_PAYMENT_DB.puml`, `ERD_CHECKIN_DB.puml`, `ERD_NOTIFICATION_DB.puml`
  - `02-use-case/UC_OVERALL.puml`, `UC_BY_ACTOR.puml`
  - `03-activity/ACT_CUSTOMER_FLOWS.puml`, `ACT_OPERATIONS_FLOWS.puml`
  - `04-sequence/SEQ_BOOKING_PAYMENT_QR.puml`, `SEQ_SAGA_AND_COMPENSATION.puml`, `SEQ_OPERATIONS_B03.puml`
  - `05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml`, `ARCH_STATE_MACHINES.puml`
- **Key Entities & Attributes Established:**
  - `booking_orders` extended with `booking_source`, `booking_revision`, `no_show_at`, `no_show_by`, `completed_at`, `completed_by`.
  - New `booking_db` tables: `booking_reschedule_history`, `maintenance_blocks`, `operational_audit_logs`.
  - `payment_transactions` extended with `payment_method`, `booking_revision`, `collected_by`, `collected_at`.
  - `checkin_tickets` extended with `booking_revision`; `notification_logs` dropped `uq_notification_sent_booking`.
- **Key Workflows, APIs & Events:**
  - Rescheduling (`/reschedule-quote`, `/reschedule`, `/reschedule-history`, `booking.rescheduled`)
  - Walk-in & Simulated Counter Cash (`/staff/walk-in`, `/staff/cash-collect`)
  - Court Maintenance (`/maintenance`, `/admin/maintenance`, `/admin/maintenance/{id}/cancel`, `court.maintenance_scheduled`, `court.maintenance_cancelled`)
  - Operational Lifecycle (`/staff/{code}/no-show`, `/staff/{code}/complete`, `booking.no_show`, `booking.completed`)

---

## Phase: B04 (v1.0-b04-local)
- **Target Branch / Baseline Commit:** `upgrade/soa-complete` @ `666962975c28f92d1f3837c52a6f74a724d0f88c` (uncommitted local B04 changes)
- **PostgreSQL Schema Changed:** `POSTGRESQL_SCHEMA_CHANGED = NO`
- **Added Diagrams:**
  - `04-sequence/SEQ_WEATHER_OPEN_METEO.puml` (`SEQ_WEATHER_OPEN_METEO`)
  - `ACT_WEATHER_ADVISORY` block in `03-activity/ACT_CUSTOMER_FLOWS.puml`
- **Modified Diagrams:**
  - `02-use-case/UC_OVERALL.puml` (added `UC_WEATHER` extending `UC_BOOK` and `UC_RESCHED`)
  - `02-use-case/UC_BY_ACTOR.puml` (added `UC9` Weather Advisory for Guest/Customer)
  - `03-activity/ACT_CUSTOMER_FLOWS.puml` (added `ACT_WEATHER_ADVISORY`)
  - `05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml` (added external Open-Meteo HTTPS API node; Redis Weather Cache label)
- **Unaffected Diagrams (now final against `ddb64f9` since Brevo & schema changes are out of scope):**
  - `01-erd/*` (`ERD_CONCEPTUAL`, `ERD_AUTH_DB`, `ERD_BOOKING_DB`, `ERD_PAYMENT_DB`, `ERD_CHECKIN_DB`, `ERD_NOTIFICATION_DB`)
  - `03-activity/ACT_OPERATIONS_FLOWS.puml`
  - `04-sequence/SEQ_BOOKING_PAYMENT_QR.puml`, `SEQ_SAGA_AND_COMPENSATION.puml`, `SEQ_OPERATIONS_B03.puml`
  - `05-architecture/ARCH_STATE_MACHINES.puml`
- **Changed Entities & Attributes:** None (`POSTGRESQL_SCHEMA_CHANGED = NO`). Weather forecasts cached in Redis (`weather:v1:{location}:days={n}` and `weather:v1:stale:...`).
- **Changed Business Workflows:** Added non-blocking Open-Meteo weather advisory and indoor court alternative suggestions during booking and rescheduling. Mailpit finalized as sole SMTP server; Brevo & Gmail SMTP cancelled.
- **Changed API Contracts:** Added `GET /api/bookings/courts/{court_id}/weather` (`WeatherAdvisoryResponse`).
- **Changed Event Contracts:** None.

---

## Standard Template for Future Phases (e.g., B04)

```markdown
## Phase: <PHASE_ID> (<REVISION_TAG>)
- **Target Branch / Commit:** `upgrade/soa-complete` @ `<commit-sha>`
- **Added Diagrams:** ...
- **Modified Diagrams:** ...
- **Unaffected Diagrams:** ...
- **Changed Entities & Attributes:** ...
- **Changed Relationships:** ...
- **Changed Business Workflows:** ...
- **Changed API Contracts:** ...
- **Changed Event Contracts:** ...
```

## Release v1.1 Reconciliation (`soa-final-academic-v1.1`)
- `UC_BY_ACTOR.puml` (`UC_GUEST_AND_CUSTOMER`): Added `POST /api/payments/demo-checkout/{code}` to `UC5`.
- `SEQ_BOOKING_PAYMENT_QR.puml` (`SEQ_PAYMENT_AND_TICKET`): Added optional `ENABLE_VIETQR_DEMO_IMAGE=true` (`img.vietqr.io compact2.png` display-only) note and Customer/Guest `POST /api/payments/demo-checkout/{code}` (`require_owner=true`, `MOCK_DEMO` non-prod) branch alongside signed webhook.
- `ARCH_SYSTEM_COMPONENT_DEPLOY.puml` (`ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT`): Added optional `VietQR Quick Link (img.vietqr.io, Optional Display-Only)` external dependency with offline fallback.
- All other 13 `.puml` files (ERD, `UC_OVERALL`, `ACT_*`, `SEQ_OPERATIONS_B03`, `SEQ_SAGA_AND_COMPENSATION`, `SEQ_WEATHER_OPEN_METEO`, `ARCH_STATE_MACHINES`, `ARCH_DEPLOYMENT`) remain semantically accurate with no structural changes required.
