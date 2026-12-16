class NewsCollectionError(Exception):
    """뉴스 수집 과정에서 발생하는 기본 예외."""
    pass


class NewsSourceError(NewsCollectionError):
    """등록되지 않았거나 비활성화된 뉴스 제공처 예외."""
    pass


class NewsHTTPError(NewsCollectionError):
    """외부 뉴스 HTTP 통신 예외."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class NewsFeedError(NewsCollectionError):
    """RSS 응답 검증 및 파싱 예외."""
    pass


class NewsDataError(NewsCollectionError):
    """뉴스 데이터 정규화 및 검증 예외."""
    pass


# ==================================================
# AI 분석 관련 예외
# ==================================================

class AIAnalysisError(Exception):
    """
    AI 분석 관련 최상위 예외.
    """

    pass


class AIConfigurationError(AIAnalysisError):
    """
    API Key 또는 AI 모델 설정 오류.
    """

    pass


class AIAuthenticationError(AIAnalysisError):
    """
    Gemini API 인증 및 접근 권한 오류.
    """

    pass


class AIRateLimitError(AIAnalysisError):
    """
    Gemini API 사용량 제한 오류.
    """

    pass


class AIRequestError(AIAnalysisError):
    """
    Gemini API 요청 오류.
    """

    pass


class AITransientError(AIRequestError):
    """
    제한적으로 재시도할 수 있는 일시적인 오류.
    """

    pass


class AITimeoutError(AIRequestError):
    """
    Gemini API 요청 시간 초과.
    """

    pass


class AIResponseError(AIAnalysisError):
    """
    Gemini 응답 및 데이터 검증 오류.
    """

    pass

class AIArticlePolicyError(AIAnalysisError):
    """
    뉴스 원문 이용 정책에 부합하지 않는 경우.
    """

    pass


class AIArticleFetchError(AIAnalysisError):
    """
    공식 뉴스 원문 수집에 실패한 경우.
    """

    pass


class AIBudgetExceededError(AIAnalysisError):
    """
    일별 AI 요청 예산을 초과한 경우.
    """

    pass