# ==============================================================================
# MODULE: MACHINE LEARNING INFERENCE ENDPOINTS ROUTER
# ==============================================================================
# Serves UI pages and POST prediction APIs for crop, fertilizer, and yield models.
# ==============================================================================

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Land
from app.auth import get_current_user_optional, get_current_user
from app.schemas import CropPredictRequest, FertilizerPredictRequest, YieldPredictRequest
from app.services.ml_service import predict_crop, predict_fertilizer, predict_yield, get_feature_schema

router = APIRouter(tags=["predictions"])


# ------------------------------------------------------------------------------
# Task 1: Crop & Fertilizer Recommendation Page View
# ------------------------------------------------------------------------------
@router.get("/recommend", response_class=HTMLResponse)
def recommend_page(request: Request, db: Session = Depends(get_db)):
    """Renders the AI recommendation form for crops and fertilizers."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    crop_schema = get_feature_schema("crop")
    fert_schema = get_feature_schema("fertilizer")
    
    return request.app.state.templates.TemplateResponse(
        "recommend/index.html",
        {
            "request": request,
            "user": user,
            "user_lands": user_lands,
            "crop_schema": crop_schema,
            "fert_schema": fert_schema
        }
    )


# ------------------------------------------------------------------------------
# Task 2: Crop Yield Predictor Page View
# ------------------------------------------------------------------------------
@router.get("/yield", response_class=HTMLResponse)
def yield_page(request: Request, db: Session = Depends(get_db)):
    """Renders the crop yield estimation interface."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    yield_schema = get_feature_schema("yield")
    
    return request.app.state.templates.TemplateResponse(
        "yield/index.html",
        {
            "request": request,
            "user": user,
            "user_lands": user_lands,
            "yield_schema": yield_schema
        }
    )


# ------------------------------------------------------------------------------
# Task 3: Crop Recommendation Prediction API
# ------------------------------------------------------------------------------
@router.post("/api/predict/crop")
def predict_crop_api(payload: CropPredictRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Recommends top 3 suitable crops based on soil moisture, weather, and district."""
    res = predict_crop(payload.model_dump(), user.id, db)
    if "error" in res:
        raise HTTPException(status_code=500, detail=res["error"])
    return res


# ------------------------------------------------------------------------------
# Task 4: Fertilizer Recommendation Prediction API
# ------------------------------------------------------------------------------
@router.post("/api/predict/fertilizer")
def predict_fertilizer_api(payload: FertilizerPredictRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Predicts optimal chemical/organic fertilizer composition from NPK and soil metrics."""
    res = predict_fertilizer(payload.model_dump(), user.id, db)
    if "error" in res:
        raise HTTPException(status_code=500, detail=res["error"])
    return res


# ------------------------------------------------------------------------------
# Task 5: Crop Yield Forecast Prediction API
# ------------------------------------------------------------------------------
@router.post("/api/predict/yield")
def predict_yield_api(payload: YieldPredictRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Forecasts expected harvest yield in tonnes per hectare and total production."""
    res = predict_yield(payload.model_dump(), user.id, db)
    if "error" in res:
        raise HTTPException(status_code=500, detail=res["error"])
    return res
