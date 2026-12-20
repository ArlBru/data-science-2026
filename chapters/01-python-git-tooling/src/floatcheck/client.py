"""A polite HTTP client for the US Treasury's Fiscal Data API.

Four habits worth keeping for any API you call:
1. a timeout on every request (the default "wait forever" is a bug waiting to happen);
2. retries with backoff for failures that may be temporary (429, 5xx, dropped connections);
3. a clear error for failures that will not fix themselves (400, 404);
4. an injectable transport, so tests never touch the network.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from floatcheck.models import RatePoint, parse_rates

BASE_URL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
AVG_RATES = "/v2/accounting/od/avg_interest_rates"
USER_AGENT = "floatcheck/0.1 (Data Science & AI 2026 course; github.com/ArlBru/data-science-2026)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class FiscalDataError(RuntimeError):
    """The API answered, but not with what we asked for (or not at all after retries)."""


class FiscalDataClient:
    def __init__(
        self,
        base_url: str = BASE_URL,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_retries = max_retries
        self.backoff = backoff
        self._sleep = sleep
        self._http = httpx.Client(
            base_url=base_url,
            transport=transport,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )

    def __enter__(self) -> FiscalDataClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET a path and return its JSON, retrying temporary failures with backoff."""
        last_problem = ""
        for attempt in range(self.max_retries + 1):
            try:
                response = self._http.get(path, params=params)
            except httpx.TransportError as exc:  # DNS, refused connection, timeout...
                last_problem = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code in RETRY_STATUS:
                    last_problem = f"HTTP {response.status_code}"
                elif response.is_error:
                    raise FiscalDataError(
                        f"HTTP {response.status_code} for {response.request.url} "
                        "(check the security name and dates)"
                    )
                else:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise FiscalDataError(f"response from {path} was not JSON") from exc
            if attempt < self.max_retries:
                self._sleep(self.backoff * 2**attempt)  # 0.5 s, 1 s, 2 s, ...
        raise FiscalDataError(
            f"gave up on {path} after {self.max_retries + 1} tries: {last_problem}"
        )

    def average_rates(self, security: str, since: date) -> tuple[list[RatePoint], int]:
        """Monthly average interest rates for one security from `since` on, oldest first."""
        payload = self.get_json(
            AVG_RATES,
            params={
                "fields": "record_date,security_desc,avg_interest_rate_amt",
                "filter": f"security_desc:eq:{security},record_date:gte:{since.isoformat()}",
                "sort": "-record_date",
                "page[size]": 1000,
            },
        )
        points, skipped = parse_rates(payload, security)
        if not points:
            raise FiscalDataError(
                f"no usable rates for {security!r} since {since} "
                "(names are case-sensitive, e.g. 'Treasury Notes')"
            )
        return points, skipped
