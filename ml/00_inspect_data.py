# ==============================================================================
# PIPELINE 00: RAW DATASET INSPECTOR
# ==============================================================================
# Audits raw agricultural CSV and Parquet files under data/raw/ directory.
# Inspects schemas, sample heads, null distributions, and text padding.
# ==============================================================================

import os
import glob
import pandas as pd
import pyarrow.parquet as pq

# ------------------------------------------------------------------------------
# Task 1: Environment Paths Configuration
# ------------------------------------------------------------------------------
DATA_RAW_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")


# ------------------------------------------------------------------------------
# Task 2: File Audit & Column Analysis Routine
# ------------------------------------------------------------------------------
def inspect_file(filepath: str):
    """Parses file metadata, dimensions, missing value counts, and unique values."""
    filename = os.path.basename(filepath)
    print("\n" + "=" * 80)
    print(f"INSPECTING: {filename}")
    print("=" * 80)
    
    file_ext = os.path.splitext(filename)[1].lower()
    
    try:
        if file_ext == ".csv":
            df = pd.read_csv(filepath, nrows=10000)
            with open(filepath, 'rb') as f:
                total_lines = sum(1 for _ in f) - 1
            print(f"Format: CSV | Total Rows (approx): {total_lines:,} | Inspected Sample: {len(df):,}")
        elif file_ext in (".xlsx", ".xls"):
            df = pd.read_excel(filepath, nrows=10000)
            print(f"Format: Excel | Sample Read: {len(df):,}")
        elif file_ext == ".parquet":
            parquet_file = pq.ParquetFile(filepath)
            total_rows = parquet_file.metadata.num_rows
            df = pd.read_parquet(filepath).head(10000)
            print(f"Format: Parquet | Total Rows: {total_rows:,} | Inspected Sample: {len(df):,}")
        else:
            return
            
        print("\n--- SHAPE ---")
        print(f"Sample shape: {df.shape[0]} rows x {df.shape[1]} columns")
        
        print("\n--- COLUMNS & DTYPES ---")
        col_info = pd.DataFrame({
            "Column": df.columns,
            "Dtype": [str(d) for d in df.dtypes],
            "Missing": [df[c].isnull().sum() for c in df.columns],
            "Unique Count": [df[c].nunique() for c in df.columns]
        })
        print(col_info.to_string(index=False))
        
        print("\n--- HEAD (First 3 rows) ---")
        print(df.head(3).to_string())
        
        text_cols = df.select_dtypes(include=['object']).columns
        has_whitespace_issues = False
        for c in text_cols:
            sample_vals = df[c].dropna().astype(str).tolist()[:50]
            padded = [v for v in sample_vals if len(v) != len(v.strip())]
            if padded:
                print(f"[NOTE] Column '{c}' has values with whitespace padding: e.g. '{padded[0]}'")
                has_whitespace_issues = True
        if not has_whitespace_issues:
            print("[NOTE] No obvious leading/trailing whitespace found in sampled text columns.")
            
    except Exception as e:
        print(f"Error inspecting {filename}: {e}")


# ------------------------------------------------------------------------------
# Task 3: Main Execution Flow
# ------------------------------------------------------------------------------
def main():
    print(f"Looking for data files in: {DATA_RAW_DIR}")
    if not os.path.exists(DATA_RAW_DIR):
        print("data/raw directory not found!")
        return
        
    pattern = os.path.join(DATA_RAW_DIR, "*.*")
    files = [f for f in glob.glob(pattern) if os.path.isfile(f) and not f.endswith(".gitkeep")]
    
    if not files:
        print("No files found in data/raw/")
        return
        
    print(f"Found {len(files)} files to inspect:")
    for f in sorted(files):
        inspect_file(f)


if __name__ == "__main__":
    main()
