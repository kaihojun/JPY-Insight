from django.contrib import admin

from .models import News, DailyBriefing


@admin.register(News)
class NewsAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "source",
        "impact",
        "analysis_allowed",
        "analysis_status",
        "is_key_event",
        "published_at"
    )

    list_filter = (
        "source",
        "impact",
        "analysis_allowed",
        "analysis_status",
        "is_key_event"
    )

    search_fields = (
        "title",
        "title_ko",
        "source",
        "summary",
        "source_url"
    )

    ordering = (
        "-published_at",
        "-created_at"
    )

    list_per_page = 20

    readonly_fields = (
        "created_at",
        "analyzed_at"
    )


@admin.register(DailyBriefing)
class DailyBriefingAdmin(admin.ModelAdmin):

    list_display = (
        "briefing_date",
        "title",
        "news_count",
        "strong_count",
        "weak_count",
        "neutral_count",
        "uncertain_count",
        "generated_at"
    )

    search_fields = (
        "title",
        "summary"
    )

    ordering = (
        "-briefing_date",
    )

    date_hierarchy = "briefing_date"

    filter_horizontal = (
        "news",
    )

    readonly_fields = (
        "generated_at",
    )

    # 브리핑은 자동 생성 Service에서만 등록
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False