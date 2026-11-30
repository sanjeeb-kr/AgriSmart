# ==============================================================================
# MODULE: MANDI PRICE INFERENCE & FORECASTING ENGINE
# ==============================================================================
# Resolves latest regional prices across mandi_recent_price and mandi_last_known.
# Computes 7 direct multi-horizon forecasts using XGBoost regression models.
# ==============================================================================

import os
import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models import MandiRecentPrice, MandiLastKnown
from app.services.mandi_clean import clean_commodity, clean_state, clean_district, clean_market

ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ml", "artifacts")

# ------------------------------------------------------------------------------
# Task 1: Singleton Multi-Horizon Model & Metadata Loading
# ------------------------------------------------------------------------------
models = {}
encoders = None
reliability = {}

try:
    for h in range(1, 8):
        m_path = os.path.join(ARTIFACTS_DIR, f"mandi_model_h{h}.pkl")
        if os.path.exists(m_path):
            models[f"h{h}"] = joblib.load(m_path)
    enc_path = os.path.join(ARTIFACTS_DIR, "mandi_encoders.pkl")
    if os.path.exists(enc_path):
        encoders = joblib.load(enc_path)
    rel_path = os.path.join(ARTIFACTS_DIR, "mandi_reliability.json")
    if os.path.exists(rel_path):
        with open(rel_path, "r", encoding="utf-8") as f:
            reliability = json.load(f)
except Exception as e:
    pass


# ------------------------------------------------------------------------------
# Task 2: Hierarchical Latest Market Rate Lookup
# ------------------------------------------------------------------------------
def get_latest_price(
    commodity: str,
    state: str = "",
    district: str = "",
    market: str = "",
    db: Session = None
) -> Optional[Dict[str, Any]]:
    """Retrieves finest available price (Market -> District -> State) with recency metadata."""
    if not commodity or db is None:
        return None

    cleaned_c = clean_commodity(commodity)
    cleaned_s = clean_state(state) if state else ""
    cleaned_d = clean_district(district, state=cleaned_s) if district else ""
    cleaned_m = clean_market(market) if market else ""

    # Priority 1: Query recent APMC arrivals table
    q = db.query(MandiRecentPrice).filter(MandiRecentPrice.commodity_name.ilike(cleaned_c))
    if cleaned_s:
        q = q.filter(MandiRecentPrice.state_name.ilike(cleaned_s))
    if cleaned_d and cleaned_d.lower() != "all districts":
        q = q.filter(MandiRecentPrice.district_name.ilike(cleaned_d))
    if cleaned_m and cleaned_m.lower() != "all mandis":
        q = q.filter(MandiRecentPrice.market_name.ilike(cleaned_m))

    recent = q.order_by(MandiRecentPrice.date.desc()).first()
    if recent:
        days_ago = (date.today() - recent.date).days
        place_desc = recent.market_name if recent.market_name else f"{recent.district_name or recent.state_name}"
        return {
            "source": "recent",
            "modal_price": float(recent.modal_price),
            "min_price": float(recent.min_price),
            "max_price": float(recent.max_price),
            "date": recent.date.strftime("%Y-%m-%d"),
            "days_ago": days_ago,
            "place_description": place_desc,
            "is_fresh": days_ago <= 7,
            "is_old": False
        }

    # Priority 2: Query historical baseline table
    q_old = db.query(MandiLastKnown).filter(MandiLastKnown.commodity_name.ilike(cleaned_c))
    if cleaned_m and cleaned_m.lower() != "all mandis":
        old = q_old.filter(MandiLastKnown.level == "market", MandiLastKnown.market_name.ilike(cleaned_m)).order_by(MandiLastKnown.last_date.desc()).first()
    elif cleaned_d and cleaned_d.lower() != "all districts":
        old = q_old.filter(MandiLastKnown.level == "district", MandiLastKnown.district_name.ilike(cleaned_d)).order_by(MandiLastKnown.last_date.desc()).first()
    elif cleaned_s:
        old = q_old.filter(MandiLastKnown.level == "state", MandiLastKnown.state_name.ilike(cleaned_s)).order_by(MandiLastKnown.last_date.desc()).first()
    else:
        old = None

    # Priority 3: Fallback to state-level baseline when remote district is unlisted
    if not old and cleaned_s:
        old = db.query(MandiLastKnown).filter(
            MandiLastKnown.commodity_name.ilike(cleaned_c),
            MandiLastKnown.level == "state",
            MandiLastKnown.state_name.ilike(cleaned_s)
        ).order_by(MandiLastKnown.last_date.desc()).first()

    # Priority 4: Fallback to any recent report within the state
    if not old and cleaned_s:
        state_recent = db.query(MandiRecentPrice).filter(
            MandiRecentPrice.commodity_name.ilike(cleaned_c),
            MandiRecentPrice.state_name.ilike(cleaned_s)
        ).order_by(MandiRecentPrice.date.desc()).first()
        if state_recent:
            days_ago = (date.today() - state_recent.date).days
            return {
                "source": "recent",
                "modal_price": float(state_recent.modal_price),
                "min_price": float(state_recent.min_price),
                "max_price": float(state_recent.max_price),
                "date": state_recent.date.strftime("%Y-%m-%d"),
                "days_ago": days_ago,
                "place_description": f"{state_recent.state_name} (State avg)",
                "is_fresh": days_ago <= 7,
                "is_old": False
            }

    if old:
        months_ago = max(1, (date.today() - old.last_date).days // 30)
        place_desc = old.market_name or old.district_name or old.state_name
        return {
            "source": "historical",
            "modal_price": float(old.modal_price),
            "min_price": float(old.min_price),
            "max_price": float(old.max_price),
            "date": old.last_date.strftime("%Y-%m-%d"),
            "days_ago": (date.today() - old.last_date).days,
            "place_description": place_desc,
            "is_fresh": False,
            "is_old": True,
            "disclaimer": f"This is old data ({months_ago} months ago)"
        }

    return None


# ------------------------------------------------------------------------------
# Task 3: 7-Day Forecast Inference Pipeline
# ------------------------------------------------------------------------------
def predict_price_forecast(
    commodity: str,
    state: str = "",
    district: str = "",
    market: str = "",
    db: Session = None
) -> Dict[str, Any]:
    """Generates current rate card, 7 daily predictions with volatility clamps, and history points."""
    cleaned_c = clean_commodity(commodity)
    cleaned_s = clean_state(state) if state else ""
    cleaned_d = clean_district(district, state=cleaned_s) if district and district.lower() != "all districts" else ""
    cleaned_m = clean_market(market) if market and market.lower() != "all mandis" else ""

    level = "state"
    place_desc = cleaned_s or "National"
    if cleaned_m:
        level = "market"
        place_desc = f"{cleaned_m} APMC"
    elif cleaned_d:
        level = "district"
        place_desc = f"Markets across {cleaned_d} district"
    elif cleaned_s:
        level = "state"
        place_desc = f"Markets across {cleaned_s}"

    latest = get_latest_price(commodity=cleaned_c, state=cleaned_s, district=cleaned_d, market=cleaned_m, db=db)

    res = {
        "success": True,
        "commodity": cleaned_c,
        "state": cleaned_s,
        "district": cleaned_d,
        "market": cleaned_m,
        "place_description": place_desc,
        "latest_price": None,
        "forecast": None,
        "history_chart": [],
        "message": ""
    }

    if not latest:
        res["message"] = "No price is available for this selection right now."
        return res

    res["latest_price"] = latest

    # Enforce policy: historical records older than threshold do not forecast
    if latest.get("is_old"):
        res["forecast"] = {
            "available": False,
            "reason": latest.get("disclaimer"),
            "apology": "We're sorry, but there isn't enough market data available for this selection to generate a reliable price forecast right now. Please try again later."
        }
        return res

    comm_rel = reliability.get(cleaned_c, {})
    is_supported = comm_rel.get("supported", False)
    typical_err = comm_rel.get("typical_pct_err", 0.08)

    # Extract 28-day historical prices for chart visualization
    cutoff_28 = date.today() - timedelta(days=28)
    q_recent_28 = db.query(MandiRecentPrice).filter(
        MandiRecentPrice.commodity_name.ilike(cleaned_c),
        MandiRecentPrice.date >= cutoff_28
    )
    if cleaned_s:
        q_recent_28 = q_recent_28.filter(MandiRecentPrice.state_name.ilike(cleaned_s))
    if cleaned_d:
        q_recent_28 = q_recent_28.filter(MandiRecentPrice.district_name.ilike(cleaned_d))
    if cleaned_m:
        q_recent_28 = q_recent_28.filter(MandiRecentPrice.market_name.ilike(cleaned_m))

    recent_rows = q_recent_28.order_by(MandiRecentPrice.date.asc()).all()
    
    chart_history = []
    daily_grouped = {}
    for r in recent_rows:
        d_str = r.date.strftime("%Y-%m-%d")
        daily_grouped.setdefault(d_str, []).append(r.modal_price)
    for d_str, p_list in sorted(daily_grouped.items()):
        chart_history.append({"date": d_str, "price": round(float(np.median(p_list)), 2)})
    res["history_chart"] = chart_history

    if len(chart_history) < 3 and cleaned_s:
        q_state_fallback = db.query(MandiRecentPrice).filter(
            MandiRecentPrice.commodity_name.ilike(cleaned_c),
            MandiRecentPrice.state_name.ilike(cleaned_s),
            MandiRecentPrice.date >= cutoff_28
        ).order_by(MandiRecentPrice.date.asc()).all()
        daily_state = {}
        for r in q_state_fallback:
            d_str = r.date.strftime("%Y-%m-%d")
            daily_state.setdefault(d_str, []).append(r.modal_price)
        if len(daily_state) >= len(daily_grouped):
            daily_grouped = daily_state
            chart_history = [{"date": d, "price": round(float(np.median(p)), 2)} for d, p in sorted(daily_grouped.items())]
            res["history_chart"] = chart_history

    observed_days = len(daily_grouped)
    days_since_latest = latest.get("days_ago", 99)

    can_forecast = (is_supported and days_since_latest <= 30 and encoders is not None)

    if not can_forecast:
        why = []
        if not is_supported:
            why.append("Forecast not trained for this crop")
        if days_since_latest > 14:
            why.append("Recent prices are missing (latest report is older than 30 days)")

        res["forecast"] = {
            "available": False,
            "apology": "We're sorry, but there isn't enough market data available for this selection to generate a reliable price forecast right now. Please try again later.",
            "reason": ", ".join(why) if why else "Insufficient data density",
            "can_broaden": (cleaned_m != "" or cleaned_d != "")
        }
        return res

    # Construct feature ratios
    p_t = float(latest["modal_price"])
    latest_dt = datetime.strptime(latest["date"], "%Y-%m-%d")

    p_hist = [pt["price"] for pt in chart_history]
    r1 = (p_t / p_hist[-2]) if len(p_hist) >= 2 else 1.0
    r3 = (p_t / p_hist[-4]) if len(p_hist) >= 4 else 1.0
    r7 = (p_t / p_hist[-8]) if len(p_hist) >= 8 else 1.0
    r14 = (p_t / p_hist[-15]) if len(p_hist) >= 15 else 1.0
    r21 = (p_t / p_hist[-22]) if len(p_hist) >= 22 else 1.0
    rm7 = (np.mean(p_hist[-7:]) / p_t) if len(p_hist) >= 7 else 1.0
    rm28 = (np.mean(p_hist) / p_t) if len(p_hist) > 0 else 1.0

    pct_diffs = np.diff(p_hist) / p_hist[:-1] if len(p_hist) > 2 else [0.0]
    rstd7 = float(np.std(pct_diffs[-7:])) if len(pct_diffs) >= 7 else 0.0
    rstd28 = float(np.std(pct_diffs)) if len(pct_diffs) > 0 else 0.0

    doy = latest_dt.timetuple().tm_yday
    m = latest_dt.month
    sin_doy = np.sin(2 * np.pi * doy / 365.25)
    cos_doy = np.cos(2 * np.pi * doy / 365.25)
    sin_month = np.sin(2 * np.pi * m / 12.0)
    cos_month = np.cos(2 * np.pi * m / 12.0)

    le_comm = encoders["le_commodity"]
    le_state = encoders["le_state"]
    le_level = encoders["le_level"]

    enc_c = le_comm.transform([cleaned_c])[0] if cleaned_c in le_comm.classes_ else 0
    enc_s = le_state.transform([cleaned_s])[0] if cleaned_s in le_state.classes_ else 0
    enc_l = le_level.transform([level])[0] if level in le_level.classes_ else 0

    feature_dict = {
        "r1": [r1], "r3": [r3], "r7": [r7], "r14": [r14], "r21": [r21],
        "rm7": [rm7], "rm28": [rm28], "rstd7": [rstd7], "rstd28": [rstd28],
        "obs28": [observed_days], "days_since": [days_since_latest],
        "sin_doy": [sin_doy], "cos_doy": [cos_doy],
        "sin_month": [sin_month], "cos_month": [cos_month],
        "enc_level": [enc_l], "enc_commodity": [enc_c], "enc_state": [enc_s]
    }
    input_df = pd.DataFrame(feature_dict)[encoders["feature_cols"]]

    # Run predictions across horizons 1 through 7 with safety bounds
    daily_forecasts = []
    prev_p = p_t
    for h in range(1, 8):
        model_h = models.get(f"h{h}")
        if model_h:
            log_ratio = float(model_h.predict(input_df)[0])
            pred_p = p_t * np.exp(log_ratio)
            min_allowed = max(p_t * 0.55, prev_p * 0.85)
            max_allowed = min(p_t * 1.55, prev_p * 1.20)
            pred_p = max(min_allowed, min(max_allowed, pred_p))
            prev_p = pred_p
        else:
            pred_p = p_t

        f_date = (latest_dt + timedelta(days=h)).strftime("%Y-%m-%d")
        daily_forecasts.append({
            "day": h,
            "date": f_date,
            "price": round(pred_p, 2)
        })

    day7_price = daily_forecasts[-1]["price"]
    pct_change = round(((day7_price - p_t) / p_t) * 100.0, 1)

    # Determine trend advisory guidance
    err_threshold_pct = typical_err * 100.0
    if pct_change > 2.0 and pct_change > err_threshold_pct:
        trend_msg = "Price may increase"
        trend_color = "green"
    elif pct_change < -2.0 and abs(pct_change) > err_threshold_pct:
        trend_msg = "Price may decrease"
        trend_color = "red"
    else:
        trend_msg = "Price may remain relatively stable"
        trend_color = "gray"

    p90_err = comm_rel.get("pct_err_p90", 0.12)
    range_min = round(day7_price * (1.0 - p90_err), 2)
    range_max = round(day7_price * (1.0 + p90_err), 2)

    res["forecast"] = {
        "available": True,
        "predicted_price_day7": day7_price,
        "percent_change": pct_change,
        "trend_message": trend_msg,
        "trend_color": trend_color,
        "range_min": range_min,
        "range_max": range_max,
        "typical_error_pct": round(typical_err * 100.0, 1),
        "daily_forecasts": daily_forecasts
    }

    return res
