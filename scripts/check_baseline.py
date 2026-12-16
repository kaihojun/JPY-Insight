"""Read-only check against the actual evaluation snapshot."""
import json
from forecast.evaluation_data import load_evaluation_data
from forecast.baseline import fixed_origin_naive, walk_forward_naive


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def point(p):
    return dict(date=p.date.isoformat(), origin_date=p.origin_date.isoformat(),
                horizon=p.horizon, actual_rate=p.actual_rate,
                predicted_rate=p.predicted_rate, error=p.error)


def main():
    data = load_evaluation_data()
    fixed = fixed_origin_naive(data)
    walk = walk_forward_naive(data)
    for result in (fixed, walk):
        require(result.snapshot_id == data.snapshot_id, 'Snapshot mismatch')
        require(tuple((p.date,p.actual_rate) for p in result.points) == data.test, 'Target mismatch')
        require(all(p.origin_date < p.date for p in result.points), 'Future origin')
    require(all(p.predicted_rate == data.train[-1][1] and p.origin_date == data.train[-1][0] and p.horizon == i+1 for i,p in enumerate(fixed.points)), 'Fixed forecast mismatch')
    previous = (data.train[-1],) + data.test[:-1]
    require(all(p.predicted_rate == r and p.origin_date == d and p.horizon == 1 for p,(d,r) in zip(walk.points,previous)), 'Walk forecast mismatch')
    require(load_evaluation_data() == data, 'Data snapshot changed during check')
    print(json.dumps(dict(snapshot_id=data.snapshot_id, train_count=data.train_count,
        test_count=data.test_count, fixed_count=len(fixed.points), walk_count=len(walk.points),
        fixed_first=point(fixed.points[0]), fixed_last=point(fixed.points[-1]),
        walk_first=point(walk.points[0]), walk_second=point(walk.points[1]), walk_last=point(walk.points[-1]),
        target_alignment='PASS', fixed_origin_policy='PASS', walk_forward_policy='PASS', snapshot_consistency='PASS'), indent=2, allow_nan=False))
    print('ALL BASELINE CHECKS PASSED')

main()
