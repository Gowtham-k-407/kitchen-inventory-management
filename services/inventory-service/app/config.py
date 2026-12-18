from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class InventorySettings(BaseServiceSettings):
    service_name: str = "inventory-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_inventory",
        validation_alias="INVENTORY_DATABASE_URL",
    )
    default_expiry_warning_days: int = 3


@lru_cache
def get_settings() -> InventorySettings:
    return InventorySettings()
