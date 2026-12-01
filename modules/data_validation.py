"""
Part 11 - Financial data validation.

Runs structural checks on a company's financial-statement data BEFORE it
feeds the calculation engine, so bad inputs are caught early rather than
silently propagating into ratios, forensic models and FISS.
"""
from __future__ import annotations
from typing import Dict, Any, List
from modules.utils import get_metric

RECONCILIATION_TOLERANCE_PCT = 2.0  # allow small rounding/FX differences before flagging


def _pct_diff(a, b):
    if a is None or b is None or b == 0:
        return None
    return abs(a - b) / abs(b) * 100


def check_balance_sheet_reconciliation(y: Dict[str, Any]) -> Dict[str, Any]:
    """Total Assets should equal Total Equity + Total Liabilities
    (Trade Payables + ST Borrowings + LT Borrowings + Other Current
    Liabilities + Other Non-Current Liabilities)."""
    ta = get_metric(y, "total_assets")
    eq = get_metric(y, "total_equity")
    parts = [get_metric(y, k) for k in (
        "trade_payables", "short_term_borrowings", "long_term_borrowings",
        "other_current_liabilities", "other_non_current_liabilities")]

    if ta is None or eq is None or any(p is None for p in parts):
        return {"check": "Balance Sheet Reconciliation", "status": "Skipped",
                "reason": "One or more required line items missing."}

    implied_liabilities = sum(parts)
    diff_pct = _pct_diff(eq + implied_liabilities, ta)
    passed = diff_pct is not None and diff_pct <= RECONCILIATION_TOLERANCE_PCT
    return {
        "check": "Balance Sheet Reconciliation", "status": "Pass" if passed else "Fail",
        "total_assets": ta, "equity_plus_liabilities": eq + implied_liabilities,
        "difference_pct": diff_pct, "tolerance_pct": RECONCILIATION_TOLERANCE_PCT,
    }


def check_cashflow_reconciliation(y: Dict[str, Any], opening_cash: float = None, closing_cash: float = None) -> Dict[str, Any]:
    """CFO + CFI + CFF should approximately equal the change in cash
    (closing cash - opening cash), if both cash balances are supplied."""
    cfo, cfi, cff = get_metric(y, "cfo"), get_metric(y, "cfi"), get_metric(y, "cff")
    if None in (cfo, cfi, cff) or opening_cash is None or closing_cash is None:
        return {"check": "Cash Flow Reconciliation", "status": "Skipped",
                "reason": "Requires cfo, cfi, cff, opening_cash and closing_cash."}

    implied_change = cfo + cfi + cff
    actual_change = closing_cash - opening_cash
    diff_pct = _pct_diff(implied_change, actual_change) if actual_change != 0 else (0 if implied_change == 0 else 100)
    passed = diff_pct is not None and diff_pct <= RECONCILIATION_TOLERANCE_PCT
    return {
        "check": "Cash Flow Reconciliation", "status": "Pass" if passed else "Fail",
        "implied_change_in_cash": implied_change, "actual_change_in_cash": actual_change,
        "difference_pct": diff_pct,
    }


def detect_duplicate_years(yearly_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    years = [r.get("financial_year") for r in yearly_records]
    duplicates = {y for y in years if years.count(y) > 1}
    return {"check": "Duplicate Year Detection", "status": "Fail" if duplicates else "Pass",
            "duplicate_years": list(duplicates)}


def detect_missing_years(yearly_records: List[Dict[str, Any]], expected_years: List[str]) -> Dict[str, Any]:
    present = {r.get("financial_year") for r in yearly_records}
    missing = [y for y in expected_years if y not in present]
    return {"check": "Missing Year Detection", "status": "Pass" if not missing else "Warning",
            "missing_years": missing}


def check_basis_consistency(yearly_records: List[Dict[str, Any]], expected_basis: str = "Consolidated") -> Dict[str, Any]:
    wrong_basis = [r.get("financial_year") for r in yearly_records if r.get("basis") and r.get("basis") != expected_basis]
    return {"check": "Consolidated vs Standalone Consistency",
            "status": "Pass" if not wrong_basis else "Fail",
            "years_with_wrong_basis": wrong_basis}


def run_all_validations(yearly_records: List[Dict[str, Any]], expected_years: List[str],
                         expected_basis: str = "Consolidated") -> List[Dict[str, Any]]:
    results = [detect_duplicate_years(yearly_records),
               detect_missing_years(yearly_records, expected_years),
               check_basis_consistency(yearly_records, expected_basis)]
    for r in yearly_records:
        bs_check = check_balance_sheet_reconciliation(r)
        bs_check["financial_year"] = r.get("financial_year")
        results.append(bs_check)
    return results
