from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RetrievedChunk:
    text: str
    filename: str
    chunk_index: int
    doc_id: int
    score: float


def retrieve(query: str, k: int = 6) -> list[RetrievedChunk]:
    from .ingest import chroma_collection, embed_batch

    if not query.strip():
        return []
    [embedding] = embed_batch([query])
    results = chroma_collection().query(
        query_embeddings=[embedding],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )
    chunks: list[RetrievedChunk] = []
    docs = (results.get("documents") or [[]])[0]
    metas = (results.get("metadatas") or [[]])[0]
    dists = (results.get("distances") or [[]])[0]
    for text, meta, dist in zip(docs, metas, dists):
        chunks.append(
            RetrievedChunk(
                text=text or "",
                filename=str(meta.get("filename", "")),
                chunk_index=int(meta.get("chunk_index", 0)),
                doc_id=int(meta.get("doc_id", 0)),
                score=float(1.0 - (dist or 0.0)),
            )
        )
    return chunks
