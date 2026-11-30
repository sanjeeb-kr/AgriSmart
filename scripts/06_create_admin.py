"""
scripts/06_create_admin.py
Creates an admin user (admin / admin12345) for AgriSmart /admin interface.
"""
import sys
from app.database import SessionLocal, engine, Base
from app.models import User
from app.auth import hash_password

def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        username = "admin"
        password = "admin12345"
        email = "admin@agrismart.org"
        
        user = db.query(User).filter(User.username == username).first()
        if not user:
            user = User(
                username=username,
                email=email,
                password_hash=hash_password(password),
                is_admin=True,
                state="Maharashtra",
                district="Pune",
                default_city="Pune"
            )
            db.add(user)
            db.commit()
            print(f"Created Admin user successfully: username='{username}', password='{password}'")
        else:
            user.is_admin = True
            user.password_hash = hash_password(password)
            db.commit()
            print(f"Admin user already existed. Reset is_admin=True and updated password.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
