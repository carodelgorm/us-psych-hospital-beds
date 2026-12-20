"""Paths and constants shared by the pipeline scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_INT = ROOT / "data" / "intermediate"
OUT = ROOT / "out"
SITE_DATA = ROOT / "docs" / "data"

FIRST_FY_FILE = 2011
LAST_FY_FILE = 2025
HCRIS_URL = "https://downloads.cms.gov/FILES/HCRIS/HOSP10FY{year}.ZIP"

# Calendar years of fiscal-year begin date to publish (2011 reports are incomplete
# because the 2552-10 form starts May 2010).
FIRST_YEAR = 2012
LATEST_YEAR = 2024
