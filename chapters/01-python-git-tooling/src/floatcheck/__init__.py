"""floatcheck: how an insurer makes money twice, priced with live US Treasury rates.

Chapter 1 project of Data Science & AI 2026 (A(rl)I-math). An insurer earns an
underwriting margin (premium minus claims and expenses) and an investment margin (income
on the "float": premiums it holds before claims are paid). floatcheck pulls the average
interest rate on US Treasury securities from the Treasury's open Fiscal Data API and
shows how far that investment income moves the break-even combined ratio.
"""

from floatcheck.client import FiscalDataClient, FiscalDataError
from floatcheck.economics import Book, BookResult, evaluate, quota_share
from floatcheck.models import RatePoint, parse_rates
from floatcheck.trend import classify_trend, least_squares_slope, rate_trend

__all__ = [
    "Book",
    "BookResult",
    "FiscalDataClient",
    "FiscalDataError",
    "RatePoint",
    "classify_trend",
    "evaluate",
    "least_squares_slope",
    "parse_rates",
    "quota_share",
    "rate_trend",
]
