"""Seven messy web pages about road collisions, each with a hand-checked "gold" record.

Every page, place, road and event here is invented for this course. The pages are written
the way real ones are: cookie banners, navigation, related stories, dates in three styles,
numbers as words, and one update posted under the original story.

`SAMPLE_EXTRACTIONS` holds one extraction per page, **written by hand to imitate typical LLM
extraction mistakes**. It is not model output, so the check gives the same result every run.
`python -m crashcourse --live` asks a real model instead.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    id: str
    kind: str
    html: str
    gold: dict


_BANNER = """<aside class="cookies">We use cookies to improve your experience. Accept all |
Manage preferences</aside>"""

PAGES = [
    Page(
        id="courier",
        kind="local news article",
        html=f"""<html><head><title>Two cars collide on Fennick Road</title>
<script>window.dataLayer=[{{"page":"news/12","ads":3}}];</script></head><body>
{_BANNER}
<nav>Home | News | Sport | What's on | Jobs | Contact</nav>
<article><h1>Two cars collide on Fennick Road</h1>
<p class="byline">Brindlecombe Courier · Published 14 March 2025</p>
<p>One driver was taken to hospital with serious injuries after two cars collided on the
B4781 Fennick Road on Tuesday 11 March at about 17:40.</p>
<p>It was still light at the time. The road, which has a 30mph limit, was closed for three
hours while officers examined the scene.</p></article>
<aside><h3>Related stories</h3><p>Council votes on 20mph zones (5 comments)</p></aside>
<footer>© Brindlecombe Courier 2025</footer></body></html>""",
        gold={
            "date": "2025-03-11",
            "time": "17:40",
            "severity": "serious",
            "vehicles": 2,
            "casualties": 1,
            "speed_limit": 30,
            "road": "B4781",
            "dark": False,
        },
    ),
    Page(
        id="appeal",
        kind="police appeal",
        html=f"""<html><body>{_BANNER}
<nav>Report | Contact us | Appeals | Careers</nav>
<main><h1>Appeal: fatal motorcycle collision, Sallowmere bypass</h1>
<table><tr><td>Reference</td><td>SM-0419</td></tr>
<tr><td>Date of incident</td><td>04/03/2025</td></tr></table>
<p>We are appealing for witnesses after a motorcyclist died late on Tuesday evening.
At around 23:15 his motorcycle left the A3092 Sallowmere bypass on an unlit, 60mph stretch.
No other vehicle was involved. One person, the rider, died at the scene.</p>
<p>Anyone with dashcam footage should quote reference SM-0419.</p></main>
<footer>Sallowmere Constabulary (a fictional force)</footer></body></html>""",
        gold={
            "date": "2025-03-04",
            "time": "23:15",
            "severity": "fatal",
            "vehicles": 1,
            "casualties": 1,
            "speed_limit": 60,
            "road": "A3092",
            "dark": True,
        },
    ),
    Page(
        id="forum",
        kind="community forum thread",
        html="""<html><body><nav>Forum › Quarry End › Local news</nav>
<div class="post"><b>tractorwatch</b> · Sat 21 Jun 2025<p>Nasty one on Quarry End Lane
around 2.30pm on a bright afternoon. A car and a tractor. Three people were hurt, one
seriously. Air ambulance landed in the field.</p></div>
<div class="post"><b>localmum</b><p>Hope they're ok. That bend is awful.</p></div>
<div class="post"><b>tractorwatch</b><p>UPDATE: police have now confirmed that one of the
car's passengers has died in hospital. Thoughts with the family.</p></div>
<footer>Posting rules | Privacy</footer></body></html>""",
        gold={
            "date": "2025-06-21",
            "time": "14:30",
            "severity": "fatal",
            "vehicles": 2,
            "casualties": 3,
            "speed_limit": None,
            "road": "Quarry End Lane",
            "dark": False,
        },
    ),
    Page(
        id="bus",
        kind="transport operator notice",
        html=f"""<html><body>{_BANNER}
<main><h2>Service update: route 7 disruption</h2>
<p>On Tuesday 18 November 2025 at 08:05, in daylight during the morning rush hour, one of
our buses and a van collided on the B6120 Tathwick Road, where the limit is 40mph.</p>
<p>Four passengers on the bus had minor injuries and were treated at the scene.
Route 7 is diverted via Station Road until further notice.</p></main>
<footer>Tathwick Buses Ltd (fictional)</footer></body></html>""",
        gold={
            "date": "2025-11-18",
            "time": "08:05",
            "severity": "slight",
            "vehicles": 2,
            "casualties": 4,
            "speed_limit": 40,
            "road": "B6120",
            "dark": False,
        },
    ),
    Page(
        id="wall",
        kind="local news article",
        html="""<html><body><nav>News | Weather | Traffic</nav>
<article><h1>Car hits wall in Mill Street</h1><p>Saturday 27 September 2025</p>
<p>A 19-year-old driver and her passenger were injured when their car hit a wall in
Mill Street, a 20mph zone, at 01:50. The street lamps were on.</p>
<p>Two people were taken to hospital; the passenger has serious injuries.</p></article>
</body></html>""",
        gold={
            "date": "2025-09-27",
            "time": "01:50",
            "severity": "serious",
            "vehicles": 1,
            "casualties": 2,
            "speed_limit": 20,
            "road": "Mill Street",
            "dark": True,
        },
    ),
    Page(
        id="lorry",
        kind="traffic bulletin",
        html=f"""<html><body>{_BANNER}
<main><h1>Traffic: A4790 reopens after lorry collision</h1>
<p>Saturday 6 December 2025. A lorry and a car collided on the A4790 dual carriageway
(70mph) at 09:10. Emergency services attended and nobody was seriously hurt.</p>
<p>The eastbound carriageway reopened at 11:40.</p></main></body></html>""",
        gold={
            "date": "2025-12-06",
            "time": "09:10",
            "severity": "slight",
            "vehicles": 2,
            "casualties": None,
            "speed_limit": 70,
            "road": "A4790",
            "dark": False,
        },
    ),
    Page(
        id="log",
        kind="incident log (text pulled from a PDF)",
        html="""<html><body><pre>
INCIDENT LOG        Page 1 of 1        Nettle Lane depot
Date      Fri 31/01/2025      Time   16:20
Road      Nettle Lane         Limit  30
Vehicles  3                   Casualties  1
Severity  Slight              Light  Daylight
Notes     Three-car shunt at the depot gate. Driver of the middle car: whiplash.
</pre></body></html>""",
        gold={
            "date": "2025-01-31",
            "time": "16:20",
            "severity": "slight",
            "vehicles": 3,
            "casualties": 1,
            "speed_limit": 30,
            "road": "Nettle Lane",
            "dark": False,
        },
    ),
]

# Hand-written to imitate typical LLM mistakes (see the module docstring). As JSON text,
# because that is what a model returns: nothing is trusted until it has been parsed.
SAMPLE_EXTRACTIONS = {
    # right
    "courier": '{"date": "2025-03-11", "time": "17:40", "severity": "serious", "vehicles": 2, '
    '"casualties": 1, "speed_limit": 30, "road": "B4781", "dark": false}',
    # 04/03/2025 read the American way: 3 April. Valid JSON, valid schema, wrong.
    "appeal": '{"date": "2025-04-03", "time": "23:15", "severity": "fatal", "vehicles": 1, '
    '"casualties": 1, "speed_limit": 60, "road": "A3092", "dark": true}',
    # missed the update further down the thread: still "serious"
    "forum": '{"date": "2025-06-21", "time": "14:30", "severity": "serious", "vehicles": 2, '
    '"casualties": 3, "speed_limit": null, "road": "Quarry End Lane", "dark": false}',
    # copied the text instead of the number
    "bus": '{"date": "2025-11-18", "time": "08:05", "severity": "slight", "vehicles": 2, '
    '"casualties": 4, "speed_limit": "40mph", "road": "B6120", "dark": false}',
    # helpful, and not asked for: an extra field (and personal data we never wanted)
    "wall": '{"date": "2025-09-27", "time": "01:50", "severity": "serious", "vehicles": 1, '
    '"casualties": 2, "speed_limit": 20, "road": "Mill Street", "dark": true, "driver_age": 19}',
    # the page never says how many people were hurt; the extraction fills the gap anyway
    "lorry": '{"date": "2025-12-06", "time": "09:10", "severity": "slight", "vehicles": 2, '
    '"casualties": 2, "speed_limit": 70, "road": "A4790", "dark": false}',
    # right, from a table that was a PDF
    "log": '{"date": "2025-01-31", "time": "16:20", "severity": "slight", "vehicles": 3, '
    '"casualties": 1, "speed_limit": 30, "road": "Nettle Lane", "dark": false}',
}
