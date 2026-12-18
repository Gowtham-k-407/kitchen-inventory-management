from decimal import Decimal
import uuid
from uuid import UUID

from kim_contracts.recipe import (
    DishRecipeDTO,
    IngredientRequirementItem,
    IngredientRequirementRequest,
    RecipeIngredientDTO,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, ConflictError, NotFoundError
from kim_common.units import convert_quantity, normalize_unit
from app.models import CuisineCategory, Dish, Recipe, RecipeIngredient
from app.schemas import (
    CuisineCreateRequest,
    DishCreateRequest,
    DishUpdateRequest,
    RecipeVersionCreateRequest,
)

# Representative starter sample catalogue (clearly flagged is_starter_sample=True)
STARTER_CATALOGUE: list[dict] = [
    {
        "cuisine": "Indian",
        "name": "Chicken Biryani",
        "dish_category": "MAIN_COURSE",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("280.00"),
        "ingredients": [
            ("Basmati Rice", Decimal("0.25"), "kg", Decimal("2")),
            ("Chicken", Decimal("0.20"), "kg", Decimal("5")),
            ("Onion", Decimal("0.08"), "kg", Decimal("5")),
            ("Cooking Oil", Decimal("0.03"), "l", Decimal("0")),
        ],
    },
    {
        "cuisine": "Indian",
        "name": "Chicken 65",
        "dish_category": "STARTER",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("220.00"),
        "ingredients": [
            ("Chicken", Decimal("0.22"), "kg", Decimal("5")),
            ("Chicken 65 Masala", Decimal("0.03"), "kg", Decimal("0")),
            ("Cooking Oil", Decimal("0.05"), "l", Decimal("0")),
        ],
    },
    {
        "cuisine": "Chinese",
        "name": "Fried Rice",
        "dish_category": "MAIN_COURSE",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("180.00"),
        "ingredients": [
            ("Basmati Rice", Decimal("0.20"), "kg", Decimal("2")),
            ("Onion", Decimal("0.05"), "kg", Decimal("5")),
            ("Cooking Oil", Decimal("0.02"), "l", Decimal("0")),
        ],
    },
    {
        "cuisine": "Chinese",
        "name": "Hakka Noodles",
        "dish_category": "MAIN_COURSE",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("170.00"),
        "ingredients": [
            ("Noodles", Decimal("0.18"), "kg", Decimal("2")),
            ("Onion", Decimal("0.05"), "kg", Decimal("5")),
            ("Cooking Oil", Decimal("0.02"), "l", Decimal("0")),
        ],
    },
    {
        "cuisine": "Western",
        "name": "Creamy Alfredo Pasta",
        "dish_category": "MAIN_COURSE",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("260.00"),
        "ingredients": [
            ("Pasta", Decimal("0.16"), "kg", Decimal("2")),
            ("Milk", Decimal("0.15"), "l", Decimal("2")),
            ("Cheese", Decimal("0.05"), "kg", Decimal("0")),
        ],
    },
    {
        "cuisine": "Western",
        "name": "Grilled Cheese Sandwich",
        "dish_category": "SNACK",
        "description": "Sample starter recipe (customizable per restaurant)",
        "selling_price": Decimal("140.00"),
        "ingredients": [
            ("Bread Slices", Decimal("2"), "pcs", Decimal("0")),
            ("Cheese", Decimal("0.04"), "kg", Decimal("0")),
        ],
    },
]


def create_cuisine(db: Session, *, tenant_id: UUID, payload: CuisineCreateRequest) -> CuisineCategory:
    existing = db.scalar(
        select(CuisineCategory).where(
            CuisineCategory.tenant_id == tenant_id,
            CuisineCategory.name == payload.name.strip(),
        )
    )
    if existing:
        raise ConflictError(f"Cuisine '{payload.name}' already exists")
    cat = CuisineCategory(tenant_id=tenant_id, name=payload.name.strip(), description=payload.description)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


def list_cuisines(db: Session, *, tenant_id: UUID) -> list[CuisineCategory]:
    return list(
        db.scalars(
            select(CuisineCategory).where(CuisineCategory.tenant_id == tenant_id).order_by(CuisineCategory.name.asc())
        ).all()
    )


def _load_dish(db: Session, *, tenant_id: UUID, dish_id: UUID) -> Dish:
    dish = db.scalar(
        select(Dish)
        .options(
            joinedload(Dish.cuisine),
            joinedload(Dish.recipes).joinedload(Recipe.ingredients),
        )
        .where(Dish.id == dish_id, Dish.tenant_id == tenant_id)
    )
    if dish is None:
        raise NotFoundError("Dish not found in this tenant")
    return dish


def create_dish(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID | None,
    payload: DishCreateRequest,
    is_starter_sample: bool = False,
) -> Dish:
    existing = db.scalar(select(Dish).where(Dish.tenant_id == tenant_id, Dish.name == payload.name.strip()))
    if existing:
        raise ConflictError(f"Dish '{payload.name}' already exists")

    if payload.cuisine_id is not None:
        c = db.scalar(
            select(CuisineCategory).where(
                CuisineCategory.id == payload.cuisine_id,
                CuisineCategory.tenant_id == tenant_id,
            )
        )
        if c is None:
            raise NotFoundError("Cuisine category not found in this tenant")

    dish = Dish(
        tenant_id=tenant_id,
        cuisine_id=payload.cuisine_id,
        name=payload.name.strip(),
        dish_category=payload.dish_category.strip(),
        description=payload.description,
        selling_price=payload.selling_price,
        is_starter_sample=is_starter_sample,
    )
    db.add(dish)
    db.flush()

    if payload.ingredients:
        recipe = Recipe(
            tenant_id=tenant_id,
            dish_id=dish.id,
            version=1,
            is_active=True,
            notes=payload.recipe_notes,
            created_by=actor_user_id,
        )
        db.add(recipe)
        db.flush()
        for ing in payload.ingredients:
            db.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    ingredient_id=ing.ingredient_id,
                    ingredient_name=ing.ingredient_name.strip(),
                    quantity_per_serving=ing.quantity_per_serving,
                    unit=normalize_unit(ing.unit),
                    wastage_percent=ing.wastage_percent,
                )
            )

    db.commit()
    return _load_dish(db, tenant_id=tenant_id, dish_id=dish.id)


def list_dishes(db: Session, *, tenant_id: UUID, active_only: bool = False) -> list[Dish]:
    stmt = (
        select(Dish)
        .options(
            joinedload(Dish.cuisine),
            joinedload(Dish.recipes).joinedload(Recipe.ingredients),
        )
        .where(Dish.tenant_id == tenant_id)
    )
    if active_only:
        stmt = stmt.where(Dish.is_active.is_(True))
    return list(db.scalars(stmt.order_by(Dish.name.asc())).unique().all())


def update_dish(db: Session, *, tenant_id: UUID, dish_id: UUID, payload: DishUpdateRequest) -> Dish:
    dish = _load_dish(db, tenant_id=tenant_id, dish_id=dish_id)
    if payload.name is not None:
        dish.name = payload.name.strip()
    if payload.cuisine_id is not None:
        c = db.scalar(
            select(CuisineCategory).where(
                CuisineCategory.id == payload.cuisine_id,
                CuisineCategory.tenant_id == tenant_id,
            )
        )
        if c is None:
            raise NotFoundError("Cuisine category not found in this tenant")
        dish.cuisine_id = payload.cuisine_id
    if payload.dish_category is not None:
        dish.dish_category = payload.dish_category.strip()
    if payload.description is not None:
        dish.description = payload.description
    if payload.selling_price is not None:
        dish.selling_price = payload.selling_price
    if payload.is_active is not None:
        dish.is_active = payload.is_active
    db.commit()
    return _load_dish(db, tenant_id=tenant_id, dish_id=dish.id)


def create_recipe_version(
    db: Session,
    *,
    tenant_id: UUID,
    dish_id: UUID,
    actor_user_id: UUID,
    payload: RecipeVersionCreateRequest,
) -> Recipe:
    dish = _load_dish(db, tenant_id=tenant_id, dish_id=dish_id)
    max_ver = max((r.version for r in dish.recipes), default=0)
    for r in dish.recipes:
        r.is_active = False

    new_recipe = Recipe(
        tenant_id=tenant_id,
        dish_id=dish.id,
        version=max_ver + 1,
        is_active=True,
        notes=payload.notes,
        created_by=actor_user_id,
    )
    db.add(new_recipe)
    db.flush()

    seen_ing: set[UUID] = set()
    for ing in payload.ingredients:
        if ing.ingredient_id in seen_ing:
            raise BusinessRuleError("Duplicate ingredient in recipe")
        seen_ing.add(ing.ingredient_id)
        db.add(
            RecipeIngredient(
                recipe_id=new_recipe.id,
                ingredient_id=ing.ingredient_id,
                ingredient_name=ing.ingredient_name.strip(),
                quantity_per_serving=ing.quantity_per_serving,
                unit=normalize_unit(ing.unit),
                wastage_percent=ing.wastage_percent,
            )
        )

    db.commit()
    return db.scalar(
        select(Recipe).options(joinedload(Recipe.ingredients)).where(Recipe.id == new_recipe.id)
    )  # type: ignore[return-value]


def list_recipe_versions(db: Session, *, tenant_id: UUID, dish_id: UUID) -> list[Recipe]:
    dish = _load_dish(db, tenant_id=tenant_id, dish_id=dish_id)
    return sorted(dish.recipes, key=lambda r: r.version, reverse=True)


def seed_starter_catalogue(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    ingredient_ids_by_name: dict[str, UUID],
) -> list[Dish]:
    cuisines = {c.name: c for c in list_cuisines(db, tenant_id=tenant_id)}
    existing_dishes = {d.name for d in list_dishes(db, tenant_id=tenant_id)}
    norm_ing_map = {k.strip().lower(): v for k, v in ingredient_ids_by_name.items()}
    created: list[Dish] = []

    for item in STARTER_CATALOGUE:
        cname = item["cuisine"]
        if cname not in cuisines:
            c = CuisineCategory(tenant_id=tenant_id, name=cname, description=f"{cname} cuisine")
            db.add(c)
            db.flush()
            cuisines[cname] = c

        if item["name"] in existing_dishes:
            continue

        dish = Dish(
            tenant_id=tenant_id,
            cuisine_id=cuisines[cname].id,
            name=item["name"],
            dish_category=item["dish_category"],
            description=item["description"],
            selling_price=item["selling_price"],
            is_starter_sample=True,
        )
        db.add(dish)
        db.flush()

        recipe = Recipe(
            tenant_id=tenant_id,
            dish_id=dish.id,
            version=1,
            is_active=True,
            notes="Starter sample recipe",
            created_by=actor_user_id,
        )
        db.add(recipe)
        db.flush()

        for ing_name, qty, unit, wastage in item["ingredients"]:
            ing_id = norm_ing_map.get(ing_name.lower()) or uuid.uuid5(
                uuid.NAMESPACE_DNS, f"{tenant_id}:{ing_name.lower()}"
            )
            db.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    ingredient_id=ing_id,
                    ingredient_name=ing_name,
                    quantity_per_serving=qty,
                    unit=normalize_unit(unit),
                    wastage_percent=wastage,
                )
            )
        created.append(dish)

    db.commit()
    return list_dishes(db, tenant_id=tenant_id)


def calculate_requirements(
    db: Session, *, tenant_id: UUID, req: IngredientRequirementRequest
) -> list[IngredientRequirementItem]:
    dish_ids = [d.dish_id for d in req.dishes]
    dishes = list(
        db.scalars(
            select(Dish)
            .options(joinedload(Dish.recipes).joinedload(Recipe.ingredients))
            .where(Dish.tenant_id == tenant_id, Dish.id.in_(dish_ids))
        ).unique().all()
    )
    dish_map = {d.id: d for d in dishes}

    totals: dict[UUID, tuple[str, Decimal, str]] = {}
    for demand in req.dishes:
        dish = dish_map.get(demand.dish_id)
        if dish is None:
            raise NotFoundError(f"Dish {demand.dish_id} not found in this tenant")
        active_recipe = next((r for r in dish.recipes if r.is_active), None)
        if active_recipe is None:
            raise BusinessRuleError(f"Dish '{dish.name}' has no active recipe")

        for ri in active_recipe.ingredients:
            wastage_factor = Decimal("1") + (ri.wastage_percent / Decimal("100"))
            qty_needed = ri.quantity_per_serving * demand.servings * wastage_factor
            if ri.ingredient_id not in totals:
                totals[ri.ingredient_id] = (ri.ingredient_name, qty_needed, ri.unit)
            else:
                name, acc_qty, acc_unit = totals[ri.ingredient_id]
                converted = convert_quantity(qty_needed, ri.unit, acc_unit)
                totals[ri.ingredient_id] = (name, acc_qty + converted, acc_unit)

    return [
        IngredientRequirementItem(
            ingredient_id=ing_id,
            ingredient_name=name,
            required_quantity=qty.quantize(Decimal("0.0001")),
            unit=unit,
        )
        for ing_id, (name, qty, unit) in sorted(totals.items(), key=lambda kv: kv[1][0])
    ]


def export_dish_recipes(db: Session, *, tenant_id: UUID) -> list[DishRecipeDTO]:
    dishes = list_dishes(db, tenant_id=tenant_id, active_only=True)
    out: list[DishRecipeDTO] = []
    for d in dishes:
        active_recipe = next((r for r in d.recipes if r.is_active), None)
        out.append(
            DishRecipeDTO(
                dish_id=d.id,
                tenant_id=d.tenant_id,
                dish_name=d.name,
                cuisine_name=d.cuisine.name if d.cuisine else None,
                dish_category=d.dish_category,
                selling_price=d.selling_price,
                is_active=d.is_active,
                recipe_id=active_recipe.id if active_recipe else None,
                recipe_version=active_recipe.version if active_recipe else None,
                ingredients=[
                    RecipeIngredientDTO(
                        ingredient_id=ri.ingredient_id,
                        ingredient_name=ri.ingredient_name,
                        quantity_per_serving=ri.quantity_per_serving,
                        unit=ri.unit,
                        wastage_percent=ri.wastage_percent,
                    )
                    for ri in (active_recipe.ingredients if active_recipe else [])
                ],
            )
        )
    return out
