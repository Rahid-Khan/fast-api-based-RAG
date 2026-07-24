from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import User
from app.security.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    is_first_user,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)


class UpdateProfileRequest(BaseModel):
    email: EmailStr


def _set_cookie(response: Response, token: str, request: Request = None):
    is_https = request and request.url.scheme == "https"
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=is_https,
        samesite="lax",
        max_age=settings.jwt_expire_hours * 3600,
    )


@router.post("/register")
@limiter.limit("5/minute")
def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # First user becomes admin
    role = "admin" if is_first_user(db) else "user"

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        auth_provider="local",
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, role=user.role)
    _set_cookie(response, token, request)

    return {
        "id": user.id,
        "email": user.email,
        "auth_provider": user.auth_provider,
        "role": user.role,
    }


@router.post("/login")
@limiter.limit("10/minute")
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not user.hashed_password:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account has been deactivated")

    token = create_access_token(user.id, role=user.role)
    _set_cookie(response, token, request)

    return {
        "id": user.id,
        "email": user.email,
        "auth_provider": user.auth_provider,
        "role": user.role,
    }


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("access_token")
    return {"message": "Logged out"}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "auth_provider": user.auth_provider,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else "",
    }


@router.put("/profile")
def update_profile(
    payload: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Check if email is taken by another user
    existing = db.query(User).filter(
        User.email == payload.email, User.id != user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already in use")

    user.email = payload.email
    db.commit()
    return {"email": user.email}


@router.put("/password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not user.hashed_password:
        raise HTTPException(status_code=400, detail="OAuth accounts cannot change password here")

    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Current password is incorrect")

    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated"}


# ── Google OAuth ─────────────────────────────────────────────────

@router.get("/login/google")
def google_login():
    import urllib.parse
    params = urllib.parse.urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
    })
    return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


@router.get("/callback/google")
def google_callback(
    code: str,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    import base64
    import json

    import httpx

    token_resp = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
        },
    )
    if token_resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Google OAuth token exchange failed")

    token_data = token_resp.json()
    id_token = token_data.get("id_token")

    try:
        payload_b64 = id_token.split(".")[1]
        payload_b64 += "=" * (4 - len(payload_b64) % 4)
        user_info = json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        raise HTTPException(status_code=400, detail="Failed to decode Google token")

    google_sub = user_info.get("sub")
    google_email = user_info.get("email")

    if not google_sub or not google_email:
        raise HTTPException(status_code=400, detail="Invalid Google token payload")

    user = db.query(User).filter(User.oauth_sub == google_sub, User.auth_provider == "google").first()
    if not user:
        user = db.query(User).filter(User.email == google_email).first()
        if user:
            user.auth_provider = "google"
            user.oauth_sub = google_sub
        else:
            role = "admin" if is_first_user(db) else "user"
            user = User(
                email=google_email,
                auth_provider="google",
                oauth_sub=google_sub,
                role=role,
            )
            db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, role=user.role)
    _set_cookie(response, token, request)

    return RedirectResponse("/dashboard")
