"""Tests for the chapter 1 project. None of them touch the network."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from floodwatch import (
    FloodAPIError,
    FloodClient,
    Reading,
    Station,
    least_squares_slope,
    parse_readings,
    parse_station,
    summarise,
)
from floodwatch.cli import main
from floodwatch.demo import DEMO_NOW, DEMO_STATION, demo_transport, readings_payload
from floodwatch.summary import classify_trend

T0 = datetime(2026, 1, 1, tzinfo=UTC)
STATION = Station("X1", "Test weir", "Test river", None, typical_low=0.2, typical_high=1.0)


def reading(hours: float, value: float) -> Reading:
    return Reading(when=T0 + timedelta(hours=hours), value=value, measure="m-level-x")


# --- the maths -------------------------------------------------------------------------


def test_slope_of_an_exact_line_is_recovered():
    ts = [0.0, 1.0, 2.0, 3.0]
    assert least_squares_slope(ts, [2 + 0.5 * t for t in ts]) == pytest.approx(0.5)


def test_slope_matches_numpy_polyfit():
    np = pytest.importorskip("numpy")
    ts = [0.0, 0.25, 0.5, 1.5, 2.0]
    ys = [1.0, 1.1, 0.9, 1.4, 1.6]
    assert least_squares_slope(ts, ys) == pytest.approx(np.polyfit(ts, ys, 1)[0])


@pytest.mark.parametrize(
    ("ts", "ys", "message"),
    [([0.0], [1.0], "at least two"), ([1.0, 1.0], [1.0, 2.0], "undefined"), ([0.0], [], "same")],
)
def test_slope_rejects_degenerate_input(ts, ys, message):
    with pytest.raises(ValueError, match=message):
        least_squares_slope(ts, ys)


@pytest.mark.parametrize(
    ("slope", "expected"), [(0.05, "rising"), (-0.05, "falling"), (0.01, "steady"), (0, "steady")]
)
def test_trend_labels(slope, expected):
    assert classify_trend(slope) == expected


# --- parsing at the boundary -----------------------------------------------------------


def test_parse_readings_filters_measure_counts_bad_rows_and_sorts():
    payload = {
        "items": [
            {"dateTime": "2026-01-01T01:00:00Z", "measure": "a-level-b", "value": 2.0},
            {"dateTime": "2026-01-01T00:00:00Z", "measure": "a-level-b", "value": 1.0},
            {"dateTime": "2026-01-01T00:00:00Z", "measure": "a-flow-b", "value": 9.0},
            {"dateTime": "2026-01-01T02:00:00Z", "measure": "a-level-b", "value": None},
            {"dateTime": "not a date", "measure": "a-level-b", "value": 1.0},
            {"dateTime": "2026-01-01T03:00:00Z", "measure": "a-level-b", "value": True},
            {"dateTime": "2026-01-01T04:00:00", "measure": "a-level-b", "value": 1.0},
        ]
    }
    readings, skipped = parse_readings(payload)
    assert [r.value for r in readings] == [1.0, 2.0]
    assert skipped == 4  # None, bad date, a bool, and a time with no timezone


def test_parse_station_handles_missing_stage_scale():
    station = parse_station({"items": {"stationReference": "Z9", "label": "Somewhere"}})
    assert station.station_id == "Z9"
    assert station.typical_high is None


def test_parse_station_rejects_empty_payload():
    with pytest.raises(ValueError, match="items"):
        parse_station({"items": []})


# --- the summary -----------------------------------------------------------------------


def test_summary_numbers():
    rs = [reading(h, v) for h, v in [(0, 0.5), (1, 0.8), (2, 1.2), (3, 1.4)]]
    s = summarise(STATION, list(reversed(rs)), skipped=2, trend_window_h=2)
    assert (s.n_readings, s.n_skipped, s.latest, s.minimum, s.maximum) == (4, 2, 1.4, 0.5, 1.4)
    assert s.share_above_typical == pytest.approx(0.5)
    assert s.slope_m_per_h == pytest.approx(0.3)  # points (1, .8), (2, 1.2), (3, 1.4)
    assert s.trend == "rising"


def test_summary_with_one_reading_has_unknown_trend():
    s = summarise(STATION, [reading(0, 0.7)])
    assert s.slope_m_per_h is None
    assert s.trend == "unknown"


def test_summary_of_nothing_fails_clearly():
    with pytest.raises(ValueError, match="no usable readings"):
        summarise(STATION, [])


# --- the HTTP client, with fake transports ---------------------------------------------


def test_client_against_the_demo_api():
    with FloodClient(transport=demo_transport()) as client:
        station = client.station(DEMO_STATION)
        readings, skipped = client.readings(DEMO_STATION, since=DEMO_NOW - timedelta(hours=24))
    assert station.typical_high == 0.95
    assert len(readings) == 96  # 24 h of 15-minute readings
    assert skipped == 1
    assert readings[-1].when == DEMO_NOW


def test_client_retries_temporary_errors_then_succeeds():
    calls = []

    def flaky(request):
        calls.append(request)
        if len(calls) < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"items": {"stationReference": "OK1"}})

    waits = []
    client = FloodClient(transport=httpx.MockTransport(flaky), sleep=waits.append)
    assert client.station("OK1").station_id == "OK1"
    assert len(calls) == 3
    assert waits == [0.5, 1.0]  # exponential backoff
    assert calls[0].headers["User-Agent"].startswith("floodwatch/")


def test_client_gives_up_after_max_retries():
    client = FloodClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(500)),
        max_retries=2,
        sleep=lambda s: None,
    )
    with pytest.raises(FloodAPIError, match="after 3 tries"):
        client.station("ANY")


def test_client_does_not_retry_a_404():
    calls = []

    def missing(request):
        calls.append(request)
        return httpx.Response(404)

    client = FloodClient(transport=httpx.MockTransport(missing), sleep=lambda s: None)
    with pytest.raises(FloodAPIError, match="check the station id"):
        client.station("NOPE")
    assert len(calls) == 1


def test_client_retries_dropped_connections():
    def down(request):
        raise httpx.ConnectError("no route", request=request)

    client = FloodClient(transport=httpx.MockTransport(down), max_retries=1, sleep=lambda s: None)
    with pytest.raises(FloodAPIError, match="ConnectError"):
        client.station("ANY")


# --- the command line ------------------------------------------------------------------


def test_cli_demo_json(capsys):
    assert main(["--demo", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["station_id"] == DEMO_STATION
    assert out["trend"] == "falling"  # the synthetic storm peaked 6 h before DEMO_NOW
    assert out["maximum"] > out["typical_high"]


def test_cli_text_report(capsys):
    assert main(["--demo"]) == 0
    assert "Millbrook Weir" in capsys.readouterr().out


def test_cli_unknown_demo_station_exits_1(capsys):
    assert main(["NOPE", "--demo"]) == 1
    assert "404" in capsys.readouterr().err


def test_cli_needs_a_station():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_demo_payload_is_deterministic():
    assert readings_payload() == readings_payload()
