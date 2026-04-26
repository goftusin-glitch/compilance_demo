from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date

from dateutil import parser as date_parser

from . import config, store


@dataclass
class RiskFlag:
    flag_type: str
    severity: str  # "low" | "medium" | "high"
    justification: str


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date_parser.parse(value).date()
    except (ValueError, OverflowError):
        return None


def evaluate(doc_id: int, fields: dict) -> list[RiskFlag]:
    flags: list[RiskFlag] = []
    today = date.today()

    missing = [
        name
        for name in ("vessel_name", "reg_number", "expiry_date")
        if not fields.get(name) and fields.get("doc_type") in (None, "registration", "other")
    ]
    if missing:
        flags.append(
            RiskFlag(
                "missing_critical_field",
                "medium",
                f"Critical field(s) missing from extraction: {', '.join(missing)}",
            )
        )

    expiry = _parse_date(fields.get("expiry_date"))
    if expiry:
        if expiry < today:
            flags.append(
                RiskFlag(
                    "expired",
                    "high",
                    f"expiry_date {expiry.isoformat()} has passed today's date {today.isoformat()}",
                )
            )
        elif (expiry - today).days <= config.EXPIRY_WINDOW_DAYS:
            flags.append(
                RiskFlag(
                    "expiring_soon",
                    "medium",
                    f"expiry_date {expiry.isoformat()} is within {config.EXPIRY_WINDOW_DAYS} days of today {today.isoformat()}",
                )
            )

    haystack = " ".join(
        [
            (fields.get("incident_category") or ""),
            " ".join(fields.get("observations") or []),
            (fields.get("summary") or ""),
        ]
    ).lower()
    hits = sorted({kw for kw in config.HIGH_RISK_KEYWORDS if kw in haystack})
    if hits:
        flags.append(
            RiskFlag(
                "high_risk_keywords",
                "high",
                f"document references high-risk terms: {', '.join(hits)}",
            )
        )

    vessel = fields.get("vessel_name")
    category = fields.get("incident_category")
    if vessel and category and category.lower() not in ("none", "n/a", ""):
        counts: Counter[tuple[str, str]] = Counter()
        for row in store.all_fields():
            v = (row["vessel_name"] or "").strip()
            c = (row["incident_category"] or "").strip()
            if v and c and c.lower() not in ("none", "n/a"):
                counts[(v.lower(), c.lower())] += 1
        if counts[(vessel.lower(), category.lower())] >= 3:
            flags.append(
                RiskFlag(
                    "repeat_incident",
                    "high",
                    f"vessel '{vessel}' has {counts[(vessel.lower(), category.lower())]} '{category}' incidents on record",
                )
            )

    return flags
