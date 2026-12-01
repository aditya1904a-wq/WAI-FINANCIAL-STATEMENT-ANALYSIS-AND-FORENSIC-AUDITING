# FININTEL AI

**Financial Integrity, Credit Risk & Forensic Intelligence Platform**

An AI-enabled financial analysis and decision-support dashboard for corporate credit analysts, covering four Indian auto-components / forgings manufacturers: **Bharat Forge, Ramkrishna Forgings, Balu Forge Industries, and M M Forgings**.

## ✅ Current Status: Real Verified Data Loaded for All 4 Companies

Annual report PDFs for all four companies were supplied, extracted (with page-level citations for every figure), validated, and loaded into `database/finintel.db`. The dashboard, Excel workbook, and all 31 unit tests run against this real data. Years available per company (target window: FY2021-22 to FY2025-26, Consolidated basis):

| Company | Years loaded | Gaps / notes |
|---|---|---|
| Bharat Forge Limited | FY2021-22 – FY2025-26 (all 5) | Clean, all 5 years complete. BSE 500493 / NSE BHARATFORG. |
| Ramkrishna Forgings Limited | FY2021-22 – FY2025-26 (all 5) | **FY2024-25 received a Qualified audit opinion** (inventory book-vs-physical discrepancy ~₹220cr) plus a Disclaimer on internal financial controls — see Forensic Investigation Centre. NSE RKFORGE / BSE 532527. |
| Balu Forge Industries Limited | FY2021-22 – FY2025-26 (all 5, gap resolved) | The original FY2022-23/FY2023-24 gap (two mislabeled source PDFs) has been **resolved** — the correct annual reports were supplied and extracted; see `data/processed/balu_forge_summary.md`. Figures are in ₹ Lakh, converted to ₹ Crore. One remaining lower-priority issue: the source PDF filed as `Balu_Forge_Annual_Report_FY2024-25.pdf` is itself still mislabeled (it's actually an M M Forgings FY2020-21 AGM notice) — FY2024-25's figures were instead sourced from the FY2025-26 report's own prior-year comparative column and cross-validated against the previously-loaded FY2024-25 figures (exact match on total equity), so the data is trustworthy, but a correctly-labelled source PDF for that specific year should still be obtained in a future pass. BSE 531112 / NSE BALUFORGE. |
| M M Forgings Limited | FY2021-22 – FY2025-26 (5, plus bonus FY2020-21) | FY2021-22 was recovered from the prior-year comparative column of the FY2022-23 report (the standalone FY2021-22 report itself wasn't supplied) — flagged with slightly lower confidence. NSE MMFL-EQ / BSE 522241. |

Every figure in the database carries a `source_register` entry (PDF filename + page) and a `verification_status`. Qualitative forensic disclosures (audit opinion, KAMs, related-party values, contingent liabilities) are cached per company/year in `data/processed/disclosures/<ticker>.json` — see `modules/ingest_extracted_data.py`.

To refresh or extend this (e.g. backfill Balu Forge's missing years), add PDFs under `data/financial_reports/<company>/`, re-extract into `data/processed/<company>.json` following the schema in `modules/ingest_extracted_data.py`'s docstring, then re-run `python modules/ingest_extracted_data.py`. A company with no real data automatically falls back to clearly-labelled synthetic demo data (`modules/demo_data.py`) — this is how the dashboard behaved before real data was loaded, and still applies to any future company added without source documents.

## Installation

```bash
pip install -r requirements.txt --break-system-packages   # or use a virtualenv
python database/db_init.py                                 # creates database/finintel.db and seeds company_master
```

## Running the Application

```bash
streamlit run app.py
```

Opens the 7-page dashboard at `http://localhost:8501`:

1. **Executive Intelligence** (`app.py`) — headline FISS, Altman Z, CFO/PAT, ROCE, top alerts, credit recommendation
2. **Financial Statement Analysis** — income statement, balance sheet, cash flow, horizontal/vertical analysis
3. **Credit Risk & Financial Health** — liquidity/solvency/profitability/efficiency ratios, Altman Z-Score, Piotroski F-Score
4. **Earnings Quality & Cash-Flow Intelligence** — CFO/PAT, CFO/EBITDA, accrual ratio, Beneish M-Score
5. **Forensic Investigation Centre** — rule-based investigation triggers, root-cause analysis, Benford's Law module, disclosures
6. **Peer Comparison** — all four companies side by side on FISS, ratios, Altman, Piotroski
7. **AI Analyst & Decision Centre** — grounded Q&A, credit decision-support, AI prompt/output log

## Running Tests

```bash
python -m pytest tests/ -v
```

31 tests across `test_ratios.py`, `test_models.py` (Beneish/Altman/Piotroski/DuPont/Benford/anomaly detection), `test_fiss.py`, and `test_data_validation.py`.

## Generating the Excel Workbook

```bash
python modules/excel_export.py
```

Writes `outputs/financial_database.xlsx` with 14 sheets (Company Master, Raw P&L/Balance Sheet/Cash Flow, Financial Ratios, Cash Flow Analysis, Beneish, Altman, Piotroski, Forensic Indicators, FISS Calculations, AI Alerts, Source Register, Data Validation) — built from the same data path as the dashboard, so the two always agree.

## Database Structure

SQLite database at `database/finintel.db`, schema in `database/schema.sql`:

| Table | Purpose |
|---|---|
| `company_master` | Candidate company universe + validation status |
| `financial_statements` | Every raw/normalised line item, one row per fact, tagged with source |
| `financial_ratios` | All computed ratios (never hand-entered) |
| `forensic_indicators` | Beneish, Altman, Piotroski, Sloan, Benford, anomaly scores |
| `fiss_scores` | The proprietary FISS score and its 5 components |
| `ai_insights` | Investigation alerts, root-cause analyses, credit recommendations, Q&A |
| `source_register` | Document/page provenance for every figure |
| `audit_trail` | Every write, for reproducibility |

## Loading Real Data

1. Place annual report PDFs in `data/financial_reports/`.
2. Use `modules/data_extraction.py` (`pdfplumber`-based) to pull forensic disclosures (audit opinion, KAMs, related-party mentions) with page numbers.
3. Use `modules/source_tracking.py`'s `register_source()` and `record_statement_value()` to write verified figures into `financial_statements`, each tagged with a `source_register_id`.
4. Re-run the dashboard — `modules/data_loader.py` will now serve real data for that company instead of falling back to synthetic data.

**Table mapping is deliberately manual** (`extract_tables_from_page()` returns raw grids, not auto-mapped columns): annual report table layouts vary enough across issuers that automatic column-to-metric mapping would risk silently mis-assigning a figure to the wrong year or line item.

## API Configuration (Optional AI Layer Enrichment)

Copy `.env.example` to `.env`. The platform is **fully functional without any API key** — `modules/ai_engine.py` uses a deterministic rule-based engine by default (`LLM_PROVIDER=none`). To enable narrative enrichment from an LLM, set `LLM_PROVIDER=anthropic` or `openai` and supply the matching API key. All five AI functions (document intelligence, multi-signal anomaly interpretation, historical/peer intelligence, root-cause assistant, credit decision-support) work in rule-based mode; the LLM path only adds prose, never new figures — Python remains the source of truth for every number (see `modules/ai_engine.py` docstring).

## Known Limitations

- **Balance sheet reconciliation still fails for Bharat Forge (5-11% gap) and Ramkrishna Forgings (4-7% gap)** — `modules/data_validation.py`'s check correctly flags that Total Assets doesn't tie to Total Equity + Total Liabilities as extracted. Non-controlling interest (minority interest) has since been extracted and added (see below), and was tested directly against this hypothesis — it turned out **not** to be the cause: it's a negligible fraction of total assets for Bharat Forge and literally zero for Ramkrishna Forgings (confirmed from source), so adding it barely moves the gap at all. The more likely driver, per the extraction notes, is one or more untranscribed current-liability sub-lines (lease liabilities, derivative instruments, other financial liabilities, provisions) that Bharat Forge's balance sheet format splits out separately rather than rolling into a single reported total — these were never part of the original extraction scope. This remains a genuine, documented architectural gap, not something papered over. Balu Forge and M M Forgings pass reconciliation cleanly.
- **Balu Forge's 2-year data gap is now resolved** — the two correctly-labelled FY2022-23 and FY2023-24 annual reports were supplied and extracted; all 5 years (FY2021-22 through FY2025-26) are now loaded. One smaller residual issue remains: the source PDF still filed under `Balu_Forge_Annual_Report_FY2024-25.pdf` is itself mislabeled (it's actually an unrelated M M Forgings document) — FY2024-25's own figures were instead recovered from FY2025-26's prior-year comparative column and cross-validated (exact match on total equity) against what was already loaded, so the figures are trustworthy, but a correctly-labelled FY2024-25 source should still be sourced eventually.
- **M M Forgings' FY2021-22 was recovered from the FY2022-23 report's prior-year comparative column**, not from a standalone FY2021-22 annual report (which wasn't supplied) — carries slightly lower confidence since comparatives are occasionally restated.
- **Altman Z-Score now computes for most company-years** — `retained_earnings` was re-extracted from each company's Reserves & Surplus / Statement of Changes in Equity note, and `market_value_equity` (market capitalisation) was researched separately per fiscal year-end from historical BSE/NSE closing prices × shares outstanding, since neither figure appears in a standard P&L/BS/CF extraction. It still correctly returns "Unavailable" rather than a fabricated number for: **Bharat Forge FY2021-22 and FY2022-23** (missing a current-liability sub-line needed for the working-capital component — the same gap noted above), **Balu Forge FY2021-22 through FY2023-24** (no verifiable historical share price exists — the company traded under a different name, "Amaze Entertech Ltd", until Oct 2020 and wasn't NSE-listed until Apr 2024, and extensive search across multiple data providers found no accessible BSE-only historical quote for these dates), and **M M Forgings FY2020-21** (that year's balance-sheet format has no minority-interest line at all, a structural absence rather than a disclosure gap). Interpretive caveat: Altman's original 1968 calibration can produce very high Z-scores for small, richly-valued, low-debt companies (seen with Balu Forge, where market cap is ~35x its book total liabilities) — this is a known characteristic of applying the model to small-caps with speculative valuations, not a data error.
- **Minority interest / non-controlling interest** has been added as a new field. It is genuinely zero for Ramkrishna Forgings and Balu Forge (confirmed absent on their consolidated balance sheets, not just unextracted), present and small for Bharat Forge (and negative in later years, i.e. accumulated losses attributable to minority shareholders), and absent from M M Forgings' FY2020-21 balance-sheet format specifically.
- **Fixed a band-classification boundary bug surfaced by this real data**: the FISS score's letter-grade bands (`modules/fiss_scoring.py`) previously used inclusive integer ranges like "50-64" and "65-79" — a real-valued score landing between 64 and 65 (which is exactly what Bharat Forge's score did) fell through the gap and was mislabeled "Unavailable" despite computing correctly. Fixed to classify by lower-bound only, with no gaps possible for any score in 0-100; all 31 unit tests still pass and the fix was verified against the exact edge values (64.0, 64.99, 65.0, etc.).
- **Figures were supplied in mixed units** (Bharat Forge/M M Forgings in ₹ Million or ₹ Lakh at the source, Ramkrishna and Balu Forge in ₹ Lakh) — all normalised to ₹ Crore during ingestion (`modules/ingest_extracted_data.py::_normalise_value`) for cross-company comparability; the original unit and value are preserved in each row's `notes` field for audit purposes.
- **Benford's Law** cannot be meaningfully run on annual aggregates (a handful of P&L/BS lines per year) — `modules/benford_analysis.py` correctly reports this as "Unavailable" rather than computing a meaningless statistic. Real transaction-level ledger data is not publicly disclosed by listed Indian companies.
- **Isolation Forest** is gated off by `anomaly_detection.isolation_forest_eligibility()` for the sample size available here; robust Z-score and peer-relative deviation are used instead.
- **FISS is an original screening score**, not a statistically validated probability of default or an established credit rating — stated explicitly in every FISS result's `disclaimer` field.
- **Forensic alerts are investigative screening flags**, never fraud findings — every alert carries a `disclaimer` restating this, and the AI layer never autonomously approves or rejects a credit facility. (Ramkrishna Forgings' FY2024-25 Qualified opinion and inventory discrepancy, and Balu Forge's unquantified Income Tax search-and-seizure action, are both exactly the kind of thing this layer surfaces rather than adjudicates.)
- **Academic report, AI contribution document, and final ZIP package** are not yet produced — see `PART 14-16` of the original spec for scope; these should be authored next now that real figures and findings are available to reference.

## Project Structure

```
FININTEL_AI/
├── app.py                          # Page 1: Executive Intelligence
├── requirements.txt
├── .env.example
├── config/settings.py              # company universe, years, FISS weights/bands, thresholds
├── database/
│   ├── schema.sql
│   ├── db_init.py
│   └── finintel.db                 # created by db_init.py
├── modules/
│   ├── utils.py                    # safe_div, average, missing-data helpers
│   ├── financial_ratios.py         # Part 4.1
│   ├── cashflow_analysis.py        # Part 4.3
│   ├── beneish_model.py            # Part 4.5
│   ├── altman_model.py             # Part 4.7
│   ├── piotroski_model.py          # Part 4.8
│   ├── dupont_analysis.py          # Part 4.9
│   ├── forensic_analysis.py        # Part 5.1-5.5
│   ├── benford_analysis.py         # Part 5.6
│   ├── anomaly_detection.py        # Part 5.7
│   ├── fiss_scoring.py             # Part 6
│   ├── ai_engine.py                # Part 7
│   ├── data_extraction.py          # pdfplumber PDF extraction
│   ├── data_validation.py          # Part 11
│   ├── source_tracking.py          # source_register / provenance
│   ├── ingest_extracted_data.py    # loads data/processed/*.json into the DB (unit/opinion normalisation)
│   ├── data_loader.py              # real-data-first, synthetic-fallback loader
│   ├── demo_data.py                # SYNTHETIC demo data generator (fallback only)
│   ├── dashboard_common.py         # shared sidebar/loading for all pages
│   └── excel_export.py             # Deliverable 3
├── pages/                          # Pages 2-7 (Streamlit auto-discovers this folder)
├── data/
│   ├── financial_reports/<company>/   # source annual report PDFs
│   └── processed/
│       ├── <company>.json             # structured extraction output, page-cited
│       ├── <company>_summary.md       # plain-English extraction summary
│       └── disclosures/<TICKER>.json  # qualitative forensic disclosures cache
├── outputs/financial_database.xlsx
└── tests/
    ├── test_ratios.py
    ├── test_models.py
    ├── test_fiss.py
    └── test_data_validation.py
```
