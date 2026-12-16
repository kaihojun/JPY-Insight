import json

from datetime import date

from django.test import SimpleTestCase

from pydantic import ValidationError

from news.ai_schemas import (
    NewsAnalysisOutput,
    NewsAnalysisResponse,
    DailyBriefingOutput,
    DailyBriefingResponse,
)


class NewsAnalysisSchemaTests(SimpleTestCase):

    def setUp(self):

        self.valid_data = {
            "title_ko": "일본은행 통화정책 발표",
            "summary": (
                "일본은행이 통화정책 방향을 발표했습니다."
            ),
            "category": "통화정책",
            "keywords": [
                "일본은행",
                "기준금리",
                "엔화",
            ],
            "impact": "UNCERTAIN",
            "analysis": (
                "한국의 금리 및 원화 관련 정보가 "
                "부족하여 영향을 단정하기 어렵습니다."
            ),
            "is_key_event": True,
            "event_date": "2026-12-16",
        }

    def validate(self, **overrides):

        data = {
            **self.valid_data,
            **overrides,
        }

        return NewsAnalysisResponse.model_validate_json(
            json.dumps(
                data,
                ensure_ascii=False,
            )
        )

    # 1. 정상 뉴스 응답
    def test_valid_news_response(self):

        result = self.validate()

        self.assertEqual(
            result.title_ko,
            "일본은행 통화정책 발표",
        )

        self.assertEqual(
            result.impact,
            "UNCERTAIN",
        )

        self.assertEqual(
            result.event_date,
            date(2026, 12, 16),
        )

        self.assertTrue(
            result.is_key_event
        )

    # 2. 앞뒤 공백 제거
    def test_text_is_stripped(self):

        result = self.validate(
            title_ko="  일본은행 발표  ",
            summary="  통화정책 요약  ",
            analysis="  영향 분석  ",
            keywords=[" 금리 ", " 환율 "],
        )

        self.assertEqual(
            result.title_ko,
            "일본은행 발표",
        )

        self.assertEqual(
            result.summary,
            "통화정책 요약",
        )

        self.assertEqual(
            result.analysis,
            "영향 분석",
        )

        self.assertEqual(
            result.keywords,
            ["금리", "환율"],
        )

    # 3. 이벤트 날짜 null 허용
    def test_null_event_date(self):

        result = self.validate(
            event_date=None,
        )

        self.assertIsNone(
            result.event_date
        )

        result = self.validate(
            is_key_event=False,
            event_date=None,
        )

        self.assertFalse(
            result.is_key_event
        )

    # 4. 필수 필드 누락
    def test_missing_required_field(self):

        for field_name in self.valid_data:

            with self.subTest(
                field=field_name
            ):

                data = self.valid_data.copy()

                del data[field_name]

                with self.assertRaises(
                    ValidationError
                ):

                    NewsAnalysisResponse.model_validate_json(
                        json.dumps(data)
                    )

    # 5. 정의되지 않은 필드
    def test_extra_field(self):

        with self.assertRaises(
            ValidationError
        ):

            self.validate(
                confidence=0.95,
            )

    # 6. 잘못된 분류값
    def test_invalid_classification(self):

        cases = [
            {"impact": "VERY_STRONG"},
            {"impact": "strong"},
            {"impact": "UP"},
            {"category": "스포츠"},
        ]

        for case in cases:

            with self.subTest(case=case):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(**case)

    # 7. 빈 문자열 및 제어 문자
    def test_invalid_text(self):

        cases = [
            {"title_ko": ""},
            {"summary": "   "},
            {"analysis": ""},
            {"title_ko": "제목\x00"},
        ]

        for case in cases:

            with self.subTest(case=case):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(**case)

    # 8. 문자열 길이 제한
    def test_text_length(self):

        cases = [
            {"title_ko": "가" * 301},
            {"summary": "가" * 1501},
            {"analysis": "가" * 2001},
        ]

        for case in cases:

            with self.subTest(case=case):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(**case)

        result = self.validate(
            title_ko="가" * 300,
        )

        self.assertEqual(
            len(result.title_ko),
            300,
        )

    # 9. 잘못된 키워드
    def test_invalid_keywords(self):

        cases = [
            [],
            ["금리"] * 11,
            ["금리", ""],
            ["금리", "   "],
            ["가" * 31],
            ["금리", 123],
            "금리",
            None,
        ]

        for keywords in cases:

            with self.subTest(
                keywords=keywords
            ):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(
                        keywords=keywords
                    )

    # 10. 중복 키워드
    def test_duplicate_keywords(self):

        cases = [
            ["금리", "금리"],
            ["금리", " 금리 "],
            ["FOMC", "fomc"],
        ]

        for keywords in cases:

            with self.subTest(
                keywords=keywords
            ):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(
                        keywords=keywords
                    )

    # 11. Boolean 자료형 검증
    def test_strict_boolean(self):

        cases = [
            "true",
            "false",
            1,
            0,
            None,
        ]

        for value in cases:

            with self.subTest(value=value):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(
                        is_key_event=value
                    )

    # 12. 잘못된 날짜
    def test_invalid_event_date(self):

        cases = [
            "2026-02-30",
            "2026-13-01",
            "2026-12-32",
            "20261216",
            "2026-12-16T09:00:00",
            "unknown",
            123456789,
        ]

        for value in cases:

            with self.subTest(value=value):

                with self.assertRaises(
                    ValidationError
                ):

                    self.validate(
                        event_date=value
                    )

    # 13. 이벤트 필드 간 관계 검증
    def test_event_field_consistency(self):

        with self.assertRaises(
            ValidationError
        ):

            self.validate(
                is_key_event=False,
                event_date="2026-12-16",
            )

    # 14. 잘못된 JSON 형식
    def test_invalid_json(self):

        cases = [
            "not json",
            "{invalid json}",
            "[]",
            "",
        ]

        for value in cases:

            with self.subTest(value=value):

                with self.assertRaises(
                    ValidationError
                ):

                    NewsAnalysisResponse.model_validate_json(
                        value
                    )


class DailyBriefingSchemaTests(SimpleTestCase):

    def setUp(self):

        self.valid_data = {
            "title": "오늘의 엔화 경제 브리핑",
            "summary": (
                "일본과 미국의 통화정책이 "
                "엔화 가치에 영향을 줄 수 있습니다."
            ),
            "keywords": [
                "일본은행",
                "연준",
                "환율",
            ],
        }

    # 15. 정상 브리핑 응답
    def test_valid_briefing_response(self):

        result = (
            DailyBriefingResponse.model_validate_json(
                json.dumps(
                    self.valid_data
                )
            )
        )

        self.assertEqual(
            result.title,
            self.valid_data["title"],
        )

        self.assertEqual(
            result.keywords,
            self.valid_data["keywords"],
        )

        self.assertEqual(
            result.model_dump(),
            self.valid_data,
        )

    # 16. 잘못된 브리핑 응답
    def test_invalid_briefing_response(self):

        cases = [
            {"title": ""},
            {"title": "가" * 301},
            {"summary": "   "},
            {"summary": "가" * 3001},
            {"keywords": []},
            {"keywords": ["금리", "금리"]},
            {"keywords": "금리"},
            {"news_count": 10},
            {"strong_count": 5},
        ]

        for overrides in cases:

            with self.subTest(
                overrides=overrides
            ):

                data = {
                    **self.valid_data,
                    **overrides,
                }

                with self.assertRaises(
                    ValidationError
                ):

                    DailyBriefingResponse.model_validate_json(
                        json.dumps(data)
                    )

        for field_name in self.valid_data:

            with self.subTest(
                missing=field_name
            ):

                data = self.valid_data.copy()

                del data[field_name]

                with self.assertRaises(
                    ValidationError
                ):

                    DailyBriefingResponse.model_validate_json(
                        json.dumps(data)
                    )


class GeminiOutputSchemaTests(SimpleTestCase):

    # 17. API 요청용 및 내부 검증용 필드 일치
    def test_schema_field_consistency(self):

        self.assertEqual(
            set(
                NewsAnalysisOutput.model_fields
            ),
            set(
                NewsAnalysisResponse.model_fields
            ),
        )

        self.assertEqual(
            set(
                DailyBriefingOutput.model_fields
            ),
            set(
                DailyBriefingResponse.model_fields
            ),
        )