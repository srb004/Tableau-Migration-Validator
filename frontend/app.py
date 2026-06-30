"""Streamlit front-end for the Migration Validator.

Per-side input modes:
  - Upload PDF (most common - user has already exported the dashboard)
  - Export from URL (live render via Tableau / Power BI REST APIs)

Defaults: source = Tableau, target = PowerBI (the standard migration we run).
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from backend.config import get_settings  # noqa: E402
from backend.exporters import save_uploaded_pdf  # noqa: E402
from backend.exporters import powerbi as pbi_exporter  # noqa: E402
from backend.exporters import tableau as tab_exporter  # noqa: E402
from backend.exporters.base import ExportResult  # noqa: E402
from backend.models import BITool  # noqa: E402
from backend.storage import ValidationStore  # noqa: E402
from backend.validator import compare_dashboards  # noqa: E402
from frontend.components import (  # noqa: E402
    extract_section,
    parse_summary_metrics,
    render_findings,
    render_hero,
    render_history,
    render_kpi_strip,
)
from frontend.styles import CSS  # noqa: E402


# ---------------- Page setup ----------------

st.set_page_config(
    page_title="Migration Validator",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(CSS, unsafe_allow_html=True)

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "last_result" not in st.session_state:
    st.session_state.last_result = None

try:
    settings = get_settings()
    settings_ok = True
    settings_err = None
except Exception as e:
    settings = None
    settings_ok = False
    settings_err = str(e)

store = ValidationStore(settings.db_path) if settings_ok else None


# ---------------- Sidebar ----------------

TOOL_OPTIONS = [t.value for t in BITool]

with st.sidebar:
    st.markdown("### Configuration")
    if not settings_ok:
        st.error(settings_err)
    else:
        st.markdown(f"**Stage 1:** `{settings.stage1_model}`")
        st.markdown(f"**Stage 2:** `{settings.stage2_model}`")
        st.caption(f"DB: `{settings.db_path}`")
        st.caption(f"Exports: `{settings.export_path}`")

    st.divider()
    st.markdown("### Platforms")
    source_tool = st.selectbox(
        "Source BI tool",
        options=TOOL_OPTIONS,
        index=TOOL_OPTIONS.index(BITool.TABLEAU.value),
        key="source_tool_select",
    )
    target_tool = st.selectbox(
        "Target BI tool",
        options=TOOL_OPTIONS,
        index=TOOL_OPTIONS.index(BITool.POWERBI.value),
        key="target_tool_select",
    )

    if settings_ok:
        # Show creds expanders for whichever tools support URL export and are
        # currently in play.
        active_tools = {source_tool.lower(), target_tool.lower()}

        if "tableau" in active_tools:
            with st.expander("Tableau credentials (for URL export)", expanded=False):
                tab_server = st.text_input("Server URL",
                    value=settings.tableau_server_url or "")
                tab_user = st.text_input("Username",
                    value=settings.tableau_username or "")
                tab_pass = st.text_input("Password",
                    value=settings.tableau_password or "", type="password")
                tab_site = st.text_input("Site content URL (optional)",
                    value=settings.tableau_site_content_url or "")
                st.session_state["tab_creds"] = (tab_server, tab_user, tab_pass, tab_site)

        if "powerbi" in active_tools:
            with st.expander("Power BI service principal (for URL export)", expanded=False):
                pbi_tenant = st.text_input("Tenant ID",
                    value=settings.powerbi_tenant_id or "")
                pbi_client = st.text_input("Client ID (service principal)",
                    value=settings.powerbi_client_id or "")
                pbi_secret = st.text_input("Client Secret",
                    value=settings.powerbi_client_secret or "", type="password")
                st.session_state["pbi_creds"] = (pbi_tenant, pbi_client, pbi_secret)

    st.divider()
    st.markdown("### Session")
    st.code(st.session_state.session_id[:18] + "...", language=None)
    if st.button("New session", use_container_width=True):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.last_result = None
        st.rerun()


# ---------------- Helpers ----------------

def _run_url_export(tool: str, url: str) -> ExportResult | None:
    """Dispatch to the right exporter based on the per-side tool selection."""
    if tool.lower() == "powerbi":
        tenant, client, secret = st.session_state.get("pbi_creds", ("", "", ""))
        if not (tenant and client and secret):
            st.warning("Power BI service-principal credentials missing - set them in the sidebar.")
            return None
        with st.spinner("Authenticating and exporting from Power BI..."):
            return pbi_exporter.export_from_url(
                url=url,
                tenant_id=tenant,
                client_id=client,
                client_secret=secret,
                session_id=st.session_state.session_id,
            )
    if tool.lower() == "tableau":
        server, user, pwd, site = st.session_state.get("tab_creds", ("", "", "", ""))
        if not (server and user and pwd):
            st.warning("Tableau credentials missing - set them in the sidebar.")
            return None
        with st.spinner("Authenticating and exporting from Tableau..."):
            return tab_exporter.export_from_url(
                url=url,
                server_url=server,
                username=user,
                password=pwd,
                site_content_url=site,
                session_id=st.session_state.session_id,
            )
    st.warning(f"URL-based export is not supported for {tool}. Please upload a PDF.")
    return None


def _input_pane(label: str, key_prefix: str, tool: str) -> ExportResult | None:
    """Render an Upload-vs-URL pane and return an ExportResult or None.

    `tool` is the BI platform this side represents (drives which exporter we use).
    """
    st.markdown(
        f'<div class="source-pane"><h4>{label} &middot; {tool}</h4>',
        unsafe_allow_html=True,
    )

    mode = st.radio(
        "Input mode",
        options=["Upload PDF", "Export from URL"],
        key=f"{key_prefix}_mode",
        horizontal=True,
        label_visibility="collapsed",
    )

    result: ExportResult | None = None

    if mode == "Upload PDF":
        uploaded = st.file_uploader(
            "PDF file",
            type=["pdf"],
            key=f"{key_prefix}_upload",
            label_visibility="collapsed",
        )
        if uploaded is not None:
            result = save_uploaded_pdf(
                uploaded.getvalue(),
                original_filename=uploaded.name,
                session_id=st.session_state.session_id,
            )
            if result.succeeded:
                st.caption(f"Uploaded: `{result.filename}` ({result.file_size_mb} MB)")
            else:
                st.error(result.error)
    else:
        url = st.text_input("Report URL", key=f"{key_prefix}_url", placeholder="https://...")
        if url and st.button(f"Fetch from {tool}", key=f"{key_prefix}_fetch"):
            result = _run_url_export(tool, url)
            if result is not None:
                st.session_state[f"{key_prefix}_exported"] = result

        # Surface a previously fetched result so it survives reruns
        if result is None and f"{key_prefix}_exported" in st.session_state:
            cached = st.session_state[f"{key_prefix}_exported"]
            if cached and cached.succeeded:
                st.caption(f"Exported: `{cached.filename}` ({cached.file_size_mb} MB)")
                result = cached
            elif cached:
                st.error(cached.error)

    st.markdown("</div>", unsafe_allow_html=True)
    return result


# ---------------- Main tabs ----------------

render_hero(source_tool, target_tool)
tab_run, tab_results, tab_history = st.tabs(["Run Validation", "Latest Results", "History"])


# ---- Run tab ----
with tab_run:
    col_a, col_b = st.columns(2)
    with col_a:
        src_result = _input_pane("Source dashboard", "src", source_tool)
    with col_b:
        tgt_result = _input_pane("Target dashboard", "tgt", target_tool)

    ready = (
        settings_ok
        and src_result is not None and src_result.succeeded
        and tgt_result is not None and tgt_result.succeeded
    )

    st.markdown("&nbsp;")
    if st.button("Run validation pipeline", disabled=not ready, use_container_width=True):
        progress = st.progress(0, text="Encoding PDFs...")
        status = st.empty()
        try:
            progress.progress(25, text=f"Stage 1: Claude Opus is reading both dashboards in detail...")
            status.info("Opus is doing the careful work - mapping every chart, KPI, filter, and value side by side. Sit tight, the precision pays off.")
            result = compare_dashboards(
                source_pdf_path=src_result.file_path,
                target_pdf_path=tgt_result.file_path,
                session_id=st.session_state.session_id,
                source_tool=source_tool,
                target_tool=target_tool,
                settings=settings,
                store=store,
            )
            progress.progress(100, text="Done")
            status.empty()
            st.session_state.last_result = result

            status_val = result.validation_status if isinstance(result.validation_status, str) else result.validation_status.value
            if status_val == "success":
                st.success("Validation completed. See **Latest Results** tab.")
            else:
                st.error(f"Validation failed: {result.error}")
        except Exception as e:
            progress.empty()
            status.empty()
            st.exception(e)


# ---- Results tab ----
with tab_results:
    result = st.session_state.last_result
    if result is None:
        st.info("Run a validation to see results here.")
    else:
        metrics = parse_summary_metrics(result.executive_summary)
        render_kpi_strip(
            overall_score=metrics["overall_score"],
            critical_count=metrics["critical"],
            warning_count=metrics["warning"],
            duration_ms=result.duration_ms,
            stage1_model=result.stage1_model,
            stage2_model=result.stage2_model,
        )

        status_val = result.validation_status if isinstance(result.validation_status, str) else result.validation_status.value
        if status_val != "success":
            st.error(f"Run failed: {result.error}")
        else:
            dl_col, _ = st.columns([1, 4])
            with dl_col:
                st.download_button(
                    "Download report (.md)",
                    data=result.executive_summary or "",
                    file_name=f"migration_report_{result.validation_id[:8]}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            view_summary, view_detail = st.tabs(["Executive Summary", "Detailed Analysis (Stage 1)"])
            with view_summary:
                st.markdown(result.executive_summary or "_(empty)_")
            with view_detail:
                st.markdown(result.detailed_analysis or "_(empty)_")


# ---- History tab ----
with tab_history:
    if not settings_ok:
        st.warning("Settings not configured.")
    else:
        rows = store.list_recent(50)
        render_history(rows)
