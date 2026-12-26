"""Six questions a fund's investor-relations team asks, each with a hand-written reference query
and a candidate to check.

The candidates in SAMPLE_CANDIDATES are NOT real model output. They were written by hand for
this course to imitate mistakes that text-to-SQL systems (and people) commonly make: the wrong
join type, counting rows instead of things, ties, "highest" read as "latest". Keeping them fixed
makes the tests repeatable; `fundledger.llm` swaps in a live model when you have an API key.
"""

from __future__ import annotations

from fundledger.texttosql import Question

QUESTIONS: tuple[Question, ...] = (
    Question(
        "net_new_money_by_class",
        "Total subscriptions minus partial redemptions (by amount; ignore full redemptions), "
        "per share class. Include every class, even classes with no flows (show 0). "
        "Largest first, ties by class code.",
        """
        SELECT c.class_code, coalesce(sum(f.amount), 0) AS net_new_money
        FROM share_classes c
        LEFT JOIN flows f ON f.class_code = c.class_code
        GROUP BY c.class_code
        ORDER BY net_new_money DESC, c.class_code
        """,
        ordered=True,
    ),
    Question(
        "investors_per_class",
        "How many different investors have ever subscribed to each share class? "
        "Only classes with at least one investor.",
        """
        SELECT class_code, count(DISTINCT investor_id) AS n_investors
        FROM flows
        WHERE amount > 0
        GROUP BY class_code
        """,
    ),
    Question(
        "largest_subscription_per_class",
        "For each share class, the single largest subscription (flow_id and amount). "
        "If two tie, take the lower flow_id.",
        """
        SELECT class_code, flow_id, amount
        FROM flows
        WHERE amount > 0
        QUALIFY row_number() OVER (PARTITION BY class_code ORDER BY amount DESC, flow_id) = 1
        """,
    ),
    Question(
        "max_drawdown_by_class",
        "The worst drawdown of each share class: the lowest value of NAV divided by the "
        "high-water mark, minus 1.",
        """
        SELECT class_code, min(nav / hwm - 1) AS max_drawdown
        FROM nav_history
        GROUP BY class_code
        """,
    ),
    Question(
        "nav_at_end_of_2024",
        "The closing NAV per share of each share class at the end of 2024.",
        """
        SELECT class_code, nav
        FROM nav_history
        WHERE month = DATE '2024-12-01'
        """,
    ),
    Question(
        "fully_redeemed_investors",
        "List the investor_id of every investor who has fully redeemed from at least one class.",
        """
        SELECT DISTINCT investor_id FROM flows WHERE full_redemption
        """,
    ),
)

SAMPLE_CANDIDATES: dict[str, str] = {
    # INNER JOIN silently drops a class with no flows: fine on the big ledger, wrong on the edge one
    "net_new_money_by_class": """
        SELECT c.class_code, SUM(f.amount) AS net_new_money
        FROM flows f
        JOIN share_classes c ON f.class_code = c.class_code
        GROUP BY c.class_code
        ORDER BY net_new_money DESC, c.class_code
    """,
    # count(*) counts subscriptions, so an investor who tops up counts twice
    "investors_per_class": """
        SELECT class_code, COUNT(*) AS n_investors
        FROM flows
        WHERE amount > 0
        GROUP BY class_code
    """,
    # rank() keeps every tied subscription; the question asked for one per class
    "largest_subscription_per_class": """
        WITH ranked AS (
            SELECT class_code, flow_id, amount,
                   RANK() OVER (PARTITION BY class_code ORDER BY amount DESC) AS rk
            FROM flows
            WHERE amount > 0
        )
        SELECT class_code, flow_id, amount FROM ranked WHERE rk = 1
    """,
    # Written differently (rebuilds the high-water mark itself) but equivalent: the opening NAV
    # of the first month is the initial NAV, so it is inside the running max (see Exercise 6)
    "max_drawdown_by_class": """
        WITH peaks AS (
            SELECT class_code, nav,
                   MAX(GREATEST(opening_nav, nav)) OVER (
                       PARTITION BY class_code ORDER BY month
                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                   ) AS peak
            FROM nav_history
        )
        SELECT class_code, MIN(nav / peak) - 1 AS max_drawdown
        FROM peaks
        GROUP BY class_code
    """,
    # "at the end of 2024" read as "the highest NAV during 2024"
    "nav_at_end_of_2024": """
        SELECT class_code, MAX(nav) AS nav
        FROM nav_history
        WHERE EXTRACT(YEAR FROM month) = 2024
        GROUP BY class_code
    """,
    # Correct, and safe because a CHECK makes "amount IS NULL" mean exactly "full redemption"
    "fully_redeemed_investors": """
        SELECT DISTINCT investor_id FROM flows WHERE amount IS NULL
    """,
}
