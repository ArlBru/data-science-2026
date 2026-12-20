"""Turn raw Fiscal Data JSON into small, typed Python objects.

The Fiscal Data API returns every value as a string, including missing ones ("null").
So the boundary matters more than usual: we convert once, here, refuse anything that is
not a real number or a real date, and count what we refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class RatePoint:
    month: date  # the record_date: the last day of the month the average describes
    security: str  # e.g. "Treasury Notes"
    rate_pct: float  # average interest rate, in percent (3.42 means 3.42 %)


def _to_float(text: Any) -> float | None:
    if not isinstance(text, str | int | float) or isinstance(text, bool):
        return None
    try:
        x = float(text)
    except ValueError:  # "null", "", "n/a"...
        return None
    return x if math.isfinite(x) else None


def parse_rates(payload: dict[str, Any], security: str) -> tuple[list[RatePoint], int]:
    """Parse an avg_interest_rates response into points for one security, oldest first.

    Rows for other securities are ignored (not an error). Rows for this security with a
    missing or malformed date or rate are refused and counted in `skipped`.
    """
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise ValueError("Fiscal Data payload has no 'data' list")

    points: list[RatePoint] = []
    skipped = 0
    for row in rows:
        if row.get("security_desc") != security:
            continue
        rate = _to_float(row.get("avg_interest_rate_amt"))
        try:
            month = date.fromisoformat(str(row.get("record_date")))
        except ValueError:
            month = None
        if rate is None or month is None or not 0 <= rate < 100:
            skipped += 1
            continue
        points.append(RatePoint(month=month, security=security, rate_pct=rate))

    points.sort(key=lambda p: p.month)
    return points, skipped
