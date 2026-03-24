from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from src.core.config import settings

_bearer_scheme = HTTPBearer(auto_error=False)

_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client  # noqa: PLW0603
    if _jwks_client is None:
        if not settings.clerk_issuer_url:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Clerk issuer URL not configured",
            )
        _jwks_client = PyJWKClient(
            f"{settings.clerk_issuer_url}/.well-known/jwks.json",
            cache_keys=True,
        )
    return _jwks_client


@dataclass
class ClerkJWTClaims:
    sub: str  # Clerk user ID
    org_id: str | None  # Clerk organization ID
    org_role: str | None  # e.g. "org:admin", "org:member"
    org_slug: str | None


def verify_clerk_jwt(token: str) -> ClerkJWTClaims:
    """Verify a Clerk JWT and return extracted claims.

    Raises HTTPException(401) on invalid/expired tokens.
    Raises HTTPException(503) if JWKS endpoint unreachable and no cache.
    """
    try:
        client = _get_jwks_client()
        signing_key = client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=None,
            issuer=settings.clerk_issuer_url,
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token verification failed",
        )

    return ClerkJWTClaims(
        sub=payload.get("sub", ""),
        org_id=payload.get("org_id"),
        org_role=payload.get("org_role"),
        org_slug=payload.get("org_slug"),
    )


async def get_clerk_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> ClerkJWTClaims:
    """FastAPI dependency that extracts and verifies Clerk JWT from Authorization header.

    In development mode with no Clerk keys configured, returns a fake dev user.
    """
    if (
        settings.environment == "development"
        and not settings.clerk_issuer_url.startswith("https://")
    ):
        return ClerkJWTClaims(
            sub="dev_user_001",
            org_id="dev_org_001",
            org_role="org:admin",
            org_slug="dev-org",
        )

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )
    return verify_clerk_jwt(credentials.credentials)
