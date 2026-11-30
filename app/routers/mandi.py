# ==============================================================================
# MODULE: MANDI PRICE FORECASTING ROUTER
# ==============================================================================
# Serves mandi page, cascading location selectors, and 7-day forecast API.
# ==============================================================================

from typing import Optional
from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MandiState, MandiDistrict, MandiMarket, Land
from app.auth import get_current_user_optional
from app.services.mandi_predict import predict_price_forecast, get_latest_price
from scripts.mandi_sync_recent import sync_recent_mandi_data

router = APIRouter(tags=["mandi"])


# ------------------------------------------------------------------------------
# Task 1: Mandi Price Predictor HTML Page
# ------------------------------------------------------------------------------
@router.get("/mandi", response_class=HTMLResponse)
def mandi_page(request: Request, db: Session = Depends(get_db)):
    """Renders the interactive Mandi Price Prediction interface."""
    user = get_current_user_optional(request, db)
    
    # Retrieve user's first registered plot for one-click location prefill
    user_land = None
    if user:
        user_land = db.query(Land).filter(Land.user_id == user.id).first()

    return request.app.state.templates.TemplateResponse(
        "mandi/index.html",
        {
            "request": request,
            "user": user,
            "user_land": user_land
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Cascading Locations & Top Crops Options Provider
# ------------------------------------------------------------------------------
@router.get("/api/mandi/locations")
def get_mandi_locations(
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Provides cascading options for State, District, Mandi, and supported crops."""
    # Retrieve all 36 States & UTs
    states = [s.name for s in db.query(MandiState).order_by(MandiState.name).all()]

    # Retrieve districts of chosen state
    districts = []
    state_obj = None
    if state and state.lower() != "all states":
        state_obj = db.query(MandiState).filter(MandiState.name.ilike(state.strip())).first()
        if state_obj:
            d_objs = db.query(MandiDistrict).filter(MandiDistrict.state_id == state_obj.id).order_by(MandiDistrict.name).all()
            districts = [d.name for d in d_objs]

    # Retrieve markets of chosen district
    markets = []
    if state and district and district.lower() != "all districts":
        if state_obj:
            d_obj = db.query(MandiDistrict).filter(
                MandiDistrict.state_id == state_obj.id,
                MandiDistrict.name.ilike(district.strip())
            ).first()
        else:
            d_obj = db.query(MandiDistrict).filter(MandiDistrict.name.ilike(district.strip())).first()
        if d_obj:
            m_objs = db.query(MandiMarket).filter(MandiMarket.district_id == d_obj.id).order_by(MandiMarket.name).all()
            markets = [m.name for m in m_objs]

    # Canonical Top 30 crops supported by the ML models
    from ml.mandi_crops import TOP_30_CROPS
    commodities = TOP_30_CROPS

    return {
        "states": states,
        "districts": districts,
        "markets": markets,
        "commodities": commodities
    }


# ------------------------------------------------------------------------------
# Task 3: Mandi Price Forecast Inference API
# ------------------------------------------------------------------------------
@router.get("/api/mandi/predict")
def api_mandi_predict(
    commodity: str = Query(...),
    state: Optional[str] = Query(""),
    district: Optional[str] = Query(""),
    market: Optional[str] = Query(""),
    db: Session = Depends(get_db)
):
    """Returns Card A (Current Price), Card B (7-Day Forecast), and Card C (History Chart)."""
    # Check if price exists; trigger live on-demand fetch if missing or old
    latest_check = get_latest_price(commodity=commodity, state=state, district=district, market=market, db=db)
    if not latest_check or latest_check.get("is_old"):
        try:
            sync_recent_mandi_data(commodity=commodity, state=state, district=district, market=market, db=db)
        except Exception:
            pass

    # Compute 7-horizon forecast
    result = predict_price_forecast(
        commodity=commodity,
        state=state,
        district=district,
        market=market,
        db=db
    )
    return result
