"""Create or refresh each chapter's README from site/course.json.

The course plan lives in one file (site/course.json) so the site and the chapter folders
never disagree. Run after editing the plan:  uv run python scripts/build_readmes.py
Only the block between the PLAN markers is rewritten; anything written below it is kept.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- PLAN:START -->", "<!-- PLAN:END -->"


def plan_block(ch: dict) -> str:
    return f"""{START}
# Chapter {ch["n"]} — {ch["title"]}

**Status:** {ch.get("status", "planned")}

| | |
| --- | --- |
| Still holds | {ch["holds"]} |
| New by 2026 | {ch["new"]} |
| Project | {ch["project"]} |
| A(rl)I-math content | {ch["content"]} |
| Interview prep | {ch["interview"]} |
{END}"""


def main() -> None:
    course = json.loads((ROOT / "site" / "course.json").read_text())
    for ch in course["chapters"]:
        folder = ROOT / "chapters" / f"{ch['n']:02d}-{ch['slug']}"
        folder.mkdir(parents=True, exist_ok=True)
        readme = folder / "README.md"
        block = plan_block(ch)
        if readme.exists() and START in readme.read_text():
            text = readme.read_text()
            head, rest = text.split(START, 1)
            _, tail = rest.split(END, 1)
            readme.write_text(head + block + tail)
        else:
            readme.write_text(block + "\n")
    print(f"refreshed {len(course['chapters'])} chapter READMEs")


if __name__ == "__main__":
    main()
