import logging

from django.db import DatabaseError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .short_history import get_short_history

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def short_history_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    period = request.GET.get('period', '1d')
    if period not in ('1d', '1w'):
        return JsonResponse({'error': 'Unsupported period'}, status=400)
    try:
        return JsonResponse(get_short_history(period))
    except DatabaseError:
        logger.exception('Short exchange history database failure')
        return JsonResponse({'error': 'History temporarily unavailable'}, status=503)
    except ValueError:
        logger.exception('Invalid stored short exchange history')
        return JsonResponse({'error': 'Invalid history data'}, status=500)
