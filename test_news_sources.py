import requests
import xml.etree.ElementTree as ET


NEWS_SOURCES = {
    "BOJ - What's New": (
        "https://www.boj.or.jp/en/rss/whatsnew.xml"
    ),

    "Fed - Monetary Policy": (
        "https://www.federalreserve.gov/feeds/"
        "press_monetary.xml"
    ),

    "Fed - Speeches": (
        "https://www.federalreserve.gov/feeds/"
        "speeches.xml"
    ),

    "BLS - Consumer Price Index": (
        "https://www.bls.gov/feed/cpi.rss"
    ),

    "BLS - Employment Situation": (
        "https://www.bls.gov/feed/empsit.rss"
    ),

    "BOK - Monetary Policy": (
        "https://www.bok.or.kr/portal/bbs/"
        "P0000559/news.rss?menuNo=200690"
    ),

    "BOK - Foreign Exchange": (
        "https://www.bok.or.kr/portal/bbs/"
        "B0000348/news.rss?menuNo=201109"
    ),
}


def get_field(element, *names):
    for child in element:
        tag = child.tag.split("}")[-1]

        if tag in names:
            if tag == "link":
                rel = child.get("rel", "alternate")

                if rel != "alternate":
                    continue

                value = child.get("href") or child.text
            else:
                value = "".join(child.itertext())

            if value and value.strip():
                return value.strip()

    return ""


def test_news_source(source, url):

    print("\n" + "=" * 70)
    print(f"뉴스 제공처: {source}")
    print(f"RSS 주소: {url}")

    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": "JPY-Insight/1.0 (Educational Project)"
            },
            timeout=15
        )

        print(f"HTTP 상태 코드: {response.status_code}")

        response.raise_for_status()

        print(
            "Content-Type:",
            response.headers.get("Content-Type")
        )

        root = ET.fromstring(response.content)

        print(f"XML Root: {root.tag}")

        items = [
            element
            for element in root.iter()
            if element.tag.split("}")[-1] in ("item", "entry")
        ]

        print(f"수신 데이터 개수: {len(items)}")

        if not items:
            print("조회된 뉴스가 없습니다.")
            return

        # 최근 데이터 최대 3건 확인
        for index, item in enumerate(items[:3], start=1):

            title = get_field(item, "title")
            link = get_field(item, "link")

            published = get_field(
                item,
                "pubDate",
                "published",
                "date",
                "updated"
            )

            description = get_field(
                item,
                "description",
                "summary",
                "content"
            )

            print(f"\n[{index}]")
            print(f"제목: {title}")
            print(f"발행/갱신 날짜: {published}")
            print(f"원문 링크: {link}")

            print(
                f"설명문 존재 여부: "
                f"{'O' if description else 'X'}"
            )

            print(f"설명문 길이: {len(description)}")

        print("\nRSS 데이터 조회 성공")

    except requests.RequestException as error:
        print(f"HTTP 요청 실패: {error}")

    except ET.ParseError as error:
        print(f"XML 파싱 실패: {error}")


if __name__ == "__main__":

    print("JPY Insight 경제 뉴스 RSS 연결 테스트")

    for source, url in NEWS_SOURCES.items():
        test_news_source(source, url)

    print("\n" + "=" * 70)
    print("전체 RSS 연결 테스트 종료")