<!-- PLAN:START -->
# Chapter 2 — SQL and database design

**Status:** live

| | |
| --- | --- |
| Still holds | Joins, window functions, schema design |
| New by 2026 | DuckDB on Parquet; text-to-SQL with an LLM, then checking the query it wrote |
| Project | A synthetic insurance claims ledger in DuckDB: schema, window-function analytics, and LLM-written queries tested against hand-written ones |
| A(rl)I-math content | "Window functions are a moving average for tables" |
| Interview prep | SQL rounds and text-to-SQL design questions |
<!-- PLAN:END -->

> SQL is the oldest language in your toolkit and it will outlive most of the others.
> In 2026 a model can write it for you in a second. It can also be wrong in a second,
> with perfect syntax and a straight face. This chapter teaches you to write SQL you trust,
> and to check SQL you didn't write.
> — Arli Bru

## In this folder

| File | What it is |
| --- | --- |
| `README.md` | This lesson, with exercises and solutions |
| `notebook.ipynb` | The project, worked end to end (runs offline) |
| `src/claimsledger/` | The project code: a synthetic claims ledger in DuckDB, window-function analytics, a chain-ladder reserve, and a checker for LLM-written SQL |
| `tests/test_claimsledger.py` | 47 tests, none of which touch the network |
| `carousel_brief.md`, `reel.md` | A(rl)I-math content briefs |
| `interview.md` | Interview questions this chapter prepares you for |

```bash
uv sync                                          # once, from the repo root
uv run pytest chapters/02-sql-databases
uv run python -m claimsledger                    # check the sample "LLM" queries, offline
uv run python -m claimsledger --live             # ask a real model (needs ANTHROPIC_API_KEY)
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
| `NOT EXISTS (...)` (an **anti-join**) | left rows with *no* match | "claims with no payments", "customers who never ordered" |
| `CROSS JOIN` | every combination | building a grid (every line × every month) to fill in later |

Two traps catch everyone at least once.

**Fan-out.** Join a parent to a child table and each parent appears once *per child*. A claim with three payments becomes three rows, so `count(*)` counts payments, not claims, and `sum(premium)` triple-counts the premium. After a `LEFT JOIN` from claims to payments, the number of rows is

$$\text{rows} = \sum_{c} \max(1,\, p_c)$$

where $p_c$ is the number of payments on claim $c$. The fix is to aggregate the child *before* joining, or count what you mean: `count(DISTINCT c.claim_id)`.

**`NOT IN` and `NULL`.** `x NOT IN (1, 2, NULL)` is never true. SQL has three truth values, and "is 3 different from an unknown value?" is *unknown*, not *true*. One `NULL` in the subquery and `NOT IN` silently returns nothing. `NOT EXISTS` has no such trap, which is why the reference queries in this chapter use it.

### Window functions: an aggregate that keeps its rows

`GROUP BY` squashes each group into one row. A window function computes over a group **and keeps every row**, so you can put the running total next to the payment that produced it.

```sql
sum(amount) OVER (
    PARTITION BY claim_id                     -- which rows belong together
    ORDER BY paid_date, payment_id            -- in what order
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW   -- which of them to add up
)
```

Written as maths, the running paid on claim $c$ after its $j$-th payment $a_{c,m}$ is

$$P_{c,j} = \sum_{m \le j} a_{c,m}$$

The three parts of `OVER (...)`, and the trap in each:

| Part | Job | Trap |
| --- | --- | --- |
| `PARTITION BY` | restart the calculation per group | forget it and the "running total per claim" runs across all claims |
| `ORDER BY` | define "before" and "after" | ties make the order ambiguous: add a tie-breaker (`payment_id`) |
| frame (`ROWS` / `RANGE`) | which rows around the current one count | with `ORDER BY` and no frame, SQL uses `RANGE ... CURRENT ROW`, which lumps tied rows together |

That last trap deserves its own example. Claim 105 in the project has two payments on the same day, 120 and 80. Ordered by `paid_date` alone, with the default frame, **both rows show 200**: `RANGE` treats rows with equal `ORDER BY` values as one "peer group". Add `payment_id` to the `ORDER BY` and say `ROWS`, and you get 120 then 200. A test in the project pins down both behaviours.

The ranking functions differ only in how they treat ties. On net totals 500, 500, 500, 200:

| Function | Gives | Use it for |
| --- | --- | --- |
| `row_number()` | 1, 2, 3, 4 | "exactly one per group", with a tie-breaker in `ORDER BY` |
| `rank()` | 1, 1, 1, 4 | competition ranking: ties share, then a gap |
| `dense_rank()` | 1, 1, 1, 2 | "the top 2 distinct values" |

And the two you'll use every week: `lag(x)` (the previous row's value) and `lead(x)` (the next one). "Days since the previous payment" is `paid_date - lag(paid_date) OVER w`.

**`QUALIFY`** filters on a window function's result, the way `HAVING` filters on an aggregate. DuckDB, Snowflake, BigQuery and Databricks support it; PostgreSQL doesn't, so there you wrap the query in a subquery and filter outside.

```sql
SELECT line_code, claim_id, total_paid
FROM totals
QUALIFY row_number() OVER (PARTITION BY line_code ORDER BY total_paid DESC, claim_id) = 1
```

### Schema design: make impossible rows impossible

A good schema is a list of promises the database keeps for you, so your queries don't have to.

1. **One fact in one place.** A line's name lives in `lines`, once. Policies point at it by `line_code`. Copy it into every policy row and one day the copies disagree.
2. **Store events, derive balances.** The ledger stores each payment. "Paid to date" is a window function over payments, so it can never drift out of step with them. (Exercise 8 is about the day someone wants a `total_paid` column anyway.)
3. **Keys and constraints.** `PRIMARY KEY` (no duplicates), `REFERENCES` (no orphans), `NOT NULL`, `CHECK (amount <> 0)`, `CHECK (report_date >= loss_date)`. Each one deletes a whole class of bugs before it exists.
4. **Money is `DECIMAL`, never `DOUBLE`.** In floating point, `0.1 + 0.2` is `0.30000000000000004`. In a ledger, pennies must add up exactly. `DECIMAL(12, 2)` stores up to 9,999,999,999.99 exactly.
5. **Name your dates by what happened.** `loss_date`, `report_date`, `paid_date`. Insurance has three different "years" (accident year, report year, calendar year of payment), and a column called `date` invites someone to mix them up. A column **comment** says which is which, for humans and, as you'll see, for models.

Some rules span tables, so a `CHECK` can't hold them: a loss must fall inside its policy's cover, a payment can't come before the claim was reported. The project runs those as an **integrity query**: a `UNION ALL` of "rows that break a rule", which must come back empty.

---

## 2. What is new by 2026, and why it matters

### DuckDB 2.0: the analytics database that lives in your process

[DuckDB](https://duckdb.org) is an analytical SQL database that runs inside your Python process: no server, no setup, `pip install` and go. **DuckDB 2.0.0 LTS** came out on 21 October 2026, with support until at least October 2027; this course pins **2.0.1**. What changed, in brief:

- **A new parser.** A PEG-based parser replaces the one DuckDB inherited from PostgreSQL, and error messages now point at the place in your SQL where things went wrong.
- **An optional server.** DuckDB can now serve a database to other clients (`-serve` / `-connect`, and a `CONNECT` statement). Embedded is still the default, and it's all this course needs.
- **More SQL:** triggers, `VARIANT` for semi-structured data, data-modifying CTEs, `FETCH FIRST`.
- **Files from 2.0 can't be opened by 1.x.** Upgrading a shared `.duckdb` file is a one-way door.
- **Python client changes.** Relations (what `con.sql(...)` returns) no longer have `fetchone()`, because a relation keeps no result and re-runs its query on every read. Use `con.execute(...)` for a cursor, or `rel.fetchall()`, or `rel.pl()` for Polars. Code written for DuckDB 1.x that calls `con.sql(q).fetchone()` breaks; the project's tests hit exactly this on day one.

The SQL in this chapter is deliberately portable. `GROUP BY ALL`, `QUALIFY` and `FROM`-first queries are DuckDB conveniences; everything else runs on PostgreSQL with small changes.

### DuckDB on Parquet: the file *is* the table

[Parquet](https://parquet.apache.org) is a column-oriented file format: each column is stored together, compressed, with min/max statistics per block. DuckDB queries it directly:

```sql
SELECT line_code, sum(amount)
FROM read_parquet('payments/*.parquet')
WHERE paid_date >= DATE '2025-01-01'
GROUP BY ALL;
```

It reads only the columns the query names (**projection pushdown**) and skips blocks whose statistics rule them out (**filter pushdown**). For analytics this changes the workflow: data lands as Parquet files in a folder or a bucket, and you point SQL at them. No load step, no database server. The project exports its four tables to Parquet and checks that the chain ladder gives the same answer from the files as from the database.

The next step up is a **lakehouse table format**, a catalogue on top of Parquet files that adds transactions and time travel. DuckDB's own, **DuckLake**, reached 1.1 alongside DuckDB 2.0. You'll meet it again in chapter 14.

### PostgreSQL 19 in one paragraph

The database most production systems still run on released **PostgreSQL 19** on 19 November 2026. For this chapter the interesting bit is that `lag`, `lead`, `first_value`, `last_value` and `nth_value` now accept **`IGNORE NULLS`** ("the last non-missing value", a common need with sparse data). Also new: `INSERT ... ON CONFLICT DO SELECT` for "get or create", and `REPACK (CONCURRENTLY)` to reclaim table bloat without blocking.

### Text-to-SQL: models are good, and that is exactly the danger

By the end of 2026, asking a model "how many claims did we report last year, per line?" and getting SQL back is ordinary. How good is it? Two public benchmarks:

- **BIRD** (realistic databases, dirty values): the leaderboard's top system scores **83.62 %** execution accuracy on the hidden test set (December 2026), against **92.96 %** for data engineers and database students.
- **Spider 2.0** (enterprise warehouses, huge schemas, multi-step work): when it launched in 2024, the best model solved **17.1 %** of tasks. Agentic systems now report about **76 %** on its Spider 2.0-Lite setting.

So a strong system still gets roughly one question in six wrong on BIRD, and the wrong answers don't look wrong. They run, they return a tidy table, and the numbers are plausible. The mistakes are rarely syntax errors. They are **meaning** errors: an inner join where a left join was needed, a fan-out, `rank()` where the question wanted exactly one row, or "in 2024" read as the accident year instead of the payment year. Those are exactly the mistakes the project's sample candidates make, and every one of them is also a mistake people make.

The 2026 skill is not "write the prompt"; it's **check the query**. The recipe this chapter builds:

1. **Document the schema for a stranger.** Column comments that say which date is which and what a negative amount means. The project feeds the *live* catalogue, comments included, to the model.
2. **Guard before you run.** Exactly one statement, and DuckDB's own parser must say it is a `SELECT`. A regex for "starts with SELECT" passes `SELECT 1; DROP TABLE payments`.
3. **Run it somewhere harmless.** A `SELECT` can still read files (`read_csv('/home/you/.ssh/...')` is a `SELECT`). The project's checking connections set `enable_external_access = false` and then `lock_configuration = true`, so the query can't turn it back on.
4. **Compare results, not text.** Two correct queries can look nothing alike. Run the candidate and a trusted reference, compare the rows (as a multiset unless the question fixes an order; columns by position; numbers with a tolerance).
5. **On more than one database.** Agreement on one dataset is evidence, not proof. A tiny hand-built database whose every row exists to break something catches what the big realistic one misses.

---

## 3. The project: `claimsledger`

An insurer's books are a list of events: a policy is sold, an accident happens, it gets reported, money is paid, sometimes money comes back. `claimsledger` builds a **synthetic** UK ledger of those events in DuckDB and asks it three kinds of question:

1. **Operational:** running totals per claim, claims reported per month with a moving average, the largest claims per line.
2. **Actuarial:** how much will still be paid on claims that have already happened? That's the **chain ladder**, built in SQL.
3. **Trust:** six business questions, each with a hand-written reference, and a checker that tests SQL written by something else.

### The data: synthetic, with the awkward bits kept

`synthetic_ledger(seed=2026)` creates 8,000 policies across three lines, written between January 2021 and June 2025, valued at **31 December 2025**. From the saved notebook run: 721 claims, 1,230 payments.

| Line | Tail | Typical report delay | Time to settle |
| --- | --- | --- | --- |
| Motor (`MOT`) | short | about 2 weeks | months |
| Home (`HOM`) | short | about 3 weeks | months |
| Liability (`LIA`) | long | about 5 months | years |

The generator keeps what makes real ledgers hard: claims reported after the valuation date are simply **missing** (incurred but not reported, IBNR); some claims close with **no payment**; some motor claims get money **back** later (negative payments: recoveries). One more design choice matters later. Each claim's entire future is drawn *before* the valuation cut-off is applied, so `synthetic_ledger(valuation="2045-12-31")` shows the same world twenty years on. That lets the notebook check the chain ladder against the truth.

### The schema

```sql
CREATE TABLE payments (
    payment_id  INTEGER PRIMARY KEY,
    claim_id    INTEGER NOT NULL REFERENCES claims (claim_id),
    paid_date   DATE NOT NULL,
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount <> 0)
);
COMMENT ON COLUMN payments.amount IS
    'GBP; positive = paid to the claimant, negative = a recovery received';
```

The full schema is in `src/claimsledger/schema.py`: `lines` → `policies` → `claims` → `payments`, each child pointing at its parent. Try inserting a payment for a claim that doesn't exist, a zero payment, or a claim reported before its accident: DuckDB refuses all three, and the notebook shows the error messages.

### A moving average for a table

Claims reported per month, per line, smoothed over three months:

$$\bar n_t = \tfrac{1}{3}\,(n_{t-2} + n_{t-1} + n_t)$$

In SQL that is `avg(n) OVER (PARTITION BY line_code ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`. But "2 preceding *rows*" means "2 preceding *months*" only if every month has a row. A month with no claims has no row at all in a `GROUP BY`. So the query first builds a **calendar**, every line × every month with `generate_series`, and left-joins the counts onto it, with `coalesce(n, 0)` for the empty months. The first two months of each series average fewer than three values: the frame is simply shorter there.

### The paid triangle and the chain ladder

Here is the question every insurer must answer at every year end: **of the claims that have already happened, how much is still to be paid?** That number is the claims reserve, and in chapter 1's language it is most of the **float**: money held for policyholders, invested until it is paid out.

Group payments by **accident year** $i$ (the year of the loss) and **development year** $k$ (calendar year of payment minus accident year, plus 1). Cumulate along each accident year to get $C_{i,k}$, the amount paid on accident year $i$ by the end of development year $k$. Laid out with accident years down and development years across, the cells observed so far form a triangle.

The chain ladder assumes each accident year will develop like the ones before it. The **link ratio** (age-to-age factor) from year $k$ to $k+1$, weighted by volume, is

$$\hat f_k = \frac{\sum_i C_{i,k+1}}{\sum_i C_{i,k}}$$

where both sums run over the accident years that have reached development year $k+1$. Multiply the factors still ahead of an accident year to get its **cumulative development factor**

$$F_k = \hat f_k \, \hat f_{k+1} \cdots \hat f_{K-1}$$

with $F_K = 1$ for the oldest year (no factors left). If accident year $i$ is at development year $d_i$ today, its projected **ultimate** and its **unpaid** amount are

$$\hat U_i = C_{i,d_i} \cdot F_{d_i} \qquad R_i = \hat U_i - C_{i,d_i}$$

**A worked example** (it's `triangle_tables()` in the code, and a test):

| Accident year | dev 1 | dev 2 | dev 3 |
| --- | --- | --- | --- |
| 2023 | 100 | 150 | 165 |
| 2024 | 200 | 280 | |
| 2025 | 300 | | |

$\hat f_1 = (150 + 280) / (100 + 200) = 430/300 = 1.4333$ and $\hat f_2 = 165/150 = 1.1$.
So $F_1 = 1.4333 \times 1.1 = 1.5767$, $F_2 = 1.1$ and $F_3 = 1$.
Ultimates: 2023 stays at $165$; 2024 is $280 \times 1.1 = 308$; 2025 is $300 \times 1.5767 = 473$.
Unpaid: $0 + 28 + 173 = 201$.

Every step is a window function in `analytics.py`:

| Step | SQL |
| --- | --- |
| empty cells exist | `range(1, valuation_year - accident_year + 2)` builds the grid; `coalesce(paid, 0)` fills it |
| cumulate along a row | `sum(paid) OVER (PARTITION BY accident_year ORDER BY dev)` |
| pair each cell with the next | `lead(cumulative_paid) OVER (PARTITION BY accident_year ORDER BY dev)` |
| $F_k$, a product of the factors from $k$ on | `product(link_ratio) OVER (ORDER BY dev DESC ROWS UNBOUNDED PRECEDING)` |
| the latest diagonal | `QUALIFY dev = max(dev) OVER (PARTITION BY accident_year)` |

The SQL takes the line and the valuation year as **bound parameters** (`$line`, `$valuation_year`), never pasted into the string. That's the habit that makes SQL injection impossible, and it's the same habit whether the value comes from a user, a config file or a model.

### Checking the chain ladder against the truth

Real actuaries wait years to learn how good their reserve was. The synthetic ledger lets us peek. From the saved notebook:

| Accident year | Motor: estimated | Motor: true | Liability: estimated | Liability: true |
| --- | --- | --- | --- | --- |
| 2021 | 208,890 | 208,890 | 252,712 | 258,806 |
| 2022 | 380,941 | 380,941 | 336,598 | 338,403 |
| 2023 | 302,035 | 302,032 | 159,699 | 147,289 |
| 2024 | 373,695 | 404,545 | 464,687 | 447,976 |
| 2025 | 402,997 | 397,195 | **509,203** | **184,091** |

Motor, a short-tail line, lands within 8 % everywhere. Liability's newest year is out by a factor of almost three. Its first link ratio is 4.47, estimated from a handful of claims, and the chain ladder multiplies the newest year's 60,432 paid by a CDF of 8.43. A noisy factor times a small number gives a big, confident-looking wrong number. Exercise 6 asks what an actuary does about it. The oldest liability year is also slightly *under*-estimated: a five-year triangle can't see payments in year six. That's the missing **tail factor**.

### Text-to-SQL, checked

`questions.py` holds six business questions, each with a hand-written reference query. `SAMPLE_CANDIDATES` holds one candidate per question. They are **written by hand to imitate typical text-to-SQL mistakes**, not captured model output, so the result is identical on every run. `python -m claimsledger --live` asks a real model instead (it reads `ANTHROPIC_API_KEY`; the model defaults to `claude-sonnet-5-6` and can be changed with `DS26_LLM_MODEL`).

```
$ uv run python -m claimsledger
2/6 candidate queries match the reference
  FAIL  paid_by_line           mismatch  [edge cases] 3 rows, expected 4
  FAIL  claims_reported_2025   mismatch  [synthetic] row 1 differs: got ('HOM', 65.00), expected ('HOM', 42.00)
  FAIL  largest_claim_per_line mismatch  [edge cases] 5 rows, expected 3
  PASS  days_to_first_payment  ok        matches on 2 database(s)
  FAIL  net_paid_in_2024       mismatch  [synthetic] row 1 differs: got ('HOM', 99826.85), expected ('HOM', 72951.54)
  PASS  open_unpaid_claims     ok        matches on 2 database(s)
```

| Question | Candidate's mistake | Caught by |
| --- | --- | --- |
| `paid_by_line` | `INNER JOIN`s drop a line with no claims | edge-case database only |
| `claims_reported_2025` | joins `payments`, so counts payments (fan-out) | synthetic database |
| `largest_claim_per_line` | `rank()` keeps all tied claims | edge-case database only |
| `days_to_first_payment` | none: a window instead of `GROUP BY`, same rows | passes |
| `net_paid_in_2024` | filters on the accident year, not the payment year | synthetic database |
| `open_unpaid_claims` | none: `NOT IN` is safe here because `claim_id` is `NOT NULL` | passes |

**Agreement is evidence, not proof.** On the big synthetic ledger alone, four of six candidates "pass". The two extra failures come from `edge_case_tables()`: about two dozen hand-written rows, each there to break something. There's a `PET` line with no claims, three motor claims that tie at exactly 500.00 net (one of them only after a recovery), same-day payments, a nil claim and an open claim with nothing paid. The big database tells you a query is plausible. The small one tells you whether it handles the cases the question was really about.

### Design

| Module | Job |
| --- | --- |
| `schema.py` | DDL, column comments, `describe_schema` (the live catalogue as text), integrity checks |
| `ledger.py` | Build a database from rows, export to Parquet, `lock_down` a connection |
| `synth.py` | The synthetic ledger (seeded, reproducible) |
| `edge.py` | The edge-case ledger and the hand-worked triangle |
| `analytics.py` | Window-function queries and the chain ladder, as plain SQL constants |
| `questions.py` | The six questions, references and sample candidates |
| `texttosql.py` | `guard`, `compare_rows`, `check_candidate`, `run_benchmark`, `extract_sql` |
| `llm.py` | Optional live model over plain `httpx`, with an injectable transport for tests |

As in chapter 1, only one module knows the network exists, and its tests swap the network for an `httpx.MockTransport`.

---

## 4. Exercises

Try each one before you open the solution.

**Exercise 1. The fan-out.**
The `claims_reported_2025` candidate returns 65 home claims; the reference returns 42. The candidate's `FROM` clause is `claims JOIN policies LEFT JOIN payments`. Explain the 65, and give two fixes.

<details><summary>Solution</summary>

The `LEFT JOIN payments` turns each claim into one row per payment (or one row with `NULL`s if it has none). `count(*)` then counts rows, so it adds up $\max(1, p_c)$ over the 42 home claims reported in 2025, which comes to 65. The extra 23 rows are second, third and later payments.

Fix 1: drop the join. Nothing in the question needs payments.
Fix 2: keep it but count what you mean, `count(DISTINCT c.claim_id)`. That works, but it hides the fan-out instead of removing it, and any `sum()` in the same query would still be inflated. Fix 1 is better.
</details>

**Exercise 2. Peers in a frame.**
Claim 105 has two payments on 20 February 2025: 120 (payment 6) and 80 (payment 7). What does each column return?

```sql
SELECT payment_id,
       sum(amount) OVER (ORDER BY paid_date)                     AS a,
       sum(amount) OVER (ORDER BY paid_date, payment_id)         AS b,
       sum(amount) OVER (ORDER BY paid_date ROWS UNBOUNDED PRECEDING) AS c
FROM payments WHERE claim_id = 105;
```

<details><summary>Solution</summary>

- `a`: 200 and 200. The default frame is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, and both rows share the same `paid_date`, so each row's frame contains both.
- `b`: 120 and 200. Adding `payment_id` breaks the tie, so each row has its own position.
- `c`: 120 and 200, or 80 and 200. `ROWS` counts physical rows, but with only `paid_date` in the `ORDER BY` the database may put either payment first. The answer can change between runs or versions.

Only `b` is both per-payment and deterministic. That's why `RUNNING_PAID_SQL` orders by `paid_date, payment_id` and says `ROWS`.
</details>

**Exercise 3. Three rankings.**
Motor claims in the edge-case ledger have net totals 500 (claim 101), 500 (102), 500 (103) and nothing else paid. Add a fourth claim 108 with a net total of 200. Write down `row_number()`, `rank()` and `dense_rank()` over `ORDER BY total_paid DESC, claim_id`. Then do it again with `ORDER BY total_paid DESC` only. Which one answers "the largest claim, ties to the lower id"?

<details><summary>Solution</summary>

With `ORDER BY total_paid DESC, claim_id` there are no ties left (claim ids are unique), so all three give 1, 2, 3, 4.

With `ORDER BY total_paid DESC` only:

| claim | total | `row_number` | `rank` | `dense_rank` |
| --- | --- | --- | --- | --- |
| 101 | 500 | 1, 2 or 3 | 1 | 1 |
| 102 | 500 | 1, 2 or 3 | 1 | 1 |
| 103 | 500 | 1, 2 or 3 | 1 | 1 |
| 108 | 200 | 4 | 4 | 2 |

`row_number()` over the order *with* the `claim_id` tie-breaker is the only correct answer: exactly one row per line, and always the same one. `rank() = 1` returns three rows (the sample candidate's bug). `row_number()` without the tie-breaker returns one row, but which one is up to the engine.
</details>

**Exercise 4. A chain ladder by hand.**

| Accident year | dev 1 | dev 2 | dev 3 |
| --- | --- | --- | --- |
| 2023 | 50 | 80 | 88 |
| 2024 | 70 | 105 | |
| 2025 | 90 | | |

Compute $\hat f_1$, $\hat f_2$, $F_1$, $F_2$, each year's ultimate and the total unpaid.

<details><summary>Solution</summary>

$\hat f_1 = (80 + 105)/(50 + 70) = 185/120 = 1.5417$ and $\hat f_2 = 88/80 = 1.1$.
$F_1 = 1.5417 \times 1.1 = 1.6958$ and $F_2 = 1.1$.

Ultimates: 2023 is 88; 2024 is $105 \times 1.1 = 115.5$; 2025 is $90 \times 1.6958 = 152.6$.
Unpaid: $0 + 10.5 + 62.6 = 73.1$.

Check it with the code: change the amounts in `triangle_tables()` (payments of 50, 30, 8 for 2023; 70, 35 for 2024; 90 for 2025) and run `chain_ladder` on it.
</details>

**Exercise 5. `NOT IN` meets `NULL`.**
The `open_unpaid_claims` candidate uses `claim_id NOT IN (SELECT claim_id FROM payments)`, and it passes. Suppose someone drops the `NOT NULL` on `payments.claim_id` and a payment row arrives with no claim. What does the candidate return now, and why? What does the reference return?

<details><summary>Solution</summary>

The candidate returns **no rows at all**. For any open claim, `claim_id NOT IN (..., NULL)` means `claim_id <> a AND claim_id <> b AND ... AND claim_id <> NULL`. The last comparison is *unknown*, so the whole condition is at best unknown, never true, and `WHERE` keeps only true rows.

The reference uses `NOT EXISTS (SELECT 1 FROM payments pay WHERE pay.claim_id = c.claim_id)`. The `NULL` row never equals anything, so it never "exists" for any claim, and the answer is unchanged.

Two lessons: prefer `NOT EXISTS`; and a constraint (`NOT NULL`) is what made the candidate safe. Constraints aren't paperwork; queries lean on them.
</details>

**Exercise 6. The liability reserve that is three times too big.**
For liability accident year 2025, the chain ladder estimates an ultimate of 509,203; the truth is 184,091. The first link ratio is 4.47 and the year has paid 60,432 so far, on 13 reported claims. Explain what went wrong, and suggest two things an actuary would do differently.

<details><summary>Solution</summary>

The chain ladder multiplies the paid amount by $F_1 = 8.43$. That factor is a product of four link ratios, each estimated from a few dozen long-tail claims, and the first one carries most of the weight. A small, noisy paid amount times a large, noisy factor gives a large error. Liability's first-year paid also says little about the final cost: most of the money comes in years 2 to 5. (A few early payments on a few claims can move the newest year's paid amount, and so its ultimate, by a lot.)

What actuaries do:
- **Bornhuetter–Ferguson.** Blend the chain ladder with a prior *expected* loss ratio (expected claims ÷ premium), trusting the prior more for young years. Here the prior would anchor 2025 near the long-run liability loss ratio instead of extrapolating 60k by 8.4.
- **Use incurred, not just paid.** Claims handlers set a case estimate on each open claim. An incurred triangle (paid plus case estimates) develops faster and more smoothly.
- **Pool more data, or smooth the factors.** Use industry factors for young long-tail lines, or fit a curve through the link ratios.
- **Add a tail factor** for development beyond the triangle. The 2021 liability year is under-estimated for exactly this reason.

Any two, explained, is a full answer.
</details>

**Exercise 7. Build the case that breaks a query.**
New question: "the average net amount paid per claim, per line, counting claims with no payments as 0". A candidate writes:

```sql
SELECT p.line_code, avg(pay.amount)
FROM payments pay JOIN claims c USING (claim_id) JOIN policies p USING (policy_id)
GROUP BY ALL
```

Write the reference, explain the two separate bugs in the candidate, and say which rows in the edge-case ledger expose them.

<details><summary>Solution</summary>

```sql
WITH per_claim AS (
    SELECT p.line_code, c.claim_id, coalesce(sum(pay.amount), 0) AS net_paid
    FROM claims c
    JOIN policies p USING (policy_id)
    LEFT JOIN payments pay USING (claim_id)
    GROUP BY ALL
)
SELECT line_code, avg(net_paid) FROM per_claim GROUP BY line_code
```

Bug 1: it averages **payments**, not claims. A claim paid in three instalments counts three times, each at a third of the money.
Bug 2: claims with **no payments** vanish (inner join), instead of counting as 0.

In the edge-case ledger, motor exposes both: claims 102 and 103 have two payments each (bug 1) and claim 104 has none (bug 2). The reference gives $(500 + 500 + 500 + 0)/4 = 375$; the candidate gives $(500 + 200 + 300 + 900 - 400)/5 = 300$. Liability exposes bug 1 alone: 3,500 versus 1,750.

Home is the sneaky one. Claim 105 (two payments, 200 in total) and claim 107 (a nil claim) make the two bugs cancel out exactly: the reference gives $(200 + 0)/2 = 100$ and the candidate gives $(120 + 80)/2 = 100$. A checker that only looked at one line could have passed this query. Compare every row.
</details>

**Exercise 8. "Just add a `total_paid` column."**
A developer wants a `total_paid` column on `claims`, updated by the application every time it records a payment, "because the window function is slow". Give the case for and against, and what you would do instead.

<details><summary>Solution</summary>

For: reads get cheaper, and dashboards read far more often than payments arrive.

Against: the same fact now lives in two places. Every code path that writes a payment (including fixes, reversals and bulk loads) must also update the claim, in the same transaction. Miss one and the two disagree, silently, and nothing tells you which is right. It's also probably premature: summing a million payments is milliseconds in DuckDB.

Instead:
1. Measure first.
2. If it really is slow, derive it rather than maintain it: a view, or a summary table rebuilt from `payments` on a schedule (in a warehouse, an incremental model).
3. If it must live on `claims`, let the database maintain it (DuckDB 2.0 and PostgreSQL both have triggers) and add an integrity check that compares it with `sum(payments.amount)`.
</details>

---

## Data and licences

- **All data is synthetic**, generated in code (`src/claimsledger/synth.py` and `edge.py`) from a fixed seed. Policies, claims, amounts, regions and dates are invented and describe no real insurer or person. Nothing is downloaded and no data file is committed; the notebook writes its Parquet export to a temporary folder.
- **The candidate queries** in `questions.py` were written by hand for this course to imitate common text-to-SQL mistakes. They are not output from any model.
- **The chain ladder here is a teaching version:** paid data only, volume-weighted factors, no tail factor, no uncertainty estimate. It is not a reserving tool.

## Sources (checked 26 December 2026)

- DuckDB, [Announcing DuckDB 2.0.0 LTS "Cinnamon Teal"](https://duckdb.org/2026/10/21/announcing-duckdb-200) (21 Oct 2026: PEG parser, server mode, triggers, `VARIANT`, LTS to at least Oct 2027, 2.0 files unreadable by 1.x, DuckLake 1.1)
- DuckDB, [Gems of DuckDB 2.0.0](https://duckdb.org/2026/10/26/gems-of-duckdb-200) (Parquet `COPY` options, Python appender)
- DuckDB docs, [Python client: migrating to 2.0](https://duckdb.org/docs/2.0/clients/python/migration) (relations lose `fetchone()`/`fetchmany()`; use `con.execute` or `rel.pl()`)
- `duckdb` 2.0.1 as pinned in this repo's `uv.lock`; behaviour of `QUALIFY`, `product()` as a window function, `extract_statements`, `enable_external_access` and `lock_configuration` verified by the project's tests
- PostgreSQL, [PostgreSQL 19 Released!](https://postgresql.org/about/news/postgresql-19-released-3449) (19 Nov 2026: `IGNORE NULLS` for `lag`/`lead`/`first_value`/`last_value`/`nth_value`, `ON CONFLICT DO SELECT`, `REPACK`)
- [BIRD-SQL leaderboard](https://bird-bench.github.io) (human performance 92.96 % test EX; top entry 83.62 %, 9 Dec 2026)
- [Spider 2.0 leaderboard](https://spider2-sql.github.io/) (top Spider 2.0-Lite score 76.23) and Lei et al., [Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows](https://arxiv.org/abs/2411.07763) (o1-preview solved 17.1 %)
- Anthropic, [Models overview](https://platform.claude.com/docs/en/models/overview) (model id `claude-sonnet-5-6`, the default for the optional live mode)
