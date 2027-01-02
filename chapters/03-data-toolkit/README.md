<!-- PLAN:START -->
# Chapter 3 — Data toolkit

**Status:** live

| | |
| --- | --- |
| Still holds | NumPy broadcasting, tidy data, EDA, plotting |
| New by 2026 | pandas 3.0 (Copy-on-Write, a dedicated str dtype); Polars lazy queries; LLMs pulling structure out of messy pages |
| Project | One open UK dataset cleaned in pandas 3, Polars and DuckDB side by side, timed; LLM extraction from messy pages with a schema check |
| A(rl)I-math content | "Same question, three engines" |
| Interview prep | Data-wrangling and performance questions |
<!-- PLAN:END -->

> Every data job starts the same way: a file that is almost what you need. This chapter is
> about the almost. We take one year of road collisions in Great Britain, clean it three times
> with three engines, make them agree to the last row, and then ask the data a real question.
> And because half the world's data still lives in web pages, we finish by letting a model
> read some for us, and catching it when it reads them wrong.
> — Arli Bru

## In this folder

| File | What it is |
| --- | --- |
| `README.md` | This lesson, with exercises and solutions |
| `notebook.ipynb` | The project, worked end to end (runs offline, on synthetic data) |
| `src/crashcourse/` | The project code: one set of cleaning rules in pandas 3, Polars 2 and DuckDB 2, a fair timing harness, NumPy broadcasting for distances, tidy reshaping, and a three-stage checker for LLM-extracted records |
| `tests/test_crashcourse.py` | 30 tests, none of which touch the network |
| `carousel_brief.md`, `reel.md` | A(rl)I-math content briefs |
| `interview.md` | Interview questions this chapter prepares you for |

```bash
uv sync                                          # once, from the repo root
uv run pytest chapters/03-data-toolkit
uv run python -m crashcourse                     # synthetic year: clean, compare, time, check
uv run python -m crashcourse --csv ~/Downloads/dft-road-casualty-statistics-collision-2025.csv
uv run python -m crashcourse --live              # extraction by a real model (needs ANTHROPIC_API_KEY)
uv run --with jupyter jupyter lab chapters/03-data-toolkit/notebook.ipynb
```

---

## 1. What still holds

### NumPy broadcasting: let the shapes do the looping

NumPy applies an operation to whole arrays at once, in compiled code. **Broadcasting** is the
rule that lets arrays of *different* shapes meet. Line the shapes up from the right; each pair
of dimensions must be equal, or one of them must be 1, and a 1 is stretched to match.

| Left | Right | Result | Why |
| --- | --- | --- | --- |
| `(200000, 1)` | `(1, 8)` | `(200000, 8)` | each 1 stretches: one cell per (collision, city) |
| `(3,)` | `(3, 1)` | `(3, 3)` | `(3,)` is read as `(1, 3)`: a row meets a column |
| `(200000,)` | `(8,)` | error | 200000 and 8 are different and neither is 1 |

The project uses it to measure the distance from every collision to each of eight cities. On
a sphere of radius $R$, the great-circle distance between latitudes $\varphi_1, \varphi_2$ and
longitudes $\lambda_1, \lambda_2$ (in radians) is the **haversine formula**:

$$d = 2R \arcsin \sqrt{\sin^2\tfrac{\Delta\varphi}{2} + \cos\varphi_1 \cos\varphi_2 \sin^2\tfrac{\Delta\lambda}{2}}$$

Write it once for scalars, feed it a column `lat[:, None]` of shape $(n, 1)$ and a row
`city_lat[None, :]` of shape $(1, m)$, and it returns the whole $n \times m$ matrix
$D_{ij} = d(x_i, c_j)$. No loop. In the notebook, 2,000 × 8 distances take 0.48 ms with
broadcasting and 151 ms with two Python loops: 313 times slower, for exactly the same numbers
(a test checks that).

The trap is the silent success. `lat - city_lat` with shapes `(8,)` and `(8,)` doesn't fail:
it subtracts city 1 from collision 1, city 2 from collision 2, and so on. Shapes that match by
accident give you an answer to a question you didn't ask. **Say the shape you expect, and
assert it.**

### Tidy data: one row per observation

A table is **tidy** when every row is one observation, every column is one variable and every
table holds one kind of thing. Published statistics are usually *wide*:

| month | fatal | serious | slight |
| --- | --- | --- | --- |
| 2025-01 | 330 | 3,640 | 14,601 |

That's a lovely page and an awkward dataset: "severity" is a variable, and here it hides in the
column names. Turn it long (`melt` in pandas, `unpivot` in Polars, `UNPIVOT` in DuckDB) and each
row becomes one observation, (month, severity, count), ready for `group_by`, plotting and joins.
Wide is for reading; long is for computing. The project does it in all three engines and checks
they agree.

The cleaning rules of this chapter are tidy-data rules in disguise: the DfT's integer codes
become labelled values, `-1` becomes a real missing value rather than a number you could
accidentally average, and one row per collision is enforced by dropping repeats.

### EDA: look before you model, and count before you believe

**Exploratory data analysis** is asking the data simple questions, with a sceptic's eye,
before you let it answer hard ones. For road safety, the headline measure is **KSI**: the share
of collisions where someone was killed or seriously injured. For a group of $n$ collisions with
$k$ KSI, the rate and its standard error are

$$\hat p = \frac{k}{n}, \qquad \mathrm{SE}(\hat p) = \sqrt{\frac{\hat p\,(1-\hat p)}{n}}$$

The standard error is the reason to print $n$ next to every rate. A rate over 29,177 rural
60 mph collisions (37.2 %, SE 0.3 points) is a fact about the data. A rate over 12 collisions is
a rumour (Exercise 2).

Three EDA habits that still pay in 2026:

1. **Profile the mess first.** Count nulls, sentinel codes and repeated keys before you do
   anything else. The notebook's first table does exactly that.
2. **One question, one chart.** A line per group when the x-axis is ordered (speed limits), a
   heatmap for two categorical axes (weekday × hour), a table when the numbers matter.
3. **Check the story against the count.** Every chart in the notebook is built from a table
   you can read, and the error bars come from the formula above.

### Plotting: a chart is an argument

Matplotlib is still the layer everything else draws on (pandas' `.plot`, seaborn, and the
notebook's own charts). The craft hasn't changed: one message per chart, say it in the title,
label lines directly instead of sending the reader to a legend, keep gridlines faint, start bar
charts at zero, and never put two different scales on one y-axis. The KSI chart in the
notebook draws urban and rural as two lines with 95 % intervals ($\pm 1.96\,\mathrm{SE}$),
labelled at their ends.

---

## 2. What is new by 2026, and why it matters

### pandas 3: Copy-on-Write and a real string type

**pandas 3.0.0** was released on 21 January 2026; this course pins **3.1.2** (30 November 2026).
Two changes matter every day:

**Copy-on-Write (CoW) is the only mode.** Any DataFrame or Series you get by indexing, or from
a method, behaves as a copy: changing it never changes the original. That fixes a decade of
"did I just edit my source data?" bugs, and it makes defensive `.copy()` calls unnecessary. The
price: **chained assignment never works.**

```python
df["vehicles"][df["severity"] == "slight"] = 0  # pandas 3: writes to a temporary copy
df.loc[df["severity"] == "slight", "vehicles"] = 0  # one step: writes to df
```

The first line now raises a `ChainedAssignmentError` *warning* and leaves `df` unchanged. It
doesn't stop your program. If you're upgrading old code, turn warnings into errors in your
tests (`-W error::pandas.errors.ChainedAssignmentError`) and let the test suite find them.
`SettingWithCopyWarning` is gone, because the ambiguity it warned about is gone.

**Text is `str`, not `object`.** String columns are inferred as a dedicated `str` dtype, backed
by PyArrow when it's installed. It holds only strings or missing values (missing is `NaN`), so
putting a number in it fails loudly. Code that checks `dtype == object` to find text columns
breaks; use `pd.api.types.is_string_dtype`.

Also worth knowing:

- **`pd.col`**: expressions instead of lambdas, as in Polars.
  `df.assign(ksi_rate=pd.col("ksi") / pd.col("collisions"))`. pandas 3.1 adds
  `DataFrame.select(...)` and `df.filter(pd.col("a") > 1)`, which accept them too.
- **Dates parse to microseconds** (`datetime64[us]`) by default, not nanoseconds.
- **`inplace=` is deprecated** (3.1) for methods that never really worked in place
  (`drop`, `rename`, `sort_values`, `reset_index`, ...). Reassign: `df = df.reset_index()`.
- **`read_csv` is parallel** (3.1) for large uncompressed local files; the thread count is the
  `mode.max_threads` option.

### Polars 2: lazy by habit, streaming by default

[Polars](https://pola.rs) is a DataFrame library written in Rust with an expression API and a
query optimiser. **Polars 2.0** was released on 6 October 2026; this course pins **2.2.0**.

**Lazy queries.** `pl.scan_csv(path)` reads nothing. It starts a *plan*. Each `.filter`,
`.select` and `.group_by` adds to it, and only `.collect()` runs it. Because the optimiser sees
the whole plan before it reads a byte, it can push work down into the scan. Ask the project's
cleaned table one question and `explain()` shows:

```
Csv SCAN [collisions.csv]
PROJECT 4/16 COLUMNS
```

The question needs `urban_or_rural_area`, `speed_limit`, the severity and the index, so the
scan reads those 4 of 16 columns (**projection pushdown**). The `sort` at the end of the
cleaning step has vanished from the plan too: the `group_by` after it doesn't care about order,
so the optimiser dropped it. That's why "file to one answer" takes 0.05 s in Polars and
0.49 s in pandas in the notebook (about 10 times faster), while "clean everything, then
answer three questions" is a smaller win (0.19 s against 0.54 s, about 2.8 times).

**Streaming is now the default engine for lazy queries.** It processes data in batches, can
spill to disk for sorts and many expressions, and handles data bigger than memory. It also
**does not promise row order** after operations that don't need one: `group_by`, joins,
`unpivot`. The notebook runs the same `group_by` twenty times without a sort and gets three
different row orders. A test that compared `result[0]` passed in Polars 1 and fails now, at
random. Sort explicitly, or ask for it (`maintain_order=...`), or, in a pinch,
`collect(engine="in-memory")`.

Other Polars 2 changes this chapter hits:

- **No more casting text straight to a date.** `pl.col("date").cast(pl.Date)` raises
  "It was removed in Polars 2.0. Use `str.to_date()` instead". Good riddance: `04/03/2025` is
  4 March in Britain and 3 April in America, and a cast can't know which you meant.
  `str.to_date("%d/%m/%Y")` says so.
- `melt` and `with_row_count` are gone (use `unpivot` and `with_row_index`).
- `pl.read_csv` now runs `pl.scan_csv(...).collect()` underneath.

### DuckDB 2, once more

Chapter 2 met DuckDB 2.0 as a database. Here it's a third data-wrangling engine: the cleaning
rules become one `SELECT` over `read_csv(...)`, with `strptime`, `CASE` and a `QUALIFY` to keep
one row per collision. One trap appeared while building the project: `sum(CAST(ksi AS BIGINT))`
returns a `HUGEINT` (a 128-bit integer), which arrives in Polars as a `Decimal` and fails an
exact comparison with pandas' `int64`. `count(*) FILTER (WHERE ksi)` returns a plain `BIGINT`.
Different engines, different type choices: **compare results after normalising types, never
by eye.**

### Same question, three engines: what the timings say

Median of five runs after one warm-up, on the 15.4 MB synthetic file (200,600 rows):

| Task | pandas 3 | Polars 2 (lazy) | DuckDB 2 |
| --- | --- | --- | --- |
| clean, then all three questions | 0.54 s (1.00×) | 0.19 s (0.36×) | 0.29 s (0.54×) |
| one question, file to answer | 0.49 s (1.00×) | 0.05 s (0.10×) | 0.28 s (0.58×) |

Read the ratios, not the seconds: they're from the machine that ran the notebook. And read the
*task*: the gap depends far more on what you ask than on which library you pick. Honest timing
has four rules, all in `compare.median_seconds` and `compare.time_engines`: warm up first, take
the median of several runs, time the same work from the same starting point (the file, not an
already-parsed table), and check the answers agree before you compare speeds. A fast wrong
answer is not a benchmark result.

Which to choose? **pandas** when you're working with the ecosystem (statsmodels, scikit-learn,
most tutorials) or row-by-row edits with `.loc`; **Polars** when the pipeline is long, the file
is big, or you want the optimiser to find work you didn't need to do; **DuckDB** when the
question is naturally SQL, or the data lives in files you'd rather query than load. All three
read and write Arrow, so moving a table between them is cheap (chapter 1's `to_engine`).

### LLMs pulling structure out of messy pages

Half the world's useful data is in pages written for people: a police appeal, a bus company's
service notice, a forum thread, a PDF log. In 2026, asking a model to turn one into a record is
ordinary, and the APIs help. Anthropic's Messages API, for example, takes a JSON Schema in
`output_config.format` ("structured outputs"), and the answer comes back shaped to it. The
older `output_format` parameter is deprecated. Even so, the documentation says in rare cases a
response might not match the schema, and that some constraints (string lengths, for one) aren't
enforced. So you still validate.

But shape is the easy part. A schema guarantees that `date` is a date. It can't tell you it's
the *right* date. So this chapter checks every extraction three ways:

1. **Schema.** A strict Pydantic model (`CollisionReport`): types, allowed values
   (`speed_limit` is 20, 30, 40, 50, 60, 70 or null), and `extra="forbid"`, so an extra field
   is an error, not a bonus.
2. **Grounding.** Values that should be on the page must be on the page: the time (in any
   common form: `14:30` or `2.30pm`), the road, the casualty count (as digits or a word), the
   speed limit, and the weekday of the date. It needs no labels, so it can run on every page.
3. **Gold.** On a sample a person has read, compare field by field. Slow, and the only check
   that catches a value that's valid, grounded and wrong.

And before any of that, strip the page to what a reader sees (`visible_text`): no scripts,
cookie banners, navigation, sidebars or footers. A "Related stories" box is a fine place for a
model to find the wrong number.

---

## 3. The project: `crashcourse`

### The data: the DfT's open format, a synthetic year

The Department for Transport publishes every personal-injury road collision reported to the
police in Great Britain as CSV under the Open Government Licence. Categories are integer codes, explained in the DfT's
data guide; `-1` means "data missing or out of range"; dates are `dd/mm/yyyy` text and times
are `HH:MM`.

This repo commits no data. `synthetic_collisions(n, seed)` writes an invented year in the
same format, with the mess added on purpose and in stated amounts: 1.2 % of rows without
coordinates, 0.4 % without a time, 0.6 % with speed limit `-1`, 1 % with light conditions `-1`,
and 0.3 % of rows repeated. Collisions cluster around eight city centres; the hour of day has
weekday rush hours and a weekend plateau. **Severity comes from a simple logistic model** in
which higher speed limits, rural roads, unlit darkness and the small hours all raise the chance
of a KSI collision. So the EDA has something to find, and you know the truth it should find.
Don't quote its numbers as facts about British roads.

The same code runs on the real file: download it, then
`uv run python -m crashcourse --csv <file>`, or set `CRASHCOURSE_CSV` before opening the
notebook. The engines read only the 16 columns they need and accept either name for the
severity column (some releases since the 2024 specification call it
`legacy_collision_severity`).

### One set of rules

`codes.CLEANING_RULES` says what "clean" means, in eleven lines; the three engines implement it
in their own idiom:

| Rule | pandas 3 | Polars 2 | DuckDB 2 |
| --- | --- | --- | --- |
| one row per collision | `drop_duplicates(subset=...)` | `.unique(subset=...)` | `QUALIFY row_number() OVER (...) = 1` |
| `dd/mm/yyyy` → date | `pd.to_datetime(format=...)` | `.str.to_date("%d/%m/%Y")` | `strptime(date, '%d/%m/%Y')` |
| code → label | `.map(dict)` | `.replace_strict(dict, default=None)` | `CASE x WHEN 1 THEN ... END` |
| `-1` → missing | `.where(isin(...))` | `pl.when(...).then(...)` | `CASE WHEN ... THEN ... END` |

Then `compare.disagreements(path)` cleans the file with all three, normalises types, and
compares the tables and the answers to three questions row by row. On the synthetic year, on a
hand-written seven-row file where each row tests one rule, and in CI: no disagreements.

### The questions

| Question | What it shows |
| --- | --- |
| `ksi_by_speed` | KSI share by area and speed limit: from 12.6 % (urban 20 mph) to 42.8 % (rural 70 mph) |
| `by_weekday_hour` | collisions per weekday and hour: 08:00 and 16:00–17:00 on weekdays, a midday plateau at weekends |
| `monthly` | collisions, KSI and fatal collisions per month: busier in the dark months |

### Design

| Module | Job |
| --- | --- |
| `codes.py` | The DfT's codes, the raw and clean column lists, the cleaning rules in words |
| `synth.py` | The synthetic year in the published format, mess included |
| `pandas_engine.py`, `polars_engine.py`, `duckdb_engine.py` | The rules and the three questions, once per engine |
| `compare.py` | `to_polars`, `same_answer`, `disagreements`, `median_seconds`, `time_engines` |
| `geo.py` | Haversine distance, the broadcast distance matrix, nearest city |
| `tidy.py` | Wide table, and long again in three engines |
| `pages.py` | Seven invented pages, their gold records, and the hand-written sample extractions |
| `extract.py` | `visible_text`, the schema, grounding and gold checks, the report |
| `llm.py` | Optional live model over plain `httpx`, with structured outputs and an injectable transport |

As in chapters 1 and 2, only one module knows the network exists, and its tests replace the
network with an `httpx.MockTransport`.

### Extraction, checked

`SAMPLE_EXTRACTIONS` holds one extraction per page. They are **written by hand to imitate
typical LLM extraction mistakes**, not captured model output, so the check gives the same
result on every run. `python -m crashcourse --live` asks a real model (it reads
`ANTHROPIC_API_KEY`; the model defaults to `claude-sonnet-5-6` and can be changed with
`DS26_LLM_MODEL`).

```
2/7 extractions are right. Of the 5 wrong ones:
  caught by the schema    : 2
  caught by grounding     : 2
  caught only by gold     : 1
  OK   courier  correct
  FAIL appeal   grounding  date: 2025-04-03 is a Thursday, the page says Tuesday
  FAIL forum    gold only  severity: got 'serious', expected 'fatal'
  FAIL bus      schema     speed_limit: Input should be 20, 30, 40, 50, 60 or 70
  FAIL wall     schema     driver_age: Extra inputs are not permitted
  FAIL lorry    grounding  casualties: 2 is not on the page
  OK   log      correct
```

| Page | The mistake | Caught by |
| --- | --- | --- |
| `appeal` | `04/03/2025` read the American way, as 3 April | grounding: the page says Tuesday; 3 April 2025 was a Thursday |
| `forum` | missed the update further down the thread: a passenger died later | gold only |
| `bus` | copied `"40mph"` instead of the number 40 | schema |
| `wall` | added `driver_age`, which nobody asked for (and personal data we don't want) | schema |
| `lorry` | the page never says how many people were hurt; the extraction says 2 | grounding |

The pattern is chapter 2's, in a new costume. **Valid is not correct.** Each layer catches
what the one before can't, and the last layer needs a person. The forum error is the one to
remember: it's valid, every value in it appears on the page, and it's wrong in the way that
matters most.

---

## 4. Exercises

Try each one before you open the solution.

**Exercise 1. Shapes.**
What is the shape of each result, or why does it fail? (a) `np.ones((5, 1)) + np.ones(4)`;
(b) `np.ones((5, 4)) + np.ones(5)`; (c) `np.ones((5, 4)) + np.ones((5, 1))`; (d) the distance
matrix `haversine_km(lat, lon, city_lat, city_lon)` with `lat` of shape `(200000,)` and
`city_lat` of shape `(8,)`.

<details><summary>Solution</summary>

(a) `(5, 4)`: `(5, 1)` against `(4,)`, read as `(1, 4)`; both 1s stretch.
(b) Error: line up from the right, 4 against 5, neither is 1. The fix, if you meant "one value
per row", is `np.ones(5)[:, None]`, shape `(5, 1)`.
(c) `(5, 4)`: the 1 stretches across the columns.
(d) Error: 200000 against 8. Add the axes that say what you mean: `lat[:, None]` and
`city_lat[None, :]`, which is exactly what `distance_matrix` does. The dangerous case is when
the shapes happen to match: 8 collisions against 8 cities silently gives 8 numbers, not 64.
</details>

**Exercise 2. A rate you shouldn't believe.**
In the synthetic year, rural 70 mph roads have 5,482 KSI collisions out of 12,823. A colleague
finds a village lane with 6 KSI out of 12 and calls it "the most dangerous road in the data".
Compute both rates with their standard errors and a 95 % interval ($\hat p \pm 1.96\,\mathrm{SE}$).

<details><summary>Solution</summary>

Rural 70 mph: $\hat p = 5482 / 12823 = 0.4275$,
$\mathrm{SE} = \sqrt{0.4275 \times 0.5725 / 12823} = 0.0044$, so 41.9 % to 43.6 %.

The lane: $\hat p = 6/12 = 0.5$, $\mathrm{SE} = \sqrt{0.5 \times 0.5 / 12} = 0.144$, so
21.7 % to 78.3 %. (With $n = 12$ this normal approximation is rough; a Wilson interval gives
about 25 % to 75 %. Chapter 4 explains why.) The lane's interval contains the rural 70 mph
rate with room to spare. "Most dangerous" would need far more than 12 collisions. Rank by
rate only after filtering on $n$, or shrink small groups towards the overall rate (chapter 4
again).
</details>

**Exercise 3. The chain that writes nowhere.**
What does this print in pandas 3, and why? Rewrite it so it does what the author meant.

```python
tidy = pandas_engine.clean(path)
rural = tidy[tidy["area"] == "rural"]
rural["speed_limit"] = rural["speed_limit"].fillna(60)
tidy["speed_limit"].isna().sum()
```

<details><summary>Solution</summary>

It prints the same number of missing speed limits as before. `rural` is a new DataFrame (under
Copy-on-Write, the result of indexing behaves as a copy), so filling its column changes `rural`
and never `tidy`. Notice there's no warning here: this isn't chained assignment, it's two
separate statements, and pandas 3 is doing exactly what it promises. The author meant:

```python
tidy.loc[(tidy["area"] == "rural") & tidy["speed_limit"].isna(), "speed_limit"] = 60
```

And then the better question: should you? Filling a missing speed limit with 60 invents data.
It would make the rural 60 mph KSI rate look more certain than it is. Leaving it missing and
reporting "speed limit unknown" is usually the honest choice.
</details>

**Exercise 4. The test that fails on Tuesdays.**
This test passed for a year on Polars 1. On Polars 2 it fails some of the time. Why, and
what are two ways to fix it?

```python
out = tidy.lazy().group_by("area").agg(pl.len()).collect()
assert out["area"][0] == "rural"
```

<details><summary>Solution</summary>

It never promised an order. In Polars 1 the in-memory engine happened to return groups in a
stable order on small data, so the test passed by luck. Polars 2 runs lazy queries on the
streaming engine, which makes no promise about row order after a `group_by`; the notebook sees
three different orders in twenty runs.

Fix 1 (best): say the order you want, `.sort("area")`, and the assertion becomes a fact.
Fix 2: don't depend on order at all, compare as a set or by key:
`out.filter(pl.col("area") == "rural")["len"].item()`. (`collect(engine="in-memory")` also
"fixes" it, the way taping over a warning light fixes an engine.)
</details>

**Exercise 5. Fair timing.**
A blog post says "Polars is 10× faster than pandas" and shows this chapter's "one question,
file to answer" numbers. Give two reasons the headline misleads, and say what you would publish
instead.

<details><summary>Solution</summary>

1. **The task flatters laziness.** The question needs 4 of 16 columns; Polars reads 4, pandas
   has to parse every row of all 16 columns it was asked for before it can use any. On the "clean everything, answer
   three questions" task the ratio is 2.8×, not 10×. A speed-up is a property of a task, not of
   a library.
2. **One machine, one size.** The file is 15 MB. At 15 KB, import time and overheads dominate;
   at 15 GB, pandas may not fit in memory at all and the comparison changes category.

Publish a table: each task, each engine, the median of several runs after a warm-up, the data
size, the machine, the library versions, and a line saying the answers were checked equal.
Then say which engine you'd pick *for which job*.
</details>

**Exercise 6. Is it tidy?**
A colleague stores the monthly table as `month, fatal, serious, slight, ksi_rate`. Name what's
wrong with it as a dataset, and give the tidy version (or versions).

<details><summary>Solution</summary>

Two problems. "Severity" is a variable hiding in three column names, and `ksi_rate` is a
different kind of thing (a derived rate, one per month) sitting beside counts (one per month
*and* severity), so the table mixes two levels of observation.

Tidy version: one table `month, severity, collisions` (unpivot the three columns), from which
the rate is derived whenever you need it:
`ksi_rate = collisions where severity in (fatal, serious) / all collisions`, per month. If you
want to store the rate, put it in its own table `month, collisions, ksi, ksi_rate`, one row per
month. Both are tidy; the original is a report.
</details>

**Exercise 7. Catch the missed update without gold.**
The `forum` extraction says "serious" when a passenger later died. Design a grounding rule that
would have caught it, say what it would wrongly flag, and decide whether to use it.

<details><summary>Solution</summary>

A **severity grounding rule**: if the visible text contains death words ("died", "killed",
"fatal", "death", "passed away") and the record's severity isn't `fatal`, flag it. On the
`forum` page "has died in hospital" triggers it, and the error is caught.

What it wrongly flags: pages that use those words about something else ("the bend is a death
trap", "nobody was killed", a related story about a different collision). Negation is the
classic failure: "no one died" contains "died". You'd also miss deaths described indirectly
("lost his life").

Use it as a **flag for review**, not as a rejection: it's cheap, it targets the most costly
error (under-reporting a death), and a person reads only the flagged pages. Then measure it:
on the gold sample, how many flags were real? That number tells you if the rule earns its keep.
This is the general move: each error you find in gold becomes a new automatic check, and the
gold sample measures the check.
</details>

**Exercise 8. Take it to the real data.**
Download the DfT's 2025 collisions file and run `uv run python -m crashcourse --csv <file>`.
Before you look, write down two things you expect to be *different* from the synthetic year,
then check them.

<details><summary>Solution</summary>

There's no fixed answer (the file is yours to explore), but here is a method and what to look
for.

1. **Profile first**: re-run the notebook's "raw profile" cell on the real file
   (`CRASHCOURSE_CSV=<file>`). Real missingness isn't uniform: it clusters by police force and
   by field. Look at which codes appear that the synthetic data never uses.
2. **Check the engines still agree.** If `disagreements` reports something, you've found a
   rule the synthetic data never tested (a new code, a quoted field, a different severity
   column name), which is the point of running it on real data.
3. **Compare the shapes, not the numbers.** Does the KSI share still rise with the speed
   limit? Is the weekday rush-hour pattern there? Real data has effects the logistic model
   never put in (season, road type, junctions, and the 2024 specification's change to how severity is recorded, which is why
   some files carry `legacy_collision_severity` and `enhanced_severity_collision`).
   Note them; chapter 5 is about what you can and can't conclude from them.

Write the two predictions down *before* you look. That's the habit this exercise is for.
</details>

---

## Data and licences

- **The committed data is synthetic.** `src/crashcourse/synth.py` generates collisions in the
  DfT's published format from a fixed seed. The collisions, their severities and the effects
  in them are invented. Nothing is downloaded and no data file is committed; the notebook
  writes its CSV to a temporary folder.
- **The real data** (optional, downloaded by you) is the DfT's road safety open data,
  published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
  If you publish results from it, credit it: "Contains public sector information licensed under
  the Open Government Licence v3.0", with a link to the source page.
- **The city coordinates** in `synth.py` are approximate public city-centre locations, used
  only to place the invented collisions.
- **The seven web pages** in `pages.py` are invented: every place, road, organisation and event
  in them is fictional. The sample extractions were written by hand for this course to imitate
  common LLM mistakes. They are not output from any model.

## Sources (checked 2 January 2027)

- pandas, [What's new in 3.0.0 (21 January 2026)](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html) (the `str` dtype, Copy-on-Write and the end of chained assignment, `pd.col`, microsecond dates) and [What's new in 3.1.0 (22 October 2026)](https://pandas.pydata.org/docs/whatsnew/v3.1.0.html) (`DataFrame.select`, `filter` with `pd.col`, parallel `read_csv` and `mode.max_threads`, the `inplace` deprecation; 3.1.2 released 30 November 2026)
- Polars, [Upgrading to Polars 2](https://docs.pola.rs/releases/upgrade/2/) (streaming default for lazy queries, no row-order guarantee, `engine="in-memory"`, no `String` to `Date` cast) and PBX Science, [Polars 2.0 arrives with streaming by default and stricter types](https://pbxscience.com/polars-2-0-arrives-with-streaming-by-default-and-stricter-types/) (release date 6 October 2026, spill to disk, removal of `melt` and `with_row_count`)
- Department for Transport, [Road safety open data](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data) (collision CSV downloads, latest final year 2025 and provisional January to June 2026, OGL v3.0; page updated 26 November 2026) and the data.gov.uk [preview of the 2024 provisional collisions file](https://www.data.gov.uk/dataset/cb7ae6f0-4be6-4935-9277-47e5ce24a11f/road-accidents-safety-data/datafile/7fcedf1c-5a0c-4b83-a85f-fb2fc56f61d9/preview) (column names under the 2024 specification, `dd/mm/yyyy` dates and `HH:MM` times)
- rOpenSci, [stats19 package vignette](https://docs.ropensci.org/stats19/articles/stats19.html) (collision file column names; `-1` as "data missing or out of range"; OGL v3.0)
- Anthropic, [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) (`output_config.format` with `json_schema`, no beta header, `output_format` deprecated, no hard guarantee of schema match) and [Models overview](https://platform.claude.com/docs/en/models/overview) (model id `claude-sonnet-5-6`, the default for the optional live mode)
- Matplotlib, [What's new in 3.11.0 (11 June 2026)](https://matplotlib.org/stable/release/prev_whats_new/whats_new_3.11.0)
- [PyPI](https://pypi.org) release pages, checked today: pandas 3.1.2, Polars 2.2.0, DuckDB 2.0.1, Pydantic 2.14.4 (19 November 2026), Matplotlib 3.11.2 (as pinned in `uv.lock`); NumPy 2.6.0 came out on 28 December 2026, and this course still pins 2.5.5
- The code labels in `codes.py` follow the DfT's data guide for the collision file as used in the course; check them against the current [data guide](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data) before publishing results from real data
