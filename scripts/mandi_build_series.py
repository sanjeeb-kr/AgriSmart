"""
scripts/mandi_build_series.py
Optimized high-performance pipeline for cleaning 24M+ mandi records.
Uses unique-value caching to avoid repeating Python cleaning logic millions of times.
"""
import re
import os
import glob
import json
import csv
import difflib
import time
from datetime import datetime, date
from collections import defaultdict, Counter

import pyarrow as pa
import pyarrow.parquet as pq
import pandas as pd
import numpy as np

from app.database import SessionLocal, engine
from app.models import (
    Location, MandiState, MandiDistrict, MandiMarket,
    MandiCommodity, MandiLastKnown
)
from app.services.mandi_clean import (
    OFFICIAL_STATES, clean_text_basic, clean_state, clean_district,
    district_comparison_key, clean_market, market_comparison_key,
    clean_commodity
)

DATA_DIR = "data"
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
os.makedirs(PROCESSED_DIR, exist_ok=True)


def main():
    start_total = time.time()
    print("=== STEP 1: Discover Historical Parquet Files ===")
    files = sorted(glob.glob(os.path.join(RAW_DIR, "mandi_daily_*.parquet")) +
                   glob.glob(os.path.join(DATA_DIR, "mandi_daily_*.parquet")))
    print(f"Discovered {len(files)} files: {[os.path.basename(f) for f in files]}")

    cleaning_report = {
        "files_processed": [os.path.basename(f) for f in files],
        "total_rows_read": 0,
        "rows_dropped_unmapped_state": 0,
        "rows_dropped_invalid_price": 0,
        "rows_dropped_invalid_date": 0,
        "rows_dropped_non_dominant_variety": 0,
        "rows_dropped_spikes": 0,
        "rows_retained_cleaned": 0,
        "unmapped_states": Counter(),
        "unique_states_before": 0,
        "unique_states_after": len(OFFICIAL_STATES),
        "unique_districts_before": 0,
        "unique_districts_after": 0,
        "unique_markets_before": 0,
        "unique_markets_after": 0,
        "unique_commodities_before": 0,
        "unique_commodities_after": 0,
    }

    # Pass 1: Collect unique raw entities and aggregate variety counts
    print("\n=== STEP 2: Fast Scan of Unique Entities ===")
    raw_states = set()
    raw_districts = set()
    raw_markets = set()
    raw_commodities = set()
    raw_varieties = set()
    variety_counts = defaultdict(int) # (clean_comm, clean_market, clean_variety) -> count
    comm_frequency = Counter()

    for fpath in files:
        fname = os.path.basename(fpath)
        t0 = time.time()
        print(f"Scanning unique entities in {fname}...")
        tbl = pq.read_table(fpath, columns=["State", "District", "Market", "Commodity", "Variety", "Modal_Price"])
        cleaning_report["total_rows_read"] += len(tbl)

        df = tbl.to_pandas()
        raw_states.update(df["State"].dropna().unique())
        raw_districts.update(df["District"].dropna().unique())
        raw_markets.update(df["Market"].dropna().unique())
        raw_commodities.update(df["Commodity"].dropna().unique())
        raw_varieties.update(df["Variety"].dropna().unique())

        # Group by Commodity, Market, Variety for dominant variety
        valid = df[df["Modal_Price"] > 0]
        agg_v = valid.groupby(["Commodity", "Market", "Variety"]).size()
        for (c, m, v), cnt in agg_v.items():
            variety_counts[(str(c), str(m), str(v))] += cnt

        agg_c = valid.groupby("Commodity").size()
        for c, cnt in agg_c.items():
            comm_frequency[str(c)] += cnt
            
        print(f"Scanned {fname} in {time.time()-t0:.2f}s")

    cleaning_report["unique_states_before"] = len(raw_states)
    cleaning_report["unique_districts_before"] = len(raw_districts)
    cleaning_report["unique_markets_before"] = len(raw_markets)
    cleaning_report["unique_commodities_before"] = len(raw_commodities)

    # Build unique lookup dictionaries
    print("\nBuilding dictionary maps for fast transformation...")
    state_clean_map = {s: clean_state(s) for s in raw_states}
    comm_clean_map = {c: clean_commodity(c) for c in raw_commodities}
    mkt_clean_map = {m: clean_market(m) for m in raw_markets}
    var_clean_map = {v: clean_text_basic(v) or "Other" for v in raw_varieties}

    # Clean dominant variety lookup
    clean_var_counts = defaultdict(Counter)
    for (raw_c, raw_m, raw_v), cnt in variety_counts.items():
        cc = comm_clean_map.get(raw_c)
        cm = mkt_clean_map.get(raw_m)
        cv = var_clean_map.get(raw_v, "Other")
        if cc and cm:
            clean_var_counts[(cc, cm)][cv] += cnt

    dominant_variety_map = {}
    with open(os.path.join(PROCESSED_DIR, "dominant_variety.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["commodity", "market", "dominant_variety", "report_count"])
        for (cc, cm), v_counter in clean_var_counts.items():
            best_v, cnt = v_counter.most_common(1)[0]
            dominant_variety_map[(cc, cm)] = best_v
            writer.writerow([cc, cm, best_v, cnt])
    print(f"Dominant varieties saved ({len(dominant_variety_map):,} commodity-market pairs).")

    # Clean commodity counts
    clean_comm_counts = Counter()
    for raw_c, cnt in comm_frequency.items():
        cc = comm_clean_map.get(raw_c)
        if cc:
            clean_comm_counts[cc] += cnt

    # District resolution & merge review
    print("\n=== STEP 3: District Similarity Analysis & Review Export ===")
    dist_clean_map = {}
    dist_by_state = defaultdict(Counter)
    for d in raw_districts:
        cd = clean_district(d)
        dist_clean_map[d] = cd

    # Cross-tabulate states and districts to analyze per-state districts
    for fpath in files[:2]:
        df = pq.read_table(fpath, columns=["State", "District"]).to_pandas()
        for (st, dt), cnt in df.groupby(["State", "District"]).size().items():
            cs = state_clean_map.get(st)
            cd = dist_clean_map.get(dt)
            if cs and cd:
                dist_by_state[cs][cd] += cnt

    district_merges = {}
    review_pairs = []
    for state, d_counter in dist_by_state.items():
        distinct_d = sorted(d_counter.keys(), key=lambda x: d_counter[x], reverse=True)
        visited = set()
        for i, d1 in enumerate(distinct_d):
            if d1 in visited:
                continue
            k1 = district_comparison_key(d1)
            visited.add(d1)
            district_merges[(state, d1)] = d1

            for j in range(i + 1, len(distinct_d)):
                d2 = distinct_d[j]
                if d2 in visited:
                    continue
                k2 = district_comparison_key(d2)
                if k1 and k2 and k1[0] == k2[0]:
                    sim = difflib.SequenceMatcher(None, k1, k2).ratio()
                    if sim >= 0.92:
                        district_merges[(state, d2)] = d1
                        visited.add(d2)
                    elif 0.80 <= sim < 0.92:
                        review_pairs.append([state, d1, d2, round(sim, 3), d_counter[d1], d_counter[d2]])

    review_path = os.path.join(PROCESSED_DIR, "district_merge_review.csv")
    with open(review_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["state", "district_1", "district_2", "similarity", "count_1", "count_2"])
        for row in review_pairs:
            writer.writerow(row)
    print(f"Exported {len(review_pairs)} borderline district pairs to {review_path}")

    # Build Master Tables in DB
    print("\n=== STEP 4: Build Master Tables (States, Districts, Markets, Commodities) ===")
    db = SessionLocal()
    existing_locations = db.query(Location).all()
    all_districts_by_state = defaultdict(set)
    for state, d_counter in dist_by_state.items():
        for d in d_counter:
            canon = district_merges.get((state, d), d)
            all_districts_by_state[state].add(canon)

    for loc in existing_locations:
        cs = clean_state(loc.state)
        if cs:
            cd = clean_district(loc.district, state=cs)
            if cd:
                all_districts_by_state[cs].add(cd)

    cleaning_report["unique_districts_after"] = sum(len(s) for s in all_districts_by_state.values())

    # Populate MandiState
    db.query(MandiState).delete()
    state_obj_map = {}
    for s_name in OFFICIAL_STATES:
        m_state = MandiState(name=s_name)
        db.add(m_state)
    db.commit()
    for m_state in db.query(MandiState).all():
        state_obj_map[m_state.name] = m_state

    # Populate MandiDistrict
    db.query(MandiDistrict).delete()
    dist_obj_map = {}
    for s_name, d_set in all_districts_by_state.items():
        if s_name not in state_obj_map:
            continue
        s_obj = state_obj_map[s_name]
        for d_name in sorted(d_set):
            m_dist = MandiDistrict(state_id=s_obj.id, name=d_name)
            db.add(m_dist)
    db.commit()
    for m_dist in db.query(MandiDistrict).all():
        s_name = db.query(MandiState.name).filter(MandiState.id == m_dist.state_id).scalar()
        dist_obj_map[(s_name, m_dist.name)] = m_dist

    # Populate MandiCommodity
    db.query(MandiCommodity).delete()
    cleaning_report["unique_commodities_after"] = len(clean_comm_counts)
    for comm_name, pop in clean_comm_counts.most_common():
        k = re.sub(r"[^a-z0-9]", "", comm_name.lower())
        m_comm = MandiCommodity(name=comm_name, key=k, popularity=pop)
        db.add(m_comm)
    db.commit()

    # Pass 2: Process files year by year to build daily series
    print("\n=== STEP 5: Building Daily Series Year-by-Year ===")
    daily_records = []
    clean_markets_set = set()

    for fpath in files:
        fname = os.path.basename(fpath)
        t_file = time.time()
        print(f"Reading {fname}...")
        tbl = pq.read_table(fpath, columns=[
            "State", "District", "Market", "Commodity", "Variety",
            "Arrival_Date", "Min_Price", "Max_Price", "Modal_Price"
        ])
        df = tbl.to_pandas()

        # Fast dictionary mappings
        df["State"] = df["State"].map(state_clean_map)
        df = df[df["State"].notna() & (df["State"] != "")]

        # Price validation
        df = df[(df["Modal_Price"] > 0) & (df["Modal_Price"].notna())]
        mask_swap = df["Min_Price"] > df["Max_Price"]
        if mask_swap.any():
            df.loc[mask_swap, ["Min_Price", "Max_Price"]] = df.loc[mask_swap, ["Max_Price", "Min_Price"]].values
        df = df[~((df["Min_Price"] > 0) & (df["Modal_Price"] < (df["Min_Price"] / 3.0)))]
        df = df[~((df["Max_Price"] > 0) & (df["Modal_Price"] > (df["Max_Price"] * 3.0)))]

        # Dates
        df["date"] = pd.to_datetime(df["Arrival_Date"], errors="coerce").dt.strftime("%Y-%m-%d")
        df = df[df["date"].notna()]

        # Clean strings
        df["Commodity"] = df["Commodity"].map(comm_clean_map)
        df["Market"] = df["Market"].map(mkt_clean_map)
        df["Variety"] = df["Variety"].map(var_clean_map)
        df = df[df["Commodity"].notna() & df["Market"].notna()]

        # District clean & merge
        df["District"] = df["District"].map(dist_clean_map)
        df["District"] = df.apply(lambda r: district_merges.get((r["State"], r["District"]), r["District"]), axis=1)

        # Track markets for master table
        for (s_n, d_n, m_n) in df[["State", "District", "Market"]].drop_duplicates().values:
            clean_markets_set.add((s_n, d_n, m_n))

        # Dominant variety filter
        df["pair_key"] = list(zip(df["Commodity"], df["Market"]))
        df["dom_v"] = df["pair_key"].map(dominant_variety_map)
        df = df[df["Variety"] == df["dom_v"]]

        # Deduplicate same market, commodity, date
        df = df.drop_duplicates(subset=["Market", "Commodity", "date"], keep="last")

        # Market-level daily
        mkt_daily = df.groupby(["Commodity", "State", "District", "Market", "date"]).agg(
            modal_price=("Modal_Price", "median"),
            min_price=("Min_Price", "min"),
            max_price=("Max_Price", "max"),
            n_markets=("Market", "count")
        ).reset_index()
        mkt_daily["level"] = "market"

        # District-level daily
        dist_daily = df.groupby(["Commodity", "State", "District", "date"]).agg(
            modal_price=("Modal_Price", "median"),
            min_price=("Min_Price", "min"),
            max_price=("Max_Price", "max"),
            n_markets=("Market", "nunique")
        ).reset_index()
        dist_daily["Market"] = ""
        dist_daily["level"] = "district"

        # State-level daily
        state_daily = df.groupby(["Commodity", "State", "date"]).agg(
            modal_price=("Modal_Price", "median"),
            min_price=("Min_Price", "min"),
            max_price=("Max_Price", "max"),
            n_markets=("Market", "nunique")
        ).reset_index()
        state_daily["District"] = ""
        state_daily["Market"] = ""
        state_daily["level"] = "state"

        year_combined = pd.concat([mkt_daily, dist_daily, state_daily], ignore_index=True)
        daily_records.append(year_combined)
        print(f"Processed {fname} in {time.time()-t_file:.2f}s ({len(year_combined):,} daily series points).")

    # Populate MandiMarket master table
    print("\nPopulating MandiMarket master table...")
    db.query(MandiMarket).delete()
    cleaning_report["unique_markets_after"] = len(clean_markets_set)
    for (s_name, d_name, m_name) in clean_markets_set:
        s_obj = state_obj_map.get(s_name)
        d_obj = dist_obj_map.get((s_name, d_name))
        m_market = MandiMarket(
            state_id=s_obj.id if s_obj else None,
            district_id=d_obj.id if d_obj else None,
            name=m_name
        )
        db.add(m_market)
    db.commit()

    # Save series_daily.parquet
    all_series_df = pd.concat(daily_records, ignore_index=True)
    all_series_df = all_series_df.rename(columns={
        "Commodity": "commodity",
        "State": "state",
        "District": "district",
        "Market": "market"
    })
    series_out_path = os.path.join(PROCESSED_DIR, "series_daily.parquet")
    print(f"\nWriting {len(all_series_df):,} series points to {series_out_path}...")
    all_series_df.to_parquet(series_out_path, index=False)
    cleaning_report["rows_retained_cleaned"] = len(all_series_df)

    # Populate mandi_last_known table in PostgreSQL
    print("\n=== STEP 6: Populate MandiLastKnown in PostgreSQL ===")
    db.query(MandiLastKnown).delete()
    last_known_df = all_series_df.sort_values("date").groupby(
        ["level", "commodity", "state", "district", "market"]
    ).last().reset_index()
    print(f"Writing {len(last_known_df):,} records to mandi_last_known table...")

    batch = []
    for _, row in last_known_df.iterrows():
        rec = MandiLastKnown(
            level=row["level"],
            commodity_name=row["commodity"],
            state_name=row["state"],
            district_name=row["district"] if row["district"] else None,
            market_name=row["market"] if row["market"] else None,
            last_date=datetime.strptime(row["date"], "%Y-%m-%d").date(),
            modal_price=float(row["modal_price"]),
            min_price=float(row["min_price"]),
            max_price=float(row["max_price"])
        )
        batch.append(rec)
        if len(batch) >= 5000:
            db.bulk_save_objects(batch)
            db.commit()
            batch = []
    if batch:
        db.bulk_save_objects(batch)
        db.commit()
    db.close()

    # Save cleaning report
    report_path = os.path.join(PROCESSED_DIR, "cleaning_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(cleaning_report, f, indent=2)
    print(f"Cleaning report saved to {report_path}")
    print(f"Total pipeline completed in {time.time()-start_total:.2f}s!")


if __name__ == "__main__":
    if not os.path.exists(RAW_DIR) or not any(fname.endswith('.parquet') for fname in os.listdir(RAW_DIR)):
        print("Notice: No raw parquet archives found in data/raw; skipping series build.")
    else:
        main()
