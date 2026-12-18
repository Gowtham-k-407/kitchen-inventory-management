from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from kim_contracts.common import ErrorDetail, ErrorResponse

from kim_common.logging import get_request_id


class KimException(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[ErrorDetail] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class UnauthorizedError(KimException):
    def __init__(self, message: str = "Authentication required", code: str = "UNAUTHORIZED") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, code, message)


class ForbiddenError(KimException):
    def __init__(self, message: str = "Permission denied", code: str = "FORBIDDEN") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, code, message)


class NotFoundError(KimException):
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, code, message)


class ConflictError(KimException):
    def __init__(self, message: str = "Resource conflict", code: str = "CONFLICT") -> None:
        super().__init__(status.HTTP_409_CONFLICT, code, message)


class BusinessRuleError(KimException):
    def __init__(
        self,
        message: str,
        code: str = "BUSINESS_RULE_VIOLATION",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(422, code, message, details=details)


class RateLimitError(KimException):
    def __init__(self, message: str = "Too many requests", code: str = "RATE_LIMITED") -> None:
        super().__init__(status.HTTP_429_TOO_MANY_REQUESTS, code, message)


class UpstreamUnavailableError(KimException):
    def __init__(self, message: str = "Upstream service unavailable", code: str = "UPSTREAM_UNAVAILABLE") -> None:
        super().__init__(status.HTTP_503_SERVICE_UNAVAILABLE, code, message)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(KimException)
    async def _kim_exception_handler(_request: Request, exc: KimException) -> JSONResponse:
        body = ErrorResponse(
            code=exc.code,
            message=exc.message,
            details=exc.details,
            request_id=get_request_id(),
        )
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(mode="json"), headers=headers)

    @app.exception_handler(HTTPException)
    async def _http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        body = ErrorResponse(
            code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            request_id=get_request_id(),
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in err.get("loc", [])),
                reason=err.get("msg", "Invalid value"),
            )
            for err in exc.errors()
        ]
        body = ErrorResponse(
            code="VALIDATION_ERROR",
            message="Request validation failed",
            details=details,
            request_id=get_request_id(),
        )
        return JSONResponse(status_code=422, content=body.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        body = ErrorResponse(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred",
            request_id=get_request_id(),
        )
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=body.model_dump(mode="json"))
