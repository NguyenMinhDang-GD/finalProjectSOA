import asyncio
import hashlib
import html
import io
import json
import logging
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid

import aio_pika
import aiosmtplib
import qrcode
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.database import AsyncSessionLocal
from app.events.rabbitmq import DLX_NAME, rmq_client
from app.metrics import (
    EMAILS_SENT_TOTAL,
    EVENTS_DLQ_TOTAL,
    EVENTS_DUPLICATE_TOTAL,
    EVENTS_RETRY_TOTAL,
)
from app.models import InboxEvent, NotificationLog

logger = logging.getLogger(__name__)


class DisallowedRecipientError(Exception):
    """Non-retryable policy error when recipient is outside ALLOWED_EXTERNAL_RECIPIENTS."""


class PermanentSmtpError(Exception):
    """Non-retryable SMTP error (auth failure or 5xx permanent rejection)."""


def _build_qr_png_bytes(qr_payload: str) -> bytes:
    img = qrcode.make(qr_payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _sanitize_error_message(exc: Exception) -> str:
    msg = str(exc) or type(exc).__name__
    if settings.smtp_password and settings.smtp_password in msg:
        msg = msg.replace(settings.smtp_password, "***")
    return f"{type(exc).__name__}: {msg[:240]}"


async def _deliver_smtp_message(msg: EmailMessage, recipient_email: str) -> None:
    """Deliver a MIME email over the configured SMTP transport (no silent Mailpit fallback)."""
    settings.validate_notification_settings()
    normalized_recipient = recipient_email.strip().lower()

    if settings.is_gmail_mode:
        if normalized_recipient not in settings.allowed_external_recipients_set:
            raise DisallowedRecipientError(
                "Recipient is not in ALLOWED_EXTERNAL_RECIPIENTS for GMAIL_SMTP mode"
            )

    use_starttls = True if settings.is_gmail_mode else settings.smtp_use_tls
    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=use_starttls,
            validate_certs=True,
            timeout=settings.smtp_timeout_seconds,
        )
    except (
        aiosmtplib.SMTPAuthenticationError,
        aiosmtplib.SMTPRecipientsRefused,
        aiosmtplib.SMTPSenderRefused,
    ) as exc:
        raise PermanentSmtpError(type(exc).__name__) from exc
    except aiosmtplib.SMTPResponseException as exc:
        if 500 <= exc.code < 600:
            raise PermanentSmtpError(f"SMTP {exc.code}") from exc
        raise


def _build_ticket_email(ticket_event: dict) -> EmailMessage:
    booking_code = ticket_event["booking_code"]
    customer_name = ticket_event["customer_name"]
    recipient_email = ticket_event["customer_email"]
    court_name = ticket_event["court_name"]
    branch_name = ticket_event.get("branch_name") or "Chi nhánh 1"
    location_name = ticket_event.get("location_name") or "Cơ sở chính"
    location_address = ticket_event.get("location_address") or ""
    play_date = ticket_event["play_date"]
    start_hour = int(ticket_event["start_hour"])
    end_hour = int(ticket_event["end_hour"])
    total_amount = float(ticket_event.get("total_amount", 0))
    qr_payload = ticket_event["qr_payload"]

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = recipient_email
    msg["Subject"] = f"[Pickleball SOA] Vé QR check-in sân - Mã đơn {booking_code}"

    qr_cid = make_msgid(domain="pickleball-soa.vn")
    qr_cid_clean = qr_cid[1:-1]

    safe_customer_name = html.escape(str(customer_name), quote=True)
    safe_branch_name = html.escape(str(branch_name), quote=True)
    safe_location_name = html.escape(str(location_name), quote=True)
    safe_location_address = html.escape(str(location_address), quote=True)
    safe_court_name = html.escape(str(court_name), quote=True)
    safe_booking_code = html.escape(str(booking_code), quote=True)
    safe_play_date = html.escape(str(play_date), quote=True)
    safe_qr_payload = html.escape(str(qr_payload), quote=True)

    address_line_txt = f"- Địa chỉ: {location_address}\n" if location_address else ""
    address_row_html = (
        f'<tr><td style="padding: 8px 0; color: #6b7280;">Địa chỉ sân:</td>'
        f'<td style="padding: 8px 0; font-weight: bold;">{safe_location_address}</td></tr>'
        if location_address
        else ""
    )

    plain_text = (
        f"Xin chào {customer_name},\n\n"
        f"Đơn đặt sân Pickleball của bạn đã được xác nhận (thanh toán mô phỏng — không phát sinh giao dịch tiền thật)!\n"
        f"- Mã đặt sân: {booking_code}\n"
        f"- Chi nhánh: {branch_name}\n"
        f"- Địa điểm: {location_name}\n"
        f"{address_line_txt}"
        f"- Sân: {court_name}\n"
        f"- Ngày chơi: {play_date}\n"
        f"- Khung giờ: {start_hour:02d}:00 - {end_hour:02d}:00\n"
        f"- Tổng tiền (mô phỏng): {total_amount:,.0f} VNĐ\n\n"
        f"Vui lòng xuất trình mã QR đính kèm cho nhân viên tại quầy để check-in vào sân (hỗ trợ vào sớm 30 phút).\n"
    )
    msg.set_content(plain_text)

    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; background: #f3f7f4; padding: 24px; color: #1f2937;">
        <div style="max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #d1fae5;">
          <div style="background: #065f46; color: #ffffff; padding: 20px 24px;">
            <h2 style="margin: 0; font-size: 20px;">XÁC NHẬN ĐẶT SÂN PICKLEBALL</h2>
            <p style="margin: 6px 0 0 0; font-size: 13px; color: #a7f3d0;">{safe_branch_name} • {safe_location_name}</p>
          </div>
          <div style="padding: 24px;">
            <p>Xin chào <strong>{safe_customer_name}</strong>,</p>
            <p>Đơn đặt sân của bạn đã được xác nhận (thanh toán mô phỏng — không phát sinh giao dịch tiền thật). Dưới đây là thông tin vé điện tử và mã QR check-in tại sân:</p>
            <table style="width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14px;">
              <tr><td style="padding: 8px 0; color: #6b7280; width: 36%;">Mã đơn:</td><td style="padding: 8px 0; font-weight: bold;">{safe_booking_code}</td></tr>
              <tr><td style="padding: 8px 0; color: #6b7280;">Chi nhánh:</td><td style="padding: 8px 0; font-weight: bold; color: #065f46;">{safe_branch_name}</td></tr>
              <tr><td style="padding: 8px 0; color: #6b7280;">Địa điểm:</td><td style="padding: 8px 0; font-weight: bold;">{safe_location_name}</td></tr>
              {address_row_html}
              <tr><td style="padding: 8px 0; color: #6b7280;">Sân thi đấu:</td><td style="padding: 8px 0; font-weight: bold;">{safe_court_name}</td></tr>
              <tr><td style="padding: 8px 0; color: #6b7280;">Ngày chơi:</td><td style="padding: 8px 0; font-weight: bold;">{safe_play_date}</td></tr>
              <tr><td style="padding: 8px 0; color: #6b7280;">Khung giờ:</td><td style="padding: 8px 0; font-weight: bold;">{start_hour:02d}:00 - {end_hour:02d}:00</td></tr>
              <tr><td style="padding: 8px 0; color: #6b7280;">Tổng thanh toán (mô phỏng):</td><td style="padding: 8px 0; font-weight: bold; color: #059669;">{total_amount:,.0f} VNĐ</td></tr>
            </table>
            <div style="text-align: center; background: #f9fafb; padding: 20px; border-radius: 10px; border: 1px dashed #10b981;">
              <p style="margin: 0 0 12px 0; font-weight: bold; color: #065f46;">MÃ QR CHECK-IN VÀO SÂN</p>
              <img src="cid:{qr_cid_clean}" alt="QR Check-in" style="width: 220px; height: 220px;" />
              <p style="margin: 10px 0 0 0; font-size: 11px; color: #6b7280; word-break: break-all;">{safe_qr_payload}</p>
            </div>
            <p style="font-size: 12px; color: #6b7280; margin-top: 16px;">
              Lưu ý: Mã QR chỉ có giá trị sử dụng 01 lần duy nhất và cho phép check-in sớm tối đa 30 phút trước giờ chơi.
            </p>
          </div>
        </div>
      </body>
    </html>
    """
    msg.add_alternative(html_body, subtype="html")

    qr_bytes = _build_qr_png_bytes(qr_payload)
    html_part = msg.get_payload()[1]
    html_part.add_related(qr_bytes, maintype="image", subtype="png", cid=qr_cid, filename=f"qr-{booking_code}.png")
    msg.add_attachment(qr_bytes, maintype="image", subtype="png", filename=f"ticket-{booking_code}.png")
    return msg


def _resolve_event_id(ticket_event: dict) -> str:
    if ticket_event.get("event_id"):
        return str(ticket_event["event_id"])
    raw = f"ticket.issued:{ticket_event.get('booking_code', '')}:{ticket_event.get('ticket_id', '')}"
    return f"legacy:{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]}"


async def _send_with_bounded_retry(
    msg: EmailMessage,
    *,
    recipient_email: str,
    booking_code: str,
    event_type: str,
    event_id: str,
    max_retries: int = 3,
    retry_delay_base: float = 1.5,
) -> int:
    """Attempt SMTP delivery with bounded retries for transient errors only.

    Returns retry_count (0 on first-attempt success) or raises on permanent/exhausted failure.
    """
    last_error = "Unknown SMTP error"
    for attempt in range(1, max_retries + 1):
        try:
            await _deliver_smtp_message(msg, recipient_email)
            return attempt - 1
        except (DisallowedRecipientError, PermanentSmtpError) as exc:
            last_error = _sanitize_error_message(exc)
            logger.warning(
                "Non-retryable email failure (%s) for booking_code=%s event_type=%s event_id=%s",
                type(exc).__name__,
                booking_code,
                event_type,
                event_id,
            )
            async with AsyncSessionLocal() as db:
                db.add(
                    NotificationLog(
                        booking_code=booking_code,
                        recipient_email=recipient_email,
                        subject=msg["Subject"],
                        channel="EMAIL",
                        status="FAILED",
                        retry_count=attempt - 1,
                        error_message=last_error,
                    )
                )
                await db.commit()
            EMAILS_SENT_TOTAL.labels(status="failed").inc()
            raise RuntimeError(last_error) from exc
        except Exception as exc:
            last_error = _sanitize_error_message(exc)
            EVENTS_RETRY_TOTAL.labels(
                service=settings.service_name, event_type=event_type
            ).inc()
            logger.warning(
                "SMTP attempt %s/%s failed for booking_code=%s event_type=%s event_id=%s: %s",
                attempt,
                max_retries,
                booking_code,
                event_type,
                event_id,
                type(exc).__name__,
            )
            if attempt < max_retries:
                await asyncio.sleep(retry_delay_base * attempt)

    async with AsyncSessionLocal() as db:
        db.add(
            NotificationLog(
                booking_code=booking_code,
                recipient_email=recipient_email,
                subject=msg["Subject"],
                channel="EMAIL",
                status="FAILED",
                retry_count=max_retries,
                error_message=last_error,
            )
        )
        await db.commit()
    EMAILS_SENT_TOTAL.labels(status="failed").inc()
    raise RuntimeError(f"Failed sending email after {max_retries} attempts: {last_error}")


async def send_email_with_retry(ticket_event: dict) -> None:
    booking_code = str(ticket_event["booking_code"]).strip()
    recipient_email = str(ticket_event["customer_email"]).strip()
    event_id = _resolve_event_id(ticket_event)
    correlation_id = str(ticket_event.get("correlation_id") or event_id)

    async with AsyncSessionLocal() as db:
        inbox_exists = await db.scalar(
            select(InboxEvent).where(
                InboxEvent.consumer_name == "notification-service.ticket_issued",
                InboxEvent.event_id == event_id,
            )
        )
        already_sent = await db.scalar(
            select(NotificationLog).where(
                NotificationLog.booking_code == booking_code,
                NotificationLog.status == "SENT",
            )
        )
        if inbox_exists or already_sent:
            EVENTS_DUPLICATE_TOTAL.labels(
                service=settings.service_name, event_type="ticket.issued"
            ).inc()
            logger.info(
                "Duplicate ticket.issued skipped event_id=%s booking_code=%s",
                event_id,
                booking_code,
            )
            return

    msg = _build_ticket_email(ticket_event)
    retry_count = await _send_with_bounded_retry(
        msg,
        recipient_email=recipient_email,
        booking_code=booking_code,
        event_type="ticket.issued",
        event_id=event_id,
    )

    async with AsyncSessionLocal() as db:
        try:
            db.add(
                NotificationLog(
                    booking_code=booking_code,
                    recipient_email=recipient_email,
                    subject=msg["Subject"],
                    channel="EMAIL",
                    status="SENT",
                    retry_count=retry_count,
                    sent_at=datetime.now(timezone.utc),
                )
            )
            await db.execute(
                pg_insert(InboxEvent)
                .values(
                    id=uuid.uuid4(),
                    consumer_name="notification-service.ticket_issued",
                    event_id=event_id,
                    event_type="ticket.issued",
                    correlation_id=correlation_id,
                    status="PROCESSED",
                    processed_at=datetime.now(timezone.utc),
                )
                .on_conflict_do_nothing(index_elements=["consumer_name", "event_id"])
            )
            await db.commit()
        except IntegrityError:
            await db.rollback()
            EVENTS_DUPLICATE_TOTAL.labels(
                service=settings.service_name, event_type="ticket.issued"
            ).inc()
            logger.info("Duplicate SENT notification prevented by DB constraint for %s", booking_code)
            return

    EMAILS_SENT_TOTAL.labels(status="sent").inc()
    logger.info(
        "Sent QR email for booking_code=%s event_id=%s correlation_id=%s mode=%s",
        booking_code,
        event_id,
        correlation_id,
        settings.normalized_notification_mode,
    )


async def process_financial_notification(data: dict) -> None:
    """Process refund / reschedule / operational lifecycle notifications truthfully."""
    event_name = str(data.get("event") or "")
    booking_code = str(data.get("booking_code") or "").strip()
    if not booking_code or not event_name:
        raise ValueError("Missing booking_code or event")
    recipient = str(data.get("customer_email") or "").strip()
    event_id = str(data.get("event_id") or f"{event_name}:{booking_code}:{data.get('refund_code', '')}")
    correlation_id = str(data.get("correlation_id") or event_id)

    async with AsyncSessionLocal() as db:
        inbox_exists = await db.scalar(
            select(InboxEvent).where(
                InboxEvent.consumer_name == "notification-service.financial_events",
                InboxEvent.event_id == event_id,
            )
        )
        if inbox_exists:
            EVENTS_DUPLICATE_TOTAL.labels(
                service=settings.service_name, event_type=event_name
            ).inc()
            return

    if event_name == "refund.succeeded":
        subject = f"[Pickleball SOA] Hoàn tiền thành công - Mã đơn {booking_code}"
    elif event_name == "refund.failed":
        subject = f"[Pickleball SOA] Thông báo hoàn tiền thất bại - Mã đơn {booking_code}"
    elif event_name == "booking.rescheduled":
        subject = f"[Pickleball SOA] Xác nhận đổi lịch đặt sân - Mã đơn {booking_code}"
    elif event_name == "booking.no_show":
        subject = f"[Pickleball SOA] Thông báo No-Show - Mã đơn {booking_code}"
    else:
        subject = f"[Pickleball SOA] Hoàn tất ca chơi - Mã đơn {booking_code}"

    retry_count = 0
    if recipient:
        msg = EmailMessage()
        msg["From"] = settings.smtp_from
        msg["To"] = recipient
        msg["Subject"] = subject
        if event_name.startswith("refund."):
            amount_str = f"{int(data.get('refunded_amount') or data.get('requested_amount') or 0):,} VNĐ"
            body_txt = (
                f"Xin chào {data.get('customer_name') or 'Quý khách'},\n\n"
                f"Trạng thái hoàn tiền cho đơn {booking_code}: {event_name}.\n"
                f"Mã hoàn tiền: {data.get('refund_code', 'N/A')}\n"
                f"Số tiền (mô phỏng): {amount_str}\n"
                f"Ghi chú: {data.get('reason', 'Hệ thống thanh toán giả lập (không phát sinh tiền thật).')}\n"
            )
        else:
            body_txt = (
                f"Xin chào {data.get('customer_name') or 'Quý khách'},\n\n"
                f"Cập nhật trạng thái đơn đặt sân {booking_code}: {event_name}.\n"
                f"Sân: {data.get('court_name', '')} • Ngày: {data.get('play_date', '')} "
                f"({data.get('start_hour', '')}:00 - {data.get('end_hour', '')}:00)\n"
            )
        msg.set_content(body_txt)
        retry_count = await _send_with_bounded_retry(
            msg,
            recipient_email=recipient,
            booking_code=booking_code,
            event_type=event_name,
            event_id=event_id,
        )

    async with AsyncSessionLocal() as db:
        db.add(
            NotificationLog(
                booking_code=booking_code,
                recipient_email=recipient or "system@pickleball-soa.vn",
                subject=subject,
                channel="EMAIL",
                status="SENT",
                retry_count=retry_count,
                sent_at=datetime.now(timezone.utc) if recipient else None,
            )
        )
        await db.execute(
            pg_insert(InboxEvent)
            .values(
                id=uuid.uuid4(),
                consumer_name="notification-service.financial_events",
                event_id=event_id,
                event_type=event_name,
                correlation_id=correlation_id,
                status="PROCESSED",
                processed_at=datetime.now(timezone.utc),
            )
            .on_conflict_do_nothing(index_elements=["consumer_name", "event_id"])
        )
        await db.commit()
    EMAILS_SENT_TOTAL.labels(status="sent").inc()


async def start_ticket_consumer() -> None:
    rmq_client.set_consumer_setup(_setup_ticket_consumer)
    await _setup_ticket_consumer()


async def _setup_ticket_consumer() -> None:
    if not rmq_client.channel or not rmq_client.exchange:
        return
    queue = await rmq_client.channel.declare_queue(
        "notification.ticket_email",
        durable=True,
        arguments={"x-dead-letter-exchange": DLX_NAME},
    )
    await queue.bind(rmq_client.exchange, routing_key="ticket.issued")

    async def _on_message(message: aio_pika.abc.AbstractIncomingMessage) -> None:
        try:
            data = json.loads(message.body.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Payload is not a JSON object")
            for field in ("booking_code", "customer_email", "qr_payload", "court_name", "play_date", "start_hour", "end_hour"):
                if not data.get(field) and data.get(field) != 0:
                    raise ValueError(f"Missing required field: {field}")
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            logger.error("Permanent failure parsing ticket.issued, routing to DLQ: %s", exc)
            EVENTS_DLQ_TOTAL.labels(
                service=settings.service_name, event_type="ticket.issued"
            ).inc()
            await message.reject(requeue=False)
            return

        try:
            await send_email_with_retry(data)
            await message.ack()
        except Exception as exc:
            logger.error("Routing ticket.issued to DLQ due to error: %s", exc)
            EVENTS_DLQ_TOTAL.labels(
                service=settings.service_name, event_type="ticket.issued"
            ).inc()
            await message.reject(requeue=False)

    await queue.consume(_on_message)

    fin_queue = await rmq_client.channel.declare_queue(
        "notification.financial_events",
        durable=True,
        arguments={"x-dead-letter-exchange": DLX_NAME},
    )
    await fin_queue.bind(rmq_client.exchange, routing_key="refund.succeeded")
    await fin_queue.bind(rmq_client.exchange, routing_key="refund.failed")
    await fin_queue.bind(rmq_client.exchange, routing_key="booking.rescheduled")
    await fin_queue.bind(rmq_client.exchange, routing_key="booking.no_show")
    await fin_queue.bind(rmq_client.exchange, routing_key="booking.completed")

    async def _on_fin_message(message: aio_pika.abc.AbstractIncomingMessage) -> None:
        try:
            data = json.loads(message.body.decode("utf-8"))
            await process_financial_notification(data)
            await message.ack()
        except Exception as exc:
            logger.error("Failed processing financial notification: %s", exc)
            EVENTS_DLQ_TOTAL.labels(
                service=settings.service_name, event_type="financial_notification"
            ).inc()
            await message.reject(requeue=False)

    await fin_queue.consume(_on_fin_message)
