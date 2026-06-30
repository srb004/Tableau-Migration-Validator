"""Centralized configuration loaded from environment variables.

Auth model: Databricks Model Serving with a Personal Access Token (PAT).
The PAT is sent as `Authorization: Bearer <token>` to each stage's
serving endpoint URL.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable configuration container."""

    # --- Databricks auth + endpoints ---
    databricks_token: str
    stage1_endpoint: str
    stage2_endpoint: str

    # Display-only model labels (logged on each result row).
    stage1_model: str
    stage2_model: str

    # Generation knobs
    stage1_max_tokens: int = 8000
    stage1_temperature: float = 0.1
    stage2_max_tokens: int = 6000
    stage2_temperature: float = 0.3

    # HTTP
    stage1_timeout_s: int = 180
    stage2_timeout_s: int = 120

    # Local persistence
    db_path: Path = Path("./validation_history.db")
    export_path: Path = Path("./exports")

    # Logging
    log_level: str = "INFO"

    # --- Optional pre-filled BI tool credentials ---
    tableau_server_url: Optional[str] = None
    tableau_username: Optional[str] = None
    tableau_password: Optional[str] = None
    tableau_site_content_url: Optional[str] = None

    powerbi_tenant_id: Optional[str] = None
    powerbi_client_id: Optional[str] = None
    powerbi_client_secret: Optional[str] = None

    @classmethod
    def load(cls) -> "Settings":
        token = os.getenv("DATABRICKS_TOKEN", "").strip()
        s1 = os.getenv("STAGE1_ENDPOINT", "").strip()
        s2 = os.getenv("STAGE2_ENDPOINT", "").strip()

        missing = [
            name for name, val in [
                ("DATABRICKS_TOKEN", token),
                ("STAGE1_ENDPOINT", s1),
                ("STAGE2_ENDPOINT", s2),
            ] if not val
        ]
        if missing:
            raise RuntimeError(
                "Missing required env vars: "
                + ", ".join(missing)
                + ". Copy .env.example to .env and fill them in."
            )

        return cls(
            databricks_token=token,
            stage1_endpoint=s1,
            stage2_endpoint=s2,
            stage1_model=os.getenv("STAGE1_MODEL", "Claude Opus"),
            stage2_model=os.getenv("STAGE2_MODEL", "Claude Haiku"),
            db_path=Path(os.getenv("VALIDATION_DB_PATH", "./validation_history.db")),
            export_path=Path(os.getenv("EXPORT_PATH", "./exports")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            tableau_server_url=os.getenv("TABLEAU_SERVER_URL") or None,
            tableau_username=os.getenv("TABLEAU_USERNAME") or None,
            tableau_password=os.getenv("TABLEAU_PASSWORD") or None,
            tableau_site_content_url=os.getenv("TABLEAU_SITE_CONTENT_URL") or None,
            powerbi_tenant_id=os.getenv("POWERBI_TENANT_ID") or None,
            powerbi_client_id=os.getenv("POWERBI_CLIENT_ID") or None,
            powerbi_client_secret=os.getenv("POWERBI_CLIENT_SECRET") or None,
        )


def get_settings() -> Settings:
    """Get cached settings."""
    if not hasattr(get_settings, "_cached"):
        get_settings._cached = Settings.load()  # type: ignore[attr-defined]
    return get_settings._cached  # type: ignore[attr-defined]


def reset_settings_cache() -> None:
    """Forget cached settings (useful after editing .env in dev)."""
    if hasattr(get_settings, "_cached"):
        delattr(get_settings, "_cached")
