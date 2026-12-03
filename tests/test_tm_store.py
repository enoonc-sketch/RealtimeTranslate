"""Unit tests for tm_store.py (SQLite Translation Memory + TMX 1.4b)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tm_store


class TestTMStore(unittest.TestCase):
    def test_add_exact_and_fuzzy_search(self):
        with tempfile.TemporaryDirectory() as td:
            tm = tm_store.TranslationMemory(os.path.join(td, "tm.db"))
            tm.add("Click Save to apply changes.", "点击“保存”以应用更改。", "en", "zh-CN", domain="ui", engine="DeepL")
            tm.add("Click Cancel to discard changes.", "点击“取消”以放弃更改。", "en", "zh-CN", domain="ui", engine="DeepL")
            self.assertEqual(tm.count(), 2)

            exact = tm.exact("  click   save to apply changes. ", "en", "zh-CN")
            self.assertIsNotNone(exact)
            self.assertEqual(exact.target, "点击“保存”以应用更改。")
            self.assertEqual(exact.score, 1.0)

            fuzzy = tm.search("Click Save to apply your changes.", "en", "zh-CN", min_score=0.75)
            self.assertTrue(len(fuzzy) >= 1)
            self.assertEqual(fuzzy[0].source, "Click Save to apply changes.")
            self.assertGreaterEqual(fuzzy[0].score, 0.85)

    def test_tmx_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            db1 = os.path.join(td, "tm1.db")
            db2 = os.path.join(td, "tm2.db")
            tmx_file = os.path.join(td, "export.tmx")

            tm1 = tm_store.TranslationMemory(db1)
            tm1.add("System settings", "系统设置", "en", "zh-CN", domain="software")
            tm1.add("Network error", "网络错误", "en", "zh-CN", domain="software")
            exported = tm1.export_tmx(tmx_file)
            self.assertEqual(exported, 2)

            tm2 = tm_store.TranslationMemory(db2)
            imported, skipped = tm2.import_tmx(tmx_file)
            self.assertEqual(imported, 2)
            self.assertEqual(skipped, 0)
            m = tm2.exact("System settings", "en", "zh-CN")
            self.assertIsNotNone(m)
            self.assertEqual(m.target, "系统设置")
            self.assertEqual(m.domain, "software")


if __name__ == "__main__":
    unittest.main()
