from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pydantic import SecretStr

from app.core import security


def configure_test_secret(monkeypatch) -> None:
    monkeypatch.setattr(
        security.settings,
        "jwt_secret",
        SecretStr("test-only-secret-key-that-is-at-least-32-bytes-long"),
    )


def test_password_hash_verifies_without_exposing_plaintext(monkeypatch) -> None:
    hashed = security.hash_password("correct horse battery staple")

    assert hashed.startswith("$argon2id$")
    assert security.verify_password("correct horse battery staple", hashed)
    assert not security.verify_password("incorrect password", hashed)
    assert not security.verify_password("incorrect password", None)


def test_access_token_contains_expected_signed_identity_claims(monkeypatch) -> None:
    configure_test_secret(monkeypatch)
    user_id = uuid4()
    organization_id = uuid4()
    session_id = uuid4()

    token = security.new_access_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
    )
    claims = security.decode_token(token, "access")

    assert claims is not None
    assert claims["sub"] == str(user_id)
    assert claims["org"] == str(organization_id)
    assert claims["sid"] == str(session_id)
    assert claims["type"] == "access"


def test_token_type_is_enforced(monkeypatch) -> None:
    configure_test_secret(monkeypatch)
    token = security.new_access_token(
        user_id=uuid4(),
        organization_id=uuid4(),
        session_id=uuid4(),
    )

    assert security.decode_token(token, "refresh") is None


def test_expired_token_is_rejected(monkeypatch) -> None:
    configure_test_secret(monkeypatch)
    token = security.create_token(
        user_id=uuid4(),
        organization_id=uuid4(),
        session_id=uuid4(),
        token_type="access",
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )

    assert security.decode_token(token, "access") is None


def test_refresh_hash_is_one_way_digest() -> None:
    first = security.token_hash("opaque-refresh-token")
    second = security.token_hash("opaque-refresh-token")

    assert first == second
    assert len(first) == 64
    assert first != "opaque-refresh-token"
