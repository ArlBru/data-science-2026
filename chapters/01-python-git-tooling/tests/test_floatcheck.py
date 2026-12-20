"""Tests for the chapter 1 project. None of them touch the network."""

import json
from datetime import date

import httpx
import pytest

from floatcheck import (
    Book,
    FiscalDataClient,
    FiscalDataError,
    RatePoint,
    classify_trend,
    evaluate,
    least_squares_slope,
    parse_rates,
    quota_share,
    rate_trend,
)
from floatcheck.cli import main, start_of_window
from floatcheck.demo import DEMO_LATEST, demo_transport, rows

# --- the business model ----------------------------------------------------------------


def test_an_underwriting_loss_can_still_be_an_operating_profit():
    result = evaluate(Book(loss_ratio=0.70, expense_ratio=0.32, float_ratio=1.5), 0.04)
    assert result.combined_ratio == pytest.approx(1.02)
    assert result.underwriting_margin == pytest.approx(-0.02)
    assert result.investment_margin == pytest.approx(0.06)
    assert result.operating_margin == pytest.approx(0.04)
    assert result.breakeven_combined_ratio == pytest.approx(1.06)


def test_operating_margin_is_zero_exactly_at_the_breakeven_combined_ratio():
    f, y = 2.0, 0.035
    breakeven = evaluate(Book(0.5, 0.2, f), y).breakeven_combined_ratio
    at_breakeven = Book(loss_ratio=breakeven - 0.25, expense_ratio=0.25, float_ratio=f)
    assert evaluate(at_breakeven, y).operating_margin == pytest.approx(0.0)


def test_each_point_of_yield_moves_the_margin_by_the_float_ratio():
    book = Book(0.65, 0.30, float_ratio=2.5)
    delta = evaluate(book, 0.05).operating_margin - evaluate(book, 0.04).operating_margin
    assert delta == pytest.approx(2.5 * 0.01)


def test_quota_share_with_commission_above_expenses_lowers_net_expense_ratio():
    net = quota_share(Book(0.65, 0.30, 1.2), share=0.4, ceding_commission=0.35)
    assert net.loss_ratio == pytest.approx(0.65)
    assert net.expense_ratio == pytest.approx((0.30 - 0.4 * 0.35) / 0.6)
    assert net.combined_ratio < 0.95


def test_quota_share_of_zero_changes_nothing():
    book = Book(0.7, 0.3, 1.0)
    assert quota_share(book, 0.0, 0.3) == book


@pytest.mark.parametrize(
    "make",
    [
        lambda: Book(-0.1, 0.3, 1.0),
        lambda: Book(70, 0.3, 1.0),  # someone typed a percentage
        lambda: quota_share(Book(0.7, 0.3, 1), 1.0, 0.3),
        lambda: quota_share(Book(0.7, 0.3, 1), 0.3, 1.5),
        lambda: evaluate(Book(0.7, 0.3, 1), 3.5),  # yield in percent, not a fraction
    ],
)
def test_bad_inputs_fail_clearly(make):
    with pytest.raises(ValueError):
        make()


# --- the maths of the trend ------------------------------------------------------------


def test_slope_of_an_exact_line_is_recovered():
    ts = [0.0, 0.25, 0.5, 0.75]
    assert least_squares_slope(ts, [3 + 0.4 * t for t in ts]) == pytest.approx(0.4)


def test_slope_matches_numpy_polyfit():
    np = pytest.importorskip("numpy")
    ts = [0.0, 0.1, 0.3, 0.7, 1.0]
    ys = [3.1, 3.0, 3.25, 3.3, 3.5]
    assert least_squares_slope(ts, ys) == pytest.approx(np.polyfit(ts, ys, 1)[0])


def test_worked_example_from_the_readme():
    assert least_squares_slope([0, 0.25, 0.5, 0.75], [3.0, 3.1, 3.1, 3.4]) == pytest.approx(0.48)


@pytest.mark.parametrize(
    ("ts", "ys", "message"),
    [([0.0], [1.0], "at least two"), ([1.0, 1.0], [1.0, 2.0], "undefined"), ([0.0], [], "same")],
)
def test_slope_rejects_degenerate_input(ts, ys, message):
    with pytest.raises(ValueError, match=message):
        least_squares_slope(ts, ys)


@pytest.mark.parametrize(
    ("slope", "expected"), [(0.2, "rising"), (-0.2, "falling"), (0.05, "flat"), (0, "flat")]
)
def test_trend_labels(slope, expected):
    assert classify_trend(slope) == expected


def test_rate_trend_needs_two_points():
    assert rate_trend([RatePoint(date(2026, 1, 31), "Treasury Notes", 3.0)]) is None


# --- parsing at the boundary -----------------------------------------------------------


def test_parse_rates_converts_strings_filters_counts_bad_rows_and_sorts():
    payload = {
        "data": [
            {
                "record_date": "2026-02-28",
                "security_desc": "Treasury Notes",
                "avg_interest_rate_amt": "3.2",
            },
            {
                "record_date": "2026-01-31",
                "security_desc": "Treasury Notes",
                "avg_interest_rate_amt": "3.1",
            },
            {
                "record_date": "2026-01-31",
                "security_desc": "Treasury Bills",
                "avg_interest_rate_amt": "4.0",
            },
            {
                "record_date": "2026-03-31",
                "security_desc": "Treasury Notes",
                "avg_interest_rate_amt": "null",
            },
            {
                "record_date": "not a date",
                "security_desc": "Treasury Notes",
                "avg_interest_rate_amt": "3.0",
            },
            {
                "record_date": "2026-04-30",
                "security_desc": "Treasury Notes",
                "avg_interest_rate_amt": "310",
            },
        ]
    }
    points, skipped = parse_rates(payload, "Treasury Notes")
    assert [p.rate_pct for p in points] == [3.1, 3.2]
    assert skipped == 3  # "null", a bad date, and an impossible rate


def test_parse_rates_rejects_a_payload_without_data():
    with pytest.raises(ValueError, match="data"):
        parse_rates({"error": "oops"}, "Treasury Notes")


# --- the HTTP client, with fake transports ---------------------------------------------


def test_client_against_the_demo_api_sends_the_documented_query():
    seen = []
    demo = demo_transport()

    def spy(request):
        seen.append(request)
        return demo.handle_request(request)

    with FiscalDataClient(transport=httpx.MockTransport(spy)) as client:
        points, skipped = client.average_rates("Treasury Notes", since=date(2024, 12, 1))
    assert len(points) == 24
    assert skipped == 1
    assert points[-1].month == DEMO_LATEST
    params = seen[0].url.params
    assert params["filter"] == "security_desc:eq:Treasury Notes,record_date:gte:2024-12-01"
    assert params["sort"] == "-record_date"
    assert seen[0].headers["User-Agent"].startswith("floatcheck/")


def test_client_retries_temporary_errors_then_succeeds():
    calls = []

    def flaky(request):
        calls.append(request)
        if len(calls) < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"data": []})

    waits = []
    client = FiscalDataClient(transport=httpx.MockTransport(flaky), sleep=waits.append)
    assert client.get_json("/anything") == {"data": []}
    assert len(calls) == 3
    assert waits == [0.5, 1.0]  # exponential backoff


def test_client_gives_up_after_max_retries():
    client = FiscalDataClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(500)),
        max_retries=2,
        sleep=lambda s: None,
    )
    with pytest.raises(FiscalDataError, match="after 3 tries"):
        client.get_json("/anything")


def test_client_does_not_retry_a_400():
    calls = []

    def bad(request):
        calls.append(request)
        return httpx.Response(400)

    client = FiscalDataClient(transport=httpx.MockTransport(bad), sleep=lambda s: None)
    with pytest.raises(FiscalDataError, match="HTTP 400"):
        client.get_json("/anything")
    assert len(calls) == 1


def test_client_retries_dropped_connections():
    def down(request):
        raise httpx.ConnectError("no route", request=request)

    client = FiscalDataClient(
        transport=httpx.MockTransport(down), max_retries=1, sleep=lambda s: None
    )
    with pytest.raises(FiscalDataError, match="ConnectError"):
        client.get_json("/anything")


def test_unknown_security_is_a_clear_error():
    with (
        FiscalDataClient(transport=demo_transport()) as client,
        pytest.raises(FiscalDataError, match="case-sensitive"),
    ):
        client.average_rates("treasury notes", since=date(2025, 1, 1))


# --- the command line ------------------------------------------------------------------


def test_window_is_exactly_n_months():
    assert start_of_window(date(2026, 11, 30), 24) == date(2024, 12, 1)
    assert start_of_window(date(2026, 1, 31), 1) == date(2026, 1, 1)


def test_cli_demo_json(capsys):
    assert main(["--demo", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["months"] == 24
    assert out["trend"] == "rising"  # the synthetic notes series drifts up
    assert out["underwriting_margin"] < 0 < out["operating_margin"]


def test_cli_reinsurance_improves_the_net_combined_ratio(capsys):
    main(["--demo", "--json"])
    gross = json.loads(capsys.readouterr().out)
    main(["--demo", "--json", "--quota-share", "0.3", "--ceding-commission", "0.35"])
    net = json.loads(capsys.readouterr().out)
    assert net["combined_ratio"] < gross["combined_ratio"]


def test_cli_text_report(capsys):
    assert main(["--demo"]) == 0
    assert "break-even combined" in capsys.readouterr().out


def test_cli_unknown_security_exits_1(capsys):
    assert main(["--demo", "--security", "Gold Coins"]) == 1
    assert "no usable rates" in capsys.readouterr().err


@pytest.mark.parametrize("args", [["--demo", "--loss-ratio", "70"], ["--demo", "--months", "1"]])
def test_cli_bad_arguments_exit_2(args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2


def test_demo_rows_are_deterministic():
    assert rows() == rows()
