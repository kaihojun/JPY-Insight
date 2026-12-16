"""Fit and rank ARIMA candidates using training levels only."""
from dataclasses import dataclass
from numbers import Integral
import warnings
import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tools.sm_exceptions import ConvergenceWarning


@dataclass(frozen=True)
class CandidateResult:
    order: tuple[int, int, int]
    status: str
    aic: float | None = None
    bic: float | None = None
    converged: bool | None = None
    message: str = ""


@dataclass
class TrainingResult:
    selected_order: tuple[int, int, int]
    fitted_model: object
    candidates: list[CandidateResult]


class ModelTrainingError(RuntimeError):
    def __init__(self, candidates):
        super().__init__("No valid converged ARIMA candidate")
        self.candidates = candidates


def train_arima_candidates(train_series, candidate_orders):
    """Pass original (not differenced) training values and candidate orders."""
    values = np.asarray(train_series, dtype=float)
    if values.ndim != 1 or len(values) < 20 or not np.isfinite(values).all():
        raise ValueError("Training data must contain at least 20 finite observations")
    orders = []
    for order in candidate_orders:
        order = tuple(order)
        if len(order) != 3 or any(not isinstance(x, Integral) or isinstance(x, bool) or x < 0 for x in order):
            raise ValueError("Invalid ARIMA order")
        order = tuple(map(int, order))
        if order not in orders:
            orders.append(order)
    if not orders or len({order[1] for order in orders}) != 1:
        raise ValueError("Candidates must be nonempty and share the same d")
    rows = []
    best_key = None
    best_fit = None
    best_order = None
    for order in orders:
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                fitted = ARIMA(values, order=order, trend="n", enforce_stationarity=True,
                               enforce_invertibility=True).fit(method="statespace", method_kwargs={"maxiter": 200})
            converged = bool((getattr(fitted, "mle_retvals", None) or {}).get("converged", False))
            converged = converged and not any(issubclass(w.category, ConvergenceWarning) for w in caught)
            aic, bic = float(fitted.aic), float(fitted.bic)
            valid = np.isfinite([aic, bic]).all() and np.isfinite(fitted.params).all()
            notes = "; ".join(dict.fromkeys(str(w.message) for w in caught))
            if not converged or not valid:
                rows.append(CandidateResult(order, "NON_CONVERGED" if not converged else "INVALID",
                    aic if np.isfinite(aic) else None, bic if np.isfinite(bic) else None, converged, notes))
                continue
            rows.append(CandidateResult(order, "SUCCESS", aic, bic, True, notes))
            key = (aic, bic, order[0] + order[2], order)
            if best_key is None or key < best_key:
                best_key, best_fit, best_order = key, fitted, order
        except Exception as exc:
            rows.append(CandidateResult(order, "FAILED", message=f"{type(exc).__name__}: {exc}"))
    if best_fit is None:
        raise ModelTrainingError(rows)
    return TrainingResult(best_order, best_fit, rows)
