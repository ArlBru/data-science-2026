"""floodwatch: a small CLI that reads river levels from the Environment Agency's open API.

Chapter 1 project of Data Science & AI 2026 (A(rl)I-math). The live API is
https://environment.data.gov.uk/flood-monitoring (Open Government Licence v3.0).
"""

from floodwatch.client import FloodAPIError, FloodClient
from floodwatch.models import Reading, Station, parse_readings, parse_station
from floodwatch.summary import LevelSummary, least_squares_slope, summarise

__all__ = [
    "FloodAPIError",
    "FloodClient",
    "LevelSummary",
    "Reading",
    "Station",
    "least_squares_slope",
    "parse_readings",
    "parse_station",
    "summarise",
]
