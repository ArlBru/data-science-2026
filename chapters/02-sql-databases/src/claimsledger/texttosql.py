"""Check a query someone else wrote (an LLM, a colleague, you at 2 a.m.) against a reference.

The checker never asks "does the SQL look right?". It asks three questions it can answer:
1. Is it one read-only SELECT?                                   -> guard()
2. Does it run?                                                   -> executed on each database
3. Does it return the same rows as the hand-written reference,    -> compare_rows()
   on every test database, including the nasty little one?
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import duckdb


class UnsafeQuery(ValueError):
    """The candidate is not a single read-only SELECT."""


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    reference_sql: str
    ordered: bool = False  # True if the question fixes the row order ("largest first")


@dataclass(frozen=True)
class Verdict:
    question_id: str
    passed: bool
    stage: str  # "guard", "error", "mismatch" or "ok"
    detail: str
    database: str | None = None


@dataclass
class Report:
    verdicts: list[Verdict] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(v.passed for v in self.verdicts)

    def __str__(self) -> str:
        lines = [f"{self.passed}/{len(self.verdicts)} candidate queries match the reference"]
        for v in self.verdicts:
            mark = "PASS" if v.passed else "FAIL"
            where = f" [{v.database}]" if v.database else ""
            lines.append(f"  {mark}  {v.question_id:<20} {v.stage:<9}{where} {v.detail}")
        return "\n".join(lines)


# --- 1. the guard --------------------------------------------------------------------------


def guard(sql: str) -> str:
    """Return the single statement in `sql` if it is a SELECT; raise UnsafeQuery otherwise.

    DuckDB's own parser decides what the statement is. A regex for "starts with SELECT" is not
    enough: "SELECT 1; DROP TABLE payments" starts with SELECT.
    """
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as exc:  # does not even parse
        raise UnsafeQuery(f"does not parse: {str(exc).splitlines()[0]}") from exc
    if len(statements) != 1:
        raise UnsafeQuery(f"expected exactly one statement, got {len(statements)}")
    (stmt,) = statements
    if stmt.type != duckdb.StatementType.SELECT:
        raise UnsafeQuery(f"only SELECT is allowed, got {stmt.type.name}")
    return stmt.query.strip().rstrip(";")


# --- 2. comparing results ------------------------------------------------------------------


def _normalise(value):
    """Make values from two different queries comparable: Decimal vs float, date vs timestamp."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime) and value.time() == datetime.min.time():
        return value.date()
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return value


def _same(a, b, tol: float) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=tol, abs_tol=tol)
    return a == b


def _sort_key(row: tuple) -> tuple:
    # None sorts first; mixed types sort by type name, then value (as text for safety)
    return tuple(
        (v is not None, type(v).__name__, v if isinstance(v, float) else str(v)) for v in row
    )


def compare_rows(
    candidate: Sequence[tuple],
    reference: Sequence[tuple],
    *,
    ordered: bool = False,
    tol: float = 1e-6,
) -> str | None:
    """Return None if the two result sets match, else a short reason why not.

    Columns are compared by position, not name: `total` and `total_paid` are the same answer.
    Unless `ordered`, rows are compared as a multiset (sorted first), so ORDER BY differences
    don't count against a candidate when the question didn't ask for an order.
    """
    cand = [tuple(_normalise(v) for v in row) for row in candidate]
    ref = [tuple(_normalise(v) for v in row) for row in reference]
    if cand and ref and len(cand[0]) != len(ref[0]):
        return f"{len(cand[0])} columns, expected {len(ref[0])}"
    if len(cand) != len(ref):
        return f"{len(cand)} rows, expected {len(ref)}"
    if not ordered:
        cand, ref = sorted(cand, key=_sort_key), sorted(ref, key=_sort_key)
    for i, (c, r) in enumerate(zip(cand, ref, strict=True)):
        if not all(_same(a, b, tol) for a, b in zip(c, r, strict=True)):
            return f"row {i + 1} differs: got {_show(c)}, expected {_show(r)}"
    return None


def _show(row: tuple) -> str:
    def one(v):
        if isinstance(v, float):
            return f"{v:.2f}"
        if isinstance(v, date):
            return v.isoformat()
        return repr(v)

    return "(" + ", ".join(one(v) for v in row) + ")"


# --- 3. the whole check --------------------------------------------------------------------


def check_candidate(
    question: Question,
    candidate_sql: str,
    databases: Mapping[str, duckdb.DuckDBPyConnection],
) -> Verdict:
    """Guard the candidate, then run it and the reference on every database and compare."""
    try:
        sql = guard(candidate_sql)
    except UnsafeQuery as exc:
        return Verdict(question.id, False, "guard", str(exc))
    for name, con in databases.items():
        reference = con.sql(question.reference_sql).fetchall()
        try:
            got = con.sql(sql).fetchall()
        except duckdb.Error as exc:
            return Verdict(question.id, False, "error", str(exc).splitlines()[0], name)
        reason = compare_rows(got, reference, ordered=question.ordered)
        if reason:
            return Verdict(question.id, False, "mismatch", reason, name)
    return Verdict(question.id, True, "ok", f"matches on {len(databases)} database(s)")


def run_benchmark(
    questions: Iterable[Question],
    candidates: Mapping[str, str],
    databases: Mapping[str, duckdb.DuckDBPyConnection],
) -> Report:
    """Check one candidate per question. A question with no candidate counts as a failure."""
    report = Report()
    for q in questions:
        if q.id not in candidates:
            report.verdicts.append(Verdict(q.id, False, "error", "no candidate query"))
            continue
        report.verdicts.append(check_candidate(q, candidates[q.id], databases))
    return report


_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_sql(reply: str) -> str:
    """Pull the SQL out of a model's reply: the first ```sql fenced block, else the whole text."""
    match = _FENCE.search(reply)
    return (match.group(1) if match else reply).strip()
