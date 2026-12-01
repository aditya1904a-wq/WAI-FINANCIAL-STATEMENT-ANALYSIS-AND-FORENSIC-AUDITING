"""
Part 6 - Financial Integrity & Sustainability Score (FISS).

FISS = 0.25*FR + 0.25*CS + 0.25*EI + 0.15*OQ + 0.10*GD   (each 0-100)

Avoiding double-counting (spec requirement, Part 6 "Scoring requirements"):
the accrual ratio (PAT vs CFO, a POINT-IN-TIME level) is scored only once,
inside Cash-Flow Sustainability. Earnings Integrity instead uses the
Beneish M-score (a different, multi-signal construct) plus the accrual
ratio's multi-year TREND/persistence (volatility, not level) so the same
raw fact is never scored twice under two components. Likewise, DSRI
(receivables vs sales index, already inside Beneish) is not separately
re-scored as "receivable days" anywhere in FISS; receivable-day efficiency
only appears once, inside Operating Quality's cash-conversion-cycle term.

Missing-data handling (Part 6 "Missing data treatment"):
  - Each component is the average of whichever of its sub-scores are
    available; a sub-score with no underlying data is excluded, never
    defaulted to 0 or to a "safe" value.
  - If a whole component has zero available sub-scores, it is left as
    None and the overall FISS is computed from the REMAINING components
    with their weights renormalised to sum to 1 - this is recorded in
    `reweighted` so a reader can see it happened.
  - `data_coverage_pct` reports the % of all possible sub-scores (across
    all 5 components) that were actually available. Below 60% coverage,
    `is_provisional` is set True and the FISS must be displayed as
    provisional rather than a confident conclusion.
"""
from __future__ import annotations
from typing import Optional, Dict, Any, List
import statistics

from modules.utils import get_metric
from modules.financial_ratios import current_ratio, debt_to_equity, interest_coverage, roce, ebitda_margin, \
    cash_conversion_cycle
from modules.cashflow_analysis import cfo_to_pat, cfo_to_ebitda, free_cash_flow, accrual_ratio
from modules.beneish_model import compute_beneish_mscore
from modules.altman_model import compute_altman_zscore

WEIGHTS = {"FR": 0.25, "CS": 0.25, "EI": 0.25, "OQ": 0.15, "GD": 0.10}
PROVISIONAL_COVERAGE_THRESHOLD = 60.0

# Lower bound of each band, descending. The written ranges ("80-100",
# "65-79", etc.) are the display convention, but FISS is a continuous float
# while those bounds are integers - a score like 64.15 is not covered by
# either "50-64" or "65-79" under a naive lo<=score<=hi test, and would
# silently fall through to "Unavailable" despite being a perfectly valid
# score. Classifying by lower-bound-only (first band whose floor the score
# clears, scanned highest-first) removes that gap for any real-valued score.
BANDS = [(80, "Strong"), (65, "Satisfactory"), (50, "Watchlist"), (35, "Weak"), (0, "Critical")]


def _band(score: Optional[float]) -> str:
    if score is None:
        return "Unavailable"
    for lo, label in BANDS:
        if score >= lo:
            return label
    return "Unavailable"


def _clip(v: float) -> float:
    return max(0.0, min(100.0, v))


def _score_higher_better(value: Optional[float], poor: float, excellent: float) -> Optional[float]:
    """Linear 0-100 score; `poor` maps to 0, `excellent` maps to 100."""
    if value is None:
        return None
    if excellent == poor:
        return None
    pct = (value - poor) / (excellent - poor) * 100
    return _clip(pct)


def _score_lower_better(value: Optional[float], excellent: float, poor: float) -> Optional[float]:
    if value is None:
        return None
    if poor == excellent:
        return None
    pct = (poor - value) / (poor - excellent) * 100
    return _clip(pct)


def _avg(scores: List[Optional[float]]) -> Optional[float]:
    clean = [s for s in scores if s is not None]
    if not clean:
        return None
    return sum(clean) / len(clean)


# ---------------------------------------------------------------------------
# Component 1: Financial Resilience (25%)
# ---------------------------------------------------------------------------
def score_financial_resilience(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cr = current_ratio(cy)["value"]
    de = debt_to_equity(cy)["value"]
    ic = interest_coverage(cy)["value"]
    z_input = dict(cy)  # altman needs retained_earnings/market_value_equity if supplied in cy
    altman = compute_altman_zscore(z_input)

    sub_scores = {
        "current_ratio": _score_higher_better(cr, poor=0.8, excellent=2.5),
        "debt_to_equity": _score_lower_better(de, excellent=0.3, poor=2.5),
        "interest_coverage": _score_higher_better(ic, poor=1.0, excellent=8.0),
        "altman_z": _score_higher_better(altman["z_score"], poor=1.0, excellent=3.5) if altman["z_score"] is not None else None,
    }
    return {"score": _avg(list(sub_scores.values())), "sub_scores": sub_scores,
            "coverage_pct": round(100 * sum(1 for v in sub_scores.values() if v is not None) / len(sub_scores), 1)}


# ---------------------------------------------------------------------------
# Component 2: Cash-Flow Sustainability (25%)
# ---------------------------------------------------------------------------
def score_cashflow_sustainability(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfo_pat = cfo_to_pat(cy)["value"]
    cfo_ebitda = cfo_to_ebitda(cy)["value"]
    fcf = free_cash_flow(cy)["value"]
    revenue = get_metric(cy, "revenue")
    fcf_margin = (fcf / revenue * 100) if (fcf is not None and revenue) else None
    acc_ratio = accrual_ratio(cy, py)["value"]

    sub_scores = {
        "cfo_to_pat": _score_higher_better(cfo_pat, poor=0.5, excellent=1.3),
        "cfo_to_ebitda": _score_higher_better(cfo_ebitda, poor=0.3, excellent=0.9),
        "fcf_margin": _score_higher_better(fcf_margin, poor=-5, excellent=10),
        "accrual_ratio_level": _score_lower_better(acc_ratio, excellent=0.0, poor=0.15) if acc_ratio is not None else None,
    }
    return {"score": _avg(list(sub_scores.values())), "sub_scores": sub_scores,
            "coverage_pct": round(100 * sum(1 for v in sub_scores.values() if v is not None) / len(sub_scores), 1)}


# ---------------------------------------------------------------------------
# Component 3: Earnings Integrity (25%)
# ---------------------------------------------------------------------------
def score_earnings_integrity(yearly_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """yearly_data: chronological list (oldest first) of per-year metric
    dicts, at least 2 years for Beneish, ideally 3+ for accrual-trend and
    earnings-consistency terms."""
    if len(yearly_data) < 2:
        beneish = {"m_score": None}
    else:
        beneish = compute_beneish_mscore(yearly_data[-1], yearly_data[-2])

    pat_margins = []
    for y in yearly_data:
        rev, pat = get_metric(y, "revenue"), get_metric(y, "pat")
        if rev and pat is not None:
            pat_margins.append(pat / rev)
    consistency_score = None
    if len(pat_margins) >= 3:
        vol = statistics.pstdev(pat_margins)
        consistency_score = _score_lower_better(vol, excellent=0.01, poor=0.08)

    accrual_trend_score = None
    if len(yearly_data) >= 3:
        ratios = []
        for i in range(1, len(yearly_data)):
            ar = accrual_ratio(yearly_data[i], yearly_data[i - 1])["value"]
            if ar is not None:
                ratios.append(ar)
        if len(ratios) >= 2:
            trend = ratios[-1] - ratios[0]  # worsening (more positive) accrual over time = bad
            accrual_trend_score = _score_lower_better(trend, excellent=-0.02, poor=0.05)

    sub_scores = {
        "beneish_m_score": _score_lower_better(beneish["m_score"], excellent=-3.0, poor=-1.0) if beneish.get("m_score") is not None else None,
        "earnings_consistency": consistency_score,
        "accrual_trend_persistence": accrual_trend_score,
    }
    return {"score": _avg(list(sub_scores.values())), "sub_scores": sub_scores,
            "coverage_pct": round(100 * sum(1 for v in sub_scores.values() if v is not None) / len(sub_scores), 1),
            "beneish_detail": beneish}


# ---------------------------------------------------------------------------
# Component 4: Operating Quality (15%)
# ---------------------------------------------------------------------------
def score_operating_quality(cy: Dict[str, Any], py: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    roce_v = roce(cy, py)["value"]
    margin_v = ebitda_margin(cy)["value"]
    revenue = get_metric(cy, "revenue")
    avg_assets = get_metric(cy, "total_assets")
    at = (revenue / avg_assets) if (revenue and avg_assets) else None
    ccc = cash_conversion_cycle(cy, py)["value"]

    sub_scores = {
        "roce": _score_higher_better(roce_v, poor=5, excellent=25),
        "ebitda_margin": _score_higher_better(margin_v, poor=5, excellent=20),
        "asset_turnover": _score_higher_better(at, poor=0.4, excellent=1.5),
        "cash_conversion_cycle": _score_lower_better(ccc, excellent=20, poor=120) if ccc is not None else None,
    }
    return {"score": _avg(list(sub_scores.values())), "sub_scores": sub_scores,
            "coverage_pct": round(100 * sum(1 for v in sub_scores.values() if v is not None) / len(sub_scores), 1)}


# ---------------------------------------------------------------------------
# Component 5: Governance & Disclosure (10%)
# ---------------------------------------------------------------------------
def score_governance_disclosure(cy: Dict[str, Any], disclosures: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    disclosures = disclosures or {}
    opinion = disclosures.get("audit_opinion_type")
    opinion_score = None
    if opinion is not None:
        opinion_score = {"Unqualified": 100, "Qualified": 50, "Adverse": 10, "Disclaimer": 0}.get(opinion, 50)

    rpt_value = disclosures.get("related_party_transactions_value")
    revenue = get_metric(cy, "revenue")
    rpt_score = None
    if rpt_value is not None and revenue:
        rpt_pct = rpt_value / revenue * 100
        rpt_score = _score_lower_better(rpt_pct, excellent=2, poor=20)

    contingent = disclosures.get("contingent_liabilities_value")
    equity = get_metric(cy, "total_equity")
    contingent_score = None
    if contingent is not None and equity:
        cl_pct = contingent / equity * 100
        contingent_score = _score_lower_better(cl_pct, excellent=5, poor=50)

    policy_changes = disclosures.get("accounting_policy_changes_count")
    policy_score = None
    if policy_changes is not None:
        policy_score = _score_lower_better(policy_changes, excellent=0, poor=3)

    sub_scores = {
        "audit_opinion": opinion_score,
        "related_party_exposure": rpt_score,
        "contingent_liabilities": contingent_score,
        "accounting_policy_stability": policy_score,
    }
    return {"score": _avg(list(sub_scores.values())), "sub_scores": sub_scores,
            "coverage_pct": round(100 * sum(1 for v in sub_scores.values() if v is not None) / len(sub_scores), 1)}


# ---------------------------------------------------------------------------
# Overall FISS
# ---------------------------------------------------------------------------
def compute_fiss(yearly_data: List[Dict[str, Any]], disclosures: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """yearly_data: chronological list (oldest first), last element is the
    year being scored. Needs at least 2 years for most components, 3+ for
    full Earnings Integrity sub-scores."""
    cy = yearly_data[-1]
    py = yearly_data[-2] if len(yearly_data) >= 2 else None

    fr = score_financial_resilience(cy, py)
    cs = score_cashflow_sustainability(cy, py)
    ei = score_earnings_integrity(yearly_data)
    oq = score_operating_quality(cy, py)
    gd = score_governance_disclosure(cy, disclosures)

    components = {"FR": fr["score"], "CS": cs["score"], "EI": ei["score"], "OQ": oq["score"], "GD": gd["score"]}
    available = {k: v for k, v in components.items() if v is not None}

    reweighted = False
    if len(available) < len(components) and available:
        reweighted = True
        active_weight_sum = sum(WEIGHTS[k] for k in available)
        fiss = sum(WEIGHTS[k] / active_weight_sum * v for k, v in available.items())
    elif available:
        fiss = sum(WEIGHTS[k] * v for k, v in available.items())
    else:
        fiss = None

    total_sub_scores = sum(len(c["sub_scores"]) for c in (fr, cs, ei, oq, gd))
    available_sub_scores = sum(sum(1 for v in c["sub_scores"].values() if v is not None) for c in (fr, cs, ei, oq, gd))
    data_coverage_pct = round(100 * available_sub_scores / total_sub_scores, 1) if total_sub_scores else 0.0

    return {
        "fiss_overall_score": round(fiss, 1) if fiss is not None else None,
        "fiss_band": _band(fiss),
        "components": {
            "financial_resilience": fr, "cashflow_sustainability": cs, "earnings_integrity": ei,
            "operating_quality": oq, "governance_disclosure": gd,
        },
        "weights_used": WEIGHTS,
        "reweighted_due_to_missing_component": reweighted,
        "data_coverage_pct": data_coverage_pct,
        "is_provisional": data_coverage_pct < PROVISIONAL_COVERAGE_THRESHOLD or fiss is None,
        "methodology_version": "FISS v1.0",
        "disclaimer": "FISS is an original, transparent screening score. It is NOT a statistically validated "
                      "probability of default and is not an established credit rating.",
    }
