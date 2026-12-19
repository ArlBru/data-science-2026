# Data Science & AI 2026

An original course from **A(rl)I-math**: 14 chapters and a capstone, from Python and SQL to LLMs, agents and evals. The mathematics is kept; the tools and the practice are brought up to date for 2026.

**Site:** https://arlbru.github.io/data-science-2026/

This is a living course. It changes whenever there is something better to teach, and every change lands here first.

## The course

| Part | Chapters |
| --- | --- |
| A · Foundations | 1 Python, Git and tooling · 2 SQL and database design · 3 Data toolkit · 4 Probability and statistics |
| B · Decision science and classic ML | 5 Decision science · 6 Core machine learning · 7 ML pipelines · 8 Unsupervised learning |
| C · Sequences, text and deep learning | 9 Time series · 10 Classic NLP · 11 Deep learning foundations · 12 Vision and sequence models · 13 From embeddings to LLMs |
| D · Production and capstone | 14 MLOps to LLMOps · 15 Capstone: claims triage |

Every chapter gives you four things:

1. **A lesson** on what has stayed true, what is new by 2026, and why it matters.
2. **An original project** that runs on the 2026 stack, with tests.
3. **Content** for the A(rl)I-math carousels and Reels (@arliworld).
4. **Interview prep**: the questions the chapter prepares you for.

## Get started

You need [uv](https://docs.astral.sh/uv/). It installs the right Python for you.

```bash
git clone https://github.com/ArlBru/data-science-2026.git
cd data-science-2026
uv sync            # creates .venv with Python and every dependency, pinned by uv.lock
uv run pytest      # checks your setup: every test should pass
uvx prek install   # optional: Git hooks run ruff and check uv.lock before each commit
```

## Repo layout

```
chapters/NN-name/   one folder per chapter: README, lesson, notebook, src, tests, content briefs
src/ds26/           helpers every chapter shares (paths, loading data into pandas, Polars or DuckDB)
site/               the course website (index.html reads site/course.json)
scripts/            maintenance scripts, e.g. refreshing chapter READMEs from the plan
tests/              tests for the shared helpers
```

`site/course.json` is the single source of the course plan. After editing it, run
`uv run python scripts/build_readmes.py` to refresh the chapter READMEs.

## Stack

Python 3.12+ (3.14 recommended) · uv · ruff · pandas 3 · Polars · DuckDB · scikit-learn · PyTorch / Keras 3 · MLflow 3 · FastAPI
