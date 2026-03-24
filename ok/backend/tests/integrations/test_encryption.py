"""Tests for token encryption/decryption."""

from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet
from src.integrations.encryption import decrypt_token, encrypt_token

# Generate a test key — DO NOT use in production
TEST_KEY = Fernet.generate_key().decode("utf-8")


@pytest.fixture(autouse=True)
def _mock_encryption_key():
    """Mock the encryption key setting for all tests in this module."""
    with patch("src.integrations.encryption.settings") as mock_settings:
        mock_settings.encryption_key = TEST_KEY
        yield


def test_encrypt_decrypt_round_trip():
    """Encrypted token can be decrypted back to original."""
    original = "xoxb-1234567890-abcdefghij"
    encrypted = encrypt_token(original)
    assert encrypted != original
    assert decrypt_token(encrypted) == original


def test_encrypt_produces_different_ciphertext():
    """Each encryption produces unique ciphertext (Fernet uses random IV)."""
    token = "xoxb-test-token"
    encrypted1 = encrypt_token(token)
    encrypted2 = encrypt_token(token)
    assert encrypted1 != encrypted2
    # Both decrypt to the same value
    assert decrypt_token(encrypted1) == token
    assert decrypt_token(encrypted2) == token


def test_decrypt_with_wrong_key_fails():
    """Decryption fails with a different key."""
    token = "xoxb-secret-token"
    encrypted = encrypt_token(token)

    wrong_key = Fernet.generate_key().decode("utf-8")
    with patch("src.integrations.encryption.settings") as mock_settings:
        mock_settings.encryption_key = wrong_key
        with pytest.raises(ValueError, match="Failed to decrypt"):
            decrypt_token(encrypted)


def test_encrypt_empty_string():
    """Empty string can be encrypted and decrypted."""
    encrypted = encrypt_token("")
    assert decrypt_token(encrypted) == ""


def test_encrypt_long_token():
    """Long tokens are handled correctly."""
    long_token = "x" * 10000
    encrypted = encrypt_token(long_token)
    assert decrypt_token(encrypted) == long_token


def test_encrypt_unicode_token():
    """Unicode characters in tokens are preserved."""
    token = "토큰-with-유니코드-characters"
    encrypted = encrypt_token(token)
    assert decrypt_token(encrypted) == token


def test_missing_encryption_key_raises():
    """RuntimeError when ENCRYPTION_KEY is not configured."""
    with patch("src.integrations.encryption.settings") as mock_settings:
        mock_settings.encryption_key = ""
        with pytest.raises(RuntimeError, match="ENCRYPTION_KEY"):
            encrypt_token("test")
