"""fundledger: a synthetic hedge fund's investor ledger in DuckDB (chapter 2 project).

Schema design; a fee engine (2-and-20 above a high-water mark) in SQL, checked against plain
Python; window-function analytics (drawdowns, underwater spells, rolling returns, flows,
holdings); and a checker that tests LLM-written SQL against hand-written SQL.
"""

from fundledger.analytics import (
    aum,
    drawdowns,
    fees_by_year,
    investor_statement,
    largest_investors,
    monthly_flows,
    nav_history,
    rolling_returns,
    underwater_spells,
)
from fundledger.edge import edge_case_tables, worked_example_tables
from fundledger.fees import FeeMonth, nav_path
from fundledger.ledger import build_ledger, export_parquet, ledger_from_parquet, lock_down
from fundledger.questions import QUESTIONS, SAMPLE_CANDIDATES
from fundledger.schema import VALUATION_MONTH, create_schema, describe_schema, integrity_problems
from fundledger.synth import synthetic_ledger
from fundledger.texttosql import (
    Question,
    UnsafeQuery,
    Verdict,
    check_candidate,
    compare_rows,
    extract_sql,
    guard,
    run_benchmark,
)

__all__ = [
    "QUESTIONS",
    "SAMPLE_CANDIDATES",
    "VALUATION_MONTH",
    "FeeMonth",
    "Question",
    "UnsafeQuery",
    "Verdict",
    "aum",
    "build_ledger",
    "check_candidate",
    "checking_databases",
    "compare_rows",
    "create_schema",
    "describe_schema",
    "drawdowns",
    "edge_case_tables",
    "export_parquet",
    "extract_sql",
    "fees_by_year",
    "guard",
    "integrity_problems",
    "investor_statement",
    "largest_investors",
    "ledger_from_parquet",
    "lock_down",
    "monthly_flows",
    "nav_history",
    "nav_path",
    "rolling_returns",
    "run_benchmark",
    "synthetic_ledger",
    "underwater_spells",
    "worked_example_tables",
]


def checking_databases(seed: int = 2026) -> dict:
    """The two databases every candidate query must pass: big and realistic, small and nasty.

    Both are locked down, because they run SQL that nobody in the room wrote.
    """
    return {
        "synthetic": lock_down(build_ledger(synthetic_ledger(seed))),
        "edge cases": lock_down(build_ledger(edge_case_tables())),
    }
