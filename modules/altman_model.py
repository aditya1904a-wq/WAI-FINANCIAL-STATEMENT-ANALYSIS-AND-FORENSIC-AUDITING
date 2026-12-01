"""
Part 4.7 - Altman Z-Score.

Model selected: the ORIGINAL 1968 Altman Z-Score for publicly traded
manufacturing companies. This is the correct choice (not Z' or Z'') because
all four candidate companies are listed manufacturers (Part 1), and the
spec requires "the appropriate manufacturing-company model" without mixing
formulas from different Altman variants (Part 4.7).

Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5
  X1 = Working Capital / Total Assets
  X2 = Retained Earnings / Total Assets
  X3 = EBIT / Total Assets
  X4 = Market Value of Equity / Total Liabilities
  X5 = Sales / Total Assets

Zones (original calibration):
  Z > 2.99               -> "Safe" zone
  1.81 <= Z <= 2.99       -> "Grey" zone
  Z < 1.81                -> "Distress" zone

Data limitation (documented, not silently patched):
X2 needs Retained Earnings and X4 needs Market Value of Equity (market
capitalisation), NEITHER of which is in the Part 3 core extraction list.
These must be collected separately (retained earnings from the balance
sheet's "Other Equity" schedule; market cap from NSE/BSE closing price x
shares outstanding on the balance sheet date) and supplied under the keys
`retained_earnings` and `market_value_equity`. If they are not supplied,
the corresponding component - and therefore the overall Z - is returned
as None rather than substituted with a proxy, since the original model's
calibration depends on these exact definitions.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from modules.utils import safe_div, get_metric, coverage_pct

MODEL_VERSION = "Altman Z-Score (1968 original, public manufacturing-company model)"
SAFE_ZONE = 2.99
DISTRESS_ZONE = 1.81


def _total_liabilities(y: Dict[str, Any]) -> Optional[float]:
    ta = get_metric(y, "total_assets")
    eq = get_metric(y, "total_equity")
    if ta is None or eq is None:
        return None
    return ta - eq


def _total_current_liabilities(y: Dict[str, Any]) -> Optional[float]:
    parts = [get_metric(y, k) for k in ("trade_payables", "short_term_borrowings", "other_current_liabilities")]
    if any(p is None for p in parts):
        return None
    return sum(parts)


def compute_altman_zscore(y: Dict[str, Any]) -> Dict[str, Any]:
    components: Dict[str, Optional[float]] = {}

    ta = get_metric(y, "total_assets")
    tca = get_metric(y, "total_current_assets")
    tcl = _total_current_liabilities(y)
    wc = (tca - tcl) if (tca is not None and tcl is not None) else None
    components["X1_working_capital_to_assets"] = safe_div(wc, ta)

    re = get_metric(y, "retained_earnings")  # must be separately supplied - see module docstring
    components["X2_retained_earnings_to_assets"] = safe_div(re, ta)

    ebit = get_metric(y, "ebit")
    components["X3_ebit_to_assets"] = safe_div(ebit, ta)

    mve = get_metric(y, "market_value_equity")  # must be separately supplied - see module docstring
    tl = _total_liabilities(y)
    components["X4_market_equity_to_liabilities"] = safe_div(mve, tl)

    sales = get_metric(y, "revenue")
    components["X5_sales_to_assets"] = safe_div(sales, ta)

    weights = {
        "X1_working_capital_to_assets": 1.2,
        "X2_retained_earnings_to_assets": 1.4,
        "X3_ebit_to_assets": 3.3,
        "X4_market_equity_to_liabilities": 0.6,
        "X5_sales_to_assets": 1.0,
    }

    missing = [k for k, v in components.items() if v is None]
    z_score = None if missing else sum(weights[k] * components[k] for k in weights)

    if z_score is None:
        zone = "Unavailable - insufficient data"
    elif z_score > SAFE_ZONE:
        zone = "Safe Zone"
    elif z_score >= DISTRESS_ZONE:
        zone = "Grey Zone"
    else:
        zone = "Distress Zone"

    return {
        "model": MODEL_VERSION,
        "components": components,
        "missing_components": missing,
        "data_completeness_pct": coverage_pct(components),
        "z_score": z_score,
        "zone": zone,
        "thresholds": {"safe_above": SAFE_ZONE, "distress_below": DISTRESS_ZONE},
        "limitations": (
            "Calibrated on 1968 US manufacturers; applied here as a screening indicator for Indian "
            "auto-component manufacturers, not a validated local default-probability model. "
            "Requires 'retained_earnings' and 'market_value_equity' to be supplied from source documents; "
            "these are not fabricated when missing."
        ),
    }
