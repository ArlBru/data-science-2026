"""Optional: ask a live model to extract the record, then check it like any other answer.

Nothing in the tests or the saved notebook calls a real model. To try it yourself:

    export ANTHROPIC_API_KEY=...          # your own key
    uv run python -m crashcourse --live

The request uses the Messages API's structured outputs (`output_config.format` with a JSON
schema), so the model's answer is constrained to the schema's shape. That removes most
*format* errors. It does nothing about *meaning* errors, which is why the answer still goes
through `extract.check_page`: structured output is a seatbelt, not a driving test.
"""

from __future__ import annotations

import os

import httpx

from crashcourse.extract import CollisionReport, extract_json, visible_text

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = os.environ.get("DS26_LLM_MODEL", "claude-sonnet-5-6")

SYSTEM_PROMPT = """You extract one road collision record from a web page's text.
Rules:
- Use only what the page says. If it doesn't say, use null. Never guess a number.
- The date is the date of the collision, not of publication. Pages are British: 04/03 is
  4 March.
- Severity is the worst outcome, including deaths reported in later updates on the page.
- Answer with the JSON object only."""


def response_schema() -> dict:
    """The Pydantic model's JSON schema, as the structured-outputs request expects it."""
    return CollisionReport.model_json_schema()


class LLMExtractor:
    """Turns one page into the model's JSON answer (as text: it is checked, not trusted)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60.0,
        structured: bool = True,
    ):
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("set ANTHROPIC_API_KEY (or pass api_key) to use a live model")
        self.model = model
        self.structured = structured
        self._http = httpx.Client(
            transport=transport,
            timeout=timeout,
            headers={
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
        )

    def request_body(self, html: str) -> dict:
        body = {
            "model": self.model,
            "max_tokens": 1024,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": f"Page text:\n{visible_text(html)}"}],
        }
        if self.structured:
            body["output_config"] = {"format": {"type": "json_schema", "schema": response_schema()}}
        return body

    def extract(self, html: str) -> str:
        response = self._http.post(API_URL, json=self.request_body(html))
        response.raise_for_status()
        payload = response.json()
        if payload.get("stop_reason") not in (None, "end_turn"):
            raise ValueError(f"the model stopped early: {payload.get('stop_reason')}")
        text = "".join(
            b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text"
        )
        if not text:
            raise ValueError("the model returned no text")
        return extract_json(text)
