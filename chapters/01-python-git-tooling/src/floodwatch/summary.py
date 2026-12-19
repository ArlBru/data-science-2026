"""Summarise a run of river-level readings: range, time above normal, and the trend.

The trend is the least-squares slope of level against time:

    slope = sum((t - t_mean) * (y - y_mean)) / sum((t - t_mean) ** 2)

with t in hours, so the slope is in metres per hour.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from floodwatch.models import Reading, Station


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


def classify_trend(slope_m_per_h: float, threshold: float = 0.01) -> str:
    """'rising', 'falling' or 'steady' (within +/- threshold metres per hour)."""
    if slope_m_per_h > threshold:
        return "rising"
    if slope_m_per_h < -threshold:
        return "falling"
    return "steady"


@dataclass(frozen=True)
class LevelSummary:
    station_id: str
    label: str
    river: str | None
    n_readings: int
    n_skipped: int
    first: datetime
    last: datetime
    latest: float
    minimum: float
    maximum: float
    typical_low: float | None
    typical_high: float | None
    share_above_typical: float | None
    trend_window_h: float
    slope_m_per_h: float | None
    trend: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["first"] = self.first.isoformat()
        d["last"] = self.last.isoformat()
        return d


def summarise(
    station: Station,
    readings: list[Reading],
    skipped: int = 0,
    trend_window_h: float = 3.0,
) -> LevelSummary:
    """Summarise readings (any order) for one station."""
    if not readings:
        raise ValueError(f"no usable readings for station {station.station_id}")
    readings = sorted(readings, key=lambda r: r.when)
    values = [r.value for r in readings]
    last = readings[-1]

    share = None
    if station.typical_high is not None:
        share = sum(v > station.typical_high for v in values) / len(values)

    cutoff = last.when - timedelta(hours=trend_window_h)
    window = [r for r in readings if r.when >= cutoff]
    slope = None
    trend = "unknown"
    if len(window) >= 2:
        ts = [(r.when - window[0].when).total_seconds() / 3600 for r in window]
        slope = least_squares_slope(ts, [r.value for r in window])
        trend = classify_trend(slope)

    return LevelSummary(
        station_id=station.station_id,
        label=station.label,
        river=station.river,
        n_readings=len(readings),
        n_skipped=skipped,
        first=readings[0].when,
        last=last.when,
        latest=last.value,
        minimum=min(values),
        maximum=max(values),
        typical_low=station.typical_low,
        typical_high=station.typical_high,
        share_above_typical=share,
        trend_window_h=trend_window_h,
        slope_m_per_h=slope,
        trend=trend,
    )


def format_summary(s: LevelSummary) -> str:
    """A short, human-readable report for the terminal."""
    where = f"{s.label} — {s.river}" if s.river else s.label
    lines = [
        where,
        f"  readings : {s.n_readings} ({s.n_skipped} skipped)  "
        f"{s.first:%Y-%m-%d %H:%M} → {s.last:%Y-%m-%d %H:%M} UTC",
        f"  latest   : {s.latest:.3f} m   (min {s.minimum:.3f}, max {s.maximum:.3f})",
    ]
    if s.typical_low is not None and s.typical_high is not None:
        above = f"{s.share_above_typical:.0%}" if s.share_above_typical is not None else "n/a"
        lines.append(
            f"  typical  : {s.typical_low:.3f}–{s.typical_high:.3f} m   "
            f"time above typical high: {above}"
        )
    if s.slope_m_per_h is None:
        lines.append(f"  trend    : unknown (fewer than 2 readings in last {s.trend_window_h:g} h)")
    else:
        lines.append(
            f"  trend    : {s.trend} ({s.slope_m_per_h:+.3f} m/h over last {s.trend_window_h:g} h)"
        )
    return "\n".join(lines)
