from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class BillingSettings(BaseServiceSettings):
    service_name: str = "billing-integration-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_billing",
        validation_alias="BILLING_DATABASE_URL",
    )
    recipe_service_url: str = "http://127.0.0.1:8003"


@lru_cache
def get_settings() -> BillingSettings:
    return BillingSettings()
