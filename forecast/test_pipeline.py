from datetime import date,timedelta
import unittest
from unittest.mock import patch
import numpy as np
from forecast.pipeline import validate_rows,cache_key,diagnostics,build_forecast,for_horizon,PipelineError

class PipelineTests(unittest.TestCase):
    def rows(self):
        rng=np.random.default_rng(22)
        vals=900+np.cumsum(rng.normal(size=200))
        return [(date(2020,1,1)+timedelta(days=i),float(v)) for i,v in enumerate(vals)]
    def test_valid_rows(self):
        self.assertEqual(len(validate_rows(self.rows())),200)
    def test_short(self):
        with self.assertRaises(PipelineError): validate_rows(self.rows()[:149])
    def test_gap(self):
        with self.assertRaises(PipelineError): validate_rows(self.rows()[:100]+self.rows()[101:])
    def test_invalid_rate(self):
        rows=self.rows(); rows[10]=(rows[10][0],float('nan'))
        with self.assertRaises(PipelineError): validate_rows(rows)
    def test_key_changes_on_old_rate(self):
        rows=self.rows(); original=cache_key(rows); rows[0]=(rows[0][0],999)
        self.assertNotEqual(original,cache_key(rows))
    def test_key_stable(self):
        self.assertEqual(cache_key(self.rows()),cache_key(self.rows()))
    def test_diagnostics(self):
        result=diagnostics([r for _,r in self.rows()[:160]])
        self.assertEqual(len(result['candidate_orders']),9)
        self.assertEqual(len(result['acf']),30)
        self.assertEqual(len(result['pacf']),30)
    def test_actual_pipeline(self):
        result=build_forecast(self.rows())
        self.assertEqual((result['train_count'],result['test_count']),(160,40))
        self.assertEqual(len(result['forecast']['points']),30)
        self.assertEqual(result['selection']['order'],result['forecast']['order'])
        self.assertEqual(len(for_horizon(result,7)['forecast']['points']),7)
        self.assertEqual(len(result['forecast']['points']),30)
    def test_bad_horizon(self):
        with self.assertRaises(PipelineError): for_horizon({},8)
