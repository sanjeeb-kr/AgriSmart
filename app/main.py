# ==============================================================================
# MODULE: APPLICATION ENTRYPOINT & LIFESPAN HOOKS
# ==============================================================================
# Mounts routers, static assets, templates, and exception handlers.
# ==============================================================================

import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import engine, Base
from app.routers import (
    pages_public,
    auth_routes,
    land,
    weather,
    advisory,
    predictions,
    schemes,
    mandi,
    finance,
    locations
)

# ------------------------------------------------------------------------------
# Task 1: Application Logging Setup
# ------------------------------------------------------------------------------
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/app.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("agrismart")


# ------------------------------------------------------------------------------
# Task 2: Application Lifespan Events (Startup & Shutdown)
# ------------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes database schema verification on startup."""
    Base.metadata.create_all(bind=engine)
    logger.info("AgriSmart startup: PostgreSQL schema verified.")
    yield
    logger.info("AgriSmart shutdown.")


# ------------------------------------------------------------------------------
# Task 3: FastAPI Application Instance Definition
# ------------------------------------------------------------------------------
app = FastAPI(
    title="AgriSmart - AI-ML Smart Farming Platform",
    description="Precision farming, crop & fertilizer recommendation, yield & mandi price forecasting",
    version="1.0.0",
    lifespan=lifespan
)

# Cookie session middleware for signed state preservation
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    same_site="lax",
    https_only=not settings.DEBUG,
    max_age=86400 * 7
)

# Static files and Jinja2 template rendering setup
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")
templates.env.globals["zip"] = zip
app.state.templates = templates


# ------------------------------------------------------------------------------
# Task 4: API & Public HTML Routers Registration
# ------------------------------------------------------------------------------
app.include_router(pages_public.router)
app.include_router(auth_routes.router)
app.include_router(land.router)
app.include_router(weather.router)
app.include_router(advisory.router)
app.include_router(predictions.router)
app.include_router(schemes.router)
app.include_router(mandi.router)
app.include_router(finance.router)
app.include_router(locations.router)

# Optional SQLAdmin dashboard mounting
try:
    from app.admin import setup_admin
    setup_admin(app, engine)
    logger.info("SQLAdmin registered at /admin")
except Exception as e:
    logger.warning(f"SQLAdmin registration deferred: {e}")


# ------------------------------------------------------------------------------
# Task 5: Global Exception Handlers
# ------------------------------------------------------------------------------
@app.exception_handler(StarletteHTTPException)
def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Renders user-friendly HTML error pages for standard HTTP status codes."""
    if exc.status_code == 404:
        return templates.TemplateResponse(
            "404.html",
            {"request": request, "user": request.session.get("user")},
            status_code=404
        )
    return templates.TemplateResponse(
        "500.html",
        {"request": request, "error_detail": exc.detail},
        status_code=exc.status_code
    )


@app.exception_handler(Exception)
def global_exception_handler(request: Request, exc: Exception):
    """Catches unhandled server exceptions and returns standard 500 error page."""
    logger.exception(f"Unhandled exception encountered: {exc}")
    return templates.TemplateResponse(
        "500.html",
        {"request": request, "error_detail": "An internal server error occurred."},
        status_code=500
    )
