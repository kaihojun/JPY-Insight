"""연준 안내문에 연결된 의사록, 경제전망, 재할인율 의사록 본문 추출."""

import re

from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from news.exceptions import AIArticleFetchError


FED_MINUTES_PATH = re.compile(
    r"/monetarypolicy/fomcminutes\d{8}\.htm",
    re.ASCII,
)

FED_PROJECTIONS_PATH = re.compile(
    r"/monetarypolicy/fomcprojtabl\d{8}\.htm",
    re.ASCII,
)

FED_DISCOUNT_RATE_PATH = re.compile(
    r"/newsevents/pressreleases/files/"
    r"monetary\d{8}[a-z]\d*\.pdf",
    re.ASCII,
)

FED_LINKED_PATHS = (
    FED_MINUTES_PATH,
    FED_PROJECTIONS_PATH,
    FED_DISCOUNT_RATE_PATH,
)


def find_fed_linked_url(html: bytes, url: str) -> str:
    """안내문에 연결된 실제 자료 주소를 반환한다. 없으면 빈 문자열."""

    article = BeautifulSoup(html, "html.parser").select_one("#article")

    if article is None:
        return ""

    base = urlsplit(url)

    for link in article.select("a[href]"):

        try:

            target = urljoin(url, link["href"].strip())
            parsed = urlsplit(target)

        except ValueError:

            continue

        if (
            (parsed.scheme, parsed.netloc) == (base.scheme, base.netloc)
            and not parsed.query
            and not parsed.fragment
            and any(
                path.fullmatch(parsed.path)
                for path in FED_LINKED_PATHS
            )
        ):

            return target

    return ""


def remove_minutes_attendance(text: str) -> str:
    """의사록 끝의 참석자 명단과 각주를 제외한다."""

    return re.split(r"\n\nAttendance\b", text, maxsplit=1)[0]


def extract_fed_projections_text(html: bytes) -> str:
    """경제전망 요약표(Table 1)를 연도가 붙은 문장으로 변환한다."""

    soup = BeautifulSoup(html, "html.parser")

    title = soup.find("h3", string=re.compile("Projections"))
    table = soup.select_one("#content table")

    if title is None or table is None:

        raise AIArticleFetchError(
            "연준 경제전망 표를 찾을 수 없습니다."
        )

    # 각주 번호가 수치로 읽히는 것을 방지
    for note in table.select("sup"):
        note.decompose()

    rows = [
        [
            " ".join(cell.get_text(" ").split())
            for cell in row.find_all(["th", "td"])
        ]
        for row in table.select("tr")
    ]

    # 첫 두 줄은 구분(중앙값, 중심경향, 범위)과 연도
    if len(rows) < 3 or len(rows[0]) != 4 or len(rows[1]) % 3:

        raise AIArticleFetchError(
            "연준 경제전망 표의 형식이 변경되었습니다."
        )

    groups = rows[0][1:]
    years = rows[1]
    size = len(years) // len(groups)

    lines = [
        " ".join(title.get_text(" ").split()),
        "Economic projections of FOMC participants (percent). "
        "A 'projection' row shows the previous projection "
        "for the variable above it.",
    ]

    variable = ""

    for label, *values in rows[2:]:

        if not values:

            lines.append(label)

            continue

        if len(values) != len(years):

            raise AIArticleFetchError(
                "연준 경제전망 표의 형식이 변경되었습니다."
            )

        if label.endswith("projection"):
            label = f"{variable} ({label})"
        else:
            variable = label

        for index, group in enumerate(groups):

            part = slice(index * size, (index + 1) * size)

            numbers = ", ".join(
                f"{year}: {value}"
                for year, value in zip(years[part], values[part])
                if value
            )

            lines.append(f"{label} - {group}: {numbers}")

    return "\n".join(lines)
