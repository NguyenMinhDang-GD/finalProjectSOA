# Chương 21: Hệ thống Sơ đồ UML, ERD và Kiến trúc (v1.2 — P05)

## 1. Tổng quan bộ sơ đồ chuẩn hóa (`docs/diagrams/`)

Toàn bộ sơ đồ kỹ thuật được quản lý bằng PlantUML (`17` tệp `.puml`, `48` diagram blocks) trên nhánh `upgrade/soa-v1.2` và đã được kiểm tra render cục bộ bằng **PlantUML `v1.2024.8` + Java `26.0.2.1` + Graphviz `dot.exe`** (`EXIT_CODE=0`, `48/48` PNG thành công).

- **Sơ đồ Use Case**: `UC_OVERALL` ([UC_OVERALL.puml](../diagrams/02-use-case/UC_OVERALL.puml)), `UC_GUEST_AND_CUSTOMER`, `UC_STAFF`, `UC_ADMIN` ([UC_BY_ACTOR.puml](../diagrams/02-use-case/UC_BY_ACTOR.puml)) — cập nhật Google OIDC (`CUSTOMER` only), gợi ý thay thế (`<<extend>>`), phân tích công suất & tài chính Admin.
- **Distributed ERD duy nhất trong báo cáo (`REPORT_ERD_COUNT = 1`)**: `ERD_CONCEPTUAL` ([ERD_CONCEPTUAL.puml](../diagrams/01-erd/ERD_CONCEPTUAL.puml)) — thể hiện rõ 5 database (`auth_db`, `booking_db`, `payment_db`, `checkin_db`, `notification_db`), bảng `users` (`auth_provider`, `google_sub`, `password_hash` nullable), bảng `google_auth_nonces` (không có FK tới `users`), bảng `payment_attempts`, và các bảng `outbox_events`/`inbox_events`. Các ERD chi tiết từng service (`ERD_AUTH_DB`, `ERD_BOOKING_DB`, ...) chỉ dùng làm tài liệu tham khảo phụ.
- **Activity Diagrams**: `ACT_CUSTOMER_FLOWS.puml` (gồm `ACT_AUTH`, `ACT_GOOGLE_AUTH`, `ACT_BOOKING_RECOMMENDATIONS`) và `ACT_OPERATIONS_FLOWS.puml` (gồm `ACT_ADMIN_ANALYTICS`).
- **Sequence Diagrams**: `SEQ_BOOKING_PAYMENT_QR.puml` (`SEQ_AUTH`, `SEQ_GOOGLE_AUTH`, `SEQ_BOOKING_CREATION`, `SEQ_PAYMENT_AND_TICKET`, `SEQ_QR_CHECKIN`), `SEQ_SAGA_AND_COMPENSATION.puml`, `SEQ_OPERATIONS_B03.puml`, `SEQ_WEATHER_OPEN_METEO.puml`, và `SEQ_P03_RECOMMENDATIONS_ANALYTICS.puml` (`SEQ_BOOKING_RECOMMENDATIONS`, `SEQ_ADMIN_ANALYTICS`, `SEQ_NOTIFICATION_SMTP`).
- **Architecture & State Machines**: `ARCH_SYSTEM_COMPONENT_DEPLOY.puml` (`ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT`, `ARCH_DEPLOYMENT`) và `ARCH_STATE_MACHINES.puml` (`SM_BOOKING`, `SM_ADMISSION`, `SM_PAYMENT`, `SM_REFUND`, `SM_RECONCILIATION`).

Xem danh mục chi tiết, trạng thái và URL GitHub tại [DIAGRAM_READINESS_TRACKER.md](../diagrams/DIAGRAM_READINESS_TRACKER.md).
