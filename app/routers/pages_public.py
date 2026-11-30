# ==============================================================================
# MODULE: PUBLIC & MAIN DASHBOARD PAGES ROUTER
# ==============================================================================
# Serves landing page and authenticated farmer executive dashboard.
# ==============================================================================

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models import Land, Transaction, Scheme
from app.auth import get_current_user_optional
from app.services.mandi_predict import get_latest_price

router = APIRouter(tags=["public"])


# ------------------------------------------------------------------------------
# Task 1: Landing Page
# ------------------------------------------------------------------------------
@router.get("/", response_class=HTMLResponse)
def home_page(request: Request, db: Session = Depends(get_db)):
    """Renders the public landing homepage with feature overviews."""
    user = get_current_user_optional(request, db)
    return request.app.state.templates.TemplateResponse(
        "home.html",
        {"request": request, "user": user}
    )


# ------------------------------------------------------------------------------
# Task 2: Farmer Personalized Dashboard
# ------------------------------------------------------------------------------
@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, db: Session = Depends(get_db)):
    """Renders farmer summary including land, profit, live weather, and top mandi rates."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    # 1. Aggregate land holdings
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    total_land_acres = sum(l.area_acres for l in user_lands)
    n_parcels = len(user_lands)
    
    # 2. Financial totals
    incomes = db.query(func.coalesce(func.sum(Transaction.amount), 0.0)).filter(
        Transaction.user_id == user.id, Transaction.type == "Income"
    ).scalar()
    expenses = db.query(func.coalesce(func.sum(Transaction.amount), 0.0)).filter(
        Transaction.user_id == user.id, Transaction.type == "Expense"
    ).scalar()
    net_profit = float(incomes) - float(expenses)
    
    # 3. Retrieve latest regional mandi prices for top staples
    top_commodities = ["Tomato", "Onion", "Potato", "Wheat", "Paddy (Dhan) (Common)"]
    top_mandi_prices = []
    latest_date_str = None
    for comm in top_commodities:
        p_info = get_latest_price(commodity=comm, state=user.state or "", district=user.district or "", db=db)
        if not p_info and user.state:
            # Fallback to national price if state has no recent trade for this commodity
            p_info = get_latest_price(commodity=comm, state="", district="", db=db)
        if p_info:
            top_mandi_prices.append({
                "commodity": comm,
                "state": p_info.get("place_description") or (user.state or "National"),
                "avg_modal": p_info.get("modal_price", 0.0),
                "date": p_info.get("date")
            })
            if not latest_date_str:
                latest_date_str = p_info.get("date")
        
    # 4. Filter applicable government schemes by land acreage
    eligible_schemes = db.query(Scheme).filter(
        Scheme.is_active == True,
        Scheme.min_land_acres <= total_land_acres,
        Scheme.max_land_acres >= total_land_acres
    ).limit(3).all()

    # Active standing crops across user's parcels
    active_crops = [l.current_crop for l in user_lands if l.current_crop]
    
    return request.app.state.templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "user_lands": user_lands,
            "total_land_acres": round(total_land_acres, 2),
            "n_plots": n_parcels,
            "net_profit": round(net_profit, 2),
            "total_incomes": round(float(incomes), 2),
            "total_expenses": round(float(expenses), 2),
            "latest_date": latest_date_str or "Latest",
            "top_mandi_prices": top_mandi_prices,
            "eligible_schemes": eligible_schemes,
            "active_crops": active_crops
        }
    )
