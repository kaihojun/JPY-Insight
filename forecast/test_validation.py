from datetime import date,timedelta
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import numpy as np
from forecast.evaluation_data import prepare_evaluation_data
from forecast.validation import walk_forward_forecasts
from forecast.baseline import walk_forward_naive
from forecast.backtesting import fixed_origin_arima
from forecast.comparison import compare_forecasts
from forecast.training import train_arima_candidates

class ValidationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        rng=np.random.default_rng(42)
        noise=rng.normal(size=180)
        rates=900+np.cumsum(noise+.4*np.r_[0,noise[:-1]])
        cls.data=prepare_evaluation_data([(date(2020,1,1)+timedelta(days=i),float(r)) for i,r in enumerate(rates)])
        cls.results=walk_forward_forecasts(cls.data)

    def test_counts(self):
        for h,(a,b) in self.results.items():
            self.assertEqual(len(a.points),self.data.test_count-h+1)
            self.assertEqual(len(a.points),len(b.points))

    def test_alignment(self):
        for h,(a,b) in self.results.items():
            compare_forecasts(a,b)
            for p in b.points:
                self.assertEqual((p.date-p.origin_date).days,h)

    def test_naive_one_day(self):
        self.assertEqual(self.results[1][0],walk_forward_naive(self.data))

    def test_naive_long(self):
        for h,(a,_) in self.results.items():
            for i,p in enumerate(a.points):
                self.assertEqual(p.predicted_rate,self.data.rows[self.data.train_count+i-1][1])

    def test_initial_forecast(self):
        fixed=fixed_origin_arima(self.data)
        for h,(_,b) in self.results.items():
            p,q=b.points[0],fixed.points[h-1]
            np.testing.assert_allclose([p.predicted_rate,p.lower,p.upper],[q.predicted_rate,q.lower,q.upper],rtol=1e-10)

    def test_intervals(self):
        for _,b in self.results.values():
            for p in b.points:
                self.assertTrue(np.isfinite([p.lower,p.predicted_rate,p.upper]).all())
                self.assertLessEqual(p.lower,p.predicted_rate)
                self.assertLessEqual(p.predicted_rate,p.upper)

    def test_fit_once_train_only(self):
        with patch('forecast.validation.train_arima_candidates',wraps=train_arima_candidates) as spy:
            walk_forward_forecasts(self.data,(0,1,1),(1,7))
        spy.assert_called_once()
        np.testing.assert_array_equal(spy.call_args.args[0],[r for _,r in self.data.train])

    def test_no_future_leakage(self):
        rows=list(self.data.rows); k=10
        d,r=rows[self.data.train_count+k]; rows[self.data.train_count+k]=(d,r+50)
        changed=walk_forward_forecasts(prepare_evaluation_data(rows))
        for h,(_,b) in self.results.items():
            c=changed[h][1]
            for p,q in zip(b.points,c.points):
                if p.origin_date<d:
                    np.testing.assert_allclose([p.predicted_rate,p.lower,p.upper],[q.predicted_rate,q.lower,q.upper],rtol=1e-12)
        self.assertNotAlmostEqual(changed[1][1].points[k+1].predicted_rate,self.results[1][1].points[k+1].predicted_rate)

    def test_invalid_horizons(self):
        for h in [(),(0,),(True,),(37,),(1,1)]:
            with self.assertRaises(ValueError): walk_forward_forecasts(self.data,horizons=h)

    def test_gap(self):
        with self.assertRaises(ValueError): walk_forward_forecasts(replace(self.data,test=self.data.test[1:]))

    def test_metadata(self):
        for h,(_,b) in self.results.items():
            self.assertEqual(b.snapshot_id,self.data.snapshot_id)
            self.assertEqual(b.order,(0,1,1))
            self.assertEqual(b.horizon,h)
            self.assertEqual(b.update_policy,'fixed_parameters_extend')

    def test_extend_matches_full_filter(self):
        fit=train_arima_candidates([r for _,r in self.data.train],[(0,1,1)]).fitted_model
        for i in (1,5,15):
            full=fit.append(np.asarray([r for _,r in self.data.test[:i]]),refit=False)
            pred=full.get_forecast(steps=7)
            p=self.results[7][1].points[i]
            np.testing.assert_allclose([p.predicted_rate,p.lower,p.upper],[np.asarray(pred.predicted_mean)[-1],*np.asarray(pred.conf_int(alpha=.05))[-1]],rtol=1e-9,atol=1e-8)
