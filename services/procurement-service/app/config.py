from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class ProcurementSettings(BaseServiceSettings):
    service_name: str = "procurement-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_procurement",
        validation_alias="PROCUREMENT_DATABASE_URL",
    )
    forecasting_service_url: str = "http://127.0.0.1:8005"
    vendor_service_url: str = "http://127.0.0.1:8007"
    inventory_service_url: str = "http://127.0.0.1:8002"


@lru_cache
def get_settings() -> ProcurementSettings:
    return ProcurementSettings()
