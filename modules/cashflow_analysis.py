"""
Part 4.3 - Cash-flow intelligence.

Uses the same canonical metric-key convention as financial_ratios.py.
Cash-flow specific keys: cfo, cfi, cff, capex, depreciation,
working_capital_changes, taxes_paid, dividends_paid.
"""
from __future__ import annotations
from typing import Optional, Dict, Any, List
from modules.utils import safe_div, average, get_metric


def _result(value, formula, limitation=""):
    return {"value": value, "formula": formula, "data_complete": value is not None, "limitation": limitation}


def cfo_to_pat(cy: Dict[str, Any]) -> Dict[str, Any]:
    return _result(
        safe_div(get_metric(cy, "cfo"), get_metric(cy, "pat")),
        "Cash Flow from Operations / PAT",
        "Distorted by one-off exceptional items in PAT; read alongside the accrual ratio.",
    )


def cfo_to_ebitda(cy: Dict[str, Any]) -> Dict[str, Any]:
    return _result(
        safe_div(get_metric(cy, "cfo"), get_metric(cy, "ebitda")),
        "Cash Flow from Operations / EBITDA",
        "EBITDA excludes working-capital movements captured in CFO, so ratio can exceed 1.",
    )


def cfo_to_revenue(cy: Dict[str, Any]) -> Dict[str, Any]:
    v = safe_div(get_metric(cy, "cfo"), get_metric(cy, "revenue"))
    return _result(v * 100 if v is not None else None, "Cash Flow from Operations / Revenue * 100")


def free_cash_flow(cy: Dict[str, Any]) -> Dict[str, Any]:
    cfo = get_metric(cy, "cfo")
    capex = get_metric(cy, "capex")
    if cfo is None or capex is None:
        return _result(None, "Operating Cash Flow - Capital Expenditure")
    return _result(cfo - capex, "Operating Cash Flow - Capital Expenditure")


def accrual_ratio(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sloan-style accrual ratio: (PAT - CFO) / Average Total Assets.
    A persistently high ratio flags earnings driven by accruals rather
    than cash - an earnings-quality red flag (Part 4.6)."""
    pat = get_metric(cy, "pat")
    cfo = get_metric(cy, "cfo")
    avg_assets = average(get_metric(cy, "total_assets"), get_metric(py, "total_assets") if py else None)
    if pat is None or cfo is None or avg_assets is None:
        return _result(None, "(PAT - CFO) / Average Total Assets",
                        "Requires PAT, CFO and average total assets across two consecutive years.")
    v = safe_div(pat - cfo, avg_assets)
    return _result(v, "(PAT - CFO) / Average Total Assets")


def operating_cash_conversion(cy: Dict[str, Any]) -> Dict[str, Any]:
    """CFO / EBITDA expressed as a conversion efficiency (same inputs as
    cfo_to_ebitda but reported separately per Part 4.3 item 6)."""
    return cfo_to_ebitda(cy)


def five_year_cumulative_cfo_vs_pat(yearly_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """yearly_data: list of per-year metric dicts across however many years
    are available (ideally 5). Returns cumulative totals and the gap, with
    an explicit count of how many years actually had both figures."""
    cum_cfo, cum_pat, n = 0.0, 0.0, 0
    for yd in yearly_data:
        cfo = get_metric(yd, "cfo")
        pat = get_metric(yd, "pat")
        if cfo is not None and pat is not None:
            cum_cfo += cfo
            cum_pat += pat
            n += 1
    if n == 0:
        return {"cumulative_cfo": None, "cumulative_pat": None, "gap": None,
                "years_used": 0, "formula": "Sum(CFO) vs Sum(PAT) across available years"}
    return {
        "cumulative_cfo": cum_cfo,
        "cumulative_pat": cum_pat,
        "gap": cum_cfo - cum_pat,
        "years_used": n,
        "formula": "Sum(CFO) vs Sum(PAT) across available years",
    }


def compute_all_cashflow_metrics(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    return {
        "CFO/PAT": cfo_to_pat(cy),
        "CFO/EBITDA": cfo_to_ebitda(cy),
        "CFO/Revenue": cfo_to_revenue(cy),
        "Free Cash Flow": free_cash_flow(cy),
        "Accrual Ratio": accrual_ratio(cy, py),
        "Operating Cash Conversion": operating_cash_conversion(cy),
    }
