"""Unit tests for modules/data_validation.py."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.data_validation import (
    check_balance_sheet_reconciliation, check_cashflow_reconciliation,
    detect_duplicate_years, detect_missing_years, check_basis_consistency, run_all_validations,
)

BALANCED_YEAR = dict(total_assets=6000, total_equity=3000, trade_payables=400, short_term_borrowings=200,
                      long_term_borrowings=800, other_current_liabilities=150, other_non_current_liabilities=1450)
UNBALANCED_YEAR = dict(total_assets=6000, total_equity=3000, trade_payables=400, short_term_borrowings=200,
                        long_term_borrowings=800, other_current_liabilities=150, other_non_current_liabilities=0)


def test_balance_sheet_reconciliation_passes_when_balanced():
    r = check_balance_sheet_reconciliation(BALANCED_YEAR)
    assert r["status"] == "Pass"


def test_balance_sheet_reconciliation_fails_when_unbalanced():
    r = check_balance_sheet_reconciliation(UNBALANCED_YEAR)
    assert r["status"] == "Fail"


def test_balance_sheet_reconciliation_skips_when_incomplete():
    r = check_balance_sheet_reconciliation(dict(total_assets=6000))
    assert r["status"] == "Skipped"


def test_cashflow_reconciliation():
    year = dict(cfo=400, cfi=-300, cff=-50)
    r = check_cashflow_reconciliation(year, opening_cash=200, closing_cash=250)
    assert r["status"] == "Pass"


def test_duplicate_year_detection():
    records = [{"financial_year": "FY2022-23"}, {"financial_year": "FY2022-23"}]
    r = detect_duplicate_years(records)
    assert r["status"] == "Fail"
    assert "FY2022-23" in r["duplicate_years"]


def test_missing_year_detection():
    records = [{"financial_year": "FY2021-22"}]
    r = detect_missing_years(records, ["FY2021-22", "FY2022-23"])
    assert r["status"] == "Warning"
    assert "FY2022-23" in r["missing_years"]


def test_basis_consistency():
    records = [{"basis": "Consolidated"}, {"basis": "Standalone"}]
    r = check_basis_consistency(records)
    assert r["status"] == "Fail"


def test_run_all_validations_returns_list():
    records = [dict(BALANCED_YEAR, financial_year="FY2024-25", basis="Consolidated")]
    results = run_all_validations(records, ["FY2024-25"])
    assert isinstance(results, list)
    assert len(results) >= 3


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
