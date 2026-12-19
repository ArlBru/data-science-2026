"""A synthetic, offline stand-in for the flood-monitoring API.

Same URL paths and JSON shape as the real service (as documented in its API reference),
but the station and every number are invented in code. Tests and the notebook use it, so
they run without a network and give the same answer every time.
"""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, timedelta

import httpx

DEMO_STATION = "DEMO01"
DEMO_NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)  # fixed "now" so outputs are stable
ROOT = "http://environment.data.gov.uk/flood-monitoring"
LEVEL_MEASURE = f"{ROOT}/id/measures/{DEMO_STATION}-level-stage-i-15_min-m"
FLOW_MEASURE = f"{ROOT}/id/measures/{DEMO_STATION}-flow--i-15_min-m3_s"
META = {
    "publisher": "Synthetic demo (Data Science & AI 2026), shaped like Environment Agency data",
    "licence": "http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    "version": "0.9",
}


def station_payload() -> dict:
    return {
        "@context": f"{ROOT}/meta/context.jsonld",
        "meta": META,
        "items": {
            "@id": f"{ROOT}/id/stations/{DEMO_STATION}",
            "label": "Millbrook Weir (synthetic)",
            "riverName": "Mill Brook",
            "town": "Millbrook",
            "stationReference": DEMO_STATION,
            "notation": DEMO_STATION,
            "lat": 52.0,
            "long": -1.0,
            "stageScale": {
                "@id": f"{ROOT}/id/stations/{DEMO_STATION}/stageScale",
                "typicalRangeLow": 0.35,
                "typicalRangeHigh": 0.95,
                "highestRecent": {"dateTime": "2024-01-05T06:00:00Z", "value": 1.62},
            },
        },
    }


def level_at(hours_before_now: float, rng: random.Random) -> float:
    """Base flow, a gentle daily wobble, and a storm pulse that peaks ~6 h before 'now'."""
    t = -hours_before_now
    base = 0.55 + 0.04 * math.sin(2 * math.pi * t / 24)
    storm = 0.7 * math.exp(-(((t + 6) / 7) ** 2))  # Gaussian bump centred 6 h ago
    return round(base + storm + rng.gauss(0, 0.008), 3)


def readings_payload(hours: int = 48, seed: int = 7) -> dict:
    """15-minute level readings over `hours`, newest first, plus a few flow rows and one bad row."""
    rng = random.Random(seed)
    items = []
    for k in range(hours * 4):
        when = DEMO_NOW - timedelta(minutes=15 * k)
        items.append(
            {
                "@id": f"{ROOT}/data/readings/{DEMO_STATION}-level/{when:%Y-%m-%dT%H-%M-%SZ}",
                "dateTime": f"{when:%Y-%m-%dT%H:%M:%SZ}",
                "measure": LEVEL_MEASURE,
                "value": level_at(k / 4, rng),
            }
        )
    # a different measure the parser must ignore, and one malformed row it must count
    items.append(
        {"dateTime": f"{DEMO_NOW:%Y-%m-%dT%H:%M:%SZ}", "measure": FLOW_MEASURE, "value": 3.2}
    )
    items.append({"dateTime": "2026-12-18T03:07:00Z", "measure": LEVEL_MEASURE, "value": None})
    return {"@context": f"{ROOT}/meta/context.jsonld", "meta": META, "items": items}


def _handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/flood-monitoring")
    if path == f"/id/stations/{DEMO_STATION}":
        return httpx.Response(200, json=station_payload())
    if path == f"/id/stations/{DEMO_STATION}/readings":
        payload = readings_payload()
        since = request.url.params.get("since")
        if since:
            cut = datetime.fromisoformat(since.replace("Z", "+00:00"))
            payload["items"] = [
                row
                for row in payload["items"]
                if datetime.fromisoformat(row["dateTime"].replace("Z", "+00:00")) > cut
            ]
        return httpx.Response(200, json=payload)
    return httpx.Response(404, json={"error": "not found"})


def demo_transport() -> httpx.MockTransport:
    """An httpx transport that answers like the API for station DEMO01 and 404s otherwise."""
    return httpx.MockTransport(_handler)
