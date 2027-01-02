"""Engine 2: Polars 2, lazily. Nothing is read until `.collect()`, so the planner sees it all.

`clean_lazy` returns a LazyFrame plan; the questions take a LazyFrame and return one, and
`collect` runs the plan. Polars 2 runs lazy queries on the streaming engine by default, which
does not promise any row order, so every question ends with an explicit `sort`.
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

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


def scan_raw(path: str | Path) -> pl.LazyFrame:
    sev = severity_column(read_header(path))
    return (
        pl.scan_csv(
            path,
            schema_overrides={"collision_index": pl.String, "date": pl.String, "time": pl.String},
            null_values=["", "NULL"],
        )
        .rename({sev: "collision_severity"} if sev != "collision_severity" else {})
        .select(RAW_COLUMNS)
    )


def _label(column: str, codes: dict[int, str]) -> pl.Expr:
    return pl.col(column).replace_strict(codes, default=None, return_dtype=pl.String)


def clean_lazy(path: str | Path) -> pl.LazyFrame:
    date = pl.col("date").str.to_date("%d/%m/%Y")  # Polars 2: no more .cast(pl.Date) on text
    light = pl.col("light_conditions")
    speed = pl.col("speed_limit")
    return (
        scan_raw(path)
        .unique(subset="collision_index", keep="any")
        .select(
            "collision_index",
            date.alias("date"),
            date.dt.truncate("1mo").alias("month"),
            _label("day_of_week", DAY_OF_WEEK).alias("weekday"),
            pl.col("time").str.slice(0, 2).cast(pl.Int64).alias("hour"),
            _label("collision_severity", SEVERITY).alias("severity"),
            pl.col("collision_severity").is_in([1, 2]).alias("ksi"),
            pl.when(speed.is_in(SPEED_LIMITS)).then(speed).cast(pl.Int64).alias("speed_limit"),
            _label("urban_or_rural_area", LOOKUPS["urban_or_rural_area"]).alias("area"),
            _label("light_conditions", LOOKUPS["light_conditions"]).alias("light"),
            pl.when(light != -1).then(light >= 4).alias("dark"),
            _label("weather_conditions", LOOKUPS["weather_conditions"]).alias("weather"),
            _label("road_surface_conditions", LOOKUPS["road_surface_conditions"]).alias("surface"),
            pl.col("number_of_vehicles").cast(pl.Int64).alias("vehicles"),
            pl.col("number_of_casualties").cast(pl.Int64).alias("casualties"),
            pl.col("longitude").cast(pl.Float64),
            pl.col("latitude").cast(pl.Float64),
        )
        .sort("collision_index")
        .select(CLEAN_COLUMNS)
    )


def clean(path: str | Path) -> pl.DataFrame:
    return clean_lazy(path).collect()


def ksi_by_speed(tidy: pl.LazyFrame) -> pl.LazyFrame:
    return (
        tidy.drop_nulls(["area", "speed_limit"])
        .group_by("area", "speed_limit")
        .agg(collisions=pl.len(), ksi=pl.col("ksi").sum())
        .with_columns(ksi_rate=pl.col("ksi") / pl.col("collisions"))
        .sort("area", "speed_limit")
    )


def by_weekday_hour(tidy: pl.LazyFrame) -> pl.LazyFrame:
    return (
        tidy.drop_nulls("hour")
        .group_by("weekday", "hour")
        .agg(collisions=pl.len())
        .sort("weekday", "hour")
    )


def monthly(tidy: pl.LazyFrame) -> pl.LazyFrame:
    return (
        tidy.group_by("month")
        .agg(
            collisions=pl.len(),
            ksi=pl.col("ksi").sum(),
            fatal=(pl.col("severity") == "fatal").sum(),
        )
        .sort("month")
    )


QUESTIONS = {"ksi_by_speed": ksi_by_speed, "by_weekday_hour": by_weekday_hour, "monthly": monthly}


def answer(path: str | Path, question: str) -> pl.DataFrame:
    """One lazy plan from the CSV file to the answer, collected once."""
    return QUESTIONS[question](clean_lazy(path)).collect()
