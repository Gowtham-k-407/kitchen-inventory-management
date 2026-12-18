from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from kim_common.authz import AuthContext
from app.db import get_db
from app.deps import require_permission
from app.models import AuditLog, Permission, Role, RolePermission
from app.schemas import (
    AssignUserRoleRequest,
    AuditLogResponse,
    CustomRoleCreateRequest,
    PermissionResponse,
    RolePermissionsUpdateRequest,
    RoleResponse,
    UserRoleResponse,
)
from app.services import rbac_service

router = APIRouter(prefix="/api/v1", tags=["RBAC & Audit"])


def _to_role_response(role: Role) -> RoleResponse:
    return RoleResponse(
        id=role.id,
        tenant_id=role.tenant_id,
        name=role.name,
        description=role.description,
        scope_type=role.scope_type,
        is_system=role.is_system,
        permissions=sorted(rp.permission.code for rp in role.role_permissions),
    )


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    db: Session = Depends(get_db),
) -> list[PermissionResponse]:
    perms = db.scalars(select(Permission).order_by(Permission.code.asc())).all()
    return [
        PermissionResponse(
            id=p.id,
            code=p.code,
            resource=p.resource,
            action=p.action,
            description=p.description,
            allowed_scopes=p.allowed_scopes,
        )
        for p in perms
    ]


@router.get("/tenants/{tenant_id}/roles", response_model=list[RoleResponse])
def list_tenant_roles(
    tenant_id: UUID,
    ctx: AuthContext = Depends(require_permission("roles.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    roles = db.scalars(
        select(Role)
        .options(joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .where(
            Role.scope_type != "PLATFORM",
            or_(Role.tenant_id == tenant_id, Role.tenant_id.is_(None)),
        )
        .order_by(Role.is_system.desc(), Role.name.asc())
    ).unique().all()
    return [_to_role_response(r) for r in roles]


@router.post("/tenants/{tenant_id}/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
def create_custom_role(
    tenant_id: UUID,
    payload: CustomRoleCreateRequest,
    ctx: AuthContext = Depends(require_permission("roles.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> RoleResponse:
    role = rbac_service.create_custom_role(
        db,
        tenant_id=tenant_id,
        actor_user_id=ctx.user_id,
        actor_permissions=set(ctx.permissions),
        payload=payload,
    )
    return _to_role_response(role)


@router.put("/tenants/{tenant_id}/roles/{role_id}/permissions", response_model=RoleResponse)
def update_role_permissions(
    tenant_id: UUID,
    role_id: UUID,
    payload: RolePermissionsUpdateRequest,
    ctx: AuthContext = Depends(require_permission("roles.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> RoleResponse:
    role = rbac_service.update_custom_role_permissions(
        db,
        tenant_id=tenant_id,
        role_id=role_id,
        actor_user_id=ctx.user_id,
        actor_permissions=set(ctx.permissions),
        permission_codes=payload.permission_codes,
    )
    return _to_role_response(role)


@router.post("/tenants/{tenant_id}/user-roles", response_model=UserRoleResponse, status_code=status.HTTP_201_CREATED)
def assign_user_role(
    tenant_id: UUID,
    payload: AssignUserRoleRequest,
    ctx: AuthContext = Depends(require_permission("roles.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> UserRoleResponse:
    assignment = rbac_service.assign_user_role(
        db,
        tenant_id=tenant_id,
        actor_user_id=ctx.user_id,
        actor_permissions=set(ctx.permissions),
        target_user_id=payload.user_id,
        role_id=payload.role_id,
        scope_type=payload.scope_type,
        location_id=payload.location_id,
    )
    role = db.get(Role, assignment.role_id)
    return UserRoleResponse(
        id=assignment.id,
        user_id=assignment.user_id,
        role_id=assignment.role_id,
        role_name=role.name if role else "",
        scope_type=assignment.scope_type,
        tenant_id=assignment.tenant_id,
        location_id=assignment.location_id,
        created_at=assignment.created_at,
    )


@router.delete("/tenants/{tenant_id}/user-roles/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_user_role(
    tenant_id: UUID,
    assignment_id: UUID,
    ctx: AuthContext = Depends(require_permission("roles.manage", require_tenant=True)),
    db: Session = Depends(get_db),
) -> None:
    rbac_service.revoke_user_role(
        db,
        tenant_id=tenant_id,
        actor_user_id=ctx.user_id,
        assignment_id=assignment_id,
    )


@router.get("/tenants/{tenant_id}/audit-logs", response_model=list[AuditLogResponse])
def list_tenant_audit_logs(
    tenant_id: UUID,
    limit: int = 100,
    ctx: AuthContext = Depends(require_permission("audit.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.tenant_id == tenant_id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 500))
    ).all()
    return [
        AuditLogResponse(
            id=r.id,
            actor_user_id=r.actor_user_id,
            tenant_id=r.tenant_id,
            location_id=r.location_id,
            action=r.action,
            target_type=r.target_type,
            target_id=r.target_id,
            details_json=r.details_json or {},
            ip_address=r.ip_address,
            request_id=r.request_id,
            created_at=r.created_at,
        )
        for r in rows
    ]
