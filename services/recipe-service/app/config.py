from functools import lru_cache
from pydantic import Field
from kim_common.config import BaseServiceSettings


class RecipeSettings(BaseServiceSettings):
    service_name: str = "recipe-service"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/kim_recipe",
        validation_alias="RECIPE_DATABASE_URL",
    )
    inventory_service_url: str = "http://127.0.0.1:8002"


@lru_cache
def get_settings() -> RecipeSettings:
    return RecipeSettings()
