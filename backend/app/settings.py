from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Single source of truth for configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    env: str = "dev"
    jwt_secret: str = "dev-secret-change-me"

    database_url: str = ""
    app_url: str = "http://localhost:3000"

    cors_origins: str = ""

    rate_limit: str = "on"
    # Return the JWT in the JSON body of /signup, /login, /guest. Off = cookie only (safer vs XSS).
    expose_token: bool = False
    trust_proxy: bool = False
    # Proxies between the client and this API when TRUST_PROXY=true. 1 = one proxy (Render only).
    # Behind Vercel rewrite -> Render use 2, else every visitor shares the Vercel IP in the rate limiter.
    proxy_hops: int = 1

    max_upload_mb: int = 5
    max_import_mb: int = 20  # marketplace / Tally exports are bigger than plain CSVs
    max_skus: int = 150

    # Database migrations (Alembic) run on startup. Turn off only if you run `alembic upgrade head` yourself.
    auto_migrate: bool = True

    # Background jobs (imports, scheduled scans). One process, a few threads. See app/jobs.py.
    jobs_enabled: bool = True
    jobs_workers: int = 1
    jobs_max_active_per_user: int = 5

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = "no-reply@cash2cart.local"

    @property
    def prod(self) -> bool:
        return self.env.strip().lower() == "prod"

    @property
    def cors_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_origins(self) -> set[str]:
        origins = {
            self.app_url.rstrip("/"),
            *self.cors_list,
        }

        if not self.prod:
            origins.update(
                {
                    "http://localhost:3000",
                    "http://127.0.0.1:3000",
                }
            )

        return origins


@lru_cache
def get_settings() -> Settings:
    settings = Settings()

    if settings.prod:
        if settings.jwt_secret == "dev-secret-change-me":
            raise RuntimeError("JWT_SECRET must be changed in production")

        if len(settings.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters in production")

        if not settings.database_url:
            raise RuntimeError("DATABASE_URL must be set in production (SQLite on a cloud disk loses data)")

    return settings
