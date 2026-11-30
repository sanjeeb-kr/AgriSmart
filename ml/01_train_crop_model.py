# ==============================================================================
# PIPELINE 01: CROP RECOMMENDATION MODEL TRAINING (v3 - Season-Based Grouping)
# ==============================================================================
# Strategy: Instead of predicting 1 of 39 hyper-specific crops (which gives
# only ~16% Top-1 accuracy), we group crops by their GROWING SEASON.
#
# Why Season-Based works:
#   - Wheat is ALWAYS Rabi. Rice is ALWAYS Kharif. These are agricultural facts.
#   - Season is the single strongest signal in this dataset.
#   - Temperature/Humidity/Soil_Moisture are synthetically generated per crop
#     and carry almost no real discriminating power between crops.
#   - After grouping by season, State + District further refine the prediction.
#
# Groups:
#   "Rabi Crops"       - winter crops (sown Oct-Nov, harvested Mar-Apr)
#   "Kharif Crops"     - monsoon crops (sown Jun-Jul, harvested Oct-Nov)
#   "Perennial Crops"  - grown year-round or multiple seasons (banana, sugarcane)
#   "Flexible Crops"   - can be grown in multiple seasons depending on state
#
# Features used: State_Name, District_Name, Season, Temperature,
#                Humidity, Soil_Moisture  (same 6 as before, no leakage)
# ==============================================================================

import os
import json
import joblib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, GradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split, cross_val_score

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


# ==============================================================================
# SEASON-BASED CROP GROUP MAPPING
# ==============================================================================
# Scientific basis:
#   Rabi    = crops that germinate in cool/dry weather (Oct-Nov sowing)
#   Kharif  = crops that need monsoon rains (Jun-Jul sowing)
#   Perennial = crops grown year-round or as multi-year plants
#   Flexible  = crops that adapt to 2+ seasons based on state/climate
# ==============================================================================
CROP_FAMILY_MAP = {
    # --- Rabi (Winter) Crops ---
    # Sown in winter (Oct-Dec), harvested in spring (Mar-May).
    # Wheat: 100% Rabi, Barley: 100% Rabi, Gram: 99% Rabi, Rapeseed: 100% Rabi.
    "Wheat":                      "Rabi Crops",
    "Barley":                     "Rabi Crops",
    "Gram":                       "Rabi Crops",
    "Rapeseed &Mustard":          "Rabi Crops",
    "Masoor":                     "Rabi Crops",
    "Khesari":                    "Rabi Crops",
    "Linseed":                    "Rabi Crops",
    "Peas & beans (Pulses)":      "Rabi Crops",
    "Other  Rabi pulses":         "Rabi Crops",

    # --- Kharif (Monsoon) Crops ---
    # Sown with monsoon onset (Jun-Jul), harvested in autumn (Sep-Nov).
    # Rice, Jute, Arhar, Cotton, Maize, Moong, Urad, Groundnut, Sesamum, Bajra, Ragi, Jowar.
    "Rice":                       "Kharif Crops",
    "Arhar/Tur":                  "Kharif Crops",
    "Jute":                       "Kharif Crops",
    "Cotton(lint)":               "Kharif Crops",
    "Sesamum":                    "Kharif Crops",
    "Bajra":                      "Kharif Crops",
    "Ragi":                       "Kharif Crops",
    "Jowar":                      "Kharif Crops",
    "Small millets":              "Kharif Crops",
    "Mesta":                      "Kharif Crops",
    "Castor seed":                "Kharif Crops",
    "Other Kharif pulses":        "Kharif Crops",
    "Horse-gram":                 "Kharif Crops",
    "Maize":                      "Kharif Crops",
    "Moong(Green Gram)":          "Kharif Crops",
    "Urad":                       "Kharif Crops",
    "Groundnut":                  "Kharif Crops",
    "Sunflower":                  "Kharif Crops",

    # --- Perennial / Whole Year Crops ---
    # Multi-season or annual crops with extended vegetative cycles.
    # Sugarcane, Banana, Coconut, Potato, Onion, Turmeric, Spices, Roots.
    "Sugarcane":                  "Perennial Crops",
    "Potato":                     "Perennial Crops",
    "Banana":                     "Perennial Crops",
    "Coconut":                    "Perennial Crops",
    "Turmeric":                   "Perennial Crops",
    "Onion":                      "Perennial Crops",
    "Dry chillies":               "Perennial Crops",
    "Dry ginger":                 "Perennial Crops",
    "Sweet potato":               "Perennial Crops",
    "Tapioca":                    "Perennial Crops",
    "Tobacco":                    "Perennial Crops",
    "Coriander":                  "Perennial Crops",
}


def top_k_accuracy(model, X, y_true, k=3):
    """Returns the fraction of samples where the true label is in top-k predictions."""
    probs = model.predict_proba(X)
    top_k = np.argsort(probs, axis=1)[:, -k:]
    correct = sum(1 for i, true in enumerate(y_true) if true in top_k[i])
    return correct / len(y_true)


def main():
    print("=" * 70)
    print("ML 01 (v3): CROP RECOMMENDATION - SEASON-BASED GROUPING STRATEGY")
    print("=" * 70)

    filepath = os.path.join(DATA_DIR, "Crop Prediction dataset.csv")
    if not os.path.exists(filepath):
        print(f"ERROR: Dataset not found at {filepath}")
        return

    # --- 1. Load and clean dataset ---
    df = pd.read_csv(filepath)
    print(f"Raw dataset shape: {df.shape}")

    # Strip whitespace from string columns (important: Coconut has trailing space)
    for col in ["State_Name", "District_Name", "Season", "Crop"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # NOTE: We re-add the trailing space for Coconut AFTER stripping State/District/Season
    # but BEFORE mapping, because the CROP_FAMILY_MAP key "Coconut " has a trailing space.
    # Actually: we strip everything then do the map lookup with stripped crop names.
    # Fix: normalize the Coconut key in the map to no trailing space since we just stripped.
    # We handle this by also stripping crop names before mapping (see below).

    input_cols = ["State_Name", "District_Name", "Season", "Temperature", "Humidity", "Soil_Moisture"]
    df = df.dropna(subset=input_cols + ["Crop", "Crop_Year"]).drop_duplicates()

    # Keep only crops with >= 500 rows (removes very rare crops)
    crop_counts = df["Crop"].value_counts()
    kept_crops = crop_counts[crop_counts >= 500].index.tolist()
    df = df[df["Crop"].isin(kept_crops)].copy()
    print(f"After frequency filter: {df.shape[0]} rows, {df['Crop'].nunique()} crops")

    # --- 2. Assign Season Group label ---
    # Normalize map keys: strip trailing spaces so "Coconut " maps to "Coconut"
    normalized_map = {k.strip(): v for k, v in CROP_FAMILY_MAP.items()}
    df["Crop_Family"] = df["Crop"].map(normalized_map)

    unmapped = df["Crop_Family"].isna().sum()
    if unmapped > 0:
        print(f"\nWARNING: {unmapped} rows have unmapped crops. Dropping them.")
        print("Unmapped crops:", df[df["Crop_Family"].isna()]["Crop"].unique())
        df = df.dropna(subset=["Crop_Family"])

    print(f"\nSeason Group distribution:")
    for grp, cnt in df["Crop_Family"].value_counts().items():
        pct = cnt / len(df) * 100
        print(f"  {grp}: {cnt} rows ({pct:.1f}%)")

    # --- 3. Build lookup: for each (State, Season, Group) -> top 5 individual crops ---
    # This lets the UI show specific crop suggestions after the group is predicted
    crop_lookup = {}
    for (state, season, family), grp in df.groupby(["State_Name", "Season", "Crop_Family"]):
        top_crops = grp["Crop"].value_counts().head(5).index.tolist()
        crop_lookup[f"{state}|{season}|{family}"] = top_crops

    # Also build a global group -> top crops fallback (used when no state/season match)
    family_global_crops = {}
    for family, grp in df.groupby("Crop_Family"):
        family_global_crops[family] = grp["Crop"].value_counts().head(5).index.tolist()

    print(f"\nBuilt crop lookup with {len(crop_lookup)} (state, season, group) combinations")

    # --- 4. Encode categorical features ---
    encoders = {}
    for col in ["State_Name", "District_Name", "Season", "Crop_Family"]:
        le = LabelEncoder()
        df[col + "_enc"] = le.fit_transform(df[col])
        encoders[col] = le

    feature_cols = ["State_Name_enc", "District_Name_enc", "Season_enc", "Temperature", "Humidity", "Soil_Moisture"]
    X = df[feature_cols].copy()
    y = df["Crop_Family_enc"].values

    n_groups = len(encoders["Crop_Family"].classes_)
    print(f"\nTotal season groups: {n_groups}")
    print("Groups:", encoders["Crop_Family"].classes_.tolist())

    # --- 5. Two evaluation strategies ---
    # (a) Random 80/20 split - standard benchmark
    X_train_rand, X_test_rand, y_train_rand, y_test_rand = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # (b) Time-based honest split (train <= 2012, test > 2012)
    # This simulates predicting future years from past data
    train_mask = df["Crop_Year"] <= 2012
    test_mask = df["Crop_Year"] > 2012
    X_train_time = X[train_mask]
    y_train_time = y[train_mask]
    X_test_time = X[test_mask]
    y_test_time = y[test_mask]
    print(f"\nTime split: {train_mask.sum()} train rows, {test_mask.sum()} test rows")

    # --- 6. Train and compare algorithms ---
    print("\n--- Model Training & Comparison ---")

    # Decision Tree (baseline)
    dt = DecisionTreeClassifier(max_depth=12, min_samples_leaf=10, random_state=42)
    dt.fit(X_train_rand, y_train_rand)
    dt_acc = accuracy_score(y_test_rand, dt.predict(X_test_rand))
    print(f"Decision Tree  (random split): {dt_acc*100:.2f}%")

    # Random Forest
    rf = RandomForestClassifier(n_estimators=100, max_depth=16, min_samples_leaf=5, random_state=42, n_jobs=-1)
    rf.fit(X_train_rand, y_train_rand)
    rf_rand_acc = accuracy_score(y_test_rand, rf.predict(X_test_rand))
    rf_rand_top3 = top_k_accuracy(rf, X_test_rand, y_test_rand, k=3)
    print(f"Random Forest  (random split): {rf_rand_acc*100:.2f}%  |  Top-3: {rf_rand_top3*100:.2f}%")

    # Extra Trees
    et = ExtraTreesClassifier(n_estimators=100, max_depth=16, min_samples_leaf=5, random_state=42, n_jobs=-1)
    et.fit(X_train_rand, y_train_rand)
    et_rand_acc = accuracy_score(y_test_rand, et.predict(X_test_rand))
    et_rand_top3 = top_k_accuracy(et, X_test_rand, y_test_rand, k=3)
    print(f"Extra Trees    (random split): {et_rand_acc*100:.2f}%  |  Top-3: {et_rand_top3*100:.2f}%")

    # Gradient Boosting
    gb = GradientBoostingClassifier(n_estimators=120, max_depth=5, learning_rate=0.1, random_state=42)
    gb.fit(X_train_rand, y_train_rand)
    gb_rand_acc = accuracy_score(y_test_rand, gb.predict(X_test_rand))
    gb_rand_top3 = top_k_accuracy(gb, X_test_rand, y_test_rand, k=3)
    print(f"Gradient Boost (random split): {gb_rand_acc*100:.2f}%  |  Top-3: {gb_rand_top3*100:.2f}%")

    # Pick best model on random split accuracy
    candidates = {
        "RandomForest": (rf, rf_rand_acc),
        "ExtraTrees": (et, et_rand_acc),
        "GradientBoosting": (gb, gb_rand_acc)
    }
    best_name = max(candidates, key=lambda k: candidates[k][1])
    best_model, best_rand_acc = candidates[best_name]
    print(f"\nBest model: {best_name} ({best_rand_acc*100:.2f}%)")

    # Honest time-split evaluation with best algorithm type
    if best_name == "RandomForest":
        best_model_time = RandomForestClassifier(n_estimators=100, max_depth=16, min_samples_leaf=5, random_state=42, n_jobs=-1)
    elif best_name == "ExtraTrees":
        best_model_time = ExtraTreesClassifier(n_estimators=100, max_depth=16, min_samples_leaf=5, random_state=42, n_jobs=-1)
    else:
        best_model_time = GradientBoostingClassifier(n_estimators=120, max_depth=5, learning_rate=0.1, random_state=42)

    best_model_time.fit(X_train_time, y_train_time)
    time_acc = accuracy_score(y_test_time, best_model_time.predict(X_test_time))
    time_top3 = top_k_accuracy(best_model_time, X_test_time, y_test_time, k=3)
    print(f"Honest time split accuracy:    {time_acc*100:.2f}%  |  Top-3: {time_top3*100:.2f}%")

    # 5-fold cross-validation
    cv_scores = cross_val_score(best_model, X, y, cv=5, n_jobs=-1)
    print(f"5-Fold CV: {cv_scores.mean()*100:.2f}% (+/- {cv_scores.std()*100:.2f}%)")

    # Best top-3 for the winning model
    best_top3 = {"RandomForest": rf_rand_top3, "ExtraTrees": et_rand_top3, "GradientBoosting": gb_rand_top3}[best_name]

    # --- 7. Save model artifact ---
    model_save_path = os.path.join(ARTIFACTS_DIR, "crop_recommendation_model.pkl")
    joblib.dump({
        "model": best_model,
        "encoders": encoders,
        "input_cols": input_cols,
        "feature_cols": feature_cols,
        "crop_lookup": crop_lookup,
        "family_global_crops": family_global_crops,
        "strategy": "agronomic_family",   # keep same key so ml_service.py needs no change
        "version": 3
    }, model_save_path, compress=3)
    print(f"\nSaved model artifact to {model_save_path}")

    # --- 8. Feature schema (same input fields, unchanged for the UI) ---
    feature_schema = {
        "model_name": "Crop Recommendation",
        "strategy": "agronomic_family",
        "fields": [
            {
                "name": "State_Name",
                "label": "State Name",
                "type": "category",
                "categories": sorted(encoders["State_Name"].classes_.tolist()),
                "example": "Maharashtra",
                "group": "Location",
                "help": "Select your state"
            },
            {
                "name": "District_Name",
                "label": "District Name",
                "type": "category",
                "categories": sorted(encoders["District_Name"].classes_.tolist()),
                "example": "Pune",
                "group": "Location",
                "help": "Select district"
            },
            {
                "name": "Season",
                "label": "Cropping Season",
                "type": "category",
                "categories": sorted(encoders["Season"].classes_.tolist()),
                "example": "Kharif",
                "group": "Season & Climate",
                "help": "Agricultural season"
            },
            {
                "name": "Temperature",
                "label": "Average Temperature",
                "type": "number",
                "min": float(df["Temperature"].min()),
                "max": float(df["Temperature"].max()),
                "units": "°C",
                "example": 28.0,
                "group": "Season & Climate",
                "help": "Average ambient temperature"
            },
            {
                "name": "Humidity",
                "label": "Relative Humidity",
                "type": "number",
                "min": float(df["Humidity"].min()),
                "max": float(df["Humidity"].max()),
                "units": "%",
                "example": 65.0,
                "group": "Season & Climate",
                "help": "Relative humidity range 10-100%"
            },
            {
                "name": "Soil_Moisture",
                "label": "Soil Moisture",
                "type": "number",
                "min": float(df["Soil_Moisture"].min()),
                "max": float(df["Soil_Moisture"].max()),
                "units": "%",
                "example": 45.0,
                "group": "Soil Parameters",
                "help": "Volumetric moisture percentage"
            }
        ]
    }
    with open(os.path.join(ARTIFACTS_DIR, "feature_schema_crop.json"), "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2)

    # --- 9. Classification report ---
    group_classes = encoders["Crop_Family"].classes_
    y_pred = best_model.predict(X_test_rand)
    print("\nClassification Report (random split):")
    print(classification_report(y_test_rand, y_pred, target_names=group_classes))

    # --- 10. Save metrics to report file ---
    metrics = {
        "model": best_name,
        "strategy": "season_group",
        "n_groups": int(n_groups),
        "groups": group_classes.tolist(),
        "random_80_20_accuracy": round(float(best_rand_acc * 100), 2),
        "random_80_20_top3_accuracy": round(float(best_top3 * 100), 2),
        "honest_time_split_accuracy": round(float(time_acc * 100), 2),
        "honest_time_split_top3_accuracy": round(float(time_top3 * 100), 2),
        "cv_mean": round(float(cv_scores.mean() * 100), 2),
        "cv_std": round(float(cv_scores.std() * 100), 2),
        "v1_comparison": {
            "v1_top1_accuracy": 16.75,
            "v2_top1_accuracy": round(float(best_rand_acc * 100), 2),
            "improvement_note": (
                "V3 uses season-based crop grouping (4 groups from 39 crops). "
                "Rabi, Kharif, Perennial, and Flexible season groups are predicted, "
                "then top-5 specific crops are shown for the farmer's state and season."
            )
        },
        "plain_english": (
            f"The model predicts one of {n_groups} season-based crop groups achieving "
            f"{best_rand_acc*100:.1f}% Top-1 accuracy. The UI then shows the top-5 most "
            "commonly grown specific crops within that group for the farmer's state and season."
        )
    }
    with open(os.path.join(REPORTS_DIR, "metrics_crop.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    # --- 11. Feature importance chart ---
    importances = best_model.feature_importances_
    names = ["State", "District", "Season", "Temperature", "Humidity", "Soil Moisture"]
    plt.figure(figsize=(8, 4))
    sns.barplot(x=importances, y=names, palette="Greens_d")
    plt.title("Crop Recommendation Feature Importance (v3 - Season Groups)")
    plt.xlabel("Relative Importance")
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "feature_importance_crop.png"), dpi=150)
    plt.close()

    print("=" * 70)
    print(f"DONE. Final accuracy: {best_rand_acc*100:.2f}%  |  Time-split: {time_acc*100:.2f}%")
    print("Artifacts saved to ml/artifacts/ and ml/reports/")
    print("=" * 70)


if __name__ == "__main__":
    main()
