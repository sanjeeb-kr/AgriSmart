# ==============================================================================
# MODULE: PYDANTIC SCHEMAS & DATA TRANSFER OBJECTS
# ==============================================================================
# Defines request validation models and allowed categories for the platform.
# ==============================================================================

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator

# ------------------------------------------------------------------------------
# Task 1: Allowed Category Constants for Financial Records
# ------------------------------------------------------------------------------
INCOME_CATEGORIES = [
    "Crop Sale",
    "Government Subsidy",
    "Equipment Rental",
    "Dairy / Livestock",
    "Other Income"
]

EXPENSE_CATEGORIES = [
    "Seeds",
    "Fertilizers",
    "Pesticides",
    "Labor",
    "Machinery & Fuel",
    "Irrigation & Electricity",
    "Transport & Packaging",
    "Maintenance",
    "Other Expense"
]


# ------------------------------------------------------------------------------
# Task 2: Land Parcel Request Schemas
# ------------------------------------------------------------------------------
class LandCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    state: str = Field(...)
    district: str = Field(...)
    area_acres: float = Field(..., gt=0)
    soil_type: str = Field(...)
    current_crop: Optional[str] = None


class LandUpdate(BaseModel):
    name: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    area_acres: Optional[float] = None
    soil_type: Optional[str] = None
    current_crop: Optional[str] = None


# ------------------------------------------------------------------------------
# Task 3: Financial Transaction Schemas
# ------------------------------------------------------------------------------
class TransactionCreate(BaseModel):
    land_id: Optional[int] = None
    type: str = Field(..., pattern="^(Income|Expense)$")
    category: str = Field(...)
    amount: float = Field(..., gt=0)
    date: Any = Field(...)
    description: Optional[str] = None

    @field_validator("category")
    @classmethod
    def validate_category_matches_type(cls, v: str, info):
        tx_type = info.data.get("type")
        if tx_type == "Income" and v not in INCOME_CATEGORIES:
            raise ValueError(f"'{v}' is not an allowed category for Income transactions.")
        if tx_type == "Expense" and v not in EXPENSE_CATEGORIES:
            raise ValueError(f"'{v}' is not an allowed category for Expense transactions.")
        return v


# ------------------------------------------------------------------------------
# Task 4: Machine Learning Inference Request Schemas
# ------------------------------------------------------------------------------
class CropPredictRequest(BaseModel):
    State_Name: str
    District_Name: str
    Season: str
    Temperature: float
    Humidity: float
    Soil_Moisture: float


class FertilizerPredictRequest(BaseModel):
    Soil_Type: str
    Crop_Type: str
    Crop_Growth_Stage: str
    Season: str
    Irrigation_Type: str
    Previous_Crop: str
    Region: str
    Soil_pH: float
    Soil_Moisture: float
    Organic_Carbon: float
    Electrical_Conductivity: float
    Nitrogen_Level: float
    Phosphorus_Level: float
    Potassium_Level: float
    Temperature: float
    Humidity: float
    Rainfall: float
    Fertilizer_Used_Last_Season: float
    Yield_Last_Season: float


class YieldPredictRequest(BaseModel):
    state_name: str
    district_name: str
    crop_name: str
    season: str
    year: int
    area: float


# ------------------------------------------------------------------------------
# Task 5: Profit Estimator Request Schema
# ------------------------------------------------------------------------------
class ProfitEstimateRequest(BaseModel):
    land_id: int
    crop_name: str
    season: str
    custom_price: Optional[float] = None
