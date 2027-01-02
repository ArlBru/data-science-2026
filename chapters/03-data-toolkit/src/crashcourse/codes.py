"""The published format of the DfT road safety open data (collisions file), the part we use.

The Department for Transport publishes every police-reported road collision in Great Britain
as CSV, under the Open Government Licence v3.0. Categories are stored as integer codes,
explained in the DfT's data guide; -1 means "data missing or out of range".

This module is the single place that knows those codes. The synthetic generator writes them,
and all three cleaning engines read them from here, so the engines can't disagree about what
code 4 means.
"""

from __future__ import annotations

MISSING = -1

# The raw columns the project reads, in the order the synthetic file writes them.
# The real file has about 40 columns; every engine selects just these.
RAW_COLUMNS = [
    "collision_index",
    "collision_year",
    "longitude",
    "latitude",
    "police_force",
    "collision_severity",
    "number_of_vehicles",
    "number_of_casualties",
    "date",
    "day_of_week",
    "time",
    "speed_limit",
    "light_conditions",
    "weather_conditions",
    "road_surface_conditions",
    "urban_or_rural_area",
]

# Columns with one of these names are read as the severity column. The 2024 specification
# renamed it in some releases; the aliases let the same code read either file.
SEVERITY_ALIASES = ("collision_severity", "legacy_collision_severity", "accident_severity")

SEVERITY = {1: "fatal", 2: "serious", 3: "slight"}
DAY_OF_WEEK = {
    1: "Sunday",
    2: "Monday",
    3: "Tuesday",
    4: "Wednesday",
    5: "Thursday",
    6: "Friday",
    7: "Saturday",
}
LIGHT = {
    1: "daylight",
    4: "dark, lights lit",
    5: "dark, lights unlit",
    6: "dark, no lighting",
    7: "dark, lighting unknown",
}
WEATHER = {
    1: "fine",
    2: "raining",
    3: "snowing",
    4: "fine, high winds",
    5: "raining, high winds",
    6: "snowing, high winds",
    7: "fog or mist",
    8: "other",
    9: "unknown",
}
SURFACE = {
    1: "dry",
    2: "wet or damp",
    3: "snow",
    4: "frost or ice",
    5: "flood over 3cm",
    6: "oil or diesel",
    7: "mud",
    9: "unknown",
}
AREA = {1: "urban", 2: "rural", 3: "unallocated"}
SPEED_LIMITS = (20, 30, 40, 50, 60, 70)

# The tidy table every engine must produce, column by column, in this order.
CLEAN_COLUMNS = [
    "collision_index",
    "date",
    "month",
    "weekday",
    "hour",
    "severity",
    "ksi",
    "speed_limit",
    "area",
    "light",
    "dark",
    "weather",
    "surface",
    "vehicles",
    "casualties",
    "longitude",
    "latitude",
]

# Codes that mean "we don't know", on top of MISSING. They become nulls in the clean table.
UNKNOWN = {"weather_conditions": 9, "road_surface_conditions": 9, "urban_or_rural_area": 3}


def severity_column(header: list[str]) -> str:
    """Return the name this file uses for collision severity."""
    for name in SEVERITY_ALIASES:
        if name in header:
            return name
    raise KeyError(f"no severity column: expected one of {SEVERITY_ALIASES}")


def read_header(path) -> list[str]:
    """The column names of a CSV file, without reading the rest of it."""
    with open(path, encoding="utf-8-sig") as f:
        return [c.strip().strip('"') for c in f.readline().rstrip("\r\n").split(",")]


def known(codes: dict[int, str], column: str) -> dict[int, str]:
    """The code-to-label map for a column, without the codes that mean "unknown"."""
    unknown = UNKNOWN.get(column)
    return {k: v for k, v in codes.items() if k != unknown}


LOOKUPS = {
    "light_conditions": LIGHT,
    "weather_conditions": known(WEATHER, "weather_conditions"),
    "road_surface_conditions": known(SURFACE, "road_surface_conditions"),
    "urban_or_rural_area": known(AREA, "urban_or_rural_area"),
}

CLEANING_RULES = """\
1. Read only the columns in RAW_COLUMNS; the severity column may be called by an alias.
2. Repeated rows are exact copies: keep one row per collision_index.
3. date: parse the dd/mm/yyyy text. month: the first day of that month.
   weekday: the label of the day_of_week code (1 = Sunday).
4. hour: the HH of the HH:MM time; null when the time is missing.
5. severity: fatal / serious / slight. ksi ("killed or seriously injured"): fatal or serious.
6. speed_limit: null unless it is one of 20, 30, 40, 50, 60, 70.
7. area: urban or rural; -1 and 3 (unallocated) become null.
8. light: its label, null for -1. dark: true for any darkness code (4 to 7).
9. weather, surface: their labels; -1 and 9 (unknown) become null.
10. vehicles, casualties: integers. longitude, latitude: floats, null when missing.
11. Rows sorted by collision_index; columns in the order of CLEAN_COLUMNS.
"""
