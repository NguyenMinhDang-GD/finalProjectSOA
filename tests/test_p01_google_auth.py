"""P01 Automated Verification: Auth DB Migration + G01-G20 Google Identity Tests."""
import json
import os
import subprocess
import sys
from datetime import date, timedelta
import httpx

COMPOSE_PROJECT = os.environ.get("TEST_COMPOSE_PROJECT", "pkb-test")
COMPOSE_FILE = os.environ.get("TEST_COMPOSE_FILE", "docker-compose.test.yml")
BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:18080")


def compose_exec(service: str, *args: str) -> str:
    cmd = ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", COMPOSE_FILE, "exec", "-T", service, *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(args)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout.strip()


def run_migration_test() -> None:
    # 1. Create isolated v1.1 schema DB and verify idempotent migration
    compose_exec(
        "postgres-test",
        "psql", "-U", "pkb_test_user", "-d", "postgres",
        "-c", "DROP DATABASE IF EXISTS auth_v11_mig_test;",
    )
    compose_exec(
        "postgres-test",
        "psql", "-U", "pkb_test_user", "-d", "postgres",
        "-c", "CREATE DATABASE auth_v11_mig_test;",
    )
    v11_sql = """
    CREATE TABLE users (
        id UUID PRIMARY KEY,
        email VARCHAR(255) UNIQUE NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        full_name VARCHAR(150) NOT NULL,
        phone VARCHAR(30) NOT NULL DEFAULT '',
        role VARCHAR(20) NOT NULL DEFAULT 'CUSTOMER',
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    INSERT INTO users (id, email, password_hash, full_name, phone, role, is_active)
    VALUES ('11111111-1111-1111-1111-111111111111', 'v11local@pickleball.vn', '$2b$10$abcdefghijklmnopqrstuv', 'V11 Local', '0901111111', 'CUSTOMER', TRUE);
    """
    compose_exec("postgres-test", "psql", "-U", "pkb_test_user", "-d", "auth_v11_mig_test", "-c", v11_sql)

    mig_py = """
import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.database import Base

async def run():
    eng = create_async_engine("postgresql+asyncpg://pkb_test_user:pkb_test_password@postgres-test:5432/auth_v11_mig_test")
    stmts = [
        "ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(20) NOT NULL DEFAULT 'LOCAL'",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub VARCHAR(255)",
        "UPDATE users SET auth_provider = 'LOCAL' WHERE auth_provider IS NULL OR auth_provider = ''",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_google_sub ON users (google_sub) WHERE google_sub IS NOT NULL",
        \"\"\"DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_users_provider_credentials') THEN
                ALTER TABLE users ADD CONSTRAINT chk_users_provider_credentials CHECK (
                    (auth_provider = 'LOCAL' AND password_hash IS NOT NULL)
                    OR (auth_provider = 'GOOGLE' AND google_sub IS NOT NULL AND password_hash IS NULL)
                );
            END IF;
        END $$\"\"\",
    ]
    # Run twice to verify idempotency
    for _ in range(2):
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            for s in stmts:
                await conn.execute(text(s))
    async with eng.connect() as conn:
        row = (await conn.execute(text("SELECT id::text, role, auth_provider, google_sub FROM users WHERE email='v11local@pickleball.vn'"))).first()
        assert row == ('11111111-1111-1111-1111-111111111111', 'CUSTOMER', 'LOCAL', None), row
        idx = (await conn.execute(text("SELECT indexname FROM pg_indexes WHERE tablename='users' AND indexname='uq_users_google_sub'"))).scalar_one_or_none()
        assert idx == 'uq_users_google_sub', idx
    await eng.dispose()
    print("MIGRATION_V11_IDEMPOTENT_OK")

asyncio.run(run())
"""
    out = compose_exec("auth-service", "python", "-c", mig_py)
    assert "MIGRATION_V11_IDEMPOTENT_OK" in out, out
    compose_exec("postgres-test", "psql", "-U", "pkb_test_user", "-d", "postgres", "-c", "DROP DATABASE IF EXISTS auth_v11_mig_test;")
    print("[PASS] Migration test: v1.1 users schema migrated idempotently, preserving IDs, roles, and unique google_sub index")


def run_g01_disabled() -> None:
    with httpx.Client(timeout=10.0) as c:
        cfg = c.get(f"{BASE_URL}/api/auth/google/config")
        assert cfg.status_code == 200 and cfg.json() == {"enabled": False, "client_id": None}, cfg.text
        ch = c.get(f"{BASE_URL}/api/auth/google/challenge")
        assert ch.status_code == 403, ch.text
        gl = c.post(f"{BASE_URL}/api/auth/google", json={"credential": "x" * 40})
        assert gl.status_code == 403, gl.text
    print("[PASS] G01: Feature disabled hides config and rejects /challenge and /google with 403")


def run_g02_to_g18_inside_auth_service() -> None:
    test_py = """
import asyncio
from fastapi import HTTPException, Response
from google.auth.exceptions import GoogleAuthError, TransportError
from sqlalchemy import func, select
import app.services.auth_service as svc
from app.config import settings
from app.database import AsyncSessionLocal
from app.models import User
from app.routers.auth import google_challenge, google_login, login
from app.schemas import GoogleAuthRequest, LoginRequest

TEST_CLIENT_ID = "test-google-client.apps.googleusercontent.com"
orig_enabled = settings.enable_google_auth
orig_cid = settings.google_client_id
orig_verify = svc._verify_google_token_sync

settings.enable_google_auth = True
settings.google_client_id = TEST_CLIENT_ID

MOCK_TOKENS = {}

def fake_verify_sync(credential: str, audience: str, timeout_seconds: float):
    val = MOCK_TOKENS.get(credential)
    if isinstance(val, Exception):
        raise val
    if val is None:
        raise GoogleAuthError("Invalid signature")
    return val

svc._verify_google_token_sync = fake_verify_sync

async def get_nonce(binding="browser-a"):
    async with AsyncSessionLocal() as db:
        r = await google_challenge(Response(), pkb_g_challenge=binding, db=db)
        return r.nonce

async def call_google(cred, binding="browser-a"):
    async with AsyncSessionLocal() as db:
        try:
            res = await google_login(GoogleAuthRequest(credential=cred), pkb_g_challenge=binding, db=db)
            return 200, res
        except HTTPException as exc:
            return exc.status_code, exc.detail

async def call_local_login(email, pw):
    async with AsyncSessionLocal() as db:
        try:
            res = await login(LoginRequest(email=email, password=pw), db=db)
            return 200, res
        except HTTPException as exc:
            return exc.status_code, exc.detail

async def run():
    # G02 & G18: Valid Google identity creates 1 CUSTOMER (ignores role claim)
    n02 = await get_nonce("b-02")
    tok_g02 = "valid-google-token-g02-" + ("a" * 20)
    MOCK_TOKENS[tok_g02] = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-sub-002",
        "email": "google.player@gmail.com",
        "email_verified": True,
        "nonce": n02,
        "name": "Google Player",
        "role": "ADMIN",
    }
    st02, r02 = await call_google(tok_g02, "b-02")
    assert st02 == 200 and r02.user.role == "CUSTOMER" and r02.user.auth_provider == "GOOGLE" and r02.user.phone == "", (st02, r02)
    print("[PASS] G02 & G18: Valid Google token created 1 CUSTOMER and ignored role elevation")

    # G16: Replay same nonce, missing cookie, wrong nonce -> 401
    st16a, _ = await call_google(tok_g02, "b-02")
    assert st16a == 401, st16a
    st16b, _ = await call_google(tok_g02, None)
    assert st16b == 401, st16b
    await get_nonce("b-16c")
    tok_wrong_n = "wrong-nonce-token-" + ("b" * 20)
    MOCK_TOKENS[tok_wrong_n] = {**MOCK_TOKENS[tok_g02], "nonce": "completely-wrong-nonce"}
    st16c, _ = await call_google(tok_wrong_n, "b-16c")
    assert st16c == 401, st16c
    print("[PASS] G16: Reused, missing-cookie, and wrong nonce rejected with 401")

    # G03: Returning Google user preserves same user.id
    n03 = await get_nonce("b-03")
    tok_g03 = "returning-google-token-" + ("c" * 20)
    MOCK_TOKENS[tok_g03] = {**MOCK_TOKENS[tok_g02], "nonce": n03}
    st03, r03 = await call_google(tok_g03, "b-03")
    assert st03 == 200 and r03.user.id == r02.user.id, (st03, r03)
    print("[PASS] G03: Returning Google user preserved exact user ID")

    # G04: Invalid signature -> 401
    await get_nonce("b-04")
    st04, _ = await call_google("bad-sig-token-" + ("d" * 20), "b-04")
    assert st04 == 401, st04
    print("[PASS] G04: Invalid signature rejected with 401")

    # G05: Wrong audience -> 401
    n05 = await get_nonce("b-05")
    tok_g05 = "wrong-aud-token-" + ("e" * 20)
    MOCK_TOKENS[tok_g05] = {**MOCK_TOKENS[tok_g02], "aud": "other-client.apps.googleusercontent.com", "nonce": n05}
    st05, _ = await call_google(tok_g05, "b-05")
    assert st05 == 401, st05
    print("[PASS] G05: Wrong audience rejected with 401")

    # G06: Invalid issuer -> 401
    n06 = await get_nonce("b-06")
    tok_g06 = "wrong-iss-token-" + ("f" * 20)
    MOCK_TOKENS[tok_g06] = {**MOCK_TOKENS[tok_g02], "iss": "https://evil.example.com", "nonce": n06}
    st06, _ = await call_google(tok_g06, "b-06")
    assert st06 == 401, st06
    print("[PASS] G06: Invalid issuer rejected with 401")

    # G07: Expired token -> 401
    await get_nonce("b-07")
    tok_g07 = "expired-token-" + ("g" * 20)
    MOCK_TOKENS[tok_g07] = GoogleAuthError("Token expired")
    st07, _ = await call_google(tok_g07, "b-07")
    assert st07 == 401, st07
    print("[PASS] G07: Expired token rejected with 401")

    # G08: Unverified email -> 403
    n08 = await get_nonce("b-08")
    tok_g08 = "unverified-email-" + ("h" * 20)
    MOCK_TOKENS[tok_g08] = {**MOCK_TOKENS[tok_g02], "sub": "google-sub-008", "email": "unver@gmail.com", "email_verified": False, "nonce": n08}
    st08, _ = await call_google(tok_g08, "b-08")
    assert st08 == 403, st08
    print("[PASS] G08: Unverified email rejected with 403")

    # G09: Missing sub -> 401
    n09 = await get_nonce("b-09")
    tok_g09 = "missing-sub-" + ("i" * 20)
    MOCK_TOKENS[tok_g09] = {**MOCK_TOKENS[tok_g02], "sub": "", "nonce": n09}
    st09, _ = await call_google(tok_g09, "b-09")
    assert st09 == 401, st09
    print("[PASS] G09: Missing sub rejected with 401")

    # G10: Collision with existing LOCAL account -> 409
    async with AsyncSessionLocal() as db:
        from app.schemas import RegisterRequest
        await svc.register_customer(db, RegisterRequest(email="local.collision@gmail.com", password="Password@123", full_name="Local User", phone="0901234567"))
    n10 = await get_nonce("b-10")
    tok_g10 = "local-collision-" + ("j" * 20)
    MOCK_TOKENS[tok_g10] = {**MOCK_TOKENS[tok_g02], "sub": "google-sub-010", "email": "local.collision@gmail.com", "nonce": n10}
    st10, _ = await call_google(tok_g10, "b-10")
    assert st10 == 409, st10
    print("[PASS] G10: Collision with existing LOCAL account rejected with 409 (no auto-link)")

    # G11: Collision with different google_sub on same email -> 409
    n11 = await get_nonce("b-11")
    tok_g11 = "sub-collision-" + ("k" * 20)
    MOCK_TOKENS[tok_g11] = {**MOCK_TOKENS[tok_g02], "sub": "google-sub-999", "email": "google.player@gmail.com", "nonce": n11}
    st11, _ = await call_google(tok_g11, "b-11")
    assert st11 == 409, st11
    print("[PASS] G11: Email collision with different google_sub rejected with 409")

    # G13: Google-only account cannot use password login -> 401
    st13, _ = await call_local_login("google.player@gmail.com", "AnyPassword123")
    assert st13 == 401, st13
    print("[PASS] G13: Google-only account rejected from password login (401)")

    # G12: Disabled Google account -> 403
    async with AsyncSessionLocal() as db:
        u = await db.scalar(select(User).where(User.google_sub == "google-sub-002"))
        u.is_active = False
        await db.commit()
    n12 = await get_nonce("b-12")
    tok_g12 = "disabled-google-" + ("l" * 20)
    MOCK_TOKENS[tok_g12] = {**MOCK_TOKENS[tok_g02], "nonce": n12}
    st12, _ = await call_google(tok_g12, "b-12")
    assert st12 == 403, st12
    print("[PASS] G12: Disabled Google account rejected with 403")

    # G17: Google verification transport failure -> 503
    await get_nonce("b-17")
    tok_g17 = "transport-fail-" + ("m" * 20)
    MOCK_TOKENS[tok_g17] = TransportError("JWKS timeout")
    st17, _ = await call_google(tok_g17, "b-17")
    assert st17 == 503, st17
    print("[PASS] G17: Google verification dependency failure handled safely (503)")

    # G15: Concurrent Google account creation -> exactly 1 account
    nonces = [(await get_nonce(f"browser-{i}"), f"browser-{i}") for i in range(5)]
    async def do_one(idx: int):
        n, b = nonces[idx]
        t = f"concurrent-tok-{idx}-" + ("n" * 20)
        MOCK_TOKENS[t] = {
            "iss": "https://accounts.google.com",
            "aud": TEST_CLIENT_ID,
            "sub": "google-sub-concurrent-15",
            "email": "concurrent.google@gmail.com",
            "email_verified": True,
            "nonce": n,
            "name": "Concurrent Google",
        }
        st, res = await call_google(t, b)
        assert st == 200, (st, res)
        return res
    results = await asyncio.gather(*[do_one(i) for i in range(5)])
    ids = {res.user.id for res in results}
    assert len(ids) == 1, f"Expected 1 user ID, got {ids}"
    async with AsyncSessionLocal() as db:
        cnt = await db.scalar(select(func.count()).select_from(User).where(User.google_sub == "google-sub-concurrent-15"))
        assert cnt == 1, f"Expected 1 DB row, got {cnt}"
    print("[PASS] G15: 5 concurrent Google registrations produced 1 CUSTOMER account")

asyncio.run(run())
settings.enable_google_auth = orig_enabled
settings.google_client_id = orig_cid
svc._verify_google_token_sync = orig_verify
"""
    out = compose_exec("auth-service", "python", "-c", test_py)
    print(out)
    assert "[PASS] G15" in out, out


def run_g14_g19_g20_http() -> None:
    with httpx.Client(timeout=15.0) as c:
        # G14: STAFF & ADMIN local login preserved
        for email, pw, role in [("staff@pickleball.vn", "Staff@123", "STAFF"), ("admin@pickleball.vn", "Admin@123", "ADMIN")]:
            r = c.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
            assert r.status_code == 200 and r.json()["user"]["role"] == role, r.text
        print("[PASS] G14: STAFF & ADMIN local password login preserved")

        # G19 & G20: Use JWT of concurrent.google@gmail.com (created in G15) to hit /api/auth/me & POST /api/bookings
        # Mint app JWT via auth-service security helper for that Google user to test downstream gateway + booking-service!
        mint_py = """
import asyncio
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models import User
from app.security import create_access_token
async def go():
    async with AsyncSessionLocal() as db:
        u = await db.scalar(select(User).where(User.google_sub == "google-sub-concurrent-15"))
        tok, _ = create_access_token(str(u.id), u.email, u.role, u.full_name)
        print(tok)
asyncio.run(go())
"""
        gtok = compose_exec("auth-service", "python", "-c", mint_py).splitlines()[-1].strip()
        ghdr = {"Authorization": f"Bearer {gtok}"}
        me = c.get(f"{BASE_URL}/api/auth/me", headers=ghdr)
        assert me.status_code == 200 and me.json()["auth_provider"] == "GOOGLE", me.text

        play_date = (date.today() + timedelta(days=9)).isoformat()
        avail = c.get(f"{BASE_URL}/api/courts/availability", params={"date": play_date}).json()
        cid = avail["courts"][0]["court"]["id"]
        hr = [s["start_hour"] for s in avail["courts"][0]["slots"] if s["status"] == "AVAILABLE"][0]
        bk = c.post(
            f"{BASE_URL}/api/bookings",
            headers=ghdr,
            json={"court_id": cid, "play_date": play_date, "hours": [hr], "customer_name": "Concurrent Google", "customer_phone": "0909555666", "customer_email": "concurrent.google@gmail.com"},
        )
        assert bk.status_code == 201, bk.text
        gcode = bk.json()["booking_code"]

        # G20: Local customer cannot access Google customer's booking
        ltok = c.post(f"{BASE_URL}/api/auth/login", json={"email": "khachhang@pickleball.vn", "password": "Customer@123"}).json()["access_token"]
        r_cross = c.get(f"{BASE_URL}/api/bookings/lookup/{gcode}", headers={"Authorization": f"Bearer {ltok}"})
        assert r_cross.status_code == 403, r_cross.text
        print(f"[PASS] G19 & G20: Google-issued app JWT accessed /api/auth/me + created {gcode}, and booking ownership isolation enforced (403)")


if __name__ == "__main__":
    run_migration_test()
    run_g01_disabled()
    run_g02_to_g18_inside_auth_service()
    run_g14_g19_g20_http()
    print("ALL_P01_GOOGLE_AUTH_TESTS_PASSED")
