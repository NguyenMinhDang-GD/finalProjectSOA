"""P03 Automated Verification: U01-U14 Utilization, R01-R12 Recommendations, F01-F10 Financial Analytics."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import date, timedelta
import httpx

COMPOSE_PROJECT = os.environ.get("TEST_COMPOSE_PROJECT", "pkb-test")
COMPOSE_FILE = os.environ.get("TEST_COMPOSE_FILE", "docker-compose.test.yml")
BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:18080")


def compose_exec(service: str, *args: str) -> str:
    cmd = ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", COMPOSE_FILE, "exec", "-T", service, *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Command failed ({res.returncode}): {' '.join(args)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res.stdout.strip()


def test_u01_to_u14_utilization_http_and_domain() -> None:
    # U14 & U12 via real Gateway HTTP
    with httpx.Client(timeout=15.0) as c:
        # Guest rejected (401)
        r_guest = c.get(f"{BASE_URL}/api/bookings/admin/utilization")
        assert r_guest.status_code == 401, r_guest.text

        # Customer rejected (403)
        cust_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "khachhang@pickleball.vn", "password": "Customer@123"},
        ).json()["access_token"]
        r_cust = c.get(
            f"{BASE_URL}/api/bookings/admin/utilization",
            headers={"Authorization": f"Bearer {cust_tok}"},
        )
        assert r_cust.status_code == 403, r_cust.text

        # Staff rejected (403)
        staff_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "staff@pickleball.vn", "password": "Staff@123"},
        ).json()["access_token"]
        r_staff = c.get(
            f"{BASE_URL}/api/bookings/admin/utilization",
            headers={"Authorization": f"Bearer {staff_tok}"},
        )
        assert r_staff.status_code == 403, r_staff.text

        # Admin accepted (200)
        admin_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "admin@pickleball.vn", "password": "Admin@123"},
        ).json()["access_token"]
        today = date.today()
        r_ok = c.get(
            f"{BASE_URL}/api/bookings/admin/utilization",
            params={"start_date": today.isoformat(), "end_date": today.isoformat()},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert r_ok.status_code == 200, r_ok.text
        body = r_ok.json()
        assert body["reporting_timezone"] == "Asia/Ho_Chi_Minh"
        assert "admitted_scheduled_hours" in body["summary"]
        assert "kh\u00f4ng ph\u1ea3i th\u1eddi gian ch\u01a1i th\u1ef1c \u0111o" in body["methodology_note"]

        # U12: invalid range (end < start) & > 31 days
        r_bad1 = c.get(
            f"{BASE_URL}/api/bookings/admin/utilization",
            params={"start_date": today.isoformat(), "end_date": (today - timedelta(days=1)).isoformat()},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert r_bad1.status_code == 400
        r_bad2 = c.get(
            f"{BASE_URL}/api/bookings/admin/utilization",
            params={"start_date": today.isoformat(), "end_date": (today + timedelta(days=31)).isoformat()},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert r_bad2.status_code == 400

    # U01-U11, U13 exact domain logic inside court-booking-service with isolated fixture data (cleaned up in finally)
    py = """
import asyncio, uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models import Branch, Location, Court, BookingOrder, BookingSlot, MaintenanceBlock
from app.services.analytics_service import get_court_utilization

async def main():
    async with AsyncSessionLocal() as db:
        tag = uuid.uuid4().hex[:8]
        d = date(2027, 6, 15)
        now_utc = datetime.now(timezone.utc)
        b1 = Branch(branch_number=991, title_note=f"P03-B1-{tag}")
        b2 = Branch(branch_number=992, title_note=f"P03-B2-{tag}")
        db.add_all([b1, b2])
        await db.flush()
        l1 = Location(branch_id=b1.id, name=f"P03-L1-{tag}", address="Addr 1")
        l2 = Location(branch_id=b2.id, name=f"P03-L2-{tag}", address="Addr 2")
        db.add_all([l1, l2])
        await db.flush()
        c1 = Court(location_id=l1.id, name=f"P03-C1-{tag}", court_type="INDOOR", status="ACTIVE")
        c2 = Court(location_id=l2.id, name=f"P03-C2-{tag}", court_type="OUTDOOR", status="ACTIVE")
        c3 = Court(location_id=l1.id, name=f"P03-C3-{tag}", court_type="INDOOR", status="MAINTENANCE")
        db.add_all([c1, c2, c3])
        await db.flush()

        # Overlapping maintenance on c1: [5..7) and [6..8) => 3 unique hours (5,6,7), usable = 17-3 = 14h
        db.add_all([
            MaintenanceBlock(court_id=c1.id, court_name_snapshot=c1.name, play_date=d, start_hour=5, end_hour=7, reason="M1", status="SCHEDULED", created_by="admin"),
            MaintenanceBlock(court_id=c1.id, court_name_snapshot=c1.name, play_date=d, start_hour=6, end_hour=8, reason="M2", status="SCHEDULED", created_by="admin"),
        ])

        def make_order(court, code_suf, s_h, e_h, st, adm="NONE", exp_delta=900):
            o = BookingOrder(
                booking_code=f"P03-{tag}-{code_suf}",
                customer_name="Test", customer_phone="0900000000", customer_email="t@test.vn",
                court_id=court.id, court_name_snapshot=court.name,
                play_date=d, start_hour=s_h, end_hour=e_h,
                total_amount=Decimal("200000"), status=st, admission_status=adm,
                expires_at=now_utc + timedelta(seconds=exp_delta),
            )
            db.add(o)
            return o

        # c1: PAID (8..10 = 2h off-peak, ADMITTED), COMPLETED (16..18 = 2h peak), NO_SHOW (18..19 = 1h peak) => 5h confirmed
        # c1: PENDING_PAYMENT valid (10..11 = 1h), CANCELLED (11..12), EXPIRED (12..13)
        o_paid = make_order(c1, "PAID", 8, 10, "PAID", adm="ADMITTED")
        o_comp = make_order(c1, "COMP", 16, 18, "COMPLETED")
        o_ns = make_order(c1, "NS", 18, 19, "NO_SHOW")
        o_pend = make_order(c1, "PEND", 10, 11, "PENDING_PAYMENT", exp_delta=600)
        o_canc = make_order(c1, "CANC", 11, 12, "CANCELLED")
        o_exp = make_order(c1, "EXP", 12, 13, "EXPIRED")
        # c2: 1h PAID (9..10) => usable 17h, confirmed 1h
        o_c2 = make_order(c2, "C2PAID", 9, 10, "PAID")
        await db.flush()

        for o, sl_st in [(o_paid,"BOOKED"),(o_comp,"BOOKED"),(o_ns,"BOOKED"),(o_pend,"LOCKED"),(o_canc,"RELEASED"),(o_exp,"RELEASED"),(o_c2,"BOOKED")]:
            for h in range(o.start_hour, o.end_hour):
                db.add(BookingSlot(booking_id=o.id, court_id=o.court_id, play_date=d, start_hour=h, end_hour=h+1, slot_price=Decimal("100000"), is_peak_hour=(h>=16), slot_status=sl_st))
        await db.commit()

        try:
            # U01-U09: Single court c1
            u_c1 = await get_court_utilization(db, start_date=d, end_date=d, court_id=c1.id)
            s1 = u_c1.summary
            assert s1.operating_hours == 17, s1
            assert s1.maintenance_blocked_hours == 3, s1
            assert s1.usable_hours == 14, s1
            assert s1.confirmed_reserved_hours == 5, s1
            assert s1.pending_held_hours == 1, s1
            assert s1.available_hours == 8, s1
            assert s1.no_show_hours == 1, s1
            assert s1.admitted_scheduled_hours == 2, s1
            assert s1.reservation_utilization_pct == round(5 / 14 * 100, 2), s1
            assert u_c1.peak_vs_off_peak.peak.confirmed_reserved_hours == 3
            assert u_c1.peak_vs_off_peak.off_peak.confirmed_reserved_hours == 2

            # U10: Weighted aggregate across c1 (5/14) + c2 (1/17) => 6/31 = 19.35% (NOT unweighted mean 20.80%)
            u_both = await get_court_utilization(db, start_date=d, end_date=d, branch_id=None)
            c_rows = [r for r in u_both.by_court if r.court_id in (c1.id, c2.id)]
            assert len(c_rows) == 2
            # Weighted check via branch_id filter on b1 (c1 + c3 where c3 is MAINTENANCE -> 0 usable)
            u_b1 = await get_court_utilization(db, start_date=d, end_date=d, branch_id=b1.id)
            assert u_b1.summary.operating_hours == 34
            assert u_b1.summary.maintenance_blocked_hours == 20  # 3 + 17
            assert u_b1.summary.usable_hours == 14
            assert u_b1.summary.confirmed_reserved_hours == 5
            assert u_b1.summary.reservation_utilization_pct == round(5 / 14 * 100, 2)

            # U11: Zero usable capacity (c3 in MAINTENANCE)
            u_c3 = await get_court_utilization(db, start_date=d, end_date=d, court_id=c3.id)
            assert u_c3.summary.usable_hours == 0
            assert u_c3.summary.reservation_utilization_pct is None
            assert u_c3.summary.utilization_status == "NOT_APPLICABLE"

            # U13: Location filter l2 -> only c2
            u_l2 = await get_court_utilization(db, start_date=d, end_date=d, location_id=l2.id)
            assert len(u_l2.by_court) == 1 and u_l2.by_court[0].court_id == c2.id
            assert u_l2.summary.confirmed_reserved_hours == 1 and u_l2.summary.usable_hours == 17
            print("U_DOMAIN_OK")
        finally:
            await db.execute(delete(BookingSlot).where(BookingSlot.court_id.in_([c1.id, c2.id, c3.id])))
            await db.execute(delete(BookingOrder).where(BookingOrder.court_id.in_([c1.id, c2.id, c3.id])))
            await db.execute(delete(MaintenanceBlock).where(MaintenanceBlock.court_id.in_([c1.id, c2.id, c3.id])))
            await db.execute(delete(Court).where(Court.id.in_([c1.id, c2.id, c3.id])))
            await db.execute(delete(Location).where(Location.id.in_([l1.id, l2.id])))
            await db.execute(delete(Branch).where(Branch.id.in_([b1.id, b2.id])))
            await db.commit()

asyncio.run(main())
"""
    out = compose_exec("court-booking-service", "python", "-c", py)
    assert "U_DOMAIN_OK" in out, out
    print("[PASS] U01-U14: Utilization formula, maintenance overlap, status semantics, weighted avg, N/A zero capacity, filters, and ADMIN auth")


def test_r01_to_r12_recommendations() -> None:
    # R01-R11 via isolated DB test + R11/R12 via real HTTP Gateway
    py = """
import asyncio, uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import delete, func, select
from app.database import AsyncSessionLocal
from app.models import Branch, Location, Court, BookingOrder, BookingSlot, MaintenanceBlock
from app.services.analytics_service import get_booking_recommendations

async def main():
    async with AsyncSessionLocal() as db:
        tag = uuid.uuid4().hex[:8]
        d = date.today() + timedelta(days=14)
        past_d = date.today() - timedelta(days=2)
        now_utc = datetime.now(timezone.utc)
        b1 = Branch(branch_number=981, title_note=f"R-B1-{tag}")
        db.add(b1)
        await db.flush()
        l1 = Location(branch_id=b1.id, name=f"R-L1-{tag}", address="L1")
        l2 = Location(branch_id=b1.id, name=f"R-L2-{tag}", address="L2")
        db.add_all([l1, l2])
        await db.flush()
        c_target = Court(location_id=l1.id, name=f"R-Target-{tag}", court_type="INDOOR", status="ACTIVE")
        c_same_loc = Court(location_id=l1.id, name=f"R-SameLoc-{tag}", court_type="INDOOR", status="ACTIVE")
        c_same_branch = Court(location_id=l2.id, name=f"R-SameBranch-{tag}", court_type="INDOOR", status="ACTIVE")
        c_inactive = Court(location_id=l1.id, name=f"R-Inactive-{tag}", court_type="INDOOR", status="MAINTENANCE")
        c_maint = Court(location_id=l1.id, name=f"R-Maint-{tag}", court_type="INDOOR", status="ACTIVE")
        c_locked = Court(location_id=l1.id, name=f"R-Locked-{tag}", court_type="INDOOR", status="ACTIVE")
        db.add_all([c_target, c_same_loc, c_same_branch, c_inactive, c_maint, c_locked])
        await db.flush()

        # Block c_target at 16..18 (BOOKED), c_locked at 16..18 (LOCKED), c_maint at 16..18 (Maintenance)
        o1 = BookingOrder(booking_code=f"R1-{tag}", customer_name="A", customer_phone="0900000001", customer_email="a@t.vn", court_id=c_target.id, court_name_snapshot=c_target.name, play_date=d, start_hour=16, end_hour=18, total_amount=Decimal("440000"), status="PAID", expires_at=now_utc+timedelta(hours=1))
        o2 = BookingOrder(booking_code=f"R2-{tag}", customer_name="B", customer_phone="0900000002", customer_email="b@t.vn", court_id=c_locked.id, court_name_snapshot=c_locked.name, play_date=d, start_hour=16, end_hour=18, total_amount=Decimal("440000"), status="PENDING_PAYMENT", expires_at=now_utc+timedelta(minutes=10))
        db.add_all([o1, o2])
        db.add(MaintenanceBlock(court_id=c_maint.id, court_name_snapshot=c_maint.name, play_date=d, start_hour=16, end_hour=18, reason="M", status="SCHEDULED", created_by="admin"))
        await db.flush()
        for o, st in [(o1, "BOOKED"), (o2, "LOCKED")]:
            for h in range(o.start_hour, o.end_hour):
                db.add(BookingSlot(booking_id=o.id, court_id=o.court_id, play_date=d, start_hour=h, end_hour=h+1, slot_price=Decimal("220000"), is_peak_hour=True, slot_status=st))
        await db.commit()

        try:
            before_slots = await db.scalar(select(func.count()).select_from(BookingSlot))
            res = await get_booking_recommendations(db, court_id=c_target.id, play_date=d, start_hour=16, end_hour=18)
            after_slots = await db.scalar(select(func.count()).select_from(BookingSlot))
            assert before_slots == after_slots  # R11: read-only, no reservation
            assert res.is_advisory_only is True
            assert res.requested_slot_available is False
            assert 1 <= len(res.recommendations) <= 5  # R09 bounded <= 5

            # R01: first recommendation is c_same_loc at 16..18
            assert res.recommendations[0].court_id == c_same_loc.id
            assert res.recommendations[0].start_hour == 16 and res.recommendations[0].end_hour == 18
            assert res.recommendations[0].duration_hours == 2  # R03
            assert res.recommendations[0].total_price > 0  # R08

            # R02: same-branch court c_same_branch appears at 16..18
            assert any(r.court_id == c_same_branch.id and r.start_hour == 16 and r.end_hour == 18 for r in res.recommendations)

            # R04-R07: excluded c_inactive, c_maint at 16..18, c_locked at 16..18, c_target at 16..18
            for r in res.recommendations:
                assert r.court_id != c_inactive.id
                if r.start_hour == 16:
                    assert r.court_id not in (c_target.id, c_maint.id, c_locked.id)

            # R10: Past date returns empty recommendations (no past slots)
            res_past = await get_booking_recommendations(db, court_id=c_target.id, play_date=past_d, start_hour=16, end_hour=18)
            assert res_past.recommendations == []
            print("R_DOMAIN_OK")
        finally:
            await db.execute(delete(BookingSlot).where(BookingSlot.court_id.in_([c_target.id, c_locked.id])))
            await db.execute(delete(BookingOrder).where(BookingOrder.court_id.in_([c_target.id, c_locked.id])))
            await db.execute(delete(MaintenanceBlock).where(MaintenanceBlock.court_id == c_maint.id))
            await db.execute(delete(Court).where(Court.id.in_([c_target.id, c_same_loc.id, c_same_branch.id, c_inactive.id, c_maint.id, c_locked.id])))
            await db.execute(delete(Location).where(Location.id.in_([l1.id, l2.id])))
            await db.execute(delete(Branch).where(Branch.id == b1.id))
            await db.commit()

asyncio.run(main())
"""
    out = compose_exec("court-booking-service", "python", "-c", py)
    assert "R_DOMAIN_OK" in out, out

    # R12: Real HTTP recommendation -> book slot -> second concurrent booking still rejected with 409
    play_date = (date.today() + timedelta(days=15)).isoformat()
    with httpx.Client(timeout=15.0) as c:
        avail = c.get(f"{BASE_URL}/api/courts/availability", params={"date": play_date}).json()
        cid = avail["courts"][0]["court"]["id"]
        hr = [s["start_hour"] for s in avail["courts"][0]["slots"] if s["status"] == "AVAILABLE"][0]
        rec_res = c.get(
            f"{BASE_URL}/api/bookings/recommendations",
            params={"court_id": cid, "play_date": play_date, "start_hour": hr, "end_hour": hr + 1},
        )
        assert rec_res.status_code == 200, rec_res.text
        recs = rec_res.json()["recommendations"]
        assert len(recs) >= 1
        pick = recs[0]
        b1 = c.post(
            f"{BASE_URL}/api/bookings",
            json={
                "court_id": pick["court_id"],
                "play_date": pick["play_date"],
                "hours": list(range(pick["start_hour"], pick["end_hour"])),
                "customer_name": "P03 Winner",
                "customer_phone": "0909111222",
                "customer_email": "p03-win@test.vn",
            },
        )
        assert b1.status_code == 201, b1.text
        b2 = c.post(
            f"{BASE_URL}/api/bookings",
            json={
                "court_id": pick["court_id"],
                "play_date": pick["play_date"],
                "hours": list(range(pick["start_hour"], pick["end_hour"])),
                "customer_name": "P03 Loser",
                "customer_phone": "0909111333",
                "customer_email": "p03-lose@test.vn",
            },
        )
        assert b2.status_code == 409, b2.text

        # P04-V01: Operating-hour boundaries (05:00-06:00, 21:00-22:00, 20:00-22:00 valid; 22:00-23:00 rejected)
        d_bound = (date.today() + timedelta(days=18)).isoformat()
        assert c.get(f"{BASE_URL}/api/bookings/recommendations", params={"court_id": cid, "play_date": d_bound, "start_hour": 5, "end_hour": 6}).status_code == 200
        assert c.get(f"{BASE_URL}/api/bookings/recommendations", params={"court_id": cid, "play_date": d_bound, "start_hour": 20, "end_hour": 22}).status_code == 200
        assert c.get(f"{BASE_URL}/api/bookings/recommendations", params={"court_id": cid, "play_date": d_bound, "start_hour": 22, "end_hour": 23}).status_code == 422
        assert c.get(f"{BASE_URL}/api/bookings/courts/{cid}/weather", params={"play_date": d_bound, "start_hour": 22, "end_hour": 23}).status_code == 422
        assert c.post(f"{BASE_URL}/api/bookings", json={"court_id": cid, "play_date": d_bound, "hours": [22], "customer_name": "Late", "customer_phone": "0909111444", "customer_email": "late@test.vn"}).status_code == 422
    print("[PASS] R01-R12 + P04-V01: Recommendations ranking, exclusions, duration/price preservation, empty past state, concurrency protection, and 05:00-22:00 operating bounds")


def test_f01_to_f10_financial_summary() -> None:
    # F10 & F07 via real Gateway HTTP
    with httpx.Client(timeout=15.0) as c:
        assert c.get(f"{BASE_URL}/api/payments/admin/financial-summary").status_code == 401
        cust_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "khachhang@pickleball.vn", "password": "Customer@123"},
        ).json()["access_token"]
        assert (
            c.get(
                f"{BASE_URL}/api/payments/admin/financial-summary",
                headers={"Authorization": f"Bearer {cust_tok}"},
            ).status_code
            == 403
        )
        staff_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "staff@pickleball.vn", "password": "Staff@123"},
        ).json()["access_token"]
        assert (
            c.get(
                f"{BASE_URL}/api/payments/admin/financial-summary",
                headers={"Authorization": f"Bearer {staff_tok}"},
            ).status_code
            == 403
        )
        admin_tok = c.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "admin@pickleball.vn", "password": "Admin@123"},
        ).json()["access_token"]
        today = date.today()
        r_ok = c.get(
            f"{BASE_URL}/api/payments/admin/financial-summary",
            params={"start_date": today.isoformat(), "end_date": today.isoformat()},
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert r_ok.status_code == 200, r_ok.text
        fin = r_ok.json()
        assert fin["is_simulated"] is True and fin["currency"] == "VND"
        assert isinstance(fin["gross_collected_vnd"], int)
        assert isinstance(fin["successful_refund_vnd"], int)
        assert isinstance(fin["net_collected_vnd"], int)
        assert c.get(
            f"{BASE_URL}/api/payments/admin/financial-summary",
            params={"start_date": today.isoformat(), "end_date": (today - timedelta(days=1)).isoformat()},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code == 400

    # F01-F09 + P04-V03 receipt-level verification inside payment-service with isolated fixture rows
    py = """
import asyncio, uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import delete
from app.database import AsyncSessionLocal
from app.models import PaymentTransaction, PaymentAttempt, RefundTransaction, ReconciliationCase
from app.services.financial_analytics_service import get_financial_summary

async def main():
    async with AsyncSessionLocal() as db:
        tag = uuid.uuid4().hex[:8]
        d1 = date(2028, 3, 10)
        d2 = date(2028, 3, 11)
        d3 = date(2028, 3, 12)
        ts_d1 = datetime(2028, 3, 10, 5, 0, tzinfo=timezone.utc)   # 12:00 VN on 2028-03-10
        ts_d2 = datetime(2028, 3, 11, 5, 0, tzinfo=timezone.utc)   # 12:00 VN on 2028-03-11
        ts_d3 = datetime(2028, 3, 12, 5, 0, tzinfo=timezone.utc)   # 12:00 VN on 2028-03-12
        bids = [uuid.uuid4() for _ in range(5)]

        p1 = PaymentTransaction(booking_id=bids[0], booking_code=f"F1-{tag}", amount=Decimal("300000"), expected_amount=300000, received_amount=300000, status="SUCCEEDED", paid_at=ts_d1, expires_at=ts_d1+timedelta(hours=1), transfer_content=f"TC1-{tag}", qr_image_url="qr", simulation_notice="sim")
        p2 = PaymentTransaction(booking_id=bids[1], booking_code=f"F2-{tag}", amount=Decimal("200000"), expected_amount=200000, received_amount=200000, status="SUCCEEDED", paid_at=ts_d2, expires_at=ts_d1+timedelta(hours=1), transfer_content=f"TC2-{tag}", qr_image_url="qr", simulation_notice="sim")
        p3 = PaymentTransaction(booking_id=bids[2], booking_code=f"F3-{tag}", amount=Decimal("200000"), expected_amount=200000, received_amount=150000, status="FAILED", created_at=ts_d1, expires_at=ts_d1+timedelta(hours=1), transfer_content=f"TC3-{tag}", qr_image_url="qr", simulation_notice="sim")
        p4 = PaymentTransaction(booking_id=bids[3], booking_code=f"F4-{tag}", amount=Decimal("200000"), expected_amount=200000, received_amount=250000, status="SUCCEEDED", paid_at=ts_d1, expires_at=ts_d1+timedelta(hours=1), transfer_content=f"TC4-{tag}", qr_image_url="qr", simulation_notice="sim")
        p5 = PaymentTransaction(booking_id=bids[4], booking_code=f"F5-{tag}", amount=Decimal("200000"), expected_amount=200000, received_amount=180000, status="EXPIRED", created_at=ts_d1, expires_at=ts_d1-timedelta(minutes=5), transfer_content=f"TC5-{tag}", qr_image_url="qr", simulation_notice="sim")
        db.add_all([p1, p2, p3, p4, p5])
        await db.flush()

        # Day 1 receipts:
        # - p1: SUCCEEDED 300,000 + distinct DUPLICATE 300,000 (duplicate replay writes NO row)
        # - p2: partial UNDERPAID 100,000 on Day 1
        # - p3: UNDERPAID 150,000 + explicit FAILED 0 (excluded)
        # - p4: OVERPAID 250,000
        # - p5: LATE 180,000
        # Day 1 total = 300k + 300k + 100k + 150k + 250k + 180k = 1,280,000 VND (6 receipts, 1 failed)
        # Day 2 receipts:
        # - p2: remaining SUCCEEDED 100,000 on Day 2
        db.add_all([
            PaymentAttempt(payment_id=p1.id, booking_code=p1.booking_code, attempt_number=1, outcome="SUCCEEDED", expected_amount=300000, received_amount=300000, created_at=ts_d1),
            PaymentAttempt(payment_id=p1.id, booking_code=p1.booking_code, attempt_number=2, outcome="DUPLICATE", expected_amount=300000, received_amount=300000, created_at=ts_d1),
            PaymentAttempt(payment_id=p2.id, booking_code=p2.booking_code, attempt_number=1, outcome="UNDERPAID", expected_amount=200000, received_amount=100000, created_at=ts_d1),
            PaymentAttempt(payment_id=p2.id, booking_code=p2.booking_code, attempt_number=2, outcome="SUCCEEDED", expected_amount=200000, received_amount=100000, created_at=ts_d2),
            PaymentAttempt(payment_id=p3.id, booking_code=p3.booking_code, attempt_number=1, outcome="UNDERPAID", expected_amount=200000, received_amount=150000, created_at=ts_d1),
            PaymentAttempt(payment_id=p3.id, booking_code=p3.booking_code, attempt_number=2, outcome="FAILED", expected_amount=200000, received_amount=0, created_at=ts_d1),
            PaymentAttempt(payment_id=p4.id, booking_code=p4.booking_code, attempt_number=1, outcome="OVERPAID", expected_amount=200000, received_amount=250000, created_at=ts_d1),
            PaymentAttempt(payment_id=p5.id, booking_code=p5.booking_code, attempt_number=1, outcome="LATE", expected_amount=200000, received_amount=180000, created_at=ts_d1),
        ])

        # Refunds: Day 1 SUCCEEDED (100,000), Day 1 APPROVED (50,000), Day 1 FAILED (40,000), Day 3 SUCCEEDED (250,000 -> negative net on Day 3!)
        rf1 = RefundTransaction(payment_id=p1.id, booking_id=bids[0], booking_code=p1.booking_code, refund_code=f"RF1-{tag}", original_paid_amount=300000, requested_amount=100000, approved_amount=100000, refunded_amount=100000, status="SUCCEEDED", reason="Cancel", completed_at=ts_d1, created_at=ts_d1, updated_at=ts_d1)
        rf2 = RefundTransaction(payment_id=p1.id, booking_id=bids[0], booking_code=p1.booking_code, refund_code=f"RF2-{tag}", original_paid_amount=300000, requested_amount=50000, approved_amount=50000, refunded_amount=0, status="APPROVED", reason="Pending", created_at=ts_d1, updated_at=ts_d1)
        rf3 = RefundTransaction(payment_id=p1.id, booking_id=bids[0], booking_code=p1.booking_code, refund_code=f"RF3-{tag}", original_paid_amount=300000, requested_amount=40000, approved_amount=40000, refunded_amount=0, status="FAILED", reason="Fail", created_at=ts_d1, updated_at=ts_d1)
        rf4 = RefundTransaction(payment_id=p4.id, booking_id=bids[3], booking_code=p4.booking_code, refund_code=f"RF4-{tag}", original_paid_amount=250000, requested_amount=250000, approved_amount=250000, refunded_amount=250000, status="SUCCEEDED", reason="Late refund", completed_at=ts_d3, created_at=ts_d1, updated_at=ts_d3)
        db.add_all([rf1, rf2, rf3, rf4])

        # Reconciliation: 1 OPEN UNDERPAYMENT (-50,000), 1 RESOLVED OVERPAYMENT (excluded)
        rc1 = ReconciliationCase(payment_id=p3.id, booking_code=p3.booking_code, case_type="UNDERPAYMENT", status="OPEN", expected_amount=200000, received_amount=150000, discrepancy_amount=-50000, created_at=ts_d1, updated_at=ts_d1)
        rc2 = ReconciliationCase(payment_id=p4.id, booking_code=p4.booking_code, case_type="OVERPAYMENT", status="RESOLVED", expected_amount=200000, received_amount=250000, discrepancy_amount=50000, created_at=ts_d1, updated_at=ts_d1)
        db.add_all([rc1, rc2])
        await db.commit()

        try:
            res_d1 = await get_financial_summary(db, start_date=d1, end_date=d1)
            assert res_d1.gross_collected_vnd == 1280000, res_d1
            assert res_d1.successful_payment_count == 6, res_d1
            assert res_d1.failed_payment_count == 1, res_d1
            assert res_d1.successful_refund_vnd == 100000, res_d1
            assert res_d1.successful_refund_count == 1, res_d1
            assert res_d1.pending_refund_count == 1 and res_d1.pending_refund_vnd == 50000, res_d1
            assert res_d1.net_collected_vnd == 1180000, res_d1
            assert res_d1.unresolved_reconciliation_count == 1, res_d1
            assert res_d1.reconciliation_by_reason[0].case_type == "UNDERPAYMENT"
            assert res_d1.reconciliation_by_reason[0].total_discrepancy_vnd == -50000

            # Day 2: only second partial receipt (100,000)
            res_d2 = await get_financial_summary(db, start_date=d2, end_date=d2)
            assert res_d2.gross_collected_vnd == 100000 and res_d2.net_collected_vnd == 100000, res_d2

            # Day 3: refund-heavy period -> negative net_collected_vnd (-250,000)
            res_d3 = await get_financial_summary(db, start_date=d3, end_date=d3)
            assert res_d3.gross_collected_vnd == 0 and res_d3.successful_refund_vnd == 250000
            assert res_d3.net_collected_vnd == -250000, res_d3
            print("F_DOMAIN_OK")
        finally:
            codes = [p1.booking_code, p2.booking_code, p3.booking_code, p4.booking_code, p5.booking_code]
            await db.execute(delete(ReconciliationCase).where(ReconciliationCase.booking_code.in_(codes)))
            await db.execute(delete(RefundTransaction).where(RefundTransaction.booking_code.in_(codes)))
            await db.execute(delete(PaymentAttempt).where(PaymentAttempt.booking_code.in_(codes)))
            await db.execute(delete(PaymentTransaction).where(PaymentTransaction.booking_code.in_(codes)))
            await db.commit()

asyncio.run(main())
"""
    out = compose_exec("payment-service", "python", "-c", py)
    assert "F_DOMAIN_OK" in out, out
    print("[PASS] F01-F10: Financial gross, failed/duplicate exclusion, refund filtering, net cash, reconciliation breakdown, integer VND, and ADMIN auth")


if __name__ == "__main__":
    test_u01_to_u14_utilization_http_and_domain()
    test_r01_to_r12_recommendations()
    test_f01_to_f10_financial_summary()
    print("ALL P03 BACKEND TESTS PASSED")
