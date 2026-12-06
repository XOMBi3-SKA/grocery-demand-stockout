"""Paths and settings shared by the notebooks and ETL scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DB_PATH = PROCESSED / "grocery.db"

RAW_FILES = {
    "train": RAW / "train.csv",
    "stores": RAW / "stores.csv",
    "holidays": RAW / "holidays_events.csv",
    "oil": RAW / "oil.csv",
    "transactions": RAW / "transactions.csv",
}

# Scope for a laptop-sized model: last two years, top 10 product families by sales
START_DATE = "2015-08-16"
END_DATE = "2017-08-15"
TOP_N_FAMILIES = 10
