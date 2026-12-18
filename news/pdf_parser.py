
import pymupdf
import re

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)

from news.constants import (
    AI_PDF_MAX_RESPONSE_SIZE,
    AI_PDF_MAX_PAGES,
    AI_ARTICLE_MIN_CHARS,
    AI_PDF_MAX_CHARS,
    AI_PDF_STANDARD_PAGES,
)

def normalize_pdf_text(text: str) -> str:
    """PDF 추출 텍스트의 불필요한 공백을 제거한다."""

    if not isinstance(text, str):
        return ""

    text = text.replace("\x00", "")

    lines = []

    for line in text.splitlines():

        # 연속된 공백과 탭을 하나의 공백으로 변환
        normalized_line = re.sub(
            r"[^\S\r\n]+",
            " ",
            line,
        ).strip()

        # 빈 줄 제외
        if normalized_line:
            lines.append(normalized_line)

    return "\n".join(lines)


def extract_page_tables(page):
    """PDF 페이지에서 구조화된 표 데이터를 추출한다."""

    detected_tables = page.find_tables()

    results = []

    for index, table in enumerate(
        detected_tables.tables,
        start=1,
    ):

        rows = table.extract()

        if not rows:
            continue

        lines = [f"[표 {index}]"]

        nonempty_rows = 0

        for row in rows:

            cells = [
                normalize_pdf_text(str(cell)).replace("\n", " ")
                if cell is not None else ""
                for cell in row
            ]

            if any(cells):

                nonempty_rows += 1

                lines.append(" | ".join(cells))

        if not nonempty_rows:
            continue

        results.append({
            "bbox": pymupdf.Rect(table.bbox),
            "text": "\n".join(lines),
        })

    return results

def extract_text_outside_tables(page, tables):
    """표에 포함되지 않은 일반 본문을 추출한다."""

    if not tables:

        return normalize_pdf_text(
            page.get_text("text", sort=False)
        )

    table_rects = [
        table["bbox"]
        for table in tables
    ]

    text_dict = page.get_text(
        "dict",
        sort=False,
    )

    lines = []

    for block in text_dict.get("blocks", []):

        # 이미지 블록 제외
        if block.get("type") != 0:
            continue

        for line in block.get("lines", []):

            parts = []

            for span in line.get("spans", []):

                span_rect = pymupdf.Rect(
                    span["bbox"]
                )

                span_area = span_rect.get_area()

                if span_area <= 0:
                    continue

                inside_table = False

                for table_rect in table_rects:

                    intersection = (
                        span_rect & table_rect
                    )

                    overlap_ratio = (
                        intersection.get_area()
                        / span_area
                    )

                    if overlap_ratio >= 0.95:

                        inside_table = True

                        break

                if not inside_table:

                    parts.append(
                        span.get("text", "")
                    )

            if parts:
                lines.append(" ".join(parts))

    return normalize_pdf_text(
        "\n".join(lines)
    )


def find_reference_start(page_texts):
    """연구 논문의 참고문헌 시작 페이지를 탐색한다."""

    reference_pattern = re.compile(
        r"^(?:\d+\s+)?"
        r"(?:(?:\d+\.?)\s+)?"
        r"(references|bibliography)"
        r"(?:\s|$)",
        re.IGNORECASE,
    )

    # 문서 후반부에서만 참고문헌 탐색
    start_index = len(page_texts) // 2

    for index in range(
        start_index,
        len(page_texts),
    ):

        text = page_texts[index]

        preview = " ".join(
            text.split()
        )

        if reference_pattern.match(preview):

            return index

    return None



def extract_pdf_text(pdf_content: bytes) -> str:
    """PDF 경제자료의 본문 및 표 데이터를 추출한다."""

    if not isinstance(pdf_content, bytes):
        raise AIArticleFetchError(
            "PDF 데이터 형식이 올바르지 않습니다."
        )

    if not pdf_content:
        raise AIArticleFetchError(
            "PDF 데이터가 비어 있습니다."
        )

    if len(pdf_content) > AI_PDF_MAX_RESPONSE_SIZE:
        raise AIArticlePolicyError(
            "PDF 파일 크기 제한을 초과했습니다."
        )

    if not pdf_content.startswith(b"%PDF-"):
        raise AIArticleFetchError(
            "올바른 PDF 파일이 아닙니다."
        )

    sections = []
    has_text = False

    try:

        with pymupdf.open(
            stream=pdf_content,
            filetype="pdf",
        ) as document:

            if document.needs_pass:

                raise AIArticlePolicyError(
                    "암호화된 PDF는 처리할 수 없습니다."
                )

            total_pages = document.page_count

            if total_pages > AI_PDF_MAX_PAGES:

                raise AIArticlePolicyError(
                    "PDF 페이지 제한을 초과했습니다. "
                    f"전체: {total_pages}페이지 / "
                    f"최대: {AI_PDF_MAX_PAGES}페이지"
                )

            # ======================================
            # 1. 페이지별 일반 텍스트 사전 추출
            # ======================================

            page_texts = [
                normalize_pdf_text(
                    page.get_text(
                        "text",
                        sort=False,
                    )
                )
                for page in document
            ]

            selected_pages = total_pages

            reference_excluded = False

            # ======================================
            # 2. 장문 PDF 처리
            # ======================================

            if total_pages > AI_PDF_STANDARD_PAGES:

                total_text_chars = sum(
                    len(text)
                    for text in page_texts
                )

                if total_text_chars > AI_PDF_MAX_CHARS:

                    reference_start = find_reference_start(
                        page_texts
                    )

                    if reference_start is not None:

                        selected_pages = reference_start

                        reference_excluded = True

            # ======================================
            # 3. 선택된 페이지 본문 및 표 추출
            # ======================================

            for page_index in range(selected_pages):

                page = document[page_index]

                tables = extract_page_tables(page)

                text = extract_text_outside_tables(
                    page,
                    tables,
                )

                table_texts = [
                    table["text"]
                    for table in tables
                ]

                if text or table_texts:
                    has_text = True

                if not text and not table_texts:
                    continue

                page_parts = [
                    f"[페이지 {page_index + 1}]",
                    text,
                    *table_texts,
                ]

                sections.append(
                    "\n\n".join(
                        part
                        for part in page_parts
                        if part
                    )
                )

            # ======================================
            # 4. PDF 추출 범위 표시
            # ======================================

            metadata = ""

            if reference_excluded:

                metadata = (
                    "[PDF 부분 추출 안내]\n"
                    f"전체 문서: {total_pages}페이지\n"
                    f"추출 범위: 1~{selected_pages}페이지\n"
                    f"제외 범위: {selected_pages + 1}"
                    f"~{total_pages}페이지\n"
                    "참고문헌 시작 지점 이후의 "
                    "내용을 제외했습니다.\n"
                    "전체 문서가 아닌 일부 자료를 "
                    "기반으로 분석해야 합니다."
                )

            content = "\n\n".join(
                part
                for part in [
                    metadata,
                    *sections,
                ]
                if part
            ).strip()

            # ======================================
            # 5. 장문 PDF의 중복 표 표현 최소화
            # ======================================

            if (
                total_pages > AI_PDF_STANDARD_PAGES
                and len(content) > AI_PDF_MAX_CHARS
            ):

                # 구조화된 표를 별도로 추가하지 않고
                # 일반 텍스트에 포함된 수치를 사용한다.
                sections = []

                for page_index in range(selected_pages):

                    text = page_texts[page_index]

                    if not text:
                        continue

                    sections.append(
                        f"[페이지 {page_index + 1}]\n\n"
                        f"{text}"
                    )

                table_notice = (
                    "[표 처리 안내]\n"
                    "원문 길이 제한으로 구조화된 표를 "
                    "별도로 제공하지 않습니다. "
                    "표의 텍스트는 일반 추출 본문에 "
                    "포함될 수 있습니다. "
                    "행·열 관계가 불분명한 수치는 "
                    "분석 근거로 사용하지 않아야 합니다."
                )

                content = "\n\n".join(
                    part
                    for part in [
                        metadata,
                        table_notice,
                        *sections,
                    ]
                    if part
                ).strip()

    except (
        AIArticlePolicyError,
        AIArticleFetchError,
    ):
        raise

    except Exception as error:

        raise AIArticleFetchError(
            "PDF 데이터 추출에 실패했습니다."
        ) from error

    # ==============================================
    # 6. 최종 원문 검증
    # ==============================================

    if not has_text:

        raise AIArticlePolicyError(
            "텍스트 기반 PDF가 아니거나 "
            "OCR 처리가 필요한 자료입니다."
        )

    if len(content) < AI_ARTICLE_MIN_CHARS:

        raise AIArticlePolicyError(
            "PDF 분석에 필요한 원문 정보가 부족합니다."
        )

    if len(content) > AI_PDF_MAX_CHARS:

        raise AIArticlePolicyError(
            f"PDF 분석용 원문 길이 제한을 초과했습니다. "
            f"추출 길이: {len(content):,}자 / "
            f"최대 허용: {AI_PDF_MAX_CHARS:,}자"
        )

    return content


