# Interview prep — Chapter 2: SQL and database design

SQL rounds and text-to-SQL design questions. Each model answer gives the choice, where it
breaks, and how you would notice it getting worse, because that is what interviewers are
listening for.

---

**1. `INNER JOIN` or `LEFT JOIN`: how do you decide?**

By which rows you can afford to lose. `INNER JOIN` keeps only matched rows, so it's right when a
row without a match is meaningless (a deal for an investor who doesn't exist). `LEFT JOIN` keeps
every row of the left table, so it's right when the left table is the list you're reporting on
("every share class, even ones nobody has bought").

*Where it breaks:* a `WHERE` condition on the right table (`WHERE f.amount > 0`) quietly turns
a `LEFT JOIN` back into an inner one, because `NULL > 0` isn't true. Put such conditions in the
`ON` clause.

*How you'd know:* compare the row count of the result with the row count of the table you meant
to report on. A report "per class" with fewer rows than `share_classes` has lost something.

---

**2. Your investor count doubled after you added a join. What happened?**

Fan-out. Joining a parent to a child table repeats each parent once per child, so `count(*)` and
`sum()` over parent columns are inflated. Fix it by aggregating the child before joining, or by
not joining at all if the question doesn't need the child. `count(DISTINCT ...)` hides the
symptom but leaves sums wrong.

*Where it breaks:* two child tables joined to the same parent multiply: three deals and two
KYC documents give six rows per investor. And a table can fan out with no join at all: `flows`
has one row per deal, so `count(*)` on it counts deals, not investors.

*How you'd know:* check the grain. Before and after each join, ask "one row per what?", and
assert it: `count(*) = count(DISTINCT investor_id)` is a one-line test.

---

**3. Explain `ROWS` versus `RANGE` in a window frame.**

`ROWS` counts physical rows: "the two rows before this one". `RANGE` works on the `ORDER BY`
value: rows with the same value are peers and enter or leave the frame together. With an
`ORDER BY` and no frame, the default is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, so a
running total shows the same figure for a top-up and a redemption in the same month.

*Where it breaks:* `ROWS` with a non-unique `ORDER BY` is non-deterministic: which tied row comes
first is up to the engine. Running totals need both `ROWS` and a unique tie-breaker.

*How you'd know:* a test with deliberate ties (two deals in one month). If the result changes
between runs or versions, your order isn't total.

---

**4. `row_number()`, `rank()` or `dense_rank()` for "largest subscription per class"?**

`row_number()` with a tie-breaker (`ORDER BY amount DESC, flow_id`), filtered to 1. It's the only
one that guarantees exactly one row per group, and the same row every time. `rank()` returns all
tied rows; `dense_rank()` is for "the top two distinct values".

*Where it breaks:* the business may actually want ties ("all subscriptions that share the top
amount").
Then `rank()` is right, and the question needs to say so.

*How you'd know:* row count per group. "One per class" means `count(*) = count(DISTINCT class_code)`.

---

**5. A 3-month moving average of net flows gives odd numbers after a quiet month. Why?**

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` means two preceding *rows*. If a month with no deals
has no row, the window silently stretches over a longer period. Left-join the flows onto a
calendar (`generate_series`, or a table that already has every month, like `nav_history`) and
`coalesce` to zero. Alternatively, a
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

*How you'd know:* reconciliation checks (the sum of subscriptions equals the cash received,
exactly) start failing by tiny amounts, or a total changes in its last digits between runs
because a parallel engine added the rows in a different order.

---

**7. Should the NAV be a table or a view?**

As a calculation, a view: NAV is derived from returns, fees and the previous NAV, and a stored
copy can drift from its inputs. But an **official** NAV is also a published fact. Once struck,
investors have dealt at it, and a later restated return must not silently re-price last March.
So store the official NAVs as an append-only table, keep the engine as a view, price deals off
the table, and check the two against each other every month.

*Where it breaks:* if nobody ever compares them, the table and the view quietly diverge, and
the fund is reporting numbers it can't reproduce.

*How you'd know:* a monthly integrity query, `abs(official.nav - engine.nav) > tolerance`, that
must return no rows, and an explanation on file for every one that does.

---

**8. When would you choose DuckDB over PostgreSQL, and the other way round?**

DuckDB for analytics: scanning and aggregating many rows, reading Parquet in place, running
inside a notebook, a pipeline or an application with no server to manage. PostgreSQL for
transactions: many concurrent writers, row-level updates, strict multi-user access control, a
long-lived system of record. A common 2026 setup uses both: PostgreSQL for the investor-servicing application,
Parquet exports or a lakehouse for analytics, DuckDB to query them.

*Where it breaks:* DuckDB 2.0 added a server mode, but heavy concurrent writing is still
PostgreSQL's home ground. And PostgreSQL isn't built for scanning billions of rows for one
dashboard tile.

*How you'd know:* write contention and lock waits (DuckDB in the wrong role), or slow analytical
queries and bloated indexes (PostgreSQL in the wrong role).

---

**9. Design a text-to-SQL feature for analysts. What could go wrong, and what would you build?**

What goes wrong: the SQL runs and is wrong. Typical errors are semantic (wrong join type, fan-out,
the wrong date column, "highest" read for "latest", ties), plus safety risks (a statement that writes, or a `SELECT` that reads
files). What to build:

1. A schema description with **column comments** that define meaning, given to the model.
2. A **guard**: exactly one statement, parsed by the database, and it must be a `SELECT`.
3. **Least privilege**: a read-only role or a locked-down connection (no file or network access),
   plus timeouts and row limits.
4. **Show the SQL and the assumptions** to the user, not just the answer ("I read 'end of 2024'
   as the December 2024 NAV, not the year's highest").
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

**11. What is a high-water mark, and how would you compute performance fees in SQL?**

The highest NAV per share on which a performance fee has been paid (starting at the launch
NAV). The fee is charged only on value above it: $\Phi_m = p \cdot \max(0,\, P_m - H_{m-1})$. So a
fund that falls must climb back above its old high before it earns another performance fee.

Given the NAVs, the high-water mark is a running max: `max(nav) OVER (ORDER BY month ROWS
UNBOUNDED PRECEDING)`, plus the launch NAV. But the NAV itself depends on the fee, which depends
on the high-water mark, so computing the NAV is a recursion: `WITH RECURSIVE`, one month per
step. Check it against an independent implementation, for example the same loop in Python.

*Where it breaks:* one high-water mark per share class lets an investor who buys during a
drawdown ride back up to the old high fee-free (the "free rider"); funds use equalisation or
series accounting to fix it. And a running max that forgets the launch NAV understates
drawdowns for a class that loses money in its first month.

*How you'd know:* reconcile the engine's fees against the administrator's statements each month,
and test the edge cases on purpose: a first-month loss, a long drawdown, a deal during a
drawdown.

---

**12. Find every spell when a fund was below its high-water mark.**

Gaps and islands. Flag each month `nav < hwm`. Number all months with `row_number()`, and
separately number the flagged months. Within a run of consecutive flagged months, both numbers
rise together, so their difference is constant: group by it, and each spell is one row with
its first month, last month, length and worst drawdown.

*Where it breaks:* a gap in the monthly data makes two separate spells look like one; check that
the months are consecutive first. Floating-point NAVs that equal the high-water mark "almost"
can split a spell; compare with a tolerance if the NAV is rounded anywhere.

*How you'd know:* spot-check against a chart of the NAV and the high-water mark, and test with a
tiny hand-built series where you know the spells.
