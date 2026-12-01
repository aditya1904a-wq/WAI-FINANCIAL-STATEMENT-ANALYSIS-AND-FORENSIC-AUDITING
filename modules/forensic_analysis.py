"""
Part 5 - Forensic accounting and anomaly detection (deterministic,
rule-based investigation triggers - NOT the AI layer).

Every trigger function returns a list of structured alerts following the
Part 7 alert schema (title, severity, evidence, possible/alternative
explanations, evidence still required) so the AI layer (ai_engine.py)
can enrich these with narrative rather than re-deriving the numbers.

Hard rule (Part 5, Part 17): a trigger firing means "investigate this",
never "fraud confirmed". Every alert's `disclaimer` field restates that.

Input convention: `yearly_data` is a chronological list of per-year
metric dicts (oldest first) built from financial_statements +
financial_ratios + cashflow_analysis outputs, using the same canonical
keys as those modules. `disclosures` is a dict of qualitative forensic
items extracted per Part 3-D (related-party transactions value,
audit opinion type, key audit matters list, etc.) - these are
genuinely qualitative and must come from the source document, never
inferred.
"""
from __future__ import annotations
from typing import Optional, Dict, Any, List
from modules.utils import get_metric, pct_change, safe_div


def _alert(title, severity, evidence, related_indicators, possible, alternative,
           evidence_required, recommended_investigation, source_refs=None):
    return {
        "alert_title": title,
        "severity": severity,  # Low / Medium / High
        "observed_evidence": evidence,
        "related_indicators": related_indicators,
        "possible_explanations": possible,
        "alternative_explanations": alternative,
        "evidence_still_required": evidence_required,
        "recommended_investigation": recommended_investigation,
        "source_references": source_refs or [],
        "disclaimer": "This is an investigative screening flag based on quantitative patterns. "
                      "It is not a finding of fraud, misstatement or misconduct.",
    }


# ---------------------------------------------------------------------------
# 5.1 Revenue recognition analysis
# ---------------------------------------------------------------------------
def analyse_revenue_recognition(yearly_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    alerts = []
    if len(yearly_data) < 2:
        return alerts
    cy, py = yearly_data[-1], yearly_data[-2]

    rev_growth = pct_change(get_metric(cy, "revenue"), get_metric(py, "revenue"))
    recv_growth = pct_change(get_metric(cy, "trade_receivables"), get_metric(py, "trade_receivables"))

    if rev_growth is not None and recv_growth is not None and recv_growth > rev_growth + 15:
        alerts.append(_alert(
            title="Receivables growing materially faster than revenue",
            severity="Medium",
            evidence=f"Revenue growth {rev_growth:.1f}% vs trade receivables growth {recv_growth:.1f}% (YoY)",
            related_indicators=["Receivable Days", "DSRI (Beneish)"],
            possible=["Aggressive revenue recognition near period-end", "Extended credit terms to customers to drive volume"],
            alternative=["Deliberate strategic change in credit policy to win market share",
                         "One-off large billing near year-end from a legitimate long-cycle order"],
            evidence_required=["Receivables ageing schedule", "Customer concentration disclosure",
                                "Credit policy disclosures in notes to accounts"],
            recommended_investigation="Review receivables ageing and top-customer concentration; "
                                       "compare quarter-wise revenue recognition pattern.",
        ))

    cfo = get_metric(cy, "cfo")
    cfo_py = get_metric(py, "cfo")
    cfo_growth = pct_change(cfo, cfo_py)
    if rev_growth is not None and cfo_growth is not None and rev_growth > 0 and cfo_growth < 0:
        alerts.append(_alert(
            title="Revenue growing while operating cash flow is declining",
            severity="Medium",
            evidence=f"Revenue growth {rev_growth:.1f}% vs CFO growth {cfo_growth:.1f}% (YoY)",
            related_indicators=["CFO/PAT", "CFO/Revenue", "Accrual Ratio"],
            possible=["Revenue being booked ahead of cash collection", "Channel stuffing / extended payment terms"],
            alternative=["Working-capital investment to support genuine growth (e.g. inventory build for new orders)",
                         "Timing difference in tax or other non-operating cash outflows"],
            evidence_required=["Working capital breakdown", "Unbilled revenue / contract asset disclosures"],
            recommended_investigation="Decompose the CFO bridge for working-capital versus other drivers.",
        ))
    return alerts


# ---------------------------------------------------------------------------
# 5.2 Inventory analysis
# ---------------------------------------------------------------------------
def analyse_inventory(yearly_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    alerts = []
    if len(yearly_data) < 2:
        return alerts
    cy, py = yearly_data[-1], yearly_data[-2]

    rev_growth = pct_change(get_metric(cy, "revenue"), get_metric(py, "revenue"))
    inv_growth = pct_change(get_metric(cy, "inventories"), get_metric(py, "inventories"))

    if rev_growth is not None and inv_growth is not None and inv_growth > rev_growth + 15:
        alerts.append(_alert(
            title="Inventory growing materially faster than revenue",
            severity="Medium",
            evidence=f"Revenue growth {rev_growth:.1f}% vs inventory growth {inv_growth:.1f}% (YoY)",
            related_indicators=["Inventory Days", "Cash Conversion Cycle"],
            possible=["Slow-moving or obsolete inventory not yet provided for", "Overproduction relative to demand"],
            alternative=["Deliberate stock build ahead of a known demand surge or input-price increase",
                         "New product line / plant ramp-up still reaching efficient utilisation"],
            evidence_required=["Inventory ageing schedule", "Inventory provisioning / write-off policy and history",
                                "Management commentary on capacity utilisation"],
            recommended_investigation="Review inventory ageing and provisioning history against this build-up.",
        ))
    return alerts


# ---------------------------------------------------------------------------
# 5.3 Asset manipulation indicators
# ---------------------------------------------------------------------------
def analyse_asset_manipulation(yearly_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    alerts = []
    if len(yearly_data) < 2:
        return alerts
    cy, py = yearly_data[-1], yearly_data[-2]

    dep = get_metric(cy, "depreciation_amortisation")
    ppe = get_metric(cy, "ppe")
    dep_py = get_metric(py, "depreciation_amortisation")
    ppe_py = get_metric(py, "ppe")

    rate = safe_div(dep, ppe)
    rate_py = safe_div(dep_py, ppe_py)
    if rate is not None and rate_py is not None and rate < rate_py * 0.7:
        alerts.append(_alert(
            title="Depreciation rate on PP&E has dropped sharply",
            severity="Low",
            evidence=f"Depreciation/PP&E ratio moved from {rate_py:.2%} to {rate:.2%}",
            related_indicators=["DEPI (Beneish)"],
            possible=["Extension of asset useful lives to reduce the depreciation charge"],
            alternative=["Large capitalisation of new assets (e.g. CWIP capitalised late in the year) that "
                         "dilutes the ratio without any policy change",
                         "Change in asset mix toward longer-life categories"],
            evidence_required=["Useful-life accounting policy note", "Schedule of additions and capitalisation dates"],
            recommended_investigation="Compare the useful-life policy note across years for changes.",
        ))
    return alerts


# ---------------------------------------------------------------------------
# 5.4 Related-party analysis
# ---------------------------------------------------------------------------
def analyse_related_party(cy: Dict[str, Any], disclosures: Dict[str, Any]) -> List[Dict[str, Any]]:
    alerts = []
    rpt_value = disclosures.get("related_party_transactions_value")
    revenue = get_metric(cy, "revenue")
    if rpt_value is not None and revenue:
        pct_of_revenue = rpt_value / revenue * 100
        if pct_of_revenue > 10:
            alerts.append(_alert(
                title="Related-party transactions are a significant share of revenue",
                severity="Medium",
                evidence=f"Disclosed related-party transactions = {pct_of_revenue:.1f}% of revenue",
                related_indicators=["Governance & Disclosure component of FISS"],
                possible=["Related-party pricing not at arm's length, inflating or shifting reported results"],
                alternative=["Ordinary intra-group operational transactions (shared services, "
                             "centralised procurement) consistent with the group's structure"],
                evidence_required=["Related-party transaction schedule with pricing basis",
                                    "Audit committee approval minutes for material RPTs"],
                recommended_investigation="Review the pricing basis and audit committee approval for "
                                          "the largest related-party transactions.",
            ))
    return alerts


# ---------------------------------------------------------------------------
# 5.5 Audit-report analysis
# ---------------------------------------------------------------------------
def analyse_audit_report(disclosures: Dict[str, Any]) -> List[Dict[str, Any]]:
    alerts = []
    opinion = disclosures.get("audit_opinion_type")  # 'Unqualified' / 'Qualified' / 'Adverse' / 'Disclaimer'
    if opinion and opinion != "Unqualified":
        alerts.append(_alert(
            title=f"Audit opinion is not unqualified ({opinion})",
            severity="High" if opinion in ("Adverse", "Disclaimer") else "Medium",
            evidence=f"Auditor issued a {opinion} opinion",
            related_indicators=["Governance & Disclosure component of FISS"],
            possible=["Specific accounting matter the auditor could not fully satisfy themselves on"],
            alternative=["Narrow, well-bounded scope limitation unrelated to overall financial health"],
            evidence_required=["Full text of the audit qualification / basis for opinion"],
            recommended_investigation="Read the qualification paragraph in full and quantify its impact.",
        ))

    emphasis_note = disclosures.get("emphasis_of_matter_notes")
    if emphasis_note:
        alerts.append(_alert(
            title="Auditor's report carries an Emphasis of Matter paragraph",
            severity="Medium",
            evidence=f"Unqualified opinion, but with Emphasis of Matter: {emphasis_note}",
            related_indicators=["Governance & Disclosure component of FISS"],
            possible=["A specific matter management and auditor agree is adequately disclosed but "
                      "material enough to draw separate attention to"],
            alternative=["Standard practice for a well-disclosed uncertainty (e.g. litigation, "
                         "receivables recoverability) that doesn't affect the opinion itself"],
            evidence_required=["Full text of the Emphasis of Matter paragraph and management's response"],
            recommended_investigation="Read the EOM paragraph in full and check whether the matter it "
                                       "describes is adequately reflected elsewhere (e.g. contingent "
                                       "liabilities, receivables provisioning).",
        ))

    kams = disclosures.get("key_audit_matters") or []
    for kam in kams:
        alerts.append(_alert(
            title=f"Key Audit Matter disclosed: {kam}",
            severity="Low",
            evidence=f"Auditor identified '{kam}' as a key audit matter",
            related_indicators=[],
            possible=["Area involving significant management judgement or estimation uncertainty"],
            alternative=["Standard KAM disclosure required by auditing standards for any complex "
                         "estimate, not indicative of a problem"],
            evidence_required=["Full KAM description and how the auditor addressed it"],
            recommended_investigation=f"Review management's basis for the estimate underlying '{kam}'.",
        ))
    going_concern = disclosures.get("going_concern_material_uncertainty", False)
    if going_concern:
        alerts.append(_alert(
            title="Material uncertainty related to going concern disclosed",
            severity="High",
            evidence="Auditor has flagged material uncertainty related to going concern",
            related_indicators=["Altman Z-Score", "Interest Coverage", "Net Debt/EBITDA"],
            possible=["Genuine near-term liquidity or solvency stress"],
            alternative=["Conservative disclosure triggered by a specific covenant or refinancing "
                         "event rather than an actual going-concern risk"],
            evidence_required=["Management's response to the going-concern paragraph",
                                "Refinancing / liquidity plan disclosed in the report"],
            recommended_investigation="This is the single highest-priority item for credit review.",
        ))
    return alerts


def run_all_forensic_triggers(yearly_data: List[Dict[str, Any]], disclosures: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    disclosures = disclosures or {}
    cy = yearly_data[-1] if yearly_data else {}
    alerts = []
    alerts += analyse_revenue_recognition(yearly_data)
    alerts += analyse_inventory(yearly_data)
    alerts += analyse_asset_manipulation(yearly_data)
    alerts += analyse_related_party(cy, disclosures)
    alerts += analyse_audit_report(disclosures)
    return alerts
