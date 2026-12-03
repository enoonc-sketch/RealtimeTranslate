"""Unit tests for llm_engine.py (pure stdlib, offline mocked HTTP)."""
import io
import json
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import llm_engine


class _FakeResp:
    def __init__(self, payload: dict):
        self.raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def read(self, n: int = -1) -> bytes:
        return self.raw if n < 0 else self.raw[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestLLMEngine(unittest.TestCase):
    def test_normalize_endpoint_and_https_guard(self):
        self.assertEqual(
            llm_engine.normalize_chat_endpoint("https://api.deepseek.com/v1"),
            "https://api.deepseek.com/v1/chat/completions",
        )
        self.assertEqual(
            llm_engine.normalize_chat_endpoint("https://api.openai.com/v1/chat/completions"),
            "https://api.openai.com/v1/chat/completions",
        )
        self.assertEqual(
            llm_engine.normalize_chat_endpoint("http://127.0.0.1:11434/v1"),
            "http://127.0.0.1:11434/v1/chat/completions",
        )
        with self.assertRaises(ValueError):
            llm_engine.normalize_chat_endpoint("http://evil.example.com/v1")

    def test_is_configured_remote_vs_local(self):
        self.assertFalse(llm_engine.is_configured({"llm_base_url": "https://api.openai.com/v1", "llm_model": "gpt-4o-mini", "llm_api_key": ""}))
        self.assertTrue(llm_engine.is_configured({"llm_base_url": "https://api.openai.com/v1", "llm_model": "gpt-4o-mini", "llm_api_key": "sk-123"}))
        # Local Ollama doesn't require an API key
        self.assertTrue(llm_engine.is_configured({"llm_base_url": "http://127.0.0.1:11434/v1", "llm_model": "qwen2.5:7b", "llm_api_key": ""}))

    def test_system_prompt_includes_style_glossary_and_custom(self):
        prompt = llm_engine.build_system_prompt(
            "en", "zh-CN", style="technical",
            glossary_pairs=[["Kubernetes", "K8s 集群"]],
            custom_prompt="Keep brand names untranslated.",
        )
        self.assertIn("software/engineering", prompt)
        self.assertIn("Kubernetes => K8s 集群", prompt)
        self.assertIn("Keep brand names untranslated.", prompt)

    def test_translate_success_and_headers(self):
        captured = {}

        def fake_open(req, timeout=None):
            captured["url"] = req.full_url
            captured["auth"] = req.get_header("Authorization")
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp({"choices": [{"message": {"content": "你好，世界"}}]})

        out, det = llm_engine.translate(
            "Hello world", "en", "zh-CN",
            base_url="https://api.deepseek.com/v1",
            model="deepseek-chat",
            api_key="sk-secret",
            style="formal",
            urlopen_fn=fake_open,
        )
        self.assertEqual(out, "你好，世界")
        self.assertEqual(det, "en")
        self.assertEqual(captured["url"], "https://api.deepseek.com/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer sk-secret")
        self.assertEqual(captured["body"]["model"], "deepseek-chat")

    def test_error_mapping(self):
        def raise_http(code):
            def _opener(req, timeout=None):
                raise urllib.error.HTTPError(req.full_url, code, "err", {}, io.BytesIO(b"fail"))
            return _opener

        with self.assertRaises(llm_engine.LLMAuthError):
            llm_engine.translate("hi", "en", "zh-CN", api_key="bad", urlopen_fn=raise_http(401))
        with self.assertRaises(llm_engine.LLMAuthError):
            llm_engine.translate("hi", "en", "zh-CN", api_key="ok", urlopen_fn=raise_http(402))
        with self.assertRaises(llm_engine.LLMRateLimitError):
            llm_engine.translate("hi", "en", "zh-CN", api_key="ok", urlopen_fn=raise_http(429))


if __name__ == "__main__":
    unittest.main()
