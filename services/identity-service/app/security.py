import base64
import hashlib
import hmac
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.config import IdentitySettings

_password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def generate_opaque_token(nbytes: int = 48) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_service_secret(provided: str, expected: str) -> bool:
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def _int_to_base64url(value: int) -> str:
    byte_length = (value.bit_length() + 7) // 8
    raw = value.to_bytes(byte_length, byteorder="big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class RS256KeyManager:
    """Manages RS256 signing and JWKS public key export for Identity Service only."""

    def __init__(self, settings: IdentitySettings) -> None:
        self.settings = settings
        self.kid = settings.jwt_key_id
        self._private_pem, self._public_pem = self._load_or_create_keys()
        self._public_key = serialization.load_pem_public_key(self._public_pem.encode("utf-8"))

    def _load_or_create_keys(self) -> tuple[str, str]:
        if self.settings.jwt_private_key_pem:
            priv_pem = self.settings.jwt_private_key_pem.replace("\\n", "\n")
            priv_obj = serialization.load_pem_private_key(priv_pem.encode("utf-8"), password=None)
            pub_pem = priv_obj.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode("utf-8")
            return priv_pem, pub_pem

        keys_path = Path(self.settings.keys_dir)
        priv_file = keys_path / "jwt_private.pem"
        pub_file = keys_path / "jwt_public.pem"

        if priv_file.exists() and pub_file.exists():
            return priv_file.read_text(encoding="utf-8"), pub_file.read_text(encoding="utf-8")

        keys_path.mkdir(parents=True, exist_ok=True)
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        priv_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("utf-8")
        pub_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
        priv_file.write_text(priv_pem, encoding="utf-8")
        pub_file.write_text(pub_pem, encoding="utf-8")
        return priv_pem, pub_pem

    @property
    def public_pem(self) -> str:
        return self._public_pem

    def jwks_dict(self) -> dict[str, Any]:
        numbers = self._public_key.public_numbers()  # type: ignore[union-attr]
        return {
            "keys": [
                {
                    "kty": "RSA",
                    "use": "sig",
                    "alg": "RS256",
                    "kid": self.kid,
                    "n": _int_to_base64url(numbers.n),
                    "e": _int_to_base64url(numbers.e),
                }
            ]
        }

    def create_access_token(
        self,
        *,
        user_id: uuid.UUID,
        email: str,
        authz_version: int,
        active_tenant_id: uuid.UUID | None = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        exp = now + timedelta(minutes=self.settings.access_token_expire_minutes)
        payload: dict[str, Any] = {
            "sub": str(user_id),
            "email": email,
            "iss": self.settings.jwt_issuer,
            "aud": self.settings.jwt_audience,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
            "ver": authz_version,
        }
        if active_tenant_id:
            payload["tenant_id"] = str(active_tenant_id)
        return jwt.encode(
            payload,
            self._private_pem,
            algorithm="RS256",
            headers={"kid": self.kid},
        )

    def create_service_token(self, *, service_name: str, target_audience: str = "kim-internal") -> tuple[str, int]:
        now = datetime.now(timezone.utc)
        ttl_seconds = self.settings.service_token_expire_minutes * 60
        exp = now + timedelta(seconds=ttl_seconds)
        payload = {
            "sub": service_name,
            "iss": self.settings.jwt_issuer,
            "aud": target_audience,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "service",
        }
        token = jwt.encode(
            payload,
            self._private_pem,
            algorithm="RS256",
            headers={"kid": self.kid},
        )
        return token, ttl_seconds


class SlidingWindowRateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_attempts:
                return False
            q.append(now)
            return True

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)
