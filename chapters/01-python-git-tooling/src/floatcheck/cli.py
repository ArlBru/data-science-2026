"""Command line: price an insurance book's float with live US Treasury rates.

    uv run floatcheck --loss-ratio 0.70 --expense-ratio 0.32 --float-ratio 1.5
    uv run floatcheck --demo --quota-share 0.3 --ceding-commission 0.35 --json

Exit codes: 0 = fine, 1 = the API let us down, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from floatcheck.client import FiscalDataClient, FiscalDataError
from floatcheck.demo import DEMO_LATEST, demo_transport
from floatcheck.economics import Book, evaluate, quota_share
from floatcheck.trend import classify_trend, rate_trend

SOURCE = "Source: U.S. Treasury, Fiscal Data, Average Interest Rates on U.S. Treasury Securities."


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="floatcheck",
        description="How much does investing the float change an insurer's break-even?",
    )
    p.add_argument("--security", default="Treasury Notes", help="default: 'Treasury Notes'")
    p.add_argument("--months", type=int, default=24, help="rate history to fetch (default 24)")
    p.add_argument("--loss-ratio", type=float, default=0.70, help="claims / premium (0.70)")
    p.add_argument("--expense-ratio", type=float, default=0.32, help="expenses / premium (0.32)")
    p.add_argument("--float-ratio", type=float, default=1.5, help="float / premium (1.5)")
    p.add_argument("--quota-share", type=float, default=0.0, help="share ceded to a reinsurer")
    p.add_argument("--ceding-commission", type=float, default=0.0, help="on ceded premium")
    p.add_argument("--json", action="store_true", help="print JSON instead of a text report")
    p.add_argument("--demo", action="store_true", help="use built-in synthetic rates, offline")
    return p


def start_of_window(latest: date, months: int) -> date:
    """First day of the month `months - 1` months before `latest` (a window of `months`)."""
    index = latest.year * 12 + latest.month - 1 - (months - 1)
    return date(index // 12, index % 12 + 1, 1)


def pct(x: float) -> str:
    return f"{100 * x:+.1f}%"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 2 <= args.months <= 600:
        parser.error("--months must be between 2 and 600")
    try:
        gross = Book(args.loss_ratio, args.expense_ratio, args.float_ratio)
        book = quota_share(gross, args.quota_share, args.ceding_commission)
    except ValueError as exc:
        parser.error(str(exc))

    today = DEMO_LATEST if args.demo else date.today()
    since = start_of_window(today, args.months)
    try:
        with FiscalDataClient(transport=demo_transport() if args.demo else None) as client:
            points, skipped = client.average_rates(args.security, since)
    except FiscalDataError as exc:
        print(f"floatcheck: {exc}", file=sys.stderr)
        return 1

    latest = points[-1]
    slope = rate_trend(points)
    result = evaluate(book, latest.rate_pct / 100)
    report = {
        "security": args.security,
        "demo": args.demo,
        "months": len(points),
        "skipped": skipped,
        "first_month": points[0].month.isoformat(),
        "latest_month": latest.month.isoformat(),
        "latest_rate_pct": latest.rate_pct,
        "trend_pp_per_year": slope,
        "trend": classify_trend(slope) if slope is not None else "unknown",
        "quota_share": args.quota_share,
        "net_book": {
            "loss_ratio": book.loss_ratio,
            "expense_ratio": book.expense_ratio,
            "float_ratio": book.float_ratio,
        },
        **result.to_dict(),
    }
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    label = " (synthetic demo)" if args.demo else ""
    trend = f"{report['trend']} ({slope:+.2f} pp/yr)" if slope is not None else "unknown"
    lines = [
        f"{args.security}: average interest rate{label}",
        f"  history  : {len(points)} months ({skipped} skipped)  "
        f"{points[0].month:%Y-%m} → {latest.month:%Y-%m}",
        f"  latest   : {latest.rate_pct:.2f}%   trend: {trend}",
        "",
        "Book, per 100 of net premium"
        + (f" (after ceding {args.quota_share:.0%} quota share)" if args.quota_share else ""),
        f"  combined ratio      : {100 * result.combined_ratio:.1f}%  "
        f"(loss {100 * book.loss_ratio:.1f}% + expense {100 * book.expense_ratio:.1f}%)",
        f"  underwriting margin : {pct(result.underwriting_margin)}",
        f"  investment on float : {pct(result.investment_margin)}   "
        f"(float {book.float_ratio:g}× premium at {latest.rate_pct:.2f}%)",
        f"  operating margin    : {pct(result.operating_margin)}",
        f"  break-even combined : {100 * result.breakeven_combined_ratio:.1f}%",
    ]
    print("\n".join(lines))
    if not args.demo:
        print(f"\n{SOURCE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
