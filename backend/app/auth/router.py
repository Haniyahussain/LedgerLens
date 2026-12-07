import os
from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from jose import JWTError
from fastapi import Cookie

from app.database import get_db
from app.models import User
from app.auth.schemas import (
    RegisterRequest, LoginRequest, RefreshRequest,
    TokenResponse, UserResponse
)
from app.auth.utils import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    decode_token
)

router = APIRouter(prefix="/auth", tags=["auth"])

# HTTPS-only refresh cookie — "true" when deployed; keep "false" for http://localhost
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    # check if email already exists
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # create new user
    user = User(
        email         = payload.email,
        username      = payload.username,
        password_hash = hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    response: Response,              # ← add this
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token  = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    # set refresh token as httpOnly cookie — JS cannot access this
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,       # JS cannot read this
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,   # 7 days
    )

    # only return access token in body
    return TokenResponse(access_token=access_token, refresh_token="")


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    response: Response,
    refresh_token: str = Cookie(default=None),  # read from cookie
    db: Session = Depends(get_db)
):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token"
        )
    try:
        token_data = decode_token(refresh_token)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token"
        )

    if token_data.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )

    user_id = token_data.get("sub")
    user    = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    new_access  = create_access_token(user.id)
    new_refresh = create_refresh_token(user.id)

    response.set_cookie(
        key="refresh_token",
        value=new_refresh,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )

    return TokenResponse(access_token=new_access, refresh_token="")


@router.post("/logout")
def logout():
    # with JWT, logout is handled on frontend by deleting tokens
    # Redis blacklisting can be added later
    return {"message": "Logged out successfully"}