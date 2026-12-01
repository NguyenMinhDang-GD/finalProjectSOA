"""B05-V-PUBLISH Targeted Acceptance Tests: FV02, FV03, FV04."""
import concurrent.futures
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BASE_URL = os.environ.get("B05V_BASE_URL", "http://localhost:18080")
WEBHOOK_SECRET = os.environ.get("B05V_WEBHOOK_SECRET", "test-only-webhook-secret-p01")
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def http_req(method: str, path: str, body: dict | None = None, headers: dict | None = None):
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        try:
            parsed = json.loads(raw) if raw else {}
        except ValueError:
            parsed = {"raw": raw}
        return err.code, parsed


def exec_py(container: str, script: str) -> str:
    res = subprocess.run(["docker", "exec", "-i", container, "python", "-"], input=script, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"{container} failed:\n{res.stdout}\n{res.stderr}")
    return res.stdout


def login(email: str, password: str) -> str:
    sc, data = http_req("POST", "/api/auth/login", {"email": email, "password": password})
    assert sc == 200, (sc, data)
    return data["access_token"]


def main() -> None:
    admin_hdr = {"Authorization": f"Bearer {login('admin@pickleball.vn', 'Admin@123')}"}
    reg_email = f"fv_{uuid.uuid4().hex[:6]}@test.vn"
    sc_r, reg = http_req("POST", "/api/auth/register", {
        "email": reg_email, "full_name": "FV User", "phone": "0909123456", "password": "FvUser@123456"
    })
    assert sc_r in (200, 201), reg
    cust_hdr = {"Authorization": f"Bearer {reg['access_token']}"}

    sc_c, courts = http_req("GET", "/api/courts")
    assert sc_c == 200 and courts
    outdoor = next(c for c in courts if c["court_type"] == "OUTDOOR")
    indoor = next(c for c in courts if c["court_type"] == "INDOOR")

    # FV02: End-to-end stale v1 payment -> booking.confirmation_failed -> PaymentCompensation + ReconciliationCase
    d_fv2 = (datetime.now(VN_TZ) + timedelta(days=3)).strftime("%Y-%m-%d")
    sc_b, b = http_req("POST", "/api/bookings", {
        "court_id": outdoor["id"], "play_date": d_fv2, "hours": [11],
        "customer_name": "FV02 Stale", "customer_phone": "0909111000", "customer_email": "fv02@test.vn"
    }, headers=cust_hdr)
    assert sc_b == 201, b
    code2 = b["booking_code"]
    amt_v1 = int(round(float(b["total_amount"])))
    sc_p, p = http_req("POST", "/api/payments/create", {"booking_code": code2}, headers=cust_hdr)
    assert sc_p in (200, 201), p
    sc_rs, rs = http_req("POST", f"/api/bookings/{code2}/reschedule", {
        "court_id": indoor["id"], "play_date": d_fv2, "hours": [17, 18], "reason": "FV02 reschedule v2"
    }, headers=cust_hdr)
    assert sc_rs == 200 and rs["booking_revision"] == 2, rs

    ev_id = str(uuid.uuid4())
    # Publish stale v1 payment.succeeded + duplicate + legacy missing-revision event to RabbitMQ
    exec_py("pkb-test-court-booking-service-1", f"""
import asyncio
from app.services.booking_service import confirm_booking_paid
from redis.asyncio import from_url
from app.config import settings
async def run():
    r = from_url(settings.redis_url, decode_responses=True)
    ev = {{
        'event_id': '{ev_id}',
        'booking_code': '{code2}',
        'payment_id': '{p["id"]}',
        'provider': 'SIMULATED_GATEWAY',
        'provider_tx_id': 'FV02-STALE-{uuid.uuid4().hex[:6]}',
        'expected_amount': {amt_v1},
        'received_amount': {amt_v1},
        'booking_revision': 1,
    }}
    await confirm_booking_paid(ev, r)
    await confirm_booking_paid(ev, r)  # duplicate delivery
    ev_legacy = dict(ev)
    ev_legacy['event_id'] = '{uuid.uuid4()}'
    ev_legacy.pop('booking_revision')
    await confirm_booking_paid(ev_legacy, r)  # legacy missing revision on v2
    await r.aclose()
asyncio.run(run())
""")
    # Wait for Outbox -> RabbitMQ -> payment-service compensation consumer
    comp_ok = False
    for _ in range(25):
        out = exec_py("pkb-test-payment-service-1", f"""
import asyncio
from app.database import AsyncSessionLocal
from app.models import PaymentCompensation, ReconciliationCase
from sqlalchemy import select, func
async def run():
    async with AsyncSessionLocal() as db:
        cc = await db.scalar(select(func.count(PaymentCompensation.id)).where(PaymentCompensation.booking_code == '{code2}'))
        rc = await db.scalar(select(func.count(ReconciliationCase.id)).where(ReconciliationCase.booking_code == '{code2}'))
        print(f'COMP={{cc}}|RECON={{rc}}')
asyncio.run(run())
""").strip()
        if "COMP=1|RECON=1" in out or "COMP=1|RECON=2" in out:
            comp_ok = True
            break
        time.sleep(0.5)
    assert comp_ok, f"Expected PaymentCompensation + ReconciliationCase for {code2}"
    print("[PASS] FV02: Stale v1 + legacy missing-rev rejected on v2, compensation & reconciliation converged without duplicates")

    # FV03: Concurrent multi-case refund allocation race test
    d_fv3 = (datetime.now(VN_TZ) + timedelta(days=4)).strftime("%Y-%m-%d")
    sc_b3, b3 = http_req("POST", "/api/bookings", {
        "court_id": outdoor["id"], "play_date": d_fv3, "hours": [12],
        "customer_name": "FV03 Conc", "customer_phone": "0909222333", "customer_email": "fv03@test.vn"
    }, headers=cust_hdr)
    assert sc_b3 == 201, b3
    code3 = b3["booking_code"]
    http_req("POST", "/api/payments/create", {"booking_code": code3}, headers=cust_hdr)
    ids3 = exec_py("pkb-test-payment-service-1", f"""
import asyncio, uuid
from app.database import AsyncSessionLocal
from app.models import PaymentTransaction, ReconciliationCase, RefundTransaction
from sqlalchemy import select
async def run():
    async with AsyncSessionLocal() as db:
        tx = await db.scalar(select(PaymentTransaction).where(PaymentTransaction.booking_code == '{code3}'))
        tx.status = 'SUCCEEDED'
        tx.received_amount = tx.expected_amount + 50000
        c1 = ReconciliationCase(payment_id=tx.id, booking_code='{code3}', case_type='OVERPAYMENT', expected_amount=tx.expected_amount, received_amount=tx.received_amount, discrepancy_amount=50000, status='OPEN')
        c2 = ReconciliationCase(payment_id=tx.id, booking_code='{code3}', case_type='DUPLICATE_PAYMENT', expected_amount=tx.expected_amount, received_amount=50000, discrepancy_amount=50000, status='OPEN')
        rf = RefundTransaction(payment_id=tx.id, booking_id=tx.booking_id, booking_code='{code3}', refund_code='RF-FV3-' + uuid.uuid4().hex[:6].upper(), original_paid_amount=tx.received_amount, requested_amount=50000, approved_amount=50000, refunded_amount=50000, policy_tier='OVERPAYMENT_EXCESS', policy_percent=100, status='SUCCEEDED', reason='FV03 concurrent test', provider='SIMULATED_GATEWAY', requested_by='admin@pickleball.vn')
        db.add_all([c1, c2, rf])
        await db.commit()
        print(f'C1={{c1.id}}|C2={{c2.id}}')
asyncio.run(run())
""").strip().splitlines()[-1]
    c1_id = ids3.split("|")[0].split("=")[1]
    c2_id = ids3.split("|")[1].split("=")[1]

    def resolve_case(cid: str, action: str):
        return http_req("POST", f"/api/payments/admin/reconciliation/{cid}", {
            "status": "RESOLVED", "resolution_action": action, "resolution_note": "FV03 concurrent allocation test"
        }, headers=admin_hdr)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(resolve_case, c1_id, "REFUNDED_EXCESS")
        f2 = pool.submit(resolve_case, c2_id, "REFUNDED_DUPLICATE")
        s1, _ = f1.result()
        s2, _ = f2.result()
    assert sorted([s1, s2]) == [200, 409], f"Expected [200, 409] under concurrent lock, got {[s1, s2]}"
    print(f"[PASS] FV03: Concurrent multi-case resolution serialized strictly: statuses={[s1, s2]}")

    # FV04: Outbox/Inbox rollback-on-consumer-failure & redelivery convergence
    fv4_out = exec_py("pkb-test-checkin-qr-service-1", f"""
import asyncio, uuid
from app.database import AsyncSessionLocal
from app.models import InboxEvent
from app.events.outbox import claim_inbox_event
from sqlalchemy import select
async def run():
    ev_id = 'FV04-' + uuid.uuid4().hex[:8]
    # 1. Consumer claims inbox then fails BEFORE commit -> rollback must release InboxEvent!
    try:
        async with AsyncSessionLocal() as db:
            claimed = await claim_inbox_event(db, consumer_name='fv04.test', event_id=ev_id, event_type='fv04.evt', correlation_id=ev_id)
            assert claimed is True
            raise RuntimeError('Simulated crash before commit')
    except RuntimeError:
        pass
    # 2. Redelivery after rollback must succeed!
    async with AsyncSessionLocal() as db:
        claimed2 = await claim_inbox_event(db, consumer_name='fv04.test', event_id=ev_id, event_type='fv04.evt', correlation_id=ev_id)
        assert claimed2 is True
        await db.commit()
    # 3. Duplicate redelivery after commit must be deduplicated!
    async with AsyncSessionLocal() as db:
        claimed3 = await claim_inbox_event(db, consumer_name='fv04.test', event_id=ev_id, event_type='fv04.evt', correlation_id=ev_id)
        assert claimed3 is False
    print('FV04_INBOX_BOUNDARY_OK')
asyncio.run(run())
""")
    assert "FV04_INBOX_BOUNDARY_OK" in fv4_out, fv4_out
    print("[PASS] FV04: Inbox pre-commit rollback allows redelivery and post-commit deduplicates duplicates")


if __name__ == "__main__":
    main()
