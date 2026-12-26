"""claimsledger: a synthetic insurance claims ledger in DuckDB (chapter 2 project).

Schema design, window-function analytics (running totals, moving averages, top-N, the paid
triangle and chain ladder), and a checker that tests LLM-written SQL against hand-written SQL.
"""

from claimsledger.analytics import (
    chain_ladder,
    largest_claims,
    link_ratios,
    monthly_reported,
    paid_triangle,
    running_paid,
    triangle_wide,
)
from claimsledger.edge import edge_case_tables, triangle_tables
from claimsledger.ledger import build_ledger, export_parquet, lock_down
from claimsledger.questions import QUESTIONS, SAMPLE_CANDIDATES
from claimsledger.schema import VALUATION_DATE, create_schema, describe_schema, integrity_problems
from claimsledger.synth import synthetic_ledger
from claimsledger.texttosql import (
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
    "VALUATION_DATE",
    "Question",
    "UnsafeQuery",
    "Verdict",
    "build_ledger",
    "chain_ladder",
    "check_candidate",
    "compare_rows",
    "create_schema",
    "describe_schema",
    "edge_case_tables",
    "export_parquet",
    "extract_sql",
    "guard",
    "integrity_problems",
    "largest_claims",
    "link_ratios",
    "lock_down",
    "monthly_reported",
    "paid_triangle",
    "run_benchmark",
    "running_paid",
    "synthetic_ledger",
    "checking_databases",
    "triangle_tables",
    "triangle_wide",
]


def checking_databases(seed: int = 2026) -> dict:
    """The two databases every candidate query must pass: big and realistic, small and nasty.

    Both are locked down, because they run SQL that nobody in the room wrote.
    """
    return {
        "synthetic": lock_down(build_ledger(synthetic_ledger(seed))),
        "edge cases": lock_down(build_ledger(edge_case_tables())),
    }
