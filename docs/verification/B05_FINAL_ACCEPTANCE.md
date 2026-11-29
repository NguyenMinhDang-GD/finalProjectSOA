# B05-V-PUBLISH — Final Technical Acceptance Report

**Branch:** `upgrade/soa-complete`  
**B04 Checkpoint:** `soa-b04-checkpoint` (`707d79d9d09223216c40664e66bdce8000ab0260`)  
**PostgreSQL Schema Changed:** `POSTGRESQL_SCHEMA_CHANGED = NO`  

---

## 1. FV01–FV10 Verification Summary

| ID | Area | Classification | Summary |
|---|---|---|---|
| `FV01` | Weather Interval Correction | `FIXED_AND_VERIFIED` | Both `precipitation_probability` and `precipitation` sample `(hr+1):00` without `hr:00` fallback (`weather_service.py`, `WT04`/`WT05` off-by-one + missing-boundary proofs, `B04_WEATHER_CACHE_AND_FAILURE_POLICY.md`). |
| `FV02` | Stale Payment Revision & Compensation | `FIXED_AND_VERIFIED` | `payment.succeeded` includes `booking_revision`; `confirm_booking_paid` rejects `ev_rev < order.booking_revision` AND missing `ev_rev` on `v2+` orders -> `booking.confirmation_failed` -> `PaymentCompensation` + `ReconciliationCase` (`test_b05_v_acceptance.py`). |
| `FV03` | Concurrent Refund Allocation Integrity | `FIXED_AND_VERIFIED` | `update_reconciliation_case` locks parent `PaymentTransaction` (`FOR UPDATE`) before locking `ReconciliationCase` and computing `already_allocated`; concurrent multi-case test strictly yields `[200, 409]` (`test_b05_v_acceptance.py`). |
| `FV04` | Outbox / Inbox Crash Boundaries | `VERIFIED` | Verified `claim_inbox_event` rollback on pre-commit crash allows redelivery and post-commit deduplicates duplicates (`test_b05_v_acceptance.py`). At-least-once messaging + residual SMTP/DB crash window preserved accurately. |
| `FV05` | Migration & Data Preservation | `PARTIAL` | `POSTGRESQL_SCHEMA_CHANGED = NO` across all 5 DBs (`pg_dump --schema-only`) + 5-DB MD5 field-level checksum restart idempotency (`FV05_DATA_PRESERVATION_OK=YES`). Pre-B01 historical snapshot upgrade path remains untested (`ACCEPTED_LIMITATION`). |
| `FV06` | Python & Frontend Dependency Audit | `ACCEPTED_LIMITATION` | `pip-audit 2.10.1` (`EXIT=1`: `pyjwt 2.10.1`, `starlette 0.41.3`, `pillow 11.0.0`) and `npm audit --omit=dev` (`EXIT=1`: `react-router-dom 6.30.6` 2 moderate advisories, non-SSR SPA) documented in `B05_SECURITY_REVIEW.md`. |
| `FV07` | Representative Actor Browser Acceptance | `VERIFIED` | `verify_b05_actors.mjs` (`FV07_ALL_ACTORS_OK`) & `verify_b04_ui.mjs` (`B04_UI_VERIFICATION_OK`) passed desktop (`1440x900`) and mobile (`390x844`) with zero console errors and zero horizontal overflow. |
| `FV08` | Physical Webcam Manual Acceptance | `MANUAL_NOT_RUN` | `PHYSICAL_WEBCAM = NOT_RUN — OWNER_MANUAL_VERIFICATION_REQUIRED` (manual checklist for `/staff/scanner` provided). |
| `FV09` | Diagram & Contract Reconciliation | `VERIFIED` | Existing `SEQ_BOOKING_PAYMENT_QR.puml` & `SEQ_SAGA_AND_COMPENSATION.puml` remain semantically accurate; `16` `.puml` files validated (`CHECKONLY_EXIT=0`). |
| `FV10` | Final Regression Acceptance | `VERIFIED` | `scripts/verify-b05.ps1` (`VERIFY_B05_EXIT=0`), `npm run build` (`EXIT=0`), `docker compose config --quiet` (`EXIT=0`), `git diff --check` (`EXIT=0`), `B05-09` prod-like smoke (`pkb-prod-test`). |
