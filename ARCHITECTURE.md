# RealtimeTranslate Pro v3.0.0 Architecture

## Design Philosophy

RealtimeTranslate is engineered as a **zero-dependency Windows desktop & CLI translation workbench** (pure Python standard library on Windows; `pynput` optional for global hotkeys on macOS/Linux; `ctranslate2` + `sentencepiece` optional for offline neural MT).

## Module Map

### 1. Core Translation Engines
- `desktop_translator.py`: Main application orchestrator, built-in HTTP engines (Google, Microsoft Edge, Lingva, MyMemory, DeepL, Baidu, Youdao), circuit breaker, LRU cache, and Tkinter GUI.
- `llm_engine.py` *(v3.0.0)*: OpenAI-compatible AI / LLM translation engine (OpenAI, DeepSeek, Ollama local, Qwen, Zhipu GLM, OpenRouter, custom endpoints) with native glossary prompt injection and 6 domain/tone styles.
- `offline_engine.py` + `pack_downloader.py` + `runtime_installer.py`: Local Argos/CTranslate2 neural translation engine with resumable, mirror-aware, SHA-256 pinned runtime & language pack downloads.
- `text_detect.py`: Script, CJK variant (Simplified/Traditional/Japanese kanji), Cyrillic, and Latin stopword language detector + content-type classifier (URL, email, path, code, numeric).

### 2. Professional CAT & Quality Modules *(v3.0.0)*
- `tm_store.py`: Thread-safe SQLite Translation Memory (`tm.db`) with exact and trigram-accelerated fuzzy matching (`difflib`) plus industry-standard **TMX 1.4b** XML import/export.
- `qa_checker.py`: Automated CAT-grade Quality Assurance checker verifying numbers, placeholders (`{var}`, `%s`, `{{key}}`, `$ENV`), HTML/XML tags, inline code spans, URLs/emails, glossary compliance, and length-ratio anomalies.
- `glossary.py`: Terminology protection via Unicode Private Use Area placeholders, whole-word / case-insensitive boundary matching, and JSON / CSV / TSV import/export.
- `translator_tools.py`: Multi-engine side-by-side comparison (`CompareResult`), identifier case converter (`camelCase`, `snake_case`, `kebab-case`, etc.), PDF copy cleaner, style presets, and `InputTranslator` state machine.

### 3. Document, OCR, Speech & History
- `doc_translate.py`: Streaming/linear paragraph splitter, `.srt` subtitle translator, and zero-dependency `.docx` XML translator preserving styles and images.
- `pdf_translate.py`: Pure-stdlib PDF text extractor with decompression bomb protection.
- `ocr_win.py` + `winocr.ps1` + `ocr_backends.py` + `screen_win.py` + `clip_image.py`: Windows WinRT OCR (with SHA-256 script integrity verification), GDI screen capture, and DIB/PNG clipboard image decoder.
- `tts_win.py` / `stt_win.py`: Windows `System.Speech` TTS & STT.
- `history_store.py`: SQLite translation history, vocabulary book, Markdown & Anki `.tsv` export.

### 4. Automation, Security & Operations
- `cli.py` *(v3.0.0)*: Headless command-line interface (`--translate`, `--stdin`, `--file`, `--compare`, `--qa`, `--tm-export`, `--tm-import`, `--glossary-export`, `--json`, `--diagnostics`, `--selftest`).
- `app_logging.py` *(v3.0.0)*: Rotating file logger (`app.log`, 2 MB × 3) with automatic redaction of API keys, Bearer tokens, proxy credentials, and license keys.
- `settings_io.py`: Strict schema-validated JSON settings import/export with secret exclusion (`_SECRET_EXPORT_SKIP`) and network-boundary confirmation (`SENSITIVE_IMPORT_KEYS`).
- `single_instance.py`, `netcheck.py`, `update_check.py`, `license.py`, `ui_platform.py`, `tray_win32.py`, `typing_detect.py`, `pet_*.py`.

## Security Boundaries
1. **Secrets at rest**: `proxy_pass`, `deepl_key`, `baidu_key`, `youdao_key`, and `llm_api_key` are encrypted via Windows DPAPI on disk and never exported in settings JSON.
2. **HTTPS enforcement**: `llm_engine.normalize_chat_endpoint()` enforces `https://` for all non-loopback AI endpoints.
3. **Log redaction**: `app_logging.redact_secrets()` strips Bearer tokens, API keys, proxy URLs with credentials, and license keys before disk writes.
4. **Import confirmation**: `llm_base_url`, `proxy_*`, and `pack_mirror` are flagged in `settings_io.SENSITIVE_IMPORT_KEYS` so imported configs cannot silently redirect traffic.

## Refactoring Roadmap for `desktop_translator.py`
To maintain 100% backward compatibility with the 60+ existing test modules that import symbols directly from `desktop_translator`, new capabilities are built as independent pure-stdlib modules and re-exported/wired into `desktop_translator.py`. Future v3.x milestones can progressively extract `engines_http.py`, `win32_hooks.py`, and `ui_settings.py` behind the same compatibility facade.
