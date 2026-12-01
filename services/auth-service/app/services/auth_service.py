import asyncio
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from fastapi import HTTPException, status
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.metrics import AUTH_EVENTS_TOTAL
from app.models import GoogleAuthNonce, User
from app.schemas import (
    AuthTokenResponse,
    CreateUserByAdminRequest,
    GoogleChallengeResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.security import create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class _TimeoutSession(requests.Session):
    def __init__(self, timeout_seconds: float) -> None:
        super().__init__()
        self._timeout_seconds = timeout_seconds

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self._timeout_seconds)
        return super().request(method, url, **kwargs)


def _verify_google_token_sync(credential: str, audience: str, timeout_seconds: float) -> dict[str, Any]:
    with _TimeoutSession(timeout_seconds) as session:
        transport = google_requests.Request(session=session)
        return google_id_token.verify_oauth2_token(credential, transport, audience)


async def verify_google_id_token(credential: str) -> dict[str, Any]:
    """Verify a Google OIDC ID token off the event loop with bounded HTTP timeout."""
    try:
        claims = await asyncio.to_thread(
            _verify_google_token_sync,
            credential,
            settings.google_client_id.strip(),
            settings.google_verify_timeout_seconds,
        )
    except TransportError as exc:
        logger.warning("Google certificate/network verification failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối máy chủ xác thực Google",
        ) from exc
    except (GoogleAuthError, ValueError, TypeError) as exc:
        logger.info("Rejected Google ID token: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token Google không hợp lệ hoặc đã hết hạn",
        ) from exc
    return claims


async def seed_default_users(db: AsyncSession) -> None:
    if settings.app_env.lower() == "production":
        return
    defaults = [
        ("admin@pickleball.vn", "Admin@123", "Quản trị viên Sân", "0901000001", "ADMIN"),
        ("staff@pickleball.vn", "Staff@123", "Nhân viên Quét vé", "0901000002", "STAFF"),
        ("khachhang@pickleball.vn", "Customer@123", "Nguyễn Minh Đăng", "0901000003", "CUSTOMER"),
    ]
    for email, raw_pw, full_name, phone, role in defaults:
        existing = await db.scalar(select(User).where(User.email == email))
        if not existing:
            db.add(
                User(
                    email=email,
                    password_hash=hash_password(raw_pw),
                    auth_provider="LOCAL",
                    google_sub=None,
                    full_name=full_name,
                    phone=phone,
                    role=role,
                )
            )
    await db.commit()


async def register_customer(db: AsyncSession, data: RegisterRequest) -> AuthTokenResponse:
    normalized_email = data.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        AUTH_EVENTS_TOTAL.labels(event="register", status="duplicate").inc()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email đã được đăng ký")

    user = User(
        email=normalized_email,
        password_hash=hash_password(data.password),
        auth_provider="LOCAL",
        google_sub=None,
        full_name=data.full_name.strip(),
        phone=data.phone.strip(),
        role="CUSTOMER",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token, expires_in = create_access_token(str(user.id), user.email, user.role, user.full_name)
    AUTH_EVENTS_TOTAL.labels(event="register", status="success").inc()
    return AuthTokenResponse(access_token=token, expires_in=expires_in, user=UserResponse.model_validate(user))


async def login_user(db: AsyncSession, data: LoginRequest) -> AuthTokenResponse:
    normalized_email = data.email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if (
        not user
        or user.auth_provider != "LOCAL"
        or not user.password_hash
        or not verify_password(data.password, user.password_hash)
    ):
        AUTH_EVENTS_TOTAL.labels(event="login", status="failed").inc()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email hoặc mật khẩu không đúng")
    if not user.is_active:
        AUTH_EVENTS_TOTAL.labels(event="login", status="inactive").inc()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")

    token, expires_in = create_access_token(str(user.id), user.email, user.role, user.full_name)
    AUTH_EVENTS_TOTAL.labels(event="login", status="success").inc()
    return AuthTokenResponse(access_token=token, expires_in=expires_in, user=UserResponse.model_validate(user))


async def create_google_challenge(db: AsyncSession, browser_binding: str) -> GoogleChallengeResponse:
    if not settings.enable_google_auth or not settings.google_client_id.strip():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Đăng nhập Google hiện đang tắt")

    now = datetime.now(timezone.utc)
    ttl = max(60, int(settings.google_nonce_ttl_seconds))
    nonce = secrets.token_urlsafe(32)
    await db.execute(delete(GoogleAuthNonce).where(GoogleAuthNonce.expires_at <= now - timedelta(hours=1)))
    db.add(
        GoogleAuthNonce(
            nonce_hash=_sha256(nonce),
            browser_binding_hash=_sha256(browser_binding),
            expires_at=now + timedelta(seconds=ttl),
        )
    )
    await db.commit()
    return GoogleChallengeResponse(nonce=nonce, expires_in=ttl)


async def authenticate_google_user(
    db: AsyncSession,
    credential: str,
    browser_binding: str | None,
) -> AuthTokenResponse:
    if not settings.enable_google_auth or not settings.google_client_id.strip():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Đăng nhập Google hiện đang tắt")

    if not browser_binding:
        AUTH_EVENTS_TOTAL.labels(event="google_login", status="missing_challenge").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thiếu phiên thử thách trình duyệt cho đăng nhập Google",
        )

    claims = await verify_google_id_token(credential)

    issuer = str(claims.get("iss") or "")
    if issuer not in ("accounts.google.com", "https://accounts.google.com"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Issuer Google không hợp lệ")

    audience = claims.get("aud")
    if audience != settings.google_client_id.strip():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Audience Google không khớp")

    sub = str(claims.get("sub") or "").strip()
    raw_email = str(claims.get("email") or "").strip().lower()
    email_verified = claims.get("email_verified") is True
    token_nonce = str(claims.get("nonce") or "").strip()

    if not sub or not raw_email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Google thiếu định danh hoặc email")
    if not email_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email Google chưa được xác minh")
    if not token_nonce:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Google thiếu nonce bảo mật")

    is_authoritative_google_email = (
        raw_email.endswith("@gmail.com")
        or raw_email.endswith("@googlemail.com")
        or bool(str(claims.get("hd") or "").strip())
    )
    if not is_authoritative_google_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ hỗ trợ tài khoản Google sử dụng @gmail.com hoặc Google Workspace",
        )

    # Atomic single-use nonce consumption bound to the browser cookie
    now = datetime.now(timezone.utc)
    consumed_stmt = (
        update(GoogleAuthNonce)
        .where(
            GoogleAuthNonce.nonce_hash == _sha256(token_nonce),
            GoogleAuthNonce.browser_binding_hash == _sha256(browser_binding),
            GoogleAuthNonce.consumed_at.is_(None),
            GoogleAuthNonce.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(GoogleAuthNonce.id)
    )
    consumed_id = (await db.execute(consumed_stmt)).scalar_one_or_none()
    if not consumed_id:
        await db.rollback()
        AUTH_EVENTS_TOTAL.labels(event="google_login", status="invalid_nonce").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập Google không hợp lệ, đã hết hạn hoặc đã được sử dụng",
        )
    await db.commit()

    # Returning Google account lookup by stable google_sub
    user = await db.scalar(select(User).where(User.google_sub == sub))
    if user:
        if user.auth_provider != "GOOGLE":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Nhà cung cấp tài khoản không khớp")
        if not user.is_active:
            AUTH_EVENTS_TOTAL.labels(event="google_login", status="inactive").inc()
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")
        if user.email != raw_email:
            email_owner = await db.scalar(select(User).where(User.email == raw_email))
            if email_owner and email_owner.id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email Google mới đang trùng với tài khoản khác trên hệ thống",
                )
            user.email = raw_email
            await db.commit()
            await db.refresh(user)
        token, expires_in = create_access_token(str(user.id), user.email, user.role, user.full_name)
        AUTH_EVENTS_TOTAL.labels(event="google_login", status="success").inc()
        return AuthTokenResponse(access_token=token, expires_in=expires_in, user=UserResponse.model_validate(user))

    # New Google account: reject email collisions with LOCAL or other GOOGLE accounts
    existing_by_email = await db.scalar(select(User).where(User.email == raw_email))
    if existing_by_email:
        if existing_by_email.auth_provider == "LOCAL" or not existing_by_email.google_sub:
            AUTH_EVENTS_TOTAL.labels(event="google_login", status="local_collision").inc()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email này đã đăng ký bằng mật khẩu. Vui lòng đăng nhập bằng email và mật khẩu.",
            )
        AUTH_EVENTS_TOTAL.labels(event="google_login", status="sub_collision").inc()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email này đã được liên kết với một tài khoản Google khác.",
        )

    display_name = str(claims.get("name") or raw_email.split("@")[0]).strip()[:150] or "Khách hàng Google"
    new_user = User(
        email=raw_email,
        password_hash=None,
        auth_provider="GOOGLE",
        google_sub=sub,
        full_name=display_name,
        phone="",
        role="CUSTOMER",
        is_active=True,
    )
    db.add(new_user)
    try:
        await db.commit()
        await db.refresh(new_user)
    except IntegrityError:
        await db.rollback()
        concurrent_user = await db.scalar(select(User).where(User.google_sub == sub))
        if concurrent_user:
            if not concurrent_user.is_active:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")
            token, expires_in = create_access_token(
                str(concurrent_user.id),
                concurrent_user.email,
                concurrent_user.role,
                concurrent_user.full_name,
            )
            return AuthTokenResponse(
                access_token=token,
                expires_in=expires_in,
                user=UserResponse.model_validate(concurrent_user),
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email hoặc tài khoản Google đã tồn tại",
        )

    token, expires_in = create_access_token(str(new_user.id), new_user.email, new_user.role, new_user.full_name)
    AUTH_EVENTS_TOTAL.labels(event="google_register", status="success").inc()
    return AuthTokenResponse(access_token=token, expires_in=expires_in, user=UserResponse.model_validate(new_user))


async def create_user_by_admin(db: AsyncSession, data: CreateUserByAdminRequest) -> UserResponse:
    normalized_email = data.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email đã tồn tại")

    user = User(
        email=normalized_email,
        password_hash=hash_password(data.password),
        auth_provider="LOCAL",
        google_sub=None,
        full_name=data.full_name.strip(),
        phone=data.phone.strip(),
        role=data.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)
