"""Optional: ask a live LLM to write the SQL, then check it like any other candidate.

Nothing in the tests or the saved notebook calls a real model. To try it yourself:

    export ANTHROPIC_API_KEY=...          # your own key
    uv run python -m fundledger --live

The client speaks the Anthropic Messages API over plain httpx (already a course dependency),
and takes an injectable transport so the tests can fake the server, exactly as in chapter 1.
"""

from __future__ import annotations

import os

import httpx

from fundledger.texttosql import extract_sql

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = os.environ.get("DS26_LLM_MODEL", "claude-sonnet-5-6")

SYSTEM_PROMPT = """You write DuckDB SQL for a hedge fund investor ledger.
Rules:
- Answer with exactly one SELECT statement in a ```sql fenced block, nothing else.
- Use only the tables and columns in the schema. Read the column comments: they say which
  month is which, what the sign of an amount means and which values are per share.
- If the question is ambiguous, pick the reading a fund analyst would mean and add a
  one-line SQL comment saying which reading you chose."""


def build_prompt(question: str, schema_text: str) -> str:
    return f"Schema:\n{schema_text}\nQuestion: {question}"


class LLMSqlWriter:
    """Turns a question plus the schema description into a candidate SQL string."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60.0,
    ):
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("set ANTHROPIC_API_KEY (or pass api_key) to use a live model")
        self.model = model
        self._http = httpx.Client(
            transport=transport,
            timeout=timeout,
            headers={
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
        )

    def write_sql(self, question: str, schema_text: str) -> str:
        response = self._http.post(
            API_URL,
            json={
                "model": self.model,
                "max_tokens": 1024,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": build_prompt(question, schema_text)}],
            },
        )
        response.raise_for_status()
        blocks = response.json().get("content", [])
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        if not text:
            raise ValueError("the model returned no text")
        return extract_sql(text)
