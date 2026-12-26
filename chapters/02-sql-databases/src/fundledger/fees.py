"""The fee engine in plain Python: the reference the SQL version is checked against.

One share class, month by month. With opening NAV per share N_{m-1}, gross return r_m,
management fee rate a (per year) and performance fee rate p:

    P_m   = N_{m-1} (1 + r_m) - N_{m-1} a / 12      value per share before the performance fee
    Phi_m = p * max(0, P_m - H_{m-1})                performance fee, only above the high-water mark
    N_m   = P_m - Phi_m                              closing NAV per share
    H_m   = max(H_{m-1}, N_m) = max_{k <= m} N_k     the high-water mark (H_0 = N_0)

N_m depends on the fee, and the fee depends on H_{m-1}, which depends on earlier fees: so the NAV
is a recursion, not a single aggregate. Once the NAVs exist, H is simply their running maximum.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class FeeMonth:
    opening_nav: float
    gross_return: float
    mgmt_fee: float  # per share
    perf_fee: float  # per share
    nav: float  # closing NAV per share
    hwm: float  # high-water mark after this month

    @property
    def drawdown(self) -> float:
        """How far below the high-water mark the NAV sits: 0 at a new high, negative below it."""
        return self.nav / self.hwm - 1

    @property
    def net_return(self) -> float:
        return self.nav / self.opening_nav - 1


def nav_path(
    gross_returns: Sequence[float],
    mgmt_fee_rate: float,
    perf_fee_rate: float,
    initial_nav: float = 100.0,
) -> list[FeeMonth]:
    """Run the fee engine over a sequence of monthly gross returns."""
    if initial_nav <= 0:
        raise ValueError("initial_nav must be positive")
    if not 0 <= mgmt_fee_rate <= 0.05 or not 0 <= perf_fee_rate <= 0.5:
        raise ValueError("fee rates out of range: management 0-5 %, performance 0-50 %")
    out: list[FeeMonth] = []
    nav, hwm = initial_nav, initial_nav
    for r in gross_returns:
        if r <= -1:
            raise ValueError(f"a gross return of {r} would wipe out the fund")
        mgmt = nav * mgmt_fee_rate / 12
        pre = nav * (1 + r) - mgmt
        perf = perf_fee_rate * max(0.0, pre - hwm)
        closing = pre - perf
        hwm = max(hwm, closing)
        out.append(FeeMonth(nav, r, mgmt, perf, closing, hwm))
        nav = closing
    return out
