# RealtimeTranslate — Desktop translation workbench for Windows

Translate anywhere on your desktop: type-to-translate, global-hotkey word capture, clipboard watch, whole-window and screenshot OCR translation, and document/subtitle translation (txt/md/srt/docx/pdf), with online and offline engines.

**New in 3.0:** an LLM engine (OpenAI, DeepSeek, Qwen, GLM, OpenRouter, Ollama; six styles; your key stored DPAPI-encrypted), SQLite translation memory with TMX 1.4b import/export (Trados/MemoQ/OmegaT compatible), automated QA checks (placeholders, numbers, URLs, tags, terminology), and a full CLI with JSON output. Plus glossary (CSV/TSV), text-to-speech, history, and 18 animated desktop pets.

## Download

Free Windows installer is published on the [Releases page](https://github.com/enoonc-sketch/RealtimeTranslate/releases) — v3.0.0 is the current version. A paid edition is coming soon.

> ⚠️ The installer is **not code-signed yet**, so Windows SmartScreen may warn on first run ("Windows protected your PC" → *More info* → *Run anyway*). Verify your download against the published SHA-256:
>
> - `RealtimeTranslate-3.0.0-Setup.exe` — `24578dc9b2eaa222d492c0d6a62c8d973b972aaaa6c2bd9c5be58db2617c9522`

**Requirements:** Windows 10/11 (64-bit). Python-based; no account needed, bring your own API keys for online/LLM engines.

## License

Free to download and use; source in this repository. No separate open-source license file yet.

*Built with [Muse](https://muse.ai) by JEE LOOUD.*

---

<!-- Original Chinese documentation below / 以下为原中文说明 -->

# 实时翻译 RealtimeTranslate Pro v3.0.0

专业级桌面 + 命令行翻译工作台（Windows / macOS / Linux）：AI (LLM) 翻译、多引擎对照、翻译记忆库 (TMX 1.4b)、自动化 QA 质检、文档/字幕/OCR 翻译、离线引擎与 CLI 自动化。

## v3.0.0 Pro 专业版核心升级

- **AI (LLM) 翻译引擎（`llm_engine.py`）**：零外部依赖接入 OpenAI、DeepSeek、通义千问、智谱 GLM、OpenRouter 及本地 Ollama；支持 6 种专业译文风格（默认 / 正式 / 口语 / 简洁 / 学术 / 技术）与术语表直注；密钥本机 DPAPI 加密、非本地接口强制 HTTPS。
- **翻译记忆库 & TMX 1.4b（`tm_store.py`）**：SQLite 翻译记忆库支持精确匹配与模糊匹配，支持导入/导出标准 TMX 1.4b（兼容 Trados / MemoQ / OmegaT）。
- **翻译质量检查 QA（`qa_checker.py`）**：自动校验数字、占位符（`{var}`/`%s`/`{{key}}`）、网址/邮箱、HTML 标签、行内代码、术语一致性和漏译/过长异常。
- **命令行工具 CLI（`cli.py`）**：
  ```bash
  realtime-translate --translate "Hello world" --to zh-CN --engine Google
  echo "Hello {user}" | realtime-translate --stdin --to zh-CN --qa --json
  realtime-translate --file README.md --out README_zh.md --bilingual --qa
  realtime-translate --compare "machine learning" --engines Google,微软 --json
  realtime-translate --tm-export memory.tmx
  ```
- **术语表增强（`glossary.py`）**：新增英文整词边界匹配与 CSV / TSV（Excel UTF-8 BOM）导入导出。
- **脱敏轮转日志与工程规范（`app_logging.py` / `ARCHITECTURE.md` / `.github/workflows/ci.yml`）**：自动脱敏所有 API Key / 代理密码 / 授权码，内置跨平台 CI 工作流与完整架构说明。

---

Windows 桌面翻译工具 v2.15：输入即译、全局热键取词、监听剪贴板、长文档翻译、在线 / 离线引擎。

## v2.15 新增：打字检测翻译改为专业版（离线激活码）

- **免费版不变**：v2.14 的全部功能（输入即译、取词、剪贴板、文档、截图/整窗翻译、离线引擎、术语表、历史、TTS、桌面小宠物）继续免费。
- **专业版解锁「打字检测翻译」**：激活码离线验证（`license.py`，只用标准库，码格式 `RT2-XXXX-XXXX-XXXX-XXXX`），或首次免费试用 7 天；每码默认 2 台电脑，换机只提醒、不硬锁。
- **接线点**：高级设置 → 取词的开关（未激活且试用已用完时置灰，旁边有「升级到专业版」按钮）、托盘菜单（未激活时点一下弹激活框）、启动时的 `_start_typing()`（没激活直接不启动钩子，手改配置文件也绕不过）。
- **激活状态只存本机** `%APPDATA%\RealtimeTranslate\config.json`，不随“导出设置”带出去，导入设置也不会冲掉已激活的专业版。
- **测试**：新增 `tests/test_license.py`（12 项：生成/验证、篡改、试用、激活）与 `tests/test_typing_license.py`（16 项：真 App 开关门禁、托盘、导入导出隔离）。

## v2.14 新增：桌面小宠物 + 萌系配色

- **桌面小宠物（18 只 3D 小可爱）**：猫咪、小狗、兔兔、小熊、熊猫、狐狸、小老虎、小猪、仓鼠、小鸡、小鸭、企鹅、青蛙、小恐龙、独角兽、史莱姆、小幽灵、机器人。**把翻译窗口最小化 / 隐藏到托盘后，桌面上就留下一只小宠物**（设置 → 常规 →「桌面小宠物」可改成一直显示 / 不显示，并换宠物）。
  - 它会跟着翻译状态变化：复制文字 / 按热键 → 惊讶（头顶「!」）；翻译中 → 思考（头顶「?」）；译好 → 开心蹦跳；失败 → 难过；久不使用 → 睡着。
  - **译好后头顶冒气泡显示译文**（主窗口看得见时不重复显示；可在右键菜单或设置里关掉）。
  - **操作**：拖动换位置（记住位置）；**单击** 打开翻译窗口；**双击** 翻译剪贴板；**右键** 菜单（打开 / 翻译剪贴板 / 截图翻译 / 换宠物 / 显示方式 / 气泡开关 / 隐藏 / 退出）。
  - Windows 上用「逐像素透明」的窗口，边缘平滑、透明处点击会穿过去；系统不支持或出错时自动退回普通画布，**宠物出任何问题都不会影响翻译**（它只"旁听"程序里的消息，不改任何原有流程）。
- **萌系配色（粉彩）**：设置 → 常规 →「萌系配色」。把浅色外观换成柔和的粉彩；和「深色外观」同时勾选时以深色为准；文字对比度同样达到 WCAG AA（测试里会算）。
- **动画是预先渲染好的帧**（`pets\*.pet`，每只约 300 KB，共 5.4 MB，标准库解码，不增加任何依赖）；渲染工具在 `tools\pet_render\`（three.js + Electron，只有想改造型 / 加新宠物时才需要，普通用户和打包都不需要）。加宠物：`pet_catalog.py` 加一行 → 渲染 → `python tools\pack_pets.py _frames pets`。
- `--selftest` 会检查动画包是否都打进了 exe。新增 `tests\test_pet.py`（65 项：动画包完整性、状态机、窗口、与主程序消息联动、拖动 / 单击 / 双击、配色对比度、出错隔离）。
- **版本号**升到 2.15.0（后续 2.15.4 见 CHANGELOG.md）（`desktop_translator.py`、`version_info.txt`、`installer.iss` 已同步）；旧测试里写死的版本号一并更新。
- **注意**：Windows 分层窗口那一段（`pet_win.py` 的 `LayeredWindow`）是在 Linux 上开发的，**没有在真实 Windows 上跑过**；有问题会自动退回画布，并把原因记在 `pet.fallback_reason`。请在 Windows 上打包后先看一眼宠物边缘是否平滑、点击是否正常。

## v2.14 新增：打字检测翻译（默认关闭）

- **用法**：高级设置 → 取词 → 勾选「打字检测翻译」，或托盘右键菜单 →「打字检测翻译」，重启后生效。在 Word、浏览器等别的软件里打字时就能自动翻译，不用选中、不用按快捷键。
- **主触发是打字过程中**：每打完一个词（空格 / 标点 / 回车分隔）就立即翻译刚打完的词/句，不等停顿；正在打的当前词每多打一个字符就用约 250 毫秒防抖跟进，同一气泡内实时更新译文，连续打字时最多每 300 毫秒发一次翻译请求，正在翻译的词被继续修改时取消旧请求、只保留最新一次。**停顿 1 秒（可在设置里调 500–3000 毫秒）只作兜底**，打完一句话停住时也能翻。范围可在设置里选「单词 / 整句」。
- **隐私说明（全局按键监听，请先读这一段）**：默认关闭，只有你手动开启才监听；关闭时立即停监听、清空缓冲。打字缓冲只放内存，绝不写盘、不写日志、不进历史；前台窗口一切换、按 Esc、切到密码框时清空缓冲。密码框里不捕获、不翻译；终端窗口里也不翻译；验证码、身份证号、API 密钥等敏感内容不翻译、不存历史、不放输入框；Ctrl+C/V 等修饰键组合不捕获；主窗口获得焦点时不捕获（主窗口内已有输入即译，避免双重触发）。翻译走已有的翻译引擎、语言、术语表和离线/在线回落，不另写翻译调用。
- **平台**：Windows 用标准库 ctypes 低级键盘钩子 WH_KEYBOARD_LL，不装第三方依赖；macOS / Linux 用已有的 pynput，缺 pynput 时功能不可用并在界面明确提示，绝不崩溃。
- **测试**：新增 `tests/test_typing_detect.py`（17 项：按空格立即触发、当前词实时更新、防抖节流不丢最后一次、停顿兜底、敏感/密码抑制、长度上限等，pytest 全过）。

## v2.13 修复与新增

- **修复「离线引擎运行库加载失败：No module named 'glob'」**：标准版 exe 漏打包了 ctranslate2 在 Windows 上要用的标准库 `glob`。新增 `runtime_stdlib.py` 并写进两个 spec；`--selftest` 会检查这些库是否都在。**需要重新打包才生效。**
- **修复悬停取词没反应、截图翻译 / 图片翻译不识别**：`winocr.ps1` 改成纯 ASCII（旧脚本含中文且无 BOM，中文 Windows 会按 GBK 读坏）；截图 BMP 透明通道补成不透明；超大图自动缩小；语言选「自动」时中英文引擎都试，取读到更多的；悬停取词 OCR 出错时在状态栏 / 气泡显示原因，不再静默。
- **最小化到任务栏**：主窗口新增「— 最小化」按钮和「点 × 最小化到任务栏」勾选框；点 × 默认改为最小化到任务栏（老配置里的旧默认「隐藏到托盘」会一次性迁移，可随时改回）。
- **面板适配各系统**：新增 `ui_platform.py`——字体按本机实际安装的挑；窗口大小按屏幕收缩并居中；按钮 / 选项行放不下自动折行；设置页内容过高可滚动；macOS / Linux 的图片 / 截图翻译走 tesseract（需自行安装）。
- 打包后先运行 `RealtimeTranslate.exe --selftest`，看 `%APPDATA%\RealtimeTranslate\selftest.txt`。

## v2.12 新增

- **诊断信息一键复制**：设置 → 快捷键与关于 →「复制诊断信息」。一键把应用版本号、Python 版本、操作系统版本、DPI 缩放、OCR 是否可用、各热键注册状态复制到剪贴板，报「某个热键没反应」时直接贴出来定位。
- **看门狗（界面卡死自动记调用栈）**：后台线程每秒检查一次主界面线程的心跳，超过 5 秒没响应就把当时所有线程的调用栈写进 `watchdog.log`（在 `%APPDATA%\RealtimeTranslate` 下），一次卡死只记一次、恢复后复位。以前 crash.log 只记异常，卡死不崩就没记录，现在不用猜原因了。默认开启，开销可忽略。
- **整窗翻译按窗口记忆缓存**：同一窗口、同一画面第二次翻直接用上次的 OCR 结果加译文，不再重新识别、重新翻译（工业软件的菜单每次都一样，第二次打开几乎秒出）。只放内存，不落盘，上限 50 条、超了淘汰最旧的；画面或窗口范围变了就重新识别。悬停整窗和实时刷新走同一缓存（实时刷新已有“画面没变不重复识别”，复用那条判断）。
- **整窗结果导出 CSV 对照表**：译文层上右键 →「导出对照表 (CSV)…」，把本次识别到的原文、译文逐行导出 CSV，UTF-8 带 BOM，Excel 直接打开不乱码，适合做软件汉化对照或培训资料。
- **译文层点一块加入术语表**：译文层上单击某一块，就把这块的原文→译文加进术语表（比如 Backup、Restore 固定译法），已有的不重复加。注意交互改了：**单击是加术语，双击才是复制全部**（原来是单击复制全部），右键是菜单，Esc 照常关闭。

## v2.11 新增

- **整窗翻译相关功能（整窗按钮、实时刷新、悬停整窗）都放在「高级设置 → 取词」里**，主窗口不再占位。
- **主窗口新增「小窗跟随指针」开关**：取词结果显示成固定大小、一直跟着指针走的小窗口（点击复制、双击朗读、右键 / Esc 关闭）。这个小窗口以前就有，只是藏在高级设置的「取词结果显示」下拉框里；开关和下拉框同步，大小仍在高级设置里调。
- **悬停整窗翻译**：设置 → 取词 →「悬停时翻译整个窗口（代替取词）」。鼠标在菜单 / 窗口上停住 ≥1.2 秒就整窗翻译，同一个窗口只翻一次，指针压在本程序自己的窗口上不触发。
- **文档翻译前预估耗时**：选完文件先估段数、字数和用时；段数 ≥2000 或预计 ≥1 分钟才会先问「现在开始吗」，小文档直接翻。翻译中状态栏显示「剩余约 N 分钟」。（取代了 v2.10 的「>5 MB 先问」。）
- **实时刷新**：高级设置 → 取词 →「整窗翻译」里勾选「实时刷新」并选间隔（2/3/5/10 秒），3 秒内把指针移到目标窗口，之后每隔几秒自动重新翻译这个窗口；译文层点击穿透，可以照常操作下面的软件；画面没变就不重复识别。取消勾选或再按整窗翻译热键停止。

## v2.10 新增 / 修复

- **整窗翻译（Windows，Ctrl+Alt+W）**：把指针放在下拉菜单、右键菜单、对话框或软件窗口上按热键，指针下的整个窗口一次截下来 → 系统 OCR → 整窗翻译，译文盖在原位（v2.12 起：单击某一块加入术语表，双击复制全部，右键出菜单，Esc 关闭）。热键不抢焦点，下拉菜单开着也能翻；菜单项、按钮这类短行逐行翻，成段正文按整段翻。主窗口的「整窗翻译」按钮已在 v2.11 移到「高级设置 → 取词」里，高级设置里的「整窗翻译」按钮和托盘菜单会先等 3 秒，让你把指针移到目标上。热键可在 设置 → 快捷键与关于 里改。
- **最小化到任务栏**：设置 → 常规 →「点窗口 ×」新增「最小化到任务栏」（窗口缩到任务栏，点任务栏图标还原；Esc 同样）；新增「点窗口 – 最小化」可选「留在任务栏」（默认）/「收进托盘」。
- **卸载时询问是否删除数据库**：卸载到最后会弹窗问「是否同时删除翻译历史数据库、设置、术语表、离线语言包」，默认按钮是「否」（保留）；静默卸载一律保留。以前卸载会无提示地把 `%APPDATA%\RealtimeTranslate` 整个删掉。
- **大文件卡死修复**：
  - 选完文件后读取、解析 .docx / .pdf 全部挪到后台线程（以前在界面线程里同步做，窗口「未响应」）；
  - 新增「取消翻译」按钮，翻译中随时可停；一段失败 / 取消后，排队的任务立刻退出（以前要等剩下每一段各自超时）；
  - 没有句号的大文件，合并断行不再退化成 O(n²)（6 万行实测 40 秒 → 0.03 秒），合并后一段最长 1500 字；超长单行切块同样改成线性；
  - 译文框最多显示前 15 万字，其余在内存里，「复制译文」和保存的文件仍是全文；
  - PDF：图片 / 字体流不再解压，单个流解压上限 32 MB（防压缩炸弹），内存不再随图片数暴涨；
  - 文件大小上限：txt / md / srt 50 MB、docx 100 MB、pdf 200 MB，超过直接提示；超过 5 MB 先问一句；
  - 进度消息节流、界面每轮最多处理 300 条消息，不会被消息队列淹没；
  - 顺带：GBK / UTF-16 编码的 txt、srt 现在也能打开（以前只认 UTF-8）。

## v2.9 新增

- **安装版本**：提供安装向导（Inno Setup），开始菜单、卸载项齐全，标准版与离线版共用 AppId、互相覆盖升级。
- **悬停取词黑窗加固**：OCR、朗读、语音识别三处子进程调用都加了 CREATE_NO_WINDOW + STARTUPINFO 双保险，悬停不再弹黑控制台窗口。
- **代理设置**：设置 → 离线与网络，可配 HTTP/HTTPS 代理（地址、端口、账号密码），在线翻译走代理；不配时和原来一样。
- **朗读语音选择**：设置 → 翻译，可选 Windows 已安装的朗读语音。
- **历史导出 .md**：历史记录可导出 Markdown（按日期分组、原文 + 译文）。

## v2.4 新功能

- **托盘图标（Windows）**：只用 Python 标准库 `ctypes` 调 `Shell_NotifyIconW`，不依赖 pystray / Pillow。点 × / Esc 藏到托盘，右键菜单：显示主窗口 / 截图翻译 / 退出。
- **悬停取词（Windows，默认开）**：鼠标在文字上停住约 0.8 秒自动取词。先截光标周围一小块，用系统 OCR 定位最近的单词，图片、游戏、扫描 PDF 里也能取；认不到且光标是「I」形时退回双击取词。
- **截图翻译（Windows，Ctrl+Alt+S）**：框选屏幕任意区域 → 系统 OCR 认字 → 翻译。截图用 GDI `BitBlt`，OCR 用系统自带的 `Windows.Media.Ocr`，全程不装第三方库。需要安装对应语言的 OCR 语言包。

## 构建（Windows）

```bat
build_exe.bat        :: 标准版：单个 exe，约 13 MB
build_offline.bat    :: 离线版：内置 ctranslate2 + 离线语言包
build_installer.bat  :: 安装向导（需 Inno Setup 6）
```

需要 Python 3.9+（离线版要 64 位）。详细说明见 [README_BUILD.md](README_BUILD.md)。

## 快捷键

| 快捷键 | 作用 |
|---|---|
| Ctrl+Alt+T | 翻译选中的文字 |
| Ctrl+Alt+D | 指针取词，在指针旁显示译文 |
| Ctrl+Alt+S | 截图翻译 |
| Ctrl+Alt+W | 整窗翻译（指针下的整个菜单 / 窗口） |

## 文件

- `desktop_translator.py` — 主程序
- `tray_win32.py` — Windows 托盘（纯 ctypes）
- `screen_win.py` — Windows 截图（ctypes GDI）+ 取指针下的窗口范围
- `ocr_win.py` + `winocr.ps1` — Windows 自带 OCR
- `offline_engine.py` — 离线引擎（Argos 语言包 + ctranslate2）
- `pet_win.py` / `pet_state.py` / `pet_pack.py` / `pet_catalog.py` + `pets/` — 桌面小宠物（窗口 / 状态机 / 动画包读取 / 名单 / 18 只宠物的动画帧）
- `tools/` — 开发用：`pack_pets.py` 打包动画帧，`pet_render/` 把 3D 宠物渲染成帧（不随软件发布）
- `tests/` — 测试

## 说明

Windows 专有部分（托盘、悬停、截图 OCR）尚未在真实 Windows 机器上实测，见 [README_BUILD.md](README_BUILD.md) 的“未能验证”一节。
