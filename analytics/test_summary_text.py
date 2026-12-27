import shutil
import subprocess
from pathlib import Path
from unittest import skipUnless

from django.test import SimpleTestCase

NODE = shutil.which("node")
TEST_FILE = Path(__file__).with_name("analytics_text.test.cjs")


class SummaryTextTests(SimpleTestCase):
    @skipUnless(NODE, "Node.js가 없어 화면 문장 테스트를 건너뜁니다.")
    def test_summary_text_rules(self):
        """화면에서 해석 문장을 고르는 JavaScript 규칙을 함께 검사한다."""
        result = subprocess.run(
            [NODE, "--test", str(TEST_FILE)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
