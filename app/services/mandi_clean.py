# ==============================================================================
# MODULE: MANDI DATA CLEANING & STANDARDIZATION PIPELINE
# ==============================================================================
# Normalizes raw strings, maps spelling aliases, resolves geographic hierarchy,
# and validates prices across historical records and live API streams.
# ==============================================================================

import re
import os
import json
import unicodedata
import difflib

# ------------------------------------------------------------------------------
# Task 1: 36 Official Indian States & Union Territories Reference Set
# ------------------------------------------------------------------------------
OFFICIAL_STATES = [
    # 28 States
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
    "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
    "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    # 8 Union Territories
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry"
]

OFFICIAL_STATES_SET = set(OFFICIAL_STATES)
OFFICIAL_STATES_LOWER = {s.lower(): s for s in OFFICIAL_STATES}


# ------------------------------------------------------------------------------
# Task 2: Geographic & Commodity Alias Mappings Loader
# ------------------------------------------------------------------------------
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_KNOWLEDGE_DIR = os.path.join(_BASE_DIR, "data", "knowledge")

STATE_ALIASES = {}
DISTRICT_ALIASES = {}
COMMODITY_ALIASES = {}

state_alias_file = os.path.join(_KNOWLEDGE_DIR, "state_aliases.json")
if os.path.exists(state_alias_file):
    try:
        with open(state_alias_file, "r", encoding="utf-8") as f:
            STATE_ALIASES = json.load(f)
    except Exception:
        pass

district_alias_file = os.path.join(_KNOWLEDGE_DIR, "district_aliases.json")
if os.path.exists(district_alias_file):
    try:
        with open(district_alias_file, "r", encoding="utf-8") as f:
            DISTRICT_ALIASES = json.load(f)
    except Exception:
        pass

commodity_alias_file = os.path.join(_KNOWLEDGE_DIR, "commodity_aliases.json")
if os.path.exists(commodity_alias_file):
    try:
        with open(commodity_alias_file, "r", encoding="utf-8") as f:
            COMMODITY_ALIASES = json.load(f)
    except Exception:
        pass


# ------------------------------------------------------------------------------
# Task 3: Text Normalization & Clean Formatting Utilities
# ------------------------------------------------------------------------------
def clean_text_basic(val: str) -> str:
    """Normalizes Unicode, strips redundant spacing, formats brackets, and enforces Title Case."""
    if not val or not isinstance(val, str):
        return ""
    
    val = unicodedata.normalize("NFKD", val)
    val = re.sub(r"\(\s*\d+\s*\)", "", val)
    val = re.sub(r"\s+", " ", val).strip()
    val = re.sub(r"\s*\(\s*", " (", val)
    val = re.sub(r"\s*\)\s*", ") ", val)
    val = re.sub(r"\s+", " ", val).strip()
    val = re.sub(r"^[^\w\(]+|[^\w\)]+$", "", val).strip()

    words = val.split(" ")
    titled = []
    for w in words:
        upper = w.upper()
        if upper in ("APMC", "NCT", "UT", "II", "III", "IV"):
            titled.append(upper)
        elif upper.startswith("(") and upper[1:] in ("APMC", "NCT"):
            titled.append(f"({upper[1:]}")
        elif upper.endswith(")") and upper[:-1] in ("APMC", "NCT"):
            titled.append(f"{upper[:-1]})")
        elif w.lower() in ("and", "of", "in", "the", "on") and titled:
            titled.append(w.lower())
        else:
            if w.startswith("(") and len(w) > 1:
                inner = w[1:]
                if inner.endswith(")"):
                    titled.append(f"({inner[:-1].capitalize()})")
                else:
                    titled.append(f"({inner.capitalize()}")
            elif w.endswith(")"):
                titled.append(f"{w[:-1].capitalize()})")
            else:
                titled.append(w.capitalize())
    return " ".join(titled)


# ------------------------------------------------------------------------------
# Task 4: State, District, Market, and Commodity Resolution
# ------------------------------------------------------------------------------
def clean_state(raw_state: str) -> str:
    """Maps raw state spelling to one of the 36 official Indian states via exact alias or fuzzy match."""
    if not raw_state:
        return ""
    basic = clean_text_basic(raw_state)
    lower = basic.lower()
    
    if lower in STATE_ALIASES:
        return STATE_ALIASES[lower]
    
    if lower in OFFICIAL_STATES_LOWER:
        return OFFICIAL_STATES_LOWER[lower]
    
    best = difflib.get_close_matches(lower, list(OFFICIAL_STATES_LOWER.keys()), n=1, cutoff=0.88)
    if best:
        return OFFICIAL_STATES_LOWER[best[0]]
    
    return ""


def clean_district(raw_district: str, state: str = "") -> str:
    """Resolves district name, strips nested parentheticals, and applies state-specific alias maps."""
    if not raw_district:
        return ""
    basic = clean_text_basic(raw_district)
    
    m = re.match(r"^(.+?)\s*\((.+?)\)$", basic)
    if m:
        inner = clean_text_basic(m.group(2))
        if len(inner) > 2 and not inner.isdigit():
            basic = inner

    if state and state in DISTRICT_ALIASES:
        s_aliases = DISTRICT_ALIASES[state]
        b_low = basic.lower()
        if b_low in s_aliases:
            return s_aliases[b_low]
    
    return basic


def district_comparison_key(name: str) -> str:
    """Generates comparison key: lowercase letters only, stripped of 'district', 'rural', 'urban'."""
    k = name.lower()
    k = re.sub(r"\b(district|rural|urban)\b", "", k)
    k = re.sub(r"[^a-z]", "", k)
    return k


def clean_market(raw_market: str) -> str:
    """Standardizes APMC market yard name."""
    if not raw_market:
        return ""
    return clean_text_basic(raw_market)


def market_comparison_key(name: str) -> str:
    """Removes 'apmc' and 'mandi' qualifiers for deduplication matching."""
    k = name.lower()
    k = re.sub(r"\b(apmc|mandi)\b", "", k)
    k = re.sub(r"[^a-z]", "", k)
    return k


def clean_commodity(raw_commodity: str) -> str:
    """Standardizes commodity nomenclature and resolves known aliases."""
    if not raw_commodity:
        return ""
    basic = clean_text_basic(raw_commodity)
    low = basic.lower()
    if low in COMMODITY_ALIASES:
        return COMMODITY_ALIASES[low]
    return basic


# ------------------------------------------------------------------------------
# Task 5: Complete Mandi Record Cleanser & Price Validator
# ------------------------------------------------------------------------------
def clean_record_fields(record: dict) -> dict:
    """Standardizes dictionary keys, cleans names, validates min/max/modal prices, drops anomalies."""
    state_val = record.get("State") or record.get("state") or ""
    district_val = record.get("District") or record.get("district") or ""
    market_val = record.get("Market") or record.get("market") or ""
    comm_val = record.get("Commodity") or record.get("commodity") or ""
    variety_val = record.get("Variety") or record.get("variety") or "Other"
    grade_val = record.get("Grade") or record.get("grade") or "FAQ"
    date_val = record.get("Arrival_Date") or record.get("date")
    min_p = record.get("Min_Price") or record.get("min_price") or 0.0
    max_p = record.get("Max_Price") or record.get("max_price") or 0.0
    modal_p = record.get("Modal_Price") or record.get("modal_price") or 0.0

    state = clean_state(str(state_val))
    if not state:
        return None

    district = clean_district(str(district_val), state=state)
    market = clean_market(str(market_val))
    commodity = clean_commodity(str(comm_val))
    variety = clean_text_basic(str(variety_val)) or "Other"
    grade = clean_text_basic(str(grade_val)) or "FAQ"

    try:
        min_p = float(min_p)
        max_p = float(max_p)
        modal_p = float(modal_p)
    except (ValueError, TypeError):
        return None

    # Validate price boundaries
    if modal_p <= 0:
        return None
    if min_p > max_p:
        min_p, max_p = max_p, min_p
    if min_p > 0 and modal_p < (min_p / 3.0):
        return None
    if max_p > 0 and modal_p > (max_p * 3.0):
        return None

    return {
        "state": state,
        "district": district,
        "market": market,
        "commodity": commodity,
        "variety": variety,
        "grade": grade,
        "arrival_date": str(date_val)[:10],
        "min_price": min_p,
        "max_price": max_p,
        "modal_price": modal_p
    }
