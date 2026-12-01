"""
Central configuration for FININTEL AI.

All modules import constants from here rather than hardcoding paths,
company lists, or scoring thresholds, so the project stays consistent
and reproducible (Part 17: Professional Standards).
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / os.getenv("DATABASE_PATH", "database/finintel.db")
EXCEL_OUTPUT_PATH = PROJECT_ROOT / os.getenv("EXCEL_OUTPUT_PATH", "outputs/financial_database.xlsx")
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "data" / "financial_reports"

# --------------------------------------------------------------------------
# Candidate company universe (Part 1) - CANDIDATE, not auto-validated peers.
# Status is tracked in company_master.validation_status once source
# documents are examined (see PART 1 verification checklist).
# --------------------------------------------------------------------------
CANDIDATE_COMPANIES = [
    {"ticker": "BHARATFORG", "name": "Bharat Forge Limited", "sector": "Auto Components - Forgings"},
    {"ticker": "RKFORGE", "name": "Ramkrishna Forgings Limited", "sector": "Auto Components - Forgings"},
    {"ticker": "BALUFORGE", "name": "Balu Forge Industries Limited", "sector": "Auto Components - Forgings"},
    {"ticker": "MMFORGINGS", "name": "M M Forgings Limited", "sector": "Auto Components - Forgings"},
]
# NOTE: Endurance Technologies Limited and Suprajit Engineering Limited were
# replaced with Balu Forge Industries Limited and M M Forgings Limited at the
# user's request (2026-11-30), after the original candidate universe and
# calculation engine had already been built. The engine and schema are
# unaffected by this swap - only this list and the source documents change.

FINANCIAL_YEARS = ["FY2021-22", "FY2022-23", "FY2023-24", "FY2024-25", "FY2025-26"]

STATEMENT_BASIS = "Consolidated"  # locked decision, Part 1

# --------------------------------------------------------------------------
# FISS component weights (Part 6) - must sum to 1.0
# --------------------------------------------------------------------------
FISS_WEIGHTS = {
    "financial_resilience": 0.25,
    "cashflow_sustainability": 0.25,
    "earnings_integrity": 0.25,
    "operating_quality": 0.15,
    "governance_disclosure": 0.10,
}
assert abs(sum(FISS_WEIGHTS.values()) - 1.0) < 1e-9, "FISS weights must sum to 1.0"

FISS_BANDS = [
    (80, 100, "Strong"),
    (65, 79, "Satisfactory"),
    (50, 64, "Watchlist"),
    (35, 49, "Weak"),
    (0, 34, "Critical"),
]

# --------------------------------------------------------------------------
# Model thresholds (documented, not silently hardcoded elsewhere)
# --------------------------------------------------------------------------
BENEISH_THRESHOLD = -1.78   # commonly cited screening reference (Beneish, 1999 orig. sample)
ALTMAN_MANUFACTURING_SAFE = 2.99
ALTMAN_MANUFACTURING_GREY_LOW = 1.81  # below this = distress zone

# --------------------------------------------------------------------------
# AI layer
# --------------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none").lower()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
