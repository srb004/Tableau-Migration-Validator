"""PDF helpers - base64 encoding for the Databricks document blocks."""

from __future__ import annotations

import base64
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def encode_pdf_to_base64(pdf_path: str | Path) -> str:
    """Read a PDF file from disk and return its base64-encoded contents."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        logger.warning("File does not have a .pdf extension: %s", path)

    logger.info("Encoding PDF: %s (%.1f KB)", path.name, path.stat().st_size / 1024)
    with path.open("rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def encode_pdf_bytes(pdf_bytes: bytes) -> str:
    """Encode an in-memory PDF (e.g. from a Streamlit uploader)."""
    return base64.b64encode(pdf_bytes).decode("utf-8")
