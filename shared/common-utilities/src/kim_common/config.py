from functools import cached_property
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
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
    authz_cache_ttl_seconds: int = 15

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @cached_property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
