from __future__ import annotations

import json
from typing import Literal

from dateutil import parser as date_parser
from pydantic import BaseModel, Field, field_validator

from . import config

DocType = Literal[
    "registration",
    "compliance_circular",
    "inspection_report",
    "incident_report",
    "policy_document",
    "other",
]


class ComplianceRecord(BaseModel):
    vessel_name: str | None = None
    reg_number: str | None = None
    issue_date: str | None = Field(default=None, description="ISO format YYYY-MM-DD if present")
    expiry_date: str | None = Field(default=None, description="ISO format YYYY-MM-DD if present")
    doc_type: DocType = "other"
    incident_category: str | None = None
    observations: list[str] = Field(default_factory=list)
    follow_up_actions: list[str] = Field(default_factory=list)
    summary: str | None = None

    @field_validator("issue_date", "expiry_date", mode="before")
    @classmethod
    def _normalize_date(cls, v: object) -> str | None:
        if v is None or v == "" or v == "null":
            return None
        if isinstance(v, str):
            try:
                return date_parser.parse(v, dayfirst=False, fuzzy=True).date().isoformat()
            except (ValueError, OverflowError):
                return None
        return None


SYSTEM_PROMPT = (
    "You are a maritime compliance analyst. Extract structured fields from the document text. "
    "Return STRICT JSON matching the requested schema. Use null when a field is not present. "
    "Do not invent values. Dates must be ISO format YYYY-MM-DD."
)

USER_TEMPLATE = """Extract these fields as JSON:
- vessel_name (string|null): name of the vessel/ship
- reg_number (string|null): registration or reference number
- issue_date (string|null): YYYY-MM-DD
- expiry_date (string|null): YYYY-MM-DD
- doc_type (one of: registration, compliance_circular, inspection_report, incident_report, policy_document, other)
- incident_category (string|null): e.g. collision, pollution, mechanical, fire, detention, none if N/A
- observations (array of short strings): compliance observations or findings
- follow_up_actions (array of short strings): pending or required actions
- summary (string|null): one-sentence summary

DOCUMENT:
\"\"\"
{text}
\"\"\"
"""


def _truncate(text: str, max_chars: int = 16000) -> str:
    return text if len(text) <= max_chars else text[:max_chars]


def extract_fields(raw_text: str) -> ComplianceRecord:
    from .ingest import openai_client  # local import to avoid cycle

    resp = openai_client().chat.completions.create(
        model=config.LLM_MODEL,
        response_format={"type": "json_object"},
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(text=_truncate(raw_text))},
        ],
    )
    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        data = {}
    return ComplianceRecord.model_validate(data)
