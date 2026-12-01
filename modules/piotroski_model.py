"""
Part 4.8 - Piotroski F-Score (all 9 binary signals), grouped into
Profitability, Leverage/Liquidity/Funding, and Operating Efficiency
signals as required by the spec.

Each signal needs the current year (t) and prior year (t-1) metric
dicts. A signal that cannot be evaluated because an input is missing is
recorded as None (not scored as 0 or 1) and excluded from the total,
and the result reports how many of the 9 signals were actually scored
(Part 17: "Do not assign arbitrary scores").

Data limitation: the "no new shares issued" signal needs
`shares_outstanding` for both years, which is not in the core Part 3
extraction list (it comes from the capital structure / cover page of
the annual report, same caveat as Altman's market_value_equity). If not
supplied, that signal is left unscored rather than assumed to pass.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from modules.utils import safe_div, get_metric, average
from modules.financial_ratios import current_ratio, _total_current_liabilities


def _roa(y: Dict[str, Any], py: Optional[Dict[str, Any]]) -> Optional[float]:
    pat = get_metric(y, "pat")
    avg_assets = average(get_metric(y, "total_assets"), get_metric(py, "total_assets") if py else None)
    return safe_div(pat, avg_assets)


def _gross_margin(y: Dict[str, Any]) -> Optional[float]:
    rev = get_metric(y, "revenue")
    cogs = get_metric(y, "cost_of_materials")
    if rev is None or cogs is None or rev == 0:
        return None
    return (rev - cogs) / rev


def _leverage(y: Dict[str, Any]) -> Optional[float]:
    ltb = get_metric(y, "long_term_borrowings")
    ta = get_metric(y, "total_assets")
    return safe_div(ltb, ta)


def _signal(condition_value: Optional[bool]):
    if condition_value is None:
        return None
    return 1 if condition_value else 0


def compute_piotroski_fscore(t: Dict[str, Any], t_minus_1: Dict[str, Any],
                              t_minus_2: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    signals: Dict[str, Optional[int]] = {}
    groups = {"Profitability": [], "Leverage_Liquidity_Funding": [], "Operating_Efficiency": []}

    # --- Profitability (4 signals) -----------------------------------
    roa_t = _roa(t, t_minus_1)
    signals["Positive ROA"] = _signal(roa_t > 0 if roa_t is not None else None)
    groups["Profitability"].append("Positive ROA")

    cfo_t = get_metric(t, "cfo")
    signals["Positive CFO"] = _signal(cfo_t > 0 if cfo_t is not None else None)
    groups["Profitability"].append("Positive CFO")

    roa_t1 = _roa(t_minus_1, t_minus_2) if t_minus_2 else None
    delta_roa = (roa_t - roa_t1) if (roa_t is not None and roa_t1 is not None) else None
    signals["Increasing ROA"] = _signal(delta_roa > 0 if delta_roa is not None else None)
    groups["Profitability"].append("Increasing ROA")

    pat_t = get_metric(t, "pat")
    quality = (cfo_t - pat_t) if (cfo_t is not None and pat_t is not None) else None
    signals["Quality of Earnings (CFO > PAT)"] = _signal(quality > 0 if quality is not None else None)
    groups["Profitability"].append("Quality of Earnings (CFO > PAT)")

    # --- Leverage, Liquidity & Source of Funds (3 signals) ------------
    lev_t = _leverage(t)
    lev_t1 = _leverage(t_minus_1)
    delta_lev = (lev_t - lev_t1) if (lev_t is not None and lev_t1 is not None) else None
    signals["Decreasing Leverage"] = _signal(delta_lev < 0 if delta_lev is not None else None)
    groups["Leverage_Liquidity_Funding"].append("Decreasing Leverage")

    cr_t = current_ratio(t)["value"]
    cr_t1 = current_ratio(t_minus_1)["value"]
    delta_cr = (cr_t - cr_t1) if (cr_t is not None and cr_t1 is not None) else None
    signals["Increasing Current Ratio"] = _signal(delta_cr > 0 if delta_cr is not None else None)
    groups["Leverage_Liquidity_Funding"].append("Increasing Current Ratio")

    shares_t = get_metric(t, "shares_outstanding")
    shares_t1 = get_metric(t_minus_1, "shares_outstanding")
    no_dilution = (shares_t <= shares_t1) if (shares_t is not None and shares_t1 is not None) else None
    signals["No New Shares Issued"] = _signal(no_dilution)
    groups["Leverage_Liquidity_Funding"].append("No New Shares Issued")

    # --- Operating Efficiency (2 signals) -----------------------------
    gm_t = _gross_margin(t)
    gm_t1 = _gross_margin(t_minus_1)
    delta_gm = (gm_t - gm_t1) if (gm_t is not None and gm_t1 is not None) else None
    signals["Increasing Gross Margin"] = _signal(delta_gm > 0 if delta_gm is not None else None)
    groups["Operating_Efficiency"].append("Increasing Gross Margin")

    at_t = safe_div(get_metric(t, "revenue"), average(get_metric(t, "total_assets"), get_metric(t_minus_1, "total_assets")))
    at_t1 = safe_div(get_metric(t_minus_1, "revenue"),
                      average(get_metric(t_minus_1, "total_assets"), get_metric(t_minus_2, "total_assets") if t_minus_2 else None))
    delta_at = (at_t - at_t1) if (at_t is not None and at_t1 is not None) else None
    signals["Increasing Asset Turnover"] = _signal(delta_at > 0 if delta_at is not None else None)
    groups["Operating_Efficiency"].append("Increasing Asset Turnover")

    scored = {k: v for k, v in signals.items() if v is not None}
    total_score = sum(scored.values()) if scored else None
    unscored = [k for k, v in signals.items() if v is None]

    group_scores = {}
    for g, names in groups.items():
        vals = [signals[n] for n in names if signals[n] is not None]
        group_scores[g] = {"score": sum(vals) if vals else None, "max_possible": len(names), "signals_scored": len(vals)}

    return {
        "model": "Piotroski F-Score (9 signals)",
        "signals": signals,
        "group_scores": group_scores,
        "total_score": total_score,
        "max_possible_score": 9,
        "signals_scored_count": len(scored),
        "unscored_signals": unscored,
        "interpretation": (
            "Insufficient data" if total_score is None else
            ("Strong fundamentals" if total_score >= 7 else
             "Moderate fundamentals" if total_score >= 4 else "Weak fundamentals")
        ),
        "notes": "No New Shares Issued requires 'shares_outstanding' (capital structure disclosure, not in the "
                 "core P&L/BS/CF extraction list). Increasing ROA and Increasing Asset Turnover need a t-2 year; "
                 "without it they are left unscored rather than assumed.",
    }
