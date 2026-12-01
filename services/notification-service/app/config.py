from pydantic_settings import BaseSettings

_INSECURE_DEFAULTS = {
    "",
    "soa-pickleball-jwt-super-secret-key-2026",
    "change-in-production",
}


class Settings(BaseSettings):
    service_name: str = "notification-service"
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://pickleball:pickleball_secret@localhost:5432/notification_db"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    jwt_secret: str = "soa-pickleball-jwt-super-secret-key-2026"
    jwt_algorithm: str = "HS256"
    notification_mode: str = "MAILPIT"  # MAILPIT | GMAIL_SMTP
    enable_external_email: bool = False
    allowed_external_recipients: str = ""
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    smtp_from: str = "noreply@pickleball-soa.vn"
    smtp_timeout_seconds: float = 10.0
    cors_origins: str = "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip() and o.strip() != "*"]

    @property
    def normalized_notification_mode(self) -> str:
        mode = (self.notification_mode or "MAILPIT").strip().upper()
        if mode not in ("MAILPIT", "GMAIL_SMTP"):
            raise RuntimeError(f"Unsupported NOTIFICATION_MODE: {self.notification_mode!r}")
        return mode

    @property
    def is_gmail_mode(self) -> bool:
        return self.normalized_notification_mode == "GMAIL_SMTP"

    @property
    def allowed_external_recipients_set(self) -> set[str]:
        return {
            addr.strip().lower()
            for addr in (self.allowed_external_recipients or "").split(",")
            if addr.strip()
        }

    def validate_notification_settings(self) -> None:
        mode = self.normalized_notification_mode
        if mode == "MAILPIT":
            if not self.smtp_host.strip() or self.smtp_port <= 0:
                raise RuntimeError("MAILPIT mode requires valid SMTP_HOST and SMTP_PORT")
            return

        # Strict GMAIL_SMTP requirements
        if not self.enable_external_email:
            raise RuntimeError("GMAIL_SMTP mode requires ENABLE_EXTERNAL_EMAIL=true")
        if self.smtp_host.strip().lower() != "smtp.gmail.com":
            raise RuntimeError("GMAIL_SMTP mode requires SMTP_HOST=smtp.gmail.com")
        if int(self.smtp_port) != 587:
            raise RuntimeError("GMAIL_SMTP mode requires SMTP_PORT=587 with STARTTLS")
        if not self.smtp_use_tls:
            raise RuntimeError("GMAIL_SMTP mode requires SMTP_USE_TLS=true (TLS cannot be downgraded)")
        if not self.smtp_user.strip() or not self.smtp_password.strip():
            raise RuntimeError("GMAIL_SMTP mode requires non-empty SMTP_USER and SMTP_PASSWORD")
        if "@" not in self.smtp_from.strip():
            raise RuntimeError("GMAIL_SMTP mode requires a valid SMTP_FROM sender address")
        if not self.allowed_external_recipients_set:
            raise RuntimeError("GMAIL_SMTP mode requires a non-empty ALLOWED_EXTERNAL_RECIPIENTS allowlist")

    def validate_production_settings(self) -> None:
        self.validate_notification_settings()
        if self.app_env.lower() != "production":
            return
        if not self.jwt_secret or len(self.jwt_secret.strip()) < 24 or self.jwt_secret.strip() in _INSECURE_DEFAULTS:
            raise RuntimeError("Unsafe or missing JWT_SECRET in production mode")


settings = Settings()
