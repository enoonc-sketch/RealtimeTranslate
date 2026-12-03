"""Structured rotating file logging with automatic secret redaction.

Pure Python stdlib (logging.handlers.RotatingFileHandler + re).
Ensures API keys, Bearer tokens, proxy passwords, and license keys are
never written to disk in plain text.
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
import re
from typing import Optional

_SECRET_PATTERNS = (
    # Authorization: Bearer ... / DeepL-Auth-Key ...
    (re.compile(r"(?i)(Bearer|DeepL-Auth-Key)\s+[A-Za-z0-9._:/-]{6,}"), r"\1 [REDACTED]"),
    # JSON / query / kv secrets
    (re.compile(r'(?i)("?(?:api_?key|deepl_key|baidu_key|youdao_key|llm_api_key|proxy_pass|password|secret|token)"?\s*[:=]\s*"?)([^"\s,&;]{4,})'), r"\1[REDACTED]"),
    # URL embedded credentials http://user:pass@host
    (re.compile(r"(https?://[^/\s:@]+:)([^/\s@]+)(@)"), r"\1[REDACTED]\3"),
    # RealtimeTranslate Pro license key RT2-XXXX-XXXX-XXXX-XXXX
    (re.compile(r"\bRT2-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}\b"), "RT2-****-****-****-****"),
)


def redact_secrets(text: str) -> str:
    """Mask API keys, tokens, proxy passwords, and license keys in log text."""
    out = str(text or "")
    for pat, repl in _SECRET_PATTERNS:
        out = pat.sub(repl, out)
    return out


class _RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            redacted = redact_secrets(msg)
            if redacted != msg:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def configure_logging(
    log_dir: str,
    level: int = logging.INFO,
    filename: str = "app.log",
    max_bytes: int = 2 << 20,
    backup_count: int = 3,
) -> logging.Logger:
    """Configure and return the application logger with rotating file output."""
    logger = logging.getLogger("realtime_translate")
    logger.setLevel(level)
    logger.propagate = False

    # Avoid duplicating file handlers on repeated calls
    abs_path = os.path.abspath(os.path.join(log_dir, filename))
    for h in list(logger.handlers):
        if isinstance(h, RotatingFileHandler) and os.path.abspath(getattr(h, "baseFilename", "")) == abs_path:
            return logger

    try:
        os.makedirs(log_dir, exist_ok=True)
        handler = RotatingFileHandler(
            abs_path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        handler.addFilter(_RedactingFilter())
        logger.addHandler(handler)
    except OSError:
        if not logger.handlers:
            logger.addHandler(logging.NullHandler())
    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    base = "realtime_translate"
    return logging.getLogger(f"{base}.{name}" if name else base)
