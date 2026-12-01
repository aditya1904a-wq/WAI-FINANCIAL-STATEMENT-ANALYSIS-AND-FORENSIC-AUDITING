"""
Part 5.7 - Anomaly detection.

Implements robust statistical methods appropriate for SMALL financial
datasets (a handful of years x four peer companies), explicitly avoiding
Isolation Forest unless the sample genuinely justifies it (spec: "only
if the sample size and feature design justify it"). With ~5 years x 4
companies = well under 100 data points, Isolation Forest is NOT used by
default here - robust Z-score / MAD and peer/trend deviation are the
appropriate tools, which is the methodology decision this module
documents and enforces.
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional
import statistics

MIN_SAMPLE_FOR_ISOLATION_FOREST = 30


def robust_z_scores(values: List[Optional[float]]) -> Dict[str, Any]:
    """Robust Z-score using median and MAD (Median Absolute Deviation)
    instead of mean/stdev, so a single extreme year doesn't distort the
    scale used to judge all years (appropriate for n~5)."""
    clean = [v for v in values if v is not None]
    if len(clean) < 3:
        return {"status": "Unavailable", "reason": "Need at least 3 observations.", "scores": None}

    med = statistics.median(clean)
    abs_devs = [abs(v - med) for v in clean]
    mad = statistics.median(abs_devs)
    if mad == 0:
        return {"status": "Unavailable", "reason": "MAD is zero (no dispersion in the data).", "scores": None}

    # 0.6745 scales MAD to be comparable to a standard deviation under normality
    scores = [0.6745 * (v - med) / mad if v is not None else None for v in values]
    flagged = [i for i, s in enumerate(scores) if s is not None and abs(s) > 3.5]
    return {"status": "Computed", "median": med, "mad": mad, "scores": scores,
            "flagged_indices": flagged, "threshold": 3.5}


def historical_trend_deviation(values: List[Optional[float]], current_index: int = -1) -> Dict[str, Any]:
    """Flags whether the latest value deviates materially from the
    company's own historical trend (mean of prior years +/- 2 std dev)."""
    clean_history = [v for v in values[:current_index] if v is not None] if current_index != 0 else []
    current = values[current_index] if values else None
    if len(clean_history) < 2 or current is None:
        return {"status": "Unavailable", "reason": "Need at least 2 prior years plus a current value."}

    mean_hist = statistics.mean(clean_history)
    std_hist = statistics.pstdev(clean_history) if len(clean_history) > 1 else 0
    if std_hist == 0:
        deviation_sigma = None
    else:
        deviation_sigma = (current - mean_hist) / std_hist

    return {
        "status": "Computed",
        "historical_mean": mean_hist,
        "historical_std": std_hist,
        "current_value": current,
        "deviation_in_sigma": deviation_sigma,
        "flagged": deviation_sigma is not None and abs(deviation_sigma) > 2,
    }


def peer_relative_deviation(company_value: Optional[float], peer_values: List[Optional[float]]) -> Dict[str, Any]:
    """Flags whether a company's metric is a statistical outlier versus
    its peer group in the same financial year (Part 5.7, "Peer-relative
    deviation")."""
    peers_clean = [v for v in peer_values if v is not None]
    if company_value is None or len(peers_clean) < 2:
        return {"status": "Unavailable", "reason": "Need the company's value plus at least 2 peer values."}

    peer_mean = statistics.mean(peers_clean)
    peer_std = statistics.pstdev(peers_clean) if len(peers_clean) > 1 else 0
    if peer_std == 0:
        return {"status": "Unavailable", "reason": "No dispersion across peers."}

    z = (company_value - peer_mean) / peer_std
    return {
        "status": "Computed",
        "company_value": company_value,
        "peer_mean": peer_mean,
        "peer_std": peer_std,
        "z_score": z,
        "flagged": abs(z) > 2,
    }


def isolation_forest_eligibility(n_samples: int, n_features: int) -> Dict[str, Any]:
    """Isolation Forest needs enough samples per feature to be meaningful.
    This is a gate, not an implementation: callers check eligibility here
    before invoking sklearn's IsolationForest, so the method is never
    applied to an underpowered feature matrix (Part 5.7's explicit caveat)."""
    eligible = n_samples >= MIN_SAMPLE_FOR_ISOLATION_FOREST and n_samples >= n_features * 5
    return {
        "eligible": eligible,
        "n_samples": n_samples,
        "n_features": n_features,
        "reason": (
            "Sufficient samples for a stable Isolation Forest fit." if eligible else
            f"With only {n_samples} observations across {n_features} features, Isolation Forest would overfit; "
            f"use robust Z-score / peer-relative deviation instead (recommended minimum: "
            f"{MIN_SAMPLE_FOR_ISOLATION_FOREST} samples and 5x samples-per-feature)."
        ),
    }


def run_isolation_forest(feature_matrix, contamination: float = 0.1):
    """Only call this after isolation_forest_eligibility(...)['eligible'] is True.
    Deferred import so scikit-learn is only required if this path is actually used."""
    from sklearn.ensemble import IsolationForest
    import numpy as np

    X = np.array(feature_matrix)
    model = IsolationForest(contamination=contamination, random_state=42)
    labels = model.fit_predict(X)  # -1 = anomaly, 1 = normal
    scores = model.decision_function(X)
    return {"labels": labels.tolist(), "anomaly_scores": scores.tolist()}
