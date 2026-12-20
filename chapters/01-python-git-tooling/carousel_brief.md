# Carousel brief — Chapter 1: "A 2026 setup in one screen"

Format: 10 slides, 4:5 portrait, 2k. Style: the locked identity from the Visual Identity
Bible (direction still to be chosen in the Identity Sprint, so the directions below are
style-neutral). Motif on every slide: Arli Bru (hero on slide 1, small cameo elsewhere),
and the (rl) bracket device framing the three equations (slides 6, 7 and 8).

**Flag for exact notation:** slides 6, 7 and 8. Every equation must match the lesson
character for character (README section 3). If the model garbles them, use a typeset overlay.

| # | On-slide text | Words | Visual direction |
| --- | --- | --- | --- |
| 1 | **Your whole 2026 Python setup, one screen.** | 7 | Hook. Arli, delighted, holds up a single glowing terminal window like a trophy. Behind her, a teetering pile of old tool boxes (unlabelled, generic) fades into the background. Biggest visual of the set. |
| 2 | **uv: Python, environments and packages. One tool.** | 7 | Diagram hero: five small grey boxes (labelled "python install", "venv", "pip", "lock", "run tools") funnel into one bold box labelled `uv`. Arli cameo in the corner, giving a thumbs up. |
| 3 | **pyproject.toml is intent. uv.lock is fact.** | 7 | Two documents side by side. Left: `httpx>=0.28` (a wish, handwritten). Right: `httpx==0.29.0` + a column of pinned versions and hash marks (a receipt, typed). An arrow between them labelled `uv lock`. |
| 4 | **ruff: lint and format, settled before the argument starts.** | 9 | A referee's whistle (or a gavel) over two crossed code snippets, one messy and one tidy. Small badges: "lint", "format", "notebooks too". |
| 5 | **Hooks run your checks before every commit.** | 7 | Flow diagram, left to right: `git commit` → `ruff check` → `ruff format` → `uv lock --check` → ✓ commit. A red ✗ branch drops off under `ruff check` back to "fix it". |
| 6 | **Every API call: timeout, retry, back off.** | 7 | Equation hero inside the (rl) bracket: $w_k = 0.5 \cdot 2^k$ s, $k = 0, 1, 2$. Underneath, a timeline with three growing gaps labelled 0.5 s, 1 s, 2 s between four attempt dots (last one green). |
| 7 | **Lose money on every policy. Still profit.** | 7 | Equation hero inside the (rl) bracket: $m = (1 - CR) + f \cdot y$. Two engines drawn as gears: a small red one labelled "underwriting −2%" and a bigger teal one labelled "float +5.2%", driving a shaft labelled "+3.2%". |
| 8 | **The float sets your break-even combined ratio.** | 7 | Equation hero inside the (rl) bracket: $CR^{*} = 1 + f \cdot y$. A gauge from 90% to 115%: a needle at 102% sits in a green zone that now reaches 105.2%. Small labels: "short tail: small f", "long tail: big f". |
| 9 | **An agent wrote it? You review it. Tests first.** | 9 | Arli with a magnifying glass over a diff. A three-line checklist beside her: "tests changed?", "errors swallowed?", "more than asked?". |
| 10 | **What's the one tool you'd never give up? @arliworld** | 9 | Arli faces the viewer, arms open, as an invitation. Question large, handle clear at the bottom. Motif present. |

Every slide from 2 to 9 has at most 12 words of on-slide text (counts above exclude code
labels and numbers inside diagrams). Numbers match the repo on 20 December 2026: httpx 0.29.0
in `uv.lock` (slide 3), backoff 0.5 s / 1 s / 2 s (slide 6), and the `floatcheck --demo` book
(slides 7–8: CR 102 %, float 1.5×, synthetic yield 3.47 %, so +5.2 %, +3.2 % and a 105.2 %
break-even). The yield is synthetic demo data: don't present it as a market rate.

**Caption draft (not on a slide):** The most underrated skill in data science is a setup you
never think about. Here is mine for 2026: uv, ruff, Git hooks, polite API calls, and tests
that never touch the network. Then we use it to answer an insurance question: how can a
business lose money on every policy and still make a profit? Full chapter at the link in bio.
