# Academic Report Preparation Guide (v1.2 — Feature Freeze `76c1b9b`)

**Official Baseline:** `upgrade/soa-v1.2` (`76c1b9b980d2c6cbacd6a7e06bd2312b8741eaea`) | **Defense Date:** December 3, 2026
**Single Official ERD:** `ERD_CONCEPTUAL` (`docs/diagrams/01-erd/ERD_CONCEPTUAL.puml`)

---

## 1. Nine-Chapter Report Structure & Diagram/Evidence Placement

| Chapter | Title | Required Diagrams | Screenshot / Evidence Placement |
|---|---|---|---|
| **Chapter 1** | Business Analysis and System Requirements | `UC_OVERALL`, `UC_GUEST_AND_CUSTOMER`, `UC_STAFF`, `UC_ADMIN` | Actor/Role matrix, FR/NFR tables |
| **Chapter 2** | System Architecture Design | `ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT` | Nginx Gateway & 5-service topology |
| **Chapter 3** | Database Design | **`ERD_CONCEPTUAL`** *(only 1 ERD in report)* | Schema summary (`auth_db` v1.2 migration) |
| **Chapter 4** | Service Contracts and Security Design | `SEQ_AUTH`, `SEQ_GOOGLE_AUTH` | RBAC matrix, Google OIDC nonce/collision rules |
| **Chapter 5** | Business Process Implementation | `ACT_AUTH`, `ACT_GOOGLE_AUTH`, `ACT_COURT_BOOKING`, `ACT_BOOKING_RECOMMENDATIONS`, `ACT_ADMIN_ANALYTICS`, `SEQ_BOOKING_CREATION`, `SEQ_BOOKING_RECOMMENDATIONS`, `SEQ_ADMIN_ANALYTICS` | `BookingPage` recommendations screenshot, `AdminAnalyticsSection` screenshot |
| **Chapter 6** | Distributed Transactions and Reliability | `SEQ_PAYMENT_AND_TICKET`, `SEQ_CANCEL_REFUND_SAGA`, `SEQ_LATE_PAYMENT_COMPENSATION`, `SM_BOOKING`, `SM_PAYMENT` | Outbox/Inbox & `test_p01_reliability.py` (14/14 PASS) |
| **Chapter 7** | External Integrations and User Interface | `SEQ_WEATHER_OPEN_METEO`, `SEQ_NOTIFICATION_SMTP` | Open-Meteo advisory, VietQR optional `compact2.png` + fallback, Mailpit UI / owner Gmail receipt |
| **Chapter 8** | Testing and Deployment | `ARCH_DEPLOYMENT` | P01–P04 automated test tables + Playwright desktop/mobile screenshots |
| **Chapter 9** | Evaluation, Conclusion, and Future Work | — | Implemented v1.2 scope vs documented limitations & future work |

---

## 2. Requirements & Business Rules Summary

### Functional Requirements (FR)
- **FR-01**: Multi-branch court catalog & availability (`05:00–22:00`, 17 hourly slots/day, `Asia/Ho_Chi_Minh`, 1–6 consecutive hours).
- **FR-02**: Local JWT auth (`CUSTOMER`, `STAFF`, `ADMIN`) & optional Google OIDC Sign-In/Sign-Up (`CUSTOMER` only, `google_auth_nonces`).
- **FR-03**: Concurrency-safe online & walk-in booking (`Redis NX PX + Lua`, `SELECT ... FOR UPDATE`, `uq_active_court_slot`).
- **FR-04**: Deterministic 8-tier alternative court/slot recommendations (`GET /api/bookings/recommendations`, max 5, advisory-only).
- **FR-05**: Simulated online/counter payment, reconciliation cases, and policy-tiered simulated refunds.
- **FR-06**: HMAC-SHA256 QR ticket issuance & atomic admission claim (`claim-checkin`) with `booking_revision`.
- **FR-07**: Dual-mode email notifications (`MAILPIT` default; optional allowlisted `GMAIL_SMTP` STARTTLS :587).
- **FR-08**: Non-blocking Open-Meteo weather advisory with indoor alternatives.
- **FR-09**: Admin maintenance-adjusted court utilization (`<= 31 days`) & receipt-level simulated financial summary (`PaymentAttempt`, `<= 90 days`).

### Non-Functional Requirements (NFR)
- **NFR-01**: Database-per-Service (`auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db`; zero cross-DB SQL joins).
- **NFR-02**: Reliability via Transactional Outbox, Durable Inbox, `SKIP LOCKED`, bounded retries, DLQ (`pickleball.dlq`), and Saga compensation.
- **NFR-03**: Security via Gateway `/internal/*` block, `X-Internal-Key`, HMAC webhooks, rate limiting, XSS escaping, and non-auto-linking Google collision checks.
- **NFR-04**: Strict integer VND arithmetic and explicit simulated-payment labeling.

### Key Business Rules (BR)
- **BR-01**: Operating hours `05:00–22:00`; peak hours `16:00–22:00`; weekend `Sat/Sun`.
- **BR-02**: `Reservation Utilization (%) = confirmed_reserved_hours / usable_hours * 100` (`PAID`, `COMPLETED`, `NO_SHOW`); `NOT_APPLICABLE` (`null`) when `usable_hours == 0`.
- **BR-03**: `Net Simulated Collected (VND) = SUM(PaymentAttempt receipts) - SUM(SUCCEEDED Refunds)` (receipt outcomes: `SUCCEEDED`, `OVERPAID`, `UNDERPAID`, `DUPLICATE`, `LATE`; excludes `FAILED` & duplicate webhook replays; not accounting profit).

---

## 3. Requirement Traceability Matrix (Selected v1.2 Mapping)

| Req ID | Service / Module | API / Event | Verification Evidence |
|---|---|---|---|
| FR-02 | `auth-service` (`auth_service.py`) | `GET /api/auth/google/config`, `/challenge`; `POST /api/auth/google` | `test_p01_google_auth.py` (Migration + `G01–G20` PASS) + owner live Google test |
| FR-04 | `court-booking-service` (`analytics_service.py`) | `GET /api/bookings/recommendations` | `test_p03_analytics_recommendations.py` (`R01–R12` + `P04-V01` PASS) + Playwright |
| FR-07 | `notification-service` (`email_service.py`) | `ticket.issued`, `booking.*`, `refund.*` -> Mailpit / Gmail SMTP | `test_p02_gmail_notifications.py` (`N01–N18` PASS) + owner live Gmail receipt |
| FR-09 | `court-booking-service`, `payment-service` | `GET /api/bookings/admin/utilization`, `GET /api/payments/admin/financial-summary` | `test_p03_analytics_recommendations.py` (`U01–U14`, `F01–F10` + `P04-V03` PASS) + Playwright |

---

## 4. Test Result Summary Table (P04 Feature-Freeze Verification)

| Suite | Scope | Observed Result |
|---|---|---|
| `test_b01_concurrency_security.py` | Redis/Postgres concurrency, RBAC, IDOR, Gateway security | **30/30 PASS** |
| `test_b02_financial_lifecycle.py` | Payment state machine, reconciliation, refunds, audit | **10/10 groups PASS** |
| `test_b02_v_acceptance.py` | B02 acceptance verification | **PASS** |
| `test_b03_business_operations.py` | Reschedule, walk-in, cash collect, maintenance, no-show, complete | **46/46 PASS** |
| `test_b03_v_acceptance.py` | B03 acceptance verification | **PASS** |
| `test_b04_weather_integration.py` | Open-Meteo advisory, cache, stale fallback, Mailpit notifications | **36/36 PASS** |
| `test_b05_verification.py` & `test_b05_v_acceptance.py` | Revision barriers, crash recovery, DLQ | **7/7 PASS** & **PASS** |
| `test_p01_reliability.py` | Outbox/Inbox, RMQ/DB outage recovery, DLQ, SKIP LOCKED | **14/14 PASS** |
| `test_p01_google_auth.py` | `auth_db` migration, nonce replay, collision, RBAC, booking isolation | **PASS** (`Migration` + `G01–G20`) |
| `test_p02_gmail_notifications.py` | Mailpit default, Gmail STARTTLS config/allowlist, retry truthfulness | **PASS** (`N01–N18`) |
| `test_p03_analytics_recommendations.py` | Utilization, recommendations, `05:00–22:00`, `PaymentAttempt` ledger | **PASS** (`U01–U14`, `R01–R12`, `F01–F10`) |
| `frontend` (`tsc && vite build`) & Playwright | Desktop & mobile (`390×844`) UI, partial error `503` | **PASS** (`0` TS errors, `0` overflow) |

*(Note: `test_v11_gaps.py` is not present in `tests/`. Physical webcam QR scanning requires manual camera verification.)*

---

## 5. Implemented Features vs Future Work (Chapter 9)
- **Implemented (v1.2)**: 5 FastAPI microservices, Google OIDC (`CUSTOMER`), Mailpit + allowlisted Gmail SMTP, Open-Meteo weather, VietQR optional image, maintenance-adjusted utilization, deterministic 8-tier recommendations, receipt-level simulated financial summary.
- **Future Work (Not Implemented)**: Real bank/e-wallet payment gateway webhooks, historical `PricingRule`/`Court` snapshot tables for past-capacity auditing, exit-gate physical duration tracking, automated physical camera CI testing, multi-replica distributed weather lock.
