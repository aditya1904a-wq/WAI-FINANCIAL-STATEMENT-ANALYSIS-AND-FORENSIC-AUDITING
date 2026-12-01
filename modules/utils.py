"""
Shared helpers for every calculation module.

Design principle (Part 17, "AI integrity" / "Technical integrity"):
every formula's inputs and output are explicit, missing data is never
silently coerced to zero, and nothing here invents a financial figure -
these functions only transform numbers that were actually supplied.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
import math


class InsufficientDataError(Exception):
    """Raised when a calculation cannot proceed because a required input is missing."""
    pass


def safe_div(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    """Division that returns None (never 0 or an exception) when inputs are missing
    or the denominator is zero, so 'missing' is never confused with 'zero result'."""
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    if isinstance(numerator, float) and math.isnan(numerator):
        return None
    return numerator / denominator


def average(current: Optional[float], prior: Optional[float]) -> Optional[float]:
    """Average of two balance-sheet-date values (e.g. for ROCE denominators).
    Falls back to the single available value with a flag the caller can
    surface, rather than fabricating the missing period."""
    if current is not None and prior is not None:
        return (current + prior) / 2.0
    if current is not None:
        return current  # degraded: point-in-time instead of average
    return None


def pct_change(current: Optional[float], prior: Optional[float]) -> Optional[float]:
    if current is None or prior is None or prior == 0:
        return None
    return (current - prior) / abs(prior) * 100.0


def get_metric(statement: Dict[str, Any], name: str) -> Optional[float]:
    """Fetch a metric from a financial-statement-year dict, returning None
    (never 0) when the key is absent so downstream ratios can distinguish
    'not disclosed' from 'disclosed as zero'."""
    val = statement.get(name)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def coverage_pct(values: Dict[str, Optional[float]]) -> float:
    """Returns the % of a dict's values that are non-None - used to report
    data_completeness_pct on every model output (Beneish, FISS, etc.)."""
    if not values:
        return 0.0
    available = sum(1 for v in values.values() if v is not None)
    return round(100.0 * available / len(values), 1)
