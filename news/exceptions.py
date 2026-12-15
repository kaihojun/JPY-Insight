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