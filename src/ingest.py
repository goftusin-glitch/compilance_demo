from __future__ import annotations

from pathlib import Path

from . import config  # imported first so telemetry env vars are set before chromadb loads

import chromadb
from chromadb.config import Settings
import fitz  # PyMuPDF
from openai import OpenAI

from . import extract, risk, store

_client_openai: OpenAI | None = None
_client_chroma: chromadb.api.ClientAPI | None = None


def openai_client() -> OpenAI:
    global _client_openai
    if _client_openai is None:
        if not config.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not set. Copy .env.example to .env and add your key.")
        _client_openai = OpenAI(api_key=config.OPENAI_API_KEY)
    return _client_openai


def chroma_collection() -> chromadb.Collection:
    global _client_chroma
    if _client_chroma is None:
        config.ensure_dirs()
        _client_chroma = chromadb.PersistentClient(
            path=str(config.CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
    return _client_chroma.get_or_create_collection(
        name=config.CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def extract_text(pdf_path: Path) -> str:
    parts: list[str] = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    return "\n".join(parts).strip()


def chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            for sep in ("\n\n", "\n", ". "):
                idx = text.rfind(sep, start + size // 2, end)
                if idx != -1:
                    end = idx + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks


def embed_batch(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    resp = openai_client().embeddings.create(model=config.EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]


def ingest_pdf(pdf_path: str | Path) -> dict:
    """Run the full pipeline: parse → store → embed → extract → flag."""
    path = Path(pdf_path)
    raw_text = extract_text(path)
    if not raw_text:
        raise ValueError(f"No text extracted from {path.name}")

    doc_id = store.insert_document(filename=path.name, doc_type=None, raw_text=raw_text)

    chunks = chunk_text(raw_text)
    if chunks:
        embeddings = embed_batch(chunks)
        ids = [f"{doc_id}:{i}" for i in range(len(chunks))]
        metadatas = [
            {"doc_id": doc_id, "filename": path.name, "chunk_index": i}
            for i in range(len(chunks))
        ]
        chroma_collection().upsert(
            ids=ids, embeddings=embeddings, documents=chunks, metadatas=metadatas
        )

    fields = extract.extract_fields(raw_text)
    fields_dict = fields.model_dump()
    store.upsert_extracted_fields(doc_id, fields_dict)

    flags = risk.evaluate(doc_id, fields_dict)
    store.clear_flags_for_doc(doc_id)
    for flag in flags:
        store.insert_risk_flag(doc_id, flag.flag_type, flag.severity, flag.justification)

    return {
        "doc_id": doc_id,
        "filename": path.name,
        "n_chunks": len(chunks),
        "fields": fields_dict,
        "flags": [f.__dict__ for f in flags],
    }
