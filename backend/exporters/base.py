"""Shared utilities for dashboard exporters.

Both Tableau and Power BI exporters return an `ExportResult` so the rest of
the pipeline never needs to branch on which platform produced the PDF.
Direct uploads also go through `save_uploaded_pdf` and return the same shape.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


# Where exporters drop PDF files. Override via EXPORT_PATH env var.
EXPORT_DIR = Path(os.getenv("EXPORT_PATH", "./exports")).resolve()
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


# ----- IDs -----

def generate_session_id() -> str:
    """Human-readable session id: session_<YYYYMMDD_HHMMSS>_<8 hex>."""
    return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"


def generate_export_id() -> str:
    return str(uuid.uuid4())


# ----- Result shape -----

@dataclass
class ExportResult:
    """One PDF export, regardless of source platform.

    `source` is one of: 'tableau', 'powerbi', 'upload'.
    On failure, file_* fields will be None and `error` will be set.
    """

    export_id: str
    session_id: str
    source: str
    dashboard_name: str
    file_path: Optional[str]
    filename: Optional[str]
    file_size_bytes: Optional[int]
    file_size_mb: Optional[float]
    timestamp: datetime
    export_status: str               # 'success' | 'failed'
    export_duration_ms: int
    error: Optional[str] = None
    # Platform-specific bookkeeping (workspace/site ids etc.) — optional
    extra: dict = field(default_factory=dict)

    @property
    def succeeded(self) -> bool:
        return self.export_status == "success"

    def as_dict(self) -> dict:
        d = asdict(self)
        d["timestamp"] = self.timestamp.isoformat()
        return d


# ----- File writing -----

def _safe_name(name: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in "-_" else "_" for c in name).strip("_")
    return cleaned or "dashboard"


def save_pdf_bytes(
    pdf_bytes: bytes,
    *,
    source: str,
    session_id: str,
    dashboard_name: str,
) -> Tuple[Path, str]:
    """Write PDF bytes to EXPORT_DIR with a deterministic name.

    Returns (full path, filename).
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{session_id}_{source}_{_safe_name(dashboard_name)}_{ts}.pdf"
    filepath = EXPORT_DIR / filename
    filepath.write_bytes(pdf_bytes)
    logger.info("Saved PDF: %s (%.1f KB)", filepath, len(pdf_bytes) / 1024)
    return filepath, filename


def validate_pdf_bytes(pdf_bytes: bytes) -> bool:
    """Cheap header check that the bytes look like a real PDF."""
    return len(pdf_bytes) >= 100 and pdf_bytes[:5].startswith(b"%PDF")


# ----- Direct-upload path (shared by both platforms) -----

def save_uploaded_pdf(
    pdf_bytes: bytes,
    *,
    original_filename: str,
    source: str = "upload",
    session_id: Optional[str] = None,
) -> ExportResult:
    """Persist a user-uploaded PDF and return an ExportResult.

    Use this when the user already has a rendered PDF (manual export from
    Power BI Desktop / Tableau / etc.) and does not need REST-based fetching.
    """
    start = time.time()
    sid = session_id or generate_session_id()
    timestamp = datetime.now()
    dashboard_name = Path(original_filename).stem or "uploaded"

    if not validate_pdf_bytes(pdf_bytes):
        return ExportResult(
            export_id=generate_export_id(),
            session_id=sid,
            source=source,
            dashboard_name=dashboard_name,
            file_path=None,
            filename=None,
            file_size_bytes=None,
            file_size_mb=None,
            timestamp=timestamp,
            export_status="failed",
            export_duration_ms=int((time.time() - start) * 1000),
            error="Uploaded file is not a valid PDF",
        )

    filepath, filename = save_pdf_bytes(
        pdf_bytes,
        source=source,
        session_id=sid,
        dashboard_name=dashboard_name,
    )
    size = len(pdf_bytes)
    return ExportResult(
        export_id=generate_export_id(),
        session_id=sid,
        source=source,
        dashboard_name=dashboard_name,
        file_path=str(filepath),
        filename=filename,
        file_size_bytes=size,
        file_size_mb=round(size / (1024 * 1024), 2),
        timestamp=timestamp,
        export_status="success",
        export_duration_ms=int((time.time() - start) * 1000),
        error=None,
    )
