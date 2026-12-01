"""
Part 3 - Primary research and data collection: PDF extraction helpers.

Uses pdfplumber to pull text and tables from annual report PDFs, with
simple keyword/regex-based NLP to locate forensic disclosures (Part 3-D)
and audit-report language (Part 5.5). Every extracted snippet records
its source PDF and page number so it can be written to source_register
via modules/source_tracking.py.

This module does the mechanical extraction; it does NOT decide what the
numbers mean - that is financial_ratios.py / forensic_analysis.py's job
once the figures are in the database.
"""
from __future__ import annotations
from typing import Dict, Any, List
import re

KEYWORDS = {
    "audit_opinion_type": [
        (r"\bdisclaimer of opinion\b", "Disclaimer"),
        (r"\badverse opinion\b", "Adverse"),
        (r"\bqualified opinion\b", "Qualified"),
        (r"\bunqualified opinion\b|\bunmodified opinion\b", "Unqualified"),
    ],
    "going_concern": [r"material uncertainty related to going concern"],
    "key_audit_matters": [r"key audit matter[s]?"],
    "related_party": [r"related part(y|ies) transaction"],
    "contingent_liabilities": [r"contingent liabilit(y|ies)"],
}


def extract_disclosures_from_pdf(pdf_path: str) -> Dict[str, Any]:
    """Opens an annual report PDF and extracts forensic-relevant
    disclosures with page numbers. Requires pdfplumber (see
    requirements.txt) and an actual PDF supplied by the user under
    data/financial_reports/."""
    try:
        import pdfplumber
    except ImportError:
        return {"status": "Error", "reason": "pdfplumber not installed. Run: pip install pdfplumber"}

    results: Dict[str, Any] = {
        "source_pdf": pdf_path,
        "audit_opinion_type": None,
        "going_concern_material_uncertainty": False,
        "key_audit_matters": [],
        "related_party_mentions": [],
        "contingent_liability_mentions": [],
        "status": "Extracted",
    }

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                low = text.lower()

                if results["audit_opinion_type"] is None:
                    for pattern, label in KEYWORDS["audit_opinion_type"]:
                        if re.search(pattern, low):
                            results["audit_opinion_type"] = label
                            results["audit_opinion_page"] = page_num
                            break

                if re.search(KEYWORDS["going_concern"][0], low):
                    results["going_concern_material_uncertainty"] = True
                    results["going_concern_page"] = page_num

                if re.search(KEYWORDS["key_audit_matters"][0], low):
                    snippet = text[:300].replace("\n", " ")
                    results["key_audit_matters"].append({"page": page_num, "snippet": snippet})

                if re.search(KEYWORDS["related_party"][0], low):
                    results["related_party_mentions"].append({"page": page_num})

                if re.search(KEYWORDS["contingent_liabilities"][0], low):
                    results["contingent_liability_mentions"].append({"page": page_num})
    except Exception as e:
        return {"status": "Error", "reason": str(e)}

    return results


def extract_tables_from_page(pdf_path: str, page_number: int) -> List[List[List[str]]]:
    """Returns raw table grids found on a specific PDF page (1-indexed),
    for manual mapping into financial_statements rows. Table layouts vary
    enough across issuers' annual reports that automatic column mapping
    is deliberately NOT attempted here - a human (or a follow-up targeted
    parser per company) must confirm which column is which financial
    year before these numbers are written to the database."""
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number - 1]
        return page.extract_tables()
