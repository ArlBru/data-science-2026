"""crashcourse: one year of GB road collisions, three engines, and structure out of messy pages.

The chapter 3 project. Clean the DfT road safety open data (or a synthetic year in the same
format) in pandas 3, Polars and DuckDB, check the three agree, time them; measure distances
with NumPy broadcasting; reshape wide tables to tidy ones; and check records an LLM extracted
from messy web pages with a schema, a grounding check and a gold sample.
"""

from crashcourse.codes import CLEAN_COLUMNS, CLEANING_RULES, RAW_COLUMNS
from crashcourse.compare import (
    answers,
    disagreements,
    median_seconds,
    same_answer,
    time_engines,
    to_polars,
)
from crashcourse.extract import (
    CollisionReport,
    ExtractionReport,
    PageVerdict,
    check_page,
    extract_json,
    gold_mismatches,
    grounding_problems,
    run_extraction_check,
    schema_check,
    visible_text,
)
from crashcourse.geo import distance_matrix, haversine_km, nearest_site
from crashcourse.pages import PAGES, SAMPLE_EXTRACTIONS, Page
from crashcourse.synth import CITIES, synthetic_collisions, write_raw_csv

__all__ = [
    "CITIES",
    "CLEANING_RULES",
    "CLEAN_COLUMNS",
    "PAGES",
    "RAW_COLUMNS",
    "SAMPLE_EXTRACTIONS",
    "CollisionReport",
    "ExtractionReport",
    "Page",
    "PageVerdict",
    "answers",
    "check_page",
    "disagreements",
    "distance_matrix",
    "extract_json",
    "gold_mismatches",
    "grounding_problems",
    "haversine_km",
    "median_seconds",
    "nearest_site",
    "run_extraction_check",
    "same_answer",
    "schema_check",
    "synthetic_collisions",
    "time_engines",
    "to_polars",
    "visible_text",
    "write_raw_csv",
]
