from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.security import (
    bearer_scheme,
    create_access_token,
    get_current_user,
    hash_password,
    limiter,
    require_admin,
    revoke_token,
    verify_password,
)
from app.database import get_db
from app.models import Preference, User
from app.schemas import LoginCreate, TokenOut, UserCreate, UserOut

router = APIRouter()


@router.post("/register", response_model=TokenOut)
@limiter.limit("5/minute")
def register(request: Request, payload: UserCreate, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    # Never accept role from client registration payload (prevents privilege escalation)
    user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        role="agent",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    db.add(
        Preference(
            user_id=user.id,
            display_name=user.name,
            email=user.email,
        )
    )
    db.commit()

    return {
        "access_token": create_access_token(user.email, role=user.role),
        "token_type": "bearer",
        "user": user,
    }


@router.post("/login", response_model=TokenOut)
@limiter.limit("5/minute")
def login(request: Request, payload: LoginCreate, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "access_token": create_access_token(user.email, role=user.role),
        "token_type": "bearer",
        "user": user,
    }


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials is not None:
        revoke_token(credentials.credentials, user.id, db)
    return {"message": "Signed out successfully."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return db.query(User).order_by(User.id).all()
