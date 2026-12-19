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
| `src/floodwatch/` | The project code: a CLI that summarises river levels from a public API |
| `tests/test_floodwatch.py` | 30 tests, none of which touch the network |
| `carousel_brief.md`, `reel.md` | A(rl)I-math content briefs |
| `interview.md` | Interview questions this chapter prepares you for |

```bash
uv sync                                   # once, from the repo root
uv run pytest chapters/01-python-git-tooling
uv run floodwatch --demo                  # the synthetic station, offline
uv run floodwatch 1491TH --hours 24       # a real station, needs internet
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

A tiny example of why it matters. Checking 10,000 station ids against a list of 10,000 known ids is about 10⁸ comparisons in the worst case; against a set it is about 10⁴ hash lookups. Same answer, very different afternoon.

In the project, a reading is a frozen dataclass, not a dict:

```python
@dataclass(frozen=True)
class Reading:
    when: datetime
    value: float
    measure: str
```

A typo like `r.vaule` fails loudly at once, while `row["vaule"]` fails only when that line runs, and `row.get("vaule")` never fails at all. It just quietly hands you `None`.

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
git commit -m "Add least-squares trend to floodwatch"
git push -u origin chapter-01-python-git-tooling
# open a pull request, let CI run, get a review, then merge
```

`git add -p` is the most underrated command in Git. It makes you read your own diff, and that is where you catch the stray `print`, the debugging `breakpoint()` and the 200 MB CSV.

### The command line

You need perhaps fifteen commands, not a hundred: `cd`, `ls`, `pwd`, `mkdir`, `mv`, `cp`, `rm`, `cat`, `head`, `less`, `grep`, `find`, `|` (pipe), `>` (redirect) and `$?` (the exit code of the last command). Exit codes matter more than people think: `0` means success, anything else means failure, and every CI system on earth decides pass or fail from them. That is why `floodwatch` returns `0`, `1` or `2` on purpose.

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

The notebook (section 9) has a real example. An agent-style "simpler" trend function reads fine, passes a casual glance, and gives the wrong answer on the order the API actually sends data in.

---

## 3. The project: `floodwatch`

The Environment Agency publishes near-real-time river levels for England through an open API: no key, Open Government Licence. `floodwatch` asks it one question: **is this river above normal, and is it going up or down?**

```
$ uv run floodwatch --demo
Millbrook Weir (synthetic) — Mill Brook
  readings : 96 (1 skipped)  2026-12-17 12:15 → 2026-12-18 12:00 UTC
  latest   : 0.884 m   (min 0.545, max 1.217)
  typical  : 0.350–0.950 m   time above typical high: 44%
  trend    : falling (-0.073 m/h over last 3 h)
```

### Design: four small modules

| Module | Job | Touches the network? |
| --- | --- | --- |
| `models.py` | Turn raw JSON into `Station` and `Reading` objects; count rows it refuses | No |
| `summary.py` | Range, share of time above normal, the trend | No |
| `client.py` | HTTP with timeout, retries and backoff; clear errors | Yes, through an injectable transport |
| `cli.py` | Arguments in, report and exit code out | Via the client |

Only one module knows the network exists. Everything else is a pure function of its inputs, so it is easy to test.

### The trend is a least-squares slope

Take the readings from the last few hours. Write $t_i$ for the time of reading $i$ in hours and $y_i$ for the level in metres. Fit the straight line $y = a + b\,t$ that minimises the squared errors. Its slope is

$$b = \frac{\sum_i (t_i - \bar t)(y_i - \bar y)}{\sum_i (t_i - \bar t)^2}$$

in metres per hour. `floodwatch` calls the river *rising* if $b > 0.01$ m/h, *falling* if $b < -0.01$ m/h, and *steady* in between.

Why not just "last reading minus first reading"? Because that uses two points and throws away the rest. One noisy reading at either end flips the answer. The slope uses every point, and it is the same estimator you will meet again as linear regression in chapters 5 and 6.

A worked example with three readings: $(t, y) = (0, 1.0), (1, 1.2), (2, 1.6)$.
Then $\bar t = 1$ and $\bar y = 3.8/3 \approx 1.267$.
The numerator is $(-1)(-0.267) + 0 + (1)(0.333) = 0.6$, the denominator is $1 + 0 + 1 = 2$, so $b = 0.3$ m/h: rising.

### Retries with exponential backoff

When a request fails with a temporary error, the client waits and tries again. The wait doubles each time:

$$w_k = 0.5 \cdot 2^k \text{ seconds}, \quad k = 0, 1, 2$$

That is 0.5 s, 1 s and 2 s, so with the default of 3 retries a request gets 4 tries in total. A 404 is never retried: the station id is wrong, and asking again will not fix it.

### Testing without the network

`httpx` lets you swap the real network for a `MockTransport`: a plain function that receives a request and returns a response. The tests use it to simulate a server that fails twice and then succeeds, a server that is always down, and a station that doesn't exist. They also swap `time.sleep` for `list.append`, so a test can *check* the backoff schedule without waiting for it:

```python
waits = []
client = FloodClient(transport=httpx.MockTransport(flaky), sleep=waits.append)
client.station("OK1")
assert waits == [0.5, 1.0]
```

The same trick powers `--demo`: `floodwatch.demo` is a fake API with the real URL paths and JSON shape, serving an invented station whose river peaked six hours ago.

### How it plugs into the course repo

`pyproject.toml` now builds the chapter package next to the shared helpers and installs a `floodwatch` command:

```toml
[project.scripts]
floodwatch = "floodwatch.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/ds26", "chapters/01-python-git-tooling/src/floodwatch"]
```

That is why `uv run floodwatch` works from anywhere in the repo, and why the tests can simply `import floodwatch`.

---

## 4. Exercises

Try each one before you open the solution.

**Exercise 1. Order-preserving de-duplication.**
You have `ids = ["E1", "B7", "E1", "C3", "B7"]` and need the unique ids **in first-seen order**. Why is `list(set(ids))` wrong, and what is the one-line fix?

<details><summary>Solution</summary>

A `set` does not keep insertion order, so `list(set(ids))` may come back as `["C3", "E1", "B7"]` or any other order, and the order can change between runs. A `dict` does keep insertion order, and its keys are unique:

```python
list(dict.fromkeys(ids))  # ['E1', 'B7', 'C3']
```

It is O(n), like the set version, and it says what it means.
</details>

**Exercise 2. Spot the bug.**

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

**Exercise 3. The slope by hand.**
Readings over 3 hours: $(t, y) = (0, 2.0), (1, 1.9), (2, 1.9), (3, 1.6)$ (hours, metres). Compute $b$ with the formula from section 3. What does `floodwatch` call this trend?

<details><summary>Solution</summary>

$\bar t = 1.5$ and $\bar y = 7.4/4 = 1.85$.

| $t - \bar t$ | $y - \bar y$ | product | $(t-\bar t)^2$ |
| --- | --- | --- | --- |
| −1.5 | 0.15 | −0.225 | 2.25 |
| −0.5 | 0.05 | −0.025 | 0.25 |
| 0.5 | 0.05 | 0.025 | 0.25 |
| 1.5 | −0.25 | −0.375 | 2.25 |

Numerator $= -0.6$, denominator $= 5$, so $b = -0.12$ m/h. That is below −0.01, so the trend is **falling**. Check it: `least_squares_slope([0, 1, 2, 3], [2.0, 1.9, 1.9, 1.6])` returns −0.12.
</details>

**Exercise 4. How long can one request take?**
The client uses a 10 s timeout, `max_retries=3` and $w_k = 0.5 \cdot 2^k$. What is the worst-case time before `floodwatch` gives up? If a thousand copies of a script all start retrying at the same moment, what goes wrong, and what is the usual fix?

<details><summary>Solution</summary>

Four tries can each time out after 10 s: 40 s. The three waits between them add 0.5 + 1 + 2 = 3.5 s. Worst case: **43.5 s**.

If many clients fail together, they all retry at 0.5 s, then all at 1.5 s, and so on, in synchronised waves that hit the server at the same moments. The usual fix is **jitter**: wait a random time, for example uniform between 0 and $w_k$, so the retries spread out. It would be a two-line change in `get_json` (and a test with a seeded random number generator).
</details>

**Exercise 5. "I committed the data file."**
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

**Exercise 6. `pyproject.toml` versus `uv.lock`.**
You run `uv add "httpx>=0.28"`. Which files change, and how? A teammate edits `pyproject.toml` by hand and forgets to lock. What happens in this repo's CI?

<details><summary>Solution</summary>

`pyproject.toml` gains `"httpx>=0.28"` in `dependencies` (the intent). `uv.lock` gains the exact resolved versions of httpx **and** everything it depends on (the fact), with hashes, for every platform. `.venv` is updated to match.

If the teammate changes `pyproject.toml` without re-locking, CI's `uv sync --locked` fails because the lock no longer matches the project. The new pre-commit hook `uv lock --check` catches the same mistake earlier, on their own machine, before the commit even exists.
</details>

**Exercise 7. Review the agent's patch.**
A coding agent proposes this change to `FloodClient.get_json` "to make the CLI more robust":

```python
def get_json(self, path, params=None):
    try:
        return self._http.get(path, params=params).json()
    except Exception:
        return {}
```

Write three review comments.

<details><summary>Solution</summary>

1. **It swallows every error.** A 404 (wrong station), a 503 (server down) and a bug in our own code all become `{}`. The caller then fails later with a confusing `ValueError: station payload has no 'items' object`, far from the real cause.
2. **It removed the retries and status checks.** A 503 page or a 404 error body may still be valid JSON, so `.json()` can succeed and we would parse an error page as data. Temporary failures are no longer retried.
3. **The tests should have caught it.** `test_client_does_not_retry_a_404`, `test_client_retries_temporary_errors_then_succeeds` and `test_client_gives_up_after_max_retries` all fail with this patch. If the agent's pull request shows them passing, check whether it edited the tests too.

The good instinct behind it, "the CLI shouldn't crash with a traceback", is already handled in the right place. `cli.main` catches `FloodAPIError`, prints one clear line and exits with code 1.
</details>

**Exercise 8. A flag for scripts.**
Add `--fail-above` to the CLI: if the latest level is above the station's typical high, exit with code 3 (after printing the report). Write the test first.

<details><summary>Solution</summary>

Test first, in `tests/test_floodwatch.py`:

```python
def test_cli_fail_above(capsys):
    # the demo river is at 0.884 m, under its typical high of 0.95 m
    assert main(["--demo", "--fail-above"]) == 0
```

Then in `cli.py`:

```python
p.add_argument(
    "--fail-above",
    action="store_true",
    help="exit with code 3 if the latest level is above the typical high",
)
...
if args.fail_above and summary.typical_high is not None and summary.latest > summary.typical_high:
    return 3
return 0
```

To test the exit-3 branch you need a station that is currently high. Add a second demo station, or build a `Station` and readings by hand and test the comparison as its own small function. Splitting out a pure `is_above_typical(summary)` function makes the second option trivial, and that is the lesson: code that is easy to test is usually code that is split well.
</details>

---

## Data and licences

- **Demo data:** fully synthetic, generated in `src/floodwatch/demo.py`. The station "Millbrook Weir" does not exist.
- **Live data:** the Environment Agency real-time flood-monitoring API, under the [Open Government Licence v3.0](http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Required attribution, printed by the CLI in live mode: *"this uses Environment Agency flood and river level data from the real-time data API (Beta)"*. The service has no guaranteed service level and must not be used for safety-critical decisions.

## Sources (checked 19 December 2026)

- Environment Agency, [Real-time flood-monitoring API reference](https://environment.data.gov.uk/flood-monitoring/doc/reference): endpoints, response shape, licence and attribution
- [uv on PyPI](https://pypi.org/project/uv/) (0.14.0, 17 Dec 2026) and [uv documentation](https://docs.astral.sh/uv/)
- [ruff on PyPI](https://pypi.org/project/ruff/) (0.17.8, 17 Dec 2026) and [ruff documentation](https://docs.astral.sh/ruff/)
- [prek on PyPI](https://pypi.org/project/prek/) (0.6.1): "a drop-in alternative to pre-commit"; [pre-commit on PyPI](https://pypi.org/project/pre-commit/) (4.7.0)
- [httpx on PyPI](https://pypi.org/project/httpx/) (0.29.0); [pytest on PyPI](https://pypi.org/project/pytest/) (9.2.0)
- [Python 3.15.0 release page](https://python.org/downloads/release/python-3150/) (9 Oct 2026, headline features)
- Simon Willison, [link post on ty 1.0](https://simonwillison.net/2026/Dec/1/ty/) (1 Dec 2026)
