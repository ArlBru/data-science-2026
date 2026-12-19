# Carousel brief — Chapter 1: "A 2026 setup in one screen"

Format: 10 slides, 4:5 portrait, 2k. Style: the locked identity from the Visual Identity
Bible (direction still to be chosen in the Identity Sprint, so the directions below are
style-neutral). Motif on every slide: Arli Bru (hero on slide 1, small cameo elsewhere),
and the (rl) bracket device framing the two equations (slides 6 and 7).

**Flag for exact notation:** slides 6 and 7. Both equations must match the lesson
character for character (README section 3). If the model garbles them, use a typeset overlay.

| # | On-slide text | Words | Visual direction |
| --- | --- | --- | --- |
| 1 | **Your whole 2026 Python setup, one screen.** | 7 | Hook. Arli, delighted, holds up a single glowing terminal window like a trophy. Behind her, a teetering pile of old tool boxes (unlabelled, generic) fades into the background. Biggest visual of the set. |
| 2 | **uv: Python, environments and packages. One tool.** | 7 | Diagram hero: five small grey boxes (labelled "python install", "venv", "pip", "lock", "run tools") funnel into one bold box labelled `uv`. Arli cameo in the corner, giving a thumbs up. |
| 3 | **pyproject.toml is intent. uv.lock is fact.** | 7 | Two documents side by side. Left: `httpx>=0.28` (a wish, handwritten). Right: `httpx==0.29.0` + a column of pinned versions and hash marks (a receipt, typed). An arrow between them labelled `uv lock`. |
| 4 | **ruff: lint and format, settled before the argument starts.** | 9 | A referee's whistle (or a gavel) over two crossed code snippets, one messy and one tidy. Small badges: "lint", "format", "notebooks too". |
| 5 | **Hooks run your checks before every commit.** | 7 | Flow diagram, left to right: `git commit` → `ruff check` → `ruff format` → `uv lock --check` → ✓ commit. A red ✗ branch drops off under `ruff check` back to "fix it". |
| 6 | **Every API call: timeout, retry, back off.** | 7 | Equation hero inside the (rl) bracket: $w_k = 0.5 \cdot 2^k$ s, $k = 0, 1, 2$. Underneath, a timeline with three growing gaps labelled 0.5 s, 1 s, 2 s between four attempt dots (last one green). |
| 7 | **Trend = least-squares slope, not last minus first.** | 8 | Equation hero inside the (rl) bracket: $b = \dfrac{\sum_i (t_i - \bar t)(y_i - \bar y)}{\sum_i (t_i - \bar t)^2}$. Behind it, a scatter of river-level dots with a fitted falling line; a dashed line joining only the first and last dots points the wrong way. |
| 8 | **Tests swap the network for a fake transport.** | 8 | Diagram: the code box plugs into a socket. One plug goes to a cloud ("real API"), the other to a small box labelled "MockTransport". A switch is flipped to the mock. A green "30 passed" badge. |
| 9 | **An agent wrote it? You review it. Tests first.** | 9 | Arli with a magnifying glass over a diff. A three-line checklist beside her: "tests changed?", "errors swallowed?", "more than asked?". |
| 10 | **What's the one tool you'd never give up? @arliworld** | 9 | Arli faces the viewer, arms open, as an invitation. Question large, handle clear at the bottom. Motif present. |

Every slide from 2 to 9 has at most 12 words of on-slide text (counts above exclude code
labels inside diagrams). Numbers on slides 3, 6 and 8 match the repo on 19 December 2026:
httpx 0.29.0 in `uv.lock`, backoff 0.5 s / 1 s / 2 s, 30 tests.

**Caption draft (not on a slide):** The most underrated skill in data science is a setup you
never think about. Here is mine for 2026: uv, ruff, Git hooks, polite API calls, and tests
that never touch the network. Full chapter, with a project you can run, at the link in bio.
