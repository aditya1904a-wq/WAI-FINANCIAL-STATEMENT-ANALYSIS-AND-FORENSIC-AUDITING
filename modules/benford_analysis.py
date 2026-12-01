"""
Part 5.6 - Newcomb-Benford's Law, as its own module (per spec instruction
"Implement Newcomb-Benford analysis as a separate module").

CRITICAL correctness rule from the spec: Benford's Law needs a
sufficiently large, granular numerical dataset (ideally hundreds of
transaction-level figures). It must NOT be mechanically applied to five
annual revenue values or a handful of balance-sheet line items - the
chi-square/MAD statistics are meaningless at that sample size and would
misrepresent screening results as evidence.

Because the Part 3 extraction list only gathers annual/quarterly
statement-level aggregates (not transaction-level ledgers, which are
never publicly disclosed), real transaction-level Benford testing is
UNAVAILABLE for these four companies from public sources. This module:
  1. Checks any supplied dataset's size before running the test at all.
  2. If too small / absent, returns an explicit "unavailable" result
     with the reason, rather than running a meaningless test.
  3. Provides a synthetic demonstration dataset generator so the
     *methodology* can still be shown working, clearly labelled as
     synthetic and never attributed to a real company.
"""
from __future__ import annotations
from typing import List, Dict, Any
import math
import random

MIN_RECOMMENDED_SAMPLE_SIZE = 100  # below this, first-digit statistics are unreliable

BENFORD_EXPECTED = {d: math.log10(1 + 1 / d) for d in range(1, 10)}


def _first_digit(x: float) -> int:
    x = abs(x)
    while x < 1 and x != 0:
        x *= 10
    while x >= 10:
        x /= 10
    return int(x) if x >= 1 else 0


def run_benford_test(values: List[float], label: str = "dataset") -> Dict[str, Any]:
    cleaned = [v for v in values if v is not None and v != 0]
    n = len(cleaned)

    if n < MIN_RECOMMENDED_SAMPLE_SIZE:
        return {
            "label": label,
            "status": "Unavailable",
            "sample_size": n,
            "reason": (
                f"Only {n} usable values supplied (minimum recommended is {MIN_RECOMMENDED_SAMPLE_SIZE} for "
                "first-digit statistics to be meaningful). Annual financial-statement aggregates (a handful of "
                "P&L/balance-sheet lines per year) are not an appropriate input for Benford's Law. Transaction-"
                "level ledger data is not publicly disclosed by listed Indian companies, so real transaction-"
                "level Benford testing could not be performed for this engagement."
            ),
            "digit_distribution": None,
            "mad_score": None,
        }

    observed_counts = {d: 0 for d in range(1, 10)}
    for v in cleaned:
        fd = _first_digit(v)
        if fd in observed_counts:
            observed_counts[fd] += 1

    observed_pct = {d: observed_counts[d] / n for d in range(1, 10)}
    mad = sum(abs(observed_pct[d] - BENFORD_EXPECTED[d]) for d in range(1, 10)) / 9

    if mad < 0.006:
        conformity = "Close conformity"
    elif mad < 0.012:
        conformity = "Acceptable conformity"
    elif mad < 0.015:
        conformity = "Marginally acceptable"
    else:
        conformity = "Nonconformity - warrants review"

    return {
        "label": label,
        "status": "Computed",
        "sample_size": n,
        "digit_distribution": {"observed_pct": observed_pct, "expected_pct": BENFORD_EXPECTED},
        "mad_score": mad,
        "conformity": conformity,
        "disclaimer": "Benford nonconformity is a screening signal only; it does not by itself indicate "
                      "fraud and can arise from natural data-generating processes.",
    }


def generate_synthetic_demo_dataset(n: int = 500, seed: int = 42) -> List[float]:
    """Returns a SYNTHETIC dataset (log-normal, which naturally follows
    Benford's Law) purely to demonstrate the test mechanics. Never pass
    the output of this function off as real company data - callers must
    label it 'Synthetic Demonstration Dataset' wherever displayed."""
    rng = random.Random(seed)
    return [math.exp(rng.gauss(5, 2)) for _ in range(n)]
