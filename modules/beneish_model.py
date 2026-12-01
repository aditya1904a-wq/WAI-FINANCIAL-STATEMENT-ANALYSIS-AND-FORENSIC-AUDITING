"""
Part 4.5 - Beneish M-Score (original 8-variable specification, Beneish 1999).

Every variable is a year-over-year ratio and therefore needs BOTH the
current year (t) and prior year (t-1) metric dicts. If either year is
missing a required input, that individual component - and therefore the
overall M - is returned as None rather than silently defaulting to a
value that implies no manipulation risk (Part 17: "Do not substitute
arbitrary zeros").

Documented proxy: the extraction schema (Part 3) does not separately
disclose SG&A expense, so SGAI uses `other_expenses` as a labelled proxy.
This is flagged in the result so a reader does not mistake it for the
textbook SG&A figure.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from modules.utils import safe_div, get_metric, coverage_pct

MODEL_VERSION = "Beneish (1999) original 8-variable specification"
SCREENING_THRESHOLD = -1.78  # commonly cited reference point; NOT a validated cutoff for Indian auto-components firms


def _gross_margin(y: Dict[str, Any]) -> Optional[float]:
    sales = get_metric(y, "revenue")
    cogs = get_metric(y, "cost_of_materials")
    if sales is None or cogs is None or sales == 0:
        return None
    return (sales - cogs) / sales


def _asset_quality_proxy(y: Dict[str, Any]) -> Optional[float]:
    """1 - (Current Assets + Net PP&E) / Total Assets"""
    ca = get_metric(y, "total_current_assets")
    ppe = get_metric(y, "ppe")
    ta = get_metric(y, "total_assets")
    if ca is None or ppe is None or ta is None or ta == 0:
        return None
    return 1 - ((ca + ppe) / ta)


def _depreciation_rate(y: Dict[str, Any]) -> Optional[float]:
    dep = get_metric(y, "depreciation_amortisation")
    ppe = get_metric(y, "ppe")
    if dep is None or ppe is None or (dep + ppe) == 0:
        return None
    return dep / (dep + ppe)


def _total_leverage(y: Dict[str, Any]) -> Optional[float]:
    ltb = get_metric(y, "long_term_borrowings")
    stb = get_metric(y, "short_term_borrowings")
    ocl = get_metric(y, "other_current_liabilities")
    tp = get_metric(y, "trade_payables")
    ta = get_metric(y, "total_assets")
    if None in (ltb, stb, ocl, tp, ta) or ta == 0:
        return None
    total_liabilities = ltb + stb + ocl + tp
    return total_liabilities / ta


def compute_beneish_mscore(t: Dict[str, Any], t_minus_1: Dict[str, Any]) -> Dict[str, Any]:
    components: Dict[str, Optional[float]] = {}

    # DSRI - Days Sales in Receivables Index
    recv_t = get_metric(t, "trade_receivables")
    recv_t1 = get_metric(t_minus_1, "trade_receivables")
    sales_t = get_metric(t, "revenue")
    sales_t1 = get_metric(t_minus_1, "revenue")
    dsri_num = safe_div(recv_t, sales_t)
    dsri_den = safe_div(recv_t1, sales_t1)
    components["DSRI"] = safe_div(dsri_num, dsri_den)

    # GMI - Gross Margin Index (prior / current; a GMI > 1 = margin deteriorated)
    gm_t = _gross_margin(t)
    gm_t1 = _gross_margin(t_minus_1)
    components["GMI"] = safe_div(gm_t1, gm_t)

    # AQI - Asset Quality Index
    aq_t = _asset_quality_proxy(t)
    aq_t1 = _asset_quality_proxy(t_minus_1)
    components["AQI"] = safe_div(aq_t, aq_t1)

    # SGI - Sales Growth Index
    components["SGI"] = safe_div(sales_t, sales_t1)

    # DEPI - Depreciation Index (prior rate / current rate)
    dep_rate_t = _depreciation_rate(t)
    dep_rate_t1 = _depreciation_rate(t_minus_1)
    components["DEPI"] = safe_div(dep_rate_t1, dep_rate_t)

    # SGAI - SG&A Index (proxy: other_expenses / revenue)
    sga_t = safe_div(get_metric(t, "other_expenses"), sales_t)
    sga_t1 = safe_div(get_metric(t_minus_1, "other_expenses"), sales_t1)
    components["SGAI"] = safe_div(sga_t, sga_t1)

    # TATA - Total Accruals to Total Assets
    pat_t = get_metric(t, "pat")
    cfo_t = get_metric(t, "cfo")
    ta_t = get_metric(t, "total_assets")
    if None in (pat_t, cfo_t, ta_t) or ta_t == 0:
        components["TATA"] = None
    else:
        components["TATA"] = (pat_t - cfo_t) / ta_t

    # LVGI - Leverage Index
    lev_t = _total_leverage(t)
    lev_t1 = _total_leverage(t_minus_1)
    components["LVGI"] = safe_div(lev_t, lev_t1)

    weights = {
        "DSRI": 0.920, "GMI": 0.528, "AQI": 0.404, "SGI": 0.892,
        "DEPI": 0.115, "SGAI": -0.172, "TATA": 4.679, "LVGI": -0.327,
    }

    missing = [k for k, v in components.items() if v is None]
    if missing:
        m_score = None
    else:
        m_score = -4.84 + sum(weights[k] * components[k] for k in weights)

    coverage = coverage_pct(components)

    return {
        "model": MODEL_VERSION,
        "components": components,
        "missing_components": missing,
        "data_completeness_pct": coverage,
        "m_score": m_score,
        "screening_threshold": SCREENING_THRESHOLD,
        "flagged_for_review": (m_score is not None and m_score > SCREENING_THRESHOLD),
        "interpretation": (
            "Insufficient data to compute a reliable M-Score"
            if m_score is None else
            ("Above the commonly cited screening threshold - warrants further investigation, "
             "this is NOT a fraud determination" if m_score > SCREENING_THRESHOLD
             else "Below the commonly cited screening threshold")
        ),
        "notes": "SGAI uses 'other_expenses' as a documented proxy for SG&A (not separately disclosed in the extraction schema). "
                 "The -1.78 threshold is Beneish's original-sample reference point, not a validated cutoff for Indian "
                 "auto-components companies; treat it as a screening prompt, never as proof of manipulation.",
    }
