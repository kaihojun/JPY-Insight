# HTTP 요청 설정
NEWS_REQUEST_TIMEOUT = 15
NEWS_CONNECT_TIMEOUT = 5

# 최대 RSS 응답 크기: 2MB
NEWS_MAX_RESPONSE_SIZE = 2 * 1024 * 1024

NEWS_USER_AGENT = "JPY-Insight/1.0 (Educational Project)"

# 뉴스 수집 주기
NEWS_COLLECTION_INTERVAL_MINUTES = 30

# 뉴스 수집 대상 기간
NEWS_LOOKBACK_DAYS = 7

# 일별 브리핑 분석 대상 기간
BRIEFING_LOOKBACK_HOURS = 24


# 뉴스 제공처 설정
NEWS_SOURCES = {
    "BOJ": {
        "name": "Bank of Japan",
        "url": "https://www.boj.or.jp/en/rss/whatsnew.xml",
        "language": "en",
        "enabled": True,
        "collect_excerpt": False,
        "analysis_candidate": False,
    },

    "FED_MONETARY": {
        "name": "Federal Reserve",
        "url": (
            "https://www.federalreserve.gov/feeds/"
            "press_monetary.xml"
        ),
        "language": "en",
        "enabled": True,
        "collect_excerpt": True,
        "analysis_candidate": True,
    },

    "FED_SPEECHES": {
        "name": "Federal Reserve",
        "url": (
            "https://www.federalreserve.gov/feeds/"
            "speeches.xml"
        ),
        "language": "en",
        "enabled": True,
        "collect_excerpt": True,
        "analysis_candidate": True,
    },

    "BLS_CPI": {
        "name": "Bureau of Labor Statistics",
        "url": "https://www.bls.gov/feed/cpi.rss",
        "language": "en",
        "enabled": False,
        "collect_excerpt": True,
        "analysis_candidate": True,
    },

    "BLS_EMPLOYMENT": {
        "name": "Bureau of Labor Statistics",
        "url": "https://www.bls.gov/feed/empsit.rss",
        "language": "en",
        "enabled": False,
        "collect_excerpt": True,
        "analysis_candidate": True,
    },

    "BOK_MONETARY": {
        "name": "Bank of Korea",
        "url": (
            "https://www.bok.or.kr/portal/bbs/"
            "P0000559/news.rss?menuNo=200690"
        ),
        "language": "ko",
        "enabled": False,
        "collect_excerpt": False,
        "analysis_candidate": False,
    },

    "BOK_FOREIGN_EXCHANGE": {
        "name": "Bank of Korea",
        "url": (
            "https://www.bok.or.kr/portal/bbs/"
            "B0000348/news.rss?menuNo=201109"
        ),
        "language": "ko",
        "enabled": False,
        "collect_excerpt": False,
        "analysis_candidate": False,
    },
}

# 엔화 및 경제 관련 키워드
ECONOMIC_KEYWORDS = {
    "foreign_exchange": (
        "yen",
        "jpy",
        "usd/jpy",
        "jpy/krw",
        "exchange rate",
        "foreign exchange",
        "forex",
        "currency intervention",
        "currency market",
        "엔화",
        "환율",
        "원화",
        "외환시장",
        "외환 개입",
        "円相場",
        "為替",
        "円高",
        "円安",
        "為替介入",
    ),

    "monetary_policy": (
        "monetary policy",
        "interest rate",
        "interest rates",
        "policy rate",
        "rate hike",
        "rate cut",
        "fomc",
        "quantitative easing",
        "quantitative tightening",
        "discount rate",
        "통화정책",
        "기준금리",
        "금리 인상",
        "금리 인하",
        "금융통화위원회",
        "金融政策",
        "政策金利",
        "利上げ",
        "利下げ",
    ),

    "inflation": (
        "inflation",
        "deflation",
        "consumer price",
        "consumer prices",
        "cpi",
        "producer price",
        "pce",
        "물가",
        "인플레이션",
        "소비자물가",
        "생산자물가",
        "物価",
        "消費者物価",
        "インフレ",
    ),

    "economic_growth": (
        "gdp",
        "economic growth",
        "economic outlook",
        "economic activity",
        "economic conditions",
        "tankan",
        "recession",
        "gross domestic product",
        "경제성장",
        "경제 전망",
        "경기 전망",
        "경기 침체",
        "경제 동향",
        "国内総生産",
        "景気",
        "短観",
    ),

    "employment": (
        "employment",
        "unemployment",
        "payroll",
        "payrolls",
        "labor market",
        "labour market",
        "wage",
        "wages",
        "고용",
        "실업률",
        "임금",
        "노동시장",
        "雇用",
        "失業率",
        "賃金",
    ),

    "financial_market": (
        "bond yield",
        "government bonds",
        "treasury yield",
        "financial stability",
        "financial market",
        "financial markets",
        "safe haven",
        "market operations",
        "국채",
        "채권금리",
        "금융시장",
        "금융안정",
        "안전자산",
        "国債",
        "金融市場",
        "金融安定",
    ),
}


# 경제 분석과 직접 관련 없는 공지성 게시물
EXCLUDED_NEWS_KEYWORDS = (
    "recruitment",
    "career opportunities",
    "job opening at",
    "job vacancy at",
    "website maintenance",
    "system maintenance",
    "website renewal",
    "procurement notice",
    "채용 공고",
    "직원 채용",
    "홈페이지 점검",
    "시스템 점검",
    "입찰 공고",
    "採用情報",
    "職員募集",
    "システムメンテナンス",
)


# 경제 분야가 명확하게 지정된 전용 RSS
ECONOMIC_FEED_SOURCES = {
    "FED_MONETARY",
    "BLS_CPI",
    "BLS_EMPLOYMENT",
    "BOK_MONETARY",
    "BOK_FOREIGN_EXCHANGE",
}

# News 모델 필드 최대 길이
NEWS_TITLE_MAX_LENGTH = 300
NEWS_SOURCE_MAX_LENGTH = 150
NEWS_URL_MAX_LENGTH = 2048


# URL 중복 판단에 불필요한 추적용 파라미터
TRACKING_QUERY_PREFIXES = (
    "utm_",
)

TRACKING_QUERY_PARAMETERS = {
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "_ga",
    "mc_cid",
    "mc_eid",
}

# 뉴스 자동 수집 스케줄러 설정
NEWS_SCHEDULER_JOB_ID = "collect_news"

NEWS_SCHEDULER_MAX_INSTANCES = 1

NEWS_SCHEDULER_WORKERS = 1

NEWS_SCHEDULER_MISFIRE_GRACE_TIME = 300

# ==================================================
# Gemini AI 분석 설정
# ==================================================

AI_REQUEST_TIMEOUT_MS = 30_000

AI_MAX_ATTEMPTS = 2

AI_RETRY_DELAY_SECONDS = 2

AI_TEMPERATURE = 0.2

AI_MAX_OUTPUT_TOKENS = 4096

AI_MAX_INPUT_CHARS = 60_000


# 재시도 가능한 HTTP 상태 코드
AI_RETRYABLE_STATUS_CODES = frozenset({
    500,
    502,
    503,
    504,
})

# ==================================================
# AI 뉴스 분석 Service 설정
# ==================================================

AI_NEWS_BATCH_LIMIT = 5

AI_NEWS_SCAN_LIMIT = 20

AI_DAILY_REQUEST_LIMIT = 12

AI_BRIEFING_RESERVED_ATTEMPTS = AI_MAX_ATTEMPTS

AI_ARTICLE_MIN_CHARS = 200

AI_ARTICLE_MAX_CHARS = 35_000

AI_ARTICLE_MAX_RESPONSE_SIZE = 2 * 1024 * 1024

AI_ANALYSIS_LOCK_FILENAME = ".ai-analysis.lock"


# 미국 연준 연설 중 개별 이용 범위를 확인한 URL
FED_APPROVED_SPEECH_URLS = frozenset({
    (
        "https://www.federalreserve.gov"
        "/newsevents/speech/bowman20261215a.htm"
    ),
})

# ==================================================
# 일별 AI 경제 브리핑 스케줄러 설정
# ==================================================

AI_DAILY_SCHEDULER_JOB_ID = "daily_ai_briefing"

AI_DAILY_MISFIRE_GRACE_TIME = 3600