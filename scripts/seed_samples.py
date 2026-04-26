"""Generate a synthetic shipping-registry demo dataset.

Produces ~12 PDFs in data/samples/ covering all five SOW document types and
seeded to trigger every risk-flag category at least once:
- expired (registration past today)
- expiring_soon (within 30 days)
- missing_critical_field (no reg_number)
- repeat_incident (same vessel + collision x3)
- high_risk_keywords (collision, pollution, detention, ...)

Run from project root:
    python scripts/seed_samples.py
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src import config


def write_pdf(filename: str, blocks: list[str]) -> None:
    config.ensure_dirs()
    path = config.SAMPLES_DIR / filename
    doc = SimpleDocTemplate(str(path), pagesize=A4, title=filename)
    styles = getSampleStyleSheet()
    story = []
    for block in blocks:
        story.append(Paragraph(block.replace("\n", "<br/>"), styles["Normal"]))
        story.append(Spacer(1, 8))
    doc.build(story)
    print(f"wrote {path}")


def fmt(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def main() -> None:
    today = date.today()

    write_pdf(
        "registration_isle_aurora.pdf",
        [
            "<b>SHIPPING REGISTRY — VESSEL REGISTRATION CERTIFICATE</b>",
            f"Vessel Name: Isle Aurora",
            f"Registration Number: IOM-2021-00471",
            f"Issue Date: {fmt(today - timedelta(days=365 * 3))}",
            f"Expiry Date: {fmt(today - timedelta(days=14))}",
            "Document Type: Registration",
            "Observations: Certificate has lapsed and must be renewed before further voyages.",
            "Required Follow-up Actions: Submit renewal application; pay annual registry fee.",
        ],
    )

    write_pdf(
        "registration_north_pioneer.pdf",
        [
            "<b>SHIPPING REGISTRY — VESSEL REGISTRATION CERTIFICATE</b>",
            "Vessel Name: North Pioneer",
            "Registration Number: IOM-2022-00118",
            f"Issue Date: {fmt(today - timedelta(days=365 * 2))}",
            f"Expiry Date: {fmt(today + timedelta(days=18))}",
            "Document Type: Registration",
            "Observations: All inspections current. Renewal due within 30 days.",
            "Required Follow-up Actions: File renewal paperwork; schedule annual inspection.",
        ],
    )

    write_pdf(
        "registration_seabreeze.pdf",
        [
            "<b>SHIPPING REGISTRY — VESSEL REGISTRATION CERTIFICATE</b>",
            "Vessel Name: Seabreeze",
            f"Issue Date: {fmt(today - timedelta(days=120))}",
            f"Expiry Date: {fmt(today + timedelta(days=240))}",
            "Document Type: Registration",
            "Observations: Registration form submitted without registration number — pending registry assignment.",
            "Required Follow-up Actions: Issue registration number; mail certificate.",
        ],
    )

    write_pdf(
        "registration_meridian_star.pdf",
        [
            "<b>SHIPPING REGISTRY — VESSEL REGISTRATION CERTIFICATE</b>",
            "Vessel Name: Meridian Star",
            "Registration Number: IOM-2023-00902",
            f"Issue Date: {fmt(today - timedelta(days=400))}",
            f"Expiry Date: {fmt(today + timedelta(days=420))}",
            "Document Type: Registration",
            "Observations: All filings in order.",
            "Required Follow-up Actions: None.",
        ],
    )

    for i, days_ago in enumerate([90, 45, 10], start=1):
        write_pdf(
            f"incident_isle_aurora_{i}.pdf",
            [
                "<b>MARITIME INCIDENT REPORT</b>",
                "Vessel Name: Isle Aurora",
                "Registration Number: IOM-2021-00471",
                f"Incident Date: {fmt(today - timedelta(days=days_ago))}",
                f"Issue Date: {fmt(today - timedelta(days=days_ago - 1))}",
                "Document Type: Incident Report",
                "Incident Category: collision",
                "Observations: Minor collision with pier during docking; hull damage assessed; no injuries reported.",
                "Required Follow-up Actions: Submit hull survey; review docking procedures with crew.",
            ],
        )

    write_pdf(
        "incident_north_pioneer_pollution.pdf",
        [
            "<b>MARITIME INCIDENT REPORT</b>",
            "Vessel Name: North Pioneer",
            "Registration Number: IOM-2022-00118",
            f"Incident Date: {fmt(today - timedelta(days=22))}",
            f"Issue Date: {fmt(today - timedelta(days=21))}",
            "Document Type: Incident Report",
            "Incident Category: pollution",
            "Observations: Minor oil spill during bunkering operation; estimated 40 litres released; pollution containment deployed.",
            "Required Follow-up Actions: File pollution incident with MCA; review bunkering SOP.",
        ],
    )

    write_pdf(
        "inspection_meridian_star.pdf",
        [
            "<b>PORT STATE INSPECTION REPORT</b>",
            "Vessel Name: Meridian Star",
            "Registration Number: IOM-2023-00902",
            f"Inspection Date: {fmt(today - timedelta(days=60))}",
            f"Issue Date: {fmt(today - timedelta(days=59))}",
            "Document Type: Inspection Report",
            "Observations: Detention notice issued for non-compliance with SOLAS chapter II-2 fire safety provisions; two deficiencies recorded.",
            "Required Follow-up Actions: Rectify fire-safety deficiencies; submit re-inspection request within 14 days.",
            "Incident Category: detention",
        ],
    )

    write_pdf(
        "inspection_seabreeze.pdf",
        [
            "<b>PORT STATE INSPECTION REPORT</b>",
            "Vessel Name: Seabreeze",
            f"Inspection Date: {fmt(today - timedelta(days=30))}",
            f"Issue Date: {fmt(today - timedelta(days=29))}",
            "Document Type: Inspection Report",
            "Observations: Routine inspection passed with minor observations on lifejacket inventory.",
            "Required Follow-up Actions: Replenish lifejacket stock by next quarter.",
        ],
    )

    write_pdf(
        "circular_2026_03_safety_management.pdf",
        [
            "<b>COMPLIANCE CIRCULAR 2026/03 — SAFETY MANAGEMENT UPDATES</b>",
            f"Issue Date: {fmt(today - timedelta(days=7))}",
            "Document Type: Compliance Circular",
            "Subject: Updated guidance on ISM Code documentation, mandatory bridge resource management refresher, "
            "and revised reporting timelines for Annex VI emissions.",
            "Observations: All registered operators must update SMS manuals and confirm receipt of this circular.",
            "Required Follow-up Actions: Acknowledge circular within 30 days; update SMS; complete BRM training by Q3.",
        ],
    )

    write_pdf(
        "circular_2026_02_renewal_reminder.pdf",
        [
            "<b>COMPLIANCE CIRCULAR 2026/02 — REGISTRATION RENEWAL REMINDER</b>",
            f"Issue Date: {fmt(today - timedelta(days=21))}",
            "Document Type: Compliance Circular",
            "Subject: Reminder of registration renewal obligations and applicable late fees.",
            "Observations: Operators with certificates expiring in the next 60 days should initiate renewal immediately.",
            "Required Follow-up Actions: File renewal application; pay applicable fees.",
        ],
    )

    write_pdf(
        "policy_anti_pollution.pdf",
        [
            "<b>POLICY DOCUMENT — ANTI-POLLUTION COMPLIANCE FRAMEWORK</b>",
            f"Issue Date: {fmt(today - timedelta(days=180))}",
            "Document Type: Policy Document",
            "Subject: Operator obligations under MARPOL Annex I-VI, reporting thresholds and escalation procedures.",
            "Observations: Defines mandatory training, equipment, and incident reporting workflows.",
            "Required Follow-up Actions: Embed framework in operator manuals.",
        ],
    )


if __name__ == "__main__":
    main()
