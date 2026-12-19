import hashlib
import hmac
import os
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database import get_db
from app.models import RevokedToken, User

try:
    from argon2 import PasswordHasher as _Argon2Hasher
    from argon2.exceptions import VerifyMismatchError as _Argon2Mismatch

    _argon2 = _Argon2Hasher()
    _HAS_ARGON2 = True
except ImportError:
    _argon2 = None
    _Argon2Mismatch = Exception
    _HAS_ARGON2 = False

try:
    import bcrypt as _bcrypt

    _HAS_BCRYPT = True
except ImportError:
    _bcrypt = None
    _HAS_BCRYPT = False

try:
    import jwt as _pyjwt
    from jwt import PyJWTError as _JWTDecodeError

    _USE_PYJWT = True
except ImportError:
    from jose import JWTError as _JWTDecodeError
    from jose import jwt as _jose_jwt

    _USE_PYJWT = False

try:
    from slowapi import Limiter as _SlowLimiter
    from slowapi.util import get_remote_address as _slow_remote_address

    limiter = _SlowLimiter(key_func=_slow_remote_address)
    HAS_SLOWAPI = True
except ImportError:
    HAS_SLOWAPI = False

    class _FallbackLimiter:
        """In-memory sliding-window rate limiter per client IP."""

        def __init__(self) -> None:
            self._hits: dict[str, list[float]] = defaultdict(list)
            self._lock = threading.Lock()

        def reset(self) -> None:
            with self._lock:
                self._hits.clear()

        def limit(self, rule: str):
            count_str, period_str = rule.split("/")
            max_calls = int(count_str)
            window = 60.0 if "min" in period_str else 1.0

            def decorator(func):
                import functools

                @functools.wraps(func)
                def wrapper(*args, **kwargs):
                    request: Request | None = kwargs.get("request")
                    ip = request.client.host if request and request.client else "local"
                    key = f"{func.__name__}:{ip}"
                    now = time.monotonic()
                    with self._lock:
                        recent = [t for t in self._hits[key] if now - t < window]
                        if len(recent) >= max_calls:
                            raise HTTPException(
                                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                                detail="Too many authentication attempts. Please try again later.",
                            )
                        recent.append(now)
                        self._hits[key] = recent
                    return func(*args, **kwargs)

                return wrapper

            return decorator

    limiter = _FallbackLimiter()

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash password with Argon2id (preferred), falling back to bcrypt or PBKDF2."""
    if _HAS_ARGON2:
        return _argon2.hash(password)
    if _HAS_BCRYPT:
        return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verify password against Argon2, bcrypt, or PBKDF2 hashes."""
    try:
        if password_hash.startswith("$argon2") and _HAS_ARGON2:
            return bool(_argon2.verify(password_hash, password))
        if password_hash.startswith("$2") and _HAS_BCRYPT:
            return _bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
        if password_hash.startswith("pbkdf2_sha256$"):
            _, salt, expected = password_hash.split("$", 2)
            actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
            return hmac.compare_digest(actual, expected)
        return False
    except (_Argon2Mismatch, Exception):
        return False


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        if _USE_PYJWT:
            return _pyjwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return _jose_jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except _JWTDecodeError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        )


def create_access_token(subject: str, role: str = "agent", expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    exp = datetime.now(timezone.utc) + (
        expires_delta if expires_delta is not None else timedelta(minutes=settings.jwt_expire_minutes)
    )
    payload = {
        "sub": subject,
        "role": role,
        "jti": uuid.uuid4().hex,
        "exp": exp,
    }
    if _USE_PYJWT:
        return _pyjwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return _jose_jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def revoke_token(token: str, user_id: int, db: Session) -> None:
    payload = decode_access_token(token)
    jti = payload.get("jti")
    if not jti:
        return
    if db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        return
    exp_ts = payload.get("exp")
    expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if isinstance(exp_ts, (int, float)) else None
    db.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))
    db.commit()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(credentials.credentials)
    email = payload.get("sub")
    jti = payload.get("jti")

    if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    user = (
        db.query(User)
        .filter(User.email == email, User.is_active == True)  # noqa: E712
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user


def require_roles(*allowed_roles: str):
    """Enforce backend role-based authorization."""

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this operation",
            )
        return user

    return _dependency


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required",
        )
    return user


def ensure_record_access(owner_user_id: int | None, user: User) -> None:
    """Enforce backend record ownership. Admins and supervisors may inspect team records;
    standard users/agents cannot access records owned by another user."""
    if user.role in ("admin", "supervisor"):
        return
    if owner_user_id is not None and owner_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this record",
        )
