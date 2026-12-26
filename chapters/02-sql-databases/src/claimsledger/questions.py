"""Six business questions, each with a hand-written reference query and a candidate to check.

The candidates in SAMPLE_CANDIDATES are NOT real model output. They were written by hand for
this course to imitate mistakes that text-to-SQL systems (and people) commonly make: the wrong
join type, fan-out from joining a child table, ties, ambiguous dates, filters that drop
recoveries. Keeping them fixed makes the tests repeatable; `claimsledger.llm` swaps in a live
model when you have an API key.
"""

from __future__ import annotations

from claimsledger.texttosql import Question

QUESTIONS: tuple[Question, ...] = (
    Question(
        "paid_by_line",
        "Total net amount paid per line of business, over all time. Include every line, "
        "even lines with nothing paid (show 0). Largest total first, ties by line code.",
        """
        SELECT l.line_code, coalesce(sum(pay.amount), 0) AS total_paid
        FROM lines l
        LEFT JOIN policies p ON p.line_code = l.line_code
        LEFT JOIN claims c   ON c.policy_id = p.policy_id
        LEFT JOIN payments pay ON pay.claim_id = c.claim_id
        GROUP BY l.line_code
        ORDER BY total_paid DESC, l.line_code
        """,
        ordered=True,
    ),
    Question(
        "claims_reported_2025",
        "How many claims were reported in 2025, per line of business? "
        "Only lines with at least one such claim.",
        """
        SELECT p.line_code, count(*) AS n_claims
        FROM claims c JOIN policies p USING (policy_id)
        WHERE c.report_date >= DATE '2025-01-01' AND c.report_date < DATE '2026-01-01'
        GROUP BY p.line_code
        """,
    ),
    Question(
        "largest_claim_per_line",
        "For each line, the single claim with the largest net total paid. "
        "If two claims tie, take the lower claim_id.",
        """
        SELECT line_code, claim_id, total_paid
        FROM (
            SELECT p.line_code, c.claim_id, sum(pay.amount) AS total_paid
            FROM claims c JOIN policies p USING (policy_id) JOIN payments pay USING (claim_id)
            GROUP BY ALL
        )
        QUALIFY row_number() OVER (PARTITION BY line_code ORDER BY total_paid DESC, claim_id) = 1
        """,
    ),
    Question(
        "days_to_first_payment",
        "Per line, the average number of days from report to first payment, "
        "over claims that have at least one payment.",
        """
        SELECT line_code, avg(days) AS avg_days
        FROM (
            SELECT p.line_code, c.claim_id,
                   date_diff('day', c.report_date, min(pay.paid_date)) AS days
            FROM claims c JOIN policies p USING (policy_id) JOIN payments pay USING (claim_id)
            GROUP BY p.line_code, c.claim_id, c.report_date
        )
        GROUP BY line_code
        """,
    ),
    Question(
        "net_paid_in_2024",
        "Net amount paid during calendar year 2024, per line (recoveries reduce it).",
        """
        SELECT p.line_code, sum(pay.amount) AS paid_2024
        FROM payments pay JOIN claims c USING (claim_id) JOIN policies p USING (policy_id)
        WHERE year(pay.paid_date) = 2024
        GROUP BY p.line_code
        """,
    ),
    Question(
        "open_unpaid_claims",
        "List the claim_id of every open claim that has no payments yet.",
        """
        SELECT c.claim_id
        FROM claims c
        WHERE c.status = 'open'
          AND NOT EXISTS (SELECT 1 FROM payments pay WHERE pay.claim_id = c.claim_id)
        """,
    ),
)

SAMPLE_CANDIDATES: dict[str, str] = {
    # INNER JOINs silently drop a line with no claims: fine on the big ledger, wrong on the edge one
    "paid_by_line": """
        SELECT p.line_code, SUM(pay.amount) AS total_paid
        FROM payments pay
        JOIN claims c ON pay.claim_id = c.claim_id
        JOIN policies p ON c.policy_id = p.policy_id
        GROUP BY p.line_code
        ORDER BY total_paid DESC, p.line_code
    """,
    # Joining payments multiplies each claim by its number of payments (fan-out)
    "claims_reported_2025": """
        SELECT p.line_code, COUNT(*) AS n_claims
        FROM claims c
        JOIN policies p ON c.policy_id = p.policy_id
        LEFT JOIN payments pay ON pay.claim_id = c.claim_id
        WHERE EXTRACT(YEAR FROM c.report_date) = 2025
        GROUP BY p.line_code
    """,
    # rank() keeps every tied claim; the question asked for one per line
    "largest_claim_per_line": """
        WITH totals AS (
            SELECT p.line_code, c.claim_id, SUM(pay.amount) AS total_paid
            FROM claims c
            JOIN policies p ON c.policy_id = p.policy_id
            JOIN payments pay ON pay.claim_id = c.claim_id
            GROUP BY p.line_code, c.claim_id
        ), ranked AS (
            SELECT *, RANK() OVER (PARTITION BY line_code ORDER BY total_paid DESC) AS rk
            FROM totals
        )
        SELECT line_code, claim_id, total_paid FROM ranked WHERE rk = 1
    """,
    # Written differently from the reference (a window instead of GROUP BY) but equivalent
    "days_to_first_payment": """
        WITH firsts AS (
            SELECT DISTINCT c.claim_id, p.line_code, c.report_date,
                   MIN(pay.paid_date) OVER (PARTITION BY c.claim_id) AS first_paid
            FROM claims c
            JOIN policies p ON p.policy_id = c.policy_id
            JOIN payments pay ON pay.claim_id = c.claim_id
        )
        SELECT line_code, AVG(first_paid - report_date) AS avg_days
        FROM firsts
        GROUP BY line_code
    """,
    # "in 2024" read as the accident year, not the year the money moved
    "net_paid_in_2024": """
        SELECT p.line_code, SUM(pay.amount) AS paid_2024
        FROM claims c
        JOIN policies p ON c.policy_id = p.policy_id
        JOIN payments pay ON pay.claim_id = c.claim_id
        WHERE YEAR(c.loss_date) = 2024
        GROUP BY p.line_code
    """,
    # Correct, and safe here because payments.claim_id is NOT NULL (see Exercise 5)
    "open_unpaid_claims": """
        SELECT claim_id FROM claims
        WHERE status = 'open'
          AND claim_id NOT IN (SELECT claim_id FROM payments)
    """,
}
