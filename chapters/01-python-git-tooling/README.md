<!-- PLAN:START -->
# Chapter 1 — Python, Git and tooling

**Status:** live

| | |
| --- | --- |
| Still holds | Data structures, debugging, Git, the command line, calling APIs |
| New by 2026 | uv projects and lockfiles, ruff, pre-commit; working with a coding agent and reviewing its output |
| Project | The course's own uv template repo, plus a small CLI that pulls a public open-data API |
| A(rl)I-math content | "A 2026 setup in one screen" carousel |
| Interview prep | Code-quality and debugging questions |
<!-- PLAN:END -->

> Every data scientist I admire has the same secret weapon, and it isn't a model.
> It's a boring, reliable setup they never have to think about.
> This chapter builds yours, then uses it to ship a small tool that talks to the outside world.
> — Arli Bru

## In this folder

| File | What it is |
| --- | --- |
| `README.md` | This lesson, with exercises and solutions |
| `notebook.ipynb` | The project, worked end to end (runs offline) |
| `src/floatcheck/` | The project code: a CLI that prices an insurer's float with live US Treasury rates |
| `tests/test_floatcheck.py` | 37 tests, none of which touch the network |
| `carousel_brief.md`, `reel.md` | A(rl)I-math content briefs |
| `interview.md` | Interview questions this chapter prepares you for |

```bash
uv sync                                   # once, from the repo root
uv run pytest chapters/01-python-git-tooling
uv run floatcheck --demo                  # synthetic rates, offline
uv run floatcheck --float-ratio 2.5       # live US Treasury rates, needs internet
uv run --with jupyter jupyter lab chapters/01-python-git-tooling/notebook.ipynb
```

---

## 1. What still holds

Tools churn. These five things have not changed in a decade, and they will not change in the next one.

### Data structures: pick by the question you will ask

Python gives you four containers you will use every day. Choose by the operation you will do most often, not by habit.

| You will mostly… | Use | Why |
| --- | --- | --- |
| keep things in order, append, iterate | `list` | `append` is O(1) on average; `x in list` is O(n) |
| look things up by key | `dict` | lookup is O(1) on average; keeps insertion order (guaranteed since 3.7) |
| ask "have I seen this?" | `set` | membership is O(1) on average |
| return a fixed bundle of values | `tuple` or a `@dataclass(frozen=True)` | immutable, hashable, self-documenting |

A tiny example of why it matters. Checking 10,000 policy numbers against a list of 10,000 known claims is about 10⁸ comparisons in the worst case; against a set it is about 10⁴ hash lookups. Same answer, very different afternoon.

In the project, a monthly interest rate is a frozen dataclass, not a dict:

```python
@dataclass(frozen=True)
class RatePoint:
    month: date
    security: str
    rate_pct: float
```

A typo like `p.rate_pc` fails loudly at once, while `row["rate_pc"]` fails only when that line runs, and `row.get("rate_pc")` never fails at all. It just quietly hands you `None`.

### Debugging: read from the bottom, reproduce small

1. **Read the traceback bottom-up.** The last line is the error; the frame above it is where your code was when it happened.
2. **Make it small.** Cut the failing case down until it fits in five lines. Half of all bugs fix themselves during this step, because you finally see them.
3. **Stop at the scene.** `breakpoint()` drops you into the debugger right there. `p var` prints, `n` steps over a line, `s` steps into a call, `c` continues.
4. **Write the failing test first**, then fix. The test proves the fix and stops the bug coming back.

### Git: small commits, clear messages, branches for everything

The model has not changed: a **working tree** (your files), a **staging area** (what goes in the next commit) and the **history** (commits). The workflow this course uses:

```bash
git switch -c chapter-01-python-git-tooling   # new branch
git add -p                                    # stage hunk by hunk: read what you commit
git commit -m "Add quota-share reinsurance to floatcheck"
git push -u origin chapter-01-python-git-tooling
# open a pull request, let CI run, get a review, then merge
```

`git add -p` is the most underrated command in Git. It makes you read your own diff, and that is where you catch the stray `print`, the debugging `breakpoint()` and the 200 MB CSV.

### The command line

You need perhaps fifteen commands, not a hundred: `cd`, `ls`, `pwd`, `mkdir`, `mv`, `cp`, `rm`, `cat`, `head`, `less`, `grep`, `find`, `|` (pipe), `>` (redirect) and `$?` (the exit code of the last command). Exit codes matter more than people think: `0` means success, anything else means failure, and every CI system on earth decides pass or fail from them. That is why `floatcheck` returns `0`, `1` or `2` on purpose.

### Calling APIs

An HTTP API is a function you call over the network. Like any function, it has inputs (URL, query parameters, headers), outputs (a status code and a body, usually JSON) and failure modes. Unlike a local function, it can be slow, down, or changed without warning. Four habits:

| Habit | Why |
| --- | --- |
| A **timeout** on every request | Without one, a hung server hangs your program forever |
| **Retry** only what may be temporary: 429, 500, 502, 503, 504, dropped connections | A 404 will still be a 404 in two seconds; a 503 might not |
| **Back off** between retries | Hammering a struggling server makes it struggle more |
| **Validate** the response at the boundary | JSON from the network is a promise, not a guarantee |

---

## 2. What is new by 2026, and why it matters

### uv: one tool for Python, environments and dependencies

[uv](https://docs.astral.sh/uv/) replaced a whole shelf of tools (pyenv, virtualenv, pip, pip-tools, pipx) with one fast binary. At the time of writing (19 December 2026) the current release is **uv 0.14.0**, out on 17 December 2026. The commands you need:

```bash
uv init my-project        # pyproject.toml, .python-version, a README
uv add httpx              # add a dependency: updates pyproject.toml AND uv.lock
uv add --dev pytest       # a development-only dependency
uv sync                   # make .venv match uv.lock exactly
uv run pytest             # run inside the project environment (syncs first if needed)
uv lock --check           # fail if uv.lock is out of date (handy in CI and hooks)
uvx ruff check .          # run a tool once without installing it into the project
```

The key idea is the split between two files:

- `pyproject.toml` holds your **intent**: "I need `httpx>=0.28`."
- `uv.lock` holds the **fact**: the exact version of every package, direct and indirect, for every platform.

Commit both. Then "works on my machine" turns into "works on every machine", because every machine installs the same thing. This repo's CI runs `uv sync --locked`, which refuses to run if the lock and the intent disagree.

**Python itself.** Python 3.15 came out on 9 October 2026 (lazy imports, a built-in `frozendict`, UTF-8 as the default encoding, a sampling profiler, a faster experimental JIT). This course pins 3.13 in `.python-version` and tests on 3.12 and 3.14 in CI. You don't need 3.15 for anything here, and `uv python install 3.15` is one line when you want it.

### ruff: lint and format in one go

[ruff](https://docs.astral.sh/ruff/) is a linter and a formatter in one Rust binary. It replaces flake8, isort, pyupgrade and black, and it's fast enough to run on every save. Current release: **ruff 0.17.8** (17 December 2026). This repo configures it in `pyproject.toml`:

```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "SIM", "NPY", "PD"]
```

`ruff format .` settles every style argument before it starts. `ruff check .` finds real bugs: unused imports, mutable default arguments (rule `B006`), `zip` without `strict=` (rule `B905`), and plenty more. It also checks notebooks.

A newer member of the same family: Astral's type checker **ty** reached 1.0 on 1 December 2026 and is recommended for production use. Type checking is optional in this course, but `uvx ty check` costs nothing to try.

### Git hooks: let the computer nag you, not your reviewer

A pre-commit hook runs before every commit and refuses the commit if a check fails. This repo now ships a `.pre-commit-config.yaml` with three hooks: `ruff check --fix`, `ruff format`, and `uv lock --check`.

The hooks call `uv run ruff`, so they use the exact ruff version pinned in `uv.lock`. Your editor, your hook and CI can't disagree about style, because they are running the same binary.

You can drive the file with the classic **pre-commit** (4.7.0) or with **prek** (0.6.1), a Rust rewrite that reads the same config:

```bash
uvx prek install          # once per clone: installs the Git hook
uvx prek run --all-files  # run every hook on every file now
```

### Working with a coding agent, and reviewing what it wrote

By 2026, a lot of first drafts of code are written by an AI coding agent. That doesn't make you less responsible for the code. It changes your job from typist to **reviewer**, and reviewing is the harder skill. A checklist that catches most problems:

1. **Does it run, and do the tests pass?** Run them yourself. Don't take "all tests pass" on trust.
2. **Did it change the tests to make them pass?** Look at the test diff before the code diff.
3. **Does it swallow errors?** Watch for `except Exception: pass`, `return {}` on failure, or a `.get(...)` that hides a missing field.
4. **Does it assume things about the data?** Order, units, time zones, empty inputs.
5. **Is it more than you asked for?** Agents love to "improve" unrelated files. Small diffs are reviewable; big ones get rubber-stamped.
6. **Would you be happy to explain it in an interview?** If you can't explain it, you can't own it.

The notebook (section 10) has a real example. An agent-style "simpler" margin function reads fine and is correct algebra, but it turns a 3 % operating margin into 519 % because the API sends rates in percent, not as fractions.

---

## 3. The project: `floatcheck`, or how an insurer makes money twice

An insurer has two engines.

1. **Underwriting.** Collect premium, pay claims and expenses. What's left is the underwriting margin.
2. **Investing.** Premium arrives today; claims are paid months or years later. In between, that money (the **float**) sits on the balance sheet and earns interest.

The US Treasury publishes the average interest rate on its securities, month by month, through the open **Fiscal Data API**: no key, no sign-up. `floatcheck` pulls that rate, treats it as the yield on the float, and answers one question: **how bad can underwriting get before the whole business loses money?**

```
$ uv run floatcheck --demo
Treasury Notes: average interest rate (synthetic demo)
  history  : 24 months (1 skipped)  2024-12 → 2026-11
  latest   : 3.47%   trend: rising (+0.15 pp/yr)

Book, per 100 of net premium
  combined ratio      : 102.0%  (loss 70.0% + expense 32.0%)
  underwriting margin : -2.0%
  investment on float : +5.2%   (float 1.5× premium at 3.47%)
  operating margin    : +3.2%
  break-even combined : 105.2%
```

Read that again: this book loses 2 % on underwriting and still makes 3.2 % overall.

### The business model in four lines

Everything is a fraction of earned premium. With loss ratio $L$ (claims ÷ premium), expense ratio $E$, float ratio $f$ (average money held for policyholders ÷ a year's premium) and yield $y$:

$$CR = L + E$$

$$m = (1 - CR) + f \cdot y$$

$$CR^{*} = 1 + f \cdot y$$

$CR$ is the **combined ratio**: above 100 % means underwriting loses money. $m$ is the **operating margin**: underwriting plus investment income on the float. $CR^{*}$ is the **break-even combined ratio**, the $CR$ at which $m = 0$.

A worked example. $L = 0.70$, $E = 0.32$, $f = 1.5$, $y = 0.04$:
$CR = 1.02$, $m = (1 - 1.02) + 1.5 \times 0.04 = -0.02 + 0.06 = 0.04$, and $CR^{*} = 1.06$.
The insurer can run a 106 % combined ratio before it loses money.

Two things follow straight from the algebra:

- **The line of business sets $f$.** Motor claims are mostly paid within months (small $f$). Liability claims can take years to settle (large $f$). The same yield is worth far more to a liability writer, and the notebook prints the whole break-even table.
- **Interest rates matter as much as claims.** $\partial m / \partial y = f$: each percentage point of yield moves the margin by $f$ points. When rates were near zero, the float earned almost nothing, and underwriting had to pay its own way.

What the model leaves out on purpose: tax, capital gains and losses, the return on the insurer's own capital, and the timing of cash flows within the year. Real accounts include them, and Exercise 3 asks what changes.

### Reinsurance: a quota share

In a **quota share**, the insurer cedes a fixed share $q$ of every policy to a reinsurer: $q$ of the premium and $q$ of the losses. The reinsurer pays back a **ceding commission** $c$ on the premium it receives, to cover the insurer's acquisition costs. Per unit of *net* premium, the loss ratio stays at $L$ and

$$E_{net} = \frac{E - q\,c}{1 - q}$$

If the commission is bigger than the insurer's own expense ratio ($c > E$), ceding *lowers* the net combined ratio. The insurer gives away part of the risk, frees up capital, and the business it keeps looks cheaper to run. `floatcheck --quota-share 0.3 --ceding-commission 0.35` shows it. (Simplification: we let the float shrink in proportion to premium, so $f$ is unchanged.)

### The trend is a least-squares slope

Is the yield going up or down? Write $t_i$ for the month of point $i$ in years and $y_i$ for the rate in percent. Fit the straight line $y = a + b\,t$ that minimises the squared errors. Its slope is

$$b = \frac{\sum_i (t_i - \bar t)(y_i - \bar y)}{\sum_i (t_i - \bar t)^2}$$

in percentage points per year. `floatcheck` calls the rate *rising* if $b > 0.05$, *falling* if $b < -0.05$, and *flat* in between.

Why not just "last month minus first month"? That uses two points and throws away the rest, so one odd month at either end flips the answer. The slope uses every point. It's the same estimator you'll meet again as linear regression in chapters 5 and 6.

A worked example: $(t, y) = (0, 3.0), (0.25, 3.1), (0.5, 3.1), (0.75, 3.4)$.
Then $\bar t = 0.375$ and $\bar y = 3.15$.
The numerator is $(-0.375)(-0.15) + (-0.125)(-0.05) + (0.125)(-0.05) + (0.375)(0.25) = 0.15$.
The denominator is $0.140625 + 0.015625 + 0.015625 + 0.140625 = 0.3125$.
So $b = 0.48$ pp per year: rising.

### Design: five small modules

| Module | Job | Touches the network? |
| --- | --- | --- |
| `models.py` | Turn the API's all-string JSON into `RatePoint` objects; count rows it refuses | No |
| `economics.py` | Combined ratio, operating margin, break-even, quota share | No |
| `trend.py` | The least-squares slope | No |
| `client.py` | HTTP with timeout, retries and backoff; clear errors | Yes, through an injectable transport |
| `cli.py` | Arguments in, report and exit code out | Via the client |

Only one module knows the network exists. Everything else is a pure function of its inputs, so it is easy to test.

### Strict at the boundary: every value is a string

The Fiscal Data API returns **every value as a string**, including numbers and missing values (`"null"`). So `parse_rates` converts each field once, refuses anything that isn't a real date or a plausible rate, and **counts** what it refused. Downstream code never sees a string where it expects a number. And a percentage stays a percentage until `cli.py` divides it by 100, in exactly one place.

### Retries with exponential backoff

When a request fails with a temporary error, the client waits and tries again. The wait doubles each time:

$$w_k = 0.5 \cdot 2^k \text{ seconds}, \quad k = 0, 1, 2$$

That is 0.5 s, 1 s and 2 s, so with the default of 3 retries a request gets 4 tries in total. A 400 or 404 is never retried: the request is wrong, and asking again will not fix it.

### Testing without the network

`httpx` lets you swap the real network for a `MockTransport`: a plain function that receives a request and returns a response. The tests use it to simulate a server that fails twice and then succeeds, a server that is always down, and a request the API rejects. They also swap `time.sleep` for `list.append`, so a test can *check* the backoff schedule without waiting for it:

```python
waits = []
client = FiscalDataClient(transport=httpx.MockTransport(flaky), sleep=waits.append)
client.get_json("/anything")
assert waits == [0.5, 1.0]
```

The same trick powers `--demo`: `floatcheck.demo` answers like the real endpoint (same path, same `filter=field:op:value` syntax, same all-string JSON) with invented rates.

### How it plugs into the course repo

`pyproject.toml` now builds the chapter package next to the shared helpers and installs a `floatcheck` command:

```toml
[project.scripts]
floatcheck = "floatcheck.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/ds26", "chapters/01-python-git-tooling/src/floatcheck"]
```

That's why `uv run floatcheck` works from anywhere in the repo, and why the tests can simply `import floatcheck`.

---

## 4. Exercises

Try each one before you open the solution.

**Exercise 1. Spot the bug.**

```python
def add_reading(value, history=[]):
    history.append(value)
    return history


a = add_reading(1.0)
b = add_reading(2.0)
```

What are `a` and `b`? Which ruff rule flags this? Fix it.

<details><summary>Solution</summary>

Both are `[1.0, 2.0]`, and they are the same list. Default values are evaluated **once**, when the function is defined, so every call shares one list. Ruff flags it as `B006` (mutable argument default). The fix:

```python
def add_reading(value, history=None):
    history = [] if history is None else history
    history.append(value)
    return history
```
</details>

**Exercise 2. Break-even by hand, then a rate cut.**
A liability book has loss ratio 72 %, expense ratio 31 % and float ratio 2.0. The float earns 3.5 %. Compute $CR$, the operating margin $m$ and the break-even $CR^{*}$. Then the yield falls to 1 %: what is $m$ now, and what loss ratio would the insurer need to break even?

<details><summary>Solution</summary>

$CR = 0.72 + 0.31 = 1.03$: an underwriting loss of 3 %.
$m = (1 - 1.03) + 2.0 \times 0.035 = -0.03 + 0.07 = +0.04$, and $CR^{*} = 1 + 0.07 = 1.07$.

At $y = 0.01$: $m = -0.03 + 2.0 \times 0.01 = -0.01$. The same book now **loses** 1 %. $CR^{*} = 1.02$, so with expenses fixed at 31 % the loss ratio must fall to $1.02 - 0.31 = 0.71$, one point lower.

The general lesson: $\partial m / \partial y = f$. A 2.5-point rate cut costs this book $2.0 \times 2.5 = 5$ points of margin. Check it: `evaluate(Book(0.72, 0.31, 2.0), 0.01).operating_margin` returns −0.01.
</details>

**Exercise 3. What the model leaves out.**
Name two things the formula $m = (1 - CR) + f \cdot y$ ignores, and say for each whether including it would raise or lower the break-even combined ratio.

<details><summary>Solution</summary>

1. **Return on the insurer's own capital.** Insurers also invest shareholders' equity, not just the float. That income lowers the margin underwriting must earn, so it raises $CR^{*}$. (Shareholders still expect a return *on* that capital, which pushes the other way once you measure profit against a target.)
2. **Tax.** Underwriting profit and investment income are both taxed. Tax scales profit and loss but doesn't move the break-even point itself, because zero profit is still zero after tax. It does shrink the reward for running a $CR$ well below $CR^{*}$.
3. **Capital gains and losses.** When rates rise, the bonds the insurer already holds fall in value. A rate rise raises future $y$ but can create a mark-to-market loss today. That's why our "book yield" stand-in (the average rate on all outstanding Treasury debt) moves slowly.
4. **Investment risk.** Chasing yield in riskier assets raises $y$ on paper and adds the chance of losses exactly when claims spike.

Any two, argued clearly, is a full answer.
</details>

**Exercise 4. The slope by hand.**
Four monthly rates, with $t$ in years: $(t, y) = (0, 4.2), (0.25, 4.0), (0.5, 4.1), (0.75, 3.7)$. Compute $b$ with the formula from section 3. What does `floatcheck` call this trend?

<details><summary>Solution</summary>

$\bar t = 0.375$ and $\bar y = 16.0/4 = 4.0$.

| $t - \bar t$ | $y - \bar y$ | product | $(t-\bar t)^2$ |
| --- | --- | --- | --- |
| −0.375 | 0.2 | −0.075 | 0.140625 |
| −0.125 | 0.0 | 0 | 0.015625 |
| 0.125 | 0.1 | 0.0125 | 0.015625 |
| 0.375 | −0.3 | −0.1125 | 0.140625 |

Numerator $= -0.175$, denominator $= 0.3125$, so $b = -0.56$ pp per year. That is below −0.05, so the trend is **falling**. Check it: `least_squares_slope([0, 0.25, 0.5, 0.75], [4.2, 4.0, 4.1, 3.7])` returns −0.56.
</details>

**Exercise 5. A quota share.**
Gross book: loss ratio 65 %, expense ratio 30 %, float ratio 1.2. The insurer cedes 40 % to a reinsurer at a 35 % ceding commission. What are the net expense ratio and net combined ratio? Why might an insurer cede business that was already profitable?

<details><summary>Solution</summary>

$E_{net} = (0.30 - 0.4 \times 0.35) / (1 - 0.4) = (0.30 - 0.14) / 0.6 = 0.2667$.
Net $CR = 0.65 + 0.2667 = 0.9167$, down from 0.95 gross, because the commission (35 %) is bigger than the insurer's own expense ratio (30 %).

Why cede profitable business:
- **Capital relief.** Less retained risk needs less regulatory capital, so the insurer can write more business, or the same business with less equity.
- **Volatility.** A bad year is shared.
- **The commission.** As here, it can more than pay the insurer's acquisition costs.

The price is giving away 40 % of the expected profit. Check it: `quota_share(Book(0.65, 0.30, 1.2), 0.4, 0.35).combined_ratio` returns 0.9167.
</details>

**Exercise 6. "I committed the data file."**
On your branch you committed `readings_full.csv` (180 MB) in your last commit. You have **not** pushed. Get it out of the commit, keep the file on disk, and make sure it can't happen again.

<details><summary>Solution</summary>

```bash
git reset --soft HEAD~1                 # undo the commit, keep the changes staged
git restore --staged readings_full.csv  # unstage the big file (it stays on disk)
echo "readings_full.csv" >> .gitignore  # or a pattern such as data/raw/
git add .gitignore
git commit -m "..."                     # recommit without it
```

Had you already pushed, the file would be in the remote history. Removing it then means rewriting history (for example with `git filter-repo`) and force-pushing, which you should never do on a shared branch without telling your team. If the file held a secret, rotate the secret: once pushed, assume it has been seen. A pre-commit hook such as `check-added-large-files` stops this happening at all.
</details>

**Exercise 7. `pyproject.toml` versus `uv.lock`.**
You run `uv add "httpx>=0.28"`. Which files change, and how? A teammate edits `pyproject.toml` by hand and forgets to lock. What happens in this repo's CI?

<details><summary>Solution</summary>

`pyproject.toml` gains `"httpx>=0.28"` in `dependencies` (the intent). `uv.lock` gains the exact resolved versions of httpx **and** everything it depends on (the fact), with hashes, for every platform. `.venv` is updated to match.

If the teammate changes `pyproject.toml` without re-locking, CI's `uv sync --locked` fails because the lock no longer matches the project. The new pre-commit hook `uv lock --check` catches the same mistake earlier, on their own machine, before the commit even exists.
</details>

**Exercise 8. Review the agent's patch.**
A coding agent proposes this change to `FiscalDataClient.get_json` "to make the CLI more robust":

```python
def get_json(self, path, params=None):
    try:
        return self._http.get(path, params=params).json()
    except Exception:
        return {}
```

Write three review comments.

<details><summary>Solution</summary>

1. **It swallows every error.** A 400 (bad filter), a 503 (server down) and a bug in our own code all become `{}`. The caller then fails later with a confusing `ValueError: Fiscal Data payload has no 'data' list`, far from the real cause.
2. **It removed the retries and status checks.** An error response may still be valid JSON, so `.json()` can succeed and we would parse an error message as data. Temporary failures are no longer retried.
3. **The tests should have caught it.** `test_client_does_not_retry_a_400`, `test_client_retries_temporary_errors_then_succeeds` and `test_client_gives_up_after_max_retries` all fail with this patch. If the agent's pull request shows them passing, check whether it edited the tests too.

The good instinct behind it, "the CLI shouldn't crash with a traceback", is already handled in the right place. `cli.main` catches `FiscalDataError`, prints one clear line and exits with code 1.
</details>

---

## Data and licences

- **Demo data:** fully synthetic, generated in `src/floatcheck/demo.py`. The rates are invented and are not Treasury figures.
- **Live data:** U.S. Department of the Treasury, Bureau of the Fiscal Service, *Average Interest Rates on U.S. Treasury Securities*, via the Fiscal Data API (published monthly). It's listed on data.gov with public access. Works of the US federal government are generally not subject to copyright in the US. The CLI prints the source line in live mode.
- **What the rate is, and isn't:** the average rate on *all outstanding* Treasury debt of that type, not today's market yield. That makes it a fair stand-in for an insurer's *book yield*, the rate on a bond portfolio bought over many years. It isn't investment advice, and it isn't a pricing tool for a real insurer.

## Sources (checked 19–20 December 2026)

- U.S. Treasury Fiscal Data, [Average Interest Rates on U.S. Treasury Securities](https://fiscaldata.treasury.gov/datasets/average-interest-rates-treasury-securities/average-interest-rates-on-u-s-treasury-securities) (fields, "all data is returned as a string", monthly updates)
- data.gov, [catalog entry for the same dataset](https://catalog.data.gov/dataset/average-interest-rates-on-u-s-treasury-securities) (publisher, public access, API resource)
- Fiscal Data API notes on [query parameters](https://cdn.jsdelivr.net/npm/@saibolla/ada@0.1.3/skills/usfiscaldata/references/parameters.md) and [response format](https://cdn.jsdelivr.net/npm/@saibolla/ada@0.1.3/skills/usfiscaldata/references/response-format.md) (third-party summary of the official docs)
- Insurance Journal, [Viewpoint: May the Combined Ratio R.I.P. (for Measuring Profit)](https://www.insurancejournal.com/magazines/mag-features/2025/06/02/825563.htm) (2025): combined ratio above 100 alongside record profits, thanks to investment income
- [uv on PyPI](https://pypi.org/project/uv/) (0.14.0, 17 Dec 2026) and [uv documentation](https://docs.astral.sh/uv/)
- [ruff on PyPI](https://pypi.org/project/ruff/) (0.17.8, 17 Dec 2026) and [ruff documentation](https://docs.astral.sh/ruff/)
- [prek on PyPI](https://pypi.org/project/prek/) (0.6.1): "a drop-in alternative to pre-commit"; [pre-commit on PyPI](https://pypi.org/project/pre-commit/) (4.7.0)
- [httpx on PyPI](https://pypi.org/project/httpx/) (0.29.0); [pytest on PyPI](https://pypi.org/project/pytest/) (9.2.0)
- [Python 3.15.0 release page](https://python.org/downloads/release/python-3150/) (9 Oct 2026, headline features)
- Simon Willison, [link post on ty 1.0](https://simonwillison.net/2026/Dec/1/ty/) (1 Dec 2026)
