"""Unit tests for qa_checker.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import qa_checker


class TestQAChecker(unittest.TestCase):
    def test_clean_translation_passes(self):
        issues = qa_checker.check_translation(
            "Hello {user}, you have 3 items (15%) at https://example.com.",
            "你好 {user}，你在 https://example.com 有 3 个项目（15%）。",
            glossary_pairs=[["items", "项目"]],
        )
        self.assertEqual(issues, [])
        self.assertIn("通过", qa_checker.format_qa_report(issues))

    def test_detects_placeholder_url_number_tag_and_glossary_defects(self):
        issues = qa_checker.check_translation(
            "Visit https://example.com for <b>{count}</b> items (25%) using `npm run build`.",
            "访问网站获取项目（52%）使用 npm build。",
            glossary_pairs=[["items", "条目"]],
        )
        codes = {i.code for i in issues}
        self.assertIn("PLACEHOLDER_MISSING", codes)
        self.assertIn("URL_MISMATCH", codes)
        self.assertIn("NUMBER_MISMATCH", codes)
        self.assertIn("TAG_MISSING", codes)
        self.assertIn("CODE_SPAN_ALTERED", codes)
        self.assertIn("GLOSSARY_VIOLATION", codes)

    def test_empty_target_and_length_anomaly(self):
        empty = qa_checker.check_translation("Hello world", "")
        self.assertEqual([i.code for i in empty], ["EMPTY_TARGET"])

        short = qa_checker.check_translation("This is a very long technical paragraph explaining how memory allocation works in detail.", "好")
        self.assertIn("LENGTH_TOO_SHORT", {i.code for i in short})


if __name__ == "__main__":
    unittest.main()
