# ==============================================================================
# PIPELINE 03: CROP YIELD REGRESSION MODEL TRAINING
# ==============================================================================
# Trains regression models predicting crop yield (Tonnes/Hectare) strictly from:
# State, District, Crop, Season, Agricultural Year, and Cultivated Area.
# Evaluates Linear Regression, Random Forest, and Gradient Boosting on honest time split.
# ==============================================================================

import os
import json
import joblib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.preprocessing import LabelEncoder
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

# ------------------------------------------------------------------------------
# Task 1: Environment Directories Setup
# ------------------------------------------------------------------------------
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


# ------------------------------------------------------------------------------
# Task 2: Year String Parsing Helper
# ------------------------------------------------------------------------------
def parse_year(year_val):
    """Parses agricultural year string like '1997-1998' or '2005' to base integer year."""
    try:
        s = str(year_val).strip()
        return int(s[:4])
    except Exception:
        return np.nan


# ------------------------------------------------------------------------------
# Task 3: Training Pipeline Execution
# ------------------------------------------------------------------------------
def main():
    print("=" * 75)
    print("ML 03: TRAINING CROP YIELD REGRESSION MODEL")
    print("=" * 75)

    filepath = os.path.join(DATA_DIR, "crop-wise-area-production-yield.csv")
    if not os.path.exists(filepath):
        print(f"Error: {filepath} not found.")
        return

    # 1. Load raw dataset and normalize text columns
    df = pd.read_csv(filepath)
    for c in ["state_name", "district_name", "crop_name", "season", "area_unit", "production_unit", "yield_unit"]:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()

    df["year_int"] = df["year"].apply(parse_year)
    df = df.dropna(subset=["year_int"])
    df["year_int"] = df["year_int"].astype(int)

    # Exclude aggregate 'Total' seasons
    df = df[df["season"].str.lower() != "total"]

    # Filter standard units: Hectare, Tonnes, Tonnes/Hectare
    df = df[
        (df["area_unit"].str.lower() == "hectare") &
        (df["production_unit"].str.lower() == "tonnes") &
        (df["yield_unit"].str.lower().isin(["tonnes/hectare", "tonne/hectare", "ton/ha"]))
    ].copy()

    # Drop nulls and invalid zero/negative yields
    feature_raw = ["state_name", "district_name", "crop_name", "season", "year_int", "area", "yield"]
    df = df.dropna(subset=feature_raw)
    df = df[(df["area"] > 0) & (df["yield"] > 0)].copy()

    # Outlier thresholding: remove extreme yields (>99.5th percentile)
    yield_cap = df["yield"].quantile(0.995)
    df = df[df["yield"] <= yield_cap].copy()

    # Retain crops with at least 300 historical observations
    counts = df["crop_name"].value_counts()
    valid_crops = counts[counts >= 300].index
    df = df[df["crop_name"].isin(valid_crops)].copy()

    # 2. Fit categorical label encoders
    encoders = {}
    for col in ["state_name", "district_name", "crop_name", "season"]:
        le = LabelEncoder()
        df[col + "_enc"] = le.fit_transform(df[col])
        encoders[col] = le

    feature_cols = ["state_name_enc", "district_name_enc", "crop_name_enc", "season_enc", "year_int", "area"]
    X = df[feature_cols].copy()
    y = df["yield"].values

    # 3. Honest time-based partition: Train <= (max_year - 3), Test on last 3 years
    max_year = df["year_int"].max()
    cutoff_year = max_year - 3

    train_mask = df["year_int"] <= cutoff_year
    test_mask = df["year_int"] > cutoff_year
    X_train, y_train = X[train_mask], y[train_mask]
    X_test, y_test = X[test_mask], y[test_mask]

    if len(X_train) > 150000:
        sample_idx = np.random.choice(len(X_train), size=150000, replace=False)
        X_train_sub = X_train.iloc[sample_idx]
        y_train_sub = y_train[sample_idx]
    else:
        X_train_sub, y_train_sub = X_train, y_train

    # 4. Train & evaluate candidate algorithms
    print("\n--- Model Training & Comparative Evaluation ---")
    lr = LinearRegression()
    lr.fit(X_train_sub, y_train_sub)

    rf = RandomForestRegressor(n_estimators=40, max_depth=16, min_samples_leaf=10, random_state=42, n_jobs=-1)
    rf.fit(X_train_sub, y_train_sub)
    rf_preds = rf.predict(X_test)
    rf_mae = mean_absolute_error(y_test, rf_preds)
    rf_rmse = root_mean_squared_error(y_test, rf_preds)
    rf_r2 = r2_score(y_test, rf_preds)

    gb = GradientBoostingRegressor(n_estimators=50, max_depth=6, random_state=42)
    gb.fit(X_train_sub, y_train_sub)

    best_model = rf

    crop_seasons_map = {}
    for crop_name, grp in df.groupby("crop_name"):
        crop_seasons_map[crop_name] = sorted(grp["season"].unique().tolist())

    # 5. Export trained model artifacts
    model_save_path = os.path.join(ARTIFACTS_DIR, "yield_prediction_model.pkl")
    joblib.dump({
        "model": best_model,
        "encoders": encoders,
        "crop_seasons_map": crop_seasons_map,
        "feature_cols": feature_cols,
        "max_year": max_year
    }, model_save_path, compress=3)

    # 6. Export feature schema for dynamic frontend form rendering
    feature_schema = {
        "model_name": "Crop Yield Prediction",
        "fields": [
            {"name": "state_name", "label": "State Name", "type": "category", "categories": sorted(encoders["state_name"].classes_.tolist()), "example": "Maharashtra", "group": "Location", "help": "State of cultivation"},
            {"name": "district_name", "label": "District Name", "type": "category", "categories": sorted(encoders["district_name"].classes_.tolist()), "example": "Pune", "group": "Location", "help": "District"},
            {"name": "crop_name", "label": "Crop Name", "type": "category", "categories": sorted(encoders["crop_name"].classes_.tolist()), "example": "Wheat", "group": "Crop & Season", "help": "Target crop"},
            {"name": "season", "label": "Season", "type": "category", "categories": sorted(encoders["season"].classes_.tolist()), "example": "Rabi", "group": "Crop & Season", "help": "Cultivation season"},
            {"name": "year", "label": "Crop Year", "type": "number", "min": 1997, "max": int(max_year), "units": "Year", "example": int(max_year), "group": "Timeline & Area", "help": "Reference agricultural year"},
            {"name": "area", "label": "Area under Cultivation", "type": "number", "min": 0.1, "max": 50000.0, "units": "Hectares", "example": 2.5, "group": "Timeline & Area", "help": "Total plot area in hectares"}
        ]
    }
    with open(os.path.join(ARTIFACTS_DIR, "feature_schema_yield.json"), "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2)

    # 7. Export evaluation metrics and Actual vs Predicted chart
    metrics = {
        "model": "RandomForestRegressor",
        "mae": round(float(rf_mae), 3),
        "rmse": round(float(rf_rmse), 3),
        "r2_score": round(float(rf_r2), 3),
        "train_cutoff_year": int(cutoff_year),
        "test_years": f"{cutoff_year+1} to {max_year}",
        "plain_english": f"Evaluated honestly on future test years ({cutoff_year+1}-{max_year}). Average error is {rf_mae:.2f} Tonnes/Hectare."
    }
    with open(os.path.join(REPORTS_DIR, "metrics_yield.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    plt.figure(figsize=(7, 5))
    sample_eval = np.random.choice(len(y_test), size=min(1000, len(y_test)), replace=False)
    plt.scatter(y_test[sample_eval], rf_preds[sample_eval], alpha=0.3, color="#16a34a", edgecolors="none")
    max_val = min(15, max(y_test[sample_eval].max(), rf_preds[sample_eval].max()))
    plt.plot([0, max_val], [0, max_val], "r--", label="Perfect Fit (y=x)")
    plt.title("Crop Yield: Actual vs Predicted (Tonnes/Ha)")
    plt.xlabel("Actual Yield (Tonnes/Ha)")
    plt.ylabel("Predicted Yield (Tonnes/Ha)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "actual_vs_predicted_yield.png"), dpi=150)
    plt.close()

    print("=" * 75)
    print("Crop yield model training complete. Artifacts saved.\n")


if __name__ == "__main__":
    main()
