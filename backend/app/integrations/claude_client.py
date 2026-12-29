import json
import logging
import time
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


class ClaudeUnavailableError(Exception):
    """Raised when Claude is not configured or cannot return a usable response."""


class ClaudeClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def generate_json(self, prompt: str) -> dict[str, Any]:
        data, _sources = self._generate_json(prompt, web_search=False)
        return data

    def generate_research_json(
        self,
        prompt: str,
    ) -> tuple[dict[str, Any], list[dict[str, str | None]]]:
        return self._generate_json(prompt, web_search=True)

    def _generate_json(
        self,
        prompt: str,
        *,
        web_search: bool,
    ) -> tuple[dict[str, Any], list[dict[str, str | None]]]:
        api_key = self.settings.ANTHROPIC_API_KEY.get_secret_value().strip()
        if not api_key:
            raise ClaudeUnavailableError("Claude is not configured")

        payload = {
            "model": self.settings.ANTHROPIC_MODEL,
            "max_tokens": 2400 if web_search else 1200,
            "messages": [{"role": "user", "content": prompt}],
        }
        if web_search:
            payload["tools"] = [
                {
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": 3,
                }
            ]
        max_attempts = self.settings.ANTHROPIC_MAX_RETRIES + 1
        for attempt in range(max_attempts):
            try:
                response = httpx.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json=payload,
                    timeout=self.settings.ANTHROPIC_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                response_data = response.json()
                text_blocks = [
                    block
                    for block in response_data["content"]
                    if block.get("type") == "text"
                ]
                text = "\n".join(block["text"] for block in text_blocks)
                decoded = json.loads(text)
                if not isinstance(decoded, dict):
                    raise ClaudeUnavailableError("Claude returned an invalid structured response")
                citations = [
                    {
                        "title": citation.get("title") or citation["url"],
                        "url": citation["url"],
                        "cited_text": citation.get("cited_text"),
                    }
                    for block in text_blocks
                    for citation in block.get("citations", [])
                    if isinstance(citation, dict)
                    and citation.get("type") == "web_search_result_location"
                    and isinstance(citation.get("url"), str)
                ]
                return decoded, citations
            except httpx.HTTPStatusError as exc:
                retryable = exc.response.status_code == 429 or exc.response.status_code >= 500
                logger.warning(
                    "Claude request failed",
                    extra={
                        "error_type": type(exc).__name__,
                        "status_code": exc.response.status_code,
                        "attempt": attempt + 1,
                    },
                )
                if not retryable or attempt + 1 >= max_attempts:
                    raise ClaudeUnavailableError("Claude request failed") from exc
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                logger.warning(
                    "Claude request failed",
                    extra={"error_type": type(exc).__name__, "attempt": attempt + 1},
                )
                if attempt + 1 >= max_attempts:
                    raise ClaudeUnavailableError("Claude request failed") from exc
            except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
                logger.warning(
                    "Claude returned an invalid response",
                    extra={"error_type": type(exc).__name__},
                )
                raise ClaudeUnavailableError("Claude returned an invalid response") from exc

            time.sleep(min(2**attempt, 4))

        raise ClaudeUnavailableError("Claude request failed")
