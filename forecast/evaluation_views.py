import logging
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from forecast.evaluation_services import get_evaluation
from forecast.evaluation_data import EvaluationDataError
from forecast.training import ModelTrainingError
from forecast.backtesting import BacktestError
from forecast.api_views import error

logger = logging.getLogger(__name__)


def _respond(request, section=None):
    if not request.user.is_authenticated:
        return error('AUTH_REQUIRED', '로그인이 필요합니다.', 401)
    try:
        data = get_evaluation()
        if section:
            def extract(report):
                if report is None:
                    return None
                if section == 'residuals':
                    return report['residuals']
                return dict(fixed_origin=report['fixed_origin']['coverage'],
                            walk_forward={h:r['coverage'] for h,r in report['walk_forward'].items()})
            data = dict(dataset=data['dataset'], optimization=data['optimization'],
                        original=extract(data['original']), candidate=extract(data['candidate']),
                        candidate_status=data['candidate_status'], cache_hit=data['cache_hit'])
        return JsonResponse(data, json_dumps_params={'allow_nan':False})
    except EvaluationDataError:
        return error('DATA_UNAVAILABLE', '평가 데이터가 부족하거나 유효하지 않습니다.', 422)
    except (ModelTrainingError, BacktestError):
        logger.exception('Evaluation model failed')
        return error('MODEL_FAILED', '평가 모델 계산에 실패했습니다.', 503)
    except Exception:
        logger.exception('Evaluation failed')
        return error('EVALUATION_FAILED', '평가 결과를 불러올 수 없습니다.', 500)

@require_GET
def evaluation_api(request):
    return _respond(request)

@require_GET
def residuals_api(request):
    return _respond(request, 'residuals')

@require_GET
def coverage_api(request):
    return _respond(request, 'coverage')
