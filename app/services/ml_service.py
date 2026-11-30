# ==============================================================================
# MODULE: MACHINE LEARNING SERVICE INFERENCE RUNTIME
# ==============================================================================
# Loads trained model artifacts and executes predictions for Crop Recommendation,
# Fertilizer Selection, and Yield Forecasting with audit logging.
# ==============================================================================

import os
import json
import logging
import joblib
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models import PredictionLog

logger = logging.getLogger("agrismart.ml")
ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ml", "artifacts")

# ------------------------------------------------------------------------------
# Task 1: Singleton In-Memory Model Cache
# ------------------------------------------------------------------------------
_crop_model_data = None
_fert_model_data = None
_yield_model_data = None


def load_ml_artifacts():
    """Loads model binaries and categorical encoders into memory on demand."""
    global _crop_model_data, _fert_model_data, _yield_model_data
    
    if _crop_model_data is None:
        crop_path = os.path.join(ARTIFACTS_DIR, "crop_recommendation_model.pkl")
        if os.path.exists(crop_path):
            try:
                _crop_model_data = joblib.load(crop_path)
                logger.info("Loaded Crop Recommendation Model.")
            except Exception as e:
                logger.error(f"Failed to load crop model: {e}")

    if _fert_model_data is None:
        fert_path = os.path.join(ARTIFACTS_DIR, "fertilizer_recommendation_model.pkl")
        if os.path.exists(fert_path):
            try:
                _fert_model_data = joblib.load(fert_path)
                logger.info("Loaded Fertilizer Recommendation Model.")
            except Exception as e:
                logger.error(f"Failed to load fertilizer model: {e}")

    if _yield_model_data is None:
        yield_path = os.path.join(ARTIFACTS_DIR, "yield_prediction_model.pkl")
        if os.path.exists(yield_path):
            try:
                _yield_model_data = joblib.load(yield_path)
                logger.info("Loaded Crop Yield Prediction Model.")
            except Exception as e:
                logger.error(f"Failed to load yield model: {e}")


# Lazy load models on demand instead of loading everything simultaneously at startup
# load_ml_artifacts()


# ------------------------------------------------------------------------------
# Task 2: Feature Form Schema Retrieval
# ------------------------------------------------------------------------------
def get_feature_schema(module_name: str) -> Optional[Dict[str, Any]]:
    """Reads feature JSON metadata defining form fields, units, and categories."""
    schema_file = os.path.join(ARTIFACTS_DIR, f"feature_schema_{module_name}.json")
    if os.path.exists(schema_file):
        with open(schema_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


# ------------------------------------------------------------------------------
# Task 3: Crop Recommendation Inference Pipeline (v2 - Agronomic Family)
# ------------------------------------------------------------------------------
def predict_crop(input_data: Dict[str, Any], user_id: int, db: Session) -> Dict[str, Any]:
    """
    Predicts the best-fit Agronomic Crop Family and returns top-5 specific
    crops from that family for the farmer's state and season.
    Supports both v1 (individual crop) and v2 (family grouping) model artifacts.
    """
    global _crop_model_data
    if not _crop_model_data:
        load_ml_artifacts()
    if not _crop_model_data:
        return {"error": "Model not trained yet, run ml/01_train_crop_model.py script"}

    model = _crop_model_data["model"]
    encoders = _crop_model_data["encoders"]
    strategy = _crop_model_data.get("strategy", "individual")

    def safe_enc(enc, val, fallback=0):
        s = str(val).strip()
        for cand in [s, s.title(), s.upper(), s.capitalize()]:
            if cand in enc.classes_:
                return enc.transform([cand])[0], False
        return fallback, True

    default_state_idx = encoders["State_Name"].transform(["Bihar"])[0] if "Bihar" in encoders["State_Name"].classes_ else 0
    st_enc, st_warn = safe_enc(encoders["State_Name"], input_data.get("State_Name", ""), fallback=default_state_idx)
    dist_enc, dist_warn = safe_enc(encoders["District_Name"], input_data.get("District_Name", ""))
    sn_enc, sn_warn = safe_enc(encoders["Season"], input_data.get("Season", "Kharif"))

    feature_cols = ["State_Name_enc", "District_Name_enc", "Season_enc", "Temperature", "Humidity", "Soil_Moisture"]
    X = pd.DataFrame([[
        st_enc, dist_enc, sn_enc,
        float(input_data["Temperature"]),
        float(input_data["Humidity"]),
        float(input_data["Soil_Moisture"])
    ]], columns=feature_cols)

    probs = model.predict_proba(X)[0]

    # --- v2 Agronomic Family strategy ---
    if strategy == "agronomic_family":
        family_classes = encoders["Crop_Family"].classes_
        top3_family_indices = np.argsort(probs)[-3:][::-1]
        crop_lookup = _crop_model_data.get("crop_lookup", {})
        family_global_crops = _crop_model_data.get("family_global_crops", {})

        state_val = str(input_data["State_Name"]).strip()
        season_val = str(input_data["Season"]).strip()

        results = []
        for idx in top3_family_indices:
            family_name = family_classes[idx]
            # Look up specific crops for this state+season+family, fall back to global
            lookup_key = f"{state_val}|{season_val}|{family_name}"
            specific_crops = crop_lookup.get(lookup_key) or family_global_crops.get(family_name, [])
            results.append({
                "crop": family_name,
                "probability": round(float(probs[idx] * 100), 1),
                "specific_crops": specific_crops   # top-5 individual crops in this family
            })

        # Flatten top-5 specific crops from #1 family for simple backward-compat display
        top_family = results[0] if results else {}
        simple_results = []
        for c in top_family.get("specific_crops", []):
            simple_results.append({"crop": c, "probability": top_family["probability"]})
        # Add top-2 families as extra context
        for r in results[1:]:
            if r["specific_crops"]:
                simple_results.append({"crop": r["specific_crops"][0], "probability": r["probability"]})

        log = PredictionLog(
            user_id=user_id, module="crop",
            input_json=json.dumps(input_data),
            output_json=json.dumps(results)
        )
        db.add(log)
        db.commit()

        return {
            "success": True,
            "strategy": "agronomic_family",
            "top_family": results[0]["crop"] if results else "Unknown",
            "family_confidence": results[0]["probability"] if results else 0,
            "recommendations": simple_results[:5],
            "family_breakdown": results,
            "warning": "Unseen location or season entered; mapped to fallback." if (st_warn or dist_warn or sn_warn) else None
        }

    # --- v1 Individual crop strategy (legacy fallback) ---
    top_3_indices = np.argsort(probs)[-3:][::-1]
    crop_classes = encoders["Crop"].classes_
    results = []
    for idx in top_3_indices:
        results.append({
            "crop": crop_classes[idx],
            "probability": round(float(probs[idx] * 100), 1)
        })

    log = PredictionLog(
        user_id=user_id, module="crop",
        input_json=json.dumps(input_data),
        output_json=json.dumps(results)
    )
    db.add(log)
    db.commit()

    return {
        "success": True,
        "strategy": "individual",
        "recommendations": results,
        "warning": "Unseen location or season entered; mapped to fallback." if (st_warn or dist_warn or sn_warn) else None
    }


# ------------------------------------------------------------------------------
# Task 4: Fertilizer Recommendation Inference Pipeline
# ------------------------------------------------------------------------------
def predict_fertilizer(input_data: Dict[str, Any], user_id: int, db: Session) -> Dict[str, Any]:
    """Recommends top 3 fertilizer formulations based on 19 soil and crop condition inputs."""
    global _fert_model_data
    if not _fert_model_data:
        load_ml_artifacts()
    if not _fert_model_data:
        return {"error": "Model not trained yet, run ml/02_train_fertilizer_model.py script"}

    model = _fert_model_data["model"]
    encoders = _fert_model_data["encoders"]
    cat_inputs = _fert_model_data["categorical_inputs"]
    num_inputs = _fert_model_data["numeric_inputs"]
    feature_cols = _fert_model_data["feature_cols"]

    row_dict = {}
    has_unseen = False
    for col in cat_inputs:
        val = str(input_data.get(col, "")).strip()
        enc = encoders[col]
        if val in enc.classes_:
            row_dict[col + "_enc"] = enc.transform([val])[0]
        else:
            row_dict[col + "_enc"] = 0
            has_unseen = True

    for col in num_inputs:
        row_dict[col] = float(input_data.get(col, 0.0))

    X = pd.DataFrame([row_dict])[feature_cols]

    probs = model.predict_proba(X)[0]
    top_3_indices = np.argsort(probs)[-3:][::-1]
    target_classes = encoders["target"].classes_

    results = []
    for idx in top_3_indices:
        results.append({
            "fertilizer": target_classes[idx],
            "probability": round(float(probs[idx] * 100), 1)
        })

    # Log prediction execution
    log = PredictionLog(
        user_id=user_id,
        module="fertilizer",
        input_json=json.dumps(input_data),
        output_json=json.dumps(results)
    )
    db.add(log)
    db.commit()

    return {
        "success": True,
        "recommendations": results,
        "warning": "Some categories were outside training benchmark; mapped to nearest class." if has_unseen else None,
        "disclaimer": "Demo model trained on benchmark data. Always confirm with your official Soil Health Card and local KVK."
    }


# ------------------------------------------------------------------------------
# Task 5: Crop Yield Estimation Inference Pipeline
# ------------------------------------------------------------------------------
def predict_yield(input_data: Dict[str, Any], user_id: int, db: Session) -> Dict[str, Any]:
    """Forecasts harvest yield in tonnes per hectare and total farm parcel production."""
    global _yield_model_data
    if not _yield_model_data:
        load_ml_artifacts()
    if not _yield_model_data:
        return {"error": "Model not trained yet, run ml/03_train_yield_model.py script"}

    model = _yield_model_data["model"]
    encoders = _yield_model_data["encoders"]
    feature_cols = _yield_model_data["feature_cols"]

    def safe_enc(enc, val):
        s = str(val).strip()
        if s in enc.classes_:
            return enc.transform([s])[0], False
        return 0, True

    st_enc, st_w = safe_enc(encoders["state_name"], input_data["state_name"])
    dist_enc, dist_w = safe_enc(encoders["district_name"], input_data["district_name"])
    crop_enc, crop_w = safe_enc(encoders["crop_name"], input_data["crop_name"])
    sn_enc, sn_w = safe_enc(encoders["season"], input_data["season"])

    area_ha = float(input_data["area"])
    year_int = int(input_data["year"])

    X = pd.DataFrame([[st_enc, dist_enc, crop_enc, sn_enc, year_int, area_ha]], columns=feature_cols)
    pred_yield = float(model.predict(X)[0])
    pred_yield = max(0.05, round(pred_yield, 2))
    total_production = round(pred_yield * area_ha, 2)

    result = {
        "yield_tonnes_per_ha": pred_yield,
        "total_production_tonnes": total_production,
        "area_hectares": round(area_ha, 2),
        "area_acres": round(area_ha * 2.47105, 2)
    }

    # Log prediction execution
    log = PredictionLog(
        user_id=user_id,
        module="yield",
        input_json=json.dumps(input_data),
        output_json=json.dumps(result)
    )
    db.add(log)
    db.commit()

    return {
        "success": True,
        "result": result,
        "warning": "Unseen historical district or crop mapped to fallback typical profile." if (st_w or dist_w or crop_w or sn_w) else None
    }
