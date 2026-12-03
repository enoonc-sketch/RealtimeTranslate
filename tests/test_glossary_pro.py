"""Unit tests for v3.0.0 glossary enhancements (whole_word, case_insensitive, CSV/TSV)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glossary


class TestGlossaryPro(unittest.TestCase):
    def test_whole_word_prevents_substring_corruption(self):
        pairs = [["AI", "人工智能"]]
        out, mapping = glossary.apply_glossary("Send email about AI training", pairs, whole_word=True)
        restored = glossary.restore_glossary(out, mapping)
        self.assertEqual(restored, "Send email about 人工智能 training")

    def test_case_insensitive_matching(self):
        pairs = [["Docker", "容器引擎"]]
        out, mapping = glossary.apply_glossary("Install docker and DOCKER compose", pairs, whole_word=True, case_insensitive=True)
        restored = glossary.restore_glossary(out, mapping)
        self.assertEqual(restored, "Install 容器引擎 and 容器引擎 compose")

    def test_csv_and_tsv_roundtrip(self):
        pairs = [["Kubernetes", "K8s 集群"], ["API, v2", "接口 v2"]]
        csv_text = glossary.dump_glossary_csv(pairs)
        loaded, skipped, err = glossary.load_glossary_csv(csv_text)
        self.assertIsNone(err)
        self.assertEqual(skipped, 0)
        self.assertEqual(loaded, pairs)

        tsv_text = "\ufeff原文\t译文\nLatency\t延迟\nThroughput\t吞吐量\n"
        loaded2, skipped2, err2 = glossary.load_glossary_csv(tsv_text)
        self.assertIsNone(err2)
        self.assertEqual(loaded2, [["Latency", "延迟"], ["Throughput", "吞吐量"]])


if __name__ == "__main__":
    unittest.main()
