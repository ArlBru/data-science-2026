"""The insurance business model in four lines of algebra.

All ratios are fractions of earned premium (0.70 means 70 %):

    combined ratio        CR  = L + E            (loss ratio + expense ratio)
    underwriting margin       = 1 - CR
    investment margin         = f * y            (float ratio x investment yield)
    operating margin      m   = (1 - CR) + f * y
    break-even CR         CR* = 1 + f * y        (the CR at which m = 0)

The float ratio f is the average money held for policyholders (unearned premium plus
claims reserves) divided by a year's premium. Short-tail lines such as motor have small
f; long-tail lines such as liability, where claims take years to settle, have large f.

Deliberately left out: tax, capital gains and losses, and the return on the insurer's own
capital. They matter in real accounts, and the exercises come back to them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Book:
    """One book of business, per unit of earned premium."""

    loss_ratio: float
    expense_ratio: float
    float_ratio: float

    def __post_init__(self) -> None:
        for name in ("loss_ratio", "expense_ratio", "float_ratio"):
            value = getattr(self, name)
            if not 0 <= value <= 10:
                raise ValueError(f"{name} must be between 0 and 10 (a fraction), got {value}")

    @property
    def combined_ratio(self) -> float:
        return self.loss_ratio + self.expense_ratio


@dataclass(frozen=True)
class BookResult:
    combined_ratio: float
    underwriting_margin: float
    investment_margin: float
    operating_margin: float
    breakeven_combined_ratio: float
    yield_used: float

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate(book: Book, yield_: float) -> BookResult:
    """Margins for `book` when the float earns `yield_` (a fraction: 0.035 = 3.5 %)."""
    if not -0.05 <= yield_ <= 0.5:
        raise ValueError(f"yield must be a fraction such as 0.035, got {yield_}")
    cr = book.combined_ratio
    investment = book.float_ratio * yield_
    return BookResult(
        combined_ratio=cr,
        underwriting_margin=1 - cr,
        investment_margin=investment,
        operating_margin=(1 - cr) + investment,
        breakeven_combined_ratio=1 + investment,
        yield_used=yield_,
    )


def quota_share(book: Book, share: float, ceding_commission: float) -> Book:
    """The insurer's net book after ceding `share` of everything to a reinsurer.

    The reinsurer takes `share` of premium and of losses, and pays back a ceding commission
    (a fraction of the ceded premium) to cover the insurer's acquisition costs. Per unit of
    *net* premium (1 - share):

        net loss ratio    = L                                (losses shrink with premium)
        net expense ratio = (E - share * commission) / (1 - share)

    Simplification: the float shrinks in proportion to premium, so f is unchanged.
    """
    if not 0 <= share < 1:
        raise ValueError(f"share must be in [0, 1), got {share}")
    if not 0 <= ceding_commission <= 1:
        raise ValueError(f"ceding_commission must be in [0, 1], got {ceding_commission}")
    net_expense = (book.expense_ratio - share * ceding_commission) / (1 - share)
    return Book(
        loss_ratio=book.loss_ratio,
        expense_ratio=max(net_expense, 0.0),
        float_ratio=book.float_ratio,
    )
