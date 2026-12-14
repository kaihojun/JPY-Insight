from django.contrib import admin

from .models import (
    DailyExchangeRate,
    MarketExchangeRate
)


admin.site.register(DailyExchangeRate)
admin.site.register(MarketExchangeRate)