"""
Part 4.9 - Three-factor DuPont analysis.

ROE = Net Profit Margin x Asset Turnover x Equity Multiplier
    = (PAT/Revenue) x (Revenue/Average Total Assets) x (Average Total Assets/Average Total Equity)

Decomposing ROE this way lets the dashboard explain *why* ROE moved
year-over-year (margin-driven vs. efficiency-driven vs. leverage-driven),
directly supporting Part 4.9's requirement to "explain changes in ROE
through the underlying drivers."
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from modules.utils import safe_div, average, get_metric


def compute_dupont(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    pat = get_metric(cy, "pat")
    revenue = get_metric(cy, "revenue")
    avg_assets = average(get_metric(cy, "total_assets"), get_metric(py, "total_assets") if py else None)
    avg_equity = average(get_metric(cy, "total_equity"), get_metric(py, "total_equity") if py else None)

    net_margin = safe_div(pat, revenue)
    asset_turnover = safe_div(revenue, avg_assets)
    equity_multiplier = safe_div(avg_assets, avg_equity)

    if None in (net_margin, asset_turnover, equity_multiplier):
        roe = None
    else:
        roe = net_margin * asset_turnover * equity_multiplier

    return {
        "net_profit_margin": net_margin,
        "asset_turnover": asset_turnover,
        "equity_multiplier": equity_multiplier,
        "roe_decomposed": roe * 100 if roe is not None else None,
        "roe_pct": roe * 100 if roe is not None else None,
        "formula": "ROE = (PAT/Revenue) x (Revenue/Avg Total Assets) x (Avg Total Assets/Avg Total Equity)",
        "data_complete": roe is not None,
    }


def explain_roe_change(cy: Dict[str, Any], py: Dict[str, Any]) -> Dict[str, Any]:
    """Compares this year's DuPont decomposition against last year's so a
    credit analyst can see whether ROE moved because of margin, efficiency
    or leverage - not just that it moved (Part 4.9)."""
    cur = compute_dupont(cy, py)
    # For the prior-year decomposition we'd ideally need a t-2 average base;
    # degrade gracefully to point-in-time if not supplied.
    prior = compute_dupont(py, None)

    drivers = {}
    for key in ("net_profit_margin", "asset_turnover", "equity_multiplier"):
        c, p = cur.get(key), prior.get(key)
        drivers[key] = {
            "current": c, "prior": p,
            "change": (c - p) if (c is not None and p is not None) else None,
        }

    return {"current_year": cur, "prior_year": prior, "driver_changes": drivers}
