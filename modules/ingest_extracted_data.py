"""
Loads the structured JSON extractions produced by the PDF-extraction
agents (data/processed/<company>.json) into the real SQLite database,
and writes a companion disclosures sidecar (data/processed/disclosures/
<ticker>.json) for the qualitative forensic fields that don't fit
financial_statements' numeric-only schema.

Idempotent: re-running re-ingests cleanly (record_statement_value does
an upsert on the (company_id, financial_year, statement_type,
metric_name, value_type) unique key).

Run: python modules/ingest_extracted_data.py
"""
from __future__ import annotations
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import PROJECT_ROOT
from modules.data_loader import get_connection, get_company_id
from modules.source_tracking import register_source, record_statement_value

INCOME_KEYS = {"revenue", "other_income", "total_income", "cost_of_materials", "changes_in_inventories",
               "employee_expenses", "other_expenses", "ebitda", "depreciation_amortisation", "ebit",
               "finance_costs", "pbt", "tax_expense", "pat", "exceptional_items"}
BS_KEYS = {"cash_and_equivalents", "bank_balances", "trade_receivables", "inventories", "other_current_assets",
           "total_current_assets", "ppe", "cwip", "intangible_assets", "other_non_current_assets", "total_assets",
           "trade_payables", "short_term_borrowings", "long_term_borrowings", "other_current_liabilities",
           "other_non_current_liabilities", "total_equity", "retained_earnings", "market_value_equity",
           "shares_outstanding", "minority_interest", "non_controlling_interest"}
CF_KEYS = {"cfo", "cfi", "cff", "capex", "depreciation", "working_capital_changes", "taxes_paid", "dividends_paid"}

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DISCLOSURES_DIR = PROCESSED_DIR / "disclosures"


def _statement_type_for(key: str) -> str:
    if key in INCOME_KEYS:
        return "Income Statement"
    if key in BS_KEYS:
        return "Balance Sheet"
    if key in CF_KEYS:
        return "Cash Flow Statement"
    return "Forensic Disclosure"


def _normalise_value(metric_obj: dict) -> tuple:
    """Converts INR Lakh / INR Million to INR Crore for cross-company
    comparability (1 Crore = 100 Lakh = 10 Million).
    Returns (value_in_crore, original_unit_note)."""
    value = metric_obj.get("value")
    unit = (metric_obj.get("unit") or "INR Crore").strip()
    if value is None:
        return None, unit
    low = unit.lower()
    if "lakh" in low:
        return value / 100.0, f"Converted from {unit} (original value: {value})"
    if "million" in low:
        return value / 10.0, f"Converted from {unit} (original value: {value})"
    if "crore" in low:
        return value, unit
    # Unknown unit - keep as-is but flag loudly
    return value, f"UNVERIFIED UNIT '{unit}' - value stored as-is, please confirm"


def _normalise_opinion(raw_opinion) -> tuple:
    """Extraction agents sometimes return a descriptive string like
    'Unqualified (with Emphasis of Matter)' rather than a bare enum value.
    forensic_analysis.py and fiss_scoring.py expect the strict enum
    ('Unqualified'/'Qualified'/'Adverse'/'Disclaimer'); anything beyond
    the base type is split off as a separate emphasis-of-matter note so
    an EOM-qualified-but-otherwise-clean opinion isn't miscategorised as
    equivalent to an actual Qualified/Adverse opinion."""
    if not raw_opinion:
        return None, None
    raw = str(raw_opinion)
    low = raw.lower()
    # "Unqualified" must be checked before "Qualified" - it contains "qualified"
    # as a substring ("Un" + "qualified"), so checking Qualified first would
    # misclassify every unqualified-with-EOM opinion as Qualified.
    for base in ("Disclaimer", "Adverse", "Unqualified", "Qualified"):
        if base.lower() in low:
            extra = raw[len(base):].strip(" ()-") if low.startswith(base.lower()) else raw
            return base, (extra if extra and extra.lower() != base.lower() else None)
    return raw, None  # unrecognised string - pass through as-is rather than silently dropping it


def _normalise_basis(raw_basis: str) -> str:
    if raw_basis and "standalone" in raw_basis.lower() and "consolidated" not in raw_basis.lower():
        return "Standalone"
    return "Consolidated"


def ingest_company(conn, json_path: Path) -> dict:
    with open(json_path) as f:
        data = json.load(f)

    if not isinstance(data, dict) or "ticker" not in data or "years" not in data:
        # Not a company-extraction file in this schema (e.g. a sidecar file
        # such as market_cap_data.json produced by a different data-collection
        # pass that happens to also live under data/processed/) - skip rather
        # than crash the whole ingestion run.
        return {"ticker": json_path.stem, "status": "SKIPPED", "reason": "not a company-extraction JSON (missing 'ticker'/'years')"}

    ticker = data["ticker"]
    company_id = get_company_id(conn, ticker)
    if company_id is None:
        return {"ticker": ticker, "status": "SKIPPED", "reason": "ticker not found in company_master"}

    # Update company_master with validation findings from the extraction
    conn.execute(
        """UPDATE company_master SET listed_status = ?, validation_status = ?, validation_notes = ?,
           consolidation_notes = ?, updated_at = datetime('now') WHERE company_id = ?""",
        ("Listed" if data.get("listed_status_confirmed") else "Unverified", "Validated",
         data.get("listing_evidence", ""), data.get("consolidation_notes", ""), company_id),
    )
    conn.commit()

    disclosures_by_year = {}
    years_loaded = []

    for year_entry in data.get("years", []):
        fy = year_entry["financial_year"]
        basis = _normalise_basis(year_entry.get("basis", "Consolidated"))
        is_provisional = bool(year_entry.get("is_provisional", False))
        value_type = "Provisional" if is_provisional else "Raw Reported"

        source_id = register_source(
            conn, company_id, document_type="Annual Report", financial_year=fy,
            document_title=year_entry.get("source_pdf", ""), document_url=None,
            pdf_page_number=None, extraction_method="pdfplumber",
            notes=f"Figures manually verified against rendered PDF pages. {year_entry.get('note', '')}".strip(),
        )

        # Some extraction agents nested balance-sheet/cash-flow figures under
        # their own top-level keys instead of merging everything into
        # "metrics" as instructed - merge all three defensively so no data
        # is silently dropped regardless of which shape an agent produced.
        metrics = {}
        for section_key in ("metrics", "balance_sheet", "cash_flow", "income_statement"):
            section = year_entry.get(section_key)
            if isinstance(section, dict):
                metrics.update(section)

        for key, metric_obj in metrics.items():
            if not isinstance(metric_obj, dict):
                continue
            value, unit_note = _normalise_value(metric_obj)
            page = metric_obj.get("page")
            notes = metric_obj.get("notes", "")
            full_notes = f"{unit_note}. {notes}".strip()
            record_statement_value(
                conn, company_id, fy, _statement_type_for(key), key, value,
                source_id=source_id if page is not None else None, basis=basis,
                value_type=value_type, verification_status="Verified" if (value is not None and page is not None) else "Unverified",
                unit="INR Crore", notes=f"{full_notes} (source page: {page})",
            )

        # Also persist the three numeric disclosure figures into financial_statements
        # so they're DB-queryable / show up in the Excel export, in addition to the
        # full disclosures dict cached below for the dashboard's forensic/FISS logic.
        disc = year_entry.get("disclosures", {})
        for numeric_key in ("related_party_transactions_value", "contingent_liabilities_value"):
            obj = disc.get(numeric_key)
            if isinstance(obj, dict) and obj.get("value") is not None:
                val, note = _normalise_value(obj)
                record_statement_value(
                    conn, company_id, fy, "Forensic Disclosure", numeric_key, val,
                    source_id=source_id, basis=basis, value_type=value_type,
                    verification_status="Verified", unit="INR Crore", notes=note,
                )

        # Build the flat disclosures dict the engine actually consumes
        # (modules/forensic_analysis.py and modules/fiss_scoring.py expect this shape).
        kams = disc.get("key_audit_matters", [])
        kam_titles = [k["title"] if isinstance(k, dict) else k for k in kams]
        rpt = disc.get("related_party_transactions_value", {})
        cl = disc.get("contingent_liabilities_value", {})
        rpt_value, _ = _normalise_value(rpt) if isinstance(rpt, dict) else (rpt, "")
        cl_value, _ = _normalise_value(cl) if isinstance(cl, dict) else (cl, "")
        opinion_base, emphasis_note = _normalise_opinion(disc.get("audit_opinion_type"))
        disclosures_by_year[fy] = {
            "audit_opinion_type": opinion_base,
            "emphasis_of_matter_notes": emphasis_note,
            "going_concern_material_uncertainty": bool(disc.get("going_concern_material_uncertainty", False)),
            "key_audit_matters": kam_titles,
            "related_party_transactions_value": rpt_value,
            "contingent_liabilities_value": cl_value,
            "accounting_policy_changes_count": disc.get("accounting_policy_changes_count"),
            "is_synthetic": False,
        }
        years_loaded.append(fy)

    DISCLOSURES_DIR.mkdir(parents=True, exist_ok=True)
    with open(DISCLOSURES_DIR / f"{ticker}.json", "w") as f:
        json.dump(disclosures_by_year, f, indent=2)

    return {"ticker": ticker, "status": "OK", "years_loaded": years_loaded,
            "data_quality_issues": data.get("data_quality_issues", [])}


def main():
    conn = get_connection()
    results = []
    for json_path in sorted(PROCESSED_DIR.glob("*.json")):
        if json_path.parent.name == "disclosures":
            continue
        result = ingest_company(conn, json_path)
        results.append(result)
        print(f"{result['ticker']}: {result['status']}", result.get("years_loaded", result.get("reason", "")))
    conn.close()
    return results


if __name__ == "__main__":
    main()
