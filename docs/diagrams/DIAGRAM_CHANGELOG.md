# Diagram Changelog (v1.1 -> v1.2 P05)

## 2026-12-01 — P05 Synchronization (Release v1.2, Technical Freeze `76c1b9b`)

1. **Use Cases (`UC_OVERALL.puml`, `UC_BY_ACTOR.puml`)**:
   - Added Google OIDC Sign-In / Sign-Up (`CUSTOMER` only) for `Guest` / `Customer`; kept `Staff` / `Admin` strictly on local password login.
   - Added Alternative Slot Recommendations (`<<extend>>` on booking when slot unavailable) and Admin Court Utilization & Simulated Financial Analytics (`A9`, `A10`).
   - Corrected UML relationships (removed chronological `<<extend>>` arrows between independent use cases; added external supporting actors `Google Identity (OIDC)` and `Open-Meteo Weather API`).
   - **Action**: Replace all previous v1.1 Use Case figures with the updated `UC_OVERALL`, `UC_GUEST_AND_CUSTOMER`, `UC_STAFF`, and `UC_ADMIN`.

2. **Distributed ERD (`ERD_CONCEPTUAL.puml`, `ERD_AUTH_DB.puml`)**:
   - Designated `ERD_CONCEPTUAL` as the **single official Distributed ERD** (`REPORT_ERD_COUNT = 1`).
   - Added `users.auth_provider`, `users.google_sub`, nullable `users.password_hash`, and `google_auth_nonces` (with no FK to `users`) plus `payment_attempts` and `outbox_events`/`inbox_events` reliability tables.
   - **Action**: Replace v1.1 Distributed ERD in Chapter 3 with `ERD_CONCEPTUAL`.

3. **Activity Diagrams (`ACT_CUSTOMER_FLOWS.puml`, `ACT_OPERATIONS_FLOWS.puml`)**:
   - Updated `ACT_AUTH` (`auth_provider == LOCAL`).
   - Added `ACT_GOOGLE_AUTH`, `ACT_BOOKING_RECOMMENDATIONS`, and `ACT_ADMIN_ANALYTICS`.

4. **Sequence Diagrams (`SEQ_BOOKING_PAYMENT_QR.puml`, `SEQ_SAGA_AND_COMPENSATION.puml`, `SEQ_OPERATIONS_B03.puml`, `SEQ_P03_RECOMMENDATIONS_ANALYTICS.puml`)**:
   - Updated `SEQ_AUTH`, `SEQ_PAYMENT_AND_TICKET`, `SEQ_CANCEL_REFUND_SAGA`, `SEQ_RESCHEDULING`, and `SEQ_NOSHOW_AND_COMPLETE` for P01/P02.
   - Added `SEQ_GOOGLE_AUTH`, `SEQ_BOOKING_RECOMMENDATIONS`, `SEQ_ADMIN_ANALYTICS`, and `SEQ_NOTIFICATION_SMTP`.

5. **Architecture Diagrams (`ARCH_SYSTEM_COMPONENT_DEPLOY.puml`)**:
   - Updated `ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT`, and `ARCH_DEPLOYMENT` with Google Identity (OIDC), Gmail SMTP (`STARTTLS :587`, optional allowlisted), Mailpit (default `:1025`), and P03 analytics/recommendation responsibilities inside `court-booking-service` and `payment-service`.
   - **Action**: Replace v1.1 System Context, Component, and Deployment figures.

## 2026-12-01 — P06 Final Quality Gate
1. **Use Cases (`UC_OVERALL`, `UC_GUEST_AND_CUSTOMER`)**:
   - Separated `Register Account (Local, CUSTOMER only)` from `Login (Local Password)`.
   - Introduced abstract `Booking User (Player)` generalization (`Player <|-- Guest`, `Player <|-- Customer`) so an unauthenticated `Guest` is never the parent of an authenticated `Customer`.
   - Re-verified `48/48` PlantUML blocks rendered (`EXIT_CODE=0`).
2. **Official Distributed ERD (`ERD_CONCEPTUAL`)**:
   - Upgraded to landscape layout with key attributes, PKs, FKs, UQs, nullable columns, and cardinalities across all 16 core entities + reliability tables + legend.
   - Clarified `pricing_rules` matches `courts` logically by `court_type` (no physical FK) and `payment_db` intra-DB links are logical (no DB FK).
