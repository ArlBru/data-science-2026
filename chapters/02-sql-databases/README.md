<!-- PLAN:START -->
# Chapter 2 — SQL and database design

**Status:** live

| | |
| --- | --- |
| Still holds | Joins, window functions, schema design |
| New by 2026 | DuckDB on Parquet; text-to-SQL with an LLM, then checking the query it wrote |
| Project | A synthetic hedge fund's investor ledger in DuckDB: share classes and flows, a 2-and-20 fee engine with a high-water mark, window-function analytics, and LLM-written queries tested against hand-written ones |
| A(rl)I-math content | "Window functions are a moving average for tables" |
| Interview prep | SQL rounds and text-to-SQL design questions |
<!-- PLAN:END -->

> SQL is the oldest language in your toolkit and it will outlive most of the others.
> In 2026 a model can write it for you in a second. It can also be wrong in a second,
> with perfect syntax and a straight face. This chapter teaches you to write SQL you trust,
> and to check SQL you didn't write. Our test subject: a hedge fund's fees.
> — Arli Bru

## In this folder

| File | What it is |
| --- | --- |
| `README.md` | This lesson, with exercises and solutions |
| `notebook.ipynb` | The project, worked end to end (runs offline) |
| `src/fundledger/` | The project code: a synthetic hedge fund's investor ledger in DuckDB, a 2-and-20 fee engine with a high-water mark in SQL, window-function analytics, and a checker for LLM-written SQL |
| `tests/test_fundledger.py` | 62 tests, none of which touch the network |
| `carousel_brief.md`, `reel.md` | A(rl)I-math content briefs |
| `interview.md` | Interview questions this chapter prepares you for |

```bash
uv sync                                          # once, from the repo root
uv run pytest chapters/02-sql-databases
uv run python -m fundledger                      # check the sample "LLM" queries, offline
uv run python -m fundledger --live               # ask a real model (needs ANTHROPIC_API_KEY)
uv run --with jupyter jupyter lab chapters/02-sql-databases/notebook.ipynb
```

---

## 1. What still holds

SQL was standardised in 1986. The three ideas below were true then and they are true now.

### Joins: say which rows you are allowed to lose

A join answers "which rows survive?". Pick it by the rows you can't afford to lose.

| Join | Keeps | Use it when |
| --- | --- | --- |
| `INNER JOIN` | only rows with a match on both sides | a missing match means the row is meaningless |
| `LEFT JOIN` | every row on the left; `NULL`s where the right has no match | the left table is your list of "things to report on" |
| `NOT EXISTS (...)` (an **anti-join**) | left rows with *no* match | "share classes nobody has bought", "investors who never redeemed" |
| `CROSS JOIN` | every combination | building a grid (every class × every month) to fill in later |

Two traps catch everyone at least once.

**Fan-out.** Join a parent to a child table and each parent appears once *per child*. An investor with three subscriptions becomes three rows, so `count(*)` counts subscriptions, not investors. After joining accounts to their flows, the number of rows is

$$\text{rows} = \sum_{j} \max(1,\, d_j)$$

where $d_j$ is the number of deals on account $j$. The fix is to aggregate the child *before* joining, or to count what you mean: `count(DISTINCT investor_id)`.

**`NOT IN` and `NULL`.** `x NOT IN (1, 2, NULL)` is never true. SQL has three truth values, and "is 3 different from an unknown value?" is *unknown*, not *true*. One `NULL` in the subquery and `NOT IN` silently returns nothing. `NOT EXISTS` has no such trap. It matters here: in this ledger, `flows.amount` is `NULL` for every full redemption.

### Window functions: an aggregate that keeps its rows

`GROUP BY` squashes each group into one row. A window function computes over a group **and keeps every row**, so you can put the running total next to the deal that produced it.

```sql
sum(units) OVER (
    PARTITION BY investor_id, class_code          -- which rows belong together
    ORDER BY deal_month, flow_id                   -- in what order
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW   -- which of them to add up
)
```

Written as maths, the units account $j$ holds in month $m$ are the running sum of its deals $\Delta u_{j,k}$:

$$u_{j,m} = \sum_{k \le m} \Delta u_{j,k}$$

The three parts of `OVER (...)`, and the trap in each:

| Part | Job | Trap |
| --- | --- | --- |
| `PARTITION BY` | restart the calculation per group | forget it and "units held per account" runs across every investor |
| `ORDER BY` | define "before" and "after" | ties make the order ambiguous: add a tie-breaker (`flow_id`) |
| frame (`ROWS` / `RANGE`) | which rows around the current one count | with `ORDER BY` and no frame, SQL uses `RANGE ... CURRENT ROW`, which lumps tied rows together |

That last trap deserves its own example. If an investor tops up 100,000 and redeems 40,000 in the same month, a running total ordered by `deal_month` alone, with the default frame, shows **60,000 on both rows**. `RANGE` treats rows with equal `ORDER BY` values as one "peer group". Add `flow_id` to the `ORDER BY` and say `ROWS`, and you get 100,000 then 60,000 (Exercise 2).

The ranking functions differ only in how they treat ties. On subscriptions of 1,000,000, 1,000,000 and 250,000:

| Function | Gives | Use it for |
| --- | --- | --- |
| `row_number()` | 1, 2, 3 | "exactly one per group", with a tie-breaker in `ORDER BY` |
| `rank()` | 1, 1, 3 | competition ranking: ties share, then a gap |
| `dense_rank()` | 1, 1, 2 | "the top 2 distinct values" |

And the two you'll use every week: `lag(x)` (the previous row's value) and `lead(x)` (the next one).

**`QUALIFY`** filters on a window function's result, the way `HAVING` filters on an aggregate. DuckDB, Snowflake, BigQuery and Databricks support it; PostgreSQL doesn't, so there you wrap the query in a subquery and filter outside.

```sql
SELECT class_code, flow_id, amount
FROM flows
WHERE amount > 0
QUALIFY row_number() OVER (PARTITION BY class_code ORDER BY amount DESC, flow_id) = 1
```

### Schema design: make impossible rows impossible

A good schema is a list of promises the database keeps for you, so your queries don't have to.

1. **One fact in one place.** A share class's fee terms live in `share_classes`, once. Flows point at the class by `class_code`. Copy the fee rate into every flow and one day the copies disagree.
2. **Store facts, derive numbers.** The ledger stores what was *instructed* (each subscription and redemption) and what was *observed* (the portfolio's gross return). NAV, fees, units and holdings are **views** derived from those, so they can never drift out of step with them. (Exercise 8 is about the day someone wants to store the NAV anyway, and why they might be right.)
3. **Record what was actually instructed.** A subscription or a partial redemption is an amount of money. A full redemption is "all my shares": it has no amount, and storing one would be inventing a number. So `full_redemption` is a flag, and a `CHECK` says exactly one of the two is filled in.
4. **Keys and constraints.** `PRIMARY KEY` (no duplicates), `REFERENCES` (no orphans), `NOT NULL`, `CHECK (amount <> 0)`, `CHECK (perf_fee_rate BETWEEN 0 AND 0.5)`, `CHECK (day(deal_month) = 1)`. Each one deletes a whole class of bugs before it exists.
5. **Money is `DECIMAL`, never `DOUBLE`.** In floating point, `0.1 + 0.2` is `0.30000000000000004`, and a sum of a thousand doubles can change in its last digits when the rows are added in a different order. Subscriptions are stored as `DECIMAL(14, 2)`, exact to the cent. Returns and NAV per share are computed prices, so they are `DOUBLE`, and any total built from them is compared with a tolerance.
6. **Name your dates by what happened.** `launch_month`, `deal_month`, and the `month` a return was earned. A column **comment** says which is which, for humans and, as you'll see, for models.

Some rules span rows or tables, so a `CHECK` can't hold them: no deal before a class launches, nothing after a full redemption, no redeeming more than you hold, no gaps in the monthly returns. The project runs those as an **integrity query**: a `UNION ALL` of "rows that break a rule", which must come back empty.

---

## 2. What is new by 2026, and why it matters

### DuckDB 2.0: the analytics database that lives in your process

[DuckDB](https://duckdb.org) is an analytical SQL database that runs inside your Python process: no server, no setup, `pip install` and go. **DuckDB 2.0.0 LTS** came out on 21 October 2026, with support until at least October 2027; this course pins **2.0.1**. What changed, in brief:

- **A new parser.** A PEG-based parser replaces the one DuckDB inherited from PostgreSQL, and error messages now point at the place in your SQL where things went wrong.
- **An optional server.** DuckDB can now serve a database to other clients (`-serve` / `-connect`, and a `CONNECT` statement). Embedded is still the default, and it's all this course needs.
- **More SQL:** triggers, `VARIANT` for semi-structured data, data-modifying CTEs, `FETCH FIRST`.
- **Files from 2.0 can't be opened by 1.x.** Upgrading a shared `.duckdb` file is a one-way door.
- **Python client changes.** Relations (what `con.sql(...)` returns) no longer have `fetchone()`, because a relation keeps no result and re-runs its query on every read. Use `con.execute(...)` for a cursor, or `rel.fetchall()`, or `rel.pl()` for Polars. Code written for DuckDB 1.x that calls `con.sql(q).fetchone()` breaks; this chapter's tests hit exactly that on day one.

The SQL in this chapter is deliberately portable. `GROUP BY ALL`, `QUALIFY` and `FROM`-first queries are DuckDB conveniences; everything else runs on PostgreSQL with small changes.

### DuckDB on Parquet: the file *is* the table

[Parquet](https://parquet.apache.org) is a column-oriented file format: each column is stored together, compressed, with min/max statistics per block. DuckDB queries it directly:

```sql
SELECT class_code, sum(amount)
FROM read_parquet('flows/*.parquet')
WHERE deal_month >= DATE '2025-01-01'
GROUP BY ALL;
```

It reads only the columns the query names (**projection pushdown**) and skips blocks whose statistics rule them out (**filter pushdown**). For analytics this changes the workflow: data lands as Parquet files in a folder or a bucket (a fund administrator's monthly export, say), and you point SQL at them. No load step, no database server. The project exports its four fact tables to Parquet, rebuilds the ledger from the files, and checks that the fees come out the same.

The next step up is a **lakehouse table format**, a catalogue on top of Parquet files that adds transactions and time travel. DuckDB's own, **DuckLake**, reached 1.1 alongside DuckDB 2.0. You'll meet it again in chapter 14.

### PostgreSQL 19 in one paragraph

The database most production systems still run on released **PostgreSQL 19** on 19 November 2026. For this chapter the interesting bit is that `lag`, `lead`, `first_value`, `last_value` and `nth_value` now accept **`IGNORE NULLS`** ("the last non-missing value", a common need with sparse prices). Also new: `INSERT ... ON CONFLICT DO SELECT` for "get or create", and `REPACK (CONCURRENTLY)` to reclaim table bloat without blocking.

### Text-to-SQL: models are good, and that is exactly the danger

By the end of 2026, asking a model "how many investors does each share class have?" and getting SQL back is ordinary. How good is it? Two public benchmarks:

- **BIRD** (realistic databases, dirty values): the leaderboard's top system scores **83.62 %** execution accuracy on the hidden test set (December 2026), against **92.96 %** for data engineers and database students.
- **Spider 2.0** (enterprise warehouses, huge schemas, multi-step work): when it launched in 2024, the best model solved **17.1 %** of tasks. Agentic systems now report about **76 %** on its Spider 2.0-Lite setting.

So a strong system still gets roughly one question in six wrong on BIRD, and the wrong answers don't look wrong. They run, they return a tidy table, and the numbers are plausible. The mistakes are rarely syntax errors. They are **meaning** errors: an inner join where a left join was needed, counting rows instead of investors, `rank()` where the question wanted exactly one row, or "the NAV at the end of 2024" read as "the highest NAV in 2024". Those are exactly the mistakes the project's sample candidates make, and every one of them is also a mistake people make.

The 2026 skill is not "write the prompt"; it's **check the query**. The recipe this chapter builds:

1. **Document the schema for a stranger.** Column comments that say which month is which, what the sign of an amount means and which numbers are *per share*. The project feeds the *live* catalogue, comments included, to the model.
2. **Guard before you run.** Exactly one statement, and DuckDB's own parser must say it is a `SELECT`. A regex for "starts with SELECT" passes `SELECT 1; DROP TABLE flows`.
3. **Run it somewhere harmless.** A `SELECT` can still read files (`read_csv('/home/you/.ssh/...')` is a `SELECT`). The project's checking connections set `enable_external_access = false` and then `lock_configuration = true`, so the query can't turn it back on.
4. **Compare results, not text.** Two correct queries can look nothing alike. Run the candidate and a trusted reference, compare the rows (as a multiset unless the question fixes an order; columns by position; numbers with a tolerance).
5. **On more than one database.** Agreement on one dataset is evidence, not proof. A tiny hand-built database whose every row exists to break something catches what the big realistic one misses.

---

## 3. The project: `fundledger`, or what "2 and 20" really costs

A hedge fund charges two fees. A **management fee**, say 2 % a year, on the money it manages, whether it makes money or not. And a **performance fee**, say 20 %, on the gains it makes for you. "2 and 20".

The catch is in "the gains". If the fund rises from 100 to 120, falls to 90 and climbs back to 120, has it made a gain since the fall? From 90, yes: 30 points. For the investor who was there at 120, no: they're back where they started. The **high-water mark** settles it. The performance fee is only charged on value above the highest NAV the investor has already paid fees on. Fall, and you must climb back above the old high before the fund earns a performance fee again.

`fundledger` builds a **synthetic** fund and asks it three kinds of question:

1. **The fee engine:** NAV per share, management and performance fees, and the high-water mark, month by month, in SQL, checked against a plain-Python reference.
2. **Investor relations:** each investor's units, value and fees; drawdowns and how long the fund spent "under water"; rolling returns; net flows.
3. **Trust:** six questions, each with a hand-written reference, and a checker that tests SQL written by something else.

### The data: synthetic, with the awkward bits kept

`synthetic_ledger(seed=2026)` creates a fund that trades monthly from January 2021 to December 2025. It has 150 investors and 303 deals (subscriptions, top-ups, partial and full redemptions), with one gross portfolio return per month. All of it is invented: this is not a real fund, and the returns aren't anyone's track record.

| Class | Fees | Launched | Who |
| --- | --- | --- | --- |
| `A` | 2 % and 20 % | Jan 2021 | the main class |
| `F` (founders) | 1 % and 10 % | Jan 2021, closed to new investors from July 2021 | early backers |
| `I` (institutional) | 1.5 % and 15 % | Jul 2022, in the middle of the drawdown | pensions, endowments, funds of funds |

The returns have three regimes: a strong 2021, a bad 2022, then a long recovery. The bad year is what makes the high-water mark bite. Class `A` fell 22.6 % below its high and spent **32 months under water** (January 2022 to August 2024), charging no performance fee at all in 2022 and 2023.

### The schema

Four tables of facts, three views of derived numbers:

```sql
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
```

| Object | Kind | Holds |
| --- | --- | --- |
| `share_classes` | table | fee terms, launch month, initial NAV (100) |
| `investors` | table | type and domicile, nothing personal |
| `fund_returns` | table | the portfolio's gross return each month, the same for every class |
| `flows` | table | every deal, exactly as instructed |
| `nav_history` | view | the fee engine: NAV per share, fees per share and HWM, per class and month |
| `dealing` | view | every flow priced: units bought or sold, cash moved |
| `holdings` | view | every account, every month it holds shares: units, value, fees paid |

Deals happen on the first day of a month, at that month's **opening NAV** (last month's closing NAV). Try inserting a subscription of zero, a full redemption that names an amount, or a deal on the 15th: DuckDB refuses all three, and the notebook shows the messages.

### The fee engine

For one share class, write $N_{m-1}$ for the opening NAV per share in month $m$, $r_m$ for the gross return, $a$ for the annual management fee rate and $p$ for the performance fee rate. Each month:

$$P_m = N_{m-1}\,(1 + r_m) - N_{m-1}\,\tfrac{a}{12}$$

$$\Phi_m = p \cdot \max(0,\, P_m - H_{m-1})$$

$$N_m = P_m - \Phi_m$$

$$H_m = \max_{0 \le k \le m} N_k$$

$P_m$ is the value per share after the management fee. $\Phi_m$ is the performance fee: $p$ times the part of $P_m$ above the high-water mark, and nothing if $P_m$ is below it. $N_m$ is the closing NAV, and $H_m$ is the new high-water mark: the highest closing NAV so far, starting from $H_0 = N_0$. The **drawdown** is how far below that the NAV sits:

$$D_m = \frac{N_m}{H_m} - 1$$

**A worked example** (it's `worked_example_tables()` in the code, and a test). $N_0 = 100$, $a = 1.2\,\%$ so $a/12 = 0.1\,\%$, $p = 20\,\%$, and three months of gross returns: +10 %, −10 %, +15 %.

| Month | $N_{m-1}$ | $r_m$ | $P_m$ | $\Phi_m$ | $N_m$ | $H_m$ |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 100.00 | +10 % | $110.00 - 0.10 = 109.90$ | $0.2 \times 9.90 = 1.98$ | 107.92 | 107.92 |
| 2 | 107.92 | −10 % | $97.128 - 0.10792 = 97.02008$ | 0 (below 107.92) | 97.02008 | 107.92 |
| 3 | 97.02008 | +15 % | $111.57309 - 0.09702 = 111.47607$ | $0.2 \times 3.55607 = 0.71121$ | 110.76486 | 110.76486 |

In month 3 the fund gains 14.2 % after fees, but the performance fee is charged only on the 3.56 per share above the old high of 107.92. The first 10.90 of the climb just won back what month 2 lost.

### One recursion, then window functions

Look at the equations again. $H_m$ is a running maximum, which is a window function: `max(nav) OVER (ORDER BY month ROWS UNBOUNDED PRECEDING)`. But $N_m$ depends on $\Phi_m$, which depends on $H_{m-1}$, which depends on earlier $N$s. You can't compute the column you need for the running max until you've computed the running max. That's a **recursion**, and SQL has a tool for it: `WITH RECURSIVE`.

```sql
WITH RECURSIVE engine AS (
    SELECT class_code, 0 AS m, initial_nav AS nav, initial_nav AS hwm, ...   -- month 0
    FROM share_classes
    UNION ALL
    SELECT ..., pre - perf_fee AS nav, greatest(hwm, pre - perf_fee) AS hwm   -- month m from m - 1
    FROM engine e JOIN class_months cm ON cm.class_code = e.class_code AND cm.m = e.m + 1 ...
)
```

The full query is the `nav_history` view in `schema.py`. Two checks keep it honest. The tests run the same engine in plain Python (`fees.py`) and require the two to agree on every class and month. And they check that the recursion's `hwm` equals the window function's running max of `nav` exactly. Once `nav_history` exists, everything else in the project is window functions over it:

| Question | SQL |
| --- | --- |
| units held by each account, every month | calendar of months × accounts, `LEFT JOIN` the deals, `sum(units) OVER (... ROWS UNBOUNDED PRECEDING)` |
| a full redemption's units | minus the sum of the account's earlier units: `sum(...) OVER (... ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)` |
| net flows with a 3-month moving average | `avg(net_flow) OVER (... ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)` |
| rolling 12-month return | `product(nav / opening_nav) OVER (... ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) - 1` |
| spells under water | gaps and islands: `row_number() OVER (...) - row_number() OVER (PARTITION BY ..., nav < hwm ...)` |
| largest investors per class | `row_number() ... QUALIFY rank_in_class <= 3` |

Two of those deserve a line of maths. The moving average of net flows $F_m$:

$$\bar F_m = \tfrac{1}{3}\,(F_{m-2} + F_{m-1} + F_m)$$

"2 preceding rows" only means "2 preceding months" if every month has a row. A month with no deals has no row in a `GROUP BY`, so the query left-joins the flows onto `nav_history`, which has one row for every month the class traded: the calendar. The rolling 12-month return compounds, it doesn't add:

$$R^{12}_m = \prod_{k=m-11}^{m} (1 + r_k) - 1$$

where $r_k = N_k / N_{k-1} - 1$ is the net return. The query returns `NULL` until a class has twelve months of history, rather than a "12-month" return over five.

**Gaps and islands** is the classic interview trick in that table. Number every month 1, 2, 3, …; separately number the under-water months 1, 2, 3, … Within a run of consecutive under-water months, both counters go up together, so their *difference* is constant: an island id. Group by it and each spell under water becomes one row, with its length and worst drawdown.

### The free rider

The worked example has a second investor, who buys 10,000 shares at the start of month 3, at 97.02008. Both investors then hold 10,000 shares, so both pay the same performance fee that month, 7,112.14. For investor 1 that's fair: they had lost 10.1 % and the fund only charged on the part above their old high. Investor 2, though, gained 14.46 per share before the performance fee and was charged on only 3.56 of it. The climb from 97.02 to 107.92 was fee-free for them, because the high-water mark belongs to the *class*, not to the investor.

Real funds fix this with **equalisation** or **series accounting** (a separate series of shares, and so a separate high-water mark, for each month's new money). This project keeps one high-water mark per class on purpose, so you can see the problem. Exercise 5 asks you to measure it.

### Text-to-SQL, checked

`questions.py` holds six questions an investor-relations team might ask, each with a hand-written reference query. `SAMPLE_CANDIDATES` holds one candidate per question. They are **written by hand to imitate typical text-to-SQL mistakes**, not captured model output, so the result is identical on every run. `python -m fundledger --live` asks a real model instead (it reads `ANTHROPIC_API_KEY`; the model defaults to `claude-sonnet-5-6` and can be changed with `DS26_LLM_MODEL`).

```
$ uv run python -m fundledger
2/6 candidate queries match the reference
  FAIL  net_new_money_by_class         mismatch  [edge cases] 3 rows, expected 4
  FAIL  investors_per_class            mismatch  [synthetic] row 1 differs: got ('A', 167.00), expected ('A', 96.00)
  FAIL  largest_subscription_per_class mismatch  [edge cases] 5 rows, expected 3
  PASS  max_drawdown_by_class          ok        matches on 2 database(s)
  FAIL  nav_at_end_of_2024             mismatch  [synthetic] row 1 differs: got ('A', 120.01), expected ('A', 118.45)
  PASS  fully_redeemed_investors       ok        matches on 2 database(s)
```

| Question | Candidate's mistake | Caught by |
| --- | --- | --- |
| `net_new_money_by_class` | `INNER JOIN` drops a class with no flows | edge-case database only |
| `investors_per_class` | `count(*)` counts subscriptions, so top-ups count twice | synthetic database |
| `largest_subscription_per_class` | `rank()` keeps all tied subscriptions | edge-case database only |
| `max_drawdown_by_class` | none: it rebuilds the high-water mark itself, and gets it right | passes |
| `nav_at_end_of_2024` | "at the end of 2024" read as "the highest NAV in 2024" | synthetic database |
| `fully_redeemed_investors` | none: `amount IS NULL` means "full redemption" here, because a `CHECK` says so | passes |

**Agreement is evidence, not proof.** On the big synthetic ledger alone, four of six candidates "pass". The two extra failures come from `edge_case_tables()`: about two dozen hand-written rows, each there to break something. There's a seed class `S` with no investors, two pairs of exactly tied subscriptions, a top-up, a partial and a full redemption, and a class launched part-way through. The big database tells you a query is plausible. The small one tells you whether it handles the cases the question was really about.

### Design

| Module | Job |
| --- | --- |
| `schema.py` | Tables, the three views (the fee engine is `nav_history`), column comments, `describe_schema`, integrity checks |
| `fees.py` | The same fee engine in plain Python: the reference the SQL is tested against |
| `ledger.py` | Build a database from rows, export to and rebuild from Parquet, `lock_down` a connection |
| `synth.py` | The synthetic fund (seeded, reproducible) |
| `edge.py` | The edge-case ledger and the hand-worked fee example |
| `analytics.py` | Window-function queries, as plain SQL constants |
| `questions.py` | The six questions, references and sample candidates |
| `texttosql.py` | `guard`, `compare_rows`, `check_candidate`, `run_benchmark`, `extract_sql` |
| `llm.py` | Optional live model over plain `httpx`, with an injectable transport for tests |

As in chapter 1, only one module knows the network exists, and its tests swap the network for an `httpx.MockTransport`.

---

## 4. Exercises

Try each one before you open the solution.

**Exercise 1. Counting the wrong thing.**
The `investors_per_class` candidate says class `A` has 167 investors; the reference says 96. The candidate is `SELECT class_code, COUNT(*) FROM flows WHERE amount > 0 GROUP BY class_code`. Explain the 167, and give the fix.

<details><summary>Solution</summary>

`flows` has one row per *deal*, not per investor. Every top-up is another row with `amount > 0`, so `count(*)` counts the 96 first subscriptions plus 71 top-ups. The fix is `count(DISTINCT investor_id)`.

This is the same disease as fan-out, without a join: the table's grain ("one row per deal") isn't the question's grain ("one row per investor"). Before writing the aggregate, say the grain out loud.
</details>

**Exercise 2. Peers in a frame.**
Suppose investor 7 deals twice in class `A` in March 2025: a top-up of 100,000 (flow 41) and a partial redemption of 40,000 (flow 42). What does each column return for those two rows?

```sql
SELECT flow_id,
       sum(amount) OVER (ORDER BY deal_month)                     AS a,
       sum(amount) OVER (ORDER BY deal_month, flow_id)            AS b,
       sum(amount) OVER (ORDER BY deal_month ROWS UNBOUNDED PRECEDING) AS c
FROM flows WHERE investor_id = 7 AND class_code = 'A' AND deal_month = DATE '2025-03-01';
```

<details><summary>Solution</summary>

- `a`: 60,000 and 60,000. The default frame is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, and both rows share the same `deal_month`, so each row's frame contains both.
- `b`: 100,000 and 60,000. Adding `flow_id` breaks the tie, so each row has its own position.
- `c`: 100,000 and 60,000, or −40,000 and 60,000. `ROWS` counts physical rows, but with only `deal_month` in the `ORDER BY` the database may put either deal first. The answer can change between runs or versions.

Only `b` is both per-deal and deterministic. That's why the `dealing` view orders by `deal_month, flow_id` and says `ROWS`.
</details>

**Exercise 3. Three rankings.**
In the edge-case ledger, class `A` has subscriptions of 1,000,000 (flow 1), 1,000,000 (flow 3) and 250,000 (flow 6). Write down `row_number()`, `rank()` and `dense_rank()` over `ORDER BY amount DESC`. Which query answers "the largest subscription, ties to the lower flow_id"?

<details><summary>Solution</summary>

| flow | amount | `row_number` | `rank` | `dense_rank` |
| --- | --- | --- | --- | --- |
| 1 | 1,000,000 | 1 or 2 | 1 | 1 |
| 3 | 1,000,000 | 1 or 2 | 1 | 1 |
| 6 | 250,000 | 3 | 3 | 2 |

Only `row_number() OVER (PARTITION BY class_code ORDER BY amount DESC, flow_id) = 1` is right: exactly one row per class, and always the same one. `rank() = 1` returns both tied flows (the sample candidate's bug). `row_number()` without the `flow_id` tie-breaker returns one row, but which one is up to the engine.
</details>

**Exercise 4. The fee engine by hand.**
$N_0 = 100$, $a = 1.2\,\%$, $p = 20\,\%$, gross returns +5 %, −8 %, +12 %. Compute $P_m$, $\Phi_m$, $N_m$ and $H_m$ for the three months, and the drawdown $D_2$.

<details><summary>Solution</summary>

Month 1: $P_1 = 105.00 - 0.10 = 104.90$. $\Phi_1 = 0.2 \times (104.90 - 100) = 0.98$. $N_1 = 103.92$, $H_1 = 103.92$.

Month 2: $P_2 = 103.92 \times 0.92 - 0.10392 = 95.6064 - 0.10392 = 95.50248$. Below the high-water mark, so $\Phi_2 = 0$. $N_2 = 95.50248$, $H_2 = 103.92$, and $D_2 = 95.50248 / 103.92 - 1 = -8.10\,\%$.

Month 3: $P_3 = 95.50248 \times 1.12 - 0.09550 = 106.96278 - 0.09550 = 106.86728$. $\Phi_3 = 0.2 \times (106.86728 - 103.92) = 0.58946$. $N_3 = 106.27782$, $H_3 = 106.27782$.

Check it: `nav_path([0.05, -0.08, 0.12], 0.012, 0.20)`.
</details>

**Exercise 5. Measure the free ride.**
In the worked example, investor 2 buys 10,000 shares at 97.02008 at the start of month 3. With **series accounting**, their shares would have their own high-water mark, starting at their purchase price. How much performance fee would investor 2 have paid in month 3? How much did they pay with one class-wide high-water mark?

<details><summary>Solution</summary>

With their own high-water mark $H = 97.02008$: $P_3 = 111.47607$, so $\Phi_3 = 0.2 \times (111.47607 - 97.02008) = 2.89120$ per share, or **28,912.0** on 10,000 shares.

With the class-wide mark of 107.92 they paid $0.71121$ per share, or **7,112.1**. The free ride is worth about 21,800 to investor 2, and it comes straight out of the manager's pocket, not other investors'. (The reverse case, buying *above* the class's high-water mark after a fee-free stretch, hurts the investor instead.) Equalisation and series accounting exist so that every investor pays the fee on their own gain.
</details>

**Exercise 6. The running max that forgot where it started.**
A colleague computes the high-water mark as `max(nav) OVER (PARTITION BY class_code ORDER BY month ROWS UNBOUNDED PRECEDING)` and the max drawdown as `min(nav / that) - 1`. On the synthetic fund it gives −22.6 % for `A` and −21.8 % for `F`, matching `nav_history`. For `I` it gives −12.4 %; the reference says −14.1 %. What went wrong, and why do `A` and `F` hide it?

<details><summary>Solution</summary>

The high-water mark starts at the **initial** NAV, $H_0 = N_0 = 100$, which isn't a closing NAV in any month, so it isn't in the `nav` column. Class `I` launched in July 2022, in the middle of the drawdown, and closed its first month at 98.15. The forgetful running max starts at 98.15 instead of 100, so every drawdown until `I` regains 100 is measured from too low a peak, and the worst one looks 1.7 points milder than it was.

`A` and `F` also fell in their first month (to 99.05 and 99.13), but both then rose well above 100 before their deep 2022 drawdown, so the missing 100 never mattered to the *maximum* drawdown. The bug was there; the data just didn't show it.

Two fixes: include the initial NAV in the max (`greatest(initial_nav, max(nav) OVER ...)`), or take the max of `greatest(opening_nav, nav)`, since the first month's opening NAV *is* the initial NAV. The `max_drawdown_by_class` sample candidate uses the second fix, which is why it passes. A test in the project also makes the edge-case seed class `S` lose 5 % in its first month and shows the forgetful version understating its drawdown.

The lesson: a query can be right on most of the data you have and still encode a wrong definition.
</details>

**Exercise 7. Build the case that breaks a query.**
New question: "how many investors are still invested in each class at the end of the ledger?". A candidate writes:

```sql
SELECT class_code, count(DISTINCT investor_id)
FROM flows WHERE NOT full_redemption
GROUP BY class_code
```

Write the reference, explain the bug, and name the edge-case rows that expose it.

<details><summary>Solution</summary>

```sql
SELECT class_code, count(*) AS still_invested
FROM holdings
WHERE month = (SELECT max(month) FROM fund_returns) AND units_held > 1e-9
GROUP BY class_code
```

The candidate drops the full-redemption *rows*, but an investor who left still has their earlier subscription rows, so they're still counted. It answers "how many investors ever had a deal that wasn't a full redemption", which is everyone.

In the edge-case ledger, investor 4 buys class `I` in January 2025 (flow 4) and redeems everything in May (flow 8). The candidate reports one investor in `I`; the reference reports none, and leaves `I` out entirely. (Should `I` show 0 instead? That's a question for whoever asked, and exactly the kind of thing to settle before you write the reference.)
</details>

**Exercise 8. "Just store the NAV."**
The fund's operations team wants `nav_history` to be a table, not a view: "the fund administrator sends us the official NAV every month anyway". Give the case for and against, and what you would build.

<details><summary>Solution</summary>

Against storing it: the NAV is derived from returns, fees and the previous NAV. Two copies of a derived fact can disagree, and then nobody knows which is right.

For storing it, and here they're right: an **official NAV is a published fact**, not just a calculation. Once it has been struck and sent to investors, subscriptions and redemptions have been priced at it. If a return is later restated, the fund doesn't silently re-price last March. It records a correction. A view would quietly change history.

What to build: store the official NAVs as an append-only table (`class_code, month, nav, struck_at`). Keep the engine as a view, and run an integrity check that compares the two each month, flagging any difference above a tolerance. Price `dealing` off the official table. Now the view is your independent check of the administrator, and the table is your record of what investors were actually told. That's the same pattern as this chapter's text-to-SQL checker: a trusted reference, an independent computation, and a comparison.
</details>

---

## Data and licences

- **All data is synthetic**, generated in code (`src/fundledger/synth.py` and `edge.py`) from a fixed seed. The fund, its returns, share classes, investors and flows are invented and describe no real fund, manager or person. Nothing is downloaded and no data file is committed; the notebook writes its Parquet export to a temporary folder.
- **The candidate queries** in `questions.py` were written by hand for this course to imitate common text-to-SQL mistakes. They are not output from any model.
- **The fee engine is a teaching version:** monthly crystallisation (many funds crystallise yearly), one high-water mark per class (no equalisation), no hurdle rate, no fee accrual or clawback, and no fund expenses. It is not a fund administration tool, and nothing here is investment advice.

## Sources (checked 26 December 2026)

- DuckDB, [Announcing DuckDB 2.0.0 LTS "Cinnamon Teal"](https://duckdb.org/2026/10/21/announcing-duckdb-200) (21 Oct 2026: PEG parser, server mode, triggers, `VARIANT`, LTS to at least Oct 2027, 2.0 files unreadable by 1.x, DuckLake 1.1)
- DuckDB, [Gems of DuckDB 2.0.0](https://duckdb.org/2026/10/26/gems-of-duckdb-200) (Parquet `COPY` options, Python appender)
- DuckDB docs, [Python client: migrating to 2.0](https://duckdb.org/docs/2.0/clients/python/migration) (relations lose `fetchone()`/`fetchmany()`; use `con.execute` or `rel.pl()`)
- `duckdb` 2.0.1 as pinned in this repo's `uv.lock`; behaviour of `WITH RECURSIVE`, `QUALIFY`, `product()` as a window function, `extract_statements`, `enable_external_access` and `lock_configuration` verified by the project's tests
- PostgreSQL, [PostgreSQL 19 Released!](https://postgresql.org/about/news/postgresql-19-released-3449) (19 Nov 2026: `IGNORE NULLS` for `lag`/`lead`/`first_value`/`last_value`/`nth_value`, `ON CONFLICT DO SELECT`, `REPACK`)
- [BIRD-SQL leaderboard](https://bird-bench.github.io) (human performance 92.96 % test EX; top entry 83.62 %, 9 Dec 2026)
- [Spider 2.0 leaderboard](https://spider2-sql.github.io/) (top Spider 2.0-Lite score 76.23) and Lei et al., [Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows](https://arxiv.org/abs/2411.07763) (o1-preview solved 17.1 %)
- Anthropic, [Models overview](https://platform.claude.com/docs/en/models/overview) (model id `claude-sonnet-5-6`, the default for the optional live mode)
