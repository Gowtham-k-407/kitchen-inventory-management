from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class IdentitySettings(BaseServiceSettings):
    service_name: str = "identity-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_identity",
        validation_alias="IDENTITY_DATABASE_URL",
    )
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    service_token_expire_minutes: int = 10
    password_reset_expire_minutes: int = 30
    invitation_expire_days: int = 7

    jwt_private_key_pem: str | None = None
    jwt_key_id: str = "kim-identity-key-1"
    keys_dir: str = ".keys"

    login_rate_limit_max_attempts: int = 10
    login_rate_limit_window_seconds: int = 60

    allowed_service_clients: str = (
        "identity-service,inventory-service,recipe-service,billing-integration-service,"
        "forecasting-service,expiry-promotion-service,vendor-service,procurement-service,gateway"
    )

    @property
    def service_client_set(self) -> set[str]:
        return {s.strip() for s in self.allowed_service_clients.split(",") if s.strip()}


@lru_cache
def get_settings() -> IdentitySettings:
    return IdentitySettings()
