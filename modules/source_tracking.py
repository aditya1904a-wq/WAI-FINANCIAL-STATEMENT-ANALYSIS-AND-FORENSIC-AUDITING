"""
Part 3 "Data verification" / Part 8 source_register table helpers.

Every number that ends up on the dashboard should be traceable to one of
these records. This module is the write/read interface to source_register
and to the per-metric verification_status recorded with each
financial_statements row - it does not itself fetch or scrape anything,
since source documents must be supplied by the user per Part 3's source
hierarchy (official annual report > NSE/BSE filing > investor
presentation > ... > aggregator, in that priority order).
"""
from __future__ import annotations
import sqlite3
from typing import Optional, Dict, Any, List


def register_source(conn: sqlite3.Connection, company_id: int, document_type: str, financial_year: Optional[str],
                     document_title: str, document_url: Optional[str] = None,
                     pdf_page_number: Optional[int] = None, extraction_method: str = "Manual",
                     notes: Optional[str] = None) -> int:
    """Inserts a source_register row. pdf_page_number is left NULL if it
    cannot be verified - it is never guessed (Part 3: 'If an exact page
    number cannot be verified, mark it unavailable')."""
    cur = conn.execute(
        """INSERT INTO source_register
           (company_id, document_type, financial_year, document_title, document_url,
            pdf_page_number, page_number_verified, extraction_method, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (company_id, document_type, financial_year, document_title, document_url,
         pdf_page_number, 1 if pdf_page_number is not None else 0, extraction_method, notes),
    )
    conn.commit()
    return cur.lastrowid


def record_statement_value(conn: sqlite3.Connection, company_id: int, financial_year: str, statement_type: str,
                            metric_name: str, reported_value: Optional[float], source_id: Optional[int],
                            basis: str = "Consolidated", value_type: str = "Raw Reported",
                            is_restated: bool = False, verification_status: str = "Unverified",
                            unit: str = "INR Crore", notes: Optional[str] = None) -> int:
    """Writes one financial_statements fact, tagged with its source. If
    source_id is None, verification_status is forced to 'Unverified' -
    a figure with no traceable source cannot be marked Verified."""
    if source_id is None:
        verification_status = "Unverified"

    cur = conn.execute(
        """INSERT INTO financial_statements
           (company_id, financial_year, statement_type, metric_name, reported_value, unit, basis,
            value_type, is_restated, source_register_id, verification_status, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(company_id, financial_year, statement_type, metric_name, value_type)
           DO UPDATE SET reported_value=excluded.reported_value, source_register_id=excluded.source_register_id,
                         verification_status=excluded.verification_status, notes=excluded.notes""",
        (company_id, financial_year, statement_type, metric_name, reported_value, unit, basis,
         value_type, 1 if is_restated else 0, source_id, verification_status, notes),
    )
    conn.execute(
        """INSERT INTO audit_trail (table_name, record_id, action, actor, details)
           VALUES ('financial_statements', ?, 'INSERT', 'Python-Engine', ?)""",
        (cur.lastrowid, f"{metric_name} for {financial_year}"),
    )
    conn.commit()
    return cur.lastrowid


def get_source_coverage_report(conn: sqlite3.Connection, company_id: int) -> Dict[str, Any]:
    """Returns the % of financial_statements rows for a company that have
    a verified source, broken down by financial year - the input to the
    'data_coverage_pct' figures shown throughout the dashboard."""
    rows = conn.execute(
        """SELECT financial_year, verification_status, COUNT(*) as n
           FROM financial_statements WHERE company_id = ? GROUP BY financial_year, verification_status""",
        (company_id,),
    ).fetchall()

    by_year: Dict[str, Dict[str, int]] = {}
    for r in rows:
        by_year.setdefault(r["financial_year"], {})[r["verification_status"]] = r["n"]

    summary = {}
    for year, counts in by_year.items():
        total = sum(counts.values())
        verified = counts.get("Verified", 0)
        summary[year] = {"total_facts": total, "verified": verified,
                          "coverage_pct": round(100 * verified / total, 1) if total else 0.0}
    return summary


def fetch_year_as_dict(conn: sqlite3.Connection, company_id: int, financial_year: str) -> Dict[str, float]:
    """Pulls every financial_statements row for one company-year into the
    flat metric-name dict shape every calculation module expects.
    Prefers 'Raw Reported' values; falls back to 'Normalised' if a raw
    figure is absent for that metric."""
    rows = conn.execute(
        """SELECT metric_name, reported_value, value_type FROM financial_statements
           WHERE company_id = ? AND financial_year = ?""",
        (company_id, financial_year),
    ).fetchall()

    out: Dict[str, float] = {}
    normalised_fallback: Dict[str, float] = {}
    for r in rows:
        key = _metric_name_to_key(r["metric_name"])
        if r["value_type"] == "Raw Reported":
            out[key] = r["reported_value"]
        elif r["value_type"] == "Normalised":
            normalised_fallback[key] = r["reported_value"]
    for k, v in normalised_fallback.items():
        out.setdefault(k, v)
    return out


def _metric_name_to_key(metric_name: str) -> str:
    """Maps a human-readable metric_name (as stored/displayed) to the
    canonical snake_case key the calculation modules use. Extend this
    mapping as real line items are extracted from annual reports."""
    mapping = {
        "Revenue from operations": "revenue", "Other income": "other_income", "Total income": "total_income",
        "Cost of materials consumed": "cost_of_materials", "Changes in inventories": "changes_in_inventories",
        "Employee benefit expenses": "employee_expenses", "Other expenses": "other_expenses",
        "EBITDA": "ebitda", "Depreciation and amortisation": "depreciation_amortisation", "EBIT": "ebit",
        "Finance costs": "finance_costs", "Profit before tax": "pbt", "Tax expense": "tax_expense",
        "Profit after tax": "pat", "Exceptional items": "exceptional_items",
        "Cash and cash equivalents": "cash_and_equivalents", "Bank balances": "bank_balances",
        "Trade receivables": "trade_receivables", "Inventories": "inventories",
        "Other current assets": "other_current_assets", "Total current assets": "total_current_assets",
        "Property, plant and equipment": "ppe", "Capital work in progress": "cwip",
        "Intangible assets": "intangible_assets", "Other non-current assets": "other_non_current_assets",
        "Total assets": "total_assets", "Trade payables": "trade_payables",
        "Short-term borrowings": "short_term_borrowings", "Long-term borrowings": "long_term_borrowings",
        "Other current liabilities": "other_current_liabilities",
        "Other non-current liabilities": "other_non_current_liabilities", "Total equity": "total_equity",
        "Cash flow from operating activities": "cfo", "Cash flow from investing activities": "cfi",
        "Cash flow from financing activities": "cff", "Capital expenditure": "capex",
        "Depreciation": "depreciation", "Changes in working capital": "working_capital_changes",
        "Taxes paid": "taxes_paid", "Dividends paid": "dividends_paid",
        "Retained earnings": "retained_earnings", "Market value of equity": "market_value_equity",
        "Shares outstanding": "shares_outstanding",
    }
    return mapping.get(metric_name, metric_name.lower().replace(" ", "_").replace(",", ""))
