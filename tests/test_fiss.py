"""Unit tests for modules/fiss_scoring.py - weight sensitivity, missing-data
handling, and band assignment (Part 11 'FISS testing' requirements)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.fiss_scoring import compute_fiss, WEIGHTS


def mk(rev, pat, cfo, recv_mult=0.10):
    return dict(revenue=rev, ebitda=rev * 0.16, ebit=rev * 0.12, finance_costs=rev * 0.02, pat=pat, pbt=pat * 1.3,
                cost_of_materials=rev * 0.6, total_current_assets=rev * 0.4, inventories=rev * 0.12,
                trade_receivables=rev * recv_mult, trade_payables=rev * 0.08, short_term_borrowings=rev * 0.04,
                other_current_liabilities=rev * 0.03, long_term_borrowings=rev * 0.16, total_assets=rev * 1.2,
                total_equity=rev * 0.6, cfo=cfo, capex=rev * 0.08, depreciation_amortisation=rev * 0.04,
                ppe=rev * 0.5, other_expenses=rev * 0.12)


HEALTHY_YEARS = [mk(4000, 260, 300), mk(4500, 300, 350), mk(5000, 350, 400), mk(5400, 370, 410), mk(5600, 380, 390)]
DISCLOSURES = dict(audit_opinion_type="Unqualified", related_party_transactions_value=80,
                    contingent_liabilities_value=100, accounting_policy_changes_count=0,
                    key_audit_matters=[], going_concern_material_uncertainty=False)


def test_weights_sum_to_one():
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9


def test_fiss_computes_for_healthy_company():
    r = compute_fiss(HEALTHY_YEARS, DISCLOSURES)
    assert r["fiss_overall_score"] is not None
    assert 0 <= r["fiss_overall_score"] <= 100
    assert r["fiss_band"] in ("Strong", "Satisfactory", "Watchlist", "Weak", "Critical")


def test_fiss_degrades_for_deteriorating_company():
    deteriorating_years = [mk(4000, 260, 300), mk(4500, 300, 350), mk(5000, 350, 250, recv_mult=0.22)]
    stressed_disclosures = dict(DISCLOSURES, audit_opinion_type="Qualified", related_party_transactions_value=700)
    r = compute_fiss(deteriorating_years, stressed_disclosures)
    r_healthy = compute_fiss(HEALTHY_YEARS[-3:], DISCLOSURES)
    assert r["fiss_overall_score"] < r_healthy["fiss_overall_score"]


def test_fiss_reweights_when_component_fully_missing():
    # Strip governance disclosure entirely by passing no disclosures
    r_no_disclosures = compute_fiss(HEALTHY_YEARS, disclosures=None)
    assert r_no_disclosures["reweighted_due_to_missing_component"] is True
    assert r_no_disclosures["fiss_overall_score"] is not None


def test_fiss_marks_provisional_below_coverage_threshold():
    minimal_years = [mk(4000, 260, 300), dict(revenue=4500)]  # second year almost empty
    r = compute_fiss(minimal_years, disclosures=None)
    assert r["is_provisional"] is True


def test_fiss_never_assigns_score_outside_0_100():
    for comp_name in ("financial_resilience", "cashflow_sustainability", "earnings_integrity",
                       "operating_quality", "governance_disclosure"):
        r = compute_fiss(HEALTHY_YEARS, DISCLOSURES)
        score = r["components"][comp_name]["score"]
        if score is not None:
            assert 0 <= score <= 100


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
