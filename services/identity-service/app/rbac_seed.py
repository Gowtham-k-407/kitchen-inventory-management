from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Permission, Role, RolePermission

# (code, resource, action, description, allowed_scopes)
PERMISSION_CATALOGUE: list[tuple[str, str, str, str, list[str]]] = [
    # Platform-level permissions
    ("platform.tenants.read", "platform", "tenants.read", "View all platform tenants", ["PLATFORM"]),
    ("platform.tenants.manage", "platform", "tenants.manage", "Suspend or activate platform tenants", ["PLATFORM"]),
    ("platform.users.manage", "platform", "users.manage", "Activate or deactivate platform users", ["PLATFORM"]),
    ("platform.audit.read", "platform", "audit.read", "View platform-wide audit logs", ["PLATFORM"]),
    # Tenant & location management
    ("tenant.read", "tenant", "read", "View tenant configuration", ["TENANT", "LOCATION"]),
    ("tenant.update", "tenant", "update", "Update tenant configuration", ["TENANT"]),
    ("location.read", "location", "read", "View business locations", ["TENANT", "LOCATION"]),
    ("location.manage", "location", "manage", "Create and update business locations", ["TENANT"]),
    # User & role administration
    ("users.read", "users", "read", "View tenant members and location assignments", ["TENANT", "LOCATION"]),
    ("users.manage", "users", "manage", "Invite users and manage memberships", ["TENANT"]),
    ("roles.read", "roles", "read", "View roles and permissions", ["TENANT", "LOCATION"]),
    ("roles.manage", "roles", "manage", "Create custom roles and assign roles/permissions", ["TENANT"]),
    ("audit.read", "audit", "read", "View tenant audit logs", ["TENANT"]),
    # Inventory
    ("inventory.read", "inventory", "read", "View ingredients, batches, stock, and movements", ["TENANT", "LOCATION"]),
    ("inventory.create", "inventory", "create", "Create ingredients and receive stock batches", ["TENANT", "LOCATION"]),
    ("inventory.update", "inventory", "update", "Update ingredient metadata and thresholds", ["TENANT", "LOCATION"]),
    ("inventory.adjust", "inventory", "adjust", "Perform audited stock adjustments", ["TENANT", "LOCATION"]),
    ("inventory.consume", "inventory", "consume", "Consume stock via FEFO", ["TENANT", "LOCATION"]),
    ("inventory.restock_request", "inventory", "restock_request", "Submit replenishment requests", ["TENANT", "LOCATION"]),
    ("inventory.transfer.request", "inventory", "transfer.request", "Request inter-location stock transfer", ["TENANT", "LOCATION"]),
    ("inventory.transfer.approve", "inventory", "transfer.approve", "Approve or dispatch inter-location transfers", ["TENANT", "LOCATION"]),
    # Recipes
    ("recipe.read", "recipe", "read", "View dish catalogue and recipes", ["TENANT", "LOCATION"]),
    ("recipe.create", "recipe", "create", "Create dishes and recipes", ["TENANT", "LOCATION"]),
    ("recipe.update", "recipe", "update", "Customize and version recipes", ["TENANT", "LOCATION"]),
    # Billing & POS
    ("billing.read", "billing", "read", "View POS integrations and imported sales", ["TENANT", "LOCATION"]),
    ("billing.import", "billing", "import", "Import CSV/webhook/manual sales records", ["TENANT", "LOCATION"]),
    ("billing.manage", "billing", "manage", "Configure POS integrations", ["TENANT", "LOCATION"]),
    # Forecasting & Analytics
    ("forecast.read", "forecast", "read", "View demand forecasts and replenishment suggestions", ["TENANT", "LOCATION"]),
    ("forecast.run", "forecast", "run", "Trigger demand forecasting runs", ["TENANT", "LOCATION"]),
    ("analytics.read", "analytics", "read", "View operational and business analytics", ["TENANT", "LOCATION"]),
    # Expiry & Promotions
    ("expiry.read", "expiry", "read", "View expiry alerts and wastage risk", ["TENANT", "LOCATION"]),
    ("promotion.read", "promotion", "read", "View promotion recommendations", ["TENANT", "LOCATION"]),
    ("promotion.recommend", "promotion", "recommend", "Generate promotion recommendations", ["TENANT", "LOCATION"]),
    ("promotion.recommendation.approve", "promotion", "recommendation.approve", "Approve or reject promotions", ["TENANT", "LOCATION"]),
    # Vendors
    ("vendor.read", "vendor", "read", "View vendors and pricing", ["TENANT", "LOCATION"]),
    ("vendor.create", "vendor", "create", "Create vendors and vendor ingredient quotes", ["TENANT", "LOCATION"]),
    ("vendor.update", "vendor", "update", "Update vendors and pricing", ["TENANT", "LOCATION"]),
    # Procurement
    ("procurement.read", "procurement", "read", "View purchase requisitions and purchase orders", ["TENANT", "LOCATION"]),
    ("procurement.create", "procurement", "create", "Create purchase requisitions and orders", ["TENANT", "LOCATION"]),
    ("procurement.approve", "procurement", "approve", "Approve purchase orders", ["TENANT", "LOCATION"]),
    ("procurement.receive", "procurement", "receive", "Verify delivery and receive goods", ["TENANT", "LOCATION"]),
]

# (name, scope_type, description, permission_codes)
SYSTEM_ROLES: list[tuple[str, str, str, list[str]]] = [
    (
        "PLATFORM_ADMIN",
        "PLATFORM",
        "Platform-level administrator for tenant oversight and system monitoring",
        [
            "platform.tenants.read",
            "platform.tenants.manage",
            "platform.users.manage",
            "platform.audit.read",
        ],
    ),
    (
        "BUSINESS_OWNER",
        "TENANT",
        "Business owner with full access across all owned locations",
        [code for code, *_ , scopes in PERMISSION_CATALOGUE if "TENANT" in scopes],
    ),
    (
        "BUSINESS_ADMIN",
        "TENANT",
        "Business-level administrator for users, roles, locations, and operations",
        [
            code
            for code, *_ , scopes in PERMISSION_CATALOGUE
            if "TENANT" in scopes and code not in {"tenant.update"}
        ],
    ),
    (
        "MANAGER",
        "LOCATION",
        "Location manager overseeing inventory, expiry, promotions, vendors, and procurement",
        [
            "tenant.read",
            "location.read",
            "users.read",
            "roles.read",
            "inventory.read",
            "inventory.create",
            "inventory.update",
            "inventory.adjust",
            "inventory.consume",
            "inventory.restock_request",
            "inventory.transfer.request",
            "inventory.transfer.approve",
            "recipe.read",
            "recipe.create",
            "recipe.update",
            "billing.read",
            "billing.import",
            "billing.manage",
            "forecast.read",
            "forecast.run",
            "analytics.read",
            "expiry.read",
            "promotion.read",
            "promotion.recommend",
            "promotion.recommendation.approve",
            "vendor.read",
            "vendor.create",
            "vendor.update",
            "procurement.read",
            "procurement.create",
            "procurement.approve",
            "procurement.receive",
        ],
    ),
    (
        "COOK",
        "LOCATION",
        "Kitchen staff managing recipes, consumption, and replenishment requests",
        [
            "tenant.read",
            "location.read",
            "inventory.read",
            "inventory.consume",
            "inventory.restock_request",
            "recipe.read",
            "expiry.read",
        ],
    ),
]


def seed_permissions_and_roles(db: Session) -> None:
    existing_perms = {p.code: p for p in db.scalars(select(Permission)).all()}
    for code, resource, action, desc, scopes in PERMISSION_CATALOGUE:
        if code not in existing_perms:
            perm = Permission(
                code=code,
                resource=resource,
                action=action,
                description=desc,
                allowed_scopes=scopes,
            )
            db.add(perm)
            existing_perms[code] = perm
        else:
            existing_perms[code].description = desc
            existing_perms[code].allowed_scopes = scopes
    db.flush()

    existing_sys_roles = {
        r.name: r
        for r in db.scalars(select(Role).where(Role.tenant_id.is_(None), Role.is_system.is_(True))).all()
    }
    for role_name, scope_type, desc, perm_codes in SYSTEM_ROLES:
        role = existing_sys_roles.get(role_name)
        if role is None:
            role = Role(
                tenant_id=None,
                name=role_name,
                description=desc,
                scope_type=scope_type,
                is_system=True,
            )
            db.add(role)
            db.flush()
            existing_sys_roles[role_name] = role
        else:
            role.description = desc
            role.scope_type = scope_type

        current_perm_ids = {
            rp.permission_id
            for rp in db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()
        }
        desired_perm_ids = {existing_perms[code].id for code in perm_codes if code in existing_perms}

        for pid in desired_perm_ids - current_perm_ids:
            db.add(RolePermission(role_id=role.id, permission_id=pid))
        for rp in db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all():
            if rp.permission_id not in desired_perm_ids:
                db.delete(rp)

    db.commit()
