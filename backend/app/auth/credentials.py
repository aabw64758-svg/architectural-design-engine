from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


password_hasher = PasswordHasher()


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    return password_hasher.hash(token_urlsafe(32))


def verify_password(encoded: str, password: str) -> bool:
    try:
        return password_hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def digest_token(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()
