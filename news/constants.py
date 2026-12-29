import os
import re

# HTTP 요청 설정
NEWS_REQUEST_TIMEOUT = 15
NEWS_CONNECT_TIMEOUT = 5

# 최대 RSS 응답 크기: 2MB
NEWS_MAX_RESPONSE_SIZE = 2 * 1024 * 1024

NEWS_USER_AGENT = "JPY-Insight/1.0 (Educational Project)"

# 뉴스 수집 주기
NEWS_COLLECTION_INTERVAL_MINUTES = 30

# 뉴스 수집 대상 기간
NEWS_LOOKBACK_DAYS = 30

# 일별 브리핑 분석 대상 기간
BRIEFING_LOOKBACK_HOURS = 24


# 환율과 직접 관련된 일본 재무성 국제금융 발표 경로
# (환율 개입 실적, 외환보유액, 국제금융 회의, 통화스와프,
#  주간 증권투자, 세관 사이트의 월간 무역통계 속보)
MOF_ARTICLE_PATH = re.compile(
    r"/toukei/shinbun/trade-st_e/(\d{4})/\1\d{2}4e\.html"
    r"|/english/policy/international_policy/reference/"
    r"itn_transactions_in_securities/week\.pdf"
    r"|/english/policy/international_policy/"
    r"(?:reference/(?:feio|official_reserve_assets)"
    r"|convention|financial_cooperation_in_asia)/"
    r"(?:[A-Za-z0-9_-]+/)*"
    r"(?!index\.)[A-Za-z0-9_-]+\.html?",
    re.ASCII,
)

# 미국 경제분석국의 전국 단위 물가·성장·무역 발표 경로
# (주·카운티별 통계 및 연간 부가 통계 제외)
BEA_ARTICLE_PATH = re.compile(
    r"/news/\d{4}/"
    r"(?:personal-income-and-outlays"
    r"|(?:gdp|gross-domestic-product)-"
    r"(?:advance|initial|second|third|updated|\d)"
    r"|us-international-trade-goods-and-services"
    r"|us-international-transactions)"
    r"[a-z0-9-]*",
    re.ASCII,
)


# 화면에 표시하는 기관 이름
# (통계 화면의 static/js/analytics.js에도 같은 이름을 사용)
NEWS_SOURCE_LABELS = {
    "Bank of Japan": "일본은행 (BOJ)",
    "Federal Reserve": "미국 연준 (Fed)",
    "Bank of Korea": "한국은행 (BOK)",
    "Ministry of Finance Japan": "일본 재무성 (MOF)",
    "Bureau of Economic Analysis": "미국 경제분석국 (BEA)",
    "Bureau of Labor Statistics": "미국 노동통계국 (BLS)",
}


# ==================================================
# 뉴스 제공처 설정
# ==================================================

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

    # 한국은행 통화정책 RSS 활성화
    "BOK_MONETARY": {
        "name": "Bank of Korea",
        "url": (
            "https://www.bok.or.kr/portal/bbs/"
            "P0000559/news.rss?menuNo=200690"
        ),
        "language": "ko",
        "enabled": True,
        "collect_excerpt": False,
        "analysis_candidate": False,
    },

    # 한국은행 금융외환시장 RSS 활성화
    "BOK_FOREIGN_EXCHANGE": {
        "name": "Bank of Korea",
        "url": (
            "https://www.bok.or.kr/portal/bbs/"
            "B0000348/news.rss?menuNo=201109"
        ),
        "language": "ko",
        "enabled": True,
        "collect_excerpt": False,
        "analysis_candidate": False,
    },

    # 일본 재무성: 국채 입찰 등을 제외하고 국제금융 자료만 수집
    "MOF_INTERNATIONAL": {
        "name": "Ministry of Finance Japan",
        "url": "https://www.mof.go.jp/english/news.rss",
        "language": "en",
        "enabled": True,
        "collect_excerpt": False,
        "analysis_candidate": True,
        "article_path": MOF_ARTICLE_PATH,
    },

    # 미국 경제분석국: 전국 단위 주요 지표만 수집
    "BEA_NEWS": {
        "name": "Bureau of Economic Analysis",
        "url": "https://apps.bea.gov/rss/rss.xml",
        "language": "en",
        "enabled": True,
        "collect_excerpt": True,
        "analysis_candidate": True,
        "article_path": BEA_ARTICLE_PATH,
    },
}


# ==================================================
# 엔화 및 경제 관련 키워드
# ==================================================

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

        # 엔화 관련 추가 키워드
        "exchange rates",
        "carry trade",
        "currency swap",
        "swap arrangement",

        "엔화",
        "환율",
        "원화",
        "외환시장",
        "외환 개입",

        "엔저",
        "엔고",
        "원/엔",
        "엔/원",
        "엔/달러",
        "달러/엔",
        "엔캐리",
        "엔 캐리",
        "통화스와프",
        "통화스왑",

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

        # 통화정책 관련 추가 키워드
        "monetary policy meeting",
        "outlook report",
        "policy board",
        "summary of opinions",
        "money market operations",

        # 일본은행 총재 및 부총재 연설
        "speech by governor",
        "speech by deputy governor",

        "통화정책",
        "기준금리",
        "금리 인상",
        "금리 인하",
        "금융통화위원회",
        "금융통화위원회 의사록",
        "통화정책방향",

        "金融政策",
        "政策金利",
        "利上げ",
        "利下げ",
        "金融政策決定会合",
        "主な意見",
    ),

    "inflation": (
        "inflation",
        "deflation",
        "consumer price",
        "consumer prices",
        "cpi",
        "producer price",
        "goods price index",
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

        # 경제성장 및 경기 동향 추가 키워드
        "business conditions",
        "business sentiment",
        "industrial production",
        "economic assessment",
        "economic projections",
        "u.s. economy",
        "japanese economy",
        "productivity",
        "real exports",

        "경제성장",
        "경제 전망",
        "경기 전망",
        "경기 침체",
        "경제 동향",
        "기업경기",
        "경제전망",
        "경기동향",

        "国内総生産",
        "景気",
        "短観",
        "景気判断",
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

        # 금융시장 관련 추가 키워드
        "financial system",
        "financial conditions",
        "financial and foreign exchange",

        # 엔화 금리에 영향을 주는 일본 국채 시장
        "jgb",

        "국채",
        "채권금리",
        "금융시장",
        "금융안정",
        "안전자산",
        "금융외환시장",
        "금융·외환시장",
        "금융시장 동향",

        "国債",
        "金融市場",
        "金融安定",
        "金融システム",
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
    "MOF_INTERNATIONAL",
    "BEA_NEWS",
}


# ==================================================
# 뉴스 데이터 정규화 설정
# ==================================================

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


# ==================================================
# 뉴스 자동 수집 스케줄러 설정
# ==================================================

NEWS_SCHEDULER_JOB_ID = "collect_news"

NEWS_SCHEDULER_MAX_INSTANCES = 1

NEWS_SCHEDULER_WORKERS = 1

NEWS_SCHEDULER_MISFIRE_GRACE_TIME = 300


# ==================================================
# Gemini AI 분석 설정
# ==================================================

AI_REQUEST_TIMEOUT_MS = 60_000

AI_MAX_ATTEMPTS = 2

AI_RETRY_DELAY_SECONDS = 2

AI_TEMPERATURE = 0.2

AI_MAX_OUTPUT_TOKENS = 4096

AI_MAX_INPUT_CHARS = 100_000

# PDF 분석용 최대 원문 길이
AI_PDF_MAX_CHARS = 80_000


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

AI_NEWS_BATCH_LIMIT = 10

AI_NEWS_SCAN_LIMIT = 20

AI_DAILY_REQUEST_LIMIT = 32

AI_BRIEFING_RESERVED_ATTEMPTS = AI_MAX_ATTEMPTS

AI_ARTICLE_MIN_CHARS = 200

AI_ARTICLE_MAX_CHARS = 35_000

AI_ARTICLE_MAX_RESPONSE_SIZE = 2 * 1024 * 1024

AI_ANALYSIS_LOCK_FILENAME = ".ai-analysis.lock"

# 이용 조건 또는 본문 부족으로 최종 제외한 뉴스의 메시지
FINAL_SKIP_NOTE = (
    "원문 이용 정책 또는 분석 정보 조건 미충족"
)


# AI 분석을 허용하는 미국 연준 공식 연설문 경로
# 연준 자료는 별도 표시가 없으면 자유롭게 이용할 수 있으며,
# 이용 제한 표시가 있는 원문은 본문 추출 단계에서 제외한다.
FED_SPEECH_PATH = re.compile(
    r"/newsevents/speech/"
    r"[a-z]+\d{8}[a-z]\d*\.htm",
    re.ASCII,
)

# ==================================================
# 기관별 AI 원문 분석 이용 정책
# ==================================================

AI_ANALYSIS_SOURCE_POLICY = {
    "Federal Reserve": True,
    "Bank of Japan": (
        os.getenv("BOJ_AI_ENABLED", "false").lower() == "true"
    ),
    "Bank of Korea": (
        os.getenv("BOK_AI_ENABLED", "false").lower() == "true"
    ),

    # 공공데이터 이용규칙(PDL1.0): 출처와 가공 사실 표시 필요
    "Ministry of Finance Japan": True,

    # 별도 표시가 없으면 퍼블릭 도메인
    "Bureau of Economic Analysis": True,
}


# 개별적으로 AI 이용 범위를 확인한 일본은행 자료
BOJ_APPROVED_ARTICLE_URLS = frozenset()

# 일본은행 연구 논문(Working Paper, BOJ Review 등) 경로
BOJ_RESEARCH_PAPER_PATH = "/en/research/wps_rev/"

# 본문 전체를 분석하는 일본은행 주요 자료 경로
BOJ_FULL_TEXT_PATH = re.compile(
    r"/en/(?:"
    # 금융정책결정 (국채 매입 일정과 참고 자료는 제외)
    r"mopo/mpmdeci/(?:mpr|state)_\d{4}/k\d{6}a"
    # 금융정책회의 주요 의견과 의사록
    r"|mopo/mpmsche_minu/(?:opinion_\d{4}/opi|minu_\d{4}/g)\d{6}"
    # 총재·부총재·심의위원 연설
    r"|about/press/koen_\d{4}/ko\d{6}[a-z]"
    # 기업물가지수와 기업서비스물가지수
    r"|statistics/pi/(?:cgpi_release/cgpi|cspi_release/sppi)\d{4}"
    r")\.(?:pdf|htm)"
)


# 개별적으로 AI 이용 범위를 확인한 한국은행 자료
BOK_APPROVED_ARTICLE_URLS = frozenset()


# ==================================================
# 일별 AI 경제 브리핑 스케줄러 설정
# ==================================================

AI_DAILY_SCHEDULER_JOB_ID = "daily_ai_briefing"

AI_DAILY_MISFIRE_GRACE_TIME = 3600


# ==================================================
# PDF 경제자료 처리 설정
# ==================================================

# 최대 PDF 다운로드 크기: 10MB
AI_PDF_MAX_RESPONSE_SIZE = 10 * 1024 * 1024

# 일반 PDF 처리 기준 페이지 수
AI_PDF_STANDARD_PAGES = 30

# 최대 PDF 분석 페이지 수
AI_PDF_MAX_PAGES = 100

# HTML 페이지 내 최대 PDF 처리 개수
AI_PDF_MAX_ATTACHMENTS = 2

# 지원하는 PDF Content-Type
AI_PDF_CONTENT_TYPES = frozenset({
    "application/pdf",
    "application/octet-stream",
})

# 공식 PDF 다운로드 최대 Redirect 횟수
AI_DOCUMENT_MAX_REDIRECTS = 3

# Redirect 허용 HTTP 상태 코드
AI_DOCUMENT_REDIRECT_STATUS_CODES = frozenset({
    301,
    302,
    303,
    307,
    308,
})