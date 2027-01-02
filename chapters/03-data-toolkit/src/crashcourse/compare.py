"""Same question, three engines: run them all, check they agree, and time them fairly."""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import polars as pl
from polars.testing import assert_frame_equal

from crashcourse import duckdb_engine, pandas_engine, polars_engine

ENGINES = ("pandas", "polars", "duckdb")


def to_polars(frame: pd.DataFrame | pl.DataFrame) -> pl.DataFrame:
    """Bring any engine's answer to one comparable form: Polars, with plain dtypes.

    pandas datetimes become dates when they carry no time of day; every integer becomes Int64
    and every float Float64, so a comparison tests values, not each library's dtype choices.
    """
    if isinstance(frame, pd.DataFrame):
        frame = pl.from_pandas(frame)
    fixes = []
    for name, dtype in frame.schema.items():
        if dtype.is_integer():
            fixes.append(pl.col(name).cast(pl.Int64))
        elif dtype.is_float():
            fixes.append(pl.col(name).cast(pl.Float64))
        elif isinstance(dtype, pl.Datetime):
            fixes.append(pl.col(name).dt.date())
        elif dtype == pl.Decimal:
            fixes.append(pl.col(name).cast(pl.Float64))
    return frame.with_columns(fixes) if fixes else frame


def same_answer(a, b, rel_tol: float = 1e-9) -> bool:
    """True if two answers hold the same rows (in the same order) and the same values."""
    try:
        assert_frame_equal(to_polars(a), to_polars(b), check_dtypes=True, rel_tol=rel_tol)
    except AssertionError:
        return False
    return True


def answers(path: str | Path) -> dict[str, dict[str, pl.DataFrame]]:
    """Every question, answered by every engine: {engine: {question: answer}}."""
    tidy_pd = pandas_engine.clean(path)
    out = {"pandas": {q: to_polars(f(tidy_pd)) for q, f in pandas_engine.QUESTIONS.items()}}
    tidy_pl = polars_engine.clean_lazy(path).collect().lazy()
    out["polars"] = {q: to_polars(f(tidy_pl).collect()) for q, f in polars_engine.QUESTIONS.items()}
    con = duckdb_engine.connect(path, materialise=True)
    out["duckdb"] = {q: to_polars(duckdb_engine.answer(con, q)) for q in duckdb_engine.QUESTIONS}
    return out


def disagreements(path: str | Path) -> list[str]:
    """Empty if all three engines agree on the clean table and on every question."""
    problems = []
    clean = {
        "pandas": to_polars(pandas_engine.clean(path)),
        "polars": polars_engine.clean(path),
        "duckdb": to_polars(duckdb_engine.clean(path)),
    }
    for engine in ("polars", "duckdb"):
        if not same_answer(clean["pandas"], clean[engine]):
            problems.append(f"clean table: pandas and {engine} differ")
    results = answers(path)
    for question in pandas_engine.QUESTIONS:
        for engine in ("polars", "duckdb"):
            if not same_answer(results["pandas"][question], results[engine][question]):
                problems.append(f"{question}: pandas and {engine} differ")
    return problems


def median_seconds(fn: Callable[[], object], repeats: int = 5, warmup: int = 1) -> float:
    """Median wall-clock time of `fn()`, after `warmup` untimed runs (caches, imports, JIT)."""
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def _pandas_all(path):
    tidy = pandas_engine.clean(path)
    return [f(tidy) for f in pandas_engine.QUESTIONS.values()]


def _polars_all(path):
    tidy = polars_engine.clean_lazy(path).collect().lazy()
    return [f(tidy).collect() for f in polars_engine.QUESTIONS.values()]


def _duckdb_all(path):
    con = duckdb_engine.connect(path, materialise=True)
    return [duckdb_engine.answer(con, q) for q in duckdb_engine.QUESTIONS]


def _pandas_one(path):
    return pandas_engine.ksi_by_speed(pandas_engine.clean(path))


def _polars_one(path):
    return polars_engine.answer(path, "ksi_by_speed")


def _duckdb_one(path):
    return duckdb_engine.answer(duckdb_engine.connect(path), "ksi_by_speed")


TASKS = {
    "clean, then all three questions": {
        "pandas": _pandas_all,
        "polars": _polars_all,
        "duckdb": _duckdb_all,
    },
    "one question, file to answer": {
        "pandas": _pandas_one,
        "polars": _polars_one,
        "duckdb": _duckdb_one,
    },
}


def time_engines(path: str | Path, repeats: int = 5) -> pl.DataFrame:
    """Median seconds per engine and task, with each engine's time relative to pandas."""
    rows = []
    for task, runners in TASKS.items():
        for engine, run in runners.items():
            seconds = median_seconds(lambda run=run: run(path), repeats=repeats)
            rows.append({"task": task, "engine": engine, "median_s": seconds})
    table = pl.DataFrame(rows)
    return table.with_columns(
        vs_pandas=pl.col("median_s")
        / pl.col("median_s").filter(pl.col("engine") == "pandas").first().over("task")
    )
