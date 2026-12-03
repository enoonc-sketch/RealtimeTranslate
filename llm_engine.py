"""OpenAI-compatible AI / LLM translation engine (pure Python stdlib).

Supports OpenAI, DeepSeek, Ollama (local), Qwen (DashScope), Zhipu GLM,
OpenRouter, and any custom OpenAI Chat Completions compatible endpoint
without third-party dependencies.

Design principles:
  - Zero external packages (uses urllib.request + json only).
  - Native glossary injection into the system prompt so LLMs follow
    terminology naturally instead of mangling private-use placeholders.
  - Domain / tone style presets (default, formal, casual, concise,
    academic, technical).
  - Clean error classification (EngineKeyError / Auth vs Rate Limit vs
    Connectivity) so the host app's circuit breaker behaves accurately.
  - Local endpoints (localhost / 127.0.0.1 / ::1) may omit API keys
    (e.g. Ollama / LM Studio / vLLM).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Dict, Iterable, Optional, Sequence, Tuple

# Provider presets: id -> (display_name, base_url, default_model, needs_key, signup_url)
LLM_PROVIDERS: Dict[str, Tuple[str, str, str, bool, str]] = {
    "openai": ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini", True, "https://platform.openai.com/api-keys"),
    "deepseek": ("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", True, "https://platform.deepseek.com/api_keys"),
    "ollama": ("Ollama (本地)", "http://127.0.0.1:11434/v1", "qwen2.5:7b", False, "https://ollama.com/"),
    "qwen": ("通义千问 (Qwen)", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus", True, "https://dashscope.console.aliyun.com/"),
    "zhipu": ("智谱 GLM", "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash", True, "https://open.bigmodel.cn/"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", "openai/gpt-4o-mini", True, "https://openrouter.ai/keys"),
    "custom": ("自定义兼容接口", "", "", True, ""),
}

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

STYLE_INSTRUCTIONS: Dict[str, str] = {
    "default": "Produce an accurate, natural, and idiomatic translation.",
    "formal": "Use a formal, polished, and professional register suitable for official or business communication.",
    "casual": "Use a natural, conversational, everyday tone.",
    "concise": "Be concise and direct while preserving all essential meaning.",
    "academic": "Use formal academic terminology, objective tone, and precise phrasing suitable for scholarly papers.",
    "technical": "Use accurate software/engineering terminology; preserve code identifiers, CLI flags, API names, and formatting verbatim.",
}

LANG_LABELS: Dict[str, str] = {
    "zh-CN": "Simplified Chinese (简体中文)",
    "zh-TW": "Traditional Chinese (繁體中文)",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ru": "Russian",
    "pt": "Portuguese",
    "it": "Italian",
    "ar": "Arabic",
    "th": "Thai",
    "vi": "Vietnamese",
    "id": "Indonesian",
    "hi": "Hindi",
    "tr": "Turkish",
    "pl": "Polish",
    "nl": "Dutch",
    "uk": "Ukrainian",
    "sv": "Swedish",
    "he": "Hebrew",
}


class LLMAuthError(RuntimeError):
    """Authentication / API key / quota error (should not trip offline circuit breaker)."""


class LLMRateLimitError(RuntimeError):
    """HTTP 429 rate-limit error."""


def is_local_url(url: str) -> bool:
    """Return True if URL points to loopback (Ollama / LM Studio / local vLLM)."""
    try:
        parsed = urllib.parse.urlparse((url or "").strip())
        host = (parsed.hostname or "").lower()
        return host in ("localhost", "127.0.0.1", "::1")
    except Exception:
        return False


def normalize_chat_endpoint(base_url: str) -> str:
    """Validate and normalize a base URL to a `/chat/completions` endpoint."""
    raw = (base_url or "").strip()
    if not raw:
        raw = DEFAULT_BASE_URL
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("AI 接口地址无效（必须以 http:// 或 https:// 开头）：%r" % base_url)
    if parsed.scheme == "http" and not is_local_url(raw):
        raise ValueError("非本地 AI 接口必须使用 https:// 以保护 API Key 安全：%r" % base_url)
    clean = raw.rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    return clean + "/chat/completions"


def is_configured(cfg: Optional[Dict[str, str]]) -> bool:
    """Return True if the AI (LLM) engine has enough configuration to run."""
    c = cfg or {}
    base_url = (c.get("llm_base_url") or DEFAULT_BASE_URL).strip()
    model = (c.get("llm_model") or "").strip()
    api_key = (c.get("llm_api_key") or "").strip()
    if not model:
        return False
    if api_key:
        return True
    return is_local_url(base_url)


def build_system_prompt(
    sl: str,
    tl: str,
    style: str = "default",
    glossary_pairs: Optional[Sequence[Sequence[str]]] = None,
    custom_prompt: str = "",
) -> str:
    """Build a crisp, deterministic system prompt for translation."""
    tl_name = LANG_LABELS.get(tl, tl or "Simplified Chinese")
    if sl and sl != "auto":
        sl_name = LANG_LABELS.get(sl, sl)
        direction = f"Translate the user's text from {sl_name} into {tl_name}."
    else:
        direction = f"Detect the source language and translate the user's text into {tl_name}."

    style_note = STYLE_INSTRUCTIONS.get(style or "default", STYLE_INSTRUCTIONS["default"])
    parts = [
        "You are a professional translator.",
        direction,
        style_note,
        "Output ONLY the translation. Do not add explanations, notes, quotes, or markdown fences unless present in the source.",
        "Preserve all line breaks, placeholders ({var}, %s, {{key}}), URLs, numbers, and inline code verbatim.",
    ]
    if glossary_pairs:
        lines = []
        for item in glossary_pairs[:80]:
            if len(item) >= 2 and item[0] and item[1]:
                lines.append(f"- {item[0]} => {item[1]}")
        if lines:
            parts.append("Mandatory terminology glossary (always use these exact translations):\n" + "\n".join(lines))
    extra = (custom_prompt or "").strip()
    if extra:
        parts.append("Additional user instructions:\n" + extra)
    return "\n\n".join(parts)


def translate(
    text: str,
    sl: str,
    tl: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
    api_key: str = "",
    style: str = "default",
    glossary_pairs: Optional[Sequence[Sequence[str]]] = None,
    custom_prompt: str = "",
    temperature: float = 0.2,
    timeout: float = 25.0,
    urlopen_fn: Optional[Callable] = None,
    read_capped_fn: Optional[Callable] = None,
    user_agent: str = "RealtimeTranslate/3.0.0",
) -> Tuple[str, str]:
    """Translate text via an OpenAI-compatible Chat Completions endpoint.

    Returns ``(translated_text, detected_source_lang)``.
    """
    if not (text or "").strip():
        return "", sl or "auto"
    model = (model or "").strip()
    if not model:
        raise LLMAuthError("AI (LLM) 引擎尚未填写模型名称（例如 gpt-4o-mini / deepseek-chat / qwen2.5:7b）。")
    endpoint = normalize_chat_endpoint(base_url)
    api_key = (api_key or "").strip()
    if not api_key and not is_local_url(endpoint):
        raise LLMAuthError("AI (LLM) 引擎尚未填写 API Key（本地 Ollama 接口可留空）。")

    sys_prompt = build_system_prompt(sl, tl, style=style, glossary_pairs=glossary_pairs, custom_prompt=custom_prompt)
    payload = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": text},
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "User-Agent": user_agent,
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    opener = urlopen_fn or urllib.request.urlopen
    reader = read_capped_fn or (lambda r, limit: r.read(limit))

    try:
        with opener(req, timeout=timeout) as resp:
            raw = reader(resp, 4 << 20)
            data = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(2048).decode("utf-8", "replace")
        except Exception:
            pass
        if e.code in (401, 403):
            raise LLMAuthError(f"AI (LLM) API Key 无效或无权限（HTTP {e.code}）。") from e
        if e.code == 402:
            raise LLMAuthError("AI (LLM) 账户余额不足或额度已用完（HTTP 402）。") from e
        if e.code == 404:
            raise LLMAuthError(f"AI (LLM) 接口地址或模型名不存在（HTTP 404，模型：{model}）。") from e
        if e.code == 429:
            raise LLMRateLimitError("AI (LLM) 请求过于频繁或触发限流（HTTP 429）。") from e
        snippet = body.strip().replace("\n", " ")[:160]
        raise RuntimeError(f"AI (LLM) 服务错误（HTTP {e.code}）：{snippet}") from e

    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices or not isinstance(choices, list):
        raise RuntimeError("AI (LLM) 返回格式异常（缺少 choices）")
    msg = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = (msg.get("content") if isinstance(msg, dict) else None) or ""
    out = content.strip()
    if not out:
        raise RuntimeError("AI (LLM) 返回为空")
    return out, (sl if sl and sl != "auto" else "auto")
