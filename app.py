"""
FININTEL AI - main entry point (Streamlit multipage app).
Run with: streamlit run app.py

This file renders PAGE 1 - EXECUTIVE INTELLIGENCE. Pages 2-7 live under
pages/ and are auto-discovered by Streamlit's multipage navigation.
"""
import streamlit as st
import plotly.graph_objects as go

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.fiss_scoring import compute_fiss
from modules.altman_model import compute_altman_zscore
from modules.cashflow_analysis import cfo_to_pat
from modules.financial_ratios import roce, net_debt_to_ebitda
from modules.forensic_analysis import run_all_forensic_triggers
from modules.ai_engine import generate_credit_recommendation

st.set_page_config(page_title="FININTEL AI", page_icon="\U0001F4CA", layout="wide")

ctx = render_sidebar_and_load()
years, disclosures, is_synthetic = ctx["years"], ctx["disclosures"], ctx["is_synthetic"]
cy, py, history = ctx["cy"], ctx["py"], ctx["history"]

st.title("Executive Intelligence")
st.caption(f"{ctx['company_name']} - {ctx['financial_year']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

fiss_result = compute_fiss(history, disclosures) if len(history) >= 2 else None
altman_result = compute_altman_zscore(cy)
alerts = run_all_forensic_triggers(history, disclosures) if len(history) >= 2 else []
cfo_pat = cfo_to_pat(cy)["value"]
roce_v = roce(cy, py)["value"]
ndebitda = net_debt_to_ebitda(cy)["value"]

col1, col2, col3, col4 = st.columns(4)
col1.metric("FISS Score", f"{fiss_result['fiss_overall_score']:.1f}" if fiss_result and fiss_result["fiss_overall_score"] else "N/A",
            fiss_result["fiss_band"] if fiss_result else "")
col2.metric("Altman Z-Score", f"{altman_result['z_score']:.2f}" if altman_result["z_score"] else "N/A", altman_result["zone"])
col3.metric("CFO/PAT", f"{cfo_pat:.2f}x" if cfo_pat is not None else "N/A")
col4.metric("ROCE", f"{roce_v:.1f}%" if roce_v is not None else "N/A")

col5, col6 = st.columns(2)
col5.metric("Net Debt/EBITDA", f"{ndebitda:.2f}x" if ndebitda is not None else "N/A")
col6.metric("Active Forensic Alerts", len(alerts), "High severity: " + str(sum(1 for a in alerts if a["severity"] == "High")))

st.divider()

left, right = st.columns(2)
with left:
    st.subheader("5-Year FISS Trend")
    fiss_trend = []
    for i in range(1, len(years) + 1):
        if i < 2:
            fiss_trend.append(None)
            continue
        r = compute_fiss(years[:i], disclosures)
        fiss_trend.append(r["fiss_overall_score"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[y["financial_year"] for y in years], y=fiss_trend, mode="lines+markers", name="FISS"))
    fig.update_layout(yaxis_range=[0, 100], height=350)
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Revenue, PAT & CFO")
    fig2 = go.Figure()
    fig2.add_trace(go.Bar(x=[y["financial_year"] for y in years], y=[y.get("revenue") for y in years], name="Revenue"))
    fig2.add_trace(go.Scatter(x=[y["financial_year"] for y in years], y=[y.get("pat") for y in years], name="PAT", yaxis="y2"))
    fig2.add_trace(go.Scatter(x=[y["financial_year"] for y in years], y=[y.get("cfo") for y in years], name="CFO", yaxis="y2"))
    fig2.update_layout(height=350, yaxis2=dict(overlaying="y", side="right"))
    st.plotly_chart(fig2, use_container_width=True)

st.subheader("Highest-Priority Alerts")
if alerts:
    for a in sorted(alerts, key=lambda a: {"High": 3, "Medium": 2, "Low": 1}.get(a["severity"], 0), reverse=True)[:5]:
        with st.expander(f"[{a['severity']}] {a['alert_title']}"):
            st.write("**Observed evidence:**", a["observed_evidence"])
            st.write("**Recommended investigation:**", a["recommended_investigation"])
            st.caption(a["disclaimer"])
else:
    st.info("No forensic alerts triggered for the available history.")

if fiss_result:
    rec = generate_credit_recommendation(fiss_result, altman_result, alerts, fiss_result["data_coverage_pct"])
    st.subheader("Credit Recommendation")
    st.success(rec["recommendation"])
    st.caption(" | ".join(rec["contributing_factors"]))
    st.caption(rec["disclaimer"])
