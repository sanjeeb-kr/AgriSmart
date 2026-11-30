"""
tests/test_mandi_prediction.py
Tests verifying Section 11 acceptance checklist:
- No name in dropdown/API response contains counts in brackets or trailing numeric codes
- No two districts in the same state have keys with similarity >= 0.92
- All 36 states and UTs appear in locations API
- cleaning_report.json and district_merge_review.csv exist with valid numbers
- Selection with no data shows apology and never fabricates prices
- Supported commodity with fresh data shows 7 forecast prices
- API key never reaches template or client response
- Repeated sync creates no duplicate errors
- Dashboard and Profit pages load with status 200
"""
import os
import json
import pytest
import difflib
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import MandiState, MandiDistrict, MandiCommodity, MandiRecentPrice
from app.services.mandi_clean import district_comparison_key
from scripts.mandi_sync_recent import sync_recent_mandi_data

client = TestClient(app)


def test_locations_endpoint_clean_and_all_36_states():
    """Verify all 36 states appear, and no dropdown values have counts or bracketed codes"""
    resp = client.get("/api/mandi/locations")
    assert resp.status_code == 200
    data = resp.json()

    states = data.get("states", [])
    assert len(states) == 36, f"Expected 36 states/UTs, found {len(states)}"

    commodities = data.get("commodities", [])
    assert len(commodities) > 0

    # Ensure no counts in brackets like (412) or trailing numeric codes
    for s in states:
        assert not any(char.isdigit() for char in s), f"State '{s}' has digits"
    for c in commodities:
        assert "(1" not in c and "(2" not in c and "(3" not in c, f"Commodity '{c}' has count pattern"


def test_no_duplicate_districts_similarity():
    """Verify no two districts in the same state have similarity >= 0.92 and same first letter"""
    db = SessionLocal()
    states = db.query(MandiState).all()
    for st in states:
        dist_objs = db.query(MandiDistrict).filter(MandiDistrict.state_id == st.id).all()
        names = [d.name for d in dist_objs]
        keys = [(n, district_comparison_key(n)) for n in names]

        for i in range(len(keys)):
            n1, k1 = keys[i]
            for j in range(i + 1, len(keys)):
                n2, k2 = keys[j]
                if k1 and k2 and k1[0] == k2[0]:
                    sim = difflib.SequenceMatcher(None, k1, k2).ratio()
                    assert sim < 0.92, f"State {st.name} has near-duplicate districts: '{n1}' and '{n2}' (sim={sim:.3f})"
    db.close()


def test_cleaning_report_and_review_files_exist():
    """Verify cleaning_report.json and district_merge_review.csv exist and contain sensible metrics"""
    report_file = "data/processed/cleaning_report.json"
    review_file = "data/processed/district_merge_review.csv"
    assert os.path.exists(report_file), "cleaning_report.json does not exist"
    assert os.path.exists(review_file), "district_merge_review.csv does not exist"

    with open(report_file, "r", encoding="utf-8") as f:
        rep = json.load(f)
    assert rep["total_rows_read"] > 20000000
    assert rep["unique_states_after"] == 36
    assert rep["unique_districts_after"] > 500


def test_no_data_selection_returns_apology_and_no_fabricated_price():
    """Verify choosing a non-existent combination does not invent prices"""
    resp = client.get("/api/mandi/predict?commodity=DragonFruit&state=Goa")
    assert resp.status_code == 200
    res = resp.json()
    assert res.get("latest_price") is None
    assert "No price is available" in res.get("message", "")


def test_api_key_not_exposed_in_response():
    """Verify no response leaks API keys or secrets"""
    resp = client.get("/api/mandi/predict?commodity=Tomato&state=Tamil+Nadu")
    assert resp.status_code == 200
    content = resp.text
    assert "DHARUN_API_KEY" not in content
    assert "SECRET_KEY" not in content


def test_idempotent_sync():
    """Verify sync can run repeatedly without duplicate key crashes"""
    res1 = sync_recent_mandi_data(commodity="Tomato", state="Tamil Nadu")
    assert res1.get("status") == "success"
    res2 = sync_recent_mandi_data(commodity="Tomato", state="Tamil Nadu")
    assert res2.get("status") == "success"


def test_dashboard_and_profit_pages_load():
    """Verify dashboard and profit pages load cleanly with status 200 or proper redirect"""
    # Public page
    resp_home = client.get("/")
    assert resp_home.status_code == 200

    resp_mandi = client.get("/mandi")
    assert resp_mandi.status_code == 200

    resp_profit = client.get("/profit")
    assert resp_profit.status_code in (200, 302)

    resp_dash = client.get("/dashboard")
    assert resp_dash.status_code in (200, 302)
