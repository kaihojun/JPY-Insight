from datetime import date,timedelta
from dataclasses import replace,asdict
from unittest import TestCase
from unittest.mock import patch
import json
import numpy as np
from scipy.stats import jarque_bera
from statsmodels.stats.diagnostic import acorr_ljungbox
from forecast.evaluation_data import prepare_evaluation_data
from forecast.residuals import diagnose_residuals
from forecast.training import train_arima_candidates

class ResidualTests(TestCase):
    @classmethod
    def setUpClass(cls):
        rng=np.random.default_rng(42); noise=rng.normal(size=180)
        rates=900+np.cumsum(noise+.4*np.r_[0,noise[:-1]])
        cls.data=prepare_evaluation_data([(date(2020,1,1)+timedelta(days=i),float(r)) for i,r in enumerate(rates)])
        cls.r=diagnose_residuals(cls.data)
    def test_count(self): self.assertEqual(self.r.count,self.data.train_count-self.r.burn_in)
    def test_dates(self): self.assertEqual([p.date for p in self.r.points],[d.isoformat() for d,_ in self.data.train[self.r.burn_in:]])
    def test_burn(self): self.assertGreaterEqual(self.r.burn_in,1)
    def test_snapshot(self): self.assertEqual(self.r.snapshot_id,self.data.snapshot_id)
    def test_train_only(self):
        with patch('forecast.residuals.train_arima_candidates',wraps=train_arima_candidates) as spy: diagnose_residuals(self.data)
        spy.assert_called_once(); np.testing.assert_array_equal(spy.call_args.args[0],[r for _,r in self.data.train])
    def test_no_test_leak(self):
        changed=replace(self.data,test=tuple((d,r+100) for d,r in self.data.test),snapshot_id='changed')
        self.assertEqual(replace(diagnose_residuals(changed),snapshot_id=self.r.snapshot_id),self.r)
    def test_mean_std(self):
        raw=[p.residual for p in self.r.points]; self.assertAlmostEqual(self.r.mean,np.mean(raw)); self.assertAlmostEqual(self.r.std,np.std(raw,ddof=1))
    def test_ljung_box(self):
        z=[p.standardized for p in self.r.points]; ref=acorr_ljungbox(z,lags=[7,14,30],model_df=1)
        np.testing.assert_allclose([t['p_value'] for t in self.r.ljung_box],ref.lb_pvalue)
        self.assertEqual([t['df'] for t in self.r.ljung_box],[6,13,29])
    def test_jb(self): self.assertAlmostEqual(self.r.jarque_bera['p_value'],jarque_bera([p.standardized for p in self.r.points]).pvalue)
    def test_histogram(self): self.assertEqual(sum(b['count'] for b in self.r.histogram),self.r.count)
    def test_qq(self): self.assertEqual(len(self.r.qq),self.r.count); self.assertEqual([p['observed'] for p in self.r.qq],sorted(p.standardized for p in self.r.points))
    def test_outliers(self): self.assertEqual(self.r.outliers,tuple(p for p in self.r.points if abs(p.standardized)>3))
    def test_serialization(self): json.dumps(asdict(self.r),allow_nan=False)
