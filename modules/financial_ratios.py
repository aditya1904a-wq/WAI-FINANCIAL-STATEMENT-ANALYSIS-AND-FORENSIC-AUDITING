"""
Part 4.1 - Financial health analysis: liquidity, solvency, profitability,
efficiency ratios, computed programmatically from verified line items.

Expected input: a flat dict of metric_name -> value for ONE company-year,
using the canonical keys below (these map 1:1 onto Part 3's extraction
list and onto financial_statements.metric_name in the database). Ratios
needing an average balance sheet figure also take the prior year's dict.

Canonical keys used here:
  Income statement: revenue, other_income, total_income, cost_of_materials,
    changes_in_inventories, employee_expenses, other_expenses, ebitda,
    depreciation_amortisation, ebit, finance_costs, pbt, tax_expense, pat,
    exceptional_items
  Balance sheet: cash_and_equivalents, bank_balances, trade_receivables,
    inventories, other_current_assets, total_current_assets, ppe, cwip,
    intangible_assets, other_non_current_assets, total_assets,
    trade_payables, short_term_borrowings, long_term_borrowings,
    other_current_liabilities, other_non_current_liabilities, total_equity
  Cash flow: cfo, cfi, cff, capex, depreciation, working_capital_changes,
    taxes_paid, dividends_paid

Every function returns a dict: {"value": float|None, "formula": str,
"data_complete": bool} so the caller always has the formula definition
and can flag incomplete inputs rather than guessing.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from modules.utils import safe_div, average, get_metric


def _result(value, formula):
    return {"value": value, "formula": formula, "data_complete": value is not None}


# ---------------------------------------------------------------------------
# Liquidity
# ---------------------------------------------------------------------------
def current_ratio(cy: Dict[str, Any]) -> Dict[str, Any]:
    tca = get_metric(cy, "total_current_assets")
    tcl = _total_current_liabilities(cy)
    return _result(safe_div(tca, tcl), "Total Current Assets / Total Current Liabilities")


def quick_ratio(cy: Dict[str, Any]) -> Dict[str, Any]:
    tca = get_metric(cy, "total_current_assets")
    inv = get_metric(cy, "inventories")
    tcl = _total_current_liabilities(cy)
    if tca is None or inv is None:
        return _result(None, "(Total Current Assets - Inventories) / Total Current Liabilities")
    return _result(safe_div(tca - inv, tcl), "(Total Current Assets - Inventories) / Total Current Liabilities")


def working_capital(cy: Dict[str, Any]) -> Dict[str, Any]:
    tca = get_metric(cy, "total_current_assets")
    tcl = _total_current_liabilities(cy)
    if tca is None or tcl is None:
        return _result(None, "Total Current Assets - Total Current Liabilities")
    return _result(tca - tcl, "Total Current Assets - Total Current Liabilities")


def _total_current_liabilities(cy: Dict[str, Any]) -> Optional[float]:
    parts = [get_metric(cy, k) for k in ("trade_payables", "short_term_borrowings", "other_current_liabilities")]
    if any(p is None for p in parts):
        return None
    return sum(parts)


# ---------------------------------------------------------------------------
# Solvency
# ---------------------------------------------------------------------------
def debt_to_equity(cy: Dict[str, Any]) -> Dict[str, Any]:
    debt = _total_debt(cy)
    equity = get_metric(cy, "total_equity")
    return _result(safe_div(debt, equity), "(Short-term Borrowings + Long-term Borrowings) / Total Equity")


def interest_coverage(cy: Dict[str, Any]) -> Dict[str, Any]:
    ebit = get_metric(cy, "ebit")
    fc = get_metric(cy, "finance_costs")
    return _result(safe_div(ebit, fc), "EBIT / Finance Costs")


def net_debt_to_ebitda(cy: Dict[str, Any]) -> Dict[str, Any]:
    debt = _total_debt(cy)
    cash = get_metric(cy, "cash_and_equivalents")
    ebitda = get_metric(cy, "ebitda")
    if debt is None or cash is None:
        return _result(None, "(Total Debt - Cash & Cash Equivalents) / EBITDA")
    return _result(safe_div(debt - cash, ebitda), "(Total Debt - Cash & Cash Equivalents) / EBITDA")


def total_debt_to_ebitda(cy: Dict[str, Any]) -> Dict[str, Any]:
    debt = _total_debt(cy)
    ebitda = get_metric(cy, "ebitda")
    return _result(safe_div(debt, ebitda), "Total Debt / EBITDA")


def _total_debt(cy: Dict[str, Any]) -> Optional[float]:
    stb = get_metric(cy, "short_term_borrowings")
    ltb = get_metric(cy, "long_term_borrowings")
    if stb is None or ltb is None:
        return None
    return stb + ltb


# ---------------------------------------------------------------------------
# Profitability
# ---------------------------------------------------------------------------
def ebitda_margin(cy: Dict[str, Any]) -> Dict[str, Any]:
    v = safe_div(get_metric(cy, "ebitda"), get_metric(cy, "revenue"))
    return _result(v * 100 if v is not None else None, "EBITDA / Revenue from Operations * 100")


def ebit_margin(cy: Dict[str, Any]) -> Dict[str, Any]:
    v = safe_div(get_metric(cy, "ebit"), get_metric(cy, "revenue"))
    return _result(v * 100 if v is not None else None, "EBIT / Revenue from Operations * 100")


def pat_margin(cy: Dict[str, Any]) -> Dict[str, Any]:
    v = safe_div(get_metric(cy, "pat"), get_metric(cy, "revenue"))
    return _result(v * 100 if v is not None else None, "PAT / Revenue from Operations * 100")


def roe(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    pat = get_metric(cy, "pat")
    avg_equity = average(get_metric(cy, "total_equity"), get_metric(py, "total_equity") if py else None)
    v = safe_div(pat, avg_equity)
    return _result(v * 100 if v is not None else None, "PAT / Average Total Equity * 100")


def roa(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    pat = get_metric(cy, "pat")
    avg_assets = average(get_metric(cy, "total_assets"), get_metric(py, "total_assets") if py else None)
    v = safe_div(pat, avg_assets)
    return _result(v * 100 if v is not None else None, "PAT / Average Total Assets * 100")


def roce(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """ROCE = EBIT / Average Capital Employed * 100
    Capital Employed defined consistently as Total Assets - Current Liabilities."""
    ebit = get_metric(cy, "ebit")
    ce_cy = _capital_employed(cy)
    ce_py = _capital_employed(py) if py else None
    avg_ce = average(ce_cy, ce_py)
    v = safe_div(ebit, avg_ce)
    return _result(v * 100 if v is not None else None,
                   "EBIT / Average Capital Employed * 100, where Capital Employed = Total Assets - Total Current Liabilities")


def _capital_employed(cy: Optional[Dict[str, Any]]) -> Optional[float]:
    if cy is None:
        return None
    ta = get_metric(cy, "total_assets")
    tcl = _total_current_liabilities(cy)
    if ta is None or tcl is None:
        return None
    return ta - tcl


# ---------------------------------------------------------------------------
# Efficiency
# ---------------------------------------------------------------------------
def receivable_days(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    avg_recv = average(get_metric(cy, "trade_receivables"), get_metric(py, "trade_receivables") if py else None)
    rev = get_metric(cy, "revenue")
    v = safe_div(avg_recv, rev)
    return _result(v * 365 if v is not None else None, "Average Trade Receivables / Revenue * 365")


def inventory_days(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    avg_inv = average(get_metric(cy, "inventories"), get_metric(py, "inventories") if py else None)
    cogs = get_metric(cy, "cost_of_materials")
    v = safe_div(avg_inv, cogs)
    return _result(v * 365 if v is not None else None, "Average Inventories / Cost of Materials Consumed * 365")


def payable_days(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    avg_pay = average(get_metric(cy, "trade_payables"), get_metric(py, "trade_payables") if py else None)
    cogs = get_metric(cy, "cost_of_materials")
    v = safe_div(avg_pay, cogs)
    return _result(v * 365 if v is not None else None, "Average Trade Payables / Cost of Materials Consumed * 365")


def asset_turnover(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    avg_assets = average(get_metric(cy, "total_assets"), get_metric(py, "total_assets") if py else None)
    return _result(safe_div(get_metric(cy, "revenue"), avg_assets), "Revenue / Average Total Assets")


def cash_conversion_cycle(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    rd = receivable_days(cy, py)["value"]
    idays = inventory_days(cy, py)["value"]
    pd_ = payable_days(cy, py)["value"]
    if rd is None or idays is None or pd_ is None:
        return _result(None, "Receivable Days + Inventory Days - Payable Days")
    return _result(rd + idays - pd_, "Receivable Days + Inventory Days - Payable Days")


ALL_RATIO_FUNCTIONS = {
    "Current Ratio": ("Liquidity", current_ratio, False),
    "Quick Ratio": ("Liquidity", quick_ratio, False),
    "Working Capital": ("Liquidity", working_capital, False),
    "Debt/Equity": ("Solvency", debt_to_equity, False),
    "Interest Coverage": ("Solvency", interest_coverage, False),
    "Net Debt/EBITDA": ("Solvency", net_debt_to_ebitda, False),
    "Total Debt/EBITDA": ("Solvency", total_debt_to_ebitda, False),
    "EBITDA Margin": ("Profitability", ebitda_margin, False),
    "EBIT Margin": ("Profitability", ebit_margin, False),
    "PAT Margin": ("Profitability", pat_margin, False),
    "ROE": ("Profitability", roe, True),
    "ROA": ("Profitability", roa, True),
    "ROCE": ("Profitability", roce, True),
    "Receivable Days": ("Efficiency", receivable_days, True),
    "Inventory Days": ("Efficiency", inventory_days, True),
    "Payable Days": ("Efficiency", payable_days, True),
    "Asset Turnover": ("Efficiency", asset_turnover, True),
    "Cash Conversion Cycle": ("Efficiency", cash_conversion_cycle, True),
}


def compute_all_ratios(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """Runs every ratio function for a single company-year and returns a
    dict keyed by ratio name, each value containing value/formula/data_complete."""
    out = {}
    for name, (category, func, needs_prior) in ALL_RATIO_FUNCTIONS.items():
        res = func(cy, py) if needs_prior else func(cy)
        res["category"] = category
        out[name] = res
    return out
