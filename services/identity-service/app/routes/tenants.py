from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from kim_contracts.authz import UserPrincipal
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.authz import AuthContext
from kim_common.errors import UnauthorizedError
from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, require_permission
from app.models import Tenant, User
from app.routes.auth import _to_location_response, _to_tenant_response, _to_user_summary
from app.schemas import (
    InvitationAcceptRequest,
    InvitationCreateRequest,
    InvitationResponse,
    LocationCreateRequest,
    LocationResponse,
    LocationUpdateRequest,
    MemberLocationsUpdateRequest,
    MemberStatusUpdateRequest,
    MemberSummary,
    PlatformStatusUpdateRequest,
    TenantResponse,
    TenantUpdateRequest,
    UserSummary,
)
from app.services import auth_service, tenant_service

router = APIRouter(prefix="/api/v1", tags=["Tenants & Locations"])


@router.get("/tenants", response_model=list[TenantResponse])
def list_my_tenants(
    principal: UserPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TenantResponse]:
    tenants = auth_service.get_user_tenants(db, principal.user_id)
    return [_to_tenant_response(t) for t in tenants]


@router.get("/tenants/{tenant_id}", response_model=TenantResponse)
def get_tenant(
    tenant_id: UUID,
    ctx: AuthContext = Depends(require_permission("tenant.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> TenantResponse:
    tenant = tenant_service.get_tenant_with_locations(db, tenant_id)
    return _to_tenant_response(tenant)


@router.patch("/tenants/{tenant_id}", response_model=TenantResponse)
def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdateRequest,
    ctx: AuthContext = Depends(require_permission("tenant.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> TenantResponse:
    tenant = tenant_service.update_tenant(
        db, tenant_id=tenant_id, actor_user_id=ctx.user_id, payload=payload
    )
    return _to_tenant_response(tenant)


@router.get("/tenants/{tenant_id}/locations", response_model=list[LocationResponse])
def list_locations(
    tenant_id: UUID,
    ctx: AuthContext = Depends(require_permission("location.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[LocationResponse]:
    locations = tenant_service.list_locations_for_user(
        db, tenant_id=tenant_id, user_id=ctx.user_id, resolved_scope=ctx.resolved_scope
    )
    return [_to_location_response(loc) for loc in locations]


@router.post("/tenants/{tenant_id}/locations", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
def create_location(
    tenant_id: UUID,
    payload: LocationCreateRequest,
    ctx: AuthContext = Depends(require_permission("location.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> LocationResponse:
    loc = tenant_service.create_location(
        db, tenant_id=tenant_id, actor_user_id=ctx.user_id, payload=payload
    )
    return _to_location_response(loc)


@router.patch("/tenants/{tenant_id}/locations/{location_id}", response_model=LocationResponse)
def update_location(
    tenant_id: UUID,
    location_id: UUID,
    payload: LocationUpdateRequest,
    ctx: AuthContext = Depends(require_permission("location.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> LocationResponse:
    loc = tenant_service.update_location(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return _to_location_response(loc)


@router.post("/tenants/{tenant_id}/invitations", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
def create_invitation(
    tenant_id: UUID,
    payload: InvitationCreateRequest,
    ctx: AuthContext = Depends(require_permission("users.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    settings = get_settings()
    invite, raw_token = tenant_service.create_invitation(
        db,
        tenant_id=tenant_id,
        actor_user_id=ctx.user_id,
        actor_permissions=set(ctx.permissions),
        payload=payload,
        settings=settings,
    )
    return InvitationResponse(
        id=invite.id,
        tenant_id=invite.tenant_id,
        email=invite.email,
        role_id=invite.role_id,
        scope_type=invite.scope_type,
        location_ids=invite.location_ids,
        status=invite.status,
        expires_at=invite.expires_at,
        invitation_token=raw_token if settings.environment == "development" else None,
    )


@router.post("/invitations/accept")
def accept_invitation(
    payload: InvitationAcceptRequest,
    request: Request,
    principal: UserPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    user = db.get(User, principal.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is inactive")
    tenant_id = auth_service.accept_invitation_existing_user(
        db,
        user=user,
        invitation_token=payload.invitation_token,
        ip_address=request.client.host if request.client else None,
    )
    return {"tenant_id": str(tenant_id), "status": "accepted"}


@router.get("/tenants/{tenant_id}/members", response_model=list[MemberSummary])
def list_members(
    tenant_id: UUID,
    ctx: AuthContext = Depends(require_permission("users.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[MemberSummary]:
    return tenant_service.list_tenant_members(db, tenant_id=tenant_id)


@router.patch("/tenants/{tenant_id}/members/{target_user_id}/status", status_code=status.HTTP_204_NO_CONTENT)
def update_member_status(
    tenant_id: UUID,
    target_user_id: UUID,
    payload: MemberStatusUpdateRequest,
    ctx: AuthContext = Depends(require_permission("users.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> None:
    tenant_service.update_member_status(
        db,
        tenant_id=tenant_id,
        target_user_id=target_user_id,
        actor_user_id=ctx.user_id,
        status=payload.membership_status,
    )


@router.put("/tenants/{tenant_id}/members/{target_user_id}/locations")
def update_member_locations(
    tenant_id: UUID,
    target_user_id: UUID,
    payload: MemberLocationsUpdateRequest,
    ctx: AuthContext = Depends(require_permission("users.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> dict:
    locs = tenant_service.update_member_locations(
        db,
        tenant_id=tenant_id,
        target_user_id=target_user_id,
        actor_user_id=ctx.user_id,
        location_ids=payload.location_ids,
    )
    return {"location_ids": [str(lid) for lid in locs]}


# Platform administration endpoints
@router.get("/platform/tenants", response_model=list[TenantResponse])
def platform_list_tenants(
    ctx: AuthContext = Depends(require_permission("platform.tenants.read", require_tenant=False)),
    db: Session = Depends(get_db),
) -> list[TenantResponse]:
    tenants = db.scalars(
        select(Tenant).options(joinedload(Tenant.locations)).order_by(Tenant.created_at.desc())
    ).unique().all()
    return [_to_tenant_response(t) for t in tenants]


@router.patch("/platform/tenants/{tenant_id}/status", response_model=TenantResponse)
def platform_update_tenant_status(
    tenant_id: UUID,
    payload: PlatformStatusUpdateRequest,
    ctx: AuthContext = Depends(require_permission("platform.tenants.manage", require_tenant=False)),
    db: Session = Depends(get_db),
) -> TenantResponse:
    tenant = tenant_service.set_tenant_status_platform(
        db, tenant_id=tenant_id, actor_user_id=ctx.user_id, status=payload.status
    )
    return _to_tenant_response(tenant)


@router.patch("/platform/users/{user_id}/status", response_model=UserSummary)
def platform_update_user_status(
    user_id: UUID,
    is_active: bool,
    ctx: AuthContext = Depends(require_permission("platform.users.manage", require_tenant=False)),
    db: Session = Depends(get_db),
) -> UserSummary:
    user = tenant_service.set_user_active_status_platform(
        db, target_user_id=user_id, actor_user_id=ctx.user_id, is_active=is_active
    )
    return _to_user_summary(user)
