# B05 Migration and Database Integrity Report

**`POSTGRESQL_SCHEMA_CHANGED = NO`** (across B03 `ddb64f9` -> B04 `707d79d` -> B05).

---

## 1. Five-Database Schema Verification (`pg_dump -U pkb_test_user --schema-only`)

Normalized schema-only dumps comparing accepted B03 (`ddb64f9cc31e2e32e152ddb6ce44b20ab1ee5ab3`) and current B05 across all five logical databases:
- `auth_db`: **IDENTICAL** (`13` lines)
- `booking_db`: **IDENTICAL** (`241` lines)
- `payment_db`: **IDENTICAL** (`206` lines)
- `checkin_db`: **IDENTICAL** (`72` lines)
- `notification_db`: **IDENTICAL** (`28` lines)

All B05/B05-V fixes use existing columns and tables without altering any PostgreSQL schema.

---

## 2. Restart Idempotency & Field-Level Data Preservation (`FV05`)

Executed on populated `pkb-test` across all 5 logical databases before and after restarting all 5 microservices (`auth-service`, `court-booking-service`, `payment-service`, `checkin-qr-service`, `notification-service`):
- `auth_db` (`users` count + MD5 of `email:role:is_active`): `5:b074edc9a428ed96035f0410c2437b42` -> **IDENTICAL**
- `booking_db` (`booking_orders` count + MD5 of `booking_code:status:booking_revision:total_amount`): `3:4a4ccbb8a39cdf8cb1fc59adc1293896` -> **IDENTICAL**
- `payment_db` (`payment_transactions` count + MD5 of `booking_code:status:expected_amount:received_amount`): `3:b0ca655eab855cd8d1ceff76f7b450ce` -> **IDENTICAL**
- `checkin_db` (`checkin_tickets` count + MD5 of `booking_code:status:booking_revision`): `3:945fc95e5c2ee710422bae014a8ddfbb` -> **IDENTICAL**
- `notification_db` (`notification_logs` count + MD5 of `booking_code:status`): `4:dde1fb3bdede5db0cddeafe1ac9fb4ba` -> **IDENTICAL**

---

## 3. Supported Upgrade & Untested Path Limitation (`PARTIAL` for pre-B01 snapshots)
- **Supported Academic Paths:** Clean installation (`docker compose up`) and B03 -> B04 -> B05 forward startup are verified.
- **Untested Path:** Sequential historical snapshot dump/restore from original B00 -> B01 -> B02 -> B03 -> B05 was not executed due to C: drive storage constraints (~10 GB free). Additive startup DDL does not provide automated downgrade scripts; rollbacks require restoring a pre-upgrade PostgreSQL backup.
- Owner databases (`finalprojectsoa_pg_data`) were never modified.
