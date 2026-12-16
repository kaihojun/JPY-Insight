import logging
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from forecast.api_services import get_forecast
from forecast.pipeline import PipelineError
from forecast.training import ModelTrainingError
from forecast.prediction import ForecastError

logger = logging.getLogger(__name__)

def error(code,message,status):
    return JsonResponse({'error':{'code':code,'message':message}},status=status)

def respond(request, diagnostics_only=False):
    if not request.user.is_authenticated:
        return error('AUTH_REQUIRED','로그인이 필요합니다.',401)
    raw = request.GET.get('horizon','30')
    if raw not in ('7','14','30'):
        return error('INVALID_HORIZON','예측 기간은 7, 14, 30일 중 선택하세요.',400)
    try:
        result = get_forecast(int(raw))
        if diagnostics_only:
            result = {k:result[k] for k in ('unit','frequency','train_count','test_count','train_start','train_end','diagnostics','selection','cache_hit')}
        return JsonResponse(result,json_dumps_params={'allow_nan':False})
    except PipelineError:
        logger.warning('Forecast input unavailable',exc_info=True)
        return error('DATA_UNAVAILABLE','예측 가능한 연속 일별 환율 데이터가 부족하거나 정상성 조건을 충족하지 않습니다.',422)
    except (ModelTrainingError,ForecastError):
        logger.exception('Forecast model failed')
        return error('MODEL_FAILED','예측 모델 계산에 실패했습니다.',503)
    except Exception:
        logger.exception('Unexpected forecast failure')
        return error('FORECAST_FAILED','예측 결과를 불러올 수 없습니다.',500)

@require_GET
def prediction_api(request):
    return respond(request)

@require_GET
def diagnostics_api(request):
    return respond(request,True)
