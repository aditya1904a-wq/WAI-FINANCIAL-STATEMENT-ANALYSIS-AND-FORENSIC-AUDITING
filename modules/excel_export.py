"""
Part 8 / Deliverable 3 - Excel calculation workbook.

Builds outputs/financial_database.xlsx with one sheet per required
section (Part 8's list). Pulls data through the same modules.data_loader
path the dashboard uses, so the workbook and the dashboard are always
consistent with each other and with the SQLite database (Part 8: "The
workbook must be consistent with the SQLite database and the dashboard").

Run: python modules/excel_export.py
"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils.dataframe import dataframe_to_rows

from config.settings import CANDIDATE_COMPANIES, EXCEL_OUTPUT_PATH
from modules.data_loader import load_company_years, load_disclosures
from modules.financial_ratios import compute_all_ratios
from modules.cashflow_analysis import compute_all_cashflow_metrics
from modules.beneish_model import compute_beneish_mscore
from modules.altman_model import compute_altman_zscore
from modules.piotroski_model import compute_piotroski_fscore
from modules.fiss_scoring import compute_fiss
from modules.forensic_analysis import run_all_forensic_triggers


def _write_df(wb, sheet_name, df: pd.DataFrame):
    ws = wb.create_sheet(sheet_name)
    for row in dataframe_to_rows(df, index=True, header=True):
        ws.append(row)
    return ws


def build_workbook(output_path: Path = EXCEL_OUTPUT_PATH):
    wb = Workbook()
    wb.remove(wb.active)

    company_rows = []
    raw_pl_rows, raw_bs_rows, raw_cf_rows = [], [], []
    ratio_rows, cf_analysis_rows = [], []
    beneish_rows, altman_rows, piotroski_rows = [], [], []
    forensic_rows, fiss_rows, alert_rows = [], [], []
    any_synthetic = False

    for c in CANDIDATE_COMPANIES:
        years, is_synth = load_company_years(c["ticker"])
        any_synthetic = any_synthetic or is_synth
        company_rows.append({"Ticker": c["ticker"], "Name": c["name"], "Sector": c["sector"],
                              "Data Source": "SYNTHETIC DEMO" if is_synth else "Verified"})

        for i, y in enumerate(years):
            fy = y["financial_year"]
            py = years[i - 1] if i >= 1 else None
            disclosures, _ = load_disclosures(c["ticker"], fy)

            for metric in ("revenue", "ebitda", "ebit", "pat", "pbt", "finance_costs"):
                raw_pl_rows.append({"Company": c["name"], "Year": fy, "Metric": metric, "Value": y.get(metric)})
            for metric in ("total_assets", "total_equity", "trade_receivables", "inventories", "total_current_assets"):
                raw_bs_rows.append({"Company": c["name"], "Year": fy, "Metric": metric, "Value": y.get(metric)})
            for metric in ("cfo", "cfi", "cff", "capex"):
                raw_cf_rows.append({"Company": c["name"], "Year": fy, "Metric": metric, "Value": y.get(metric)})

            ratios = compute_all_ratios(y, py)
            for name, r in ratios.items():
                ratio_rows.append({"Company": c["name"], "Year": fy, "Ratio": name, "Value": r["value"], "Formula": r["formula"]})

            cf = compute_all_cashflow_metrics(y, py)
            for name, r in cf.items():
                cf_analysis_rows.append({"Company": c["name"], "Year": fy, "Metric": name, "Value": r["value"]})

            if i >= 1:
                b = compute_beneish_mscore(y, py)
                row = {"Company": c["name"], "Year": fy, "M-Score": b["m_score"], "Flagged": b["flagged_for_review"]}
                row.update(b["components"])
                beneish_rows.append(row)

            a = compute_altman_zscore(y)
            altman_rows.append({"Company": c["name"], "Year": fy, "Z-Score": a["z_score"], "Zone": a["zone"]})

            if i >= 1:
                p = compute_piotroski_fscore(y, py, years[i - 2] if i >= 2 else None)
                piotroski_rows.append({"Company": c["name"], "Year": fy, "F-Score": p["total_score"],
                                        "Interpretation": p["interpretation"]})

            if i >= 1:
                history = years[: i + 1]
                fiss = compute_fiss(history, disclosures)
                fiss_rows.append({"Company": c["name"], "Year": fy, "FISS": fiss["fiss_overall_score"],
                                   "Band": fiss["fiss_band"], "Data Coverage %": fiss["data_coverage_pct"],
                                   "Provisional": fiss["is_provisional"]})

                alerts = run_all_forensic_triggers(history, disclosures)
                for alert in alerts:
                    alert_rows.append({"Company": c["name"], "Year": fy, "Alert": alert["alert_title"],
                                        "Severity": alert["severity"], "Evidence": alert["observed_evidence"]})

    _write_df(wb, "Company Master", pd.DataFrame(company_rows))
    _write_df(wb, "Raw P&L", pd.DataFrame(raw_pl_rows))
    _write_df(wb, "Raw Balance Sheet", pd.DataFrame(raw_bs_rows))
    _write_df(wb, "Raw Cash Flow", pd.DataFrame(raw_cf_rows))
    _write_df(wb, "Financial Ratios", pd.DataFrame(ratio_rows))
    _write_df(wb, "Cash Flow Analysis", pd.DataFrame(cf_analysis_rows))
    _write_df(wb, "Beneish M-Score", pd.DataFrame(beneish_rows))
    _write_df(wb, "Altman Z-Score", pd.DataFrame(altman_rows))
    _write_df(wb, "Piotroski F-Score", pd.DataFrame(piotroski_rows))
    _write_df(wb, "Forensic Indicators", pd.DataFrame(alert_rows))
    _write_df(wb, "FISS Calculations", pd.DataFrame(fiss_rows))
    _write_df(wb, "AI Alerts", pd.DataFrame(alert_rows))  # same source as Forensic Indicators until real AI-layer alerts are logged to DB
    _write_df(wb, "Source Register", pd.DataFrame([{"Note": "Populate from database.source_register once annual report PDFs are supplied and extracted."}]))

    validation_note = "SYNTHETIC DEMO DATA - no real company figures used." if any_synthetic else "Built from verified database records."
    _write_df(wb, "Data Validation", pd.DataFrame([{"Status": validation_note}]))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    print(f"Workbook written to {output_path} ({'SYNTHETIC DEMO DATA' if any_synthetic else 'verified data'})")
    return output_path


if __name__ == "__main__":
    build_workbook()
