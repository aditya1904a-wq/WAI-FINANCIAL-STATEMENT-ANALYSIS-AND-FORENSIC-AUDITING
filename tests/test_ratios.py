"""Unit tests for modules/financial_ratios.py and cashflow_analysis.py."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.financial_ratios import compute_all_ratios, current_ratio, roce, ebitda_margin
from modules.cashflow_analysis import compute_all_cashflow_metrics, free_cash_flow, accrual_ratio

CY = dict(revenue=5000, ebitda=800, ebit=600, finance_costs=100, pat=350, pbt=450, tax_expense=100,
          cost_of_materials=3000, total_current_assets=2000, inventories=600, trade_receivables=500,
          trade_payables=400, short_term_borrowings=200, other_current_liabilities=150,
          long_term_borrowings=800, total_assets=6000, total_equity=3000, cash_and_equivalents=300,
          cfo=400, capex=350)
PY = dict(total_equity=2700, total_assets=5600, trade_receivables=450, inventories=550, trade_payables=380)


def test_current_ratio():
    r = current_ratio(CY)
    assert r["value"] is not None
    assert abs(r["value"] - (2000 / 750)) < 1e-9


def test_roce_uses_average_capital_employed():
    r = roce(CY, PY)
    assert r["value"] is not None
    assert r["value"] > 0


def test_ebitda_margin_is_percentage():
    r = ebitda_margin(CY)
    assert abs(r["value"] - 16.0) < 1e-9  # 800/5000*100


def test_missing_field_returns_none_not_zero():
    incomplete = dict(revenue=5000)  # no EBITDA
    r = ebitda_margin(incomplete)
    assert r["value"] is None
    assert r["data_complete"] is False


def test_all_ratios_runs_without_exception():
    result = compute_all_ratios(CY, PY)
    assert "ROCE" in result
    assert "Current Ratio" in result
    assert all("formula" in v for v in result.values())


def test_free_cash_flow():
    r = free_cash_flow(CY)
    assert r["value"] == 400 - 350


def test_accrual_ratio_degrades_gracefully_without_prior_year():
    # utils.average() degrades to point-in-time total_assets when no prior
    # year is supplied, so this still computes (just less precisely) rather
    # than failing outright.
    r = accrual_ratio(CY, None)
    assert r["value"] is not None
    r2 = accrual_ratio(CY, PY)
    assert r2["value"] is not None
    # With a genuinely missing total_assets figure, it must return None, not 0.
    r3 = accrual_ratio(dict(pat=350, cfo=400), None)
    assert r3["value"] is None


def test_all_cashflow_metrics_runs():
    result = compute_all_cashflow_metrics(CY, PY)
    assert "CFO/PAT" in result
    assert result["CFO/PAT"]["value"] == 400 / 350


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
