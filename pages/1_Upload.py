from __future__ import annotations

from pathlib import Path

import streamlit as st

from src import config, ingest, store

st.set_page_config(page_title="Upload", page_icon="upload", layout="wide")
store.init_db()

st.title("Document Upload & Ingestion")
st.caption(
    "Upload shipping-related PDFs (registrations, circulars, inspection reports, "
    "incident reports, policy documents). Each file is parsed, embedded into the "
    "vector store, structured-field extracted, and risk-flagged."
)

if not config.OPENAI_API_KEY:
    st.error("OPENAI_API_KEY is not set. Add it to `.env` and restart.")
    st.stop()

uploaded = st.file_uploader(
    "Select one or more PDF files",
    type=["pdf"],
    accept_multiple_files=True,
)

samples_dir = config.SAMPLES_DIR
sample_files = sorted(samples_dir.glob("*.pdf")) if samples_dir.exists() else []
if sample_files:
    with st.expander(f"Or ingest the {len(sample_files)} bundled sample documents"):
        if st.button("Ingest all samples"):
            progress = st.progress(0.0, text="Ingesting samples...")
            for i, path in enumerate(sample_files, start=1):
                try:
                    result = ingest.ingest_pdf(path)
                    st.write(f"OK — {result['filename']} ({result['n_chunks']} chunks, {len(result['flags'])} flags)")
                except Exception as exc:
                    st.write(f"ERROR — {path.name}: {exc}")
                progress.progress(i / len(sample_files), text=f"{i}/{len(sample_files)}")
            progress.empty()
            st.success("Sample ingestion complete. Visit the Dashboard or Chat page.")

if uploaded:
    config.ensure_dirs()
    progress = st.progress(0.0, text="Ingesting uploads...")
    for i, file in enumerate(uploaded, start=1):
        target = config.UPLOAD_DIR / file.name
        target.write_bytes(file.getvalue())
        st.subheader(file.name)
        try:
            result = ingest.ingest_pdf(target)
            st.success(f"Ingested {result['n_chunks']} chunks and extracted fields.")
            st.json(result["fields"])
            if result["flags"]:
                st.warning(f"{len(result['flags'])} risk flag(s) raised:")
                for flag in result["flags"]:
                    st.write(f"- **[{flag['severity']}] {flag['flag_type']}** — {flag['justification']}")
            else:
                st.info("No risk flags raised for this document.")
        except Exception as exc:
            st.error(f"Failed: {exc}")
        progress.progress(i / len(uploaded), text=f"{i}/{len(uploaded)}")
    progress.empty()

st.divider()

st.subheader("Documents on file")
docs = store.all_documents()
if not docs:
    st.info("No documents ingested yet.")
else:
    st.dataframe(
        [{"id": d["id"], "filename": d["filename"], "doc_type": d["doc_type"], "ingested_at": d["ingested_at"]} for d in docs],
        use_container_width=True,
        hide_index=True,
    )
