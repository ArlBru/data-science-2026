# Interview prep — Chapter 1: Python, Git and tooling

Code-quality and debugging questions. Each model answer gives the choice, where it breaks,
and how you would notice it getting worse, because that is what interviewers are listening for.

---

**1. Why commit a lockfile? Isn't `pyproject.toml` enough?**

`pyproject.toml` states ranges: what you are willing to accept. The lockfile records the exact
versions that were resolved, including indirect dependencies, so every machine and every CI run
installs the same thing. Without it, a new release of a dependency of a dependency can change
behaviour overnight with no change in your code.

*Where it breaks:* a lockfile that never moves goes stale and collects known vulnerabilities.
Libraries you publish for others should state ranges and not force their lock on users.

*How you'd know:* CI with `uv sync --locked` fails when the lock and the project disagree. A
scheduled `uv lock --upgrade` pull request, run against the tests, shows how far behind you are.

---

**2. `list`, `set` or `dict`: how do you choose?**

By the operation you will do most. Ordered iteration and appending: list. Membership ("seen it
before?"): set, O(1) on average versus O(n) for a list. Lookup by key: dict, which also
preserves insertion order.

*Where it breaks:* sets and dicts need hashable keys and use more memory. For millions of
numbers, a NumPy array or a column in Polars beats all three.

*How you'd know:* profile it. A loop with `x in some_list` inside another loop is the classic
quadratic slowdown, and it shows up as runtime growing with the square of the input size.

---

**3. Walk me through how you debug a failure you can't reproduce locally.**

Read the full traceback from the bottom. Collect the inputs and the environment: versions
(`uv.lock` helps), OS, data. Try to reproduce with those exact inputs. Then shrink the case
until it is minimal, write a failing test, fix, and keep the test.

*Where it breaks:* time zones, locale, file ordering and network timing differ between machines
and hide bugs. Flaky tests are often exactly this.

*How you'd know:* log enough context (input ids, versions) at the point of failure that the next
occurrence can be reproduced, and track how often each error type appears.

---

**4. When should a client retry an HTTP request, and how?**

Retry what might be temporary: 429, 502, 503, 504, other 5xx, and dropped connections. Never
retry a 400 or a 404, because the answer will not change. Back off exponentially (for example
0.5 s, 1 s, 2 s) and cap the number of tries. Add jitter so many clients don't retry in lockstep.

*Where it breaks:* retrying a non-idempotent request (a POST that creates something) can do the
thing twice unless the API supports idempotency keys. Retries also multiply load on an API
that is already struggling.

*How you'd know:* count retries and give-ups per endpoint. A rising retry rate is an early
warning, well before outright failures.

---

**5. Why put a timeout on every request?**

Because the default in many clients is to wait as long as the server likes, and a hung connection
then hangs your job, your worker or your API. A timeout turns an invisible hang into a visible
error you can retry or report.

*Where it breaks:* too short, and slow-but-healthy responses fail. Too long, and one bad call
blocks everything behind it.

*How you'd know:* track response-time percentiles (p50, p95, p99). Set the timeout from those,
and alert when p99 creeps towards it.

---

**6. How do you test code that calls an external API?**

Separate parsing and logic (pure functions, tested directly) from the HTTP layer. For the HTTP
layer, inject the transport or client, and in tests pass a fake that returns canned responses,
including errors and malformed JSON. Keep one optional, clearly marked live smoke test.

*Where it breaks:* fakes drift from reality. If the real API changes shape, the fake still
returns the old shape and the tests stay green.

*How you'd know:* run the live smoke test on a schedule, and validate responses at the boundary
in production, counting rows you reject, so drift shows up as a rising skip count.

---

**7. What do linters and formatters buy a team, and what don't they?**

A formatter ends style debates and keeps diffs about behaviour, not whitespace. A linter catches
real bugs cheaply: unused imports, mutable default arguments, shadowed names, `zip` that
silently truncates. Running both in a pre-commit hook and in CI means review time goes on design.

*Where it breaks:* a linter can't judge whether the logic is right, and a large rule set with
many ignores becomes noise people learn to skip.

*How you'd know:* watch the number of `noqa` suppressions. If it grows, the rules don't fit the
code, or the code is drifting.

---

**8. A coding agent opened a pull request. How do you review it?**

Like any pull request, but with extra suspicion in a few places. Run the tests yourself. Read the
test diff before the code diff, and look for tests that were weakened or deleted. Look for
swallowed exceptions and silent defaults. Check assumptions about data order, units and time
zones. Push back on changes outside the scope you asked for. If I can't explain a line, I don't
merge it.

*Where it breaks:* large agent diffs invite rubber-stamping. Ask for small, focused changes.

*How you'd know:* track post-merge defects and reverts by source. If agent-written changes need
more fixes later, tighten the review or narrow the tasks.

---

**9. You pushed a commit containing an API key. What now?**

First, revoke and rotate the key: once pushed, assume it has been copied. Then remove it from
the code, load it from the environment or a secret manager instead, and add the file to
`.gitignore`. Rewriting history (for example with `git filter-repo`) removes it from the repo,
but that does not un-leak it, so rotation comes first.

*Where it breaks:* forks, clones and CI caches may still hold the old history.

*How you'd know:* enable secret scanning on the repository and add a pre-commit secret check.
Review the key's usage logs for activity you don't recognise.

---

**10. Why a least-squares slope for a trend, instead of last value minus first?**

The difference uses two points and ignores the rest, so a single noisy reading at either end
can flip the sign. It also depends on the order of the data you were handed. The least-squares
slope $b = \sum_i (t_i - \bar t)(y_i - \bar y) / \sum_i (t_i - \bar t)^2$ uses every point and
gives a rate per unit of time (percentage points per year in `floatcheck`).

*Where it breaks:* it assumes the trend is roughly linear over the window. A peak inside the
window (up then down) gives a slope near zero, which reads as "flat". Outliers still pull it.

*How you'd know:* plot the residuals or compare slopes over two window lengths. If they disagree
a lot, the window contains a turning point, and a shorter window or a robust fit (for example
the Theil–Sen estimator) is better.

---

**11. Why validate API responses "at the boundary"?**

So the rest of the code can trust its inputs. Parse the JSON once into typed objects, reject
anything malformed, and count what you rejected. Downstream functions then don't need defensive
checks everywhere, and bad data fails close to where it entered.

*Where it breaks:* too strict, and one unexpected optional field stops the pipeline. Too lax,
and bad values flow into results silently.

*How you'd know:* expose the reject count (the `skipped` number in `floatcheck`) and alert when
it moves away from its usual level.

---

**12. A combined ratio above 100 %: is that insurer in trouble?**

Not necessarily. The combined ratio $CR = L + E$ measures underwriting only. An insurer also
earns investment income on its float, the money it holds between collecting premium and paying
claims. The operating margin is $m = (1 - CR) + f \cdot y$, so it breaks even at
$CR^{*} = 1 + f \cdot y$. With a float of 1.5× premium earning 4 %, a 104 % combined ratio is
still profitable.

*Where it breaks:* that cushion depends on interest rates and on the line of business. A
short-tail motor book has a small float. When yields fall, $CR^{*}$ falls with them: each point of
yield is worth $f$ points of margin. It also ignores reserve risk. If claims reserves turn out too
low, the "true" loss ratio was worse than reported, and so was the float's real cost.

*How you'd know:* track the combined ratio *and* the break-even together, by line of business,
over time. Watch the gap $CR^{*} - CR$ shrink as rates fall. Check reserve development each year:
prior-year reserves strengthening again and again means today's loss ratios are understated.

