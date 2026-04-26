from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
from dateutil import parser as date_parser

from src import config, qa, store, viz

st.set_page_config(
    page_title="Shipping Registry Compliance Copilot",
    page_icon="anchor",
    layout="wide",
    initial_sidebar_state="expanded",
)

store.init_db()

# ============================================================================
# Theme + custom CSS
# ============================================================================
st.markdown(
    """
    <style>
      .stApp {
        background: radial-gradient(1200px 600px at 0% 0%, #1e293b 0%, #0f172a 50%, #020617 100%);
      }
      [data-testid="stHeader"] {background: transparent;}
      .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px;}
      h1, h2, h3, h4 {color: #f1f5f9 !important; font-family: Inter, system-ui, sans-serif;}
      .hero {
        padding: 28px 32px;
        border-radius: 18px;
        background: linear-gradient(135deg, rgba(59,130,246,0.18) 0%, rgba(139,92,246,0.18) 50%, rgba(236,72,153,0.12) 100%);
        border: 1px solid rgba(148,163,184,0.18);
        margin-bottom: 26px;
        box-shadow: 0 6px 24px rgba(2,6,23,0.4);
      }
      .hero-title {
        font-size: 28px; font-weight: 700; color: #f8fafc; margin: 0;
        letter-spacing: -0.02em;
      }
      .hero-sub {
        color: #94a3b8; margin-top: 6px; font-size: 14px;
      }
      .hero-pill {
        display: inline-block; padding: 4px 10px; border-radius: 999px;
        background: rgba(16,185,129,0.18); color: #34d399; font-size: 11px;
        font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;
        border: 1px solid rgba(16,185,129,0.35);
      }
      .kpi-card {
        background: linear-gradient(180deg, rgba(30,41,59,0.85), rgba(15,23,42,0.85));
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 14px;
        padding: 18px 20px;
        height: 100%;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
      }
      .kpi-card:hover {transform: translateY(-2px); box-shadow: 0 8px 24px rgba(0,0,0,0.35);}
      .kpi-label {
        color: #94a3b8; font-size: 12px; font-weight: 600;
        text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 8px;
      }
      .kpi-value {
        font-size: 32px; font-weight: 700; color: #f1f5f9; line-height: 1;
        letter-spacing: -0.02em;
      }
      .kpi-delta {
        font-size: 12px; margin-top: 8px; color: #94a3b8;
      }
      .kpi-card.danger {border-color: rgba(239,68,68,0.4);}
      .kpi-card.warn {border-color: rgba(245,158,11,0.4);}
      .kpi-card.ok {border-color: rgba(16,185,129,0.4);}
      .kpi-card.info {border-color: rgba(59,130,246,0.4);}
      .kpi-card.danger .kpi-value {color: #fca5a5;}
      .kpi-card.warn .kpi-value {color: #fcd34d;}
      .kpi-card.ok .kpi-value {color: #6ee7b7;}
      .kpi-card.info .kpi-value {color: #93c5fd;}
      .panel {
        background: linear-gradient(180deg, rgba(30,41,59,0.7), rgba(15,23,42,0.7));
        border: 1px solid rgba(148,163,184,0.12);
        border-radius: 14px;
        padding: 18px;
        margin-bottom: 18px;
      }
      .panel h4 {margin: 0 0 12px 0; font-size: 14px; color: #cbd5e1; letter-spacing: 0.02em;}
      .flag-row {
        padding: 10px 12px; margin-bottom: 8px; border-radius: 10px;
        background: rgba(15,23,42,0.6); border-left: 3px solid #64748b;
        font-size: 13px;
      }
      .flag-row.high {border-left-color: #ef4444; background: rgba(239,68,68,0.08);}
      .flag-row.medium {border-left-color: #f59e0b; background: rgba(245,158,11,0.08);}
      .flag-row.low {border-left-color: #10b981; background: rgba(16,185,129,0.08);}
      .flag-meta {color: #94a3b8; font-size: 11px;}
      .stTabs [data-baseweb="tab-list"] {
        gap: 4px; background: rgba(15,23,42,0.5); padding: 6px;
        border-radius: 12px; border: 1px solid rgba(148,163,184,0.12);
      }
      .stTabs [data-baseweb="tab"] {
        background: transparent; color: #94a3b8; border-radius: 8px;
        padding: 8px 18px; font-weight: 500;
      }
      .stTabs [aria-selected="true"] {
        background: rgba(59,130,246,0.18) !important; color: #93c5fd !important;
      }
      [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #020617 100%);
        border-right: 1px solid rgba(148,163,184,0.12);
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def kpi_card(label: str, value, tone: str = "info", delta: str | None = None) -> str:
    delta_html = f"<div class='kpi-delta'>{delta}</div>" if delta else ""
    return (
        f"<div class='kpi-card {tone}'>"
        f"<div class='kpi-label'>{label}</div>"
        f"<div class='kpi-value'>{value}</div>"
        f"{delta_html}"
        f"</div>"
    )


# ============================================================================
# Data load
# ============================================================================
fields_rows = store.all_fields()
flags_rows = store.all_flags()
docs_rows = store.all_documents()
fields_df = viz.fields_to_df(fields_rows)
flags_df = viz.flags_to_df(flags_rows)
docs_df = pd.DataFrame([dict(r) for r in docs_rows]) if docs_rows else pd.DataFrame()

today = date.today()
upcoming = expired = 0
for f in fields_rows:
    if not f["expiry_date"]:
        continue
    try:
        exp = date_parser.parse(f["expiry_date"]).date()
    except (ValueError, OverflowError):
        continue
    if exp < today:
        expired += 1
    elif (exp - today).days <= config.EXPIRY_WINDOW_DAYS:
        upcoming += 1

high_flags = sum(1 for f in flags_rows if f["severity"] == "high")
medium_flags = sum(1 for f in flags_rows if f["severity"] == "medium")
total_obs = sum(len(json.loads(f["observations_json"] or "[]")) for f in fields_rows)
total_actions = sum(len(json.loads(f["actions_json"] or "[]")) for f in fields_rows)

# Coverage: fields that have any non-null content
extracted_total = 0
extracted_filled = 0
for f in fields_rows:
    for key in ("vessel_name", "reg_number", "issue_date", "expiry_date", "doc_type", "incident_category"):
        extracted_total += 1
        if f[key]:
            extracted_filled += 1
coverage = (extracted_filled / extracted_total * 100) if extracted_total else 0

last_ingest = "never"
if docs_rows:
    try:
        last_dt = max(datetime.fromisoformat(d["ingested_at"]) for d in docs_rows)
        delta = datetime.utcnow() - last_dt
        if delta.total_seconds() < 3600:
            last_ingest = f"{int(delta.total_seconds() // 60)}m ago"
        elif delta.total_seconds() < 86400:
            last_ingest = f"{int(delta.total_seconds() // 3600)}h ago"
        else:
            last_ingest = f"{delta.days}d ago"
    except (ValueError, TypeError):
        pass

# ============================================================================
# Hero
# ============================================================================
st.markdown(
    f"""
    <div class='hero'>
      <span class='hero-pill'>● Live</span>
      <h1 class='hero-title' style='margin-top:10px'>Shipping Registry Compliance Copilot</h1>
      <p class='hero-sub'>
        AI-powered document intelligence for maritime registry & compliance — prototype for
        <b style='color:#cbd5e1'>DataReveal AI</b>. Tracking
        <b style='color:#f1f5f9'>{len(docs_rows)}</b> documents,
        <b style='color:#f1f5f9'>{len(flags_rows)}</b> flags, last ingest <b style='color:#f1f5f9'>{last_ingest}</b>.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

if not config.OPENAI_API_KEY:
    st.warning("OPENAI_API_KEY is not set. Add it to `.env` and restart to enable ingestion and Q&A.")

# ============================================================================
# KPI strip
# ============================================================================
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.markdown(kpi_card("Documents", len(docs_rows), tone="info"), unsafe_allow_html=True)
k2.markdown(kpi_card("Records", len(fields_rows), tone="info", delta=f"{coverage:.0f}% field coverage"), unsafe_allow_html=True)
k3.markdown(
    kpi_card("Renewals (30d)", upcoming, tone="warn" if upcoming else "ok"),
    unsafe_allow_html=True,
)
k4.markdown(
    kpi_card("Expired", expired, tone="danger" if expired else "ok"),
    unsafe_allow_html=True,
)
k5.markdown(
    kpi_card("High flags", high_flags, tone="danger" if high_flags else "ok",
             delta=f"{medium_flags} medium" if medium_flags else None),
    unsafe_allow_html=True,
)
k6.markdown(
    kpi_card("Actions tracked", total_actions, tone="info", delta=f"{total_obs} observations"),
    unsafe_allow_html=True,
)

st.write("")

# ============================================================================
# Tabs
# ============================================================================
tab_overview, tab_compliance, tab_corpus, tab_briefing = st.tabs(
    ["📊 Overview", "⚠️ Compliance Risk", "📚 Document Corpus", "🧭 Executive Briefing"]
)

with tab_overview:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.plotly_chart(viz.expiry_timeline_chart(fields_df), use_container_width=True)
    with c2:
        st.plotly_chart(viz.expiry_buckets_chart(fields_df), use_container_width=True)

    c3, c4 = st.columns([2, 3])
    with c3:
        st.plotly_chart(viz.severity_donut(flags_df), use_container_width=True)
    with c4:
        st.plotly_chart(viz.flag_type_chart(flags_df), use_container_width=True)

with tab_compliance:
    st.markdown("#### Highest-priority items")
    if flags_rows:
        sorted_flags = sorted(
            flags_rows,
            key=lambda r: (
                {"high": 0, "medium": 1, "low": 2}.get(r["severity"], 3),
                r["created_at"],
            ),
        )[:12]
        for f in sorted_flags:
            sev = f["severity"]
            st.markdown(
                f"<div class='flag-row {sev}'>"
                f"<b style='color:#f1f5f9'>[{sev.upper()}] {f['flag_type'].replace('_', ' ')}</b><br/>"
                f"<span class='flag-meta'>{f['filename']} · {f['created_at']}</span><br/>"
                f"{f['justification']}"
                f"</div>",
                unsafe_allow_html=True,
            )
    else:
        st.success(
            "No active compliance flags. The risk engine evaluated every ingested document "
            "against the five rules (expired, expiring_soon, missing_critical_field, "
            "repeat_incident, high_risk_keywords) and found nothing to escalate."
        )

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(viz.incident_categories_chart(fields_df), use_container_width=True)
    with c2:
        st.plotly_chart(viz.docs_by_type_chart(fields_df), use_container_width=True)

with tab_corpus:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.plotly_chart(viz.ingestion_timeline_chart(docs_df), use_container_width=True)
    with c2:
        st.plotly_chart(viz.top_observations_chart(fields_df), use_container_width=True)

    st.markdown("#### Records on file")
    if fields_rows:
        rows = []
        for f in fields_rows:
            try:
                actions = json.loads(f["actions_json"] or "[]")
            except (TypeError, json.JSONDecodeError):
                actions = []
            rows.append(
                {
                    "filename": f["filename"],
                    "doc_type": f["doc_type"],
                    "vessel": f["vessel_name"],
                    "reg_number": f["reg_number"],
                    "issue_date": f["issue_date"],
                    "expiry_date": f["expiry_date"],
                    "incident": f["incident_category"],
                    "actions": len(actions),
                    "ingested": f["ingested_at"],
                }
            )
        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True,
            height=320,
        )
    else:
        st.info("No documents on file yet. Upload PDFs from the Upload page.")

with tab_briefing:
    if not docs_rows:
        st.info("Briefing will appear after the first document is ingested.")
    elif not config.OPENAI_API_KEY:
        st.info("Set OPENAI_API_KEY to enable the daily briefing.")
    else:
        cache_key = f"briefing::{date.today().isoformat()}::{len(docs_rows)}::{len(flags_rows)}"
        if cache_key not in st.session_state:
            with st.spinner("Generating executive briefing..."):
                try:
                    st.session_state[cache_key] = qa.daily_executive_summary()
                except Exception as exc:
                    st.session_state[cache_key] = f"Briefing failed: {exc}"
        st.markdown(
            f"<div class='panel'><h4>Daily executive briefing — {date.today().isoformat()}</h4>"
            f"<div style='color:#cbd5e1; line-height:1.6'>{st.session_state[cache_key]}</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("↻ Regenerate"):
            st.session_state.pop(cache_key, None)
            st.rerun()

# ============================================================================
# Sidebar — quick stats
# ============================================================================
with st.sidebar:
    st.markdown("### Snapshot")
    if docs_rows:
        st.markdown(
            f"<div style='color:#cbd5e1; font-size:13px; line-height:1.7'>"
            f"📂 <b>{len(docs_rows)}</b> documents ingested<br/>"
            f"🧠 <b>{extracted_filled}/{extracted_total}</b> fields extracted ({coverage:.0f}%)<br/>"
            f"⏰ <b>{upcoming}</b> renewals in next 30d<br/>"
            f"🚨 <b>{expired}</b> expired records<br/>"
            f"⚠️ <b>{high_flags}</b> high-severity · <b>{medium_flags}</b> medium<br/>"
            f"📝 <b>{total_obs}</b> observations · <b>{total_actions}</b> actions"
            f"</div>",
            unsafe_allow_html=True,
        )
    else:
        st.caption("No data yet. Use the Upload page to ingest PDFs.")

    st.divider()
    st.markdown("### Navigate")
    st.page_link("pages/1_Upload.py", label="📤 Upload documents")
    st.page_link("pages/2_Chat.py", label="💬 Chat with corpus")
    st.page_link("pages/3_Risk_Review.py", label="⚠️ Risk review")
