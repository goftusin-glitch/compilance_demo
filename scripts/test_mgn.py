"""End-to-end accuracy test against the bundled MGN 600 and MGN 654 PDFs.

Runs the full pipeline (parse -> embed -> extract -> flag) on each file,
then asks a battery of compliance questions through the QA layer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config, ingest, qa, store


def banner(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def main() -> None:
    store.init_db()

    pdfs = [ROOT / "MGN_600.pdf", ROOT / "MGN_654.pdf"]
    for pdf in pdfs:
        if not pdf.exists():
            print(f"MISSING: {pdf}")
            return

    results: list[dict] = []
    for pdf in pdfs:
        banner(f"INGEST  {pdf.name}")
        result = ingest.ingest_pdf(pdf)
        results.append(result)
        print(f"  doc_id={result['doc_id']}  chunks={result['n_chunks']}")
        print("  --- extracted fields ---")
        print(json.dumps(result["fields"], indent=2, default=str))
        print(f"  --- {len(result['flags'])} risk flag(s) ---")
        for flag in result["flags"]:
            print(f"    [{flag['severity']}] {flag['flag_type']}: {flag['justification']}")

    questions = [
        # Coverage / scope
        "What does MGN 600 apply to?",
        "What is MGN 654 about and who should read it?",
        # Cross-doc
        "What documents has MGN 600 replaced?",
        "Which MGN replaces MGN 543?",
        # Specific content
        "What guidance does MGN 654 give about offshore renewable energy installations and navigational safety?",
        "Summarise the inspection regime described in MGN 600.",
        # Intent-routed paths
        "Which registrations are expiring soon?",
        "What recurring issues appear in recent reports?",
        "What action items are pending?",
    ]

    banner("Q&A BATTERY")
    history: list[dict] = []
    for q in questions:
        print(f"\nQ: {q}")
        try:
            ans = qa.answer(q, history=history)
        except Exception as exc:
            print(f"  ERROR: {exc}")
            continue
        text = ans.text.strip().replace("\n", "\n  ")
        print(f"  intent={ans.intent}")
        print(f"  A: {text}")
        if ans.sources:
            srcs = ", ".join(f"{s['filename']}#{s['chunk_index']}({s['score']})" for s in ans.sources[:5])
            print(f"  sources: {srcs}")
        history.append({"role": "user", "content": q})
        history.append({"role": "assistant", "content": ans.text})

    banner("DASHBOARD STATE")
    print(f"documents:   {len(store.all_documents())}")
    print(f"fields rows: {len(store.all_fields())}")
    print(f"flags:       {len(store.all_flags())}")
    for f in store.all_flags():
        print(f"  - {f['filename']}: [{f['severity']}] {f['flag_type']} -- {f['justification']}")


if __name__ == "__main__":
    main()
