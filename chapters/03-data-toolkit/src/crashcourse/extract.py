"""Structure out of messy pages, checked three ways: schema, grounding, gold.

1. **Schema check.** Parse the model's JSON into a strict Pydantic model. Wrong types, values
   outside the allowed set and fields nobody asked for are rejected.
2. **Grounding check.** Every value that should be *on the page* must be on the page: the
   time, the road, the number of casualties, the speed limit, and the weekday of the date.
   No labels needed, so it runs on every page in production.
3. **Gold check.** On a sample of pages a person has read, compare field by field. Slow and
   expensive, and the only check that catches a value that is valid, grounded and wrong.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from crashcourse.pages import Page


class CollisionReport(BaseModel):
    """What we want from a page. Anything the page doesn't say is null, never a guess."""

    model_config = ConfigDict(extra="forbid", strict=True)

    date: dt.date = Field(description="Date of the collision (not of publication), YYYY-MM-DD")
    time: str | None = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="24-hour HH:MM")
    severity: Literal["fatal", "serious", "slight"] = Field(
        description="Worst injury, including deaths reported later"
    )
    vehicles: int = Field(ge=1, le=50)
    casualties: int | None = Field(ge=1, le=100, description="People injured or killed")
    speed_limit: Literal[20, 30, 40, 50, 60, 70] | None
    road: str | None = Field(description="Road number (A3092) if given, else the road name")
    dark: bool | None = Field(description="True if it was dark, None if the page doesn't say")


FIELDS = list(CollisionReport.model_fields)

# ---------------------------------------------------------------- page text


class _TextOnly(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "aside", "head"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._depth:
            self._depth -= 1
        elif tag in {"td", "th"}:
            self.parts.append(" ")  # table cells: "Date of incident 04/03/2025", not glued
        elif tag in {"tr", "p", "h1", "h2", "h3", "div", "li"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._depth:
            self.parts.append(data)


def visible_text(html: str) -> str:
    """The text a reader would read: no scripts, navigation, banners, sidebars or footers."""
    parser = _TextOnly()
    parser.feed(html)
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------- 1. schema


def extract_json(text: str) -> str:
    """The JSON object in a model's answer, with or without a ```json fence around it."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("no JSON object in the answer")
    return text[start : end + 1]


def schema_check(raw: str) -> tuple[CollisionReport | None, list[str]]:
    """Parse and validate. Returns the record, or None and one message per problem."""
    try:
        return CollisionReport.model_validate_json(raw), []
    except ValidationError as err:
        return None, [
            f"{'.'.join(str(p) for p in e['loc']) or '(record)'}: {e['msg']}" for e in err.errors()
        ]


# ---------------------------------------------------------------- 2. grounding

NUMBER_WORDS = {
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _says_number(text: str, n: int) -> bool:
    # digits standing alone or glued to a unit ("30mph"), but not part of a time or a date
    digits = rf"(?<![\d:/.]){n}(?!\d|[:/.]\d)"
    pattern = digits + (rf"|\b{NUMBER_WORDS[n]}\b" if n in NUMBER_WORDS else "")
    return re.search(pattern, text, re.IGNORECASE) is not None


def _time_forms(hhmm: str) -> list[str]:
    h, m = (int(x) for x in hhmm.split(":"))
    h12 = h % 12 or 12
    suffix = "am" if h < 12 else "pm"
    return [hhmm, f"{h12}.{m:02d}{suffix}", f"{h12}:{m:02d}{suffix}", f"{h12}.{m:02d} {suffix}"]


def _weekdays_named(text: str) -> set[str]:
    found = set()
    for day in WEEKDAYS:
        if re.search(rf"\b({day}|{day[:3]})\b", text):
            found.add(day)
    return found


def grounding_problems(record: CollisionReport, text: str) -> list[str]:
    """Values the record claims that the page text doesn't support."""
    problems = []
    named = _weekdays_named(text)
    weekday = WEEKDAYS[record.date.weekday()]
    if named and weekday not in named:
        problems.append(
            f"date: {record.date} is a {weekday}, the page says {', '.join(sorted(named))}"
        )
    if record.time and not any(form in text for form in _time_forms(record.time)):
        problems.append(f"time: {record.time} is not on the page")
    if record.road and record.road.lower() not in text.lower():
        problems.append(f"road: {record.road!r} is not on the page")
    if record.casualties is not None and not _says_number(text, record.casualties):
        problems.append(f"casualties: {record.casualties} is not on the page")
    if record.speed_limit is not None and not _says_number(text, record.speed_limit):
        problems.append(f"speed_limit: {record.speed_limit} is not on the page")
    return problems


# ---------------------------------------------------------------- 3. gold


def gold_mismatches(record: CollisionReport, gold: dict) -> list[str]:
    """Fields where the record and a person's reading of the page disagree."""
    got = record.model_dump(mode="json")
    return [f"{k}: got {got[k]!r}, expected {gold[k]!r}" for k in FIELDS if got[k] != gold[k]]


# ---------------------------------------------------------------- the report


@dataclass
class PageVerdict:
    page_id: str
    caught_by: str  # "schema", "grounding", "gold only" or "" when correct
    problems: list[str] = field(default_factory=list)

    @property
    def correct(self) -> bool:
        return self.caught_by == ""


@dataclass
class ExtractionReport:
    verdicts: list[PageVerdict]

    @property
    def correct(self) -> int:
        return sum(v.correct for v in self.verdicts)

    def caught(self, stage: str) -> int:
        return sum(v.caught_by == stage for v in self.verdicts)

    def __str__(self) -> str:
        n = len(self.verdicts)
        lines = [
            f"{self.correct}/{n} extractions are right. Of the {n - self.correct} wrong ones:",
            f"  caught by the schema    : {self.caught('schema')}",
            f"  caught by grounding     : {self.caught('grounding')}",
            f"  caught only by gold     : {self.caught('gold only')}",
        ]
        for v in self.verdicts:
            status = "OK  " if v.correct else "FAIL"
            first = v.problems[0] if v.problems else ""
            lines.append(f"  {status} {v.page_id:8} {v.caught_by or 'correct':10} {first}")
        return "\n".join(lines)


def check_page(page: Page, raw_answer: str) -> PageVerdict:
    """Run the three checks in order; the verdict names the first one that objects."""
    try:
        raw = extract_json(raw_answer)
        json.loads(raw)
    except ValueError as err:
        return PageVerdict(page.id, "schema", [f"not JSON: {err}"])
    record, errors = schema_check(raw)
    if record is None:
        return PageVerdict(page.id, "schema", errors)
    problems = grounding_problems(record, visible_text(page.html))
    if problems:
        return PageVerdict(page.id, "grounding", problems)
    wrong = gold_mismatches(record, page.gold)
    return PageVerdict(page.id, "gold only" if wrong else "", wrong)


def run_extraction_check(pages: list[Page], answers: dict[str, str]) -> ExtractionReport:
    return ExtractionReport([check_page(p, answers[p.id]) for p in pages])
