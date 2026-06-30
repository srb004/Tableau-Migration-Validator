"""Tableau Server / Online PDF exporter.

Flow:
    parse_tableau_url  ->  authenticate (REST sign-in)
                       ->  find_view (workbook + view -> view_id)
                       ->  download_view_pdf
                       ->  save_pdf_bytes
                       ->  sign_out

Returns an `ExportResult` from base.py. No Spark / no Delta. Retries with
exponential backoff. Auth uses username + password against the Tableau
Server REST API (XML payloads).
"""

from __future__ import annotations

import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional, Tuple

import requests

from backend.exporters.base import (
    ExportResult,
    generate_export_id,
    generate_session_id,
    save_pdf_bytes,
    validate_pdf_bytes,
)

logger = logging.getLogger(__name__)


API_VERSION = "3.24"
NS = {"t": "http://tableau.com/api"}


# --------- URL parsing ---------

def parse_tableau_url(url: str) -> Tuple[str, str]:
    """Pull (workbook, view) out of a Tableau viz URL.

    Accepts both `.../views/<workbook>/<view>` and the older `.../viz/<workbook>/<view>`.
    """
    clean = url.strip().rstrip("/").split("?")[0].split("#")[0]
    for marker in ("/views/", "/viz/"):
        if marker in clean:
            after = clean.split(marker, 1)[1]
            parts = after.split("/")
            return parts[0], parts[1] if len(parts) > 1 else ""
    raise ValueError(f"Could not parse workbook/view from URL: {url}")


# --------- REST helpers ---------

def authenticate(
    server_url: str, username: str, password: str, site_id: str = ""
) -> Optional[dict]:
    """Sign in to Tableau Server. Returns {'token','site_id','site_name'} or None."""
    url = f"{server_url.rstrip('/')}/api/{API_VERSION}/auth/signin"
    payload = f"""
    <tsRequest>
        <credentials name="{username}" password="{password}">
            <site contentUrl="{site_id}" />
        </credentials>
    </tsRequest>
    """
    resp = requests.post(
        url,
        data=payload,
        headers={"Content-Type": "application/xml"},
        timeout=30,
    )
    if not resp.ok:
        logger.error("Tableau sign-in failed: %s %s", resp.status_code, resp.text[:200])
        return None

    root = ET.fromstring(resp.text)
    cred = root.find(".//t:credentials", NS)
    site = root.find(".//t:site", NS)
    if cred is None or site is None:
        return None
    return {
        "token": cred.get("token"),
        "site_id": site.get("id"),
        "site_name": site.get("contentUrl"),
    }


def sign_out(server_url: str, token: str) -> None:
    try:
        requests.post(
            f"{server_url.rstrip('/')}/api/{API_VERSION}/auth/signout",
            headers={"X-Tableau-Auth": token},
            timeout=10,
        )
    except Exception:
        # best-effort
        pass


def find_view(
    server_url: str, site_id: str, token: str, workbook_name: str, view_name: str
) -> Optional[dict]:
    """Look up a view by workbook + view name (case-insensitive fallback)."""
    headers = {"X-Tableau-Auth": token}
    base = f"{server_url.rstrip('/')}/api/{API_VERSION}/sites/{site_id}"

    resp = requests.get(
        f"{base}/workbooks",
        headers=headers,
        params={"filter": f"name:eq:{workbook_name}"},
        timeout=30,
    )
    if not resp.ok:
        return None
    workbooks = ET.fromstring(resp.text).findall(".//t:workbook", NS)
    if not workbooks:
        return None
    wb_id = workbooks[0].get("id")

    resp = requests.get(f"{base}/workbooks/{wb_id}/views", headers=headers, timeout=30)
    if not resp.ok:
        return None
    views = ET.fromstring(resp.text).findall(".//t:view", NS)

    # exact match first, then case-insensitive
    for v in views:
        if v.get("name") == view_name:
            return {"view_id": v.get("id"), "workbook_id": wb_id, "view_name": v.get("name")}
    for v in views:
        if (v.get("name") or "").lower() == view_name.lower():
            return {"view_id": v.get("id"), "workbook_id": wb_id, "view_name": v.get("name")}
    return None


def download_view_pdf(server_url: str, site_id: str, token: str, view_id: str) -> bytes:
    url = f"{server_url.rstrip('/')}/api/{API_VERSION}/sites/{site_id}/views/{view_id}/pdf"
    params = {"vizWidth": 1200, "vizHeight": 900, "maxAge": 1}
    headers = {
        "X-Tableau-Auth": token,
        "Accept": "image/pdf",
        "Content-Type": "application/xml",
    }
    resp = requests.get(url, headers=headers, params=params, timeout=120)
    if resp.status_code == 406:
        # some servers reject the Accept header — retry without it
        resp = requests.get(url, headers={"X-Tableau-Auth": token}, timeout=120)
    resp.raise_for_status()
    return resp.content


# --------- public entry point ---------

def export_from_url(
    url: str,
    server_url: str,
    username: str,
    password: str,
    site_content_url: str = "",
    session_id: Optional[str] = None,
    max_retries: int = 3,
) -> ExportResult:
    """Render a Tableau view to PDF given its URL and Tableau Server creds."""
    start = time.time()
    export_id = generate_export_id()
    timestamp = datetime.now()
    sid = session_id or generate_session_id()

    def _fail(error: str, dashboard_name: str = "tableau") -> ExportResult:
        return ExportResult(
            export_id=export_id,
            session_id=sid,
            source="tableau",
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

    try:
        workbook, view = parse_tableau_url(url)
    except ValueError as e:
        return _fail(str(e))

    if not workbook or not view:
        return _fail(f"Invalid Tableau URL: {url}")

    auth = authenticate(server_url, username, password, site_content_url)
    if not auth:
        return _fail("Tableau authentication failed")

    token = auth["token"]
    site_id = auth["site_id"]

    last_err: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            view_info = find_view(server_url, site_id, token, workbook, view)
            if not view_info:
                raise ValueError(f"View '{view}' not found in workbook '{workbook}'")

            pdf_bytes = download_view_pdf(server_url, site_id, token, view_info["view_id"])
            if not validate_pdf_bytes(pdf_bytes):
                raise ValueError("Downloaded content is not a valid PDF")

            filepath, filename = save_pdf_bytes(
                pdf_bytes, source="tableau", session_id=sid, dashboard_name=view
            )
            size = len(pdf_bytes)

            sign_out(server_url, token)
            return ExportResult(
                export_id=export_id,
                session_id=sid,
                source="tableau",
                dashboard_name=view,
                file_path=str(filepath),
                filename=filename,
                file_size_bytes=size,
                file_size_mb=round(size / (1024 * 1024), 2),
                timestamp=timestamp,
                export_status="success",
                export_duration_ms=int((time.time() - start) * 1000),
                error=None,
                extra={"workbook": workbook, "view_id": view_info["view_id"], "site_id": site_id},
            )
        except Exception as e:
            last_err = e
            logger.warning("Tableau export attempt %d failed: %s", attempt + 1, e)
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    sign_out(server_url, token)
    return _fail(str(last_err) if last_err else "Exhausted retries", dashboard_name=view)
