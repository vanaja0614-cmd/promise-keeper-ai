import os
import secrets
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from database import get_db
import models

_INSECURE_JWT_DEFAULTS = {
    "",
    "change-this-local-development-secret",
    "replace-with-a-long-random-cryptographic-secret",
}
_ENV = os.getenv("ENV", "development").strip().lower()
JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if JWT_SECRET in _INSECURE_JWT_DEFAULTS:
    if _ENV == "production":
        raise RuntimeError("JWT_SECRET must be set to a strong non-placeholder secret in production.")
    JWT_SECRET = secrets.token_urlsafe(32)  # Ephemeral development-only secret.
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
security = HTTPBearer(auto_error=False)

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except Exception:
        return False

def create_access_token(subject: str) -> str:
    payload={"sub":subject,"exp":datetime.now(timezone.utc)+timedelta(minutes=JWT_EXPIRE_MINUTES)}
    return jwt.encode(payload,JWT_SECRET,algorithm=JWT_ALGORITHM)

def get_current_user(credentials: HTTPAuthorizationCredentials|None=Depends(security), db: Session=Depends(get_db)):
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Authentication required")
    try:
        payload=jwt.decode(credentials.credentials,JWT_SECRET,algorithms=[JWT_ALGORITHM])
        email=payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Invalid or expired access token")
    user=db.query(models.User).filter(models.User.email==email,models.User.is_active==True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="User not found")
    return user

def require_admin(user=Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="Administrator role required")
    return user
