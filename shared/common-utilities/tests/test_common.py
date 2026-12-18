from decimal import Decimal
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from kim_common.errors import BusinessRuleError, UnauthorizedError
from kim_common.jwt_verify import JWKSVerifier
from kim_common.units import UnitDimension, convert_quantity, get_unit_dimension, normalize_unit


def test_unit_conversions_and_dimensions() -> None:
    assert normalize_unit("Kilograms") == "kg"
    assert normalize_unit("LITRES") == "l"
    assert get_unit_dimension("g") == UnitDimension.MASS
    assert convert_quantity(Decimal("2.5"), "kg", "g") == Decimal("2500")
    assert convert_quantity(500, "ml", "l") == Decimal("0.5")
    assert convert_quantity(12, "pieces", "pcs") == Decimal("12")

    with pytest.raises(BusinessRuleError):
        convert_quantity(1, "kg", "l")

    with pytest.raises(BusinessRuleError):
        convert_quantity(1, "pcs", "pkt")


def test_jwks_verifier_valid_expired_and_bad_sig() -> None:
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    verifier = JWKSVerifier(jwks_url="http://unused", public_key_pem=pub_pem)
    now = datetime.now(timezone.utc)
    uid = uuid.uuid4()

    valid_tok = jwt.encode(
        {
            "sub": str(uid),
            "email": "chef@kim.test",
            "iss": "kim-identity",
            "aud": "kim-platform",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
            "ver": 2,
        },
        priv_pem,
        algorithm="RS256",
    )
    principal = verifier.verify_user_token(valid_tok)
    assert principal.user_id == uid
    assert principal.authz_version == 2

    expired_tok = jwt.encode(
        {
            "sub": str(uid),
            "email": "chef@kim.test",
            "iss": "kim-identity",
            "aud": "kim-platform",
            "iat": int((now - timedelta(minutes=10)).timestamp()),
            "exp": int((now - timedelta(minutes=1)).timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
        },
        priv_pem,
        algorithm="RS256",
    )
    with pytest.raises(UnauthorizedError):
        verifier.verify_user_token(expired_tok)

    other_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_pem = other_priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    tampered_tok = jwt.encode(
        {
            "sub": str(uid),
            "iss": "kim-identity",
            "aud": "kim-platform",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
        },
        other_pem,
        algorithm="RS256",
    )
    with pytest.raises(UnauthorizedError):
        verifier.verify_user_token(tampered_tok)
