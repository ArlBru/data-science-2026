"""Two tiny hand-built ledgers.

`edge_case_tables` is small on purpose and nasty on purpose: every row is there to break a
plausible-looking query. Two queries that agree on the big synthetic ledger can still disagree
here, and that disagreement is the point (README section 3, "Agreement is evidence, not proof").

`worked_example_tables` is the three-month fee example worked by hand in the README, so the SQL
fee engine can be checked against arithmetic you can do on paper.
"""

from __future__ import annotations

from datetime import date as d


def _months(first: d, n: int) -> list[d]:
    out, y, m = [], first.year, first.month
    for _ in range(n):
        out.append(d(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


EDGE_RETURNS = (0.10, -0.10, 0.15, 0.02, -0.03, 0.01, 0.04, -0.02, 0.03)  # Oct 2024 - Jun 2025


def edge_case_tables() -> dict[str, list[tuple]]:
    classes = [
        ("A", "Class A (2 and 20)", d(2024, 10, 1), 100.0, 0.02, 0.20),
        ("F", "Founders (1 and 10)", d(2024, 10, 1), 100.0, 0.01, 0.10),
        ("I", "Institutional (1.5 and 15)", d(2025, 1, 1), 100.0, 0.015, 0.15),
        ("S", "Seed (no fees, no investors yet)", d(2025, 3, 1), 100.0, 0.0, 0.0),
    ]
    investors = [
        (1, "individual", "GB"),
        (2, "family office", "CH"),
        (3, "individual", "US"),
        (4, "pension", "GB"),
        (5, "family office", "SG"),
    ]
    returns = list(zip(_months(d(2024, 10, 1), len(EDGE_RETURNS)), EDGE_RETURNS, strict=True))
    flows = [
        # flows 1 and 3 tie for the largest subscription in class A (1,000,000 each)
        (1, 1, "A", d(2024, 10, 1), 1_000_000.00, False),
        # flows 2 and 5 tie for the largest subscription in class F (400,000 each)
        (2, 3, "F", d(2024, 10, 1), 400_000.00, False),
        (3, 2, "A", d(2024, 11, 1), 1_000_000.00, False),
        (4, 4, "I", d(2025, 1, 1), 2_000_000.00, False),
        (5, 5, "F", d(2025, 1, 1), 400_000.00, False),
        # investor 1 tops up: two flows, still one investor
        (6, 1, "A", d(2025, 2, 1), 250_000.00, False),
        # investor 3 takes some money out
        (7, 3, "F", d(2025, 3, 1), -100_000.00, False),
        # investor 4 leaves entirely: no amount, all shares
        (8, 4, "I", d(2025, 5, 1), None, True),
    ]
    return {
        "share_classes": classes,
        "investors": investors,
        "fund_returns": returns,
        "flows": flows,
    }


def worked_example_tables() -> dict[str, list[tuple]]:
    """One class, 1.2 % management and 20 % performance fee, three months: +10 %, -10 %, +15 %.

    Investor 1 buys 10,000 shares at launch (100.00). Investor 2 buys 10,000 shares at the
    start of month 3, at the opening NAV 97.02008, for 970,200.80.
    """
    return {
        "share_classes": [("X", "Worked example (1.2 and 20)", d(2025, 1, 1), 100.0, 0.012, 0.20)],
        "investors": [(1, "individual", "GB"), (2, "individual", "GB")],
        "fund_returns": list(zip(_months(d(2025, 1, 1), 3), (0.10, -0.10, 0.15), strict=True)),
        "flows": [
            (1, 1, "X", d(2025, 1, 1), 1_000_000.00, False),
            (2, 2, "X", d(2025, 3, 1), 970_200.80, False),
        ],
    }
