"""A synthetic year of road collisions, written in the DfT's published CSV format.

Every number here is invented. The file has the same columns, codes and quirks as the real
open data (dates as dd/mm/yyyy text, times as HH:MM, -1 for "missing"), so the cleaning code
you write against it also runs on the real download. Some mess is added on purpose, and
`MESS` says how much: missing coordinates, missing times, unknown speed limits and a few
repeated rows, as happens when two extracts are stacked.

The severity model is a simple logistic curve with effects you can find in the EDA: higher
speed limits, rural roads and unlit darkness make a collision more likely to kill or seriously
injure someone. It is a teaching model, not an estimate of the real effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from crashcourse.codes import RAW_COLUMNS

# Approximate city-centre coordinates (public facts), used only to cluster the fake collisions.
CITIES = {
    "London": (51.5074, -0.1278),
    "Birmingham": (52.4862, -1.8904),
    "Manchester": (53.4808, -2.2426),
    "Leeds": (53.8008, -1.5491),
    "Glasgow": (55.8642, -4.2518),
    "Bristol": (51.4545, -2.5879),
    "Cardiff": (51.4816, -3.1791),
    "Newcastle": (54.9783, -1.6178),
}
CITY_WEIGHTS = np.array([0.34, 0.14, 0.13, 0.11, 0.09, 0.07, 0.06, 0.06])


@dataclass(frozen=True)
class Mess:
    """Share of rows that get each kind of damage."""

    missing_coords: float = 0.012
    missing_time: float = 0.004
    unknown_speed: float = 0.006
    missing_light: float = 0.01
    repeated_rows: float = 0.003


MESS = Mess()


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def _choice(rng: np.random.Generator, values, p, size: int) -> np.ndarray:
    return rng.choice(np.asarray(values), size=size, p=np.asarray(p) / np.sum(p))


def synthetic_collisions(n: int = 50_000, seed: int = 2026, year: int = 2025) -> pl.DataFrame:
    """Return `n` distinct collisions (plus a few repeated rows) as raw, all-text-like columns.

    The frame has exactly the columns of `codes.RAW_COLUMNS`; `date` and `time` are strings
    and coordinates are nullable floats, as `pl.read_csv` would see the published file.
    """
    rng = np.random.default_rng(seed)

    # --- when: busier in the dark months; weekdays peak at the school run and the drive home,
    #     weekends have a late morning to early evening plateau and busier nights
    days_in_year = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    day_idx = np.arange(days_in_year)
    day_weight = 1.0 + 0.12 * np.cos(2 * np.pi * (day_idx - 335) / days_in_year)
    days = _choice(rng, day_idx, day_weight, n)
    dates = [date(year, 1, 1) + timedelta(days=int(d)) for d in days]
    hour_weight = np.array(
        [
            2,
            1.5,
            1.2,
            1,
            1,
            1.5,
            3,
            6,
            8.5,
            6,
            5.5,
            6,
            6.5,
            6.5,
            7,
            8.5,
            10,
            10,
            8,
            6,
            5,
            4,
            3.5,
            2.5,
        ]
    )
    weekend_weight = np.array(
        [
            4,
            3.5,
            3,
            2,
            1.5,
            1.2,
            1.5,
            2.5,
            3.5,
            5,
            6.5,
            7.5,
            8,
            8,
            8,
            7.5,
            7,
            6.5,
            6,
            5,
            4.5,
            4,
            4,
            3.5,
        ]
    )
    weekend = np.array([d.isoweekday() >= 6 for d in dates])
    hours = np.where(
        weekend,
        _choice(rng, np.arange(24), weekend_weight, n),
        _choice(rng, np.arange(24), hour_weight, n),
    )
    minutes = rng.integers(0, 60, n)
    months = np.array([d.month for d in dates])

    # --- where: around eight cities, urban close in, rural further out
    city = _choice(rng, np.arange(len(CITIES)), CITY_WEIGHTS, n)
    rural = rng.random(n) < 0.32
    centre = np.array(list(CITIES.values()))[city]
    spread = np.where(rural, 0.45, 0.06)
    lat = centre[:, 0] + rng.normal(0, 1, n) * spread
    lon = centre[:, 1] + rng.normal(0, 1, n) * spread * 1.6

    # --- road and conditions
    urban_limits = _choice(rng, [20, 30, 40], [0.27, 0.58, 0.15], n)
    rural_limits = _choice(rng, [30, 40, 50, 60, 70], [0.14, 0.1, 0.1, 0.46, 0.2], n)
    speed = np.where(rural, rural_limits, urban_limits)

    summer = (months >= 4) & (months <= 9)
    daylight = np.where(summer, (hours >= 6) & (hours < 21), (hours >= 8) & (hours < 17))
    dark_urban = _choice(rng, [4, 5, 6, 7], [0.86, 0.03, 0.08, 0.03], n)
    dark_rural = _choice(rng, [4, 5, 6, 7], [0.22, 0.03, 0.72, 0.03], n)
    light = np.where(daylight, 1, np.where(rural, dark_rural, dark_urban))

    winter = (months <= 2) | (months == 12)
    weather = np.where(
        winter,
        _choice(rng, [1, 2, 3, 4, 5, 7, 8, 9], [68, 20, 2, 2, 3, 2, 1, 2], n),
        _choice(rng, [1, 2, 4, 5, 7, 8, 9], [80, 13, 2, 1, 1, 1, 2], n),
    )
    wet_weather = np.isin(weather, [2, 5])
    snowy = np.isin(weather, [3, 6])
    surface = np.where(
        wet_weather,
        _choice(rng, [2, 1, 5], [0.93, 0.05, 0.02], n),
        np.where(
            snowy,
            _choice(rng, [3, 4, 2], [0.6, 0.3, 0.1], n),
            np.where(
                winter,
                _choice(rng, [1, 2, 4, 9], [0.62, 0.3, 0.07, 0.01], n),
                _choice(rng, [1, 2, 6, 7, 9], [0.8, 0.18, 0.005, 0.005, 0.01], n),
            ),
        ),
    )

    # --- severity: a logistic model, so the EDA has something real to find
    unlit = light == 6
    small_hours = hours <= 4
    logit_ksi = -1.75 + 0.022 * (speed - 30) + 0.45 * rural + 0.35 * unlit + 0.3 * small_hours
    ksi = rng.random(n) < _sigmoid(logit_ksi)
    fatal_given_ksi = _sigmoid(-3.2 + 0.03 * (speed - 30) + 0.4 * rural)
    fatal = ksi & (rng.random(n) < fatal_given_ksi)
    severity = np.where(fatal, 1, np.where(ksi, 2, 3))

    vehicles = _choice(rng, [1, 2, 3, 4], [0.3, 0.56, 0.11, 0.03], n)
    casualties = 1 + rng.poisson(np.where(ksi, 0.45, 0.25), n)

    # --- the DfT's own encodings
    force = city + 1
    seq = rng.permutation(n) + 1
    index = [f"{year}{f:02d}{s:07d}" for f, s in zip(force, seq, strict=True)]
    day_of_week = [(d.isoweekday() % 7) + 1 for d in dates]  # 1 = Sunday ... 7 = Saturday
    date_text = [d.strftime("%d/%m/%Y") for d in dates]
    time_text = [f"{h:02d}:{m:02d}" for h, m in zip(hours, minutes, strict=True)]

    frame = pl.DataFrame(
        {
            "collision_index": index,
            "collision_year": np.full(n, year),
            "longitude": np.round(lon, 6),
            "latitude": np.round(lat, 6),
            "police_force": force,
            "collision_severity": severity,
            "number_of_vehicles": vehicles,
            "number_of_casualties": casualties,
            "date": date_text,
            "day_of_week": day_of_week,
            "time": time_text,
            "speed_limit": speed,
            "light_conditions": light,
            "weather_conditions": weather,
            "road_surface_conditions": surface,
            "urban_or_rural_area": np.where(rural, 2, 1),
        }
    ).with_columns(pl.col(pl.Int32, pl.Int64).cast(pl.Int64))

    return _add_mess(frame, rng, MESS).select(RAW_COLUMNS)


def _add_mess(frame: pl.DataFrame, rng: np.random.Generator, mess: Mess) -> pl.DataFrame:
    n = frame.height

    def hit(share: float) -> pl.Series:
        return pl.Series(rng.random(n) < share)

    no_coords, no_time = hit(mess.missing_coords), hit(mess.missing_time)
    no_speed, no_light = hit(mess.unknown_speed), hit(mess.missing_light)
    frame = frame.with_columns(
        pl.when(no_coords).then(None).otherwise(pl.col("longitude")).alias("longitude"),
        pl.when(no_coords).then(None).otherwise(pl.col("latitude")).alias("latitude"),
        pl.when(no_time).then(None).otherwise(pl.col("time")).alias("time"),
        pl.when(no_speed).then(-1).otherwise(pl.col("speed_limit")).alias("speed_limit"),
        pl.when(no_light).then(-1).otherwise(pl.col("light_conditions")).alias("light_conditions"),
    )
    repeats = frame.sample(n=max(1, int(n * mess.repeated_rows)), seed=int(rng.integers(1 << 31)))
    stacked = pl.concat([frame, repeats])
    order = rng.permutation(stacked.height)
    return stacked[order]


def write_raw_csv(path: str | Path, n: int = 50_000, seed: int = 2026) -> Path:
    """Write the synthetic year to `path` as CSV, in the published format, and return the path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    synthetic_collisions(n=n, seed=seed).write_csv(path, float_precision=6, null_value="")
    return path
