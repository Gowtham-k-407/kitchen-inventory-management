from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.recipe import IngredientRequirementItem, IngredientRequirementRequest
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from app.config import get_settings
from app.db import get_db
from app.deps import get_http_client, require_permission
from app.models import Dish, Recipe
from app.schemas import (
    CuisineCreateRequest,
    CuisineResponse,
    DishCreateRequest,
    DishResponse,
    DishUpdateRequest,
    RecipeIngredientResponse,
    RecipeResponse,
    RecipeVersionCreateRequest,
    SeedStarterRequest,
)
from app.services import recipe_service

router = APIRouter(prefix="/api/v1", tags=["Dishes & Recipes"])


def _to_recipe_resp(r: Recipe) -> RecipeResponse:
    return RecipeResponse(
        id=r.id,
        dish_id=r.dish_id,
        version=r.version,
        is_active=r.is_active,
        notes=r.notes,
        created_at=r.created_at,
        ingredients=[
            RecipeIngredientResponse(
                id=i.id,
                ingredient_id=i.ingredient_id,
                ingredient_name=i.ingredient_name,
                quantity_per_serving=i.quantity_per_serving,
                unit=i.unit,
                wastage_percent=i.wastage_percent,
            )
            for i in r.ingredients
        ],
    )


def _to_dish_resp(d: Dish) -> DishResponse:
    active = next((r for r in d.recipes if r.is_active), None)
    return DishResponse(
        id=d.id,
        tenant_id=d.tenant_id,
        cuisine_id=d.cuisine_id,
        cuisine_name=d.cuisine.name if d.cuisine else None,
        name=d.name,
        dish_category=d.dish_category,
        description=d.description,
        selling_price=d.selling_price,
        is_starter_sample=d.is_starter_sample,
        is_active=d.is_active,
        active_recipe=_to_recipe_resp(active) if active else None,
        created_at=d.created_at,
    )


@router.get("/cuisines", response_model=list[CuisineResponse])
def list_cuisines(
    ctx: AuthContext = Depends(require_permission("recipe.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[CuisineResponse]:
    rows = recipe_service.list_cuisines(db, tenant_id=ctx.tenant_id)  # type: ignore[arg-type]
    return [
        CuisineResponse(
            id=c.id, tenant_id=c.tenant_id, name=c.name, description=c.description, created_at=c.created_at
        )
        for c in rows
    ]


@router.post("/cuisines", response_model=CuisineResponse, status_code=status.HTTP_201_CREATED)
def create_cuisine(
    payload: CuisineCreateRequest,
    ctx: AuthContext = Depends(require_permission("recipe.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> CuisineResponse:
    c = recipe_service.create_cuisine(db, tenant_id=ctx.tenant_id, payload=payload)  # type: ignore[arg-type]
    return CuisineResponse(
        id=c.id, tenant_id=c.tenant_id, name=c.name, description=c.description, created_at=c.created_at
    )


@router.get("/dishes", response_model=list[DishResponse])
def list_dishes(
    active_only: bool = False,
    ctx: AuthContext = Depends(require_permission("recipe.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[DishResponse]:
    rows = recipe_service.list_dishes(db, tenant_id=ctx.tenant_id, active_only=active_only)  # type: ignore[arg-type]
    return [_to_dish_resp(d) for d in rows]


@router.post("/dishes", response_model=DishResponse, status_code=status.HTTP_201_CREATED)
def create_dish(
    payload: DishCreateRequest,
    ctx: AuthContext = Depends(require_permission("recipe.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> DishResponse:
    d = recipe_service.create_dish(
        db, tenant_id=ctx.tenant_id, actor_user_id=ctx.user_id, payload=payload  # type: ignore[arg-type]
    )
    return _to_dish_resp(d)


@router.patch("/dishes/{dish_id}", response_model=DishResponse)
def update_dish(
    dish_id: UUID,
    payload: DishUpdateRequest,
    ctx: AuthContext = Depends(require_permission("recipe.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> DishResponse:
    d = recipe_service.update_dish(
        db, tenant_id=ctx.tenant_id, dish_id=dish_id, payload=payload  # type: ignore[arg-type]
    )
    return _to_dish_resp(d)


@router.post("/dishes/seed-starter-catalogue", response_model=list[DishResponse])
async def seed_starter_catalogue(
    payload: SeedStarterRequest = SeedStarterRequest(),
    ctx: AuthContext = Depends(require_permission("recipe.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[DishResponse]:
    ing_map = dict(payload.ingredient_ids_by_name)
    if not ing_map:
        try:
            inv_url = get_settings().inventory_service_url.rstrip("/")
            resp = await get_http_client().request(
                "GET", f"{inv_url}/internal/ingredients", params={"tenant_id": str(ctx.tenant_id)}
            )
            if resp.status_code == 200:
                for row in resp.json():
                    ing_map[row["name"]] = UUID(row["id"])
        except Exception:
            pass

    rows = recipe_service.seed_starter_catalogue(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        ingredient_ids_by_name=ing_map,
    )
    return [_to_dish_resp(d) for d in rows]


@router.get("/dishes/{dish_id}/recipes", response_model=list[RecipeResponse])
def list_recipe_versions(
    dish_id: UUID,
    ctx: AuthContext = Depends(require_permission("recipe.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[RecipeResponse]:
    rows = recipe_service.list_recipe_versions(db, tenant_id=ctx.tenant_id, dish_id=dish_id)  # type: ignore[arg-type]
    return [_to_recipe_resp(r) for r in rows]


@router.post("/dishes/{dish_id}/recipes", response_model=RecipeResponse, status_code=status.HTTP_201_CREATED)
def create_recipe_version(
    dish_id: UUID,
    payload: RecipeVersionCreateRequest,
    ctx: AuthContext = Depends(require_permission("recipe.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> RecipeResponse:
    r = recipe_service.create_recipe_version(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        dish_id=dish_id,
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return _to_recipe_resp(r)


@router.post("/recipes/calculate-requirements", response_model=list[IngredientRequirementItem])
def calculate_requirements(
    payload: IngredientRequirementRequest,
    ctx: AuthContext = Depends(require_permission("recipe.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[IngredientRequirementItem]:
    return recipe_service.calculate_requirements(db, tenant_id=ctx.tenant_id, req=payload)  # type: ignore[arg-type]
