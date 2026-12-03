"""Unit tests for cli.py."""
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cli
import tm_store


def _fake_translate(text, sl, tl, engine):
    return f"[{engine}->{tl}] {text}", (sl if sl != "auto" else "en")


class TestCLI(unittest.TestCase):
    def test_is_cli_invocation(self):
        self.assertFalse(cli.is_cli_invocation([]))
        self.assertTrue(cli.is_cli_invocation(["--translate", "hi"]))
        self.assertTrue(cli.is_cli_invocation(["--file=a.txt"]))
        self.assertTrue(cli.is_cli_invocation(["--version"]))

    def test_translate_json_and_qa(self):
        out, err = io.StringIO(), io.StringIO()
        code = cli.run_cli(
            ["--translate", "Hello {name}", "--to", "zh-CN", "--engine", "Google", "--qa", "--json"],
            version="3.0.0",
            translate_fn=lambda t, s, tl, e: ("你好", "en"),
            stdout=out,
            stderr=err,
        )
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["translation"], "你好")
        self.assertTrue(any(i["code"] == "PLACEHOLDER_MISSING" for i in data["qa"]))

    def test_stdin_pipe(self):
        out, err = io.StringIO(), io.StringIO()
        code = cli.run_cli(
            ["--stdin", "--to", "zh-CN", "--engine", "微软"],
            version="3.0.0",
            translate_fn=_fake_translate,
            stdout=out,
            stderr=err,
            stdin=io.StringIO("Good morning"),
        )
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), "[微软->zh-CN] Good morning")

    def test_compare_multi_engine(self):
        out, err = io.StringIO(), io.StringIO()
        code = cli.run_cli(
            ["--compare", "hello", "--engines", "Google,微软", "--json"],
            version="3.0.0",
            translate_fn=lambda t, s, tl, e: ("你好", "en"),
            stdout=out,
            stderr=err,
        )
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(len(data["results"]), 2)
        self.assertEqual(sorted(data["agreement"]), ["Google", "微软"])

    def test_file_translation_and_tmx_cli(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "sample.txt")
            dst = os.path.join(td, "sample_zh.txt")
            with open(src, "w", encoding="utf-8") as f:
                f.write("First paragraph.\n\nSecond paragraph.")
            out, err = io.StringIO(), io.StringIO()
            code = cli.run_cli(
                ["--file", src, "--out", dst, "--bilingual", "--engine", "Google"],
                version="3.0.0",
                translate_fn=_fake_translate,
                stdout=out,
                stderr=err,
            )
            self.assertEqual(code, 0)
            with open(dst, encoding="utf-8") as _f:
                content = _f.read()
            self.assertIn("First paragraph.\n[Google->zh-CN] First paragraph.", content)

            # TMX export / import via CLI
            db = os.path.join(td, "tm.db")
            tmx = os.path.join(td, "mem.tmx")
            tm = tm_store.TranslationMemory(db)
            tm.add("Save", "保存", "en", "zh-CN")
            out2 = io.StringIO()
            self.assertEqual(cli.run_cli(["--tm-db", db, "--tm-export", tmx], version="3.0.0", translate_fn=_fake_translate, stdout=out2), 0)
            self.assertTrue(os.path.isfile(tmx))


if __name__ == "__main__":
    unittest.main()
