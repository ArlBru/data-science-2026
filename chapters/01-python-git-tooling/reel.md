# Reel script — Chapter 1: "The setup nobody posts about"

Format: 9:16, 70 seconds, seven 10-second blocks. Presenter: Arli Bru (character Reference
Element), narration in Arli's cloned voice. Taken from the lesson's opening ideas
(README sections 1 and 2).

| Block | Time | Narration | On screen |
| --- | --- | --- | --- |
| 1 | 0–10 s | "Every data scientist I admire has the same secret weapon. It isn't a model. It's a boring setup they never have to think about." | Arli at a desk, then a slow push-in on a single clean terminal. Text: **The secret weapon isn't a model.** |
| 2 | 10–20 s | "In 2026, that setup starts with one tool: uv. It installs Python, builds your environment and pins every package. One tool, where we used to need five." | Five small grey boxes slide into one bold box labelled `uv`. Text: **5 tools → 1** |
| 3 | 20–30 s | "Two files matter. pyproject dot toml says what you want. uv dot lock says exactly what you got. Commit both, and 'works on my machine' becomes 'works on every machine'." | Split screen: `httpx>=0.28` (intent) vs `httpx==0.29.0` (fact). Text: **intent vs fact** |
| 4 | 30–40 s | "Then ruff: lint and format in one go, so the style argument is over before it starts. And a Git hook runs it before every single commit." | Flow: `git commit` → `ruff check` → `ruff format` → ✓. Arli blows a referee's whistle. |
| 5 | 40–50 s | "When your code calls an API, be polite. Set a timeout. Retry only what might be temporary, and wait longer each time: half a second, one, two." | Timeline with growing gaps, then the equation in the (rl) bracket: $w_k = 0.5 \cdot 2^k$ s |
| 6 | 50–60 s | "Then we point it at a real question. An insurer can lose money on every policy and still profit, because it invests the premiums before paying claims. Live Treasury rates tell you by how much." | Two gears: "underwriting −2%" and "float +5.2%" driving "+3.2%". Then the equation in the (rl) bracket: $m = (1 - CR) + f \cdot y$ |
| 7 | 60–70 s | "Last thing. If an AI agent wrote the code, you're the reviewer. Read the tests first. What's the one tool you'd never give up? Tell me below." | Arli with a magnifying glass over a diff, then to camera. End card: **@arliworld** · Chapter 1 link in bio |

**Checks before generation:** the equations in blocks 5 and 6 must read exactly
$w_k = 0.5 \cdot 2^k$ s and $m = (1 - CR) + f \cdot y$ (as in the lesson). "httpx==0.29.0"
matches `uv.lock`; the −2% / +5.2% / +3.2% figures are the `floatcheck --demo` book, built on a
synthetic yield, so don't call it today's market rate.
