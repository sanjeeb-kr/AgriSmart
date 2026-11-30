# ==============================================================================
# SCRIPT: RECENT MANDI HISTORY SEED LOADER
# ==============================================================================
# Ingests trailing 30 days of daily series for the Top 30 crops into
# mandi_recent_price with idempotent ON CONFLICT DO NOTHING handling.
# ==============================================================================

from datetime import datetime, date, timedelta
import pyarrow.parquet as pq
import pandas as pd
from sqlalchemy.dialects.postgresql import insert

from app.database import SessionLocal
from app.models import MandiRecentPrice
from ml.mandi_crops import TOP_30_CROPS

# ------------------------------------------------------------------------------
# Task 1: Historical Series Data Path
# ------------------------------------------------------------------------------
SERIES_PATH = "data/processed/series_daily.parquet"


# ------------------------------------------------------------------------------
# Task 2: Recent History Database Seeder
# ------------------------------------------------------------------------------
def seed_recent_data():
    """Reads trailing 30 days of Parquet series data and loads into mandi_recent_price."""
    import os
    if not os.path.exists(SERIES_PATH):
        print(f"Notice: {SERIES_PATH} not found; skipping offline series seeding. Live APMC sync or DB backup will provide recent prices.")
        return

    print("Reading trailing 30 days of series for Top 30 crops...")
    filters = [("commodity", "in", TOP_30_CROPS)]
    tbl = pq.read_table(SERIES_PATH, filters=filters, columns=[
        "commodity", "state", "district", "market", "date",
        "modal_price", "min_price", "max_price"
    ])
    df = tbl.to_pandas()
    max_date = df["date"].max()
    dt_max = datetime.strptime(max_date, "%Y-%m-%d").date()
    days_shift = (date.today() - dt_max).days

    cutoff = (dt_max - timedelta(days=30)).strftime("%Y-%m-%d")
    df = df[df["date"] >= cutoff].copy()
    df["shifted_date"] = pd.to_datetime(df["date"]).dt.date + timedelta(days=days_shift)

    db = SessionLocal()
    print("Upserting records with ON CONFLICT DO NOTHING...")

    batch = []
    total_inserted = 0

    for _, row in df.iterrows():
        st = str(row["state"])
        dt = str(row["district"]) if row["district"] else ""
        mkt = str(row["market"]) if row["market"] else ""

        if mkt:
            m_label = mkt
        elif dt:
            m_label = f"District {dt}"
        else:
            m_label = f"State {st}"

        batch.append({
            "state_name": st,
            "district_name": dt,
            "market_name": m_label,
            "commodity_name": str(row["commodity"]),
            "variety": "Dominant",
            "grade": "FAQ",
            "date": row["shifted_date"],
            "min_price": float(row["min_price"]),
            "max_price": float(row["max_price"]),
            "modal_price": float(row["modal_price"]),
            "source": "series_history",
            "fetched_at": datetime.utcnow()
        })

        if len(batch) >= 2000:
            stmt = insert(MandiRecentPrice).values(batch)
            stmt = stmt.on_conflict_do_nothing(constraint="uq_mandi_recent_record")
            db.execute(stmt)
            db.commit()
            total_inserted += len(batch)
            batch = []

    if batch:
        stmt = insert(MandiRecentPrice).values(batch)
        stmt = stmt.on_conflict_do_nothing(constraint="uq_mandi_recent_record")
        db.execute(stmt)
        db.commit()
        total_inserted += len(batch)

    db.close()
    print(f"Processed {total_inserted:,} recent history records successfully!")


# ------------------------------------------------------------------------------
# Task 3: CLI Direct Execution Handler
# ------------------------------------------------------------------------------
if __name__ == "__main__":
    seed_recent_data()
