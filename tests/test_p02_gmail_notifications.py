"""P02 Automated Verification: N01-N18 Notification Modes, Gmail Guardrails, and Reliability."""
import os
import pathlib
import subprocess
import uuid
from datetime import date, timedelta
import httpx

COMPOSE_PROJECT = os.environ.get("TEST_COMPOSE_PROJECT", "pkb-test")
COMPOSE_FILE = os.environ.get("TEST_COMPOSE_FILE", "docker-compose.test.yml")
BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:18080")
MAILPIT_URL = os.environ.get("MAILPIT_URL", "http://localhost:18025")
INTERNAL_KEY = os.environ.get("INTERNAL_API_KEY", "test-only-internal-key-p01")


def compose_exec(service: str, *args: str, stdin_text: str | None = None) -> str:
    cmd = ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", COMPOSE_FILE, "exec", "-T", "-e", "PYTHONUTF8=1", service, *args]
    res = subprocess.run(cmd, input=stdin_text, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(args)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout.strip()


def test_n01_n14_n17_mailpit_e2e() -> None:
    # N17: Verify test container is pinned to MAILPIT with external email disabled
    env_check = compose_exec(
        "notification-service",
        "python", "-c",
        "from app.config import settings; assert settings.normalized_notification_mode == 'MAILPIT' and settings.enable_external_email is False; print('N17_OK')",
    )
    assert "N17_OK" in env_check

    # N01 & N14: Real E2E booking -> staff simulate payment -> PAID -> ticket -> Mailpit email
    play_date = (date.today() + timedelta(days=11)).isoformat()
    with httpx.Client(timeout=15.0) as c:
        staff_tok = c.post(f"{BASE_URL}/api/auth/login", json={"email": "staff@pickleball.vn", "password": "Staff@123"}).json()["access_token"]
        cust_tok = c.post(f"{BASE_URL}/api/auth/login", json={"email": "khachhang@pickleball.vn", "password": "Customer@123"}).json()["access_token"]
        avail = c.get(f"{BASE_URL}/api/courts/availability", params={"date": play_date}).json()
        cid = avail["courts"][0]["court"]["id"]
        hr = [s["start_hour"] for s in avail["courts"][0]["slots"] if s["status"] == "AVAILABLE"][0]
        bk = c.post(
            f"{BASE_URL}/api/bookings",
            headers={"Authorization": f"Bearer {cust_tok}"},
            json={"court_id": cid, "play_date": play_date, "hours": [hr], "customer_name": "P02 Mailpit", "customer_phone": "0909777888", "customer_email": "p02-mailpit@test.vn"},
        )
        assert bk.status_code == 201, bk.text
        code = bk.json()["booking_code"]
        sim = c.post(f"{BASE_URL}/api/payments/simulate/{code}", headers={"Authorization": f"Bearer {staff_tok}"}, json={"outcome": "SUCCEEDED"})
        assert sim.status_code == 200, sim.text

        # Wait for Mailpit & ticket
        import time
        deadline = time.time() + 20
        mail_found = False
        while time.time() < deadline:
            msgs = c.get(f"{MAILPIT_URL}/api/v1/messages").json().get("messages", [])
            if any(code in (m.get("Subject") or "") for m in msgs):
                mail_found = True
                break
            time.sleep(0.5)
        assert mail_found, f"Mailpit did not receive email for {code}"

        b_res = c.get(f"{BASE_URL}/api/bookings/lookup/{code}", headers={"Authorization": f"Bearer {cust_tok}"}).json()
        t_res = c.get(f"{BASE_URL}/api/checkin/ticket/{code}", headers={"Authorization": f"Bearer {cust_tok}"}).json()
        assert b_res["status"] == "PAID" and t_res["status"] == "VALID"
    print(f"[PASS] N01 & N17: Default MAILPIT mode delivered {code} email and test container pinned to MAILPIT")


def test_n02_to_n16_inside_notification_service() -> None:
    py = """
import asyncio
import aiosmtplib
from sqlalchemy import func, select
import app.services.email_service as es
from app.config import Settings, settings
from app.database import AsyncSessionLocal
from app.models import InboxEvent, NotificationLog

# N02, N03, N05: Config validation
for bad_kwargs in [
    {"notification_mode": "INVALID"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": False, "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_use_tls": True, "smtp_user": "u@gmail.com", "smtp_password": "secret", "allowed_external_recipients": "u@gmail.com"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": True, "smtp_host": "mailpit", "smtp_port": 587, "smtp_use_tls": True, "smtp_user": "u@gmail.com", "smtp_password": "secret", "allowed_external_recipients": "u@gmail.com"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": True, "smtp_host": "smtp.gmail.com", "smtp_port": 25, "smtp_use_tls": True, "smtp_user": "u@gmail.com", "smtp_password": "secret", "allowed_external_recipients": "u@gmail.com"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": True, "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_use_tls": False, "smtp_user": "u@gmail.com", "smtp_password": "secret", "allowed_external_recipients": "u@gmail.com"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": True, "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_use_tls": True, "smtp_user": "", "smtp_password": "", "allowed_external_recipients": "u@gmail.com"},
    {"notification_mode": "GMAIL_SMTP", "enable_external_email": True, "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_use_tls": True, "smtp_user": "u@gmail.com", "smtp_password": "super-secret-app-pw", "allowed_external_recipients": ""},
]:
    try:
        Settings(**bad_kwargs).validate_notification_settings()
        raise AssertionError(f"Expected RuntimeError for {bad_kwargs}")
    except RuntimeError as exc:
        assert "super-secret-app-pw" not in str(exc)

# N05 sanitization check
orig_pw = settings.smtp_password
settings.smtp_password = "my-real-app-password-xyz"
san = es._sanitize_error_message(RuntimeError("auth failed with my-real-app-password-xyz"))
assert "my-real-app-password-xyz" not in san and "***" in san
settings.smtp_password = orig_pw
print("[PASS] N02, N03, N05: Invalid GMAIL_SMTP configs rejected & passwords masked")

# N07 & N16: MIME content, QR attachment, HTML escaping, no secrets
ev = {
    "event_id": "evt-n07",
    "booking_code": "PKB-20261211-MIME01",
    "customer_name": "<script>alert(1)</script> Minh",
    "customer_email": "khoi18042006@gmail.com",
    "court_name": "San 01",
    "branch_name": "Chi nhanh 1",
    "location_name": "Nguyen Thi Thap",
    "location_address": "120 Nguyen Thi Thap",
    "play_date": "2026-12-11",
    "start_hour": 8,
    "end_hour": 9,
    "total_amount": 150000,
    "qr_payload": "PKB1.uuid.PKB-20261211-MIME01.hmac",
}
mime_msg = es._build_ticket_email(ev)
raw_mime = mime_msg.as_string()
assert "ticket-PKB-20261211-MIME01.png" in raw_mime
assert "&lt;script&gt;alert(1)&lt;/script&gt;" in raw_mime and "<script>" not in raw_mime
assert "thanh toán mô phỏng" in mime_msg.get_body(preferencelist=('plain',)).get_content().lower()
assert "Bearer" not in raw_mime and "pkb_g_challenge" not in raw_mime
print("[PASS] N07 & N16: MIME QR attachment, simulated payment label, and HTML escaping verified")

# Configure GMAIL_SMTP with controlled aiosmtplib.send test double
orig_send = aiosmtplib.send
orig_mode = settings.notification_mode
orig_ext = settings.enable_external_email
orig_allow = settings.allowed_external_recipients
orig_host = settings.smtp_host
orig_port = settings.smtp_port
orig_tls = settings.smtp_use_tls
orig_user = settings.smtp_user
orig_pass = settings.smtp_password

settings.notification_mode = "GMAIL_SMTP"
settings.enable_external_email = True
settings.allowed_external_recipients = "khoi18042006@gmail.com"
settings.smtp_host = "smtp.gmail.com"
settings.smtp_port = 587
settings.smtp_use_tls = True
settings.smtp_user = "khoi18042006@gmail.com"
settings.smtp_password = "test-app-password-only"

send_calls = []

async def run():
    # N04 & N08: Gmail calls verified TLS + auth and records SENT
    async def ok_send(msg, **kwargs):
        send_calls.append(kwargs)
    aiosmtplib.send = ok_send
    await es.send_email_with_retry({**ev, "event_id": "evt-n08", "booking_code": "PKB-N08"})
    assert len(send_calls) == 1
    assert send_calls[0]["start_tls"] is True and send_calls[0]["validate_certs"] is True and send_calls[0]["port"] == 587 and send_calls[0]["hostname"] == "smtp.gmail.com"
    async with AsyncSessionLocal() as db:
        st = await db.scalar(select(NotificationLog.status).where(NotificationLog.booking_code == "PKB-N08"))
        assert st == "SENT"
    print("[PASS] N04 & N08: GMAIL_SMTP enforced STARTTLS+cert verification and recorded SENT")

    # N12: Duplicate event skipped without calling SMTP
    before_calls = len(send_calls)
    await es.send_email_with_retry({**ev, "event_id": "evt-n08", "booking_code": "PKB-N08"})
    assert len(send_calls) == before_calls
    print("[PASS] N12: Duplicate event suppressed via Inbox/NotificationLog")

    # N06: Disallowed recipient blocked BEFORE calling aiosmtplib.send
    before_calls = len(send_calls)
    try:
        await es.send_email_with_retry({**ev, "event_id": "evt-n06", "booking_code": "PKB-N06", "customer_email": "stranger@example.com"})
        raise AssertionError("Expected RuntimeError for disallowed recipient")
    except RuntimeError:
        pass
    assert len(send_calls) == before_calls
    async with AsyncSessionLocal() as db:
        st = await db.scalar(select(NotificationLog.status).where(NotificationLog.booking_code == "PKB-N06"))
        assert st == "FAILED"
    print("[PASS] N06: Disallowed recipient blocked without SMTP call and recorded FAILED")

    # N09, N10, N13: Transient failure retries -> FAILED (no Inbox committed) -> redelivery recovers to SENT!
    fail_count = {"n": 0}
    async def transient_then_ok(msg, **kwargs):
        fail_count["n"] += 1
        if fail_count["n"] <= 3:
            raise aiosmtplib.SMTPConnectError("Temporary outage")
    aiosmtplib.send = transient_then_ok
    orig_sleep = asyncio.sleep
    asyncio.sleep = lambda _: orig_sleep(0)
    try:
        try:
            await es.send_email_with_retry({**ev, "event_id": "evt-n13", "booking_code": "PKB-N13"})
            raise AssertionError("Expected RuntimeError after 3 transient failures")
        except RuntimeError:
            pass
        async with AsyncSessionLocal() as db:
            st = await db.scalar(select(NotificationLog.status).where(NotificationLog.booking_code == "PKB-N13"))
            inb = await db.scalar(select(InboxEvent).where(InboxEvent.event_id == "evt-n13"))
            assert st == "FAILED" and inb is None, (st, inb)
        # Redelivery now succeeds on 4th attempt!
        await es.send_email_with_retry({**ev, "event_id": "evt-n13", "booking_code": "PKB-N13"})
        async with AsyncSessionLocal() as db:
            sent_cnt = await db.scalar(select(func.count()).select_from(NotificationLog).where(NotificationLog.booking_code == "PKB-N13", NotificationLog.status == "SENT"))
            inb = await db.scalar(select(InboxEvent).where(InboxEvent.event_id == "evt-n13"))
            assert sent_cnt == 1 and inb is not None
    finally:
        asyncio.sleep = orig_sleep
    print("[PASS] N09, N10, N13: Transient SMTP failure never recorded SENT, preserved Inbox for redelivery, and recovered")

    # N11: Permanent SMTPAuthenticationError stops on 1st attempt (no retry)
    auth_calls = {"n": 0}
    async def perm_fail(msg, **kwargs):
        auth_calls["n"] += 1
        raise aiosmtplib.SMTPAuthenticationError(535, "Bad credentials")
    aiosmtplib.send = perm_fail
    try:
        await es.send_email_with_retry({**ev, "event_id": "evt-n11", "booking_code": "PKB-N11"})
        raise AssertionError("Expected RuntimeError")
    except RuntimeError:
        pass
    assert auth_calls["n"] == 1
    print("[PASS] N11: Permanent SMTP error failed immediately without retry")

    # N15 + N09 on financial/operational notifications: never falsely record SENT when SMTP fails!
    async def fin_fail(msg, **kwargs):
        raise aiosmtplib.SMTPAuthenticationError(535, "Bad creds")
    aiosmtplib.send = fin_fail
    try:
        await es.process_financial_notification({"event": "refund.succeeded", "booking_code": "PKB-FIN-FAIL", "customer_email": "khoi18042006@gmail.com", "refund_code": "RF-1", "refunded_amount": 150000})
        raise AssertionError("Expected RuntimeError on failed financial email")
    except RuntimeError:
        pass
    async with AsyncSessionLocal() as db:
        st = await db.scalar(select(NotificationLog.status).where(NotificationLog.booking_code == "PKB-FIN-FAIL"))
        assert st == "FAILED", st

    aiosmtplib.send = ok_send
    for ev_name in ("refund.succeeded", "refund.failed", "booking.rescheduled", "booking.no_show", "booking.completed"):
        await es.process_financial_notification({"event": ev_name, "event_id": f"fin-{ev_name}", "booking_code": f"PKB-{ev_name}", "customer_email": "khoi18042006@gmail.com", "refund_code": "RF-OK", "refunded_amount": 75000})
    print("[PASS] N15: Financial & operational notifications truthful on failure and operational on success")

asyncio.run(run())
aiosmtplib.send = orig_send
settings.notification_mode = orig_mode
settings.enable_external_email = orig_ext
settings.allowed_external_recipients = orig_allow
settings.smtp_host = orig_host
settings.smtp_port = orig_port
settings.smtp_use_tls = orig_tls
settings.smtp_user = orig_user
settings.smtp_password = orig_pass
"""
    out = compose_exec("notification-service", "python", "-", stdin_text=py)
    print(out)
    assert "[PASS] N15" in out, out


def test_n18_frontend_wording() -> None:
    txt = pathlib.Path("frontend/src/pages/CheckoutPage.tsx").read_text(encoding="utf-8")
    assert "Vé QR đã được phát hành và gửi tới email" not in txt
    assert "Vé QR đã được phát hành. Hệ thống sẽ gửi thông báo qua email" in txt
    print("[PASS] N18: Frontend CheckoutPage wording is truthful and does not claim email delivery")


if __name__ == "__main__":
    test_n01_n14_n17_mailpit_e2e()
    test_n02_to_n16_inside_notification_service()
    test_n18_frontend_wording()
    print("ALL_P02_NOTIFICATION_TESTS_PASSED")
