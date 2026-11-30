"""
scripts/03_seed_knowledge.py
Seeds CropCalendar, RotationRule, LandPrepGuide into PostgreSQL database.
Adds disclaimer: 'Advisory only, confirm with your local Krishi Vigyan Kendra'.
"""
import os
import json
from app.database import SessionLocal, engine, Base
from app.models import CropCalendar, RotationRule, LandPrepGuide

KNOWLEDGE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "knowledge")
DISCLAIMER = "\n\nAdvisory only, confirm with your local Krishi Vigyan Kendra (KVK)."

def seed_calendar(db):
    path = os.path.join(KNOWLEDGE_DIR, "crop_calendar.json")
    if not os.path.exists(path):
        print(f"File not found: {path}")
        return
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    count = 0
    for item in data:
        existing = db.query(CropCalendar).filter(
            CropCalendar.crop == item["crop"],
            CropCalendar.region == item["region"],
            CropCalendar.season == item["season"]
        ).first()
        if not existing:
            rec = CropCalendar(
                crop=item["crop"],
                region=item["region"],
                season=item["season"],
                sowing_time=item["sowing_time"],
                harvest_time=item["harvest_time"],
                duration_days=item["duration_days"],
                best_soil=item["best_soil"]
            )
            db.add(rec)
            count += 1
    db.commit()
    print(f"Seeded {count} CropCalendar entries.")

def seed_rotation(db):
    path = os.path.join(KNOWLEDGE_DIR, "rotation_rules.json")
    if not os.path.exists(path):
        print(f"File not found: {path}")
        return
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    count = 0
    for item in data:
        existing = db.query(RotationRule).filter(RotationRule.crop == item["crop"]).first()
        reason_with_disclaimer = item["reason"]
        if "Advisory only" not in reason_with_disclaimer:
            reason_with_disclaimer += DISCLAIMER
            
        if not existing:
            rec = RotationRule(
                crop=item["crop"],
                next_crops=item["next_crops"],
                reason=reason_with_disclaimer
            )
            db.add(rec)
            count += 1
    db.commit()
    print(f"Seeded {count} RotationRule entries.")

def seed_land_prep(db):
    path = os.path.join(KNOWLEDGE_DIR, "land_prep.json")
    if not os.path.exists(path):
        print(f"File not found: {path}")
        return
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    count = 0
    for item in data:
        existing = db.query(LandPrepGuide).filter(
            LandPrepGuide.soil_type == item["soil_type"],
            LandPrepGuide.crop == item["crop"]
        ).first()
        
        soil_note = item.get("soil_note", "")
        if "Advisory only" not in soil_note:
            soil_note = (soil_note + DISCLAIMER).strip()
            
        if not existing:
            rec = LandPrepGuide(
                soil_type=item["soil_type"],
                crop=item["crop"],
                steps=item["steps"],
                soil_note=soil_note
            )
            db.add(rec)
            count += 1
    db.commit()
    print(f"Seeded {count} LandPrepGuide entries.")

def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("Seeding Knowledge Base tables...")
        seed_calendar(db)
        seed_rotation(db)
        seed_land_prep(db)
        print("Knowledge Base seeding completed successfully.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
