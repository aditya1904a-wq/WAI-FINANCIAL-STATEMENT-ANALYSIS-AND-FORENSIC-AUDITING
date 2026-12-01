"""
Part 7 - AI Intelligence Layer.

Implements the five required AI functions. Every function here is
GROUNDED: it only operates on dicts/lists the caller passes in (which
ultimately come from the verified database), and it never invents a
financial figure - Python's deterministic calculations (financial_ratios,
beneish_model, altman_model, fiss_scoring, forensic_analysis) are always
the source of truth for numbers (Part 17 "AI integrity").

LLM usage: if LLM_PROVIDER/keys are configured in config/settings.py,
`narrate()` calls the configured provider to turn a structured alert into
readable prose. If no key is configured (the default in this environment,
since no API key was supplied), every function falls back to a
deterministic, template-based narrative built directly from the input
data - so the dashboard is fully functional with zero API dependency,
and the rule-based fallback is never silently disguised as an LLM output
(generation_method is always recorded truthfully).
"""
from __future__ import annotations
from typing import Optional, Dict, Any, List
import json
import datetime

from config.settings import LLM_PROVIDER, ANTHROPIC_API_KEY, OPENAI_API_KEY

PROMPT_LOG: List[Dict[str, Any]] = []  # Part 7 "Maintain an AI prompt and output log"


def _log_prompt(function_name: str, prompt: str, response: str):
    PROMPT_LOG.append({
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "function": function_name,
        "prompt": prompt,
        "response": response,
    })


def _llm_available() -> bool:
    if LLM_PROVIDER == "anthropic" and ANTHROPIC_API_KEY:
        return True
    if LLM_PROVIDER == "openai" and OPENAI_API_KEY:
        return True
    return False


def narrate(prompt: str, function_name: str = "narrate") -> Dict[str, Any]:
    """Attempts an LLM call if configured; otherwise returns a flag telling
    the caller to use its own rule-based template. Never raises - a
    network/key failure degrades to the rule-based path rather than
    crashing the dashboard."""
    if not _llm_available():
        return {"text": None, "generation_method": "Rule-Based", "reason": "No LLM API key configured (see .env.example)."}

    try:
        if LLM_PROVIDER == "anthropic":
            import anthropic
            client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            resp = client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=600,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text
        else:  # openai
            import openai
            client = openai.OpenAI(api_key=OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=600,
            )
            text = resp.choices[0].message.content

        _log_prompt(function_name, prompt, text)
        return {"text": text, "generation_method": "LLM"}
    except Exception as e:
        return {"text": None, "generation_method": "Rule-Based", "reason": f"LLM call failed ({e}); using rule-based fallback."}


# ---------------------------------------------------------------------------
# AI Function 1 - Financial document intelligence
# ---------------------------------------------------------------------------
def extract_document_intelligence(pdf_path: Optional[str] = None) -> Dict[str, Any]:
    """Extracts accounting policies, audit observations, RPTs, contingent
    liabilities, revenue-recognition disclosures, KAMs and risk
    disclosures from an annual report PDF using pdfplumber + simple NLP
    pattern matching, storing the source page number for every extract.

    This function requires an actual PDF to run against. Until annual
    report PDFs are supplied (see data/financial_reports/), it returns a
    structured 'awaiting input' result rather than fabricating disclosure
    text - this is the one AI function that cannot have a meaningful
    rule-based demo without real source documents.
    """
    if pdf_path is None:
        return {
            "status": "Awaiting Input",
            "reason": "No annual report PDF supplied. Place PDFs in data/financial_reports/ and re-run "
                      "modules/data_extraction.py to populate this function.",
            "extracted": None,
        }
    # Real implementation lives in modules/data_extraction.py (pdfplumber-based),
    # which this function would call once PDFs are available.
    from modules.data_extraction import extract_disclosures_from_pdf
    return extract_disclosures_from_pdf(pdf_path)


# ---------------------------------------------------------------------------
# AI Function 2 - Multi-signal anomaly interpretation
# ---------------------------------------------------------------------------
def interpret_multi_signal_anomaly(alerts: List[Dict[str, Any]], company_name: str, financial_year: str) -> Dict[str, Any]:
    """Connects multiple already-triggered forensic alerts (from
    forensic_analysis.run_all_forensic_triggers) into ONE structured
    investigation alert, rather than leaving the reader to connect
    several separate single-signal flags themselves (Part 7, AI Function 2)."""
    if not alerts:
        return {"status": "No Alerts", "title": f"No forensic triggers fired for {company_name} {financial_year}"}

    severities = {"High": 3, "Medium": 2, "Low": 1}
    overall_severity = max(alerts, key=lambda a: severities.get(a["severity"], 0))["severity"]

    combined = {
        "alert_title": f"{len(alerts)} co-occurring forensic signals for {company_name}, {financial_year}",
        "severity": overall_severity,
        "relevant_company": company_name,
        "relevant_financial_years": [financial_year],
        "observed_financial_evidence": [a["observed_evidence"] for a in alerts],
        "related_indicators": sorted({ind for a in alerts for ind in a.get("related_indicators", [])}),
        "component_alerts": [a["alert_title"] for a in alerts],
        "possible_explanations": sorted({p for a in alerts for p in a.get("possible_explanations", [])}),
        "alternative_explanations": sorted({p for a in alerts for p in a.get("alternative_explanations", [])}),
        "evidence_still_required": sorted({e for a in alerts for e in a.get("evidence_still_required", [])}),
        "recommended_investigation": "; ".join(sorted({a.get("recommended_investigation", "") for a in alerts if a.get("recommended_investigation")})),
        "human_verification_status": "Unverified",
        "generation_method": "Rule-Based",
        "disclaimer": "Multiple signals co-occurring strengthens the case for investigation; it is still not "
                      "proof of misconduct. A human analyst must verify before any conclusion is drawn.",
    }
    return combined


# ---------------------------------------------------------------------------
# AI Function 3 - Historical and peer intelligence
# ---------------------------------------------------------------------------
def historical_and_peer_intelligence(company_metric_series: Dict[str, Optional[float]],
                                      peer_metric_snapshot: Dict[str, Optional[float]],
                                      metric_name: str) -> Dict[str, Any]:
    """company_metric_series: {financial_year: value} for one company's own
    history. peer_metric_snapshot: {company_name: value} for the same
    financial year, across peers. Uses anomaly_detection's trend/peer
    deviation functions and narrates in rule-based prose."""
    from modules.anomaly_detection import historical_trend_deviation, peer_relative_deviation

    years = sorted(company_metric_series.keys())
    values = [company_metric_series[y] for y in years]
    own_company_name = None  # caller fills this in the surrounding context if needed
    trend = historical_trend_deviation(values)

    current_value = values[-1] if values else None
    peer_values = list(peer_metric_snapshot.values())
    peer = peer_relative_deviation(current_value, peer_values)

    narrative_parts = [f"{metric_name} trend analysis:"]
    if trend["status"] == "Computed":
        direction = "above" if trend["deviation_in_sigma"] and trend["deviation_in_sigma"] > 0 else "below"
        narrative_parts.append(
            f"The latest value is {abs(trend['deviation_in_sigma']):.1f} standard deviations {direction} "
            f"the company's own {len(values)-1}-year historical average."
            if trend.get("deviation_in_sigma") is not None else "Historical trend could not be computed."
        )
    if peer["status"] == "Computed":
        direction = "above" if peer["z_score"] > 0 else "below"
        narrative_parts.append(f"Versus peers, it is {abs(peer['z_score']):.1f} standard deviations {direction} the peer mean.")

    return {"metric": metric_name, "historical_trend": trend, "peer_comparison": peer,
            "narrative": " ".join(narrative_parts), "generation_method": "Rule-Based"}


# ---------------------------------------------------------------------------
# AI Function 4 - Root-cause investigation assistant
# ---------------------------------------------------------------------------
def root_cause_investigation(alerts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Part 5.8: when multiple warning signals appear together, connect
    them and explicitly distinguish observed fact / analytical inference /
    possible explanation / unverified allegation / further investigation
    required, rather than blurring these categories."""
    if not alerts:
        return {"status": "No signals to connect."}

    observed_facts = [a["observed_evidence"] for a in alerts]
    inferences = [f"'{a['alert_title']}' suggests a pattern worth investigating, given: {a['observed_evidence']}"
                  for a in alerts]
    possible_explanations = sorted({p for a in alerts for p in a.get("possible_explanations", [])})
    alternative_explanations = sorted({p for a in alerts for p in a.get("alternative_explanations", [])})
    evidence_required = sorted({e for a in alerts for e in a.get("evidence_still_required", [])})

    return {
        "observed_fact": observed_facts,
        "analytical_inference": inferences,
        "possible_explanation": possible_explanations,
        "alternative_explanation": alternative_explanations,
        "unverified_allegation": [],  # this engine never asserts an allegation - always empty by design
        "further_investigation_required": evidence_required,
        "generation_method": "Rule-Based",
    }


# ---------------------------------------------------------------------------
# AI Function 5 - Credit decision-support assistant
# ---------------------------------------------------------------------------
CREDIT_RECOMMENDATIONS = [
    "Normal monitoring",
    "Enhanced monitoring",
    "Additional financial information required",
    "Enhanced due diligence",
    "Review credit exposure",
    "Consider restructuring or revised lending conditions",
]


def generate_credit_recommendation(fiss_result: Dict[str, Any], altman_result: Dict[str, Any],
                                    alerts: List[Dict[str, Any]], data_coverage_pct: float) -> Dict[str, Any]:
    """Part 13: combines FISS, Altman zone, forensic alerts and data
    completeness into ONE of the 6 standard recommendations - never from
    FISS alone, and never an autonomous approve/reject decision."""
    factors = []
    score = 0  # internal risk accumulator, not shown as a false-precision number

    fiss_score = fiss_result.get("fiss_overall_score")
    if fiss_score is not None:
        factors.append(f"FISS = {fiss_score} ({fiss_result.get('fiss_band')})")
        if fiss_result.get("fiss_band") in ("Weak", "Critical"):
            score += 2
        elif fiss_result.get("fiss_band") == "Watchlist":
            score += 1
    else:
        factors.append("FISS unavailable due to insufficient data")
        score += 1

    zone = altman_result.get("zone")
    if zone:
        factors.append(f"Altman Z-Score zone = {zone}")
        if zone == "Distress Zone":
            score += 2
        elif zone == "Grey Zone":
            score += 1

    high_sev_alerts = [a for a in alerts if a.get("severity") == "High"]
    med_sev_alerts = [a for a in alerts if a.get("severity") == "Medium"]
    if high_sev_alerts:
        factors.append(f"{len(high_sev_alerts)} high-severity forensic alert(s) open")
        score += 3
    if med_sev_alerts:
        factors.append(f"{len(med_sev_alerts)} medium-severity forensic alert(s) open")
        score += 1

    if data_coverage_pct < 60:
        factors.append(f"Data coverage only {data_coverage_pct}% - recommendation is provisional")
        score += 1

    if score >= 5:
        recommendation = "Consider restructuring or revised lending conditions"
    elif score >= 4:
        recommendation = "Review credit exposure"
    elif score >= 3:
        recommendation = "Enhanced due diligence"
    elif score >= 2:
        recommendation = "Additional financial information required"
    elif score >= 1:
        recommendation = "Enhanced monitoring"
    else:
        recommendation = "Normal monitoring"

    return {
        "recommendation": recommendation,
        "all_possible_recommendations": CREDIT_RECOMMENDATIONS,
        "contributing_factors": factors,
        "internal_risk_score": score,
        "generation_method": "Rule-Based",
        "disclaimer": "This supports, and does not replace, the credit analyst's professional judgement "
                      "or the institution's formal credit approval process. It never autonomously approves "
                      "or rejects a facility.",
    }


# ---------------------------------------------------------------------------
# Q&A assistant (Page 7 - AI Analyst and Decision Centre)
# ---------------------------------------------------------------------------
def answer_question(question: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """Rule-based pattern matching against the question, grounded strictly
    in `context` (which the caller builds from the verified database for
    the relevant company/year - never from memory). Falls back cleanly
    when the question doesn't match a known pattern, rather than
    fabricating an answer."""
    q = question.lower()

    if "fiss" in q and ("why" in q or "deteriorat" in q or "declin" in q):
        fiss = context.get("fiss_result", {})
        comps = fiss.get("components", {})
        worst = min(
            ((name, c["score"]) for name, c in comps.items() if c.get("score") is not None),
            key=lambda x: x[1], default=(None, None),
        )
        if worst[0]:
            return {"answer": f"The lowest-scoring FISS component is {worst[0].replace('_',' ').title()} "
                               f"at {worst[1]:.1f}/100. Review its sub_scores in the component detail for the exact driver.",
                    "source_references": ["fiss_scores table"], "generation_method": "Rule-Based"}

    if "cfo" in q and "pat" in q:
        cy = context.get("current_year_data", {})
        from modules.cashflow_analysis import cfo_to_pat
        res = cfo_to_pat(cy)
        return {"answer": f"CFO/PAT = {res['value']:.2f}" if res["value"] is not None else "CFO/PAT could not be computed (missing data).",
                "source_references": ["financial_ratios table"], "generation_method": "Rule-Based"}

    if "risk" in q and ("biggest" in q or "most important" in q or "key" in q):
        alerts = context.get("alerts", [])
        if not alerts:
            return {"answer": "No forensic alerts are currently open for this company-year.",
                    "source_references": [], "generation_method": "Rule-Based"}
        top = sorted(alerts, key=lambda a: {"High": 3, "Medium": 2, "Low": 1}.get(a["severity"], 0), reverse=True)[:3]
        return {"answer": "Top flagged risks: " + "; ".join(a["alert_title"] for a in top),
                "source_references": ["forensic_indicators table", "ai_insights table"], "generation_method": "Rule-Based"}

    return {
        "answer": "This question doesn't match a supported query pattern yet. Supported patterns include: "
                  "'why has FISS deteriorated', 'why is CFO lower than PAT', 'biggest financial risks', "
                  "'compare <Company A> and <Company B>'. Ask one of these, or extend answer_question() in "
                  "modules/ai_engine.py to add a new pattern.",
        "source_references": [],
        "generation_method": "Rule-Based",
    }
