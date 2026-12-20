"""A synthetic, offline stand-in for the Fiscal Data avg_interest_rates endpoint.

Same path, query parameters and JSON shape as the real service (every value a string,
missing values as "null"), but every rate is invented in code. Tests and the notebook use
it, so they run without a network and give the same answer every time.
"""

from __future__ import annotations

import calendar
import random
from datetime import date

import httpx

from floatcheck.client import AVG_RATES

DEMO_LATEST = date(2026, 11, 30)  # fixed "latest month" so outputs are stable
SECURITIES = {  # starting level (%) and drift (pp per month) for each invented series
    "Treasury Bills": (4.10, -0.020),
    "Treasury Notes": (3.05, 0.012),
    "Treasury Bonds": (3.30, 0.006),
}


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def months_back(n: int) -> list[date]:
    """The last n month-ends up to DEMO_LATEST, oldest first."""
    out = []
    y, m = DEMO_LATEST.year, DEMO_LATEST.month
    for _ in range(n):
        out.append(_month_end(y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def rows(n_months: int = 36, seed: int = 11) -> list[dict[str, str]]:
    rng = random.Random(seed)
    out = []
    for i, month in enumerate(months_back(n_months)):
        for k, (security, (start, drift)) in enumerate(SECURITIES.items()):
            rate = start + drift * i + rng.gauss(0, 0.015)
            out.append(
                {
                    "record_date": month.isoformat(),
                    "security_type_desc": "Marketable",
                    "security_desc": security,
                    "avg_interest_rate_amt": f"{rate:.3f}",
                    "src_line_nbr": str(k + 1),
                }
            )
    # one malformed row the parser must refuse and count
    out.append(
        {
            "record_date": months_back(5)[0].isoformat(),
            "security_type_desc": "Marketable",
            "security_desc": "Treasury Notes",
            "avg_interest_rate_amt": "null",
            "src_line_nbr": "99",
        }
    )
    return out


def _parse_filter(text: str) -> list[tuple[str, str, str]]:
    return [tuple(part.split(":", 2)) for part in text.split(",") if part]


def _handler(request: httpx.Request) -> httpx.Response:
    if not request.url.path.endswith(AVG_RATES):
        return httpx.Response(404, json={"error": "Not Found"})
    data = rows()
    for field, op, value in _parse_filter(request.url.params.get("filter", "")):
        if op == "eq":
            data = [r for r in data if r.get(field) == value]
        elif op == "gte":
            data = [r for r in data if r.get(field, "") >= value]
        else:
            return httpx.Response(400, json={"error": f"demo does not support {op}"})
    if request.url.params.get("sort") == "-record_date":
        data = sorted(data, key=lambda r: r["record_date"], reverse=True)
    meta = {"count": len(data), "total-count": len(data), "total-pages": 1}
    return httpx.Response(200, json={"data": data, "meta": meta, "links": {}})


def demo_transport() -> httpx.MockTransport:
    """An httpx transport that answers like the avg_interest_rates endpoint, offline."""
    return httpx.MockTransport(_handler)
