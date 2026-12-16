import unittest
from unittest.mock import patch
from forecast.test_optimization import dataset
from forecast.evaluation_services import build_evaluation
from forecast.training import ModelTrainingError
from forecast.optimization import BASE_ORDER

class EvaluationServiceTests(unittest.TestCase):
    def test_retained(self):
        with patch('forecast.evaluation_services.optimize_order',return_value={'selected_order':BASE_ORDER}), patch('forecast.evaluation_services._report',return_value={'order':BASE_ORDER}) as report:
            result=build_evaluation(dataset())
            self.assertIsNone(result['candidate'])
            self.assertFalse(result['production_order_changed'])
            self.assertEqual(report.call_count,1)

    def test_candidate(self):
        with patch('forecast.evaluation_services.optimize_order',return_value={'selected_order':(1,1,1)}), patch('forecast.evaluation_services._report',side_effect=lambda ds,o:{'order':o}) as report:
            result=build_evaluation(dataset())
            self.assertEqual(result['candidate']['order'],[1,1,1])
            self.assertEqual(report.call_count,2)

    def test_candidate_failure(self):
        with patch('forecast.evaluation_services.optimize_order',return_value={'selected_order':(1,1,1)}), patch('forecast.evaluation_services._report',side_effect=[{'order':BASE_ORDER},ModelTrainingError([])]):
            result=build_evaluation(dataset())
            self.assertEqual(result['candidate_status'],'candidate_evaluation_failed')
            self.assertIsNone(result['candidate'])

    def test_real_report(self):
        # Exercise the real integrated report with a seeded random walk.
        import numpy as np
        from datetime import date,timedelta
        from forecast.evaluation_data import prepare_evaluation_data
        from forecast.evaluation_services import _report
        rng=np.random.default_rng(123)
        values=900+np.cumsum(rng.normal(size=250))
        ds=prepare_evaluation_data([(date(2020,1,1)+timedelta(days=i),r) for i,r in enumerate(values)])
        report=_report(ds,BASE_ORDER)
        self.assertEqual(report['fixed_origin']['coverage']['count'],50)
        self.assertEqual(report['walk_forward']['30']['coverage']['count'],21)
        self.assertEqual(report['residuals']['train_count'],200)
