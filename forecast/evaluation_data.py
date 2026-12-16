"""Immutable, chronological evaluation snapshot; no model fitting or writes."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import math
from forecast.pipeline import validate_rows, PipelineError


class EvaluationDataError(ValueError):
    pass


@dataclass(frozen=True)
class EvaluationDataset:
    train: tuple[tuple[date, float], ...]
    test: tuple[tuple[date, float], ...]
    snapshot_id: str

    @property
    def rows(self):
        return self.train + self.test

    @property
    def train_count(self):
        return len(self.train)

    @property
    def test_count(self):
        return len(self.test)

    @property
    def observation_count(self):
        return self.train_count + self.test_count

    def summary(self):
        return {
            'snapshot_id': self.snapshot_id,
            'observation_count': self.observation_count,
            'train_count': self.train_count,
            'test_count': self.test_count,
            'train_start': self.train[0][0].isoformat(),
            'train_end': self.train[-1][0].isoformat(),
            'test_start': self.test[0][0].isoformat(),
            'test_end': self.test[-1][0].isoformat(),
            'train_last_rate': self.train[-1][1],
            'test_first_rate': self.test[0][1],
            'test_last_rate': self.test[-1][1],
            'frequency': 'calendar_day',
            'unit': 'KRW/100 JPY',
        }


def prepare_evaluation_data(rows):
    """Sort then validate daily levels; freeze the exact model inputs."""
    normalized = []
    try:
        for day, rate in rows:
            if type(day) is not date or isinstance(rate, bool):
                raise EvaluationDataError('Invalid date or rate type')
            value = float(rate)
            if not math.isfinite(value) or value <= 0:
                raise EvaluationDataError('Exchange rate must be finite and positive')
            normalized.append((day, value))
        normalized.sort(key=lambda row: row[0])
        validate_rows(normalized)
    except EvaluationDataError:
        raise
    except (PipelineError, TypeError, ValueError, OverflowError) as exc:
        raise EvaluationDataError(str(exc)) from exc

    split = len(normalized) * 4 // 5
    train = tuple(normalized[:split])
    test = tuple(normalized[split:])
    if not train or not test or train[-1][0] >= test[0][0]:
        raise EvaluationDataError('Invalid chronological split')
    raw = json.dumps(['evaluation-v1', split, [(d.isoformat(), r.hex()) for d, r in normalized]], separators=(',', ':'))
    return EvaluationDataset(train, test, sha256(raw.encode('utf-8')).hexdigest())


def load_evaluation_data():
    """Reuse the existing rolling five-year DB reader lazily."""
    from forecast.api_services import load_rows
    try:
        return prepare_evaluation_data(load_rows())
    except PipelineError as exc:
        raise EvaluationDataError(str(exc)) from exc
