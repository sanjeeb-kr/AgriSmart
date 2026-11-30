# ==============================================================================
# MODULE: FARM FINANCE & PROFITABILITY CALCULATOR ROUTER
# ==============================================================================
# Manages farm transaction ledger, expense charts, and harvest profit estimations.
# ==============================================================================

from datetime import date
from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Transaction, Land
from app.services.mandi_predict import get_latest_price
from app.auth import get_current_user_optional
from app.schemas import ProfitEstimateRequest, INCOME_CATEGORIES, EXPENSE_CATEGORIES
from app.services.ml_service import predict_yield

router = APIRouter(tags=["finance_and_profit"])


# ------------------------------------------------------------------------------
# Task 1: Farm Finance Ledger & Analytics Dashboard Page
# ------------------------------------------------------------------------------
@router.get("/finance", response_class=HTMLResponse)
def finance_page(request: Request, db: Session = Depends(get_db)):
    """Renders income vs. expense summary, monthly breakdown, and ledger entries."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    transactions = db.query(Transaction).filter(
        Transaction.user_id == user.id
    ).order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    
    total_income = sum(t.amount for t in transactions if t.type == "Income")
    total_expense = sum(t.amount for t in transactions if t.type == "Expense")
    net_profit = total_income - total_expense
    
    # Calculate category-wise expense distribution for doughnut chart
    expense_by_cat = {c: 0.0 for c in EXPENSE_CATEGORIES}
    for t in transactions:
        if t.type == "Expense":
            expense_by_cat[t.category] = expense_by_cat.get(t.category, 0.0) + t.amount
            
    # Compute trailing 6 months cash flow
    monthly_data = {}
    for t in transactions:
        m_key = t.date.strftime("%b %Y")
        if m_key not in monthly_data:
            monthly_data[m_key] = {"income": 0.0, "expense": 0.0}
        if t.type == "Income":
            monthly_data[m_key]["income"] += t.amount
        else:
            monthly_data[m_key]["expense"] += t.amount
            
    months_sorted = list(monthly_data.keys())[::-1][:6]
    monthly_incomes = [round(monthly_data[m]["income"], 2) for m in months_sorted]
    monthly_expenses = [round(monthly_data[m]["expense"], 2) for m in months_sorted]

    return request.app.state.templates.TemplateResponse(
        "finance/index.html",
        {
            "request": request,
            "user": user,
            "transactions": transactions,
            "user_lands": user_lands,
            "total_income": round(total_income, 2),
            "total_expense": round(total_expense, 2),
            "net_profit": round(net_profit, 2),
            "income_categories": INCOME_CATEGORIES,
            "expense_categories": EXPENSE_CATEGORIES,
            "expense_cat_labels": list(expense_by_cat.keys()),
            "expense_cat_values": [round(v, 2) for v in expense_by_cat.values()],
            "months_sorted": months_sorted,
            "monthly_incomes": monthly_incomes,
            "monthly_expenses": monthly_expenses
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Create Ledger Transaction Entry
# ------------------------------------------------------------------------------
@router.post("/finance/transaction/create")
def finance_transaction_create(
    request: Request,
    type: str = Form(...),
    category: str = Form(...),
    amount: float = Form(...),
    tx_date: str = Form(...),
    description: str = Form(""),
    land_id: Optional[int] = Form(None),
    db: Session = Depends(get_db)
):
    """Adds a validated income or expense record to the user's financial journal."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    type_str = type.strip()
    cat_str = category.strip()
    
    if type_str == "Income" and cat_str not in INCOME_CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid Income category.")
    if type_str == "Expense" and cat_str not in EXPENSE_CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid Expense category.")
        
    parsed_date = date.fromisoformat(tx_date.strip()) if tx_date else date.today()
    
    tx = Transaction(
        user_id=user.id,
        land_id=land_id if land_id and land_id > 0 else None,
        type=type_str,
        category=cat_str,
        amount=float(amount),
        date=parsed_date,
        description=description.strip() or None
    )
    db.add(tx)
    db.commit()
    return RedirectResponse(url="/finance", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 3: Delete Ledger Transaction Entry
# ------------------------------------------------------------------------------
@router.post("/finance/transaction/delete/{tx_id}")
def finance_transaction_delete(tx_id: int, request: Request, db: Session = Depends(get_db)):
    """Removes a transaction entry owned by the active farmer."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user.id).first()
    if tx:
        db.delete(tx)
        db.commit()
    return RedirectResponse(url="/finance", status_code=status.HTTP_302_FOUND)


# ------------------------------------------------------------------------------
# Task 4: Net Farm Profit Calculator View
# ------------------------------------------------------------------------------
@router.get("/profit", response_class=HTMLResponse)
def profit_page(request: Request, db: Session = Depends(get_db)):
    """Renders the crop profitability estimator form."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    crops_available = ["Wheat", "Rice", "Maize", "Soyabean", "Cotton", "Mustard", "Gram", "Potato", "Sugarcane", "Groundnut"]
    seasons = ["Kharif", "Rabi", "Zaid", "Whole Year"]
    
    return request.app.state.templates.TemplateResponse(
        "profit/index.html",
        {
            "request": request,
            "user": user,
            "user_lands": user_lands,
            "crops_available": crops_available,
            "seasons": seasons
        }
    )


# ------------------------------------------------------------------------------
# Task 5: Profit Estimation Computation API
# ------------------------------------------------------------------------------
@router.post("/api/profit/estimate")
def profit_estimate_api(payload: ProfitEstimateRequest, request: Request, db: Session = Depends(get_db)):
    """Looks up land parcel, predicts yield, fetches mandi price, and returns profit projection."""
    user = get_current_user_optional(request, db)

    # Fetch the land parcel to get state, district, and area
    land = db.query(Land).filter(Land.id == payload.land_id).first()
    if not land:
        raise HTTPException(status_code=404, detail="Land parcel not found.")

    area_acres = land.area_acres
    area_ha = round(area_acres / 2.47105, 4)
    current_year = date.today().year
    user_id = user.id if user else 0

    # 1. Predict crop yield using ML service
    yield_res = predict_yield({
        "state_name": land.state,
        "district_name": land.district,
        "crop_name": payload.crop_name,
        "season": payload.season,
        "year": current_year,
        "area": area_ha
    }, user_id=user_id, db=db)

    if not yield_res.get("success"):
        yield_t_per_ha = 2.5
    else:
        yield_t_per_ha = yield_res["result"]["yield_tonnes_per_ha"]

    total_tonnes = round(yield_t_per_ha * area_ha, 3)
    total_quintals = round(total_tonnes * 10, 2)

    # 2. Get price per quintal (custom override or mandi lookup)
    price_per_quintal = None
    price_date_used = None

    if payload.custom_price and payload.custom_price > 0:
        price_per_quintal = payload.custom_price
        price_date_used = "Custom / Contract"
    else:
        mandi_info = get_latest_price(
            commodity=payload.crop_name,
            state=land.state,
            district=land.district,
            db=db
        )
        if mandi_info and mandi_info.get("modal_price"):
            price_per_quintal = round(mandi_info["modal_price"], 2)
            price_date_used = mandi_info.get("place_description", "Regional Mandi")

    # 3. Compute financial results
    if price_per_quintal:
        revenue = round(total_quintals * price_per_quintal, 2)
    else:
        revenue = 0.0

    # Rough cost benchmark: Rs 18,000 per acre if no custom input
    cost_per_acre = 18000.0
    costs = round(cost_per_acre * area_acres, 2)
    net_profit = round(revenue - costs, 2)

    return {
        "success": True,
        "land_name": land.name,
        "area_acres": round(area_acres, 2),
        "area_hectares": area_ha,
        "predicted_yield_t_per_ha": round(yield_t_per_ha, 2),
        "total_quintals": total_quintals,
        "price_per_quintal": price_per_quintal,
        "price_date_used": price_date_used,
        "revenue": revenue,
        "costs": costs,
        "net_profit": net_profit,
        "expenses_note": f"Input costs estimated at Rs {cost_per_acre:,.0f}/acre benchmark.",
        "disclaimer": "Projection based on historical yield model and regional mandi data. Actual results may vary."
    }
