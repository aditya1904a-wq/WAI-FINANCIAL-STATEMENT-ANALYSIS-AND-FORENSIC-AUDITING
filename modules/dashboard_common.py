"""
Shared sidebar + data-loading logic used by every Streamlit page (app.py
and pages/*.py), so the company/year selector stays in sync across the
whole app without duplicating the loading logic seven times.
"""
import os
import streamlit as st
from config.settings import FINANCIAL_YEARS
from modules.data_loader import load_company_years, load_disclosures, get_all_companies


def _get_gemini_api_key() -> str:
    """Checks Streamlit secrets first (how this is configured once
    deployed), then falls back to an environment variable (useful when
    running locally). Returns "" if neither is set - callers must treat
    that as "auto-fetch unavailable", never proceed with a blank key."""
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
        if key:
            return key
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "")


def _render_add_company_section():
    with st.sidebar.expander("➕ Add a new company (beta)"):
        st.caption(
            "Type any Indian listed company. This auto-locates and reads its "
            "last few annual reports via AI - unlike the flagship companies, "
            "this data is **not manually cross-checked**, so it is always "
            "labeled 'Unverified' and kept separate from the validated figures."
        )
        api_key = _get_gemini_api_key()
        if not api_key:
            st.info(
                "Auto-fetch needs a free Gemini API key. Get one at "
                "aistudio.google.com, then add it as GEMINI_API_KEY in this "
                "app's Settings → Secrets (on Streamlit Cloud) or as an "
                "environment variable (running locally)."
            )
            return

        company_name = st.text_input("Company name", key="auto_fetch_company_name",
                                      placeholder="e.g. Mahindra CIE Automotive Limited")
        if st.button("Fetch & Analyze", key="auto_fetch_button") and company_name.strip():
            from modules.auto_fetch import auto_fetch_company, AutoFetchError

            status_box = st.empty()
            log_lines = []

            def _progress(msg: str) -> None:
                log_lines.append(msg)
                status_box.info("\n\n".join(log_lines[-6:]))

            try:
                with st.spinner(f"Fetching {company_name}... this can take a few minutes for multiple years."):
                    result = auto_fetch_company(company_name.strip(), None, api_key, progress_callback=_progress)
                st.success(
                    f"Loaded {result['ticker']} - {len(result['years_loaded'])} year(s): "
                    f"{', '.join(result['years_loaded'])}."
                )
                if result["years_failed"]:
                    st.warning(f"Some years could not be loaded: {result['years_failed']}")
                st.session_state["selected_company_name"] = result["legal_name"]
                st.rerun()
            except AutoFetchError as e:
                st.error(f"Could not complete auto-fetch: {e}")


def render_sidebar_and_load():
    st.sidebar.title("FININTEL AI")
    st.sidebar.caption("Financial Integrity, Credit Risk & Forensic Intelligence Platform")

    companies = get_all_companies()
    # Mark auto-fetched/unverified companies in the dropdown label itself, so
    # the distinction is visible before the user even selects one.
    label_for = {
        c["name"] + ("" if c.get("validation_status") == "Validated" else "  ⚠ Unverified"): c["ticker"]
        for c in companies
    }
    selected_label = st.sidebar.selectbox("Company", list(label_for.keys()), key="selected_company_name")
    selected_ticker = label_for[selected_label]
    selected_name = selected_label.replace("  ⚠ Unverified", "")
    validation_status = next((c.get("validation_status") for c in companies if c["ticker"] == selected_ticker), "Validated")

    years, is_synthetic = load_company_years(selected_ticker)
    available_fys = [y["financial_year"] for y in years] if years else FINANCIAL_YEARS
    selected_year = st.sidebar.selectbox("Financial Year", available_fys, index=len(available_fys) - 1, key="selected_year")
    disclosures, _ = load_disclosures(selected_ticker, selected_year)

    if is_synthetic:
        st.sidebar.warning("No verified source documents loaded yet - showing synthetic demo data.")
    elif len(available_fys) < len(FINANCIAL_YEARS):
        missing = [y for y in FINANCIAL_YEARS if y not in available_fys]
        st.sidebar.info(f"Real data loaded, but these years are unavailable for this company: {', '.join(missing)}")

    _render_add_company_section()

    year_index = next((i for i, y in enumerate(years) if y.get("financial_year") == selected_year), len(years) - 1)
    cy = years[year_index]
    py = years[year_index - 1] if year_index >= 1 else None
    history = years[: year_index + 1]

    ctx = {
        "ticker": selected_ticker, "company_name": selected_name, "financial_year": selected_year,
        "years": years, "disclosures": disclosures, "is_synthetic": is_synthetic,
        "validation_status": validation_status,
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


def unverified_banner(validation_status: str):
    """Shown for companies added through the auto-fetch pipeline
    (validation_status='Candidate') - distinct from synthetic_banner,
    since this data IS real (sourced from an actual annual report PDF),
    it just hasn't been independently cross-checked the way the 4
    flagship companies were."""
    if validation_status != "Validated":
        st.markdown(
            "<div style='background-color:#3a2a00;color:#ffb347;padding:10px;border-radius:6px;"
            "font-weight:600;'>⚠ AUTO-FETCHED, UNVERIFIED DATA - sourced automatically from an "
            "annual report via AI extraction, without the manual page-by-page cross-checking applied "
            "to the 4 flagship companies. Figures may contain extraction errors. Treat as provisional.</div>",
            unsafe_allow_html=True,
        )
