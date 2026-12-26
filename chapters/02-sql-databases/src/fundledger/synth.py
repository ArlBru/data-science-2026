"""A synthetic hedge fund: invented returns, share classes, investors and their flows.

Nothing here is real data, and the fund is not a real fund. The shapes are what matter:
- a good 2021, a bad 2022 (so the high-water mark bites), then a long recovery;
- three share classes with different fee terms, one launched in the middle of the drawdown;
- investors who arrive at different times, top up, partly redeem, or leave entirely.

Same seed, same fund, on every machine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import polars as pl

from fundledger.fees import nav_path
from fundledger.schema import VALUATION_MONTH

FIRST_MONTH = date(2021, 1, 1)


@dataclass(frozen=True)
class ShareClass:
    code: str
    name: str
    launch: date
    mgmt: float
    perf: float


CLASSES = (
    ShareClass("A", "Class A (2 and 20)", date(2021, 1, 1), 0.02, 0.20),
    ShareClass("F", "Founders (1 and 10, closed mid-2021)", date(2021, 1, 1), 0.01, 0.10),
    ShareClass("I", "Institutional (1.5 and 15)", date(2022, 7, 1), 0.015, 0.15),
)
INVESTOR_TYPES = ("individual", "family office", "pension", "endowment", "fund of funds")
TYPE_SHARES = (0.35, 0.25, 0.15, 0.10, 0.15)
TICKET_MEDIAN = {  # typical first subscription, USD
    "individual": 500_000,
    "family office": 3_000_000,
    "pension": 15_000_000,
    "endowment": 10_000_000,
    "fund of funds": 5_000_000,
}
DOMICILES = ("GB", "US", "CH", "SG", "AE", "LU", "DE")
FOUNDERS_CLOSE = date(2021, 7, 1)  # no new founders investors from this month


def months_between(first: date, last: date) -> list[date]:
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def gross_returns(rng: np.random.Generator, months: list[date]) -> list[float]:
    """Monthly gross returns with three regimes: strong, drawdown, recovery."""
    out = []
    for mo in months:
        mu, sd = (
            (0.012, 0.025)
            if mo.year == 2021
            else (-0.012, 0.04)
            if mo.year == 2022
            else (0.009, 0.025)
        )
        out.append(round(float(max(-0.5, rng.normal(mu, sd))), 6))
    return out


def synthetic_ledger(
    seed: int = 2026, n_investors: int = 150, valuation: str = VALUATION_MONTH
) -> dict[str, pl.DataFrame]:
    """Generate the four tables as Polars frames, ready for build_ledger."""
    rng = np.random.default_rng(seed)
    months = months_between(FIRST_MONTH, date.fromisoformat(valuation))
    returns = gross_returns(rng, months)
    index = {m: i for i, m in enumerate(months)}

    # opening NAV per share of each class in each month, from the reference fee engine
    opening: dict[str, dict[date, float]] = {}
    for c in CLASSES:
        start = index[c.launch]
        path = nav_path(returns[start:], c.mgmt, c.perf)
        opening[c.code] = {months[start + k]: p.opening_nav for k, p in enumerate(path)}

    investors, flows = [], []
    for investor_id in range(1, n_investors + 1):
        kind = INVESTOR_TYPES[rng.choice(len(INVESTOR_TYPES), p=TYPE_SHARES)]
        investors.append((investor_id, kind, DOMICILES[rng.integers(len(DOMICILES))]))
        join = months[int(rng.integers(0, len(months) - 3))]
        institutional = kind in ("pension", "endowment", "fund of funds")
        if institutional:
            code = "I" if join >= CLASSES[2].launch else "A"
        elif join < FOUNDERS_CLOSE and rng.random() < 0.6:
            code = "F"
        else:
            code = "A"
        ticket = TICKET_MEDIAN[kind] * rng.lognormal(0, 0.6)
        amount = float(round(ticket, -3))
        units = amount / opening[code][join]
        flows.append((investor_id, code, join, amount, False))

        for month in months[index[join] + 1 :]:
            nav = opening[code][month]
            u = rng.random()
            if u < 0.006:  # leaves entirely
                flows.append((investor_id, code, month, None, True))
                break
            if u < 0.018:  # partial redemption: 10-50 % of the account
                cash = float(round(units * nav * rng.uniform(0.1, 0.5), -3))
                if cash > 0:
                    flows.append((investor_id, code, month, -cash, False))
                    units -= cash / nav
            elif u < 0.038:  # top-up
                cash = float(round(TICKET_MEDIAN[kind] * rng.lognormal(-1.0, 0.6), -3))
                if cash > 0:
                    flows.append((investor_id, code, month, cash, False))
                    units += cash / nav

    flows.sort(key=lambda f: (f[2], f[0], f[1]))
    return {
        "share_classes": pl.DataFrame(
            [(c.code, c.name, c.launch, 100.0, c.mgmt, c.perf) for c in CLASSES],
            schema=[
                "class_code",
                "class_name",
                "launch_month",
                "initial_nav",
                "mgmt_fee_rate",
                "perf_fee_rate",
            ],
            orient="row",
        ),
        "investors": pl.DataFrame(
            investors, schema=["investor_id", "investor_type", "domicile"], orient="row"
        ),
        "fund_returns": pl.DataFrame(
            {"month": months, "gross_return": returns},
            schema={"month": pl.Date, "gross_return": pl.Float64},
        ),
        "flows": pl.DataFrame(
            [(i + 1, *f) for i, f in enumerate(flows)],
            schema={
                "flow_id": pl.Int64,
                "investor_id": pl.Int64,
                "class_code": pl.String,
                "deal_month": pl.Date,
                "amount": pl.Float64,
                "full_redemption": pl.Boolean,
            },
            orient="row",
        ),
    }
