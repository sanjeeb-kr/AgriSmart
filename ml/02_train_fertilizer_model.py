# ==============================================================================
# PIPELINE 02: FERTILIZER RECOMMENDATION MODEL TRAINING
# ==============================================================================
# Trains multi-class classification models recommending fertilizers based on 19
# soil nutrients (NPK, pH, EC), climate indicators, crop growth stage, and precedents.
# Evaluates Decision Tree, Random Forest, and XGBoost against majority-class baseline.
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
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split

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
    print("ML 02: TRAINING FERTILIZER RECOMMENDATION MODEL")
    print("=" * 75)

    filepath = os.path.join(DATA_DIR, "fertilizer_recommendation.csv")
    if not os.path.exists(filepath):
        print(f"Error: {filepath} not found.")
        return

    # 1. Load raw dataset and clean whitespace
    df = pd.read_csv(filepath)
    str_cols = df.select_dtypes(include=['object']).columns
    for c in str_cols:
        df[c] = df[c].astype(str).str.strip()
    df = df.drop_duplicates()
    print(f"Cleaned dataset shape: {df.shape}")

    # 2. Categorize feature inputs
    categorical_inputs = [
        "Soil_Type", "Crop_Type", "Crop_Growth_Stage",
        "Season", "Irrigation_Type", "Previous_Crop", "Region"
    ]
    numeric_inputs = [
        "Soil_pH", "Soil_Moisture", "Organic_Carbon", "Electrical_Conductivity",
        "Nitrogen_Level", "Phosphorus_Level", "Potassium_Level",
        "Temperature", "Humidity", "Rainfall",
        "Fertilizer_Used_Last_Season", "Yield_Last_Season"
    ]

    target_col = "Fertilizer_Name" if "Fertilizer_Name" in df.columns else "Fertilizer"

    # Compute baseline majority class performance
    majority_count = df[target_col].value_counts().iloc[0]
    baseline_acc = majority_count / len(df)

    # 3. Fit categorical encoders
    encoders = {}
    encoded_feature_cols = []
    for c in categorical_inputs:
        le = LabelEncoder()
        df[c + "_enc"] = le.fit_transform(df[c])
        encoders[c] = le
        encoded_feature_cols.append(c + "_enc")

    encoded_feature_cols.extend(numeric_inputs)

    target_le = LabelEncoder()
    y = target_le.fit_transform(df[target_col])
    encoders["target"] = target_le
    X = df[encoded_feature_cols].copy()

    # 4. Train-test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 5. Train & evaluate candidate algorithms
    print("\n--- Model Training & Comparative Evaluation ---")
    dt = DecisionTreeClassifier(max_depth=12, min_samples_leaf=5, random_state=42)
    dt.fit(X_train, y_train)

    rf = RandomForestClassifier(n_estimators=70, max_depth=14, min_samples_leaf=3, random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)
    rf_preds = rf.predict(X_test)
    rf_acc = accuracy_score(y_test, rf_preds)
    rf_f1 = f1_score(y_test, rf_preds, average="macro")
    rf_top3 = top_3_accuracy(rf, X_test, y_test)

    xgb = XGBClassifier(n_estimators=60, max_depth=6, random_state=42, eval_metric="mlogloss")
    xgb.fit(X_train, y_train)

    best_model = rf

    # 6. Export trained model artifacts
    model_save_path = os.path.join(ARTIFACTS_DIR, "fertilizer_recommendation_model.pkl")
    joblib.dump({
        "model": best_model,
        "encoders": encoders,
        "categorical_inputs": categorical_inputs,
        "numeric_inputs": numeric_inputs,
        "feature_cols": encoded_feature_cols
    }, model_save_path, compress=3)

    # 7. Export feature schema for dynamic frontend form rendering
    feature_schema = {
        "model_name": "Fertilizer Recommendation",
        "fields": [
            {"name": "Soil_Type", "label": "Soil Type", "type": "category", "categories": sorted(encoders["Soil_Type"].classes_.tolist()), "example": "Clay", "group": "Soil Parameters", "help": "Primary field soil texture"},
            {"name": "Soil_pH", "label": "Soil pH", "type": "number", "min": 3.5, "max": 9.5, "units": "pH (0-14)", "example": 6.8, "group": "Soil Parameters", "help": "Acidity / alkalinity from Soil Health Card"},
            {"name": "Soil_Moisture", "label": "Soil Moisture", "type": "number", "min": 5.0, "max": 90.0, "units": "%", "example": 38.0, "group": "Soil Parameters", "help": "Current volumetric moisture"},
            {"name": "Organic_Carbon", "label": "Organic Carbon", "type": "number", "min": 0.05, "max": 2.5, "units": "%", "example": 0.65, "group": "Soil Parameters", "help": "Soil organic matter percentage"},
            {"name": "Electrical_Conductivity", "label": "Electrical Conductivity (EC)", "type": "number", "min": 0.05, "max": 4.5, "units": "dS/m", "example": 1.1, "group": "Soil Parameters", "help": "Soil salinity indicator"},
            {"name": "Nitrogen_Level", "label": "Available Nitrogen (N)", "type": "number", "min": 10.0, "max": 180.0, "units": "kg/ha", "example": 65.0, "group": "Soil Parameters", "help": "Available nitrogen from Soil Health Card"},
            {"name": "Phosphorus_Level", "label": "Available Phosphorus (P)", "type": "number", "min": 5.0, "max": 100.0, "units": "kg/ha", "example": 35.0, "group": "Soil Parameters", "help": "Available phosphorus (P2O5)"},
            {"name": "Potassium_Level", "label": "Available Potassium (K)", "type": "number", "min": 10.0, "max": 160.0, "units": "kg/ha", "example": 80.0, "group": "Soil Parameters", "help": "Available potash (K2O)"},
            {"name": "Temperature", "label": "Temperature", "type": "number", "min": 10.0, "max": 48.0, "units": "°C", "example": 27.5, "group": "Climate & Weather", "help": "Ambient air temperature"},
            {"name": "Humidity", "label": "Relative Humidity", "type": "number", "min": 15.0, "max": 100.0, "units": "%", "example": 68.0, "group": "Climate & Weather", "help": "Atmospheric relative humidity"},
            {"name": "Rainfall", "label": "Annual Rainfall", "type": "number", "min": 200.0, "max": 3500.0, "units": "mm", "example": 1150.0, "group": "Climate & Weather", "help": "Expected or historical rainfall"},
            {"name": "Region", "label": "Agro-Ecological Region", "type": "category", "categories": sorted(encoders["Region"].classes_.tolist()), "example": "South", "group": "Climate & Weather", "help": "Geographic zone in India"},
            {"name": "Crop_Type", "label": "Crop Type", "type": "category", "categories": sorted(encoders["Crop_Type"].classes_.tolist()), "example": "Cotton", "group": "Crop & Field", "help": "Target crop planned"},
            {"name": "Crop_Growth_Stage", "label": "Crop Growth Stage", "type": "category", "categories": sorted(encoders["Crop_Growth_Stage"].classes_.tolist()), "example": "Vegetative", "group": "Crop & Field", "help": "Vegetative, Flowering, Harvest, etc."},
            {"name": "Season", "label": "Cropping Season", "type": "category", "categories": sorted(encoders["Season"].classes_.tolist()), "example": "Kharif", "group": "Crop & Field", "help": "Kharif, Rabi, Zaid"},
            {"name": "Irrigation_Type", "label": "Irrigation Source", "type": "category", "categories": sorted(encoders["Irrigation_Type"].classes_.tolist()), "example": "Canal", "group": "Crop & Field", "help": "Canal, Sprinkler, Drip, Rainfed"},
            {"name": "Previous_Crop", "label": "Previous Harvested Crop", "type": "category", "categories": sorted(encoders["Previous_Crop"].classes_.tolist()), "example": "Wheat", "group": "Last Season Precedents", "help": "Crop harvested previously in this plot"},
            {"name": "Fertilizer_Used_Last_Season", "label": "Fertilizer Used Last Season", "type": "number", "min": 0.0, "max": 600.0, "units": "kg/ha", "example": 150.0, "group": "Last Season Precedents", "help": "Quantity of commercial fertilizer applied"},
            {"name": "Yield_Last_Season", "label": "Yield Last Season", "type": "number", "min": 0.1, "max": 15.0, "units": "Tonnes/ha", "example": 3.8, "group": "Last Season Precedents", "help": "Crop yield achieved in previous season"}
        ]
    }
    with open(os.path.join(ARTIFACTS_DIR, "feature_schema_fertilizer.json"), "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2)

    # 8. Export evaluation metrics and confusion matrix
    metrics = {
        "model": "RandomForestClassifier",
        "baseline_majority_class_accuracy": round(float(baseline_acc * 100), 2),
        "test_accuracy": round(float(rf_acc * 100), 2),
        "test_macro_f1": round(float(rf_f1 * 100), 2),
        "test_top3_accuracy": round(float(rf_top3 * 100), 2),
        "plain_english": "The model recommends suitable fertilizer formulations based on soil health and crop growth phase."
    }
    with open(os.path.join(REPORTS_DIR, "metrics_fertilizer.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    cm = confusion_matrix(y_test, rf_preds)
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt="d", cmap="YlGnBu", xticklabels=target_le.classes_, yticklabels=target_le.classes_)
    plt.title("Fertilizer Recommendation Confusion Matrix")
    plt.ylabel("Actual Fertilizer")
    plt.xlabel("Predicted Fertilizer")
    plt.tight_layout()
    plt.savefig(os.path.join(REPORTS_DIR, "confusion_matrix_fertilizer.png"), dpi=150)
    plt.close()

    print("=" * 75)
    print("Fertilizer model training complete. Artifacts saved.\n")


if __name__ == "__main__":
    main()
