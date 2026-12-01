"""PAGE 6 - PEER COMPARISON"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from modules.dashboard_common import render_sidebar_and_load, synthetic_banner
from modules.data_loader import load_company_years, load_disclosures, get_all_companies
from modules.fiss_scoring import compute_fiss
from modules.altman_model import compute_altman_zscore
from modules.piotroski_model import compute_piotroski_fscore
from modules.financial_ratios import roce, ebitda_margin, net_debt_to_ebitda
from modules.cashflow_analysis import cfo_to_pat
from modules.utils import pct_change

st.set_page_config(page_title="Peer Comparison", layout="wide")
ctx = render_sidebar_and_load()
synthetic_any = False

st.title("Peer Comparison")
st.caption("Every company currently loaded (flagship + any auto-fetched), same financial year and accounting basis (Consolidated)")

all_companies = get_all_companies()
rows = {}
for c in all_companies:
    yrs, is_synth = load_company_years(c["ticker"])
    synthetic_any = synthetic_any or is_synth
    idx = next((i for i, y in enumerate(yrs) if y.get("financial_year") == ctx["financial_year"]), len(yrs) - 1)
    disc, _ = load_disclosures(c["ticker"], yrs[idx]["financial_year"] if yrs else None)
    cy = yrs[idx]
    py = yrs[idx - 1] if idx >= 1 else None
    history = yrs[: idx + 1]

    fiss = compute_fiss(history, disc) if len(history) >= 2 else {"fiss_overall_score": None}
    altman = compute_altman_zscore(cy)
    piotroski = compute_piotroski_fscore(cy, py, yrs[idx - 2] if idx >= 2 else None) if py else {"total_score": None}
    rev_growth = pct_change(cy.get("revenue"), py.get("revenue")) if py else None

    # Mark auto-fetched/unverified companies directly in the row label, since
    # this page shows several companies side by side - a single banner at the
    # top wouldn't tell you WHICH row's figures are unverified.
    row_label = c["name"] + ("" if c.get("validation_status") == "Validated" else "  ⚠ Unverified")
    rows[row_label] = {
        "FISS": fiss["fiss_overall_score"],
        "Revenue Growth %": rev_growth,
        "EBITDA Margin %": ebitda_margin(cy)["value"],
        "ROCE %": roce(cy, py)["value"],
        "CFO/PAT": cfo_to_pat(cy)["value"],
        "Net Debt/EBITDA": net_debt_to_ebitda(cy)["value"],
        "Altman Z-Score": altman["z_score"],
        "Piotroski F-Score": piotroski["total_score"],
    }

synthetic_banner(synthetic_any)
df = pd.DataFrame(rows).T
st.dataframe(df.style.format("{:,.2f}"), use_container_width=True)

st.subheader("FISS Comparison")
fig = go.Figure(go.Bar(x=list(rows.keys()), y=[r["FISS"] for r in rows.values()]))
fig.update_layout(height=350, yaxis_range=[0, 100])
st.plotly_chart(fig, use_container_width=True)

st.subheader("ROCE vs CFO/PAT (Peer Scatter)")
fig2 = go.Figure()
for name, r in rows.items():
    fig2.add_trace(go.Scatter(x=[r["ROCE %"]], y=[r["CFO/PAT"]], mode="markers+text", text=[name],
                               textposition="top center", marker=dict(size=14), name=name))
fig2.update_layout(height=400, xaxis_title="ROCE %", yaxis_title="CFO/PAT")
st.plotly_chart(fig2, use_container_width=True)

st.caption("Comparisons assume consistent accounting definitions and the same financial period across companies; "
           "any company-specific consolidation-scope differences should be checked before drawing conclusions "
           "(see company_master.consolidation_notes once populated from source documents). Rows marked "
           "'⚠ Unverified' were added via the auto-fetch feature and have not been manually cross-checked - "
           "weigh them with more caution than the flagship companies.")
