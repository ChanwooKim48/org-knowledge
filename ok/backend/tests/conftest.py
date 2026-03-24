import time
from collections.abc import AsyncGenerator
from unittest.mock import patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from httpx import ASGITransport, AsyncClient
from src.main import app


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


# --- RSA key pair for JWT test signing ---

_rsa_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_rsa_public_key = _rsa_private_key.public_key()


@pytest.fixture
def rsa_private_key() -> rsa.RSAPrivateKey:
    return _rsa_private_key


@pytest.fixture
def rsa_public_key() -> rsa.RSAPublicKey:
    return _rsa_public_key


@pytest.fixture
def make_jwt(rsa_private_key: rsa.RSAPrivateKey):  # type: ignore[type-arg]
    """Factory fixture to create signed JWTs for testing."""

    def _make(
        sub: str = "user_test123",
        org_id: str | None = "org_test456",
        org_role: str | None = "org:member",
        org_slug: str | None = "test-org",
        issuer: str = "https://test.clerk.accounts.dev",
        expired: bool = False,
    ) -> str:
        now = int(time.time())
        payload = {
            "sub": sub,
            "iss": issuer,
            "iat": now,
            "exp": now - 100 if expired else now + 3600,
        }
        if org_id is not None:
            payload["org_id"] = org_id
        if org_role is not None:
            payload["org_role"] = org_role
        if org_slug is not None:
            payload["org_slug"] = org_slug

        pem = rsa_private_key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
        return jwt.encode(payload, pem, algorithm="RS256")

    return _make


@pytest.fixture
def mock_jwks_verification(rsa_public_key: rsa.RSAPublicKey):  # type: ignore[type-arg]
    """Mock PyJWKClient to use our test RSA key for verification."""
    from unittest.mock import MagicMock

    mock_signing_key = MagicMock()
    mock_signing_key.key = rsa_public_key

    mock_client = MagicMock()
    mock_client.get_signing_key_from_jwt.return_value = mock_signing_key

    with (
        patch("src.core.security._get_jwks_client", return_value=mock_client),
        patch("src.core.security.settings") as mock_settings,
    ):
        mock_settings.clerk_issuer_url = "https://test.clerk.accounts.dev"
        yield mock_client


@pytest.fixture
async def auth_client(make_jwt, mock_jwks_verification) -> AsyncGenerator[AsyncClient]:  # type: ignore[type-arg]
    """Test client with valid Authorization header."""
    token = make_jwt()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as ac:
        yield ac
