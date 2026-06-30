"""Pydantic models for validation state and results."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, TypedDict

from pydantic import BaseModel


class ValidationStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"


class BITool(str, Enum):
    """Catalogue of BI tools that can appear as source or target."""
    POWERBI = "PowerBI"
    TABLEAU = "Tableau"
    QLIK = "Qlik"
    LOOKER = "Looker"
    AI_BI = "AI/BI"
    OTHER = "Other"


# Back-compat alias - old code imports `SourceTool`
SourceTool = BITool


class ValidationResult(BaseModel):
    """Final, persisted result of one validation run."""

    validation_id: str
    session_id: str
    source_tool: str
    target_tool: str = "PowerBI"
    source_file_path: str
    target_file_path: str
    stage1_model: str
    stage2_model: str
    detailed_analysis: Optional[str] = None
    executive_summary: Optional[str] = None
    validation_status: ValidationStatus
    timestamp: datetime
    duration_ms: int
    error: Optional[str] = None

    class Config:
        use_enum_values = True


class GraphState(TypedDict, total=False):
    """State threaded through the LangGraph workflow."""

    # Inputs
    validation_id: str
    session_id: str
    source_tool: str
    target_tool: str
    source_pdf_path: str
    target_pdf_path: str
    stage1_model: str
    stage2_model: str

    # Intermediates
    source_b64: str
    target_b64: str
    detailed_analysis: str
    executive_summary: str

    # Outputs / errors
    status: str
    error: Optional[str]
    started_at: float
    duration_ms: int
