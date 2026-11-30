# ==============================================================================
# MODULE: ADVISORY & BEST PRACTICES ROUTER
# ==============================================================================
# Serves crop calendars, crop rotation recommendations, and land preparation guides.
# ==============================================================================

from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import CropCalendar, RotationRule, LandPrepGuide
from app.auth import get_current_user_optional

router = APIRouter(tags=["advisory"])


# ------------------------------------------------------------------------------
# Task 1: Crop Sowing & Harvesting Calendar Page
# ------------------------------------------------------------------------------
@router.get("/calendar", response_class=HTMLResponse)
def calendar_page(
    request: Request,
    region: str = Query("All"),
    db: Session = Depends(get_db)
):
    """Renders the agricultural crop calendar filtered by climatic region."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    query = db.query(CropCalendar)
    if region and region != "All":
        query = query.filter(CropCalendar.region == region)
    items = query.order_by(CropCalendar.crop).all()
    
    regions = ["All", "North", "South", "East", "West", "Central"]
    return request.app.state.templates.TemplateResponse(
        "calendar/index.html",
        {
            "request": request,
            "user": user,
            "calendar_items": items,
            "selected_region": region,
            "regions": regions
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Crop Rotation Sequencing Advisor Page
# ------------------------------------------------------------------------------
@router.get("/rotation", response_class=HTMLResponse)
def rotation_page(
    request: Request,
    crop: str = Query(""),
    db: Session = Depends(get_db)
):
    """Renders crop rotation sequences that preserve soil fertility."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    all_rules = db.query(RotationRule).order_by(RotationRule.crop).all()
    selected_rule = None
    if crop:
        selected_rule = db.query(RotationRule).filter(RotationRule.crop.ilike(f"%{crop.strip()}%")).first()
    elif all_rules:
        selected_rule = all_rules[0]
        
    return request.app.state.templates.TemplateResponse(
        "rotation/index.html",
        {
            "request": request,
            "user": user,
            "all_rules": all_rules,
            "selected_rule": selected_rule
        }
    )


# ------------------------------------------------------------------------------
# Task 3: Land Preparation Step-by-Step Guide Page
# ------------------------------------------------------------------------------
@router.get("/land-prep", response_class=HTMLResponse)
def land_prep_page(
    request: Request,
    soil_type: str = Query("Black"),
    crop: str = Query("Cotton"),
    db: Session = Depends(get_db)
):
    """Renders plowing depth, tillage type, and step-by-step soil preparation guidelines."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    guide = db.query(LandPrepGuide).filter(
        LandPrepGuide.soil_type.ilike(soil_type.strip()),
        LandPrepGuide.crop.ilike(crop.strip())
    ).first()
    
    all_soils = [s[0] for s in db.query(LandPrepGuide.soil_type).distinct().all()]
    all_crops = [c[0] for c in db.query(LandPrepGuide.crop).distinct().all()]
    
    steps_list = []
    if guide and guide.steps:
        steps_list = [s.strip() for s in guide.steps.split("\n") if s.strip()]
        
    return request.app.state.templates.TemplateResponse(
        "advisory/land_prep.html",
        {
            "request": request,
            "user": user,
            "guide": guide,
            "steps_list": steps_list,
            "selected_soil": soil_type,
            "selected_crop": crop,
            "all_soils": sorted(all_soils) or ["Black", "Alluvial", "Clay", "Loamy", "Sandy", "Red"],
            "all_crops": sorted(all_crops) or ["Cotton", "Wheat", "Rice", "Maize", "Groundnut", "Mustard"]
        }
    )
