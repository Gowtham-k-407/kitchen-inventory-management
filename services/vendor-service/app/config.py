from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class VendorSettings(BaseServiceSettings):
    service_name: str = "vendor-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_vendor",
        validation_alias="VENDOR_DATABASE_URL",
    )


@lru_cache
def get_settings() -> VendorSettings:
    return VendorSettings()
