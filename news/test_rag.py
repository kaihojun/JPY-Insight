import os
import json
from datetime import timedelta
from unittest import skipIf

try:
    import chromadb
except ModuleNotFoundError as exc:
    if exc.name != "chromadb":
        raise
    chromadb = None

from uuid import uuid4
from unittest.mock import patch
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from news import rag
from news.exceptions import AIBudgetExceededError, AIResponseError
from news.models import News, AIRequestBudget, RAGRequestBudget


def vector(first=True):
    return [
        1.0 if first else 0.0,
        0.0 if first else 1.0
    ] + [0.0] * (rag.DIMENSION - 2)


@skipIf(chromadb is None, "선택 의존성 ChromaDB 미설치")
class RAGClientTests(TestCase):
    @patch("chromadb.HttpClient")
    @patch.dict(os.environ, {"JPY_RAG_CHROMA_PORT": "8001"})
    def test_http_client_uses_shared_local_server(self, client):
        self.assertEqual(
            rag.collection(), client.return_value.get_or_create_collection.return_value
        )
        self.assertEqual(client.call_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(client.call_args.kwargs["port"], 8001)
        kwargs = client.return_value.get_or_create_collection.call_args.kwargs
        self.assertIsNone(kwargs["embedding_function"])
        self.assertTrue(kwargs["name"].startswith("jpy_news_v1_"))

    @patch("chromadb.HttpClient", side_effect=ConnectionError)
    def test_http_server_unavailable_is_rag_error(self, client):
        with self.assertRaises(rag.RAGError):
            rag.collection()


@skipIf(chromadb is None, "선택 의존성 ChromaDB 미설치")
class RAGTests(TestCase):

    def setUp(self):
        client = chromadb.EphemeralClient()

        index = client.create_collection(
            name=f"test_rag_{uuid4().hex}",
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )

        self.addCleanup(client.delete_collection, index.name)

        collection_patch = patch(
            "news.rag.collection",
            return_value=index,
        )
        collection_patch.start()
        self.addCleanup(collection_patch.stop)

        self.settings = override_settings(
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="test-model",
            DEMO_NEWS_MODE=False,
        )
        self.settings.enable()
        self.addCleanup(self.settings.disable)

        self.env = patch.dict(os.environ, {
            "JPY_RAG_ENABLED": "true",
            "JPY_RAG_EMBEDDING_MODEL": "gemini-embedding-001",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

        self.news = self.make_news("a")

        self.user = get_user_model().objects.create_user(
            username="rag-user",
            password="test",
        )

        self.demo = get_user_model().objects.create_user(
            username="rag-demo",
            is_demo=True,
        )

        self.url = reverse("news:rag_qa")

    def make_news(self, suffix, **overrides):
        values = {
            "title": "Monetary policy",
            "title_ko": "연준 금리 발표",
            "source": "Federal Reserve",
            "source_url": (
                "https://www.federalreserve.gov/"
                f"newsevents/pressreleases/monetary{suffix}.htm"
            ),
            "summary": "연준의 통화정책 발표",
            "analysis": "금리 차이로 엔화에 영향 가능",
            "category": "통화정책",
            "impact": News.Impact.UNCERTAIN,
            "analysis_allowed": True,
            "analysis_status": News.AnalysisStatus.COMPLETED,
            "published_at": timezone.now(),
            "keywords": ["금리", "엔화"],
            "source_excerpt": "ORIGINAL_SECRET_RAW_TEXT",
        }

        values.update(overrides)

        return News.objects.create(**values)

    @patch("news.rag.embed", return_value=vector())
    def test_actual_chroma_incremental_and_policy(self, embedding):
        self.make_news("b", analysis_allowed=False)

        self.make_news(
            "c",
            analysis_status=News.AnalysisStatus.PENDING,
        )

        self.make_news(
            "d",
            source_url="https://example.org/article",
            source="Other",
        )

        first = rag.index_news()

        self.assertEqual(first["indexed"], 1)
        self.assertEqual(rag.index_news()["unchanged"], 1)
        self.assertEqual(embedding.call_count, 1)

        self.assertNotIn(
            "ORIGINAL_SECRET_RAW_TEXT",
            embedding.call_args.args[0],
        )

        self.assertEqual(rag.collection().count(), 1)

        hits = rag.retrieve("금리", rag.collection())

        self.assertEqual(
            [h.news.pk for h in hits],
            [self.news.pk],
        )

        self.assertTrue(embedding.call_args.kwargs["query"])

    @patch("news.rag.embed", return_value=vector())
    def test_changed_news_not_served_until_reindexed(self, embedding):
        rag.index_news()

        self.news.summary = "정정된 요약"
        self.news.save()

        self.assertEqual(
            rag.retrieve("질문", rag.collection()),
            [],
        )

        self.assertEqual(rag.index_news()["indexed"], 1)

        self.assertIn(
            "정정된 요약",
            rag.retrieve("질문", rag.collection())[0].document,
        )

    @patch("news.rag.embed", return_value=vector())
    def test_deleted_or_revoked_news_removed(self, embedding):
        rag.index_news()

        self.news.analysis_allowed = False
        self.news.save()

        self.assertEqual(
            rag.retrieve("질문", rag.collection()),
            [],
        )

        self.assertEqual(rag.index_news()["removed"], 1)
        self.assertEqual(rag.collection().count(), 0)

    @patch("news.rag.embed", return_value=vector())
    def test_index_limit(self, embedding):
        self.make_news("x")

        self.assertEqual(rag.index_news(limit=1)["deferred"], 1)
        self.assertEqual(rag.index_news(limit=1)["indexed"], 1)
        self.assertEqual(embedding.call_count, 2)

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_grounded_answer_and_separate_budget(
        self, generate, embedding
    ):
        rag.index_news()

        generate.return_value = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    finish_reason=rag.types.FinishReason.STOP,
                )
            ],
            text=json.dumps({
                "answer": f"[{self.news.pk}] 금리 차이로 영향 가능",
                "sufficient_evidence": True,
                "source_ids": [self.news.pk],
            }),
        )

        # 기존 뉴스 분석 예산이 소진되어도 RAG 사용 가능
        AIRequestBudget.objects.create(
            day=timezone.localdate(),
            reserved_attempts=30,
        )

        result = rag.answer_question("금리 정책")

        self.assertTrue(result.sufficient_evidence)

        self.assertEqual(
            result.sources[0].news.source_url,
            self.news.source_url,
        )

        # 기존 뉴스 분석 예산 유지
        self.assertEqual(
            AIRequestBudget.objects.get().reserved_attempts,
            30,
        )

        # 별도 RAG 예산만 증가
        self.assertEqual(
            RAGRequestBudget.objects.get().reserved_questions,
            1,
        )

        self.assertEqual(generate.call_count, 1)

        self.assertIn(
            str(self.news.pk),
            generate.call_args.kwargs["prompt"],
        )

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_unknown_citation_rejected(self, generate, embedding):
        rag.index_news()

        generate.return_value = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    finish_reason=rag.types.FinishReason.STOP,
                )
            ],
            text=json.dumps({
                "answer": "근거 없음",
                "sufficient_evidence": True,
                "source_ids": [99999],
            }),
        )

        with self.assertRaises(AIResponseError):
            rag.answer_question("금리")

    @patch("news.rag.embed", return_value=vector())
    def test_recent_search_prefilters_before_similarity_ranking(self, embedding):
        now = timezone.now()
        self.news.published_at = now - timedelta(days=1)
        self.news.summary = "최근 발표 자료"
        self.news.save()
        for i in range(22):
            self.make_news(f"old{i}", published_at=now - timedelta(days=400))
        self.make_news("future", published_at=now + timedelta(days=1))
        self.make_news("undated", published_at=None)
        recent_vector = [0.8, 0.6] + [0.0] * (rag.DIMENSION - 2)
        embedding.side_effect = lambda text, **kwargs: (
            recent_vector if "최근 발표 자료" in text else vector()
        )
        rag.index_news()
        hits = rag.retrieve("최근 금리 정책", rag.collection(), now=now)
        self.assertEqual([h.news.pk for h in hits], [self.news.pk])

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_recent_question_without_recent_index_never_uses_old_news(self, generate, embedding):
        now = timezone.now()
        self.news.published_at = now - timedelta(days=400)
        self.news.save()
        rag.index_news()
        self.make_news("not-indexed", published_at=now)
        result = rag.answer_question("최근 엔화 약세 요인은?")
        self.assertFalse(result.sufficient_evidence)
        self.assertIn("최근 30일", result.text)
        generate.assert_not_called()
        self.assertEqual(embedding.call_count, 1)
        hits = rag.retrieve("과거 금리 정책", rag.collection(), now=now)
        self.assertEqual([h.news.pk for h in hits], [self.news.pk])

    @patch("news.rag.embed", return_value=vector())
    def test_recent_cutoff_is_inclusive(self, embedding):
        now = timezone.now()
        self.news.published_at = now - timedelta(days=30)
        self.news.save()
        self.make_news("outside", published_at=now - timedelta(days=30, seconds=1))
        rag.index_news()
        for question in ("최근 금리", "최신 금리", "요즘 금리"):
            with self.subTest(question=question):
                hits = rag.retrieve(question, rag.collection(), now=now)
                self.assertEqual([h.news.pk for h in hits], [self.news.pk])

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_recent_prompt_contains_kst_time_and_only_recent_news(self, generate, embedding):
        old = self.make_news("older", published_at=timezone.now() - timedelta(days=400))
        rag.index_news()
        generate.return_value = SimpleNamespace(
            candidates=[SimpleNamespace(finish_reason=rag.types.FinishReason.STOP)],
            text=json.dumps({
                "answer": f"금리 차이로 영향 가능 [{self.news.pk}]",
                "sufficient_evidence": True,
                "source_ids": [self.news.pk],
            }),
        )
        self.assertTrue(rag.answer_question("최근 금리").sufficient_evidence)
        prompt = json.loads(generate.call_args.kwargs["prompt"])
        self.assertTrue(prompt["recent_only"])
        self.assertTrue(prompt["current_time_kst"].endswith("+09:00"))
        self.assertEqual([n["id"] for n in prompt["news"]], [self.news.pk])
        self.assertNotIn(old.pk, [n["id"] for n in prompt["news"]])

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_body_citations_must_match_valid_source_ids(self, generate, embedding):
        rag.index_news()
        pk = self.news.pk
        for answer in (
            f"근거 [{pk}]와 잘못된 출처 [99999]",
            "인용 번호 누락",
            f"잘못된 인용 [{pk}, 99999]",
            f"잘못된 형식 [0{pk}]",
        ):
            with self.subTest(answer=answer):
                generate.return_value = SimpleNamespace(
                    candidates=[SimpleNamespace(finish_reason=rag.types.FinishReason.STOP)],
                    text=json.dumps({
                        "answer": answer,
                        "sufficient_evidence": True,
                        "source_ids": [pk],
                    }),
                )
                with self.assertRaises(AIResponseError):
                    rag.answer_question("금리")
        generate.return_value = SimpleNamespace(
            candidates=[SimpleNamespace(finish_reason=rag.types.FinishReason.STOP)],
            text=json.dumps({
                "answer": f"금리 정보 [{pk}], 엔화 영향 [{pk}]",
                "sufficient_evidence": True,
                "source_ids": [pk],
            }),
        )
        self.assertTrue(rag.answer_question("금리").sufficient_evidence)

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_body_citation_not_listed_in_source_ids_rejected(self, generate, embedding):
        other = self.make_news("other")
        rag.index_news()
        generate.return_value = SimpleNamespace(
            candidates=[SimpleNamespace(finish_reason=rag.types.FinishReason.STOP)],
            text=json.dumps({
                "answer": f"실제 뉴스 [{self.news.pk}][{other.pk}]",
                "sufficient_evidence": True,
                "source_ids": [self.news.pk],
            }),
        )
        with self.assertRaises(AIResponseError):
            rag.answer_question("금리")

    @patch("news.rag.request_gemini")
    @patch("news.rag.embed")
    def test_distant_result_skips_generation(self, embedding, generate):
        embedding.side_effect = [vector(), vector(False)]

        rag.index_news()

        result = rag.answer_question("무관 질문")

        self.assertFalse(result.sufficient_evidence)
        generate.assert_not_called()

    @patch("news.rag.embed")
    def test_empty_index_avoids_api_budget(self, embedding):
        self.assertFalse(
            rag.answer_question("금리").sufficient_evidence
        )

        embedding.assert_not_called()

        self.assertFalse(AIRequestBudget.objects.exists())
        self.assertFalse(RAGRequestBudget.objects.exists())

    @patch("news.rag.embed", return_value=vector())
    def test_rag_budget_exhausted_no_question_embedding(self, embedding):
        rag.index_news()

        RAGRequestBudget.objects.create(
            day=timezone.localdate(),
            reserved_questions=20,
        )

        with self.assertRaises(AIBudgetExceededError):
            rag.answer_question("금리")

        # 초기 뉴스 임베딩 이후 추가 호출 없음
        self.assertEqual(embedding.call_count, 1)

        self.assertEqual(
            RAGRequestBudget.objects.get().reserved_questions,
            20,
        )

        self.assertFalse(AIRequestBudget.objects.exists())

    def test_anonymous_and_demo_and_invalid_question(self):
        self.assertEqual(
            self.client.get(self.url).status_code,
            302,
        )

        self.client.force_login(self.demo)

        self.assertEqual(
            self.client.post(
                self.url,
                {"question": "금리"},
            ).status_code,
            403,
        )

        self.client.force_login(self.user)

        self.assertEqual(
            self.client.get(self.url).status_code,
            200,
        )

        self.assertEqual(
            self.client.post(
                self.url,
                {"question": ""},
            ).status_code,
            400,
        )

        self.assertEqual(
            self.client.post(
                self.url,
                {"question": "가" * 501},
            ).status_code,
            400,
        )

        with patch.dict(os.environ, {"JPY_RAG_ENABLED": "false"}):
            self.assertEqual(
                self.client.post(
                    self.url,
                    {"question": "금리"},
                ).status_code,
                403,
            )

    @override_settings(DEMO_NEWS_MODE=True)
    def test_isolated_demo_cannot_run_rag(self):
        with self.assertRaises(rag.RAGError):
            rag.index_news()

        self.client.force_login(self.user)

        self.assertEqual(
            self.client.post(
                self.url,
                {"question": "금리"},
            ).status_code,
            403,
        )

    @patch("news.rag.embed", return_value=vector())
    @patch("news.rag.request_gemini")
    def test_grouped_citations_and_text_brackets(self, generate, embedding):
        other = self.make_news("grouped-citation")
        rag.index_news()

        pk = self.news.pk
        other_pk = other.pk

        generate.return_value = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    finish_reason=rag.types.FinishReason.STOP
                )
            ],
            text=json.dumps({
                "answer": f"[요약] 경제 동향 [{pk}, {other_pk}]",
                "sufficient_evidence": True,
                "source_ids": [pk, other_pk],
            }),
        )

        result = rag.answer_question("금리")

        self.assertTrue(result.sufficient_evidence)
        self.assertEqual(
            result.text,
            f"[요약] 경제 동향 [{pk}][{other_pk}]"
        )

