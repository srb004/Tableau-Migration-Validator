"""Top-level entry point - orchestrates the LangGraph run and persists results."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime
from typing import Optional

from backend.config import Settings, get_settings
from backend.graph import build_graph
from backend.llm_client import LLMClient
from backend.models import GraphState, ValidationResult, ValidationStatus
from backend.storage import ValidationStore

logger = logging.getLogger(__name__)


def compare_dashboards(
    source_pdf_path: str,
    target_pdf_path: str,
    session_id: Optional[str] = None,
    source_tool: str = "Tableau",
    target_tool: str = "PowerBI",
    settings: Optional[Settings] = None,
    store: Optional[ValidationStore] = None,
    llm: Optional[LLMClient] = None,
) -> ValidationResult:
    """Run the full source-vs-target validation and persist the result.

    Defaults reflect the most common migration we run: Tableau -> Power BI.
    """
    settings = settings or get_settings()
    store = store or ValidationStore(settings.db_path)
    llm = llm or LLMClient(settings)

    validation_id = str(uuid.uuid4())
    session_id = session_id or str(uuid.uuid4())
    started = time.time()

    initial_state: GraphState = {
        "validation_id": validation_id,
        "session_id": session_id,
        "source_tool": source_tool,
        "target_tool": target_tool,
        "source_pdf_path": source_pdf_path,
        "target_pdf_path": target_pdf_path,
        "stage1_model": settings.stage1_model,
        "stage2_model": settings.stage2_model,
        "started_at": started,
        "status": "starting",
    }

    graph = build_graph(settings, llm=llm)

    try:
        final_state = graph.invoke(initial_state)
    except Exception as e:
        logger.exception("Graph execution crashed")
        final_state = {
            **initial_state,
            "status": "failed",
            "error": str(e),
            "duration_ms": int((time.time() - started) * 1000),
        }

    status = (
        ValidationStatus.SUCCESS
        if final_state.get("status") == "success"
        else ValidationStatus.FAILED
    )

    result = ValidationResult(
        validation_id=validation_id,
        session_id=session_id,
        source_tool=source_tool,
        target_tool=target_tool,
        source_file_path=source_pdf_path,
        target_file_path=target_pdf_path,
        stage1_model=settings.stage1_model,
        stage2_model=settings.stage2_model,
        detailed_analysis=final_state.get("detailed_analysis"),
        executive_summary=final_state.get("executive_summary"),
        validation_status=status,
        timestamp=datetime.now(),
        duration_ms=final_state.get(
            "duration_ms", int((time.time() - started) * 1000)
        ),
        error=final_state.get("error"),
    )

    try:
        store.save(result)
    except Exception as e:
        logger.error("Failed to persist result: %s", e)

    return result
