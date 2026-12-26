"""uv run python -m claimsledger [--live]: run the text-to-SQL check and print the report."""

from __future__ import annotations

import argparse

from claimsledger import (
    QUESTIONS,
    SAMPLE_CANDIDATES,
    checking_databases,
    describe_schema,
    run_benchmark,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="claimsledger", description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="ask a live model (needs ANTHROPIC_API_KEY)"
    )
    args = parser.parse_args(argv)
    databases = checking_databases()

    if args.live:
        from claimsledger.llm import LLMSqlWriter

        writer = LLMSqlWriter()
        schema_text = describe_schema(databases["synthetic"])
        candidates = {q.id: writer.write_sql(q.text, schema_text) for q in QUESTIONS}
        print(f"candidates written by {writer.model}\n")
    else:
        candidates = SAMPLE_CANDIDATES
        print("candidates: the hand-written samples (use --live for a real model)\n")

    report = run_benchmark(QUESTIONS, candidates, databases)
    print(report)
    return 0 if report.passed == len(report.verdicts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
