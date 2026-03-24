from fastapi import Request, status
from fastapi.responses import JSONResponse

from src.auth.exceptions import AuthenticationError, AuthorizationError


async def authentication_error_handler(_request: Request, exc: AuthenticationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": exc.detail, "code": "authentication_error"},
    )


async def authorization_error_handler(_request: Request, exc: AuthorizationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": exc.detail, "code": "authorization_error"},
    )
