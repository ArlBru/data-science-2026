"""Is the rate going up or down? A least-squares slope, in percentage points per year.

    b = sum((t - t_mean) * (y - y_mean)) / sum((t - t_mean) ** 2)

with t in years and y in percent.
"""

from __future__ import annotations

from floatcheck.models import RatePoint


def least_squares_slope(ts: list[float], ys: list[float]) -> float:
    """Slope of the best-fit straight line through the points (ts, ys)."""
    if len(ts) != len(ys):
        raise ValueError("ts and ys must have the same length")
    if len(ts) < 2:
        raise ValueError("need at least two points for a slope")
    t_mean = sum(ts) / len(ts)
    y_mean = sum(ys) / len(ys)
    sxx = sum((t - t_mean) ** 2 for t in ts)
    if sxx == 0:
        raise ValueError("all points share one time: the slope is undefined")
    sxy = sum((t - t_mean) * (y - y_mean) for t, y in zip(ts, ys, strict=True))
    return sxy / sxx


def classify_trend(slope_pp_per_year: float, threshold: float = 0.05) -> str:
    """'rising', 'falling' or 'flat' (within +/- threshold percentage points per year)."""
    if slope_pp_per_year > threshold:
        return "rising"
    if slope_pp_per_year < -threshold:
        return "falling"
    return "flat"


def rate_trend(points: list[RatePoint]) -> float | None:
    """Least-squares slope of the rate against time, in pp per year (None if < 2 points)."""
    if len(points) < 2:
        return None
    points = sorted(points, key=lambda p: p.month)
    t0 = points[0].month
    ts = [(p.month - t0).days / 365.25 for p in points]
    return least_squares_slope(ts, [p.rate_pct for p in points])
