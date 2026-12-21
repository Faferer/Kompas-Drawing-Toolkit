# -*- coding: utf-8 -*-
import importlib.util
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("feedback", ROOT / "feedback.py")
feedback = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feedback)


class FeedbackTests(unittest.TestCase):
    def test_sanitize_masks_tokens_and_home(self):
        raw = f"{Path.home()}\\secret\\file.txt\nghp_1234567890abcdefXYZ\napi_key=my_super_secret"
        clean = feedback.sanitize(raw)
        self.assertIn("~", clean)
        self.assertNotIn("ghp_", clean)
        self.assertNotIn("my_super_secret", clean)
        self.assertNotIn(str(Path.home()), clean)

    def test_issue_url(self):
        url = feedback.issue_url("Test title", "Body text", ["ai-reported"])
        self.assertIn("github.com/Faferer/Kompas-Drawing-Toolkit/issues/new", url)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(query["title"], ["Test title"])
        self.assertEqual(query["labels"], ["ai-reported"])
        self.assertEqual(query["body"], ["Body text"])

    def test_issue_body_sections_and_logs(self):
        body = feedback.build_issue_body(
            "Описание", "шаг 1", "ожидание", ["line1\nline2"]
        )
        self.assertIn("## Что произошло", body)
        self.assertIn("## Шаги для воспроизведения", body)
        self.assertIn("## Ожидалось", body)
        self.assertIn("### Диагностика", body)
        self.assertIn("line1", body)

    def test_pr_body(self):
        body = feedback.build_pr_body("Fix hatching", tests="unittest ok")
        self.assertIn("Fix hatching", body)
        self.assertIn("unittest ok", body)
        self.assertIn("AI/бота-трейлеров", body)


if __name__ == "__main__":
    unittest.main()
