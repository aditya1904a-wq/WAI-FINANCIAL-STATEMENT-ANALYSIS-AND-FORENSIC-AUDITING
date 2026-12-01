"""
Single entry point every dashboard page uses to get company data.

Tries the real SQLite database first (populated from verified annual
report extractions). If a company has no real financial_statements rows
yet, falls back to modules/demo_data.py's synthetic generator so the
dashboard remains fully functional - but every value returned then carries
is_synthetic=True, and callers (the Streamlit pages) MUST display the
"SYNTHETIC DEMO DATA" banner whenever that flag is set.
"""
from __future__ import annotations
import sqlite3
from typing import Dict, Any, List, Tuple

from config.settings import DATABASE_PATH, FINANCIAL_YEARS, CANDIDATE_COMPANIES, PROJECT_ROOT
from modules.source_tracking import fetch_year_as_dict
from modules.demo_data import get_synthetic_company_years, get_synthetic_disclosures


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_all_companies() -> List[Dict[str, Any]]:
    """Returns every company in company_master - the 4 flagship,
    manually-verified companies (validation_status='Validated') plus
    any companies added later through the auto-fetch pipeline
    (validation_status='Candidate'), so the sidebar's company picker
    stays in sync with the database rather than the original hardcoded
    4-company list. Falls back to the static CANDIDATE_COMPANIES list
    only if the database itself can't be reached."""
    try:
        conn = get_connection()
        rows = conn.execute(
            "SELECT ticker, legal_name AS name, sector, validation_status FROM company_master ORDER BY company_id"
        ).fetchall()
        conn.close()
        if rows:
            return [dict(r) for r in rows]
    except sqlite3.Error:
        pass
    return [dict(c, validation_status="Validated") for c in CANDIDATE_COMPANIES]


def get_company_id(conn: sqlite3.Connection, ticker: str) -> Any:
    row = conn.execute("SELECT company_id FROM company_master WHERE ticker = ?", (ticker,)).fetchone()
    return row["company_id"] if row else None


def has_real_data(conn: sqlite3.Connection, company_id: int) -> bool:
    row = conn.execute("SELECT COUNT(*) as n FROM financial_statements WHERE company_id = ?", (company_id,)).fetchone()
    return (row["n"] if row else 0) > 0


def load_company_years(ticker: str) -> Tuple[List[Dict[str, Any]], bool]:
    """Returns (yearly_data_list_chronological, is_synthetic)."""
    conn = get_connection()
    company_id = get_company_id(conn, ticker)

    if company_id is not None and has_real_data(conn, company_id):
        years = []
        for fy in FINANCIAL_YEARS:
            yd = fetch_year_as_dict(conn, company_id, fy)
            if yd:
                yd["financial_year"] = fy
                yd["ticker"] = ticker
                yd["is_synthetic"] = False
                years.append(yd)
        conn.close()
        if years:
            return years, False

    conn.close()
    return get_synthetic_company_years(ticker), True


def load_disclosures(ticker: str, financial_year: str = None) -> Tuple[Dict[str, Any], bool]:
    """Qualitative forensic disclosures (audit opinion, KAMs, related-party
    value, contingent liabilities, etc.) extracted from annual report PDFs
    are not a great fit for financial_statements' numeric-only schema, so
    they're cached per-company as JSON sidecar files at
    data/processed/disclosures/<ticker>.json (written by
    scripts/load_extracted_data.py), keyed by financial_year. This function
    reads that cache first; if it doesn't exist for this ticker/year, falls
    back to synthetic disclosures."""
    import json
    sidecar_path = PROJECT_ROOT / "data" / "processed" / "disclosures" / f"{ticker}.json"
    if sidecar_path.exists():
        with open(sidecar_path) as f:
            by_year = json.load(f)
        if financial_year and financial_year in by_year:
            return by_year[financial_year], False
        if not financial_year and by_year:
            latest = sorted(by_year.keys())[-1]
            return by_year[latest], False

    return get_synthetic_disclosures(ticker), True


def list_companies() -> List[Dict[str, str]]:
    return CANDIDATE_COMPANIES
