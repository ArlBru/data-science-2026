"""A polite HTTP client for the Environment Agency flood-monitoring API.

Four habits worth keeping for any API you call:
1. a timeout on every request (the default "wait forever" is a bug waiting to happen);
2. retries with backoff for failures that may be temporary (429, 5xx, dropped connections);
3. a clear error for failures that will not fix themselves (404, 400);
4. an injectable transport, so tests never touch the network.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

import httpx

from floodwatch.models import Reading, Station, parse_readings, parse_station

BASE_URL = "https://environment.data.gov.uk/flood-monitoring"
USER_AGENT = "floodwatch/0.1 (Data Science & AI 2026 course; github.com/ArlBru/data-science-2026)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class FloodAPIError(RuntimeError):
    """The API answered, but not with what we asked for (or not at all after retries)."""


class FloodClient:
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
            follow_redirects=True,  # the API docs ask clients to follow redirects
        )

    def __enter__(self) -> FloodClient:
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
                    raise FloodAPIError(
                        f"HTTP {response.status_code} for {response.request.url} "
                        "(check the station id)"
                        if response.status_code == 404
                        else f"HTTP {response.status_code} for {response.request.url}"
                    )
                else:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise FloodAPIError(f"response from {path} was not JSON") from exc
            if attempt < self.max_retries:
                self._sleep(self.backoff * 2**attempt)  # 0.5 s, 1 s, 2 s, ...
        raise FloodAPIError(f"gave up on {path} after {self.max_retries + 1} tries: {last_problem}")

    def station(self, station_id: str) -> Station:
        return parse_station(self.get_json(f"/id/stations/{station_id}"))

    def readings(
        self,
        station_id: str,
        since: datetime,
        parameter: str = "level",
        limit: int = 2000,
    ) -> tuple[list[Reading], int]:
        """Readings strictly after `since` (the API's own `since` filter), oldest first."""
        payload = self.get_json(
            f"/id/stations/{station_id}/readings",
            params={"since": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "_limit": limit},
        )
        return parse_readings(payload, parameter=parameter)
