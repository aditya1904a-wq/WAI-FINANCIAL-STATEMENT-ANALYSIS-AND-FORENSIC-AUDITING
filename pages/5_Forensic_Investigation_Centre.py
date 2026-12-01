"""PAGE 5 - FORENSIC INVESTIGATION CENTRE"""
import streamlit as st

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.forensic_analysis import run_all_forensic_triggers
from modules.benford_analysis import run_benford_test, generate_synthetic_demo_dataset
from modules.ai_engine import root_cause_investigation

st.set_page_config(page_title="Forensic Investigation Centre", layout="wide")
ctx = render_sidebar_and_load()
years, disclosures, is_synthetic = ctx["years"], ctx["disclosures"], ctx["is_synthetic"]

st.title("Forensic Investigation Centre")
st.caption(f"{ctx['company_name']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

alerts = run_all_forensic_triggers(years, disclosures) if len(years) >= 2 else []

st.subheader(f"Active Investigation Triggers ({len(alerts)})")
if alerts:
    for a in sorted(alerts, key=lambda a: {"High": 3, "Medium": 2, "Low": 1}.get(a["severity"], 0), reverse=True):
        with st.expander(f"[{a['severity']}] {a['alert_title']}"):
            st.write("**Observed evidence:**", a["observed_evidence"])
            st.write("**Possible explanations:**", ", ".join(a["possible_explanations"]))
            st.write("**Alternative explanations:**", ", ".join(a["alternative_explanations"]))
            st.write("**Evidence still required:**", ", ".join(a["evidence_still_required"]))
            st.write("**Recommended investigation:**", a["recommended_investigation"])
            st.caption(a["disclaimer"])
else:
    st.info("No forensic triggers fired for the available history.")

st.subheader("Root Cause Analysis")
if alerts:
    rca = root_cause_investigation(alerts)
    st.write("**Observed facts:**")
    for f in rca["observed_fact"]:
        st.write("-", f)
    st.write("**Further investigation required:**")
    for e in rca["further_investigation_required"]:
        st.write("-", e)
else:
    st.info("No signals to connect yet.")

st.subheader("Disclosures Summary")
st.json(disclosures)

st.subheader("Newcomb-Benford's Law Module")
st.write(
    "Transaction-level ledger data is not publicly disclosed by listed Indian companies, so real "
    "transaction-level Benford testing is **unavailable** for this engagement. The result below "
    "demonstrates the test mechanics on a clearly labelled synthetic dataset only."
)
if st.button("Run Benford demonstration (synthetic data)"):
    demo = generate_synthetic_demo_dataset()
    result = run_benford_test(demo, label="Synthetic Demonstration Dataset")
    st.json({k: v for k, v in result.items() if k != "digit_distribution"})

# Also show what happens if someone tries it on the real (too-small) annual data, to make the point concrete
revenue_series = [y.get("revenue") for y in years]
real_result = run_benford_test(revenue_series, label=f"{ctx['company_name']} revenue series")
st.caption(f"Example: applying Benford to this company's {len(revenue_series)} annual revenue figures -> "
           f"status = '{real_result['status']}' ({real_result.get('reason', '')})")
