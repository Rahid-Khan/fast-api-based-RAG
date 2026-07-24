from contextlib import asynccontextmanager

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jose import JWTError
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db, init_db
from app.db.models import User

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="RAG Web UI",
    description="Multi-user RAG platform with per-KB isolation and multi-provider LLM support.",
    version="2.0.0",
    lifespan=lifespan,
)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return RedirectResponse("/auth/login")

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


# ── Auth dependency for page routes (redirect to login) ──────────

def require_auth(
    request: Request,
    access_token: str | None = Cookie(None),
    db: Session = Depends(get_db),
) -> User:
    """Check auth cookie; redirect to /auth/login if missing/invalid."""
    if not access_token:
        raise HTTPException(status_code=307, headers={"Location": "/auth/login"})
    try:
        from jose import jwt
        payload = jwt.decode(access_token, settings.jwt_secret, algorithms=["HS256"])
        user_id = int(payload["sub"])
    except JWTError:
        raise HTTPException(status_code=307, headers={"Location": "/auth/login"})
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=307, headers={"Location": "/auth/login"})
    return user


# ── Auth router (public) ────────────────────────────────────────
from app.routers.auth import router as auth_router
app.include_router(auth_router)


# ── Page routes (protected — redirect if not logged in) ─────────

@app.get("/", response_class=HTMLResponse)
async def root():
    return RedirectResponse("/dashboard")


@app.get("/auth/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/auth/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/knowledge/{kb_id}", response_class=HTMLResponse)
async def kb_detail_page(request: Request, kb_id: int, user: User = Depends(require_auth)):
    return templates.TemplateResponse("kb_detail.html", {"request": request, "kb_id": kb_id})


@app.get("/chat/{kb_id}", response_class=HTMLResponse)
async def chat_page(request: Request, kb_id: int, user: User = Depends(require_auth)):
    return templates.TemplateResponse("chat.html", {"request": request, "kb_id": kb_id})


@app.get("/api-keys", response_class=HTMLResponse)
async def api_keys_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("api_keys.html", {"request": request})


@app.get("/settings/providers", response_class=HTMLResponse)
async def settings_providers_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("settings_providers.html", {"request": request})


@app.get("/settings/account", response_class=HTMLResponse)
async def settings_account_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("settings_account.html", {"request": request})


@app.get("/admin/users", response_class=HTMLResponse)
async def admin_users_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("admin_users.html", {"request": request})


@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request, user: User = Depends(require_auth)):
    return templates.TemplateResponse("analytics.html", {"request": request})


# ── API routers ─────────────────────────────────────────────────
from app.routers.kb import router as kb_router
from app.routers.documents import router as docs_router
from app.routers.chat import router as chat_router
from app.routers.api_keys import router as keys_router
from app.routers.provider_keys import router as pk_router
from app.routers.admin import router as admin_router
from app.routers.analytics import router as analytics_router

app.include_router(kb_router)
app.include_router(docs_router)
app.include_router(chat_router)
app.include_router(keys_router)
app.include_router(pk_router)
app.include_router(admin_router)
app.include_router(analytics_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
