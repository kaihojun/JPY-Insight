from datetime import date, timedelta
from dataclasses import replace, FrozenInstanceError
import unittest
from forecast.evaluation_data import prepare_evaluation_data
from forecast.baseline import fixed_origin_naive, walk_forward_naive


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.rows = [(date(2021, 12, 15)+timedelta(days=i), 800.0+i/10) for i in range(1827)]
        self.data = prepare_evaluation_data(self.rows)

    def test_fixed_constant(self):
        self.assertEqual({p.predicted_rate for p in fixed_origin_naive(self.data).points}, {self.data.train[-1][1]})

    def test_walk_previous_actual(self):
        expected = [self.data.train[-1][1]] + [r for _,r in self.data.test[:-1]]
        self.assertEqual([p.predicted_rate for p in walk_forward_naive(self.data).points], expected)

    def test_first_prediction_equal(self):
        self.assertEqual(fixed_origin_naive(self.data).points[0], walk_forward_naive(self.data).points[0])

    def test_counts_and_alignment(self):
        for fn in (fixed_origin_naive, walk_forward_naive):
            result = fn(self.data)
            self.assertEqual(len(result.points), 366)
            self.assertEqual(tuple((p.date,p.actual_rate) for p in result.points), self.data.test)

    def test_fixed_origins(self):
        points = fixed_origin_naive(self.data).points
        self.assertEqual({p.origin_date for p in points}, {self.data.train[-1][0]})
        self.assertEqual([p.horizon for p in points], list(range(1,367)))

    def test_walk_origins(self):
        for p in walk_forward_naive(self.data).points:
            self.assertEqual(p.horizon, 1)
            self.assertEqual(p.date-p.origin_date, timedelta(days=1))

    def test_snapshot(self):
        for fn in (fixed_origin_naive, walk_forward_naive):
            self.assertEqual(fn(self.data).snapshot_id, self.data.snapshot_id)

    def test_no_target_leakage(self):
        edited = self.rows.copy()
        k = self.data.train_count+5
        edited[k] = (edited[k][0], 999.0)
        changed = prepare_evaluation_data(edited)
        for fn in (fixed_origin_naive, walk_forward_naive):
            a,b = fn(self.data).points,fn(changed).points
            self.assertEqual([p.predicted_rate for p in a[:6]], [p.predicted_rate for p in b[:6]])
            if fn is walk_forward_naive:
                self.assertEqual(b[6].predicted_rate, 999.0)
            else:
                self.assertEqual([p.predicted_rate for p in a], [p.predicted_rate for p in b])

    def test_signed_error(self):
        for fn in (fixed_origin_naive, walk_forward_naive):
            for p in fn(self.data).points:
                self.assertEqual(p.error, p.actual_rate-p.predicted_rate)

    def test_immutable(self):
        result = walk_forward_naive(self.data)
        with self.assertRaises(FrozenInstanceError):
            result.points[0].predicted_rate = 0
        self.assertEqual(self.data.rows, tuple(self.rows))

    def test_empty_split(self):
        for fn in (fixed_origin_naive, walk_forward_naive):
            for data in (replace(self.data, train=()), replace(self.data, test=())):
                with self.assertRaises(ValueError):
                    fn(data)
