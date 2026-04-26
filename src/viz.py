from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dateutil import parser as date_parser

SEVERITY_COLOR = {"high": "#ef4444", "medium": "#f59e0b", "low": "#10b981"}
DOC_TYPE_COLOR = {
    "registration": "#3b82f6",
    "compliance_circular": "#8b5cf6",
    "inspection_report": "#06b6d4",
    "incident_report": "#ef4444",
    "policy_document": "#64748b",
    "other": "#9ca3af",
}

PLOT_BASE = dict(
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e2e8f0", family="Inter, system-ui, -apple-system, sans-serif", size=12),
    margin=dict(l=10, r=10, t=50, b=10),
    xaxis=dict(gridcolor="rgba(148,163,184,0.15)", zerolinecolor="rgba(148,163,184,0.2)"),
    yaxis=dict(gridcolor="rgba(148,163,184,0.15)", zerolinecolor="rgba(148,163,184,0.2)"),
)


def _apply_layout(fig: go.Figure, title: str, **overrides) -> go.Figure:
    layout = dict(PLOT_BASE)
    layout.update(overrides)
    fig.update_layout(**layout)
    fig.update_layout(title=dict(text=title, font=dict(size=15, color="#f1f5f9")))
    return fig


def _empty(title: str) -> go.Figure:
    fig = go.Figure()
    _apply_layout(fig, title)
    fig.add_annotation(
        text="No data yet",
        showarrow=False,
        font=dict(size=14, color="#64748b"),
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
    )
    return fig


def fields_to_df(rows) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(r) for r in rows])


def flags_to_df(rows) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(r) for r in rows])


def docs_by_type_chart(fields_df: pd.DataFrame) -> go.Figure:
    if fields_df.empty or "doc_type" not in fields_df:
        return _empty("Documents by type")
    counts = fields_df["doc_type"].fillna("other").value_counts().reset_index()
    counts.columns = ["doc_type", "count"]
    fig = px.bar(
        counts,
        x="count",
        y="doc_type",
        orientation="h",
        color="doc_type",
        color_discrete_map=DOC_TYPE_COLOR,
        text="count",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    _apply_layout(fig, "Documents by type", showlegend=False)
    fig.update_layout(xaxis_title="", yaxis_title="")
    return fig


def severity_donut(flags_df: pd.DataFrame) -> go.Figure:
    if flags_df.empty:
        return _empty("Flag severity distribution")
    counts = flags_df["severity"].value_counts().reset_index()
    counts.columns = ["severity", "count"]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=counts["severity"],
                values=counts["count"],
                hole=0.62,
                marker=dict(colors=[SEVERITY_COLOR.get(s, "#64748b") for s in counts["severity"]]),
                textinfo="label+percent",
                textfont=dict(color="#f1f5f9", size=12),
            )
        ]
    )
    _apply_layout(fig, "Flag severity distribution", showlegend=False)
    fig.update_layout(
        annotations=[
            dict(
                text=f"<b>{int(counts['count'].sum())}</b><br><span style='font-size:11px;color:#94a3b8'>flags</span>",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=22, color="#f1f5f9"),
            )
        ],
    )
    return fig


def flag_type_chart(flags_df: pd.DataFrame) -> go.Figure:
    if flags_df.empty:
        return _empty("Flags by type")
    g = flags_df.groupby(["flag_type", "severity"]).size().reset_index(name="count")
    fig = px.bar(
        g,
        x="flag_type",
        y="count",
        color="severity",
        color_discrete_map=SEVERITY_COLOR,
        text="count",
        category_orders={"severity": ["high", "medium", "low"]},
    )
    fig.update_traces(textposition="inside", marker_line_width=0)
    _apply_layout(fig, "Flags by type & severity")
    fig.update_layout(barmode="stack", xaxis_title="", yaxis_title="count", legend_title="")
    return fig


def expiry_timeline_chart(fields_df: pd.DataFrame) -> go.Figure:
    if fields_df.empty or "expiry_date" not in fields_df:
        return _empty("Expiry timeline")
    today = date.today()
    rows = []
    for _, r in fields_df.iterrows():
        if not r.get("expiry_date"):
            continue
        try:
            exp = date_parser.parse(r["expiry_date"]).date()
        except (ValueError, OverflowError):
            continue
        delta = (exp - today).days
        sev = "high" if delta < 0 else "medium" if delta <= 30 else "low"
        rows.append(
            {
                "vessel": r.get("vessel_name") or r.get("filename"),
                "expiry_date": exp,
                "severity": sev,
                "filename": r.get("filename"),
                "days_to_expiry": delta,
            }
        )
    if not rows:
        return _empty("Expiry timeline (no expiry dates extracted)")
    df = pd.DataFrame(rows).sort_values("expiry_date")
    fig = px.scatter(
        df,
        x="expiry_date",
        y="vessel",
        color="severity",
        color_discrete_map=SEVERITY_COLOR,
        hover_data=["filename", "days_to_expiry"],
        size_max=18,
    )
    fig.update_traces(marker=dict(size=14, line=dict(width=1, color="rgba(255,255,255,0.4)")))
    fig.add_vline(
        x=today,
        line_dash="dash",
        line_color="#ef4444",
        annotation_text="today",
        annotation_font_color="#ef4444",
    )
    _apply_layout(fig, "Registration expiry timeline")
    fig.update_layout(xaxis_title="", yaxis_title="")
    return fig


def expiry_buckets_chart(fields_df: pd.DataFrame) -> go.Figure:
    if fields_df.empty:
        return _empty("Expiry pipeline")
    today = date.today()
    buckets = {"Expired": 0, "0-30 days": 0, "31-90 days": 0, "91-180 days": 0, "180+ days": 0}
    for _, r in fields_df.iterrows():
        if not r.get("expiry_date"):
            continue
        try:
            exp = date_parser.parse(r["expiry_date"]).date()
        except (ValueError, OverflowError):
            continue
        delta = (exp - today).days
        if delta < 0:
            buckets["Expired"] += 1
        elif delta <= 30:
            buckets["0-30 days"] += 1
        elif delta <= 90:
            buckets["31-90 days"] += 1
        elif delta <= 180:
            buckets["91-180 days"] += 1
        else:
            buckets["180+ days"] += 1
    df = pd.DataFrame({"bucket": list(buckets), "count": list(buckets.values())})
    if df["count"].sum() == 0:
        return _empty("Expiry pipeline (no expiry dates)")
    color_map = {
        "Expired": "#ef4444",
        "0-30 days": "#f59e0b",
        "31-90 days": "#fbbf24",
        "91-180 days": "#84cc16",
        "180+ days": "#10b981",
    }
    fig = px.bar(
        df,
        x="bucket",
        y="count",
        color="bucket",
        color_discrete_map=color_map,
        text="count",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    _apply_layout(fig, "Expiry pipeline", showlegend=False)
    fig.update_layout(xaxis_title="", yaxis_title="")
    return fig


def ingestion_timeline_chart(docs_df: pd.DataFrame) -> go.Figure:
    if docs_df.empty:
        return _empty("Ingestion volume")
    df = docs_df.copy()
    df["day"] = pd.to_datetime(df["ingested_at"], errors="coerce").dt.date
    counts = df.groupby("day").size().reset_index(name="docs")
    if counts.empty:
        return _empty("Ingestion volume")
    fig = px.area(counts, x="day", y="docs")
    fig.update_traces(
        line=dict(color="#8b5cf6", width=2),
        fillcolor="rgba(139,92,246,0.25)",
        mode="lines+markers",
        marker=dict(size=8, color="#8b5cf6"),
    )
    _apply_layout(fig, "Ingestion volume")
    fig.update_layout(xaxis_title="", yaxis_title="docs/day")
    return fig


def incident_categories_chart(fields_df: pd.DataFrame) -> go.Figure:
    if fields_df.empty or "incident_category" not in fields_df:
        return _empty("Incident categories")
    cats = (
        fields_df["incident_category"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.lower()
        .replace({"": None, "none": None, "n/a": None})
        .dropna()
    )
    if cats.empty:
        return _empty("Incident categories (none reported)")
    counts = cats.value_counts().reset_index()
    counts.columns = ["category", "count"]
    fig = px.bar(
        counts,
        x="category",
        y="count",
        color="count",
        color_continuous_scale=["#fbbf24", "#ef4444"],
        text="count",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    _apply_layout(fig, "Incident categories")
    fig.update_layout(coloraxis_showscale=False, xaxis_title="", yaxis_title="")
    return fig


def top_observations_chart(fields_df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    if fields_df.empty:
        return _empty("Top observation keywords")
    stopwords = set(
        """the a an and or of to for in on with by from at as is are was be have has had will shall must should
        this that these those it its their our we you they i be been being do does did not no yes any all
        some such if then than which who what when where why how about into upon under over against
        within without per under upon vessel ship document report""".split()
    )
    bag: Counter[str] = Counter()
    for _, r in fields_df.iterrows():
        try:
            obs = json.loads(r.get("observations_json") or "[]")
        except (TypeError, json.JSONDecodeError):
            obs = []
        for sentence in obs:
            for word in str(sentence).lower().split():
                w = "".join(ch for ch in word if ch.isalpha())
                if len(w) > 3 and w not in stopwords:
                    bag[w] += 1
    if not bag:
        return _empty("Top observation keywords (none extracted)")
    common = bag.most_common(top_n)
    df = pd.DataFrame(common, columns=["term", "count"])
    fig = px.bar(
        df,
        x="count",
        y="term",
        orientation="h",
        color="count",
        color_continuous_scale=["#3b82f6", "#8b5cf6"],
        text="count",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    _apply_layout(fig, f"Top {top_n} observation keywords")
    fig.update_layout(
        coloraxis_showscale=False,
        xaxis_title="",
        yaxis_title="",
        yaxis=dict(
            autorange="reversed",
            gridcolor="rgba(148,163,184,0.15)",
            zerolinecolor="rgba(148,163,184,0.2)",
        ),
    )
    return fig
