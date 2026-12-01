# P05 — Architectural Diagram Source of Truth & Traceability (v1.2)

**Branch:** `upgrade/soa-v1.2`
**Technical Freeze Checkpoint:** `76c1b9b980d2c6cbacd6a7e06bd2312b8741eaea`
**Protected v1.1 Release Tag:** `soa-final-academic-v1.1` (`0eac71cd0a44d90e46c993e7817c2c296ece7232`)
**Published `origin/main`:** `75221f47c95478d1c7ffbef2504186c9d443e803`
**Schema Status:** Only `auth_db` changed in v1.2 (P01: `users.auth_provider`, `users.google_sub`, nullable `users.password_hash`, `google_auth_nonces`). Zero schema changes in P02, P03, or P04.
**Official Report ERD:** **`ERD_CONCEPTUAL`** (`docs/diagrams/01-erd/ERD_CONCEPTUAL.puml`) is the **single** overall Distributed ERD figure for the academic report (`REPORT_ERD_COUNT = 1`). Per-service ERDs (`ERD_AUTH_DB`, `ERD_BOOKING_DB`, `ERD_PAYMENT_DB`, `ERD_CHECKIN_DB`, `ERD_NOTIFICATION_DB`) are **supplementary reference material only**.

---

## 1. PlantUML Syntax & Rendering Verification Status

- Validated and rendered locally with **PlantUML `v1.2024.8`**, **Java `26.0.2.1`**, and **Graphviz `dot.exe`**:
  - `java -jar plantuml-1.2024.8.jar -tpng -o <local-artifact-dir> "docs/diagrams/**/*.puml"` → `EXIT_CODE=0`
  - **17 `.puml` files / 48/48 diagram blocks rendered**, `0` errors.

---

## 2. Physical Foreign Keys vs Cross-Service Logical References

- **Physical FKs** exist **only** inside `booking_db`:
  - `locations.branch_id` → `branches.id`
  - `courts.location_id` → `locations.id`
  - `booking_orders.court_id` → `courts.id`
  - `booking_slots.booking_id` → `booking_orders.id` (`ON DELETE CASCADE`)
  - `booking_slots.court_id` → `courts.id`
  - `maintenance_blocks.court_id` → `courts.id`
- **Intra-DB Logical References (no DB FK)**:
  - `auth_db`: `google_auth_nonces` has **no** FK to `users`.
  - `booking_db`: `booking_reschedule_history.booking_id`, `booking_compensations.booking_code`, `operational_audit_logs.entity_id`.
  - `payment_db`: `payment_attempts.payment_id`, `reconciliation_cases.payment_id`, `refund_transactions.payment_id`, `payment_compensations.payment_id`, `financial_audit_logs.booking_code`.
- **Cross-Service Logical References (dashed in `ERD_CONCEPTUAL`)**:
  - `booking_db.booking_orders.user_id` → `auth_db.users.id` (optional for Guest)
  - `payment_db.payment_transactions.(booking_id, booking_code)` → `booking_db.booking_orders.(id, booking_code)`
  - `checkin_db.checkin_tickets.(booking_id, booking_code)` → `booking_db.booking_orders.(id, booking_code)`
  - `checkin_db.cancelled_bookings.booking_code` → `booking_db.booking_orders.booking_code`
  - `notification_db.notification_logs.booking_code` → `booking_db.booking_orders.booking_code`
