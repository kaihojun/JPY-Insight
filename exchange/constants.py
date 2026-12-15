from decimal import Decimal


# API 기본 주소
FRANKFURTER_BASE_URL = "https://api.frankfurter.dev/v2"

TWELVE_DATA_BASE_URL = "https://api.twelvedata.com"


# 통화 설정
BASE_CURRENCY = "JPY"

QUOTE_CURRENCY = "KRW"

CURRENCY_PAIR = f"{BASE_CURRENCY}/{QUOTE_CURRENCY}"


# 환율 변환 기준
RATE_UNIT = Decimal("100")

RATE_PRECISION = Decimal("0.0001")


# HTTP 요청 제한 시간(초)
API_TIMEOUT = 30


# 데이터 수집 출처
FRANKFURTER_SOURCE = "Frankfurter"

TWELVE_DATA_SOURCE = "Twelve Data"

# 시장 환율 최신성 판단 기준
MARKET_RATE_STALE_SECONDS = 300


# 시장 환율 데이터 상태
RATE_STATUS_FRESH = "FRESH"

RATE_STATUS_STALE = "STALE"

RATE_STATUS_UNAVAILABLE = "UNAVAILABLE"

# 기간별 환율 조회 설정

DEFAULT_CHART_PERIOD = "1m"

CHART_PERIODS = {
    "1m": 1,
    "3m": 3,
    "6m": 6,
    "1y": 12,
    "5y": 60
}

# 환율 변동률 정밀도
RATE_CHANGE_PERCENT_PRECISION = Decimal("0.01")


# 환율 등락 방향
RATE_DIRECTION_UP = "UP"

RATE_DIRECTION_DOWN = "DOWN"

RATE_DIRECTION_FLAT = "FLAT"