"""Engine 1: pandas 3. Eager, index-aware, Copy-on-Write, and text stored as the `str` dtype.

Every function takes and returns a pandas DataFrame. The cleaning rules are in
`codes.CLEANING_RULES`; the Polars and DuckDB engines follow the same rules.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from crashcourse.codes import (
    CLEAN_COLUMNS,
    DAY_OF_WEEK,
    LOOKUPS,
    RAW_COLUMNS,
    SEVERITY,
    SPEED_LIMITS,
    read_header,
    severity_column,
)


def read_raw(path: str | Path) -> pd.DataFrame:
    """Read the raw columns. Codes stay integers; the index and the date and time stay text."""
    sev = severity_column(read_header(path))
    wanted = [sev if c == "collision_severity" else c for c in RAW_COLUMNS]
    raw = pd.read_csv(
        path,
        usecols=wanted,
        dtype={"collision_index": "str", "date": "str", "time": "str"},
        na_values=["", "NULL"],
        keep_default_na=False,
    )
    return raw.rename(columns={sev: "collision_severity"})


def clean(path: str | Path) -> pd.DataFrame:
    raw = read_raw(path).drop_duplicates(subset="collision_index")
    date = pd.to_datetime(raw["date"], format="%d/%m/%Y")
    light = raw["light_conditions"]
    speed = raw["speed_limit"]

    tidy = pd.DataFrame(
        {
            "collision_index": raw["collision_index"],
            "date": date,
            "month": date.dt.to_period("M").dt.to_timestamp(),
            "weekday": raw["day_of_week"].map(DAY_OF_WEEK).astype("str"),
            "hour": pd.to_numeric(raw["time"].str.slice(0, 2)).astype("Int64"),
            "severity": raw["collision_severity"].map(SEVERITY).astype("str"),
            "ksi": raw["collision_severity"].isin([1, 2]),
            "speed_limit": speed.where(speed.isin(SPEED_LIMITS)).astype("Int64"),
            "area": raw["urban_or_rural_area"].map(LOOKUPS["urban_or_rural_area"]).astype("str"),
            "light": light.map(LOOKUPS["light_conditions"]).astype("str"),
            "dark": (light >= 4).astype("boolean").where(light != -1),
            "weather": raw["weather_conditions"].map(LOOKUPS["weather_conditions"]).astype("str"),
            "surface": (
                raw["road_surface_conditions"].map(LOOKUPS["road_surface_conditions"]).astype("str")
            ),
            "vehicles": raw["number_of_vehicles"].astype("int64"),
            "casualties": raw["number_of_casualties"].astype("int64"),
            "longitude": raw["longitude"].astype("float64"),
            "latitude": raw["latitude"].astype("float64"),
        }
    )
    return tidy.sort_values("collision_index", ignore_index=True)[CLEAN_COLUMNS]


def ksi_by_speed(tidy: pd.DataFrame) -> pd.DataFrame:
    """Share of collisions that killed or seriously injured someone, by area and speed limit."""
    known = tidy.dropna(subset=["area", "speed_limit"])
    out = (
        known.groupby(["area", "speed_limit"], as_index=False)
        .agg(collisions=("ksi", "size"), ksi=("ksi", "sum"))
        .assign(ksi_rate=pd.col("ksi") / pd.col("collisions"))
    )
    return out.sort_values(["area", "speed_limit"], ignore_index=True)


def by_weekday_hour(tidy: pd.DataFrame) -> pd.DataFrame:
    """Collisions in each hour of each day of the week."""
    out = tidy.dropna(subset=["hour"]).groupby(["weekday", "hour"], as_index=False).size()
    out = out.rename(columns={"size": "collisions"})
    return out.sort_values(["weekday", "hour"], ignore_index=True)


def monthly(tidy: pd.DataFrame) -> pd.DataFrame:
    """Collisions, KSI collisions and fatal collisions per month."""
    out = tidy.groupby("month", as_index=False).agg(
        collisions=("ksi", "size"),
        ksi=("ksi", "sum"),
        fatal=("severity", lambda s: (s == "fatal").sum()),
    )
    return out.sort_values("month", ignore_index=True)


QUESTIONS = {"ksi_by_speed": ksi_by_speed, "by_weekday_hour": by_weekday_hour, "monthly": monthly}
