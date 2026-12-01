"""PAGE 7 - AI ANALYST AND DECISION CENTRE"""
import streamlit as st

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.fiss_scoring import compute_fiss
from modules.altman_model import compute_altman_zscore
from modules.forensic_analysis import run_all_forensic_triggers
from modules.ai_engine import answer_question, generate_credit_recommendation, PROMPT_LOG
from config.settings import LLM_PROVIDER

st.set_page_config(page_title="AI Analyst & Decision Centre", layout="wide")
ctx = render_sidebar_and_load()
years, disclosures, is_synthetic = ctx["years"], ctx["disclosures"], ctx["is_synthetic"]
cy, py, history = ctx["cy"], ctx["py"], ctx["history"]

st.title("AI Analyst and Decision Centre")
st.caption(f"{ctx['company_name']} - {ctx['financial_year']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

if LLM_PROVIDER == "none":
    st.info("No LLM API key is configured (see .env.example) - running in deterministic rule-based mode. "
            "Every answer below is grounded directly in this company's computed figures.")

fiss_result = compute_fiss(history, disclosures) if len(history) >= 2 else {"components": {}, "fiss_overall_score": None, "data_coverage_pct": 0}
altman_result = compute_altman_zscore(cy)
alerts = run_all_forensic_triggers(history, disclosures) if len(history) >= 2 else []

context = {"fiss_result": fiss_result, "current_year_data": cy, "alerts": alerts}

st.subheader("Ask the AI Analyst")
sample_questions = [
    "Why has this company's FISS deteriorated?",
    "What are the biggest financial risks?",
    "Why is CFO lower than PAT?",
]
q = st.selectbox("Sample questions", [""] + sample_questions)
typed = st.text_input("Or type your own question", value=q)

if typed:
    result = answer_question(typed, context)
    st.write("**Answer:**", result["answer"])
    if result["source_references"]:
        st.caption("Source: " + ", ".join(result["source_references"]))
    st.caption(f"Generation method: {result['generation_method']}")

st.divider()
st.subheader("Credit Decision-Support")
rec = generate_credit_recommendation(fiss_result, altman_result, alerts, fiss_result.get("data_coverage_pct", 0))
st.success(rec["recommendation"])
st.write("**Contributing factors:**")
for f in rec["contributing_factors"]:
    st.write("-", f)
st.caption(rec["disclaimer"])

st.divider()
st.subheader("AI Prompt & Output Log")
if PROMPT_LOG:
    st.json(PROMPT_LOG)
else:
    st.caption("No LLM calls made this session (rule-based mode) - nothing to log.")
