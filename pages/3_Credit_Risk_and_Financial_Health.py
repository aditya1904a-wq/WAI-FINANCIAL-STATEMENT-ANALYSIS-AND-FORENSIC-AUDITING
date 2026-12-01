"""PAGE 3 - CREDIT RISK AND FINANCIAL HEALTH"""
import streamlit as st
import pandas as pd

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.financial_ratios import compute_all_ratios
from modules.altman_model import compute_altman_zscore
from modules.piotroski_model import compute_piotroski_fscore

st.set_page_config(page_title="Credit Risk & Financial Health", layout="wide")
ctx = render_sidebar_and_load()
years, is_synthetic = ctx["years"], ctx["is_synthetic"]

st.title("Credit Risk and Financial Health")
st.caption(f"{ctx['company_name']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

rows = {}
for i, y in enumerate(years):
    py = years[i - 1] if i >= 1 else None
    ratios = compute_all_ratios(y, py)
    rows[y["financial_year"]] = {name: r["value"] for name, r in ratios.items()}

df = pd.DataFrame(rows).T
st.subheader("Liquidity, Solvency, Profitability & Efficiency")
st.dataframe(df.style.format("{:,.2f}"), use_container_width=True)

st.subheader("Altman Z-Score (Manufacturing Model)")
altman_rows = {}
for y in years:
    r = compute_altman_zscore(y)
    altman_rows[y["financial_year"]] = {"Z-Score": r["z_score"], "Zone": r["zone"]}
st.dataframe(pd.DataFrame(altman_rows).T, use_container_width=True)
st.caption(compute_altman_zscore(years[-1])["limitations"])

st.subheader("Piotroski F-Score")
if len(years) >= 2:
    idx = len(years) - 1
    t, t1 = years[idx], years[idx - 1]
    t2 = years[idx - 2] if idx >= 2 else None
    f = compute_piotroski_fscore(t, t1, t2)
    c1, c2 = st.columns([1, 2])
    c1.metric("F-Score", f"{f['total_score']}/{f['max_possible_score']}" if f["total_score"] is not None else "N/A",
               f["interpretation"])
    with c2:
        for g, s in f["group_scores"].items():
            st.write(f"**{g.replace('_',' ')}**: {s['score']}/{s['max_possible']} ({s['signals_scored']} signals scored)")
    st.caption(f["notes"])
else:
    st.info("Need at least 2 years of data for Piotroski F-Score.")
