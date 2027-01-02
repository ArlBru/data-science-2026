# Carousel brief — Chapter 3: "Same question, three engines"

Format: 10 slides, 4:5 portrait, 2k. Style: the locked identity from the Visual Identity
Bible (if the Identity Sprint hasn't picked a direction yet, the directions below are
style-neutral). Motif on every slide: Arli Bru (hero on slide 1, small cameo elsewhere),
and the (rl) bracket device framing the three equation slides (3, 4 and 8).

**Flag for exact notation:** slides 3, 4 and 8. Every equation must match the lesson
character for character (README section 1). If the model garbles them, use a typeset overlay.
Code labels (`df.loc`, `.sort()`, `PROJECT 4/16 COLUMNS`, the shapes `(n, 1)` and `(1, m)`)
must also be exact.

| # | On-slide text | Words | Visual direction |
| --- | --- | --- | --- |
| 1 | **Same question, three engines. Same answer?** | 6 | Hook. Arli stands at a fork where one CSV file (a paper sheet with a road-sign corner) feeds three glowing machines labelled pandas, Polars, DuckDB. Three identical result cards come out the other side, one with a tiny question mark. Biggest visual of the set. |
| 2 | **One file. One set of rules. Three engines.** | 8 | Clean diagram: a CSV icon on the left, a single scroll labelled "11 rules" in the middle, three arrows to three engine tiles, and an "=" sign joining their three outputs. Arli cameo holding the scroll. |
| 3 | **A column meets a row: every pair, no loop.** | 9 | Equation hero inside the (rl) bracket: $D_{ij} = d(x_i, c_j)$. Below it, a tall thin column labelled `(n, 1)` and a short wide row labelled `(1, m)` sliding together into a grid labelled `(n, m)`. Small side note: "313× faster than two loops". |
| 4 | **Distance on a sphere, in one line.** | 7 | Equation hero inside the (rl) bracket: $d = 2R \arcsin \sqrt{\sin^2\tfrac{\Delta\varphi}{2} + \cos\varphi_1 \cos\varphi_2 \sin^2\tfrac{\Delta\lambda}{2}}$. Behind it, a faint globe with a curved arc between two map pins (no real map branding, no country outlines needed). |
| 5 | **pandas 3: chained assignment now writes nowhere.** | 7 | Two code lines on a dark card. Top: `df["vehicles"][mask] = 0` with a ghosted arrow pointing at an empty copy and a soft ✗. Bottom: `df.loc[mask, "vehicles"] = 0` with a solid arrow into the table and a ✓. Arli cameo with a raised eyebrow. |
| 6 | **Lazy Polars read 4 of 16 columns.** | 7 | A wide table of 16 faded columns; 4 of them light up and flow into a funnel labelled `PROJECT 4/16 COLUMNS`. Small timing chip: "0.05 s vs 0.49 s". |
| 7 | **Streaming Polars: no sort, no promised order.** | 7 | The same three result rows shown in three shuffled orders (cards fanned out), then one neat stack after a `.sort()` tag. Text chip: "3 orders in 20 runs". |
| 8 | **Count before you believe a rate.** | 6 | Equation hero inside the (rl) bracket, two lines: $\hat p = \frac{k}{n}$ and $\mathrm{SE}(\hat p) = \sqrt{\frac{\hat p\,(1-\hat p)}{n}}$. Below, two bars with error bars: "12 collisions: 50 % ± 28" (a very wide whisker) and "12,823 collisions: 42.8 % ± 0.9" (a tiny whisker). |
| 9 | **Valid JSON, wrong date. Check it against the page.** | 9 | Split card. Left: a snippet of a web page reading "Tuesday" and "04/03/2025". Right: a JSON card with `"date": "2025-04-03"` and a red tag "Thursday". Arli with a magnifying glass between them. |
| 10 | **Which engine would you pick, and why? @arliworld** | 8 | Arli faces the viewer, arms open, as an invitation. Question large, handle clear at the bottom. Three small faded abstract icons around her (a table, an arrow, a database cylinder; no library logos). Motif present. |

Every slide from 2 to 9 has at most 12 words of on-slide text (counts exclude code labels,
equations and numbers inside diagrams). Numbers match the repo on 2 January 2027: 313× for
broadcasting against loops (slide 3, notebook section 9), `PROJECT 4/16 COLUMNS` and 0.05 s
against 0.49 s (slide 6, notebook sections 5 and 7), three row orders in twenty runs (slide 7),
the intervals in Exercise 2 (slide 8: 6/12 gives 50 % ± 28 points; 5,482/12,823 gives
42.8 % ± 0.9 points, both ±1.96 SE), and the `appeal` page (slide 9). The collision data is
synthetic and the web pages are invented: don't present any number as a fact about British
roads, and don't show real police, council or news branding. Timings depend on the machine;
the slides should say "in our notebook" if a caption repeats them.

**Logos:** don't draw the pandas, Polars or DuckDB logos or mascots. Use the names as text
labels only.

**Caption draft (not on a slide):** Same file. Same eleven cleaning rules. Three engines:
pandas 3, Polars 2 and DuckDB 2. They agreed to the last row, because I made them prove it.
Then the fun part: Polars read only 4 of the 16 columns it was given, pandas 3 quietly stopped
letting chained assignment write anywhere, and an "LLM" read 04/03 as the 3rd of April. This
chapter is about the almost-right file, and how not to be fooled by it. Full chapter at the
link in bio.
