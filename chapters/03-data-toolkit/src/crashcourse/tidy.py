"""Tidy data: one row per observation, one column per variable, one table per kind of thing.

Published statistics usually arrive *wide*: one row per month, one column per severity. That is
a good layout for reading and a bad one for computing, because "severity" is a variable hiding
in the column names. Each engine can turn it long, and back.
"""

from __future__ import annotations

import duckdb
import pandas as pd
import polars as pl

SEVERITIES = ["fatal", "serious", "slight"]


def wide_table(tidy: pl.DataFrame) -> pl.DataFrame:
    """Collisions per month with one column per severity, the way a statistics table prints it."""
    return (
        tidy.pivot(  # noqa: PD010 (a Polars pivot; the rule is about pandas)
            on="severity", index="month", values="collision_index", aggregate_function="len"
        )
        .select("month", *SEVERITIES)
        .fill_null(0)
        .sort("month")
    )


def long_pandas(wide: pd.DataFrame) -> pd.DataFrame:
    out = wide.melt(id_vars="month", var_name="severity", value_name="collisions")
    return out.sort_values(["month", "severity"], ignore_index=True)


def long_polars(wide: pl.DataFrame) -> pl.DataFrame:
    out = wide.unpivot(index="month", variable_name="severity", value_name="collisions")
    return out.sort("month", "severity")  # unpivot promises no order in Polars 2: say it


def long_duckdb(wide: pl.DataFrame) -> pl.DataFrame:
    con = duckdb.connect()
    con.register("wide", wide)
    cols = ", ".join(SEVERITIES)
    return con.sql(
        f"""
        UNPIVOT wide ON {cols} INTO NAME severity VALUE collisions
        ORDER BY month, severity
        """
    ).pl()
