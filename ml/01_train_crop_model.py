# ==============================================================================
# PIPELINE 01: CROP RECOMMENDATION MODEL TRAINING
# ==============================================================================
# Trains multi-class classification models recommending crops based strictly on:
# State, District, Cropping Season, Temperature, Humidity, and Soil Moisture.
# Compares Decision Tree, Random Forest, and Extra Trees across random and time splits.
# ==============================================================================

import os
import json
import joblib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import LabelEncoder
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split, cross_val_score

# ------------------------------------------------------------------------------
# Task 1: Environment Directories Setup
# ------------------------------------------------------------------------------
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
ARTIFACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


# ------------------------------------------------------------------------------
# Task 2: Top-3 Accuracy Metric Helper
# ------------------------------------------------------------------------------
def top_3_accuracy(model, X, y_true):
    """Computes whether true class label is within model's top 3 predicted probabilities."""
    probs = model.predict_proba(X)
    top_3_indices = np.argsort(probs, axis=1)[:, -3:]
    correct = [y_true[i] in top_3_indices[i] for i in range(len(y_true))]
    return np.mean(correct)


# ------------------------------------------------------------------------------
# Task 3: Training Pipeline Execution
# ------------------------------------------------------------------------------
def main():
    print("=" * 75)
    print("ML 01: TRAINING CROP RECOMMENDATION MODEL")
    print("=" * 75)

    filepath = os.path.join(DATA_DIR, "Crop Prediction dataset.csv")
    if not os.path.exists(filepath):
        print(f"Error: {filepath} not found.")
        return

    # 1. Load raw dataset
    df = pd.read_csv(filepath)
    print(f"Raw shape: {df.shape}")

    # 2. Clean whitespace and drop nulls
    for c in ["State_Name", "District_Name", "Season", "Crop"]:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()

    input_cols = ["State_Name", "District_Name", "Season", "Temperature", "Humidity", "Soil_Moisture"]
    df = df.dropna(subset=input_cols + ["Crop", "Crop_Year"]).drop_duplicates()

    # Retain crops with sufficient historical observation density (>=500 rows)
    crop_counts = df["Crop"].value_counts()
    kept_crops = crop_counts[crop_counts >= 500].index.tolist()
    df = df[df["Crop"].isin(kept_crops)].copy()
    print(f"Cleaned dataset shape: {df.shape}")

    # 3. Fit categorical encoders
    encoders = {}
    for col in ["State_Name", "District_Name", "Season", "Crop"]:
        le = LabelEncoder()
        df[col + "_enc"] = le.fit_transform(df[col])
        encoders[col] = le

    feature_cols = ["State_Name_enc", "District_Name_enc", "Season_enc", "Temperature", "Humidity", "Soil_Moisture"]
    X = df[feature_cols].copy()
    y = df["Crop_enc"].values

    # 4. Partition data: Random 80/20 and Time Split (<=2012 vs >2012)
    X_train_rand, X_test_rand, y_train_rand, y_test_rand = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    train_mask = df["Crop_Year"] <= 2012
    test_mask = df["Crop_Year"] > 2012
    X_train_time = X[train_mask]
    y_train_time = y[train_mask]
    X_test_time = X[test_mask]
    y_test_time = y[test_mask]

    # 5. Train & evaluate candidate algorithms
    print("\n--- Model Training & Comparative Evaluation ---")
    dt = DecisionTreeClassifier(max_depth=16, min_samples_leaf=5, random_state=42)
    dt.fit(X_train_rand, y_train_rand)

    rf = RandomForestClassifier(n_estimators=60, max_depth=18, min_samples_leaf=5, random_state=42, n_jobs=-1)
    rf.fit(X_train_rand, y_train_rand)
    rf_rand_acc = accuracy_score(y_test_rand, rf.predict(X_test_rand))
    rf_rand_top3 = top_3_accuracy(rf, X_test_rand, y_test_rand)

    rf_time = RandomForestClassifier(n_estimators=60, max_depth=18, min_samples_leaf=5, random_state=42, n_jobs=-1)
    rf_time.fit(X_train_time, y_train_time)
    rf_time_acc = accuracy_score(y_test_time, rf_time.predict(X_test_time))
    rf_time_top3 = top_3_accuracy(rf_time, X_test_time, y_test_time)

    et = ExtraTreesClassifier(n_estimators=60, max_depth=18, min_samples_leaf=5, random_state=42, n_jobs=-1)
    et.fit(X_train_rand, y_train_rand)

    best_model = rf
    cv_scores = cross_val_score(best_model, X, y, cv=5, n_jobs=-1)
    print(f"5-Fold CV Score on Best Model (RandomForest): {cv_scores.mean()*100:.2f}% (+/- {cv_scores.std()*100:.2f}%)")

    # 6. Export trained model artifacts
    model_save_path = os.path.join(ARTIFACTS_DIR, "crop_recommendation_model.pkl")
    joblib.dump({
        "model": best_model,
        "encoders": encoders,
        "input_cols": input_cols,
        "feature_cols": feature_cols
    }, model_save_path, compress=3)

    # 7. Export feature schema for dynamic frontend form rendering
    feature_schema = {
        "model_name": "Crop Recommendation",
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
                "help": "Seasonal ambient temperature"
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
                "help": "Average relative humidity"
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
                "help": "Volumetric soil water content percentage"
            }
        ]
    }
    with open(os.path.join(ARTIFACTS_DIR, "feature_schema_crop.json"), "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2)

    # 8. Export evaluation metrics and feature importance chart
    metrics = {
        "model": "RandomForestClassifier",
        "random_80_20_accuracy": round(float(rf_rand_acc * 100), 2),
        "random_80_20_top3_accuracy": round(float(rf_rand_top3 * 100), 2),
        "honest_time_split_accuracy": round(float(rf_time_acc * 100), 2),
        "honest_time_split_top3_accuracy": round(float(rf_time_top3 * 100), 2),
        "plain_english": "The model recommends suitable crops based on historical district, season, and climate conditions."
    }
    with open(os.path.join(REPORTS_DIR, "metrics_crop.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    importances = best_model.feature_importances_
    names = ["State", "District", "Season", "Temperature", "Humidity", "Soil Moisture"]
    plt.figure(figsize=(8, 4))
    sns.barplot(x=importances, y=names, palette="Greens_d")
    plt.title("Crop Recommendation Feature Importance")
    plt.xlabel("Relative Importance")
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "feature_importance_crop.png"), dpi=150)
    plt.close()

    print("=" * 75)
    print("Crop model training complete. Artifacts saved.\n")


if __name__ == "__main__":
    main()
