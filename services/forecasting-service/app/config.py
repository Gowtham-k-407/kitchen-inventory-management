from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class ForecastingSettings(BaseServiceSettings):
    service_name: str = "forecasting-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_forecasting",
        validation_alias="FORECASTING_DATABASE_URL",
    )
    billing_service_url: str = "http://127.0.0.1:8004"
    recipe_service_url: str = "http://127.0.0.1:8003"
    inventory_service_url: str = "http://127.0.0.1:8002"
    min_days_for_ml: int = 21


@lru_cache
def get_settings() -> ForecastingSettings:
    return ForecastingSettings()
