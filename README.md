# 💳 AI Loan Screening Agent

A working, multi-step AI agent (built with **LangGraph**) that automates
first-line **loan/credit screening** for a small lender, with a **Streamlit**
UI for both single-application and batch (CSV) use.

---

## 1. The business problem

**Problem:** At small lenders and microfinance institutions, loan officers
spend a large share of their time manually re-checking routine applications
— pulling income and credit figures, computing debt ratios by hand, and
writing up a rationale — even though most applications fall clearly into
"approve" or "reject" territory. This is slow, inconsistent between
officers, and pulls attention away from the applications that genuinely
need human judgment.

**Why an agent helps:** A loan decision isn't a single lookup — it's a
*sequence*: read the application, validate it's complete, compute the
relevant financial ratios, score risk, apply lending policy, check for
compliance red flags, and produce a written rationale. That's exactly the
shape of a LangGraph agent: a graph of steps with state passed between
them and conditional branching for edge cases.

**What the agent does, concretely:**
- Reads one applicant (form) or a batch of applicants (CSV upload).
- Computes debt-to-income, loan-to-income, and disposable income.
- Produces a transparent 0–100 risk score from a weighted scorecard.
- Applies a decision policy: **Approve** / **Reject** / **Manual Review**.
- Runs an independent **compliance check** (e.g. prior bankruptcy, high
  loan-to-income, negative disposable income) that can raise flags or
  escalate a borderline approval to Manual Review — a lightweight
  responsible-lending guardrail.
- For **Manual Review** cases only, optionally asks an LLM for a
  non-binding second opinion the human underwriter can read.
- Writes a plain-language explanation of the outcome (LLM-generated if an
  API key is configured, otherwise a deterministic template — the agent
  runs fully offline either way).
- Outputs a structured report, viewable in the UI and downloadable as CSV.

**Why the decision itself is rule-based, not LLM-based:** credit decisions
need to be reproducible and explainable to regulators and applicants. The
scorecard and thresholds are plain, auditable Python (`agent/scoring.py`).
The LLM is used only where it adds value — turning structured results into
clear language, and giving a qualitative second opinion on genuinely
borderline cases — never as the sole authority on approve/reject.

> ⚠️ **Disclaimer:** the scorecard in `agent/scoring.py` is a simplified,
> illustrative underwriting model for demonstration purposes. It is **not**
> a validated, regulator-approved credit model and must not be used for
> real lending decisions without proper model validation, fair-lending
> testing, and regulatory sign-off.

---

## 2. How the agent works (LangGraph pipeline)

```
 ingest → validate ──(invalid)──► invalid_report ──► END
             │
          (valid)
             ▼
          score → decision → compliance_check
                                    │
                     ┌──────────────┴──────────────┐
               (Manual Review)               (Approved / Rejected)
                     ▼                               │
               llm_review                             │
                     │                               │
                     └──────────────┬────────────────┘
                                    ▼
                                 explain → build_report → END
```

| Step | Node | What it does |
|---|---|---|
| 1 | `ingest` | Normalises the raw applicant record (form fields or CSV row). |
| 2 | `validate` | Checks required fields and basic eligibility. Invalid applications are halted here with a clear reason — never silently scored. |
| 3 | `score` | Computes financial ratios and a 0–100 risk score from a weighted scorecard. |
| 4 | `decision` | Deterministic thresholds: ≥70 → Approve, 45–69 → Manual Review, <45 → Reject. |
| 5 | `compliance_check` | Independent policy layer; raises flags and can escalate to Manual Review. |
| 6 | `llm_review` *(conditional)* | Manual Review cases only — LLM drafts a non-binding second opinion. Skipped if no LLM is configured. |
| 7 | `explain` | Plain-language rationale (LLM or template). |
| 8 | `build_report` | Assembles the final structured output. |

This satisfies the "independent, multi-step" requirement: the agent reads
input, analyses it, decides/flags, and produces output as one automated
run per applicant — not a single one-off prompt.

---

## 3. Project structure

```
loan-agent/
├── app.py                       # Streamlit UI (single + batch screening)
├── agent/
│   ├── state.py                 # LangGraph state schema
│   ├── scoring.py                # Deterministic financial ratio & risk scoring
│   ├── nodes.py                  # All LangGraph node functions
│   ├── graph.py                  # Builds & compiles the StateGraph
│   └── llm_config.py             # Optional LLM client (works without one)
├── data/
│   └── sample_applicants.csv    # 20-row sample dataset for batch demo
├── notebooks/
│   └── loan_agent_demo.ipynb    # Standalone notebook demo (pre-executed)
├── tests/
│   └── test_agent.py             # Smoke tests covering 4 scenarios
├── .streamlit/
│   ├── config.toml               # App theme
│   └── secrets.toml.example      # Template for optional API key
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 4. Setup instructions (run locally)

### Prerequisites
- Python 3.10+
- (Optional) An Anthropic API key, only if you want LLM-generated
  explanations and second opinions instead of the offline template mode.

### Steps

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/loan-agent.git
cd loan-agent

# 2. Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) enable LLM explanations
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# then edit .streamlit/secrets.toml and paste your ANTHROPIC_API_KEY
# — or simply: export ANTHROPIC_API_KEY=sk-ant-...

# 5. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. Without an API key configured,
everything still works — the agent uses deterministic template
explanations instead of LLM-written ones.

### Run the tests
```bash
python -m pytest tests/ -v
# or simply:
python tests/test_agent.py
```

### Run the notebook
```bash
jupyter notebook notebooks/loan_agent_demo.ipynb
```
The notebook is pre-executed with saved outputs, so you can also just
read it without running anything.

---

## 5. Deploying to Streamlit Community Cloud

1. Push this repository to GitHub (public, or private with Streamlit
   Cloud given access).
2. Go to **https://share.streamlit.io** and sign in with GitHub.
3. Click **"New app"**, then select:
   - **Repository:** `<your-username>/loan-agent`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. (Optional) Under **"Advanced settings" → "Secrets"**, paste:
   ```toml
   ANTHROPIC_API_KEY = "sk-ant-your-key-here"
   ```
   This is optional — the app works without it, just without LLM-written
   explanations.
5. Click **Deploy**. Streamlit Cloud installs `requirements.txt` and
   launches `app.py` automatically. Redeploys happen automatically on
   every push to the connected branch.

Once deployed, share the app URL — anyone can:
- Fill in the **Single Application** form and get an instant decision, or
- Upload their own CSV (or use the bundled sample) in **Batch Screening**
  and download the full results.

---

## 6. Data

`data/sample_applicants.csv` contains 20 synthetic applicant records
spanning strong, weak, and borderline profiles (including one with a
prior bankruptcy and one with a missing/invalid field), so the batch
demo exercises every branch of the graph: Approved, Rejected, Manual
Review, and Incomplete.

No real personal data is used anywhere in this project.

---

## 7. Extending this agent

- Swap `agent/scoring.py` for a validated statistical or ML credit model
  — the rest of the graph (validation, compliance, explanation, routing)
  does not need to change.
- Add a `fraud_check` node between `validate` and `score` for identity or
  document-fraud screening.
- Persist `report` outputs to a database node for audit trail /
  portfolio monitoring over time.
- Add authentication before deploying with real applicant data — this
  demo app has none.
