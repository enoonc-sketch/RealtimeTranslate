"""第 1 批主窗口有道式导航与查词/翻译分工测试（R1–R7, R9）。需 xvfb。"""
import os
import sys
import tempfile
import time
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import desktop_translator as dt

tmp = tempfile.mkdtemp()
dt.DATA_DIR = os.path.join(tmp, "data")
dt.CONFIG_PATH = os.path.join(dt.DATA_DIR, "config.json")
dt.HISTORY_PATH = os.path.join(dt.DATA_DIR, "history.db")
dt.CACHE.clear()

res = []


def ok(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    res.append(bool(cond))


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def texts(w):
    out = []
    for x in walk(w):
        try:
            if "text" in x.keys():
                out.append(str(x.cget("text")))
        except Exception:
            pass
    return out


# mock Google 在线翻译：词典候选返回带词典数据，长句返回纯句子译文
MOCK_DATA = {}


def fake_g_translate_full(text, sl, tl, attempts=3, timeout=12, deadline=None):
    data = MOCK_DATA.get(text)
    if data is None:
        data = [[["译:" + text, text, None, None]], None, "en"]
    out = "".join((seg[0] or "") for seg in (data[0] or []) if seg)
    det = data[2] if len(data) > 2 and data[2] else sl
    dt._LAST_GOOGLE.update(text=text, sl=sl, tl=tl, data=data)
    return out, det, data


dt.g_translate_full = fake_g_translate_full

app = dt.App()
r = app.root


def pump(sec=0.25, until=None):
    end = time.time() + sec
    while time.time() < end:
        r.update()
        time.sleep(0.02)
        if until and until():
            return True
    return bool(until and until())


pump(0.25)

# ---------------------------------------------------------------- 1. R1 左侧导航与默认视图
ok("nav_frame visible at start", app.nav_frame.winfo_viewable() == 1)
ok("nav_frame fixed width ~110px", 100 <= app.nav_frame.winfo_width() <= 120)
nav_labels = [app.nav_buttons[k].cget("text") for k, _ in dt.App.NAV_ITEMS]
ok("nav has exact 5 items",
   nav_labels == ["文本翻译", "文档翻译", "翻译历史", "生词本", "设置"])
ok("nav excludes minimize and quit buttons",
   "— 最小化" not in texts(app.nav_frame) and "退出" not in texts(app.nav_frame))

ok("default view is text",
   app.current_nav == "text"
   and app.text_view.winfo_viewable() == 1
   and not app.doc_view.winfo_viewable()
   and not app.hist_win.winfo_viewable()
   and not app.settings_win.winfo_viewable())

# ---------------------------------------------------------------- 2. R2 文本视图保留核心操作、拆除常用框
ok("常用 LabelFrame removed",
   not any(w.winfo_class() == "TLabelframe" and str(w.cget("text")) == "常用" for w in walk(r)))
ok("text_view has core action buttons",
   {"复制译文", "🔊 译文", "☆ 收藏", "截图翻译", "翻译文档…", "翻译图片…", "粘贴图片", "🎤 语音", "更多工具 ▾"}
   <= set(texts(app.text_view)))
ok("duplicate entry buttons removed from text_view",
   not ({"生词本", "翻译历史…", "高级设置…"} & set(texts(app.text_view))))
ok("settings holds moved switches",
   any("点 × 最小化到任务栏" in t for t in texts(app.settings_tabs["general"]))
   and any("小窗跟随指针" in t for t in texts(app.settings_tabs["grab"])))

# ---------------------------------------------------------------- 3. R1 / R5 / R6 / R7 导航 5 项切换与嵌入式视图
ok("history and settings are embedded Frames, not Toplevels",
   not isinstance(app.hist_win, tk.Toplevel) and not isinstance(app.settings_win, tk.Toplevel))

# 准备一条单词历史和一条句子历史，验证历史与生词本筛选共用同一视图
app.history.clear(keep_fav=False)
app.history.add("hello", "你好", "en", "zh-CN", "Google", "main", "auto", "zh-CN")
app.history.add("good morning everyone", "大家早上好", "en", "zh-CN", "Google", "main", "auto", "zh-CN")

# 切到「文档翻译」
app.nav_buttons["doc"].invoke()
pump(0.15)
ok("switch to doc -> only doc_view visible, nav stays visible",
   app.current_nav == "doc"
   and app.nav_frame.winfo_viewable() == 1
   and app.doc_view.winfo_viewable() == 1
   and not app.text_view.winfo_viewable()
   and not app.hist_win.winfo_viewable()
   and not app.settings_win.winfo_viewable())
doc_txt = "\n".join(texts(app.doc_view))
ok("doc view format note accurate and does not claim pptx/xlsx",
   ".txt" in doc_txt and ".md" in doc_txt and ".srt" in doc_txt
   and ".pptx" not in doc_txt and ".xlsx" not in doc_txt)

# 切到「翻译历史」
app.nav_buttons["history"].invoke()
pump(0.15)
hist_srcs = {app.hist_tv.item(i)["values"][1] for i in app.hist_tv.get_children()}
ok("switch to history -> hist_win visible, word_only off, all records shown",
   app.current_nav == "history"
   and app.hist_win.winfo_viewable() == 1
   and not app.doc_view.winfo_viewable()
   and app.hist_word_only.get() is False
   and {"hello", "good morning everyone"} <= hist_srcs)

# 切到「生词本」
app.nav_buttons["vocab"].invoke()
pump(0.15)
vocab_srcs = {app.hist_tv.item(i)["values"][1] for i in app.hist_tv.get_children()}
ok("switch to vocab -> same hist_win view with word_only on",
   app.current_nav == "vocab"
   and app.hist_win.winfo_viewable() == 1
   and app.hist_word_only.get() is True
   and vocab_srcs == {"hello"})

# 切到「设置」
app.nav_buttons["settings"].invoke()
pump(0.15)
ok("switch to settings -> settings_win visible, others hidden",
   app.current_nav == "settings"
   and app.settings_win.winfo_viewable() == 1
   and not app.hist_win.winfo_viewable()
   and not app.text_view.winfo_viewable())

# 保留旧入口 open_history / open_vocab / open_settings(tab) 并改为切换导航
toplevels_before = [w for w in r.winfo_children() if isinstance(w, tk.Toplevel)]
app.open_settings("grab")
pump(0.1)
ok("open_settings('grab') switches nav to settings grab tab without Toplevel",
   app.current_nav == "settings"
   and app.settings_win.winfo_viewable() == 1
   and app.settings_nb.select() == str(app.settings_tabs["grab"]))
app.open_vocab()
pump(0.1)
ok("open_vocab() switches nav to vocab",
   app.current_nav == "vocab" and app.hist_win.winfo_viewable() == 1 and app.hist_word_only.get() is True)
app.open_history()
pump(0.1)
ok("open_history() switches nav to history with word_only reset",
   app.current_nav == "history" and app.hist_win.winfo_viewable() == 1 and app.hist_word_only.get() is False)
toplevels_after = [w for w in r.winfo_children() if isinstance(w, tk.Toplevel)]
ok("no new Toplevel created by open_settings/open_vocab/open_history",
   len(toplevels_after) == len(toplevels_before))

# 切回「文本翻译」
app.nav_buttons["text"].invoke()
pump(0.15)
ok("switch back to text -> text_view visible",
   app.current_nav == "text"
   and app.text_view.winfo_viewable() == 1
   and not app.hist_win.winfo_viewable()
   and not app.settings_win.winfo_viewable())

# ---------------------------------------------------------------- 4. R3 & R4 查词进结构化词典面板 vs 长句进译文区且隐藏词典
app.engine.set("Google")
MOCK_DATA["hello"] = [
    [["你好", "hello", None, "həˈlō"]],
    [["interjection", ["你好", "喂"]], ["noun", ["问候", "招呼"]]],
    "en", None, None, None, None, None, None, None, None, None, None,
    [[["Say <b>hello</b> to everyone.", None, None, None, None, "ex1"]]],
]
dt.CACHE.clear()
app._set_src("hello")
app.translate_now()
pump(1.5, lambda: app.dict_frame.winfo_ismapped())
pump(0.1)
ok("word lookup shows dict_frame", app.dict_frame.winfo_ismapped() == 1)
ok("dict_frame shows all 3 sections when translit + entries + examples present",
   app.dict_pron_frame.winfo_ismapped() == 1
   and "读音：həˈlō" in app.dict_pron_label.cget("text")
   and app.dict_defs_frame.winfo_ismapped() == 1
   and "interjection" in "\n".join(texts(app.dict_defs_body))
   and app.dict_ex_frame.winfo_ismapped() == 1
   and any("Say hello to everyone." in t for t in texts(app.dict_ex_body)))

# 无读音、无例句的词典响应：只显示释义节，读音节和例句节隐藏
MOCK_DATA["apple"] = [
    [["苹果", "apple", None, None]],
    [["noun", ["苹果", "苹果树"]]],
    "en",
]
dt.CACHE.clear()
app._set_src("apple")
app.translate_now()
pump(1.5, lambda: app.dict_frame.winfo_ismapped() and "苹果" in app.plain_result())
pump(0.1)
ok("word without translit/examples hides pron and ex sections",
   app.dict_frame.winfo_ismapped() == 1
   and app.dict_defs_frame.winfo_ismapped() == 1
   and not app.dict_pron_frame.winfo_ismapped()
   and not app.dict_ex_frame.winfo_ismapped())

# 切换为长句输入：译文进译文区，词典面板立即隐藏无残留
long_src = "This is a complete English sentence that should go into the translation box only."
dt.CACHE.clear()
app._set_src(long_src)
app.translate_now()
pump(1.5, lambda: long_src[:20] in app.plain_result())
pump(0.1)
ok("long sentence goes to dst and hides dict_frame (no residue)",
   "译:" in app.plain_result()
   and app._dst_box.winfo_ismapped() == 1
   and not app.dict_frame.winfo_ismapped())

app.quit()
print("ALL OK" if all(res) else "FAILED")
sys.exit(0 if all(res) else 1)
