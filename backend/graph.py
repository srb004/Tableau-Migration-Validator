"""LangGraph workflow for the two-stage validation pipeline.

Pipeline: encode_pdfs -> stage1_extract -> stage2_summarize -> finalize.
Each node writes into a shared GraphState. Errors short-circuit to finalize
via a conditional edge so we always get a persisted result.
"""

from __future__ import annotations

import logging
import time
from typing import Literal

from langgraph.graph import END, StateGraph

from backend.config import Settings
from backend.llm_client import LLMClient
from backend.models import GraphState
from backend.pdf_utils import encode_pdf_to_base64
from backend.prompts import get_stage1_analysis_prompt, get_stage2_summarization_prompt

logger = logging.getLogger(__name__)


def build_graph(settings: Settings, llm: LLMClient | None = None):
    """Compile and return the LangGraph workflow."""
    llm = llm or LLMClient(settings)

    def encode_pdfs(state: GraphState) -> GraphState:
        try:
            logger.info("Node: encode_pdfs")
            source_b64 = encode_pdf_to_base64(state["source_pdf_path"])
            target_b64 = encode_pdf_to_base64(state["target_pdf_path"])
            return {
                **state,
                "source_b64": source_b64,
                "target_b64": target_b64,
                "status": "encoded",
            }
        except Exception as e:
            logger.exception("encode_pdfs failed")
            return {**state, "status": "error", "error": f"encode_pdfs: {e}"}

    def stage1_extract(state: GraphState) -> GraphState:
        try:
            logger.info("Node: stage1_extract")
            prompt = get_stage1_analysis_prompt(
                state["source_tool"],
                state.get("target_tool", "PowerBI"),
            )
            analysis = llm.stage1_extract(
                prompt=prompt,
                source_pdf_b64=state["source_b64"],
                target_pdf_b64=state["target_b64"],
            )
            return {**state, "detailed_analysis": analysis, "status": "stage1_done"}
        except Exception as e:
            logger.exception("stage1_extract failed")
            return {**state, "status": "error", "error": f"stage1: {e}"}

    def stage2_summarize(state: GraphState) -> GraphState:
        try:
            logger.info("Node: stage2_summarize")
            prompt = get_stage2_summarization_prompt()
            summary = llm.stage2_summarize(
                prompt=prompt,
                stage1_output=state["detailed_analysis"],
            )
            return {**state, "executive_summary": summary, "status": "stage2_done"}
        except Exception as e:
            logger.exception("stage2_summarize failed")
            return {**state, "status": "error", "error": f"stage2: {e}"}

    def finalize(state: GraphState) -> GraphState:
        duration_ms = int((time.time() - state.get("started_at", time.time())) * 1000)
        final_status = "failed" if state.get("status") == "error" else "success"
        logger.info("Node: finalize status=%s duration_ms=%s", final_status, duration_ms)
        return {**state, "status": final_status, "duration_ms": duration_ms}

    def route_after(node_name: str):
        def _router(state: GraphState) -> Literal["next", "finalize"]:
            return "finalize" if state.get("status") == "error" else "next"
        _router.__name__ = f"route_after_{node_name}"
        return _router

    g = StateGraph(GraphState)
    g.add_node("encode_pdfs", encode_pdfs)
    g.add_node("stage1_extract", stage1_extract)
    g.add_node("stage2_summarize", stage2_summarize)
    g.add_node("finalize", finalize)

    g.set_entry_point("encode_pdfs")
    g.add_conditional_edges(
        "encode_pdfs",
        route_after("encode_pdfs"),
        {"next": "stage1_extract", "finalize": "finalize"},
    )
    g.add_conditional_edges(
        "stage1_extract",
        route_after("stage1_extract"),
        {"next": "stage2_summarize", "finalize": "finalize"},
    )
    g.add_conditional_edges(
        "stage2_summarize",
        route_after("stage2_summarize"),
        {"next": "finalize", "finalize": "finalize"},
    )
    g.add_edge("finalize", END)

    return g.compile()
