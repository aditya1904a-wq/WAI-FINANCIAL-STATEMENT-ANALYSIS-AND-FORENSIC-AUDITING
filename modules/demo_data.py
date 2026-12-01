"""
SYNTHETIC DEMONSTRATION DATA ONLY.

This module exists solely so the dashboard, calculation engine and AI
layer can be demonstrated end-to-end before real annual-report figures
have been extracted and loaded into database/finintel.db. Every value
here is procedurally generated, NOT sourced from any real company filing.

Part 17 "Technical integrity" is explicit: "Do not use synthetic data as
actual company financial information" and "If synthetic data is used for
a demonstration, label it prominently." Accordingly:
  - every dict returned here carries is_synthetic=True
  - the Streamlit dashboard must render a visible "SYNTHETIC DEMO DATA"
    banner whenever modules.data_loader falls back to this module
  - none of this data is written to finintel.db; it is generated
    in-memory, on demand, each time the app runs

Once real figures are extracted from the uploaded annual reports into
financial_statements (via modules/source_tracking.py), modules/data_loader.py
will serve real data instead and this module becomes unused.
"""
from __future__ import annotations
from typing import Dict, Any, List

from config.settings import CANDIDATE_COMPANIES, FINANCIAL_YEARS

# Each company gets a distinct synthetic financial profile so the dashboard
# has something interesting to show across FISS bands / forensic alerts.
_PROFILES = {
    "BHARATFORG": {"base_revenue": 9500, "growth": 0.10, "margin": 0.19, "leverage": "moderate", "quality": "strong"},
    "RKFORGE": {"base_revenue": 2600, "growth": 0.14, "margin": 0.17, "leverage": "high", "quality": "moderate"},
    "BALUFORGE": {"base_revenue": 1400, "growth": 0.22, "margin": 0.18, "leverage": "high", "quality": "moderate"},
    "MMFORGINGS": {"base_revenue": 650, "growth": 0.08, "margin": 0.14, "leverage": "moderate", "quality": "deteriorating"},
}


def _build_year(revenue, margin, leverage, quality, recv_stress=1.0, cfo_stress=1.0):
    ebitda = revenue * margin
    ebit = ebitda * 0.78
    leverage_mult = {"low": 0.10, "moderate": 0.18, "high": 0.30}[leverage]
    pat_base = ebit * 0.62
    cfo = pat_base * 1.05 * cfo_stress
    return dict(
        revenue=round(revenue, 1), other_income=round(revenue * 0.01, 1), total_income=round(revenue * 1.01, 1),
        cost_of_materials=round(revenue * 0.58, 1), changes_in_inventories=round(revenue * 0.01, 1),
        employee_expenses=round(revenue * 0.08, 1), other_expenses=round(revenue * (1 - margin - 0.58 - 0.08 - 0.01), 1),
        ebitda=round(ebitda, 1), depreciation_amortisation=round(ebitda * 0.22, 1), ebit=round(ebit, 1),
        finance_costs=round(revenue * leverage_mult * 0.11, 1), pbt=round(pat_base * 1.28, 1),
        tax_expense=round(pat_base * 0.28, 1), pat=round(pat_base, 1), exceptional_items=0.0,
        cash_and_equivalents=round(revenue * 0.06, 1), bank_balances=round(revenue * 0.02, 1),
        trade_receivables=round(revenue * 0.11 * recv_stress, 1), inventories=round(revenue * 0.12, 1),
        other_current_assets=round(revenue * 0.05, 1), total_current_assets=round(revenue * 0.36, 1),
        ppe=round(revenue * 0.55, 1), cwip=round(revenue * 0.04, 1), intangible_assets=round(revenue * 0.02, 1),
        other_non_current_assets=round(revenue * 0.03, 1), total_assets=round(revenue * 1.25, 1),
        trade_payables=round(revenue * 0.09, 1), short_term_borrowings=round(revenue * leverage_mult * 0.3, 1),
        long_term_borrowings=round(revenue * leverage_mult * 0.7, 1), other_current_liabilities=round(revenue * 0.03, 1),
        other_non_current_liabilities=round(revenue * 0.02, 1),
        total_equity=round(revenue * 1.25 * (1 - leverage_mult * 0.6), 1),
        cfo=round(cfo, 1), cfi=round(-revenue * 0.09, 1), cff=round(-revenue * 0.02, 1),
        capex=round(revenue * 0.085, 1), depreciation=round(ebitda * 0.22, 1),
        working_capital_changes=round(-revenue * 0.01, 1), taxes_paid=round(pat_base * 0.27, 1),
        dividends_paid=round(pat_base * 0.15, 1),
        is_synthetic=True,
    )


def get_synthetic_company_years(ticker: str) -> List[Dict[str, Any]]:
    """Returns a chronological (oldest first) list of 5 synthetic
    company-year dicts for the given candidate ticker."""
    profile = _PROFILES.get(ticker, _PROFILES["MMFORGINGS"])
    years = []
    revenue = profile["base_revenue"] / ((1 + profile["growth"]) ** 4)  # back-cast to FY2021-22 base
    quality = profile["quality"]

    for i, fy in enumerate(FINANCIAL_YEARS):
        recv_stress, cfo_stress = 1.0, 1.0
        if quality == "deteriorating" and i >= 3:
            recv_stress = 1.0 + 0.18 * (i - 2)   # receivables balloon in the last 2 years
            cfo_stress = 1.0 - 0.15 * (i - 2)    # cash conversion weakens
        yd = _build_year(revenue, profile["margin"], profile["leverage"], quality, recv_stress, cfo_stress)
        yd["financial_year"] = fy
        yd["ticker"] = ticker
        years.append(yd)
        revenue *= (1 + profile["growth"])
    return years


def get_synthetic_disclosures(ticker: str) -> Dict[str, Any]:
    profile = _PROFILES.get(ticker, _PROFILES["MMFORGINGS"])
    if profile["quality"] == "deteriorating":
        return dict(audit_opinion_type="Qualified", related_party_transactions_value=profile["base_revenue"] * 0.09,
                    contingent_liabilities_value=profile["base_revenue"] * 0.08,
                    accounting_policy_changes_count=1, key_audit_matters=["Valuation of inventory", "Receivables recoverability"],
                    going_concern_material_uncertainty=False, is_synthetic=True)
    return dict(audit_opinion_type="Unqualified", related_party_transactions_value=profile["base_revenue"] * 0.015,
                contingent_liabilities_value=profile["base_revenue"] * 0.03,
                accounting_policy_changes_count=0, key_audit_matters=["Revenue recognition for long-term contracts"],
                going_concern_material_uncertainty=False, is_synthetic=True)


def get_all_synthetic_companies() -> Dict[str, List[Dict[str, Any]]]:
    return {c["ticker"]: get_synthetic_company_years(c["ticker"]) for c in CANDIDATE_COMPANIES}
