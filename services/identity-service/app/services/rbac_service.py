from uuid import UUID

from kim_contracts.authz import AuthorizeRequest, AuthorizeResponse, ScopeType
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.models import (
    Location,
    LocationMembership,
    Permission,
    Role,
    RolePermission,
    Tenant,
    TenantMembership,
    User,
    UserRole,
)
from app.schemas import CustomRoleCreateRequest
from app.services.audit_service import record_audit_log

_TENANT_DISCOVERY_PERMS = {"tenant.read", "location.read"}


def _get_role_permission_codes(db: Session, role_ids: list[UUID]) -> set[str]:
    if not role_ids:
        return set()
    rows = db.scalars(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id.in_(role_ids))
    ).all()
    return set(rows)


def get_effective_permissions_for_tenant(
    db: Session,
    *,
    user_id: UUID,
    tenant_id: UUID,
    location_id: UUID | None = None,
) -> tuple[ScopeType | None, set[str]]:
    membership = db.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == user_id,
            TenantMembership.membership_status == "ACTIVE",
        )
    )
    if membership is None:
        return None, set()

    assignments = db.scalars(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.tenant_id == tenant_id)
    ).all()

    tenant_role_ids = [a.role_id for a in assignments if a.scope_type == ScopeType.TENANT.value]
    tenant_perms = _get_role_permission_codes(db, tenant_role_ids)

    if location_id is None:
        if tenant_perms:
            return ScopeType.TENANT, tenant_perms
        loc_role_ids = [a.role_id for a in assignments if a.scope_type == ScopeType.LOCATION.value]
        loc_perms = _get_role_permission_codes(db, loc_role_ids)
        discovery_only = loc_perms.intersection(_TENANT_DISCOVERY_PERMS)
        if discovery_only:
            return ScopeType.LOCATION, discovery_only
        return None, set()

    # Validate location belongs to tenant and is active
    location = db.scalar(
        select(Location).where(
            Location.id == location_id,
            Location.tenant_id == tenant_id,
            Location.status == "ACTIVE",
        )
    )
    if location is None:
        return None, set()

    if tenant_perms:
        return ScopeType.TENANT, tenant_perms

    # Location-scoped user must have an active LocationMembership for this branch
    loc_member = db.scalar(
        select(LocationMembership).where(
            LocationMembership.tenant_id == tenant_id,
            LocationMembership.location_id == location_id,
            LocationMembership.user_id == user_id,
        )
    )
    if loc_member is None:
        return None, set()

    loc_role_ids = [
        a.role_id
        for a in assignments
        if a.scope_type == ScopeType.LOCATION.value and a.location_id == location_id
    ]
    loc_perms = _get_role_permission_codes(db, loc_role_ids)
    if loc_perms:
        return ScopeType.LOCATION, loc_perms
    return None, set()


def authorize_request(db: Session, req: AuthorizeRequest) -> AuthorizeResponse:
    user = db.get(User, req.user_id)
    if user is None or not user.is_active:
        return AuthorizeResponse(
            allowed=False,
            reason="User account is inactive or missing",
            user_id=req.user_id,
            tenant_id=req.tenant_id,
            location_id=req.location_id,
        )

    # Platform-level authorization (no tenant context)
    if req.tenant_id is None:
        if user.is_platform_admin:
            platform_assignments = db.scalars(
                select(UserRole).where(
                    UserRole.user_id == user.id,
                    UserRole.scope_type == ScopeType.PLATFORM.value,
                )
            ).all()
            perms = _get_role_permission_codes(db, [a.role_id for a in platform_assignments])
            if req.permission in perms:
                return AuthorizeResponse(
                    allowed=True,
                    user_id=user.id,
                    resolved_scope=ScopeType.PLATFORM,
                    permissions=sorted(perms),
                    is_platform_admin=True,
                    authz_version=user.authz_version,
                )
        return AuthorizeResponse(
            allowed=False,
            reason="Platform-level permission denied",
            user_id=user.id,
            is_platform_admin=user.is_platform_admin,
            authz_version=user.authz_version,
        )

    tenant = db.get(Tenant, req.tenant_id)
    if tenant is None or tenant.status != "ACTIVE":
        return AuthorizeResponse(
            allowed=False,
            reason="Tenant not found or inactive",
            user_id=user.id,
            tenant_id=req.tenant_id,
            location_id=req.location_id,
            authz_version=user.authz_version,
        )

    resolved_scope, perms = get_effective_permissions_for_tenant(
        db,
        user_id=user.id,
        tenant_id=req.tenant_id,
        location_id=req.location_id,
    )
    if req.permission in perms:
        return AuthorizeResponse(
            allowed=True,
            user_id=user.id,
            tenant_id=req.tenant_id,
            location_id=req.location_id,
            resolved_scope=resolved_scope,
            permissions=sorted(perms),
            is_platform_admin=user.is_platform_admin,
            authz_version=user.authz_version,
        )

    return AuthorizeResponse(
        allowed=False,
        reason=f"Missing permission '{req.permission}' for requested scope",
        user_id=user.id,
        tenant_id=req.tenant_id,
        location_id=req.location_id,
        resolved_scope=resolved_scope,
        permissions=sorted(perms),
        is_platform_admin=user.is_platform_admin,
        authz_version=user.authz_version,
    )


def _bump_users_authz_version_for_role(db: Session, role_id: UUID) -> None:
    user_ids = db.scalars(select(UserRole.user_id).where(UserRole.role_id == role_id).distinct()).all()
    if not user_ids:
        return
    users = db.scalars(select(User).where(User.id.in_(user_ids))).all()
    for u in users:
        u.authz_version += 1


def create_custom_role(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    actor_permissions: set[str],
    payload: CustomRoleCreateRequest,
) -> Role:
    if payload.scope_type == ScopeType.PLATFORM:
        raise ForbiddenError("Cannot create PLATFORM-scoped roles in a tenant")

    existing = db.scalar(
        select(Role).where(Role.tenant_id == tenant_id, Role.name == payload.name.strip())
    )
    if existing:
        raise ConflictError(f"Role '{payload.name}' already exists in this tenant")

    perms = db.scalars(select(Permission).where(Permission.code.in_(payload.permission_codes))).all()
    found_codes = {p.code for p in perms}
    missing = set(payload.permission_codes) - found_codes
    if missing:
        raise BusinessRuleError(f"Unknown permissions: {sorted(missing)}")

    for p in perms:
        if payload.scope_type.value not in p.allowed_scopes:
            raise ForbiddenError(
                f"Permission '{p.code}' is not allowed for scope '{payload.scope_type.value}'"
            )
        if p.code not in actor_permissions:
            raise ForbiddenError(
                f"Privilege escalation blocked: cannot grant permission '{p.code}' you do not hold"
            )

    role = Role(
        tenant_id=tenant_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        scope_type=payload.scope_type.value,
        is_system=False,
    )
    db.add(role)
    db.flush()

    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))

    record_audit_log(
        db,
        action="rbac.role.created",
        target_type="role",
        target_id=str(role.id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"name": role.name, "scope_type": role.scope_type, "permissions": sorted(found_codes)},
    )
    db.commit()
    return db.scalar(
        select(Role).options(joinedload(Role.role_permissions).joinedload(RolePermission.permission)).where(Role.id == role.id)
    )  # type: ignore[return-value]


def update_custom_role_permissions(
    db: Session,
    *,
    tenant_id: UUID,
    role_id: UUID,
    actor_user_id: UUID,
    actor_permissions: set[str],
    permission_codes: list[str],
) -> Role:
    role = db.get(Role, role_id)
    if role is None or role.tenant_id != tenant_id:
        raise NotFoundError("Custom role not found in this tenant")
    if role.is_system:
        raise ForbiddenError("System roles cannot be modified")

    perms = db.scalars(select(Permission).where(Permission.code.in_(permission_codes))).all()
    found_codes = {p.code for p in perms}
    missing = set(permission_codes) - found_codes
    if missing:
        raise BusinessRuleError(f"Unknown permissions: {sorted(missing)}")

    for p in perms:
        if role.scope_type not in p.allowed_scopes:
            raise ForbiddenError(f"Permission '{p.code}' is not allowed for scope '{role.scope_type}'")
        if p.code not in actor_permissions:
            raise ForbiddenError(f"Privilege escalation blocked for permission '{p.code}'")

    for existing_rp in db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all():
        db.delete(existing_rp)
    db.flush()

    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))

    _bump_users_authz_version_for_role(db, role.id)
    record_audit_log(
        db,
        action="rbac.role.permissions_updated",
        target_type="role",
        target_id=str(role.id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"permissions": sorted(found_codes)},
    )
    db.commit()
    return db.scalar(
        select(Role).options(joinedload(Role.role_permissions).joinedload(RolePermission.permission)).where(Role.id == role.id)
    )  # type: ignore[return-value]


def assign_user_role(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    actor_permissions: set[str],
    target_user_id: UUID,
    role_id: UUID,
    scope_type: ScopeType,
    location_id: UUID | None,
) -> UserRole:
    if scope_type == ScopeType.PLATFORM:
        raise ForbiddenError("Cannot assign PLATFORM roles within a tenant")

    target_membership = db.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == target_user_id,
            TenantMembership.membership_status == "ACTIVE",
        )
    )
    if target_membership is None:
        raise NotFoundError("Target user is not an active member of this tenant")

    role = db.get(Role, role_id)
    if role is None:
        raise NotFoundError("Role not found")
    if role.scope_type == ScopeType.PLATFORM.value:
        raise ForbiddenError("Cannot assign PLATFORM role through tenant administration")
    if role.tenant_id is not None and role.tenant_id != tenant_id:
        raise ForbiddenError("Cannot assign a role belonging to another tenant")
    if role.scope_type != scope_type.value:
        raise BusinessRuleError(f"Role '{role.name}' requires scope '{role.scope_type}'")

    role_perms = _get_role_permission_codes(db, [role.id])
    unheld = role_perms - actor_permissions
    if unheld:
        raise ForbiddenError(
            f"Privilege escalation blocked: role contains permissions you do not hold ({sorted(unheld)})"
        )

    if scope_type == ScopeType.LOCATION:
        if location_id is None:
            raise BusinessRuleError("location_id is required for LOCATION-scoped role assignments")
        loc = db.scalar(select(Location).where(Location.id == location_id, Location.tenant_id == tenant_id))
        if loc is None:
            raise NotFoundError("Location not found in this tenant")
        loc_member = db.scalar(
            select(LocationMembership).where(
                LocationMembership.tenant_id == tenant_id,
                LocationMembership.location_id == location_id,
                LocationMembership.user_id == target_user_id,
            )
        )
        if loc_member is None:
            db.add(LocationMembership(tenant_id=tenant_id, location_id=location_id, user_id=target_user_id))
    elif location_id is not None:
        raise BusinessRuleError("location_id must be omitted for TENANT-scoped role assignments")

    existing = db.scalar(
        select(UserRole).where(
            UserRole.user_id == target_user_id,
            UserRole.role_id == role_id,
            UserRole.tenant_id == tenant_id,
            UserRole.location_id == location_id,
        )
    )
    if existing:
        return existing

    assignment = UserRole(
        user_id=target_user_id,
        role_id=role_id,
        scope_type=scope_type.value,
        tenant_id=tenant_id,
        location_id=location_id,
        assigned_by=actor_user_id,
    )
    db.add(assignment)

    target_user = db.get(User, target_user_id)
    if target_user:
        target_user.authz_version += 1

    record_audit_log(
        db,
        action="rbac.user_role.assigned",
        target_type="user_role",
        target_id=str(target_user_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        location_id=location_id,
        details={"role_id": str(role_id), "role_name": role.name, "scope_type": scope_type.value},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def revoke_user_role(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    assignment_id: UUID,
) -> None:
    assignment = db.get(UserRole, assignment_id)
    if assignment is None or assignment.tenant_id != tenant_id:
        raise NotFoundError("Role assignment not found in this tenant")

    target_user_id = assignment.user_id
    role_id = assignment.role_id
    loc_id = assignment.location_id
    db.delete(assignment)

    target_user = db.get(User, target_user_id)
    if target_user:
        target_user.authz_version += 1

    record_audit_log(
        db,
        action="rbac.user_role.revoked",
        target_type="user_role",
        target_id=str(assignment_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        location_id=loc_id,
        details={"target_user_id": str(target_user_id), "role_id": str(role_id)},
    )
    db.commit()
