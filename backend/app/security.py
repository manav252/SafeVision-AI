from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import get_settings

def _bcrypt_input(password: str) -> bytes:
    # bcrypt only reads the first 72 bytes. passlib, used before, cut longer passwords
    # there silently; bcrypt 5 raises instead, so cut them the same way to keep
    # existing hashes valid.
    return password.encode("utf-8")[:72]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(_bcrypt_input(plain_password), hashed_password.encode("utf-8"))
    except ValueError:  # not a bcrypt hash
        return False


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bcrypt_input(password), bcrypt.gensalt()).decode("ascii")


def create_access_token(subject: str, role: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": subject, "role": role, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    except jwt.InvalidTokenError as exc:  # bad signature, expired, malformed
        raise ValueError("Invalid token") from exc

