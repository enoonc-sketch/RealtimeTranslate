"""Automated CAT-grade Translation Quality Assurance (QA) checker.

Pure Python stdlib. Detects common machine/human translation defects:
  - Missing or altered numbers, percentages, and currency figures
  - Dropped or mangled placeholders ({name}, %s, %d, {{var}}, $VAR)
  - Broken inline code spans (`...`) or HTML/XML tags
  - Dropped or altered URLs / email addresses
  - Glossary terminology violations
  - Suspicious length ratio anomalies (possible truncation or hallucination)
"""
from __future__ import annotations

import collections
import re
from dataclasses import dataclass
from typing import List, Optional, Sequence

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:[.,]\d+)?%?(?![A-Za-z0-9_])")
_PLACEHOLDER_RE = re.compile(
    r"\{\{[^{}]+\}\}|\{[A-Za-z0-9_.:-]+\}|%(?:\([A-Za-z0-9_]+\))?[sdifgxXeE]|(?<!\$)\$[A-Z][A-Z0-9_]{1,}"
)
_URL_RE = re.compile(r"https?://[^\s<>\"')\]）}]+")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9_-]*(?:\s+[^<>]*)?/?>")
_CODE_SPAN_RE = re.compile(r"`[^`\n]+`")


@dataclass(frozen=True)
class QAIssue:
    severity: str   # "error" | "warning"
    code: str
    message: str
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "detail": self.detail,
        }


def _norm_num(num: str) -> str:
    return num.replace(",", "")


def check_translation(
    source: str,
    target: str,
    glossary_pairs: Optional[Sequence[Sequence[str]]] = None,
) -> List[QAIssue]:
    """Run all QA checks on a (source, target) translation pair."""
    src = (source or "").strip()
    dst = (target or "").strip()
    issues: List[QAIssue] = []

    if not src:
        return issues
    if not dst:
        issues.append(QAIssue("error", "EMPTY_TARGET", "译文为空"))
        return issues

    # 1. Placeholders ({var}, %s, {{key}}, $ENV)
    src_ph = collections.Counter(_PLACEHOLDER_RE.findall(src))
    dst_ph = collections.Counter(_PLACEHOLDER_RE.findall(dst))
    missing_ph = list((src_ph - dst_ph).elements())
    extra_ph = list((dst_ph - src_ph).elements())
    if missing_ph:
        issues.append(QAIssue(
            "error", "PLACEHOLDER_MISSING",
            f"译文遗漏占位符：{', '.join(missing_ph)}",
            detail=", ".join(missing_ph),
        ))
    if extra_ph:
        issues.append(QAIssue(
            "warning", "PLACEHOLDER_EXTRA",
            f"译文多出占位符：{', '.join(extra_ph)}",
            detail=", ".join(extra_ph),
        ))

    # 2. URLs and emails
    src_urls = {u.rstrip(".,;:!?。，；：！？") for u in _URL_RE.findall(src)}
    dst_urls = {u.rstrip(".,;:!?。，；：！？") for u in _URL_RE.findall(dst)}
    missing_urls = sorted(src_urls - dst_urls)
    if missing_urls:
        issues.append(QAIssue(
            "error", "URL_MISMATCH",
            f"译文中网址丢失或被改动：{', '.join(missing_urls)}",
            detail=", ".join(missing_urls),
        ))

    src_emails = set(_EMAIL_RE.findall(src))
    dst_emails = set(_EMAIL_RE.findall(dst))
    missing_emails = sorted(src_emails - dst_emails)
    if missing_emails:
        issues.append(QAIssue(
            "error", "EMAIL_MISMATCH",
            f"译文中邮箱地址丢失或被改动：{', '.join(missing_emails)}",
            detail=", ".join(missing_emails),
        ))

    # 3. Numbers (ignoring numbers inside URLs/placeholders)
    src_no_url = _PLACEHOLDER_RE.sub(" ", _URL_RE.sub(" ", src))
    dst_no_url = _PLACEHOLDER_RE.sub(" ", _URL_RE.sub(" ", dst))
    src_nums = collections.Counter(_norm_num(n) for n in _NUMBER_RE.findall(src_no_url))
    dst_nums = collections.Counter(_norm_num(n) for n in _NUMBER_RE.findall(dst_no_url))
    missing_nums = list((src_nums - dst_nums).elements())
    if missing_nums:
        issues.append(QAIssue(
            "warning", "NUMBER_MISMATCH",
            f"数字可能不一致（原文含 {', '.join(missing_nums)}）",
            detail=", ".join(missing_nums),
        ))

    # 4. HTML / XML tags
    src_tags = collections.Counter(_TAG_RE.findall(src))
    dst_tags = collections.Counter(_TAG_RE.findall(dst))
    missing_tags = list((src_tags - dst_tags).elements())
    if missing_tags:
        issues.append(QAIssue(
            "error", "TAG_MISSING",
            f"译文遗漏标记标签：{', '.join(missing_tags)}",
            detail=", ".join(missing_tags),
        ))

    # 5. Inline code spans
    src_code = collections.Counter(_CODE_SPAN_RE.findall(src))
    dst_code = collections.Counter(_CODE_SPAN_RE.findall(dst))
    missing_code = list((src_code - dst_code).elements())
    if missing_code:
        issues.append(QAIssue(
            "warning", "CODE_SPAN_ALTERED",
            f"行内代码片段被修改：{', '.join(missing_code)}",
            detail=", ".join(missing_code),
        ))

    # 6. Glossary compliance
    if glossary_pairs:
        for item in glossary_pairs:
            if len(item) < 2:
                continue
            g_src, g_dst = str(item[0] or "").strip(), str(item[1] or "").strip()
            if g_src and g_dst and g_src in src and g_dst not in dst:
                issues.append(QAIssue(
                    "warning", "GLOSSARY_VIOLATION",
                    f"未按术语表翻译：「{g_src}」应译为「{g_dst}」",
                    detail=f"{g_src} -> {g_dst}",
                ))

    # 7. Extreme length ratio (only on substantive segments >= 20 chars)
    if len(src) >= 20:
        ratio = len(dst) / max(1, len(src))
        if ratio < 0.12:
            issues.append(QAIssue(
                "warning", "LENGTH_TOO_SHORT",
                f"译文过短（仅原文长度的 {ratio:.0%}），可能存在漏译",
                detail=f"ratio={ratio:.2f}",
            ))
        elif ratio > 5.0:
            issues.append(QAIssue(
                "warning", "LENGTH_TOO_LONG",
                f"译文过长（原文长度的 {ratio:.1f} 倍），可能存在冗余解释",
                detail=f"ratio={ratio:.2f}",
            ))

    return issues


def format_qa_report(issues: Sequence[QAIssue]) -> str:
    """Format QA issues into a concise human-readable summary."""
    if not issues:
        return "QA 检查通过（无异常）"
    lines = []
    for it in issues:
        icon = "✘" if it.severity == "error" else "⚠"
        lines.append(f"{icon} [{it.code}] {it.message}")
    return "\n".join(lines)
