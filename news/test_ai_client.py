import json

from types import SimpleNamespace

from unittest.mock import patch

import httpx

from django.test import (
    SimpleTestCase,
    override_settings,
)

from google.genai import types, errors

from news.ai_client import (
    generate_news_analysis,
    generate_daily_briefing,
)

from news.ai_schemas import (
    NewsAnalysisOutput,
    NewsAnalysisResponse,
    DailyBriefingOutput,
    DailyBriefingResponse,
)

from news.constants import (
    AI_REQUEST_TIMEOUT_MS,
    AI_MAX_INPUT_CHARS,
    AI_MAX_OUTPUT_TOKENS,
    AI_RETRY_DELAY_SECONDS,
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


# ==================================================
# 테스트용 응답 생성 함수
# ==================================================

def make_response(
    data,
    finish_reason=types.FinishReason.STOP,
):

    return SimpleNamespace(

        text=json.dumps(
            data,
            ensure_ascii=False,
        ),

        candidates=[
            SimpleNamespace(
                finish_reason=finish_reason,
            ),
        ],

        usage_metadata=SimpleNamespace(
            prompt_token_count=168,
            candidates_token_count=182,
            total_token_count=350,
        ),
    )


def make_api_error(code):
    """
    Gemini API 오류 응답을 생성한다.
    """

    return errors.APIError(
        code,
        {
            "error": {
                "code": code,
                "message": "Test API error",
                "status": "UNKNOWN",
            },
        },
    )


@override_settings(
    GEMINI_API_KEY="test-api-key",
    GEMINI_MODEL="test-model",
)
class GeminiClientTests(SimpleTestCase):

    def setUp(self):

        self.news_data = {
            "title_ko": "가상 금리 정책 발표",
            "summary": "가상의 금리 인상 상황입니다.",
            "category": "통화정책",
            "keywords": ["금리", "엔화"],
            "impact": "UNCERTAIN",
            "analysis": (
                "원화 관련 정보가 부족합니다."
            ),
            "is_key_event": False,
            "event_date": None,
        }

        self.briefing_data = {
            "title": "엔화 경제 브리핑",
            "summary": (
                "금리 정책에 대한 "
                "가상의 분석 결과입니다."
            ),
            "keywords": ["금리", "환율"],
        }

        # 실제 Gemini Client를 Mock으로 대체
        patcher = patch(
            "news.ai_client.genai.Client"
        )

        self.mock_client = patcher.start()

        self.addCleanup(
            patcher.stop
        )

        self.mock_generate = (
            self.mock_client.return_value
            .__enter__.return_value
            .models.generate_content
        )

        self.mock_generate.return_value = (
            make_response(
                self.news_data
            )
        )

    # 1. 정상 개별 뉴스 분석
    def test_generate_news_analysis(self):

        result = generate_news_analysis(
            "Test news prompt"
        )

        self.assertIsInstance(
            result,
            NewsAnalysisResponse,
        )

        self.assertEqual(
            result.impact,
            "UNCERTAIN",
        )

        self.mock_generate.assert_called_once()

        kwargs = (
            self.mock_generate.call_args.kwargs
        )

        self.assertEqual(
            kwargs["model"],
            "test-model",
        )

        self.assertEqual(
            kwargs["contents"],
            "Test news prompt",
        )

        self.assertEqual(
            kwargs["config"].system_instruction,
            NEWS_ANALYSIS_SYSTEM_INSTRUCTION,
        )

        self.assertEqual(
            kwargs["config"].response_schema,
            NewsAnalysisOutput,
        )

    # 2. 정상 종합 브리핑 생성
    def test_generate_daily_briefing(self):

        self.mock_generate.return_value = (
            make_response(
                self.briefing_data
            )
        )

        result = generate_daily_briefing(
            "Test briefing prompt"
        )

        self.assertIsInstance(
            result,
            DailyBriefingResponse,
        )

        self.assertEqual(
            result.title,
            self.briefing_data["title"],
        )

        kwargs = (
            self.mock_generate.call_args.kwargs
        )

        self.assertEqual(
            kwargs["config"].system_instruction,
            DAILY_BRIEFING_SYSTEM_INSTRUCTION,
        )

        self.assertEqual(
            kwargs["config"].response_schema,
            DailyBriefingOutput,
        )

    # 3. API Key 미설정
    @override_settings(
        GEMINI_API_KEY=""
    )
    def test_missing_api_key(self):

        with self.assertRaises(
            AIConfigurationError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_client.assert_not_called()

    # 4. Gemini 모델 미설정
    @override_settings(
        GEMINI_MODEL=""
    )
    def test_missing_model(self):

        with self.assertRaises(
            AIConfigurationError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_client.assert_not_called()

    # 5. 빈 Prompt 입력
    def test_empty_prompt(self):

        for prompt in ("", "   ", None):

            with self.subTest(
                prompt=prompt
            ):

                with self.assertRaises(
                    AIRequestError
                ):

                    generate_news_analysis(
                        prompt
                    )

        self.mock_client.assert_not_called()

    # 6. 입력 크기 초과
    def test_prompt_too_large(self):

        with self.assertRaises(
            AIRequestError
        ):

            generate_news_analysis(
                "가" * (
                    AI_MAX_INPUT_CHARS + 1
                )
            )

        self.mock_client.assert_not_called()

    # 7. HTTP 및 출력 설정 확인
    def test_request_configuration(self):

        generate_news_analysis(
            "Test prompt"
        )

        client_kwargs = (
            self.mock_client.call_args.kwargs
        )

        http_options = (
            client_kwargs["http_options"]
        )

        self.assertEqual(
            http_options.timeout,
            AI_REQUEST_TIMEOUT_MS,
        )

        self.assertEqual(
            http_options.retry_options.attempts,
            1,
        )

        kwargs = (
            self.mock_generate.call_args.kwargs
        )

        self.assertEqual(
            kwargs["config"].max_output_tokens,
            AI_MAX_OUTPUT_TOKENS,
        )

        self.assertEqual(
            kwargs["config"].response_mime_type,
            "application/json",
        )

    # 8. 인증 오류 및 재시도 방지
    def test_authentication_error(self):

        for code in (401, 403):

            with self.subTest(code=code):

                self.mock_generate.reset_mock()

                self.mock_generate.side_effect = (
                    make_api_error(code)
                )

                with self.assertRaises(
                    AIAuthenticationError
                ):

                    generate_news_analysis(
                        "Test prompt"
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    1,
                )

    # 9. 사용량 제한 및 재시도 방지
    def test_rate_limit_error(self):

        self.mock_generate.side_effect = (
            make_api_error(429)
        )

        with self.assertRaises(
            AIRateLimitError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_generate.assert_called_once()

    # 10. 모델 설정 오류
    def test_model_not_found(self):

        self.mock_generate.side_effect = (
            make_api_error(404)
        )

        with self.assertRaises(
            AIConfigurationError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_generate.assert_called_once()

    # 11. 잘못된 요청
    def test_bad_request(self):

        self.mock_generate.side_effect = (
            make_api_error(400)
        )

        with self.assertRaises(
            AIRequestError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_generate.assert_called_once()

    # 12. 일시적인 서버 오류 이후 성공
    @patch("news.ai_client.time.sleep")
    def test_retry_success(
        self,
        mock_sleep,
    ):

        self.mock_generate.side_effect = [
            make_api_error(503),
            make_response(self.news_data),
        ]

        result = generate_news_analysis(
            "Test prompt"
        )

        self.assertIsInstance(
            result,
            NewsAnalysisResponse,
        )

        self.assertEqual(
            self.mock_generate.call_count,
            2,
        )

        mock_sleep.assert_called_once_with(
            AI_RETRY_DELAY_SECONDS
        )

    # 13. 재시도 횟수 초과
    @patch("news.ai_client.time.sleep")
    def test_retry_exhausted(
        self,
        mock_sleep,
    ):

        self.mock_generate.side_effect = (
            make_api_error(503)
        )

        with self.assertRaises(
            AITransientError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.assertEqual(
            self.mock_generate.call_count,
            2,
        )

        mock_sleep.assert_called_once()

    # 14. Timeout 오류
    def test_timeout_error(self):

        self.mock_generate.side_effect = (
            httpx.ReadTimeout(
                "Test timeout"
            )
        )

        with self.assertRaises(
            AITimeoutError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_generate.assert_called_once()

    # 15. 연결 실패 이후 재시도
    @patch("news.ai_client.time.sleep")
    def test_connection_retry(
        self,
        mock_sleep,
    ):

        self.mock_generate.side_effect = [
            httpx.ConnectError(
                "Test connection error"
            ),
            make_response(self.news_data),
        ]

        result = generate_news_analysis(
            "Test prompt"
        )

        self.assertIsInstance(
            result,
            NewsAnalysisResponse,
        )

        self.assertEqual(
            self.mock_generate.call_count,
            2,
        )

        mock_sleep.assert_called_once()

    # 16. 빈 응답
    def test_empty_response(self):

        response = make_response(
            self.news_data
        )

        response.text = ""

        self.mock_generate.return_value = (
            response
        )

        with self.assertRaises(
            AIResponseError
        ):

            generate_news_analysis(
                "Test prompt"
            )

        self.mock_generate.assert_called_once()

    # 17. 정상적으로 종료되지 않은 응답
    def test_incomplete_response(self):

        self.mock_generate.return_value = (
            make_response(
                self.news_data,
                finish_reason=(
                    types.FinishReason.MAX_TOKENS
                ),
            )
        )

        with self.assertRaises(
            AIResponseError
        ):

            generate_news_analysis(
                "Test prompt"
            )

    # 18. 잘못된 JSON 및 Schema
    def test_invalid_json_response(self):

        cases = [
            "{invalid JSON}",
            json.dumps({
                **self.news_data,
                "impact": "VERY_STRONG",
            }),
        ]

        for text in cases:

            with self.subTest(text=text):

                response = make_response(
                    self.news_data
                )

                response.text = text

                self.mock_generate.return_value = (
                    response
                )

                with self.assertRaises(
                    AIResponseError
                ):

                    generate_news_analysis(
                        "Test prompt"
                    )

    # 19. 응답 후보가 없는 경우
    def test_missing_candidates(self):

        response = make_response(
            self.news_data
        )

        response.candidates = []

        self.mock_generate.return_value = (
            response
        )

        with self.assertRaises(
            AIResponseError
        ):

            generate_news_analysis(
                "Test prompt"
            )

    # 20. 사용량 Logging 및 민감 정보 제외
    def test_usage_logging(self):

        with self.assertLogs(
            "news.ai_client",
            level="INFO",
        ) as logs:

            generate_news_analysis(
                "private-test-prompt"
            )

        output = "\n".join(
            logs.output
        )

        self.assertIn(
            "input_tokens=168",
            output,
        )

        self.assertIn(
            "output_tokens=182",
            output,
        )

        self.assertIn(
            "total_tokens=350",
            output,
        )

        self.assertNotIn(
            "test-api-key",
            output,
        )

        self.assertNotIn(
            "private-test-prompt",
            output,
        )