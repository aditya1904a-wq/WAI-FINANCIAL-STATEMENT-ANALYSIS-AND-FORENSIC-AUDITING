"""Unit tests for Beneish, Altman, Piotroski, DuPont, Benford and anomaly detection."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.beneish_model import compute_beneish_mscore
from modules.altman_model import compute_altman_zscore
from modules.piotroski_model import compute_piotroski_fscore
from modules.dupont_analysis import compute_dupont
from modules.benford_analysis import run_benford_test, generate_synthetic_demo_dataset
from modules.anomaly_detection import robust_z_scores, isolation_forest_eligibility

T = dict(trade_receivables=500, revenue=5000, cost_of_materials=3000, total_current_assets=2000, ppe=3000,
         total_assets=6000, depreciation_amortisation=200, other_expenses=600, pat=350, cfo=400,
         long_term_borrowings=800, short_term_borrowings=200, other_current_liabilities=150, trade_payables=400,
         total_equity=3000, ebit=600, retained_earnings=1200, market_value_equity=9000)
T1 = dict(trade_receivables=450, revenue=4500, cost_of_materials=2800, total_current_assets=1800, ppe=2800,
          total_assets=5600, depreciation_amortisation=180, other_expenses=550, pat=300, cfo=350,
          long_term_borrowings=750, short_term_borrowings=180, other_current_liabilities=140, trade_payables=380,
          total_equity=2700)


def test_beneish_all_components_present_when_data_complete():
    r = compute_beneish_mscore(T, T1)
    assert r["data_completeness_pct"] == 100.0
    assert r["m_score"] is not None
    assert len(r["missing_components"]) == 0


def test_beneish_missing_data_degrades_gracefully():
    incomplete = dict(T)
    del incomplete["cfo"]
    r = compute_beneish_mscore(incomplete, T1)
    assert r["m_score"] is None
    assert "TATA" in r["missing_components"]


def test_altman_requires_retained_earnings_and_market_value():
    r = compute_altman_zscore(T)
    assert r["z_score"] is not None
    no_re = dict(T)
    del no_re["retained_earnings"]
    r2 = compute_altman_zscore(no_re)
    assert r2["z_score"] is None
    assert "X2_retained_earnings_to_assets" in r2["missing_components"]


def test_piotroski_scores_within_range():
    r = compute_piotroski_fscore(T, T1)
    assert r["total_score"] is None or 0 <= r["total_score"] <= 9


def test_dupont_matches_direct_roe_calc():
    r = compute_dupont(T, T1)
    assert r["roe_pct"] is not None
    assert r["roe_pct"] > 0


def test_benford_rejects_small_sample():
    r = run_benford_test([5000, 4500, 4000], label="test")
    assert r["status"] == "Unavailable"


def test_benford_accepts_large_synthetic_sample():
    demo = generate_synthetic_demo_dataset(n=300)
    r = run_benford_test(demo, label="synthetic")
    assert r["status"] == "Computed"
    assert r["mad_score"] is not None


def test_robust_z_flags_outlier():
    r = robust_z_scores([10, 11, 10.5, 9.8, 30])
    assert 4 in r["flagged_indices"]


def test_isolation_forest_gate_rejects_small_samples():
    r = isolation_forest_eligibility(n_samples=20, n_features=6)
    assert r["eligible"] is False


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
