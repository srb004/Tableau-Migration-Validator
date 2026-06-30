"""Reusable UI components - keeps `app.py` declarative."""

from __future__ import annotations

import html
import re
from typing import Iterable, List

import streamlit as st

from backend.models import ValidationResult


# ---------------- Hero ----------------

def render_hero(source_tool: str = "Tableau", target_tool: str = "PowerBI") -> None:
    st.markdown(
        f"""
        <div class="hero">
            <h1>{html.escape(source_tool)} &rarr; {html.escape(target_tool)} Migration Validator</h1>
            <p>Two-stage visual validation &middot; Databricks Claude Opus + Haiku &middot; Upload PDFs or export directly from your reports</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------- KPI cards ----------------

def _score_class(score: float) -> str:
    if score >= 90: return "score-excellent"
    if score >= 75: return "score-good"
    if score >= 60: return "score-fair"
    return "score-poor"


def _quality_label(score: float) -> str:
    if score >= 90: return "EXCELLENT"
    if score >= 75: return "GOOD"
    if score >= 60: return "FAIR"
    if score >= 40: return "POOR"
    return "CRITICAL"


def render_kpi_strip(
    *,
    overall_score,
    critical_count: int,
    warning_count: int,
    duration_ms: int,
    stage1_model: str,
    stage2_model: str,
) -> None:
    score_txt = f"{overall_score:.0f}%" if overall_score is not None else "-"
    quality = _quality_label(overall_score) if overall_score is not None else "-"
    pill_class = _score_class(overall_score) if overall_score is not None else "score-fair"
    duration_s = duration_ms / 1000

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Overall Score</div>
                <div class="kpi-value">{score_txt}</div>
                <div class="kpi-sub"><span class="score-pill {pill_class}">{quality}</span></div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Critical Issues</div>
                <div class="kpi-value" style="color:#dc2626">{critical_count}</div>
                <div class="kpi-sub">must fix before production</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Warnings</div>
                <div class="kpi-value" style="color:#d97706">{warning_count}</div>
                <div class="kpi-sub">cosmetic / informational</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Run Time</div>
                <div class="kpi-value">{duration_s:.1f}s</div>
                <div class="kpi-sub">{stage1_model} + {stage2_model}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------- Findings (kept for back-compat, currently unused) ----------------

def render_findings(title: str, items: Iterable[str], severity: str) -> None:
    items = [i for i in items if i and i.strip()]
    if not items:
        return
    badge_class = {"critical": "badge-critical", "warning": "badge-warning", "success": "badge-success"}[severity]
    label = {"critical": "CRIT", "warning": "WARN", "success": "OK"}[severity]
    st.markdown(f'<div class="section-card"><p class="section-title">{html.escape(title)}</p>', unsafe_allow_html=True)
    for it in items:
        st.markdown(
            f'<div class="finding {severity}">'
            f'<span class="finding-badge {badge_class}">{label}</span>'
            f'<span>{html.escape(it)}</span></div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


# ---------------- History table ----------------

def render_history(rows: List[ValidationResult]) -> None:
    if not rows:
        st.info("No validation runs yet. Upload a source and target PDF (or use a report URL) to get started.")
        return

    st.markdown(
        '<div class="history-row header">'
        '<div>Source Tool</div><div>Validation ID</div><div>Timestamp</div>'
        '<div>Duration</div><div>Status</div></div>',
        unsafe_allow_html=True,
    )
    for r in rows:
        status = r.validation_status if isinstance(r.validation_status, str) else r.validation_status.value
        status_class = "status-success" if status == "success" else "status-failed"
        st.markdown(
            f'<div class="history-row">'
            f'<div>{html.escape(r.source_tool)}</div>'
            f'<div><code>{r.validation_id[:8]}</code></div>'
            f'<div>{r.timestamp.strftime("%Y-%m-%d %H:%M")}</div>'
            f'<div>{r.duration_ms/1000:.1f}s</div>'
            f'<div class="{status_class}">{status.upper()}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ---------------- Executive-summary parsing ----------------

_SCORE_RE = re.compile(r"Overall Similarity Score[^0-9]*([0-9]{1,3})", re.IGNORECASE)
_CRIT_RE = re.compile(r"Critical Issues Found[^0-9]*([0-9]+)", re.IGNORECASE)
_WARN_RE = re.compile(r"Warnings[^0-9]*([0-9]+)", re.IGNORECASE)


def parse_summary_metrics(summary):
    if not summary:
        return {"overall_score": None, "critical": 0, "warning": 0}
    score = _SCORE_RE.search(summary)
    crit = _CRIT_RE.search(summary)
    warn = _WARN_RE.search(summary)
    return {
        "overall_score": float(score.group(1)) if score else None,
        "critical": int(crit.group(1)) if crit else 0,
        "warning": int(warn.group(1)) if warn else 0,
    }


def extract_section(summary, header: str) -> List[str]:
    if not summary:
        return []
    pattern = rf"#+\s*{re.escape(header)}.*?\n(.*?)(?=\n#+\s|\Z)"
    m = re.search(pattern, summary, re.IGNORECASE | re.DOTALL)
    if not m:
        return []
    block = m.group(1)
    bullets = re.findall(r"^\s*[-*]\s+(.+)$", block, re.MULTILINE)
    return [b.strip() for b in bullets if b.strip() and not b.strip().startswith("[")]
