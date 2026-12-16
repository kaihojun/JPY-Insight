from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

@login_required
@require_GET
def forecast_page(request):
    return render(request, 'forecast/index.html')

@login_required
@require_GET
def evaluation_page(request):
    return render(request, 'forecast/evaluation.html')
