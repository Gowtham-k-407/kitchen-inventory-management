from datetime import datetime, timedelta, timezone
import uuid

from kim_contracts.authz import BusinessType, LocationType, ScopeType
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, ConflictError, RateLimitError, UnauthorizedError
from app.config import IdentitySettings
from app.models import (
    Invitation,
    Location,
    LocationMembership,
    PasswordResetToken,
    RefreshToken,
    Role,
    Tenant,
    TenantMembership,
    User,
    UserRole,
)
from app.schemas import RegisterBusinessRequest, RegisterInvitedUserRequest
from app.security import (
    RS256KeyManager,
    SlidingWindowRateLimiter,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.services.audit_service import record_audit_log


def _default_location_type_for_business(business_type: BusinessType) -> LocationType:
    mapping = {
        BusinessType.SINGLE_RESTAURANT: LocationType.RESTAURANT,
        BusinessType.CHAIN: LocationType.RESTAURANT,
        BusinessType.CLOUD_KITCHEN: LocationType.CLOUD_KITCHEN,
        BusinessType.PUSHCART: LocationType.MOBILE_CART,
        BusinessType.FOOD_TRUCK: LocationType.FOOD_TRUCK,
        BusinessType.FOOD_STALL: LocationType.FOOD_STALL,
    }
    return mapping.get(business_type, LocationType.OTHER)


def _issue_session_tokens(
    db: Session,
    *,
    user: User,
    settings: IdentitySettings,
    key_manager: RS256KeyManager,
    active_tenant_id: uuid.UUID | None,
    ip_address: str | None,
    user_agent: str | None,
    family_id: uuid.UUID | None = None,
) -> tuple[str, str, RefreshToken]:
    access_token = key_manager.create_access_token(
        user_id=user.id,
        email=user.email,
        authz_version=user.authz_version,
        active_tenant_id=active_tenant_id,
    )
    raw_refresh = generate_opaque_token()
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=family_id or uuid.uuid4(),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
        ip_address=ip_address,
        user_agent=(user_agent[:250] if user_agent else None),
    )
    db.add(refresh_row)
    db.flush()
    return access_token, raw_refresh, refresh_row


def get_user_tenants(db: Session, user_id: uuid.UUID) -> list[Tenant]:
    return list(
        db.scalars(
            select(Tenant)
            .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
            .options(joinedload(Tenant.locations))
            .where(
                TenantMembership.user_id == user_id,
                TenantMembership.membership_status == "ACTIVE",
            )
            .order_by(Tenant.created_at.asc())
        ).unique().all()
    )


def register_business(
    db: Session,
    *,
    payload: RegisterBusinessRequest,
    settings: IdentitySettings,
    key_manager: RS256KeyManager,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, list[Tenant], str, str]:
    normalized_email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise ConflictError("An account with this email already exists")

    owner_role = db.scalar(
        select(Role).where(Role.name == "BUSINESS_OWNER", Role.tenant_id.is_(None), Role.is_system.is_(True))
    )
    if owner_role is None:
        raise RuntimeError("System role BUSINESS_OWNER is not seeded")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_platform_admin=False,
    )
    db.add(user)
    db.flush()

    tenant = Tenant(
        business_name=payload.business_name.strip(),
        business_type=payload.business_type.value,
        contact_email=normalized_email,
        contact_phone=payload.contact_phone,
        address=payload.address,
        status="ACTIVE",
        settings_json={"onboarding_completed": True},
    )
    db.add(tenant)
    db.flush()

    loc_name = (
        payload.initial_location_name.strip()
        if payload.initial_location_name
        else ("Mobile Cart" if payload.business_type == BusinessType.PUSHCART else "Main Kitchen")
    )
    loc_type = (
        payload.initial_location_type.value
        if payload.initial_location_type
        else _default_location_type_for_business(payload.business_type).value
    )
    location = Location(
        tenant_id=tenant.id,
        location_name=loc_name,
        location_type=loc_type,
        address=payload.address,
        is_primary=True,
        status="ACTIVE",
    )
    db.add(location)
    db.flush()

    db.add(TenantMembership(tenant_id=tenant.id, user_id=user.id, membership_status="ACTIVE"))
    db.add(LocationMembership(tenant_id=tenant.id, location_id=location.id, user_id=user.id))
    db.add(
        UserRole(
            user_id=user.id,
            role_id=owner_role.id,
            scope_type=ScopeType.TENANT.value,
            tenant_id=tenant.id,
            location_id=None,
            assigned_by=user.id,
        )
    )

    access_token, raw_refresh, _ = _issue_session_tokens(
        db,
        user=user,
        settings=settings,
        key_manager=key_manager,
        active_tenant_id=tenant.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    record_audit_log(
        db,
        action="tenant.registered",
        target_type="tenant",
        target_id=str(tenant.id),
        actor_user_id=user.id,
        tenant_id=tenant.id,
        location_id=location.id,
        details={"business_type": tenant.business_type},
        ip_address=ip_address,
    )
    db.commit()
    return user, get_user_tenants(db, user.id), access_token, raw_refresh


def register_invited_user(
    db: Session,
    *,
    payload: RegisterInvitedUserRequest,
    settings: IdentitySettings,
    key_manager: RS256KeyManager,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, list[Tenant], str, str]:
    invite = db.scalar(select(Invitation).where(Invitation.token_hash == hash_token(payload.invitation_token)))
    if invite is None or invite.status != "PENDING":
        raise BusinessRuleError("Invalid or already used invitation token", code="INVALID_INVITATION")
    if invite.expires_at < datetime.now(timezone.utc):
        invite.status = "EXPIRED"
        db.commit()
        raise BusinessRuleError("Invitation has expired", code="INVITATION_EXPIRED")

    if db.scalar(select(User).where(User.email == invite.email)):
        raise ConflictError(
            "User already exists for this email; please login and accept the invitation",
            code="ACCOUNT_EXISTS_ACCEPT_INVITE",
        )

    user = User(
        email=invite.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_platform_admin=False,
    )
    db.add(user)
    db.flush()

    _apply_invitation_membership(db, invite=invite, user=user, ip_address=ip_address)

    access_token, raw_refresh, _ = _issue_session_tokens(
        db,
        user=user,
        settings=settings,
        key_manager=key_manager,
        active_tenant_id=invite.tenant_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return user, get_user_tenants(db, user.id), access_token, raw_refresh


def _apply_invitation_membership(
    db: Session, *, invite: Invitation, user: User, ip_address: str | None
) -> None:
    existing_tm = db.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == invite.tenant_id,
            TenantMembership.user_id == user.id,
        )
    )
    if existing_tm is None:
        db.add(TenantMembership(tenant_id=invite.tenant_id, user_id=user.id, membership_status="ACTIVE"))
    else:
        existing_tm.membership_status = "ACTIVE"

    if invite.scope_type == ScopeType.LOCATION.value:
        for loc_str in invite.location_ids:
            loc_id = uuid.UUID(loc_str)
            if (
                db.scalar(
                    select(LocationMembership).where(
                        LocationMembership.location_id == loc_id,
                        LocationMembership.user_id == user.id,
                    )
                )
                is None
            ):
                db.add(LocationMembership(tenant_id=invite.tenant_id, location_id=loc_id, user_id=user.id))
            db.add(
                UserRole(
                    user_id=user.id,
                    role_id=invite.role_id,
                    scope_type=ScopeType.LOCATION.value,
                    tenant_id=invite.tenant_id,
                    location_id=loc_id,
                    assigned_by=invite.invited_by,
                )
            )
    else:
        db.add(
            UserRole(
                user_id=user.id,
                role_id=invite.role_id,
                scope_type=ScopeType.TENANT.value,
                tenant_id=invite.tenant_id,
                location_id=None,
                assigned_by=invite.invited_by,
            )
        )

    invite.status = "ACCEPTED"
    user.authz_version += 1
    record_audit_log(
        db,
        action="invitation.accepted",
        target_type="invitation",
        target_id=str(invite.id),
        actor_user_id=user.id,
        tenant_id=invite.tenant_id,
        ip_address=ip_address,
    )


def accept_invitation_existing_user(
    db: Session, *, user: User, invitation_token: str, ip_address: str | None
) -> uuid.UUID:
    invite = db.scalar(select(Invitation).where(Invitation.token_hash == hash_token(invitation_token)))
    if invite is None or invite.status != "PENDING":
        raise BusinessRuleError("Invalid or already used invitation token", code="INVALID_INVITATION")
    if invite.expires_at < datetime.now(timezone.utc):
        invite.status = "EXPIRED"
        db.commit()
        raise BusinessRuleError("Invitation has expired", code="INVITATION_EXPIRED")
    if invite.email != user.email.lower():
        raise UnauthorizedError("Invitation email does not match authenticated user")

    _apply_invitation_membership(db, invite=invite, user=user, ip_address=ip_address)
    db.commit()
    return invite.tenant_id


def login_user(
    db: Session,
    *,
    email: str,
    password: str,
    requested_tenant_id: uuid.UUID | None,
    settings: IdentitySettings,
    key_manager: RS256KeyManager,
    rate_limiter: SlidingWindowRateLimiter,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, list[Tenant], str, str]:
    normalized_email = email.strip().lower()
    rate_key = f"{ip_address or 'unknown'}:{normalized_email}"
    if not rate_limiter.check_and_record(rate_key):
        raise RateLimitError("Too many login attempts. Please wait and try again.")

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        record_audit_log(
            db,
            action="auth.login_failed",
            target_type="user",
            target_id=normalized_email,
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

    if not user.is_active:
        raise UnauthorizedError("Account is deactivated", code="ACCOUNT_INACTIVE")

    rate_limiter.reset(rate_key)
    tenants = get_user_tenants(db, user.id)
    active_tenant = requested_tenant_id
    if active_tenant and not any(t.id == active_tenant for t in tenants):
        raise UnauthorizedError("User is not a member of requested tenant")
    if active_tenant is None and len(tenants) == 1:
        active_tenant = tenants[0].id

    access_token, raw_refresh, _ = _issue_session_tokens(
        db,
        user=user,
        settings=settings,
        key_manager=key_manager,
        active_tenant_id=active_tenant,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    record_audit_log(
        db,
        action="auth.login_success",
        target_type="user",
        target_id=str(user.id),
        actor_user_id=user.id,
        tenant_id=active_tenant,
        ip_address=ip_address,
    )
    db.commit()
    return user, tenants, access_token, raw_refresh


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    requested_tenant_id: uuid.UUID | None,
    settings: IdentitySettings,
    key_manager: RS256KeyManager,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, list[Tenant], str, str]:
    token_row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh_token)))
    if token_row is None:
        raise UnauthorizedError("Invalid refresh token", code="INVALID_REFRESH_TOKEN")

    now = datetime.now(timezone.utc)
    if token_row.revoked_at is not None:
        # Reuse detected: revoke entire family immediately
        family_tokens = db.scalars(
            select(RefreshToken).where(
                RefreshToken.family_id == token_row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
        ).all()
        for ft in family_tokens:
            ft.revoked_at = now
            ft.revoked_reason = "reuse_detected"
        record_audit_log(
            db,
            action="auth.refresh_reuse_detected",
            target_type="refresh_token_family",
            target_id=str(token_row.family_id),
            actor_user_id=token_row.user_id,
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("Refresh token revoked or reused", code="TOKEN_REVOKED")

    if token_row.expires_at < now:
        token_row.revoked_at = now
        token_row.revoked_reason = "expired"
        db.commit()
        raise UnauthorizedError("Refresh token expired", code="REFRESH_TOKEN_EXPIRED")

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        token_row.revoked_at = now
        token_row.revoked_reason = "user_inactive"
        db.commit()
        raise UnauthorizedError("User account is inactive", code="ACCOUNT_INACTIVE")

    tenants = get_user_tenants(db, user.id)
    active_tenant = requested_tenant_id
    if active_tenant is None and len(tenants) == 1:
        active_tenant = tenants[0].id

    access_token, new_raw_refresh, new_row = _issue_session_tokens(
        db,
        user=user,
        settings=settings,
        key_manager=key_manager,
        active_tenant_id=active_tenant,
        ip_address=ip_address,
        user_agent=user_agent,
        family_id=token_row.family_id,
    )
    token_row.revoked_at = now
    token_row.revoked_reason = "rotated"
    token_row.replaced_by_token_id = new_row.id

    db.commit()
    return user, tenants, access_token, new_raw_refresh


def logout_refresh_token(db: Session, *, raw_refresh_token: str, ip_address: str | None) -> None:
    token_row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh_token)))
    if token_row is None:
        return
    now = datetime.now(timezone.utc)
    family_tokens = db.scalars(
        select(RefreshToken).where(
            RefreshToken.family_id == token_row.family_id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()
    for ft in family_tokens:
        ft.revoked_at = now
        ft.revoked_reason = "logout"
    record_audit_log(
        db,
        action="auth.logout",
        target_type="user",
        target_id=str(token_row.user_id),
        actor_user_id=token_row.user_id,
        ip_address=ip_address,
    )
    db.commit()


def create_password_reset(db: Session, *, email: str, settings: IdentitySettings) -> str | None:
    user = db.scalar(select(User).where(User.email == email.strip().lower(), User.is_active.is_(True)))
    if user is None:
        return None
    raw_token = generate_opaque_token(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_expire_minutes),
        )
    )
    record_audit_log(db, action="auth.password_reset_requested", target_type="user", target_id=str(user.id), actor_user_id=user.id)
    db.commit()
    return raw_token


def confirm_password_reset(db: Session, *, reset_token: str, new_password: str) -> None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(reset_token)))
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None or row.expires_at < now:
        raise BusinessRuleError("Invalid or expired password reset token", code="INVALID_RESET_TOKEN")

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account unavailable")

    user.password_hash = hash_password(new_password)
    user.authz_version += 1
    row.used_at = now

    # Revoke all active refresh tokens
    for rt in db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
    ).all():
        rt.revoked_at = now
        rt.revoked_reason = "password_reset"

    record_audit_log(db, action="auth.password_reset_completed", target_type="user", target_id=str(user.id), actor_user_id=user.id)
    db.commit()


def bootstrap_platform_admin(db: Session, *, email: str, full_name: str, password: str) -> User:
    existing_admin = db.scalar(select(User).where(User.is_platform_admin.is_(True)))
    if existing_admin:
        raise ConflictError("A platform administrator already exists")

    admin_role = db.scalar(
        select(Role).where(Role.name == "PLATFORM_ADMIN", Role.tenant_id.is_(None), Role.is_system.is_(True))
    )
    if admin_role is None:
        raise RuntimeError("System role PLATFORM_ADMIN is not seeded")

    normalized = email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized)):
        raise ConflictError("User with this email already exists")

    user = User(
        email=normalized,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        is_active=True,
        is_platform_admin=True,
    )
    db.add(user)
    db.flush()
    db.add(
        UserRole(
            user_id=user.id,
            role_id=admin_role.id,
            scope_type=ScopeType.PLATFORM.value,
            tenant_id=None,
            location_id=None,
            assigned_by=user.id,
        )
    )
    record_audit_log(
        db,
        action="platform.admin_bootstrapped",
        target_type="user",
        target_id=str(user.id),
        actor_user_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user
