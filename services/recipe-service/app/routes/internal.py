from uuid import UUID

from fastapi import APIRouter, Depends
from kim_contracts.authz import ServicePrincipal
from kim_contracts.recipe import DishRecipeDTO, IngredientRequirementItem, IngredientRequirementRequest
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_service_auth
from app.services import recipe_service

router = APIRouter(prefix="/internal", tags=["Internal Recipes"])


@router.get("/dishes", response_model=list[DishRecipeDTO])
def internal_list_dishes(
    tenant_id: UUID,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[DishRecipeDTO]:
    return recipe_service.export_dish_recipes(db, tenant_id=tenant_id)


@router.post("/calculate-requirements", response_model=list[IngredientRequirementItem])
def internal_calculate_requirements(
    tenant_id: UUID,
    payload: IngredientRequirementRequest,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[IngredientRequirementItem]:
    return recipe_service.calculate_requirements(db, tenant_id=tenant_id, req=payload)
