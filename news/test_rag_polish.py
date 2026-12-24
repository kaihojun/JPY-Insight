"""RAG display, shared budget and automatic indexing tests (no external APIs)."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from filelock import FileLock

from news import rag
from news.ai_budget import reserve_rag_question
from news.exceptions import AIResponseError, AIBudgetExceededError
from news.models import News, RAGRequestBudget
from news.rag_views import answer_display
from news.scheduler import run_auto_rag_index


def hit(pk):
    news = News(
        pk=pk, title=f"뉴스 제목 {pk}", source="Federal Reserve",
        source_url=f"https://www.federalreserve.gov/newsevents/pressreleases/monetary{pk}.htm",
        published_at=timezone.now(), summary="뉴스 요약",
    )
    return rag.SearchHit(news, 0.9, "test document")


@override_settings(DEMO_NEWS_MODE=False)
@patch.dict("os.environ", {"JPY_RAG_ENABLED": "true"})
class RAGDisplayTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="rag-display")
        self.client.force_login(self.user)
        self.url = reverse("news:rag_qa")

    def test_remaining_budget_get_is_read_only_and_daily(self):
        RAGRequestBudget.objects.create(
            day=timezone.localdate() - timedelta(days=1), reserved_questions=20,
        )
        response = self.client.get(self.url)
        self.assertContains(response, "오늘 남은 질문 20/20회")
        self.assertEqual(RAGRequestBudget.objects.count(), 1)
        RAGRequestBudget.objects.create(day=timezone.localdate(), reserved_questions=2)
        self.assertContains(self.client.get(self.url), "오늘 남은 질문 18/20회")

    @patch("news.rag_views.answer_question")
    def test_post_recounts_and_renders_linked_sequential_citations(self, answer_question):
        def generate(_question):
            reserve_rag_question()
            return rag.Answer(
                "첫 번째 사실 [49].\n\n두 번째 사실 [13] 및 [49]. <script>alert(1)</script>",
                [hit(13), hit(49)], True,
            )
        answer_question.side_effect = generate
        response = self.client.post(self.url, {"question": "금리"})
        self.assertContains(response, "오늘 남은 질문 19/20회")
        self.assertContains(response, 'href="#rag-source-1"', count=2)
        self.assertContains(response, 'href="#rag-source-2"', count=1)
        self.assertContains(response, 'id="rag-source-1"', count=1)
        self.assertContains(response, 'id="rag-source-2"', count=1)
        self.assertContains(response, "[1] 뉴스 제목 49")
        self.assertContains(response, "[2] 뉴스 제목 13")
        self.assertNotContains(response, "[49]")
        self.assertNotContains(response, "[13]")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertEqual(len(response.context["answer_display"]["paragraphs"]), 2)

    @patch("news.rag_views.answer_question")
    def test_failed_question_refreshes_reserved_count(self, answer_question):
        def fail(_question):
            reserve_rag_question()
            raise AIResponseError("bad reply")
        answer_question.side_effect = fail
        response = self.client.post(self.url, {"question": "금리"})
        self.assertContains(response, "오늘 남은 질문 19/20회", status_code=503)

    @patch("news.rag_views.answer_question", side_effect=AIBudgetExceededError)
    def test_exhausted_budget_disables_submit_and_rejects_direct_post(self, answer_question):
        RAGRequestBudget.objects.create(day=timezone.localdate(), reserved_questions=20)
        response = self.client.get(self.url)
        self.assertContains(response, "오늘 남은 질문 0/20회")
        self.assertInHTML(
            '<button class="btn btn-primary" type="submit" id="rag-submit" disabled>AI에게 질문하기</button>',
            response.content.decode(),
        )
        response = self.client.post(self.url, {"question": "금리"})
        self.assertContains(response, "오늘 남은 질문 0/20회", status_code=429)

    @patch("news.rag_views.get_today_rag_usage", side_effect=DatabaseError)
    def test_budget_read_failure_does_not_show_fake_count(self, usage):
        response = self.client.get(self.url)
        self.assertContains(response, "남은 질문 횟수 조회 불가")
        self.assertNotContains(response, "오늘 남은 질문 20/20회")

    def test_demo_hides_shared_budget(self):
        demo = get_user_model().objects.create_user(username="rag-display-demo", is_demo=True)
        self.client.force_login(demo)
        self.assertNotContains(self.client.get(self.url), 'id="rag-budget"')

    def test_long_unbroken_answer_splits_into_paragraphs(self):
        sentence = "경제 지표가 발표되었지만 추가 자료가 필요합니다. "
        answer = rag.Answer(sentence * 12 + "[49]", [hit(49)], True)
        display = answer_display(answer)
        self.assertGreater(len(display["paragraphs"]), 1)
        self.assertEqual(display["sources"][0]["number"], 1)


@override_settings(DEMO_NEWS_MODE=False)
@patch.dict("os.environ", {"JPY_RAG_ENABLED": "true", "JPY_RAG_AUTO_INDEX_ENABLED": "true"})
class RAGAutoIndexTests(SimpleTestCase):
    @patch("news.rag.index_news")
    def test_auto_index_is_bounded(self, index):
        index.return_value = {"indexed": 5, "unchanged": 2, "deferred": 3, "removed": 0}
        result = run_auto_rag_index()
        index.assert_called_once_with(limit=15)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["deferred"], 3)

    @patch.dict("os.environ", {"JPY_RAG_AUTO_INDEX_ENABLED": "false"})
    @patch("news.rag.index_news")
    def test_opt_out_skips_all_requests(self, index):
        self.assertEqual(run_auto_rag_index(), {"status": "DISABLED"})
        index.assert_not_called()

    @override_settings(DEMO_NEWS_MODE=True)
    @patch("news.rag.index_news")
    def test_demo_mode_skips_all_requests(self, index):
        self.assertEqual(run_auto_rag_index(), {"status": "DISABLED"})
        index.assert_not_called()

    @patch("news.rag.index_news", side_effect=rag.RAGError("server unavailable"))
    def test_index_failure_is_isolated(self, index):
        self.assertEqual(run_auto_rag_index(), {"status": "FAILED"})

    @patch("news.rag._index_news")
    def test_simultaneous_manual_or_automatic_index_is_rejected(self, index):
        with TemporaryDirectory() as folder, override_settings(BASE_DIR=Path(folder)):
            lock = FileLock(str(Path(folder) / rag.INDEX_LOCK_FILENAME), timeout=0)
            with lock, self.assertRaises(rag.RAGError):
                rag.index_news(limit=5)
        index.assert_not_called()
