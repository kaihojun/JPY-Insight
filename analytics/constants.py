from exchange.constants import CHART_PERIODS, FRANKFURTER_SOURCE

DEFAULT_ANALYTICS_PERIOD = "1y"
ANALYTICS_PERIODS = tuple(CHART_PERIODS)
ANALYTICS_SOURCE = FRANKFURTER_SOURCE

# 맨 위에 보여 줄 발표: 일본을 먼저, 나머지는 그 외 국가
HIGHLIGHT_COUNT = 3
HIGHLIGHT_JAPAN_COUNT = 2
JAPAN_SOURCES = ("Bank of Japan", "Ministry of Finance Japan")

# 매일·매주 나오는 정기 자료는 AI 판단과 관계없이 주요 이벤트에서 제외
ROUTINE_REPORTS = (
    ("Bank of Korea", "일일 금융외환시장 동향"),
    ("Ministry of Finance Japan",
     "International Transactions in Securities (Weekly"),
)

# 엔화 환율과 관련이 적어 주요 이벤트에서 제외하는 자료 (제목에 포함된 말)
MINOR_REPORTS = (
    ("Bank of Japan", "Services Producer Price Index"),
    ("Ministry of Finance Japan", "International Reserves/Foreign Currency Liquidity"),
    ("Bank of Korea", "금융안정보고서"),
    ("Bank of Korea", "통화신용정책 운영방향"),
    ("Federal Reserve", "discount rate meetings"),
    ("Bureau of Economic Analysis", "U.S. International Trade in Goods"),
    ("Bureau of Economic Analysis", "U.S. International Transactions"),
)

# 연준 인사의 개별 연설도 제외 (금리 결정과 의사록은 표시)
FED_SPEECH_PREFIX = "/newsevents/speech/"
