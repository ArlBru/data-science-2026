"""Command line: `uv run floodwatch 1491TH --hours 24` (live) or `uv run floodwatch --demo`.

Exit codes follow the usual convention: 0 = fine, 1 = the API let us down, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta

from floodwatch.client import FloodAPIError, FloodClient
from floodwatch.demo import DEMO_NOW, DEMO_STATION, demo_transport
from floodwatch.summary import format_summary, summarise

ATTRIBUTION = (
    "This uses Environment Agency flood and river level data from the real-time data API (Beta)."
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="floodwatch",
        description="Summarise recent river levels at an Environment Agency monitoring station.",
    )
    p.add_argument("station", nargs="?", help="station reference, e.g. 1491TH")
    p.add_argument("--hours", type=float, default=24, help="look-back window (default 24)")
    p.add_argument("--trend-hours", type=float, default=3, help="window for the trend (default 3)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a text report")
    p.add_argument("--demo", action="store_true", help="use the built-in synthetic station offline")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.hours <= 0 or args.trend_hours <= 0:
        parser.error("--hours and --trend-hours must be positive")
    if args.demo:
        station_id, now, transport = args.station or DEMO_STATION, DEMO_NOW, demo_transport()
    elif args.station:
        station_id, now, transport = args.station, datetime.now(UTC), None
    else:
        parser.error("give a station reference, or use --demo")

    try:
        with FloodClient(transport=transport) as client:
            station = client.station(station_id)
            readings, skipped = client.readings(station_id, since=now - timedelta(hours=args.hours))
        summary = summarise(station, readings, skipped, trend_window_h=args.trend_hours)
    except (FloodAPIError, ValueError) as exc:
        print(f"floodwatch: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(summary.to_dict(), indent=2))
    else:
        print(format_summary(summary))
        if not args.demo:
            print(f"\n{ATTRIBUTION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
