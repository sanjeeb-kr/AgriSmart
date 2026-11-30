"""
scripts/01_load_locations.py
Builds Location master list from the APY file (state_name, district_name, title-cased).
Adds spellings found in Crop and Mandi files through place_aliases.json.
Prints unmatched names and summary stats.
"""
import os
import re
import json
import pandas as pd
from app.database import SessionLocal, engine, Base
from app.models import Location

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")
KNOWLEDGE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "knowledge")

def normalize_text(text: str) -> str:
    """Normalise State/District: lowercase, remove non-letters"""
    if not isinstance(text, str):
        return ""
    return re.sub(r"[^a-z]", "", text.strip().lower())

def clean_display_name(text: str) -> str:
    """Cleans extra spaces and title cases a location name"""
    if not isinstance(text, str):
        return ""
    return " ".join(text.strip().split()).title()

def main():
    print("="*70)
    print("STARTING SCRIPT 01: LOAD LOCATIONS")
    print("="*70)
    
    # Ensure tables exist
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        # Load place aliases
        alias_file = os.path.join(KNOWLEDGE_DIR, "place_aliases.json")
        district_aliases = {}
        state_aliases = {}
        if os.path.exists(alias_file):
            with open(alias_file, "r", encoding="utf-8") as f:
                alias_data = json.load(f)
                district_aliases = alias_data.get("district_aliases", {})
                state_aliases = alias_data.get("state_aliases", {})
        
        # 1. Read APY dataset (India APY, district-wise)
        apy_file = os.path.join(DATA_DIR, "crop-wise-area-production-yield.csv")
        if not os.path.exists(apy_file):
            print(f"Error: APY file not found at {apy_file}")
            return
            
        print(f"Reading locations from: {os.path.basename(apy_file)}")
        # Only read state_name and district_name
        apy_df = pd.read_csv(apy_file, usecols=["state_name", "district_name"])
        apy_df["state_name"] = apy_df["state_name"].astype(str).str.strip()
        apy_df["district_name"] = apy_df["district_name"].astype(str).str.strip()
        
        # Drop duplicates and blank names
        apy_pairs = apy_df.drop_duplicates().dropna()
        print(f"Distinct state-district pairs in APY file: {len(apy_pairs)}")
        
        location_dict = {} # key: (norm_state, norm_district), value: (display_state, display_district)
        
        for _, row in apy_pairs.iterrows():
            st_raw = row["state_name"]
            dist_raw = row["district_name"]
            
            if not st_raw or not dist_raw or dist_raw.lower() in ("nan", "none", "total"):
                continue
                
            st_display = clean_display_name(st_raw)
            dist_display = clean_display_name(dist_raw)
            
            norm_st = normalize_text(st_display)
            norm_dist = normalize_text(dist_display)
            
            # Apply aliases if matched
            if norm_dist in district_aliases:
                dist_display = clean_display_name(district_aliases[norm_dist])
                norm_dist = normalize_text(dist_display)
                
            if norm_st in state_aliases:
                st_display = clean_display_name(state_aliases[norm_st])
                norm_st = normalize_text(st_display)
                
            key = (norm_st, norm_dist)
            if key not in location_dict:
                location_dict[key] = (st_display, dist_display)
                
        print(f"Unique canonical locations from APY: {len(location_dict)}")
        
        # 2. Check locations from Mandi parquet file
        mandi_file = os.path.join(DATA_DIR, "mandi_daily_2025.parquet")
        if os.path.exists(mandi_file):
            print(f"Cross-referencing locations with Mandi dataset: {os.path.basename(mandi_file)}")
            mandi_df = pd.read_parquet(mandi_file, columns=["State", "District"]).drop_duplicates()
            unmatched_mandi = []
            
            for _, row in mandi_df.iterrows():
                st_raw = str(row["State"]).strip()
                dist_raw = str(row["District"]).strip()
                if not st_raw or not dist_raw:
                    continue
                    
                st_display = clean_display_name(st_raw)
                dist_display = clean_display_name(dist_raw)
                norm_st = normalize_text(st_display)
                norm_dist = normalize_text(dist_display)
                
                if norm_dist in district_aliases:
                    dist_display = clean_display_name(district_aliases[norm_dist])
                    norm_dist = normalize_text(dist_display)
                if norm_st in state_aliases:
                    st_display = clean_display_name(state_aliases[norm_st])
                    norm_st = normalize_text(st_display)
                    
                key = (norm_st, norm_dist)
                if key not in location_dict:
                    # Also include mandi locations so cascading dropdowns in /market match mandi records perfectly
                    location_dict[key] = (st_display, dist_display)
                    unmatched_mandi.append(f"{dist_display} ({st_display})")
                    
            if unmatched_mandi:
                print(f"Added {len(unmatched_mandi)} additional location variations found in Mandi dataset.")
                print(f"Sample added locations: {', '.join(unmatched_mandi[:10])}")
                
        # 3. Insert into Database
        print("Inserting locations into PostgreSQL...")
        existing_locs = {
            (normalize_text(l.state), normalize_text(l.district))
            for l in db.query(Location.state, Location.district).all()
        }
        
        new_records = []
        for (norm_st, norm_dist), (disp_st, disp_dist) in sorted(location_dict.items()):
            if (norm_st, norm_dist) not in existing_locs:
                new_records.append(Location(state=disp_st, district=disp_dist))
                existing_locs.add((norm_st, norm_dist))
                
        if new_records:
            db.bulk_save_objects(new_records)
            db.commit()
            print(f"Successfully inserted {len(new_records)} locations into database.")
        else:
            print("Locations already present in database.")
            
        total_in_db = db.query(Location).count()
        total_states = db.query(Location.state).distinct().count()
        print(f"DATABASE SUMMARY: {total_in_db} total districts across {total_states} states/UTs.")
        
    finally:
        db.close()
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
