"""Hand-written window-function analytics on the fund ledger.

Every query is plain SQL in a module-level constant, so you can read it, paste it into the DuckDB
CLI, or run it on a ledger rebuilt from Parquet unchanged. Values are passed as bound
parameters ($month, $n, $investor), never pasted into the SQL string.

The heavy lifting (the fee engine) lives in the `nav_history` view in schema.py; these queries
read it, and the `dealing` and `holdings` views built on top of it.
"""

from __future__ import annotations

import duckdb
import polars as pl

from fundledger.schema import VALUATION_MONTH

# 1. Drawdown: how far below its high-water mark each class is, every month ------------------
DRAWDOWN_SQL = """
SELECT class_code, month, nav, hwm, nav / hwm - 1 AS drawdown
FROM nav_history
ORDER BY class_code, month
"""

# 2. Underwater spells: gaps and islands --------------------------------------------------------
UNDERWATER_SQL = """
WITH flagged AS (
    SELECT class_code, month, nav, hwm,
           nav < hwm AS under,
           -- consecutive months with the same flag share the same difference: an "island" id
           row_number() OVER (PARTITION BY class_code ORDER BY month)
         - row_number() OVER (PARTITION BY class_code, nav < hwm ORDER BY month) AS island,
           max(month) OVER (PARTITION BY class_code) AS latest
    FROM nav_history
)
SELECT class_code,
       min(month)               AS first_month,
       max(month)               AS last_month,
       count(*)                 AS months,
       min(nav / hwm - 1)       AS worst_drawdown,
       max(month) = max(latest) AS still_under
FROM flagged
WHERE under
GROUP BY class_code, island
ORDER BY class_code, first_month
"""

# 3. Rolling returns: a moving average and a compounded 12-month return -------------------------
ROLLING_RETURNS_SQL = """
SELECT class_code,
       month,
       nav / opening_nav - 1                           AS net_return,
       avg(nav / opening_nav - 1) OVER w3              AS avg_return_3m,
       CASE WHEN count(*) OVER w12 = 12
            THEN product(nav / opening_nav) OVER w12 - 1
       END                                             AS return_12m
FROM nav_history
WINDOW w3  AS (PARTITION BY class_code ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
       w12 AS (PARTITION BY class_code ORDER BY month ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
ORDER BY class_code, month
"""

# 4. Net flows per month, zero-filled, with a 3-month moving average ---------------------------
MONTHLY_FLOWS_SQL = """
WITH net AS (
    SELECT class_code, deal_month AS month, sum(cash) AS net_flow
    FROM dealing
    GROUP BY ALL
)
SELECT n.class_code,
       n.month,
       coalesce(net.net_flow, 0) AS net_flow,
       avg(coalesce(net.net_flow, 0)) OVER (
           PARTITION BY n.class_code ORDER BY n.month
           ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
       ) AS net_flow_avg_3m
FROM nav_history n                    -- every month the class traded: the calendar
LEFT JOIN net USING (class_code, month)
ORDER BY n.class_code, n.month
"""

# 5. Assets under management and fees -----------------------------------------------------------
AUM_SQL = """
SELECT n.class_code, n.month, n.nav,
       coalesce(sum(h.units_held), 0) AS units,
       coalesce(sum(h.value), 0)      AS aum
FROM nav_history n
LEFT JOIN holdings h USING (class_code, month)
GROUP BY n.class_code, n.month, n.nav
ORDER BY n.class_code, n.month
"""

FEES_BY_YEAR_SQL = """
SELECT class_code,
       year(month)                          AS year,
       sum(mgmt_fees_paid)                  AS mgmt_fees,
       sum(perf_fees_paid)                  AS perf_fees,
       sum(mgmt_fees_paid + perf_fees_paid) AS total_fees
FROM holdings
GROUP BY ALL
ORDER BY class_code, year
"""

# 6. Top N per group: row_number + QUALIFY ------------------------------------------------------
LARGEST_INVESTORS_SQL = """
SELECT class_code, investor_id, value,
       row_number() OVER (PARTITION BY class_code ORDER BY value DESC, investor_id) AS rank_in_class
FROM holdings
WHERE month = $month
QUALIFY rank_in_class <= $n
ORDER BY class_code, rank_in_class
"""

# 7. One investor's statement: running totals of what they paid ---------------------------------
STATEMENT_SQL = """
SELECT class_code, month, units_held, value,
       mgmt_fees_paid + perf_fees_paid AS fees_paid,
       sum(mgmt_fees_paid + perf_fees_paid) OVER (
           PARTITION BY class_code ORDER BY month
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS fees_to_date
FROM holdings
WHERE investor_id = $investor
ORDER BY class_code, month
"""


def nav_history(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    """The fee engine's output: per class and month, NAV per share, fees per share and HWM."""
    return con.sql("SELECT * FROM nav_history ORDER BY class_code, month").pl()


def drawdowns(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    return con.sql(DRAWDOWN_SQL).pl()


def underwater_spells(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    """Each run of consecutive months below the high-water mark, with its worst drawdown."""
    return con.sql(UNDERWATER_SQL).pl()


def rolling_returns(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    return con.sql(ROLLING_RETURNS_SQL).pl()


def monthly_flows(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    return con.sql(MONTHLY_FLOWS_SQL).pl()


def aum(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    return con.sql(AUM_SQL).pl()


def fees_by_year(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    return con.sql(FEES_BY_YEAR_SQL).pl()


def largest_investors(
    con: duckdb.DuckDBPyConnection, n: int = 3, month: str = VALUATION_MONTH
) -> pl.DataFrame:
    """The n largest accounts by value in each class at a month end; ties by investor_id."""
    return con.sql(LARGEST_INVESTORS_SQL, params={"n": n, "month": month}).pl()


def investor_statement(con: duckdb.DuckDBPyConnection, investor_id: int) -> pl.DataFrame:
    return con.sql(STATEMENT_SQL, params={"investor": investor_id}).pl()
