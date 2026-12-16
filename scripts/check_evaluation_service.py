import json
from time import perf_counter
from django.core.cache import cache
from forecast.evaluation_data import load_evaluation_data
from forecast.evaluation_services import get_evaluation, VERSION
from forecast.optimization import BASE_ORDER

snapshot = load_evaluation_data()
key = 'jpy:evaluation:'+VERSION+':'+snapshot.snapshot_id
cache.delete(key)
t = perf_counter()
a = get_evaluation()
cold = perf_counter()-t
t = perf_counter()
b = get_evaluation()
warm = perf_counter()-t
assert not a['cache_hit'] and b['cache_hit']
assert a['dataset']['snapshot_id'] == snapshot.snapshot_id
assert a['optimization']['inner_validation_end'] == snapshot.train[-1][0].isoformat()
assert a['optimization']['inner_train_count']+a['optimization']['inner_validation_count']==snapshot.train_count
assert a['original']['order']==list(BASE_ORDER)
assert a['production_order_changed'] is False
assert {k:v for k,v in a.items() if k!='cache_hit'} == {k:v for k,v in b.items() if k!='cache_hit'}
def summary(report):
    if report is None: return None
    return dict(order=report['order'], fixed_origin=report['fixed_origin']['comparison'],
                walk_forward={h:dict(comparison=r['comparison'],coverage=r['coverage']) for h,r in report['walk_forward'].items()})
print(json.dumps(dict(dataset=a['dataset'], optimization=a['optimization'], original=summary(a['original']),
                      candidate=summary(a['candidate']), candidate_status=a['candidate_status'],
                      cold_seconds=round(cold,3),warm_seconds=round(warm,3),cache_checks='PASS',training_boundary='PASS'),indent=2,ensure_ascii=False,allow_nan=False))
print('ALL EVALUATION SERVICE CHECKS PASSED')
