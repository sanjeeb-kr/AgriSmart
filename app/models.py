# ==============================================================================
# MODULE: SQLALCHEMY ORM DATA MODELS
# ==============================================================================
# Defines database schema across users, farm plots, mandi records, advisory,
# financial ledgers, and machine learning audit logs.
# ==============================================================================

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime,
    ForeignKey, Text, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from app.database import Base


# ------------------------------------------------------------------------------
# Task 1: Core User Profile & Authentication Model
# ------------------------------------------------------------------------------
class User(Base):
    """User account model storing authentication credentials and profile locations."""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    state = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    default_city = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Associated relations
    lands = relationship("Land", back_populates="owner", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    prediction_logs = relationship("PredictionLog", back_populates="user", cascade="all, delete-orphan")


# ------------------------------------------------------------------------------
# Task 2: Normalized Location Master Model
# ------------------------------------------------------------------------------
class Location(Base):
    """Normalized master table of Indian States and Districts."""
    __tablename__ = "locations"
    
    id = Column(Integer, primary_key=True, index=True)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    
    __table_args__ = (
        UniqueConstraint("state", "district", name="uq_state_district"),
    )


# ------------------------------------------------------------------------------
# Task 3: Farm Plot Management Model
# ------------------------------------------------------------------------------
class Land(Base):
    """User registered farm plot specifying soil classification and standing crop."""
    __tablename__ = "lands"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    district = Column(String(100), nullable=False)
    area_acres = Column(Float, nullable=False)
    soil_type = Column(String(50), nullable=False)
    current_crop = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    owner = relationship("User", back_populates="lands")
    transactions = relationship("Transaction", back_populates="land")


# ------------------------------------------------------------------------------
# Task 4: Historical Mandi Prices Models
# ------------------------------------------------------------------------------
class MandiPrice(Base):
    """Raw Mandi daily market records from government portal."""
    __tablename__ = "mandi_prices"
    
    id = Column(Integer, primary_key=True, index=True)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    market = Column(String(150), nullable=False, index=True)
    commodity = Column(String(100), nullable=False, index=True)
    variety = Column(String(100), nullable=True)
    grade = Column(String(50), nullable=True)
    arrival_date = Column(Date, nullable=False, index=True)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        Index("idx_mandi_lookup", "state", "commodity", "arrival_date"),
        Index("idx_mandi_market_comm", "market", "commodity"),
    )


class PriceDaily(Base):
    """Aggregated daily prices structured for multi-level forecasting."""
    __tablename__ = "price_daily"
    
    id = Column(Integer, primary_key=True, index=True)
    level = Column(String(20), nullable=False, index=True)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=True, index=True)
    market = Column(String(150), nullable=True, index=True)
    commodity = Column(String(100), nullable=False, index=True)
    variety = Column(String(100), nullable=True)
    date = Column(Date, nullable=False, index=True)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    obs_count = Column(Integer, default=1, nullable=False)
    
    __table_args__ = (
        UniqueConstraint("level", "state", "district", "market", "commodity", "date", name="uq_price_daily_series"),
        Index("idx_price_daily_lookup", "level", "state", "commodity", "date"),
    )


# ------------------------------------------------------------------------------
# Task 5: Farm Financial Bookkeeping Model
# ------------------------------------------------------------------------------
class Transaction(Base):
    """Income and expense financial log records for registered farmers."""
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    land_id = Column(Integer, ForeignKey("lands.id", ondelete="SET NULL"), nullable=True)
    type = Column(String(20), nullable=False)
    category = Column(String(50), nullable=False)
    amount = Column(Float, nullable=False)
    date = Column(Date, nullable=False, default=date.today)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    user = relationship("User", back_populates="transactions")
    land = relationship("Land", back_populates="transactions")
    
    __table_args__ = (
        Index("idx_tx_user_date", "user_id", "date"),
    )


# ------------------------------------------------------------------------------
# Task 6: Master Geographic & Mandi Entity Hierarchy Models
# ------------------------------------------------------------------------------
class MandiState(Base):
    """Indian States and Union Territories with normalized naming."""
    __tablename__ = "mandi_states"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)

    districts = relationship("MandiDistrict", back_populates="state", cascade="all, delete-orphan")


class MandiDistrict(Base):
    """Districts under state jurisdiction with clean names."""
    __tablename__ = "mandi_districts"

    id = Column(Integer, primary_key=True, index=True)
    state_id = Column(Integer, ForeignKey("mandi_states.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)

    state = relationship("MandiState", back_populates="districts")
    markets = relationship("MandiMarket", back_populates="district", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("state_id", "name", name="uq_state_district_clean"),
        Index("idx_mandi_district_lookup", "state_id", "name"),
    )


class MandiMarket(Base):
    """APMC market yards linked to their respective district."""
    __tablename__ = "mandi_markets"

    id = Column(Integer, primary_key=True, index=True)
    district_id = Column(Integer, ForeignKey("mandi_districts.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(150), nullable=False)

    district = relationship("MandiDistrict", back_populates="markets")

    __table_args__ = (
        UniqueConstraint("district_id", "name", name="uq_district_market_clean"),
        Index("idx_mandi_market_lookup", "district_id", "name"),
    )


class MandiCommodity(Base):
    """Supported agricultural commodities available for price lookups."""
    __tablename__ = "mandi_commodities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    is_top_crop = Column(Boolean, default=False, nullable=False)


# ------------------------------------------------------------------------------
# Task 7: Mandi Historical Fallbacks & Recent APMC Records
# ------------------------------------------------------------------------------
class MandiLastKnown(Base):
    """Historical baseline price records used as reliable price fallbacks."""
    __tablename__ = "mandi_last_known"

    id = Column(Integer, primary_key=True, index=True)
    level = Column(String(20), nullable=False)
    state_name = Column(String(100), nullable=False)
    district_name = Column(String(100), nullable=True)
    market_name = Column(String(150), nullable=True)
    commodity_name = Column(String(100), nullable=False)
    last_date = Column(Date, nullable=False)
    modal_price = Column(Float, nullable=False)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)

    __table_args__ = (
        Index("idx_last_known_lookup", "level", "state_name", "district_name", "market_name", "commodity_name"),
    )


class MandiRecentPrice(Base):
    """Rolling live prices ingested via Dharun API and APMC sync."""
    __tablename__ = "mandi_recent_price"

    id = Column(Integer, primary_key=True, index=True)
    state_name = Column(String(100), nullable=False)
    district_name = Column(String(100), nullable=True)
    market_name = Column(String(150), nullable=True)
    commodity_name = Column(String(100), nullable=False)
    variety = Column(String(100), nullable=True)
    grade = Column(String(50), nullable=True)
    date = Column(Date, nullable=False)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    source = Column(String(50), default="dharun_api", nullable=False)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "state_name", "district_name", "market_name", "commodity_name", "variety", "date",
            name="uq_mandi_recent_record"
        ),
        Index("idx_recent_lookup", "state_name", "district_name", "commodity_name", "date"),
    )


class MandiSyncLog(Base):
    """Audit table logging execution outcomes of periodic sync jobs."""
    __tablename__ = "mandi_sync_log"

    id = Column(Integer, primary_key=True, index=True)
    synced_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String(50), nullable=False)
    records_fetched = Column(Integer, default=0, nullable=False)
    records_inserted = Column(Integer, default=0, nullable=False)
    details = Column(Text, nullable=True)


# ------------------------------------------------------------------------------
# Task 8: Agricultural Knowledge & Government Schemes Models
# ------------------------------------------------------------------------------
class Scheme(Base):
    """Central and State government welfare schemes with criteria."""
    __tablename__ = "schemes"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, unique=True)
    category = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=False)
    benefits = Column(Text, nullable=False)
    eligibility = Column(Text, nullable=False)
    min_land_acres = Column(Float, default=0.0, nullable=False)
    max_land_acres = Column(Float, default=10000.0, nullable=False)
    applicable_states = Column(String(255), default="All", nullable=False)
    official_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)


class CropCalendar(Base):
    """Ideal sowing and harvesting windows mapped per agro-climatic region."""
    __tablename__ = "crop_calendars"
    
    id = Column(Integer, primary_key=True, index=True)
    crop = Column(String(100), nullable=False, index=True)
    region = Column(String(100), nullable=False, index=True)
    season = Column(String(50), nullable=False)
    sowing_time = Column(String(100), nullable=False)
    harvest_time = Column(String(100), nullable=False)
    duration_days = Column(Integer, nullable=False)
    best_soil = Column(String(100), nullable=True)


class RotationRule(Base):
    """Crop rotation sequencing guidelines preventing soil nutrient depletion."""
    __tablename__ = "rotation_rules"
    
    id = Column(Integer, primary_key=True, index=True)
    crop = Column(String(100), nullable=False, unique=True, index=True)
    next_crops = Column(String(255), nullable=False)
    reason = Column(Text, nullable=False)


class LandPrepGuide(Base):
    """Step-by-step land preparation practices per soil category and target crop."""
    __tablename__ = "land_prep_guides"
    
    id = Column(Integer, primary_key=True, index=True)
    soil_type = Column(String(50), nullable=False, index=True)
    crop = Column(String(100), nullable=False, index=True)
    steps = Column(Text, nullable=False)
    soil_note = Column(Text, nullable=True)
    
    __table_args__ = (
        UniqueConstraint("soil_type", "crop", name="uq_soil_crop_prep"),
    )


# ------------------------------------------------------------------------------
# Task 9: Machine Learning Prediction Audit Log Model
# ------------------------------------------------------------------------------
class PredictionLog(Base):
    """Audit records capturing inference inputs and model outputs."""
    __tablename__ = "prediction_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    module = Column(String(50), nullable=False, index=True)
    input_json = Column(Text, nullable=False)
    output_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    user = relationship("User", back_populates="prediction_logs")
    
    __table_args__ = (
        Index("idx_pred_user_module", "user_id", "module"),
    )
