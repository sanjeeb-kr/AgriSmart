# ==============================================================================
# SCRIPT: LIVE MANDI RECENT DATA SYNC SERVICE
# ==============================================================================
# Fetches live APMC market prices from Dharun India Mandi API and upserts them
# into PostgreSQL mandi_recent_price with audit logging.
# ==============================================================================

import logging
from datetime import datetime
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import MandiRecentPrice, MandiSyncLog
from app.services.mandi_api_client import api_client

logger = logging.getLogger("agrismart.mandi_sync")


# ------------------------------------------------------------------------------
# Task 1: Main Mandi Recent Price Sync Routine
# ------------------------------------------------------------------------------
def sync_recent_mandi_data(
    commodity: str = None,
    state: str = None,
    district: str = None,
    market: str = None,
    db: Session = None
) -> dict:
    """Fetches real-time APMC mandi prices and executes idempotent upsert into PostgreSQL."""
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        total_fetched = 0
        total_inserted = 0

        # Targeted query or broad batch synchronization
        if commodity or state or district or market:
            records = api_client.fetch_prices(
                commodity=commodity,
                state=state,
                district=district,
                market=market,
                max_records=250
            )
            all_records = records
        else:
            all_records = []
            
            gen_records = api_client.fetch_prices(max_records=500)
            if gen_records:
                all_records.extend(gen_records)

            target_crops = ["Tomato", "Onion", "Potato", "Wheat", "Paddy (Dhan) (Common)", "Soyabean", "Mustard", "Apple", "Banana", "Garlic"]
            for comm in target_crops:
                comm_recs = api_client.fetch_prices(commodity=comm, max_records=150)
                if comm_recs:
                    all_records.extend(comm_recs)

        total_fetched = len(all_records)

        # Batch upsert into database table
        for r in all_records:
            try:
                arr_date = datetime.strptime(r["arrival_date"], "%Y-%m-%d").date()
                stmt = insert(MandiRecentPrice).values(
                    state_name=r["state"],
                    district_name=r["district"],
                    market_name=r["market"],
                    commodity_name=r["commodity"],
                    variety=r["variety"],
                    grade=r["grade"],
                    date=arr_date,
                    min_price=r["min_price"],
                    max_price=r["max_price"],
                    modal_price=r["modal_price"],
                    source=r.get("source", "dharun_api"),
                    fetched_at=datetime.utcnow()
                )
                stmt = stmt.on_conflict_do_update(
                    constraint="uq_mandi_recent_record",
                    set_={
                        "modal_price": r["modal_price"],
                        "min_price": r["min_price"],
                        "max_price": r["max_price"],
                        "fetched_at": datetime.utcnow()
                    }
                )
                db.execute(stmt)
                total_inserted += 1
            except Exception as row_err:
                logger.debug(f"Row upsert skip: {row_err}")

        db.commit()

        # Log sync audit event
        sync_log = MandiSyncLog(
            status="success",
            records_fetched=total_fetched,
            records_inserted=total_inserted,
            details=f"Synced {total_fetched} records (inserted/updated {total_inserted})"
        )
        db.add(sync_log)
        db.commit()

        return {
            "status": "success",
            "records_fetched": total_fetched,
            "records_inserted": total_inserted
        }

    except Exception as e:
        db.rollback()
        logger.exception(f"Error during mandi sync: {e}")
        try:
            sync_log = MandiSyncLog(
                status="failed",
                records_fetched=0,
                records_inserted=0,
                details=str(e)
            )
            db.add(sync_log)
            db.commit()
        except Exception:
            pass
        return {"status": "failed", "error": str(e)}

    finally:
        if should_close:
            db.close()


# ------------------------------------------------------------------------------
# Task 2: CLI Direct Invocation Handler
# ------------------------------------------------------------------------------
if __name__ == "__main__":
    print("Running recent mandi sync from Dharun API...")
    res = sync_recent_mandi_data()
    print("Sync Result:", res)
