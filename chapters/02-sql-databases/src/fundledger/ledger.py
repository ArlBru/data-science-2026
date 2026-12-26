"""Build a ledger database from rows, export it to Parquet, and lock a connection down."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import duckdb
import polars as pl

from fundledger.schema import TABLES, create_schema

COLUMNS: dict[str, list[str]] = {
    "share_classes": [
        "class_code",
        "class_name",
        "launch_month",
        "initial_nav",
        "mgmt_fee_rate",
        "perf_fee_rate",
    ],
    "investors": ["investor_id", "investor_type", "domicile"],
    "fund_returns": ["month", "gross_return"],
    "flows": ["flow_id", "investor_id", "class_code", "deal_month", "amount", "full_redemption"],
}

Rows = pl.DataFrame | Sequence[tuple]


def _frame(table: str, rows: Rows) -> pl.DataFrame:
    if isinstance(rows, pl.DataFrame):
        return rows.select(COLUMNS[table])
    return pl.DataFrame(list(rows), schema=COLUMNS[table], orient="row")


def build_ledger(tables: Mapping[str, Rows]) -> duckdb.DuckDBPyConnection:
    """Create an in-memory ledger and insert the given rows, parents before children.

    The constraints check every row on the way in: a flow for an investor who does not exist, a
    subscription of zero or a full redemption that also names an amount raises a
    duckdb.ConstraintException here, not in a report later.
    """
    con = duckdb.connect()
    create_schema(con)
    for table in TABLES:
        frame = _frame(table, tables.get(table, []))
        if frame.height == 0:
            continue
        con.register("incoming", frame)
        cols = ", ".join(COLUMNS[table])
        con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM incoming")
        con.unregister("incoming")
    return con


def export_parquet(con: duckdb.DuckDBPyConnection, folder: str | Path) -> dict[str, Path]:
    """Write each table (the facts, not the views) to folder/<table>.parquet."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for table in TABLES:
        path = folder / f"{table}.parquet"
        con.execute(f"COPY {table} TO '{path.as_posix()}' (FORMAT parquet)")
        paths[table] = path
    return paths


def ledger_from_parquet(paths: Mapping[str, str | Path]) -> duckdb.DuckDBPyConnection:
    """A fresh ledger whose tables are loaded straight from Parquet files."""
    con = duckdb.connect()
    create_schema(con)
    for table in TABLES:
        cols = ", ".join(COLUMNS[table])
        path = Path(paths[table]).as_posix()
        con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM read_parquet('{path}')")
    return con


def lock_down(con: duckdb.DuckDBPyConnection) -> duckdb.DuckDBPyConnection:
    """Stop a connection from touching files or the network, and stop anyone undoing that.

    Use it on the connection that runs SQL you did not write (an LLM's, a user's). A SELECT is
    not automatically harmless: read_csv('/home/me/.ssh/...') is a SELECT too.
    """
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    return con
