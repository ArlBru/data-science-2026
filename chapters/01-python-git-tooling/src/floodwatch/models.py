"""Turn raw API JSON into small, typed Python objects.

The rule of thumb: be strict at the boundary. JSON from the network is a promise, not a
guarantee, so we check it once here and the rest of the code can trust what it gets.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Station:
    station_id: str
    label: str
    river: str | None
    town: str | None
    typical_low: float | None
    typical_high: float | None


@dataclass(frozen=True)
class Reading:
    when: datetime
    value: float
    measure: str


def _number(x: Any) -> float | None:
    """Return x as a finite float, or None if it is not a real number (bools excluded)."""
    if isinstance(x, bool) or not isinstance(x, int | float):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def parse_station(payload: dict[str, Any]) -> Station:
    """Parse the JSON of GET /id/stations/{id}.

    `items` is an object for a single station. The typical range lives in `stageScale`,
    which is only present (and only an object) for some stations, so both are optional.
    """
    items = payload.get("items")
    if isinstance(items, list):  # a list response: take the first station if there is one
        items = items[0] if items else None
    if not isinstance(items, dict):
        raise ValueError("station payload has no 'items' object")

    station_id = items.get("stationReference") or items.get("notation")
    if not station_id:
        raise ValueError("station payload has no stationReference")

    scale = items.get("stageScale")
    scale = scale if isinstance(scale, dict) else {}
    return Station(
        station_id=str(station_id),
        label=str(items.get("label", station_id)),
        river=items.get("riverName"),
        town=items.get("town"),
        typical_low=_number(scale.get("typicalRangeLow")),
        typical_high=_number(scale.get("typicalRangeHigh")),
    )


def parse_readings(payload: dict[str, Any], parameter: str = "level") -> tuple[list[Reading], int]:
    """Parse GET /id/stations/{id}/readings into readings sorted oldest first.

    Keeps only measures for `parameter` (e.g. "level" or "flow"), judged from the measure URI.
    Returns (readings, skipped): `skipped` counts rows we refused because a field was missing
    or the value was not a finite number. Counting them, instead of dropping them silently,
    is what lets you notice when an upstream feed starts to go wrong.
    """
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("readings payload has no 'items' list")

    readings: list[Reading] = []
    skipped = 0
    for row in items:
        measure = str(row.get("measure", ""))
        if f"-{parameter}-" not in measure:
            continue  # a different measure (e.g. flow when we asked for level): not an error
        value = _number(row.get("value"))
        stamp = row.get("dateTime")
        try:
            when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        except ValueError:
            when = None
        if value is None or when is None or when.tzinfo is None:
            skipped += 1
            continue
        readings.append(Reading(when=when, value=value, measure=measure))

    readings.sort(key=lambda r: r.when)
    return readings, skipped
