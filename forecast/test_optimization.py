import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from dataclasses import replace
from forecast.evaluation_data import prepare_evaluation_data
from forecast.optimization import optimize_order, BASE_ORDER, ORDERS
from forecast.training import ModelTrainingError


def dataset():
    return prepare_evaluation_data([(date(2020,1,1)+timedelta(days=i), 800.+i%9) for i in range(250)])


class OptimizationTests(unittest.TestCase):
    def run_scores(self, ds, score):
        with patch('forecast.optimization.walk_forward_forecasts') as walk, patch('forecast.optimization.evaluate_forecast') as evaluate:
            walk.side_effect = lambda inner,order,horizons: {1:(None,order)}
            evaluate.side_effect = lambda order: SimpleNamespace(rmse=score(order),mae=score(order))
            result = optimize_order(ds)
            for call in walk.call_args_list:
                self.assertEqual(call.args[0].rows,ds.train)
                self.assertEqual(call.kwargs['horizons'],(1,))
            return result

    def test_grid(self):
        self.assertEqual(len(ORDERS),16)
        self.assertIn(BASE_ORDER,ORDERS)

    def test_inner_split(self):
        result=self.run_scores(dataset(),lambda o: 2.)
        self.assertEqual((result['inner_train_count'],result['inner_validation_count']),(160,40))

    def test_retains_small_gain(self):
        self.assertEqual(self.run_scores(dataset(),lambda o: 1.99 if o==(1,1,1) else 2.)['selected_order'],BASE_ORDER)

    def test_selects_large_gain(self):
        self.assertEqual(self.run_scores(dataset(),lambda o: 1.5 if o==(1,1,1) else 2.)['selected_order'],(1,1,1))

    def test_outer_test_independence(self):
        ds=dataset()
        other=replace(ds,test=tuple((d,r+100) for d,r in ds.test),snapshot_id='changed')
        self.assertEqual(self.run_scores(ds,lambda o:2.),self.run_scores(other,lambda o:2.))

    def test_candidate_failure(self):
        def score(o):
            if o==(3,1,3): raise ModelTrainingError([])
            return 2.
        result=self.run_scores(dataset(),score)
        self.assertEqual(result['candidates'][-1]['status'],'FAILED')

    def test_baseline_failure(self):
        def score(o):
            if o==BASE_ORDER: raise ModelTrainingError([])
            return 2.
        with self.assertRaises(ModelTrainingError): self.run_scores(dataset(),score)
