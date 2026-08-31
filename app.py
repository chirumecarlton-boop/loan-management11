"""
Streamlit UI for the AI Loan Screening Agent.

Two ways to use it:
  1. Single Application tab - fill a form for one applicant, watch the
     agent run step by step, see the decision + explanation.
  2. Batch Screening tab - upload a CSV of applicants (or use the bundled
     sample dataset) and get a decision for every row, plus a downloadable
     results file.

Run locally:   streamlit run app.py
Deployed to:   Streamlit Community Cloud (see README.md)
"""

import os
import io
import pandas as pd
import streamlit as st

from agent.graph import build_graph
from agent.llm_config import get_llm

st.set_page_config(page_title="AI Loan Screening Agent", page_icon="💳", layout="wide")

DECISION_COLORS = {
    "Approved": "#1e8e3e",
    "Rejected": "#d93025",
    "Manual Review": "#f9ab00",
    "Incomplete - Cannot Process": "#5f6368",
}


@st.cache_resource(show_spinner=False)
def get_compiled_graph(use_llm: bool):
    llm = get_llm() if use_llm else None
    return build_graph(llm=llm), (llm is not None)


def decision_badge(decision: str):
    color = DECISION_COLORS.get(decision, "#5f6368")
    st.markdown(
        f"""<div style="background-color:{color}20;border:1px solid {color};
        border-radius:8px;padding:14px 18px;margin-bottom:10px;">
        <span style="color:{color};font-size:1.3em;font-weight:700;">{decision}</span>
        </div>""",
        unsafe_allow_html=True,
    )


def render_result(final_state: dict):
    report = final_state["report"]
    decision_badge(report["decision"])

    col1, col2, col3 = st.columns(3)
    col1.metric("Risk score", f"{report['risk_score']}/100" if report["risk_score"] is not None else "N/A")
    col2.metric("Risk band", report["risk_band"] or "N/A")
    col3.metric("Compliance flags", len(report["flags"]))

    if report["ratios"]:
        r = report["ratios"]
        st.write("**Key financial ratios**")
        rcol1, rcol2, rcol3, rcol4 = st.columns(4)
        rcol1.metric("Debt-to-income", f"{r['debt_to_income']:.0%}")
        rcol2.metric("Loan-to-income", f"{r['loan_to_income']:.0%}")
        rcol3.metric("Monthly income", f"{r['monthly_income']:.0f}")
        rcol4.metric("Disposable income/mo", f"{r['disposable_income']:.0f}")

    if report["flags"]:
        st.warning("Compliance flags:\n\n" + "\n".join(f"- {f}" for f in report["flags"]))

    st.write("**Explanation**")
    st.info(report["explanation"])

    with st.expander("🔍 Agent trace (steps executed, in order)"):
        for i, step in enumerate(final_state.get("trace", []), start=1):
            st.write(f"{i}. {step}")


def applicant_form_defaults():
    return dict(
        applicant_id="NEW-APPLICANT", name="", age=30, annual_income=15000,
        credit_score=650, employment_years=3, loan_amount=8000,
        loan_purpose="Personal", monthly_expenses=500, existing_debt=2000,
        existing_loans_count=1, late_payments_last_2yrs=0, has_bankruptcy="No",
        requested_term_months=36,
    )


st.title("💳 AI Loan Screening Agent")
st.caption(
    "A LangGraph-powered agent that reads an applicant's data, analyses "
    "financial ratios, computes a risk score, decides or flags the "
    "application for manual review, and produces an explained output — "
    "end to end, without a human writing the decision by hand."
)

use_llm_toggle = st.sidebar.checkbox(
    "Use LLM for explanations & second opinions", value=True,
    help="If unchecked, or if no API key is configured, the agent falls back "
         "to deterministic template explanations. The underlying decision "
         "logic is always rule-based either way.",
)
compiled_graph, llm_active = get_compiled_graph(use_llm_toggle)
st.sidebar.write("LLM status: " + ("🟢 connected" if llm_active else "⚪ offline / template mode"))
st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Business problem:** Automate first-line credit/loan screening so "
    "loan officers spend their time on borderline cases, not routine "
    "approvals/rejections, while keeping every decision explainable and "
    "auditable."
)

tab1, tab2, tab3 = st.tabs(["📝 Single Application", "📂 Batch Screening", "ℹ️ How it works"])

# ---------------------------------------------------------------- TAB 1 ----
with tab1:
    st.subheader("Submit one loan application")
    defaults = applicant_form_defaults()
    with st.form("single_application_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            name = st.text_input("Full name", value=defaults["name"])
            age = st.number_input("Age", min_value=0, max_value=100, value=defaults["age"])
            annual_income = st.number_input("Annual income", min_value=0.0, value=float(defaults["annual_income"]))
        with c2:
            credit_score = st.number_input("Credit score (300-850)", min_value=300, max_value=850, value=defaults["credit_score"])
            employment_years = st.number_input("Years employed", min_value=0.0, value=float(defaults["employment_years"]))
            loan_amount = st.number_input("Requested loan amount", min_value=0.0, value=float(defaults["loan_amount"]))
        with c3:
            monthly_expenses = st.number_input("Monthly expenses", min_value=0.0, value=float(defaults["monthly_expenses"]))
            existing_debt = st.number_input("Existing debt balance", min_value=0.0, value=float(defaults["existing_debt"]))
            existing_loans_count = st.number_input("Existing loans count", min_value=0, value=defaults["existing_loans_count"])

        c4, c5, c6 = st.columns(3)
        with c4:
            late_payments = st.number_input("Late payments (last 2 yrs)", min_value=0, value=defaults["late_payments_last_2yrs"])
        with c5:
            has_bankruptcy = st.selectbox("Prior bankruptcy?", ["No", "Yes"])
        with c6:
            requested_term = st.number_input("Requested term (months)", min_value=1, value=defaults["requested_term_months"])

        loan_purpose = st.selectbox(
            "Loan purpose",
            ["Personal", "Business Expansion", "Debt Consolidation", "Home Improvement", "Vehicle Purchase", "Education"],
        )
        submitted = st.form_submit_button("Run agent ▶")

    if submitted:
        applicant = dict(
            applicant_id="NEW-APPLICANT", name=name or "Unnamed Applicant", age=age,
            annual_income=annual_income, credit_score=credit_score,
            employment_years=employment_years, loan_amount=loan_amount,
            loan_purpose=loan_purpose, monthly_expenses=monthly_expenses,
            existing_debt=existing_debt, existing_loans_count=existing_loans_count,
            late_payments_last_2yrs=late_payments, has_bankruptcy=has_bankruptcy,
            requested_term_months=requested_term,
        )
        with st.spinner("Agent running: ingest → validate → score → decide → compliance check → explain..."):
            final_state = compiled_graph.invoke({"applicant": applicant, "trace": []})
        render_result(final_state)

# ---------------------------------------------------------------- TAB 2 ----
with tab2:
    st.subheader("Screen a batch of applications from a CSV file")
    st.write(
        "Upload a CSV with columns matching the sample dataset, or use the "
        "bundled sample data to see the agent process multiple applicants "
        "independently."
    )
    sample_path = os.path.join(os.path.dirname(__file__), "data", "sample_applicants.csv")
    use_sample = st.checkbox("Use bundled sample dataset (data/sample_applicants.csv)", value=True)
    uploaded_file = None
    if not use_sample:
        uploaded_file = st.file_uploader("Upload applicants CSV", type=["csv"])

    df = None
    if use_sample and os.path.exists(sample_path):
        df = pd.read_csv(sample_path)
    elif uploaded_file is not None:
        df = pd.read_csv(uploaded_file)

    if df is not None:
        st.write(f"Loaded **{len(df)}** applicant record(s).")
        st.dataframe(df, use_container_width=True, height=220)

        if st.button("Run agent on all applicants ▶"):
            results = []
            progress = st.progress(0, text="Starting...")
            for i, row in df.iterrows():
                applicant = row.to_dict()
                final_state = compiled_graph.invoke({"applicant": applicant, "trace": []})
                results.append(final_state["report"])
                progress.progress((i + 1) / len(df), text=f"Processed {i + 1}/{len(df)}")
            progress.empty()

            results_df = pd.DataFrame(results)
            results_df["flags"] = results_df["flags"].apply(lambda f: "; ".join(f) if f else "")

            st.success("Batch screening complete.")
            summary = results_df["decision"].value_counts()
            sc1, sc2, sc3, sc4 = st.columns(4)
            sc1.metric("Approved", int(summary.get("Approved", 0)))
            sc2.metric("Manual Review", int(summary.get("Manual Review", 0)))
            sc3.metric("Rejected", int(summary.get("Rejected", 0)))
            sc4.metric("Incomplete", int(summary.get("Incomplete - Cannot Process", 0)))

            display_cols = ["applicant_id", "name", "decision", "risk_score", "risk_band", "flags"]
            display_cols = [c for c in display_cols if c in results_df.columns]
            st.dataframe(results_df[display_cols], use_container_width=True, height=350)

            csv_buffer = io.StringIO()
            results_df.to_csv(csv_buffer, index=False)
            st.download_button(
                "⬇ Download full results (CSV)", data=csv_buffer.getvalue(),
                file_name="loan_screening_results.csv", mime="text/csv",
            )

            st.write("**Inspect an individual applicant's explanation**")
            pick = st.selectbox("Select applicant", results_df["applicant_id"].tolist())
            row = results_df[results_df["applicant_id"] == pick].iloc[0]
            decision_badge(row["decision"])
            st.info(row["explanation"])

# ---------------------------------------------------------------- TAB 3 ----
with tab3:
    st.subheader("How this agent works")
    st.markdown(
        """
**Business problem.** Loan officers at small lenders spend significant time
manually re-checking straightforward applications that a consistent,
explainable rule set could screen instantly — while genuinely borderline
cases still need a human. This agent automates the routine screening step
and produces a structured, explained recommendation for every case, so
human effort concentrates on the applications that actually need judgment.

**Agent steps (LangGraph nodes):**
1. **Ingest** — normalises the raw applicant record (form or CSV row).
2. **Validate** — checks required fields and basic eligibility; invalid
   applications are halted here with a clear reason (never silently
   scored).
3. **Score** — computes debt-to-income, loan-to-income and disposable
   income, then a transparent 0–100 risk score from a weighted scorecard.
4. **Decide** — applies fixed thresholds (≥70 Approve, 45–69 Manual
   Review, <45 Reject). This step is deterministic and auditable.
5. **Compliance check** — an independent policy layer that raises flags
   (e.g. high loan-to-income, prior bankruptcy, negative disposable
   income) and can escalate an approval to Manual Review, mirroring
   responsible-lending guardrails.
6. **LLM second opinion** *(Manual Review cases only, optional)* — an LLM
   drafts a non-binding narrative for the human underwriter. It never
   overrides the automated decision.
7. **Explain** — produces a plain-language rationale for the applicant
   (LLM-written if configured, otherwise a deterministic template).
8. **Report** — assembles the final structured output shown in this UI
   and available for download.

**Why the decision logic isn't left to the LLM:** credit decisions must be
reproducible and explainable to regulators and applicants. The scorecard
and thresholds are plain Python, so the *same* input always produces the
*same* decision. The LLM is used only where its strength lies — turning
structured results into clear language — never as the sole authority on
approve/reject.
"""
    )
