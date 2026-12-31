from functools import cached_property
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def find_root_env_file() -> str:
    """Locate the monorepo root .env regardless of the service working directory."""
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").exists() and (parent / "services").exists():
            return str(parent / ".env")
    return ".env"


ROOT_ENV_FILE = find_root_env_file()


class BaseServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_name: str = "kim-service"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/kim_identity"
    db_schema: str | None = None

    identity_service_url: str = "http://127.0.0.1:8001"
    jwks_url: str = "http://127.0.0.1:8001/api/v1/auth/.well-known/jwks.json"
    jwt_issuer: str = "kim-identity"
    jwt_audience: str = "kim-platform"
    jwt_public_key_pem: str | None = None

    internal_service_secret: str = "dev-change-me-internal-service-secret"
    authz_cache_ttl_seconds: int = Field(default=15, ge=0, le=300)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @model_validator(mode="after")
    def _validate_configuration(self) -> "BaseServiceSettings":
        if not self.database_url or not self.database_url.startswith("postgresql"):
            raise ValueError(f"[{self.service_name}] database_url must be a valid PostgreSQL URL")

        parsed_db = urlparse(self.database_url.replace("+psycopg", ""))
        if not parsed_db.hostname or not parsed_db.path.strip("/"):
            raise ValueError(f"[{self.service_name}] database_url must include hostname and database name")

        if not self.internal_service_secret or len(self.internal_service_secret) < 12:
            raise ValueError(f"[{self.service_name}] INTERNAL_SERVICE_SECRET must be at least 12 characters")

        if self.environment.lower() == "production":
            if self.internal_service_secret == "dev-change-me-internal-service-secret":
                raise ValueError(
                    f"[{self.service_name}] Insecure default INTERNAL_SERVICE_SECRET is not allowed in production"
                )
        return self

    @cached_property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
