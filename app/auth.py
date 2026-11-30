# ==============================================================================
# MODULE: AUTHENTICATION & SECURITY UTILITIES
# ==============================================================================
# Manages password hashing, credential verification, and user session resolution.
# ==============================================================================

import bcrypt
from fastapi import Request, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User


# ------------------------------------------------------------------------------
# Task 1: Password Cryptography Functions
# ------------------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Hashes a plaintext password string using standard bcrypt."""
    pwd_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Validates a plaintext candidate password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


# ------------------------------------------------------------------------------
# Task 2: Session Identity Resolution Helpers
# ------------------------------------------------------------------------------
def get_current_user_optional(request: Request, db: Session = Depends(get_db)):
    """Extracts logged-in User instance from cookie session if present, else returns None."""
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()


def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Enforces active user authentication; raises HTTP 401 when unauthenticated."""
    user = get_current_user_optional(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to perform this action."
        )
    return user
