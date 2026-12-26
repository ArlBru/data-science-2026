# Reel script — Chapter 2: "SQL you didn't write"

Format: 9:16, 80 seconds, eight 10-second blocks. Presenter: Arli Bru (character Reference
Element), narration in Arli's cloned voice. Taken from the lesson's opening ideas (the opening
quote, README section 1 on window functions, and section 2 on text-to-SQL).

| Block | Time | Narration | On screen |
| --- | --- | --- | --- |
| 1 | 0–10 s | "SQL is the oldest language in your toolkit, and it'll outlive most of the others. In 2026 a model can write it in a second. It can also be wrong in a second." | Arli at a desk; a chat bubble types out a query instantly, then a small red ✗ blinks beside it. Text: **Fast. Fluent. Wrong?** |
| 2 | 10–20 s | "So let's start with the idea that makes SQL powerful: the window function. It's a moving average for tables." | A glowing frame slides along a table of rows. Text: **a moving average for tables** |
| 3 | 20–30 s | "GROUP BY squashes your rows into one. A window function does the maths and keeps every row, so the running total sits right next to the payment that made it." | Five rows collapse into one (left), then five rows stay and gain a highlighted column (right). Then the equation in the (rl) bracket: $P_{c,j} = \sum_{m \le j} a_{c,m}$ |
| 4 | 30–40 s | "One trap. Two payments on the same day, and the default frame adds them up together. Always give your ORDER BY a tie-breaker." | Two rows with the same date both showing 200, a red ✗; then 120 and 200, a green ✓. Text: **ORDER BY paid_date, payment_id** |
| 5 | 40–50 s | "Window functions also run the biggest question an insurer has: of the claims that already happened, how much is still to pay? That's the chain ladder." | A staircase triangle of numbers fills in, column by column. Equation in the (rl) bracket: $\hat f_k = \frac{\sum_i C_{i,k+1}}{\sum_i C_{i,k}}$ |
| 6 | 50–60 s | "Now the 2026 part. I wrote six queries with the mistakes LLMs typically make, and checked each against one written carefully by hand. On a big realistic database, four of six looked right." | Scoreboard: **4/6 ✓** in green. Arli raises an eyebrow. |
| 7 | 60–70 s | "Then I added a tiny database where every row is a trap: ties, a line with no claims, a refund. Two more fell over. Final score: two out of six." | The scoreboard flips to **2/6**. Tiny icons drop in: a tie, an empty box, a minus sign. |
| 8 | 70–80 s | "The lesson: don't check whether the SQL looks right. Check the rows it returns. Which SQL mistake has bitten you hardest? Tell me below." | Arli to camera. End card: **Check the rows, not the syntax.** · **@arliworld** · Chapter 2 link in bio |

**Checks before generation:** the equations in blocks 3 and 5 must read exactly
$P_{c,j} = \sum_{m \le j} a_{c,m}$ and $\hat f_k = \frac{\sum_i C_{i,k+1}}{\sum_i C_{i,k}}$ (as in
the lesson). The 120 / 200 figures are claim 105 in the edge-case ledger. The 4/6 and 2/6
scores come from the hand-written sample candidates, which imitate typical LLM mistakes, and
the narration says so. Don't present it as a benchmark of a real model.
