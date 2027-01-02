"""uv run python -m crashcourse [--csv FILE] [--rows N] [--live]

Cleans a year of collisions in three engines, checks they agree, times them, then runs the
extraction check. Without --csv it writes a synthetic year to a temporary folder; with
--csv it uses your download of the real DfT file (see the chapter README).
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from crashcourse import (
    PAGES,
    SAMPLE_EXTRACTIONS,
    disagreements,
    run_extraction_check,
    time_engines,
    write_raw_csv,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crashcourse", description=__doc__)
    parser.add_argument("--csv", type=Path, help="a DfT collisions CSV (default: synthetic)")
    parser.add_argument("--rows", type=int, default=200_000, help="synthetic rows to write")
    parser.add_argument("--repeats", type=int, default=3, help="timed runs per engine")
    parser.add_argument("--live", action="store_true", help="extract with a live model")
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory() as tmp:
        path = args.csv or write_raw_csv(Path(tmp) / "collisions.csv", n=args.rows)
        print(f"data: {path} ({path.stat().st_size / 1e6:.1f} MB)\n")
        problems = disagreements(path)
        print("three engines agree" if not problems else "\n".join(problems))
        print(time_engines(path, repeats=args.repeats))

    if args.live:
        from crashcourse.llm import LLMExtractor

        extractor = LLMExtractor()
        answers = {page.id: extractor.extract(page.html) for page in PAGES}
        print(f"\nextractions by {extractor.model}")
    else:
        answers = SAMPLE_EXTRACTIONS
        print("\nextractions: the hand-written samples (use --live for a real model)")
    report = run_extraction_check(PAGES, answers)
    print(report)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
