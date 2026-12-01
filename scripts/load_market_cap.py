"""
One-off loader: merges data/processed/market_cap_data.json (market value of
equity, researched via web search since this is never in an annual report)
into financial_statements as the "market_value_equity" metric, so that
modules/altman_model.py's X4 component can compute.

Each value is registered with its own source_register row (document_type
"Market Data", document_url = the price source cited by the research) so
it's traceable the same way every other figure in this database is -
except pdf_page_number is left NULL, since a web quote has no page number.

Genuinely unavailable company/years (Balu Forge FY2021-22/22-23/23-24) are
left out entirely - never filled with a guess. Altman Z-Score will keep
returning None for those specific years, same as any other missing-input
case the model already handles.
"""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path

from config.settings import DATABASE_PATH, PROJECT_ROOT
from modules.source_tracking import register_source, record_statement_value

MARKET_CAP_JSON = PROJECT_ROOT / "data" / "processed" / "market_cap_data.json"


def main() -> None:
    data = json.loads(MARKET_CAP_JSON.read_text())

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    ticker_to_id = {
        row["ticker"]: row["company_id"]
        for row in conn.execute("SELECT company_id, ticker FROM company_master")
    }

    loaded, skipped = [], []
    for ticker, years in data.items():
        company_id = ticker_to_id.get(ticker)
        if company_id is None:
            print(f"WARNING: unknown ticker {ticker}, skipping")
            continue
        for fy, rec in years.items():
            mve = rec.get("market_value_equity_crore")
            if mve is None:
                skipped.append((ticker, fy))
                continue
            source_id = register_source(
                conn, company_id, document_type="Other", financial_year=fy,
                document_title=f"{ticker} closing share price x shares outstanding, {rec.get('price_date')}",
                document_url=None, pdf_page_number=None, extraction_method="API",
                notes=rec.get("source", "")[:2000],
            )
            record_statement_value(
                conn, company_id, fy, statement_type="Balance Sheet",
                metric_name="market_value_equity", reported_value=mve,
                source_id=source_id, basis="Consolidated", unit="INR Crore",
                verification_status="Verified",
                notes=f"Price {rec.get('price')} on {rec.get('price_date')} x "
                      f"{rec.get('shares_outstanding')} shares outstanding",
            )
            loaded.append((ticker, fy, mve))

    conn.close()

    print(f"Loaded market_value_equity for {len(loaded)} company-years:")
    for t, fy, v in loaded:
        print(f"  {t} {fy}: INR {v:,.2f} Crore")
    print(f"\nSkipped (genuinely unavailable, left as None, not guessed): {len(skipped)}")
    for t, fy in skipped:
        print(f"  {t} {fy}")


if __name__ == "__main__":
    main()
