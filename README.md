# Shipping Registry Compliance Copilot

AI-powered prototype for DataReveal AI Limited that ingests maritime compliance PDFs, extracts structured fields, answers natural-language questions, and surfaces compliance risks on an executive dashboard.

Implements the SOW in `Scope of Work-data reveal.docx`.

## Features

- **Document ingestion** — PDF upload, text extraction (PyMuPDF), chunking, and embedding into a persistent Chroma vector store.
- **Intelligent extraction** — LLM-based JSON extraction (OpenAI, Pydantic-validated) of vessel name, registration number, issue/expiry dates, document type, incident category, observations, follow-up actions, and a one-line summary.
- **Compliance assistant** — RAG chat with intent routing: questions about expiry, pending actions, or recurring issues hit the structured store directly; everything else uses similarity retrieval. Citations shown inline.
- **Risk & anomaly engine** — five rule-based flags (`expired`, `expiring_soon`, `missing_critical_field`, `repeat_incident`, `high_risk_keywords`) with explainable justifications.
- **Executive dashboard** — KPIs, doc-type distribution, expiry timeline, top high-severity flags, and an LLM-generated daily briefing.

## Layout

```
app.py                 Streamlit dashboard (home)
pages/
  1_Upload.py          File upload + ingestion
  2_Chat.py            Compliance Q&A
  3_Risk_Review.py     Drill-down into flags
src/
  config.py            Paths, model IDs, env loading
  store.py             SQLite schema + CRUD
  ingest.py            PDF -> chunks -> Chroma -> extract -> flag
  extract.py           Pydantic + JSON-mode LLM extraction
  retrieve.py          Chroma similarity wrapper
  qa.py                RAG with intent routing + briefing
  risk.py              Rule-based flag engine
  viz.py               Plotly chart helpers
scripts/
  seed_samples.py      Generates 12 demo PDFs covering every flag type
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env to set OPENAI_API_KEY=sk-...
```

## Generate the demo dataset

```bash
python scripts/seed_samples.py
```

This writes ~12 synthetic shipping PDFs into `data/samples/` covering all five SOW document types (registration, circular, inspection, incident, policy) and seeded to trigger every risk flag.

## Run

```bash
streamlit run app.py
```

Then in the browser:
1. **Upload** page → click "Ingest all samples" (or upload your own PDFs).
2. **Dashboard** (home) → review KPIs, charts, and the executive briefing.
3. **Chat** page → try the suggested questions in the sidebar.
4. **Risk Review** page → filter and drill into flagged documents.

## Demo script

Maps to the SOW success criteria:

1. *"Which registrations are expiring soon?"* → returns Isle Aurora (expired) + North Pioneer (expiring in 18d).
2. *"Summarize the recent compliance circular."* → cites `circular_2026_03_safety_management.pdf`.
3. *"What action items are pending for Meridian Star?"* → lists fire-safety rectification + re-inspection.
4. *"What recurring issues appear in recent reports?"* → flags the 3x Isle Aurora collision pattern.
5. **Risk Review** → at least one flag of each type (`expired`, `expiring_soon`, `missing_critical_field`, `repeat_incident`, `high_risk_keywords`) is present.

## Out of scope (per SOW)

Live registry integration, enterprise auth, model fine-tuning, real-time regulatory feeds, predictive pricing/churn, full whistleblower workflow.

## Tech stack

Python 3.11 · Streamlit · OpenAI (`gpt-4o-mini`, `text-embedding-3-small`) · Chroma · SQLite · PyMuPDF · Pydantic · Plotly · ReportLab.
