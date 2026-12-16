import os
import time

from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

from google import genai
from google.genai import types, errors

from pydantic import BaseModel, ValidationError


# 프로젝트 최상위 경로
BASE_DIR = Path(__file__).resolve().parent


# 환경 변수 로드
load_dotenv(BASE_DIR / ".env")


# 테스트용 응답 구조
class GeminiTestResponse(BaseModel):

    title_ko: str

    summary: str

    impact: Literal[
        "STRONG",
        "WEAK",
        "NEUTRAL",
        "UNCERTAIN"
    ]

    analysis: str


def main():

    api_key = os.getenv(
        "GEMINI_API_KEY",
        ""
    ).strip()

    model = os.getenv(
        "GEMINI_MODEL",
        ""
    ).strip()

    # 환경 변수 검증
    if not api_key or api_key == "your_gemini_api_key":

        print("GEMINI_API_KEY 설정이 필요합니다.")

        return 1

    if not model:

        print("GEMINI_MODEL 설정이 필요합니다.")

        return 1

    print("=" * 60)

    print("JPY Insight Gemini API 연결 테스트")

    print("API Key 설정: 확인")
    print("사용 모델:", model)

    print("=" * 60)

    # 가상의 경제 뉴스
    sample_news = (
        "In a hypothetical scenario, "
        "the central bank of Japan raises "
        "its policy interest rate "
        "from 0.50 percent to 0.75 percent."
        " No information about Korean interest "
        "rates or the Korean won is provided."
    )

    prompt = f"""
다음 가상의 경제 뉴스를 분석하세요.

[분석 조건]

1. 한국어 제목을 작성하세요.
2. 뉴스의 핵심 내용을 한국어로 요약하세요.
3. 원화 대비 엔화 가치에 미치는 영향을 분류하세요.
4. 영향 판단의 경제적 근거를 설명하세요.
5. 제공되지 않은 경제적 사실을 만들어내지 마세요.
6. 정보가 부족하면 UNCERTAIN으로 분류하세요.
7. 실제 환율이나 투자 수익을 보장하지 마세요.

[가상 뉴스]

{sample_news}
"""

    start_time = time.perf_counter()

    try:

        # Gemini Client 생성
        with genai.Client(

            api_key=api_key,

            http_options=types.HttpOptions(
                timeout=30000,

                retry_options=types.HttpRetryOptions(
                    attempts=1
                ),
            ),

        ) as client:

            # Gemini API 호출
            response = client.models.generate_content(

                model=model,

                contents=prompt,

                config=types.GenerateContentConfig(

                    response_mime_type=(
                        "application/json"
                    ),

                    response_schema=(
                        GeminiTestResponse
                    ),

                    temperature=0.2,
                ),
            )

            # 응답 존재 여부 확인
            if not response.text:

                print("Gemini 응답 데이터가 없습니다.")

                return 1

            # Pydantic 데이터 검증
            result = (
                GeminiTestResponse.model_validate_json(
                    response.text
                )
            )

            elapsed_time = (
                time.perf_counter() - start_time
            )

            print("\n[Gemini AI 분석 결과]")

            print(
                result.model_dump_json(
                    indent=4
                )
            )

            # 토큰 사용량 확인
            usage = response.usage_metadata

            if usage is not None:

                print("\n[토큰 사용량]")

                print(
                    "입력 토큰:",
                    usage.prompt_token_count,
                )

                print(
                    "출력 토큰:",
                    usage.candidates_token_count,
                )

                print(
                    "전체 토큰:",
                    usage.total_token_count,
                )

            print("\n[실행 결과]")

            print(
                f"응답 시간: {elapsed_time:.2f}초"
            )

            print("JSON 응답 검증: 성공")

            print("Gemini API 연결: 성공")

            return 0

    except errors.APIError as error:

        code = getattr(
            error,
            "code",
            None
        )

        print("\nGemini API 요청 실패")

        print("HTTP 상태 코드:", code)

        if code == 400:

            print(
                "요청 형식 및 모델 설정을 확인하세요."
            )

        elif code in (401, 403):

            print(
                "API Key, 접근 권한 및 "
                "무료 이용 자격을 확인하세요."
            )

        elif code == 404:

            print(
                "모델 이름 및 API 지원 여부를 확인하세요."
            )

        elif code == 429:

            print(
                "API 사용 한도 및 "
                "요청 횟수를 확인하세요."
            )

        elif code is not None and code >= 500:

            print(
                "Gemini 서버 측 오류가 발생했습니다."
            )

        return 1

    except ValidationError:

        print(
            "Gemini JSON 응답 구조가 "
            "정의된 Schema와 일치하지 않습니다."
        )

        return 1

    except Exception as error:

        print(
            "연결 테스트 중 오류 발생:",
            type(error).__name__,
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())