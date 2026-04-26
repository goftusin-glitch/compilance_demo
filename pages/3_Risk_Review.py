from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src import store

st.set_page_config(page_title="Risk Review", page_icon="warning", layout="wide")
store.init_db()

st.title("Risk & Anomaly Review")
st.caption("Compliance flags raised by the rule engine, with explainable justifications.")

docs = store.all_documents()
fields = store.all_fields()
flags = store.all_flags()

if not docs:
    st.info("No documents ingested yet. Visit the Upload page to add PDFs.")
    st.stop()

m1, m2, m3 = st.columns(3)
m1.metric("Documents", len(docs))
m2.metric("Records extracted", len(fields))
m3.metric("Flags raised", len(flags))

if not flags:
    st.success(
        "No risk flags raised. This is the **correct** outcome for regulatory documents "
        "(MGNs, circulars, policy docs) — they are not vessel registrations and don't have "
        "expiry dates, registration numbers, or incident categories that would trigger flags."
    )
else:
    df = pd.DataFrame([dict(r) for r in flags])
    c1, c2, c3 = st.columns(3)
    sev_filter = c1.multiselect(
        "Severity",
        options=sorted(df["severity"].unique()),
        default=sorted(df["severity"].unique()),
    )
    type_filter = c2.multiselect(
        "Flag type",
        options=sorted(df["flag_type"].unique()),
        default=sorted(df["flag_type"].unique()),
    )
    file_filter = c3.multiselect(
        "Document",
        options=sorted(df["filename"].unique()),
        default=[],
    )

    filtered = df[df["severity"].isin(sev_filter) & df["flag_type"].isin(type_filter)]
    if file_filter:
        filtered = filtered[filtered["filename"].isin(file_filter)]

    st.dataframe(
        filtered[["created_at", "severity", "flag_type", "filename", "justification"]],
        use_container_width=True,
        hide_index=True,
    )

st.divider()
st.subheader("Extracted records")
st.caption(
    "Every ingested document and the structured fields the LLM extracted. "
    "Use this to verify extraction accuracy even when no flags fire."
)

if not fields:
    st.info("No extracted fields yet.")
else:
    rows = []
    for f in fields:
        rec = dict(f)
        rows.append(
            {
                "doc_id": rec["doc_id"],
                "filename": rec["filename"],
                "doc_type": rec.get("doc_type"),
                "vessel_name": rec.get("vessel_name"),
                "reg_number": rec.get("reg_number"),
                "issue_date": rec.get("issue_date"),
                "expiry_date": rec.get("expiry_date"),
                "incident_category": rec.get("incident_category"),
                "ingested_at": rec["ingested_at"],
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

st.divider()
st.subheader("Drill into a document")
doc_options = [(d["id"], d["filename"]) for d in docs]
if doc_options:
    chosen = st.selectbox(
        "Document",
        options=[d[0] for d in doc_options],
        format_func=lambda i: next(f for did, f in doc_options if did == i),
    )
    doc_id = int(chosen)
    fields_row = store.fields_for_doc(doc_id)
    if fields_row:
        st.write("**Extracted fields**")
        record = dict(fields_row)
        for key in ("observations_json", "actions_json"):
            if record.get(key):
                try:
                    record[key.replace("_json", "")] = json.loads(record[key])
                except json.JSONDecodeError:
                    pass
                record.pop(key, None)
        record.pop("raw_json", None)
        st.json(record)

    doc_flags = [f for f in flags if f["doc_id"] == doc_id]
    if doc_flags:
        st.write("**Flags on this document**")
        for row in doc_flags:
            st.write(f"- **[{row['severity']}] {row['flag_type']}** — {row['justification']}")
    else:
        st.caption("No flags on this document.")
