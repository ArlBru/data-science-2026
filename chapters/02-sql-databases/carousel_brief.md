# Carousel brief — Chapter 2: "Window functions are a moving average for tables"

Format: 10 slides, 4:5 portrait, 2k. Style: the locked identity from the Visual Identity
Bible (if the Identity Sprint hasn't picked a direction yet, the directions below are
style-neutral). Motif on every slide: Arli Bru (hero on slide 1, small cameo elsewhere),
and the (rl) bracket device framing the four equations (slides 3, 4, 7 and 8).

**Flag for exact notation:** slides 3, 4, 7 and 8. Every equation must match the lesson
character for character (README sections 1 and 3). If the model garbles them, use a typeset
overlay. Code labels (`row_number()`, `rank()`, `dense_rank()`) must also be exact.

| # | On-slide text | Words | Visual direction |
| --- | --- | --- | --- |
| 1 | **Window functions: a moving average for tables.** | 7 | Hook. Arli slides a glowing rectangular "window" frame along a long table of rows, like a magnifier on a ruler. The rows inside the frame light up. Biggest visual of the set. |
| 2 | **GROUP BY squashes rows. A window keeps every row.** | 9 | Split diagram. Left: five rows funnel into one summary row (labelled `GROUP BY`). Right: the same five rows stay put, each gaining a new highlighted column (labelled `OVER (...)`). Arli cameo pointing at the right side. |
| 3 | **A running total is a window sum.** | 7 | Equation hero inside the (rl) bracket: $P_{c,j} = \sum_{m \le j} a_{c,m}$. Below it, a three-row mini table for one claim: amounts 900, −400 and running totals 900, 500, with a growing bracket on the left showing the frame. |
| 4 | **Average the last three months. Slide. Repeat.** | 7 | Equation hero inside the (rl) bracket: $\bar n_t = \tfrac{1}{3}\,(n_{t-2} + n_{t-1} + n_t)$. Below, a row of monthly bars with a three-bar window frame shown in two positions (faded, then solid), an arrow between them. |
| 5 | **Missing months break the window. Build a calendar first.** | 9 | A row of month tiles Jan–Jun with "Apr" missing (a gap, cracked). Below it, the fixed row with "Apr" restored as a grey tile showing 0. Small label: `generate_series` + `LEFT JOIN`. |
| 6 | **Same tie, three answers.** | 4 | Three columns of four cells, headed `row_number()`, `rank()`, `dense_rank()`. Values 500, 500, 500, 200 on the left; results 1 2 3 4 · 1 1 1 4 · 1 1 1 2. The tied rows glow. |
| 7 | **Chain ladder: how claims grow, year to year.** | 8 | Equation hero inside the (rl) bracket: $\hat f_k = \frac{\sum_i C_{i,k+1}}{\sum_i C_{i,k}}$. Behind it, a staircase-shaped triangle of numbers (3 rows: 100 150 165 / 200 280 / 300) with arrows from column 1 to column 2 labelled 1.43. |
| 8 | **Paid so far, times the growth still to come.** | 9 | Equation hero inside the (rl) bracket: $\hat U_i = C_{i,d_i} \cdot F_{d_i}$. The triangle from slide 7, with the empty cells filled in a lighter "projected" colour; the bottom row reads 300 → 473. |
| 9 | **An LLM wrote the SQL? Check the rows.** | 8 | Arli with a magnifying glass over two result tables side by side, one with a red ✗ on a missing row. A small scoreboard: "big data only: 4/6 pass" vs "plus edge cases: 2/6 pass". |
| 10 | **Which SQL mistake has bitten you hardest? @arliworld** | 8 | Arli faces the viewer, arms open, as an invitation. Question large, handle clear at the bottom. Small faded icons around her: a fan, a tie, a NULL. Motif present. |

Every slide from 2 to 9 has at most 12 words of on-slide text (counts exclude code labels and
numbers inside diagrams). Numbers match the repo on 26 December 2026: claim 103's 900 / −400
payments (slide 3, from the edge-case ledger), the hand-worked triangle with link ratio 1.43
and the 2025 ultimate 473 (slides 7–8), and the text-to-SQL scores 4/6 and 2/6 (slide 9, from
the hand-written sample candidates, not a real model: don't present them as a model benchmark).

**Caption draft (not on a slide):** If you can read a moving average, you can read a window
function. It's the same idea for tables: a frame that slides along your rows and computes
something without throwing any rows away. This chapter uses window functions to answer the
biggest question an insurer has (how much is still to be paid?), then checks SQL written by an
LLM against SQL written by hand. Spoiler: the wrong queries looked perfect. Full chapter at the
link in bio.
