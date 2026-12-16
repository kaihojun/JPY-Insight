"""Empirical prediction interval diagnostics on held-out observations."""
from dataclasses import dataclass
from math import fsum, isfinite


@dataclass(frozen=True)
class CoverageResult:
    method: str
    snapshot_id: str
    count: int
    confidence_level: float
    covered_count: int
    lower_violations: int
    upper_violations: int
    coverage_percent: float
    coverage_gap_pp: float
    mean_interval_width: float
    mean_interval_score: float


def evaluate_coverage(result):
    """Evaluate inclusive bounds; interval score uses the nominal alpha."""
    level = float(result.confidence_level)
    if not isfinite(level) or not 0 < level < 1:
        raise ValueError('Confidence level must be between zero and one')
    points = tuple(result.points)
    n = len(points)
    if not n:
        raise ValueError('Empty prediction intervals')
    alpha = 1 - level
    below = above = 0
    widths, scores = [], []
    for point in points:
        y, lo, hi, pred = map(float, (point.actual_rate, point.lower, point.upper, point.predicted_rate))
        if not all(map(isfinite, (y, lo, hi, pred))) or y <= 0 or not lo <= pred <= hi:
            raise ValueError('Invalid observation or prediction interval')
        width = hi - lo
        below += y < lo
        above += y > hi
        score = width + (2 / alpha) * max(lo - y, 0, y - hi)
        if not isfinite(width) or not isfinite(score):
            raise ValueError('Interval arithmetic overflow')
        widths.append(width / n)
        scores.append(score / n)
    covered = n - below - above
    percent = 100 * covered / n
    return CoverageResult(result.method, result.snapshot_id, n, level, covered, below, above,
                          percent, percent - 100 * level, fsum(widths), fsum(scores))
