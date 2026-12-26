"""Tests for the chapter 2 project. No network, no files outside pytest's tmp_path."""

import json
from datetime import date
from itertools import pairwise

import duckdb
import httpx
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from fundledger import (
    QUESTIONS,
    SAMPLE_CANDIDATES,
    Question,
    UnsafeQuery,
    aum,
    build_ledger,
    check_candidate,
    checking_databases,
    compare_rows,
    describe_schema,
    drawdowns,
    edge_case_tables,
    export_parquet,
    extract_sql,
    fees_by_year,
    guard,
    integrity_problems,
    investor_statement,
    largest_investors,
    ledger_from_parquet,
    lock_down,
    monthly_flows,
    nav_history,
    nav_path,
    rolling_returns,
    run_benchmark,
    synthetic_ledger,
    underwater_spells,
    worked_example_tables,
)
from fundledger.__main__ import main
from fundledger.llm import API_URL, LLMSqlWriter
from fundledger.synth import CLASSES


@pytest.fixture(scope="module")
def tables():
    return synthetic_ledger()


@pytest.fixture(scope="module")
def synthetic(tables):
    return build_ledger(tables)


@pytest.fixture
def edge():
    return build_ledger(edge_case_tables())


@pytest.fixture
def worked():
    return build_ledger(worked_example_tables())


@pytest.fixture(scope="module")
def databases():
    return checking_databases()


# --- the fee engine, by hand and in Python ------------------------------------------------------


def test_python_fee_engine_matches_the_hand_worked_example():
    months = nav_path([0.10, -0.10, 0.15], mgmt_fee_rate=0.012, perf_fee_rate=0.20)
    assert [m.nav for m in months] == pytest.approx([107.92, 97.02008, 110.76485753600001])
    assert [m.perf_fee for m in months] == pytest.approx([1.98, 0.0, 0.711214384])
    assert [m.hwm for m in months] == pytest.approx([107.92, 107.92, 110.764857536])
    assert months[1].drawdown == pytest.approx(97.02008 / 107.92 - 1)


def test_no_performance_fee_until_the_high_water_mark_is_regained():
    # down 20 %, then up 20 %: still below the old high, so no performance fee at all
    months = nav_path([0.25, -0.20, 0.20], mgmt_fee_rate=0.0, perf_fee_rate=0.20)
    assert months[0].perf_fee > 0
    assert months[1].perf_fee == 0
    assert months[2].perf_fee == 0
    assert months[2].nav < months[0].hwm


@pytest.mark.parametrize(
    ("returns", "mgmt", "perf"), [([-1.0], 0.02, 0.2), ([0.01], 0.06, 0.2), ([0.01], 0.02, 0.6)]
)
def test_python_fee_engine_rejects_impossible_inputs(returns, mgmt, perf):
    with pytest.raises(ValueError):
        nav_path(returns, mgmt, perf)


def test_sql_fee_engine_matches_the_hand_worked_example(worked):
    nh = nav_history(worked)
    assert nh["nav"].to_list() == pytest.approx([107.92, 97.02008, 110.764857536])
    assert nh["mgmt_fee"].to_list() == pytest.approx([0.1, 0.10792, 0.09702008])
    assert nh["perf_fee"].to_list() == pytest.approx([1.98, 0.0, 0.711214384])


def test_sql_fee_engine_agrees_with_python_on_every_class(tables, synthetic):
    returns = tables["fund_returns"]["gross_return"].to_list()
    months = tables["fund_returns"]["month"].to_list()
    nh = nav_history(synthetic)
    for c in CLASSES:
        path = nav_path(returns[months.index(c.launch) :], c.mgmt, c.perf)
        sql = nh.filter(pl.col("class_code") == c.code)
        assert sql.height == len(path)
        assert sql["nav"].to_list() == pytest.approx([p.nav for p in path], rel=1e-12)
        assert sql["perf_fee"].to_list() == pytest.approx([p.perf_fee for p in path], abs=1e-9)


def test_high_water_mark_is_the_running_max_of_nav(synthetic):
    check = synthetic.sql(
        """
        SELECT count(*) FROM (
            SELECT hwm, greatest(100.0, max(nav) OVER (
                PARTITION BY class_code ORDER BY month ROWS UNBOUNDED PRECEDING)) AS running_max
            FROM nav_history
        ) WHERE abs(hwm - running_max) > 1e-9
        """
    ).fetchall()
    assert check == [(0,)]


def test_the_free_rider_pays_the_same_fee_for_a_much_bigger_gain(worked):
    statement_1 = investor_statement(worked, 1)
    statement_2 = investor_statement(worked, 2)
    march_1 = statement_1.filter(pl.col("month") == date(2025, 3, 1)).row(0, named=True)
    march_2 = statement_2.row(0, named=True)
    assert march_2["units_held"] == pytest.approx(10_000)  # 970,200.80 at 97.02008
    assert march_1["fees_paid"] == pytest.approx(march_2["fees_paid"])
    gain_2 = march_2["value"] - 970_200.80
    gain_1_in_march = march_1["value"] - 970_200.80  # investor 1 started March at the same value
    assert gain_1_in_march == pytest.approx(gain_2)
    assert statement_1["fees_to_date"][-1] == pytest.approx(
        1000 + 19800 + 1079.2 + 970.2008 + 7112.14384
    )


# --- schema: impossible rows are impossible ------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO flows VALUES (99, 999, 'A', DATE '2025-01-01', 10.00, false)",  # no investor
        "INSERT INTO flows VALUES (99, 1, 'Z', DATE '2025-01-01', 10.00, false)",  # no class
        "INSERT INTO flows VALUES (99, 1, 'A', DATE '2025-01-01', 0.00, false)",  # zero amount
        "INSERT INTO flows VALUES (99, 1, 'A', DATE '2025-01-01', 10.00, true)",  # full + amount
        "INSERT INTO flows VALUES (99, 1, 'A', DATE '2025-01-01', NULL, false)",  # no amount
        "INSERT INTO flows VALUES (99, 1, 'A', DATE '2025-01-15', 10.00, false)",  # not a 1st
        "INSERT INTO fund_returns VALUES (DATE '2025-07-01', -1.0)",  # wipe-out
        "INSERT INTO share_classes VALUES ('Z', 'z', DATE '2025-01-01', 100, 0.02, 0.9)",
        "INSERT INTO investors VALUES (9, 'hedge fund', 'GB')",  # not an allowed type
        "INSERT INTO flows VALUES (1, 1, 'A', DATE '2025-01-01', 10.00, false)",  # duplicate key
    ],
)
def test_constraints_reject_impossible_rows(edge, sql):
    with pytest.raises(duckdb.ConstraintException):
        edge.execute(sql)


def test_money_is_exact_decimal(edge):
    total, dtype = edge.sql("SELECT sum(amount), typeof(sum(amount)) FROM flows").fetchall()[0]
    assert str(total) == "4950000.00"
    assert dtype.startswith("DECIMAL")


def test_describe_schema_reads_the_live_catalog(edge):
    text = describe_schema(edge)
    assert "TABLE flows" in text
    assert "VIEW nav_history" in text
    assert "NULL for a full redemption" in text
    assert "USD PER SHARE" in text
    assert "flows(investor_id) -> investors(investor_id)" in text
    edge.execute("ALTER TABLE investors ADD COLUMN relationship_manager VARCHAR")
    assert "relationship_manager VARCHAR" in describe_schema(edge)


def test_integrity_checks_find_cross_row_problems(edge):
    assert integrity_problems(edge) == []
    edge.execute("INSERT INTO flows VALUES (20, 4, 'I', DATE '2025-06-01', 5000, false)")
    edge.execute("INSERT INTO flows VALUES (21, 5, 'S', DATE '2025-02-01', 5000, false)")
    edge.execute("INSERT INTO flows VALUES (22, 1, 'F', DATE '2025-02-01', -5000, false)")
    edge.execute("INSERT INTO flows VALUES (23, 2, 'A', DATE '2025-04-01', -5000000, false)")
    problems = set(integrity_problems(edge))
    assert ("deal after a full redemption", 20) in problems
    assert ("deal before class launch", 21) in problems
    assert ("first deal is not a subscription", 22) in problems
    assert ("redeemed more than held", None) in problems


def test_integrity_finds_a_gap_in_the_returns(edge):
    edge.execute("DELETE FROM fund_returns WHERE month = DATE '2025-06-01'")
    edge.execute("INSERT INTO fund_returns VALUES (DATE '2025-08-01', 0.01)")
    assert ("gap in fund returns", None) in set(integrity_problems(edge))


# --- the synthetic fund --------------------------------------------------------------------------


def test_synthetic_ledger_is_reproducible_and_clean(synthetic):
    a, b = synthetic_ledger(seed=7, n_investors=40), synthetic_ledger(seed=7, n_investors=40)
    assert all(a[t].equals(b[t]) for t in a)
    assert integrity_problems(synthetic) == []


def test_synthetic_fund_has_the_cases_the_lessons_need(synthetic):
    kinds = synthetic.sql(
        """SELECT count(*) FILTER (WHERE full_redemption),
                  count(*) FILTER (WHERE amount < 0),
                  count(*) - count(DISTINCT (investor_id, class_code))
           FROM flows"""
    ).fetchall()[0]
    full, partial, repeat_deals = kinds
    assert full > 0 and partial > 0 and repeat_deals > 0
    spells = underwater_spells(synthetic)
    worst = spells.filter(pl.col("class_code") == "A").sort("worst_drawdown").row(0, named=True)
    assert worst["worst_drawdown"] < -0.15  # the 2022 drawdown is deep
    assert worst["months"] >= 24  # and long: two years without a performance fee
    no_perf = fees_by_year(synthetic).filter(
        (pl.col("class_code") == "A") & (pl.col("year") == 2022)
    )
    assert no_perf["perf_fees"].item() == 0


# --- window-function analytics ----------------------------------------------------------------


def test_holdings_follow_every_deal(edge):
    held = edge.sql(
        "SELECT month, units_held FROM holdings WHERE investor_id = 4 ORDER BY month"
    ).fetchall()
    # investor 4 buys 20,000 I shares in January and redeems them all at the start of May
    assert [m for m, _ in held] == [date(2025, m, 1) for m in (1, 2, 3, 4)]
    assert all(u == pytest.approx(20_000) for _, u in held)
    a1 = edge.sql("SELECT units_held FROM holdings WHERE investor_id = 1 ORDER BY month").fetchall()
    assert a1[0][0] == pytest.approx(10_000)
    assert a1[-1][0] == pytest.approx(10_000 + 250_000 / 112.214358, rel=1e-6)


def test_full_redemption_is_priced_at_the_opening_nav(edge):
    cash, units, nav = edge.sql(
        "SELECT cash, units, deal_nav FROM dealing WHERE flow_id = 8"
    ).fetchall()[0]
    assert units == pytest.approx(-20_000)
    assert cash == pytest.approx(-20_000 * nav)


def test_monthly_flows_are_zero_filled_with_a_true_three_month_average(edge):
    flows = monthly_flows(edge)
    for _, group in flows.group_by("class_code"):
        months = group.sort("month")["month"].to_list()
        gaps = {(b.year - a.year) * 12 + b.month - a.month for a, b in pairwise(months)}
        assert gaps == {1}
    f = flows.filter(pl.col("class_code") == "F").sort("month")
    # F flows: +400k (Oct), +400k (Jan), -100k (Mar): the average in March is (400k + 0 - 100k) / 3
    march = f.filter(pl.col("month") == date(2025, 3, 1)).row(0, named=True)
    assert march["net_flow_avg_3m"] == pytest.approx(100_000)
    assert flows.filter(pl.col("class_code") == "S")["net_flow"].sum() == 0


def test_rolling_twelve_month_return_compounds_and_waits_for_twelve_months(synthetic):
    rolling = rolling_returns(synthetic).filter(pl.col("class_code") == "A").sort("month")
    assert rolling["return_12m"][:11].null_count() == 11
    nh = nav_history(synthetic).filter(pl.col("class_code") == "A").sort("month")
    dec_2025 = nh.filter(pl.col("month") == date(2025, 12, 1))["nav"].item()
    dec_2024 = nh.filter(pl.col("month") == date(2024, 12, 1))["nav"].item()
    assert rolling["return_12m"][-1] == pytest.approx(dec_2025 / dec_2024 - 1)


def test_underwater_spells_are_islands_of_consecutive_months(edge):
    spells = underwater_spells(edge).filter(pl.col("class_code") == "A")
    assert spells.select("first_month", "last_month", "months").rows() == [
        (date(2024, 11, 1), date(2024, 11, 1), 1),
        (date(2025, 2, 1), date(2025, 3, 1), 2),
        (date(2025, 5, 1), date(2025, 5, 1), 1),
    ]
    assert not spells["still_under"].any()


def test_drawdown_is_zero_at_every_new_high(worked):
    dd = drawdowns(worked)["drawdown"].to_list()
    assert dd[0] == 0 and dd[2] == 0
    assert dd[1] == pytest.approx(97.02008 / 107.92 - 1)


def test_largest_investors_break_ties_by_investor_id(edge):
    edge.execute("INSERT INTO flows VALUES (30, 5, 'A', DATE '2025-06-01', 1000000, false)")
    edge.execute("INSERT INTO flows VALUES (31, 3, 'A', DATE '2025-06-01', 1000000, false)")
    top = largest_investors(edge, n=4, month="2025-06-01").filter(pl.col("class_code") == "A")
    ids = top["investor_id"].to_list()
    assert ids.index(3) == ids.index(5) - 1  # two equal new accounts: the lower id ranks first


def test_aum_includes_a_class_with_no_investors(edge):
    s = aum(edge).filter(pl.col("class_code") == "S")
    assert s.height == 4 and s["aum"].sum() == 0


def test_rebuilding_from_parquet_gives_the_same_answers(synthetic, tmp_path):
    rebuilt = ledger_from_parquet(export_parquet(synthetic, tmp_path))
    # USD totals are DOUBLE sums, and parallel aggregation can add rows in a different order:
    # equal to the cent, not to the last bit (README section 1, "Money is DECIMAL")
    assert_frame_equal(fees_by_year(rebuilt), fees_by_year(synthetic), rel_tol=1e-12)
    assert nav_history(rebuilt).equals(nav_history(synthetic))  # the recursion is sequential


# --- text-to-SQL: the guard ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "select * from flows;",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "FROM nav_history SELECT nav",  # DuckDB's FROM-first syntax is still a SELECT
    ],
)
def test_guard_accepts_one_select(sql):
    assert guard(sql)


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("SELECT 1; DROP TABLE flows", "exactly one statement"),
        ("DELETE FROM flows WHERE amount < 0", "only SELECT"),
        ("UPDATE share_classes SET perf_fee_rate = 0.5", "only SELECT"),
        ("COPY investors TO 'stolen.csv'", "only SELECT"),
        ("SELEC investor_id FROM flows", "does not parse"),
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
    assert edge.sql("SELECT count(*) FROM flows").fetchall()[0][0] == 8  # data still readable


# --- text-to-SQL: comparing results -----------------------------------------------------------


def test_compare_ignores_column_names_order_and_number_types():
    from decimal import Decimal

    ref = [("A", Decimal("10.50")), ("F", Decimal("3.00"))]
    assert compare_rows([("F", 3), ("A", 10.5)], ref) is None
    assert compare_rows([("F", 3), ("A", 10.5)], ref, ordered=True) is not None


@pytest.mark.parametrize(
    ("candidate", "reason"),
    [
        ([("A", 10.5)], "1 rows, expected 2"),
        ([("A", 10.5, 1), ("F", 3.0, 1)], "3 columns, expected 2"),
        ([("A", 10.51), ("F", 3.0)], "row 1 differs"),
    ],
)
def test_compare_explains_mismatches(candidate, reason):
    assert reason in compare_rows(candidate, [("A", 10.5), ("F", 3.0)])


def test_every_reference_query_passes_its_own_check(databases):
    for q in QUESTIONS:
        assert check_candidate(q, q.reference_sql, databases).passed, q.id


def test_sample_candidates_fail_where_expected(databases):
    report = run_benchmark(QUESTIONS, SAMPLE_CANDIDATES, databases)
    outcome = {v.question_id: (v.passed, v.database) for v in report.verdicts}
    assert outcome == {
        "net_new_money_by_class": (False, "edge cases"),
        "investors_per_class": (False, "synthetic"),
        "largest_subscription_per_class": (False, "edge cases"),
        "max_drawdown_by_class": (True, None),
        "nav_at_end_of_2024": (False, "synthetic"),
        "fully_redeemed_investors": (True, None),
    }
    assert report.passed == 2


def test_the_big_database_alone_would_have_passed_two_wrong_queries(databases):
    only_big = {"synthetic": databases["synthetic"]}
    assert run_benchmark(QUESTIONS, SAMPLE_CANDIDATES, only_big).passed == 4


def test_a_running_max_that_forgets_the_initial_nav_understates_drawdown(edge):
    # Exercise 6: start the running max at the first CLOSING nav and a first-month loss vanishes
    edge.execute("UPDATE fund_returns SET gross_return = -0.05 WHERE month = DATE '2025-03-01'")
    wrong = """SELECT class_code, min(nav / max(nav) OVER (PARTITION BY class_code ORDER BY month
                   ROWS UNBOUNDED PRECEDING) - 1) FROM nav_history GROUP BY class_code"""
    with pytest.raises(duckdb.Error):  # and you can't nest a window inside an aggregate anyway
        edge.sql(wrong).fetchall()
    forgetful = """WITH p AS (SELECT class_code, nav, max(nav) OVER (PARTITION BY class_code
                   ORDER BY month ROWS UNBOUNDED PRECEDING) AS peak FROM nav_history)
                   SELECT class_code, min(nav / peak) - 1 FROM p GROUP BY class_code"""
    reference = next(q for q in QUESTIONS if q.id == "max_drawdown_by_class").reference_sql
    got = dict(edge.sql(forgetful).fetchall())
    expected = dict(edge.sql(reference).fetchall())
    assert got["S"] > expected["S"]  # S launched in March and fell 5 % in its first month


def test_check_reports_guard_failures_and_sql_errors(databases):
    q = Question("q", "anything", "SELECT 1")
    assert check_candidate(q, "DROP TABLE flows", databases).stage == "guard"
    verdict = check_candidate(q, "SELECT no_such_column FROM flows", databases)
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
        reply = "```sql\nSELECT count(*) FROM investors\n```"
        return httpx.Response(200, json={"content": [{"type": "text", "text": reply}]})

    writer = LLMSqlWriter(api_key="test-key", model="m", transport=httpx.MockTransport(fake_api))
    sql = writer.write_sql("How many investors?", "TABLE investors\n  investor_id INTEGER")
    assert sql == "SELECT count(*) FROM investors"
    assert seen["url"] == API_URL
    assert seen["headers"]["x-api-key"] == "test-key"
    assert seen["body"]["model"] == "m"
    assert "TABLE investors" in seen["body"]["messages"][0]["content"]
    assert "How many investors?" in seen["body"]["messages"][0]["content"]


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
    assert "2/6 candidate queries match the reference" in capsys.readouterr().out


def test_the_forgetful_running_max_is_wrong_only_for_the_class_launched_in_a_drawdown(synthetic):
    forgetful = dict(
        synthetic.sql(
            """WITH p AS (SELECT class_code, nav, max(nav) OVER (PARTITION BY class_code
               ORDER BY month ROWS UNBOUNDED PRECEDING) AS peak FROM nav_history)
               SELECT class_code, min(nav / peak) - 1 FROM p GROUP BY class_code"""
        ).fetchall()
    )
    right = dict(
        synthetic.sql(
            "SELECT class_code, min(nav / hwm) - 1 FROM nav_history GROUP BY 1"
        ).fetchall()
    )
    assert forgetful["A"] == pytest.approx(right["A"])
    assert forgetful["F"] == pytest.approx(right["F"])
    assert forgetful["I"] == pytest.approx(-0.124, abs=5e-4)
    assert right["I"] == pytest.approx(-0.141, abs=5e-4)
