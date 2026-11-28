# B04 — Notification Finalization (Mailpit Only)

## 1. Scope Decision
- **Brevo integration is cancelled.**
- **Gmail SMTP integration is cancelled.**
- **Mailpit** remains the sole local SMTP notification server (`mailpit:1025`, UI `:8025` in dev / `:18025` in isolated test). Zero external emails are sent.

## 2. Supported Lifecycle Emails
- `ticket.issued` → Booking confirmation & QR payload email (`notification.ticket_email`)
- `booking.rescheduled` → Updated schedule confirmation email (`notification.financial_events`)
- `booking.no_show` → No-Show notification email (`notification.financial_events`)
- `booking.completed` → Session completion email (`notification.financial_events`)
- `refund.succeeded` / `refund.failed` → Simulated refund notification email (`notification.financial_events`)

## 3. Idempotency & Residual Crash Window
- Legacy single-email-per-booking unique index `uq_notification_sent_booking` was dropped in B03 so a booking can receive multiple legitimate lifecycle emails.
- Per-event idempotency is enforced via `InboxEvent` (`consumer_name`, `event_id`).
- **Residual Limitation**: SMTP delivery to Mailpit and committing `NotificationLog` in PostgreSQL are not a distributed 2PC transaction; a process crash after SMTP send but before DB commit can cause RabbitMQ redelivery (`at-least-once` email delivery).
