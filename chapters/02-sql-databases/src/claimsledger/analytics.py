"""Hand-written window-function analytics on the claims ledger.

Every query is plain SQL in a module-level constant, so you can read it, paste it into the DuckDB
CLI, or run it on the Parquet export unchanged. Values are passed as bound parameters ($line,
$valuation_year), never pasted into the SQL string.
"""

from __future__ import annotations

import duckdb
import polars as pl

VALUATION_YEAR = 2025

# 1. Running balance per claim: the textbook window function --------------------------------
RUNNING_PAID_SQL = """
SELECT
    claim_id,
    payment_id,
    paid_date,
    amount,
    row_number() OVER w                                        AS payment_no,
    sum(amount)  OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS paid_to_date,
    date_diff('day', lag(paid_date) OVER w, paid_date)         AS days_since_previous
FROM payments
WINDOW w AS (PARTITION BY claim_id ORDER BY paid_date, payment_id)
ORDER BY claim_id, payment_no
"""

# 2. A moving average over a calendar with no gaps ------------------------------------------
MONTHLY_REPORTED_SQL = """
WITH bounds AS (
    SELECT date_trunc('month', min(report_date))::DATE AS lo,
           date_trunc('month', max(report_date))::DATE AS hi
    FROM claims
),
calendar AS (                       -- every line x every month, even months with no claims
    SELECT l.line_code, g.month::DATE AS month
    FROM lines l, bounds b, generate_series(b.lo, b.hi, INTERVAL 1 MONTH) AS g(month)
),
counts AS (
    SELECT p.line_code, date_trunc('month', c.report_date)::DATE AS month, count(*) AS reported
    FROM claims c JOIN policies p USING (policy_id)
    GROUP BY ALL
)
SELECT
    cal.line_code,
    cal.month,
    coalesce(n.reported, 0) AS reported,
    avg(coalesce(n.reported, 0)) OVER (
        PARTITION BY cal.line_code ORDER BY cal.month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS moving_avg_3m
FROM calendar cal LEFT JOIN counts n USING (line_code, month)
ORDER BY cal.line_code, cal.month
"""

# 3. Top N per group: row_number + QUALIFY ----------------------------------------------------
LARGEST_CLAIMS_SQL = """
WITH totals AS (
    SELECT p.line_code, c.claim_id, sum(pay.amount) AS total_paid
    FROM claims c
    JOIN policies p USING (policy_id)
    JOIN payments pay USING (claim_id)
    GROUP BY ALL
)
SELECT
    line_code,
    claim_id,
    total_paid,
    row_number() OVER (PARTITION BY line_code ORDER BY total_paid DESC, claim_id) AS rank_in_line
FROM totals
QUALIFY rank_in_line <= $n
ORDER BY line_code, rank_in_line
"""

# 4. The paid triangle, link ratios and the chain ladder --------------------------------------
_TRIANGLE_CTES = """
in_scope AS (
    SELECT c.claim_id, year(c.loss_date) AS accident_year
    FROM claims c JOIN policies p USING (policy_id)
    WHERE ($line IS NULL OR p.line_code = $line)
      AND year(c.loss_date) <= $valuation_year
),
incremental AS (
    SELECT s.accident_year,
           year(pay.paid_date) - s.accident_year + 1 AS dev,
           sum(pay.amount) AS paid
    FROM payments pay JOIN in_scope s USING (claim_id)
    WHERE year(pay.paid_date) <= $valuation_year
    GROUP BY ALL
),
grid AS (                     -- every (accident year, development year) cell observed so far
    SELECT y.accident_year, r.dev
    FROM (SELECT DISTINCT accident_year FROM in_scope) y,
         range(1, $valuation_year - y.accident_year + 2) AS r(dev)
),
triangle AS (
    SELECT g.accident_year,
           g.dev,
           coalesce(i.paid, 0) AS incremental_paid,
           sum(coalesce(i.paid, 0)) OVER (
               PARTITION BY g.accident_year ORDER BY g.dev
           ) AS cumulative_paid
    FROM grid g LEFT JOIN incremental i USING (accident_year, dev)
)"""

PAID_TRIANGLE_SQL = f"""
WITH {_TRIANGLE_CTES}
SELECT * FROM triangle ORDER BY accident_year, dev
"""

_FACTOR_CTES = """,
pairs AS (
    SELECT accident_year, dev,
           cumulative_paid AS c_now,
           lead(cumulative_paid) OVER (PARTITION BY accident_year ORDER BY dev) AS c_next
    FROM triangle
),
factors AS (                  -- volume-weighted age-to-age factor for dev -> dev + 1
    SELECT dev,
           sum(c_next)::DOUBLE / nullif(sum(c_now), 0)::DOUBLE AS link_ratio
    FROM pairs
    WHERE c_next IS NOT NULL
    GROUP BY dev
),
cdf AS (                      -- cumulative development factor: product of the factors from dev on
    SELECT dev, link_ratio,
           product(link_ratio) OVER (ORDER BY dev DESC ROWS UNBOUNDED PRECEDING) AS cdf
    FROM factors
)"""

LINK_RATIOS_SQL = f"""
WITH {_TRIANGLE_CTES}{_FACTOR_CTES}
SELECT dev, link_ratio, cdf FROM cdf ORDER BY dev
"""

CHAIN_LADDER_SQL = f"""
WITH {_TRIANGLE_CTES}{_FACTOR_CTES},
latest AS (
    SELECT accident_year, dev, cumulative_paid
    FROM triangle
    QUALIFY dev = max(dev) OVER (PARTITION BY accident_year)
)
SELECT
    l.accident_year,
    l.dev                                                    AS latest_dev,
    l.cumulative_paid::DOUBLE                                AS paid_to_date,
    coalesce(c.cdf, 1.0)                                     AS cdf_to_ultimate,
    l.cumulative_paid::DOUBLE * coalesce(c.cdf, 1.0)         AS ultimate,
    l.cumulative_paid::DOUBLE * (coalesce(c.cdf, 1.0) - 1.0) AS unpaid
FROM latest l LEFT JOIN cdf c ON c.dev = l.dev
ORDER BY l.accident_year
"""


def _triangle_params(line: str | None, valuation_year: int) -> dict:
    return {"line": line, "valuation_year": valuation_year}


def running_paid(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    """Every payment with its claim's running total, payment number and gap since the last one."""
    return con.sql(RUNNING_PAID_SQL).pl()


def monthly_reported(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    """Claims reported per line per month, zero-filled, with a 3-month moving average."""
    return con.sql(MONTHLY_REPORTED_SQL).pl()


def largest_claims(con: duckdb.DuckDBPyConnection, n: int = 3) -> pl.DataFrame:
    """The n largest claims (by net total paid) in each line; ties broken by claim_id."""
    return con.sql(LARGEST_CLAIMS_SQL, params={"n": n}).pl()


def paid_triangle(
    con: duckdb.DuckDBPyConnection, line: str | None = None, valuation_year: int = VALUATION_YEAR
) -> pl.DataFrame:
    """Long-format paid triangle: one row per (accident_year, dev) cell observed so far."""
    return con.sql(PAID_TRIANGLE_SQL, params=_triangle_params(line, valuation_year)).pl()


def link_ratios(
    con: duckdb.DuckDBPyConnection, line: str | None = None, valuation_year: int = VALUATION_YEAR
) -> pl.DataFrame:
    """Volume-weighted age-to-age factors and cumulative development factors."""
    return con.sql(LINK_RATIOS_SQL, params=_triangle_params(line, valuation_year)).pl()


def chain_ladder(
    con: duckdb.DuckDBPyConnection, line: str | None = None, valuation_year: int = VALUATION_YEAR
) -> pl.DataFrame:
    """Paid chain ladder per accident year: paid to date, CDF, ultimate and unpaid."""
    return con.sql(CHAIN_LADDER_SQL, params=_triangle_params(line, valuation_year)).pl()


def triangle_wide(triangle: pl.DataFrame, value: str = "cumulative_paid") -> pl.DataFrame:
    """Pivot the long triangle into the familiar shape: accident years down, dev years across."""
    return (
        triangle.with_columns(pl.col(value).cast(pl.Float64).round(0))
        .pivot(on="dev", index="accident_year", values=value, sort_columns=True)
        .sort("accident_year")
    )
