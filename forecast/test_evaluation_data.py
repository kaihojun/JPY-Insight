from datetime import date, datetime, timedelta
from decimal import Decimal
from dataclasses import FrozenInstanceError
import unittest
from forecast.evaluation_data import prepare_evaluation_data, EvaluationDataError


def rows(n=1827):
    return [(date(2021, 12, 15) + timedelta(days=i), Decimal('800') + i * Decimal('.01')) for i in range(n)]


class EvaluationDataTests(unittest.TestCase):
    def test_split(self):
        data = prepare_evaluation_data(rows())
        self.assertEqual((data.observation_count, data.train_count, data.test_count), (1827, 1461, 366))
        self.assertEqual(data.train[-1][0], date(2025, 12, 14))
        self.assertEqual(data.test[0][0], date(2025, 12, 15))
        self.assertEqual(data.test[-1][0], date(2026, 12, 15))

    def test_sort_and_hash(self):
        self.assertEqual(prepare_evaluation_data(rows()), prepare_evaluation_data(reversed(rows())))

    def test_snapshot_changes_on_rate_edit(self):
        source = rows(150)
        first = prepare_evaluation_data(source)
        source[5] = (source[5][0], 999)
        self.assertNotEqual(first.snapshot_id, prepare_evaluation_data(source).snapshot_id)
        self.assertNotEqual(first.rows[5][1], 999)

    def test_immutable(self):
        data = prepare_evaluation_data(rows(150))
        with self.assertRaises(FrozenInstanceError):
            data.train = ()
        self.assertIsInstance(data.train[0], tuple)

    def test_minimum(self):
        data = prepare_evaluation_data(rows(150))
        self.assertEqual((data.train_count, data.test_count), (120, 30))
        for n in (0, 149):
            with self.subTest(n=n), self.assertRaises(EvaluationDataError):
                prepare_evaluation_data(rows(n))

    def test_duplicate(self):
        source = rows(150)
        with self.assertRaises(EvaluationDataError):
            prepare_evaluation_data(source + [source[5]])

    def test_gap(self):
        source = rows(151)
        del source[50]
        with self.assertRaises(EvaluationDataError):
            prepare_evaluation_data(source)

    def test_invalid_rates(self):
        for value in (None, 0, -1, float('nan'), float('inf'), 'bad', True):
            with self.subTest(value=value), self.assertRaises(EvaluationDataError):
                source = rows(150)
                source[5] = (source[5][0], value)
                prepare_evaluation_data(source)

    def test_invalid_dates(self):
        for day in ('2021-12-15', datetime(2021, 12, 15), None):
            with self.subTest(day=day), self.assertRaises(EvaluationDataError):
                source = rows(150)
                source[0] = (day, 800)
                prepare_evaluation_data(source)

    def test_json_summary(self):
        import json
        data = prepare_evaluation_data(rows(150))
        self.assertEqual(json.loads(json.dumps(data.summary(), allow_nan=False))['snapshot_id'], data.snapshot_id)

    def test_no_overlap_or_loss(self):
        source = rows(150)
        data = prepare_evaluation_data(source)
        self.assertEqual(data.rows, tuple((d, float(r)) for d, r in source))
        self.assertFalse(set(d for d, _ in data.train) & set(d for d, _ in data.test))
