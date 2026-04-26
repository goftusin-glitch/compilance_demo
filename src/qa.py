from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from dateutil import parser as date_parser

from . import config, retrieve, store

SYSTEM_PROMPT = (
    "You are a maritime compliance assistant for a shipping registry. "
    "Answer ONLY using the provided context. If the context is insufficient, say so. "
    "Cite sources inline as [filename:chunk_index]. Be concise and use bullet points "
    "where helpful. Never fabricate vessel names, dates, or registration numbers."
)


@dataclass
class Answer:
    text: str
    sources: list[dict]
    intent: str


_INTENT_PATTERNS = {
    "expiring": re.compile(
        r"\b(?:expir(?:e|ed|es|ing|y)|renewals?|due\s+to\s+renew|expir(?:ation|ies))\b"
    ),
    "actions": re.compile(r"\b(?:pending|action\s+items?|follow[-\s]?up|outstanding)\b"),
    "recurring": re.compile(r"\b(?:recurring|repeat(?:ed|ing)?|trends?|patterns?)\b"),
    "summary": re.compile(r"\b(?:summari[sz]e|summary|tl;dr|overview)\b"),
}


def _intent(query: str) -> str:
    q = query.lower()
    for label in ("expiring", "actions", "recurring", "summary"):
        if _INTENT_PATTERNS[label].search(q):
            return label
    return "general"


def _fmt_expiring() -> str:
    today = date.today()
    rows = []
    for f in store.all_fields():
        if not f["expiry_date"]:
            continue
        try:
            exp = date_parser.parse(f["expiry_date"]).date()
        except (ValueError, OverflowError):
            continue
        delta = (exp - today).days
        if delta <= config.EXPIRY_WINDOW_DAYS:
            status = "EXPIRED" if delta < 0 else f"in {delta}d"
            rows.append(
                f"- {f['vessel_name'] or '(unknown vessel)'} | reg {f['reg_number'] or 'n/a'} | "
                f"expires {f['expiry_date']} ({status}) | source: {f['filename']}"
            )
    if not rows:
        return "No registrations are expired or expiring within 30 days."
    return "Registrations expiring or expired:\n" + "\n".join(rows)


def _fmt_actions(query: str) -> str:
    rows: list[str] = []
    target_vessel: str | None = None
    for f in store.all_fields():
        v = (f["vessel_name"] or "").lower()
        if v and v in query.lower():
            target_vessel = f["vessel_name"]
            break
    for f in store.all_fields():
        if target_vessel and (f["vessel_name"] or "") != target_vessel:
            continue
        try:
            actions = json.loads(f["actions_json"] or "[]")
        except json.JSONDecodeError:
            actions = []
        if not actions:
            continue
        rows.append(
            f"- {f['vessel_name'] or '(unknown)'} ({f['filename']}): "
            + "; ".join(actions)
        )
    if not rows:
        scope = f" for vessel '{target_vessel}'" if target_vessel else ""
        return f"No pending follow-up actions on file{scope}."
    header = f"Pending actions{(' for ' + target_vessel) if target_vessel else ''}:"
    return header + "\n" + "\n".join(rows)


def _fmt_recurring() -> str:
    from collections import Counter

    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], str] = {}
    for f in store.all_fields():
        v = (f["vessel_name"] or "").strip()
        c = (f["incident_category"] or "").strip()
        if v and c and c.lower() not in ("none", "n/a"):
            key = (v, c)
            counts[key] += 1
            examples.setdefault(key, f["filename"])
    rows = [
        f"- {v} | {c} | {n} occurrences (e.g. {examples[(v, c)]})"
        for (v, c), n in counts.most_common()
        if n >= 2
    ]
    if not rows:
        return "No recurring vessel/category incident patterns detected (need ≥2 occurrences)."
    return "Recurring incident patterns:\n" + "\n".join(rows)


def _build_context(query: str, k: int = 6) -> tuple[str, list[dict]]:
    chunks = retrieve.retrieve(query, k=k)
    if not chunks:
        return "", []
    blocks = [
        f"[{c.filename}:{c.chunk_index}]\n{c.text}" for c in chunks
    ]
    sources = [
        {"filename": c.filename, "chunk_index": c.chunk_index, "score": round(c.score, 3)}
        for c in chunks
    ]
    return "\n\n---\n\n".join(blocks), sources


def answer(query: str, history: list[dict] | None = None) -> Answer:
    from .ingest import openai_client

    history = history or []
    intent = _intent(query)

    structured_block = ""
    if intent == "expiring":
        structured_block = _fmt_expiring()
    elif intent == "actions":
        structured_block = _fmt_actions(query)
    elif intent == "recurring":
        structured_block = _fmt_recurring()

    rag_context, sources = _build_context(query)

    user_parts: list[str] = []
    if structured_block:
        user_parts.append(f"Structured database results:\n{structured_block}")
    if rag_context:
        user_parts.append(f"Document excerpts:\n{rag_context}")
    user_parts.append(f"Question: {query}")

    if not structured_block and not rag_context:
        return Answer(
            text="I have no documents indexed yet. Please upload PDFs from the Upload page first.",
            sources=[],
            intent=intent,
        )

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": "\n\n".join(user_parts)})

    resp = openai_client().chat.completions.create(
        model=config.LLM_MODEL,
        temperature=0.1,
        messages=messages,
    )
    return Answer(
        text=resp.choices[0].message.content or "",
        sources=sources,
        intent=intent,
    )


def daily_executive_summary() -> str:
    from .ingest import openai_client

    flags = store.all_flags()
    fields = store.all_fields()
    if not fields:
        return "No documents have been ingested yet."

    flag_lines = [
        f"- [{f['severity']}] {f['flag_type']} on {f['filename']}: {f['justification']}"
        for f in flags[:25]
    ]
    summary_payload = (
        f"Total documents: {len(fields)}\n"
        f"Total flags: {len(flags)}\n\n"
        f"Top flags:\n" + "\n".join(flag_lines)
    )

    resp = openai_client().chat.completions.create(
        model=config.LLM_MODEL,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": "You write 5-bullet executive briefings on shipping compliance posture. "
                "Be terse. Lead with the highest-severity items. No preamble.",
            },
            {"role": "user", "content": summary_payload},
        ],
    )
    return resp.choices[0].message.content or ""
