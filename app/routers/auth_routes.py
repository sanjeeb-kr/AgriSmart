# ==============================================================================
# MODULE: AUTHENTICATION & REGISTRATION ROUTER
# ==============================================================================
# Handles user registration, credentials check, session creation, and signout.
# ==============================================================================

from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.auth import hash_password, verify_password, get_current_user_optional

router = APIRouter(tags=["auth"])


# ------------------------------------------------------------------------------
# Task 1: User Login (GET Page & POST Handler)
# ------------------------------------------------------------------------------
@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    """Renders the login view or redirects already authenticated farmers to dashboard."""
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return request.app.state.templates.TemplateResponse("auth/login.html", {"request": request, "error": None})


@router.post("/login")
def login_post(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """Authenticates username and password against database hash and creates session."""
    username = username.strip()
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        return request.app.state.templates.TemplateResponse(
            "auth/login.html",
            {"request": request, "error": "Invalid username or password.", "username": username},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    # Store authenticated credentials in session cookie
    request.session["user_id"] = user.id
    request.session["username"] = user.username
    request.session["is_admin"] = user.is_admin
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 2: User Registration (GET Page & POST Handler)
# ------------------------------------------------------------------------------
@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, db: Session = Depends(get_db)):
    """Renders account creation form."""
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return request.app.state.templates.TemplateResponse("auth/register.html", {"request": request, "error": None})


@router.post("/register")
def register_post(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    state: str = Form(""),
    district: str = Form(""),
    default_city: str = Form(""),
    db: Session = Depends(get_db)
):
    """Validates registration input, hashes password, and persists new farmer account."""
    username = username.strip()
    email = email.strip().lower()
    
    if len(username) < 3:
        return request.app.state.templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Username must be at least 3 characters long.", "username": username, "email": email},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    if len(password) < 6:
        return request.app.state.templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Password must be at least 6 characters long.", "username": username, "email": email},
            status_code=status.HTTP_400_BAD_REQUEST
        )
        
    existing_user = db.query(User).filter((User.username == username) | (User.email == email)).first()
    if existing_user:
        return request.app.state.templates.TemplateResponse(
            "auth/register.html",
            {"request": request, "error": "Username or email is already registered.", "username": username, "email": email},
            status_code=status.HTTP_400_BAD_REQUEST
        )
        
    new_user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        is_admin=False,
        state=state.strip() or None,
        district=district.strip() or None,
        default_city=default_city.strip() or None
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    request.session["user_id"] = new_user.id
    request.session["username"] = new_user.username
    request.session["is_admin"] = new_user.is_admin
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 3: User Logout Action
# ------------------------------------------------------------------------------
@router.get("/logout")
def logout(request: Request):
    """Clears active farmer session cookie and redirects to login."""
    request.session.clear()
    return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
