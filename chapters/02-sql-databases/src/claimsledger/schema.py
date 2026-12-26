"""The claims ledger schema: four tables, every rule the database can enforce written down.

Design choices (README section 3 explains each one):
- one row per *event* (a payment), not per running balance: balances are derived with window
  functions, so they can never drift out of step with the payments behind them;
- money is DECIMAL(12,2), never DOUBLE: 0.1 + 0.2 must be 0.3 in a ledger;
- foreign keys and CHECK constraints make impossible rows impossible to insert;
- column comments document meaning (signs, units, which date is which). They are also the
  documentation a text-to-SQL model reads, so they are written for a stranger.
"""

from __future__ import annotations

import duckdb

VALUATION_DATE = "2025-12-31"  # the ledger is a snapshot "as at" this date

SCHEMA_SQL = """
CREATE TABLE lines (
    line_code  VARCHAR PRIMARY KEY,
    line_name  VARCHAR NOT NULL,
    tail       VARCHAR NOT NULL CHECK (tail IN ('short', 'long'))
);

CREATE TABLE policies (
    policy_id   INTEGER PRIMARY KEY,
    line_code   VARCHAR NOT NULL REFERENCES lines (line_code),
    region      VARCHAR NOT NULL,
    start_date  DATE NOT NULL,
    end_date    DATE NOT NULL,
    premium     DECIMAL(12, 2) NOT NULL CHECK (premium > 0),
    CHECK (end_date > start_date)
);

CREATE TABLE claims (
    claim_id     INTEGER PRIMARY KEY,
    policy_id    INTEGER NOT NULL REFERENCES policies (policy_id),
    loss_date    DATE NOT NULL,
    report_date  DATE NOT NULL,
    status       VARCHAR NOT NULL CHECK (status IN ('open', 'closed')),
    CHECK (report_date >= loss_date)
);

CREATE TABLE payments (
    payment_id  INTEGER PRIMARY KEY,
    claim_id    INTEGER NOT NULL REFERENCES claims (claim_id),
    paid_date   DATE NOT NULL,
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount <> 0)
);
"""

COMMENTS: dict[tuple[str, str], str] = {
    (
        "lines",
        "tail",
    ): "short = claims settle within months (motor, home); long = years (liability)",
    ("policies", "start_date"): "first day of cover",
    (
        "policies",
        "end_date",
    ): "day after the last day of cover (cover is start_date <= d < end_date)",
    ("policies", "premium"): "written premium for the whole policy term, in GBP",
    ("claims", "loss_date"): "the day the accident happened; its year is the ACCIDENT YEAR",
    ("claims", "report_date"): "the day the insurer heard about the claim",
    (
        "claims",
        "status",
    ): "open = more payments may follow; closed = settled (possibly for nothing)",
    ("payments", "paid_date"): "the day money moved; its year is the CALENDAR (payment) YEAR",
    ("payments", "amount"): "GBP; positive = paid to the claimant, negative = a recovery received",
}

TABLES = ("lines", "policies", "claims", "payments")  # parents before children


def create_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Create the four tables (and their comments) on an empty connection."""
    con.execute(SCHEMA_SQL)
    for (table, column), text in COMMENTS.items():
        con.execute(f"COMMENT ON COLUMN {table}.{column} IS '{text}'")


def describe_schema(con: duckdb.DuckDBPyConnection) -> str:
    """Render the live schema, with comments, as compact text for a prompt or a reader.

    Read from the catalog, not from SCHEMA_SQL, so it can never describe a table that no longer
    exists or miss a column someone added.
    """
    rows = con.sql(
        """
        SELECT table_name, column_name, data_type, is_nullable, comment
        FROM duckdb_columns()
        WHERE schema_name = 'main' AND table_name IN ('lines', 'policies', 'claims', 'payments')
        ORDER BY list_position(['lines', 'policies', 'claims', 'payments'], table_name),
                 column_index
        """
    ).fetchall()
    out: list[str] = []
    current = None
    for table, column, dtype, nullable, comment in rows:
        if table != current:
            out.append(f"\nTABLE {table}")
            current = table
        null = "" if nullable else " NOT NULL"
        note = f"  -- {comment}" if comment else ""
        out.append(f"  {column} {dtype}{null}{note}")
    fks = con.sql(
        """
        SELECT table_name, constraint_column_names, referenced_table, referenced_column_names
        FROM duckdb_constraints()
        WHERE constraint_type = 'FOREIGN KEY'
        ORDER BY table_name
        """
    ).fetchall()
    out.append("\nFOREIGN KEYS")
    for table, cols, ref_table, ref_cols in fks:
        out.append(f"  {table}({', '.join(cols)}) -> {ref_table}({', '.join(ref_cols)})")
    return "\n".join(out).strip() + "\n"


INTEGRITY_SQL = """
-- Rules that span tables, so a CHECK constraint cannot hold them. Every row returned is a problem.
SELECT 'loss outside cover' AS problem, c.claim_id AS id
FROM claims c JOIN policies p USING (policy_id)
WHERE NOT (c.loss_date >= p.start_date AND c.loss_date < p.end_date)
UNION ALL
SELECT 'paid before reported', pay.payment_id
FROM payments pay JOIN claims c USING (claim_id)
WHERE pay.paid_date < c.report_date
UNION ALL
SELECT 'after valuation date', claim_id
FROM claims WHERE report_date > DATE '{valuation}'
UNION ALL
SELECT 'after valuation date', payment_id
FROM payments WHERE paid_date > DATE '{valuation}'
UNION ALL
SELECT 'negative total paid', claim_id
FROM payments GROUP BY claim_id HAVING sum(amount) < 0
"""


def integrity_problems(
    con: duckdb.DuckDBPyConnection, valuation: str = VALUATION_DATE
) -> list[tuple[str, int]]:
    """Return every cross-table rule violation as (problem, id). An empty list means clean."""
    return con.sql(INTEGRITY_SQL.format(valuation=valuation)).fetchall()
