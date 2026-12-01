import secrets
import uuid
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import (
    AuthTokenResponse,
    CreateUserByAdminRequest,
    GoogleAuthRequest,
    GoogleChallengeResponse,
    GoogleConfigResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.security import get_current_claims, require_roles, verify_internal_key
from app.services.auth_service import (
    authenticate_google_user,
    create_google_challenge,
    create_user_by_admin,
    login_user,
    register_customer,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Users"])

GOOGLE_CHALLENGE_COOKIE = "pkb_g_challenge"


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    return await register_customer(db, payload)


@router.post("/login", response_model=AuthTokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    return await login_user(db, payload)


@router.get("/google/config", response_model=GoogleConfigResponse)
async def google_config():
    enabled = bool(settings.enable_google_auth and settings.google_client_id.strip())
    return GoogleConfigResponse(
        enabled=enabled,
        client_id=settings.google_client_id.strip() if enabled else None,
    )


@router.get("/google/challenge", response_model=GoogleChallengeResponse)
async def google_challenge(
    response: Response,
    pkb_g_challenge: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    binding = pkb_g_challenge or secrets.token_urlsafe(24)
    challenge = await create_google_challenge(db, binding)
    response.set_cookie(
        key=GOOGLE_CHALLENGE_COOKIE,
        value=binding,
        max_age=challenge.expires_in,
        httponly=True,
        samesite="lax",
        secure=settings.app_env.lower() == "production",
        path="/api/auth/google",
    )
    return challenge


@router.post("/google", response_model=AuthTokenResponse)
async def google_login(
    payload: GoogleAuthRequest,
    pkb_g_challenge: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await authenticate_google_user(db, payload.credential, pkb_g_challenge)


@router.get("/me", response_model=UserResponse)
async def get_me(claims: dict = Depends(get_current_claims), db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.id == uuid.UUID(claims["sub"])))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khóa")
    return UserResponse.model_validate(user)


@router.get("/users", response_model=list[UserResponse])
async def list_users(
    _: dict = Depends(require_roles("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.scalars(select(User).order_by(User.created_at.desc()))
    return [UserResponse.model_validate(u) for u in result.all()]


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: CreateUserByAdminRequest,
    _: dict = Depends(require_roles("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return await create_user_by_admin(db, payload)


@router.get("/internal/users/{user_id}/status")
async def internal_user_status(
    user_id: uuid.UUID,
    _: None = Depends(verify_internal_key),
    db: AsyncSession = Depends(get_db),
):
    user = await db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"id": str(user.id), "is_active": user.is_active, "role": user.role}
