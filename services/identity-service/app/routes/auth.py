from fastapi import APIRouter, Depends, Request, status
from kim_contracts.authz import UserPrincipal
from sqlalchemy.orm import Session

from kim_common.errors import UnauthorizedError
from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_key_manager, get_login_rate_limiter
from app.models import Location, Tenant, User
from app.schemas import (
    LocationResponse,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterBusinessRequest,
    RegisterInvitedUserRequest,
    TenantResponse,
    TokenResponse,
    UserSummary,
)
from app.services import auth_service, rbac_service

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _to_location_response(loc: Location) -> LocationResponse:
    return LocationResponse(
        id=loc.id,
        tenant_id=loc.tenant_id,
        location_name=loc.location_name,
        location_type=loc.location_type,
        address=loc.address,
        is_primary=loc.is_primary,
        status=loc.status,
        created_at=loc.created_at,
    )


def _to_tenant_response(t: Tenant) -> TenantResponse:
    return TenantResponse(
        id=t.id,
        business_name=t.business_name,
        business_type=t.business_type,
        contact_email=t.contact_email,
        contact_phone=t.contact_phone,
        address=t.address,
        status=t.status,
        settings_json=t.settings_json or {},
        created_at=t.created_at,
        locations=[_to_location_response(loc) for loc in t.locations],
    )


def _to_user_summary(u: User) -> UserSummary:
    return UserSummary(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        is_active=u.is_active,
        is_platform_admin=u.is_platform_admin,
        created_at=u.created_at,
    )


@router.get("/.well-known/jwks.json")
def get_jwks() -> dict:
    return get_key_manager().jwks_dict()


@router.post("/register-business", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_business(
    payload: RegisterBusinessRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    km = get_key_manager()
    user, tenants, access_token, refresh_token = auth_service.register_business(
        db,
        payload=payload,
        settings=settings,
        key_manager=km,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=_to_user_summary(user),
        tenants=[_to_tenant_response(t) for t in tenants],
    )


@router.post("/register-invited", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_invited_user(
    payload: RegisterInvitedUserRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    km = get_key_manager()
    user, tenants, access_token, refresh_token = auth_service.register_invited_user(
        db,
        payload=payload,
        settings=settings,
        key_manager=km,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=_to_user_summary(user),
        tenants=[_to_tenant_response(t) for t in tenants],
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    user, tenants, access_token, refresh_token = auth_service.login_user(
        db,
        email=payload.email,
        password=payload.password,
        requested_tenant_id=payload.tenant_id,
        settings=settings,
        key_manager=get_key_manager(),
        rate_limiter=get_login_rate_limiter(),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=_to_user_summary(user),
        tenants=[_to_tenant_response(t) for t in tenants],
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    settings = get_settings()
    user, tenants, access_token, refresh_token = auth_service.rotate_refresh_token(
        db,
        raw_refresh_token=payload.refresh_token,
        requested_tenant_id=payload.tenant_id,
        settings=settings,
        key_manager=get_key_manager(),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=_to_user_summary(user),
        tenants=[_to_tenant_response(t) for t in tenants],
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> None:
    auth_service.logout_refresh_token(
        db,
        raw_refresh_token=payload.refresh_token,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    raw_token = auth_service.create_password_reset(db, email=payload.email, settings=settings)
    response: dict = {"message": "If an active account matches that email, a password reset instruction was issued."}
    if settings.environment == "development" and raw_token:
        response["dev_reset_token"] = raw_token
    return response


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
) -> None:
    auth_service.confirm_password_reset(
        db, reset_token=payload.reset_token, new_password=payload.new_password
    )


@router.get("/me", response_model=MeResponse)
def get_me(
    principal: UserPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeResponse:
    user = db.get(User, principal.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is inactive or missing")
    tenants = auth_service.get_user_tenants(db, user.id)
    perms_by_tenant: dict[str, list[str]] = {}
    for t in tenants:
        _, perms = rbac_service.get_effective_permissions_for_tenant(
            db, user_id=user.id, tenant_id=t.id, location_id=None
        )
        # If location-only user, collect union across assigned locations for UI visibility
        if not perms or len(perms) <= 2:
            for loc in t.locations:
                _, loc_perms = rbac_service.get_effective_permissions_for_tenant(
                    db, user_id=user.id, tenant_id=t.id, location_id=loc.id
                )
                perms = perms.union(loc_perms)
        perms_by_tenant[str(t.id)] = sorted(perms)

    return MeResponse(
        user=_to_user_summary(user),
        tenants=[_to_tenant_response(t) for t in tenants],
        permissions_by_tenant=perms_by_tenant,
    )
