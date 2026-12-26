"""A synthetic UK claims ledger: invented policies, claims and payments with realistic shapes.

Nothing here is real data. The shapes are what matter for the lessons:
- three lines of business with very different "tails" (how long claims take to pay out);
- claims are reported late, and some are not reported at all by the valuation date (IBNR:
  incurred but not reported), so they are simply missing from the ledger;
- some claims close with no payment ("nil" claims), some motor claims get money back
  (negative payments: recoveries from the other driver's insurer);
- everything after the valuation date is cut off, exactly like a real snapshot.

Same seed, same ledger, on every machine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import polars as pl

from claimsledger.schema import VALUATION_DATE


@dataclass(frozen=True)
class LineProfile:
    code: str
    name: str
    tail: str
    share: float  # share of policies
    premium_median: float
    frequency: float  # expected claims per policy-year
    report_lag_days: float  # mean delay from accident to report
    nil_rate: float  # share of claims closed without payment
    extra_payments: float  # mean number of payments after the first
    settle_days: float  # mean time from report to final payment
    severity_median: float  # median total cost of a paid claim
    recovery_rate: float  # share of paid claims with money recovered later


PROFILES = (
    LineProfile("MOT", "Motor", "short", 0.5, 650, 0.12, 12, 0.10, 1.0, 200, 2_500, 0.08),
    LineProfile("HOM", "Home", "short", 0.3, 400, 0.08, 20, 0.15, 1.0, 250, 3_000, 0.0),
    LineProfile("LIA", "Liability", "long", 0.2, 1_800, 0.05, 150, 0.25, 2.5, 1_100, 15_000, 0.0),
)
REGIONS = ("North", "Midlands", "London", "South", "Scotland", "Wales")
FIRST_START = date(2021, 1, 1)
LAST_START = date(2025, 6, 30)


def synthetic_ledger(
    seed: int = 2026, n_policies: int = 8_000, valuation: str = VALUATION_DATE
) -> dict[str, pl.DataFrame]:
    """Generate the four tables as Polars frames, ready for build_ledger."""
    rng = np.random.default_rng(seed)
    cutoff = date.fromisoformat(valuation)
    span = (LAST_START - FIRST_START).days

    lines = pl.DataFrame(
        [(p.code, p.name, p.tail) for p in PROFILES],
        schema=["line_code", "line_name", "tail"],
        orient="row",
    )
    policies, claims, payments = [], [], []
    shares = np.array([p.share for p in PROFILES])

    for policy_id in range(1, n_policies + 1):
        prof = PROFILES[rng.choice(len(PROFILES), p=shares / shares.sum())]
        start = FIRST_START + timedelta(days=int(rng.integers(0, span + 1)))
        end = start + timedelta(days=365)
        premium = round(float(prof.premium_median * rng.lognormal(0, 0.35)), 2)
        region = REGIONS[rng.integers(len(REGIONS))]
        policies.append((policy_id, prof.code, region, start, end, premium))

        for _ in range(rng.poisson(prof.frequency)):
            loss = start + timedelta(days=int(rng.integers(0, 365)))
            report = loss + timedelta(days=int(rng.exponential(prof.report_lag_days)))
            # Draw the claim's whole future first, so every valuation date sees the same world:
            # a later valuation only reveals more of it (the notebook uses this to check the
            # chain ladder against the "truth").
            events = _payment_schedule(rng, prof, report)
            nil_close = report + timedelta(days=int(rng.exponential(60)))
            if report > cutoff:  # not reported yet: invisible to the insurer (IBNR)
                continue
            claim_id = len(claims) + 1
            settled = max([nil_close] + [d for d, _ in events])
            status = "closed" if settled <= cutoff else "open"
            claims.append((claim_id, policy_id, loss, report, status))
            for paid, amount in events:
                if paid <= cutoff:
                    payments.append((len(payments) + 1, claim_id, paid, amount))

    return {
        "lines": lines,
        "policies": pl.DataFrame(
            policies,
            schema=["policy_id", "line_code", "region", "start_date", "end_date", "premium"],
            orient="row",
        ),
        "claims": pl.DataFrame(
            claims,
            schema=["claim_id", "policy_id", "loss_date", "report_date", "status"],
            orient="row",
        ),
        "payments": pl.DataFrame(
            payments, schema=["payment_id", "claim_id", "paid_date", "amount"], orient="row"
        ),
    }


def _payment_schedule(
    rng: np.random.Generator, prof: LineProfile, report: date
) -> list[tuple[date, float]]:
    """All the payments a claim will ever have (some fall after the valuation date)."""
    if rng.random() < prof.nil_rate:
        return []
    n = 1 + int(rng.poisson(prof.extra_payments))
    total = prof.severity_median * rng.lognormal(0, 1.0)
    settle = rng.exponential(prof.settle_days)
    days = np.sort(rng.uniform(0, settle, size=n))
    days[-1] = settle  # the last payment settles the claim
    shares = rng.dirichlet(np.ones(n))
    events = [
        (report + timedelta(days=int(d)), max(1.0, round(float(total * s), 2)))
        for d, s in zip(days, shares, strict=True)
    ]
    if rng.random() < prof.recovery_rate:
        back = round(float(total * rng.uniform(0.2, 0.5)), 2)
        when = events[-1][0] + timedelta(days=int(rng.integers(30, 200)))
        events.append((when, -back))
    return events
