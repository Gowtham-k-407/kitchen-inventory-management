from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class RecipeIngredientDTO(BaseModel):
    ingredient_id: UUID
    ingredient_name: str
    quantity_per_serving: Decimal = Field(gt=0)
    unit: str
    wastage_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)


class DishRecipeDTO(BaseModel):
    dish_id: UUID
    tenant_id: UUID
    dish_name: str
    cuisine_name: str | None = None
    dish_category: str
    selling_price: Decimal | None = None
    is_active: bool = True
    recipe_id: UUID | None = None
    recipe_version: int | None = None
    ingredients: list[RecipeIngredientDTO] = Field(default_factory=list)


class DishDemandItem(BaseModel):
    dish_id: UUID
    servings: Decimal = Field(gt=0)


class IngredientRequirementRequest(BaseModel):
    dishes: list[DishDemandItem] = Field(min_length=1)


class IngredientRequirementItem(BaseModel):
    ingredient_id: UUID
    ingredient_name: str
    required_quantity: Decimal
    unit: str
