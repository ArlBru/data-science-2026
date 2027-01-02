"""Engine 3: DuckDB 2. The cleaning is one SQL view over the CSV file; questions are SQL.

`connect(path)` returns an in-memory connection with a `collisions` view on the file, so every
question re-reads the CSV (DuckDB is fast enough that this is fine for a year of data), or
`materialise=True` to copy the clean table into memory once.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import polars as pl

from crashcourse.codes import (
    CLEAN_COLUMNS,
    DAY_OF_WEEK,
    LOOKUPS,
    SEVERITY,
    SPEED_LIMITS,
    read_header,
    severity_column,
)


def _case(column: str, codes: dict[int, str]) -> str:
    whens = " ".join(f"WHEN {k} THEN '{v}'" for k, v in codes.items())
    return f"CASE {column} {whens} END"


def clean_sql(path: str | Path) -> str:
    """The cleaning rules, as one SELECT over the raw CSV."""
    sev = severity_column(read_header(path))
    limits = ", ".join(str(s) for s in SPEED_LIMITS)
    source = str(path).replace("'", "''")
    return f"""
    WITH raw AS (
        SELECT * FROM read_csv('{source}', header = true, nullstr = ['', 'NULL'],
                               types = {{'collision_index': 'VARCHAR', 'date': 'VARCHAR',
                                         'time': 'VARCHAR'}})
    ),
    one_per_collision AS (
        SELECT * FROM raw
        QUALIFY row_number() OVER (PARTITION BY collision_index) = 1
    )
    SELECT
        collision_index,
        CAST(strptime(date, '%d/%m/%Y') AS DATE)                         AS date,
        CAST(date_trunc('month', strptime(date, '%d/%m/%Y')) AS DATE)    AS month,
        {_case("day_of_week", DAY_OF_WEEK)}                              AS weekday,
        CAST(substr(time, 1, 2) AS BIGINT)                               AS hour,
        {_case(sev, SEVERITY)}                                           AS severity,
        {sev} IN (1, 2)                                                  AS ksi,
        CAST(CASE WHEN speed_limit IN ({limits}) THEN speed_limit END AS BIGINT) AS speed_limit,
        {_case("urban_or_rural_area", LOOKUPS["urban_or_rural_area"])}   AS area,
        {_case("light_conditions", LOOKUPS["light_conditions"])}         AS light,
        CASE WHEN light_conditions <> -1 THEN light_conditions >= 4 END  AS dark,
        {_case("weather_conditions", LOOKUPS["weather_conditions"])}     AS weather,
        {_case("road_surface_conditions", LOOKUPS["road_surface_conditions"])} AS surface,
        CAST(number_of_vehicles AS BIGINT)                               AS vehicles,
        CAST(number_of_casualties AS BIGINT)                             AS casualties,
        CAST(longitude AS DOUBLE)                                        AS longitude,
        CAST(latitude AS DOUBLE)                                         AS latitude
    FROM one_per_collision
    ORDER BY collision_index
    """


def connect(path: str | Path, materialise: bool = False) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    kind = "TABLE" if materialise else "VIEW"
    con.execute(f"CREATE {kind} collisions AS {clean_sql(path)}")
    return con


def clean(path: str | Path) -> pl.DataFrame:
    con = connect(path)
    return con.sql(f"SELECT {', '.join(CLEAN_COLUMNS)} FROM collisions").pl()


KSI_BY_SPEED = """
SELECT area, speed_limit, count(*) AS collisions, count(*) FILTER (WHERE ksi) AS ksi,
       count(*) FILTER (WHERE ksi) / count(*) AS ksi_rate
FROM collisions
WHERE area IS NOT NULL AND speed_limit IS NOT NULL
GROUP BY ALL
ORDER BY area, speed_limit
"""

BY_WEEKDAY_HOUR = """
SELECT weekday, hour, count(*) AS collisions
FROM collisions
WHERE hour IS NOT NULL
GROUP BY ALL
ORDER BY weekday, hour
"""

MONTHLY = """
SELECT month, count(*) AS collisions, count(*) FILTER (WHERE ksi) AS ksi,
       count(*) FILTER (WHERE severity = 'fatal') AS fatal
FROM collisions
GROUP BY ALL
ORDER BY month
"""

QUESTIONS = {"ksi_by_speed": KSI_BY_SPEED, "by_weekday_hour": BY_WEEKDAY_HOUR, "monthly": MONTHLY}


def answer(con: duckdb.DuckDBPyConnection, question: str) -> pl.DataFrame:
    return con.sql(QUESTIONS[question]).pl()
