from collections.abc import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def run_auth_migrations() -> None:
    """Idempotently migrate existing auth_db.users tables for Google Identity."""
    statements = [
        "ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(20) NOT NULL DEFAULT 'LOCAL'",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub VARCHAR(255)",
        "UPDATE users SET auth_provider = 'LOCAL' WHERE auth_provider IS NULL OR auth_provider = ''",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_google_sub ON users (google_sub) WHERE google_sub IS NOT NULL",
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'chk_users_provider_credentials'
            ) THEN
                ALTER TABLE users ADD CONSTRAINT chk_users_provider_credentials CHECK (
                    (auth_provider = 'LOCAL' AND password_hash IS NOT NULL)
                    OR (auth_provider = 'GOOGLE' AND google_sub IS NOT NULL AND password_hash IS NULL)
                );
            END IF;
        END $$
        """,
    ]
    async with engine.begin() as conn:
        for stmt in statements:
            await conn.execute(text(stmt))


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
