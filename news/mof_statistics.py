"""일본 재무성의 월간 무역통계와 주간 증권투자 통계 처리."""

import re

from datetime import date, datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from news.exceptions import AIArticleFetchError, AIArticlePolicyError


MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)

# 월간 속보만 선택 (10일·20일 단위 속보는 같은 달과 겹쳐 제외)
TRADE_TITLE = re.compile(
    rf"Trade Statistics \(({'|'.join(MONTHS)}) (\d{{4}})"
    r"\s*\[Provisional\]\)"
)

OUTSIDE_LINK_PREFIX = "https://www.mof.go.jp/outside_link/"

# 주소 끝의 4는 최초 속보를 뜻한다.
TRADE_URL = (
    "https://www.customs.go.jp/toukei/shinbun/trade-st_e/"
    "{year}/{year}{month:02d}4e.html"
)

TRADE_PATH = re.compile(
    r"/toukei/shinbun/trade-st_e/(\d{4})/\1(\d{2})4e\.html",
    re.ASCII,
)

# 매주 같은 주소의 PDF가 새 자료로 교체된다.
SECURITIES_PATH = (
    "/english/policy/international_policy/reference/"
    "itn_transactions_in_securities/week.pdf"
)

TRADE_PARTNERS = {
    "USA": "미국",
    "CHINA": "중국",
    "R KOREA": "한국",
    "ASIA": "아시아 전체",
    "(EU)": "유럽연합",
    "MIDDLE EAST": "중동",
}

SECURITIES_TITLES = (
    "일본 거주자의 해외 증권 투자",
    "해외 투자자의 일본 증권 투자",
)


def resolve_statistics_url(title: str, url: str) -> str:
    """'최신 발표'로만 연결되는 월간 무역통계를 해당 월 주소로 바꾼다."""

    match = TRADE_TITLE.fullmatch(title.strip())

    if match is None or not url.startswith(OUTSIDE_LINK_PREFIX):
        return url

    return TRADE_URL.format(
        year=match[2],
        month=MONTHS.index(match[1]) + 1,
    )


def split_release_date(url: str):
    """주간 증권투자 주소에서 저장용 발행일(#YYYY-MM-DD)을 분리한다."""

    base, _, fragment = url.partition("#")

    if urlsplit(base).path != SECURITIES_PATH:
        return url, None

    try:
        return base, date.fromisoformat(fragment)
    except ValueError:
        return url, None


def format_yen(value: int) -> str:
    """억 엔 단위 금액을 '1조 2,297억 엔' 형식으로 표시한다."""

    trillion, rest = divmod(abs(value), 10_000)

    parts = [f"{trillion}조"] if trillion else []

    if rest or not parts:
        parts.append(f"{rest:,}억")

    return " ".join(parts) + " 엔"


def describe_balance_change(current: int, previous: int) -> str:
    """전년 동월과 비교한 무역수지의 변화를 문장으로 표시한다."""

    if current == previous:
        return "전년 동월과 같음"

    if (current < 0) != (previous < 0):

        return (
            "흑자에서 적자로 전환"
            if current < 0
            else "적자에서 흑자로 전환"
        )

    name = "적자" if current < 0 else "흑자"
    change = "확대" if abs(current) > abs(previous) else "축소"

    return f"{name} {change}"


def parse_number(text: str) -> int:
    """'△1,216,590', '-7,898 *' 등의 표기를 정수로 변환한다."""

    cleaned = re.sub(r"[,\s*]", "", text).replace("△", "-")

    try:
        return int(cleaned)
    except ValueError:
        raise AIArticleFetchError(
            "일본 재무성 통계의 수치 형식이 변경되었습니다."
        ) from None


def read_rows(table) -> list:

    return [
        [
            " ".join(cell.get_text(" ").split())
            for cell in row.find_all(["th", "td"])
        ]
        for row in table.select("tr")
    ]


def extract_trade_text(html: bytes, url: str) -> str:
    """무역통계에서 총액과 주요 상대국 금액만 추출한다."""

    year, month = TRADE_PATH.fullmatch(urlsplit(url).path).groups()
    period = f"{MONTHS[int(month) - 1]} {year}"

    tables = [
        read_rows(table)
        for table in BeautifulSoup(html, "html.parser").select(
            "table.standard"
        )[:2]
    ]

    if (
        len(tables) != 2
        or len(tables[0]) != 4
        or tables[0][0][1:2] != [period]
        or [row[0] for row in tables[0][1:]]
        != ["Exports", "Imports", "Balance"]
        or tables[1][0][1:6] != [
            "Exports", "Percent Change",
            "Imports", "Percent Change", "Balance",
        ]
    ):

        raise AIArticleFetchError(
            "일본 무역통계의 표 형식이 변경되었습니다."
        )

    def yen(text):
        """백만 엔 단위 표기를 억 엔 단위로 변환한다."""
        return round(parse_number(text) / 100)

    def balance(text):
        value = yen(text)
        return f"{format_yen(value)} {'적자' if value < 0 else '흑자'}"

    (_, exports, old_exports, export_change), (
        _, imports, old_imports, import_change
    ), (_, total, old_total, *_) = tables[0][1:]

    lines = [
        f"일본 무역통계 속보: {year}년 {int(month)}월 (계절조정 전)",
        f"수출: {format_yen(yen(exports))}, "
        f"전년 동월 {format_yen(yen(old_exports))}, "
        f"증감률 {export_change}%",
        f"수입: {format_yen(yen(imports))}, "
        f"전년 동월 {format_yen(yen(old_imports))}, "
        f"증감률 {import_change}%",
        f"무역수지: {balance(total)}, 전년 동월 {balance(old_total)}, "
        f"{describe_balance_change(yen(total), yen(old_total))}",
        "주요 상대국 (증감률은 전년 동월 대비)",
    ]

    for name, *values in tables[1][1:]:

        if name in TRADE_PARTNERS:

            lines.append(
                f"{TRADE_PARTNERS[name]}: "
                f"수출 {format_yen(yen(values[0]))} ({values[1]}%), "
                f"수입 {format_yen(yen(values[2]))} ({values[3]}%), "
                f"수지 {balance(values[4])}"
            )

    return "\n".join(lines)


def extract_securities_text(pdf_text: str, release_date) -> str:
    """주간 증권투자 PDF에서 투자 주체별 순매수 금액을 추출한다."""

    released = re.search(
        rf"Ministry\s+of\s+Finance\s+({'|'.join(MONTHS)})"
        r"\s+(\d{1,2}),\s+(\d{4})",
        pdf_text,
    )

    if released is None:

        raise AIArticleFetchError(
            "주간 증권투자 통계의 발표일을 찾을 수 없습니다."
        )

    # 주소가 같아 다음 주 자료로 교체됐을 수 있다.
    if release_date != datetime.strptime(
        " ".join(released.groups()), "%B %d %Y"
    ).date():

        raise AIArticlePolicyError(
            "주간 증권투자 통계가 다른 주의 자료로 교체되었습니다."
        )

    tables = re.split(r"\[표 \d+\]", pdf_text)[1:]

    if len(tables) != len(SECURITIES_TITLES):

        raise AIArticleFetchError(
            "주간 증권투자 통계의 표 형식이 변경되었습니다."
        )

    def net(value):
        return f"{format_yen(value)} {'순매도' if value < 0 else '순매수'}"

    lines = [
        f"일본 재무성 주간 증권투자 통계 ({release_date} 발표, "
        "지정 보고기관 기준)",
        "순매수는 취득이 처분보다 많고, 순매도는 처분이 더 많은 것입니다.",
    ]

    for title, table in zip(SECURITIES_TITLES, tables):

        lines.append(f"[{title}]")
        weeks = []

        for line in table.splitlines():

            cells = [cell.strip() for cell in line.split("|")]
            period = re.search(r"[A-Z][a-z]+ \d{1,2}\b.*\d{4}", cells[0])

            if period is None or len(cells) != 12:
                continue

            values = [parse_number(cell) for cell in cells[1:]]
            equity, bonds, subtotal = values[2], values[5], values[6]
            bills, total = values[9], values[10]

            # 칸이 밀려 읽힌 경우를 합계로 검사 (반올림 오차 허용)
            if (
                abs(equity + bonds - subtotal) > 2
                or abs(subtotal + bills - total) > 2
            ):

                raise AIArticleFetchError(
                    "주간 증권투자 통계의 합계가 맞지 않습니다."
                )

            weeks.append(
                f"{period.group().replace(', -', ' -')}: "
                f"합계 {net(total)} (주식·펀드 {net(equity)}, "
                f"중장기채 {net(bonds)}, 단기채 {net(bills)})"
            )

        if not weeks:

            raise AIArticleFetchError(
                "주간 증권투자 통계의 표 형식이 변경되었습니다."
            )

        lines.extend(weeks)

    return "\n".join(lines)
