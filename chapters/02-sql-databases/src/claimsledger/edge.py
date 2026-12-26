"""Two tiny hand-built ledgers.

`edge_case_tables` is small on purpose and nasty on purpose: every row is there to break a
plausible-looking query. Two queries that agree on the big synthetic ledger can still disagree
here, and that disagreement is the point (README section 3, "Agreement is evidence, not proof").

`triangle_tables` produces the 3 x 3 paid triangle worked by hand in the README, so the
chain-ladder SQL can be checked against arithmetic you can do on paper.
"""

from __future__ import annotations

from datetime import date as d

LINES = [
    ("MOT", "Motor", "short"),
    ("HOM", "Home", "short"),
    ("LIA", "Liability", "long"),
    ("PET", "Pet", "short"),  # a line with policies but no claims at all
]


def edge_case_tables() -> dict[str, list[tuple]]:
    policies = [
        (1, "MOT", "North", d(2025, 1, 1), d(2026, 1, 1), 600.00),
        (2, "MOT", "London", d(2025, 2, 1), d(2026, 2, 1), 750.00),
        (3, "HOM", "Wales", d(2025, 1, 15), d(2026, 1, 15), 380.00),
        (4, "LIA", "South", d(2024, 3, 1), d(2025, 3, 1), 2_000.00),
        (5, "PET", "Scotland", d(2025, 4, 1), d(2026, 4, 1), 220.00),
    ]
    claims = [
        # 101 and 102 tie exactly for the largest motor claim (500.00 each)
        (101, 1, d(2025, 3, 3), d(2025, 3, 4), "closed"),
        (102, 2, d(2025, 5, 9), d(2025, 5, 9), "closed"),
        # 103: a motor claim paid 900 then 400 recovered: net 500, also a tie if you net it
        (103, 1, d(2025, 6, 1), d(2025, 6, 2), "closed"),
        # 104: open, reported, nothing paid yet
        (104, 2, d(2025, 11, 20), d(2025, 11, 25), "open"),
        # 105: home claim, several payments on the same day
        (105, 3, d(2025, 2, 10), d(2025, 2, 11), "closed"),
        # 106: liability accident in 2024, reported 2024, paid in 2024 and in 2025
        (106, 4, d(2024, 12, 20), d(2024, 12, 30), "open"),
        # 107: closed without any payment (a nil claim)
        (107, 3, d(2025, 8, 1), d(2025, 8, 3), "closed"),
    ]
    payments = [
        (1, 101, d(2025, 3, 20), 500.00),
        (2, 102, d(2025, 5, 30), 200.00),
        (3, 102, d(2025, 6, 30), 300.00),
        (4, 103, d(2025, 6, 10), 900.00),
        (5, 103, d(2025, 9, 1), -400.00),
        (6, 105, d(2025, 2, 20), 120.00),
        (7, 105, d(2025, 2, 20), 80.00),
        (8, 106, d(2024, 12, 31), 1_000.00),
        (9, 106, d(2025, 4, 1), 2_500.00),
    ]
    return {"lines": LINES, "policies": policies, "claims": claims, "payments": payments}


def triangle_tables() -> dict[str, list[tuple]]:
    """One claim per accident year 2023-2025, paid so the cumulative triangle is

    AY    dev1  dev2  dev3
    2023   100   150   165
    2024   200   280
    2025   300
    """
    policies = [
        (1, "LIA", "North", d(2023, 1, 1), d(2024, 1, 1), 1_000.00),
        (2, "LIA", "North", d(2024, 1, 1), d(2025, 1, 1), 1_000.00),
        (3, "LIA", "North", d(2025, 1, 1), d(2026, 1, 1), 1_000.00),
    ]
    claims = [
        (1, 1, d(2023, 3, 1), d(2023, 3, 5), "open"),
        (2, 2, d(2024, 3, 1), d(2024, 3, 5), "open"),
        (3, 3, d(2025, 3, 1), d(2025, 3, 5), "open"),
    ]
    payments = [
        (1, 1, d(2023, 6, 1), 100.00),
        (2, 1, d(2024, 6, 1), 50.00),
        (3, 1, d(2025, 6, 1), 15.00),
        (4, 2, d(2024, 6, 1), 200.00),
        (5, 2, d(2025, 6, 1), 80.00),
        (6, 3, d(2025, 6, 1), 300.00),
    ]
    return {"lines": LINES[:3], "policies": policies, "claims": claims, "payments": payments}
