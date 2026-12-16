from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),

    path('accounts/', include('accounts.urls')),
    path('exchange/', include('exchange.urls')),
    path('portfolio/', include('portfolio.urls')),
    path('news/', include('news.urls')),
    path('analytics/', include('analytics.urls')),
    path('alerts/', include('alerts.urls')),
    path('', include('dashboard.urls')),
    path("forecast/api/", include("forecast.api_urls")),
    path("forecast/", include("forecast.page_urls")),
]
