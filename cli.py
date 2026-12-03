"""Professional Command-Line Interface (CLI) for RealtimeTranslate.

Enables scripting, pipes, batch document translation, multi-engine
comparison, Translation Memory (TMX) management, and automated QA checks
without launching a GUI window.

Examples:
    realtime-translate --version
    realtime-translate --translate "Hello world" --to zh-CN --engine Google
    echo "Hello" | realtime-translate --stdin --to zh-CN --json
    realtime-translate --file README.md --out README_zh.md --bilingual --qa
    realtime-translate --compare "machine learning" --to zh-CN
    realtime-translate --tm-export memory.tmx
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, List, Optional, Sequence, Tuple

import doc_translate
import glossary
import pdf_translate
import qa_checker
import tm_store
import translator_tools

CLI_FLAGS = (
    "--help", "-h", "--version", "-V",
    "--translate", "-t", "--stdin", "--file", "-f",
    "--compare", "--diagnostics", "--selftest",
    "--tm-export", "--tm-import",
    "--glossary-export", "--glossary-import",
)


def is_cli_invocation(argv: Sequence[str]) -> bool:
    """Return True if argv asks for a headless CLI action instead of GUI."""
    return any(
        a in CLI_FLAGS or any(a.startswith(fl + "=") for fl in CLI_FLAGS if fl.startswith("--"))
        for a in argv
    )


def _default_out_path(src_path: str) -> str:
    stem, ext = os.path.splitext(src_path)
    if ext.lower() == ".pdf":
        return pdf_translate.translated_txt_path(src_path)
    return f"{stem}-译文{ext or '.txt'}"


def build_parser(version: str = "3.0.0") -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="realtime-translate",
        description="RealtimeTranslate Pro CLI — 实时翻译命令行工具（支持单句、管道、文档批量、多引擎对照、TMX 与 QA 检查）",
    )
    p.add_argument("-V", "--version", action="version", version=f"RealtimeTranslate {version}")
    p.add_argument("-t", "--translate", metavar="TEXT", help="直接翻译一段文本")
    p.add_argument("--stdin", action="store_true", help="从标准输入读取文本并翻译")
    p.add_argument("-f", "--file", metavar="PATH", help="翻译文件（.txt / .md / .srt / .docx / .pdf）")
    p.add_argument("-o", "--out", metavar="PATH", help="文件翻译输出路径（默认同目录自动生成 -译文 后缀）")
    p.add_argument("--from", dest="sl", default="auto", help="源语言代码（默认 auto）")
    p.add_argument("--to", dest="tl", default="zh-CN", help="目标语言代码（默认 zh-CN）")
    p.add_argument("-e", "--engine", default="自动", help="翻译引擎（自动/Google/微软/Lingva/MyMemory/DeepL/百度/有道/AI (LLM)/离线）")
    p.add_argument("--style", default="default", choices=list(translator_tools.STYLES.keys()), help="译文风格")
    p.add_argument("--bilingual", action="store_true", help="文件翻译时输出双语对照")
    p.add_argument("--compare", metavar="TEXT", help="多引擎并行对照翻译")
    p.add_argument("--engines", default="", help="多引擎对照时指定引擎列表（逗号分隔，如 Google,微软,DeepL）")
    p.add_argument("--qa", action="store_true", help="对译文执行自动 QA 质量检查")
    p.add_argument("--glossary", metavar="PATH", help="加载术语表文件（.json 或 .csv/.tsv）")
    p.add_argument("--json", dest="as_json", action="store_true", help="以 JSON 格式输出结果")
    p.add_argument("--diagnostics", action="store_true", help="输出系统与引擎诊断信息")
    p.add_argument("--selftest", action="store_true", help="运行完整自检")
    p.add_argument("--tm-db", default="", help="指定翻译记忆库 SQLite 路径")
    p.add_argument("--tm-export", metavar="PATH", help="将翻译记忆库导出为 TMX 1.4b 文件")
    p.add_argument("--tm-import", metavar="PATH", help="从 TMX 1.4b 文件导入翻译记忆库")
    p.add_argument("--glossary-export", metavar="PATH", help="导出当前术语表（支持 .json / .csv）")
    p.add_argument("--glossary-import", metavar="PATH", help="验证并预览术语表文件（支持 .json / .csv）")
    return p


def _load_glossary_file(path: str) -> List[List[str]]:
    with open(path, "r", encoding="utf-8-sig") as f:
        text = f.read()
    if path.lower().endswith((".csv", ".tsv")):
        pairs, _, err = glossary.load_glossary_csv(text)
    else:
        pairs, _, err = glossary.load_glossary_json(text)
    if err:
        raise ValueError(f"术语表读取失败：{err}")
    return pairs


def run_cli(
    argv: Sequence[str],
    *,
    version: str,
    translate_fn: Callable[[str, str, str, str], Tuple[str, str]],
    configured_engines: Optional[Sequence[str]] = None,
    tm_path: str = "",
    diagnostics_fn: Optional[Callable[[], str]] = None,
    selftest_fn: Optional[Callable[[], int]] = None,
    stdout=None,
    stderr=None,
    stdin=None,
) -> int:
    """Execute a CLI command and return process exit code."""
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    inp = stdin or sys.stdin
    parser = build_parser(version)
    args = parser.parse_args(list(argv))

    if args.selftest and selftest_fn is not None:
        return int(selftest_fn())

    if args.diagnostics and diagnostics_fn is not None:
        print(diagnostics_fn(), file=out)
        return 0

    pairs: List[List[str]] = []
    if args.glossary:
        try:
            pairs = _load_glossary_file(args.glossary)
            glossary.set_active(pairs)
        except Exception as exc:
            print(f"错误：{exc}", file=err)
            return 2

    effective_tm = args.tm_db or tm_path
    if args.tm_export:
        if not effective_tm:
            print("错误：未指定翻译记忆库路径（--tm-db）", file=err)
            return 2
        tm = tm_store.TranslationMemory(effective_tm)
        n = tm.export_tmx(args.tm_export)
        print(f"已导出 {n} 条翻译记忆到 {args.tm_export}", file=out)
        return 0

    if args.tm_import:
        if not effective_tm:
            print("错误：未指定翻译记忆库路径（--tm-db）", file=err)
            return 2
        tm = tm_store.TranslationMemory(effective_tm)
        imported, skipped = tm.import_tmx(args.tm_import)
        print(f"已导入 {imported} 条翻译记忆（跳过 {skipped} 条）", file=out)
        return 0

    if args.glossary_import:
        try:
            loaded = _load_glossary_file(args.glossary_import)
            if args.as_json:
                print(json.dumps({"count": len(loaded), "pairs": loaded}, ensure_ascii=False, indent=2), file=out)
            else:
                print(f"已校验术语表：{len(loaded)} 条有效词对", file=out)
            return 0
        except Exception as exc:
            print(f"错误：{exc}", file=err)
            return 2

    if args.glossary_export:
        active_pairs = pairs or glossary.active()
        is_csv = args.glossary_export.lower().endswith(".csv")
        content = glossary.dump_glossary_csv(active_pairs) if is_csv else glossary.dump_glossary_json(active_pairs)
        with open(args.glossary_export, "w", encoding="utf-8-sig" if is_csv else "utf-8", newline="") as f:
            f.write(content)
        print(f"已导出 {len(active_pairs)} 条术语到 {args.glossary_export}", file=out)
        return 0

    if args.compare is not None:
        engines = [e.strip() for e in args.engines.split(",") if e.strip()] if args.engines else list(configured_engines or ["Google", "微软"])
        res = translator_tools.CompareResult(engines)

        def _one(eng: str):
            t0 = time.monotonic()
            try:
                txt, _ = translate_fn(args.compare, args.sl, args.tl, eng)
                return eng, True, txt, int((time.monotonic() - t0) * 1000)
            except Exception as exc:
                return eng, False, str(exc), int((time.monotonic() - t0) * 1000)

        with ThreadPoolExecutor(max_workers=min(4, max(1, len(engines)))) as ex:
            futs = [ex.submit(_one, e) for e in engines]
            for fut in as_completed(futs):
                res.add(*fut.result())

        if args.as_json:
            payload = {
                "source": args.compare,
                "sl": args.sl,
                "tl": args.tl,
                "agreement": res.agreement(),
                "results": [
                    {"engine": e, "ok": ok, "text": txt, "ms": ms}
                    for e, ok, txt, ms in res.done
                ],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2), file=out)
        else:
            for e, ok, txt, ms in res.done:
                status = "✔" if ok else "✘"
                print(f"[{e}] {status} ({ms} ms): {txt}", file=out)
            agree = res.agreement()
            if len(agree) >= 2:
                print(f"一致引擎：{', '.join(agree)}", file=out)
        return 0 if any(ok for _, ok, _, _ in res.done) else 1

    if args.translate is not None or args.stdin:
        text = args.translate if args.translate is not None else inp.read()
        t0 = time.monotonic()
        try:
            translated, det = translate_fn(text, args.sl, args.tl, args.engine)
        except Exception as exc:
            print(f"翻译失败：{exc}", file=err)
            return 1
        ms = int((time.monotonic() - t0) * 1000)
        qa_issues = qa_checker.check_translation(text, translated, pairs) if args.qa else []
        if args.as_json:
            payload = {
                "source": text,
                "translation": translated,
                "detected_sl": det,
                "tl": args.tl,
                "engine": args.engine,
                "ms": ms,
            }
            if args.qa:
                payload["qa"] = [i.to_dict() for i in qa_issues]
            print(json.dumps(payload, ensure_ascii=False, indent=2), file=out)
        else:
            print(translated, file=out)
            if args.qa and qa_issues:
                print(qa_checker.format_qa_report(qa_issues), file=err)
        return 0

    if args.file:
        src_path = args.file
        if not os.path.isfile(src_path):
            print(f"错误：找不到文件 {src_path}", file=err)
            return 2
        ext = os.path.splitext(src_path)[1].lower()
        out_path = args.out or _default_out_path(src_path)

        src_segs: List[str] = []
        dst_segs: List[str] = []

        def _translate_seg(s: str) -> str:
            t_out = translate_fn(s, args.sl, args.tl, args.engine)[0]
            src_segs.append(s)
            dst_segs.append(t_out)
            return f"{s}\n{t_out}" if args.bilingual else t_out

        try:
            if ext == ".docx":
                with open(src_path, "rb") as f:
                    raw_bytes = f.read()
                out_bytes = doc_translate.docx_translate_bytes(raw_bytes, _translate_seg)
                with open(out_path, "wb") as f:
                    f.write(out_bytes)
            elif ext == ".pdf":
                text_in = pdf_translate.extract_pdf_text(src_path)
                result = doc_translate.translate_paragraphs(text_in, _translate_seg)
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(result)
            elif ext == ".srt":
                raw = doc_translate.read_text_file(src_path)
                result = doc_translate.srt_translate(raw, _translate_seg)
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(result)
            else:
                raw = doc_translate.read_text_file(src_path)
                result = doc_translate.translate_paragraphs(raw, _translate_seg)
                with open(out_path, "w", encoding="utf-8") as f:
                    f.write(result)
        except Exception as exc:
            print(f"文件翻译失败：{exc}", file=err)
            return 1

        qa_all = []
        if args.qa:
            for s, d in zip(src_segs, dst_segs):
                qa_all.extend(qa_checker.check_translation(s, d, pairs))

        if args.as_json:
            print(json.dumps({
                "input": src_path,
                "output": out_path,
                "segments": len(dst_segs),
                "qa_issues": [i.to_dict() for i in qa_all],
            }, ensure_ascii=False, indent=2), file=out)
        else:
            print(f"已完成：{out_path}（共 {len(dst_segs)} 段）", file=out)
            if args.qa:
                print(qa_checker.format_qa_report(qa_all), file=out)
        return 0

    parser.print_help(out)
    return 0
