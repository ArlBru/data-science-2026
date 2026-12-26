# Interview prep — Chapter 2: SQL and database design

SQL rounds and text-to-SQL design questions. Each model answer gives the choice, where it
breaks, and how you would notice it getting worse, because that is what interviewers are
listening for.

---

**1. `INNER JOIN` or `LEFT JOIN`: how do you decide?**

By which rows you can afford to lose. `INNER JOIN` keeps only matched rows, so it's right when a
row without a match is meaningless (a payment without a claim). `LEFT JOIN` keeps every row of
the left table, so it's right when the left table is the list you're reporting on ("every line
of business, even ones with nothing paid").

*Where it breaks:* a `WHERE` condition on the right table (`WHERE pay.amount > 0`) quietly turns
a `LEFT JOIN` back into an inner one, because `NULL > 0` isn't true. Put such conditions in the
`ON` clause.

*How you'd know:* compare the row count of the result with the row count of the table you meant
to report on. A report "per line" with fewer rows than `lines` has lost something.

---

**2. Your claim count doubled after you added a join. What happened?**

Fan-out. Joining a parent to a child table repeats each parent once per child, so `count(*)` and
`sum()` over parent columns are inflated. Fix it by aggregating the child before joining, or by
not joining at all if the question doesn't need the child. `count(DISTINCT ...)` hides the
symptom but leaves sums wrong.

*Where it breaks:* two child tables joined to the same parent multiply: three payments and two
notes give six rows per claim.

*How you'd know:* check the grain. Before and after each join, ask "one row per what?", and
assert it: `count(*) = count(DISTINCT claim_id)` is a one-line test.

---

**3. Explain `ROWS` versus `RANGE` in a window frame.**

`ROWS` counts physical rows: "the two rows before this one". `RANGE` works on the `ORDER BY`
value: rows with the same value are peers and enter or leave the frame together. With an
`ORDER BY` and no frame, the default is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, so a
running total shows the same figure for two same-day payments.

*Where it breaks:* `ROWS` with a non-unique `ORDER BY` is non-deterministic: which tied row comes
first is up to the engine. Running totals need both `ROWS` and a unique tie-breaker.

*How you'd know:* a test with deliberate ties (two payments on one date). If the result changes
between runs or versions, your order isn't total.

---

**4. `row_number()`, `rank()` or `dense_rank()` for "top claim per line"?**

`row_number()` with a tie-breaker (`ORDER BY total DESC, claim_id`), filtered to 1. It's the only
one that guarantees exactly one row per group, and the same row every time. `rank()` returns all
tied rows; `dense_rank()` is for "the top two distinct values".

*Where it breaks:* the business may actually want ties ("all claims that share the top amount").
Then `rank()` is right, and the question needs to say so.

*How you'd know:* row count per group. "One per line" means `count(*) = count(DISTINCT line)`.

---

**5. A moving average in SQL gives odd numbers around holidays. Why?**

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` means two preceding *rows*. If a month (or day) with
no events has no row, the window silently stretches over a longer period. Build a calendar
(`generate_series`), left-join the counts onto it and `coalesce` to zero. Alternatively, a
`RANGE` frame with an interval (`RANGE BETWEEN INTERVAL 2 MONTH PRECEDING AND CURRENT ROW`) works on
the dates themselves.

*Where it breaks:* the first periods have a shorter window; decide whether to show them, mark them
or drop them.

*How you'd know:* check that consecutive periods in the output differ by exactly one step.

---

**6. Why would you store money as `DECIMAL` and not `DOUBLE`?**

`DOUBLE` is binary floating point: 0.1 has no exact representation, so sums drift by fractions of
a penny and equality checks fail. `DECIMAL(p, s)` stores exact base-10 values. In a ledger,
totals must reconcile to the penny.

*Where it breaks:* `DECIMAL` arithmetic can overflow its precision on huge sums, and some
operations (division, `avg`) return floating point anyway. Statistical modelling usually
converts to float on purpose.

*How you'd know:* reconciliation checks (the sum of payments equals the ledger total, exactly)
start failing by tiny amounts.

---

**7. Should `claims` have a `total_paid` column?**

Usually not. It duplicates a fact derivable from `payments`, and every write path must keep the
two in step, in the same transaction. Derive it with a view or a scheduled summary table.
Denormalise only after measuring that the derivation is too slow, and then let the database
maintain it (a trigger) and add a check that compares it with the source.

*Where it breaks:* very high read volume, or an operational system that genuinely can't afford
the aggregation. Then a maintained column is a reasonable trade.

*How you'd know:* a nightly integrity query, `total_paid <> sum(payments.amount)`, that must
return no rows.

---

**8. When would you choose DuckDB over PostgreSQL, and the other way round?**

DuckDB for analytics: scanning and aggregating many rows, reading Parquet in place, running
inside a notebook, a pipeline or an application with no server to manage. PostgreSQL for
transactions: many concurrent writers, row-level updates, strict multi-user access control, a
long-lived system of record. A common 2026 setup uses both: PostgreSQL for the application,
Parquet exports or a lakehouse for analytics, DuckDB to query them.

*Where it breaks:* DuckDB 2.0 added a server mode, but heavy concurrent writing is still
PostgreSQL's home ground. And PostgreSQL isn't built for scanning billions of rows for one
dashboard tile.

*How you'd know:* write contention and lock waits (DuckDB in the wrong role), or slow analytical
queries and bloated indexes (PostgreSQL in the wrong role).

---

**9. Design a text-to-SQL feature for analysts. What could go wrong, and what would you build?**

What goes wrong: the SQL runs and is wrong. Typical errors are semantic (wrong join type, fan-out,
the wrong date column, ties), plus safety risks (a statement that writes, or a `SELECT` that reads
files). What to build:

1. A schema description with **column comments** that define meaning, given to the model.
2. A **guard**: exactly one statement, parsed by the database, and it must be a `SELECT`.
3. **Least privilege**: a read-only role or a locked-down connection (no file or network access),
   plus timeouts and row limits.
4. **Show the SQL and the assumptions** to the user, not just the answer ("I read 2024 as the
   payment year").
5. An **evaluation set**: questions with trusted reference queries, run against more than one
   database, including a small adversarial one.

*Where it breaks:* questions nobody wrote a reference for, ambiguous business terms, and schema
changes that make the comments stale.

*How you'd know:* track the pass rate on the evaluation set for every model or prompt change,
and log how often users edit the generated SQL before trusting it.

---

**10. How do you test whether two SQL queries are equivalent?**

In general you can't prove it (query equivalence is undecidable in full SQL), so you test it:
run both on several databases and compare results as multisets (sorted, unless order is part of
the question), columns by position, numbers with a tolerance. Include a small hand-built
database with the cases the question is about: ties, `NULL`s, empty groups, negative amounts.

*Where it breaks:* two queries can agree on every database you have and differ on one you don't.
More varied test data, including randomly generated databases, narrows the gap; it never closes it.

*How you'd know:* when a new edge case turns up in production, add it to the test database, and
watch which previously "passing" queries fail.

---

**11. What is the chain ladder, and when does it fail?**

A reserving method. Arrange cumulative paid claims by accident year and development year,
estimate volume-weighted link ratios $\hat f_k = \sum_i C_{i,k+1} / \sum_i C_{i,k}$, multiply
the remaining ones together, and project each accident year's paid to ultimate. The difference
between ultimate and paid is the reserve. In SQL it's a handful of window functions (`sum`,
`lead`, `product`).

*Where it fails:* young years in long-tail lines (a noisy factor times a small paid amount), a
change in how fast claims are settled (past patterns stop applying), and development beyond the
triangle (no tail factor). Bornhuetter–Ferguson and incurred triangles are the usual remedies.

*How you'd know:* actual-versus-expected: each year, compare what was actually paid with what the
previous year's factors predicted. A run of misses in one direction means the pattern has shifted.
