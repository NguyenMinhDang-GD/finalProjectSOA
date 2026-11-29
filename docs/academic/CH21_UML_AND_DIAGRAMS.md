# Chương 21 — UML & Sơ đồ Kiến trúc (16 File PlantUML / 41 Blocks)

## Mục tiêu học tập
- Biết vị trí, mục đích, nguồn mã nguồn và cách trình bày toàn bộ **16 file PlantUML (41 diagram blocks)** đã đóng băng cho báo cáo học thuật (`READY_TO_DRAW`).

## Kho sơ đồ (`docs/diagrams/`)

| Nhóm | File & Block IDs | Vai trò trong Báo cáo |
|---|---|---|
| **01. ERD (6 blocks)** | `ERD_CONCEPTUAL.puml`, `ERD_AUTH_DB.puml`, `ERD_BOOKING_DB.puml`, `ERD_PAYMENT_DB.puml`, `ERD_CHECKIN_DB.puml`, `ERD_NOTIFICATION_DB.puml` | **Báo cáo chính:** Tách rõ FK vật lý (trong `booking_db`) với tham chiếu logic chéo DB (nét đứt). |
| **02. Use Case (4 blocks)** | `UC_OVERALL.puml` (`UC_OVERALL`), `UC_BY_ACTOR.puml` (`UC_GUEST_AND_CUSTOMER`, `UC_STAFF`, `UC_ADMIN`) | **Báo cáo chính:** 4 actors, `<<include>>` xem lịch, `<<extend>>` thanh toán, hoàn tiền, thời tiết (`UC_WEATHER`). |
| **03. Activity (12 blocks)** | `ACT_CUSTOMER_FLOWS.puml` (`ACT_AUTH`, `ACT_COURT_BOOKING`, `ACT_SIMULATED_PAYMENT`, `ACT_LOOKUP`, `ACT_RESCHEDULING`, `ACT_CANCELLATION_REFUND`, `ACT_WEATHER_ADVISORY`); `ACT_OPERATIONS_FLOWS.puml` (`ACT_QR_CHECKIN`, `ACT_WALKIN_AND_CASH`, `ACT_MAINTENANCE`, `ACT_NO_SHOW_AND_COMPLETE`, `ACT_RECONCILIATION`) | **Báo cáo chính + Phụ lục:** Rẽ nhánh lỗi 409/400, weather non-blocking. |
| **04. Sequence (11 blocks)** | `SEQ_BOOKING_PAYMENT_QR.puml` (`SEQ_AUTH`, `SEQ_BOOKING_CREATION`, `SEQ_PAYMENT_AND_TICKET`, `SEQ_QR_CHECKIN`); `SEQ_SAGA_AND_COMPENSATION.puml` (`SEQ_CANCEL_REFUND_SAGA`, `SEQ_LATE_PAYMENT_COMPENSATION`); `SEQ_OPERATIONS_B03.puml` (`SEQ_RESCHEDULING`, `SEQ_WALKIN_CASH`, `SEQ_MAINTENANCE_CONCURRENCY`, `SEQ_NOSHOW_AND_COMPLETE`); `SEQ_WEATHER_OPEN_METEO.puml` (`SEQ_WEATHER_OPEN_METEO`) | **Báo cáo chính:** Phân biệt rõ mũi tên đồng bộ HTTP và bất đồng bộ Outbox -> RabbitMQ -> Inbox. |
| **05. Architecture & State Machines (8 blocks)** | `ARCH_SYSTEM_COMPONENT_DEPLOY.puml` (`ARCH_SYSTEM_CONTEXT`, `ARCH_COMPONENT`, `ARCH_DEPLOYMENT`); `ARCH_STATE_MACHINES.puml` (`SM_BOOKING`, `SM_ADMISSION`, `SM_PAYMENT`, `SM_REFUND`, `SM_RECONCILIATION`) | **Báo cáo chính:** Dev vs Prod (`pkb-internal`), Open-Meteo là node ngoài Docker, 5 máy trạng thái trực giao. |

## Cách trình bày trước giảng viên
- Khi trình bày **ERD**: nhấn mạnh *không có FK vật lý chéo DB*.
- Khi trình bày **Sequence**: nhấn mạnh *Outbox chỉ publish sau khi DB `COMMIT`*.
- Khi trình bày **Deployment**: nhấn mạnh *Open-Meteo nằm ngoài Docker (Internet HTTPS), không phải container cục bộ*.

## Tóm tắt ôn tập
16 file, 41 block đã kiểm tra hợp lệ bằng PlantUML `1.2024.8` (`CHECKONLY_EXIT=0`, `RENDER_EXIT=0`), `POSTGRESQL_SCHEMA_CHANGED = NO`.
