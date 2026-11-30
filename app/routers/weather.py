# ==============================================================================
# MODULE: WEATHER MONITORING & FORECAST ROUTER
# ==============================================================================
# Fetches live ambient conditions, 5-day forecasts, and agricultural weather alerts.
# ==============================================================================

from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.auth import get_current_user_optional
from app.services.weather_service import get_weather_data

router = APIRouter(prefix="/weather", tags=["weather"])


# ------------------------------------------------------------------------------
# Task 1: Weather Forecast HTML View
# ------------------------------------------------------------------------------
@router.get("", response_class=HTMLResponse)
def weather_page(
    request: Request,
    city: str = Query(None),
    state: str = Query(None),
    district: str = Query(None),
    db: Session = Depends(get_db)
):
    """Renders real-time weather indicators and 5-day forecast cards."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    search_location = city or district or user.district or user.default_city or "Pune"
    search_state = state or user.state or "Maharashtra"
    
    weather_info = get_weather_data(search_location, search_state)
    
    return request.app.state.templates.TemplateResponse(
        "weather/index.html",
        {
            "request": request,
            "user": user,
            "weather": weather_info,
            "selected_city": search_location,
            "selected_state": search_state
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Weather Data JSON API Endpoint
# ------------------------------------------------------------------------------
@router.get("/api")
def weather_api(
    city: str = Query(None),
    district: str = Query(None),
    state: str = Query(None)
):
    """Returns weather metrics payload for frontend components."""
    search_location = city or district or "Pune"
    return get_weather_data(search_location, state)
