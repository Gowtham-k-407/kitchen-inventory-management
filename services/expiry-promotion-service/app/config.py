from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class ExpiryPromoSettings(BaseServiceSettings):
    service_name: str = "expiry-promotion-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_expiry_promo",
        validation_alias="EXPIRY_DATABASE_URL",
    )
    inventory_service_url: str = "http://127.0.0.1:8002"
    recipe_service_url: str = "http://127.0.0.1:8003"
    billing_service_url: str = "http://127.0.0.1:8004"
    default_warning_days: int = 5
    critical_days: int = 1


@lru_cache
def get_settings() -> ExpiryPromoSettings:
    return ExpiryPromoSettings()
