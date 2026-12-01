"""PAGE 4 - EARNINGS QUALITY AND CASH-FLOW INTELLIGENCE"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.cashflow_analysis import compute_all_cashflow_metrics
from modules.beneish_model import compute_beneish_mscore

st.set_page_config(page_title="Earnings Quality & Cash-Flow Intelligence", layout="wide")
ctx = render_sidebar_and_load()
years, is_synthetic = ctx["years"], ctx["is_synthetic"]

st.title("Earnings Quality and Cash-Flow Intelligence")
st.caption(f"{ctx['company_name']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

rows = {}
for i, y in enumerate(years):
    py = years[i - 1] if i >= 1 else None
    cf = compute_all_cashflow_metrics(y, py)
    rows[y["financial_year"]] = {name: r["value"] for name, r in cf.items()}
df = pd.DataFrame(rows).T
st.subheader("Cash-Flow Quality Metrics")
st.dataframe(df.style.format("{:,.2f}"), use_container_width=True)

st.subheader("Beneish M-Score")
if len(years) >= 2:
    idx = len(years) - 1
    b = compute_beneish_mscore(years[idx], years[idx - 1])
    c1, c2 = st.columns([1, 2])
    c1.metric("M-Score", f"{b['m_score']:.2f}" if b["m_score"] is not None else "N/A", b["interpretation"])
    with c2:
        st.json(b["components"])
    st.caption(b["notes"])
else:
    st.info("Need at least 2 years of data for Beneish M-Score.")

st.subheader("Revenue vs Receivables vs CFO vs PAT")
fig = go.Figure()
for col, label in [("revenue", "Revenue"), ("trade_receivables", "Receivables"), ("cfo", "CFO"), ("pat", "PAT")]:
    fig.add_trace(go.Scatter(x=[y["financial_year"] for y in years], y=[y.get(col) for y in years],
                              mode="lines+markers", name=label))
fig.update_layout(height=400)
st.plotly_chart(fig, use_container_width=True)
