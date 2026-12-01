"""PAGE 2 - FINANCIAL STATEMENT ANALYSIS"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner, unverified_banner
from modules.utils import pct_change

st.set_page_config(page_title="Financial Statement Analysis", layout="wide")
ctx = render_sidebar_and_load()
years, is_synthetic = ctx["years"], ctx["is_synthetic"]

st.title("Financial Statement Analysis")
st.caption(f"{ctx['company_name']} - Consolidated, {years[0]['financial_year']} to {years[-1]['financial_year']}")
synthetic_banner(is_synthetic)
unverified_banner(ctx["validation_status"])

df = pd.DataFrame(years).set_index("financial_year")

INCOME_ROWS = ["revenue", "other_income", "total_income", "cost_of_materials", "employee_expenses",
               "other_expenses", "ebitda", "depreciation_amortisation", "ebit", "finance_costs", "pbt",
               "tax_expense", "pat"]
BS_ROWS = ["cash_and_equivalents", "trade_receivables", "inventories", "total_current_assets", "ppe",
           "total_assets", "trade_payables", "short_term_borrowings", "long_term_borrowings", "total_equity"]
CF_ROWS = ["cfo", "cfi", "cff", "capex"]

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Income Statement", "Balance Sheet", "Cash Flow Statement",
                                          "Horizontal & Vertical Analysis", "Growth Trends"])

with tab1:
    st.dataframe(df[INCOME_ROWS].T.style.format("{:,.1f}"), use_container_width=True)

with tab2:
    st.dataframe(df[BS_ROWS].T.style.format("{:,.1f}"), use_container_width=True)

with tab3:
    st.dataframe(df[CF_ROWS].T.style.format("{:,.1f}"), use_container_width=True)

with tab4:
    st.subheader("Horizontal Analysis (YoY % change)")
    horiz = df[INCOME_ROWS].pct_change().mul(100).round(1)
    st.dataframe(horiz.T, use_container_width=True)

    st.subheader("Vertical / Common-Size Income Statement (% of Revenue)")
    vert = df[INCOME_ROWS].div(df["revenue"], axis=0).mul(100).round(1)
    st.dataframe(vert.T, use_container_width=True)

with tab5:
    fig = go.Figure()
    for col in ["revenue", "ebitda", "pat"]:
        fig.add_trace(go.Scatter(x=df.index, y=df[col], mode="lines+markers", name=col.upper()))
    fig.update_layout(height=400, title="5-Year Trend: Revenue, EBITDA, PAT")
    st.plotly_chart(fig, use_container_width=True)
