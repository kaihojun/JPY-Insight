import feedparser
import requests

from collections import Counter
from urllib.parse import urlsplit


BLS_SOURCES = {
    "BLS_CPI": (
        "https://www.bls.gov/feed/cpi.rss"
    ),
    "BLS_EMPLOYMENT": (
        "https://www.bls.gov/feed/empsit.rss"
    ),
}

MAX_RESPONSE_SIZE = 2 * 1024 * 1024

HEADERS = {
    "User-Agent": (
        "JPY-Insight/1.0 (Educational Project)"
    ),
    "Accept": (
        "application/rss+xml, "
        "application/xml, text/xml"
    ),
}


def test_bls_source(source_key, url):

    print("\n" + "=" * 70)
    print("제공처:", source_key)
    print("RSS 주소:", url)
    print("=" * 70)

    try:

        # RSS 데이터 요청
        with requests.get(
            url,
            headers=HEADERS,
            timeout=(5, 15),
            allow_redirects=False,
            stream=True,
        ) as response:

            print("HTTP 상태:", response.status_code)

            print(
                "Content-Type:",
                response.headers.get("Content-Type"),
            )

            if response.status_code != 200:

                print("RSS 요청 실패")
                return

            content = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):

                content.extend(chunk)

                if len(content) > MAX_RESPONSE_SIZE:

                    print("응답 크기 제한 초과")
                    return

        # RSS 파싱
        feed = feedparser.parse(bytes(content))

        print("RSS 버전:", feed.version)
        print("파싱 오류 여부:", bool(feed.bozo))

        if feed.bozo:

            print(
                "파싱 오류:",
                getattr(
                    feed,
                    "bozo_exception",
                    None,
                ),
            )
            return

        if not feed.version.startswith(
            ("rss", "atom")
        ):

            print("RSS 또는 Atom 형식이 아닙니다.")
            return

        entries = feed.entries

        print("전체 뉴스 개수:", len(entries))

        urls = []

        for index, entry in enumerate(
            entries,
            start=1,
        ):

            title = entry.get("title", "")
            link = entry.get("link", "")
            guid = entry.get("id", "")
            published = entry.get("published", "")
            updated = entry.get("updated", "")
            summary = entry.get("summary", "")

            content_items = entry.get(
                "content",
                [],
            )

            content_length = sum(
                len(item.get("value", ""))
                for item in content_items
            )

            urls.append(link)

            if index > 3:
                continue

            print("\n" + "-" * 70)
            print(f"뉴스 #{index}")
            print("-" * 70)

            print("제목:", title)
            print("원문 URL:", link)
            print("GUID:", guid)
            print("발행일:", published)
            print("수정일:", updated)

            print(
                "설명문 길이:",
                len(summary),
            )

            print(
                "본문 데이터 길이:",
                content_length,
            )

            print(
                "설명문 미리보기:",
                summary[:300],
            )

            parsed_url = urlsplit(link)

            print(
                "URL 경로:",
                parsed_url.path,
            )

        # 동일 RSS 내 URL 중복 검사
        valid_urls = [
            url
            for url in urls
            if url
        ]

        duplicates = {
            url: count

            for url, count
            in Counter(valid_urls).items()

            if count > 1
        }

        print("\n" + "=" * 70)
        print("[URL 검증 결과]")
        print("전체 뉴스:", len(entries))
        print("URL 존재:", len(valid_urls))
        print("고유 URL:", len(set(valid_urls)))
        print("중복 URL:", duplicates)

        if len(valid_urls) <= 1:

            print(
                "주의: 여러 발행 시점에서 "
                "URL 변경 여부를 추가로 확인해야 합니다."
            )

    except requests.RequestException as error:

        print(
            "HTTP 요청 오류:",
            type(error).__name__,
        )

    except ValueError as error:

        print(
            "데이터 검증 오류:",
            error,
        )


if __name__ == "__main__":

    for source_key, url in BLS_SOURCES.items():

        test_bls_source(
            source_key,
            url,
        )