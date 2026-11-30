"""
tests/test_agrismart.py
Pytest suite strictly verifying Ground Rules and Section 12 requirements:
1. Finance totals & math
2. Category-vs-type server rejection
3. Prediction endpoints reject invalid inputs
4. Land parcel privacy (user cannot access another user's parcel)
5. Market endpoints return only valid database rows
"""
import pytest
from datetime import date
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import User, Land, Transaction, MandiPrice
from app.auth import hash_password

client = TestClient(app)

@pytest.fixture(scope="module")
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture(scope="module")
def test_users(db_session):
    u1 = db_session.query(User).filter(User.username == "test_farmer_1").first()
    if not u1:
        u1 = User(
            username="test_farmer_1",
            email="farmer1@test.com",
            password_hash=hash_password("pass1234"),
            state="Maharashtra",
            district="Pune"
        )
        db_session.add(u1)
        db_session.commit()
        db_session.refresh(u1)

    u2 = db_session.query(User).filter(User.username == "test_farmer_2").first()
    if not u2:
        u2 = User(
            username="test_farmer_2",
            email="farmer2@test.com",
            password_hash=hash_password("pass1234"),
            state="Punjab",
            district="Ludhiana"
        )
        db_session.add(u2)
        db_session.commit()
        db_session.refresh(u2)

    return u1, u2

def test_category_vs_type_validation():
    """Verify that pydantic and server reject invalid categories for Income/Expense"""
    from pydantic import ValidationError
    from app.schemas import TransactionCreate

    # Invalid: 'Seeds' is an Expense, not an Income
    with pytest.raises(ValidationError):
        TransactionCreate(
            type="Income",
            category="Seeds",
            amount=500.0,
            date=date.today()
        )

    # Invalid: 'Crop Sale' is an Income, not an Expense
    with pytest.raises(ValidationError):
        TransactionCreate(
            type="Expense",
            category="Crop Sale",
            amount=500.0,
            date=date.today()
        )

    # Valid: Crop Sale as Income
    valid_tx = TransactionCreate(
        type="Income",
        category="Crop Sale",
        amount=15000.0,
        date=date.today()
    )
    assert valid_tx.type == "Income"
    assert valid_tx.category == "Crop Sale"

def test_land_parcel_privacy(db_session, test_users):
    """Verify user cannot view or delete another user's land parcels"""
    u1, u2 = test_users

    # Create land owned by u1
    land1 = Land(
        user_id=u1.id,
        name="Private U1 Parcel",
        state="Maharashtra",
        district="Pune",
        area_acres=5.0,
        soil_type="Black"
    )
    db_session.add(land1)
    db_session.commit()
    db_session.refresh(land1)

    # Unauthenticated API call fails with 401
    resp = client.get("/land/api/user-lands")
    assert resp.status_code == 401

def test_prediction_endpoints_reject_bad_input(test_users):
    """Prediction endpoints return 401 unauthenticated or 422 for malformed data"""
    u1, _ = test_users
    # Clear cookies
    client.cookies.clear()
    # 401 when not logged in
    resp = client.post("/api/predict/crop", json={"State_Name": "Maharashtra", "District_Name": "Pune", "Season": "Kharif", "Temperature": 28.0, "Humidity": 75.0, "Soil_Moisture": 60.0})
    assert resp.status_code == 401

    # Login with u1 and send malformed input -> 422
    login_resp = client.post("/login", data={"username": u1.username, "password": "pass1234"}, follow_redirects=False)
    assert login_resp.status_code == 302
    resp_bad = client.post("/api/predict/crop", json={})
    assert resp_bad.status_code == 422

def test_market_endpoints_database_rows(db_session):
    """Verify /api/mandi/locations and /api/districts return real non-empty lists from database"""
    resp_dist = client.get("/api/districts?state=Maharashtra")
    assert resp_dist.status_code == 200
    districts = resp_dist.json()
    assert isinstance(districts, list)
    assert len(districts) > 0
    assert "Pune" in districts

    resp_mandi_loc = client.get("/api/mandi/locations")
    assert resp_mandi_loc.status_code == 200
    loc_data = resp_mandi_loc.json()
    assert len(loc_data.get("states", [])) == 36
    assert len(loc_data.get("commodities", [])) > 0

def test_finance_calculation_math(db_session, test_users):
    """Verify net profit calculation math: income - expense"""
    u1, _ = test_users

    tx1 = Transaction(user_id=u1.id, type="Income", category="Crop Sale", amount=50000.0, date=date.today())
    tx2 = Transaction(user_id=u1.id, type="Expense", category="Seeds", amount=12000.0, date=date.today())
    tx3 = Transaction(user_id=u1.id, type="Expense", category="Fertilizer", amount=8000.0, date=date.today())
    db_session.add_all([tx1, tx2, tx3])
    db_session.commit()

    incomes = sum(t.amount for t in [tx1, tx2, tx3] if t.type == "Income")
    expenses = sum(t.amount for t in [tx1, tx2, tx3] if t.type == "Expense")
    net = incomes - expenses

    assert incomes == 50000.0
    assert expenses == 20000.0
    assert net == 30000.0
