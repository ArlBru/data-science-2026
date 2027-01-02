# Interview prep — Chapter 3: Data toolkit

Data-wrangling and performance questions. Each model answer gives the choice, where it
breaks, and how you would notice it getting worse, because that is what interviewers are
listening for.

---

**1. pandas, Polars or DuckDB for a new analysis pipeline: how do you choose?**

By the job, not by loyalty. pandas when the work meets the rest of the Python ecosystem
(statsmodels, scikit-learn, plotting, most colleagues' code) or needs label-based edits with
`.loc`. Polars when the pipeline is long or the data is large, because its lazy optimiser
prunes columns and rows you never needed and it runs multi-threaded by default. DuckDB when the
question is naturally SQL, or the data lives in Parquet/CSV files you'd rather query in place.
All three speak Arrow, so mixing them costs little.

*Where it breaks:* mixing is cheap but not free. Every hop can change dtypes (DuckDB's
`sum` of integers is a 128-bit `HUGEINT`; pandas dates are `datetime64[us]`). And a team
fluent in one engine will write slower, buggier code in the "faster" one.

*How you'd know:* keep a small agreement test, like this chapter's `disagreements`, that runs
the key transformations in the engines you use and compares after normalising types. When it
fails, a hop has changed meaning.

---

**2. Explain Copy-on-Write in pandas 3. What breaks when you upgrade?**

Every indexing result or method result behaves as a copy, so modifying it never touches the
original. Internally pandas shares memory until you write, then copies, so it's usually no
slower. What breaks: **chained assignment** (`df["a"][mask] = x`) now writes to a temporary
and does nothing to `df`, with only a `ChainedAssignmentError` warning. Code that relied on a
slice being a view to update its parent also stops working.

*Where it breaks:* the warning doesn't stop the program, so a pipeline can "run fine" and
quietly skip its fixes. Notebooks are the worst case: warnings scroll away.

*How you'd know:* run the test suite with `-W error::pandas.errors.ChainedAssignmentError`, and
assert the effect of every cleaning step (the count of nulls you filled should go to zero).
A data test catches what a warning can't.

---

**3. What does "lazy" buy you in Polars, concretely?**

The optimiser sees the whole query before reading anything, so it can push work down into the
scan: **projection pushdown** (read only the columns used; in this chapter, 4 of 16), predicate
pushdown (filter while reading), drop sorts whose order nothing uses, and reuse common
sub-plans. You read the plan with `.explain()`.

*Where it breaks:* anything that forces materialisation (converting to pandas mid-pipeline,
a Python UDF via `map_elements`, calling `.collect()` in a loop) cuts the plan in pieces and
the optimiser can't see across the cut. And lazy errors surface late, at `collect()`.

*How you'd know:* `explain()` in code review for heavy queries, and a timing test on a
representative file. If "file to one answer" stops being much faster than "load everything",
something is blocking pushdown.

---

**4. Polars 2 made streaming the default for lazy queries. What do you change in your code?**

Stop assuming row order. The streaming engine doesn't promise order after `group_by`, joins or
`unpivot`. Sort explicitly before anything order-sensitive (`head`, positional indexing,
writing a file people diff, comparing in tests), or use `maintain_order` where the API offers
it. In exchange you get batch processing, out-of-core sorts and lower memory.

*Where it breaks:* tests that compare frames positionally pass on small data and fail
intermittently; the flakiness looks like a CI problem, not a data problem. Reverting with
`collect(engine="in-memory")` hides it until someone else's machine differs.

*How you'd know:* run order-sensitive tests several times, or shuffle inputs in tests. If a
result changes between runs with identical inputs, you have an order dependency.

---

**5. How do you benchmark two data libraries fairly?**

Same task, same starting point (the raw file, not a pre-parsed frame), warm-up run first,
median of several runs, report the machine, versions and data size, and verify the answers are
equal before comparing times. Report ratios per task, because the speed-up depends on the task:
this chapter's Polars speed-up is about 2.8× for "clean everything" and about 10× for "one
question from the file".

*Where it breaks:* caches (OS file cache, DuckDB's buffer), lazy engines skipping work the
other engine was forced to do, tiny data where import time dominates, and a "fast" engine that
silently did less (dropped nulls, different dedup rule).

*How you'd know:* the agreement check fails, or the ranking flips when you change the data
size tenfold. Both mean your benchmark measured something other than what the headline says.

---

**6. What is broadcasting, and what's the bug it causes most often?**

NumPy's rule for combining arrays of different shapes: compare shapes from the right; dimensions
must be equal or 1, and 1s stretch. `lat[:, None]` of shape `(n, 1)` against `city[None, :]`
of shape `(1, m)` gives `(n, m)`, every pair with no loop, hundreds of times faster than Python
loops.

*Where it breaks:* shapes that match by accident. `(8,) - (8,)` is elementwise, not pairwise,
and it raises nothing. A `(n, 1)` against an `(n,)` becomes `(n, n)` and can blow up memory.

*How you'd know:* assert output shapes in code (`assert D.shape == (n, m)`), and test against a
slow, obvious loop on a small input, as `test_broadcasting_matches_the_loop...` does.

---

**7. What makes data "tidy", and when would you deliberately store it wide?**

One row per observation, one column per variable, one table per kind of observation. Tidy is
the right shape for computing: grouping, joining, plotting and modelling all assume it. Store
wide when the consumer is a person reading a report, when a model needs a feature matrix (one
row per entity, one column per feature), or when a columnar store makes a fixed set of columns
much cheaper to scan.

*Where it breaks:* wide tables hide variables in column names, so adding a category means a
schema change, and mixing levels (counts per severity next to a rate per month) invites wrong
sums.

*How you'd know:* you find yourself writing the same code three times for three columns, or
using string operations on column names. That's a variable asking to be a column.

---

**8. How do you handle sentinel codes like `-1` or `9 = unknown` in a public dataset?**

Convert them to real missing values at load time, in one place, following the data guide:
`-1` → null everywhere, and column-specific "unknown" codes → null where the guide says they
mean unknown. Then keep a count of how many you converted per column, so missingness is visible.

*Where it breaks:* a sentinel left as a number gets averaged ("the mean speed limit is 29.7"),
and a code that *looks* like unknown but isn't (here, "darkness, lighting unknown" is still
dark) gets thrown away. Data guides change between releases too.

*How you'd know:* a profile of value counts per coded column after every refresh. A new code,
or a jump in nulls, means the source changed before your code did.

---

**9. You're asked to extract structured records from 50,000 web pages with an LLM. Design the
checks.**

Four layers. Pre-process to visible text (drop scripts, navigation, banners, related stories).
A strict schema: types, enums, ranges, no extra fields, nulls allowed where the page may not
say. Grounding checks that run on every record without labels: values that must appear on
the page do (times, numbers, names), and cross-field consistency (the date's weekday matches
the weekday named). And a gold sample read by people, stratified by source type, to measure
what the automatic checks miss. Structured-output APIs help with the schema layer; they don't
help with meaning.

*Where it breaks:* the errors that cost most are valid and grounded: the severity that changed
in an update at the bottom of the page, the right number for the wrong incident on a page that
mentions two. Grounding rules also false-flag (a number written oddly) and drift as sources
change templates.

*How you'd know:* track, per source, the schema failure rate, the grounding flag rate and the
gold error rate over time. A new template shows up as a jump in flags; a silent failure shows
up only in gold, so keep sampling even when the automatic checks look clean.

---

**10. Why does `04/03/2025` break pipelines, and what do you do about it?**

It's 4 March in the UK and 3 April in the US, and nothing in the string says which. Parse with
an explicit format (`%d/%m/%Y`) chosen from the source's documentation, never by inference.
Polars 2 removed casting text straight to a date for this reason. Store dates as dates, and
exchange them as ISO 8601 (`2025-03-04`).

*Where it breaks:* inference that works on most rows (any day above 12 is unambiguous) and
silently swaps the rest, giving a dataset where the first twelve days of every month are wrong.
LLMs make the same mistake when the page gives no context.

*How you'd know:* cross-check against another field when you have one (DfT files include
`day_of_week`; this chapter's grounding check uses the weekday named on the page), and look for
a suspicious excess of days 1–12 in a histogram of day-of-month.
