import logging
import time

from typing import TypeVar

import httpx
import httpx2

from django.conf import settings

from google import genai
from google.genai import types, errors

from pydantic import BaseModel, ValidationError

from news.ai_schemas import (
    NewsAnalysisOutput,
    NewsAnalysisResponse,
    DailyBriefingOutput,
    DailyBriefingResponse,
)

from news.constants import (
    AI_REQUEST_TIMEOUT_MS,
    AI_MAX_ATTEMPTS,
    AI_RETRY_DELAY_SECONDS,
    AI_TEMPERATURE,
    AI_MAX_OUTPUT_TOKENS,
    AI_MAX_INPUT_CHARS,
    AI_RETRYABLE_STATUS_CODES,
)

from news.exceptions import (
    AIConfigurationError,
    AIAuthenticationError,
    AIRateLimitError,
    AIRequestError,
    AITransientError,
    AITimeoutError,
    AIResponseError,
)

from news.prompts import (
    NEWS_ANALYSIS_SYSTEM_INSTRUCTION,
    DAILY_BRIEFING_SYSTEM_INSTRUCTION,
)


logger = logging.getLogger(__name__)


# Pydantic 모델 반환 타입
ResponseT = TypeVar(
    "ResponseT",
    bound=BaseModel,
)


# ==================================================
# Gemini 환경 설정 검증
# ==================================================

def get_gemini_settings() -> tuple[str, str]:
    """
    Gemini API Key와 모델명을 조회하고 검증한다.
    """

    api_key = getattr(
        settings,
        "GEMINI_API_KEY",
        "",
    ).strip()

    model = getattr(
        settings,
        "GEMINI_MODEL",
        "",
    ).strip()

    if not api_key or api_key == "your_gemini_api_key":

        raise AIConfigurationError(
            "GEMINI_API_KEY 설정이 필요합니다."
        )

    if not model:

        raise AIConfigurationError(
            "GEMINI_MODEL 설정이 필요합니다."
        )

    return api_key, model


# ==================================================
# Prompt 입력 검증
# ==================================================

def validate_prompt(
    system_instruction: str,
    prompt: str,
) -> None:
    """
    API 호출 전 필수 입력값과 크기를 검증한다.
    """

    if (
        not isinstance(system_instruction, str)
        or not system_instruction.strip()
    ):

        raise AIRequestError(
            "System Instruction이 비어 있습니다."
        )

    if (
        not isinstance(prompt, str)
        or not prompt.strip()
    ):

        raise AIRequestError(
            "분석 Prompt가 비어 있습니다."
        )

    total_chars = (
        len(system_instruction)
        + len(prompt)
    )

    if total_chars > AI_MAX_INPUT_CHARS:

        raise AIRequestError(
            "AI 입력 데이터의 최대 크기를 초과했습니다."
        )


# ==================================================
# Gemini API 오류 변환
# ==================================================

def convert_api_error(
    error: errors.APIError,
) -> Exception:
    """
    Gemini SDK 오류를 프로젝트 전용 예외로 변환한다.
    """

    code = getattr(
        error,
        "code",
        None,
    )

    if code in (401, 403):

        return AIAuthenticationError(
            f"Gemini API 인증 또는 접근 권한 오류: {code}"
        )

    if code == 429:

        return AIRateLimitError(
            "Gemini API 사용량 제한에 도달했습니다."
        )

    if code == 404:

        return AIConfigurationError(
            "Gemini 모델 또는 API 설정을 확인하세요."
        )

    if code in AI_RETRYABLE_STATUS_CODES:

        return AITransientError(
            f"Gemini 서버의 일시적인 오류: {code}"
        )

    return AIRequestError(
        f"Gemini API 요청 오류: {code}"
    )


# ==================================================
# Gemini 단일 요청
# ==================================================

def request_gemini(
    *,
    api_key: str,
    model: str,
    system_instruction: str,
    prompt: str,
    output_schema: type[BaseModel],
):
    """
    Gemini API에 한 번의 분석 요청을 전송한다.
    """

    try:

        with genai.Client(

            api_key=api_key,

            vertexai=False,

            http_options=types.HttpOptions(

                timeout=AI_REQUEST_TIMEOUT_MS,

                retry_options=types.HttpRetryOptions(
                    attempts=1,
                ),
            ),

        ) as client:

            return client.models.generate_content(

                model=model,

                contents=prompt,

                config=types.GenerateContentConfig(

                    system_instruction=(
                        system_instruction
                    ),

                    response_mime_type=(
                        "application/json"
                    ),

                    response_schema=output_schema,

                    temperature=AI_TEMPERATURE,

                    max_output_tokens=(
                        AI_MAX_OUTPUT_TOKENS
                    ),
                ),
            )

    except errors.APIError as error:

        raise convert_api_error(error) from None

    except (httpx.TimeoutException, httpx2.TimeoutException):

        raise AITimeoutError(
            "Gemini API 요청 시간이 초과되었습니다."
        ) from None

    except (httpx.ConnectError, httpx2.ConnectError):

        raise AITransientError(
            "Gemini API 연결을 수립하지 못했습니다."
        ) from None

    except (httpx.TransportError, httpx2.TransportError):

        raise AIRequestError(
            "Gemini API 네트워크 통신 오류가 발생했습니다."
        ) from None


# ==================================================
# Gemini 재시도 처리
# ==================================================

def request_with_retry(**kwargs):
    """
    일시적인 오류에 한하여 제한적으로 재시도한다.
    """

    for attempt in range(
        1,
        AI_MAX_ATTEMPTS + 1,
    ):

        try:

            return request_gemini(
                **kwargs
            )

        except AITransientError:

            if attempt >= AI_MAX_ATTEMPTS:

                raise

            logger.warning(
                "Gemini API 일시적 오류. "
                "재시도 예정: attempt=%s max_attempts=%s",
                attempt,
                AI_MAX_ATTEMPTS,
            )

            time.sleep(
                AI_RETRY_DELAY_SECONDS
            )


# ==================================================
# Gemini 응답 검증
# ==================================================

def validate_response(
    response,
    response_schema: type[ResponseT],
) -> ResponseT:
    """
    Gemini 응답의 종료 상태와 JSON 데이터를 검증한다.
    """

    candidates = getattr(
        response,
        "candidates",
        None,
    )

    if not candidates or len(candidates) != 1:

        raise AIResponseError(
            "Gemini 응답 후보가 올바르지 않습니다."
        )

    finish_reason = candidates[0].finish_reason

    if finish_reason != types.FinishReason.STOP:

        raise AIResponseError(
            "Gemini 응답이 정상적으로 완료되지 않았습니다."
        )

    text = response.text

    if (
        not isinstance(text, str)
        or not text.strip()
    ):

        raise AIResponseError(
            "Gemini 응답 데이터가 비어 있습니다."
        )

    try:

        return response_schema.model_validate_json(
            text
        )

    except ValidationError:

        raise AIResponseError(
            "Gemini JSON 응답 검증에 실패했습니다."
        ) from None


# ==================================================
# 토큰 사용량 Logging
# ==================================================

def log_usage(
    *,
    operation: str,
    model: str,
    response,
    elapsed: float,
) -> None:
    """
    토큰 사용량과 응답 시간을 기록한다.
    """

    usage = getattr(
        response,
        "usage_metadata",
        None,
    )

    logger.info(
        "Gemini API 응답: "
        "operation=%s model=%s "
        "input_tokens=%s output_tokens=%s "
        "total_tokens=%s elapsed=%.2fs",
        operation,
        model,
        getattr(
            usage,
            "prompt_token_count",
            None,
        ),
        getattr(
            usage,
            "candidates_token_count",
            None,
        ),
        getattr(
            usage,
            "total_token_count",
            None,
        ),
        elapsed,
    )


# ==================================================
# 공통 구조화 응답 생성
# ==================================================

def generate_structured_response(
    *,
    operation: str,
    system_instruction: str,
    prompt: str,
    output_schema: type[BaseModel],
    response_schema: type[ResponseT],
) -> ResponseT:
    """
    Gemini 요청부터 Pydantic 검증까지 통합 처리한다.
    """

    api_key, model = get_gemini_settings()

    validate_prompt(
        system_instruction,
        prompt,
    )

    start_time = time.perf_counter()

    response = request_with_retry(

        api_key=api_key,

        model=model,

        system_instruction=system_instruction,

        prompt=prompt,

        output_schema=output_schema,
    )

    elapsed = (
        time.perf_counter()
        - start_time
    )

    # 검증에 실패하는 응답도 토큰을
    # 사용했을 수 있으므로 먼저 기록한다.
    log_usage(
        operation=operation,
        model=model,
        response=response,
        elapsed=elapsed,
    )

    result = validate_response(
        response,
        response_schema,
    )

    logger.info(
        "Gemini JSON 검증 성공: operation=%s",
        operation,
    )

    return result


# ==================================================
# 개별 뉴스 AI 분석
# ==================================================

def generate_news_analysis(
    prompt: str,
) -> NewsAnalysisResponse:
    """
    개별 경제 뉴스 분석 결과를 생성한다.
    """

    return generate_structured_response(

        operation="news_analysis",

        system_instruction=(
            NEWS_ANALYSIS_SYSTEM_INSTRUCTION
        ),

        prompt=prompt,

        output_schema=NewsAnalysisOutput,

        response_schema=NewsAnalysisResponse,
    )


# ==================================================
# 일별 경제 브리핑 생성
# ==================================================

def generate_daily_briefing(
    prompt: str,
) -> DailyBriefingResponse:
    """
    일별 경제 뉴스 종합 브리핑을 생성한다.
    """

    return generate_structured_response(

        operation="daily_briefing",

        system_instruction=(
            DAILY_BRIEFING_SYSTEM_INSTRUCTION
        ),

        prompt=prompt,

        output_schema=DailyBriefingOutput,

        response_schema=DailyBriefingResponse,
    )