"""
Auto-fetch pipeline: given a company name/ticker typed by the user, finds
its latest annual report online, downloads it, and extracts the same
canonical metrics/disclosures schema used elsewhere in this project -
fully automatically, via the Gemini API (Google AI Studio free tier).

IMPORTANT - how this differs from the 4 flagship companies:
Bharat Forge, Ramkrishna Forgings, Balu Forge and M M Forgings were
extracted by a human-directed agent that read every page, cross-checked
arithmetic (e.g. EBITDA ties to PBT + finance costs + D&A), caught
mislabeled source files, and verified unit conventions - all before a
human reviewed the output. This module does the same JOB (locate PDF,
extract structured figures with page citations) but with ONE automated
pass and no independent cross-check, because it runs unattended inside
a deployed web app rather than as a supervised research session.

That is a real, lower bar of trust - so every company ingested through
this module is written to company_master with validation_status =
'Candidate' (not 'Validated') and every financial_statements row gets
verification_status = 'Unverified' with extraction_method = 'API',
exactly the distinction the schema was built to carry (Part 3 /
Part 8's source_register design). Nothing here is hidden or silently
upgraded to look as trustworthy as the manually-verified companies -
the dashboard must display this distinction wherever these figures
are shown, never fabricate a number the model didn't actually find,
and leave a field null/None rather than guess when extraction fails
to produce something parseable.
"""
from __future__ import annotations
import datetime
import json
import re
import sqlite3
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

from config.settings import PROJECT_ROOT, DATABASE_PATH
from modules.source_tracking import register_source, record_statement_value
from modules.ingest_extracted_data import _normalise_value, _normalise_opinion, _statement_type_for

AUTO_DIR = PROJECT_ROOT / "data" / "processed" / "auto_fetched"
AUTO_DIR.mkdir(parents=True, exist_ok=True)

GEMINI_MODEL_SEARCH = "gemini-3.8-flash"
# NOTE: gemini-3.1-pro-preview is NOT available on the free tier (confirmed via
# Google AI Studio's own forum - its free-tier rate limit is 0/0, so every call
# 429s immediately, regardless of actual usage). Using Flash for extraction too,
# since it's the strongest model this free API key can actually call.
GEMINI_MODEL_EXTRACT = "gemini-3.8-flash"


class AutoFetchError(Exception):
    """Raised for any step the pipeline cannot complete - the caller
    (the Streamlit UI) is expected to show this message directly to the
    user rather than silently falling back to fabricated data."""


def _client(api_key: str):
    from google import genai
    return genai.Client(api_key=api_key)


YEARS_TO_FETCH = 5  # matches the flagship companies' FY2021-22..FY2025-26 window


def _duckduckgo_search(query: str, max_results: int = 8) -> List[Dict[str, str]]:
    """Free, keyless web search via DuckDuckGo's HTML endpoint.

    NOT using Gemini's built-in Google Search grounding tool here - that
    tool requires an active paid billing tier even on an otherwise-free
    Gemini API key (confirmed: it returns 429 RESOURCE_EXHAUSTED
    immediately on free-tier keys, regardless of which model it's attached
    to). DuckDuckGo's HTML results page needs no API key and no billing,
    so this is what actually works on a free deployment.

    Returns a list of {"title", "url", "snippet"} - real results only,
    nothing synthesized. Returns an empty list (not an error) if the query
    simply has no results, so callers can try other queries."""
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (compatible; FININTEL-AI research tool)"},
            timeout=20,
        )
        resp.raise_for_status()
    except requests.RequestException:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # Primary selector matches DuckDuckGo's HTML-endpoint markup as of this
    # writing. If their markup changes, fall back to scanning every link
    # that carries DuckDuckGo's redirect wrapper (uddg=), which is a more
    # stable signal than any particular class name.
    anchors = soup.select("a.result__a")
    if not anchors:
        anchors = [a for a in soup.find_all("a", href=True) if "uddg=" in a["href"]]

    results: List[Dict[str, str]] = []
    for a in anchors[: max_results * 2]:  # grab extra before filtering, then trim
        href = a.get("href", "")
        real_url = href
        if "uddg=" in href:
            parsed = urllib.parse.urlparse(href)
            qs = urllib.parse.parse_qs(parsed.query)
            if "uddg" in qs:
                real_url = urllib.parse.unquote(qs["uddg"][0])
        if not real_url.lower().startswith(("http://", "https://")):
            continue
        title = a.get_text(strip=True)
        snippet = ""
        body = a.find_parent("div", class_="result__body")
        if body:
            snip_el = body.select_one(".result__snippet")
            if snip_el:
                snippet = snip_el.get_text(strip=True)
        results.append({"title": title, "url": real_url, "snippet": snippet})
        if len(results) >= max_results:
            break
    return results


def locate_annual_reports(company_name: str, api_key: str, n_years: int = YEARS_TO_FETCH) -> Dict[str, Any]:
    """Finds the company's listing info and up to n_years annual report
    PDF URLs using a free DuckDuckGo web search (see _duckduckgo_search
    for why this replaces Gemini's Google Search grounding tool - that
    tool is billing-gated on free tier regardless of model). Gemini is
    still used, but only to read genuine search results and pick/rank the
    best matching URL per year - every URL Gemini returns is checked
    against the actual search results before being trusted, so it is
    structurally unable to fabricate a URL that wasn't really found. A
    company with fewer than n_years listed (recent IPO) legitimately
    returns fewer entries - that is reported, not padded with guesses."""
    from google.genai import types

    general_results = _duckduckgo_search(
        f"{company_name} India NSE BSE annual report investor relations"
    )

    current_year = datetime.datetime.now().year
    all_candidates: List[Dict[str, str]] = list(general_results)
    for i in range(n_years + 1):  # a little slack since FY naming/timing varies
        fy_guess = f"FY{(current_year - i - 1) % 100:02d}-{(current_year - i) % 100:02d}"
        all_candidates.extend(
            _duckduckgo_search(f"{company_name} annual report {fy_guess} filetype:pdf", max_results=5)
        )

    # De-duplicate by URL while preserving order
    seen = set()
    unique_candidates = []
    for c in all_candidates:
        if c["url"] not in seen:
            seen.add(c["url"])
            unique_candidates.append(c)

    if not unique_candidates:
        raise AutoFetchError(
            f"Could not find any web search results for '{company_name}'. "
            f"It may not be listed, or the name may be misspelled."
        )

    candidates_text = "\n".join(
        f"- URL: {c['url']}\n  Title: {c['title']}\n  Snippet: {c['snippet']}"
        for c in unique_candidates[:40]
    )

    prompt = f"""I searched the web for the Indian listed company "{company_name}" and its
annual reports. Below are REAL search results (titles, URLs, snippets) -
nothing here was invented by you, and you may not add any URL that isn't
in this list.

{candidates_text}

From ONLY the URLs listed above (never invent or modify a URL), identify:
1. The company's exact legal name as registered, if determinable from the snippets
2. BSE scrip code and/or NSE trading symbol, if mentioned in any snippet
3. Up to {n_years} of these URLs that are most likely to be direct links to
   PDF annual reports for this company, one per financial year, most recent
   first. Only include a URL if it plausibly is a PDF annual report for
   THIS company (matching name) - do not include unrelated companies,
   news articles, or non-PDF pages. If you are not confident about a
   URL's financial year, label it "FY-Unclear" rather than guessing wrong.
4. If none of the URLs above look like genuine annual report PDFs, say so
   honestly in confidence_notes and return an empty "reports" list - do
   not pick an unrelated URL just to fill the list.
5. If multiple clearly different companies match "{company_name}", list
   them in ambiguous_candidates instead of guessing which one is meant.

Respond ONLY with JSON in this exact shape, no other text:
{{
  "legal_name": "... or null",
  "bse_scrip_code": "... or null",
  "nse_symbol": "... or null",
  "reports": [
    {{"financial_year": "FY2024-25", "pdf_url": "... (must be copied exactly from the list above)"}}
  ],
  "ambiguous_candidates": ["..."],
  "confidence_notes": "why you believe these URLs are correct, or what you could not find"
}}"""

    client = _client(api_key)
    resp = client.models.generate_content(
        model=GEMINI_MODEL_SEARCH,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.0),  # no grounding tool - it's billing-gated on free tier
    )
    text = resp.text or ""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise AutoFetchError(f"Could not parse a response while searching for '{company_name}'. Raw model output: {text[:500]}")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise AutoFetchError(f"Search step returned malformed JSON: {e}")

    if data.get("ambiguous_candidates"):
        raise AutoFetchError(
            f"'{company_name}' is ambiguous - multiple listed companies match: "
            f"{', '.join(data['ambiguous_candidates'])}. Please specify the exact legal name or ticker."
        )

    # Trust-but-verify: only accept a URL Gemini returns if it's literally
    # one of the search results we actually found - Gemini cannot smuggle
    # in a fabricated or modified URL.
    valid_urls = {c["url"] for c in unique_candidates}
    verified_reports = [rep for rep in data.get("reports", []) if rep.get("pdf_url") in valid_urls]
    data["reports"] = verified_reports

    if not data.get("reports"):
        raise AutoFetchError(
            f"Could not find any verifiable annual report PDFs for '{company_name}' via web search. "
            f"Notes: {data.get('confidence_notes', 'none')}"
        )
    return data


def download_pdf(url: str, dest_path: Path) -> Path:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; FININTEL-AI research tool)"}
    try:
        r = requests.get(url, headers=headers, timeout=60, stream=True)
        r.raise_for_status()
    except requests.RequestException as e:
        raise AutoFetchError(f"Could not download the annual report PDF from {url}: {e}")

    content_type = r.headers.get("Content-Type", "")
    if "pdf" not in content_type.lower() and not url.lower().endswith(".pdf"):
        raise AutoFetchError(
            f"The URL did not return a PDF (Content-Type: {content_type}). "
            f"It may be a landing page rather than a direct file link."
        )
    dest_path.write_bytes(r.content)
    if dest_path.stat().st_size < 10_000:
        raise AutoFetchError("Downloaded file is too small to be a real annual report - likely an error page.")
    return dest_path


EXTRACTION_PROMPT = """You are extracting financial data from an Indian company's annual report PDF
for a credit-risk research database. Extract data for the MOST RECENT financial year in this report
only (Consolidated basis if available, else Standalone - state which).

CRITICAL RULES:
- NEVER invent or estimate a number. If a figure is not clearly stated in the document, use null.
- For every numeric value you extract, give the PDF page number you read it from.
- State the unit exactly as printed (e.g. "INR Lakh", "INR Crore", "INR Million").

Extract this exact JSON shape (use these exact key names):
{
  "financial_year": "FYxxxx-xx",
  "basis": "Consolidated" or "Standalone",
  "metrics": {
    "revenue": {"value": <number or null>, "unit": "...", "page": <int or null>},
    "ebitda": {"value": ..., "unit": "...", "page": ...},
    "ebit": {...}, "pbt": {...}, "pat": {...}, "finance_costs": {...},
    "depreciation_amortisation": {...},
    "total_assets": {...}, "total_current_assets": {...}, "total_equity": {...},
    "retained_earnings": {...}, "trade_payables": {...},
    "short_term_borrowings": {...}, "other_current_liabilities": {...},
    "minority_interest": {...}, "shares_outstanding": {...},
    "cfo": {...}, "cfi": {...}, "cff": {...}, "capex": {...}
  },
  "disclosures": {
    "audit_opinion_type": "Unqualified/Qualified/Adverse/Disclaimer or null",
    "going_concern_material_uncertainty": true/false,
    "key_audit_matters": ["..."],
    "related_party_transactions_value": {"value": ..., "unit": "...", "page": ...},
    "contingent_liabilities_value": {"value": ..., "unit": "...", "page": ...}
  },
  "data_quality_issues": ["note anything uncertain, restated, or not found"]
}

Leave any field null rather than guessing. Respond with ONLY this JSON, no other text."""


def extract_financials(pdf_path: Path, api_key: str) -> Dict[str, Any]:
    from google.genai import types

    client = _client(api_key)
    uploaded = client.files.upload(file=str(pdf_path))

    resp = client.models.generate_content(
        model=GEMINI_MODEL_EXTRACT,
        contents=[uploaded, EXTRACTION_PROMPT],
        config=types.GenerateContentConfig(temperature=0.0),
    )
    text = resp.text or ""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise AutoFetchError(f"Extraction step did not return parseable JSON. Raw output: {text[:800]}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise AutoFetchError(f"Extraction step returned malformed JSON: {e}")


def _ensure_company(conn: sqlite3.Connection, ticker: str, legal_name: str) -> int:
    row = conn.execute("SELECT company_id FROM company_master WHERE ticker = ?", (ticker,)).fetchone()
    if row:
        return row["company_id"]
    cur = conn.execute(
        """INSERT INTO company_master (ticker, legal_name, listed_status, validation_status, validation_notes)
           VALUES (?, ?, 'Listed', 'Candidate', 'Auto-fetched via Gemini API - NOT independently verified. Treat as provisional.')""",
        (ticker, legal_name),
    )
    conn.commit()
    return cur.lastrowid


def ingest_auto_fetched(conn: sqlite3.Connection, ticker: str, legal_name: str,
                         pdf_url: str, extracted: Dict[str, Any]) -> Dict[str, Any]:
    """Writes an auto-fetched extraction into the database with
    verification_status='Unverified' throughout, and returns a summary
    dict the UI can display."""
    company_id = _ensure_company(conn, ticker, legal_name)
    fy = extracted.get("financial_year") or "FY-Unknown"
    basis = extracted.get("basis", "Consolidated")

    source_id = register_source(
        conn, company_id, document_type="Annual Report", financial_year=fy,
        document_title=f"{legal_name} annual report (auto-located)",
        document_url=pdf_url, pdf_page_number=None, extraction_method="API",
        notes="Auto-fetched and auto-extracted via Gemini API. NOT manually cross-checked - "
              "treat all figures as provisional pending human review.",
    )

    written, skipped = [], []
    for key, m in (extracted.get("metrics") or {}).items():
        if not isinstance(m, dict) or m.get("value") is None:
            skipped.append(key)
            continue
        value, unit_note = _normalise_value(m)
        record_statement_value(
            conn, company_id, fy, statement_type=_statement_type_for(key),
            metric_name=key, reported_value=value, source_id=source_id,
            basis=basis, unit="INR Crore", verification_status="Unverified",
            notes=f"Auto-extracted, PDF page {m.get('page')}. {unit_note}",
        )
        written.append(key)

    disclosures = extracted.get("disclosures") or {}
    opinion_base, emphasis_note = _normalise_opinion(disclosures.get("audit_opinion_type"))
    disclosures_dir = PROJECT_ROOT / "data" / "processed" / "disclosures"
    disclosures_dir.mkdir(parents=True, exist_ok=True)
    disclosures_path = disclosures_dir / f"{ticker}.json"
    existing = json.loads(disclosures_path.read_text()) if disclosures_path.exists() else {}
    existing[fy] = {
        "audit_opinion_type": opinion_base,
        "emphasis_of_matter_notes": emphasis_note,
        "going_concern_material_uncertainty": bool(disclosures.get("going_concern_material_uncertainty", False)),
        "key_audit_matters": disclosures.get("key_audit_matters", []),
        "is_synthetic": False,
        "is_auto_fetched_unverified": True,
    }
    disclosures_path.write_text(json.dumps(existing, indent=2))

    return {
        "company_id": company_id, "ticker": ticker, "financial_year": fy,
        "fields_written": written, "fields_skipped_no_data": skipped,
        "data_quality_issues": extracted.get("data_quality_issues", []),
    }


def auto_fetch_company(company_name: str, ticker_hint: Optional[str], api_key: str,
                        n_years: int = YEARS_TO_FETCH,
                        progress_callback: Optional[Any] = None) -> Dict[str, Any]:
    """End-to-end: locate (up to n_years reports) -> for each year,
    download -> extract -> ingest. One year's PDF failing to download
    or extract does NOT abort the others - each year's outcome is
    reported individually, since a partial-but-honest result (e.g. 3 of
    5 years loaded) is far more useful than aborting the whole company
    because one old report link was broken. Raises AutoFetchError only
    if the company itself can't be located at all, or if EVERY year
    fails.

    progress_callback, if given, is called as progress_callback(message)
    after each step - the Streamlit UI uses this to show a live status
    line while this runs (each year takes 15-40 seconds)."""
    def _progress(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    _progress(f"Searching for {company_name}'s listing and annual reports...")
    located = locate_annual_reports(company_name, api_key, n_years=n_years)
    ticker = (ticker_hint or located.get("nse_symbol") or located.get("bse_scrip_code") or company_name).upper()
    ticker = re.sub(r"[^A-Z0-9]", "", ticker)[:20]
    legal_name = located.get("legal_name", company_name)

    reports = located.get("reports", [])
    _progress(f"Found {len(reports)} annual report(s) for {legal_name} ({ticker}).")

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    year_results, failures = [], []
    try:
        for rep in reports:
            fy = rep.get("financial_year", "FY-Unknown")
            url = rep.get("pdf_url")
            if not url:
                failures.append({"financial_year": fy, "reason": "No PDF URL returned for this year"})
                continue
            try:
                _progress(f"Downloading {fy} report...")
                pdf_path = AUTO_DIR / f"{ticker}_{fy}.pdf"
                download_pdf(url, pdf_path)

                _progress(f"Extracting figures from {fy} report (this takes a bit longer)...")
                extracted = extract_financials(pdf_path, api_key)
                # Trust the document's own stated year over the search step's label,
                # since the PDF itself is the authoritative source for what year it covers.
                extracted.setdefault("financial_year", fy)

                result = ingest_auto_fetched(conn, ticker, legal_name, url, extracted)
                year_results.append(result)
                _progress(f"{fy}: loaded ({len(result['fields_written'])} fields).")
            except AutoFetchError as e:
                failures.append({"financial_year": fy, "reason": str(e)})
                _progress(f"{fy}: failed - {e}")
    finally:
        conn.close()

    if not year_results:
        raise AutoFetchError(
            f"Located {legal_name} but could not successfully extract ANY year's data. "
            f"Failures: {failures}"
        )

    return {
        "ticker": ticker, "legal_name": legal_name,
        "years_loaded": [r["financial_year"] for r in year_results],
        "years_failed": failures,
        "per_year_detail": year_results,
        "located": located,
    }
