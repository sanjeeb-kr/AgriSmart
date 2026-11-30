# ==============================================================================
# MODULE: SQLADMIN INTERFACE SETUP & VIEW REGISTRATION
# ==============================================================================
# Configures admin dashboard, session authentication backend, and CRUD model views.
# ==============================================================================

from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from app.config import settings
from app.models import Scheme, CropCalendar, RotationRule, LandPrepGuide, User
from app.auth import verify_password
from app.database import SessionLocal


# ------------------------------------------------------------------------------
# Task 1: Admin Authentication Backend Definition
# ------------------------------------------------------------------------------
class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
        
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == username, User.is_admin == True).first()
            if user and verify_password(password, user.password_hash):
                request.session.update({"admin_user": username, "user_id": user.id})
                return True
            return False
        finally:
            db.close()

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        user_id = request.session.get("user_id")
        if not user_id:
            return False
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id, User.is_admin == True).first()
            return bool(user)
        finally:
            db.close()


# ------------------------------------------------------------------------------
# Task 2: Model Admin Views Configuration
# ------------------------------------------------------------------------------
class SchemeAdmin(ModelView, model=Scheme):
    column_list = [Scheme.id, Scheme.name, Scheme.category, Scheme.applicable_states, Scheme.is_active]
    column_searchable_list = [Scheme.name, Scheme.category]
    column_sortable_list = [Scheme.id, Scheme.name, Scheme.category]
    can_create = True
    can_edit = True
    can_delete = True


class CropCalendarAdmin(ModelView, model=CropCalendar):
    column_list = [CropCalendar.id, CropCalendar.crop, CropCalendar.region, CropCalendar.season, CropCalendar.duration_days]
    column_searchable_list = [CropCalendar.crop, CropCalendar.region, CropCalendar.season]
    column_sortable_list = [CropCalendar.id, CropCalendar.crop, CropCalendar.region]
    can_create = True
    can_edit = True
    can_delete = True


class RotationRuleAdmin(ModelView, model=RotationRule):
    column_list = [RotationRule.id, RotationRule.crop, RotationRule.next_crops]
    column_searchable_list = [RotationRule.crop]
    column_sortable_list = [RotationRule.id, RotationRule.crop]
    can_create = True
    can_edit = True
    can_delete = True


class LandPrepGuideAdmin(ModelView, model=LandPrepGuide):
    column_list = [LandPrepGuide.id, LandPrepGuide.soil_type, LandPrepGuide.crop]
    column_searchable_list = [LandPrepGuide.soil_type, LandPrepGuide.crop]
    column_sortable_list = [LandPrepGuide.id, LandPrepGuide.soil_type, LandPrepGuide.crop]
    can_create = True
    can_edit = True
    can_delete = True


# ------------------------------------------------------------------------------
# Task 3: Admin Engine Mounting Hook
# ------------------------------------------------------------------------------
def setup_admin(app, engine):
    """Mounts the interactive SQLAdmin dashboard onto the FastAPI application."""
    authentication_backend = AdminAuth(secret_key=settings.SECRET_KEY)
    admin = Admin(app, engine, authentication_backend=authentication_backend, title="AgriSmart Admin")
    admin.add_view(SchemeAdmin)
    admin.add_view(CropCalendarAdmin)
    admin.add_view(RotationRuleAdmin)
    admin.add_view(LandPrepGuideAdmin)
    return admin
