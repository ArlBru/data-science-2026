# Reel script — Chapter 3: "Same question, three engines"

Format: 9:16, 80 seconds, eight 10-second blocks. Presenter: Arli Bru (character Reference
Element), narration in Arli's cloned voice. Taken from the lesson's opening ideas (the opening
quote, README section 1 on broadcasting and counting before believing, section 2 on pandas 3,
Polars 2 and checking extractions).

| Block | Time | Narration | On screen |
| --- | --- | --- | --- |
| 1 | 0–10 s | "Every data job starts with a file that's almost what you need. Today: a year of road collisions, and three engines to clean it." | Arli at a desk, a CSV sheet slides in; three engine tiles light up one by one: pandas, Polars, DuckDB. Text: **Same question, three engines** |
| 2 | 10–20 s | "One set of rules, written once. Codes become labels, minus one becomes missing, every collision appears once. Then I make the three engines prove they agree." | A scroll labelled "11 rules" unrolls; three output tables slide together and snap into one with a green ✓. Text: **agree, or it doesn't count** |
| 3 | 20–30 s | "First trick: broadcasting. A column of collisions meets a row of cities, and NumPy builds every pair at once. No loop. Three hundred times faster." | A tall column `(n, 1)` and a wide row `(1, m)` merge into a grid `(n, m)`. Equation in the (rl) bracket: $D_{ij} = d(x_i, c_j)$. Chip: **313× faster** |
| 4 | 30–40 s | "pandas 3 changed the rules. Copy-on-Write is the only mode, so the old chained assignment now writes to a copy. Use one dot-loc." | Code card: `df["vehicles"][mask] = 0` fades with a ✗; `df.loc[mask, "vehicles"] = 0` lands with a ✓. |
| 5 | 40–50 s | "Polars 2 is lazy by habit. Ask one question and it reads four columns out of sixteen, about ten times faster here. But streaming promises no row order. Sort, always." | 16 faint columns, 4 light up: **PROJECT 4/16 COLUMNS**. Then three shuffled row orders snap into one after a `.sort()` tag. |
| 6 | 50–60 s | "Then the exploring. The share of collisions that kill or seriously injure someone, by speed limit. But count before you believe a rate: twelve collisions tell you almost nothing." | Two lines (urban, rural) rising with the speed limit, thin error bars. Equation in the (rl) bracket: $\hat p = \frac{k}{n}$. A tiny bar with a huge whisker labelled **n = 12**. |
| 7 | 60–70 s | "And the 2026 part: a model reads messy web pages for you. I wrote seven extractions with the mistakes models typically make. The schema caught two, checking against the page caught two more..." | A web page with a cookie banner peels away to plain text; a JSON card appears. Scoreboard ticks: **schema 2 · page 2 · person 1** |
| 8 | 70–80 s | "...and one, a death reported in an update, only a person caught. Valid isn't correct. Which engine would you pick, and why? Tell me below." | Arli to camera. End card: **Valid isn't correct.** · **@arliworld** · Chapter 3 link in bio |

**Checks before generation:** the equations in blocks 3 and 6 must read exactly
$D_{ij} = d(x_i, c_j)$ and $\hat p = \frac{k}{n}$ (as in the lesson). "313× faster" and "four
columns out of sixteen, about ten times faster" come from the notebook (sections 9, 5 and 7)
on the machine that ran it; say "here", as the narration does. The extraction scores
(2 / 2 / 1 of 5 wrong) come from the hand-written sample extractions, which imitate typical
LLM mistakes; the narration says so, so don't present them as a benchmark of a real model. The
collision data is synthetic and the pages are invented: no real place, force or outlet names
on screen, and no library logos.
