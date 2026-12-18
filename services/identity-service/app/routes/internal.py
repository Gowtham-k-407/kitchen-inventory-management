from fastapi import APIRouter, Depends
from kim_contracts.authz import (
    AuthorizeRequest,
    AuthorizeResponse,
    ServicePrincipal,
    ServiceTokenRequest,
    ServiceTokenResponse,
)
from sqlalchemy.orm import Session

from kim_common.errors import ForbiddenError, UnauthorizedError
from app.config import get_settings
from app.db import get_db
from app.deps import get_key_manager, require_service_auth
from app.security import verify_service_secret
from app.services.rbac_service import authorize_request

router = APIRouter(prefix="/internal", tags=["Internal Service Auth & Authz"])


@router.post("/service-tokens", response_model=ServiceTokenResponse)
def issue_service_token(payload: ServiceTokenRequest) -> ServiceTokenResponse:
    settings = get_settings()
    if payload.service_name not in settings.service_client_set:
        raise ForbiddenError(f"Unknown service client '{payload.service_name}'")
    if not verify_service_secret(payload.service_secret, settings.internal_service_secret):
        raise UnauthorizedError("Invalid service credentials")
    token, expires_in = get_key_manager().create_service_token(
        service_name=payload.service_name,
        target_audience=payload.target_audience,
    )
    return ServiceTokenResponse(access_token=token, expires_in=expires_in)


@router.post("/authorize", response_model=AuthorizeResponse)
def internal_authorize(
    payload: AuthorizeRequest,
    _service: ServicePrincipal = Depends(require_service_auth),
    db: Session = Depends(get_db),
) -> AuthorizeResponse:
    return authorize_request(db, payload)
