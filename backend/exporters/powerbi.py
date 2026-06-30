"""Power BI exporter via service principal (Azure AD).

Auth path:
    MSAL ConfidentialClientApplication (tenant_id + client_id + client_secret)
    -> client-credentials token for https://analysis.windows.net/powerbi/api/.default

Export path:
    GET  /reports/{id}/pages           # list visible pages
    POST /reports/{id}/ExportTo        # kick off export job
    GET  /reports/{id}/exports/{job}   # poll until Succeeded
    GET  resourceLocation              # download the file bytes

Returns an `ExportResult`. No Spark / no Delta logging.

NOTE: For service principals to call this API, the Power BI tenant admin
must enable "Allow service principals to use Power BI APIs" and the SP
must be a Member of the workspace.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Optional

import msal
import requests

from backend.exporters.base import (
    ExportResult,
    generate_export_id,
    generate_session_id,
    save_pdf_bytes,
    validate_pdf_bytes,
)

logger = logging.getLogger(__name__)


# --------- URL parsing ---------

def parse_powerbi_url(url: str) -> dict:
    """Pull workspace_id + report_id (and dashboard_id) out of a Power BI URL."""
    parts = url.rstrip("/").split("/")
    out = {"workspace_id": None, "report_id": None, "dashboard_id": None}
    for i, part in enumerate(parts):
        if part == "groups" and i + 1 < len(parts):
            out["workspace_id"] = parts[i + 1].split("?")[0]
        if part == "reports" and i + 1 < len(parts):
            out["report_id"] = parts[i + 1].split("?")[0]
        if part == "dashboards" and i + 1 < len(parts):
            out["dashboard_id"] = parts[i + 1].split("?")[0]
    return out


# --------- Auth (service principal) ---------

def authenticate_powerbi(tenant_id: str, client_id: str, client_secret: str) -> Optional[str]:
    """Acquire an access token for the Power BI REST API via client credentials."""
    try:
        authority = f"https://login.microsoftonline.com/{tenant_id}"
        app = msal.ConfidentialClientApplication(
            client_id=client_id,
            authority=authority,
            client_credential=client_secret,
        )
        result = app.acquire_token_for_client(
            scopes=["https://analysis.windows.net/powerbi/api/.default"]
        )
        if "access_token" not in result:
            logger.error("Power BI auth failed: %s", result.get("error_description"))
            return None
        return result["access_token"]
    except Exception as e:
        logger.exception("Power BI auth error: %s", e)
        return None


# --------- REST helpers ---------

def get_report_details(token: str, workspace_id: str, report_id: str) -> Optional[dict]:
    try:
        resp = requests.get(
            f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}/reports/{report_id}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning("Could not fetch report details: %s", e)
        return None


def _list_visible_pages(token: str, workspace_id: str, report_id: str) -> list[dict]:
    resp = requests.get(
        f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}/reports/{report_id}/pages",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    resp.raise_for_status()
    pages = resp.json().get("value", [])
    # visibility: 0 = visible, 1 = hidden; absent = treat as visible
    return [
        {"pageName": p["name"]}
        for p in pages
        if p.get("visibility") in (0, None)
    ]


def _kick_off_export(token: str, workspace_id: str, report_id: str, export_format: str) -> str:
    visible_pages = _list_visible_pages(token, workspace_id, report_id)
    payload = {
        "format": export_format,
        "powerBIReportConfiguration": {
            "settings": {"includeHiddenPages": False},
            "reportConfiguration": {"pages": visible_pages},
        },
    }
    resp = requests.post(
        f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}/reports/{report_id}/ExportTo",
        json=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def _poll_until_done(
    token: str,
    workspace_id: str,
    report_id: str,
    job_id: str,
    poll_interval: int = 5,
    max_wait_s: int = 600,
) -> str:
    """Block until export job hits Succeeded; return resourceLocation."""
    status_url = (
        f"https://api.powerbi.com/v1.0/myorg/groups/{workspace_id}"
        f"/reports/{report_id}/exports/{job_id}"
    )
    started = time.time()
    while True:
        resp = requests.get(
            status_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        status = data.get("status")
        logger.info("Power BI export status: %s", status)
        if status == "Succeeded":
            return data["resourceLocation"]
        if status == "Failed":
            msg = (data.get("error") or {}).get("message", "unknown error")
            raise RuntimeError(f"Power BI export failed: {msg}")
        if time.time() - started > max_wait_s:
            raise TimeoutError(f"Power BI export timed out after {max_wait_s}s")
        time.sleep(poll_interval)


# --------- public entry point ---------

def export_from_url(
    url: str,
    tenant_id: str,
    client_id: str,
    client_secret: str,
    session_id: Optional[str] = None,
    export_format: str = "PDF",
    max_retries: int = 3,
) -> ExportResult:
    """Render a Power BI report to PDF given its URL and service-principal creds."""
    start = time.time()
    export_id = generate_export_id()
    timestamp = datetime.now()
    sid = session_id or generate_session_id()

    def _fail(error: str, dashboard_name: str = "powerbi") -> ExportResult:
        return ExportResult(
            export_id=export_id,
            session_id=sid,
            source="powerbi",
            dashboard_name=dashboard_name,
            file_path=None,
            filename=None,
            file_size_bytes=None,
            file_size_mb=None,
            timestamp=timestamp,
            export_status="failed",
            export_duration_ms=int((time.time() - start) * 1000),
            error=error,
        )

    parsed = parse_powerbi_url(url)
    workspace_id = parsed["workspace_id"]
    report_id = parsed["report_id"]
    if not workspace_id or not report_id:
        return _fail(f"Could not extract workspace/report from URL: {url}")

    token = authenticate_powerbi(tenant_id, client_id, client_secret)
    if not token:
        return _fail("Power BI service-principal authentication failed")

    details = get_report_details(token, workspace_id, report_id)
    dashboard_name = (details or {}).get("name") or report_id

    last_err: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            job_id = _kick_off_export(token, workspace_id, report_id, export_format)
            file_url = _poll_until_done(token, workspace_id, report_id, job_id)

            file_resp = requests.get(
                file_url,
                headers={"Authorization": f"Bearer {token}"},
                timeout=300,
            )
            file_resp.raise_for_status()
            file_bytes = file_resp.content

            if not validate_pdf_bytes(file_bytes):
                raise ValueError("Downloaded content is not a valid PDF")

            filepath, filename = save_pdf_bytes(
                file_bytes,
                source="powerbi",
                session_id=sid,
                dashboard_name=dashboard_name,
            )
            size = len(file_bytes)
            return ExportResult(
                export_id=export_id,
                session_id=sid,
                source="powerbi",
                dashboard_name=dashboard_name,
                file_path=str(filepath),
                filename=filename,
                file_size_bytes=size,
                file_size_mb=round(size / (1024 * 1024), 2),
                timestamp=timestamp,
                export_status="success",
                export_duration_ms=int((time.time() - start) * 1000),
                error=None,
                extra={
                    "workspace_id": workspace_id,
                    "report_id": report_id,
                    "export_format": export_format,
                },
            )
        except Exception as e:
            last_err = e
            logger.warning("Power BI export attempt %d failed: %s", attempt + 1, e)
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    return _fail(str(last_err) if last_err else "Exhausted retries",
                 dashboard_name=dashboard_name)
