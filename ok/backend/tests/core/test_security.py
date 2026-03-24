import pytest
from src.core.security import ClerkJWTClaims, verify_clerk_jwt


class TestVerifyClerkJWT:
    def test_valid_token_returns_claims(self, make_jwt, mock_jwks_verification) -> None:  # type: ignore[type-arg]
        token = make_jwt(sub="user_abc", org_id="org_xyz", org_role="org:admin", org_slug="my-org")
        claims = verify_clerk_jwt(token)
        assert isinstance(claims, ClerkJWTClaims)
        assert claims.sub == "user_abc"
        assert claims.org_id == "org_xyz"
        assert claims.org_role == "org:admin"
        assert claims.org_slug == "my-org"

    def test_expired_token_raises_401(self, make_jwt, mock_jwks_verification) -> None:  # type: ignore[type-arg]
        token = make_jwt(expired=True)
        with pytest.raises(Exception) as exc_info:
            verify_clerk_jwt(token)
        assert exc_info.value.status_code == 401  # type: ignore[union-attr]

    def test_malformed_token_raises_401(self, mock_jwks_verification) -> None:  # type: ignore[type-arg]
        with pytest.raises(Exception) as exc_info:
            verify_clerk_jwt("not.a.valid.token")
        assert exc_info.value.status_code == 401  # type: ignore[union-attr]

    def test_empty_token_raises_401(self, mock_jwks_verification) -> None:  # type: ignore[type-arg]
        with pytest.raises(Exception) as exc_info:
            verify_clerk_jwt("")
        assert exc_info.value.status_code == 401  # type: ignore[union-attr]

    def test_token_without_org_returns_none_org(self, make_jwt, mock_jwks_verification) -> None:  # type: ignore[type-arg]
        token = make_jwt(org_id=None, org_role=None, org_slug=None)
        claims = verify_clerk_jwt(token)
        assert claims.sub == "user_test123"
        assert claims.org_id is None
        assert claims.org_role is None
