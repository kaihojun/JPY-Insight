import re

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import (
    urlsplit,
    urlunsplit,
    unquote_plus,
)

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from .models import News

from .constants import (
    NEWS_SOURCES,
    NEWS_LOOKBACK_DAYS,
    NEWS_TITLE_MAX_LENGTH,
    NEWS_SOURCE_MAX_LENGTH,
    NEWS_URL_MAX_LENGTH,
    TRACKING_QUERY_PREFIXES,
    TRACKING_QUERY_PARAMETERS,
)

from .exceptions import NewsDataError


class NewsHTMLParser(HTMLParser):
    """HTML 데이터를 평문으로 변환하는 파서."""

    BLOCK_TAGS = {
        "p", "div", "br", "li", "ul", "ol",
        "table", "tr", "td", "th",
        "h1", "h2", "h3", "h4", "h5", "h6",
    }

    IGNORED_TAGS = {
        "script",
        "style",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)

        self.parts = []
        self.ignored_tag = None

    def handle_starttag(self, tag, attrs):

        if self.ignored_tag:
            return

        if tag in self.IGNORED_TAGS:
            self.ignored_tag = tag
            self.parts.append(" ")

        elif tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):

        if self.ignored_tag:

            if tag == self.ignored_tag:
                self.ignored_tag = None
                self.parts.append(" ")

            return

        if tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data):

        if not self.ignored_tag:
            self.parts.append(data)

    def get_text(self):

        return "".join(self.parts)


def clean_html_text(value):
    """HTML 태그 및 불필요한 공백 제거."""

    if not isinstance(value, str):
        return ""

    parser = NewsHTMLParser()

    parser.feed(value)
    parser.close()

    text = parser.get_text()

    # NULL 문자 제거
    text = text.replace("\x00", "")

    # 연속된 공백, 줄바꿈, 탭 정리
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def normalize_url(value):
    """원문 URL 검증 및 추적용 파라미터 제거."""

    if not isinstance(value, str):
        raise NewsDataError(
            "뉴스 원문 URL 형식이 올바르지 않습니다."
        )

    url = value.strip()

    if not url:
        raise NewsDataError(
            "뉴스 원문 URL이 없습니다."
        )

    # URL 내부 공백 및 제어 문자 검사
    if any(
        char.isspace()
        or ord(char) < 32
        or ord(char) == 127
        for char in url
    ):
        raise NewsDataError(
            "URL에 허용되지 않는 문자가 포함되어 있습니다."
        )

    if "\\" in url:
        raise NewsDataError(
            "올바르지 않은 URL입니다."
        )

    try:
        parsed = urlsplit(url)

        # 잘못된 포트 번호 검사
        _ = parsed.port

    except ValueError as error:
        raise NewsDataError(
            "URL 파싱에 실패했습니다."
        ) from error

    if parsed.scheme.lower() not in ("http", "https"):
        raise NewsDataError(
            "HTTP 또는 HTTPS URL만 허용됩니다."
        )

    if not parsed.hostname:
        raise NewsDataError(
            "URL에 호스트 정보가 없습니다."
        )

    # 사용자 인증 정보가 포함된 URL 제외
    if (
        parsed.username is not None
        or parsed.password is not None
    ):
        raise NewsDataError(
            "인증 정보가 포함된 URL은 허용되지 않습니다."
        )

    query_parts = []

    for part in parsed.query.split("&"):

        if not part:
            continue

        key = unquote_plus(
            part.partition("=")[0]
        ).casefold()

        if key in TRACKING_QUERY_PARAMETERS:
            continue

        if key.startswith(TRACKING_QUERY_PREFIXES):
            continue

        query_parts.append(part)

    normalized_url = urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path,
            "&".join(query_parts),
            parsed.fragment,
        )
    )

    if len(normalized_url) > NEWS_URL_MAX_LENGTH:
        raise NewsDataError(
            "뉴스 원문 URL 최대 길이를 초과했습니다."
        )

    validator = URLValidator(
        schemes=["http", "https"]
    )

    try:
        validator(normalized_url)

    except ValidationError as error:
        raise NewsDataError(
            "유효하지 않은 뉴스 원문 URL입니다."
        ) from error

    return normalized_url


def normalize_published_at(item):
    """RSS 발행 날짜를 UTC datetime으로 변환."""

    raw_date = item.get("published_raw", "")

    if not isinstance(raw_date, str):
        return None

    raw_date = raw_date.strip()

    if not raw_date:
        return None

    parsed_date = None

    # ISO 8601 형식 처리
    try:
        parsed_date = datetime.fromisoformat(
            raw_date
        )

    except ValueError:
        pass

    # RSS의 RFC 날짜 형식 처리
    if parsed_date is None:

        try:
            parsed_date = parsedate_to_datetime(
                raw_date
            )

        except (
            ValueError,
            TypeError,
            OverflowError,
        ):
            return None

    # 시간대 정보가 없는 경우 임의로 추정하지 않음
    if (
        parsed_date is None
        or parsed_date.tzinfo is None
        or parsed_date.utcoffset() is None
    ):
        return None

    try:
        return parsed_date.astimezone(
            timezone.utc
        )

    except (ValueError, OverflowError):
        return None


def is_within_collection_window(
    published_at,
    now=None,
):
    """최근 뉴스 수집 기간에 해당하는지 검사."""

    if now is None:
        now = datetime.now(timezone.utc)

    if (
        not isinstance(now, datetime)
        or now.utcoffset() is None
    ):
        raise NewsDataError(
            "기준 시각에 시간대 정보가 필요합니다."
        )

    # 발행일이 없는 뉴스는 저장 가능
    # 단, 일별 브리핑에서는 제외할 예정
    if published_at is None:
        return True

    if (
        not isinstance(published_at, datetime)
        or published_at.utcoffset() is None
    ):
        raise NewsDataError(
            "유효하지 않은 뉴스 발행 시각입니다."
        )

    cutoff = now - timedelta(
        days=NEWS_LOOKBACK_DAYS
    )

    # 미래 날짜 및 최근 7일 이전 데이터 제외
    return cutoff <= published_at <= now


def get_initial_analysis_state(
    source,
    title,
    source_excerpt,
    analysis_approved=False,
):
    """AI 분석 허용 여부 및 초기 상태 결정."""

    # 제공처 정책 및 개별 자료의 이용 범위 확인
    if (
        not source["analysis_candidate"]
        or analysis_approved is not True
    ):
        return {
            "analysis_allowed": False,
            "analysis_status": (
                News.AnalysisStatus.SKIPPED
            ),
            "analysis_note": (
                "AI 분석 이용 허용 범위 미확인"
            ),
        }

    # 이용은 허용되지만 설명문이 없는 경우
    if not source_excerpt:
        return {
            "analysis_allowed": True,
            "analysis_status": (
                News.AnalysisStatus.SKIPPED
            ),
            "analysis_note": (
                "뉴스 설명문 부족"
            ),
        }

    # 설명문이 제목과 동일한 경우
    if (
        source_excerpt.casefold()
        == title.casefold()
    ):
        return {
            "analysis_allowed": True,
            "analysis_status": (
                News.AnalysisStatus.SKIPPED
            ),
            "analysis_note": (
                "뉴스 제목 외 추가 정보 없음"
            ),
        }

    return {
        "analysis_allowed": True,
        "analysis_status": (
            News.AnalysisStatus.PENDING
        ),
        "analysis_note": "",
    }


def normalize_boj_url(url: str) -> str:
    """일본은행 공식 HTTP URL을 HTTPS로 정규화한다."""

    if not isinstance(url, str):
        return url

    url = url.strip()

    if not url:
        return url

    # 비정상 URL은 기존 검증 정책에 맡긴다.
    if "\\" in url or any(
        character.isspace()
        or ord(character) < 32
        or ord(character) == 127
        for character in url
    ):
        return url

    try:

        parsed = urlsplit(url)

        # 일본은행 공식 도메인만 허용
        if parsed.netloc.lower() not in {
            "www.boj.or.jp",
            "boj.or.jp",
        }:

            return url

        # HTTP인 경우에만 HTTPS로 변환
        if parsed.scheme.lower() != "http":

            return url

        return urlunsplit((
            "https",
            parsed.netloc,
            parsed.path,
            parsed.query,
            parsed.fragment,
        ))

    except ValueError:

        return url



def normalize_news_item(
    item,
    *,
    analysis_approved=False,
):
    """RSS 뉴스를 DB 저장용 데이터로 변환."""

    if not isinstance(item, dict):
        raise NewsDataError(
            "뉴스 데이터 형식이 올바르지 않습니다."
        )

    source_key = item.get("source_key")

    if not isinstance(source_key, str):
        raise NewsDataError(
            "뉴스 제공처 정보가 없습니다."
        )

    source = NEWS_SOURCES.get(source_key)

    if source is None:
        raise NewsDataError(
            f"등록되지 않은 제공처: {source_key}"
        )

    if not source["enabled"]:
        raise NewsDataError(
            f"비활성화된 제공처: {source_key}"
        )

    title = clean_html_text(
        item.get("title", "")
    )

    # 필수 제목 검증
    if not title:
        raise NewsDataError(
            "뉴스 제목이 없습니다."
        )

    if len(title) > NEWS_TITLE_MAX_LENGTH:
        raise NewsDataError(
            "뉴스 제목 최대 길이를 초과했습니다."
        )

    source_name = clean_html_text(
        source["name"]
    )

    if (
        not source_name
        or len(source_name) > NEWS_SOURCE_MAX_LENGTH
    ):
        raise NewsDataError(
            "뉴스 출처 정보가 올바르지 않습니다."
        )

    source_url = normalize_url(
        item.get("source_url", "")
    )

    # 일본은행 공식 HTTP URL을 HTTPS로 정규화
    if source_name == "Bank of Japan":

        source_url = normalize_boj_url(
            source_url
        )

    source_excerpt = ""

    # 설명문 수집이 허용된 제공처만 처리
    if source["collect_excerpt"]:

        source_excerpt = clean_html_text(
            item.get("source_excerpt", "")
        )

    published_at = normalize_published_at(
        item
    )

    analysis_state = get_initial_analysis_state(
        source=source,
        title=title,
        source_excerpt=source_excerpt,
        analysis_approved=analysis_approved,
    )

    return {
        "title": title,
        "source": source_name,
        "source_url": source_url,
        "source_excerpt": source_excerpt,
        "published_at": published_at,

        # 아직 분석되지 않은 뉴스
        "title_ko": "",
        "summary": "",
        "category": "",
        "keywords": [],
        "analysis": "",
        "impact": News.Impact.UNCERTAIN,
        "analyzed_at": None,

        # 경제 이벤트 연동을 위한 초기값
        "event_date": None,
        "is_key_event": False,

        **analysis_state,
    }