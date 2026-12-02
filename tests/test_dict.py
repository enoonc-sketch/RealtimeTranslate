"""词典解析 parse_dict / 词典候选 / 生词判定 / 图片扩展名。
用写死的 Google 响应 fixture，不联网。不需要 xvfb。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import desktop_translator as dt

res = []


def ok(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    res.append(bool(cond))


# Google translate_a/single 返回结构（写死 fixture）：
# data[0] = 句子 [[译文, 原文, None, transliteration], ...]
# data[1] = 词典 [[词性, [释义...], ...], ...]
# data[2] = 检测到的源语言
NO_DICT = [[["Hello", "你好", None, None]], None, "zh-CN"]
DICT_ONLY = [[["run", "跑", None, None]],
             [["verb", ["跑", "运行", "经营"], [["sprint", "dash"]]],
              ["noun", ["跑步", "行程"]]],
             "zh-CN"]
DICT_TRANSlit = [[["Hello", "你好", None, "Nǐ hǎo"]],
                 [["interjection", ["你好", "喂"]]],
                 "zh-CN"]

p = dt.parse_dict(NO_DICT)
ok("no dict -> empty entries", p["entries"] == [])
ok("no translit -> empty", p["translit"] == "")
ok("no examples -> empty list", p["examples"] == [])
p = dt.parse_dict(DICT_ONLY)
ok("dict entries parsed", p["entries"] == [
    {"pos": "verb", "meanings": ["跑", "运行", "经营"]},
    {"pos": "noun", "meanings": ["跑步", "行程"]}])
ok("dict no translit", p["translit"] == "")
ok("dict without data[12]/[13] -> empty examples", p["examples"] == [])
p = dt.parse_dict(DICT_TRANSlit)
ok("translit from segment[3]", p["translit"] == "Nǐ hǎo")
ok("dict with translit", p["entries"] == [{"pos": "interjection", "meanings": ["你好", "喂"]}])
ok("parse_dict bad input safe", dt.parse_dict(None) == {"entries": [], "translit": "", "examples": []}
   and dt.parse_dict({}) == {"entries": [], "translit": "", "examples": []}
   and dt.parse_dict([[], [], "en"]) == {"entries": [], "translit": "", "examples": []})
ok("parse_dict caps meanings", len(dt.parse_dict(
    [[["x", "y", None, None]], [["noun", ["m%d" % i for i in range(20)]]], "en"])
    ["entries"][0]["meanings"]) == 8)

# ---- 例句解析（真实 translate_a/single data[13] / data[12] 结构：有例句 / 无例句 / 异常响应） ----
# data[13]（dt=ex 返回）：[[[带 <b> 的原文例句, None, None, None, None, 条目ID], ...]]
WITH_EX_13 = [
    [["你好", "hello", None, None]],
    [["interjection", ["你好", "喂"]]],
    "en", None, None, None, None, None, None, None, None, None, None,
    [[["Say <b>hello</b> to everyone.", None, None, None, None, "m_en_us1254307.001"],
      ["<b>Hello</b>, how are you?", None, None, None, None, "m_en_us1254307.002"]]],
]
p_ex13 = dt.parse_dict(WITH_EX_13)
ok("examples parsed from data[13] with <b> stripped", p_ex13["examples"] == [
    {"src": "Say hello to everyone.", "dst": ""},
    {"src": "Hello, how are you?", "dst": ""},
])

# data[12]（dt=md 词义附带例句，data[13] 为空时兜底）：[[词性, [[英文释义, id, 例句], ...], 原词]]
WITH_EX_12 = [
    [["你好", "hello", None, None]],
    None,
    "en", None, None, None, None, None, None, None, None, None,
    [["exclamation", [["used as a greeting", "m_en01", "<b>hello</b> there, Katie!"]]]],
    None,
]
p_ex12 = dt.parse_dict(WITH_EX_12)
ok("examples fallback from data[12] definition slot", p_ex12["examples"] == [
    {"src": "hello there, Katie!", "dst": ""},
])

# 无例句：当前 g_translate_full 只带 dt=t，仅返回前几项，data[12]/[13] 不存在或为 None
DT_T_REAL = [[["你好", "hello", None, None, 10]], None, "en", None, None, None, 1.0, [], [["en"], None, [1.0], ["en"]]]
ok("dt=t response without examples -> empty examples", dt.parse_dict(DT_T_REAL)["examples"] == [])

# 异常响应：字段类型错乱、嵌套损坏、非列表等绝不抛错且返回空例句
BAD_EX_CASES = (
    "not-a-list",
    12345,
    [[["你好", "hello", None, None]], [["noun", ["招呼"]]], "en"] + [None] * 9 + ["bad12", {"bad": 13}],
    [[["你好", "hello", None, None]], None, "en"] + [None] * 10 + [[[[123, None], "bad-row", [], [None, "no-src"]]]],
    [[["你好", "hello", None, None]], None, "en"] + [None] * 10 + [[[["<b>   </b>", 999]]]],
)
ok("malformed examples payloads never raise and return []",
   all(dt.parse_dict(c)["examples"] == [] for c in BAD_EX_CASES))

# ---- 词典候选 ----
for t, want in (("hello", True), ("hello world", True), ("one two three", True),
                ("one two three four", False), ("a" * 21, False),
                ("hello\nworld", False), ("", False), ("   ", False),
                ("你好", True), ("你好世界", True)):
    ok("dict candidate %r -> %s" % (t, want), dt.is_dict_candidate(t) is want)

# ---- 生词判定 ----
for t, want in (("hello", True), ("你好", True), ("hello world", False),
                ("hello-world", True), ("", False), ("a" * 31, False),
                ("a" * 30, True), ("  hello  ", True), ("hel\nlo", False)):
    ok("word entry %r -> %s" % (t, want), dt.is_word_entry(t) is want)

# ---- 图片扩展名 ----
for p, want in (("a.png", True), ("a.JPG", True), ("a.jpeg", True),
                ("a.bmp", True), ("a.tif", True), ("a.txt", False),
                ("a.gif", True)):
    ok("image file %s -> %s" % (p, want), dt.is_supported_image_file(p) is want)

print("ALL OK" if all(res) else "FAILED")
sys.exit(0 if all(res) else 1)
