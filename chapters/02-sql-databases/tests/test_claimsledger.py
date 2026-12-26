"""Tests for the chapter 2 project. No network, no files outside pytest's tmp_path."""

import json
from datetime import date
from itertools import pairwise

import duckdb
import httpx
import polars as pl
import pytest

from claimsledger import (
    QUESTIONS,
    SAMPLE_CANDIDATES,
    Question,
    UnsafeQuery,
    build_ledger,
    chain_ladder,
    check_candidate,
    checking_databases,
    compare_rows,
    describe_schema,
    edge_case_tables,
    export_parquet,
    extract_sql,
    guard,
    integrity_problems,
    largest_claims,
    link_ratios,
    lock_down,
    monthly_reported,
    paid_triangle,
    run_benchmark,
    running_paid,
    synthetic_ledger,
    triangle_tables,
    triangle_wide,
)
from claimsledger.__main__ import main
from claimsledger.llm import API_URL, LLMSqlWriter


@pytest.fixture(scope="module")
def synthetic():
    return build_ledger(synthetic_ledger())


@pytest.fixture
def edge():
    return build_ledger(edge_case_tables())


@pytest.fixture(scope="module")
def databases():
    return checking_databases()


# --- schema: impossible rows are impossible --------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO payments VALUES (99, 999, DATE '2025-05-01', 10.00)",  # no such claim
        "INSERT INTO payments VALUES (99, 101, DATE '2025-05-01', 0.00)",  # zero amount
        "INSERT INTO claims VALUES (999, 1, DATE '2025-05-02', DATE '2025-05-01', 'open')",
        "INSERT INTO claims VALUES (999, 1, DATE '2025-05-01', DATE '2025-05-02', 'pending')",
        "INSERT INTO policies VALUES (99, 'MOT', 'North', DATE '2025-01-01', DATE '2026-01-01', 0)",
        "INSERT INTO policies VALUES (99, 'XXX', 'North', DATE '2025-01-01', DATE '2026-01-01', 9)",
        "INSERT INTO payments VALUES (1, 101, DATE '2025-05-01', 10.00)",  # duplicate key
    ],
)
def test_constraints_reject_impossible_rows(edge, sql):
    with pytest.raises(duckdb.ConstraintException):
        edge.execute(sql)


def test_money_is_exact_decimal(edge):
    total, dtype = edge.sql("SELECT sum(amount), typeof(sum(amount)) FROM payments").fetchall()[0]
    assert str(total) == "5200.00"
    assert dtype.startswith("DECIMAL")


def test_describe_schema_reads_the_live_catalog(edge):
    text = describe_schema(edge)
    assert "TABLE payments" in text
    assert "negative = a recovery received" in text
    assert "payments(claim_id) -> claims(claim_id)" in text
    edge.execute("ALTER TABLE claims ADD COLUMN handler VARCHAR")
    assert "handler VARCHAR" in describe_schema(edge)


def test_integrity_checks_find_cross_table_problems(edge):
    assert integrity_problems(edge) == []
    edge.execute("INSERT INTO claims VALUES (900, 5, DATE '2027-01-01', DATE '2027-01-02', 'open')")
    edge.execute("INSERT INTO payments VALUES (900, 107, DATE '2025-07-01', 5.00)")
    problems = set(integrity_problems(edge))
    assert ("loss outside cover", 900) in problems
    assert ("after valuation date", 900) in problems
    assert ("paid before reported", 900) in problems


# --- the synthetic ledger ---------------------------------------------------------------------


def test_synthetic_ledger_is_reproducible_and_clean(synthetic):
    a, b = synthetic_ledger(seed=7, n_policies=500), synthetic_ledger(seed=7, n_policies=500)
    assert all(a[t].equals(b[t]) for t in a)
    assert integrity_problems(synthetic) == []


def test_synthetic_ledger_has_the_awkward_cases_the_lessons_need(synthetic):
    recoveries = synthetic.sql("SELECT count(*) FROM payments WHERE amount < 0").fetchall()[0][0]
    nil_claims = synthetic.sql(
        "SELECT count(*) FROM claims c WHERE NOT EXISTS "
        "(SELECT 1 FROM payments p WHERE p.claim_id = c.claim_id)"
    ).fetchall()[0][0]
    lag = dict(
        synthetic.sql(
            "SELECT l.tail, avg(c.report_date - c.loss_date) FROM claims c "
            "JOIN policies USING (policy_id) JOIN lines l USING (line_code) GROUP BY 1"
        ).fetchall()
    )
    assert recoveries > 0
    assert nil_claims > 0
    assert lag["long"] > 3 * lag["short"]  # liability is reported much later


def test_a_later_valuation_reveals_more_of_the_same_world():
    now = synthetic_ledger(n_policies=1_000)
    later = synthetic_ledger(n_policies=1_000, valuation="2040-12-31")
    assert now["policies"].equals(later["policies"])
    seen_now = now["claims"].select("policy_id", "loss_date", "report_date")
    seen_later = later["claims"].select("policy_id", "loss_date", "report_date")
    assert seen_now.join(seen_later, on=seen_now.columns, how="anti").height == 0
    assert later["claims"].height > now["claims"].height  # IBNR claims appear later


# --- window functions --------------------------------------------------------------------------


def test_running_total_nets_recoveries_and_handles_same_day_payments(edge):
    runs = running_paid(edge)
    c103 = runs.filter(pl.col("claim_id") == 103)
    assert [float(x) for x in c103["paid_to_date"]] == [900.0, 500.0]
    assert c103["days_since_previous"].to_list() == [None, 83]
    c105 = runs.filter(pl.col("claim_id") == 105)  # two payments on the same day
    assert [float(x) for x in c105["paid_to_date"]] == [120.0, 200.0]
    assert c105["payment_no"].to_list() == [1, 2]


def test_the_default_range_frame_lumps_same_day_payments_together(edge):
    # What happens without an explicit ROWS frame and without a tie-breaker in ORDER BY:
    sql = """SELECT sum(amount) OVER (PARTITION BY claim_id ORDER BY paid_date)
             FROM payments WHERE claim_id = 105 ORDER BY payment_id"""
    assert [float(r[0]) for r in edge.sql(sql).fetchall()] == [200.0, 200.0]


def test_monthly_counts_have_no_gaps_and_a_true_three_month_average(edge):
    monthly = monthly_reported(edge)
    for _, group in monthly.group_by("line_code"):
        months = group.sort("month")["month"].to_list()
        gaps = {(b.year - a.year) * 12 + b.month - a.month for a, b in pairwise(months)}
        assert gaps == {1}
    mot = monthly.filter(pl.col("line_code") == "MOT").sort("month")
    # MOT reports: Mar 1, May 1, Jun 1, Nov 1 -> 3-month average in June = (0 + 1 + 1) / 3
    june = mot.filter(pl.col("month") == date(2025, 6, 1)).row(0, named=True)
    assert june["reported"] == 1
    assert june["moving_avg_3m"] == pytest.approx(2 / 3)
    assert monthly.filter(pl.col("line_code") == "PET")["reported"].sum() == 0


def test_largest_claims_break_ties_by_claim_id(edge):
    top = largest_claims(edge, n=2).filter(pl.col("line_code") == "MOT")
    assert top["claim_id"].to_list() == [101, 102]  # 101, 102 and 103 all net 500.00


# --- the paid triangle and the chain ladder ---------------------------------------------------


def test_triangle_matches_the_hand_worked_example():
    con = build_ledger(triangle_tables())
    wide = triangle_wide(paid_triangle(con))
    assert wide.rows() == [
        (2023, 100.0, 150.0, 165.0),
        (2024, 200.0, 280.0, None),
        (2025, 300.0, None, None),
    ]
    factors = link_ratios(con)
    assert factors["link_ratio"].to_list() == pytest.approx([430 / 300, 1.1])
    assert factors["cdf"].to_list() == pytest.approx([430 / 300 * 1.1, 1.1])
    ladder = chain_ladder(con)
    assert ladder["ultimate"].to_list() == pytest.approx([165.0, 308.0, 473.0])
    assert ladder["unpaid"].to_list() == pytest.approx([0.0, 28.0, 173.0])


def test_triangle_fills_empty_cells_with_zero_and_respects_the_valuation_year(edge):
    tri = paid_triangle(edge)
    assert tri.select("accident_year", "dev").rows() == [(2024, 1), (2024, 2), (2025, 1)]
    assert paid_triangle(edge, valuation_year=2024).height == 1
    assert paid_triangle(edge, line="PET").height == 0


def test_chain_ladder_on_the_synthetic_ledger_is_sane(synthetic):
    ladder = chain_ladder(synthetic, line="MOT")
    assert ladder["accident_year"].to_list() == [2021, 2022, 2023, 2024, 2025]
    assert ladder["unpaid"][0] == pytest.approx(0.0)  # oldest year: no factors left
    assert (ladder["cdf_to_ultimate"] >= 1.0).all()
    paid = synthetic.sql(
        "SELECT sum(amount)::DOUBLE FROM payments JOIN claims USING (claim_id) "
        "JOIN policies p USING (policy_id) WHERE p.line_code = 'MOT'"
    ).fetchall()[0][0]
    assert ladder["paid_to_date"].sum() == pytest.approx(paid)


def test_parquet_export_gives_the_same_answers(synthetic, tmp_path):
    paths = export_parquet(synthetic, tmp_path)
    con = duckdb.connect()
    for table, path in paths.items():
        con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{path.as_posix()}')")
    assert chain_ladder(con).equals(chain_ladder(synthetic))


# --- text-to-SQL: the guard ------------------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "select * from claims;",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "FROM claims SELECT claim_id",  # DuckDB's FROM-first syntax is still a SELECT
    ],
)
def test_guard_accepts_one_select(sql):
    assert guard(sql)


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("SELECT 1; DROP TABLE payments", "exactly one statement"),
        ("DELETE FROM claims WHERE status = 'open'", "only SELECT"),
        ("UPDATE payments SET amount = 0", "only SELECT"),
        ("COPY claims TO 'stolen.csv'", "only SELECT"),
        ("SELEC claim_id FROM claims", "does not parse"),
        ("", "exactly one statement"),
    ],
)
def test_guard_rejects_everything_else(sql, message):
    with pytest.raises(UnsafeQuery, match=message):
        guard(sql)


def test_locked_down_connection_cannot_read_files_or_unlock_itself(edge, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("password\nhunter2\n")
    lock_down(edge)
    with pytest.raises(duckdb.PermissionException):
        edge.sql(f"SELECT * FROM read_csv('{secret.as_posix()}')").fetchall()
    with pytest.raises(duckdb.Error):
        edge.execute("SET enable_external_access = true")
    assert edge.sql("SELECT count(*) FROM claims").fetchall()[0][0] == 7  # data still readable


# --- text-to-SQL: comparing results -------------------------------------------------------------


def test_compare_ignores_column_names_order_and_number_types():
    from decimal import Decimal

    ref = [("MOT", Decimal("10.50")), ("HOM", Decimal("3.00"))]
    assert compare_rows([("HOM", 3), ("MOT", 10.5)], ref) is None
    assert compare_rows([("HOM", 3), ("MOT", 10.5)], ref, ordered=True) is not None


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        ([("MOT", 10.5)], "1 rows, expected 2"),
        ([("MOT", 10.5, 1), ("HOM", 3.0, 1)], "3 columns, expected 2"),
        ([("MOT", 10.51), ("HOM", 3.0)], "row 2 differs"),
    ],
)
def test_compare_explains_mismatches(candidate, reason):
    assert reason in compare_rows(candidate, [("MOT", 10.5), ("HOM", 3.0)])


def test_every_reference_query_passes_its_own_check(databases):
    for q in QUESTIONS:
        assert check_candidate(q, q.reference_sql, databases).passed, q.id


def test_sample_candidates_fail_where_expected(databases):
    report = run_benchmark(QUESTIONS, SAMPLE_CANDIDATES, databases)
    outcome = {v.question_id: (v.passed, v.database) for v in report.verdicts}
    assert outcome == {
        "paid_by_line": (False, "edge cases"),
        "claims_reported_2025": (False, "synthetic"),
        "largest_claim_per_line": (False, "edge cases"),
        "days_to_first_payment": (True, None),
        "net_paid_in_2024": (False, "synthetic"),
        "open_unpaid_claims": (True, None),
    }
    assert report.passed == 2


def test_the_big_database_alone_would_have_passed_two_wrong_queries(databases):
    only_big = {"synthetic": databases["synthetic"]}
    report = run_benchmark(QUESTIONS, SAMPLE_CANDIDATES, only_big)
    assert report.passed == 4


def test_check_reports_guard_failures_and_sql_errors(databases):
    q = Question("q", "anything", "SELECT 1")
    assert check_candidate(q, "DROP TABLE claims", databases).stage == "guard"
    verdict = check_candidate(q, "SELECT no_such_column FROM claims", databases)
    assert (verdict.stage, verdict.passed) == ("error", False)
    missing = run_benchmark([q], {}, databases)
    assert missing.verdicts[0].detail == "no candidate query"


@pytest.mark.parametrize(
    "reply",
    [
        "```sql\nSELECT 1\n```",
        "Here you go:\n```SQL\nSELECT 1\n```\nThis counts rows.",
        "```\nSELECT 1\n```",
        "SELECT 1",
    ],
)
def test_extract_sql_from_model_replies(reply):
    assert extract_sql(reply) == "SELECT 1"


# --- the optional live model, with the network faked ---------------------------------------------


def test_llm_writer_sends_schema_and_question_and_extracts_sql():
    seen = {}

    def fake_api(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        reply = "```sql\nSELECT count(*) FROM claims\n```"
        return httpx.Response(200, json={"content": [{"type": "text", "text": reply}]})

    writer = LLMSqlWriter(api_key="test-key", model="m", transport=httpx.MockTransport(fake_api))
    sql = writer.write_sql("How many claims?", "TABLE claims\n  claim_id INTEGER")
    assert sql == "SELECT count(*) FROM claims"
    assert seen["url"] == API_URL
    assert seen["headers"]["x-api-key"] == "test-key"
    assert seen["body"]["model"] == "m"
    assert "TABLE claims" in seen["body"]["messages"][0]["content"]
    assert "How many claims?" in seen["body"]["messages"][0]["content"]


def test_llm_writer_needs_a_key_and_surfaces_http_errors(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        LLMSqlWriter()
    down = httpx.MockTransport(lambda request: httpx.Response(529, json={"error": "overloaded"}))
    writer = LLMSqlWriter(api_key="k", transport=down)
    with pytest.raises(httpx.HTTPStatusError):
        writer.write_sql("q", "schema")


def test_command_line_exits_1_when_any_candidate_fails(capsys):
    assert main([]) == 1
    out = capsys.readouterr().out
    assert "2/6 candidate queries match the reference" in out
