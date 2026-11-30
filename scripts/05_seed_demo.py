"""
scripts/05_seed_demo.py
Seeds demo user (demo / demo12345), 2 land parcels, and 10 realistic financial transactions.
"""
from datetime import date, timedelta
from app.database import SessionLocal, engine, Base
from app.models import User, Land, Transaction
from app.auth import hash_password

def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("Checking/seeding demo user...")
        demo_user = db.query(User).filter(User.username == "demo").first()
        if not demo_user:
            demo_user = User(
                username="demo",
                email="demo@agrismart.org",
                password_hash=hash_password("demo12345"),
                is_admin=False,
                state="Maharashtra",
                district="Pune",
                default_city="Pune"
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)
            print("Created demo user: username='demo', password='demo12345'")
        else:
            print("Demo user already exists.")

        # Seed 2 lands
        lands = db.query(Land).filter(Land.user_id == demo_user.id).all()
        if not lands:
            land1 = Land(
                user_id=demo_user.id,
                name="Shivaji Nagar Farm (North Block)",
                state="Maharashtra",
                district="Pune",
                area_acres=4.5,
                soil_type="Black",
                current_crop="Soyabean"
            )
            land2 = Land(
                user_id=demo_user.id,
                name="Riverside Orchard & Pulses",
                state="Maharashtra",
                district="Pune",
                area_acres=2.5,
                soil_type="Loamy",
                current_crop="Wheat"
            )
            db.add_all([land1, land2])
            db.commit()
            db.refresh(land1)
            db.refresh(land2)
            lands = [land1, land2]
            print("Created 2 demo land parcels (Total 7.0 Acres).")

        # Seed 10 realistic transactions
        tx_count = db.query(Transaction).filter(Transaction.user_id == demo_user.id).count()
        if tx_count == 0:
            today = date.today()
            sample_txs = [
                # Incomes
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Income",
                    category="Crop Sale",
                    amount=84500.0,
                    date=today - timedelta(days=60),
                    description="Sold 22 quintals of Soyabean at Pune APMC mandi"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[1].id,
                    type="Income",
                    category="Crop Sale",
                    amount=52000.0,
                    date=today - timedelta(days=25),
                    description="Sold 18 quintals of Wheat directly to local miller"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=None,
                    type="Income",
                    category="Government Subsidy",
                    amount=2000.0,
                    date=today - timedelta(days=40),
                    description="PM-KISAN DBT installment credit"
                ),
                # Expenses
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Expense",
                    category="Seeds",
                    amount=6500.0,
                    date=today - timedelta(days=85),
                    description="Certified JS-335 Soyabean certified seeds purchase"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Expense",
                    category="Fertilizer",
                    amount=8200.0,
                    date=today - timedelta(days=70),
                    description="DAP (4 bags) and Zinc Sulphate basal dose"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Expense",
                    category="Labour",
                    amount=12000.0,
                    date=today - timedelta(days=65),
                    description="Manual weeding and spray labour charges"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[1].id,
                    type="Expense",
                    category="Seeds",
                    amount=4200.0,
                    date=today - timedelta(days=45),
                    description="Lok-1 Wheat seed bags from Krishi Kendra"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[1].id,
                    type="Expense",
                    category="Irrigation",
                    amount=3500.0,
                    date=today - timedelta(days=35),
                    description="Electricity bill for tubewell irrigation pump"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Expense",
                    category="Equipment",
                    amount=7500.0,
                    date=today - timedelta(days=15),
                    description="Tractor rental for post-harvest harrowing and tillage"
                ),
                Transaction(
                    user_id=demo_user.id,
                    land_id=lands[0].id,
                    type="Expense",
                    category="Transport",
                    amount=3000.0,
                    date=today - timedelta(days=10),
                    description="Trolley freight charges to transport produce to mandi"
                )
            ]
            db.add_all(sample_txs)
            db.commit()
            print("Created 10 demo transactions (Income & Expense).")
        else:
            print("Demo transactions already present.")

        print("Demo seeding complete!")
    finally:
        db.close()

if __name__ == "__main__":
    main()
