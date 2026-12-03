"""Unit tests for app_logging.py."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_logging


class TestAppLogging(unittest.TestCase):
    def test_redact_secrets(self):
        raw = (
            "Authorization: Bearer sk-live-1234567890 "
            "DeepL-Auth-Key abcdef12345:fx "
            "proxy=http://alice:superpass@127.0.0.1:8080 "
            '{"llm_api_key": "sk-proj-xyz9876"} '
            "license=RT2-ABCD-EFGH-JKLM-NPQR"
        )
        red = app_logging.redact_secrets(raw)
        for secret in ("sk-live-1234567890", "abcdef12345:fx", "superpass", "sk-proj-xyz9876", "RT2-ABCD-EFGH-JKLM-NPQR"):
            self.assertNotIn(secret, red)
        self.assertIn("[REDACTED]", red)
        self.assertIn("RT2-****-****-****-****", red)

    def test_rotating_file_handler_redacts_on_disk(self):
        with tempfile.TemporaryDirectory() as td:
            logger = app_logging.configure_logging(td, filename="test_app.log")
            logger.info("Connecting with Bearer sk-secret-token-99999")
            for h in logger.handlers:
                h.flush()
            with open(os.path.join(td, "test_app.log"), encoding="utf-8") as _f:
                text = _f.read()
            self.assertNotIn("sk-secret-token-99999", text)
            self.assertIn("[REDACTED]", text)


if __name__ == "__main__":
    unittest.main()
