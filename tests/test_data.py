import polars as pl
import pytest

from ds26 import chapter_dir, read_table, to_engine


@pytest.fixture
def claims_csv(tmp_path):
    path = tmp_path / "claims.csv"
    path.write_text("claim_id,line,paid\n1,motor,1200.5\n2,property,830.0\n3,motor,410.25\n")
    return path


def test_read_csv_and_parquet_agree(claims_csv, tmp_path):
    from_csv = read_table(claims_csv)
    parquet = tmp_path / "claims.parquet"
    from_csv.write_parquet(parquet)
    assert read_table(parquet).equals(from_csv)


def test_three_engines_give_the_same_total(claims_csv):
    df = read_table(claims_csv)
    polars_total = df.filter(pl.col("line") == "motor")["paid"].sum()

    pdf = to_engine(df, "pandas")
    pandas_total = pdf.loc[pdf["line"] == "motor", "paid"].sum()

    rel = to_engine(df, "duckdb")
    duck_total = rel.filter("line = 'motor'").aggregate("sum(paid)").fetchall()[0][0]

    assert polars_total == pytest.approx(1610.75)
    assert pandas_total == pytest.approx(polars_total)
    assert duck_total == pytest.approx(polars_total)


def test_pandas_3_uses_str_dtype_for_text(claims_csv):
    pdf = to_engine(read_table(claims_csv), "pandas")
    assert pdf["line"].dtype != object


def test_unknown_inputs_fail_clearly(tmp_path):
    with pytest.raises(ValueError, match="unsupported file type"):
        read_table(tmp_path / "claims.xlsx")
    with pytest.raises(ValueError, match="unknown engine"):
        to_engine(pl.DataFrame({"a": [1]}), "spark")


def test_every_chapter_has_a_folder():
    for number in range(1, 16):
        assert (chapter_dir(number) / "README.md").exists()
