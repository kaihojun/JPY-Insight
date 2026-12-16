"""Read-only integration check; isolated cache, no users or DB rows created."""
import json
from statistics import median
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache.backends.locmem import LocMemCache
from django.test import RequestFactory
from django.urls import resolve, reverse

from forecast.evaluation_data import load_evaluation_data, prepare_evaluation_data
from forecast.optimization import BASE_ORDER, ORDERS
from forecast import evaluation_services as services


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(name, authenticated=True, method='get'):
    url = reverse('forecast_api:' + name)
    request = getattr(RequestFactory(), method)(url)
    request.user = SimpleNamespace(is_authenticated=authenticated)
    return resolve(url).func(request)


def read(name):
    start = perf_counter()
    response = invoke(name)
    elapsed = perf_counter() - start
    require(response.status_code == 200, f'{name}: HTTP {response.status_code}')
    return json.loads(response.content), elapsed


def check_report(report, dataset):
    sections = [('fixed', report['fixed_origin'], None)]
    sections += [(h, report['walk_forward'][str(h)], h) for h in (1, 7, 14, 30)]
    for name, section, horizon in sections:
        points = section['points']
        expected = dataset.test if horizon is None else dataset.test[horizon-1:]
        require(len(points) == len(expected), f'{name}: count')
        for i, (p, (day, rate)) in enumerate(zip(points, expected)):
            origin = dataset.train[-1][0] if horizon is None or i == 0 else dataset.test[i-1][0]
            require(p['date'] == day.isoformat() and p['actual_rate'] == rate, f'{name}: target')
            require(p['origin_date'] == origin.isoformat(), f'{name}: origin')
            require(p['horizon'] == (day-origin).days, f'{name}: horizon')
            require(p['lower'] <= p['predicted_rate'] <= p['upper'], f'{name}: interval')
        c = section['comparison']
        for model in ('baseline', 'candidate'):
            require(c[model]['snapshot_id'] == dataset.snapshot_id and c[model]['count'] == len(points), f'{name}: metrics')
        cov = section['coverage']
        covered = sum(p['lower'] <= p['actual_rate'] <= p['upper'] for p in points)
        require(cov['snapshot_id'] == dataset.snapshot_id and cov['count'] == len(points), f'{name}: coverage identity')
        require(cov['covered_count'] == covered and covered+cov['lower_violations']+cov['upper_violations']==len(points), f'{name}: coverage count')
    r = report['residuals']
    require(r['snapshot_id'] == dataset.snapshot_id and r['train_count'] == dataset.train_count, 'residual identity')
    require(r['count'] == dataset.train_count-r['burn_in'], 'residual count')
    require(all(p['date'] <= dataset.train[-1][0].isoformat() for p in r['points']), 'residual training boundary')


def main():
    dataset = load_evaluation_data()
    isolated = LocMemCache('day10-integration-isolated', {})
    isolated.clear()
    try:
        with patch('django.core.cache.cache', isolated):
            cold, cold_s = read('evaluation')
            require(cold['cache_hit'] is False, 'expected miss')
            times = []
            for _ in range(5):
                warm, elapsed = read('evaluation')
                times.append(elapsed)
                require(warm['cache_hit'] is True, 'expected hit')
                require({k:v for k,v in warm.items() if k!='cache_hit'} == {k:v for k,v in cold.items() if k!='cache_hit'}, 'cached payload mismatch')
            require(cold['dataset'] == dataset.summary(), 'snapshot changed during run')
            inner = prepare_evaluation_data(dataset.train)
            opt = cold['optimization']
            require(opt['inner_snapshot_id']==inner.snapshot_id, 'inner snapshot mismatch')
            require(opt['inner_train_count']==inner.train_count and opt['inner_validation_count']==inner.test_count, 'inner split')
            require(opt['inner_validation_end']==dataset.train[-1][0].isoformat(), 'inner boundary')
            require({tuple(c['order']) for c in opt['candidates']}==set(ORDERS), 'candidate grid')
            require(cold['original']['order']==list(BASE_ORDER) and cold['production_order_changed'] is False, 'production policy')
            check_report(cold['original'], dataset)
            if cold['candidate'] is not None:
                require(cold['candidate']['order']==opt['selected_order'], 'candidate order')
                check_report(cold['candidate'], dataset)
            residual, _ = read('evaluation_residuals')
            coverage, _ = read('evaluation_coverage')
            for name in ('original','candidate'):
                report = cold[name]
                require(residual[name] == (report['residuals'] if report else None), 'residual endpoint')
                expected = dict(fixed_origin=report['fixed_origin']['coverage'], walk_forward={h:r['coverage'] for h,r in report['walk_forward'].items()}) if report else None
                require(coverage[name]==expected, 'coverage endpoint')
            for name in ('evaluation','evaluation_residuals','evaluation_coverage'):
                require(invoke(name,False).status_code==401, 'auth policy')
                require(invoke(name,method='post').status_code==405, 'method policy')
            # Change only an in-memory test observation; never write to the DB.
            rows = list(dataset.rows)
            day, rate = rows[-1]
            rows[-1] = (day, rate+1)
            changed = prepare_evaluation_data(rows)
            require(changed.snapshot_id != dataset.snapshot_id, 'snapshot invalidation')
            # Verify cache miss for changed data without an expensive second model fit.
            marker = {'dataset': changed.summary()}
            with patch.object(services,'load_evaluation_data',return_value=changed), patch.object(services,'build_evaluation',return_value=marker) as build:
                alternate = services.get_evaluation()
                require(alternate['cache_hit'] is False and alternate['dataset']==marker['dataset'], 'changed cache key')
                build.assert_called_once_with(changed)
            require(load_evaluation_data().snapshot_id==dataset.snapshot_id, 'DB snapshot changed during check; rerun')
        warm_s=median(times)
        output=dict(dataset=dataset.summary(), selected_order=opt['selected_order'], best_order=opt['best_order'], internal_improvement_percent=opt['best_improvement_percent'], candidate_status=cold['candidate_status'], original_walk_forward={h:dict(comparison=r['comparison'],coverage=r['coverage']) for h,r in cold['original']['walk_forward'].items()}, original_fixed_coverage=cold['original']['fixed_origin']['coverage'], cold_seconds=cold_s,warm_median_seconds=warm_s,warm_samples=len(times),speedup=cold_s/warm_s if warm_s else None,benchmark_scope='resolved Django view + service + DB + JSON; isolated in-process cache; excludes middleware/network/browser',alignment='PASS',training_boundary='PASS',http_checks='PASS',cache_checks='PASS',cache_invalidation='PASS',db_snapshot_unchanged='PASS')
        print(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False))
        print('ALL EVALUATION INTEGRATION CHECKS PASSED')
    finally:
        isolated.clear()


main()
