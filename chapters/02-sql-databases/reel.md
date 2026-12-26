# Reel script — Chapter 2: "SQL you didn't write"

Format: 9:16, 80 seconds, eight 10-second blocks. Presenter: Arli Bru (character Reference
Element), narration in Arli's cloned voice. Taken from the lesson's opening ideas (the opening
quote, README section 1 on window functions, section 3 on the fee engine and the text-to-SQL
check).

| Block | Time | Narration | On screen |
| --- | --- | --- | --- |
| 1 | 0–10 s | "SQL is the oldest language in your toolkit, and it'll outlive most of the others. In 2026 a model can write it in a second. It can also be wrong in a second." | Arli at a desk; a chat bubble types out a query instantly, then a small red ✗ blinks beside it. Text: **Fast. Fluent. Wrong?** |
| 2 | 10–20 s | "So let's start with the idea that makes SQL powerful: the window function. It's a moving average for tables." | A glowing frame slides along a table of rows. Text: **a moving average for tables** |
| 3 | 20–30 s | "GROUP BY squashes your rows into one. A window function does the maths and keeps every row, so an investor's running share count sits right next to each deal." | Five rows collapse into one (left), then five rows stay and gain a highlighted column (right). Then the equation in the (rl) bracket: $u_{j,m} = \sum_{k \le m} \Delta u_{j,k}$ |
| 4 | 30–40 s | "One trap. A top-up and a redemption in the same month, and the default frame adds them up together. Always give your ORDER BY a tie-breaker." | Two rows with the same month both showing 60,000, a red ✗; then 100,000 and 60,000, a green ✓. Text: **ORDER BY deal_month, flow_id** |
| 5 | 40–50 s | "Now a hedge fund. Two and twenty: no performance fee until you beat your old high. That old high, the high-water mark, is a running max." | A NAV line dips and recovers under a stepped line that only goes up. Equation in the (rl) bracket: $H_m = \max_{0 \le k \le m} N_k$ |
| 6 | 50–60 s | "Then the 2026 part. I wrote six queries with the mistakes LLMs typically make, and checked each against one written carefully by hand. On a big realistic database, four of six looked right." | Scoreboard: **4/6 ✓** in green. Arli raises an eyebrow. |
| 7 | 60–70 s | "Then I added a tiny database where every row is a trap: tied subscriptions, a share class nobody bought. Two more fell over. Final score: two out of six." | The scoreboard flips to **2/6**. Tiny icons drop in: two equal coins, an empty box. |
| 8 | 70–80 s | "The lesson: don't check whether the SQL looks right. Check the rows it returns. Is a high-water mark fair to every investor? Tell me below." | Arli to camera. End card: **Check the rows, not the syntax.** · **@arliworld** · Chapter 2 link in bio |

**Checks before generation:** the equations in blocks 3 and 5 must read exactly
$u_{j,m} = \sum_{k \le m} \Delta u_{j,k}$ and $H_m = \max_{0 \le k \le m} N_k$ (as in the
lesson). The 100,000 / 60,000 figures are the same-month example in README section 1 and
Exercise 2. The 4/6 and 2/6 scores come from the hand-written sample candidates, which imitate
typical LLM mistakes, and the narration says so. Don't present it as a benchmark of a real
model. The fund is synthetic: don't show or imply a real fund's name or returns.
