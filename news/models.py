from django.db import models


class News(models.Model):

    class Impact(models.TextChoices):
        STRONG = "STRONG", "엔화 강세 요인"
        WEAK = "WEAK", "엔화 약세 요인"
        NEUTRAL = "NEUTRAL", "중립"
        UNCERTAIN = "UNCERTAIN", "판단 불확실"

    class AnalysisStatus(models.TextChoices):
        PENDING = "PENDING", "분석 대기"
        COMPLETED = "COMPLETED", "분석 완료"
        FAILED = "FAILED", "분석 실패"
        SKIPPED = "SKIPPED", "분석 제외"

    class SourceType(models.TextChoices):
        OFFICIAL = "OFFICIAL", "공식 발표"
        PRESS = "PRESS", "언론 뉴스"

    title = models.CharField(max_length=300)

    summary = models.TextField()

    category = models.CharField(max_length=100)

    impact = models.CharField(
        max_length=10,
        choices=Impact.choices
    )

    analysis = models.TextField()

    source = models.CharField(max_length=150)

    # 경제기관 공식 발표와 언론 뉴스 구분
    source_type = models.CharField(
        max_length=10,
        choices=SourceType.choices,
        default=SourceType.OFFICIAL,
        db_index=True,
        verbose_name="자료 종류"
    )

    source_url = models.URLField(
        max_length=2048,
        unique=True
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

        # 뉴스 제공처에서 수집한 원본 설명문
    source_excerpt = models.TextField(
        blank=True,
        default="",
        verbose_name="원본 뉴스 설명"
    )

    # AI 분석 허용 여부
    analysis_allowed = models.BooleanField(
        default=False,
        verbose_name="AI 분석 허용 여부"
    )

    # AI 분석 상태
    analysis_status = models.CharField(
        max_length=10,
        choices=AnalysisStatus.choices,
        default=AnalysisStatus.PENDING,
        db_index=True,
        verbose_name="AI 분석 상태"
    )

    # 분석 제외 또는 실패 사유
    analysis_note = models.CharField(
        max_length=300,
        blank=True,
        default="",
        verbose_name="분석 상태 설명"
    )

    # AI 한국어 제목
    title_ko = models.CharField(
        max_length=300,
        blank=True,
        default="",
        verbose_name="한국어 뉴스 제목"
    )

    # 주요 경제 키워드
    keywords = models.JSONField(
        default=list,
        blank=True,
        verbose_name="경제 키워드"
    )

    # AI 분석 완료 시간
    analyzed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="AI 분석 완료 시간"
    )

    # 실제 경제 이벤트 발생일
    event_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="경제 이벤트 발생일"
    )

    # 주요 경제 이벤트 여부
    is_key_event = models.BooleanField(
        default=False,
        verbose_name="주요 경제 이벤트 여부"
    )

    class Meta:
        verbose_name = "경제 뉴스"
        verbose_name_plural = "경제 뉴스"

        ordering = ["-published_at", "-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    impact__in=[
                        "STRONG",
                        "WEAK",
                        "NEUTRAL",
                        "UNCERTAIN"
                    ]
                ),
                name="news_impact_valid"
            )
        ]

    def __str__(self):
        return self.title


class DailyBriefing(models.Model):

    # 브리핑 기준 날짜
    briefing_date = models.DateField(
        unique=True,
        verbose_name="브리핑 날짜"
    )

    # AI 종합 브리핑 제목
    title = models.CharField(
        max_length=300,
        verbose_name="브리핑 제목"
    )

    # AI 종합 경제 동향
    summary = models.TextField(
        verbose_name="종합 경제 동향"
    )

    # 주요 경제 키워드
    keywords = models.JSONField(
        default=list,
        blank=True,
        verbose_name="주요 경제 키워드"
    )

    # 뉴스 분석 대상 시작 시각
    period_start = models.DateTimeField(
        verbose_name="분석 시작 시간"
    )

    # 뉴스 분석 대상 종료 시각
    period_end = models.DateTimeField(
        verbose_name="분석 종료 시간"
    )

    # 분석에 포함된 전체 뉴스 건수
    news_count = models.PositiveIntegerField(
        verbose_name="분석 뉴스 수"
    )

    # 엔화 강세 요인 뉴스 건수
    strong_count = models.PositiveIntegerField(
        default=0,
        verbose_name="강세 요인 뉴스 수"
    )

    # 엔화 약세 요인 뉴스 건수
    weak_count = models.PositiveIntegerField(
        default=0,
        verbose_name="약세 요인 뉴스 수"
    )

    # 중립적 요인 뉴스 건수
    neutral_count = models.PositiveIntegerField(
        default=0,
        verbose_name="중립 요인 뉴스 수"
    )

    # 영향 불확실 뉴스 건수
    uncertain_count = models.PositiveIntegerField(
        default=0,
        verbose_name="영향 불확실 뉴스 수"
    )

    # 브리핑에 활용된 뉴스 목록
    news = models.ManyToManyField(
        News,
        related_name="briefings",
        verbose_name="분석 대상 뉴스"
    )

    # 생성 당시 미반영 뉴스 메타데이터 (기존 브리핑은 기록 없음)
    omitted_news = models.JSONField(
        null=True, blank=True, default=None,
        verbose_name="생성 당시 미반영 뉴스",
    )

    @property
    def unresolved_count(self):
        return sum(item["kind"] == "unresolved" for item in (self.omitted_news or []))

    @property
    def excluded_count(self):
        return sum(item["kind"] == "excluded" for item in (self.omitted_news or []))

    # 브리핑 실제 생성 시간
    generated_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="브리핑 생성 시간"
    )

    class Meta:
        ordering = ["-briefing_date"]

        verbose_name = "일별 경제 브리핑"
        verbose_name_plural = "일별 경제 브리핑"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    period_start__lt=models.F("period_end")
                ),
                name="briefing_valid_period"
            ),

            models.CheckConstraint(
                condition=models.Q(news_count__gt=0),
                name="briefing_positive_news_count"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    news_count=(
                        models.F("strong_count")
                        + models.F("weak_count")
                        + models.F("neutral_count")
                        + models.F("uncertain_count")
                    )
                ),
                name="briefing_valid_impact_counts"
            ),
        ]

    def __str__(self):
        return f"{self.briefing_date} - {self.title}"


class AIRequestBudget(models.Model):
    """
    날짜별 AI API 요청 예약량을 관리한다.
    """

    day = models.DateField(
        unique=True,
    )

    reserved_attempts = models.PositiveIntegerField(
        default=0,
    )

    class Meta:

        ordering = ["-day"]

    def __str__(self):

        return (
            f"{self.day}: "
            f"{self.reserved_attempts}"
        )


class RAGRequestBudget(models.Model):

    day = models.DateField(unique=True)

    reserved_questions = models.PositiveIntegerField(
        default=0
    )

    def __str__(self):
        return f"{self.day}: {self.reserved_questions}"