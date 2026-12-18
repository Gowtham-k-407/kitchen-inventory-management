from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class CuisineCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None


class CuisineResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    created_at: datetime


class RecipeIngredientInput(BaseModel):
    ingredient_id: UUID
    ingredient_name: str = Field(min_length=1, max_length=200)
    quantity_per_serving: Decimal = Field(gt=0)
    unit: str
    wastage_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)


class RecipeIngredientResponse(BaseModel):
    id: UUID
    ingredient_id: UUID
    ingredient_name: str
    quantity_per_serving: Decimal
    unit: str
    wastage_percent: Decimal


class DishCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    cuisine_id: UUID | None = None
    dish_category: str = Field(default="MAIN_COURSE", max_length=80)
    description: str | None = None
    selling_price: Decimal | None = Field(default=None, ge=0)
    ingredients: list[RecipeIngredientInput] = Field(default_factory=list)
    recipe_notes: str | None = None


class DishUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    cuisine_id: UUID | None = None
    dish_category: str | None = Field(default=None, max_length=80)
    description: str | None = None
    selling_price: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class RecipeVersionCreateRequest(BaseModel):
    notes: str | None = None
    ingredients: list[RecipeIngredientInput] = Field(min_length=1)


class RecipeResponse(BaseModel):
    id: UUID
    dish_id: UUID
    version: int
    is_active: bool
    notes: str | None
    created_at: datetime
    ingredients: list[RecipeIngredientResponse]


class DishResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    cuisine_id: UUID | None
    cuisine_name: str | None
    name: str
    dish_category: str
    description: str | None
    selling_price: Decimal | None
    is_starter_sample: bool
    is_active: bool
    active_recipe: RecipeResponse | None
    created_at: datetime


class SeedStarterRequest(BaseModel):
    """Maps starter sample dishes (Indian, Chinese, Western) to tenant's inventory ingredient IDs if provided."""
    ingredient_ids_by_name: dict[str, UUID] = Field(default_factory=dict)
