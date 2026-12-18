from datetime import datetime, timedelta, timezone
from uuid import UUID

from kim_contracts.authz import ScopeType
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, ForbiddenError, NotFoundError
from app.config import IdentitySettings
from app.models import (
    Invitation,
    Location,
    LocationMembership,
    RefreshToken,
    Role,
    Tenant,
    TenantMembership,
    User,
    UserRole,
)
from app.schemas import (
    InvitationCreateRequest,
    LocationCreateRequest,
    LocationUpdateRequest,
    MemberSummary,
    TenantUpdateRequest,
)
from app.security import generate_opaque_token, hash_token
from app.services.audit_service import record_audit_log
from app.services.rbac_service import _get_role_permission_codes


def get_tenant_with_locations(db: Session, tenant_id: UUID) -> Tenant:
    tenant = db.scalar(select(Tenant).options(joinedload(Tenant.locations)).where(Tenant.id == tenant_id))
    if tenant is None:
        raise NotFoundError("Tenant not found")
    return tenant


def update_tenant(
    db: Session, *, tenant_id: UUID, actor_user_id: UUID, payload: TenantUpdateRequest
) -> Tenant:
    tenant = get_tenant_with_locations(db, tenant_id)
    if payload.business_name is not None:
        tenant.business_name = payload.business_name.strip()
    if payload.contact_phone is not None:
        tenant.contact_phone = payload.contact_phone
    if payload.address is not None:
        tenant.address = payload.address
    if payload.settings_json is not None:
        merged = dict(tenant.settings_json or {})
        merged.update(payload.settings_json)
        tenant.settings_json = merged

    record_audit_log(
        db,
        action="tenant.updated",
        target_type="tenant",
        target_id=str(tenant_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
    )
    db.commit()
    return get_tenant_with_locations(db, tenant_id)


def list_locations_for_user(
    db: Session, *, tenant_id: UUID, user_id: UUID, resolved_scope: ScopeType | None
) -> list[Location]:
    if resolved_scope == ScopeType.TENANT:
        return list(
            db.scalars(
                select(Location).where(Location.tenant_id == tenant_id).order_by(Location.created_at.asc())
            ).all()
        )
    return list(
        db.scalars(
            select(Location)
            .join(LocationMembership, LocationMembership.location_id == Location.id)
            .where(Location.tenant_id == tenant_id, LocationMembership.user_id == user_id)
            .order_by(Location.created_at.asc())
        ).all()
    )


def create_location(
    db: Session, *, tenant_id: UUID, actor_user_id: UUID, payload: LocationCreateRequest
) -> Location:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError("Tenant not found")

    if payload.is_primary:
        for existing in db.scalars(select(Location).where(Location.tenant_id == tenant_id)).all():
            existing.is_primary = False

    location = Location(
        tenant_id=tenant_id,
        location_name=payload.location_name.strip(),
        location_type=payload.location_type.value,
        address=payload.address,
        is_primary=payload.is_primary,
        status="ACTIVE",
    )
    db.add(location)
    db.flush()

    # Grant creator location membership for convenience
    db.add(LocationMembership(tenant_id=tenant_id, location_id=location.id, user_id=actor_user_id))
    record_audit_log(
        db,
        action="location.created",
        target_type="location",
        target_id=str(location.id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        location_id=location.id,
        details={"name": location.location_name, "type": location.location_type},
    )
    db.commit()
    db.refresh(location)
    return location


def update_location(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: LocationUpdateRequest,
) -> Location:
    location = db.scalar(select(Location).where(Location.id == location_id, Location.tenant_id == tenant_id))
    if location is None:
        raise NotFoundError("Location not found in this tenant")

    if payload.location_name is not None:
        location.location_name = payload.location_name.strip()
    if payload.location_type is not None:
        location.location_type = payload.location_type.value
    if payload.address is not None:
        location.address = payload.address
    if payload.status is not None:
        location.status = payload.status

    record_audit_log(
        db,
        action="location.updated",
        target_type="location",
        target_id=str(location_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        location_id=location_id,
    )
    db.commit()
    db.refresh(location)
    return location


def create_invitation(
    db: Session,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    actor_permissions: set[str],
    payload: InvitationCreateRequest,
    settings: IdentitySettings,
) -> tuple[Invitation, str]:
    if payload.scope_type == ScopeType.PLATFORM:
        raise ForbiddenError("Cannot invite PLATFORM-scoped users through a tenant")

    role = db.get(Role, payload.role_id)
    if role is None or role.scope_type == ScopeType.PLATFORM.value:
        raise NotFoundError("Valid tenant/location role not found")
    if role.tenant_id is not None and role.tenant_id != tenant_id:
        raise ForbiddenError("Role belongs to a different tenant")
    if role.scope_type != payload.scope_type.value:
        raise BusinessRuleError(f"Role '{role.name}' has scope '{role.scope_type}', not '{payload.scope_type.value}'")

    role_perms = _get_role_permission_codes(db, [role.id])
    if role_perms - actor_permissions:
        raise ForbiddenError("Privilege escalation blocked: cannot invite with permissions you do not hold")

    if payload.scope_type == ScopeType.LOCATION:
        if not payload.location_ids:
            raise BusinessRuleError("At least one location_id is required for LOCATION-scoped invitations")
        valid_locs = set(
            db.scalars(
                select(Location.id).where(Location.tenant_id == tenant_id, Location.id.in_(payload.location_ids))
            ).all()
        )
        if len(valid_locs) != len(set(payload.location_ids)):
            raise NotFoundError("One or more location_ids do not belong to this tenant")

    raw_token = generate_opaque_token(32)
    invite = Invitation(
        tenant_id=tenant_id,
        email=payload.email.strip().lower(),
        role_id=role.id,
        scope_type=payload.scope_type.value,
        location_ids=[str(lid) for lid in payload.location_ids],
        token_hash=hash_token(raw_token),
        status="PENDING",
        invited_by=actor_user_id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.invitation_expire_days),
    )
    db.add(invite)
    record_audit_log(
        db,
        action="invitation.created",
        target_type="invitation",
        target_id=str(invite.id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"email": invite.email, "role_id": str(role.id), "scope_type": invite.scope_type},
    )
    db.commit()
    db.refresh(invite)
    return invite, raw_token


def list_tenant_members(db: Session, *, tenant_id: UUID) -> list[MemberSummary]:
    memberships = db.scalars(
        select(TenantMembership)
        .options(joinedload(TenantMembership.user))
        .where(TenantMembership.tenant_id == tenant_id)
    ).all()

    loc_memberships = db.scalars(select(LocationMembership).where(LocationMembership.tenant_id == tenant_id)).all()
    locs_by_user: dict[UUID, list[UUID]] = {}
    for lm in loc_memberships:
        locs_by_user.setdefault(lm.user_id, []).append(lm.location_id)

    user_roles = db.scalars(
        select(UserRole).options(joinedload(UserRole.role)).where(UserRole.tenant_id == tenant_id)
    ).all()
    roles_by_user: dict[UUID, list[dict]] = {}
    for ur in user_roles:
        roles_by_user.setdefault(ur.user_id, []).append(
            {
                "assignment_id": str(ur.id),
                "role_id": str(ur.role_id),
                "role_name": ur.role.name,
                "scope_type": ur.scope_type,
                "location_id": str(ur.location_id) if ur.location_id else None,
            }
        )

    return [
        MemberSummary(
            user_id=m.user.id,
            email=m.user.email,
            full_name=m.user.full_name,
            is_active=m.user.is_active,
            membership_status=m.membership_status,
            location_ids=locs_by_user.get(m.user_id, []),
            roles=roles_by_user.get(m.user_id, []),
        )
        for m in memberships
    ]


def update_member_status(
    db: Session, *, tenant_id: UUID, target_user_id: UUID, actor_user_id: UUID, status: str
) -> None:
    if target_user_id == actor_user_id and status != "ACTIVE":
        raise BusinessRuleError("You cannot suspend your own membership")
    tm = db.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == target_user_id,
        )
    )
    if tm is None:
        raise NotFoundError("Tenant member not found")
    tm.membership_status = status
    user = db.get(User, target_user_id)
    if user:
        user.authz_version += 1
    record_audit_log(
        db,
        action="tenant.member_status_updated",
        target_type="user",
        target_id=str(target_user_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"membership_status": status},
    )
    db.commit()


def update_member_locations(
    db: Session, *, tenant_id: UUID, target_user_id: UUID, actor_user_id: UUID, location_ids: list[UUID]
) -> list[UUID]:
    tm = db.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == target_user_id,
        )
    )
    if tm is None:
        raise NotFoundError("Tenant member not found")

    unique_locs = list(dict.fromkeys(location_ids))
    if unique_locs:
        valid = set(
            db.scalars(
                select(Location.id).where(Location.tenant_id == tenant_id, Location.id.in_(unique_locs))
            ).all()
        )
        if len(valid) != len(unique_locs):
            raise NotFoundError("One or more location_ids do not belong to this tenant")

    for existing in db.scalars(
        select(LocationMembership).where(
            LocationMembership.tenant_id == tenant_id,
            LocationMembership.user_id == target_user_id,
        )
    ).all():
        db.delete(existing)
    db.flush()

    for lid in unique_locs:
        db.add(LocationMembership(tenant_id=tenant_id, location_id=lid, user_id=target_user_id))

    user = db.get(User, target_user_id)
    if user:
        user.authz_version += 1

    record_audit_log(
        db,
        action="tenant.member_locations_updated",
        target_type="user",
        target_id=str(target_user_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"location_ids": [str(x) for x in unique_locs]},
    )
    db.commit()
    return unique_locs


def set_user_active_status_platform(
    db: Session, *, target_user_id: UUID, actor_user_id: UUID, is_active: bool
) -> User:
    if target_user_id == actor_user_id and not is_active:
        raise BusinessRuleError("Platform administrator cannot deactivate themselves")
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found")
    user.is_active = is_active
    user.authz_version += 1
    if not is_active:
        now = datetime.now(timezone.utc)
        for rt in db.scalars(
            select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        ).all():
            rt.revoked_at = now
            rt.revoked_reason = "account_deactivated"
    record_audit_log(
        db,
        action="platform.user_status_updated",
        target_type="user",
        target_id=str(target_user_id),
        actor_user_id=actor_user_id,
        details={"is_active": is_active},
    )
    db.commit()
    db.refresh(user)
    return user


def set_tenant_status_platform(
    db: Session, *, tenant_id: UUID, actor_user_id: UUID, status: str
) -> Tenant:
    if status not in {"ACTIVE", "SUSPENDED", "INACTIVE"}:
        raise BusinessRuleError("Invalid tenant status")
    tenant = get_tenant_with_locations(db, tenant_id)
    tenant.status = status
    record_audit_log(
        db,
        action="platform.tenant_status_updated",
        target_type="tenant",
        target_id=str(tenant_id),
        actor_user_id=actor_user_id,
        tenant_id=tenant_id,
        details={"status": status},
    )
    db.commit()
    return get_tenant_with_locations(db, tenant_id)
