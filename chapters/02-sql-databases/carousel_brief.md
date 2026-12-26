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
| 3 | **Shares held? Just a running sum of deals.** | 8 | Equation hero inside the (rl) bracket: $u_{j,m} = \sum_{k \le m} \Delta u_{j,k}$. Below it, a three-row mini table for one investor: deals +10,000, 0, +2,000 shares and a running column 10,000, 10,000, 12,000, with a growing bracket on the left showing the frame. |
| 4 | **Average the last three months. Slide. Repeat.** | 7 | Equation hero inside the (rl) bracket: $\bar F_m = \tfrac{1}{3}\,(F_{m-2} + F_{m-1} + F_m)$. Below, a row of monthly net-flow bars (some up, some down) with a three-bar window frame shown in two positions (faded, then solid), an arrow between them. |
| 5 | **Missing months break the window. Build a calendar first.** | 9 | A row of month tiles Jan–Jun with "Apr" missing (a gap, cracked). Below it, the fixed row with "Apr" restored as a grey tile showing 0. Small label: `LEFT JOIN` onto every month. |
| 6 | **Same tie, three answers.** | 4 | Three columns of three cells, headed `row_number()`, `rank()`, `dense_rank()`. Amounts 1,000,000 · 1,000,000 · 250,000 on the left; results 1 2 3 · 1 1 3 · 1 1 2. The tied rows glow. |
| 7 | **The high-water mark is a running max.** | 7 | Equation hero inside the (rl) bracket: $H_m = \max_{0 \le k \le m} N_k$. Behind it, a NAV line that rises, dips and recovers, with a second line drawn as steps that only ever goes up (the high-water mark). The dip is shaded "under water". |
| 8 | **No performance fee until you beat your old high.** | 9 | Equation hero inside the (rl) bracket: $\Phi_m = p \cdot \max(0,\, P_m - H_{m-1})$. Three bars: 107.92 → 97.02 → 110.76, a dashed line at 107.92, and only the thin slice of the last bar above the line coloured as "fee". |
| 9 | **An LLM wrote the SQL? Check the rows.** | 8 | Arli with a magnifying glass over two result tables side by side, one with a red ✗ on a missing row. A small scoreboard: "big data only: 4/6 pass" vs "plus edge cases: 2/6 pass". |
| 10 | **Is a high-water mark fair to every investor? @arliworld** | 9 | Arli faces the viewer, arms open, as an invitation. Question large, handle clear at the bottom. Small faded icons around her: a wave line, a step line, a coin. Motif present. |

Every slide from 2 to 9 has at most 12 words of on-slide text (counts exclude code labels and
numbers inside diagrams). Numbers match the repo on 26 December 2026: the tied 1,000,000
subscriptions and the 250,000 top-up (slide 6, class A in the edge-case ledger), the worked
fee example 107.92 → 97.02 → 110.76 with the high-water mark at 107.92 (slide 8), and the
text-to-SQL scores 4/6 and 2/6 (slide 9, from the hand-written sample candidates, not a real
model: don't present them as a model benchmark). The share counts on slide 3 are illustrative.
The fund is synthetic: no real fund, manager or track record is shown.

**Caption draft (not on a slide):** "2 and 20" sounds simple: 2 % a year, plus 20 % of the
gains. The catch is "the gains". Fall 10 % and climb back, and a hedge fund earns no
performance fee until you're above your old high. That rule is a running max, and running
maxes, running totals and moving averages are all window functions. This chapter builds a fund's
fee engine in SQL, then checks SQL written by an LLM against SQL written by hand. Spoiler: the
wrong queries looked perfect. Full chapter at the link in bio.
