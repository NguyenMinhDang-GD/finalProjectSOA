# Team Diagram Drawing & Handover Guide (v1.2 — P05)

Use the verified PlantUML sources on `upgrade/soa-v1.2` (`docs/diagrams/`) as the single source of truth. Do **not** redraw from memory or v1.1 snapshots.

## Drawing Priority Order
1. **Overall Use Case** (`UC_OVERALL` in `02-use-case/UC_OVERALL.puml`)
2. **Actor-Specific Use Cases** (`UC_GUEST_AND_CUSTOMER`, `UC_STAFF`, `UC_ADMIN` in `02-use-case/UC_BY_ACTOR.puml`)
3. **Single Distributed ERD** (`ERD_CONCEPTUAL` in `01-erd/ERD_CONCEPTUAL.puml`) — *include only this 1 ERD in Chapter 3; per-service ERDs are supplementary only.*
4. **System Architecture** (`ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT` in `05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml`)
5. **Activity Diagrams** (`ACT_AUTH`, `ACT_GOOGLE_AUTH`, `ACT_COURT_BOOKING`, `ACT_BOOKING_RECOMMENDATIONS`, `ACT_ADMIN_ANALYTICS`, etc.)
6. **Sequence Diagrams** (`SEQ_AUTH`, `SEQ_GOOGLE_AUTH`, `SEQ_BOOKING_CREATION`, `SEQ_PAYMENT_AND_TICKET`, `SEQ_CANCEL_REFUND_SAGA`, `SEQ_BOOKING_RECOMMENDATIONS`, `SEQ_ADMIN_ANALYTICS`, `SEQ_NOTIFICATION_SMTP`)
7. **Deployment Architecture** (`ARCH_DEPLOYMENT` in `05-architecture/ARCH_SYSTEM_COMPONENT_DEPLOY.puml`)
8. **State Machines** (`ARCH_STATE_MACHINES.puml` — unchanged from v1.1)

## Visual & Academic Formatting Rules
- White background (`#FFFFFF`), high-contrast readable English B1–B2 labels.
- Keep figure captions **outside** the diagram image (add captions in the Word/Google Docs report).
- Never draw physical FKs across service databases (use dashed `<<logical>>` lines).
- Never represent Google OIDC as an authorization-code/client-secret exchange or allow Staff/Admin Google login.
- Never show a separate Analytics microservice or centralized analytics DB.
