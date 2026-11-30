# ==============================================================================
# MODULE: FARM LAND PLOT MANAGEMENT ROUTER
# ==============================================================================
# Provides endpoints to view, create, delete, and list farmer land parcels.
# ==============================================================================

from fastapi import APIRouter, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Land
from app.auth import get_current_user_optional

router = APIRouter(prefix="/land", tags=["land"])


# ------------------------------------------------------------------------------
# Task 1: Farmer Land Plots Overview Page
# ------------------------------------------------------------------------------
@router.get("", response_class=HTMLResponse)
def land_list_page(request: Request, db: Session = Depends(get_db)):
    """Renders registered land parcels and cumulative farm acreage."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    lands = db.query(Land).filter(Land.user_id == user.id).order_by(Land.created_at.desc()).all()
    total_acres = sum(l.area_acres for l in lands)
    
    return request.app.state.templates.TemplateResponse(
        "land/index.html",
        {
            "request": request,
            "user": user,
            "lands": lands,
            "total_acres": round(total_acres, 2)
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Create New Land Parcel
# ------------------------------------------------------------------------------
@router.post("/create")
def land_create(
    request: Request,
    name: str = Form(...),
    state: str = Form(...),
    district: str = Form(...),
    area_acres: float = Form(...),
    soil_type: str = Form(...),
    current_crop: str = Form(""),
    db: Session = Depends(get_db)
):
    """Adds a new farm plot with soil characteristics to the user profile."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    new_land = Land(
        user_id=user.id,
        name=name.strip(),
        state=state.strip(),
        district=district.strip(),
        area_acres=float(area_acres),
        soil_type=soil_type.strip(),
        current_crop=current_crop.strip() or None
    )
    db.add(new_land)
    db.commit()
    return RedirectResponse(url="/land", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 3: Delete Existing Land Parcel
# ------------------------------------------------------------------------------
@router.post("/delete/{land_id}")
def land_delete(land_id: int, request: Request, db: Session = Depends(get_db)):
    """Removes a land parcel owned by the authenticated farmer."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    land = db.query(Land).filter(Land.id == land_id, Land.user_id == user.id).first()
    if land:
        db.delete(land)
        db.commit()
    return RedirectResponse(url="/land", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 4: JSON API Endpoint to Retrieve Current User Lands
# ------------------------------------------------------------------------------
@router.get("/api/user-lands")
def get_user_lands_api(request: Request, db: Session = Depends(get_db)):
    """Returns serialized list of land plots owned by the authenticated user."""
    user = get_current_user_optional(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    lands = db.query(Land).filter(Land.user_id == user.id).all()
    return [
        {
            "id": l.id,
            "name": l.name,
            "state": l.state,
            "district": l.district,
            "area_acres": l.area_acres,
            "soil_type": l.soil_type,
            "current_crop": l.current_crop or ""
        }
        for l in lands
    ]
