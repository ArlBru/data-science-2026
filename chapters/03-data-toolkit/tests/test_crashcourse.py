"""Tests for the chapter 3 project. No network; files only in pytest's tmp_path."""

import json
import warnings
from datetime import date

import httpx
import numpy as np
import pandas as pd
import polars as pl
import pytest

from crashcourse import (
    CITIES,
    CLEAN_COLUMNS,
    PAGES,
    RAW_COLUMNS,
    SAMPLE_EXTRACTIONS,
    CollisionReport,
    answers,
    check_page,
    disagreements,
    distance_matrix,
    duckdb_engine,
    extract_json,
    grounding_problems,
    haversine_km,
    nearest_site,
    pandas_engine,
    polars_engine,
    run_extraction_check,
    same_answer,
    schema_check,
    synthetic_collisions,
    tidy,
    time_engines,
    to_polars,
    visible_text,
    write_raw_csv,
)
from crashcourse.__main__ import main
from crashcourse.codes import severity_column
from crashcourse.geo import distance_matrix_loop
from crashcourse.llm import LLMExtractor, response_schema

ENGINES = {
    "pandas": lambda p: to_polars(pandas_engine.clean(p)),
    "polars": polars_engine.clean,
    "duckdb": lambda p: to_polars(duckdb_engine.clean(p)),
}

# Seven hand-written rows, each there to test one cleaning rule. Row 2 appears twice.
HEADER = ",".join(RAW_COLUMNS)
ROWS = [
    # index,year,lon,lat,force,sev,veh,cas,date,dow,time,speed,light,weather,surface,area
    "2025010000001,2025,-0.1,51.5,1,1,2,1,01/02/2025,7,23:50,30,4,1,1,1",  # fatal, dark, Sat
    "2025010000002,2025,,,1,2,1,1,03/02/2025,2,07:05,-1,-1,9,9,3",  # every kind of missing
    "2025010000002,2025,,,1,2,1,1,03/02/2025,2,07:05,-1,-1,9,9,3",  # ...and repeated
    "2025010000003,2025,-2.2,53.5,3,3,3,2,28/02/2025,6,,60,6,2,2,2",  # no time, rural unlit
    "2025010000004,2025,-1.9,52.5,2,3,1,1,15/03/2025,7,12:00,99,1,8,5,1",  # 99 mph: not a limit
    "2025010000005,2025,-1.5,53.8,4,2,2,3,31/03/2025,2,00:15,20,7,7,4,1",  # lighting unknown
    "2025010000006,2025,-2.6,51.4,6,3,2,1,01/04/2025,3,17:30,40,1,3,3,2",
]


@pytest.fixture
def tiny_csv(tmp_path):
    path = tmp_path / "tiny.csv"
    path.write_text("\n".join([HEADER, *ROWS]) + "\n")
    return path


@pytest.fixture(scope="module")
def synthetic_csv(tmp_path_factory):
    return write_raw_csv(tmp_path_factory.mktemp("synth") / "collisions.csv", n=6_000, seed=7)


# ---------------------------------------------------------------- synthetic data


def test_synthetic_data_is_reproducible_and_in_the_published_format():
    a, b = synthetic_collisions(2_000, seed=1), synthetic_collisions(2_000, seed=1)
    assert a.equals(b)
    assert not a.equals(synthetic_collisions(2_000, seed=2))
    assert a.columns == RAW_COLUMNS
    assert a["date"].dtype == pl.String and a["date"].str.contains(r"^\d{2}/\d{2}/\d{4}$").all()


def test_synthetic_mess_is_there_in_roughly_the_stated_amounts():
    raw = synthetic_collisions(20_000, seed=3)
    assert raw.height > 20_000  # repeated rows
    assert raw["collision_index"].n_unique() == 20_000
    assert 0.005 < raw["latitude"].null_count() / raw.height < 0.02
    assert 0.003 < (raw["speed_limit"] == -1).mean() < 0.01
    assert raw["time"].null_count() > 0


def test_synthetic_day_of_week_matches_the_date():
    raw = synthetic_collisions(3_000, seed=4)
    parsed = raw["date"].str.to_date("%d/%m/%Y")
    assert ((parsed.dt.weekday() % 7) + 1 == raw["day_of_week"]).all()  # DfT: 1 = Sunday


# ---------------------------------------------------------------- cleaning rules


@pytest.mark.parametrize("engine", ENGINES)
def test_cleaning_rules_on_hand_written_rows(engine, tiny_csv):
    out = ENGINES[engine](tiny_csv)
    assert out.columns == CLEAN_COLUMNS
    assert out.height == 6, "the repeated row is dropped"
    rows = {r["collision_index"]: r for r in out.iter_rows(named=True)}

    fatal = rows["2025010000001"]
    assert fatal["date"] == date(2025, 2, 1) and fatal["month"] == date(2025, 2, 1)
    assert fatal["weekday"] == "Saturday" and fatal["hour"] == 23
    assert fatal["severity"] == "fatal" and fatal["ksi"] is True and fatal["dark"] is True

    missing = rows["2025010000002"]
    for column in ["speed_limit", "light", "dark", "weather", "surface", "area", "latitude"]:
        assert missing[column] is None, column
    assert missing["ksi"] is True

    assert rows["2025010000003"]["hour"] is None
    assert rows["2025010000003"]["light"] == "dark, no lighting"
    assert rows["2025010000004"]["speed_limit"] is None, "99 is not a speed limit"
    assert rows["2025010000005"]["dark"] is True, "lighting unknown is still dark"
    assert rows["2025010000005"]["weather"] == "fog or mist"
    assert out["collision_index"].is_sorted()


def test_three_engines_agree_on_everything(synthetic_csv, tiny_csv):
    assert disagreements(synthetic_csv) == []
    assert disagreements(tiny_csv) == []


def test_same_answer_notices_a_changed_value(synthetic_csv):
    results = answers(synthetic_csv)
    good = results["pandas"]["ksi_by_speed"]
    bad = good.with_columns(
        pl.when(pl.int_range(pl.len()) == 0).then(0).otherwise("ksi").alias("ksi")
    )
    assert same_answer(good, results["duckdb"]["ksi_by_speed"])
    assert not same_answer(good, bad)


def test_the_severity_column_can_have_its_other_name(tmp_path, tiny_csv):
    renamed = tmp_path / "renamed.csv"
    renamed.write_text(
        tiny_csv.read_text().replace("collision_severity", "legacy_collision_severity")
    )
    for engine in ENGINES.values():
        assert engine(renamed).equals(engine(tiny_csv))
    with pytest.raises(KeyError, match="no severity column"):
        severity_column(["collision_index", "date"])


# ---------------------------------------------------------------- the questions


def test_answers_add_up(synthetic_csv):
    tidy_table = polars_engine.clean(synthetic_csv)
    result = answers(synthetic_csv)["polars"]
    assert result["monthly"]["collisions"].sum() == tidy_table.height
    assert result["monthly"]["fatal"].sum() == (tidy_table["severity"] == "fatal").sum()
    known_hours = tidy_table["hour"].drop_nulls().len()
    assert result["by_weekday_hour"]["collisions"].sum() == known_hours
    ksi = result["ksi_by_speed"]
    assert (ksi["ksi_rate"] - ksi["ksi"] / ksi["collisions"]).abs().max() < 1e-12


def test_the_eda_finds_the_effect_the_generator_put_in():
    raw = synthetic_collisions(60_000, seed=11)
    rates = (
        raw.filter(pl.col("speed_limit") > 0)
        .group_by("urban_or_rural_area", "speed_limit")
        .agg(rate=(pl.col("collision_severity") <= 2).mean())
        .sort("urban_or_rural_area", "speed_limit")
    )
    rural = rates.filter(pl.col("urban_or_rural_area") == 2)["rate"]
    assert rural.is_sorted(), "KSI share rises with the speed limit on rural roads"


# ---------------------------------------------------------------- 2026 library behaviour


def test_pandas_3_text_is_str_and_chained_assignment_does_nothing(tiny_csv):
    df = pandas_engine.clean(tiny_csv)
    assert df["severity"].dtype == "str"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df["vehicles"][df["severity"] == "fatal"] = 99  # noqa: PD008 (the point of the test)
    assert 99 not in df["vehicles"].tolist(), "Copy-on-Write: the chain wrote to a copy"
    assert any("chained assignment" in str(w.message) for w in caught)
    df.loc[df["severity"] == "fatal", "vehicles"] = 99
    assert 99 in df["vehicles"].tolist()


def test_pandas_col_expressions():
    df = pd.DataFrame({"ksi": [1, 3], "collisions": [4, 6]})
    out = df.assign(rate=pd.col("ksi") / pd.col("collisions"))
    assert out["rate"].tolist() == [0.25, 0.5]


def test_polars_2_refuses_to_cast_text_to_date():
    frame = pl.DataFrame({"date": ["04/03/2025"]})
    with pytest.raises(pl.exceptions.InvalidOperationError, match="str.to_date"):
        frame.select(pl.col("date").cast(pl.Date))
    assert frame.select(pl.col("date").str.to_date("%d/%m/%Y")).item() == date(2025, 3, 4)


def test_polars_lazy_plan_reads_only_the_columns_it_needs(synthetic_csv):
    plan = polars_engine.ksi_by_speed(polars_engine.clean_lazy(synthetic_csv)).explain()
    assert "PROJECT 4/16 COLUMNS" in plan


def test_timing_table_shape(tiny_csv):
    table = time_engines(tiny_csv, repeats=1)
    assert table.height == 6
    assert table.filter(pl.col("engine") == "pandas")["vs_pandas"].to_list() == [1.0, 1.0]
    assert (table["median_s"] > 0).all()


# ---------------------------------------------------------------- broadcasting


def test_haversine_known_distance_and_symmetry():
    london, manchester = CITIES["London"], CITIES["Manchester"]
    d = haversine_km(*london, *manchester)
    assert d == pytest.approx(262, abs=3)
    assert haversine_km(*manchester, *london) == pytest.approx(d)
    assert haversine_km(*london, *london) == pytest.approx(0.0)


def test_broadcasting_matches_the_loop_and_has_the_right_shape():
    rng = np.random.default_rng(0)
    lat, lon = rng.uniform(50, 56, 40), rng.uniform(-5, 1, 40)
    site_lat, site_lon = np.array([51.5, 53.5, 55.9]), np.array([-0.1, -2.2, -4.3])
    fast = distance_matrix(lat, lon, site_lat, site_lon)
    assert fast.shape == (40, 3)
    np.testing.assert_allclose(fast, distance_matrix_loop(lat, lon, site_lat, site_lon))


def test_nearest_site_handles_missing_coordinates():
    names, km = nearest_site([51.51, np.nan, 55.86], [-0.13, -1.0, -4.25], CITIES)
    assert names.tolist() == ["London", "", "Glasgow"]
    assert km[0] < 1 and np.isnan(km[1]) and km[2] < 1


# ---------------------------------------------------------------- tidy data


def test_three_engines_make_the_same_long_table(synthetic_csv):
    wide = tidy.wide_table(polars_engine.clean(synthetic_csv))
    assert wide.columns == ["month", "fatal", "serious", "slight"]
    long_pl = tidy.long_polars(wide)
    assert long_pl.height == wide.height * 3
    assert same_answer(long_pl, tidy.long_pandas(wide.to_pandas()))
    assert same_answer(long_pl, tidy.long_duckdb(wide))
    assert (
        long_pl["collisions"].sum()
        == wide.select(pl.sum_horizontal("fatal", "serious", "slight")).sum().item()
    )


# ---------------------------------------------------------------- extraction


def test_visible_text_drops_the_clutter():
    text = visible_text(PAGES[0].html)
    assert "B4781" in text
    for clutter in ["cookies", "dataLayer", "Jobs", "Related stories", "©"]:
        assert clutter not in text


def test_sample_extractions_report():
    report = run_extraction_check(PAGES, SAMPLE_EXTRACTIONS)
    caught = {v.page_id: v.caught_by for v in report.verdicts}
    assert caught == {
        "courier": "",
        "appeal": "grounding",
        "forum": "gold only",
        "bus": "schema",
        "wall": "schema",
        "lorry": "grounding",
        "log": "",
    }
    assert report.correct == 2
    assert str(report).startswith("2/7 extractions are right")


def test_gold_records_pass_every_check():
    gold_answers = {p.id: json.dumps(p.gold) for p in PAGES}
    assert run_extraction_check(PAGES, gold_answers).correct == len(PAGES)


def test_schema_rejects_types_values_and_extras():
    good = dict(PAGES[0].gold)
    assert schema_check(json.dumps(good))[0] is not None
    for change in [
        {"speed_limit": "30mph"},
        {"speed_limit": 35},
        {"severity": "minor"},
        {"time": "5.40pm"},
        {"vehicles": "2"},
        {"vehicles": 0},
        {"weather": "fine"},
    ]:
        record, errors = schema_check(json.dumps(good | change))
        assert record is None and errors, change


def test_grounding_checks_weekday_time_road_and_numbers():
    page = next(p for p in PAGES if p.id == "forum")
    text = visible_text(page.html)
    record = CollisionReport.model_validate(page.gold | {"date": date(2025, 6, 21)}, strict=False)
    assert grounding_problems(record, text) == [], "2.30pm counts as 14:30"
    wrong = record.model_copy(update={"date": date(2025, 6, 22), "casualties": 4, "road": "A1"})
    problems = " ".join(grounding_problems(wrong, text))
    assert "Sunday" in problems and "casualties" in problems and "road" in problems


def test_numbers_inside_dates_and_times_do_not_count():
    page = next(p for p in PAGES if p.id == "lorry")
    text = visible_text(page.html)
    record = CollisionReport.model_validate(page.gold | {"casualties": 10}, strict=False)
    assert any("casualties" in p for p in grounding_problems(record, text)), "09:10 is a time"


def test_extract_json_and_non_json_answers():
    assert extract_json('Here you go:\n```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json('sure! {"a": {"b": 2}} hope that helps') == '{"a": {"b": 2}}'
    assert check_page(PAGES[0], "I could not find a collision.").caught_by == "schema"


# ---------------------------------------------------------------- the optional live model


def _fake_api(captured: list, stop_reason: str = "end_turn"):
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        text = SAMPLE_EXTRACTIONS["courier"]
        return httpx.Response(
            200, json={"content": [{"type": "text", "text": text}], "stop_reason": stop_reason}
        )

    return httpx.MockTransport(handler)


def test_live_extractor_sends_the_schema_and_returns_json():
    captured: list = []
    extractor = LLMExtractor(api_key="test", transport=_fake_api(captured))
    answer = extractor.extract(PAGES[0].html)
    assert check_page(PAGES[0], answer).correct
    body = captured[0]
    assert body["output_config"]["format"]["schema"] == response_schema()
    assert "cookies" not in body["messages"][0]["content"], "only the visible text is sent"
    assert "04/03 is\n  4 March" in body["system"]


def test_live_extractor_refuses_truncated_answers_and_needs_a_key(monkeypatch):
    extractor = LLMExtractor(api_key="test", transport=_fake_api([], stop_reason="max_tokens"))
    with pytest.raises(ValueError, match="stopped early"):
        extractor.extract(PAGES[0].html)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        LLMExtractor()


def test_command_line_runs_offline(capsys):
    assert main(["--rows", "3000", "--repeats", "1"]) == 0
    out = capsys.readouterr().out
    assert "three engines agree" in out and "2/7 extractions are right" in out
