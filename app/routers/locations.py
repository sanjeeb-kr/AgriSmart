# ==============================================================================
# MODULE: LOCATIONS & MASTER DROPDOWNS ROUTER
# ==============================================================================
# Returns unique states, districts, markets, and commodities for frontend forms.
# ==============================================================================

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.database import get_db
from app.models import Location, MandiPrice, MandiState, MandiDistrict

router = APIRouter(prefix="/api", tags=["locations"])


# ------------------------------------------------------------------------------
# Task 1: Master States Retrieval
# ------------------------------------------------------------------------------
@router.get("/states")
def get_states(db: Session = Depends(get_db)):
    """Returns sorted unique states from the canonical MandiState master table."""
    states = [s.name for s in db.query(MandiState).order_by(MandiState.name).all()]
    if states:
        return states
    # Fallback to Location table if MandiState not yet loaded
    fallback = db.query(distinct(Location.state)).order_by(Location.state).all()
    return [s[0] for s in fallback if s[0]]


# ------------------------------------------------------------------------------
# Task 2: Districts Retrieval by State Filter
# ------------------------------------------------------------------------------
@router.get("/districts")
def get_districts(state: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """Returns sorted canonical districts for a chosen state from MandiDistrict."""
    if state and state.lower() != "all" and state.lower() != "all states":
        state_obj = db.query(MandiState).filter(MandiState.name.ilike(state.strip())).first()
        if state_obj:
            d_objs = db.query(MandiDistrict).filter(
                MandiDistrict.state_id == state_obj.id
            ).order_by(MandiDistrict.name).all()
            return [d.name for d in d_objs if d.name]

    # If no state filter or state not found in MandiState, check MandiDistrict or Location
    all_d = db.query(distinct(MandiDistrict.name)).order_by(MandiDistrict.name).all()
    if all_d:
        return [d[0] for d in all_d if d[0]]

    query = db.query(distinct(Location.district))
    if state and state.lower() != "all":
        query = query.filter(Location.state.ilike(state.strip()))
    districts = query.order_by(Location.district).all()
    return [d[0] for d in districts if d[0]]


# ------------------------------------------------------------------------------
# Task 3: Mandi Markets Retrieval by State & District Filter
# ------------------------------------------------------------------------------
@router.get("/markets")
def get_markets(
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Returns distinct APMC market yards for the selected state and district."""
    query = db.query(distinct(MandiPrice.market))
    if state and state.lower() != "all":
        query = query.filter(MandiPrice.state.ilike(state.strip()))
    if district and district.lower() != "all":
        query = query.filter(MandiPrice.district.ilike(district.strip()))
    markets = query.order_by(MandiPrice.market).all()
    return [m[0] for m in markets if m[0]]


# ------------------------------------------------------------------------------
# Task 4: Commodities Retrieval Filtered by Geographic Hierarchy
# ------------------------------------------------------------------------------
@router.get("/commodities")
def get_commodities(
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    market: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Returns distinct agricultural commodities matching cascading filters."""
    query = db.query(distinct(MandiPrice.commodity))
    if state and state.lower() != "all":
        query = query.filter(MandiPrice.state.ilike(state.strip()))
    if district and district.lower() != "all":
        query = query.filter(MandiPrice.district.ilike(district.strip()))
    if market and market.lower() != "all":
        query = query.filter(MandiPrice.market.ilike(market.strip()))
    commodities = query.order_by(MandiPrice.commodity).all()
    return [c[0] for c in commodities if c[0]]
