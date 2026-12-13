"""Read a table once, then move it between pandas, Polars and DuckDB.

The course compares engines side by side, so every chapter loads data the same way.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import duckdb
import pandas as pd
import polars as pl

Engine = Literal["pandas", "polars", "duckdb"]


def read_table(path: str | Path) -> pl.DataFrame:
    """Read a CSV or Parquet file into a Polars DataFrame (the course's default engine)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pl.read_csv(path)
    if suffix in {".parquet", ".pq"}:
        return pl.read_parquet(path)
    raise ValueError(f"unsupported file type {suffix!r}: use .csv or .parquet")


def to_engine(df: pl.DataFrame, engine: Engine):
    """Hand the same table to another engine through Arrow, without copying it by hand.

    - "polars" returns the frame unchanged
    - "pandas" returns a pandas DataFrame (pandas 3: Copy-on-Write, `str` dtype for text)
    - "duckdb" returns a DuckDB relation you can query with SQL
    """
    if engine == "polars":
        return df
    if engine == "pandas":
        return pd.DataFrame(df.to_pandas())
    if engine == "duckdb":
        return duckdb.from_arrow(df.to_arrow())
    raise ValueError(f"unknown engine {engine!r}: use 'pandas', 'polars' or 'duckdb'")
