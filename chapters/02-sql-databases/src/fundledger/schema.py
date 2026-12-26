"""The fund ledger: four tables of facts, three views of derived numbers.

Design choices (README section 3 explains each one):
- tables hold only what was *instructed or observed*: share classes and their fee terms, the
  investors, the portfolio's gross monthly return, and every subscription or redemption;
- everything else (NAV per share, fees, units, holdings) is a *view*, derived from those facts,
  so it can never drift out of step with them;
- money is DECIMAL, never DOUBLE; returns and NAV per share are rates and prices computed by
  the fee engine, so they are DOUBLE;
- each kind of instruction records what the investor actually asked for: a subscription or a
  partial redemption is an amount of money, a full redemption is "all my shares" (no amount);
- column comments document meaning (signs, units, which month is which). They are also the
  documentation a text-to-SQL model reads, so they are written for a stranger.
"""

from __future__ import annotations

import duckdb

VALUATION_MONTH = "2025-12-01"  # the ledger runs to the end of this month

TABLES_SQL = """
CREATE TABLE share_classes (
    class_code     VARCHAR PRIMARY KEY,
    class_name     VARCHAR NOT NULL,
    launch_month   DATE NOT NULL CHECK (day(launch_month) = 1),
    initial_nav    DECIMAL(10, 4) NOT NULL CHECK (initial_nav > 0),
    mgmt_fee_rate  DECIMAL(6, 4) NOT NULL CHECK (mgmt_fee_rate BETWEEN 0 AND 0.05),
    perf_fee_rate  DECIMAL(6, 4) NOT NULL CHECK (perf_fee_rate BETWEEN 0 AND 0.5)
);

CREATE TABLE investors (
    investor_id    INTEGER PRIMARY KEY,
    investor_type  VARCHAR NOT NULL CHECK (investor_type IN
                   ('individual', 'family office', 'pension', 'endowment', 'fund of funds')),
    domicile       VARCHAR NOT NULL
);

CREATE TABLE fund_returns (
    month         DATE PRIMARY KEY CHECK (day(month) = 1),
    gross_return  DOUBLE NOT NULL CHECK (gross_return > -1)
);

CREATE TABLE flows (
    flow_id          INTEGER PRIMARY KEY,
    investor_id      INTEGER NOT NULL REFERENCES investors (investor_id),
    class_code       VARCHAR NOT NULL REFERENCES share_classes (class_code),
    deal_month       DATE NOT NULL CHECK (day(deal_month) = 1),
    amount           DECIMAL(14, 2),
    full_redemption  BOOLEAN NOT NULL DEFAULT false,
    CHECK ((full_redemption AND amount IS NULL)
           OR (NOT full_redemption AND amount IS NOT NULL AND amount <> 0))
);
"""

# The fee engine. NAV depends on fees, fees depend on the high-water mark, the high-water mark
# depends on earlier NAVs: a recursion, so WITH RECURSIVE walks each class month by month.
NAV_HISTORY_SQL = """
CREATE VIEW nav_history AS
WITH RECURSIVE
class_months AS (
    SELECT c.class_code, r.month, r.gross_return,
           row_number() OVER (PARTITION BY c.class_code ORDER BY r.month) AS m
    FROM share_classes c
    JOIN fund_returns r ON r.month >= c.launch_month
),
engine AS (
    SELECT class_code, 0 AS m, NULL::DATE AS month, NULL::DOUBLE AS opening_nav,
           NULL::DOUBLE AS gross_return, 0.0::DOUBLE AS mgmt_fee, 0.0::DOUBLE AS perf_fee,
           initial_nav::DOUBLE AS nav, initial_nav::DOUBLE AS hwm
    FROM share_classes
    UNION ALL
    SELECT class_code, m, month, opening_nav, gross_return, mgmt_fee, perf_fee,
           pre - perf_fee AS nav,
           greatest(hwm, pre - perf_fee) AS hwm
    FROM (
        SELECT e.class_code, cm.m, cm.month, e.nav AS opening_nav, cm.gross_return, e.hwm,
               e.nav * c.mgmt_fee_rate::DOUBLE / 12 AS mgmt_fee,
               e.nav * (1 + cm.gross_return) - e.nav * c.mgmt_fee_rate::DOUBLE / 12 AS pre,
               c.perf_fee_rate::DOUBLE * greatest(
                   0, e.nav * (1 + cm.gross_return) - e.nav * c.mgmt_fee_rate::DOUBLE / 12 - e.hwm
               ) AS perf_fee
        FROM engine e
        JOIN class_months cm ON cm.class_code = e.class_code AND cm.m = e.m + 1
        JOIN share_classes c ON c.class_code = e.class_code
    )
)
SELECT class_code, month, opening_nav, gross_return, mgmt_fee, perf_fee, nav, hwm
FROM engine
WHERE m > 0
"""

# Every flow, priced: a deal at the start of a month trades at that month's opening NAV.
DEALING_SQL = """
CREATE VIEW dealing AS
WITH priced AS (
    SELECT f.flow_id, f.investor_id, f.class_code, f.deal_month, f.amount, f.full_redemption,
           n.opening_nav AS deal_nav,
           f.amount::DOUBLE / n.opening_nav AS units_if_amount
    FROM flows f
    JOIN nav_history n ON n.class_code = f.class_code AND n.month = f.deal_month
),
with_units AS (
    SELECT *,
           CASE WHEN full_redemption
                THEN -coalesce(sum(units_if_amount) OVER (
                         PARTITION BY investor_id, class_code ORDER BY deal_month, flow_id
                         ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0)
                ELSE units_if_amount
           END AS units
    FROM priced
)
SELECT flow_id, investor_id, class_code, deal_month, full_redemption, deal_nav, units,
       coalesce(amount::DOUBLE, units * deal_nav) AS cash
FROM with_units
"""

# One row per investor account per month held: units, value and fees paid.
HOLDINGS_SQL = """
CREATE VIEW holdings AS
WITH accounts AS (
    SELECT investor_id, class_code,
           min(deal_month) AS first_month,
           min(deal_month) FILTER (WHERE full_redemption) AS exit_month
    FROM flows
    GROUP BY investor_id, class_code
),
calendar AS (                -- every month the account holds shares, dealt or not
    SELECT a.investor_id, a.class_code, n.month, n.nav, n.mgmt_fee, n.perf_fee
    FROM accounts a
    JOIN nav_history n ON n.class_code = a.class_code
     AND n.month >= a.first_month
     AND (a.exit_month IS NULL OR n.month < a.exit_month)
),
changes AS (
    SELECT investor_id, class_code, deal_month AS month, sum(units) AS units_dealt
    FROM dealing
    GROUP BY ALL
)
SELECT investor_id, class_code, month,
       units_held,
       units_held * nav                    AS value,
       units_held * mgmt_fee               AS mgmt_fees_paid,
       units_held * perf_fee               AS perf_fees_paid
FROM (
    SELECT cal.*,
           sum(coalesce(ch.units_dealt, 0)) OVER (
               PARTITION BY cal.investor_id, cal.class_code ORDER BY cal.month
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS units_held
    FROM calendar cal
    LEFT JOIN changes ch USING (investor_id, class_code, month)
)
"""

COMMENTS: dict[tuple[str, str], str] = {
    ("share_classes", "launch_month"): "first month the class traded, at initial_nav per share",
    ("share_classes", "mgmt_fee_rate"): "management fee per YEAR as a fraction (0.02 = 2 %), "
    "charged monthly at rate/12 on the opening NAV",
    ("share_classes", "perf_fee_rate"): "performance fee as a fraction of gains above the "
    "high-water mark (0.20 = 20 %), charged monthly",
    ("investors", "domicile"): "ISO country code of the investor",
    ("fund_returns", "month"): "first day of the month the return was earned",
    ("fund_returns", "gross_return"): "portfolio return for the month BEFORE fees "
    "(0.01 = +1 %), the same for every share class",
    ("flows", "deal_month"): "first day of the month the deal is executed, at that month's "
    "opening NAV (the previous month's closing NAV)",
    ("flows", "amount"): "USD; positive = subscription, negative = partial redemption; "
    "NULL for a full redemption",
    ("flows", "full_redemption"): "true = the investor redeemed ALL their shares in this class",
    ("nav_history", "month"): "month the NAV was struck (first day of the month)",
    ("nav_history", "opening_nav"): "NAV per share at the start of the month",
    ("nav_history", "mgmt_fee"): "management fee charged this month, USD PER SHARE",
    ("nav_history", "perf_fee"): "performance fee charged this month, USD PER SHARE",
    ("nav_history", "nav"): "closing NAV per share after all fees, USD",
    ("nav_history", "hwm"): "high-water mark: the highest closing NAV so far (or initial_nav)",
    ("dealing", "units"): "shares bought (positive) or sold (negative) by this flow",
    ("dealing", "cash"): "USD moved: positive in, negative out (full redemptions priced here)",
    ("holdings", "month"): "a month the investor held shares (dealing happens at its start)",
    ("holdings", "units_held"): "shares held during the month, after that month's deals",
    ("holdings", "value"): "USD value at the month-end NAV",
    ("holdings", "mgmt_fees_paid"): "USD of management fee this account paid this month",
    ("holdings", "perf_fees_paid"): "USD of performance fee this account paid this month",
}

TABLES = ("share_classes", "investors", "fund_returns", "flows")  # parents before children
VIEWS = ("nav_history", "dealing", "holdings")


def create_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Create the tables, the views and their comments on an empty connection."""
    con.execute(TABLES_SQL)
    for sql in (NAV_HISTORY_SQL, DEALING_SQL, HOLDINGS_SQL):
        con.execute(sql)
    for (table, column), text in COMMENTS.items():
        quoted = text.replace("'", "''")  # SQL escapes a quote by doubling it
        con.execute(f"COMMENT ON COLUMN {table}.{column} IS '{quoted}'")


def describe_schema(con: duckdb.DuckDBPyConnection) -> str:
    """Render the live schema, with comments, as compact text for a prompt or a reader.

    Read from the catalog, not from the SQL above, so it can never describe a table that no
    longer exists or miss a column someone added.
    """
    order = list(TABLES + VIEWS)
    rows = con.sql(
        """
        SELECT table_name, column_name, data_type, is_nullable, comment
        FROM duckdb_columns()
        WHERE schema_name = 'main' AND list_contains($names, table_name)
        ORDER BY list_position($names, table_name), column_index
        """,
        params={"names": order},
    ).fetchall()
    out: list[str] = []
    current = None
    for table, column, dtype, nullable, comment in rows:
        if table != current:
            kind = "VIEW" if table in VIEWS else "TABLE"
            out.append(f"\n{kind} {table}")
            current = table
        null = "" if nullable or table in VIEWS else " NOT NULL"
        note = f"  -- {comment}" if comment else ""
        out.append(f"  {column} {dtype}{null}{note}")
    fks = con.sql(
        """
        SELECT table_name, constraint_column_names, referenced_table, referenced_column_names
        FROM duckdb_constraints()
        WHERE constraint_type = 'FOREIGN KEY'
        ORDER BY table_name, referenced_table
        """
    ).fetchall()
    out.append("\nFOREIGN KEYS")
    for table, cols, ref_table, ref_cols in fks:
        out.append(f"  {table}({', '.join(cols)}) -> {ref_table}({', '.join(ref_cols)})")
    return "\n".join(out).strip() + "\n"


INTEGRITY_SQL = """
-- Rules that span rows or tables, so a CHECK constraint cannot hold them.
-- Every row returned is a problem; an empty result means the ledger is clean.
SELECT 'deal before class launch' AS problem, f.flow_id AS id
FROM flows f JOIN share_classes c USING (class_code)
WHERE f.deal_month < c.launch_month
UNION ALL
SELECT 'deal after valuation month', flow_id
FROM flows WHERE deal_month > DATE '{valuation}'
UNION ALL
SELECT 'return after valuation month', NULL
FROM fund_returns WHERE month > DATE '{valuation}'
UNION ALL
SELECT 'gap in fund returns', NULL
FROM (SELECT month, lag(month) OVER (ORDER BY month) AS prev FROM fund_returns)
WHERE prev IS NOT NULL AND month <> prev + INTERVAL 1 MONTH
UNION ALL
SELECT 'deal after a full redemption', f.flow_id
FROM flows f
JOIN flows exit ON exit.investor_id = f.investor_id AND exit.class_code = f.class_code
 AND exit.full_redemption AND f.flow_id <> exit.flow_id
 AND (f.deal_month, f.flow_id) > (exit.deal_month, exit.flow_id)
UNION ALL
SELECT 'redeemed more than held', NULL
FROM holdings WHERE units_held < -1e-9
UNION ALL
SELECT 'first deal is not a subscription', flow_id
FROM flows
QUALIFY row_number() OVER (PARTITION BY investor_id, class_code ORDER BY deal_month, flow_id) = 1
    AND (full_redemption OR amount < 0)
"""


def integrity_problems(
    con: duckdb.DuckDBPyConnection, valuation: str = VALUATION_MONTH
) -> list[tuple[str, int | None]]:
    """Return every cross-row rule violation as (problem, id). An empty list means clean."""
    return con.sql(INTEGRITY_SQL.format(valuation=valuation)).fetchall()
