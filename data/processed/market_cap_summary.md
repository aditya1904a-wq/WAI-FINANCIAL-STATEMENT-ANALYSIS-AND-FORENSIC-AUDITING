# Market Value of Equity (Market Capitalization) — Summary

Prepared for the Altman Z-Score X4 input (Market Value of Equity / Total Liabilities) for four Indian forging companies. Data file: `data/processed/market_cap_data.json`.

## Methodology

For each company and fiscal year-end (31 March), I sought:
1. The closing share price on 31 March, or the **last trading day before** 31 March if that date was a weekend/market holiday (31 March fell on a non-trading day in 2024, 2025, and 2026 due to Good Friday, Eid-ul-Fitr, and an unspecified 2026 holiday respectively).
2. Total shares outstanding as of that fiscal year-end.
3. Market Value of Equity = price × shares outstanding, expressed in INR Crore.

**Primary sources used:**
- **Share prices:** Yahoo Finance historical data pages (`finance.yahoo.com/quote/<TICKER>.NS/history`), queried with explicit date-range parameters to pull the exact historical close for each date window. This approach worked reliably for NSE-listed tickers (BHARATFORG, RKFORGE, MMFL, and BALUFORGE from its NSE listing date of 29-Apr-2024 onward).
- **Shares outstanding:** stockanalysis.com balance-sheet data (`stockanalysis.com/quote/bom/<BSE_CODE>/financials/balance-sheet/`), which reports "Total Common Shares Outstanding" by quarter, cross-checked in one case (Bharat Forge FY2021-22) against Trendlyne's shareholding-pattern percentages.
- Many other sources (Trendlyne, moneycontrol, screener.in, indiainfoline, twelvedata, pocketful, groww) were tried for historical prices but proved to be JavaScript-rendered and only exposed the live/current price via static fetch, not date-specific historical closes — these were not usable except as sanity checks on current market cap.

## Company-by-company notes and confidence levels

### Bharat Forge Limited (BSE 500493 / NSE BHARATFORG) — Complete, high confidence
All five fiscal years (FY2021-22 through FY2025-26) have both price and shares-outstanding data directly from Yahoo Finance and stockanalysis.com. Note: shares outstanding rose from 465.59M to 478.09M between the Mar-2024 and Mar-2025 quarter-ends, consistent with a capital raise (not a split — no bonus/split was flagged on the corporate-actions pages checked). FY2025-26 price (30-Mar-2026, the last trading day before FYE) was used since no quote existed for 31-Mar-2026 itself.

### Ramkrishna Forgings Limited (BSE 532527 / NSE RKFORGE) — Complete, high confidence
All five fiscal years complete. Shares outstanding jumped from ~159.9M (FY2022-23) to ~180.8M (FY2023-24), consistent with a preferential allotment/QIP during that year — confirmed no stock split occurred. Note the sharp price decline from FY2024-25 (₹773.30) to FY2025-26 (₹466.60); this was cross-checked via web search (an article titled "why is Ramkrishna Forgings share price falling" exists), confirming this is a genuine market move and not a data error or unflagged split.

### M M Forgings Limited (BSE 522241 / NSE MMFL) — Complete, high confidence
All five fiscal years complete. Shares outstanding were flat at 48.28 million across the entire period — no splits or bonus issues identified.

### Balu Forge Industries Limited (BSE 531112 / NSE BALUFORGE) — Partial, gaps explicitly flagged
Key corporate-history finding: this company was known as **Amaze Entertech Ltd** until it was renamed to Balu Forge Industries Ltd on **19-Oct-2020** (per arihantcapital.com's name-change record), and it traded **only on the BSE** (under scrip 531112) until its **NSE listing on 29-Apr-2024** (confirmed via indmoney.com and a DSIJ news article dated 02-May-2024).

- **FY2021-22 and FY2022-23 (31-Mar-2022, 31-Mar-2023): price data UNAVAILABLE.** Despite extensive attempts across Yahoo Finance (the `.BO` BSE ticker is blocked by the site's robots.txt for automated fetching), stockanalysis.com, Trendlyne, moneycontrol, indiainfoline, twelvedata, pocketful.in, groww.in, and screener.in, none exposed a verifiable historical BSE closing price for these dates via static page fetch — all either show only live/current prices or require interactive JavaScript date-pickers that a text-based fetch cannot operate. I did **not** fabricate or estimate a figure for these cells; they are recorded as `null` in the JSON with an explanation.
- **FY2023-24 (31-Mar-2024): price data UNAVAILABLE.** This is one month *before* the NSE listing, so no NSE historical ticker data exists for this date, and the same BSE-data access problem applies. A secondary-source data point exists (a 52-week price range of ₹92.55–307 reported as of early May 2024) but this is too imprecise to serve as a specific-date closing price, so it was not used.
- **FY2024-25 (31-Mar-2025) and FY2025-26 (31-Mar-2026): available, moderate-high confidence.** Both dates are after the NSE listing, so Yahoo Finance's BALUFORGE.NS historical data was usable. The last trading day before each fiscal year-end was used (28-Mar-2025 and 30-Mar-2026 respectively, since 31 March itself was a non-trading day in both years). The resulting market cap estimates (~₹7,084 crore for FY2024-25 and ~₹4,688 crore for FY2025-26) are broadly consistent with a separately observed live market cap figure of ~₹5,886 crore as of 01-Dec-2026 (pocketful.in), which supports confidence in the shares-outstanding figures used.
- Shares outstanding were obtainable for **all five years** from stockanalysis.com (82.31M → 83.36M → 102.59M → 110.77M → 121.39M), and are reported in the JSON even for the years where price is missing, in case they are useful for other purposes. No bonus issue was found for Balu Forge (Trendlyne's bonus-history page states "Balu Forge has not announced any bonus since Jan 1, 2000"), but shares outstanding grew substantially over the period, consistent with multiple preferential allotments/warrant conversions as the company scaled up (this is a well-documented high-growth, capital-raising smallcap "multibagger" stock per several news articles found during research).

## Gaps requiring attention before using this data in the Z-Score model

- **BALUFORGE FY2021-22, FY2022-23, FY2023-24**: no market value of equity available. If the Altman Z-Score model requires a complete time series for this company, these three years will need either (a) a manual lookup from a BSE terminal/Bloomberg/paid data provider with raw BSE tick history, or (b) explicit exclusion/footnoting of X4 for those periods for Balu Forge.
- All "last trading day before fiscal year-end" substitutions (used for FY2023-24, FY2024-25, and FY2025-26 across all companies, and for BALUFORGE's two available years) are noted individually in the `source` field of each JSON record, with the actual `price_date` always given explicitly.
