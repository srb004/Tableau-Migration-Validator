"""Databricks Model Serving client - PAT-authenticated, dual-stage.

Both stages hit Databricks-served Claude endpoints with the same payload shape
as the original Databricks notebook code:

    POST <endpoint>
    Authorization: Bearer <DATABRICKS_TOKEN>
    Content-Type: application/json
    {
        "messages": [...],
        "max_tokens": ...,
        "temperature": ...
    }

We parse both response shapes that Databricks may return:
- OpenAI-style:  `choices[0].message.content`
- Anthropic-style: `content[].text`
"""

from __future__ import annotations

import json
import logging
from typing import Any

import requests

from backend.config import Settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Routes Stage 1 (multimodal PDF) and Stage 2 (text) calls to Databricks."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {settings.databricks_token}",
            "Content-Type": "application/json",
        })

    # ----- Stage 1: PDF + prompt -> structured extraction -----

    def stage1_extract(
        self,
        *,
        prompt: str,
        source_pdf_b64: str,
        target_pdf_b64: str,
    ) -> str:
        logger.info("Stage 1 -> %s", self.settings.stage1_endpoint)

        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": source_pdf_b64,
                            },
                        },
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": target_pdf_b64,
                            },
                        },
                    ],
                }
            ],
            "max_tokens": self.settings.stage1_max_tokens,
            "temperature": self.settings.stage1_temperature,
        }

        resp = self._session.post(
            self.settings.stage1_endpoint,
            json=payload,
            timeout=self.settings.stage1_timeout_s,
        )
        resp.raise_for_status()
        return self._extract_text(resp.json())

    # ----- Stage 2: text -> executive summary -----

    def stage2_summarize(self, *, prompt: str, stage1_output: str) -> str:
        logger.info("Stage 2 -> %s", self.settings.stage2_endpoint)

        full_content = f"{prompt}\n\n--- TECHNICAL ANALYSIS FROM STAGE 1 ---\n{stage1_output}"
        payload = {
            "messages": [{"role": "user", "content": full_content}],
            "max_tokens": self.settings.stage2_max_tokens,
            "temperature": self.settings.stage2_temperature,
        }

        resp = self._session.post(
            self.settings.stage2_endpoint,
            json=payload,
            timeout=self.settings.stage2_timeout_s,
        )
        resp.raise_for_status()
        return self._extract_text(resp.json())

    # ----- response parsing -----

    @staticmethod
    def _extract_text(result: dict) -> str:
        """Handle both OpenAI-style and Anthropic-style response payloads."""
        # OpenAI-style (Databricks default for most served models)
        if "choices" in result and result["choices"]:
            choice = result["choices"][0]
            msg = choice.get("message", {})
            content = msg.get("content")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                # some models nest text blocks here too
                parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text", ""))
                if parts:
                    return "".join(parts)

        # Anthropic-style
        if "content" in result:
            items = result["content"]
            if isinstance(items, list):
                parts = []
                for block in items:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text", ""))
                if parts:
                    return "".join(parts)
            elif isinstance(items, str):
                return items

        # Fallback: stringify whatever we got, log so the user can adjust
        logger.warning("Unexpected response shape; returning JSON dump")
        return json.dumps(result)
