"""
Shared sidebar + data-loading logic used by every Streamlit page (app.py
and pages/*.py), so the company/year selector stays in sync across the
whole app without duplicating the loading logic seven times.
"""
import streamlit as st
from config.settings import CANDIDATE_COMPANIES, FINANCIAL_YEARS
from modules.data_loader import load_company_years, load_disclosures


def render_sidebar_and_load():
    st.sidebar.title("FININTEL AI")
    st.sidebar.caption("Financial Integrity, Credit Risk & Forensic Intelligence Platform")

    ticker_options = {c["name"]: c["ticker"] for c in CANDIDATE_COMPANIES}
    selected_name = st.sidebar.selectbox("Company", list(ticker_options.keys()), key="selected_company_name")
    selected_ticker = ticker_options[selected_name]

    years, is_synthetic = load_company_years(selected_ticker)
    available_fys = [y["financial_year"] for y in years] if years else FINANCIAL_YEARS
    selected_year = st.sidebar.selectbox("Financial Year", available_fys, index=len(available_fys) - 1, key="selected_year")
    disclosures, _ = load_disclosures(selected_ticker, selected_year)

    if is_synthetic:
        st.sidebar.warning("No verified source documents loaded yet - showing synthetic demo data.")
    elif len(available_fys) < len(FINANCIAL_YEARS):
        missing = [y for y in FINANCIAL_YEARS if y not in available_fys]
        st.sidebar.info(f"Real data loaded, but these years are unavailable for this company: {', '.join(missing)}")

    year_index = next((i for i, y in enumerate(years) if y.get("financial_year") == selected_year), len(years) - 1)
    cy = years[year_index]
    py = years[year_index - 1] if year_index >= 1 else None
    history = years[: year_index + 1]

    ctx = {
        "ticker": selected_ticker, "company_name": selected_name, "financial_year": selected_year,
        "years": years, "disclosures": disclosures, "is_synthetic": is_synthetic,
        "cy": cy, "py": py, "history": history, "year_index": year_index,
    }
    return ctx


def synthetic_banner(is_synthetic: bool):
    if is_synthetic:
        st.markdown(
            "<div style='background-color:#4a3b00;color:#ffd666;padding:10px;border-radius:6px;"
            "font-weight:600;'>⚠ SYNTHETIC DEMO DATA - not a real company's financials. "
            "Upload verified annual reports to replace this with real figures.</div>",
            unsafe_allow_html=True,
        )
