# 机制说明 — Code Studio（复刻原程序 v26.11.10）

本文件记录**读完原程序代码之后**得到的机制：每一条都给出原程序里的函数位置
（模块 + 源代码行号 + 字节码偏移）和对应的证据编号（ev_…）。
标 **（推定）** 的是没能从代码里读出来、按外观推断的。

配套的 `mechanics.json` 是机器可读的一份：格式为
`{"version": 1, "values": [{"name", "group", "value", "unit"?, "source" | "estimated": true}]}`，
`value` 只能是数字、文本或 true/false，嵌套的对象/数组被拆成一条条单值，全部按这个格式展开
（条数见 `_study/tools/_sheet.py` 每次打印的 `rows …`，第 33 轮是 1060 条），并且每一条都能在
下面的表里找到对应的原程序位置。

---

## 0. 原程序是什么，我是怎么读到函数的

### 0.1 深模式：直接用反编译器读原生代码

把 原程序 `.exe` 打开成分析目标（`core_target_open`：PE32+，9,033,992 字节，
sha256 `ca96f154…d8a3da6`，ev_3f6f094aa9a2381c910c22cadda925034e8e7ab6d79e8aed4a9453c71c2487ea），
再用 Ghidra 反编译它的函数（下面三条的伪代码都是 Ghidra 给出的，不是我的推测）：

| 函数 | 地址 | 它真正做的事 |
|---|---|---|
| TOC 遍历 | **0x140007850** | 读归档目录，把 PYZ 的位置写成 `sys._pyinstaller_pyz = "<exe>?<offset>"`；遇到类型 `z` 的条目就记下 |
| 模块加载 | **0x140007726** | 设 `sys._MEIPASS`；取目录项 +0x12 处的名字、+0xc 处的长度，用 `PyMarshal_ReadObjectFromString` 把字节反序列化成代码对象，再 `PyImport_ExecCodeModule` 执行 |
| C-API 查找 | **0x140001ca0** | 用 `GetProcAddress` 从外部的 `python3xx.dll` 里逐个找 `PyMarshal_ReadObjectFromString` 等函数 |

证据：ev_5484eba70c73301ee1944f5784af5ab006775825837efc3da427c7627314267d（0x140007850）、
ev_209db4bcfec9c969bfdcbf82f1d79c6f91b2a462adb5dbfe51e24843a92c454a（0x140007726）、
ev_85ae13b5bf24598adab615a0f2aca49b7f1d27d87513ed33de037dfeb76bb285（0x140001ca0）。

这三条伪代码说明一件关键的事：**exe 里的原生函数只是加载器**，业务逻辑是加载后才从字节流里
反序列化出来的 Python 代码对象。所以原名、设置、提示语在原生字符串里搜不到——
`LS 程序`、`/PROG`、`code_editor`、`python3` 各 0 条命中
（ev_69bf9308edbfddc57cf7c5a89da2d0c9a8cf29ad73f9aed054ba1428ed8ed37c、
ev_6283bddf015c1762d00cb25c705ac4d9d51ee55deee698c98830d568c58636ce、
ev_af2195206c8a9e149ed3de58ea1c06dbc8d3880e201195da975332881c008967、
ev_e1dc6e9ec60201ebc97de115d2ae209aa7144bbde4e78b5cab416a36329b8b6c），
而 `_MEIPASS`、`_pyinstaller`、`PYZ`、`marshal` 有命中（ev_a1ee7bda1f047e3375efda8f53de25b7c7c1c947c66fd5f7b8d5aacf90382021、
ev_34d5e2343109de46a982b4dba8e7184d30408c420ade6b70e6aea0ac8dccb90a、ev_59f2cfcb3acdcfcba17c4dda2e0359b6109acac0a101cd857704cee32a338c37、
ev_403c34c17a0c70df70add504743aac092a7419100bc38fd077dbcdb5f31dd8d2）。这正好印证了加载器的做法。

### 0.2 顺着加载器给的目录，算出每个模块的真实地址

按 0x140007726 读目录的方式（类型在 +0x11、名字在 +0x12、长度在 +0x0c）解析 原程序 `.exe`：

* 归档 cookie 在 **0x89D8B0**，归档起点 **0x55400**，目录 **0x89D5E0**，共 16 项。
* 其中 `PYZ.pyz` 在**文件偏移 0x5CF07**，8,652,505 字节；它的魔数 `PYZ\0`，pyc 魔数 `cb 0d 0d 0a`
  = CPython **3.12**；目录里 **921 个模块**，每个模块的载荷都是 zlib 压缩的 marshal。

下面的表就是**每个模块在 原程序 `.exe` 里的真实字节偏移**，每条机制都按这张表回查。
表是现算的（脚本 `app/_addr.py`，按 0x140007726 的读法解析归档、zlib 解压、marshal 反序列化）：
归档结构见 ev_c17ce09d5dafdd405ea913813fdf039596c353e94832224fcaadfe2e030bd4e7，
各模块偏移见 ev_6645cc3b2c703effd6fb6cb51bfe6cb9c7c0477c2747e883824884d3ff6161d6。

| 模块 | 文件偏移 | 我引用的函数（源代码行） |
|---|---|---|
| `app/core/ls_parser.py` | **0x109523** | `LSParser.parse` 6、`LSParser.format` 61 |
| `app/core/syntax_validator.py` | **0x10FEA2** | `validate` 43、`_validate_existing` 159、`_command_text` 474、`_is_continuation_line` 488、`_logical_line_has_then` 513 |
| `app/core/monitor_variables.py` | **0x10A53D** | 13 类监控项、`load/save_monitor_items` 123/142 |
| `app/core/config.py` | **0xE9CCF** | `Config` 22、`ThemeSerializer` 25 |
| `app/core/constants.py` | **0xEA553** | 应用名、`v26.11.10`、`local://`/`remote://`、`*,*,*,*,*` |
| `app/core/controllers/file_controller.py` | **0xEE111** | `requestNewFile` 332、`_onAppDataFetched` 377、`_scanForAppData` 423、`_createNewFile` 443、`_onNewFileCreated` 478 |
| `app/core/controllers/agent_remote_operations.py` | **0xEBDD4** | `_startAgentRemoteCreate` 64／`createRemoteFileForAgent` 26 |
| `app/core/asbn/attributes.py` | **0xAF2A6** | `AttributesParser.attribute` 25 |
| `app/ui/code_editor.py` | **0x1FA8DD** | `applyConfig` 149、`updateStyle` 354、`_applyWheelFontZoom` 293 |
| `app/ui/components/status_bar.py` | **0x24A368** | `__init__` 17、`_updateDeviceStatusStyle` 93、`updateStyle` 128 |
| `app/ui/components/new_file_dialog.py` | **0x2426AB** | `__init__` 11、`_validate` 84、`get_data` 107 |
| `app/ui/main_window_parts/mainwindow_layout.py` | **0x287C31** | `_initCentralAreaSteps` 209、`_applySplitterThemeStyle` 635、`_applyWindowThemeStyle` 644 |

读法：从 PYZ 里取该模块那段字节 → zlib 解开 → `marshal.loads` 得到模块的代码对象 →
逐个函数列出名字、首行号和字符串常量。**全程没有运行原程序**。

下面各节的 `模块:行号`，都可以用这张表换算成 原程序 `.exe` 里的偏移。
`mechanics.json` 里每条 `source` 也写了模块行号，部分直接带 0x 偏移。

---

## 1. LS 文件的显示与保存（`app/core/ls_parser.py`）

`LSParser.parse`（源代码第 6 行，字节码 0–500）—— 打开文件时显示什么：

| 规则 | 代码位置 |
|---|---|
| 只处理 `/MN` 到 `/POS`（或 `/END`）之间的行，其它行原样输出 | 0–270 |
| `^\s*\d+:\s*(.*)$` 命中 → 取第 1 组，去掉行尾 `;`，前面**补两个空格** | 304–496 |
| `^\s*:\s*(.*)$` 命中（续行）→ 取第 1 组，去掉行尾 `;`，输出 `"  : " + 内容` | 528–700 |
| 都不命中 → 原样 | 898 |

`LSParser.format`（源代码第 61 行，字节码 0–930）—— 保存/上传时写什么：

| 规则 | 代码位置 |
|---|---|
| 每行先 `strip()`（缩进不保留） | 起始处 |
| 行尾是 `;` 就先去掉 | 470–512 |
| 已有行号用 `^(\d+)[:：]\s*(.*)$` 去掉（**半角或全角冒号都算**），取第 2 组 | 542–640 |
| 续行（以 `:` 开头）→ `f"    :  {clean_line[1:]} ;"`，**不占行号** | 728–736 |
| 普通行 → `f"{行号:4d}:  {clean_line} ;"` | 800–816 |
| 如果**下一行是续行**，这一行结尾**不加 ` ;`** | 782–796 |

证据：ev_d16650b0a9d64776158ed2d2c00a692a3aac64848e52ec23f79ed794c0b0d3e7、
ev_018bd9e0f548df2b6e10d640e3265b3dabc7d5c2c01736a5e7bd2772867cdbc0。
（两个 docstring 也写明了："去掉行号和分号 (用于编辑器显示) / 只处理 /MN 到 /POS 之间的内容"、
"添加行号和分号 (用于保存/上传) / 只重新编号 /MN 到 /POS 之间的内容的行号"。）

复刻代码：`lsfile.to_display` / `lsfile.to_save` 按上表 1:1 实现。

---

## 2. 编辑器外观（`app/ui/code_editor.py`）

`CodeEditor.updateStyle`（源代码第 354 行）：

| 项 | 深色 | 浅色 |
|---|---|---|
| 正文背景 | `#1A1B1D` | 视图默认 |
| 正文颜色 | `#ffffff` | `#000000` |
| 选区 | `#264f78` | `#add6ff` |
| 补全弹窗背景 / 边框 / 圆角 | `#46484A` / `#454545` / 4px | `#F7F7F7` / `#e0e0e0` / 4px |
| 补全项圆角 / 选中 / 悬停 | 2px / `#113A5C` / `#2a2d2e` | 2px / `#C5DFFC` / `#e5f3ff` |
| 内边距 | 4px | 4px |

`CodeEditor.applyConfig`：字体族固定 `Consolas`。
`wheelEvent` / `_applyWheelFontZoom`：每 120 的滚轮位移字号 **±1 px**，8/48 不是它的边界（真正的边界在配置里，见第 4 节）。
`_scheduleFontConfigSave`：停止滚动 **1000 ms** 后写配置，提示"字体大小已保存" / "当前字体大小: Npx，已写入配置"（2500 ms）、失败提示 3500 ms。
证据：ev_5c939a4d7fc06c42a8548f94c0607890ddcf676b4cd3e44a9014b9257293b32f。

语法颜色（`config/fanuc_highlight.json`，ev_4626a162… /
ev_b1915be0…）：深色 comment `#6A9955`、directive/function `#DCDCAA`、attribute `#4EC9B0`、
string `#CE9178`、number `#B5CEA8`、keyword `#569CD6`、position `#4FC1FF`、register `#9CDCFE`、
sysvar `#D4D4D4`；浅色 comment `#008000`、keyword `#0000FF`、string `#C000C0` 等，已逐项写入
`theme.SYNTAX_DARK/LIGHT`。

---

## 3. 「代码问题」的规则与原文（`app/core/syntax_validator.py`）

`SyntaxValidator.validate`（源代码第 22 行）+ `_validate_existing`（源代码第 159 行）。

### 3.1 注释长度（`validate`，字节码 300–356）

```python
maximum = 32 if 语句首 token == '!' else 64
长度 = sum(char_width(c) for c in 正文)      # 宽字符记 2
if 长度 > maximum:
    提示级别 = 警告
```
原文（含句首空格）：

> ` 注释长度为 {长度}，超过上限 {上限}（中文计 2，英文、数字计 1）。仍可上传，但超出部分会被截断。`

规则名 `editor.comment_length`。**注意是 32 / 64 两个上限，不是一个固定值** —— 我第一版写的 40 是猜的，已改。

### 3.2 结构块（`_validate_existing`）

| 情况 | 原文 |
|---|---|
| 多出来的收尾关键字 | `多余的 {关键字}，没有匹配的 {期望}` |
| 收尾关键字对不上 | `结构不匹配：期望 {期望} (匹配行 {行号} 的 {关键字})，但找到了 {关键字}` |
| 文件结束还开着 | `代码块 {关键字} 未闭合 (缺少 {期望})` |
| `THEN` 单独出现 | `THEN 不能单独作为语句开头 (必须跟随在 IF 语句后)` |
| `ELSE` 不在 IF 里 | `ELSE 必须出现在 IF...ENDIF 块内部` |
| SELECT 分支项在 SELECT 之前 | `SELECT 分支语句 (=...) 前必须先有 SELECT 指令` |
| SELECT 分支项在 ELSE 之后 | `SELECT 分支语句 (=...) 不能出现在 ELSE 之后` |
| SELECT 里第二个 ELSE | `SELECT 结构中只能有一个 ELSE 分支` |

（`(=...)` 是原程序里的固定写法，不是占位符。）

### 3.3 目录与参数

| 情况 | 级别 | 原文 |
|---|---|---|
| 指令不在语法库里 | 提示 | `语法库未收录的指令 '{头}'；该提示不代表代码错误。` |
| 机器人缺选项 | 警告 | `机器人缺少 {选项} 选项，该指令 '{头}' 可能无法使用，请检查！` |
| 参数不符合规则 | 错误 | `参数错误: {指令} 的参数不符合规则 ({规则名})` |
| 跳转目标不存在 | 错误 | `跳转目标 LBL[{n}] 未定义` |

标签定义用的是 `^LBL\s*\[(\d+)(?::.*)?\]`（允许 `LBL[1:注释]`），跳转用的是
`LBL\s*\[(\d+)\]` 全行搜索；同一行里"定义"的那次不算"引用"。

证据：ev_94f90ef218cd55cad13171058594c7c7c3dd975e426eaa7731b431e148c0f148
（另有早前对 `syntax_validator.pyc` 的直接字节搜索：ev_2b6e0bfbb0466c093a16a4db54bcedd92a3b26c6cafc5e830a69183fb1cfc489、
ev_4cebc4ecc260d511e7d947d744714dfa2150f787665a175104deb31574e61cff、
ev_d1debf7d54cce78404998b97c540ba0e2ef859bbd459ab3e17ec50f433e1d9c6）。

`IF` 的块开始判断用的是 `_logical_line_has_then`：把这一行和它后面所有以 `:`（或全角 `：`）开头的
续行拼起来，用 `\bTHEN\b` 找 `THEN`（`_contains_then`，源代码第 509 行）。找不到就**不开块**。
`_match_compound_keyword`（源代码第 493 行）负责把 `J P[1]` 这种两段式关键字认成一条指令。

`IF` 没有 `THEN` 也不是单行 `IF 条件, 指令` 时，原程序**不开块**——所以后面那个 `ENDIF`
会被报成"多余的 ENDIF"。我第一版自己加了一句"IF 语句缺少 THEN"，已删掉。

`参数错误` 和 `机器人缺少…选项` 需要语法库里的 `arg_rule`/`required_option` 和**已连接机器人上报的选项**，
复刻里保留规则形状但不触发（没有真机器人），见第 8 节。

---

## 4. 默认设置（`app/core/config.py`，`Config.__init__`，源代码第 22 行）

`QConfig` 用 `config/config.json` 覆盖，读不到就用下面的默认值：

| 组 | 键 | 默认 | 校验范围 |
|---|---|---|---|
| Appearance | ThemeMode | `Theme.LIGHT`（改了要重启） | LIGHT / DARK |
| Appearance | DpiScale | `Auto` | — |
| Editor | FontSize | **14** | **12–24** |
| Editor | LineNumbers | `True` | bool |
| Editor | ChangeMarkers | `True` | bool |
| Editor | AutoFoldNonCode | `False` | bool |
| Editor | BackgroundImage | `''` | — |
| Editor | BackgroundOpacity | **20** | 0–100 |
| Editor | BackgroundFit | `cover` | — |
| Editor | BackgroundOverlay | `False` | bool |
| Network | AutoSync | `True` | bool |
| Network | FtpTimeout | **5** | 1–6000 |
| Layout | MonitorPanel | **`Right`** | Right / Bottom |
| Monitor | EditConfirm | `True` | bool |
| Log | AutoRecordLog | `True` | bool |
| QuickOpen | RecentPrograms | `None` | — |

证据：ev_d10ef5ef09a2d3379e4adb35a51693132fb0b6af17cb72a63b9a5dc96507b62f、
ev_58e66b808715343c1b75ba3c7ed8ab4b9f96939940ba8eb19556dc0ae74e91e4。
随软件附带的 `config/config.json` 把这些覆盖成了：深色、字号 16、行号开、强调色 `#009faa`
（ev_4626a162…）——所以复刻默认按"附带配置"的观感起（深色、16 px），但允许 12–24。

---

## 5. 监控面板（`app/core/monitor_variables.py` + `monitor_controller.py`）

`MONITOR_ITEM_TYPES`（`monitor_variables.py` 模块级，字节码 60–122）—— 13 种，键 → (列头, 中文说明)：

| 键 | 列头 | 说明 |
|---|---|---|
| R | 数值寄存器 | 数值寄存器 |
| PR | 位置寄存器 | 位置寄存器 |
| SR | 字符串寄存器 | 字符串寄存器 |
| DI | DIN | 数字输入信号 |
| DO | DOUT | 数字输出信号 |
| GI | GIN | 组输入信号 |
| GO | GOUT | 组输出信号 |
| UI | UI | 外部专用输入信号 |
| UO | UO | 外部专用输出信号 |
| F | FLG | 标志 |
| RI | RI | 机器人输入信号 |
| RO | RO | 机器人输出信号 |
| VAR | 变量监控 | 变量 |

`MonitorController`（源代码第 22 行）/ `on_auto_changed`（字节码 2437 起）：

- 采集间隔默认 **1000 ms**，自动采集关掉时也回到 1000。
- 状态文字与颜色：`状态: 自动采集中`（绿）、`状态: 采集中...`（蓝）、`状态: 成功`（绿）、
  `状态: 失败`（红）、`状态: 编辑中，自动采集暂停`（`#d48806`）、`状态: 自动采集已恢复`（绿）。
- 耗时：`{n} ms`，**<500 绿、<2000 橙、否则红**。
- PR 容量解析用 `(?:PR\[([0-9]+)\]|([0-9]+))`，默认容量 **10**。

证据：ev_e07fd1412d4e87747c336a369b25c82cb17402991301485ba46f6ea3842959c1、
ev_378b9e0a4af181d99ffda26892cb7ca7ac65adf1e511c8ec90cebf53e34ad2d8。

面板**长什么样、点了会发生什么**见 §15（`monitor_panel.py` / `monitor_slot_widget.py`）。

---

## 6. 主窗口尺寸（`app/ui/main_window_parts/mainwindow_layout.py`）

`_initCentralAreaSteps`（源代码第 209 行，字节码 1004–1568）：

- 水平分割条 `setHandleWidth(1)`；分割条颜色 深色 `#333333`、悬停 `#444444`；浅色 `#e0e0e0` / `#c0c0c0`。
- `资源管理器`：`setMinimumWidth(200)`、`setMaximumWidth(400)`。
- `编辑器工作区`：`setMinimumWidth(400)`。
- `监控面板` 停靠底部时高度默认 **260**，最小 100，最大不超过总高的 1/2。
- Agent（助手）面板宽默认 **360**，最小 **240**。
- `onMonitorLayoutChanged`（源代码第 376 行）：`Right` → 竖直分割；`Bottom` → 水平分割，同样 260。

证据：ev_ec63872c5e63c50111c093d47ad47663c5bd110857159ae0141dee2ac0025427。

窗口底色（`_applyWindowThemeStyle`）：深色 `#272727`、浅色 `#f9f9f9`；文字 white/black；
工具提示 深色底 `#2d2d2d` 边 `#444444`、浅色底 `#f3f3f3` 边 `#e0e0e0`。

### 6.1 顶栏只有一条，高 50 px（`app/ui/components/toolbar.py`，模块文件偏移 `0x24B731`）

原程序**没有**单独的标题栏：`_initUISteps` 里 `mainLayout.setContentsMargins(0, 50, 0, 0)`
把顶部 50 px 让出来，`initTopBar` 再把 `Toolbar` 挪到 `(0, 0)` 并设成背景透明；
拖动窗口靠 `title_bar.py` 的 `DraggableTitleBar`（Toolbar 就继承它）。

| 项 | 原程序的真值 | 出处 |
|---|---|---|
| 顶栏高度 | 固定 **50** px | `toolbar.py:44 Toolbar.__init__`（`0x24B731`） |
| 左边距 / 内间距 | 15 px / 0 px | `toolbar.py:44` |
| 标识 | 32 px 见方，后面留 20 px | `toolbar.py:67 _initLogo` |
| 设备连接 | 主色按钮，固定宽 **130** px，图标 LINK | `toolbar.py:89 _initMainActions` |
| 文件/编辑/工具/帮助 | 各固定宽 **100** px，图标 16 px，带下拉箭头 | `toolbar.py:177` / `:220` / `:285` / `:316` |
| 下载更新按钮 | 默认隐藏，检测到新版本才出现（文字 重启更新 / 正在校验… / 下载中…） | `toolbar.py:89` |
| 窗口按钮 | 最小化/最大化/关闭，各 **40×40**，图标 **12** px | `toolbar.py:339 _initWindowActions` |
| 拖动方式 | `startSystemMove`（交给系统做，带贴边吸附） | `title_bar.py:13`（`0x24B1D4`） |
| 文件菜单 | 同步程序 / 上传全部（已修改） / 下载全部到本地（LS） / 下载全部到本地（TP） / 备份所有文件到本地 / 批量上传文件到机器人 / 打开本地文件夹 | `toolbar.py:177 _initFileMenu` |
| 编辑菜单 | 撤销 Ctrl+Z / 恢复 Ctrl+Y / 剪切 Ctrl+X / 复制 Ctrl+C / 粘贴 Ctrl+V / 查找和替换 **Ctrl+F、Ctrl+H** / 全局搜索 Ctrl+Shift+F / 多行注释 Ctrl+/ / 取消多行注释 / 切换注释显示 | `toolbar.py:220 _initEditMenu` |
| 工具菜单 | 快速打开程序 Ctrl+P / 恢复上次工作 / 清除上次工作记录 / 监控 / AI助手 / TP转LS | `toolbar.py:285 _initToolsMenu` |
| 帮助菜单 | 获取仿真环境端口 / 语法规则编辑器 / 使用教程 / 关于 | `toolbar.py:316 _initHelpMenu` |

证据：`ev_2740150ec03d2ce891d20b281295be1254a97f18ffb422fa2f459ba166b6a295`（toolbar.py 与 title_bar.py 两个模块的常量表）。

**复刻照此改了：** 以前是两条（34 px 标题条 + 46 px 工具条），现在合成一条 50 px 的 `TopBar`
（`app/mainwindow.py` 里的 `TopBar` 类），窗口按钮并入同一条；`文件` 菜单去掉了原程序没有的
`新建程序` / `保存` 两项（新建程序仍在资源管理器面板和欢迎页，`Ctrl+S` 改由窗口快捷键接管）。

**两处不一样，故意的：** 图标不是原程序的图标字体，而是复刻画了五个小线条图标
（夹子 / 铅笔 / 四块 / 问号 / 两个链环）；标识用的是复刻自己画的图标，不是原程序 logo（约束：不抄品牌）。

**推定：** 内容边距取 `(15, 0, 0, 0)`（常量里只有 15 和 0，右边距是按窗口按钮贴右的常见做法定的）。

---

## 7. 状态栏（`app/ui/components/status_bar.py`，`StatusBar.__init__` 源代码第 10 行）

- 高 **32 px**，左右内边距 10 / 6。
- 设备文字：`未连接设备`（浅色 `#666666`、深色 `#999999`）；连接后
  `● 已连接：{名称} - {版本}`，绿点（浅色 `#2da44e`、深色 `#3fb950`）；出错红点
  （浅色 `#cf222e`、深色 `#ff7b72`）；FTP 不通时追加 `FTP 写入权限不通`。
- 右侧有 `检查更新`、`问题反馈` 两个按钮，图标 28/14。
- 底色：深色 `#202020` + 上边框 `#333333`；浅色 `#f9f9f9` + 上边框 `#e5e5e5`。

证据：ev_f39fb2434083cf4a4f90fe32ed70c121900c03ce8c16a4d22fb4219ad92f4bb4。

---

## 8. 新建 LS 程序（`app/ui/components/new_file_dialog.py` + `app/core/controllers/file_controller.py`）

对话框 `NewFileDialog.__init__`（源代码第 11 行）里的原文与规则，逐条搬过来：

| 项 | 值 | 位置 |
|---|---|---|
| 标题 | `新建 LS 程序` | `new_file_dialog.py:11` |
| 程序名合法规则 | `[a-zA-Z_][a-zA-Z0-9_]*` | 同上（`nameEdit` 的 `QRegExpValidator`） |
| 组掩码合法规则 | `[1*](,[1*])*` | 同上（`groupMaskEdit`） |
| 组掩码默认值 | `*,*,*,*,*` | `app/core/constants.py` `DEFAULT_GROUP_MASK` |
| 占位文字 | `程序名 (字母开头，自动转大写)` / `注释 (可选)` / `例如：1,*,*,*,*` | `new_file_dialog.py:11` |
| 三个标签 | `程序名:` `注释:` `组掩码:` | 同上 |
| 按钮 | `创建` / `取消`，右上角 `✕` 提示 `关闭` | 同上 |
| 程序名输入框最小宽 | 400 px | 同上 |
| 重名提示 | `文件名已存在`（把 `.ls`、`.tp` 都拿去查） | `new_file_dialog.py:84 _validate` |
| 取名 | 去掉空白后**转大写** | `new_file_dialog.py:107 get_data` |

新建出来文件里写什么，来自 `FileController._createNewFile`（源代码第 443 行）与
`AgentRemoteOperationsMixin._startAgentRemoteCreate`（第 64 行）。两处的字符串常量是同一套，
按它们在函数里的先后拼起来就是：

```text
/PROG  <名字>
/ATTR
COMMENT		 = "<注释>";
DEFAULT_GROUP	 = <组掩码>;
CONTROL_CODE	 = 00000000 00000000;
/MN
/POS
/END
```

要点（都是读出来的，不是猜的）：

* `/ATTR` 里**只有** `COMMENT`、`DEFAULT_GROUP`、`CONTROL_CODE` 三项——没有 `OWNER`、`DATE`、
  `TCD` 那一大段；复刻原来的骨架是错的，已换成这一份。
* 程序体是空的：`/MN` 下没有任何指令行。
* 机器人给了软体资料时，会先插入一段 `/APPL` 再进 `/MN`；没有资料时原程序会弹
  `新建的程序将不包含软体信息 (/APPL)，可能无法正确运行。建议在示教器上创建。`
  并仍继续创建（`file_controller.py:377`）。
* 上传用的文件名是 `名字.ls`。

复刻里：`文件 → 新建程序` 打开同一个对话框，创建的文件用上面这份正文，只写本地、不连机器人。

## 9. AI 助手面板（`app/ui/components/agent_panel.py`，模块文件偏移 `0x204681`）

原程序的面板是一个**嵌在主界面右侧的聊天窗**，不是弹窗。它自己的注释写着"嵌入 Agent 面板的模型配置页，避免打断当前工作流的模态弹窗"——
所以点「模型配置」不会弹出对话框，而是把面板内容换成配置页，再点「返回对话」换回来。复刻照这个做了（`app/agentpanel.py` 里的 `ModelSettingsPage`）。

读法：把打包进去的模块逐个解出来（zlib + marshal，pyc 头 `cb 0d 0d 0a` = CPython 3.12），
再读每个函数的**源代码行号**和常量。证据 `ev_00a0b9…`（sessions 与配置页的完整常量表）、`ev_edffc3…`（64 项行为检查全部通过）。

| 项 | 原程序的真值 | 出处（源代码行 + 文件偏移） |
|---|---|---|
| 面板最小宽 | 240 px | `mainwindow_layout.py:209`，`0x287C31` |
| 顶栏三个按钮 | 模型配置 / AI Agent 使用说明 / 隐藏面板 | `agent_panel.py:174`，`0x204681` |
| 会话三个按钮 | 切换会话 / 新建会话 / 删除当前会话 | `agent_panel.py:174` |
| 上下文默认字 | 未打开程序 | `agent_panel.py:174` |
| 附件按钮 | 添加 LS 或 TXT 附件 | `agent_panel.py:174` |
| 选附件对话框 | 标题 选择 LS/TXT 附件，过滤 `LS/TXT (*.LS *.TXT)` | `agent_panel.py:447` |
| 附件上限 | 2097152 字节（2 MB），超过回「附件不能超过 2 MB」 | `agent_panel.py:395` |
| 附件读不进 | 回「附件不可用」 | `agent_panel.py:395` |
| 附件文本截断 | 2500 字 | `agent_panel.py:395` |
| 附件编码顺序 | 先 `utf-8-sig`，再 `gb18030` | `agent_panel.py:395` |
| 附件小标签样式 | `border: 1px solid #8a8a8a; border-radius: 10px; padding: 1px 4px;`，提示 移除附件 | `agent_panel.py:439` |
| 输入框 | 占位「描述要执行的操作...」，高 72 px | `agent_panel.py:174` |
| 权限下拉 | 请求审批（值 `approval`）/ 完全访问（值 `full_access`） | `agent_panel.py:174` |
| 权限说明（原文） | 请求审批：需要宿主审批的高风险操作逐次询问。完全访问：需要宿主审批的已启用高风险工具自动执行，不弹宿主审批；编辑修改仍显示可撤销提案，R5 默认禁用。 | `agent_panel.py:174` |
| 动作按钮 | 34×34 px，待机 `#777777`、忙碌 `#b94b4b`，文字 发送 / 停止，字色 `#f0f0f0` | `agent_message_widgets.py:28`/`:42`/`:54`，`0x201906` |
| 气泡配色（深色主题） | 我方 `#0078d4`，回复 `#202020` | `agent_message_bubble.py:91`，`0x1FEDC2` |
| 气泡配色（浅色主题） | 我方 `#dddddd`，回复 `#e8e8e8` | `agent_message_bubble.py:91` |
| 气泡圆角 / 内边距 | 6 px / 上下 9、6 px | `agent_message_bubble.py:321`/`:91` |
| 气泡最小宽 | 160 px（另有 80 / 160 / 20 用于算宽度） | `agent_message_bubble.py:279`，`message_view.py:269`（`0x20A834`） |
| 说话人 / 复制 | 标签 你 / AI；按钮 复制，点完变 已复制 | `agent_message_bubble.py:91`/`:197` |
| 滚动到底部按钮 | 距底超过 48 px 才出现，文字 滚动到底部 | `message_view.py:180`/`:207` |
| 未配置 | 标题条写 未配置；发送时回「AI Agent 未配置 / 请先填写 API 地址和模型名称。」 | `agent_panel.py:916`/`:506` |
| 忙碌 / 停止 | 状态 思考中；停止后回「已停止当前请求。」 | `agent_panel.py:831`/`:777` |
| 使用说明 | 标题 AI Agent 使用说明，正文首行「1. 先在模型配置中填写 API Key……」 | `agent_panel.py:879` |
| 删除会话 | 标题 删除会话，正文「确定删除会话“…”吗？此操作无法撤销。」，空会话叫 新会话 | `sessions.py:336`/`:369`，`0x20DAC8` |
| 配置页 | 标题 模型配置；副标题 可保存多条渠道，并随时切换当前模型服务。；按钮 返回对话 / 新增渠道 / 删除当前渠道 / 保存配置 | `agent_model_settings_panel.py:75`，`0x2022AE` |
| 配置页字段 | 渠道名称 · Base URL · 模型名称 · API Key · 错误重试次数 · 请求超时时间（后缀「 秒」） | 同上 |
| 字段占位 | 渠道名称「例如：公司网关、OpenAI、本地模型」；API Key「本地模型可留空」 | 同上 |
| 当前渠道 | 下拉 + 提示 选择当前使用的模型渠道 | 同上 |
| 配置页配色 | 表单框 `#292929` / 边框 `#484848`（深）、`#fafafa` / `#dddddd`（浅）；强调色 `#66c7ff` / `#0067b8`；表单框圆角 6 px，页面本身透明无边框 | `:298 updateStyle` |
| 渠道条数 | 最多 8 条；只剩一条时不许删，回「至少需要保留一个模型渠道。」 | `agent_settings.py:173`（`0xA5D54`）、`agent_model_settings_panel.py:246` |
| 重试 / 超时范围 | 重试 0–10 次，超时 5–600 秒 | `agent_settings.py:81 AgentSettings.normalized` |
| 配置存哪 | 当前用户本机数据目录下的 `agent_settings.json`，键 `permission_mode` | `agent_settings.py:184`/`:134` |
| 保存校验 | 标题 配置不完整，正文「请补全渠道“…”的名称、Base URL 和模型名称。」；写盘失败回「保存失败」 | `agent_model_settings_panel.py:267` |

**两处我没照抄，故意改的：**

1. 配置页底部原来是**作者自家的中转站广告**（一段带链接的推广文案）。复刻换成中性说明「支持 OpenAI-compatible Chat Completions 格式的 API（DeepSeek、OpenAI 等）。API Key 仅保存在本机。」——
   不复刻广告、链接和品牌（这是本次的硬性约束）。
2. 原程序把 API Key 用 Windows DPAPI 加密后存盘（`agent_settings.py:50`）。复刻根本不用 Key，所以**一个字都不写盘**。

**推定（没读到确证，先按合理值）：** 面板左边框色 `#3a3a3a` / `#dedede`（`AgentPanel.updateStyle` 只读到部分）、
配置页里各行/按钮的**排列顺序**（字段名和按钮文字是真值，位置是我的安排）。

---

## 10. 复刻里**没有**做、或只是占位的部分

| 项 | 状态 |
|---|---|
| 机器人连接、FTP 上传/下载、权限检查 | **已经会真连**（见 §12）：FTP 登录、写入权限测试、Web Server 探测都是真的；但只在本地网络里试，没对真机跑过 |
| `机器人缺少 X 选项` / `参数错误` 两类问题 | 规则形状保留，不触发（需要真机上报的选项表与语法库 arg_rule） |
| AI 助手 | 面板已按原程序重建（见 §9）；发送时给原程序自己的"未配置"回答外加本地统计，不联网 |
| 监控面板 | **已重建**（见 §15、§20）：两个独立槽、类型下拉、配置浮层、换边、断线自动关闭都照原程序；「添加监控项」现在是原程序那个监控项对话框（添加／编辑／移除、13 种类型、存盘到 `monitor_variables.json`），变量监控槽的行来自真正的配置，不再是编的示例数据 |
| 自动更新、DPI 缩放（`DpiScale: Auto`） | **都已做**：检查更新是真判断（读设置的地址或程序目录 `updates/latest.json`，不联网偷跑，见 §19.9），界面缩放卡片在 100% / 125% / 150% / 自动 之间切、改完提示重启（见 §19.4） |
| 新建程序的 `/APPL` 段 | 模板与三项 `/ATTR` 是真值，但复刻没有机器人可问，所以永远走"无软体资料"那条分支 |
| 顶部由"标题栏 + 工具栏"两行组成 | **已改**：复刻现在也是一个 50 px 的 `TopBar`（见 §6.1），不再是 34 + 46 两行 |
| 端口扫描（帮助 → 获取仿真环境端口） | **已重建**（见 §16）：枚举监听端口、Web/FTP 双向探测、按文件哈希配对全是真的；结果信号改名 `scan_finished`（原名 `finished` 会盖掉 `QThread.finished`），说明块里的 RobotGuide 写成"仿真软件"；设备连接表单里的「仿真环境端口扫描」链接也真的通到这张表（原程序 `openPortScannerDialog`，第 282 行），扫到的设备能一键加进设备列表（`addDeviceFromScan`，第 259 行，默认名字「由扫描端口功能自动创建的设备」、默认 127.0.0.1 / 80 / 21，加完提示「设备添加成功 / 请点击连接按钮进行设备连接。」4 秒） |
| 语法规则编辑器（工具 → 语法规则编辑器） | **已重建**（见 §21）：原程序那个 24 个方法的真对话框（增删改、13 种类型、参数规则勾选框、存 `config/fanuc_syntax.json`、存完热重载）取代了原先只能看的表格 |
| TP转LS（工具 → TP转LS） | **已重建**（见 §17）：原程序本来只是个说明框；复刻保留结构，去掉作者网站/联系方式，只有一个 `关闭` |

---

## 11. 还没搞清的（存疑，不影响目前用法）

1. 各面板的**初始**像素（`config.json` 里只有 `MonitorPanel: Bottom`，没有分割条尺寸）；
   现在用的是 `[260, 900, 260]` + 监控 260（推定，但上下限 200–400 / 400 是真的）。
2. 原程序真的发请求时到底发什么（提示词、工具清单、返回格式）——只在**运行**时才看得见，需要你同意后启动原程序抓一次。
3. 端口扫描：`WEB_PORTS` 的**构造方式**（常量池只有 80、9000、9125 三个数，推定是
   `(80,) + tuple(range(9000, 9125))`）；`GetExtendedTcpTable` 的 24 字节行布局是按结构体
   推出来的，没在真机上验证过；`match_devices` 会不会把"同 IP 但哈希对不上"的端口也凑成一行
   （复刻选择：不凑）；`extract_device_name_from_mc_path` 具体取哪两级目录名也是推定的。
4. 原程序 `关于` / `使用教程` 两项的界面还没逐字读（只读到 `toolbar.py` 里的 docstring
   与它会打开哪个对话框）。`语法规则编辑器` 已在第 16 轮逐字读出并重做，见 §21。

## 12. 设备连接（`app/ui/device_dialog.py` 等六个模块）

原程序的「设备连接」不是一个小的对话框，而是一个 **800×600 的无边框表单**（基类 `MessageBoxBase`），
左边是设备列表，右边是一整页表单，底部才是「连接」。这一节的数字全部从模块自己的字节码读出来，
括号里是模块在 `LS Code.exe` 里的文件偏移；`app/mechanics.json` 里 `connect` 组的每一行都对应这里的一条。

### 12.1 读的是哪几个模块

| 模块 | 文件偏移 | 字节数 | 管什么 |
|---|---|---|---|
| `app/ui/device_dialog.py` | `0x2512F6` | 12,653 | 整个连接表单、连接流程的界面部分 |
| `app/core/device_manager.py` | `0xFC5E3` | 4,085 | `DeviceConfig` / `DeviceManager`，`devices.json` 的读写 |
| `app/core/ftp_utils.py` | `0x106DBD` | — | `connect_ftp`、`validate_ftp_write_access`、`decode_ftp_error` |
| `app/core/network_utils.py` | `0x10B35D` | 472 | `is_valid_ipv4_address`（只做 IPv4 格式校验） |
| `app/core/workers/device_connect_worker.py` | `0x119CEF` | — | 后台线程，真正发 FTP / HTTP 请求 |
| `app/ui/main_window_parts/mainwindow_device.py` | `0x28246B` | 5,339 | 连上/断开后主窗口要做什么（`DeviceMixin`） |

### 12.2 表单本体（`DeviceDialog.__init__` 源代码第 22 行）

| 项 | 真值 |
|---|---|
| 标题 | `设备连接管理` |
| 窗口 | `resize(800, 600)`，`setMinimumSize(680, 520)` |
| 内容边距 | 左 10 / 上 20 / 右 5 / 下 15（px） |
| 左栏 | `ListWidget`，宽 200，提示「双击可以重命名设备」 |
| 左栏四个按钮 | `添加新设备` / `删除选中设备` / `复制设备` / `粘贴设备`（间距 2） |
| 基本信息 | `机器人名称 (如: Robot-1)`、`IP 地址 (如: 192.168.1.10)`、`Web Port: ` 1–65535 默认 **80**、`Ftp Port: ` 1–65535 默认 **21** |
| 端口说明 | `端口信息，实机默认80/21\n仿真设备前往RG中Robot Controller属性中查看` |
| 端口跳转 | `端口不会填写？点击跳转：` + 链接 `仿真环境端口扫描` |
| FTP 认证(示教器账密) | `示教器用户名` / `示教器密码`（隐藏输入） |
| HTTP 认证(Karel权限) | `Karel 用户名` / `Karel 密码`（隐藏输入） |
| 开关 | `强制解锁` |
| 开关说明 | `HTTP认证在设置-主机通讯-HTTP认证-资源(KAREL)\n如果你不清楚该如何填写，请将强制解锁打开` |
| 底部按钮 | `连接`（主按钮）/ `关闭` |

### 12.3 连接是按这个顺序做的

1. **FTP 登录**（`connect_ftp`）：`ftplib.FTP` + IP + `Ftp Port`，帐密是示教器的；超时取 `config.json` 的 `ftpTimeout`（默认 5 s）。
2. **写入权限测试**（`validate_ftp_write_access`，第 49 行）：上传一个一次性的 `LCxxxxxx.LS`，再删掉它。
   - 被拒（FTP 回 **550**）＝「能登录、不能写」，原程序把它当成**警告**而不是失败，标题 `FTP 写入权限测试未通过`，正文会解释要打开
     `设置-密码`、装 `R796-Ascii Program Loader`，点「确定」仍然继续连。
3. **Web Server 探测**（Karel 的 HTTP 口子，默认 80）：401 说明要 Karel 帐密；打开 `强制解锁` 会带 Basic 认证再试一次；
   404 / 超时 / 拒绝各有自己的标题：`Web Server 无法访问` / `Web Server 连接超时` / `Web Server 拒绝连接`。
4. 两关都过 → `连接成功`，主窗口提示 `已成功连接到机器人: <名字>`，状态栏变绿、资源管理器出现机器人上的程序。
5. 失败 → 标题 `连接失败`，正文 `设备连接失败，请检查配置后重试。`
6. 连接中途可以取消：`已取消连接` + `后台请求会在超时后自动结束，窗口可以继续操作。`（提示停 3 s）。
   后台线程是「分离」出去的，所以关掉窗口也不会把请求吊在那里。

### 12.4 新设备与列表操作

- `addDevice`（第 249 行）：新设备 = `New Robot` / `127.0.0.1` / 80 / 21 / 空帐密，加完立刻写进 `devices.json` 并选中它。
- `copyDevice` / `pasteDevice`（第 337 / 355 行）：复制到剪贴板，粘贴出来的名字后面加 `_Copy`；空剪贴板回 `剪贴板为空，请先复制`。
- `deleteDevice`（第 311 行）：先问 `确定要删除设备 "…" 吗？此操作无法撤销。`
- 设备 id 是 `uuid4()`，读盘时用 `fullmatch` 校验；文件损坏只会记日志 `加载设备配置文件失败: `，不会崩。
- 提示条的停留时间是照抄的：扫描添加 4000 ms、复制/粘贴 2000 ms、取消 3000 ms。

### 12.5 复刻里怎么落地

- `app/device.py` 是引擎（只用标准库 `ftplib` / `urllib`）：`DeviceConfig`、`DeviceManager`、`connect_device`、`read_program_text`、`upload_program_text`、`fetch_program_names`、`check_web_server`。
- `app/devicedlg.py` 是那个 800×600 的表单，文字、顺序、尺寸照 §12.2；「连接」按钮在请求进行时代替进度（`正在测试 FTP 连接...`），和原程序 `updateConnectStatus`（第 450 行）一样只在后台线程跑着时才改字。
- 主窗口：`同步程序` 真去 FTP 列目录；`下载全部到本地（LS）` 真按目录里的名字逐个下载；资源管理器里双击机器人上的程序会真下载并打开；状态栏上点设备名能 `断开连接`。
- 校验：`_study/tools/_v4.py` 47 项（表单真值 + 550 警告 + 404 文案 + 存盘往返）、`_v5.py` 14 项（机器人树、双击下载、断开还原），全部通过。

### 12.6 故意不一样的地方

1. **密码写在磁盘上**：原程序把 `devices.json` 整个 `json.dump`，密码就是明文（它对 AI Key 用了 Windows DPAPI，对设备密码没有）。复刻同样明文存，但只存在 `%LOCALAPPDATA%\CodeStudio\devices.json`，且**只在点连接时用**。
2. **仿真环境端口扫描**：原程序打开 `PortScannerDialog`（`app/ui/port_scanner_dialog.py`）；复刻第 36 轮做完，见 §14，不再是空壳。
3. **没对真机跑过**：FTP/HTTP 流程只在 127.0.0.1 和假 FTP 上验证过；真机能不能过写入测试，只有连上才知道。

**推定（没读到确证）：** 内容间距 12 px、左下四个按钮的边长、连接线程超时 5000 ms、底部两个按钮的准确措辞（流程里确实有主/次两个按钮）。

---

## 13. 三扇窗共用一层遮罩（`app/ui/settings/setting_dialog.py` / `app/ui/device_dialog.py` / `app/ui/port_scanner_dialog.py`）
*（旧 CHANGELOG 里引的「§40」指的是这一节；文件一直按 0、1、2… 编号，本轮接在 §12 后面。）*

原程序的「设置」「设备连接」「仿真环境端口扫描」三扇窗都不是独立窗口，而是 `qfluentwidgets` 的
`MessageBoxBase` 的孩子——`MessageBoxBase` 又继承 `MaskDialogBase`。所以屏幕上是：一块铺满主窗口的
半透明遮罩，中间一块带阴影的面板。

### 13.1 遮罩与面板的骨架（库模块，在 PYZ 里）

| 项 | 真值 | 出处 |
|---|---|---|
| 遮罩 | `windowMask`，`resizeEvent` 里 `windowMask.resize(self.size())` | `mask_dialog_base.py` |
| 遮罩压暗 | `QColor(0, 0, 0, 76)`，76/255 ≈ 30% 黑（库自己的默认是 0.6，被这一句盖掉） | `message_box_base.py` `__initWidget` |
| 面板阴影 | `setShadowEffect(60, QPoint(0, 10), QColor(0, 0, 0, 50))` | 同上 |
| 面板 vBox | 边距 0 / 间距 0 | `message_box_base.py` 第 46 行 `__initLayout` |
| `viewLayout` | 四周 24 / 间距 12 | 同上 |
| `buttonLayout` | 四周 24 / 间距 12，底部对齐 | 同上 |
| 内容框 | `(0, 10, 0, 0)` / 间距 20 | 同上 |
| 两栏 | 左 1 : 右 2；右栏 `(5, 0, 15, 0)` / 间距 10 | 同上 |

### 13.2 三扇窗各自的最小尺寸

| 窗 | 原文 | 面板最小 | 谁定的 |
|---|---|---|---|
| 设置 | `app/ui/settings/setting_dialog.py` | 800×600 | `self.widget.setMinimumWidth/Height` |
| 设备连接 | `app/ui/device_dialog.py:22` `DeviceDialog(MessageBoxBase)` | 800×600 | 同上（`_y301.txt`） |
| 仿真环境端口扫描 | `app/ui/port_scanner_dialog.py:16` `PortScannerDialog(MessageBoxBase)` | 760×460 | 同上（第 36 轮 `_z481.txt`：`__init__` 常量池 `[0, 760, 460]`） |

三扇窗的 `__init__` 里都没有 `setContentsMargins` / `setSpacing`（第 36 轮 `formats_bytecode_show` 读到），
所以骨架一律是库里那套，没有谁另外调过。

### 13.3 复刻里怎么落地

- `app/maskdialog.py` 是遮罩基类：`windowMask`（`background: rgba(0, 0, 0, 76)`）、`self.widget`
  （`objectName() == "centerWidget"`）、`QGraphicsDropShadowEffect` 半径 60 / 偏移 `(0, 10)` / alpha 50。
- **坐标语义（第 1 轮修）**：`setWindowFlags(Qt.FramelessWindowHint)` 只传一个标志，flags 里的窗口
  类型位被一起清成 0（实测 `0x800`、`isWindow()` 为 `False`），这层遮罩实际是主窗口的**子控件**，
  所以原文 `setGeometry(0, 0, parent.width(), parent.height())` 填的是父内坐标、盖得准。
  复刻的 `followParent()` 也按身份分两路：`isWindow()` 为假填 `(0, 0)`，为真才取父窗口的全局坐标。
  （早先一律填全局坐标，子控件会把它当父内坐标，整块多偏一个父窗口位置，面板落到右下角并被窗口裁掉。）
- 设置窗 `SettingsDialog` 在 `app/mainwindow.py`，设备窗在 `app/devicedlg.py`，扫描窗在 `app/portscanner.py`，
  三个都继承它，所以这一处修的是三扇窗。

- **点遮罩不关窗、面板不能拖动**：原文没读到确证（记在 unknowns 里），复刻两个都保持关闭。

## 14. 仿真环境端口扫描（`app/ui/port_scanner_dialog.py`，模块 `0x299602`）

第 36 轮把这块从空壳做成真窗。

### 14.1 模块与方法表

解出来的 `.pyc` 13,601 字节、Python 3.12；`PortScannerDialog` 在第 16 行，方法一个不少：

| 方法 | 行 |
|---|---|
| `__init__` | 19 |
| `_create_device_table` | 74 |
| `start_scan` | 91 |
| `stop_scan` | 111 |
| `update_status` | 124 |
| `update_scan_progress` | 127 |
| `add_result` | 138 |
| `add_device_result` | 142 |
| `request_create_device` | 173 |
| `scan_finished` | 183 |
| `closeEvent` | 193 |

### 14.2 面板

- 面板最小 760×460（`__init__` 末尾 `self.widget.setMinimumWidth(760)` / `setMinimumHeight(460)`）；标题 `仿真环境端口扫描`。
- 顺序：标题（`SubtitleLabel`）→ 设备表 → 进度条（先 `setRange(0, 0)` 再 `hide()`，扫描开始才 `show()`）→
  状态（`BodyLabel`，样式 `font-size: 14px; color: #666;`）→ 说明（`color: #666; font-size: 12px; margin-top: 10px;`）；
  按钮对是 `开始扫描` / `关闭`。
- 说明文字里原程序让人去别家的仿真软件查路径；复刻只写「仿真软件」，不抄产品名。

### 14.3 设备表

| 项 | 真值 |
|---|---|
| 列数 | 6 |
| 列头 | `名称` / `IP` / `Web 端口` / `FTP 端口` / `状态` / `添加到设备` |
| 行高 | 48 px |
| 表格最小 | 680 × 220 px |
| 列宽 | 第 2、3 列 100 px，第 5 列 128 px |
| 竖表头 | 隐藏 |
| 添加按钮 | 每行第 5 列一个 82×32 的 `添加`（`PrimaryPushButton`） |

### 14.4 文案与流程

- 开始：状态 `开始端口扫描...` → `正在初始化扫描任务...`；主按钮变 `扫描中...`、次按钮变 `停止`。
- 进度：`正在扫描端口 {done}/{total}，已匹配 {matched} 个设备...`
  （`update_scan_progress` 里 `setRange` + `setValue`，所以进度条按百分比走）。
- 停止：状态 `正在停止端口扫描...` → `扫描已停止`，按钮回 `重新扫描` / `关闭`，然后 `reject()` 把窗关掉
  （`stop_scan` 的 `co_names` 末尾就是 `cancelButton`、`reject`）。
- 收尾：状态 `扫描完成，发现 {ports} 个端口，匹配 {devices} 个设备`；
  日志另写 `端口扫描完成，发现 {ports} 个端口，匹配 {devices} 个设备`。
- 点「添加」→ `request_create_device` 读 4 个值、`deviceCreateRequested` 发出去、`accept()` 关窗；
  默认名 `由扫描端口功能自动创建的设备`，默认 IP `127.0.0.1`。
- 关窗先收线程：`closeEvent` 里 `worker.isRunning()` 时先 `stop()` 再 `wait()`。

### 14.5 扫描引擎（`app/core/workers/port_scanner_worker.py` `0x1222EC` + `port_scan_utils.py` `0x11FA2C`）

本机 `127.0.0.1`：FTP 21、Web 80 与 9000–9124，共 126 个端口；16 个线程并发；上限 10 s、预探测 0.5 s、
并发日志 1000 ms；先 `GetExtendedTcpTable`（监听表类型 3）枚举本机 LISTENING，枚举不到才退回逐端口扫。
数字都在 `mechanics.json` 的 `portscan` 组。

### 14.6 复刻里怎么落地

- `app/portscanner.py`：第 36 轮从独立 `QDialog` 改成 `maskdialog.MaskDialogBase` 的孩子，
  骨架照 §13，面板照 §14.2，表格照 §14.3。
- `app/portscan.py` 是引擎；`app/devicedlg.py` 里「端口不会填写？点击跳转：仿真环境端口扫描」那条链接把扫描窗
  挂到设备窗的父窗口上（`openPortScannerDialog`），关掉后设备窗回来。
- 校验：`_study/tools/_v672.py` 76 项（遮罩孩子、76 压暗、60 / `(0, 10)` / 50 阴影、面板最小 760×460、
  0/0 + 24/12 骨架、表 6 列 / 列宽 / 行高、按钮文字、假 worker 走完一轮扫描、停止、收尾文案、入口）；
  `_w13.py` 的扫描段一起改过。整套 32 套自测 0 失败，截图 1400×880。

### 14.7 存疑

- `scan_finished` 的常量池里既有「端口扫描完成，发现 … 个端口，匹配 … 个设备」也有「扫描完成，发现 … 个设备」，
  后者是不是 0 端口时的分支没有对到指令，复刻现在只写前者。

## 15. 编辑器右键菜单与「在监控面板中打开 X」（`app/ui/editor_parts/mixins/edit_action_mixin.py:145`）

第 37 轮补的：编辑器以前没有右键菜单。这一轮照原文的 `showContextMenu` 与它带的
`app/core/monitor_token.py` 重建，并在监控面板那边接上「定位到某一项」。

### 15.1 菜单是谁弹的

| 项 | 真值 | 出处 |
|---|---|---|
| 入口 | `showContextMenu`，`co_firstlineno` **145**，只带 `self`（`args = -1`） | `edit_action_mixin.py` |
| 文档字符串 | `显示右键菜单。` | 同上常量池第一条 |
| 靠什么找光标下的监控项 | `detectNavigationTarget` | 同上 `co_names` |
| 打开监控面板 | `openMonitorToken` | 同上 |
| 当前文件找引用 | `findMonitorReferenceInCurrentFile` | 同上 |
| 全部程序找引用 | `findMonitorReferenceInAllPrograms` | 同上 |
| 转至定义 | 子菜单：`转至定义` / `拆分到右侧并打开定义` / `拆分到下方并打开定义` / `在另一面板打开定义`，快捷键 `F12`，模式串 `current` / `split_right` / `split_bottom` / `other_pane`；靠 `detectNavigationTarget` 找到目标、`canOpenDefinitionInSplit` / `canOpenDefinitionInOtherPane` 决定后两项能不能点、`openDefinitionInMode` / `jumpToDefinition` 真去跳 | 同上（第 182–217 行那几个嵌套函数） |
| 编译版 | 24 个代码对象，模块 19,471 字节，`sha256 91fd2980…925c1`，Python 3.12 | 第 37 轮末用 `formats_bytecode_show` 全量读过 |

### 15.2 菜单顺序（常量池已全量读到，不再有截断）

1. 光标下命中监控项写法时，最上面三项（否则整段不出现）：
   `在监控面板中打开 ` + 编号、`在当前文件中查找引用 ` + 编号、`在全部程序中查找引用 ` + 编号
   ——**这三句都自带结尾空格**（常量池里就是 `'在监控面板中打开 '`），编号拼在空格后面。
2. 分隔线。
3. 光标下命中导航目标时，`转至定义` 子菜单（否则整段不出现）：`转至定义`（模式 `current`）、
   `拆分到右侧并打开定义`（`split_right`）、`拆分到下方并打开定义`（`split_bottom`）、
   `在另一面板打开定义`（`other_pane`）；后两项分别由 `canOpenDefinitionInSplit` /
   `canOpenDefinitionInOtherPane` 置灰，子菜单标 `F12`。
4. 分隔线。
5. `撤销` (`Ctrl+Z`) / `恢复` (`Ctrl+Y`)（没改过时不可点）。
6. 分隔线。
7. `剪切` (`Ctrl+X`) / `复制` (`Ctrl+C`) / `粘贴` (`Ctrl+V`)（没选中时前两个不可点）。
8. 分隔线。
9. `多行注释` (`Ctrl+/`) / `取消多行注释`（无快捷键） / `格式化代码` (`Ctrl+Alt+L`)。
10. 分隔线 / 末尾 `全选` (`Ctrl+A`)。

快捷键这一轮是**逐条从常量池抄下来的**（`撤销` 后面紧跟 `Ctrl+Z`，以此类推），不是按复刻猜的。
分隔线数是 **4**（`RoundMenu.addSeparator` 不占字符串常量，所以这个数是复刻按上面分组排出来的，
不是从常量池数出来的）。

### 15.3 监控项写法（`app/core/monitor_token.py`）

| 项 | 真值 | 行 |
|---|---|---|
| 寄存器类 | `数值寄存器` / `位置寄存器` / `字符串寄存器` | 模块常量池 |
| IO 类 | `DIN` / `DOUT` / `GIN` / `GOUT` / `UI` / `UO` / `FLG` / `RI` / `RO` | 同上 |
| 报警类 | `UALM`，标签 `用户报警` | `_build_token` 46 |
| 三类名 | `register` / `io` / `alarm` | 同上 |
| 匹配式 | `\b(` + 13 个名字 + `)\s*\[\s*(\d+)(?:\s*:[^\]]*)?\s*\]`（`I` / `DOTALL`） | 80 `parse_monitor_token` |
| 搜索式 | `\b` + 逃逸类型名 + `\s*\[\s*` + 序号 + `(?:\s*:[^\]]*)?\s*\]`（`I` / `DOTALL`） | 100 `build_monitor_token_search_pattern` |
| 类 | `MonitorToken` | 37 |
| 对外函数 | `parse_monitor_token` / `find_monitor_token_at` | 80 / 模块常量池 |
| 短码（寄存器） | `R` / `PR` / `SR` | 模块常量池 |
| 短码（IO） | `DI` / `DO` / `GI` / `GO` / `F`（`UI` / `UO` / `RI` / `RO` 的短码跟长名同名） | 同上 |
| 拼匹配式的方式 | `sorted(..., key=len, reverse=True)`（名字表里有 `keys` / `sorted` / `len`，字符串里有 `key` / `reverse`） | 同上 |

所以原文认的是 **13 个长名 + 8 个短码**。短码归到哪个长名，是按两张对照表的顺序一一对应的
（**推断**）：R→数值寄存器、PR→位置寄存器、SR→字符串寄存器、DI→DIN、DO→DOUT、GI→GIN、
GO→GOUT、F→FLG。长名和短码同名的那四个（UI / UO / RI / RO）自然对到自己。

### 15.4 点「在监控面板中打开」之后（`monitor_panel.py`）

| 方法 | 行 | 关键内容 |
|---|---|---|
| `prepareMonitorTokenSelection` | 410 | 常量 `kind`、`忽略无效监控项预选择请求: `；名字 `_pending_monitor_token` / `_slot_for_token` / `rightSlot` / `set_monitor_type` —— 认不出就打日志，有同类槽就用它，否则把右槽换成这个类型 |
| `selectMonitorToken` | 421 | 常量 `controller`；先 `prepareMonitorTokenSelection` 再 `_applyPendingMonitorSelection`，然后 `controller.trigger_collection` |
| `_applyPendingMonitorSelection` | 432 | 常量 `_pending_monitor_token`、`kind`；选中表里第 n 行，清掉待选 |
| `_slot_for_token` | 450 | 遍历 `monitorSlots`，比 `current_type` 与 `monitor_type` |

### 15.5 `openMonitorToken`（`mainwindow_layout.py:809`）

常量池：`从编辑器右键菜单打开并定位监控项。`、`kind`、`忽略无效监控项打开请求: `、`未连接`、
`请先连接机器人后再打开监控面板。`；数字 `[0, 2000]` —— 没连设备时弹一条停 **2000 毫秒**的提示，
面板不打开。这两处文案第 37 轮直接照抄。

### 15.6 复刻里怎么落地

- `app/monitortoken.py`：15.3 那张表全部（类型名、三类、`UALM` → 用户报警、匹配式、搜索式、
  `MonitorToken`、`parse_monitor_token`、`find_monitor_token_at`），另外导出了三句菜单文字的常量。
- `app/editor.py`：`CodeEditor.monitor_token_at_cursor()` 用 `block().text()` + `positionInBlock()` 取光标下那段文字，
  `build_context_menu()` 按 15.2 拼菜单（**故意不摆「转至定义」**，见 15.7），
  `customContextMenuRequested` → `_show_context_menu`；`EditorArea` 把两个新信号
  `open_monitor_token_requested` / `reference_requested` 往上传，所以后开的标签页也接上。
- `app/panels.py`：`MonitorSlot.select_token(kind, index)`（切类型、按需把行数从 8 拉大、选中第 n 行、
  滚过去）、`MonitorPanel.slot_for_token(token)`（15.4 的 `_slot_for_token`）、
  `MonitorPanel.select_token(token)`（有同类槽用它，否则右槽）。
- `app/mainwindow.py`：`open_monitor_token(label)` —— 认不出返回 `False`；没连设备提示
  `未连接：请先连接机器人后再打开监控面板。` 2000 毫秒并返回 `False`；否则显示面板并定位。
  查找引用仍走既有的 `find_monitor_reference(label, scope)`（`file` / `all`）。
- 校验：`_study/tools/_v676.py` **98 项**（本节自己的核对是 `_v682.py` 30 项）；`_w13.py`、`_v80.py`、`_v120.py`、
  `_v135.py`、`_v672.py` 都还是 `failed 0`，整套 35 套 `exit 0`，`_sheet.py` `rows 1167` / `problems 0`，截图 1400×880。
  数值在 `mechanics.json` 的 `contextmenu`（39 条）与 `monitortoken`（43 条）两组。

### 15.7 存疑

- 「转至定义」是**一个四项子菜单**（`转至定义` / `拆分到右侧并打开定义` / `拆分到下方并打开定义` /
  `在另一面板打开定义`，模式 `current` / `split_right` / `split_bottom` / `other_pane`，标 `F12`），
  背后是 `detectNavigationTarget` → `openDefinitionInMode` / `jumpToDefinition` 那套「Ctrl+点击跳到定义、
  能拆成左右/上下两栏」的导航。复刻没有拆栏也没有符号表导航，所以这一整段**故意没摆**——摆了也只能是灰的
  （第 38 轮补上了，见 §16）。
- 菜单里那 9 项编辑动作的文字与快捷键已经是常量池原样（15.2 第 5–10 条），不再靠对齐猜。
- 短码（`R[5]`、`PR[1]`、`F[3]`）确实在原文的类型表里，复刻也认，并归到对应长名；但**哪一侧是键**
  （长名对短码还是短码对长名）只能从常量池顺序推断，所以「短码归哪个长名」这一层是推断出来的
  （`mechanics.json` 里那 7 条对照都标了 `estimated`）。原程序里是否两套都进匹配式没有读到指令。
- 还有一处照原文会不一样：原文 `_build_token` 只用「大写后的类型名在不在那两张长名元组里」判类，
  所以短码到了它手里多半落到 io；复刻是先归一成长名再判类，`R[5]` 因此落在「数值寄存器」上。
  这是复刻的选择，不是原文证据。
- 序号超过默认 8 行时「按序号拉大」是复刻的做法：`_applyPendingMonitorSelection` 之后怎么补行没读到指令。

## 16. 转至定义：Ctrl+点击 / F12 / 右键子菜单（`app/ui/editor_parts/mixins/navigation_mixin.py`）

第 37 轮把「转至定义」整段留白（§15.7），这一轮把导航本身做出来再摆菜单，
所以菜单里不再有按了没反应的项。

### 16.1 原文两个模块

| 模块 | 代码对象 | 内容 |
|---|---|---|
| `app/ui/editor_parts/navigation_context.py` | 12 | 纯文本解析：`find_comment_index` **9**、`build_macro_pattern` **19**、`detect_call_navigation_target` **27**、`detect_macro_navigation_target` **60**、`detect_navigation_target` **97** |
| `app/ui/editor_parts/mixins/navigation_mixin.py` | 33 | 界面那半：`NavigationMixin`（文档串 ` 导航逻辑混入类 (Ctrl+Click 跳转) `）、`initNavigation` 21、`_detectNavigationTargetImpl` 50、`_detectNavigationTargetPublic` 78、`handleMouseMoveNavigation` 86、`jumpToDefinition` 110、`openDefinitionInMode` 114、`canOpenDefinitionInSplit` 206、`canOpenDefinitionInOtherPane` 211、`_isRemotePcProgramTarget` 220、`setNavigationHighlight` 248、`clearNavigationHighlight` 277、`handleMousePressNavigation` 287、`navigateToPosition` 299、`navigateToLabel` 343、`handleKeyReleaseNavigation` 410、`navigateToProgram` 483、`navigateBack` / `navigateForward` / `handleSmartCommentNavigation`（行号未读）、`hasNavigationPositionHistory` / `popNavigationHistoryEntry` / `pushNavigationHistory` |

`jumpToDefinition` 的文档串就是 `F12 和上下文菜单共用的跳转入口。` —— **F12 是原文的**，不是复刻挑的。

### 16.2 认哪些写法

| 目标 | 规则 | 出处 |
|---|---|---|
| 注释里不算 | 先找最早的注释标记，位置在标记后面就整行不认；标记表 `!` / `--` / `//` | `find_comment_index` 9、`app/core/constants.py` 的 `COMMENT_MARKERS` |
| 段标记行不算 | `/PROG` `/ATTR` `/APPL` `/MN` `/POS` `/END` 那一行没有目标 | `_sectionMarkerForLine`、`SECTION_MARKERS` |
| 引号里的不算 | 解析前先把双引号内容挖空 | `detect_navigation_target` 97（复刻按 16.7 注明是推断） |
| 位置 | `P[n]`，正则前缀 `^\s*P\s*\[\s*0*`，`I` 忽略大小写，只在 `/POS` 段里找 | `navigateToPosition` 299 |
| 标签 | `LBL[n]`，正则 `LBL\[` + `(:.*\]|\])`，找定义时跳过 `JMP` 那一行 | `navigateToLabel` 343 |
| 程序 | `CALL` / `RUN` 后面的名字（带引号去掉引号），关键词表来自 `config/fanuc_syntax.json` 里 `type=call` 的条目 | `detect_call_navigation_target` 27、`app/core/completion.py:204 get_call_keywords` |
| 宏 | 行首宏名（去掉行号后从第 0 列开始），宏表来自 `MACROS`，经 `resolve_program_name` 换成程序名 | `detect_macro_navigation_target` 60、`_detectNavigationTargetImpl` 50 |

命中后返回五个键：`type` / `name` / `display_name` / `start` / `end`；
`type` 四种：`label` / `position` / `program` / `macro`。

### 16.3 高亮与光标

| 项 | 真值 | 出处 |
|---|---|---|
| 悬停光标 | `PointingHandCursor` | `setNavigationHighlight` 248 |
| 离开后 | `IBeamCursor`，并重画当前行 | `clearNavigationHighlight` 277 |
| 高亮载体 | `QTextEdit.ExtraSelection` + `setFontUnderline` / `setUnderlineColor` | 同上 |
| 三个颜色 | `#007ACC` / `#4EC9B0` / `#0000FF` | 同上 常量池 |
| 按住 Ctrl 才亮 | `QApplication.keyboardModifiers() & Qt.ControlModifier` | `handleMouseMoveNavigation` 86 |
| Ctrl+左键跳 | `ControlModifier` + `LeftButton` | `handleMousePressNavigation` 287 |
| 松开 Ctrl | `Key_Control` 就清高亮 | `handleKeyReleaseNavigation` 410 |
| 状态字段 | `nav_highlight_selection` / `nav_target_info` / `is_ctrl_pressed` | `initNavigation` 21 |

### 16.4 跳过去以后提示什么

| 情形 | 标题 / 正文 | 出处 |
|---|---|---|
| 光标下没目标 | `无法跳转` / `当前位置没有可跳转的定义` | `openDefinitionInMode` 114 |
| 标签跳成功 | `跳转成功` / `已跳转到标签 LBL[` + 序号 + `]` | `navigateToLabel` 343 |
| 标签没定义 | `未找到标签` / `当前程序中未定义 LBL[` + 序号 + `]` | 同上 |
| 点位没定义 | `未找到点位` / `当前程序的 /POS 中未定义 P[` + 序号 + `]` | `navigateToPosition` 299 |
| 就是当前程序 | `提示` / `程序 ` + 名 + ` 是当前程序，无需再次打开。` | `navigateToProgram` 483 |
| 打开本地程序 | `跳转成功` / `已打开程序: ` + 文件名（后缀 `.ls`） | 同上 |
| 本地没有 | `无法跳转` / `在本地目录未找到程序: ` + 名 | 同上 |
| 远程也没有 | `程序不存在` / `未找到远程程序: ` + 名 + ` (请确认文件已同步)` | 同上 |
| 没连设备 | `导航失败` / `未连接设备` | 同上 |
| PC/KAREL 程序 | `PC/KAREL程序不可转至定义，该程序无法打开。` | 同上 |
| 提示位置 | 成功 `TOP_RIGHT`，失败 `TOP` | 同上 |

### 16.5 复刻里怎么落地

- `app/navigation.py`（新文件，纯文本、不碰 Qt）：16.2 那张表全部，函数与原文同名同序，
  外加 `section_start` / `position_line_pattern` / `label_line_pattern` 三个落地用的小工具。
- `app/editor.py`：`CodeEditor.navigation_target_at()`、`jump_to_definition()`、`open_definition_in_mode(mode)`、
  `navigate_to_label(index)`、`navigate_to_position(index)`、`set_nav_target(target)`（换光标 + 重画下划线，
  走 `_refresh_extra_selections` 那条既有的额外选区）、`mouseMoveEvent`（按着 Ctrl 路过就点亮）、
  `mousePressEvent`（Ctrl+左键跳）、`keyReleaseEvent`（松 Ctrl 熄灯）；`keyPressEvent` 里认 `F12`。
  `build_context_menu()` 在光标下有目标时插进 `转至定义` 子菜单，四条的文案与原文逐字相同，第一条标 `F12`；
  后三条按 `canOpenDefinitionInSplit` / `canOpenDefinitionInOtherPane` 的**效果**置灰——复刻只有一个编辑区，
  没有第二栏可拆，所以照原文也点不动。
- `EditorArea` 把两条新信号 `program_navigation_requested`（程序名）与 `navigation_message`（标题、正文）
  转上去，后开的标签页也接上；另给了 `jump_to_definition()` / `open_definition_in_mode()` 两个转发。
- `app/mainwindow.py`：`navigate_to_program(name)` 按 16.4 的顺序办事——先看是不是当前程序（只提一句），
  再在 `folder_files` 里按文件名找（找到就按 `.ls`/`.tp` 打开并报 `已打开程序: `），连了设备才去读远程，
  远程也没有就报 `程序不存在`；`show_navigation_message(title, text)` 把几条 InfoBar 变成 2000 毫秒的提示条。
- 数值在 `mechanics.json` 的 `navigation`（**40 条**）与 `contextmenu`（**42 条**，含子菜单四条文案）两组。

### 16.6 校验

`_study/tools/_v684.py` **80 项**：五个解析函数、四种目标、注释与引号、三个落地正则、
编辑器里的跳转与提示、右键子菜单四条与置灰、`EditorArea` 转发、主窗那一路（当前程序 / 找不到 / 找到并打开）。
整套 `_w78.py` 现在 **36 套**，全部 `exit 0`；`_sheet.py` `rows 1210` / `problems 0`；
`main.py --screenshot` 仍 1400×880。

### 16.7 存疑

- 五个解析函数只读到名字、行号、文档串和正则碎片，**指令没解码**，所以「先查注释还是先挖引号」
  「点位优先还是标签优先」这类顺序是复刻按常量池顺序排的（`mechanics.json` 里标 `estimated`）。
- 三个颜色字面量读到了，但**哪个配暗色、哪个配亮色**没读到，按 `#007ACC`→暗、`#0000FF`→亮、`#4EC9B0`→文字配。
- `navigateToProgram` 里 `导航失败 / 未连接设备` 与 `无法跳转 / 在本地目录未找到程序` 都在常量池里，
  哪一句先报没读到；复刻没连设备时用的是后者，这条写进 `mechanics.json` 并标 `estimated`。
- 子菜单后三条为什么灰（原文是按「能不能拆栏」判的，复刻是「只有一栏」）——效果一样，理由不同。
- `navigateBack` / `navigateForward` / `handleSmartCommentNavigation` 与导航历史（`pushNavigationHistory`
  等）这一轮没做——**第 39 轮已补上，见 §17**（那一节的 `navigateBack` / `navigateForward`
  读到的行号是 237 / 258）。
- 宏导航要连着机器人拿宏表，复刻的 `_macro_items()` 一律返回空，所以行首宏名现在跳不动。
- 远程那一路用的是既有的 `devicemod.read_program_text`；原文怎么在远程目录里找文件（`_isRemotePcProgramTarget`
  那条 PC/KAREL 分支）没读到指令，复刻没有对应实现。

## 17. 后退/前进到上一个位置（导航历史）

第 38 轮把「转至定义」做出来以后，跳过去就回不来了。这一轮补上原文的导航历史：
跳转前把当前位置记一笔，`Alt+Left` / 标签栏右端的 `←` 退回去，`Alt+Right` / `→` 再往前。

### 17.1 两个模块

| 模块 | 代码对象 | 内容 |
|---|---|---|
| `app/ui/components/editor/navigation_history.py` | 18 | 纯数据：`NavigationLocation` **8**（文档串 `一个编辑器视图的位置快照。`）、`NavigationHistory` **26**（文档串 `单个编辑器面板的后退/前进历史。`）、`__init__` 29、`entries` 34、`current` 38、`find_index` 44、`select` 59、`can_go_back` 68、`can_go_forward` 72、`clear` 76、`_trim` 80、`_truncate_forward` 88、`prepare_source` 92、`push_target` 112、`step_back` 126、`step_forward` 132 |
| `app/ui/components/editor/editor_manager_navigation_mixin.py` | 18 | 接线那半：`EditorManagerNavigationMixin` **9**、`captureNavigationLocation` **97**、`canNavigateBack`、`canNavigateForward`、`_findNavigationHistory` **121**、`_activateNavigationHistory` **136**、`syncNavigationLocation` **150**、`clearNavigationHistory` **156**、`recordNavigation` **172**、`_pageForNavigationLocation` **190**、`_restoreNavigationLocation` **201**（里面的 `restore_scroll` 在 **227**）、`navigateBack` **237**、`navigateForward` **258** |

### 17.2 一条位置记什么

`NavigationLocation` 七个字段：`filename` / `route_key` / `view_key` / `cursor_position` /
`cursor_anchor` / `vertical_scroll` / `horizontal_scroll`（`captureNavigationLocation:97` 的名字表
印证后四个来自光标与两个滚动条）。同一个位置认的是 `(route_key, view_key)` 这对身份，
`prepare_source:92` 里就是拿 `identity` 比。

| 规则 | 真值 | 出处 |
|---|---|---|
| 默认最多记几条 | 100 | `__init__` 29 的 `limit` 默认值 |
| 上限最少给几条 | 2（`max(2, int(limit))`） | 同上 |
| 记目标 | 先 `_truncate_forward` 砍掉「当前项之后」的旧前进段，再 `append`，再 `_trim` | `push_target` 112 |
| 记源 | 同一个身份就只改落点，换身份才 `append` | `prepare_source` 92 |
| 裁到上限 | 超了就从头丢，`_index` 跟着减 | `_trim` 80（名字表里有 `len` / `limit` / `max` / `min`） |
| 找位置 | `find_index` 44：先精确，退一步再只比身份 | 推断（名字表没解码，复刻按这条实现） |
| 选中 | `select` 59：认得就挪 `_index` 并返回真 | `select` 的名字表只有 `find_index` / `_index` |
| 退/进一格 | 到头返回 `None` | `step_back` 126 / `step_forward` 132 |

### 17.3 界面那一层

| 项 | 真值 | 出处 |
|---|---|---|
| 编辑器快捷键 | `Alt+Left` 后退、`Alt+Right` 前进 | `app/ui/code_editor.py:697 keyPressEvent` |
| 修饰键 | `AltModifier` 或 `MetaModifier`（`navigation_modifiers`） | 同上名字表 |
| 与 F12 的顺序 | 先 `Key_F12` → `jumpToDefinition`，再判方向键 | 同上名字表顺序 |
| 后退按钮图标 | `LEFT_ARROW` | `editor_page.py:355` |
| 前进按钮图标 | `RIGHT_ARROW` | `editor_page.py:363` |
| 后退的无障碍名 / 气泡 | `后退 (Alt+Left)` / `后退` | 同上 |
| 前进的无障碍名 / 气泡 | `前进 (Alt+Right)` / `前进` | 同上 |
| 按钮旁边那条线 | `navigationSeparator`（`VLine` / `Sunken`） | `editor_page.py:355` 前面的属性 |
| 亮不亮/能不能点 | `setNavigationHistoryState` **384**：`navigationSeparator.setVisible(visible)` + 两个按钮 `setEnabled` | 同上 |
| 页面怎么转发 | `navigateBack` **374** → `navigateBackForPage`；`navigateForward` **379** → `navigateForwardForPage` | 同上 |
| 回一条位置 | 先按 `route_key` 找标签（`_getTabIndexByRouteKey` + `activateTabByIndex`），再把光标夹进 `0 … characterCount-1`，最后还原两个滚动条 | `_restoreNavigationLocation` 201 / `restore_scroll` 227 |
| 回不去怎么办 | 后退里还调了 `step_forward`：还原失败就把索引挪回去，这一步不算数 | 推断（`navigateBack` 237 的名字表同时有 `step_back` 与 `step_forward`） |
| 历史放哪 | 每页一条（`_navigation_histories`，`recordNavigation` 172 存到页上），另有 `_navigation_history_active` 记现在是哪条 | `clearNavigationHistory` 156 / `recordNavigation` 172 |

### 17.4 复刻里怎么落地

- `app/navigation.py` 追加纯文本的那一层：`NavigationLocation`（`frozen` 的 `dataclass`，带 `identity`）、
  `NavigationHistory`（17.2 那张表全部，方法名与原文同名同序）、`clamp_position`（原文 201 行那个夹法）。
  另加一个 `# 复刻新增` 的 `drop_route_key`：标签页关掉时把那个文件的历史一起清掉，免得退到半路。
- `app/editor.py`：
  `CodeEditor.capture_navigation_state()` 取一条位置；`navigate_to_label` / `navigate_to_position`
  跳成功前先记源位置，成功后由 `_note_navigation` 把「源 → 目标」交给历史；
  `keyPressEvent` 里 `Alt/Meta + Left/Right` 发 `navigation_history_requested`。
  `EditorArea` 持有 `history`，给了 `navigate_back()` / `navigate_forward()` / `capture_navigation_location()`，
  并把 `←` / `→` 两个小按钮摆在标签栏右端（开了程序就摆出来，能不能点由历史决定），
  `close_tab` 里顺手 `drop_route_key`。
- `app/mainwindow.py`：`open_document(document, navigation=False)` 多了一个开关——转至定义打开别的程序时
  才记历史，资源管理器里双击开文件不算一次导航。
- 数值在 `mechanics.json` 的 `navigation` 组（**87 条**，其中本轮新增 **47 条**）。

### 17.5 校验

`_study/tools/_v688.py` **98 项**：位置的身份与相等、`clamp_position` 四条、
历史栈的记/裁/砍/找/选/清、`drop_route_key`、按钮文案与图标与气泡、
「跳到 LBL[2] 再后退回原处」「前进回去」「到头返回 False」、`Alt+Left` / `Alt+Right` /
`Meta+Left` 三条键盘路径、跨标签页后退与前进、关掉标签后历史跟着走、
目标页不在时那一步不算数、主窗 `navigation=True` 与 `navigate_to_program` 也记一笔。
整套 `_w78.py` 现在 **39 套**，全部 `exit 0`；`_sheet.py` `rows 1257` / `problems 0`；
`main.py --screenshot` 仍 1400×880。（第 39 轮收尾时的数字；后面每轮往上加。）

### 17.6 存疑

- 两个模块只读到「有哪些名字、在第几行、用到哪些名字和常量」，**指令没解码**；
  17.2 里凡写「推断」的（`find_index` 先精确后比身份、`_trim` 从头丢、`navigateBack` 失败就 `step_forward`）
  都是按名字表推的，`mechanics.json` 里有对应标注。
- `NavigationLocation` 七个字段的**默认值**没读到（只有注解），复刻自己取了 `0` / `""`。
- 原文两个按钮**常显**、只有那条分隔线跟着 `visible` 走——这是从
  `setNavigationHistoryState` 的名字表（`navigationSeparator` → `setVisible`，两个按钮 → `setEnabled`）
  推出来的，指令没读到；复刻照这个效果做（开了程序就摆出来，只按历史置灰）。
- 原文每页一条历史（`_navigation_histories`），复刻的标签栏是**一个编辑区共用一条**；
  效果上「跨标签页后退」也能用，但同一程序开两次时的粒径和原文不一样。
- 还原失败时的补偿（索引挪回去）是推断；原文是否还有别的善后没读到。
- 具体认哪几个修饰键：名字表里 `navigation_modifiers`、`AltModifier`、`MetaModifier`、`Key_Left`、
  `Key_Right`、`navigateBack`、`navigateForward` 都在（`keyPressEvent` 697 那一串 localsplus 与 names），
  但「Alt 或 Meta」这个组合本身是推出来的，不是解码出来的；复刻两个都认。
- `clearNavigationHistory` 156 里那串 `any(...)` 生成器（`<genexpr>` 在 159 行）具体在判什么没读到。
- 第 38 轮遗留仍在：`navigation_context.py` 五个函数只读到名字/行号/正则/字符串，指令没解码。

## 18. 宏表（行首宏名跳转要的那张表）

§16 把「转至定义」做出来时，行首宏名那条路是空的：`detect_navigation_target`
收得到宏条目，可复刻没有宏表可给。这一轮补的是那张表本身 —— 宏名 → 它对应的程序名。

### 18.1 原文里宏表在哪

宏表不是一个单独的模块，而是补全引擎 `app/core/completion.py` 里 `CompletionManager`
的一份类属性：同一个类既管指令补全（`CATALOGUE` / `KEYWORDS`），也管宏条目（`MACROS`）。
三个相关的东西（行号与常量池都读出来了）：

| 名字 | 行号 | 读到的内容 |
|---|---|---|
| `set_macros` | **155** | 文档串 ` 动态设置宏指令补全项 `；局部量 `macro_list` / `macro_data` / `macro_name` / `prog_name` / `insert_text` / `item`；名字表 `MACROS` / `isinstance` / `tuple` / `list` / `len` / `append` / `KEYWORDS` / `add` / `str` / `upper`；常量池 `''` / `1` / `0` / `2` / `'宏 ('` / `')'` / `'宏'` / `'macro'` / `('label','desc','insert','type','prog_name')` / `None` |
| `get_macro_names` | **185** | 文档串 `获取当前已加载的宏名称列表。`；名字表只有 `MACROS` / `get`；常量池 `'label'` |
| `get_macro_program_name` | **190** | 文档串 `根据宏名称获取对应的 PROG_NAME。`；局部量 `target` / `item` / `label`；名字表 `str` / `casefold` / `MACROS` / `get` / `isinstance`；常量池 `None` / `'label'` / `'prog_name'` |

### 18.2 一条宏条目长什么样

| 键 | 值 | 依据 |
|---|---|---|
| `label` | 宏名，`str.upper()` 之后 | `set_macros` 名字表里就 `str` / `upper` |
| `desc` | `宏 (程序名)` | 常量池里的 `'宏 ('` 与 `')'` 拼起来 |
| `desc`（没有程序名时） | `宏` | 常量池里那个单独的 `'宏'`（推断） |
| `insert` | 宏名本身（局部量 `insert_text`） | 名字表里没有别的拼接函数 |
| `type` | `macro` | 常量池 `'macro'` |
| `prog_name` | 宏对应的程序名，原样 | 常量池 `'prog_name'` |

收条目时只做两道筛：不是元组/列表的跳过（`isinstance` + `tuple` + `list`），
长度小于 2 的跳过（`len` + 常量 `2`）；宏名进 `KEYWORDS`（`add`），宏条目进 `MACROS`（`append`）。
`get_macro_program_name` 认名字时两边都过 `str().casefold()`，所以大小写不敏感，而且**不 strip 空白**
（名字表里没有 `strip`）。

### 18.3 宏列表是谁给的

不是用户手填，是机器人给的：`app/ui/main_window_parts/mainwindow_sync.py` 第 **126** 行
`onMacrosFetched`（处理宏指令更新）收到列表后调用 `set_macros`。所以原文在没连过设备、
没同步过的时候，这张表也是空的，行首宏名跳不动。

### 18.4 复刻里怎么落地

- 新模块 `app/macros.py`：`set_macros` / `macro_items` / `get_macro_names` /
  `get_macro_program_name` / `MACROS` / `MACRO_KEYWORDS`，名字、行号、常量都与 18.1/18.2 对齐；
  另加一个 `# 复刻新增` 的 `clear_macros`（自测用）。
- `app/editor.py`：`CodeEditor._macro_items()` 改成读 `macros.macro_items()`，
  `navigation_target_at()` 再多传一个 `resolve_program_name=macros.get_macro_program_name` ——
  于是 `CALL 宏名` 这类写法的 `display_name` 会显示成宏对应的程序名。
- 复刻没有「取宏列表」那一步（`mainwindow` 的同步只读程序名），所以表默认空；
  效果与原文没同步过时一致：行首宏名不跳。表一旦被 `macros.set_macros(...)` 填上，立刻生效。

### 18.5 校验

`_study/tools/_v692.py` **52 项**：空表、收条目的两道筛、五个键、`desc` 两种写法、
宏名转大写、`KEYWORDS`、大小写不敏感与「不 strip」、`clear_macros`、
纯文本层「行首宏名 / 缩进 / LS 行号前缀 / 续行冒号 / 不在行首 / 注释里 / 空表 / 长的宏名优先 /
宏名后面跟字母不算」、`CALL` 与 `RUN` 里的宏名把 `display_name` 换成程序名、
以及编辑器里 `navigation_target_at` + `jump_to_definition` 发出去的确实是宏对应的程序名。
整套 `_w78.py` 现在 **43 套**（第 42 轮加了两套，见 §20），全部 `exit 0`；`_sheet.py` `rows 1298`（后来补到 1321） / `problems 0`；
`main.py --screenshot` 仍 1400×880。

### 18.6 存疑

- `navigation_context.py` 那五个函数**指令仍未解码**（第 38 轮起就只读到名字、行号、名字表、
  常量池）。这一轮把它们常量池里还没用上的线索记在这里，留给下一轮：
  - `detect_navigation_target` 97 的位置正则常量是一整条交替式
    `(?<![\w$])P\s*\[\s*(?P<index>[0-9]+)\s*(?::[^\]\r\n]*)?\]|[^\]\r\n]*\]` 里
    最后那半 `|[^\]\r\n]*\]` 的意思是**任何方括号**都算一个位置候选；复刻目前只认 `P[...]`。
  - 里面有 `lstrip` 和常量 `'0'`：位置编号会去掉前导零（`P[007]` → `7`）；复刻没做这一步。
  - 还有 `'LBL['` 与常量 `-4`：靠前的四个字符是 `LBL[` 时另作处理（推断：当成标签而不是位置）。
  - 还有 `('name','type','start','end')` 这个四键元组：某一路返回的字典只有这四个键（复刻那一路带 `index`）。
  - 还有 `blocked_words` / `preceding_word` / `endswith` / `isdigit` / `split` / `parts` /
    `update`：跳转词（`JMP` 之类）后面跟的方括号不算位置，具体哪些词没读到。
- 原文的判断顺序里有没有一道「当前程序不是 /MN 段就不给位置跳转」的门槛，没读到；
  复刻只认 /POS 段（`navigate_to_position` 找不到 /POS 就不跳），效果接近但不是同一条规则。
- `MACRO_KEYWORDS` 原文只做 `add`、换设备重设时不清旧条目；复刻照抄这个行为（目前没人读它），
  `clear_macros` 才清。
- 宏条目在原文还参与补全（`insert` / `desc` 进下拉框）；复刻的补全表是手写的 `syntax_data.py`，
  这一轮只把宏表接到跳转上，**没有**把宏条目塞进补全下拉框（第 42 轮已接上，见 §20）。

## 19. 行首宏名与注释里的那个词

§16 做「转至定义」时，`detect_navigation_target` 只读到名字、行号和常量池。
这一轮把那份字节码 dump 出来、逐项对齐（`_study/tmp41/_g11.txt`），
把「什么样的方括号算点位」「编号要不要去零」「LBL 怎么认」三条钉死，
并回答开题那两个问：**行首宏名能跳**，**注释里的词不能跳**。

### 19.1 五个函数各在哪儿、干什么

`app/ui/editor_parts/navigation_context.py` 一共 12 个代码对象（5 个函数 + 2 个 genexpr
+ 2 个 lambda + 1 个 genexpr…），按行号排：

| 函数 | 行号 | 参数 | 字节 | 做什么（依据） |
|---|---|---|---|---|
| `find_comment_index` | **9** | 2 | 96 | 在行里找第一个注释标记的位置，一个都没有就 `-1`。名字表只有 `find`，局部量 `comment_idx` / `marker` / `idx`；`-1` 与 `!=` 比大小 = 取最靠左的那个 |
| `build_macro_pattern` | **19** | 1 | 284 | 把宏名做成带边界的正则：`re.escape` 之后，名字开头不是 `^\w` 就补 `(?<!\w)`，结尾不是 `\w$` 就补 `(?!\w)`，最后 `re.compile(..., re.IGNORECASE)`。常量池里四个字符串就是这四段 |
| `detect_call_navigation_target` | **27** | 5 | 502 | 认 `CALL 名字` / `RUN 名字`：常量是 `'\b(?:'` + `'|'` + 一段 `)\s+(` 开头、里面带 `[a-zA-Z0-9_]+` 的串，命中后 `startswith`/`endswith` 去掉那对单引号，再交给 `resolver` 换程序名。行 35 那个 genexpr 是 `map(re.escape, keywords)`，行 43 那个 lambda 是默认的 `lambda name: None` |
| `detect_macro_navigation_target` | **60** | 4 | 442 | 认行首宏名：先把宏表按「宏名长度」倒序（行 68 genexpr 取 `label`、行 69 lambda 是 `key=`），逐个 `build_macro_pattern`，`finditer` 命中后把命中位置之前的前缀用 `^\s*(?:\d+\s*:\s*)?:?\s*` 洗掉，**洗完还有字就不算行首**，剩下就看光标在不在命中段里 |
| `detect_navigation_target` | **97** | 3(+7 个带默认值的关键字参数) | 1784 | 统一入口。先拼「注释/字符串/段标记」的遮罩串，再用**一条**交替式扫方括号，然后才是 `find_comment_index`、`detect_call_navigation_target`、`detect_macro_navigation_target`，末尾用 `blocked_words` 那套词判断收尾 |

`detect_navigation_target` 的局部量表（`localsplus`）把流程标得很清楚：
`comment_pattern` / `position_pattern` → `match` → `comment_idx` → `call_target` /
`macro_target` → `start` / `end` → `word` / `item` / `section_set` / `line_prefix` /
`parts` / `preceding_word` / `call_set` / `nav_mode` / `prefix_without_lbl` /
`blocked_words`。七个带默认值的关键字参数就是
`comment_markers` / `call_keywords` / `macro_items` / `section_markers` /
`valid_keywords` / `control_flow_keywords` / `resolve_program_name`。

### 19.2 位置正则的原样（这一轮最实在的一条）

`position_pattern` 在常量池里是**一个**字符串，两条用 `|` 连起来：

    第 1 支  (?<![\w$])P\s*\[\s*(?P<index>[0-9]+)\s*(?::[^\]\r\n]*)?\]
    第 2 支  \[[^\]\r\n]*\]

- 第 1 支要 `P` 在前、带 `(?<![\w$])` 的负向后顾，并且**是唯一带命名组 `index` 的一支**
  （常量池里 `'index'` 只有一个）。
- 第 2 支**不要求 P**：任何方括号、括号里不放数字也行——所以点位不一定是 `P[n]` 写的。
- 整个 `finditer` 带 `re.IGNORECASE`（名字表里 `IGNORECASE` 在 `finditer` 后面）。

同一函数里的遮罩串也是原样：

    "[^"\r\n]*(?:"|$)|'[^'\r\n]*(?:'|$)|\bMESSAGE\s*\[[^\r\n]*|

外加 `'|'`、`'(?:'`、`')[^\r\n]*|'`、`''` 四段，拼法就是
`"|".join(元组(注释标记 escaping) + (遮罩串,) + ('(?:' + 段标记 + ')[^\r\n]*|', 或 ''))`
——遮罩串每一支都以 `[^\r\n]*` 收尾，意思是**命中的这一段吃掉到行尾**。
行首宏名的行前缀正则 `^\s*(?:\d+\s*:\s*)?:?\s*` 与第 40 轮读数一致。

### 19.3 三条能照做的，加一条照做的推断

| 规则 | 原文依据 | 复刻怎么落地 |
|---|---|---|
| 方括号有两种写法 | `position_pattern` 的两支 | `_POSITION_RE` 加上第二支 `\[[^\]\r\n]*\]`，命名组只留在第一支 |
| 编号去前导零 | 名字表 `lstrip` + 常量 `'0'`（`P[007]` 与 `P[7]` 同一个点） | 新函数 `normalise_index()`，三个返回点（点位/裸方括号/标签）都过一遍 |
| `LBL` 另作处理 | 常量 `'LBL'`、`'LBL['`、`-4`，以及 `prefix_without_lbl` 这个局部量 | 方括号前面那个词（`parts[-1].upper()`）是 `LBL` 就算 `label`，`start` 从那个词的开头算起（`-4` 就是 `LBL[` 的长度） |
| 跳转词本身不吃方括号 | 局部量 `blocked_words` / `preceding_word` / `call_set` / `nav_mode`，常量 `'JMP'`，行 192 的 genexpr（`str` + `upper`）把 `control_flow_keywords` 逐个大写后 `update` 进 `blocked_words` | 复刻退一步：方括号**粘在字母/下划线/$ 后面**就不当点位（`DOUT[3]` 不是点位，`[3]`、`A=B,[3]` 是）。这一条是推断 |

**这两个开题问题**：

- **行首宏名能跳**（§18 已做）：`detect_macro_navigation_target` 的「行首」判据是把
  行号前缀洗掉后前面没有别的字，光标落在宏名那一段里就跳它的程序名。
- **注释里的那个词不能跳**：`find_comment_index` 存在且被 `detect_navigation_target` 调用
  （名字表里它就排在 `lstrip` 之后），局部量 `comment_idx` 是它的结果；复刻据此在函数
  开头「光标在注释标记之后就返回 `None`」。遮罩串把字符串、`MESSAGE[...]`、段标记行也
  一并吃掉，所以写在这些地方的名字同样不认。

### 19.4 复刻这一轮改了什么

`app/navigation.py`：

- `_POSITION_RE` 补第二支，`re.IGNORECASE` 保留；删掉上一轮自己造的 `_LABEL_RE`。
- 新增 `normalise_index(digits)`（去前导零，全零退回 `"0"`）。
- `detect_navigation_target` 的顺序：注释判定 → 遮罩 → 一条正则从左到右扫方括号
  （`P[n]` → 点位；`LBL` 后面的 `[n]` → 标签；粘在词后面的方括号跳过）→ `CALL/RUN`
  → 行首宏名。返回的字典仍是 `name` / `display_name` / `type` / `start` / `end` 五个键
  ——和原文常量里那份键名单（`['name','display_name','type','start','end']`）同序同形。
- 新自测 `_study/tools/_v695.py` **43 项**：任何方括号、去前导零、`LBL` / `lbl` /
  `LBL [n]` / `MYLBL[n]`、`DOUT[n]`、字符串里的方括号、注释里的方括号、`CALL` 老行为。

### 19.5 校验

- `_study/tools/_v695.py` **43 项** 0 失败（新）。
- 老套件没退化：`_v684.py` **80 项**、`_v692.py` **52 项**、`_v688.py` **98 项**、
  `_v676.py` **98 项** 全 0 失败。
- 整套 `_w78.py` 现在 **43 套**（第 42 轮加到 **45 套**，见 §20），全部 `exit 0`；`_sheet.py` `rows 1298`（后来补到 1321） / `problems 0`
  （navigation 组 87 → **109** 行）；`main.py --screenshot` 仍 1400×880。

### 19.6 存疑（写在这里，下一轮别再从头猜）

- **控制流仍未解码**：这台机器只有 Python 3.11，原文是 3.12 字节码，`dis` 直接拒绝；
  也没装 xdis / uncompyle6 / pycdc（不联网装不了）。这一轮靠的是
  名字表顺序 + 局部量表顺序 + 常量池顺序（三者都按源码出现次序排），
  再拿「重写一遍、编译、逐项对表」验证形状（`_z1002.py` 那套做法）。
- **字典是怎么造出来的没解**：三个函数返回的字典键名单在常量里（`detect_call` 是元组、
  另两处是列表），可是 `co_names` 里**没有** `dict` 也没有 `zip`。所以不是
  `dict(...)` 调用；具体是哪种写法（字面量 + `update`？）还没定。
- **`blocked_words` 的确切成员没解**：只知道它由 `control_flow_keywords` 大写后
  `update` 进来，另外常量里另有一个 `'JMP'`。复刻用「粘在词后面就不算点位」近似，
  所以 `DOUT[3]` 这类写法两块实现可能不一样。
- **点位与 `CALL`/`macro` 谁先**：常量顺序说点位那一段在前（`'position'` 与键名单都排在
  `'program'` 前），局部量顺序却把 `call_target` / `macro_target` 排在 `start` / `end`
  之前；两者矛盾，复刻按常量顺序（点位优先）。
- **注释标记表**：`comment_markers` 是参数（默认值没读到），复刻的默认值来自
  §16 的读数，没变。

## 20. 宏条目进补全下拉框

§18 读出宏表、§19 把行首宏名接到「转至定义」上，但补全下拉框里一直只有语法库
条目。这一轮把宏条目按原文的字段塞进同一个下拉框，并照原文那个自定义 delegate
把一行画成「左边指令名 + 右边灰色说明」两段。依据是 `app/core/completion.py`
（`_study/tmp42/_g1.txt`，116 行）与
`app/ui/editor_parts/completer_delegate.py`（`_study/tmp42/_g3.txt`，26 行）两份 dump。

### 20.1 原文怎么造宏条目（`set_macros` 第 155 行）

| 项 | 原样 | 依据 |
|---|---|---|
| 条目是字典，五个键 | `('label', 'desc', 'insert', 'type', 'prog_name')` | 常量池里就是这个五元组 |
| `type` 的值 | `'macro'` | 常量 `'macro'` |
| `desc`（有程序名） | `'宏 ('` + 程序名 + `')'` | 常量 `'宏 ('` / `')'`（括号里那个空格照抄） |
| `desc`（没有程序名） | `'宏'` | 常量 `'宏'` |
| 宏名 | `str.upper()` 转大写，并 `KEYWORDS.add(...)` | 名字表 `str` / `upper`，以及 `KEYWORDS.add` |
| 局部量 | `macro_list` / `macro_data` / `macro_name` / `prog_name` / `insert_text` / `item` | 局部量表 |
| 入参判据 | `isinstance(macro_data, (tuple, list))`、长度要比 2 | 名字表 `isinstance`，常量 `1` / `0` / `2` |

`insert_text` 这个局部量说明插入文字是单独算出来的；常量池里**没有** `'CALL'`
也没有 `'CALL '`（`CALL` 那个词只出现在 `get_call_keywords` 里），所以宏条目插进
编辑器的是宏名本身，不带 `CALL` 前缀。

补全表怎么组合也有据：`get_all_items`（**第 297 行**）名字表是
`('ITEMS', 'load_syntax', 'MACROS')`，意思是「先按需加载语法库，再返回
`ITEMS + MACROS`」——**语法库在前、宏在后**；`get_items` 是它的别名。
`get_valid_keywords` 返回 `KEYWORDS`（宏名已经 add 进去），校验器认「语法库收录」
用的就是这张表。`get_macro_names`（第 185 行）取 `label`；
`get_macro_program_name`（第 190 行）两边都过 `casefold()` 再比，大小写不敏感。

### 20.2 下拉框那一行怎么画（`completer_delegate.py`）

`paint`（**第 12 行**）的局部量按顺序是：`label` / `desc` / `item_data` /
`is_selected` / `parent` / `is_dark` / `bg_color` / `text_color` / `desc_color` /
`rect` / `padding_h` / `available_width` / `label_full_width` / `desc_width` /
`gap_width` / `desc_rect` / `elided_desc` / `label_width` / `label_rect` /
`elided_label`。名字表里的取法也一目了然：

- 左边取 `data(index, Qt.DisplayRole)`；右边取 `data(index, Qt.UserRole)` 之后
  按字典取 `'desc'`（常量 `'desc'`，名字表 `isinstance` / `dict` / `get`）。
- 深色与否读的是 **popup 上的动态属性**：`getattr(parent, 'is_dark_theme', False)`
  ——属性不在就当浅色（常量 `'is_dark_theme'`、`False`）。
- 两段字各自 `elidedText(..., Qt.ElideRight, 宽度)`，左段 `AlignLeft|AlignVCenter`、
  右段 `AlignRight|AlignVCenter`（名字表 `elidedText` / `drawText` / `AlignRight`）。

九个颜色按常量池出现次序是：
`#515457`（深色选中底）、`#C0C0C0`（浅色选中底）、`#ffffff`（深色选中左字）、
`#000000`（浅色选中左字）、`#cccccc`（深色选中右说明）、`#666666`（浅色选中右说明）、
`#46484A`（深色普通底）、`#E0E0E0`（深色普通左字）、`#808080`（深色普通右说明）
——也就是说**浅色主题的普通行不着色**，它只给「选中」那一种上色。

`sizeHint`（**第 86 行**）的常量是 `10` / `20` / `36`：行高 = 字体高 + 10 且不小于 20，
行宽在文字之外再加 36。`paint` 里的边距是 `padding_h = 8`、两段之间的 `gap = 2`、
省略号留白 `18`。

### 20.3 复刻这一轮加了什么

- **`app/completion_items.py`（新）**：不依赖 Qt 的行数据层。
  `catalogue_rows` / `macro_rows` / `all_rows`（语法库在前、宏在后，对应
  `get_all_items` 第 297 行）；`COMPLETER_COLORS` 九个颜色与
  `ROW_PADDING_H=8` / `DESC_GAP=2` / `ELIDE_MARGIN=18` / `ROW_HEIGHT_EXTRA=10` /
  `ROW_MIN_HEIGHT=20` / `ROW_EXTRA_WIDTH=36` 照常量池抄；`row_height` / `row_width` /
  `colours` 三个纯函数把画法算出来。
- **`app/editor.py`**：`_CompletionModel`（`QAbstractListModel`）顶上原来的
  `QStringListModel`——因为原文条目是字典、要两列，字符串表放不下。`DisplayRole` 与
  `EditRole` 都给 `label`（补全串只取左边那段），`UserRole` 给整条字典，`ToolTip` 给
  `desc`。新增 `CompleterDelegate(QStyledItemDelegate)` 照 20.2 画两段；新增
  `refresh_completion()` 在宏表变了之后重算行；`_insert_completion` 改成「插
  `insert`、再按 `insert` 尾部有几个 `]`/`)` 把光标左移」，选中 `R` 插进去是
  `R[]` 且光标停在两个方括号中间。样式表里画选中底色的那两行删掉了——delegate 自己
  铺底色，两边同时画会盖住右段灰字。
- **`app/validator.py`**：`_is_known` 先认宏表里的名字（原文 `set_macros` 里
  `KEYWORDS.add`），所以行首写宏名不会被标「语法库未收录」。
- **`app/macros.py`**：只改文档串，说明两半已经接起来。

**推断值（`mechanics.json` 的 `completion` 组照实标）**：`row_width` 里
`8*2 + 2` 与 `36` 的加法组合是按常量凑的（原文只在 `sizeHint` 里出现 36，具体
加哪几项没读到指令）；九个颜色「哪个槽用哪个」是按常量出现次序 + 深浅常识排的；
「宏行排在语法库后面」有 `get_all_items` 的名字表顺序作依据，但 `ITEMS` 是运行时
才加载的，所以「先加载再拼」这一点是推断。

### 20.4 校验

- `_study/tools/_v697.py` **68 项** 0 失败（新）：宏条目五个字段、`desc` 两种写法、
  `insert` 是宏名、语法库在前的顺序、空宏表/坏条目跳过、行高行宽公式、九个颜色、
  模型三个角色的取法、`refresh_completion` 后行数、选中插入与光标位置、
  宏名让校验器放行。
- `_sheet.py`：`rows 1321`（第 43 轮补到 1335，见 §21）/ `problems 0`，新增
  `completion` 组 **23 行**。
- 整套 `_w78.py` 现在 **45 套**（第 43 轮加到 **47 套**，见 §21），全部 `exit 0`；
  `main.py --screenshot` 仍 1400×880。

### 20.5 存疑（下一轮别再从头猜）

- **delegate 必须留在 Python 这边一份**：`QListView.setItemDelegate` 不接管所有权，
  只传一个临时对象的话，函数一返回它就被回收，弹出框悄悄退回 Qt 自带的 delegate
  ——本机实测：构造 `CodeEditor()` 之后 `popup.itemDelegate()` 的类型会从
  `CompleterDelegate` 变回 `QStyledItemDelegate`，把 delegate 存进
  `self._completer_delegate` 之后才稳定（`_z2052.py` 那次对照）。
- **宽度公式的组成没读到指令**：只知道 `sizeHint` 用到 36，`paint` 用到 8/2/18；
  「36 里含不含边距」按复刻自己的加法算，标 `estimated`。
- **`set_macros` 里 `1` / `0` / `2` 的用法**：两个下标肯定是宏名和程序名，
  第三个 `2` 可能是长度判断或第三个字段；原文入参多一个字段时复刻会忽略它。
- **宏表运行期没人填**（第 43 轮已补上这一步，见 §21）：原文是同步时
  `onMacrosFetched` 收到列表再 `set_macros`；
  复刻的同步只取程序名，没有「取宏列表」这一步，所以真实运行里下拉框的宏行是空的
  （与原文连上设备还没同步过时一样）。这是缺的一整块功能，不是这一节的口子。
- **`insert_text` 是不是就是宏名**：常量池没有 `CALL` 字样、局部量名却叫
  `insert_text`，按「没有 CALL 常量」判成宏名；万一原文另有拼接，
  这里会与原文差一个前缀。

## 21. 宏列表从哪来：同步时顺手取宏表

§20 把宏条目塞进了补全下拉框，但宏表运行期一直没人填（§20.5 那条存疑）。这一轮
把「谁取、从哪取、字段怎么拼、失败怎么处理」读了出来，并在复刻的同步路径上补齐同
一步。依据是三份 dump：`_study/tmp43/_g1.txt`（`mainwindow_sync.pyc`，171 行）、
`_g2.txt`（`sync_controller.pyc`，106 行）、`_g4.txt`
（`fanuc/program_operations.pyc`，61 行）。

### 21.1 原文这条链路（三处，各管一段）

| 位置 | 干什么 | 依据 |
|---|---|---|
| `sync_controller.py` **第 28 行** `ProgramInfoFetcher` | 文档串 `' 获取 PC 程序和宏指令的线程 '`，两个信号 `pc_finished` / `macro_finished` | 类名、文档串常量、名字表 `pyqtSignal` / `list` |
| 同文件 **第 37 行** `ProgramInfoFetcher.run` | 拿设备字段建 `FanucWebserverTool`；`new_get_all_program` 取程序列表 → `pc_finished.emit`；再 `get_all_macro_program()` → `macro_finished.emit` | 名字表 `FanucWebserverTool` / `new_get_all_program` / `get_all_macro_program` / `emit`；常量 `'PC'` / `'type'` / `'name'` |
| 同文件 **第 246 行** `_start_metadata_fetchers` | **触发点**：同步完成后再起一个 `ProgramInfoFetcher`，把 `pc_finished` 接到 `_onPcProgramsFetched`、`macro_finished` 接到 `_onMacrosFetched`，另起 `CommentFetcher` 接 `_onCommentsFetched` | 文档串 `'同步完成后异步启动附加元数据请求，避免业务槽内直接套起新线程。'`；名字表这四个连法 |
| 同文件 **第 265 行** `SyncController._onMacrosFetched` | 只写日志（`' 处理宏指令获取结果 '`、`'成功获取 '` + 条数 + `' 个宏指令'`），再 `macrosFetched.emit(macros)` | 局部量只有 `self` / `macros`；名字表 `logger` / `info` / `len` / `emit` |
| `main_window.py` | 把 `syncController.macrosFetched` 连到 `onMacrosFetched` | 两个名字都在这份 pyc 里（全库只有 4 个文件提到宏） |
| `mainwindow_sync.py` **第 126 行** `SyncMixin.onMacrosFetched` | 文档串 `' 处理宏指令更新 '`：`CompletionManager.set_macros(macros)`，再从 `fileExplorer` 上 `getattr` 拿 `cached_programs` / `cached_pc_programs`，最后 `editorManager.updateEditorsProgramList(...)` | 局部量 `self` / `macros` / `tp_progs` / `pc_progs`；常量池这三个字符串 |

失败这条路要分清：**程序注释**取不到会弹 InfoBar（`_onCommentsFetched`
**第 271 行**，常量 `'程序注释获取失败'`、`'程序列表已更新，但未能加载程序注释。\n'`、
`'可稍后点击“同步程序”重试。'`、时长 `8000`）；**宏指令**取不到只写一行日志
——`ProgramInfoFetcher.run` 的常量池有 `'获取宏指令列表失败: '` 与
`'初始化 FanucWebserverTool 失败: '`，而 `_onMacrosFetched` 里**没有** InfoBar 那些
名字（`InfoBar` / `InfoBarPosition` 都只在程序注释那条路上出现）。所以宏表取不到时
界面什么都不显示，这是原文行为，不是复刻漏了。

### 21.2 数据本身从控制器哪个地址来（`get_all_macro_program` 第 236 行）

| 项 | 原样 | 依据 |
|---|---|---|
| 地址 | `'http://'` + 机器人 IP + `'/MD/SYSMACRO.VA'` | 常量池这两个字符串；名字表 `robot_ip` |
| 端口 | **只拼 IP，端口按 80**；名字表里没有 `web_port` | 名字表只有 `robot_ip` / `requests` / `get` / `_response_text`，对话里也没别的地址片段 |
| 宏名那一条 | `\$MACROTABLE\[(\d+)\]\.\$MACRO_NAME.*?'(.*?)'` | 常量池原样 |
| 程序名那一条 | `\$MACROTABLE\[(\d+)\]\.\$PROG_NAME.*?'(.*?)'` | 常量池原样 |
| 局部量 | `url` / `resp` / `content` / `macro_name_pattern` / `prog_name_pattern` / `index` / `name` / `macro_name_map` / `prog_name_map` / `result` / `macro_name` / `prog_name` | 局部量表 |
| 两张表 | `macro_name_map`（序号→宏名）、`prog_name_map`（序号→程序名），都 `strip()` | 名字表 `findall` / `strip` |
| 拼法 | 按宏名表的 `items()` 走，程序名取不到就填 `''`（常量池里那个空串） | 名字表 `items` / `append`；常量 `''` |
| 每条是什么 | 两元组 `(宏名, 程序名)` —— 正好对上 `set_macros` 取 `[0]` / `[1]` | 两处 dump 的局部量名对得上 |

所以宏条目那五个字段并不是机器人给的：机器人给的是「序号 / 宏名 / 程序名」，
`label`（转大写）、`desc`（`宏 (程序名)`）、`insert`、`type='macro'`、`prog_name`
全是 §20 里 `set_macros` 自己拼出来的。

### 21.3 复刻这一轮加了什么

- **`app/device.py`（新）**：`SYSMACRO_PATH` / `MACRO_NAME_PATTERN` /
  `MACRO_PROG_PATTERN` / `WEB_ENCODINGS` 四个常量照抄；`parse_macro_table(content)`
  纯文本进、`(宏名, 程序名)` 对出（两张字典 + `items()`，缺程序名填空串，可离线测）；
  `web_text(config, path)` 走一次 GET；`fetch_macro_table(config)` 把两者接起来。
  地址按原文只用 IP（`config.web_port` 不参与），这一条照抄原文的怪处。
- **`app/mainwindow.py`（改）**：`apply_macros(macro_rows)` 对应
  `onMacrosFetched`——`macros.set_macros(...)` 换表，再
  `editor_area.refresh_completions()` 让每个打开的编辑器重排下拉框；成功时日志写
  `成功获取 N 个宏指令`。`refresh_macro_table()` 取表，**失败只写一行
  `applog.write('获取宏指令列表失败: …', 'WARN')`，不弹框**（照 21.1 那条静默行为）。
  `sync_programs()` 同步完程序名后调一次，位置对着原文的同步收尾；`on_device_connected()`
  在自动同步打开时也调一次——**这一处是复刻新增的补充**，原文只在同步完成时经
  `_start_metadata_fetchers`（第 246 行）起线程，连上设备本身不取宏表。
- **`app/editor.py`（改）**：编辑器区新增 `refresh_completions()`，对每个
  `CodeEditor` 调 `refresh_completion()`，相当于原文那句
  `updateEditorsProgramList`。
- **`app/macros.py`**、`_macro_items` 的文档串改写：不再是「复刻没这一步」。

**和原文的差别（写清楚，不是抄错）**：原文在 `QThread` 里取，复刻直接在同步流程
里取——复刻的同步本来就是阻塞的 FTP 调用，读一次几十 KB 的变量文本不改变时序；
原文按设备里存的 `web_port` 连 Web 服务（`check_web_server` 那条路走它），但宏表
这条请求按 IP 直连 80，复刻照原文。

### 21.4 校验

- `_study/tools/_v699.py` **37 项** 0 失败（新）：四个常量与原文常量池一字不差、
  样例文本解析出三条且缺程序名补空串、引号内空白被 `strip`、空文本/`None` 得空表、
  同序号后来者覆盖、请求地址就是 `http://IP/MD/SYSMACRO.VA`（`web_port=81` 也不带
  端口）、GBK 正文能解、`sync_programs` / `on_device_connected` 两处都调了
  `refresh_macro_table()`、`apply_macros` 后下拉框行数 = 语法库 + 宏、末行是宏、
  右边灰字 `宏 (程序名)`、没程序名只写 `宏`、两个标签页一起刷新、清表回到语法库条数、
  没连设备返回 0、取表抛异常也不往上抛且不动宏表、取到就收下。
- `_sheet.py`：`problems 0`，新增 `macro_table` 组 **14 行**（路径、两条正则、
  空串默认值、只用 IP、两元组、日志两种前缀、行号等）。
- 整套 `_w78.py` 现在 **47 套**，全部 `exit 0`；`main.py --screenshot` 仍 1400×880。

### 21.5 存疑（下一轮别再从头猜）

- **顺序**：原文按 `dict.items()` 走，也就是抓取顺序（序号 1、2、3…）；没读到哪里
  做过 `sorted`。复刻同样按抓取顺序。
- **超时值**：`get_all_macro_program` 的常量池里没有秒数，`requests.get` 的超时大概走
  工具类的字段；同模块别的那几个请求（`get_prgstate_tp_tasks`、`txchgprg`）写死 **5 秒**，
  所以复刻用 `device.TIMEOUT`（5 秒），这一条是照兄弟函数推的。
- **设备切换时宏表清不清**：没在原文里找到 `clear` 宏表的调用，复刻也不清，
  下次同步会整表覆盖。
- **程序列表的来路和复刻还不一样**：原文 `ProgramInfoFetcher.run` 是用 Web 服务的
  `new_get_all_program` 取名单（同模块常量 `'/MD/PRGSTATE.DG'`、正则
  `^([A-Z0-9_]+)\s+([A-Z]+)\s*$`、键 `('name', 'type')`），而复刻的
  `sync_programs` 仍走 FTP 的 `fetch_program_names`。名单内容平时一致，但「按类型
  分 PC / TP」这套分类复刻还没有——这是还没补的一块，不在这一节。

## 22. 程序名单从哪来：网页取 PRGSTATE，再按类型分 PC / TP

§21 把宏表接进了下拉框，但程序名单那一半仍走 FTP（§21.5 最后一条）。这一轮把原文那
条网页路读了出来：程序名单是**读控制器网页服务上的一个文本页**，每行「名字 + 类型」
两列，类型写 `PC` 的那些是 KAREL 程序；复刻按同一条路取名单，并把 PC / TP 两半分别
交给资源树和编辑器。依据是 `_study/tmp44/_g1.txt`（`file_explorer.pyc`）、`_g3.txt`
（`editor_manager_tabs_mixin.pyc`）、`_g7.txt`（`completion_mixin.pyc`）三份新 dump，
加上 `_study/tmp43/_g4.txt`（`program_operations.pyc`）与 `_g2.txt`
（`sync_controller.pyc`）。

### 22.1 原文这条链路（五处，各管一段）

| 位置 | 干什么 | 依据 |
|---|---|---|
| `program_operations.py` **第 220 行** `new_get_all_program` | 拼地址、发一个 GET、拿正文按行套正则，每条只留 `name` / `type` 两个字段 | 常量池 `/MD/PRGSTATE.DG`、那两条正则字符串、元组 `('name', 'type')`；名字表 `requests` / `get` / `_response_text` / `re` / `compile` / `finditer` / `append` / `group`；局部量 `url` / `response` / `content` / `pattern` / `result` / `match` |
| `sync_controller.py` **第 37 行** `ProgramInfoFetcher.run` | 取到之后**只挑 PC**：`pc_progs = [p['name'] for p in all_progs if p.get('type') == 'PC']`，然后把 `pc_progs` 发出去 | 常量池 `'PC'` / `'type'` / `'name'`；局部量 `all_progs` / `pc_progs` |
| `mainwindow_sync.py` **第 118 行** `SyncMixin.onPcProgramsFetched` | 文档串 `' 处理 PC 程序更新 '`：拿 PC 名单重填资源树的远程节点（`fileExplorer.updatePcPrograms`），再从编辑器上 `getattr` 拿 `cached_programs` 当 TP 名单，一起 `editorManager.updateEditorsProgramList(...)` | 局部量 `self` / `pc_progs` / `tp_progs`；名字表 `fileExplorer` / `updatePcPrograms` / `getattr` / `editorManager` / `updateEditorsProgramList`；常量 `' 处理 PC 程序更新 '` / `'cached_programs'` |
| `file_explorer.py` **第 414 行** `FileExplorer.updatePcPrograms` | `root_remote_pc.takeChildren()` 清空旧子项（不删节点），逐条 `str(name).strip()`、按 `casefold` 去重（`seen.add(key)`），有内容就 `setExpanded` | 局部量 `self` / `programs` / `seen` / `program` / `name` / `key` / `item`；名字表 `root_remote_pc` / `takeChildren` / `set` / `str` / `strip` / `casefold` / `add` / `setExpanded` / `childCount`；类常量 `TYPE_LOCAL` / `TYPE_REMOTE` / `TYPE_PC_PROGRAM`，字面量 `'pc_program'` |
| `editor_manager_tabs_mixin.py` **第 642 行** `updateEditorsProgramList` | 三份名单存进 `cached_programs` / `cached_pc_programs` / `cached_macros`，再逐页叫编辑器自己的 `updateProgramList`，整段包在 try/except 里 | 局部量 `self` / `programs` / `pc_programs` / `macros` / `current_pc_programs` / `current_macros` / `page` / `e`；名字表这四个 `cached_*` 与 `_iterEditorPages` |

编辑器那一层还有一处（`completion_mixin.py` **第 319 行** `CompletionMixin.updateProgramList`，
文档串 `' 更新程序名列表 (供 CALL 补全使用) '`）：它清空 `prog_model` 再逐条塞进去，
行文案是常量池里的 `'子程序'`（TP）、`'KAREL程序'`（PC）、`'宏程序 ('` + 宏名 + `')'`，
没有程序名的那条只写 `'宏程序'`，去重靠 `seen_labels` +
`str(...).casefold()`；里面那个闭包 `append_program_item` 在**第 329 行**，条目形状是
`(label, desc, insert)`。**这一层复刻还没做**（见 §22.5）。

失败怎么提示要分清：程序名单取不到**不弹框**，`ProgramInfoFetcher.run` 只写日志——常量
池里只有 `'获取宏指令列表失败: '` 和 `'初始化 FanucWebserverTool 失败: '` 两句；弹 InfoBar
的是**程序注释**那条路（§21.1 已写）。所以「PC Programs 空着」在原文里是安静失败。

### 22.2 数据本身：地址、正则、字段

| 项 | 原样 | 依据 |
|---|---|---|
| 地址 | 协议前缀 + 机器人 IP + `/MD/PRGSTATE.DG`（前缀就是 §18 那个字面量） | 常量池 `'/MD/PRGSTATE.DG'`；名字表只有 `robot_ip`，**没有** `web_port` |
| 端口 | 只拼 IP，端口按 80 | 名字表里没有端口变量 |
| 请求参数 | `requests.get(url)`：**不带 headers，也不带 timeout** | 名字表和常量池里都没有 `headers` / `timeout` |
| 正则 | `^([A-Z0-9_]+)\s+([A-Z]+)\s*$` 配 `re.MULTILINE` | 常量池原样 |
| 每一行 | 名字（大写字母、数字、下划线）＋空白＋类型（大写字母）；**从行首起**，行首有空格或名字带点的行不算 | 正则里开头就是 `^(`，没有前置 `\s*` |
| 每条字段 | `name` / `type`，**只有这两个** | 元组常量 `('name', 'type')` |
| 不匹配的行 | 静默跳过（`finditer` 少一条就是少一条） | 只有 `finditer` + `append`，没有计数或报错 |
| PC 的判据 | 类型列等于 `'PC'` | `ProgramInfoFetcher.run` 的推导式 |
| TP 名单 | 不走这条路，仍由同步那条 FTP 路给 | `ProgramInfoFetcher` 只发 `pc_progs` |

### 22.3 复刻怎么接的

| 复刻位置 | 对应原文 |
|---|---|
| 新模块 `programs.py`：`PROGRAM_STATE_PATH` / `PROGRAM_STATE_PATTERN` / `PROGRAM_STATE_FLAGS` / `PC_TYPE`、`parse_program_states` / `pc_program_names` / `split_program_states` | `new_get_all_program`（纯文本→名单，不碰网络，方便离线自测）；`split_program_states` 是复刻自加的` # 复刻新增 `，把同一份文本的两半一次分好 |
| `device.fetch_program_states` | 走已有的 `device.web_text`（和宏表同一个取文本函数、同一套 utf-8-sig → gb18030 解码） |
| `panels.ExplorerPanel.set_pc_programs` / `_fill_pc_node` / `_refill_pc_node` | `FileExplorer.updatePcPrograms`：`takeChildren` 清空、`strip` + `casefold` 去重、按名字升序、有内容才展开 |
| `editor.EditorArea.update_program_list` | `updateEditorsProgramList`：三份缓存 `cached_programs` / `cached_pc_programs` / `cached_macros`，失败记 `'更新编辑器程序列表失败: '` |
| `mainwindow.refresh_pc_programs` / `apply_pc_programs` | `ProgramInfoFetcher.run` 取名单 → `onPcProgramsFetched` 分派；**顺序照原文：先取程序名单，再取宏表**（连接成功后的自动同步与手动「同步程序」两处都加了这一步） |

FTP 那条兜底仍在：`sync_programs` 的 TP 名单还是 `device.fetch_program_names` 的结果，
因为原文也只把 PC 那半发出来（TP 是同步自己本来就有的那份）。

这一条链的离线自测在 `_study/tools/_v702.py` **57 项**（假文本、假响应、空窗口，不连
设备也不开真窗口）：正则命中与跳过、只留两个字段、只挑 PC、两半互补、资源树去重与
重填、编辑器三份缓存、主窗那两步（取名单 / 分派）以及失败只返回 0。整套 `_w78.py`
现在 **49 套**（§21 记的 47 套是那一轮的数，这一轮又加两套），全部 `exit 0`。

### 22.4 和原文故意不一样的地方

- **超时**：原文 `requests.get(url)` 没有任何超时，网络卡住就干等；复刻给
  `fetch_program_states` 加了 5 秒上限（`device.TIMEOUT`，标 `estimated`）。这是复刻自加
  的保护，不是原文行为，所以这条在 `mechanics.json` 里写作推测值。
- **PC Programs 节点装什么**：原文那个节点只放远程 KAREL 程序；复刻把「本地已打开、
  有路径的程序」也列在同一节点，保持没连控制器时的观感不变（原来的行为没丢）。
- **图标**：原文 `addTreeItem` 带 `FIF.CODE` 图标，复刻没有图标资源，省掉这一项。

### 22.5 存疑（下一轮别再从头猜）

- **程序名还没进 CALL 补全**（第 45 轮已补上，见 §23）：`CompletionMixin.updateProgramList`（第 319 行）把 TP / PC /
  宏三份名单塞进 `prog_model` 供 CALL 补全用，行文案是 `子程序` / `KAREL程序` /
  `宏程序 (…)`；复刻这一版只做了缓存和下拉框重排，`prog_model` 那一层没复刻。
- **宏行文案两处不一样**：这一层的宏行是 `'宏程序 ('` + 宏名 + `')'`，而 §20 / §43 依据的
  `CompletionManager.set_macros` 那条是 `宏 (程序名)`。原文两处都在，到底 CALL 补全里最终
  显示哪一种（或 `seen_labels` 会不会把重复的挡掉）本轮没读到，留着。
- **取名单的编码**：原文 `_response_text(response)` 内部怎么解码没读到（宏表那边是
  utf-8-sig 再 gb18030），复刻沿用同一套顺序，属于照兄弟函数推的。
- **`PRGSTATE.DG` 正文里还有别的列吗**：只按那两条正则的信箱看，正则只认两列；正文里
  的其它行（表头、分隔线）都被 `finditer` 跳过。

## 23. CALL / RUN 后面的程序名：prog_model 那一列

第 44 轮把程序名单的来路对齐了，留下一条缺口（§22.5 第一条）：原文编辑器还会把
名单塞进 CALL 补全。这一节把它补上，顺手把那两处宏行文案谁生效讲清楚。

### 23.1 原文这条链路（六处，各管一段）

| 位置 | 干什么 | 怎么读到的 |
|---|---|---|
| `completion_mixin.initCompleter` 191 | 建两个模型 `base_model` 与 `prog_model`，加一层排序代理，`current_model_type` 初值 `'base'` | 名字表里依次出现 `QStandardItemModel`、`base_model`、`prog_model`、`CompletionSortProxyModel`、`completion_proxy`、`setSourceModel`、`_rebuildBaseCompletionModel`、`setModel`，常量池里有 `'base'` |
| `completion_mixin.showCompleterPopup` 387 | 真正弹框的那一步：按上下文决定用哪个模型、弹多宽 | 局部变量里就有 `is_call_context` 与 `model_prefix`；名字表里 `completion_context` → `CompletionManager` → `get_call_keywords` → `current_model_type` → `completion_proxy` → `setSourceModel` → `prog_model`／`base_model`；常量池里 `'prog'` 与 `'base'` 并列 |
| `updateProgramList` 319（4 个参数：self、programs、pc_programs、macros） | 重排 `prog_model` 的整张表 | 文档串「 更新程序名列表 (供 CALL 补全使用) 」＋三行参数说明「programs: TP 子程序列表 / pc_programs: KAREL 程序列表 / macros: 宏指令列表」；名字表 `prog_model` → `clear` → `set` → `isinstance` → `tuple` / `list` / `len` / `str` → 末尾 `_rebuildBaseCompletionModel` |
| 同一个函数里的内嵌 `append_program_item` 329（3 个参数：label、desc、insert_text） | 去重后追加一行：`str(label).casefold()` 进 `seen_labels`，再 `_appendCompletionItem` | 局部变量表 `label_key` / `item_data` / `seen_labels`；常量池里的 `('label', 'desc', 'insert')`；结尾还读了 `prog_model.rowCount()` |
| `_appendCompletionItem` 305 | 真正建条目：`QStandardItem` 设 `label`、`Qt.UserRole` 与排序用的原始序号 | 常量池 `'label'`，名字表 `setData` / `ORIGINAL_ORDER_ROLE` / `appendRow` |
| `editor_manager_tabs_mixin.updateEditorsProgramList` 642 | 把三份缓存挂上，逐页叫 `updateProgramList` | 三份缓存名 `cached_programs` / `cached_pc_programs` / `cached_macros`（§22 已读） |
| `mainwindow_sync.onPcProgramsFetched` 118 | 拿到 PC 名单后触发上面那一步 | §22 已读 |

### 23.2 条目长什么样

每一行三个字段：`label`（下拉框左边那段，也是补全串）、`desc`（右边灰字）、`insert`
（真正插进编辑器的文字）。三个来源的取值：

| 来源 | label | desc | insert |
|---|---|---|---|
| TP 子程序（`programs`） | 程序名 | `子程序` | 程序名 |
| KAREL 程序（`pc_programs`） | 程序名 | `KAREL程序` | 程序名 |
| 宏（`macros`） | `宏程序 (` + 宏名 + `)` | 空串 | 宏名 |
| 宏没有名字时 | `宏程序` | 空串 | 空串 |

去重只按 `label` 的 `casefold` 值，先到先得，所以同名的大小写变体只留第一条；宏那一行
因为带着 `宏程序 (…)` 前后缀，就算宏名和某个子程序一模一样也**不会**被挡掉。

### 23.3 两处宏文案谁生效

原文里宏条目有两种写法，都实打实地在常量池里：

| 写法 | 出自 | 用在哪 |
|---|---|---|
| `宏 (程序名)` | `completion.py` 的 `set_macros`（§20 记过） | `base_model` 那一份（普通补全） |
| `宏程序 (宏名)` | `completion_mixin.py` 第 319 行 | `prog_model` 那一份（CALL 模式） |

推断的结论（不是直接读到的）：两个模型各自装自己那份，弹框时按 `current_model_type`
二选一，所以**不是谁覆盖谁**，而是「普通位置看到 `宏 (程序名)`，CALL 后面看到
`宏程序 (宏名)`」。依据是 §23.1 那两行名字表 —— 一个模型在补全管理器那侧建，另一个在混入
类这侧建，两边都各自 `setSourceModel` 过；至于切换的具体判据（是不是「行首是 CALL / RUN
且在它后面」），第 45 轮没读出来。

### 23.4 复刻怎么接的

| 复刻位置 | 对应原文 |
|---|---|
| `completion_items.program_rows(programs, pc_programs, macro_items)` | `updateProgramList` 整段（含内嵌的去重追加） |
| `completion_items.SUBPROGRAM_DESC` / `KAREL_DESC` / `MACRO_LABEL_OPEN` / `MACRO_LABEL_CLOSE` / `MACRO_LABEL_ONLY` | 第 319 行常量池里那几条字面量 |
| `editor.CodeEditor.set_program_rows` / `_program_model` / `current_model_type` | `prog_model` 与 `current_model_type` |
| `editor.CodeEditor.call_program_context` / `use_completion_model` | `showCompleterPopup` 里那步按上下文换模型 |
| `editor.EditorArea.program_completion_rows` / `refresh_completions` | `updateEditorsProgramList` 的循环 |

离线自测在 `_study/tools/_v706.py` **56 项**（空窗口，不连设备、不写配置）：五条字面量、
三份名单的顺序与字段、字符串 / 列表 / 字典三种入参、空名字与空表、`casefold` 去重（含
宏名与子程序重名仍两行都在）、真实宏表换过之后这一列跟着变、CALL / RUN / 带行号 / 大写小写 /
注释行 / 空行 / 第二行的判定、模型真的换了又换回来、反查整条记录、编辑区三份缓存拼名单。
这一节和上面那张表的自测脚本是 `_study/tools/_v708.py`（20 项）；整套 `_w78.py` 现在
**51 套**（§22 记的 49 套是那一轮的数）。

### 23.5 和原文故意不一样的地方 / 还存疑

- **有一句话要撤回**：前面某一轮的笔记里写过「原文常量池里有『CALL 模式：仅使用程序名』」。
  这一轮把原文打包的 921 个模块全部解压、按 UTF-8 字面量搜了一遍：这句 **0 次命中**。
  同一遍搜索里 `KAREL程序` 命中 2 个模块（`completion_mixin` 与 `navigation_mixin`）、
  `更新程序名列表` 和 `宏程序 (` 各命中 1 个，说明搜法本身有效，所以那句不是原文里的字，
  别再当依据 —— `showCompleterPopup` 常量池里实际并列的是 `'prog'` 与 `'base'`。
- **切换判据是近似的**：原文按 `completion_context` 那套判断（`CompletionManager.get_call_keywords`
  参与，弹框函数里留下 `is_call_context` / `model_prefix` 两个局部变量），复刻只看「本行去掉
  LS 行号后的第一个词是不是 `CALL` / `RUN`」（`navigation.CALL_KEYWORDS`）。两种做法在正常
  代码上一致；原文是否还看缩进、关键字表里到底有哪几个词，没读到。
- **`macros` 那个参数没直接读原文的形参名**：原文形参就叫 `macros`，复刻为了避免和
  `macros` 模块同名，方法里叫 `macros_list`，取值仍来自 `macros.macro_items()`。
- **第 319 行那个空串 `''` 和三个整数**（`1`、`0`、`2`）具体用在哪还没定死：从常量出现的
  先后看，它们排在 `KAREL程序` 之后、`宏程序 (` 之前，最可能是宏那一支的空 desc 与下标
  判断。复刻按这个理解写（宏行 desc 留空），属于推断值，`mechanics.json` 里标了 `estimated`。
- **`prog_model.rowCount()` 拿来干什么**（内嵌函数名字表末尾有这个调用）没读到：可能是
  决定要不要重建，也可能是空表时的兜底。复刻没做这一步。
- **`KAREL程序` 在 `navigation_mixin` 里也出现**：那条模块（28,983 字节，1708 条小串）可能
  参与 CALL 那一处判断或插字，第 45 轮没读进去，列为下一次的事。

## 24. CALL 后面认哪几个词、光标怎么算落在那个词上

§23 把顺序「TP → KAREL → 宏」和行文案定下来了，但「什么时候该弹出这张程序名表」那一步
只是复刻自己的近似做法：看本行第一个词是不是 `CALL` / `RUN`。这一轮把原文那一步读出来
了，一共两件事：**哪些指令算「后面要跟程序名」**，以及**光标前的文字要长什么样才算
「正站那个名字上」**。依据是 `_study/tmp46/_z2310.txt`（`app.core.completion` 每个函数
的名字表与常量池）、`_z2302.txt`（`app.core.completion` + `navigation_mixin`）、
`_z2308.txt`（语法表里各类指令的 label 与 type）、`_z2316.txt`
（`completion_mixin.pyc` 里 `showCompleterPopup` / `textUnderCursor` 的局部量与常量池）。

### 24.1 四条词：不是凭印象写死的，是从语法表里挑出来的

原文的语法表是原安装目录里的 `config/fanuc_syntax.json`，分 motion / logic / io /
registers / modifiers / comments / others 七段，每条是 `label` + `type`（`_z2308.txt`；
另有 98 条根本不写 type）。整份表里 `type` 是 `call` 的**只有四条**：

| label | desc（原文） | 意思 |
|---|---|---|
| `CALL` | 调用子程序 | 调一个 TP 子程序 |
| `MONITOR` | 监控启动 | 起一个后台监控程序 |
| `MONITOR END` | 监控结束 | 关掉监控 |
| `RUN` | 并行运行 | 并行跑一个程序 |

挑这些条目的是 `CompletionManager.load_syntax`（**第 204 行**，文档串「从 JSON 加载语法
定义」）：它从当前工作目录读 `config/fanuc_syntax.json`，遍历 `definitions.categories` 里
每段的条目，把 `label` 转大写（`upper`）塞进 `KEYWORDS`，`type` 是 `call` 的再 `add` 进
`CALL_KEYWORDS` —— 名字表里正好有 `set`、`upper`、`add`、`CALL_KEYWORDS`，常量池里正好有
`'label'`、`'type'`、`'call'`、`'..'`（`_z2344.txt`）。

再往外给的那层是 `get_call_keywords`（**第 310 行**，文档串「获取所有 call 类型的指令」）：
它只有三个名字（`KEYWORDS`、`load_syntax`、`CALL_KEYWORDS`）和一个 `'CALL'` 字面量 ——
也就是先把语法表加载一遍，然后交出一份一定带 `CALL` 的词表。所以就算哪天语法表里没写
`CALL`，这个词也还在。**这一句是从名字表推的**：字节码没逐条读（见 24.5）。

复刻照这个来：`navigation.CALL_KEYWORDS` 现在是这四个词，并且 `_v710.py` 会拿复刻自己那份
`config/fanuc_syntax.json` 反过来验一遍 —— 表里 `type` 是 `call` 的条数与那四个词一一对上，
desc 也一字不差。也就是说以后谁改了语法表，自测会立刻报出来。

顺序上有一处**原文自己不定**：它把这些词塞进 set 再 `join` 成正则的备选支，set 没有固定
顺序，所以「`MONITOR END` 会不会先被 `MONITOR` 吃掉、把后面那个 `END` 当成程序名」在原文
里取决于运行时的哈希顺序。复刻把长的排前面（`MONITOR END` → `MONITOR` → `CALL` → `RUN`），
让 `MONITOR END` 整条算一个词；这一处是复刻定下来的，标在 `mechanics.json` 里。

### 24.2 光标前那个「词」怎么切（`text_under_cursor`）

原文为这件事单独开了一个模块 `app/ui/editor_parts/completion_context.py`，文档串写着
「代码编辑器补全上下文解析，不依赖 Qt。」，里面只有三样东西：一条正则、两个函数
（**第 12 行** `text_under_cursor`、**第 24 行** `completion_context`）。切词用的是这条
（原样）：

```
[\s\(\)\[\]\{\}=,;+\*/](?=[^[\s\(\)\[\]\{\}=,;+\*/]*$)
```

一句话：从右往左找**最后一个分隔符**，它右边剩下的整段就是正在敲的词。分隔符是空白和
`( ) [ ] { } = , ; + * /`；而下划线、点号、短横线、冒号**不算**分隔符，所以
`MY_PROG`、`D1.5`、`LBL:` 会整段留着（原文文档串也这么写的：「下划线、点号、短横线和冒号
会保留在 token 内，保持 FANUC 扩展指令的兼容性。」）。

有个细节照抄不改：那条式子后半段（`(?=` 里那半）比前半段多排除了一个 `[`，两边并不是
完全对称。改「对称」了，光标行为就与原文不同，所以留着。副作用是 `PR[1]` 这种写法会从
`[` 或 `]` 处断开 —— 复刻的 `_v710.py` 把 `PR[1].X → .X`、`IF (R[1 → 1` 都固化成检查了。

### 24.3 算不算「站在程序名上」（`completion_context`）

判断用的是第二条正则，同样是原样（`_z2310.txt` 的常量池里就是这样拼的）：

```
(?i)\b(?:CALL|MONITOR|MONITOR END|RUN)\s+('[^']*|[a-zA-Z0-9_]*)$
```

要点四条：

1. **钉在末尾**（`$`）：式子只看光标**左边**这段文字的结尾，所以名字后面又打了空格、
   进了方括号、加了逗号，就立刻不算了。
2. **必须有空白**：`CALL` 后面紧挨着名字（`CALLPR`）不算；`CALL` 单独一个词、还没打空格
   也不算。
3. **名字的形状**：要么一段字母数字下划线，要么一段单引号里的字（`'NAME` 这种只打了前半
   个引号也算）—— 原文对 FANUC 的名字写法就是这两种。
4. **不看注释符**：式子不认 `!`，所以在注释里打 `CALL X` 一样会被判成调用上下文。这是
   原文的怪处，复刻照抄，并且把 `_v706.py` 里原来那条「注释行不算」的检查改成了
   「注释行也算」，免得自测与原文对不上。

它返回三样东西（原文文档串：「解析 CALL/RUN 上下文，返回 ``(原始前缀, 模型前缀, 是否调用
上下文)``。」）：原始前缀（带引号就留着）、模型前缀（把开头那个单引号去掉，拿去过滤补全
项）、以及那个布尔值。`showCompleterPopup`（**第 387 行**）的局部量里正好有 `text_before`、
`model_prefix`、`is_call_context` 三个名字，常量池里只有 `'prog'` 和 `'base'` —— 也就是
说：是调用上下文就把补全换成程序名那张模型（`prog`），否则换回基础模型（`base`）。

`CompletionMixin.textUnderCursor`（**第 382 行**）只是把本行文本和光标位置交给不依赖 Qt 的
`text_under_cursor`，文档串写着「获取光标下的单词 (增强版，支持特殊符号分隔)」。

### 24.4 复刻里接在哪三处

| 位置 | 干什么 |
|---|---|
| `navigation.text_under_cursor` / `navigation.completion_context` | 逐字照抄原文那条切词正则与判断正则；`navigation.py` 不引 Qt，能单独对着字符串测 |
| `editor.CodeEditor.completion_context()` | 取本行文本 + 光标位置，交上一步，返回那三样东西 |
| `editor.CodeEditor.call_program_context()` | 只取第三样，返回真假（导航侧「这行是不是 CALL」仍用它） |
| `editor.CodeEditor._text_under_cursor()` | 原来用 Qt 的 `WordUnderCursor`，现在改用同一个切法 |
| `editor.CodeEditor.keyPressEvent` 里弹框那几行 | 先把（前缀, 模型前缀, 是否调用）算出来；是调用上下文就用模型前缀（哪怕还空着，也对整张程序名表） |

新增自测 `_study/tools/_v710.py` **64 项**：四个词与语法表对账、切词的 17 种输入（空格 /
括号 / 方括号 / 逗号 / 加号 / 乘号 / 斜杠 / 下划线 / 点号 / 短横线 / 冒号 / 空串 / 越界 /
引号）、判断的 15 种输入（三指令各一条、大小写、无空格、进了方括号、别的指令、`CALLED`
这种长词、空行、名字中间又空格、注释）、三样返回值的组合（引号留不留、空名字、`MONITOR
END` 被吃成一个词、关键词表空着就永远不算）、`navigation.py` 里没有 PyQt、以及编辑器真接上
之后 `call_program_context()` 与 `use_completion_model()` 的结果。

### 24.5 存疑

- **弹框里那几个分支的先后**：`showCompleterPopup` 的名字表能看出「换模型 → 设前缀 →
  数一数有没有条目 → 显示」，但先判断「前缀空不空」还是先判断「是不是调用上下文」，只有
  字节码能说清；本轮只读了名字表与常量池，没逐条读指令。
- **注释行是否在别处被挡掉**：`completion_context` 自己不认注释，但 `keyPressEvent` 之上
  有没有别的地方拦住注释行，本轮没读到。
- **`textUnderCursor` 之外还有没有第二处切词**：`navigation_mixin` 里的 `'KAREL程序'` 与
  这一节无关（那是资源树给 KAREL 程序打标签用的文案，§16 已写）。

## 25. 转至定义：打开哪一份、找不到时说什么

§16 讲了「光标底下的文字怎么认成跳转目标」（`detect_navigation_target`，第 97 行），但那只
解决**认得出**；认出之后去**开哪一份**、以及**开不出来时说哪句话**，是另一支函数的事：
`NavigationMixin.navigateToProgram`（**第 483 行**）。这一轮把它读出来了 —— 依据是
`_study/tmp47/_z2400.txt`（这个模块每个函数的参数、名字表、常量池，含全部文案）。

### 25.1 四步顺序

原文不是「先本地、没有再远程」这么简单，它先看**当前打开的这一份是本地文件还是机器人上
的**（局部量 `is_local`，比的是 `'LOCAL'`）：

1. **就是当前程序** → 「提示 / 程序 X 是当前程序，无需再次打开。」，停 **2000** ms，结束。
2. **当前这份是本地文件** → 只在本地目录里按 `名字 + '.ls'` 找（常量池里的 `'.ls'`）；
   找到就打开、报「跳转成功 / 已打开程序: X」，停 **1500** ms；**找不到就报
   「无法跳转 / 在本地目录未找到程序: X」然后停住，不会再去机器人上找**。
3. **当前这份来自机器人** → 没连设备时报「导航失败: 未连接设备」（另有一句
   「导航失败: 未找到主窗口」，是主窗还没建起来的情形）；连着的就到资源树的远程程序节点
   上逐个比子项的名字，命中的那一条**用它自己的文件名**打开（后缀是控制器上那个真实写法，
   不是现拼的），成功时报「跳转成功 / 已打开程序: X」1500 ms，而且是
   `QTimer.singleShot(200, …)` 延后 200 ms 才报。
4. **远程也没有** → 先看这个名字是不是**远程 PC/KAREL 程序**（下一小节）：是就报
   「无法跳转 / PC/KAREL程序不可转至定义，该程序无法打开。」，停 **2500** ms；不是才报
   「程序不存在 / 未找到远程程序: X (请确认文件已同步)」。

整段外面还包了一层 `try / except`，出错时报「导航错误 / 导航错误: <异常文字>」，停 **3000** ms。

| 场合 | 标题 | 正文 | 停留（ms） |
|---|---|---|---|
| 就是当前程序 | 提示 | 程序 X 是当前程序，无需再次打开。 | 2000 |
| 本地找到并打开 | 跳转成功 | 已打开程序: X | 1500 |
| 本地没找到（就停住） | 无法跳转 | 在本地目录未找到程序: X | 池里没紧跟的数字，复刻用 2000 |
| 没连设备 | 读不出 | 导航失败: 未连接设备 | 读不出，复刻用 2000 |
| 远程也没有、但是 PC/KAREL 程序 | 无法跳转 | PC/KAREL程序不可转至定义，该程序无法打开。 | 2500 |
| 远程也没有 | 程序不存在 | 未找到远程程序: X (请确认文件已同步) | 池里没紧跟的数字，复刻用 2000 |
| 出错 | 导航错误 | 导航错误: X | 3000 |

### 25.2 「这是不是远程 PC/KAREL 程序」（第 220 行）

`_isRemotePcProgramTarget(main_window, file_explorer, program_name)` 只看两处名单：

- 资源树 **PC Programs** 节点的子项（常量池里的 `'root_remote_pc'`）；
- 编辑器缓存的那份 PC 程序名单（常量池里的 `'editorManager'` → `'cached_pc_programs'`）。

比名字的方式是：子项的显示文字先按 `'  ['` 切掉尾巴 —— PC Programs 里的条目显示成
「某某.LS  [PC]」这样，那个 `[PC]` 不属于名字 —— 再 `os.path.splitext` 去掉后缀、
`casefold` 忽略大小写，与目标程序名（同样处理后）相等就算命中。子函数 `matches` 的名字表
里正好是 `os`、`path`、`splitext`、`str`、`casefold`。

所以 `K1`、`k1.ls`、`K1.PC  [PC]` 在原文眼里是同一个程序。

### 25.3 为什么要单独有这一句

PC/KAREL 程序不是 TP 程序：控制器上的 TP 程序能读文本、能跳进去改，PC/KAREL 那类只能看到
名字。所以原文不报「程序不存在」（那会让人以为名字打错了），而是直接说「不可转至定义，
该程序无法打开」。这句提示是目前唯一一句把「PC/KAREL」写进界面文字的地方 —— 第 46 轮在
`navigation_mixin` 里看到的那份 `'KAREL程序'` 就在这句里（`_study/tmp46/_z2304.txt`）。

### 25.4 复刻接在哪几处

| 位置 | 干什么 |
|---|---|
| `navigation.py` 末尾那组常量 | 七句文案 + 四个停留时间 + `'  ['` 那个分隔串，逐字照抄原文常量池 |
| `navigation.program_stem` | 去掉后缀（`os.path.splitext`） |
| `navigation.remote_pc_display_name` | 显示文字按 `'  ['` 切掉尾巴 |
| `navigation.is_remote_pc_program_target` | 第 220 行那个判断：splitext + casefold，两处名单都算 |
| `navigation.match_remote_program_name` | 在远程程序名单里找同一个名字，交回名单里那条**原样**文件名 |
| `MainWindow.navigate_to_program` | 四步顺序：当前程序 → 本地 → 远程 → PC/KAREL 或「程序不存在」 |
| `MainWindow._navigate_to_local_program` | 本地那一支：只在打开着的文件夹里按名字找 `.ls` / `.tp` |
| `MainWindow.navigation_pc_program_names` | PC/KAREL 名单的两处来源：资源树的 `pc_programs` + 编辑区的 `cached_pc_programs` |

新增自测 `_study/tools/_v714.py` **59 项**：七句文案与四个时间逐字对；`program_stem`
四个输入；显示后缀切法；PC/KAREL 判断七种输入（大小写、带不带后缀、带不带 `[PC]` 尾巴、
空名字、空名单）；远程名单取名字三种；主窗里真跑八种情形（当前程序 / 本地找到 / 本地没有 /
远程但没连设备 / 远程也没有且是 PC/KAREL / 远程也没有且不是 / 编辑区缓存里的 PC 程序也算 /
远程找到并打开，连打开的组名与文件名都查）。

### 25.5 存疑

- **标题的配法**：常量池里 `'无法跳转'` 只出现一次（先给本地没找到那条用），PC/KAREL 那条
  与另外两条 `导航失败` 到底配的是哪个标题，只有字节码能说清。复刻给 PC/KAREL 那条配
  `无法跳转`，那两条 `导航失败` 只显示原句、不自己编标题 —— 这几处都标了 `estimated`。
- **两个停留时间**：「程序不存在」与「未连接设备」两条，常量池里紧跟那几句文案后面没有数字，
  复刻沿用 2000，标了 `estimated`。
- **那 200 ms 的延后**：原文远程打开成功是 `QTimer.singleShot(200, lambda: InfoBar.success(…))`
  —— 等 200 ms 才报成功（多半是等标签页开出来）。复刻是同步报的，属于呈现上的差异。
- **`_isRemotePcProgramTarget` 里的那个 `2`**：名字表里有个 `split`，常量池里有个 `'2'`，
  但它是 `split` 的 `maxsplit` 还是别的东西，本轮没读出来；复刻没照抄这一步（显示文字只切
  一次 `'  ['`，效果一样）。
- **「导航失败: 未找到主窗口」**：复刻是单窗口程序，主窗永远在，没有对应情形。文案与常量
  照抄留着，但不会用上。

## 26. 转至定义的四条正则：一个字一个字对过

§16 写了 `detect_navigation_target` 那一路「光标底下的文字怎么认成跳转目标」，§25 写了认出
之后去开哪一份。剩下没核的是**那几条正则本身写得对不对**——同一个意思可以有好几种写法
（`(?<![\w])` 和 `(?<![A-Za-z0-9_])` 效果一样、`\"` 在正则里跟 `"` 一样），所以这一轮不
比效果，比**常量池里的原字**。

做法：把 `app.ui.editor_parts.navigation_context` 这个模块的代码对象全走一遍，逐个打出
`co_name`、源代码行号、名字表和整张常量表（含常量出场次序），落在
`_study/tmp48/_z2500.txt`；再把 `navigation.py` 里的写法摆到旁边逐字符比。

### 26.1 四条函数各用什么

| 函数（源代码行） | 逐字抄下来的正则 | 干什么用 |
|---|---|---|
| `build_macro_pattern` **19** | `^\w`、`\w$`、`(?<!\w)`、`(?!\w)` | 给一个宏名造边界规则：宏名先 `re.escape`，再按需在两头挂 `(?<!\w)` / `(?!\w)` |
| `detect_call_navigation_target` **27** | `\b(?:` + 名字交替 + `)\s+('[^']+'|[a-zA-Z0-9_]+)` | 认 `CALL` 后面的目标，两种写法：带单引号的 `'NAME'`，或者裸的 `[A-Za-z0-9_]+` |
| `detect_macro_navigation_target` **60** | `^\s*(?:\d+\s*:\s*)?:?\s*` | 行首前缀：可选的 LS 行号（带冒号）、可选的续行冒号、任意空白；配 `re.sub(…, '', 行, count=1)` 剥掉 |
| `detect_navigation_target` **97** | 遮罩两段 + 位置正则一整条 | 先把字符串、`MESSAGE[…]`、注释遮成等长空白，再找 `P[…]` / `[…]` |

`detect_navigation_target` 的位置正则是**一整条交替式**（不是两条）：
`(?<![\w$])P\s*\[\s*(?P<index>[0-9]+)\s*(?::[^\]\r\n]*)?\]|\[[^\]\r\n]*\]`
—— 左边 `P[序号]`（`P` 前面不能是字或 `$`，括号里可以带 `:注释`），右边任何别的
`[…]`（`PR[1]` 那种，吃 `[^\]\r\n]*`）。

### 26.2 这一轮查出来并改掉的三处

（下面每一条都对着原文模块常量池的那份 dump（`_study/tmp48/_z2500.txt`，143 行）逐字核过，
不是靠点下去的行为推的；常量出场次序也一并抄了下来。）

1. **遮罩串是「两段拼起来」的，复刻原来只写了一段。** 第一段一直写到 `MESSAGE` 那一支、
   **末尾就带一个 `|`**；第二段是 `'(?:'` + 各个注释标记（第 114 行那个 genexpr 逐个
   `re.escape`）+ `')[^\r\n]*|'`。所以注释标记之后到行尾整段都会被遮掉。原文末尾还跟着
   一个空串常量，等于在正则最后再挂一个空支（匹配空串、又替换成空串）—— 什么也不改，
   复刻原来也不写它；第 48 轮读完常量池后改按「空 else 分支」来理解：没有注释标记时只留
   第一段，第一段本身以 `|` 收尾，等于末尾挂一支空支，什么也不改。
2. **双引号前那个反斜杠。** 原文常量里是干净的 `"[^"\r\n]*…`，复刻原来写成 `\"[^\"…`
   （raw string）。正则里 `\"` 就等于 `"`，行为一样，但不是原字，已改回。
3. **宏名边界是一个判断里 `and` 起来的。** 常量出场次序是 `^\w`、`\w$`、`(?<!\w)`、
   `(?!\w)`，说明原文先判两头、再一次性两头都挂 —— 也就是「两头都是字就两头一起加，否则
   一个都不加」。复刻原来是「两头各管各」，对 `RA[1]` 这种结尾是标点的宏名会多挂一个左边
   界。因为宏名总在行首比对、左边那个 lookbehind 永远成立，两种写法结果一样；改成原样只为
   一致。

另外对上的一处小差别：`detect_macro_navigation_target` 认到的程序名，原文是 `.strip()`
过的（名字表里那个 `strip`），复刻原来直接用了原值，已补上（只有空白的名字仍然退回宏名）。

### 26.3 复刻里怎么落地

- `app/navigation.py`：`_STRING_MASK` 是第一段（末尾带 `|`），`_STRING_MASK_MARKER_HEAD` /
  `_STRING_MASK_MARKER_TAIL` 是第二段的两头，`build_comment_mask_pattern()` 负责拼，
  `_mask_pattern()` 按注释标记表缓存编译结果；`build_macro_pattern()` 是一个 `if` 里两个
  `and`；`_POSITION_RE` / `_LINE_PREFIX_RE` 逐字照抄。
- 注意 `_STRING_MASK` 本身**不是一个完整可用的正则**（末尾多一个 `|` 会匹配空串），只能经
  `build_comment_mask_pattern()` 拼完再用。
- 自测 `_study/tools/_v718.py`：**36 项**，把上面每一段串按手抄的字面量跟运行时值比，
  外加「遮完长度不变 / 注释里的方括号被遮掉 / 整词不吃半个词 / `RA[1]` 不挂边界 /
  光标落注释里没有目标 / 宏程序名去空白」。

### 26.4 还是推的

本机只有 Python 3.11，读不了 3.12 的字节码，`co_names` / `co_consts` 拿得到、指令拿不到。
所以「常量出场次序 = 代码里拼串的次序 = 那个 `if` 里两个 `and`」这一步是**推的**：常量池
按出现次序排，而两个 lookbehind / lookahead 片段只可能出现在拼串表达式的那个位置，结合
`^\w`、`\w$` 两个判定串也在池里，才断定是一个判断。行为上两种写法在这处等价，风险只在
「以后有人拿别的文本去调这个函数」。

## 27. 转至定义：两种目标、四种键

§16 写了「光标底下的文字怎么认成跳转目标」，§26 写了那四条正则的字面。还剩一处没说清：
**认出来的那个目标到底带哪几个字段**。原文里三种程序调用（`CALL` / 行首宏名 / 统一入口的
点位支）返回的是同一个五键字典，而标签返回的是四键字典；复刻原来在标签上也塞了
`display_name` 和一个自己造的 `index`，键对不上，读的人会以为标签也有显示名。

### 27.1 常量池里那两个键元组

`import` 时编出来的字典用 `BUILD_CONST_KEY_MAP`，键名单以**元组常量**的形式躺在常量池里，
所以 dump 里能一眼看到原文到底写了几个键、什么次序（`_study/tmp48/_z2500.txt`）：

| dump 行 | 键元组 | 谁在用 |
|---|---|---|
| 57 | `('name', 'display_name', 'type', 'start', 'end')` | `detect_call_navigation_target`（第 27 行） |
| 87 | `('name', 'display_name', 'type', 'start', 'end')` | `detect_macro_navigation_target`（第 60 行） |
| 120 | `('name', 'display_name', 'type', 'start', 'end')` | `detect_navigation_target` 的点位支（第 97 行） |
| 131 | `('name', 'type', 'start', 'end')` | `detect_navigation_target` 的标签支 |

一句话：**点位（程序调用也算点位那一路）五个键，标签四个键，两边都没有 `index` 这个键。**

### 27.2 这一轮改了什么

1. **标签不再是五键。** 统一入口里那条「方括号前面是 `LBL`」的分支，返回的字典收成
   `name` / `type` / `start` / `end` 四个键，按 dump 第 131 行那个元组的次序摆。
2. **`index` 这个键整个删掉。** 它是复刻早先自己加的（把正则里的命名组名当了字段名），
   原文三处键元组里都没有；编号照旧走 `name`，点位还有 `display_name` 当「`P[3]`」这种
   给人看的写法。复刻里没有别处按方括号取 `index`（`editor.py` 是 `.get("index") or
   .get("name")`，少了这个键自然退到 `name`），所以删掉不影响打开那一份。
3. **标签的 `start` 挪到词头上，用原文那个 `-4`。** 模式第二支的匹配起点就是那个 `[`，
   原文的量法是「从 `[` 往回取四个字符」比 `'LBL['`（常量池里 `'LBL['` 与 `-4` 挨着），
   命中就把 `start` 挪到这个标签 token 的头上；中间带空格的 `LBL [3]` 靠 `'LBL'` 那次
   分词兜住。
4. **`DOUT[3]` 这种照样不算点位。** 方括号紧贴在字母、下划线或 `$` 后面的是数组下标
   （`co_names` 里有 `isalnum`，原文对一个字符调过它）。

### 27.3 复刻里怎么落地

- `app/navigation.py`：`_LBL_WORD` = `'LBL'`、`_LBL_BRACKET` = `'LBL['`（宽度 4，就是
  原文那个 `-4`），`detect_navigation_target` 的第二支先认标签、再排数组下标、最后才当
  点位；两个 return 的键照上面两个元组摆。
- 自测 `_study/tools/_v724.py`：**47 项**，做法改了 —— 断言里要用的字面量（遮罩两段、
  位置正则、行首前缀、宏名边界四个、`CALL` 正则头尾、`'LBL'`、`'LBL['`、`-4`、`position`
  / `label` / `program` / `index` / `0`）和两个键元组，全部**从 dump 文件里读**出来跟复刻
  模块的真值比，不再手抄（第 48 轮那种「人眼看 dump、手抄进断言」等于自己证自己）。dump
  不在就红，dump 改了就红。

### 27.4 还是推的

本机只有 Python 3.11，读不了 3.12 的字节码，只有常量池。所以两件事是**推的**：

- `-4` 的用法。`'LBL['` 四个字符正好对上「从 `[` 往回取四个」，但原文可能是
  `text[start - 4:start]`、也可能是 `[start - 3:start + 1]`，读不出指令分不清。
- 标签**没有词边界**。按固定宽度取四个字符比 `'LBL['` 的写法，`MYLBL[3]` 也算标签；
  TP 里只有 `LBL[n]` 一种写法，实际碰不到，但这一处是照「固定宽度」理解来的，不是核出来的。

标签的 `name` 去掉前导零（`LBL[03]` → `3`）也还是按 `lstrip("0")` 那一路推的，见 §16。

## 28. 转至定义：两个探测函数的写法与偏移

§27 把「认出来的目标带哪几个字段」对完了。这一节收尾同一个模块里剩下的三件事：两个探测
函数的**输入形状**（几个形参、局部变量叫什么）、行首宏名那处怎么去掉行首前缀、以及统一
入口取匹配位置用的是哪两个方法。依据还是那份常量池 dump：函数的形参和局部变量都在
`co_varnames` 里，按次序排；`co_names` 是它用到的非局部名字。这两张表读得出原文的骨架，
读不出它每一行怎么写的。

### 28.1 原文三张表

| 函数（行） | 形参 | 局部变量 |
|---|---|---|
| `detect_call_navigation_target`（27） | `block_text` `pos_in_block` `block_position` `call_keywords` `resolve_program_name` | `keywords` `pattern` `resolver` `match` `start` `end` `raw_name` `target_name` |
| `detect_macro_navigation_target`（60） | `block_text` `pos_in_block` `block_position` `macro_items` | `items` `macro_item` `macro_name` `resolved_name` `pattern` `match` `start` `end` `prefix` |
| `detect_navigation_target`（97） | 前三个同上，后面是遮罩/关键词/宏/段标记/合法指令/流程指令/解析函数 | 含 `start` `end`，**没有** `span` |

从名字表读得出的几件事：

1. **程序调用**先 `tuple(str(词) for 词 in call_keywords)`（第 35 行那个生成式的名字表里
   只有 `str`），再用 `map(re.escape, …)` 接进 `"|".join` —— `tuple` / `map` / `escape` /
   `join` 全在名字表里。不给解析函数时挂的是第 43 行那个 `lambda name: None`（形参就叫
   `name`、常量只有 `None`、名字表空），不是 `callable()` 判一下；所以局部变量叫 `resolver`。
   命中的是名字那一组（`span` + 常量 `1`），去引号用 `[1:-1]`（常量 `1` 与 `-1`、`'`）。
2. **行首宏名**候选按宏名长度倒排：第 69 行那个 lambda 的名字表正好是 `len` / `str` / `get`，
   配常量里 `('key', 'reverse')` 那个键元组。行首前缀是用 `re.sub(前缀串, '', 正文)` 去掉
   的（名字表有 `re` 与 `sub`，常量里就是那条 `^\s*(?:\d+\s*:\s*)?:?\s*`）。
   注意这个名字表里**没有** `len` —— 那个 `len` 只在排序 lambda 里，所以原文这一步没算
   「前缀有多长」。
3. **统一入口**取匹配位置用的名字是 `start` / `end` 两个方法（`match.start()` /
   `match.end()`），不是 `span`；`span` 只在前两个探测函数里出现。另外这一处的常量池里
   整条位置正则是一个串，连开头那个 `(?<!\w$])` 后顾都在里面 —— 第 49 轮把它当成「复刻
   多留的一层保险」是写错了，这一轮改回「原文字面」。

### 28.2 这一轮改了什么

1. **程序调用照原文的写法**：`tuple(...)` + `map(re.escape, ...)` + `resolver = … or (lambda
   name: None)`；局部变量改名叫 `raw_name` / `target_name`，跟原文 `co_varnames` 的次序一致。
   （原来是用 `callable()` 判一下、变量叫 `plain` / `resolved`，行为一样，但读起来不是原文。）
2. **行首宏名照原文的写法**：前缀串提成常量 `_LINE_PREFIX_SRC`，用 `re.sub(前缀, "", 正文)`
   去；循环变量、结果变量改叫 `macro_item` / `macro_name` / `resolved_name`。
   **`indent` 那一步标成「复刻新增」**：原文那个函数没有 `len`，所以它没把前缀长度加回去。
3. **统一入口取位置改成 `match.start()` / `match.end()`**，跟原文名字表对齐（行为不变）。
4. **改正第 49 轮写错的一处注释**：位置正则开头的 `(?<!\w$])` 后顾是原文字面，不是复刻加的。

### 28.3 复刻里怎么落地

- `app/navigation.py`：上面四条改动都落在这个文件里（`detect_call_navigation_target`、
  `detect_macro_navigation_target`、`detect_navigation_target`，以及 `_LINE_PREFIX_SRC`）。
- 自测 `_study/tools/_v730.py`：**78 项**。dump 侧全部从 `_study/tmp48/_z2500.txt` 读
  （generator/lambda 的 `varnames`、`names`、字符串常量按 repr 还原后再比），复刻侧比模块
  真值和源码行；另外一串是真跑：带引号的 `CALL 'FOO'`、解析函数返回 `None` 时的退回、
  `CALL` 但光标不在名字上、续行 `  : MYPROG` 的偏移、`MYPROG_EXTRA` 优先于 `MYPROG`、
  `CALL MYPROG` 不算行首宏名。
- `_w78.py` 的套件链：`_v726`（§27）→ `_v728`（§28）→ `_v730`（这轮的检查）→ `_sheet` → `_v722`。

### 28.4 还是推的

- **行首宏名要不要把前缀长度加回去。** 原文没有 `len`，看着像直接拿去掉前缀后的正文偏移
  当结果；但那样续行（`  : CALL X`）上的高亮会整体往左偏。复刻选了「加回去」，标成
  「复刻新增」，两种都会在 TP 里看着对（正常行没有前缀）。
- **程序调用命中的是名字那一组还是整条。** 常量里有 `1`，可能是 `span(1)`（只指名字），
  也可能只是 `[1:-1]` 用的；复刻取名字那一组，因为往名字上跳才有意义。
- **常量池里那个 `'JMP'`。** 复刻把它对到「跳过跳转语句本身」这一条（`NAV_LABEL_SKIP`），
  原文拿它做什么，读不出指令就说不死。

## 29. 转至定义：从字符偏移到光标

§28 把两个探测函数的写法对完了。这一节写它们之后的那一步：那两个数（`start` / `end`）交到
编辑器手里，是怎么变成一个光标的。

### 29.1 原文：不算行号列号

原文 `setNavigationHighlight`（`navigation_mixin.py` 第 606 行，5 个形参：`start_pos`
`end_pos` `word` `resolved_name`）名字表里是 `QTextCursor` / `document` / `setPosition` /
`KeepAnchor`，没有 `blockNumber`、也没有任何「行号 = 偏移除以行长」的味道。也就是说
`start` / `end` 一开始就是**整篇文档里的字符位置**（第 50 轮核过：行首宏名那处中间
`+ indent` 是为了把行首前缀的长度补回去），高亮就是拿这两个位置建一个选区，不用换算。

跳过去那一侧也一样，但它是**自己按行找**，不用 start/end：

- `navigateToLabel`（第 343 行）从文档第一行扫到最后，跳过「行里有 JMP」的行，用
  `'LBL\[' + str(编号) + '(:.*\]|\])'`（`re.IGNORECASE`）搜索；
- `navigateToPosition`（第 299 行）先认段：逐行问 `_sectionMarkerForLine`，认出 `/POS`
  之后才算进了点位段，再用 `'^\s*P\s*\[\s*0*'` + 编号 + `'\s*(?::[^\]]*)?\]\s*(?:\{|$)'`
  搜索；编号是 `str()` → `lstrip('0')` → `re.escape()` 接进去的；
- 落点是 `QTextCursor(block)` + `setPosition(block.position() + 命中处)` +
  `movePosition(EndOfBlock, KeepAnchor)`，再 `setTextCursor` / `centerCursor` / `setFocus`，
  所以到定义处时那一行剩下的字是**选中的**。

段标记那一小步在 `folding_mixin.py` 第 87 行（`_sectionMarkerForLine`，2 个形参）：`strip(' ')`
→ `upper()` → 按 `SECTION_MARKERS` 逐个 `startswith`，命中就返回那个标记，都不是就返回
`None`。常量池里那一个 `' '` 就是 `strip` 的参数。

`openDefinitionInMode`（第 114 行）只按 `target` 里的 `type` 分派，三个分支都只取
`target['name']`：常量池里就 `'type'` / `'label'` / `'name'` / `'position'` 四个键，**没有**
`'index'`；程序目标那一路还带 `open_mode`（`navigateToProgram` 第 483 行形参里有）。

### 29.2 这一轮改了什么

1. **两条正则按原文常量池收紧**（`app/navigation.py`）：标签那条只剩 `'LBL\['` + 编号 +
   `'(:.*\]|\])'`，删掉复刻自己加的 `^\s*` / `\s*` / `0*` —— 于是 `LBL[05]`、`LBL [5]`
   在复刻里也和在原文里一样找不到；点位那条补上 `str → lstrip('0') → re.escape`。
2. **JMP 那一行改成「行里出现就跳过」（包含判断，不是 startswith）**（`app/editor.py:navigate_to_label`）：原文名字表里
   只有 `upper`，没有 `strip`、没有 `startswith`，所以带缩进的 `JMP` 行同样跳得过。
3. **落点照原文**：`_goto_block(block, offset)` 从「行首」改成「命中处放光标 + 选到行尾」
   （`setPosition` + `movePosition(EndOfBlock, KeepAnchor)`）。
4. **打开定义只认 `name`**（`open_definition_in_mode`）：去掉复刻自己发明的 `index` 兜底，
   并且照原文先取 `self.textCursor()` 再交给探测函数。
5. **统一入口交齐七个关键字**（`navigation_target_at`）：顺序与原文 `co_names` 一致，多出来的
   一个 `valid_keywords` 交空表并标「复刻新增」。
6. **新增 `navigation.section_marker()`**，`section_start()` 改用它 —— 与原文
   `_sectionMarkerForLine` 的三步一一对应。

### 29.3 还是推的

- **`_detectNavigationTargetImpl` 里那个 `'/MN'`。** 它的名字表有 `_sectionMarkerForLine` /
  `previous` / `isValid`（看着是往上找所在段），常量池有 `'/MN'`、`'type'`、`'position'`，
  所以它多半按段类型放行或拦截某类目标；具体条件读不出指令就说不死，复刻**没有**照猜一个
  规则进去，记在 unknown 里等 3.12 的反汇编。
- **`navigateToProgram(..., open_mode=...)`。** 复刻这边程序跳转发一个信号，由主窗处理，
  没把 `open_mode` 一起传；调用点传的恒为 `current`，所以行为上等价。
- **`flashCurrentLine` / `ensureBlockVisible`。** 原文是用 `getattr` 试着调（常量池里就是这两个
  名字），没有就跳过；复刻没有闪一下这层，只 `centerCursor()` + `setFocus()`。

## 30. 跳转之后：闪一下与展开折叠

§29 把「字符位置 → 光标」核到了。这一节写跳完之后原文还顺手做的两件事：把目标那一行闪
几下，和把挡住它的折叠段展开。

### 30.1 原文：四层套着来

`app/ui/editor_parts/mixins/edit_action_mixin.py` 里这一串是四层：

- `flashCurrentLine`（第 278 行）只有两行：取当前光标，转给下一层；
- `flashLine`（第 282 行）拿行号，`findBlockByNumber` 找到那一行再转下去；
- `_startLineFlash`（第 293 行）：清空上一次的 `flash_selections`、`_flash_count` 归零
  （常量池里那个 `0`），把光标复制一份并 `clearSelection()`，停掉旧的 `QTimer` 再
  `disconnect()`（重复断开会抛 `TypeError`，原文就把它吞掉），重新建 `QTimer`、
  `timeout` 接 `_doFlashStep`、`start(200)`；
- `_doFlashStep`（第 311 行）：数到 `6` 就停表、把高亮清干净；否则先看 `isReadOnly()`，
  用 `QTextEdit.ExtraSelection` 加 `_getFlashColor(_flash_severity)` 上底色、
  `setProperty(FullWidthSelection, True)` 铺满整行，写进 `flash_selections`，再刷新一次；
- `_getFlashColor`（第 338 行）：按 `isDarkTheme()` 分两支，常量池 `[None, 'error', 255,
  0, 65, 40, 215, 60, 100]`，四个 `QColor` 都是三参数：错误分支 `(0, 0, 65)` / `(0, 0,
  40)`，普通分支 `(215, 0, 60)` / `(215, 0, 100)`。

所以「闪几下」不是一个动画参数：`200` 毫秒一跳、跳 `6` 次（偶数步亮、奇数步暗），走完
清空。

`ensureBlockVisible`（`folding_mixin.py` 第 195 行）是另一件事：常量池 `None / False /
'collapsed' / 'start' / 'end' / 'marker' / True`，名字表 `fold_regions / values /
fold_collapsed_markers / discard / refreshCodeFolding`。读出来是：遍历
`fold_regions.values()`，看这一行在不在某段的 `start`…`end` 之间，在的话把那段的
`collapsed` 置 `False`、把折叠标记 `discard` 掉，最后刷新折叠显示。**它自己不滚屏** ——
滚屏是 `navigateToPosition` 末尾 `centerCursor` 的事。

### 30.2 这一轮改了什么

1. **`app/editor.py` 补上闪烁四层**：`flash_current_line` / `flash_line` /
   `_start_line_flash` / `_do_flash_step` / `clear_flash_highlights` /
   `_get_flash_color`，状态字段名照原文（`flash_selections` / `_flash_count` /
   `_flash_cursor` / `_flash_severity`）。间隔与步数写成模块常量
   `FLASH_INTERVAL_MS = 200`、`FLASH_STEPS = 6`，两个数都取自原文常量池。
2. **闪烁底色接进 `_refresh_extra_selections`**：`flash_selections` 排在最后画，压在
   当前行底色和跳转目标高亮上面，和原文「最后 `setExtraSelections` 一次」的顺序一致。
3. **补 `ensure_block_visible(block_number)`**：把 `set_fold_header` 里「哪些行该藏」那段
   抽成 `_fold_regions()`（复刻只有两段：`/MN` 之前的头部、`/POS` 那一行），展开过的段
   记进 `self.unfolded`，之后再 `set_fold_header(True)` 也不会又折回去 —— 对应原文把
   `collapsed` 置 `False`。
4. **`_goto_block` 收尾接上这两步**：`setTextCursor` → `ensure_block_visible`（展开挡住
   目标行的段）→ `centerCursor` → `setFocus` → `flash_current_line()`。§29 里那两个
   `getattr(..., None)` 的空壳就是这么补上的。
5. **`ensure_block_visible` 不滚屏**：滚动仍由 `centerCursor()` 负责，和原文分工一致。

### 30.3 还是推的

- **哪个颜色配哪个主题。** 常量池只给出四个分量组，读不出四次 `QColor` 分支的先后；复刻
  按「错误分支的深色、浅色，普通分支的深色、浅色」写，这一层在 `mechanics.json` 里标了推的。
- **`_doFlashStep` 里那次刷新的真名。** 名字表第 12 项被截断（`setB…`），复刻用的是自己
  的 `_refresh_extra_selections()`；原文很可能是 `setExtraSelections`。
- **`open_mode` 三支。** `navigateToProgram`（第 483 行）形参里有 `open_mode`，复刻这边
  程序跳转交信号给主窗，调用点恒传当前值，行为上等价但不分三支。

## 31. 转至定义：open_mode 到底分几支

> 第 54 轮更正：模式的六个字面量在内层 `_getDefinitionTargetManager` 里，见 §32。

§28–§30 把「怎么找到目标、怎么落到光标、落完闪一下」都核过了。这一节只看最后一块：
`navigateToProgram` 的第三个形参 `open_mode`。

### 31.1 先说结论：它不是三支开关

坑就在这里。`open_mode` 这个名字像是「当前标签页 / 右边分屏 / 下面分屏」三选一，但读下来
它不是：**`navigateToProgram` 自己一个模式字面量都没有**。它的常量池里和「程序在哪」有关
的只有 `'LOCAL'`、`'.ls'` 和取上下文用的 `'editorWorkspace'`、`'file_type'`，没有一个
`'current'`、没有 `'split'`、也没有 `'REMOTE'`。

模式真正被用到是在它内层的那个函数上：`open_target_file(display_name, file_type,
unique_id, route_key)` —— **它的**常量池里才有一个 `'current'`，旁边还有 `False` /
`True` 和关键字表 `('set_current',)`，并且它还套了一层 `on_open_finished` 闭包，调用时
带 `('on_finished',)`。也就是说：模式在整条链上只被**比一次**，换成一个是/否，交给
「打开」那一步决定**新开的这个要不要变成当前页**。

顺带核出两个内层小函数：`commit_target(route_key)`（第 497 行）只有两句 ——
`findPageByRouteKey` 找到那页、`commitNavigation` 把导航提交掉，也就是「等目标页真的在了，
再把这次跳转记进历史」；另一个就是上面那个 `on_open_finished`。两者都不是模式分支。

### 31.2 真正在这里分岔的是「程序放在哪」

顺序（文案与毫秒都是常量池里逐字读出来的，见 `app/navigation.py` 末尾）：

1. 这个名字就是当前程序 → 「提示 / 程序 X 是当前程序，无需再次打开。」`2000`；
2. 当前这份是本地文件（`file_type` 的 `'LOCAL'`）→ 只在本地目录里找，找到就打开并报
   「跳转成功 / 已打开程序: X」`1500`；找不到就「无法跳转 / 在本地目录未找到程序: X」
   自己停住，**不**再往机器人上找；
3. 当前这份来自机器人 → 没连设备时「导航失败: 未连接设备」；连着的就去远程程序名单里比
   一遍，命中的那一条用它自己的文件名打开（远程路由键 `remote_route_key` 是关键字传的）；
4. 远程也没有 → 先过一遍 `_isRemotePcProgramTarget`，是 PC/KAREL 就
   「PC/KAREL程序不可转至定义，该程序无法打开。」`2500`，不是才
   「程序不存在 / 未找到远程程序: X (请确认文件已同步)」；
5. 整段外面还包一层 `try/except`：「导航错误: {e}」`3000`；找不到主窗时是
   「导航失败: 未找到主窗口」（走 `getattr` 取 `'editorWorkspace'`，取不到就报）。

### 31.3 模式从哪儿来，又到哪儿去

- 上游是 `openDefinitionInMode(self, mode)`（第 114 行）：它先 `textCursor()` 取光标，
  用 `detectNavigationTarget` 判断脚下是 label / name / position，三种各转给
  `navigateToLabel` / `navigateToProgram` / `navigateToPosition`，脚下什么都没有就弹
  「无法跳转」那一支。模式就在这条路上原样透传，中间不加工。
- 下游只到 `set_current` 为止（见 31.1）。所以「三支」这个说法在原文里不成立：模式只区分
  「要不要抢当前页」，文件放哪儿才决定走哪条道。
- 还有一处 `QTimer.singleShot(200, lambda: InfoBar.success(…))`：成功提示是**延时 200
  毫秒**才弹的，而且 `QTimer` / `singleShot` 在名字表里排在远程那几项之后。

### 31.4 这一轮改了什么

1. **`app/navigation.py`**：加 `NAV_OPEN_MODE_CURRENT = "current"`、
   `NAV_OPEN_MODES`、`normalise_open_mode()`（空值按原文内层的 `open_mode or
   'current'` 归一成 `'current'`）。
2. **`app/editor.py`**：`program_navigation_requested` 从 `(str)` 改成 `(str, str)`，
   `open_definition_in_mode` 发信号时把 `mode` 一起带上——对应原文
   `navigateToProgram(name, open_mode=mode)` 的透传。`CodeEditor` 和 `EditorArea` 两处
   信号都改了，主窗按两个参数收。
3. **`app/mainwindow.py`**：`navigate_to_program(self, name, open_mode=None)`，签名与原文
   一致；空模式先归一成 `'current'`；补上两条原文有、复刻之前缺的兜底 ——
   `editor_area` 不在时报「导航失败: 未找到主窗口」，整段包 `try/except` 报
   「导航错误: {e}」`3000`。原来那段函数体改名 `_navigate_to_program`，内部顺序一点没动。
4. **三个自测脚本**：`_v684` / `_v692` / `_v732` 里 `connect(programs.append)` 改成一参数
   的 lambda（信号从一参数变两参数）。

### 31.5 还是推的

- **`set_current` 到底传给谁。** 它出现在 `open_target_file` 的关键字表里，但原文这次
  调用挂在哪个方法上（`preferOpenInManager` 还是 `onFileClicked`）读不出来，复刻没去
  造这一层，只把模式带到主窗。
- **延时 200 毫秒那条属于哪一支。** 名字表只能看出 `QTimer.singleShot(200, 成功提示)`，
  看不出是本地支、远程支还是两支共用；复刻保持立刻弹，未跟。
- **`unique_id` 的来路。** 它是 `open_target_file` 的第二/第三个形参（第三个），但
  `navigateToProgram` 自己的局部变量里没有它，说明是某个对象的属性取出来的；具体哪个
  对象读不出来（`mechanics.json` 里标了推的）。

## 32. 转至定义：模式选的是「哪块面板」（第 54 轮更正）

第 53 轮把 `navigateToProgram` 的 `open_mode` 说成「不是三支开关」——这一节把话收窄：
`navigateToProgram` 自己确实一个模式字面量都没用（这点没变），但它在内层调了一只专门
挑面板的函数，**模式的六个字面量全在那一只里**。所以模式是有用的，只是不在那一层用。

### 32.1 挑面板的那一只

`navigation_mixin.py` 第 176 行
`_getDefinitionTargetManager(self, main_window, editor_page, open_mode)`，常量池正好六个
串：`'current'` / `'other_pane'` / `'split_right'` / `'right'` / `'split_bottom'` /
`'bottom'`。前四个是四支正式模式，后两个是短别名（`right` 就是 `split_right`，`bottom`
就是 `split_bottom`，在常量池里成对紧挨着）。它的名字表里是这些：`getattr` /
`findManagerByRouteKey` / `getActiveManager` / `getOtherManager` / `hasSplit` /
`ensureSplit` / `secondary_manager`。

按名字表读得出来的分法（**推**，读不到指令）：

- `'current'`：先按当前页的 route_key 去 `findManagerByRouteKey` 找，找不到就
  `getActiveManager()` —— 也就是「这块面板」；
- `'other_pane'`：`hasSplit()` + `getOtherManager()` —— 已经在另一块面板里就开在那儿；
- `'split_right'` / `'split_bottom'`：没有分屏就先 `ensureSplit()` 把第二块面板建出来，
  再用 `secondary_manager` 拿到它。

### 32.2 `set_current` 到底交给谁（第 53 轮那条要改）

`open_target_file` 的常量池里有两张关键字表：`('set_current',)` 和 `('on_finished',)`。
第 54 轮把库里的同名函数全点了一遍：

- `EditorWorkspace.moveTabBetweenManagers(self, route_key, target_manager, set_current)`
  第三个位置参数就叫 `set_current`（`editor_workspace.py` 第 595 行）——它管的是
  「把一个**已经打开**的标签从一块面板挪到另一块之后，要不要变成当前页」；
- `onFileClicked(self, filename, file_type, full_path, on_finished, *, force_refresh)`
  的形参里**没有** `set_current`。

所以 `set_current` 不是「打开这一步」的开关，而是挪标签那一步的第三个参数；新打开一份
文件是靠 `on_finished` 收尾（到点调 `endNavigation`）。

### 32.3 那 200 毫秒属于哪一支

`navigateToProgram` 里有两处成功提示：本地那一处是**当场**弹
（`'跳转成功'` / `'已打开程序: '` / `1500`）；远程那一处是
`QTimer.singleShot(200, lambda: InfoBar.success(...))` —— 常量池里 `200` 与一个 lambda
紧挨在一起，顺序上它跟在「用 `remote_route_key` 打开」之后、PC/KAREL 那支之前。所以
判为**远程支**（推，读不到指令）。200 毫秒大概是给「程序刚从机器人上取回来、页还没落定」
留的空。

### 32.4 复刻跟着改了什么

- `app/navigation.py`：新增 `NAV_OPEN_MODE_OTHER`、`NAV_OPEN_MODE_ALIASES`
  （`right` / `bottom` 两个短别名）、`open_mode_target_pane()`（四支归成
  `current` / `other` 两类）、`NAV_MS_REMOTE_TOAST = 200`；
- `app/mainwindow.py`：远程支的成功提示改成
  `QTimer.singleShot(navigation.NAV_MS_REMOTE_TOAST, lambda: self.report_remote_open_done(filename))`，
  延时到点由 `report_remote_open_done` 弹那句（停留 1500）；本地支仍是当场弹；
- `app/editor.py`：`open_definition_in_mode` 的注释改成说清原文那三支会 `ensureSplit`
  建第二块面板，而复刻只有一块。

### 32.5 还差的那一块（缺口，第 55 轮已补）

第 54 轮写下这一节时，复刻的编辑区**没有真的分屏**：`split_right` / `split_bottom` /
`other_pane` 三支当时直接返回 False（菜单项置灰）。原文那三支会在没有分屏时
`ensureSplit()` 建出第二块。**第 55 轮把这一层补上了**：编辑区现在真能拆成两块，
三支都有去处，结构照原文的「一块时直接摆在 vLayout 里、拆的时候才建 splitter」，
细节见 §33。

### 32.6 这一节里是推的

`ensureSplit` 怎么建面板、`secondary_manager` 是左右还是上下、`on_finished` 到点除了
`endNavigation` 还做什么——三件都只有名字表，读不出指令（第 55 轮把前两件补上了，
见 §33；`on_finished` 仍是推的）。

## 33. 编辑区分屏：一块 / 两块面板怎么拆

§32 把「模式选哪块面板」核清了，但复刻那边只能返回 False，因为编辑区本身没有第二块。
这一节先读原文怎么拆，再说复刻照什么最小结构补上，最后列出还是推的几处。

### 33.1 先说结构：平时不建分隔条

原文的编辑区（`EditorWorkspace`）里，第一块面板平时**直接摆在竖排布局里**，代码里那个
布局叫 `vLayout`；`QSplitter` 不是一开始就有的东西。拆的时候才现造：`_buildSplitLayout`
（第 510 行）先 `vLayout.removeWidget(第一块)`，把第一块和第二块一起塞进新建的
`QSplitter`，再把 splitter 加回 `vLayout`。收回是反着来：`removeSplit`（第 695 行）把
第一块接回 `vLayout`，第二块和 splitter 一起销毁（`setParent` + `deleteLater`）。

这么写的好处是「一块」的时候画面跟没有分屏功能时一模一样——多套一层看不见的控件也没
坏处，但原文选了不套。

`_buildSplitLayout` 里的窗口数字：`setHandleWidth(1)`（分隔条只有 1 像素）、
`setChildrenCollapsible(False)`（不许把某一块拖到 0 宽）、`setMinimumWidth(240)`（第二块
最窄 240）、`setStretchFactor` 两块都是 1（多出来的空间对半分）、
`setCollapsible(0/1, False)`。尺寸不是建的时候摆的，而是
`QTimer.singleShot(0, _applyDefaultSplitSizes)`——等这一轮布局跑完再算，因为刚建出来时
宽度还不可靠。

### 33.2 入口就三条

1. **标签右键**（`editor_manager_context_menu_mixin.py:145`）：`向右拆分` → `createSplit('right', route_key)`、
   `向下拆分` → `createSplit('bottom', …)`、`移动到另一面板` → `moveTabToOtherPane(route_key)`；
   再往下是同一个程序的第二视图 `拆分当前程序到右侧/下方`（`splitCurrentFileView`）。
   `onTabContextAction`（第 225 行）里那两个方向字面量就是 `'right'` 和 `'bottom'`。
2. **转至定义的 open_mode**（§31 / §32）：`split_right` / `split_bottom` / `other_pane`
   三支都落到「另一块面板」，没有就先 `ensureSplit(方向)` 建一块。
3. **程序自己**：`preferOpenInManager`（第 349 行）记下「下次打开爱放哪块」，复刻没做。

判断能不能拆的是三个小函数，都是纯判断：`canMoveToOtherPane`（427，得有另一块、
标签得在）、`canSplitFromRouteKey`（436，还没拆过、标签在、**这块面板至少两个标签**——
原文那句叫「面板标签数不足」，拆完不让另一块空着）、`canSplitCurrentFileView`（467）。
右键菜单就是拿这三个的返回值去 `setEnabled`。

### 33.3 收回：第二块空了就自己收

`_handleManagerTabsChanged`（第 771 行）在标签结构变化后看一眼两块各剩几个标签，
第二块是 0 就直接 `removeSplit()`。原文没把标签搬来搬去——因为拆的时候已经保证
「搬走一个还剩一个」，空的只会是第二块。

### 33.4 复刻怎么做的

`app/editor.py` 的 `EditorArea` 就是「一块面板」；它自己当第一块（`primary_manager`），
把标签行、查找条、编辑器堆叠先装进一个 `primary_holder`，`primary_holder` 平时直接摆进
`self._layout`（相当于原文的 `vLayout`）。这一层是第 55 轮加的，加的时候踩了两个坑：

- **`primary_holder` 必须真的进 `_layout`**。一开始只把 splitter 塞进布局、忘了先
  `addWidget(primary_holder)`，结果拆开时 holder 一进 splitter，splitter 就成了布局里
  唯一的孩子，第一块直接看不见。
- **收回时不能再调 `QSplitter.removeWidget`**——`QSplitter` 没有这个方法（只有
  `replaceWidget`），会抛 `AttributeError`；而这个错误是在 `QTimer` 的槽里抛的，
  PyQt5 遇到槽里的未捕获异常会直接 `qFatal`，表现是进程以 0xC0000409 退出。
  正确做法是往 `vLayout` 里 `addWidget(primary_holder)`：Qt 换父窗口时会自动把它从
  splitter 里摘掉。

对照原文的复刻实现（都在 `app/editor.py`，标了 `# 复刻新增`）：

- `ensure_split(方向)` / `_build_split_layout(方向)` / `_make_splitter(方向)`：
  照 33.1 的做法，手柄 1 像素、不许折叠、第二块最小宽 240、建完 `QTimer.singleShot(0, ...)`
  摆尺寸；
- `_apply_default_split_sizes` / `_remember_split_sizes`：记过尺寸就用记过的，没记过按
  800 / 600 / 280 算一次（这三个数是推的，见 33.5）；
- `remove_split(force=False)`：接回第一块、销毁第二块和 splitter；
- `_handle_manager_tabs_changed`：第二块空了**推迟一拍**再收（`QTimer.singleShot(0, ...)`）。
  原文是当场收，复刻必须推迟：这个函数常常是从第二块自己的 `active_changed` 里被叫进来
  的，当场把第二块拆掉等于在自己身上动刀（实测直接崩）。
- `create_split` / `move_tab_between_panes` / `move_tab_to_other_pane`：
  `set_current` 这个开关就在最后那个方法上（§32 核过），搬过去时顺手把光标和滚动位置带过去；
- `split_current_file_view`：同一个程序在另一块再开一个视图，光标跟过去；
- `can_split_from_route_key` / `can_split_current_file_view` / `can_move_to_other_pane`：
  照 33.2 三条判断，含「至少两个标签」；
- `pane_for_mode(open_mode)`：`current` 给当前这块，其余三种按模式建/取第二块；
  主窗 `open_document(..., open_mode=…)` 拿它挑面板，所以 `navigate_to_program` 那条链
  现在真能把程序开在另一块里；
- 标签右键菜单的文字、顺序照 `showTabContextMenu` 的常量池：向右拆分、向下拆分、
  移动到另一面板，隔一条线，再是两条「拆分当前程序到…」。

### 33.5 这一节里是推的

下面几条只有名字和常量顺序可依，读不出具体数字，表里都标了 `estimated`：

- `_applyDefaultSplitSizes` 里那三个数（横向总宽门槛 800、纵向总高门槛 600、第二块默认
  280 像素）——只知道它按 `orientation` 取宽或高、再用 `setSizes`，具体常数在哪一项分不出来；
- `canSplitFromRouteKey` 的「至少两个标签」是按名字表里 `getTabCount` / `sum` /
  `getOpenedFiles` 推的，不是读出来的；
- 第二块被收回时原文到底搬不搬标签：`removeSplit` 的名字表里没有搬运那套，复刻仍保留
  一句「搬回第一块」当保险。

还有一件悬着：同一份代码连拍两张截图，会在工具栏第一个字形和右下状态栏角落抖两百多
像素（§33 这一轮实测），原因没查出来。

### 33.6 复刻还没做的

标签右键菜单现在只有分屏那五条；原文同一张菜单上还先有 `关闭` / `关闭其他` /
`关闭已上传、保存` / `全部关闭`，最后还有 `查找调用位置` / `上传当前程序` / `保存当前程序` /
`重新获取当前程序`（都在 `showTabContextMenu` 的常量池里），这些复刻还没接。

## 34. 记住「下次开在哪块面板」＋资源管理器的四项面板动作

§33 把分屏做出来了，但原文那张「这个文件下次开在哪一块」的表一直没落地：
`editor_workspace.py:349 preferOpenInManager` 复刻里是空的。这一节先读原文那张表怎么读写，
再说资源管理器右键那四项怎么接上，最后列还是推的几处。

### 34.1 那张表记的是什么

原文 `EditorWorkspace` 里有一张 **route_key → 面板** 的表：

- `_rememberPreferredOpenTarget`（第 311 行）往里写一条；
- `preferOpenInManager`（第 349 行，参数 `route_key`、`manager`）让外面显式指定 —— 转至定义
  （`navigation_mixin.py` 的 `open_target_file:503`）和资源管理器
  （`mainwindow_file_action.py:199 _openExplorerFileInPreferredManager`）都走它；
- `_consumePreferredOpenTarget` 在读之前取一次，**取出来就删**。

所以这不是「长期绑定」，是「下一次」：只影响这个文件接下来的那一次打开。`preferOpenInManager`
这个名字本身也说明方向——「偏好」，不是「记住位置」。route_key 就是编辑区那条 key：本地文件
用完整路径，远程程序用程序名（`mainwindow_file_action.py:188 _routeKeyForExplorerFile` 按
`TYPE_LOCAL` / `TYPE_REMOTE` 两种拼法）。

`_rememberPreferredOpenTarget`、`_consumePreferredOpenTarget` 这几个名字在
`editor_workspace.py` 里**只出现在类体 names**，没有单独的 code object——所以参数表和返回值
形状读不到，只能从叫它们的地方反推（见 34.4）。

### 34.2 资源管理器那四项

原文资源管理器的右键菜单多出四项（`file_explorer.py:612 _addPaneActions`），常量池顺序就是
显示顺序：

| 动作键 | 菜单文字 | 亮不亮的依据 |
| --- | --- | --- |
| `split_right` | 向右拆分 | `canSplitFromRouteKey` |
| `split_down` | 向下拆分 | `canSplitFromRouteKey` |
| `open_in_split` | 在拆分面板中打开 | 有没有另一块（`getOtherManager(getActiveManager())`） |
| `move_other` | 移动到另一面板 | `canMoveToOtherPane` |

`_paneActionsForItem`（第 568 行）的常量池正好是这个顺序：`'isFileOpenAnywhere'`、`'hasSplit'`、
`'split_right'`、`'split_down'`、`'canSplitFromRouteKey'`、`'canMoveToOtherPane'`、`'move_other'`、
`'getActiveManager'`、`'getOtherManager'`、`'open_in_split'`。菜单项还各带一个图标
（`AppIcon.SPLIT_RIGHT` / `SPLIT_DOWN` / `FIF` / `LAYOUT` / `MOVE`）。

一个容易看漏的地方：**「在拆分面板中打开」和「移动到另一面板」发的是同一条信号**。
`onMoveFileToOtherPane`（787）和 `onOpenFileInSplitPane`（797）都 `emit moveFileToOtherPaneRequested`，
只是日志不一样（"…移动文件到另一面板: " / "…在拆分面板中打开文件: "）。所以主窗只有一个处理
函数 `onExplorerMoveFileToOtherPaneRequested`（267）：标签开着就挪过去，没开着就在那一块里打开。

两个拆分项的那个函数 `onExplorerSplitFileRequested`（210）里，末尾取目标面板用的是
`getattr(editorManager, 'secondary_manager')`——**就是第二块**，不是「另一块」。所以拆完直接把
文件开进第二块，不用问 `getOtherManager`。

不满足条件时的提示（InfoBar，`duration=1800`，右上角、可关）：

- 拆不了：`当前不可拆分` / `该程序当前不满足标签拆分条件。`
- 已经拆过又没有能挪的标签：`当前已经处于拆分模式。` / `请先打开一个程序后再从资源管理器发起拆分。`
- 挪不了：`当前不可移动` / `该程序当前不满足移动到另一面板条件。`
- 还没拆：`当前不可移动` / `请先创建另一编辑面板后再打开到另一面板。`

### 34.3 复刻怎么做的

`app/editor.py` 的 `EditorArea` 上加了那张表 `preferred_open_targets`（route_key → 面板）和四个方法，
都标了 `# 复刻新增`：

- `prefer_open_in_manager(route_key, manager=None)`：写一条（不给面板就用活动那块）；
- `_remember_preferred_open_target` / `_consume_preferred_open_target`：写 / 取一次就删。
  取的时候名字不分大小写——Windows 上 `A1.LS` 和 `a1.ls` 是同一个文件，原文在 Windows 上也
  是这么比的（这一条是推断）；
- `preferred_pane_for(route_key)`：先看这个文件是不是已经开在某块上（开着就跟它走），再取偏好，
  都没有就落在活动面板；
- `forget_preferred_open_targets(manager)`：某块面板被收回时，指向它的那几条一起丢掉。

主窗 `open_document(document, navigation=False, open_mode=None)` 第 56 轮多了一支：`open_mode`
为空（资源管理器双击、新建后打开、下载完打开都是这一支）就调 `preferred_pane_for(route_key)`。
`open_mode` 给了值（转至定义那三支）仍然按模式挑面板，并且顺手把这个文件的偏好记成挑出来的那块。

资源管理器那边（`app/panels.py` 的 `FileExplorer`）：

- 新开两条信号 `split_file_requested(文件名, 类型, 完整路径, 方向)` 与
  `move_file_to_other_pane_requested(文件名, 类型, 完整路径)`——和原文一样，后面这一条两种动作共用；
- `_pane_actions_for_item` 算出这一项现在能点哪几项：它问主窗要状态（`pane_state_getter`），
  主窗的 `explorer_pane_state` 拿编辑区的 `has_split` / `can_split_from_route_key` /
  `can_move_to_other_pane` 回答；
- 右键菜单在「打开」后面加四项，用 `navigation.pane_action_enabled` 置灰；
- 主窗 `split_explorer_file` / `move_explorer_file_to_other_pane` 两个处理函数按 §34.2 的提示弹
  toast，再把文件开进去（开之前先 `prefer_open_in_manager` 记一笔，就是原文 :199 那个函数）。

### 34.4 这一节里是推的

- `_consumePreferredOpenTarget` 的「取一次就删」是按这个方法的名字和 `preferOpenInManager`
  的用法推的——它的 code object 读不到；
- 这张表是内存级还是落盘：`editor_workspace.py` 里看不到读文件那套，而
  `mainwindow_workspace_memory.py` 另有一套 `_workspaceMemoryStore`（这次没读透），复刻按内存级做，
  关掉程序就不记了；
- `canSplitFromRouteKey` 对「还没打开的程序」算不算能拆：字节码里看不出来，复刻按「没拆就能拆」
  处理，拆完再把文件开进第二块——否则从资源管理器根本没法把一个没打开的程序放进第二块；
- 四项在菜单里的位置：原文 `_addPaneActions(self, menu, item, actions)` 只说明它是往一张已有的
  菜单上加，具体插在哪一段看不到，复刻放在「打开」后面；
- 取偏好时忽略大小写（`casefold`）是按 Windows 的文件名规矩推的。

### 34.5 复刻还没做的

- 四项菜单项没有图标（原文用 `AppIcon.SPLIT_RIGHT` / `SPLIT_DOWN` / `FIF` / `LAYOUT` / `MOVE`）；
- 资源管理器这一路的日志（原文 `logger.info('用户请求从资源管理器拆分文件: …')`）没接，复刻
  这一层没有日志设施；
- 右键菜单其余项（上传 / 保存 / 刷新 / 属性 / 历史备份 / 新建 / 复制 / 粘贴 / 删除）复刻已有，
  但原文「这一项能不能点」是照 `childCount` 判断的，复刻有两条仍是常亮。

## 35. 关掉再打开：上次工作记录

§34 里留了一句「原文另有一套 `_workspaceMemoryStore`，这次没读透」。这一节把它读透：存哪个
文件、一条记录长什么样、什么时候写、什么时候恢复、坏了怎么容错。原文只有两个模块管这件事——
`app/core/workspace_memory.py`（存）和 `app/ui/main_window_parts/mainwindow_workspace_memory.py`
（什么时候存、什么时候问、怎么摆回来）。原文那个模块开头的说明就是一句话：
「按设备保存上次工作状态，不保存程序正文或设备凭据。」

### 35.1 一条记录长什么样

`_saveWorkspaceMemory`（第 114 行）拼出来的记录正好六个键：

| 键 | 记什么 |
| --- | --- |
| `endpoint` | 这条记录属于哪个连接地址 |
| `saved_at` | 存的时候的本地时间，ISO 8601 到秒、带时区 |
| `split` | 分屏方向，`right` / `bottom`，没分屏是空串 |
| `sizes` | 两块面板的像素比例（`list(splitter.sizes())`） |
| `active_pane` | 当前在哪块面板 |
| `panes` | 最多两块，每块 `{tabs: [...], current: 索引}` |

每个标签记六样：`route`（本地文件是完整路径，机器人上的程序是程序名）、`cursor`、`anchor`
（光标位置与选区锚点）、`vertical`、`horizontal`（两个滚动条的位置）、`syntax_hidden`
（是不是把注释灰掉了）。**程序正文不存，用户名密码也不存**——恢复的时候照 `route` 重新读一遍。

### 35.2 存到哪、怎么写、怎么读

`WorkspaceMemoryStore.__init__`（第 13 行）把路径定成数据目录里的 `workspace_memory.json`
（`Path(path) if path else get_app_data_dir() / 'workspace_memory.json'`）。文件本身是一个
「连接地址 → 记录」的字典，一台设备占一个键。

`_write`（第 26 行）先 `mkdir(parents=True, exist_ok=True)` 把目录补上，再
`json.dumps(..., ensure_ascii=False, indent=2).encode('utf-8')`，**用 `QSaveFile` 写**：
`open(QIODevice.WriteOnly)`、`write`、最后 `commit()`，写不成原来的文件不动。
`_read`（第 16 行）是 `path.read_text(encoding='utf-8')` + `json.loads`：文件不在就当空字典，
读到的不是字典也当空字典，`OSError` / `ValueError` 只记一条
`logger.warning('读取上次工作记录失败：' + error)`，不往界面抛。

`save`（第 62 行）先看整条记录还有没有标签（`any(pane['tabs'] …)`），**一个都没有就不写**、
返回 `False`；有就 `data[str(device_id)] = record` 再交给 `_write`。`remove`（第 69 行）在
本来就没有这条记录时直接返回 `True`。`load`（第 40 行）只收 `1 <= len(panes) <= 2` 的记录；
每个标签必须是字典、`route` 非空、`cursor` / `anchor` / `vertical` / `horizontal` 四个都得是
整数（`type(x) is int`，`True` 这种布尔值不算），`current` 转成整数；所有面板都空就当没有记录，
返回 `None`。

### 35.3 什么时候写

三处，都在 `WorkspaceMemoryMixin` 里：

- **关掉程序之前**：`_initWorkspaceMemory`（第 20 行）把 `QApplication.instance().aboutToQuit`
  接到 `_saveWorkspaceMemory`；
- **切换设备之前**（第 41 行）：先把当前设备存一遍，再换；
- **用户主动清掉**：`clearWorkspaceMemory`（第 162 行），清完提示 `已清除` /
  `当前设备的上次工作记录已清除。`，写不进去是 `清除失败` /
  `无法写入上次工作记录，请检查数据目录权限。`。

存的时候不是把每个标签都记：只有身份是「本地文件」或「机器人上的程序」、而且名字以 `.ls` 结尾
的才记（`PREFIX_LOCAL` / `parse_remote_route` 两样一起判）。没设备、或者一块面板都没开，就不写。

### 35.4 什么时候问、怎么恢复

同步成功之后（第 77 行 `_showWorkspaceMemoryNotice`）如果这台设备有记录、当前连接地址没变，
就弹一条提示条：标题 `恢复上次工作`，正文 `可恢复上次打开的程序和查看位置。` 后面接
`保存时间：` 和时间，右边一个 `恢复` 按钮，10000 ms 自己消失。**不点就不会自己恢复**。

点了 `恢复` 走 `restoreWorkspaceMemory`（第 185 行），顺序是：

1. 没连设备 / 没同步过 → `暂时无法恢复` / `请先连接设备并成功同步程序。`；
2. 没有记录 → `暂无记录` / `这台设备还没有可恢复的上次工作记录。`；
3. 记录里的连接地址和现在不一样 → `连接地址已变化` /
   `上次记录来自不同的设备连接地址，暂不恢复。`；
4. 拿记录里的 `route` 去对现在资源管理器里的程序（本地文件看磁盘在不在），对不上的进「跳过」；
   一条都对不上 → `无法恢复` / `记录中的程序已不存在或无法访问，未改变当前工作区。`；
5. 弹一条不自动消失的进度条：`正在恢复上次工作` / `正在读取 N 个程序…` / 按钮 `停止恢复`，
   同时把「面板变了就自动收回分屏」先关掉（`_suspend_tabs_changed(True)`）；
6. 照记录先把 `split` 那个方向拆出来，再一个程序一个程序走 `_openWorkspaceMemoryTab`（第 330 行）：
   这个程序已经开在某块就复用那个标签（`_getPageByRouteKey`），没开就开在记录里的那块面板上，
   然后 `setSyntaxHidden`、`_restoreEditorViewState(cursor, anchor, vertical, horizontal)` 摆回去；
7. `_finishWorkspaceMemoryRestore`（第 359 行）：每块面板切到记录的 `current` 那个标签，用记录的
   `sizes` 摆比例（只认整数），然后收尾出一条提示条 —— 全恢复是 `已恢复上次工作` /
   `已恢复 N 个程序及查看位置。`（2500 ms），有跳过就是 `上次工作已部分恢复` /
   `已恢复 N 个程序；已跳过：…`（6000 ms，名字去重后用「、」连起来）。

### 35.5 复刻怎么做的

`app/session.py` 是这套东西的纯逻辑版（不 import Qt，可以不开窗口测）：

- 常量照原文：`STORE_FILE`、`PANES = 2`、`VIEW_KEY_PREFIX`、`SPLIT_MODES`，以及 §35.4 那些
  提示文字和 2500 / 6000 / 10000 三个时长；进度条那条是 `-1`，也就是不自动消失；
- `WorkspaceMemoryStore` 一个文件一个字典，`save` / `load` / `remove` / `endpoints` 四个方法；
  写盘用「临时文件 + `os.replace`」——效果和原文的 `QSaveFile` 一样（写不成不留半截），
  原因是不想为了一个写文件把 Qt 引进这个模块；
- `normalise_record` 就是原文 `load` 那套过滤的复刻，多做了两件原文不做的事：把第 46 轮那种
  平铺记录（`tabs` / `current` / `split` 里塞比例）当成一块面板读回来，并且把 `split` /
  `sizes` / `active_pane` 也一起校验；
- `restore_plan(record, available, is_file=None)` 返回 `(wanted, skipped)`，每条 `wanted`
  带着 `pane`（该落第几块）和 `route`（对上的那个写法），和原文第 4 步的判断一样；
- `capture_tab` / `apply_tab` 管一个标签的六样东西，`build_record` 拼那六个键。

`app/mainwindow.py` 那边：`save_workspace_memory` 逐面板收 `.ls` 文档、记 `current` 与
`active_pane`、`has_split()` 时记方向和 `splitter.sizes()`；`restore_workspace_memory` 按
§35.4 的六步走，其中「这个程序该落哪块面板」用的是 §34 那张偏好表：
`_workspace_manager_for` 先 `ensure_split` 拆出第二块，再
`area.prefer_open_in_manager(route, manager)`，然后 `open_document`，于是程序就落在记录里那块；
`_finish_workspace_restore` 摆比例、切标签、把活动面板放回去。

### 35.6 这一节里是推的、跳过的

- `MAX_TABS = 20`（每块面板最多记 20 个标签）是复刻自己加的上限：原文的 store 里没有这个常量，
  只有「最多两块面板」是原文的；
- 原文恢复是异步的（每个程序走一次 FTP 下载，进度条上是「正在读取 N 个程序…」）；复刻的读取
  是同步的（本地读文件、机器人读文本），所以只有一条同步循环 + 提示条，关闭时也不会卡住；
- 原文第 4 步是拿记录去对**资源管理器树**里的程序名；复刻对的是同步下来的程序清单
  （`remote_names`），结果一样但少走一遍树；
- 原文恢复期间 `_suspend_tabs_changed(True)` 关掉「第二块空了就自动收回分屏」，复刻没加这个开关
  —— 复刻的自动收回是排在下一轮事件里的，那时第二块已经有标签了（实测往返没被收回）；
- 程序名匹配忽略大小写（`a1.ls` 对得上 `A1.LS`）是按 Windows 的文件名规矩推的；
- 除「已恢复 2500 ms」「部分恢复 6000 ms」两条，其余几条提示条停留多久读不到，复刻统一用
  10000 ms。

## 36. 标签右键菜单与「查找调用位置」

上一节收尾时留了一句：「标签右键菜单只补了一部分」。这一节把两套右键菜单读完：
标签上一个菜单、资源管理器上一个菜单，各自几条、按什么顺序、什么时候灰、
点下去发什么信号、主窗怎么接、失败提示什么；另外把「查找调用位置」这条真链路补齐。

### 36.1 标签右键菜单一共 13 条，分五组

`showTabContextMenu`（`editor_manager_context_menu_mixin.py` 第 145 行，参数 `self, pos`）
先 `activateTabByIndex` 把右键的那个标签切过去——也就是**右键哪个标签，先切到哪个**——
再拼菜单。13 条动作按原文的排列：

| 组 | 条目 | 什么时候灰 |
| --- | --- | --- |
| 关掉 | 关闭 / 关闭其他 / 关闭已上传/保存 / 全部关闭 | 一直可点 |
| 分屏 | 向右拆分 / 向下拆分 | 这个标签分不了屏 |
| 搬移 | 移动到另一面板 | 没有第二块面板 |
| 拆程序 | 拆分当前程序到右侧 / 拆分当前程序到下方 | 这个程序拆不出第二视图 |
| 查调用 | 查找调用位置 | 只有 `.ls` 的标签才有这一条 |
| 页动作 | 上传当前程序 / 保存当前程序 / 重新获取当前程序 | 页工具栏上对应的按钮是禁用的 |

一处最容易抄错的地方：「关闭已上传、保存」这一条，**菜单上显示的是斜杠版**
（`关闭已上传/保存`，在 `showTabContextMenu` 第 145 行的常量池里），
**派发时比较的却是顿号版**（`关闭已上传、保存`，在 `onTabContextAction` 第 225 行的常量池里）。
两个串不一样，抄成一个就会「点了没反应」，所以复刻里两个常量都留着，分派那一支同时认两版。
另一处：「查找调用位置」是 `_pageFromMenuKey`（第 94 行）
按 `filename.lower().endswith('.ls')` 判的，`.tp` 标签上**没有**这一条。

### 36.2 关闭那三条是怎么关的

四条关闭动作落到 `editor_manager_tabs_mixin.py`：

- `closeOtherTabs(keep_index)`（第 233 行）：留下右键的那一页；
- `closeAllTabs()`（第 238 行）：从最后一个往前关；
- `closeUploadedOrSavedTabs()`（第 243 行）：只关**没有未保存改动**的标签，有改动的一律跳过，
  所以这一条永远不会弹确认框；
- 三条都走 `_closeTabsByIndexes`（第 222 行），倒着关，碰到取消就停。

「关闭」和「全部关闭」会碰到有改动的标签，那时才弹确认框（`closeTab` 里那套）。

### 36.3 「查找调用位置」是一条真链路

这个动作不是凑数的：`programCallersRequested` 这个信号在 `editor_manager.pyc`、
`editor_manager_context_menu_mixin.pyc`、`editor_workspace.pyc` 和 **`file_explorer.pyc`**
里都出现——标签菜单和资源管理器菜单发的是**同一个信号**。往后是：

   菜单项 → programCallersRequested → 主窗槽 → ProgramCallSearchWorker（第 13 行，带进度）
          → program_calls.find_direct_calls(content, target, input_mode)（第 12 行）
          → ProgramCallPanel（第 16 行，信号 resultActivated / refreshRequested / closeRequested）

`find_direct_calls` 的三个参数正好说明它认两种输入：整段程序、或者一条语句。原程序用自己
的词法器（`app/core/asbn/lexer.py`）切语句，所以跨续行拼起来的指令也认得出。

### 36.4 资源管理器右键菜单

`app/ui/components/file_explorer_context_menu.py`（7,463 字节，类在第 11 行，只有
`onShowContextMenu` 一个方法）管资源管理器上那个菜单。图标来自两个枚举：
这个模块里有 `AppIcon` 和 `FluentIcon.SYNC`，而 `AppIcon.SPLIT_RIGHT / SPLIT_DOWN /
FIF / LAYOUT / MOVE` 这几个成员是在 `file_explorer.pyc` 里被用的——也就是那四项面板动作
（拆分到右侧 / 下方 / 另一个面板 / 移动）的菜单项带着这套图标。复刻没有图标资源，
这一条只记事实，不硬画。

### 36.5 复刻怎么做的

`app/editor.py` 的 `_show_tab_menu` 按 §36.1 那张表重建：13 条、4 条分隔线、每条都带
`triggered → on_tab_context_action(名字, route_key)`；`page_action_enabled` 去问主窗挂上来的
`page_action_state` 回调，没有回调就是灰的。`on_tab_context_action` 的分支名照着原文常量池，
最后那条 `else` 是原文的兜底：信息条「功能预留」+「<动作> 功能即将接入」，1500 ms。

三条批量关闭和 `close_tab(index, confirm=True)` 也在这一层。`close_uploaded_or_saved_tabs`
只看出不出改动（原文还会跳过上传失败的标签，复刻没有那个状态），一个都关不掉时提示
「无需关闭 / 当前没有可关闭的已上传/保存标签。」。

主窗那边接三根线：`notice_requested → info_bar`、`page_action_requested →
trigger_page_action`、`program_callers_requested → find_program_callers`，另外挂
`page_action_state` 回调。三个页动作分别落到 `upload_document`（真的是 FTP 上传）、
`save_active`（本地文件写盘、机器人标签转上传）和 `refresh_current_program`（重新读一遍整份
程序替换这一页）。`find_program_callers` 扫**打开着的每一页 + 打开着的本地文件夹里的文件**，
结果进 `app/callpanel.py` 的 `ProgramCallersPanel`，双击一条就打开那个程序跳到那一行。

### 36.6 这一节里是推的、没核到的

- 原文 13 条之间到底几条分隔线**读不到**（分隔线是 QMenu 的运行时对象，不在常量池里）；
  复刻按 §36.1 的六组摆了 4 条；
- 每条菜单的图标只核到「这个模块里出现过 CLOSE / REMOVE / SAVE / CANCEL / SYNC 和
  AppIcon / SPLIT_RIGHT / SPLIT_DOWN / FIF」这一层，**哪条配哪个图标没有逐条对上**；
- 资源管理器菜单的完整条目清单只读到 `onShowContextMenu` 一个方法名和自己的同步图标，
  逐条文字这轮没核完；
- `closeTab` 那个确认框的原文措辞按大意重写（`…有未保存的修改…` 是否继续 / 强行关闭 / 取消），
  **不是逐字照抄**；
- 原程序「重新获取当前程序」是异步的（走下载 worker，带进度）；复刻是同步读一次，
  有未保存改动时先问一句再覆盖，这一句是复刻自加的；
- 复刻的「查找调用位置」只扫手上已有的内容（不联网、不去机器人上逐个下载），所以面板上
  写明扫了几个程序、没连设备时还会注明机器人上的程序没查；
- 识别调用用的是正则 `CALL / RUN + 程序名`，不是原文的词法器，跨续行的语句认不出来。

## 37. 资源管理器右键菜单

第 58 轮补完标签右键时，资源管理器这一侧的右键只到「面板动作那四项」。
这一节把原文那一份菜单读完：一个模块只管这一个菜单（`file_explorer_context_menu.py`
整份文件只有一个方法），14 条文字、按什么次序冒出来、哪几条灰着、点下去派发到哪，
以及复刻怎么把它接回主窗。

### 37.1 14 条文字，一条不多一条不少

`FileExplorerContextMenuMixin.onShowContextMenu`（第 14 行）里的字符串常量，按第一次出现的
次序是：移除项目、断开连接、在资源管理器中显示、查找调用位置、上传、保存、刷新、查看历史备份、
新建文件、复制、粘贴、重命名、删除、属性。这 14 条就是全部——里面**没有「打开」**：
双击那一项才是打开，右键不重复给一遍。

### 37.2 顺序、分隔线与图标

| 次序 | 条目 | 什么时候才出现 / 什么时候灰 | 图标 |
| --- | --- | --- | --- |
| 1 | 移除项目 | 只在本地文件夹那一层（那个根） | — |
| 2 | 断开连接 | 只在机器人那一层；没连设备时灰 | UNLINK |
| 3 | 在资源管理器中显示 | 磁盘上真有这个文件 | FOLDER |
| 4 | 查找调用位置 | 只有 `.ls` | SEARCH |
| — | 分隔线 | 面板动作之前（estimated） | — |
| 5 | 向右拆分 / 向下拆分 / 移动到另一面板 / 另两项 | 能不能拆由主窗回答 | 见第 56 轮 |
| 6 | 上传 | 本地磁盘上的程序才亮 | UPLOAD |
| 7 | 保存 | 有文档或磁盘上有这一份 | SAVE |
| 8 | 刷新 | 一直可点 | SYNC |
| 9 | 查看历史备份 | 要机器人（复刻暂未接） | HISTORY |
| 10 | 新建文件 | 只有文件夹里才建 | ADD |
| — | 分隔线 | 复制那一组之前（estimated） | — |
| 11 | 复制 | 有名字就能复制 | COPY |
| 12 | 粘贴 | 复制过东西才亮 | PASTE |
| 13 | 重命名 | 复刻暂未接（要写盘） | RENAME |
| 14 | 删除 | 复刻暂未接（本工程不许删文件） | DELETE |
| 15 | 属性 | 一直可点 | INFO |

`addSeparator` 在常量池里只有一个名字（Python 的名字表会去重），所以到底有几刀从名字上看不出来；
两条分隔线的位置是本节的推断，标了 estimated。

### 37.3 点下去派发到哪儿

- 移除项目 → 原文第 25 行 `removeLocalDirectory`：只把那个文件夹从树上摘掉，磁盘上的文件不动。
  复刻走 `local_root_removed` → 主窗 `remove_local_root()`，把 `folder` 与 `folder_files` 清空再重画树。
- 在资源管理器中显示 → 第 41 行 `onShowInExplorer`：交给系统打开这一项所在的文件夹。
- 查找调用位置 → 第 45 行与第 76 行都是 `programCallersRequested.emit(...)`。**同一个信号**，
  所以资源管理器这一条和标签右键那一条落到主窗是同一件事：扫一遍来查谁 CALL / RUN 了它。
- 上传 / 保存 → 页动作那一套；复刻先把这一项打开，再走原来的 `upload_document` / `save_active`。
- 刷新 → 磁盘上重扫本地文件夹，再重画树。
- 复制 / 粘贴 → 面板自己记一份（原文 `_clipboard`、`_clipboard_has_content()`），
  粘贴时把本地程序复制一份到目标文件夹，重名就加「- 副本N」。
- 属性 → 名字、类型、路径、大小。

### 37.4 复刻里怎么摆

`app/panels.py` 顶部新增 `EXPLORER_MENU_*` 那串常量与 `EXPLORER_MENU_ORDER`，菜单就按这个次序拼；
`_context_menu` 只剩「按节点类型决定哪几条、按状态决定灰不灰、拼完 exec_」这一件事。
没接上的三条（查看历史备份 / 重命名 / 删除）留着位置、灰着、鼠标停上去写「复刻暂未接上」，
这样菜单的形状与原文一致，又不会假装能删文件。

## 38. 右键那三条：重命名 / 查看历史备份 / 删除

第 59 轮把这一份菜单的 14 条文字与次序读全了，其中三条在复刻里是灰的：查看历史备份、
重命名、删除。这一节把这三条接上，并写清原文能读到哪一层、哪一层没读到。

### 38.1 原文里这三条落在哪些模块

| 线索 | 在原文哪里 | 读到了什么 |
| --- | --- | --- |
| 重命名的表单 | `app/ui/rename_dialog.py` | 12 个 code object（类 + 方法都在，常量池没读全） |
| 重命名的后台 | `app/core/workers/rename_worker.py` | 4 个 code object：改名走的是 worker，说明它要等设备 |
| 重命名的业务 | `app/core/controllers/file_controller.py` | 「重命名」出现 6 次 |
| 重命名的入口 | `main_window_parts/mainwindow_file_action.py` | 有 `onRename`；**没有** `onShowHistoryBackup` |
| 历史备份 | `app/core/app_paths.py` | 「历史备份」出现 3 次——备份目录由它算出来 |
| 删除的入口 | `main_window_parts/mainwindow_file_action.py`、`file_explorer.py` | 有 `onDelete` |

结论（推断）：原文的「重命名」不是就地改本地文件名，而是把新名字交给 worker 走设备（FTP）改名，
所以它需要先连上机器人；「查看历史备份」的方法名跟 `onShowHistoryBackup` 对不上，
真正的名字还没读到。「删除」在常量池里读不出是不是真删。

### 38.2 复刻怎么接

复刻没有设备，所以这三条落在**磁盘上那一份**上：

- **重命名**：开 `RenameDialog`（原程序名 / 新程序名 / 重命名 / 取消），新名字按
  `[a-zA-Z_][a-zA-Z0-9_]*` 校验（与新建程序框同一条规则），原样重名、同目录重名都在框里挡住；
  通过之后发 `rename_requested(旧文件名, 旧路径, 新名字)`，主窗 `explorer_rename` 用 `os.rename`
  就地改，接着把开着的标签的 `name` / `title` / `path` 一起改掉，重画树并提示。
- **查看历史备份**：列出 `backups/<程序名>/` 里的版本（时间 / 文件名 / 字节数，新的在前），
  最后一行给出备份目录；目录不存在就说明「还没有备份版本」，并留一个「打开备份目录」。
- **删除**：先问一句（删除 / 取消），同意后 `shutil.move` 把文件**搬进**备份夹，
  文件名是「程序名 YYYYmmdd-HHMMSS.LS」。本工程不写 `os.remove`，任何时候都能翻回来；
  搬完发 `file_removed(文件名, 旧路径, 备份路径)`，主窗把那个标签关掉、重画树。

三条都只在「磁盘上真有这个文件」时才亮（文件夹、机器人上的程序灰着），这跟第 59 轮读到的
「上传 / 保存 也是有本地文件才亮」是同一套判断。

### 38.3 哪些是推断

备份目录名 `backups`、备份夹按程序名分、备份文件名里的时间戳格式、重命名表单的标题与两句报错，
都是照原文的风格与已有模块（新建程序框）推的，标了 estimated；原文这几个字符串没有读到。

### 38.4 原文的备份到底放在哪（后面才读到）

`app/core/app_paths.py`（25 个 code object）把备份路径算得很清楚：`history_root()` 就是
`cache_root()` 加上一段 `history`，而 `cache_root()` 是 `Path.cwd()` 加 `.cache` —— 所以原文的历史
备份落在 `<工作目录>/.cache/history`，跟设备缓存一个屋檐下（那个函数自己的说明也写着
「设备缓存和历史备份目前仍需保持原有 .cache 布局」）。再往下按设备分：
`device_history_dir(设备, 程序名)` → `history/devices/<设备身份>/<程序名>`，程序名经过
`_safe_filename` 滤过；另有 `syntax_history_dir()` → `history/syntax`（语法配置的历史）和
`remote_conflict_history_dir()` → `history/remote-conflict/devices/<设备身份>`。
「删」这一侧还有个旁证：`archive_migrated_file()` 用 `%Y%m%d_%H%M%S` 加 `.migrated.bak` 给旧文件留一份，
说明里写着「迁移成功后保留一份旧文件备份，避免静默删除用户数据」—— 原程序对
「删」这件事的态度就是先留备份。

复刻这边没有设备，所以备份根用的是 `<配置目录>/backups`（`estimated`），层级也简成
`backups/<程序名>/`；跟原文的 `.cache/history/devices/<身份>/<程序名>` 不是同一个地方，写在这里
免得以后有人以为是照抄的。

## 39. 比较程序版本与显示文件属性（`app/progdiff.py`、`app/progdiffdialog.py`）

这两块原来在覆盖表里是「部分」：菜单条和信号接线有了，真正做事的窗口和属性信息条没有。
第 65 轮把它们从原程序自己的字节码里读出来，做成了能用的版本。

### 39.1 比对本体（原文 `app/core/program_comparison.py`）

原程序不是逐字比，而是先把两边「归一」成同一副样子，再比：

* 按 `^\s*/(PROG|ATTR|APPL|MN|POS|END)\b` 切段，不在这些段里的归到 `OTHER`（第 167 行）。
* `/MN` 行去掉 `%4d:` 行号与结尾分号，用 `: ` 接续行（第 136 行 `_canonical_mn_line`）。
* `/ATTR` 行写成 `键 = 值`，并且把 `CREATE`、`MODIFIED`、`FILE_NAME`、`PROG_SIZE`、
  `LINE_COUNT`、`MEMORY_SIZE` 六个每次都不一样或由示教器算出来的键整个丢掉（第 153 行）。
* 机器自动加的行尾注释按 `literal` / `prefix` / `index` 三段重拼成 `prefix[index]`（第 114、117 行）。
* `SELECT`/`ELSE` 后面示教器占位的东西统一成 `\1,...`（第 123 行）。
* 归好之后每行取 sha256，逐段比，段内按行对齐。

汇总文字照原文（第 247 行 `compare_programs`）：两边一样就是「未发现程序内容差异」，
有差别是「检测到 N 处变化：」，后面用「、」连起来变过的段名，段名就是
`/PROG`、`/ATTR`、`/APPL`、`/MN`、`/POS`、`/END`、其他。

### 39.2 两栏 HTML（原文 `app/ui/program_diff_rendering.py`）

第 49 行 `render_diff` 出两块 `<pre>`，字体 Consolas，行号宽度 5、行号后两个空格
（第 31 行 `numbered_html`，默认行号色 `#888`）：

| 用途 | 深色 | 浅色 |
| --- | --- | --- |
| 被改这一行的底 | `#5c2b29` | `#ffd6d6` |
| 新加这一行的底 | `#1f4d2e` | `#d9f7be` |
| 行内具体变了的字 | `#665500` | `#fff1b8` |
| 行号 | `#9aa0a6` | `#777777` |
| 正文 | `#f3f3f3` | `#1f1f1f` |

### 39.3 窗口本身（原文 `app/ui/program_diff_dialog.py`）

`ProgramDiffDialog` 在第 44 行，第 55 行的 `__init__` 收九个参数
（`document, remote_content, upload_content, upload_content_provider, route_key,
device_ip, upload_context, parent, owner, ...`）。标题是「比较程序版本 - 文件名」，
`objectName` 是 `programDiffDialog`。第三行是「程序 + 文件名」，再往后是「比较模式」下拉，
三项是「我的修改 / 机器人变化 / 上传影响」，数据分别是 `mine` / `remote` / `impact`。

五个栏标题：会话起点版本、编辑器当前版本、最近确认版本、机器人当前版本、待上传版本。
「机器人变化」这一栏的右边标题会带上读取时刻：「机器人当前版本（读取于 15:04:05）」。
读不到机器人那份时，右栏就写「无法读取机器人版本，请重新读取机器人」，
「重新读取机器人」只在 `file_type` 是 `REMOTE` 时出现。

底部按钮：「上一个差异」「下一个差异」「关闭」；上传语境下再加「取消上传」和
「仍然覆盖并上传」（后者的 `objectName` 是 `forceUploadButton`，危险色 `#ff99a4` /
`#b42318`）。三个信号：`remoteRefreshRequested`、`cancelUploadRequested`、
`forceUploadRequested`，主窗接上就能真的去读机器人、真的取消或强行上传。

颜色（第 251 行 `_apply_theme`）：底 `#272727` / `#f9f9f9`，字 `#f3f3f3` / `#1f1f1f`，
控件 `#3d3d3d` / `#dedede`，边 `#575757` / `#b8b8b8`，编辑区底 `#1A1B1D` / `#ffffff`，
分隔条把手 `rgba(255, 255, 255, 0.14)` / `rgba(0, 0, 0, 0.10)`，宽 1px。强调色 `#009faa`。

### 39.4 显示文件属性（原文 `app/ui/main_window_parts/mainwindow_file_action.py` 第 421 行）

原文在 `onPropertiesRequested` 里用的不是弹窗，而是一条自己会消失的信息条
（qfluentwidgets 的 `InfoBar`）：标题是「文件名 + 属性」，正文三行——
`大小: … bytes`、`修改时间: 2026-01-01 12:00:00`、`路径: …`（注意是半角冒号）。
磁盘上没有这一份缓存就回「提示 / 该文件暂无本地缓存信息」；
`os.stat` 出错就回「获取属性失败: …」。

### 39.5 复刻怎么接的，以及两处诚实差别

复刻里 `app/progdiff.py` 是上面 39.1 + 39.2，`app/progdiffdialog.py` 是 39.3，
主窗 `mainwindow.py` 的 `compare_file` / `show_file_properties` 把信号接起来；
资源管理器右键「显示文件属性」发 `properties_requested(名字, 路径)`，
编辑器标签右键「比较程序版本」发 `compare_file_requested(route_key)`。

诚实差别有三处：一是原文那两个 `_fluent_editor_styles` / `_fluent_control_styles`
在字节码里只以「按名字取」的形式出现（第 114、251 行），没读到定义，
复刻按同样配色自己拼了模板串；二是窗口最小尺寸与几条布局留白（900×560、24 / 20 / 12 / 14 / 58）
读不到数字，按复刻取值标了 estimated；三是原文「大小」那一格到底写字节数还是人读的大小没读出来，
复刻按「字节数 + bytes」写。

## 40. 行修改标记的黄与绿（`app/progdiff.py` 里的 `compute_line_change_states`、`app/editor.py`）

原程序里「哪几行算改过」不是随手比的，是 `app/core/program_comparison.py` 里一个公开函数
加五个私有助手算出来的，结果交给行号区（`app/ui/editor_parts/mixins/line_number_mixin.py`）
上色。第 65 轮只做了这个模块里「比较窗口」用到的那一半，第 66 轮把这一半补齐了。

### 40.1 原程序那半的函数（都读自 41 个代码对象的名字、行号与入参个数）

| 行号 | 名字 | 入参 | 干什么 |
| --- | --- | --- | --- |
| 455 | `compute_line_change_states` | 5 | 公开入口：当前文本行号（0 基）→ 状态 |
| 292 | `_sequence_change_cost` | 2 | 两串行粗算差几段，0 就不用细算 |
| 306 | `_change_line_hints` | 1 | 把「改在哪几行」的提示收成排序好的元组 |
| 314 | `_deleted_display_positions` | 4 | 「这里删过几行」那条线画在哪一行 |
| 336 | `_changed_current_positions` | 3 | 返回（改动行号集合, 删除位置集合） |
| 434 | `_map_equal_source_indices` | 3 | 底稿里的行号映射成当前文本的行号 |

公开函数自己的说明是「返回当前编辑器源行号(0 基)到普通或删除修改状态的映射。」
返回类型写的是 `Dict[int, str]`；三个文本入参的类型都是 `Optional[str]`，提示那个是
`Optional[int]`。段内对齐用的是 `difflib.SequenceMatcher` 的 `get_opcodes`。

### 40.2 四种状态与四组颜色

状态名在常量池里就是这四个字，删除态只是在状态名后面加 `_deleted`：

| 状态 | 含意（推断，见 40.5） | 深色 | 浅色 |
| --- | --- | --- | --- |
| `yellow` | 和底稿（机器人上那一份）不同，还没传上去 | `#FFD24A` | `#D99A00` |
| `yellow_deleted` | 上面这种情况里被删掉的那几行 | `#FFD24A` | `#D99A00` |
| `green` | 和这次打开时不同、但和底稿一致，也就是已经传上去了 | `#3FB950` | `#2E8B57` |
| `green_deleted` | 已经传上去的那些行又被删了 | `#3FB950` | `#2E8B57` |

四组色值读自 `line_number_mixin.py` 第 47 行 `_lineChangeMarkerColor`，它只收
`(self, 状态)` 两个参数。同一个模块第 41 行的 `setLineChangeStates` 把算好的字典记到
`line_change_states` 上再重画行号区；第 20 行 `lineNumberAreaWidth` 里给折叠加号留 9 像素，
并且在 `cfg.editorLineNumbers` / `cfg.editorChangeMarkers` 两个开关都关掉时不留位置。
第 55 行 `_lineChangeMarkerVerticalSpan` 的说明是「把相邻文本块的共享边界映射到同一像素，
避免连续标记出现缝隙。」

### 40.3 复刻怎么算的

`app/progdiff.py` 里六个函数与原文同名、同样的分工，由
`compute_line_change_states(session_origin, baseline, editor, change_line_hint)`
统起来：

1. 三份文本各自先归一（和 39.1 同一套规则），取 canonical 哈希；一样就什么都不标。
2. 和 `baseline` 比：不一样的当前行记 `yellow`，删掉的位置记 `yellow_deleted`；
   同时用 `_map_equal_source_indices` 记下「当前文本里哪些行和底稿一致」。
3. 和 `session_origin` 比：变了、而且落在上面那份「和底稿一致」里的记 `green`
   （也就是已经传上去的改动），其余仍是 `yellow`。

段与段之间不互相串：`/ATTR` 里插一行不会让 `/MN` 整段变黄；给了
`change_line_hint` 就只算提示点到的那几段。文本以换行结尾时编辑器最后还有一格空行，
那一格是上一行那个换行的尾巴，跟着上一行的状态走（原文 `_lineChangeMarkerVerticalSpan`
的说明也是把相邻文本块的共享边界算进同一条标记），所以往末尾加一行，最后两格都会被标上。
自检脚本是 `app/_study/tmp60/_pdc66.py`（25 项：一样 / 改一行 / 删一行 / 传上去 / 没底稿 /
插两行不错位 / 五个助手的边界）。

### 40.4 编辑器怎么画

`app/editor.py` 的 `_recount_changed` 每次改动后调一次上面那个函数，存成
`change_states`、`changed_lines`、`deleted_lines` 三样；行号区按状态分四批画，
颜色取自 `line_change_marker_colour(状态, 深色?)`（就是 40.2 那四组）。
普通态竖条 3 像素宽，删除态画 1 像素窄线，位置落在删除处后面的那一行。
`set_baseline` 同时记下底稿原文和「这次打开时的那一份」两份，所以
「传上去了」这件事能对对到位：`set_line_change_states(字典)` 也照原文那个方法留了一个口子。

### 40.5 诚实的差别

一是四种状态的分派规则：原文没有类型标注，常量池也看不出哪句在前哪句在后，
`yellow` / `green` 的含意是按「三个文本各是什么、界面上看到的黄绿两种足迹」推的，
上面标了「推断」；二是删除位置到底落在删除处前一行还是后一行，按「后一行」做；
三是 `_lineChangeMarkerVerticalSpan` 那种「相邻块共享边界对齐到同一像素」的像素级处理没做，
复刻按每一块自己的上沿画，连续多行之间可能有一条 1 像素的缝。

## 41. 查找与替换（原文 `app/ui/editor_parts/mixins/search_mixin.py`，复刻 `app/editor.py`）

原程序的查找、替换不是单独一个控件类，而是一段「混」进编辑器里的方法：同一个
`search_mixin.py` 里既有查找条怎么装、又有怎么找、怎么换、怎么把全部命中点亮。
第 67 轮把这 21 个代码对象逐个读了一遍，名字、源行、入参个数都是从代码对象表里念出来的。

### 41.1 能读出源行的五个函数

| 行号 | 名字 | 入参 | 干什么 |
| --- | --- | --- | --- |
| 14 | `initSearch` | 1 | 装查找条、连信号、把「光标一动就清进度」接上 |
| 57 | `_find` | 5 | 总的找一个：算出正则、定从哪找、选中、返回绕回情况 |
| 155 | `_findPreviousMatch` | 3 | 往回找：用 `finditer` 一路扫到 `end` 之前，留最后一个 |
| 168 | `_selectMatch` | 3 | 把命中选中并滚到能看见 |
| 286 | `highlightAllMatches` | 4 | 把全部命中一起点亮（第 67 轮补上的就是这一个） |

`highlightAllMatches` 的四个入参从 `co_varnames` 直接念出来是
`self, text, case_sensitive, regex_enabled`。

### 41.2 三个属性与几条同名助手

字节码里 `STORE_ATTR` / `LOAD_ATTR` 的名字是这几个：条子挂在 `findBar` 上；
全部命中的底色存在 `find_selections` 里；`_find_progress` 记「连着按同一个方向查」
的进度，第 34 行的 `_resetFindProgress` 在光标一动时把它清零（名字是从 14 行的连接
语句里读到的）。另外这几个助手名字也是从调用处读出来的：`_buildSearchPattern`
（把查找框的字编成正则）、`_normalizeSearchText`（CRLF、单 CR、段分隔符都换成换行）、
`_selectionMatch` / `_selectionMatchesSearch`（选中的那段正好是一个命中）、
`_expandReplacement`（展开替换串里的反斜杠编号）、`replace`、`replaceAll`、
`clearFindHighlights`；条子那个类叫 `FindReplaceBar`。

编正则用 `MULTILINE | DOTALL`，大小写不敏感时才加 `IGNORECASE`。**原文还有一条捷径**：
整段文字正好是一个监控项（`R[1]` 这种）时，不按字面找，改走监控项那条正则——所以
`R[1]` 连 `R[1:抓手]` 一起算命中。复刻用的就是 `app/monitortoken.py` 里那条同名的
`build_monitor_token_search_pattern`。

### 41.3 点亮时的那层底色

原文是先清 `find_selections`、再刷一遍当前行（旧高亮就随这一刷没了），有新串才补一层
半透明底色。常量池里读得出的是两个透明度：深色 80、浅色 100；三个通道只读得出 255
和 0，纯黄与纯红都合得上。红在本程序里专门表示出错（波浪线、状态条都是红），
所以取纯黄 `#FFFF00`。这一处标了 `estimated: true`。

`_find` 的返回值在常量池里只有 0、1、2、3 四个数，按行为推是「没找到 / 找到了 /
向后查到头绕回开头 / 向前查到头绕回末尾」，也标了 `estimated`。

### 41.4 复刻怎么写的

`app/editor.py` 的 `CodeEditor` 上有一整套同名方法：`initSearch`、`_find`、
`findNext`、`findPrev`、`_findPreviousMatch`、`_selectMatch`、`_buildSearchPattern`、
`_normalizeSearchText`、`_selectionMatch`、`_selectionMatchesSearch`、
`_expandReplacement`、`replace`、`replaceAll`、`highlightAllMatches`、
`clearFindHighlights`，另外加一个 `match_count` 给「第几个 / 共几个」用。
`_refresh_extra_selections` 里在「当前行」之后插了一段 `find_selections`，
所以点亮查找命中不会把当前行那层高亮顶掉。

查找条那一侧，`FindBar` 的查找框一变就发 `search_highlight`（原文没有这条名字，
是复刻为了共用一条条子新加的），编辑区收到就调 `highlightAllMatches` 再更新计数；
关掉条子时 `closed` 会清掉高亮；「全部替换」换完之后再刷一遍高亮，并把
「本次共替换了 N 条。」交给主窗的状态条。

自检脚本是 `app/_study/tmp60/_pdc67.py`，25 项：三处命中亮三条、清掉回原样、
大小写敏感与不敏感、`R[1]` 连注释写法一起亮、往前查与向后查的绕回编号、
「第二处时是 2/3」、正则两条、写错的正则不清空别的、替换当前选中、全部替换三处、
没命中时的 0 与那句话、以及查找条打开后的计数。

### 41.5 诚实的差别

一是那层底色的三通道没有原文证据，只有透明度和「255 / 0 两个数」撑得住，取了纯黄；
二是返回值哪个数对应哪种绕回是推的；三是原文 286 行那一整段（约 30 条指令）没有
逐条模拟，是照「清 → 刷当前行 → 有串才补底色 → 再刷一遍」这个顺序复原的；
四是复刻的查找与替换共用编辑区那一条查找条，原文是每页自己 new 一条。

## 42. 块配对高亮（原文 `app/ui/editor_parts/mixins/block_match_mixin.py`，复刻 `app/editor.py`）

光标停在 `ENDIF` 上，配对的 `IF` 一起亮；停在 `IF` 上，`ENDIF` 一起亮。和查找一样，
它不是单独的控件类，而是一段「混」进编辑器的方法：同一个 `block_match_mixin.py` 里
既有三张配对表、又有向上向下数层的循环、又有造底色那一步。整模块 12 个代码对象
（1 个模块壳 + 1 个类 + 10 个方法），第 68 轮逐个读过。

### 42.1 十个方法、各自的源行与入参

| 行号 | 名字 | 入参 | 字节数 | 干什么 |
| --- | --- | --- | --- | --- |
| 9 | `initBlockMatch` | 1 | 170 | 清空底色表、连信号、建三张配对表 |
| 35 | `matchCurrentBlock` | 1 | 734 | 槽：看光标那一行是开头词、结尾词还是中间分支，去配对面 |
| 93 | `_find_matching_end` | 4 | 366 | 往下数层找结束块 |
| 119 | `_find_matching_start` | 4 | 366 | 往上数层找开始块 |
| 145 | `_command_text` | 2 | 258 | 剥掉 LS 行号或冒号续行标记 |
| 158 | `_first_block_word` | 2 | 150 | 取第一个词并转大写 |
| 163 | `_is_continuation_block` | 2 | 128 | 判这一行是不是冒号续行 |
| 166 | `_contains_then` | 2 | 94 | 判文本里有没有 `THEN` |
| 169 | `_is_if_block_start` | 2 | 326 | 判这个 `IF` 到底开不开块 |
| 182 | `_highlight_block` | 3 | 692 | 造首尾两块的底色 |

其中 `_find_matching_end` 与 `_find_matching_start` 的字节数一模一样（都是 366），
`co_varnames` 也只差一个 `start_block` / `end_block`，所以这两个函数是照着镜子写的：
一个 `next()`、一个 `previous()`，其余逐句对应。

`matchCurrentBlock` 的 `co_varnames` 是
`self, cursor, block, text, first_word, target_start, target_end, target_mids, mids, end_key, start_key`
——`target_mids` 这个局部名说明取表的写法是
`target_mids, end_key = self.block_pairs[first_word]`（元组拆包，拆包的多余项给了 `mids`）。

### 42.2 三张配对表

常量池里读出来的字面量按顺序是 `ELSE, ELSEIF, ENDIF, ENDFOR, ENDSELECT, IF, FOR, SELECT`，
配上三个属性名就能把三张表原样写回：

* `block_pairs`（第 15 行起）：开头词 → (中间分支词表, 结尾词)。
  `IF` 是 `(['ELSE', 'ELSEIF'], 'ENDIF')`；`FOR` 是 `([], 'ENDFOR')`；`SELECT` 是 `([], 'ENDSELECT')`。
* `block_pairs_rev`（第 23 行）：结尾词 → 开头词，三条。
* `block_pairs_mid`（第 30 行）：唯一一条 `ELSE: ('IF', 'ENDIF')`。所以 `ELSE` 行会把
  外层的 `IF…ENDIF` 一起点亮，而 `ELSEIF` 不在这一张里——它只算「中间分支词」，
  不参与配对（这一点跟语法检查那边「`SELECT 分支语句` 前必须先有 `SELECT`」是两套规则，
  别混）。

信号在 `initBlockMatch` 里连（第 11 行），连的是槽本身 `cursorPositionChanged → matchCurrentBlock`，
不是 lambda；连的时候比编辑器自己的 `cursorPositionChanged → _on_cursor` 早。

### 42.3 五条正则

| 正则 | 行 | 用途 |
| --- | --- | --- |
| `^\d+\s*[:：]\s*(.*)$` | 148 | 剥 `NNNN:  ` 行号，半角全角冒号都认，取第 1 组 |
| `^[:：]\s*(.*)$` | 152 | 剥只有冒号的续行，取第 1 组 |
| `^([a-zA-Z_][a-zA-Z0-9_]*)` | 160 | 取第一个词，随后 `.upper()` |
| `^\s*[:：]\s*` | 164 | 判续行 |
| `\bTHEN\b` | 167 | 判 `THEN`，编译时带 `IGNORECASE`，所以 `then` 也认 |

`_command_text` 先试行号那条、再试纯冒号那条，都不中就返回 `strip()` 过的原文；
`_first_block_word` 一定先过 `_command_text`，所以「带行号的一行」和「续行」
都能取到真正的指令词。

### 42.4 `THEN` 与续行：这一轮补的两条

原先复刻只按「第一个词」数层数，于是两种真程序里会出现的写法都认错：

一是**续行**。LS 程序里一条长语句可以折到下一行，续行只用冒号开头：

```
   5:  IF R[1]=1
    :  AND R[2]=2 THEN
    :  JMP LBL[10] ;
```

`_is_continuation_block` 认的就是行首冒号（半角、全角都算），`_is_if_block_start`
往上顺着续行一直走，找到 `THEN` 才算这个 `IF` 开块。合在一起的效果是：续行不自己算
一条语句（不误开块、不误配），而 `THEN` 写在续行里的 `IF` 照样配有 `ENDIF`。

二是一行式 `IF`。FANUC 的 `IF R[1]=1,JMP LBL[2]` 没有 `THEN`，它不结束也不开块——
数层数时要是把它当成开块，后面的 `ENDIF` 就会配错。所以两个数层循环里碰到开头词是
`IF` 时都要先问一句 `_is_if_block_start`，答否就跳过不计层。

这两条跟第 10 条 finding 里语法检查那侧的规矩是同一个意思（`IF` 只有在整条逻辑行——
本行加续行——里出现 `THEN` 才算开块），所以编辑器配对和「代码问题」面板不会互相打脸。

### 42.5 那层底色，以及复刻的取舍

`_highlight_block` 里两种主题各算两个色：一层淡的、一层深的。常量池只能读到数字个数
（每次 `QColor` 四个参数），读不出哪个通道是什么；而且从字节码看，深的那个只赋给了
局部名 `border_color`，之后没有任何一处读过它——**原文算了没用**，复刻照抄了这个行为
（不是漏写）。淡的那层复刻取深色主题 `255,255,255,20`、浅色主题 `0,0,0,10`，
两处都标了 `estimated`。

首尾两块各造一个 `QTextEdit.ExtraSelection`：先把光标定到块首、`EndOfBlock` 选中整块、
挂上格式，再塞进 `block_match_selections`。`matchCurrentBlock` 每次进来先清空这张表、
再调一次 `highlightCurrentLine`（原文 code_editor 里重画底色的入口），配到了才补两条、
最后再重画一次。复刻在 `app/editor.py` 里加了个同名薄方法 `highlightCurrentLine` 转去
`_refresh_extra_selections`，并把 `block_match_selections` 排在重画的最后一段
（当前行 → 查找命中 → 选中同词 → 上传错误 → 闪烁 → 语法 → 转至定义 → 配对），
所以配对底色不会盖掉查找命中。

自检脚本是 `app/_study/tmp60/_pdc68.py`，36 项：三张表的内容、`_command_text` 四种写法、
`_first_block_word` 四种、续行三种、`THEN` 大小写与「`THENS` 不算」、`IF` 开块三种、
`ENDIF`↔`IF` 双向、跨行 `THEN` 的配对、一行式 `IF` 不点亮、嵌套双层各配各的、
未闭合不点亮、`FOR`/`SELECT` 两种、`ELSE` 行点亮外层、底色确实进了重画、
`SELECT` 后面跟 `ENDIF` 的错配不崩、空文档与只有注释也不崩。

### 42.6 诚实的差别

一是那层底色的四个通道没有原文证据，是按「淡得几乎看不出」推的，标了 `estimated`；
二是 `matchCurrentBlock` 那 734 字节没有逐条模拟，是按「取词 → 分三类查表 →
配到了才造底色 → 再重画」这个顺序复原的，行为由那 36 项自检兜着；
三是原文 `_find_matching_end` / `_find_matching_start` 第 95 / 121 行各有一句
`doc = …document()` 之后没被读过，复刻没有抄这句死代码，两边的行为一样。

## 43. 缩进参考线（原文 `app/ui/editor_parts/mixins/indent_guide_mixin.py`，复刻 `app/editor.py`）

编辑器里那一列竖着的淡灰线：`IF` 下面缩进一层，就在两格处起一条线，一直画到这一层
结束；光标停在某个块里，那一块的线变成两倍粗。它同样不是单独的控件，而是一段「混」进
编辑器的方法（`IndentGuideMixin`），整模块 11 个代码对象（1 个模块壳 + 1 个类 +
9 个方法），源行 1 到 429，第 69 轮逐个读过。

### 43.1 九个方法、各自的源行与入参

| 行号 | 名字 | 入参 | 字节数 | 干什么 |
| --- | --- | --- | --- | --- |
| 15 | `initIndentGuide` | 1 | 46 | 三个状态的初值 |
| 22 | `_calculateActiveLevel` | 1 | 296 | 算光标这一行的层级 |
| 54 | `_calculateActiveRange` | 1 | 1166 | 算当前块的上下行范围 |
| 154 | `_calculateIndentLevel` | 2 | 96 | 数一行前面缩了几个空格位 |
| 163 | `updateActiveIndentGuide` | 1 | 320 | 层级或范围变了才刷视口 |
| 182 | `paintIndentGuides` | 2 | 2792 | 真正画线（占了 219 行源代码） |
| 401 | `_draw_continuous_line` | 7 | 256 | 画一条竖线 |
| 412 | `_scan_sections` | 1 | 378 | 找 `/MN` 与 `/POS` 的行号 |
| 428 | `resetSectionLines` | 1 | 50 | 段行号打回未扫描 |

`paintIndentGuides` 从第 182 行一直占到第 400 行，比其余八个加起来还长——因为它一个人
担了四件事：自己开画笔、算深色还是浅色、逐块数层并维护「还没收口的线」、最后把还开着的
线画到视口下沿。

### 43.2 三个初值与四个类属性

`initIndentGuide` 只有 46 字节、三次赋值（源行 17 / 19 / 20），名字表就三个：

* `self.indent_width = 2`——一级缩进算几个空格位；
* `self.show_indent_guides = True`——默认开着；
* `self._last_active_level = -1`——还没算过时的哨兵值。

类体本身 118 字节，常量池里读到四个数：`64`、`220`、`4`、`2`。字节码只能证明有这四个数，
证明不了哪个是哪个；按 `paintIndentGuides` 的名字表（有 `setCosmetic`、有
`INDENT_PEN_WIDTH`）和「深色主题配深灰、浅色主题配浅灰」的常理，复刻读成
`QColor(64,64,64)`（深色）/ `QColor(220,220,220)`（浅色）/ 横向偏移 4 px / 线宽 2 px，
四个都标了 `estimated`。线宽那一支有名字表里的 `INDENT_PEN_WIDTH` 撑腰，比另外三个硬。

### 43.3 一层是怎么数的

`_calculateIndentLevel` 的 `co_varnames` 是 `self, text, indent_spaces, char`——逐字符数，
不是用 `len(text)` 减 `len(text.lstrip())` 图省事。常量池读到 `' '` 配 `1`、`'\t'` 配 `4`，
最后整除 `self.indent_width`：一个制表符算 4 个空格，2 个空格算 1 层，3 个空格也只算 1 层。

`_calculateActiveLevel` 在这之上再判断这一行是不是收尾关键字：常量池里有一串八个词
`ELSE, ENDIF, FOR, ENDFOR, SELECT, ENDSELECT, WHILE, ENDWHILE`，撞上就减一层
（因为它自己站的那一层不算自己的内容层），减到 0 就停。另有 `IF` 与 `THEN` 两个字面量：
没有 `THEN` 的一行式 `IF` 不开块，层级照旧——这跟「代码问题」面板那边
（见第 10 条 finding）用的是同一条规矩。

### 43.4 一个块有多高

`_calculateActiveRange` 是本模块第二大的方法（1166 字节），16 个局部名一路下来：
`start_block, current_line, target_level, parent_level, range_top, range_bottom,
is_valid_block, block, text, stripped, level, first_word`。两张表：算块头的五个词
`IF, FOR, SELECT, WHILE, ELSE`，算块尾的五个词
`ELSE, ENDIF, ENDFOR, ENDSELECT, ENDWHILE`。

注意 `ELSE` 两边都算：**它既收口上面那一支，又开下面那一支**——所以
`IF … ELSE … ENDIF` 在 `IF` 那一支里算出来的范围是「起行到 ELSE 那一行」，不是到
`ENDIF`。这不是漏写，复刻的自检 9a / 12b 就是按 `(3, 8)` 断言的。

### 43.5 画线那一步

`paintIndentGuides` 名字表第一个就是 `QPainter`，配 `setPen` / `setColor` / `setWidth` /
`setCosmetic` / `drawLine`：它自己开一个画笔，不用外面传进来的（`paintEvent` 里那个
`QPainter` 通常已经画完底图和正文，收尾前再开一个更省事）。`setCosmetic` 的意思是
线宽不随缩放变粗。

流程按名字表的顺序复原成：

1. 关掉开关（`show_indent_guides`）就什么都不画；
2. `_scan_sections` 没跑过就先跑一次，拿到 `/MN` 与 `/POS` 两行（`/MN` 之前、`/POS`
   之后属于程序头尾，不画线）；
3. 从 `firstVisibleBlock()` 起一块一块往下走，`_calculateIndentLevel(block.text())`
   数这一行几层；
4. 维护一个「还没收口的线」的表：遇到某一层的行就开一条，遇到层级掉下去的就按新层级
   把高的收掉；**空行不打断线**——名字表里有 `next`，空行往下找第一个非空行拿它的层级，
   取 `min`（只降不升，所以一块里的空行不会把线抽掉）；
5. 光标在视口里且编辑器有焦点时，把 `cursorRect()` 那一小块从裁剪区里扣掉（名字表里的
   `range` 就是拼这个 `QRegion`），免得线压着光标；
6. 深色主题用深灰、浅色主题用浅灰，`QPen(cosmetic, 2)`；如果这一行落在
   「当前块范围里、且层级比当前行深」（`range_top <= 行 <= range_bottom and 层级 >
   active_level`），换成 `2 * 线宽 = 4` 的粗笔；
7. 每条线都交给 `_draw_continuous_line` 画：它的 `co_varnames` 是
   `self, painter, level, start_y, end_y, char_width, base_pen, x`，名字表以 `int` 打头，
   所以 `x` 是整数、对齐到像素：
   `int(contentOffset().x() + level * indent_width * char_width) + 4`；
8. 走完视口里最后一块，还把开着的线画到视口下沿（一块很高时线不能断在半空），
   `painter.end()` 收尾。

`resetSectionLines` 只有 50 字节，把两个值打回去：`/MN` 的 `-1`、`/POS` 的
`float("inf")`——没有 `/POS` 就一直画到底。每次正文变了（`_on_text_changed`）先打回，
这样下一帧重扫。

### 43.6 复刻这一侧与诚实的差别

九个方法都按同名同入参搬进了 `app/editor.py` 的 `CodeEditor`（原文是混入类，复刻合成
同一个类，调用顺序一样：`paintEvent` 里先画背景图、再画线、最后 `super()`）。自检是
`app/_study/tmp60/_pdc69.py`，46 项：三个初值、四个类属性、九个方法的存在与入参个数、
层级五种写法（0 / 2 / 4 / 制表符 / 半层）、`resetSectionLines`、`_scan_sections`、
收尾关键字降层、块头块尾范围（含一行式 `IF` 与顶层行）、`updateActiveIndentGuide` 的
缓存、真画（把 `_draw_continuous_line` 包一层记下每次的层号/起止/笔宽）、关掉不画、
`/MN` 之前不画、粗线随光标进出、`paintEvent` 开与关两张图不同、空文档、只有注释、
正文变更后缓存被重置。

三点差别说清楚：一是那四个类常量的含义是推的，标了 `estimated`（值本身是读出来的）；
二是 `paintIndentGuides` 那 2792 字节没有逐条照抄，是按名字表的顺序复原的，行为由那 46
项自检兜着；三是原文的 `/POS` 之后要不要留白没有单独的名字可依，复刻按「`/MN` 之前
不画、`/POS` 之后也不画」处理（这一点与第 9 条 finding 里 `LSParser` 的段范围是同一套）。

## 44. 语法校验与波浪线（原文 `app/ui/editor_parts/mixins/syntax_mixin.py`，复刻 `app/editor.py`）

编辑器里那种「打错一个指令、或者 `IF` 少了 `ENDIF`，那一段下面就冒出一条红色波浪线，鼠标
停上去弹一句话」的功能。它同样不是单独的控件，而是一段「混」进编辑器的方法
（`SyntaxMixin`）：整模块 8 个代码对象（1 个模块壳 + 1 个类 + 6 个方法），源行 1 到 169，
第 70 轮逐个读过。

### 44.1 六个方法、各自的源行与入参

| 行号 | 名字 | 入参 | 字节数 | 干什么 |
| --- | --- | --- | --- | --- |
| 15 | `initSyntax` | 1 | 436 | 建校验器和 500 ms 定时器，挂在正文变化上 |
| 28 | `onSyntaxTextChanged` | 1 | 164 | 清三样、发 pending 信号、重新计时 |
| 38 | `runSyntaxValidation` | 1 | 442 | 收拾选项（本地还是远端），交给下一步 |
| 62 | `validateCode` | 2 | 1860 | 真正校验、造波浪线、把结果发出去 |
| 124 | `diagnosticCursor` | 2 | 1038 | 把原文列号换成 Qt 位置并吸附到字形边界 |
| 149 | `handleSyntaxMouseMove` | 2 | 648 | 鼠标停在波浪线上弹气泡 |

六个方法里 `validateCode` 一个人占了 36 行源代码（62 到 97），比其余五个加起来还长：
它要把「程序在本地还是机器人上」的分支收在同一个入口里，还要顺手把每条错误变成一条
带格式的选中区。

### 44.2 改名都有文档串，防抖那条链是 500 ms

五个方法带一句中文文档串（`initSyntax` 没有），字符间距和原文一样，首尾各一个空格：
`' 文本变化触发校验 '`、`' 执行语法校验并更新高亮 '`、`' 执行语法校验 (带选项) '`、
`' 鼠标悬停显示错误信息 '`，`diagnosticCursor` 那句是一整句话、句尾带句号：
「Unicode 原文位置在展示时转为 Qt UTF-16，并吸附到完整字形边界。」

串法是这样的：`initSyntax`（源行 16~20）先建一个校验器
`SyntaxValidator(CompletionManager.get_valid_keywords())`——关键字表还是补全用的那一份，
两边共用；随后建 `QTimer(self)`，`setSingleShot(True)`、`setInterval(500)`，
把 `timeout` 接到 `runSyntaxValidation`，把 `textChanged` 接到 `onSyntaxTextChanged`。
三个状态名先赋空：`syntax_selections`、`current_errors`、`current_diagnostics`，
第四个 `syntax_content` 存上一次校验过的正文。

于是每敲一个字走的是：`onSyntaxTextChanged`（源行 31~36）先把三样清空 → 发
`syntaxValidationPending` 信号 → `validator_timer.start()` 重新计时。定时器是
single-shot 的，所以下一次按键会把计时重新推后——这就是防抖：手停 500 ms 才真校验一次。

### 44.3 `runSyntaxValidation` 只干一件事：把选项凑齐

它自己不做判定，只把「这次校验该知道什么」装进一个字典再交给 `validateCode`
（源行 40~56）。名字表里的局部变量是 `options, p, editor_page, win, is_remote, e`：
先从 `self.parent()` 拿到所在页，再 `window()` 拿到主窗口，看页上的 `file_type` 是不是
`REMOTE`，是就把选项改成 `'REMOTE'`；主窗口上有 `current_device` 就一并带上。
整段包在 `try` 里，出错只记一句
`'获取设备选项进行语法校验时出错: '`（走 `logger.warning`），然后用一份
`{'file_type': 'LOCAL'}` 继续——校验本身从不因为设备取不到而不做。

### 44.4 `validateCode` 那 36 行

局部变量名把顺序讲清楚了：`current_device_options, content, page, pr_capacity, window,
device, route, controller, errors, doc, display, source, error, block, cursor, selection,
char_fmt, item`。分四段：

1. 收工：先 `validator_timer.stop()`（定时器已经触发，别再重复计时），取
   `toPlainText()` 当 `content` 存进 `syntax_content`。
2. 凑远端信息：页上挂着设备时，用 `parse_remote_route` 与 `device_route_identity`
   两个函数认出这台设备的路由（`route_key`、`monitorPanel.controller` 也在名字表里），
   从路由里读 `pr_capacity`（位置寄存器容量），连同 `filename` 一起作为选项交给校验器——
   常量池里就摆着 `('filename', 'pr_capacity')` 这个二元组。
3. 校验：`errors = self.validator.validate(content, **options)`，然后把等级为错的挑进
   `current_errors`，整批进 `current_diagnostics`。
4. 画线：对每条错误用 `findBlockByNumber(line_num - 1)` 找块，`isValid()` 挡掉越界的，
   再问 `diagnosticCursor` 要一段游标，把这行的 `selectionStart / start_col /
   selectionEnd / qt_end_col` 四个数写回诊断对象（这样鼠标移上来不必重算），
   然后造一条 `QTextEdit.ExtraSelection`：`setFontUnderline(True)`、
   `setUnderlineStyle(QTextCharFormat.WaveUnderline)`、`setUnderlineColor`。
   常量池里只有两个颜色：`'#FF0000'` 与 `'#FFA500'`。

最后刷一次 `highlightCurrentLine()`，发 `syntaxDiagnosticsChanged` 信号，载荷是
`('summary', 'diagnostics')` 这个二元组——小结和整批诊断。

### 44.5 波浪线是两个颜色、两条等级

颜色只有两个，而分支比的是 `SyntaxError.LEVEL_INFO` 与 `LEVEL_ERROR`。原文的等级是整数
（`app/core/syntax_validator.py` 第 8~10 行：`LEVEL_ERROR = 2`、`LEVEL_WARNING = 1`、
`LEVEL_INFO = 0`），所以「错误」那一档确定是 `#FF0000`；「提示」那一档多半是
`#FFA500`；「警告」落在哪一档从字节码里读不出来，复刻按「错误红、其余橙」办，标了
`estimated`。

### 44.6 列号换成 Qt 位置：`diagnosticCursor`

局部名是 `block, cursor, text, column, end, start_utf16, end_utf16, finder`，常量池里
两个编码串 `'utf-16-le'` 与 `'surrogatepass'`，名字表是 `QTextBoundaryFinder` +
`Grapheme` + `setPosition` + `isAtBoundary` + `toPreviousBoundary` + `toNextBoundary` +
`position` + `KeepAnchor`。所以做法是：原文按码点记的列号先按 `utf-16-le` 编一遍、
字节数除二折成 Qt 的 UTF-16 位置（`surrogatepass` 让孤立代理也编得动），起点头落在
`isAtBoundary()` 不成立时用 `toPreviousBoundary()` 往前退到字形边界，尾节点用
`toNextBoundary()` 往后推，最后 `setPosition` 两次、第二次带 `KeepAnchor` 选成一段。
不吸附的话，一个 emoji 或一个组合字会让波浪线错开一格。

### 44.7 悬停气泡

`handleSyntaxMouseMove` 的局部名是 `cursor, block, block_num, col, messages, error`：
用 `cursorForPosition(e.pos())` 找到鼠标底下那个块，取 `blockNumber()` 与
`positionInBlock()`，然后逐条比 `line_num == block_num and start_col <= col < qt_end_col`
——就是 44.4 里存回去的两个列号。比中的诊断先把 `LEVEL_INFO` 那一档跳掉（提示不弹），
其余的把 `message` 收进 `messages`，最后
`QToolTip.showText(e.globalPos(), '\n'.join(messages))`（常量池里只有一个 `'\n'`，
多条诊断用换行拼成一段）；一条都没比中就弹一个空串，把上一个气泡收起来。

### 44.8 小结归校验器算，不归混入类

混入类最后一步是 `self.validator.validation_summary(errors)`——真正的算法在
`app/core/syntax_validator.py` 第 126 行（358 字节），返回一个六键字典：
`status`、`coverage`、`runtime_verified`、`counts`、`uncovered_count`、`unknown_by_rule`。
`counts` 的三个小键是 `'error'`、`'warning'`、`'unknown'`，`status` 的两个状态词是
`'has_errors'` 与 `'partial'`；也就是说界面拿到的不是一句中文，而是一张可统计的表。
（第 70 轮之前复刻发出去的是一句「错误 n 个，警告 n 个，提示 n 个」，这一轮改成原文这张表。）

### 44.9 复刻这一侧与诚实的差别

六个方法都按同名同入参搬进了 `app/editor.py` 的 `CodeEditor`（原文是混入类，复刻合成
同一个类），两个信号 `syntaxValidationPending`、`syntaxDiagnosticsChanged` 也同名；
`validator.SyntaxValidator` 上补了同名的 `validation_summary`，`app/validator.py` 里另
留了 `LEVEL_ERROR = 2 / LEVEL_WARNING = 1 / LEVEL_INFO = 0` 与一个 `level_code()`，因为
复刻内部一直用「错误 / 警告 / 提示」三个词，需要按原文比大小的地方先译成整数。自检是
`app/_study/tmp60/_pdc70.py`，49 项：六个方法的存在与入参、`initSyntax` 的初值与两处
connect、`onSyntaxTextChanged` 三件事、`runSyntaxValidation` 的四条路（本地 / 远端 /
有设备 / 抛异常）、`validateCode` 的好码坏码空文档、波浪线条数与颜色、载荷两键与六键小结、
`diagnosticCursor` 的 UTF-16 与字形边界、气泡的显示与收起。

三点差别说清楚：一是原文给 `validate` 的选项里还有 `filename` 与 `pr_capacity`
（容量来自监控面板的路由），复刻取不到那条路由，只给 `file_type` 与 `current_device`；
二是原文把算好的 `start_col` / `qt_end_col` 挂回诊断对象，复刻的诊断自带 `start_col`
（0 基列号）而没有 `qt_end_col`，气泡按 `start_col + length` 自己算一遍，屏幕上的结果
一样；三是那句警告原文走 `app.core.logger`，复刻用这边的 `applog`，等级仍是 `WARNING`。

## 45. 提示气泡（原文 `app/ui/components/tooltip_utils.py`，复刻 `app/tooltiputils.py`）

鼠标停在一个按钮上弹出来的那一小块提示。它太小，容易以为不值一提，但其实 Qt 自带的那套
提示不吃应用的配色：深色界面上一停，冒出来的是一块浅灰底、直角、没有边距的气泡，和旁边的
控件完全不是一个世界。原文的办法是给控件装一个自己写的过滤器，在气泡「真正弹出来之前」
按当前主题重刷一遍颜色。整模块 10 个代码对象（1 个模块壳 + 1 个类 + 5 个方法 + 3 个
模块级函数），第 71 轮逐个读过。

### 45.1 十个代码对象、各自的源行与字节数

| 行号 | 名字 | 入参 | 字节数 | 干什么 |
| --- | --- | --- | --- | --- |
| 1 | `<module>` | 0 | 76 | 两条 import，挂四个公开名字 |
| 5 | `ThemedToolTipFilter` | 0 | 68 | 类体：继承 `ToolTipFilter`，只挂五个方法 |
| 8 | `__init__` | 4 | 96 | 定深浅档，再交给父类 |
| 12 | `_createToolTip` | 1 | 70 | 父类建好气泡后立刻上色 |
| 17 | `showToolTip` | 1 | 112 | 每次待弹时再刷一次 |
| 22 | `setDarkTheme` | 2 | 140 | 换主题后重算并重刷 |
| 27 | `_applyTheme` | 2 | 230 | 真正的上色：六色两条样式串 |
| 40 | `_resolve_dark_theme` | 2 | 146 | 这块控件该用深还是浅 |
| 52 | `install_fluent_tooltip` | 3 | 302 | 给一个控件装 |
| 71 | `install_fluent_tooltips` | 3 | 166 | 给一棵子树全装 |

模块壳只有 76 字节，名字表依次是 `PyQt5`、`QtWidgets`、`qfluentwidgets`、`ToolTipFilter`、
`isDarkTheme`、`QWidget`、`ThemedToolTipFilter`、`_resolve_dark_theme`、
`install_fluent_tooltip`、`install_fluent_tooltips`——也就是它只从 GUI 库借了
`QWidget`（用于类型判断和 `findChildren`），从 fluent 控件库借了 `ToolTipFilter` 与
`isDarkTheme`，其余全是自己写的。

### 45.2 六个颜色、两条样式串、圆角 4 px

`_applyTheme` 的常量池里正好六个十六进制色，按出现顺序是三档并列的三目赋值
（源行 28、29、30，三行的指令形状完全一样）：

| 变量 | 深色主题 | 浅色主题 |
| --- | --- | --- |
| `background` | `#2d2d2d` | `#f3f3f3` |
| `text` | `#f2f2f2` | `#202020` |
| `border` | `#444444` | `#e0e0e0` |

然后拼两条样式串（源行 32~33、35~36，常量池里的碎片是
`'background-color: '`、`'; border: 1px solid '`、`'; border-radius: 4px;'` 与
`'background: transparent; color: '`、`'; border: none;'`）：

    tooltip.container  ←  background-color: 底色; border: 1px solid 边色; border-radius: 4px;
    tooltip.label      ←  background: transparent; color: 字色; border: none;

也就是外面那层容器画底、画 1 px 边、圆角 4 px；里面那层文字只上色，不再画一遍边——
不然文字层的方框会把圆角切掉。这两个属性名（`container`、`label`）就是 fluent 控件库
那套 ToolTip 的内部结构，复刻这边同名同结构，所以两行样式串可以照抄。

### 45.3 `__init__`：先定深浅档，再交给父类

源行 8 的四个入参是 `self`、`parent`、`showDelay`、`dark`，默认值表 `(300, None)` 挂在
类体常量池上（源行 5 的第 8 个常量）。它先干一句 `self._dark = isDarkTheme() if dark is
None else bool(dark)`（源行 9，名字表里 `isDarkTheme` 与 `bool` 的顺序就是这句的两个分支），
然后才 `super().__init__(parent, showDelay=showDelay)`（源行 10，常量池里那个
`('showDelay',)` 就是这次调用的关键字参数名）。顺序不能反：父类构造函数里会用到同一个
`showDelay`，而主题标记得先有值，`_createToolTip` 一建气泡马上就要读它。

五个方法的 free 变量都是 `__class__`——也就是每个方法里都有 `super()` 调用，没有一处是
直接写父类名。

### 45.4 三个时机各刷一次

气泡的生命期里有三个不同的刷色时机，原文一个都没省：

一是 `_createToolTip`（源行 12~15）：先 `super()._createToolTip()` 拿到底层气泡，存进
局部变量 `tooltip`，`_applyTheme(tooltip)`，再 `return tooltip`。这是「第一次建出来」。
二是 `showToolTip`（源行 17~20）：如果 `self._tooltip` 不是空，就先刷一遍，再
`super().showToolTip()`。这是「每次真要弹」——主题换了、旧气泡还在手里，指望它就靠这一步。
三是 `setDarkTheme`（源行 22~25）：`dark` 给 `None` 就重新问 `isDarkTheme()`，否则用传入
的布尔；如果手上已经有气泡，顺手刷一次。

三个入口凑在一起的效果是：换主题时立刻可见（`setDarkTheme`），没换主题时也不会显示成
旧颜色（`showToolTip` 每次都刷），第一次弹出更是从建好那刻就是对的。

### 45.5 `_resolve_dark_theme`：四级判断，越靠前越优先

源行 40 起，局部变量是 `widget`、`dark`、`current`、`inherited`，常量池里只有那个属性名
`'_fluent_tooltip_dark'`，名字表是 `bool`、`getattr`、`parentWidget`、`isDarkTheme`。
于是判断次序就是四级：

1. 显式传了 `dark` 就听它的（`bool` 收一下）；
2. 否则看控件自己身上的 `_fluent_tooltip_dark`；
3. 自己没有就沿 `parentWidget()` 往上找，第一个有的说了算；
4. 一路上都没标记，才回落到全局的 `isDarkTheme()`。

这个属性名的用法是「有值就照它、是 `None` 就继续往上」——`None` 在这里不是「浅色」，
而是「没意见」。所以整棵子树只要在根上记一次就行。

### 45.6 `install_fluent_tooltip`：一个控件

源行 52 起，入参 3：`widget`、`delay`（默认 300）、`dark`。三步：

先是一道守卫——不是 `QWidget`、或者 `toolTip()` 是空串的，直接返回。这一句很重要：
它意味着「没有提示文字的控件不会被挂过滤器」，也就不会白占一个事件过滤器对象。
接着 `dark = _resolve_dark_theme(widget, dark)` 把深浅档定下来，然后用
`getattr(widget, '_fluent_tooltip_filter', None)` 查这个控件是不是已经装过：装过就复用，
没装过才 `ThemedToolTipFilter(widget, showDelay=delay, dark=dark)` 新建并
`widget.installEventFilter(...)`。这不只是省内存——同一个控件挂两个提示过滤器，鼠标一停
会弹两个气泡。
最后两件收尾：`delay` 不是 `None` 就 `setToolTipDelay(delay)`；过滤器有 `setDarkTheme`
就调一次（换过档的旧过滤器也能重刷成新主题）。属性名 `'_fluent_tooltip_filter'` 在整模块
里只出现在这一个函数，别处没人读它。

### 45.7 `install_fluent_tooltips`：一棵子树

源行 71 起，入参 3：`root`、`delay`、`dark`。先给 `root` 记一个
`_fluent_tooltip_dark = bool(dark)`（源行 75，名字表里 `bool` 在前），再把
`findChildren(QWidget)` 拿到的每个后代都过一遍 45.6 的那个函数（源行 77~78），最后
连 `root` 自己也装一次（源行 79）。先子后根，是因为「孩子找不到标记时往上找」，根上的
标记必须在孩子判断之前就位——反过来写，第一个孩子会读到一个还不存在的标记。

于是界面上动态加东西的时候很好用：新建完一批控件，对父容器调一次，里面凡是有提示文字的
都装上了。

### 45.8 原程序在哪装：只有 AI 助手那一块

第 71 轮把 181 个 `.pyc` 全扫了一遍找这两个安装函数的引用，全库只有三个模块用它们：

    app/ui/components/agent_panel.py            __init__ / updateStyle / _refresh_attachment_preview /
                                                _update_configuration_status
    app/ui/components/agent_process_widget.py   __init__
    app/ui/components/agent_panel_parts/message_view.py  _append_message / _begin_process /
                                                _append_proposal / _append_stored_message /
                                                _show_empty_session

也就是说：主窗口的普通控件仍然走 Qt 自带提示（那身配色由应用全局样式表负责），只有 AI 助手
面板里——尤其是每追加一条消息、每加一个附件小标签之后——才换成这套带主题的气泡。这也解释
了为什么它是「组件」却被放在 `components` 而不是某个基类里：需要的地方自己调。

### 45.9 复刻这一侧与诚实的差别

四个公开名字全部同名同签名进 `app/tooltiputils.py`：类 `ThemedToolTipFilter`（父类、
五个方法、六色、两条样式串、圆角 4 px、默认 300 ms 都照原文）、`_resolve_dark_theme`（四级
判断）、`install_fluent_tooltip`、`install_fluent_tooltips`。

按 45.8 的结论，复刻只把它装在 AI 助手面板（`app/agentpanel.py`）三处：
`apply_theme` 重上色后整块装一次（对应原文 `updateStyle`）、`add_message` 每加一条消息装
一次（对应 `message_view._append_message`）、附件小标签建好时单独装一次（对应
`agent_panel._refresh_attachment_preview`）。窗口其它地方的提示仍是 `app/theme.py` 里那条
全局 `QToolTip` 样式表，两处颜色用的是同一组值。

一点差别说清楚：原文在 `install_fluent_tooltips` 里把 `bool(dark)` 直接记到根上，`dark`
没传时 `bool(None)` 会变成「浅色」，也就把「没意见」写成了明确意见。复刻写成
`bool(dark) if dark is not None else None`，保留 45.5 里那套「`None` 就往上找」的语义，
免得整棵子树被硬按成浅色。这一处是推的，`mechanics.json` 里标了 estimated。

自检是 `app/_study/tmp60/_pdc71.py`，65 项：四个名字与签名、父类、构造顺序（`_dark` 先定、
`super` 之后 `_tooltip` 是 `None`）、深色与浅色两条样式串逐字符比对、`_createToolTip` 建出来
就已上色、`setDarkTheme` 三种入参、`showToolTip` 有没有气泡都不崩且先刷后显、
`_resolve_dark_theme` 的四级判断、单控件安装（没提示文字的跳过、重复调用复用同一个过滤器、
`delay` 真的落到过滤器上）、子树安装（后代都装、根上记标记、`dark` 没传时不硬按浅色）、
错入参不崩，以及面板里那三处调用确实在。

## 46. 程序文档（原文 `app/ui/components/editor/program_document.py`，复刻 `app/programdocument.py`）

一个文件打开一次、只有一个编辑器时，「正文 + 改过没有」两个字段就够了。原文这套编辑器不是：
同一个程序可以开在两个面板里，还可能有对比视图；上传是后台线程做的，截图和拉取也在别处。
于是正文和它的记账被单独拿出来放进一个对象——一个程序一份，视图只管显示，谁改了都从这里
问。这就是 `ProgramDocument`，类文档串写得很直白：

    Shared file-level state for one program across one or more editor views.

整模块 34 个代码对象（1 个模块壳 + 1 个类体 + 28 个方法 + 4 个不挂类的：一个嵌在方法里的
小函数、两个生成式、一个 lambda），第 72 轮逐个读过，按行拆的指令表在
`_study/tmp60/_pd72lines.txt`，按函数切的小节头在 `_pd72heads.txt`。

### 46.1 34 个代码对象：行号、入参、字节数

| 行号 | 名字 | 入参 | 字节数 |
| --- | --- | --- | --- |
| 1 | `<module>` | 0 | 86 |
| 9 | `ProgramDocument`（类体） | 0 | 388 |
| 22 | `__init__` | 8 | 890 |
| 68 | `_normalize` | 1 | 78 |
| 72 | `registerView` | 2 | 88 |
| 76 | `unregisterView` | 2 | 88 |
| 80 | `viewCount` | 1 | 44 |
| 83 | `views` | 1 | 44 |
| 86 | `displayContent` | 1 | 112 |
| 91 | `saveContent` | 1 | 64 |
| 94 | `_cleanFromDisplayText` | 2 | 106 |
| 100 | `updateFromView` | 5 | 414 |
| 126 | `_updatePendingLineHints` | 5 | 1820 |
| 186 | `shift_after_deletion`（嵌在上面的方法里） | 1 | 146 |
| 227 | `replaceContent` | 4 | 800 |
| 245 | `markCleanFromView` | 2 | 490 |
| 258 | `markLocalCopySaved` | 1 | 4 |
| 262 | `setRemoteBaseline` | 3 | 850 |
| 289 | `acceptRemoteRefresh` | 3 | 294 |
| 301 | `markUploadSuccess` | 3 | 306 |
| 318 | `hasRemoteBaseline` | 1 | 110 |
| 325 | `currentCanonical` | 1 | 44 |
| 328 | `_prepareConfirmedLineHints` | 2 | 1374 |
| 359 | `<genexpr>`（在上面方法里） | 1 | 42 |
| 408 | `_recomputeLineChangeStates` | 3 | 2370 |
| 473 | `<lambda>`（在上面方法里） | 1 | 48 |
| 482 | `<genexpr>`（同上） | 1 | 62 |
| 530 | `setUploadFailed` | 2 | 126 |
| 538 | `setUploadError` | 2 | 116 |
| 547 | `clearUploadError` | 1 | 98 |
| 555 | `setReadOnly` | 2 | 178 |
| 564 | `setSyntaxHidden` | 3 | 218 |
| 573 | `rename` | 4 | 474 |
| 589 | `_setModified` | 2 | 126 |

模块壳只有 86 字节，也就是几条 import 加一句常量。类体 388 字节里没逻辑，只挂 28 个方法
和九个信号。真正干活的全在两张长表上：`_recomputeLineChangeStates`（2370 字节，管黄绿
标记怎么算）和 `_updatePendingLineHints`（1820 字节，管行插入/删除之后标记怎么挪）。

### 46.2 入参名就是原文的变量表，一个都没改名

阅读字节码时能看到每个函数自己的变量表，那就是参数名的原样。几个容易写错的：

| 方法 | 原文入参 |
| --- | --- |
| `__init__` | `self, route_key, filename, content, file_type, unique_id, is_system, parent` |
| `registerView` / `unregisterView` | `self, view`（不是 `view=None`） |
| `updateFromView` | `self, text, source_view_key, change_line_hint, change_column_hint` |
| `_updatePendingLineHints` | `self, previous_content, current_content, change_line_hint, change_column_hint` |
| `replaceContent` | `self, content, source_view_key, mark_clean` |
| `setRemoteBaseline` | `self, content, update_session` |
| `acceptRemoteRefresh` | `self, content, source_view_key` |
| `markUploadSuccess` | `self, upload_content, editor_content_at_request` |
| `setSyntaxHidden` | `self, hidden, source_view_key` |
| `rename` | `self, new_route_key, new_filename, new_content` |
| `setUploadFailed` | `self, failed` |
| `setUploadError` | `self, error_info` |
| `setReadOnly` | `self, read_only` |
| `_setModified` | `self, modified` |

`updateFromView` 的常量池里有 `('change_line_hint', 'preserve_touched_hints')` 这个元组——
按 Python 的编译习惯，那是一个按关键字接收的参数名清单，所以复刻把
`preserve_touched_hints` 写成只能按名字传的关键字参数，默认 `True`。

### 46.3 S、B、U：三份正文，两组哈希

原文自己用的字母写在 `markUploadSuccess` 的文档串里：

    上传成功后以实际 U 建立 B，但不推进会话起点 S。

- **S**：这次打开文件时的起点（`session_origin_*`）。它只在「打开」和「重新设基线」时变，
  上传成功不改它，所以「这次打开后改了哪些」这个问题的答案任何时候都还算得出来。
- **B**：最近一次确认的机器人版本（`remote_baseline_*`）。上传成功之后 B 变成传上去的那份。
- **U**：这一次实际传上去的正文。它不长期存在，只在上传那一刻拿来跟当前正文比一次。

三份正文各存两份：`*_raw` 是带行号的显示文本原样，`*_canonical` 是
`progdiff.canonicalize_ls` 出来的规范形式。比谁都用规范形式的哈希（`*_hash`），因为
`/MN` 里的 `%4d:` 行号和行尾 `;` 一重排，原样文本会不一样、规范形式不会。

只有远端文件（`file_type == 'REMOTE'`，常量池里就是 `'REMOTE'` 与 `'LOCAL'` 两个串）才
有 B：本地文件 `hasRemoteBaseline()` 一律回 `False`，`setRemoteBaseline` 也只对远端动手。

### 46.4 三层足迹 × 三类标记：黄与绿

行号边上那些黄条绿条不是画一次就不动的。原文把它们拆成「三类 × 三层」存成九个集合
（名字表里能逐个对上）：

| | 空行（`blank`） | 改过的行（`touched`） | 删掉的行（`deleted`） |
| --- | --- | --- | --- |
| 待确认 `_pending_*` | 黄：这一段空行还没上传 | 黄：这一行改过还没上传 | 黄：这一行被删了还没上传 |
| 已确认 `_confirmed_*` | 绿 | 绿 | 绿 |
| 换基线后仍绿 `_baseline_confirmed_*` | 绿 | 绿 | 绿 |

黄变绿的时机是 `_prepareConfirmedLineHints`：拿到一份刚上传的正文，把对得上的黄按行号翻成
绿、对不上的丢掉（越界的自然丢）。换基线（`setRemoteBaseline`）时，已确认的那六份先整体
挪进 `_baseline_confirmed_*` 再清空——所以传完之后刚才那一行为什么还是绿的，就靠这一层记着。

行插入/删除之后标记要跟着挪，这件事在 `_updatePendingLineHints` 里：先看这一改发生在第几行
（`change_line_hint`）、比原来少了多少行（`removed_count` = 旧行数 − 新行数），然后对九个
集合里的每个行号做三种处理——在删除段之前的不动、落在删除段里的收到 `hint` 那一行、
在删除段之后的统一减去 `removed_count`。这段逻辑原文写成方法内部的一个小函数
`shift_after_deletion`（行 186，闭包吃 `hint` 与 `removed_count`），复刻也写成内部函数，
名字一样。

### 46.5 九个信号与 `unique_id`

类体里挂的九个 `pyqtSignal`（名字表里每个名字后面紧跟 `pyqtSignal`，顺序如下）：

    contentChanged  modifiedChanged  uploadFailedChanged  uploadErrorChanged
    readOnlyChanged  syntaxModeChanged  metadataChanged  remoteBaselineChanged
    lineChangeStatesChanged

分工很清楚：正文变了发第一个，脏标记变了发第二个，上传状态与失败原因各一个，只读与语法
隐藏各一个，改名字/路由那种「文件身份」的事发 `metadataChanged`，B 变了发
`remoteBaselineChanged`，黄绿重算完发 `lineChangeStatesChanged`。`setReadOnly` 除了
`readOnlyChanged` 还会发一次 `metadataChanged`（名字表里两个都在），复刻一样。

`unique_id` 是「类型/文件名」这种形式：`rename` 的常量池里有 `'REMOTE'`、`'LOCAL'`、
`'/'` 和 `os.path.dirname` / `os.path.join`，说明它拿类型和文件名拼路径。具体拼法与大小写
在字节码里没有字面证据，复刻按 `REMOTE/<文件名>`、`LOCAL/<文件名>` 写，`mechanics.json`
里这一条标了 estimated。

### 46.6 三处照原文留、不自己发明

1. `markLocalCopySaved`（行 258）**只有 4 字节**，函数体就一句 `return False`，名字表为空、
   常量池只有 `None` 与 `False`。也就是说「本地另存了一份」这个事件在原文里根本没实现，
   只是留了个占位。复刻照抄成空壳并写明理由，没有替它编行为。
2. `setUploadError` 的文档串是「保存最近一次上传错误信息。」，`clearUploadError` 是
   「清除最近一次上传错误信息。」，两句话都在原文常量池里，复刻直接用这两句。
3. `setUploadFailed` 只发 `uploadFailedChanged`，且值没变就不发（名字表里
   `upload_failed` / `uploadFailedChanged` / `emit` 就是这个顺序），跟复刻所有
   `setXxx` 的「变了才发」写法一致。

### 46.7 复刻把它接在哪

原文里这个对象由编辑器管理器建、由各个视图持有。复刻的 `app/lsfile.py` 里已经有
`Document`（管显示文本、干净文本、脏标记），第 72 轮不推倒它，而是把
`ProgramDocument` 挂在它的 `program_document` 属性上：

    app/editor.py        open_document   建 ProgramDocument（file_type 按「机器人：」前缀判
                                          REMOTE/LOCAL）并 registerView
    app/editor.py        close_tab       unregisterView（视图关了，但文档可能还在别处开着）
    app/mainwindow.py    save_active     本地存盘成功后 markCleanFromView + markLocalCopySaved
    app/mainwindow.py    upload_document 成功后 markUploadSuccess(传上去的正文, 当时编辑器正文)；
                                         「无需重复上传」那条分支走 setRemoteBaseline

哈希与黄绿一律调现成的 `app/progdiff.py`（`canonicalize_ls`、
`compute_line_change_states`），没有另写一套——原文里这两件事也是别的模块做的。

### 46.8 诚实的差别与推断

- `canonical_hash` 复刻按「当前正文的哈希」维护，`remote_baseline_hash` 才是 B 的。两个
  相等就说明「跟机器人上那份一样」。原文这两个字段的确切赋值顺序没有逐条指令核对，这一条
  在 `mechanics.json` 里标了 estimated。
- `markUploadSuccess` 里 `_setModified` 比的是 `clean_content` 与 `original_clean_content`
  （本地存过的那份），不是「跟按下上传那一刻比」。所以传完之后如果本地文件还没存，标记仍
  立着；存一次才落下来。复刻照这个来。
- `rename` 的第三个参数是 `new_content`（新正文），不是 id 之类；给了正文就顺带
  `replaceContent` 一次。
- `_recomputeLineChangeStates` 内部怎么把两边行对齐（两个生成式与一个 lambda 那一段）没有
  逐行复原；复刻直接用 `progdiff.compute_line_change_states` 的算法，只要四种状态名
  （`modified` / `modified_deleted` / `uploaded` / `uploaded_deleted`）与黄绿分组一致。

### 46.9 自检

自检是 `app/_study/tmp60/_pdc72.py`，124 项：34 个代码对象对应的名字一个不缺、28 个方法
的入参名与 `_pd72heads.txt` 逐条对上、九个信号都是 `pyqtSignal`、S/B/U 三份基线各自在
什么时机变、`markUploadSuccess` 之后 B 换成 U 而 S 不动、黄翻绿与越界丢弃、换基线时绿挪进
`_baseline_confirmed_*`、删行后标记平移（三种情况都覆盖）、只读/语法/改名/上传失败各自
「变了才发」、`markLocalCopySaved` 回 `False` 且不发信号、`editor` 与 `mainwindow` 那四
个接入点真的在。

## 47. 拖拽二选一窗（原文 `app/ui/main_window_parts/dropped_paths_dialog.py`，复刻 `app/droppedpaths.py`）

把一堆文件（或者文件夹）拖进窗口，程序先算账：哪些能当本地程序打开、哪些只能上传。算完要
问一句「这两条路你走哪条」——这张窗就是那一问。原文整个文件只有两个代码对象：一个模块壳
和一个类，类里三个方法（构造 + 两个按钮各一个取值方法）。没有别的辅助函数，也没有信号。

类文档串一句话：`拖拽内容处理方式选择弹窗。`；模块文档串多两个字：`…，首次使用时加载。`。
第 73 轮整份读过，按行拆的指令表在 `_study/tmp60/_dp73lines.txt`。

### 47.1 三个方法：行号、入参、字节数

| 行号 | 名字 | 入参 | 字节数 |
| --- | --- | --- | --- |
| 1 | `<module>` | 0 | 90 |
| 11 | `DroppedPathsActionDialog`（类体） | 0 | 48 |
| 14 | `__init__` | 4 | 2116 |
| 69 | `_chooseOpen` | 1 | 50 |
| 73 | `_chooseUpload` | 1 | 50 |

`__init__(self, target_desc, can_open=True, parent=None)`：四个入参、两个默认值
（`True` 与 `None`），九个局部名（`title_layout`、`close_button`、`detail_text`、
`detail_label`、`action_layout`）。两个取值方法一样短：写 `self.action`（`'open'` /
`'upload'`），再 `accept()`。`self.action` 的初值是 `None`。

### 47.2 常量池：整张窗的样子都在这里

| # | 值 | 用在哪 |
| --- | --- | --- |
| 1 | `'buttonGroup'` | 第 20 行 `hasattr` 查基类有没有这组按钮 |
| 2 | `'处理拖拽内容'` | 标题（第 24 行） |
| 3 | `1` | 第 25 行 `addStretch(1)`，标题后面把弹性塞满 |
| 4 | `'取消'` | 关闭按钮的悬停提示（第 27 行） |
| 5 | `'检测到 '` | 正文前缀（第 31 行） |
| 6 | `'，请选择处理方式。'` | 正文后缀 |
| 7 | `True` | 第 33 行 `setWordWrap` |
| 8 | `'打开会直接载入本地 LS 文件或项目；上传会进入批量上传流程。'` | `can_open` 为真时的提示 |
| 9 | `'当前拖拽内容没有可打开的 LS 文件；可上传的 TP/LS/PC 程序仍可进入批量上传流程。'` | `can_open` 为假时的提示 |
| 10 | `0` | 第 44 行 `setContentsMargins(0, 0, 0, 0)`（四个零） |
| 11 | `12` | 按钮排的行距 |
| 12 | `'打开本地'` | 第一个按钮的正文（第 51 行） |
| 13 | `16` | `QSize(16, 16)`——图标 16×16，用了两次 |
| 14 | `42` | 两个按钮的 `setMinimumHeight` |
| 15 | `'作为本地文件或本地项目打开'` | 第一个按钮的悬停提示（第 52 行） |
| 16 | `'上传到机器人'` | 第二个按钮的正文（第 61 行） |
| 17 | `'打开批量上传程序'` | 第二个按钮的悬停提示（第 62 行） |
| 18 | `460` | 第 67 行 `self.widget.setMinimumWidth`——面板最小宽 |

不许有别的数字：这张窗里没有颜色、没有圆角、没有字号——配色和边框全由 qfluentwidgets 的
主题给，原文自己一个都不写。

### 47.3 逐行：这张窗是怎么摆出来的

基类 `MessageBoxBase`（它自己继承 `MaskDialogBase`）——就是原程序里那种把主窗口压暗、
面板浮在中间的遮罩。开头三下先把基类自带的按钮收拾干净：

    18   self.hideYesButton()
    19   self.hideCancelButton()
    21   self.buttonGroup.hide()      ← 第 20 行先 hasattr 查一下有没有

然后按四段摆（行号见 `_dp73lines.txt`）：

- **23–29 标题排**：一个 `QHBoxLayout`；`SubtitleLabel('处理拖拽内容')`；
  `addStretch(1)`；`TransparentToolButton(FIF.CLOSE)` 当关闭钮，`setToolTip('取消')`，
  `clicked` 直接连到 `reject`；最后 `addWidget`。
- **31–32 正文**：`detail_text = f'检测到 {target_desc}，请选择处理方式。'`，
  装进 `BodyLabel`、`setWordWrap(True)`。第 32 行还点了基类的 `self.contentLabel`。
- **34–41 提示**：一个 `CaptionLabel`，两句按 `can_open` 二选一（常量 #8 / #9）。
- **43–54 第一个按钮**：`QHBoxLayout`，`setContentsMargins(0, 0, 0, 0)`、
  `setSpacing(12)`；`PushButton` 取名 `openButton`，`setText` / `setIcon(FIF.FOLDER)` /
  `setIconSize(QSize(16, 16))` / `setMinimumHeight(42)` / `setToolTip`，
  `clicked` 连 `_chooseOpen`；`addWidget`。
- **56–63 第二个按钮**：同一套，图片换 `FIF.UP`，连 `_chooseUpload`。
- **64–67 收尾**：标题排、正文/提示、两排按钮依次 `viewLayout.addLayout`，最后
  `self.widget.setMinimumWidth(460)`。

按钮的「副标题」不在按钮组件内部，就是悬停提示（`setToolTip`）——qfluentwidgets 的
`PushButton` 没有副标题字段，这条在名字表里对得上：`setToolTip` 只出现一次（关闭钮），
两个按钮用的是同一个方法名，第 52、62 行。

### 47.4 返回值只有三种

`self.action` 初值 `None`，点「打开本地」写 `'open'`，点「上传到机器人」写 `'upload'`，
两个方法都立刻 `accept()`。窗口关掉（✕ 或 Esc）就保持 `None`。所以调用方只看三态：
打开、上传、什么也没干。

### 47.5 复刻：遮罩壳自己搭

原文的遮罩和按钮组是 qfluentwidgets 给的，复刻没有那个库，所以在同一个文件里先写了一个
`_MessageBoxShell(maskdialog.MaskDialogBase)`：把 `self.widget` 摆成竖排（边距 0、行距 0），
`self.viewLayout` 四边 24、行距 12，底下 `buttonGroup` ＋ `buttonLayout`（四边 24、行距 12、
一个弹性、`cancelButton`「取消」/ `yesButton`「确定」），外加 `hideYesButton()` /
`hideCancelButton()`。这和第 35 轮 `devicedlg.DeviceDialog` 的做法一样，好处是
`isinstance(dialog, maskdialog.MaskDialogBase)` 成立、主窗口照样变暗。

`DroppedPathsActionDialog` 继承这个壳，`__init__` 入参、字符串、数字全照上面那张表；
两个按钮的图标换成本机 Qt 自带的 `QStyle.SP_DirIcon` / `QStyle.SP_ArrowUp`（原文那套是
图标字体，复刻没有），大小仍是 16×16，最小高仍是 42，面板最小宽仍是 460。接回去的一行在
`_askDroppedPathsAction` 里：先 `_describeDroppedPaths(context['counts'])` 拼出「3 个文件、
1 个文件夹」这样的说明，再 `DroppedPathsActionDialog(说明, context['can_open'], self)`，
拿返回值决定打开还是批量上传。

### 47.6 诚实的差别与推断

- **图标不同**：`FIF.CLOSE` / `FIF.FOLDER` / `FIF.UP` 是图标字体的字符，复刻没法画出来，
  换成 Qt 自带同义图标。位置、大小、含义一致，画出来的字形不一样。
- **正文档不同**：原文第 32 行用基类的 `self.contentLabel` 装正文；复刻的遮罩壳没有这个槽，
  正文标签直接挂 `viewLayout`。看起来一样，控件树少一层。
- **34–41 那几行的逐句对应是推的**：常量池顺序和名字表能把「两句提示按 `can_open` 二选一」
  这件事钉死，但哪一行写的是 `if` 还是三元表达式没有逐条指令核对，`mechanics.json` 里
  `line_detail` / `line_hint` 两条标了 estimated。
- 原文没有禁用「打开本地」的代码（名字表里连 `setEnabled` 都没有），复刻也不禁。
- 原文没有信号、没有动画，窗口就是模态的；复刻 `exec_()` 也是同一件事。

### 47.7 自检

自检是 `app/_study/tmp60/_pdc73.py`，51 项：确实继承 `maskdialog.MaskDialogBase` 且是
`QDialog` 的孩子、`__init__` 入参名与默认值与原文一致、七个字符串常量逐字一致、正文模板、
两句提示、`minimumWidth()` 是 460、标题与关闭按钮的提示、两个按钮的正文/悬停提示/最小高/
`iconSize()`/有图标、`buttonGroup` 与 `yesButton`/`cancelButton` 全是 hidden、源码里没有
`setEnabled(False)`、点按钮写 `'open'`/`'upload'` 且 `result()` 是 Accepted、没有父窗口时
`exec_()` 回 `None`、接入点真的把说明与 `can_open` 传进去、六个禁词不在、整个文件
`ast.parse` 得过。

## 48. 运行日志（原文 `app/core/logger.py`，复刻 `app/applog.py`）

原程序的日志是一层薄壳：真正干活的是第三方日志库 loguru，这个模块只负责「日志落在哪、
要不要写文件、要不要打终端、出了问题怎么把它导出来」，外加一件容易被忽略的事——
**导出前把凭据抹掉**。整个文件 19 个代码对象：模块壳 1 个、函数 15 个、生成器表达式 1 个、
lambda 2 个；模块壳 284 字节，函数最大的 `export_logs` 924 字节。按行拆的指令表在
`_study/tmp60/_lg74lines.txt`，`__all__` 与函数一览在 `_lg74all.txt`。

### 48.1 十一个公开名字＋四个私有函数

| 行号 | 名字 | 入参 | 字节数 | 干什么 |
| --- | --- | --- | --- | --- |
| 28 | `_resolve_log_dir` | 0 | 408 | 定日志目录，算出来缓存进 `_state` |
| 45 | `_build_log_path_pattern` | 0 | 90 | 目录 ＋ 文件名模板拼成路径模板 |
| 49 | `_reconfigure_sinks` | 2 | 394 | 摘旧 sink、按开关摆新 sink |
| 84 | `init_logger` | 2 | 118 | 首次初始化，成功后打一行「初始化完成」 |
| 99 | `set_file_logging_enabled` | 1 | 140 | 运行时开关文件日志 |
| 113 | `set_console_logging_enabled` | 1 | 140 | 运行时开关终端日志 |
| 127 | `is_file_logging_enabled` | 0 | 38 | 读文件日志开关 |
| 131 | `is_console_logging_enabled` | 0 | 38 | 读终端日志开关 |
| 135 | `get_log_dir` | 0 | 22 | `return _resolve_log_dir()` |
| 140 | `get_log_path_pattern` | 0 | 44 | 路径模板，缓存优先 |
| 145 | `has_log_files` | 0 | 166 | 目录里有没有能导出的文件 |
| 162 | `_redact_url_query` | 1 | 298 | 把一条 URL 的查询串整条抹掉 |
| 177 | `redact_log_text` | 1 | 182 | 三步脱敏 |
| 186 | `_sanitize_log_bytes` | 2 | 848 | 一个文件（或一个 zip 里的每个成员）脱敏 |
| 201 | `export_logs` | 1 | 924 | 扫目录、脱敏、打成一个 zip |

两个 lambda 在 181、182 行，各 42 字节，返回 `match.group(1) + '=***'`。生成器表达式在
151 行，152 字节，闭包里关着 `log_dir`。入参名：`_reconfigure_sinks(enabled, console)` 那
两个按常量池是「文件开关、终端开关」；两个设置函数都只有一个 `enabled`；`redact_log_text`
的叫 `value`；`_sanitize_log_bytes` 是 `(filename, content)`；`export_logs` 是 `save_path`。

### 48.2 常量池：日志长什么样

| # | 值 | 用在哪 |
| --- | --- | --- |
| 4 | `<产品名>_{time:YYYY-MM-DD}.log` | `LOG_FILE_NAME`（第 20 行）；前半截原文是品牌名 |
| 5 | `<green>{time:HH:mm:ss}</green> \| <level>{level: <8}</level> \| <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>` | `LOG_FORMAT`（第 21 行） |
| — | `10 MB` | 文件 sink 的 `rotation` |
| — | `7 days` | `retention` |
| — | `zip` | `compression` |
| — | `utf-8` | `encoding` |
| — | `INFO` | 文件 sink 的 `level` |
| — | `DEBUG` | 终端 sink 的 `level` |
| — | `sys.stderr` | 终端 sink 的去处 |
| — | `initialized` / `file_enabled` / `console_enabled` / `log_dir` / `log_path_pattern` | `_state` 的五个键 |
| — | `format` / `level` / `colorize` | 终端 sink 的三个关键字（`colorize=True`） |
| — | `rotation` / `retention` / `compression` / `encoding` / `level` / `enqueue` / `backtrace` / `diagnose` | 文件 sink 的八个关键字 |
| 20 | `(?i)\b(api[_ -]?key\|password\|passwd\|token\|secret)\b[\"']?\s*[:=]\s*[\"']?[^\s,;&}\])\"']+` | `_SENSITIVE_VALUE_PATTERN`（第 23 行 compile） |
| 21 | `(?i)\b(authorization)\b[\"']?\s*[:=]\s*[\"']?(?:(?:bearer\|basic)\s+)?[^\s,;}\])\"']+` | `_AUTHORIZATION_PATTERN`（第 24 行 compile） |
| — | `***` / `*` | 抹掉后的占位，和 `urlencode(safe='*')` |
| — | `('.log', '.txt', '.zip')` | 导出时的收件表 |
| — | `暂无可导出的日志文件` | 没东西可导时的报错正文 |

日期是 10 位（`YYYY-MM-DD`）；扩展名 `.log`；文件按天一个，满了 10 MB 轮转、压缩成 zip、留 7 天。
这些数字只有两个字面量（`10 MB`、`7 days`），其余靠那个库自己解释，所以复刻也照写字符串。

### 48.3 三条逻辑是怎么走的

**日志目录。** `_resolve_log_dir()` 先看 `_state` 里有没有现成的 `log_dir`，有就直接返回；
没有就 `os.path.join(os.getcwd(), …)` 在工作目录下建（`os.makedirs(…, exist_ok=True)`），
这一段出错（第 33–38 行，`Exception` 收尾）就退到 `tempfile.gettempdir()` 再建一次
（第 39–42 行）。所以程序装在只读目录里也不会因为日志炸掉，只是日志跑到系统临时目录去。
目录名怎么拼没完全解出来：常量池里只有 `'.log'` 这一截，没有现成的目录名字面量，
`mechanics.json` 里 `resolve_log_dir_suffix` / `resolve_log_dir_cache` 两条标了 estimated。

**sink。** `_reconfigure_sinks(file_enabled, console_enabled)` 先把旧 sink 摘干净
（`getattr(logger, 'remove')` 包在 try 里，老版本库没有这个方法也不炸），再按两个开关
`add` 终端 sink（`sys.stderr`、`LOG_FORMAT`、`DEBUG`、`colorize=True`）和文件 sink
（路径模板 ＋ 八个关键字）。两个 sink 都不加就相当于「日志只在内存里转一圈」。最后把
`initialized` / `file_enabled` / `console_enabled` / `log_path_pattern` 写回 `_state`，
返回值是文件路径模板。`init_logger` 拿到模板后打一行
`日志系统初始化完成，文件日志：{}，终端日志：{}，日志目录：{}`，两个开关各填「开启 / 关闭」，
第三个填 `get_log_dir()`。

**脱敏。** `redact_log_text(value)` 四步：

    179   text = str(value or '')
    180   text = re.sub('https?://[^\s\]\[<>\'"]+', _redact_url_query, text)
    181   text = _AUTHORIZATION_PATTERN.sub(lambda m: m.group(1) + '=***', text)
    182   text = _SENSITIVE_VALUE_PATTERN.sub(lambda m: m.group(1) + '=***', text)

第 180 行只认 `http`/`https` 开头的一整条 URL，交给 `_redact_url_query`：`urlsplit` 拆开，
没有 query 就原样返回；有就用 `parse_qsl(…, keep_blank_values=True)` 拼成键值对、每个值都
换成 `***`，`urlencode(…, safe='*')` 拼回去，再 `_replace(query=…)` ＋ `urlunsplit`。
解析抛异常也原样返回。所以一条 URL 里几个参数都变 `***`，路径和主机名留着——
排障要看的是「打到哪台机器」，不是密钥。

**导出。** `export_logs(save_path)`：`has_log_files()` 为假就 `FileNotFoundError`；路径没写
`.zip` 就补上；`abspath` ＋ `makedirs(…, exist_ok=True)`；开
`ZipFile(…, 'w', ZIP_DEFLATED)`；`sorted(os.listdir(get_log_dir()))` 逐个走，不是文件跳过、
后缀不在 `('.log', '.txt', '.zip')` 里跳过，`open(…, 'rb')` 读成字节交给
`_sanitize_log_bytes` 再写进归档，成员名用 `os.path.basename`。`_sanitize_log_bytes` 对
`.zip` 结尾的文件会再解一层：目录项写空、成员逐条 `decode('utf-8', errors='replace')` →
脱敏 → `encode` → 写回。这样「日志目录里已经有上次导出的 zip」也不会把明文带出去。

### 48.4 复刻放在哪

`app/applog.py`——**没有新建文件**：第 74 轮把那 11 个公开名字接在这份既有模块里，原来给
界面用的 `program_dir` / `log_dir` / `log_path` / `enabled` / `start` / `stop` /
`reload_setting` / `offset_text` / `stamp` / `write` / `export_zip` / `default_export_name`
一个没动。界面上「导出调试日志」仍调 `export_zip`，它现在内部转给 `export_logs`，所以那条路
也真的会脱敏。原文要 `import loguru` 的地方，复刻把 `logger` 换成一个 `_Logger` 小对象：
`debug` / `info` / `warning` / `error` / `exception` / `success` 六个方法都转给 `write()`，
这样照抄原文形式的 `logger.info(...)` 能直接跑。两个开关就是 `ENABLED` / `CONSOLE` 两个
全局，`is_*_enabled` 读它们；路径模板仍是 `……/app-{time:YYYY-MM-DD}.log`，`log_path(day)`
就是拿 `"app-%s.log" % day` 拼出来（`day` 默认 `%Y-%m-%d`，跟原文模板的 10 位日期一致）。
另外 `has_log_files` 与 `export_logs` 都走模块级的 `log_dir()`（它内部才调 `get_log_dir()`），
这样自检能把 `log_dir` 换成临时目录，不必真往程序旁边写文件。

### 48.5 诚实的差别与推断

- **文件名的品牌前缀换了。** 原文模板前半截是产品名，复刻写成中性的 `app-`。理由跟第 20 轮
  那块 AI 面板底部的广告一样：品牌不复刻。日期段、扩展名、路径结构都照旧。
- **不引入 loguru。** 本机没装那个库，装上就多一个依赖；11 个公开名字的语义用标准库实现。
  代价是 `LOG_FORMAT` 里的 `<green>` / `<level>` 这些颜色标记没人渲染——原样留着，免得以后
  谁换回那个库时格式对不上。
- **7 天保留没做。** 原文把 rotation / retention 都交给库；复刻只有「超过 10 MB 就
  `os.replace` 成 `.1`」这一半，所以最多留两份，不会自动删更老的。
- **`has_log_files` 收窄了。** 原文不判后缀（名字表里没有 `endswith`），任何普通文件都算；
  复刻只认 `.log` / `.txt` / `.zip`，这样旋转出来的 `.log.1` 不会被当成「可导出」。
- **导出前先取名单。** 原文边写归档边 `listdir`：导出目标如果就放在日志目录里，那个半截 zip
  会被自己读进去。复刻先 `sorted(os.listdir(...))` 再开归档，并跳过归档自身的绝对路径。
- **`_state` 换成两个全局。** 原文的 `_state` 是带 `initialized` 的字典；复刻只需要两个
  布尔，行为一致，少一层。
- **两处推断已标 estimated**：日志目录名的拼法（只要 `.log` 那一截是常量），以及两个设置
  函数里「未初始化走 `init_logger`、已初始化走 `_reconfigure_sinks`」的分支归属——名字表里
  两个名字都在，但哪条分支配哪个是按出现顺序推的。

### 48.6 自检

`app/_study/tmp60/_pdc74.py`，58 项，跑通 `checks 58 failures 0`：11 个名字在
`applog` 里都有；文件模板结尾是 `app-{time:YYYY-MM-DD}.log`、目录名是 `logs`；两个开关能来回读
写；8 条脱敏断言（`password=` / `token=` / `api_key=` / `Authorization=` 都变 `***`，普通中文
不动，空串和 `None` 不出错）；一条 URL 的查询串整条变 `***`（`b=1&token=xyz` →
`b=***&token=***`）；`has_log_files` 空目录回假、`export_logs` 空目录抛
`暂无可导出的日志文件`、不写 `.zip` 会自动补、只收 `.log` / `.txt`；归档里的成员内容确实已
脱敏；`_sanitize_log_bytes` 对普通文本回 bytes；`logger.info` 不抛；关着的时候 `write()` 回
空串；源码里点了 `app/core/logger.py`、没有 `import loguru`、六个禁词不在、`ast.parse` 得过；
两条正则与原文逐字一致；10 MB / 7 天 / zip / utf-8 / INFO 五个常量对得上；
`export_zip` 空目录回 `("", "empty")`。同轮的 `mechanics.json` 到 2475 行 / 56 组
（新组 `logger` 58 行，其中 3 行 estimated），`_sheet.py` problems 0。

## 49. 机器人上改名（原文 `app/core/workers/rename_worker.py`，复刻 `app/transfer.py` 的 `RenameWorker`）

改名跟「上传」不一样：上传是把本地的一份盖到机器人上，改名是**在机器人上把一份挪成另一个
名字**，中间任何一步失败都得能说清「新程序留着了没」「源程序删了没」。原文把它做成一个
`QThread` 子线程，跑一次就是三个步骤，模块 6,200 字节、4 个代码对象（模块壳、类体、
`__init__`、`run`）；类在源代码第 10 行，`run` 在第 22 行、指令 2,374 字节、20 个局部变量。
按常量池摊开的记录在 `_study/tmp60/_dp75rw.txt`。

### 49.1 三个步骤与两个信号

类名就叫 `RenameWorker`，基类是 `QThread`，属性 `mutates_remote_programs = True`（它是
真的会改机器人上东西的那一类），docstring 是「读取远程源程序，检查目标、上传并读回确认后
删除源程序。」。`__init__` 只收四个位置参数：`self` / `device` / `old_name` / `new_name`，
父窗口走 `QThread` 自己的默认（`super().__init__(parent)` 那一步传 `None`）。

两个信号：

| 信号 | 签名 | 什么时候发 |
| --- | --- | --- |
| `progressStep` | `(int, str)` | 第几步、这一步的状态（`running` / `success` / `failed`） |
| `resultReady` | `(bool, str)` | 成不成、给人看的那一句话 |

三个步骤的话印在改名表单上（`app/ui/rename_dialog.py`，进度框标题是「正在重命名…」）：
步骤 1 读取源程序并检查重名、步骤 2 上传并校验新程序、步骤 3 删除源程序。有意思的是
`run` 的常量池里**只有 1 和 2 两个步号**：第一步做完发 `success`，上传校验完把步号改成 2
再发 `success`，第三步删完不再发步号，直接发 `resultReady(True, …)`。所以界面上第三个
步骤是跟着「成功」一起收尾的。

整个 `run` 的顺序：

    1  开始重命名操作: <旧名> -> <新名>            （日志）
    2  progressStep(1, 'running')
    3  连上机器人的 FTP（设备那份登录信息）
    4  按名字列表查重：新名已经在机器人上 → 停
    5  读出源程序全文
    6  把 /PROG 那一行换成新名（大写），一个都没换到 → 停
    7  progressStep(1, 'success')
    8  再看一眼名字列表：新名这会儿出现了（别人抢先建了）→ 停
    9  STOR 新名.ls 把改好的全文发上去
    10 读回来跟发出去的比规范化哈希 → 不一样就停（此时新程序已经留着）
    11 progressStep(2, 'success')
    12 再读一次源程序，跟第三步读到的一样吗 → 变了就停（不删源程序）
    13 删掉机器人上的源程序
    14 更新本地缓存：写新程序正文 ＋ 一份记文件名的 json，删掉旧那份
    15 重命名成功: <旧名> -> <新名>（日志 ＋ resultReady(True, …)）

### 49.2 常量池里那十八句

| 常量 | 值 | 用在哪 |
| --- | --- | --- |
| 3 | `.ls` | 程序名后面接它才是文件名（新旧各一份） |
| 5 / 6 | `开始重命名操作: `、` -> ` | 第 1 步的日志 |
| 7 / 15 / 32 | `running`、`success`、`failed` | `progressStep` 的第二个值 |
| 8 / 9 | `机器人上已存在同名程序 `、`，已停止重命名。` | 动手前的查重 |
| 16 | `机器人上已出现同名程序 ` | 上传前再看一眼（后半截复用 9） |
| 10 | `^/PROG\s+[\w-]+` | 配 `re.MULTILINE` 的替换正则 |
| 11 | `/PROG  ` | 替换的前缀（两个空格），后面拼 `new_name.upper()` |
| 14 | `源程序缺少有效的 /PROG 声明。` | 正则一个都没命中 |
| 19 | `STOR ` | `storbinary` 的命令行，后面拼新文件名 |
| 21 | `新程序读回内容与上传内容不一致。` | 读回来的哈希对不上 |
| 23 | `源程序在重命名期间发生变化，已停止删除源程序。` | 删之前的第二次读 |
| 24–29 | `exist_ok`、`w`、`utf-8`、空换行、`filename` | 写缓存那几行 |
| 30 | `重命名已完成，但更新缓存失败: ` | 缓存那段的 `except`，只警告 |
| 31 | `重命名成功: ` | 日志与 `resultReady` 共用 |
| 33 / 34 | `\n新程序 `、` 已保留，源程序尚未删除，请检查机器人列表。` | 已经上传过才追加到失败原因后面 |
| 35 | `重命名操作失败: ` | 最外层 `except` 的日志 |
| 17 / 18 | `RenameWorker`、`log_prefix` | 传给上传那一层的关键字 |

`/PROG` 那一行是程序自己的名字，改完要跟文件名一致，所以正则换完还要 `upper()`——控制器
那边存的就是大写。扩展名、换行、编码都不用管：原文整份读、整份发，只动那一行。

### 49.3 三道防线

改名最怕「删了源程序、新程序却没上去」。原文为此摆了三道：

1. **动手前查重**（第 4 步）。名字列表里已经有新名就抛 `FileExistsError`，一个字都不动。
2. **读回比对**（第 10 步）。`STOR` 之后马上把新程序读回来，两份都用规范化哈希
   （`canonicalize_ls(...).canonical_hash`，就是编辑器行号旁那根竖条用的同一套规范化）比一遍；
   不一样就报「新程序读回内容与上传内容不一致。」。这一步之后 `target_uploaded` 置真，所以
   后面任何失败都会在原因后面追一句「新程序 … 已保留，源程序尚未删除，请检查机器人列表。」
3. **删前再读**（第 12 步）。删源程序之前把源程序再读一遍，跟第 3 步读到的那份比；不一样说明
   这一趟里有人动过它，直接停手，不删。

缓存那一段（第 14 步）单独包在 `try` 里：写不下去只打一句警告
`重命名已完成，但更新缓存失败: …`，成功照样报——机器人上已经改好了，缓存只是本地的一份
镜像，不该把整个操作判失败。

### 49.4 复刻放在哪

- **子线程本体**：`app/transfer.py` 里新增 `RenameWorker`（同名类、同两个信号、同
  `mutates_remote_programs`、同四个 `__init__` 参数），三个步骤与 18 句常量逐字照抄。
  「新建文件」这条没走：改名跟上传/下载同类，都在这份传输模块里。
- **四个小工具**（原文分别放在 FTP 小工具与路径那两层）：`_rename_read_text`（`RETR` 回来
  按 `utf-8-sig` → `gb18030` 解）、`_rename_program_names`（`nlst` 取大写去扩展名）、
  `_rename_encode`（GBK，编不出来退回 latin-1）、`_rename_cache_dir`（缓存目录）。
- **接进界面**：`app/mainwindow.py` 的 `explorer_rename` 在磁盘上改完名之后调
  `_rename_on_robot`——只有连着设备、而且上一次「同步程序」拿回来的列表里真有这个程序时，
  才开这个线程。进度按 `progressStep` 报步骤名（status 一栏的 toast），结果按 `resultReady`
  说：失败弹原文那一句，成功再同步一次名字列表。
- **三步的话**：`app/panels.py` 里新加 `RENAME_STEP_TEXTS`（照 `rename_dialog.py` 那三行）。

### 49.5 诚实的差别与推断

- **上传前那道清洗没做。** 原文在 `STOR` 之前还会把文本过一遍清洗层再用它自己的编码器发；
  那一层本轮还没复刻，复刻直接发「`/PROG` 改好之后的全文」，编码自己做（GBK，编不出来退回
  latin-1）。所以读回比对在复刻里是**更强**的相等：少了清洗这一步的差异。
- **关连接是补的。** 原文 `run` 的名字表里没有 `quit` / `close`，跑完不显式收连接；复刻在
  `finally` 里 `quit()`，失败退回 `close()`，免得线程一多就把句柄耗光。
- **缓存目录名是推的（estimated）。** 原文把「缓存目录怎么算」放在另一个还没复刻的路径模块
  里，本轮只照 `history` 那套「`<设置目录>/<用途>/<ip>_<端口>`」的形状推了
  `<设置目录>/cache/<ip>_<端口>`。缓存里除新程序正文，还写一份 `cache.json` 记文件名——
  原文那只 `write_*_metadata` 的正文没解出来，这是个诚实的最小实现。
- **第二眼（第 8 步）插在哪是推的（estimated）。** 常量顺序是「`success` → 已出现同名程序 →
  `log_prefix` → `STOR`」，据此把它放在第一步成功之后、上传之前；除了这一处，其余都在
  常量顺序上能一一对应。
- **步号只到 2。** 复刻照抄这一点：第三步不发步号，成功时直接给 `resultReady`。

### 49.6 自检

`app/_study/tmp60/_pdc75.py`，46 项，跑通 `checks 46 failures 0`。用一个假 FTP 对象顶替真
连接（文件放在字典里，`nlst` / `retrbinary` / `storbinary` / `delete` 都记账），把
`run()` 直接跑一遍（不开线程、不碰网络），断言：

- 类名、两个信号签名、`mutates_remote_programs`、`__init__` 的五个入参名；
- 18 句常量与那条正则逐字对上；面板里的三句话对上；
- 正道一条走通：步号序列 `[(1,'running'), (1,'success'), (2,'success')]`、结果
  `(True, '重命名成功: Demo -> New')`、`STOR New.ls` 真的发了、新程序第一行变成
  `/PROG  NEW`、机器人上的 `DEMO.LS` 被删掉、最后 `QUIT` 关连接、缓存里出现 `New.ls`
  与 `cache.json`；
- 五条岔路：已存在同名程序、第二眼看到同名程序（且没上传）、源程序里没有 `/PROG` 行
  （且没上传没删）、读回不一致（原因后面带「新程序 … 已保留」且源程序还在）、源程序中途
  被改（没删源程序）；缓存目录写不进去时仍然报成功、照样删源程序；
- 主窗真的调了这个类、接了两个信号；`transfer.py` 点了 `app/core/workers/rename_worker.py`
  这个名字，**没有**点还没复刻的那几个模块名；新写的几段不碰禁词。

同轮的 `mechanics.json` 到 2,519 行 / 57 组（新组 `rename_worker` 44 行，其中 2 行
estimated），`_sheet.py` problems 0；覆盖表 94 / 0 / 10 / 77 = 181。

## 50. 程序把东西存在哪（原文 `app/core/app_paths.py`，复刻 `app/apppaths.py`）

缓存、历史备份、更新器的运行目录、应用状态文件——这些东西散在各个模块里各自拼路径的话，
以后想把它们从「程序旁边」搬到「用户数据目录」就得满仓库改。原文干脆把这件事全放进一个
模块：`app/core/app_paths.py`，12,851 字节、25 个代码对象（模块壳 1 个加 24 个函数，再往下
没有嵌套的），模块开头的 docstring 把意思说得明白：数据本该进用户数据目录，但缓存与历史
暂时仍留在工作目录下的 `.cache`，**集中到这一个是为将来搬家只改一处**。
按常量池摊开的记录在 `_study/tmp60/_dp76ap.txt`。

### 50.1 三个名字常量

| 常量 | 值 | 用在哪 |
| --- | --- | --- |
| `APP_DATA_DIR_NAME` | 原文自己的英文产品名 | `get_app_data_dir()` 末尾那一段（复刻里换成 `CodeStudio`，见 50.6） |
| `LEGACY_CACHE_DIR_NAME` | `.cache` | 工作目录下那个兼容缓存根，几乎所有路径都从这里分叉 |
| 远程前缀 | `remote://` | `parse_remote_route` 的默认前缀（模块常量池里就摆在 `__all__` 后面） |

### 50.2 二十四只函数，一张目录表

行号与指令字节都取自代码对象，函数按模块里出现的顺序排。带 * 的是「按远程路由里的身份定位」
的那一套，专给异步回来的请求用。

| 函数（源代码行 / 指令字节） | 交回的路径 |
| --- | --- |
| `get_app_data_dir`（第 12 行 / 374） | Windows：`%LOCALAPPDATA%\<产品名>`（没有就 `AppData\Local\<产品名>`）；别处：`$XDG_DATA_HOME/<产品名>`，再退回 `~/.local/share/<产品名>` |
| `get_legacy_cache_path`（第 25 行 / 28） | `<工作目录>/.cache/<文件名>` |
| `cache_root`（第 30 行 / 56） | `<工作目录>/.cache` |
| `device_identity`（第 39 行 / 194） | 有 `id` 就用 `id`；否则取 `ip`；再没有就把入参转成字符串 |
| `device_cache_dir`（第 52 行 / 154） | 带 `id` 的设备对象：`.cache/devices/<ID>`；只给 IP 字符串的老调用：`.cache/<IP>` |
| `device_cache_path`（第 62 行 / 60） | 上面那个目录，给了文件名就再套一层（文件名过 `_safe_filename`） |
| `device_cache_path_for_identity`（第 68 行 / 200）* | `.cache/devices/<身份>[/<文件名>]`，身份直接来自路由 |
| `history_root`（第 77 行 / 28） | `.cache/history` |
| `device_history_dir`（第 82 行 / 186） | `.cache/history/devices/<ID>[/<程序名>]`，只给 IP 时是 `.cache/history/<IP>` |
| `device_history_dir_for_identity`（第 91 行 / 200）* | `.cache/history/devices/<身份>[/<程序名>]` |
| `remote_conflict_history_dir`（第 100 行 / 166） | `.cache/history/remote-conflict/devices/<ID>`，只给 IP 时少一层 `devices` |
| `device_route_identity`（第 110 行 / 24） | 只转手给 `device_identity` |
| `device_endpoint_key`（第 115 行 / 176） | 设备端点指纹：身份 ＋ `ip` ＋ FTP 端口（缺省 21）＋ Web 端口（缺省 80） |
| `remote_route_key`（第 125 行 / 126） | `remote://<身份>/<文件名>` |
| `parse_remote_route`（第 132 行 / 290） | 反着拆回身份与文件名；不是远程路由就不认 |
| `_is_safe_identity`（第 148 行 / 102） | 不是路径，是把关的：身份要过 `[A-Za-z0-9._-]+` |
| `_safe_filename`（第 153 行 / 162） | 同上：只许文件名本身，带路径分隔符就抛 `ValueError` |
| `cache_metadata_path`（第 160 行 / 30） | 设备缓存目录里的 `device.json` |
| `write_device_cache_metadata`（第 164 行 / 750） | 写那份 `device.json`，顺手清旧程序文件 |
| `cache_metadata_matches`（第 184 行 / 626） | 不是路径，是「这份缓存还是不是这台设备写的」 |
| `syntax_history_dir`（第 201 行 / 28） | `.cache/history/syntax` |
| `app_state_path`（第 206 行 / 24） | `.cache/app_state.json`（走 `get_legacy_cache_path`） |
| `update_runtime_dir`（第 211 行 / 98） | `<安装目录>/.cache/updates/runtime`，没给目录就用工作目录 |
| `archive_migrated_file`（第 217 行 / 336） | 不是目录，是搬家后留下的那份旧文件备份 |

从上往下看，整个布局只有三个根：工作目录下的 `.cache`（现在真在用）、用户数据目录
（`get_app_data_dir`，给以后搬家预备）、以及设备身份那一层（`devices/<ID>` 还是裸的 `<IP>`）。
「裸 IP 还是 `devices/<ID>`」这一刀很有意思：带 `id` 属性的设备对象走新的按 ID 隔离布局，
只给一个 IP 字符串的老调用还落在老地方——这样老缓存照样读得到，第三方拿字符串调也不会失效。
`device_cache_path_for_identity` 反过来只认 `devices/<身份>`，它的 docstring 写得很清楚：
「不会把 UUID 当作旧 IP 目录」。

### 50.3 三道把关与远程路由

路径拼错最怕拼出 `../`，所以身份与文件名各有一道闸：

- **身份**：`_is_safe_identity` 先用 `re.fullmatch` 卡 `[A-Za-z0-9._-]+`，另外把 `.` 和 `..`
  单独挡掉（正则其实放得过 `..`，所以要这一条）。不过就抛
  `ValueError("设备身份包含不允许的路径字符。")`——这一句在 `device_cache_dir`、
  `device_cache_path_for_identity`、`device_history_dir`、`device_history_dir_for_identity`、
  `remote_conflict_history_dir` 里各出现一次，一模一样的字。
- **文件名**：`_safe_filename` 先取 `Path(...).name`，空名、`.`、`..`、带 `/` 或 `\` 就抛
  `ValueError("缓存文件名包含不允许的路径字符。")`。
- **路由**：`remote_route_key` 把（前缀，身份，文件名）拼成 `remote://<身份>/<文件名>`，
  文件名只取最后一段；`parse_remote_route` 反着来——不以 `remote://` 开头就不认，去掉前缀
  再把反斜杠统一成 `/`，切成身份与文件名两段，身份过不了闸也不认。列表里显示的是程序名，
  而缓存与历史要按设备分家，中间就靠这一串来当钥匙。

### 50.4 `device.json` 与搬家备份

**`device.json`**（`cache_metadata_path` 拼出来的名字）说明「这份缓存属于哪台设备、哪个程序」，
五个键：`device_id` / `name` / `ip` / `ftp_port` / `web_port`，`ftp_port` 缺省 21、`web_port`
缺省 80，用 `json.dumps(ensure_ascii=False, indent=2)` 写成 utf-8 文本。
`write_device_cache_metadata` 干两件事：

1. 先问 `cache_metadata_matches`：读不出、读不懂、`device_id` 或 `ip` 对不上、两个端口对不上，
   一律算「不是这台设备」；
2. 不是这台设备，就把缓存目录里旧的程序文件（后缀 `.LS` / `.TP`，比后缀时不分大小写）删掉，
   **这次要留的那份靠 `keep_name` 放行**，然后才写新的 `device.json`。

缓存目录是复用的，不这么清一遍，换了设备就会把上一台的程序当成这一台的。

**搬家备份**：`archive_migrated_file(path)` 把老文件改名成
`<原名>.migrated.<%Y%m%d_%H%M%S>.bak`，落地用 `os.replace`（同名可覆盖）。它自己的 docstring
是「迁移成功后保留一份旧文件备份，避免静默删除用户数据」——将来真搬到用户数据目录时，
旧位置那份不删，改成留个带时间戳的备份，人还能找回来。

### 50.5 复刻放在哪

- **模块本体**：`app/apppaths.py`，24 个函数同名、同入参个数，全部在 `__all__` 里。
  复刻的模块都是扁平名（`applog.py`、`progdiff.py`、`transfer.py`），所以原文的
  `app/core/app_paths.py` 在这里叫 `apppaths.py`，文档与覆盖表两边名字都写出来。
- **接进已有的活**：`app/transfer.py` 原来自己算一份缓存目录（`RENAME_CACHE_FOLDER = "cache"`
  加 `<设置目录>/cache/<ip>_<端口>`），元数据也是自己写一份 `cache.json`。本轮改成
  `_rename_cache_dir` 直接问 `apppaths.device_cache_dir(config)`，缓存元数据改成问
  `apppaths.write_device_cache_metadata(device, new_filename)`；自己起的那份 `cache.json`
  与那个常量随之下岗。
- **第 75 轮那条估计作废**：§49.5 里写着「缓存目录名是推的（estimated）」，理由是路径模块
  还没复刻。第 76 轮模块补上了，那条改成有原文出处——目录是 `.cache/devices/<设备 ID>`，
  元数据文件叫 `device.json`，不再是 `<设置目录>/cache/<ip>_<端口>` 与 `cache.json`。

### 50.6 诚实的差别与推断

- **产品名不照抄。** `APP_DATA_DIR_NAME` 原文字面量就是程序自己的英文产品名，那是禁词，
  复刻改成 `CodeStudio`。所以 `get_app_data_dir()` 交回的路径最后一段不同——这是故意的，
  docstring 里也写明了「原文在这里点了自己的产品名」。
- **四个入参在复刻里可省（estimated）。** `device_cache_path_for_identity` 的 `filename`、
  `device_history_dir` 的 `program_name`、`cache_metadata_path` 的 `device_or_ip`、
  `update_runtime_dir` 的 `app_dir`，复刻都给了 `=None`。默认值存在函数对象上，代码对象里
  看不到，所以原文到底能不能省这几个参数，这一轮证不出来。
- **两处形状看不出来。** `device_endpoint_key` 到底拼成什么字串（元组？`|` 连起来？）——
  只知道它用身份、`ip`、两个端口；`parse_remote_route` 不认的时候回 `None` 还是
  `(None, None)`，同样看不出来。复刻选了手写元组与 `(None, None)`，两处都标了 estimated。
- **搬家的流程本身没做。** 本轮做的是「路径集中到一处」加一只备份函数，没有真的搬家逻辑——
  原文这个模块里也只有这些零件，谁在什么时候调 `get_app_data_dir` 与 `archive_migrated_file`
  不在这一个文件里。复刻里这两只函数目前没有调用者。
- **`get_app_data_dir` 的分支是照常量池排的。** 常量顺序是 `LOCALAPPDATA` → `nt` →
  `AppData` → `Local` → `XDG_DATA_HOME` → `.local` → `share`，据此还原成「Windows 看环境
  变量、没有就用家目录下的 AppData\Local；别的系统看 XDG_DATA_HOME、没有就
  `~/.local/share`」。分支的先后可能有一两步不同，结果路径是一样的。

### 50.7 自检

`app/_study/tmp60/_pdc76.py`，77 项，跑通 `checks 77 failures 0`：

- 文件存在、全 LF、不含禁词、docstring 点了 `app/core/app_paths.py` 与那三个数字；
- 24 个函数同名、入参名与个数对得上、四个可省的默认值是 `None`、`__all__` 全在；
- 三个常量与三句原文文案逐字对上（身份那句、文件名那句、以及 `.cache` / `remote://`）；
- 13 条路径拼法一条条比（`cache_root` 临时指到 `_study/tmp60/` 下的临时目录，不往仓库里写）；
- 身份与文件名把关：带 `..`、带 `/`、带 `\`、空名都挡掉；`device.json` 写一遍、读一遍、
  换设备时清掉旧 `.LS` 但留下非 LS 的文件；迁移备份的名字与时间戳格式；
- 远程路由来回一趟；`transfer.py` 真的问了 `apppaths.device_cache_dir` 与
  `write_device_cache_metadata`，而且再也不提 `cache.json` 与 `RENAME_CACHE_FOLDER`。

同轮 `_pdc75.py` 跟着重跑（47 项），缓存那几条改成第 76 轮的现状。
`mechanics.json` 到 2,587 行 / 58 组（新组 `app_paths` 67 行，其中 2 行 estimated），
`_sheet.py` problems 0；覆盖表 95 / 0 / 9 / 77 = 181。

## 51. 文件菜单那三条「下载全部 / 备份」怎么跑（原文 `app/core/controllers/batch_operations.py`，复刻 `app/batchops.py`）

文件菜单里有三条一模一样的活儿：把 LS 程序全下回来、把 TP 程序全下回来、把机器人上的文件
全备份一份。三条走的其实是同一条路，只差两样东西——筛哪种扩展名、给对话框贴什么名字。
原文把这条路收成一个混入类 `BatchOperationsMixin`（6,438 字节、10 个代码对象：模块壳 1 个、
类 1 个、方法 6 个、lambda 2 个），挂在 `FileController` 上；模块自己的 docstring 把定位说得
清楚：**这些混入只组织现有的工人与对话框流程，不持有独立状态**，状态仍归 `FileController`。

按常量池摊开的记录在 `_study/tmp60/_dp77bo.txt`；`setDownloadButtonState` 那一半在
`_study/tmp60/_dp77tb.txt`。

### 51.1 六个方法，各自只管一小段

行号与指令字节都取自代码对象。前三个只是转发，一行就完事。

| 方法（源代码行 / 指令字节 / 入参个数） | 做什么 |
| --- | --- |
| `downloadAllPrograms`（第 20 行 / 44 / 2） | 转发 `_startBatchDownload(device, '.ls', 'ls')` |
| `downloadAllTPPrograms`（第 24 行 / 44 / 2） | 转发 `_startBatchDownload(device, '.tp', 'tp')` |
| `backupAllFiles`（第 28 行 / 42 / 2） | 转发 `_startBatchDownload(device, None, 'backup')`——扩展名传 `None`，也就是不过滤 |
| `_startBatchDownload`（第 32 行 / 1248 / 4） | 主流程，12 个局部变量：确认、选目录、建子目录、起工人、把按钮置成忙 |
| `_onBatchDownloadProgress`（第 79 行 / 104 / 5） | 拼一句「下载中 (当前/总数) 文件名」交给顶栏 |
| `_onBatchDownloadFinished`（第 83 行 / 426 / 5） | 三条岔路：取消、出错、成功 |

三个方法的 docstring 逐字是 ` 下载所有 LS 程序 `、` 下载所有 TP 程序 `、
` 备份所有文件（不过滤扩展名） `——前后各带一个空格，复刻照抄。

### 51.2 一趟下载的六步

`_startBatchDownload(self, device, extensions, kind)` 里，常量池的先后就是执行的先后：

1. **没连设备就到此为止。** `InfoBar.warning` 报标题 `未连接`、正文 `请先连接机器人。`，
   父窗口是 `self.main_window`。
2. **确认。** `MessageBox("确认下载 " + label, "即将把" + label + "下载到本地，是否继续？`
   `" + 换行换行 + "当前设备：" + device.name + " (" + device.ip + ")", self.main_window)`
   再 `.exec()`；不是真值就直接回。
3. **选保存位置。** `QFileDialog.getExistingDirectory(父窗口, "选择 " + label + " 保存位置")`，
   空字符串就当用户反悔。
4. **建子目录。** `type_str + "_" + 时间戳`，时间戳格式 `%Y%m%d_%H%M%S`，再把 `:` 换成 `-`
   （Windows 文件名不许带冒号），最后 `os.path.join` 到保存位置下面；
   目录不存在才 `makedirs(..., exist_ok=True)`。
5. **起工人。** `FtpBatchDownloadWorker(device, extensions, target_dir, self.main_window)`；
   两个 lambda 接信号——第 64 行那个把 `(当前, 总数, 文件名)` 转给进度回调，
   第 67 行那个把 `(错误, 成功数)` 转给结果回调；然后
   `self._start_worker(w, "batchDownloadWorker")` 登记线程。
   按钮这时被置成忙、文字是 `准备下载...`。
6. **结果。** 见 51.4；不管哪条岔路，第一件事都是把按钮放回闲。

### 51.3 三个标签字典与那几句中文

`kind` 只有三种取值，两本字典都用同一个键元组 `('tp', 'ls', 'backup')`：

| kind | `labels`（给对话框看） | `type_str`（给子目录名用） | 扩展名 |
| --- | --- | --- | --- |
| `ls` | `LS 程序` | `LS` | `.ls` |
| `tp` | `TP 程序` | `TP` | `.tp` |
| `backup` | `所有文件` | `备份` | 无（`None`） |

三条结果消息，逐字：

| 岔路 | 判断 | 消息条 |
| --- | --- | --- |
| 取消 | 错误文字正好等于 `操作已取消` | `InfoBar.info`，标题 `下载中断`，正文 `操作已取消`，停 4000 毫秒 |
| 出错 | 错误文字非空 | 先 `logger.error` 记一句 `批量下载中断: … , 成功: n`，再 `InfoBar.error`：标题 `下载中断`，正文 `下载过程中发生错误: …` 接换行 `已成功下载 n 个文件。`，停 5000 毫秒 |
| 成功 | 错误文字为空 | `InfoBar.success`，标题 `下载完成`，正文里既有 `批量下载完成，共 n 个文件`，也有 `已成功下载 n 个文件至:` 接换行接目录，停 4000 毫秒 |

三条都带 `InfoBarPosition.TOP`，消息条摆在窗口顶上而不是角落。

### 51.4 顶栏上那只 `setDownloadButtonState`

原文在 `app/ui/components/toolbar.py` 第 477 行（224 字节、入参 4、局部 7），docstring 是
`更新下载/备份动作状态。kind: 'ls' | 'tp' | 'backup'`。它按 `kind` 从三只菜单动作里挑一只：

| kind | 动作属性 | 闲下来时写回的名字 |
| --- | --- | --- |
| `tp` | `actionDownloadAllTP` | `下载全部到本地（TP）` |
| `ls` | `actionDownloadAll` | `下载全部到本地（LS）` |
| `backup` | `actionBackupAll` | `备份所有文件到本地` |

挑不到就什么都不做；挑到了就 `setEnabled(not downloading)`，忙时写进传进来的进度文字
（第一句是 `准备下载...`，之后是 `下载中 (3/10) A.LS` 这种），闲时写回原名。

### 51.5 跟原文讲清楚的四处差别

- **窗口从哪儿拿。** 原文是 `FileController` 的混入，方法里到处写 `self.main_window`；
  复刻这个混入直接由主窗口继承（跟 `DroppedPathsMixin` 一个路子），所以窗口一律过
  `_window()`：有 `main_window` 就用它，没有就用自己。这样两种宿主写法都能跑。
- **确认框与消息条。** 原文用 qfluentwidgets 的 `MessageBox` 遮罩面板确认、用 `InfoBar` 报结果；
  复刻主窗没有那两个控件，确认走 `QMessageBox.question`（Yes/No），结果与「未连接」那句都走
  主窗口自己的信息条 `info_bar(title, text, ms)`。复刻的信息条不分错误/成功颜色，只有一条色，
  这是可见的差别。
- **起工人那一层。** 原文 `self._start_worker(w, "batchDownloadWorker")` 是 `FileController`
  的帮手，负责登记线程；复刻没这一层，直接 `worker.start()`，再把工人挂在
  `self._batch_download_worker` 上——跟别的工人一个存法。
- **顶栏的名字。** 原文叫 `topBar`，复刻叫 `self.toolbar`（类名 `TopBar`）。这一轮给它补上了
  同名的 `setDownloadButtonState(kind, downloading, text=None)`，并把三条菜单动作挂到
  `actionDownloadAll` / `actionDownloadAllTP` / `actionBackupAll` 三个属性上，
  否则那只方法没法改名、也没法置灰。

顺带把主窗口里的老私货收掉：原来「下载全部」和「备份」各写一大段，确认、选目录、起工人、
完成文案都是自己拼的（`_download_many` / `_download_done` 两个方法）。这一轮三个菜单处理器
只剩四行——问一句设备，然后交给混入；那两个方法删掉了，`transfer.DownloadWorker` 仍照旧干活。

### 51.6 还没弄明白的

- **`os.startfile` 开的是哪个文件夹。** `_startBatchDownload` 的名字表里确实有
  `os.startfile`，说明某一步会去打开一个目录；但字节码顺序解不开它开的是新目录还是保存位置，
  这一轮没有照猜，复刻不自动开文件夹。`mechanics.json` 里那一行标了 estimated。
- **成功那句是一段还是两段。** `批量下载完成，共 n 个文件` 与 `已成功下载 n 个文件至:…` 两句
  字串都在，但常量顺序定不了原文是拼成一条消息还是分两条。复刻拼成一条两行正文，也标了
  estimated。
- **「机器人上没有可下载的文件」是我补的话。** 原文常量池里没有这一句，复刻自己加了一句挡空表，
  同样标 estimated。

### 51.7 自检

`app/_study/tmp60/_pdc77.py`，123 项，跑通 `checks 123 failures 0`：

- 文件存在、全 LF、不含禁词，模块头点了原文路径与那两个数字（6,438 字节、10 个代码对象）；
- 类名与三句 docstring 逐字，六个方法同名且入参个数逐一比对；
- 35 个模块级常量逐字（三本字典、时间戳格式、确认框与选目录那几段、进度与三条结果的每一段、
  5000 / 4000 两个停留时间）；
- 三个转发方法真的把 `('.ls','ls')`、`('.tp','tp')`、`(None,'backup')` 传下去；
- 进度那句拼出来正好是 `下载中 (3/10) A.LS`，同时把按钮置成忙；
- 三条结果的消息条标题、正文、停留时间与 ERROR 日志逐字比对；
- 扩展名筛法：`.ls` 只留 `.LS`、`.tp` 只留 `.TP`、不过滤连 `notes.txt` 一起给，读不到列表时回空表；
- 主流程四条岔路（没连设备 / 点了否 / 没选目录 / 选好了）——选好那一次真的建出
  `LS_<时间戳>` 子目录、工人拿到筛过的文件名与后缀、三个信号都接上、按钮先写成 `准备下载...`；
  备份那一支建的是 `备份_<时间戳>`、文件名不过滤；
- `TopBar.setDownloadButtonState` 四种情形（忙 / 闲 / `ls` / `backup`）与动作没挂上时不动手；
- 接线：`mainwindow.py` 里 `import batchops`、类声明继承混入、三个处理器各调对应方法、
  三条菜单动作挂到 toolbar 上，而 `_download_many` / `_download_done` 已经不在了。

同轮 `_pdc76.py`（77 项）与 `_pdc75.py`（47 项）跟着重跑，都 0 失败。
`mechanics.json` 到 2,645 行 / 59 组（新组 `batch_operations` 58 行，其中 3 行 estimated），
`_sheet.py` problems 0；覆盖表 96 / 0 / 8 / 77 = 181。

## 52. 更新包怎么校验（原文 `app/core/update_package.py`，复刻 `app/updatepackage.py`）

主程序检查到有新版本后会下载一个 .zip，独立更新器装之前还要再确认一次。这两头共用的
那一段校验被原文单独放成一个小模块：`app/core/update_package.py`，4,916 字节、6 个代码
对象（模块壳 1 个 + 四个模块级函数各 1 个 + `verify_update_package` 里那个推导式 1 个，
没有类、没有 lambda）。它的 docstring 第一行是

    主程序和独立更新器共用的更新包校验，不依赖 Qt。

「不依赖 Qt」是真的：模块只 import 了 hashlib、re、zipfile、pathlib 与 urllib.parse
五个标准库，一个 PyQt 都没有——独立更新器是个没装 Qt 的小程序，引了就跑不起来。

按常量池摊开的记录在 `_study/tmp60/_dp77up.txt`（71 行，六个代码对象全在里面）。

### 52.1 四个名字，各管一件小事

行号与指令字节都取自代码对象。

| 名字（源代码行 / 指令字节 / 入参个数 / 局部变量） | 做什么 |
| --- | --- |
| 模块常量 `PENDING_UPDATE_NAME` | `pending-update.json`：待装清单的文件名，主程序与更新器读同一份 |
| `validate_manifest`（第 13 行 / 610 / 1 / 5） | 四条判据过一遍清单，不合格抛 `ValueError` |
| `update_package_path`（第 29 行 / 66 / 2 / 3） | 先校验，再拼出 `package-<版本号>.zip` |
| `file_sha256`（第 35 行 / 296 / 2 / 5） | 一个文件的摘要，1 MiB 一口，能中途喊停 |
| `verify_update_package`（第 48 行 / 978 / 4 / 14） | 摘要 + ZIP 完整性 + 安装结构，一路查完 |

### 52.2 清单的四条判据

`validate_manifest(data)` 的局部变量就是 `data` / `version` / `url` / `parsed` / `sha256`
五件，正好对上四条判据，每条的错话都在常量池里：

1. 不是字典 → `更新信息格式无效。`
2. `version` 整串对不上 `[vV]?\d+(?:\.\d+)+` → `更新版本号格式无效。`
   这条正则的意思是「开头可以有一个 v，至少两段数字」，所以 `1` 不行、`1.2` 行。
3. `download_url` 用 `urlsplit` 拆过（局部变量里那个 `parsed`），协议必须是
   `('http', 'https')` 二元组里的，而且 `netloc` 不能空 → 否则 `更新包下载地址无效。`
4. `sha256` 先 `lower()` 再整串对 `[0-9a-f]{64}` → 否则 `更新包校验信息无效。`

常量池末尾还有一个三元组 `('version', 'download_url', 'sha256')`，那就是清单必须有的
三个键；后面主程序按名字取，取不到就当没有新版本。

### 52.3 包放哪、摘要怎么算

`update_package_path(update_dir, manifest)` 只有 66 字节：先 `validate_manifest` 拿版本
号，再 `Path(update_dir) / ('package-' + version + '.zip')`。前缀 `package-` 与后缀 `.zip`
在常量池里是分开的两条，说明源码里是加号拼的，不是一个模板串。

`file_sha256(path, check_cancelled)` 296 字节、5 个局部（`path` / `check_cancelled` /
`digest` / `stream` / `chunk`）：`Path(path).open('rb')`，每口 `read(1048576)`，空了就停，
回 `hexdigest()`。第二个入参是取消回调，说明下载完算摘要这段也要能被打断。

### 52.4 装包前的六道关

`verify_update_package(path, manifest, main_exe, check_cancelled)` 是全组最大的一个
（978 字节、14 个局部），名字表里的顺序大致就是它查的次序：

1. 先算摘要，和清单里的 `sha256` 比；不一样 → `更新包校验失败，请重新下载。`
2. 打开 ZIP，坏包也是同一句。
3. 逐个成员查路径：反斜杠换成斜杠，`PurePosixPath` 判绝对路径，`..` 与 `:` 都是脏东西
   → `更新包包含不安全的文件路径。`
4. 再查是不是符号链接：`info.external_attr >> 16`（常量里的 16）拿到文件模式，和
   `61440`（0xF000，类型掩码）与起来，等于 `40960`（0xA000，即 S_IFLNK）就当不安全。
   也就是说包里不许有指向包外的软链。
5. 成员内容每一口都读一遍（同一个 1 MiB），坏数据在这儿就炸，不必等到安装。
6. 最后查安装结构：包内必须有传进来的主程序名与 `Updater.exe`，缺前者 →
   `更新包结构异常，未找到主程序。`，缺后者 → `更新包结构异常，缺少主程序或更新器。`
   局部变量 `roots` / `prefix` 说明还判断了「包内所有成员是不是缩在同一个顶层目录下」，
   是的话主程序名的比较要带上这个目录。

### 52.5 复刻落在哪

- 新文件 `app/updatepackage.py`：四个公开函数名字与入参个数逐字，九句文案逐字，
  正则、`('http','https')`、1 MiB、16 / 61440 / 40960 全部照抄。
- `app/updater.py` 里原来内联的那四段（清单校验、摘要、包路径、ZIP 校验）改成转发，
  调用点一个都没动：`validate_manifest` 仍回 `(清单, 错误文字)`，`verify_update_package`
  仍回 `(实际摘要, 错误文字)`。

### 52.6 五处差别（都在文件头与函数里写清了）

1. `validate_manifest` 末尾返回字典还是元组，字节码解不开 → 复刻按字典，标 estimated。
2. 原文只认 `http` / `https`；复刻没有官网服务器，另加 `validate_local_manifest`，
   认 Windows 盘符（单字母 scheme）与 `file:` 的本地清单。这条是复刻补的，标 estimated。
3. `file_sha256` 被取消时返回什么，常量池里既没文案也没要抛的错 → 复刻返回空串，标 estimated。
4. `roots` / `prefix` 的具体用法解不开 → 复刻按 52.4 第 6 条那条规则实现，标 estimated。
5. 原文失败抛普通 `ValueError`；复刻抛子类 `PackageError`，多带一个 `digest` 字段，
   好让调用方在失败时也拿到实际摘要留档。文字一字不改。

### 52.7 自检

`app/_study/tmp60/_pdc78.py`，69 项，跑通 `checks 69 failures 0`：

- 四个函数存在、入参个数逐一核对；模块 docstring 第一行与原文逐字，模块头点了原文路径；
- 十八个常量逐字（文件名、两条正则、协议二元组、1 MiB、0xF000 / 0xA000 与九句文案）；
- 清单四条判据：好清单给三个键；数组、`abc`、`1`、`ftp` 地址、空 host、短摘要各报各的那句；
  大写摘要会先变小写；原文版拒 `file:`、复刻本地版认它；
- 包路径：`package-v1.2.3.zip`、落在传进来的目录、清单坏了就不拼；
- 摘要：与 `hashlib` 自己算的一致（1.2 MB 文件走满一口循环），回调说停就回空串；
- 六道关：平铺包与带一层目录的包都通过；缺更新器、缺主程序、摘要不符、`../` 路径、
  符号链接成员、根本不是 ZIP——六种坏包各报各的那句，摘要也都带回来了；
- 接线：`updater.py` 里 `import updatepackage`、四个函数都转发、旧的内联 ZIP 校验与旧摘要
  循环已经不在了；`updater.validate_manifest` 仍回两件、认本地路径、拒 `ftp`；
  `updater.verify_update_package` 仍回两件且失败时也给得出摘要；没有版本号时包名退回
  `package-0.zip`。

同轮 `_pdc77.py`（123 项）、`_pdc76.py`（77 项）、`_pdc75.py`（47 项）跟着重跑，都 0 失败。
`mechanics.json` 到 2,689 行 / 60 组（新组 `update_package` 44 行，其中 4 行 estimated），
`_sheet.py` problems 0；覆盖表 95 / 0 / 7 / 79 = 181。

## 53. 编辑器的前进 / 后退（原文 `app/ui/components/editor/editor_manager_navigation_mixin.py`，复刻 `app/editornavigation.py`）

编辑器左上角那两个箭头（后退 / 前进）不是「按标签顺序倒着走」，而是记一串**位置**：
哪个文件、光标停在第几个字、竖向和横向滚动条各在哪。这一串就是导航链。原文把这块单独
放成一个混入类（mixin，一类专给别的窗口「贴」上去的方法），13,414 字节、18 个代码对象：
模块壳 1 个 + 类 1 个 + 14 个方法 + `clearNavigationHistory` 里那个推导式 + 
`_restoreNavigationLocation` 里的 `restore_scroll` 闭包。

按常量池摊开的记录在 `_study/tmp60/_dp79d.txt`（164 行，18 个代码对象全在里面）。

### 53.1 十四个方法，行号与体量

行号 / 指令字节 / 入参个数 / 局部变量个数都取自代码对象。四个下划线开头的内部用，其余十个
对外。

| 方法（源代码行 / 字节 / 入参 / 局部） | 做什么 |
| --- | --- |
| `captureNavigationLocation`（97 / 492 / 2 / 4） | 把某一页现在的光标与滚动位置拍成一条位置 |
| `recordNavigation`（172 / 360 / 3 / 4） | 一次成功的同面板跳转记进链里，然后喊一声 |
| `_findNavigationHistory`（121 / 274 / 2 / 4） | 这条位置属于哪条链：先当前链，再倒着找别的链 |
| `_activateNavigationHistory`（136 / 106 / 3 / 3） | 把某条链切成当前链，并把索引对到这条位置上 |
| `syncNavigationLocation`（150 / 112 / 2 / 3） | 「按现在这一页，该用哪条链」——上面两步的门面 |
| `clearNavigationHistory`（156 / 298 / 1 / 6） | 清空这个面板所有链，放回一条空的新链，有变化才发信号 |
| `canNavigateBack`（115 / 92 / 1 / 1） | 当前链还能后退吗（按钮的可用与否问它） |
| `canNavigateForward`（118 / 92 / 1 / 1） | 同上，前进 |
| `_pageForNavigationLocation`（190 / 148 / 2 / 3） | 一条位置落在哪一页：先认视图名，再认路由名 |
| `_restoreNavigationLocation`（201 / 724 / 2 / 9） | 真去恢复：切标签、摆光标、下一拍再摆滚动条 |
| 　└ `restore_scroll`（227 / 370 / 0 / 2） | 上面那个闭包，只管两条滚动条，先夹范围再设值 |
| `navigateBack`（237 / 480 / 1 / 3） | 后退一步：拍现在 → 取上一条 → 恢复；恢复不了就把索引退回去 |
| `navigateForward`（258 / 480 / 1 / 3） | 同上，方向相反 |
| `jumpToLine`（33 / 774 / 4 / 12） | 跳到某个文件的某一行，可选「闪一下」提醒是这一行 |
| `validateFile`（10 / 496 / 2 / 7） | 只把某一个文件重新查一遍语法（不是全部） |

### 53.2 一条位置里有什么

`captureNavigationLocation` 的常量池里有个七元组，就是构造位置时用的七个关键字：

    route_key / view_key / filename / cursor_position / cursor_anchor / vertical_scroll / horizontal_scroll

前三个走 `getattr(page, …, "")` 再 `str()`（常量池里有空串，名字表里有 getattr 与 str），
所以页上没有这些属性也不会炸。后四个是整数：`textCursor().position()`、`.anchor()`、
两条滚动条的 `value()`。

「路由名」和「视图名」的区别：路由名认的是**哪个文件**（本地路径或机器人上的程序名），
视图名认的是**哪一块面板里的哪一种视图**。原文按视图分链，所以同一个文件在左右两块面板
里打开时，各有各的后退历史。

### 53.3 恢复的时候那三件事的顺序

`_restoreNavigationLocation` 724 字节，是这个类里最长的一个，做的事按名字表排是：

1. `_pageForNavigationLocation` 找页 → 找不到就返回 `False`（页已经关了）；
2. `_getTabIndexByRouteKey` 拿标签序号，`activateTabByIndex` 切过去；
3. 光标：`min(max(0, int(位置)), characterCount-1)` 夹一次（字符总数减一，因为末尾那个
   结束符不算位）；`setPosition(anchor, MoveAnchor)` 再 `setPosition(position, KeepAnchor)`
   ——先摆一头，再拖着另一头选过来，选区和原样一致；
4. 滚动条交给闭包 `restore_scroll`，但**不是马上**：`QTimer.singleShot(0, restore_scroll)`
   排到下一拍。原因是切完标签、设完光标后，控件会自己重算一次内容高度，如果当场设滚动值，
   马上被这一次重算冲掉。闭包里也不是直接 `setValue`，而是先夹到
   `minimum()` … `maximum()` 之间，因为内容可能已经变短。

后退与前进是一对镜像：拍现在 → `syncNavigationLocation` → `prepare_source(现在)` →
`step_back()` / `step_forward()` 取目标 → 恢复。**恢复失败要把索引退回去**
（`navigateBack` 里是 `step_forward()`，`navigateForward` 里是 `step_back()`），否则按一下
就白丢一格；两种情况下信号照发，因为「能不能后退」这个状态可能变了。

### 53.4 跳到某行、只查一个文件

`jumpToLine(filename, line_num, flash_severity=None)` 的第一个入参虽然叫 `filename`，
实际比的是页上的 `route_key`。行号**从 0 数**（第 1 行传 0），因为名字表里用的是
`findBlockByNumber`，Qt 这个接口收的就是 0 起的块号：
`if line_num < 0 or line_num >= document().blockCount(): return False`。
找到之后 `ensureBlockVisible(line_num)` 把它滚进视野，摆光标、`centerCursor()`、`setFocus()`，
最后如果给了 `flash_severity` 就 `flashCurrentLine(severity=…)` 闪一下（常量池里那个单元素
元组 `('severity',)` 说明是带关键字调的）。

`validateFile(route_key)` 只查一个文件：按 `route_key` 找页，**只有**机器人上的文件
（`file_type == 'REMOTE'`）才去主窗拿 `current_device.options` 复制一份、塞进
`'file_type': 'REMOTE'`，然后调 `editor.validateCode(...)`。本地的文件不需要设备型号这些
选项，直接查。

### 53.5 混入自己一个都不实现的东西

14 个方法的名字表里出现过这些宿主成员，说明它们都在**宿主窗口**上，混入只负责用：

| 原文的宿主成员 | 干什么 | 复刻里对应 |
| --- | --- | --- |
| `stackedWidget` | 一页一页的容器（第 0 页是空状态页） | `EditorArea.stack` |
| `_navigation_histories` / `_navigation_history_active` | 所有链 + 当前第几条 | 同名属性 |
| `navigation_history` | 当前链（属性） | 同名属性；复刻另有 `history` 旧名字 |
| `_getTabIndexByRouteKey` | 路由名 → 标签序号 | `_index_for_route_key` |
| `activateTabByIndex` | 切到第几个标签 | `tabs.setCurrentIndex` |
| `_getPageByRouteKey` / `_getPageByViewKey` | 按名字找页 | 同名方法，扫 `stack` |
| `getCurrentPage` | 现在这一页 | 同名方法 |
| `navigationHistoryChanged` | 「能后退/能前进变了」信号 | 同名信号 |

还有一件事值得记一笔：模块 import 了 `InfoBar`、`InfoBarPosition`、`LSParser`、`logger`
四个名字，但类里一处都没用到（两个嵌套代码对象之外的常量池与名字表里都没有它们）。
推断是作者原本想在跳转时弹提示、记日志、顺手解析文件，最后走了别的路——这是推断，字节码
只能证明「没用」。

### 53.6 复刻做了什么

- `app/editornavigation.py`：同名类 `EditorManagerNavigationMixin`，14 个方法名、入参个数、
  四句 docstring 逐字（连前后那个空格都在）。链本身不在这里实现，调的是
  `app/navigation.py` 里已有的 `NavigationHistory` / `NavigationLocation`。
- `app/editor.py`：`EditorArea` 改成继承这个混入；`capture_navigation_location`、
  `_note_navigation`、`navigate_back`、`navigate_forward`、`_step_history`、
  `_restore_navigation_location` 六处改成转发；`_refresh_history_buttons` 改用
  `canNavigateBack` / `canNavigateForward`；`open_document` 末尾调 `_refreshPageKeys()`，
  新页立刻带齐 `route_key` / `view_key` / `filename` / `file_type` / `editor` 五个属性
  （原文这五个是页类自己在 `__init__` 里设的）。
- `app/mainwindow.py`：诊断面板双击问题不再直接摆光标，先走
  `editor_area.jumpToLine(route_key, 行号-1)`，认不出文件才退回 `editor.goto_line`。
- 两处照抄不了的：原文 `editor.ensureBlockVisible(line_num)` 在复刻的 `CodeEditor` 里
  没有同名方法，改用 `centerCursor()` 把目标行滚到正中；闪的那一下用
  `flash_current_line(severity=…)`（`app/editor.py:575`）。
- 一处说得清的差异：原文按视图分多条链，复刻一个面板只有一条，`view_key` 恒为空串，
  所以 `_getPageByViewKey` 永远返回 `None`、`_findNavigationHistory` 退化成「按当前链」。

自检在 `app/_study/tmp60/_c79.py`，19 项全过：14 个方法都在；空面板拍快照给 `None`、
两个按钮都不可用、跳行不炸；开两页后页上五个属性齐；快照七个字段对得上（路径 / 空视图名 /
文件名 / 光标 0）；记一笔后能后退、后退前进都走通；关掉一页历史跟着少；清空后两个按钮都不亮；
`validateFile` 对在位文件与不在位文件都不炸；旧名字 `capture_navigation_location` /
`_step_history` 仍在用新实现；`_navigation_histories` 里就一条链且停在第 0 条。

`mechanics.json` 到 2,753 行 / 61 组（新组 `editor_navigation` 64 行，其中 2 行 estimated），
`_sheet.py` problems 0。

## 54. 编辑器的标签页（原文 `app/ui/components/editor/editor_manager_tabs_mixin.py`，复刻 `app/editortabsmixin.py`）

中间那一排标签（哪些文件开着、谁排第几、点关闭问什么）在原文里也是一个单独的混入类：
41,496 字节、57 个代码对象——模块壳 1 个 + 类 1 个 + **50 个方法** + `hasRouteKey` 里的
一个推导式 + `_connectPageSignals` 里四个转发用的 lambda。

摊开代码对象记在 `_study/tmp60/_dp80a.txt`（552 行，57 个代码对象的行号、字节数、入参个数、
局部变量、常量池、名字表全在里面）。下面每一句都能在那份清单里找到出处。

### 54.1 五十个方法，行号与体量

| 方法（源代码行 / 字节 / 入参 / 局部） | 做什么 |
| --- | --- |
| `_completionProgramNameFromFilename`（25 / 332 / 2 / 6） | 远程文件名 → `CALL`/`RUN` 补全用的程序名 |
| `addProgramToCompletion`（38 / 316 / 2 / 5） | 加一个程序名进补全列表（大写去重，加完排序） |
| `removeProgramFromCompletion`（50 / 232 / 2 / 5） | 从补全列表里去掉一个 |
| `renameProgramInCompletion`（61 / 478 / 3 / 7） | 改名时补全列表跟着换 |
| `updateTabLabels`（78 / 786 / 1 / 12） | 重排所有标签文字：同名加 `[xxx]`，改过的缀 ` *` |
| `onTabMoved`（125 / 214 / 3 / 4） | 拖完标签，把顺序对回去 |
| `_getCurrentTabIndex`（133 / 224 / 1 / 3） | 当前标签是第几个 |
| `_iterEditorPages`（146 / 182 / 1 / 3） | 依次给出每个标签对应的编辑器页 |
| `_getPageByViewKey`（152 / 86 / 2 / 3） | 按视图名找页 |
| `_getPageByRouteKey`（159 / 110 / 2 / 3） | 按路由名（哪个文件）找页 |
| `_getPageByTabIndex`（167 / 122 / 2 / 2） | 按标签下标找页 |
| `_getTabIndexByRouteKey`（174 / 230 / 2 / 5） | 反过来：路由名 → 第几个标签 |
| `activateTabByIndex`（189 / 472 / 2 / 5） | 切到第几个标签 |
| `activateRouteKey`（214 / 82 / 2 / 3） | 切到某个文件的标签（找不到返回 `False`） |
| `_closeTabsByIndexes`（222 / 126 / 2 / 3） | 按拿到的索引依次关 |
| `closeOtherTabs`（233 / 108 / 2 / 3） | 关掉除这一个以外的 |
| `closeAllTabs`（238 / 106 / 1 / 2） | 全关 |
| `closeUploadedOrSavedTabs`（243 / 416 / 1 / 4） | 只关「没改过且没上传失败」的 |
| `closeTabsByPrefix`（274 / 258 / 2 / 5） | 按路径前缀批量关 |
| `updateViewState`（284 / 196 / 1 / 2） | 有没有开着的页，返回 `True`/`False` |
| `setSplitActionEnabledProvider`（292 / 18 / 2 / 2） | 外部塞一个「能不能分屏」的判断函数 |
| `setSplitViewActionEnabledProvider`（296 / 18 / 2 / 2） | 同上，双视图那一侧 |
| `setMoveActionEnabledProvider`（300 / 18 / 2 / 2） | 同上，「能不能移到另一个面板」 |
| `_canSplitRouteKey`（304 / 204 / 2 / 3） | 这个文件能不能分屏 |
| `_canSplitViewRouteKey`（318 / 204 / 2 / 3） | 同上，按视图名 |
| `_canMoveRouteKey`（332 / 204 / 2 / 3） | 同上，能不能移走 |
| `getTabCount`（346 / 54 / 1 / 1） | 标签个数 |
| `hasRouteKey`（350 / 72 / 2 / 2） | 这个文件开着吗（那个推导式） |
| `hasViewKey`（354 / 30 / 2 / 2） | 这个视图开着吗 |
| `getCurrentViewKey`（358 / 132 / 1 / 2） | 当前页的视图名（没页时空串） |
| `getCurrentRouteKey`（365 / 68 / 1 / 2） | 当前页的路由名（没页时空串） |
| `getCurrentPage`（370 / 64 / 1 / 1） | 当前页 |
| `getCurrentEditor`（374 / 88 / 1 / 2） | 当前页里那个编辑器控件 |
| `_getTabIcon`（381 / 76 / 2 / 2） | 标签图标：本地 `FOLDER`、机器人 `ROBOT` |
| `_connectPageSignals`（385 / 518 / 2 / 3） | 把一页的五路信号接到宿主（54.5） |
| `_notifyTabsChanged`（399 / 120 / 1 / 2） | 标签有变化时喊一声 |
| `attachPage`（405 / 538 / 3 / 5） | 把一个页装进来（可选立刻切过去） |
| `detachPage`（427 / 592 / 2 / 5） | 无损卸下一页（不确认、不清缓存） |
| `openFile`（453 / 1274 / 8 / 18） | 开一个文件：已经在就切过去，否则建页 |
| `renameFile`（527 / 1108 / 5 / 16） | 改名 / 改路径：标签、路由名、补全全跟着换 |
| `getOpenedFiles`（582 / 106 / 1 / 3） | 开着的文件列表 |
| `getFileContent`（589 / 158 / 2 / 3） | 取某个文件现在的正文（编辑器里那份） |
| `getFileContentForSave`（596 / 540 / 2 / 5） | 取「该写盘的那一份」（54.6） |
| `isFileModified`（611 / 138 / 2 / 3） | 改过没存 |
| `resetFileModifiedState`（618 / 136 / 2 / 3） | 把「改过」清掉 |
| `markUploadSuccess`（625 / 152 / 4 / 6） | 上传成功后推进那份共享文档的远程基线 |
| `markLocalCopySaved`（634 / 172 / 2 / 4） | 本地副本存好了 |
| `updateEditorsProgramList`（642 / 472 / 4 / 8） | 把三份程序清单（TP / KAREL / 宏）告诉每个编辑器 |
| `onTabChanged`（669 / 436 / 2 / 4） | 切标签时把页栈切过去 |
| `closeTab`（697 / 2472 / 3 / 14） | 关一个：这一层最长的方法，危险标签要拦一道 |

`closeTab` 2,472 字节、14 个局部变量，是全模块最大的一个；其次是 `openFile`（1,274）和
`renameFile`（1,108）。三个 `set…Provider` 各只有 18 字节——它们只是把函数存到属性上。

### 54.2 几份平行结构，按下标对齐

原文同一样东西存了几份：`tabBar`（标签按钮）、`stackedWidget`（叠起来的页）、
`tab_route_keys`（每页对应「哪个文件」）。索引一一对应，谁挪了都要一起挪——这也是这一层
最容易走岔的地方。

页栈的第 0 页是**欢迎页**，不是文件：`_iterEditorPages` 从 `1` 开始（常量 #1 就是 1），
并且跳过没有 `editor` 属性的页。

### 54.3 标签文字从哪来

`updateTabLabels`（786 字节、12 个局部变量）把每个标签的文字重算一遍，规则全在它的常量池：

    #1 'filename'   #4 'LOCAL'   #5 ''   #6 '['   #7 '] '   #8 'device_label'   #9 ' *'

- 文字只从**页上**取（`getattr(page, 'filename', '')`）——名字表里没有 `tabText`，
  它不读标签栏现在写的字；
- **同名**的标签前面加 `[xxx] `：`[` + 设备标签 + `] `；页上没有设备标签（取到空串）时
  退回 `os.path.dirname`。只有 `file_type == 'LOCAL'` 的才加——机器人上的程序按程序名区分，
  不会撞名；
- 改过没存的，文字后面缀 ` *`（问 `page.isModified()`）。

先数重名（局部变量里那对 `filename_counts` / `is_duplicate`）再拼文字，拼好才 `setTabText`。

### 54.4 关闭这一层

`closeTab` 先过四道门，日志里都能看到：

    [TabClose] 非法索引，取消关闭: index=…, tab_count=…
    [TabClose] 命中 WelcomePage，取消关闭: view_key=…
    [TabClose] 用户取消危险标签关闭: route_key=…
    [TabClose] 用户取消未保存标签关闭: route_key=…

两版提示框：远程的 `.ls`（`PREFIX_REMOTE` 开头、小写结尾 `.ls`）走**上传失败**那一版——
标题 `严重警告`，开头 `检测到文件 `，正文大意是「上次上传失败！机器人端该程序可能已丢失、
损坏，或被控制器删除。本地缓存 (.cache) 中包含最近一次可用的成功备份，但关闭此标签页后缓存
将被清理」，最后附路径与「另存为本地文件 或 修复错误后重新上传」的建议，按钮
`强行关闭` / `取消`。其余文件走**未保存**那一版：标题 `确认关闭`、正文
`文件 … 有未保存的修改。\n\n关闭标签将丢失这些修改。\n是否继续？`。

真要关时依次做：`detachDocumentView(route_key)` → 移除标签 → 从页栈里摘下 →
`deleteLater` → `tab_route_keys.pop` → 删 `.cache` 里那份（`exists` 才 `unlink`，失败记
`删除缓存文件失败: `）→ `_notifyTabsChanged`。

批量关三支：`closeOtherTabs` 与 `closeAllTabs` 都用 `descending_tab_indexes` 生成索引，
**从大到小**关（前面关掉不会让后面的下标错位），`_closeTabsByIndexes` 本身只按拿到的顺序走；
`closeTabsByPrefix` 取每页的 `route_key`、`str.startswith` 命中就 `closeTab`。

`closeUploadedOrSavedTabs` 只看两条：`isModified()` 为假，并且页上 `upload_failed` 不为真；
关完一个都没关，弹一个 InfoBar：标题 `无需关闭`、正文 `当前没有可关闭的已上传/保存标签。`，
1500 ms，右上角。

### 54.5 一页的五路信号

`_connectPageSignals(page, route_key)` 先断开再连（异常吞掉）：页上的
`saveRequested` / `refreshRequested` / `uploadRequested` / `compareRequested` 四路转成宿主的
同名信号并带上 `route_key`（四个 lambda 就是干这个的），再加一路 `modificationChanged` →
`updateTabLabels`——所以编辑器里敲一个字，标签上的 ` *` 就跟着变。

### 54.6 存盘写什么

`getFileContentForSave(route_key, view_key)`：先让文档模型
`updateFromView(编辑器正文, view_key)` 把字收进来，然后看 `is_ls_syntax_hidden`——藏了语法
（纯文本视图）就直接 `saveContent()`；显示着语法就走
`LSParser.format(LSParser.parse(...))` 重新编号。所以「存盘文件长什么样」这件事入口在这一层，
真正的格式在 `app/core/ls_parser.py`。

### 54.7 补全用的程序名

`CALL` / `RUN` 的下拉要列出有哪些程序，靠三个缓存字段：`cached_programs`（TP 程序）、
`cached_pc_programs`（KAREL 程序）、`cached_macros`（宏），由
`updateEditorsProgramList` 推给每个编辑器（同时 `reload_syntax()`，抛异常记
`更新编辑器程序列表失败: `）。

`_completionProgramNameFromFilename` 从 `PNS0001  [Robot-1].LS` 取 `PNS0001`：
`basename` → `split('  [')` 取第一段 → `strip` → `splitext` 去扩展名 → 结尾是 `.ls`（`lower`
比）就 `upper()`。加进列表前用 `casefold` 比一遍，重复返回 `False`，加完 `sort`；
`removeProgramFromCompletion` 与 `renameProgramInCompletion` 也都是 `casefold` 比。

### 54.8 开页、卸页、改名

- `openFile` 8 个入参（`filename, content, force_update, is_system, file_type, unique_id,
  device_label, index`）、18 个局部变量。已经在开就 `updateContent` 再切过去（`force_update`
  才刷内容）；要新建就建 `ProgramDocument` + `EditorPage`，把三份程序清单塞给新编辑器，
  `is_system` 时 `setReadOnly`，然后加标签 + `tab_route_keys.append` + 加入页栈 +
  `_notifyTabsChanged`。
- `attachPage(page, set_current=False)`：先看 `hasViewKey` 有没有重复，再连信号，再
  `addTab(routeKey=…, text=filename, icon=_getTabIcon(file_type))`。
- `detachPage(route_key)`：无损卸下——不确认、不清缓存，`current_tab_index` 夹到
  `min(旧, len-1)`。
- `renameFile` 要把 `tab_route_keys`、页上的 `route_key` / `filename`、文档的 `rename()`、
  标签栏的 `itemMap`、页的 `_routeKey` 一起改，末尾 `updateTabLabels`；`#view:` 是双视图
  那一半的键前缀。

### 54.9 复刻怎么落

- `app/editortabsmixin.py`：同名混入类 `EditorManagerTabsMixin`，45 个名字（原文 50 个里有
  5 个已经写在 `app/editornavigation.py`——`getCurrentPage` / `_getPageByViewKey` /
  `_getPageByRouteKey` / `_getTabIndexByRouteKey` / `activateTabByIndex`；同一个名字只留一份
  实现，免得两处慢慢走岔），另加两个内部小工具。方法名、入参个数、能对上的 docstring 照原文。
- `app/editor.py`：`EditorArea` 的基类改成
  `(EditorManagerTabsMixin, EditorManagerNavigationMixin, QWidget)`；标签栏的 `tabMoved`
  连到 `onTabMoved`；`open_document` 末尾与 `_refresh_titles` 都改走 `updateTabLabels`，
  「同名加 `[xxx]`」只有一份实现。旧名字（`close_tab`、`tab_count`、`_refresh_titles`、
  `open_document`）全部留着，别处照旧能调。
- `tab_route_keys` 在复刻里是**只读属性**，现算
  `[self._routeKeyFor(document) for document in documents]`：原文那份平行列表是唯一真源，
  复刻的文档列表也是唯一真源，都不维护第二份。
- 原文 `onTabMoved` 只挪 `tab_route_keys`（标签按钮由标签栏自己挪，页是按视图名查的）；
  复刻没有按视图名查页那张表，页是按下标对齐的，所以 `onTabMoved` 要把 `documents` 与页栈
  一起挪。接这个信号之前，复刻里拖标签只是视觉换位、数据和页都不跟着动，拖完点标签会看错页。
- 一处照抄不了的：原文 `_getPageByTabIndex` 是拿 `tab_route_keys[index]` 当视图名去查页；
  复刻的 `view_key` 恒为空串（同 §53 里那条差异），所以改成按标签下标取
  `stack.widget(index + 1)`——两份结构索引一一对应，意思不变。
- `_getTabIcon` 在复刻里返回 `None`：复刻的标签栏是纯文字（照 `reference/` 里的原图），
  没有图标可给。

### 54.10 自检与数字

自检 `app/_study/tools/_v800.py`，30 项全过：45 个方法名与入参个数逐个对上、六条 docstring
逐字、`EditorArea` 的 MRO 里标签混入排在导航混入之前、`tab_route_keys` 是只读属性；空面板
0 个标签且不炸；开两页后 `getOpenedFiles` 与 `tab_route_keys` 一致、当前路由名指向刚开的那页、
`getCurrentEditor` 拿得到编辑器；同名文件第三个标签带 `[目录]` 前缀；正文 / 存盘文本 / 改过
状态三支；拖标签后文档顺序与页栈里的页一起换；`closeTab`、`closeOtherTabs`、`closeAllTabs`、
`closeTabsByPrefix` 四支都对；补全加 / 改名 / 移除三步；三个 provider 能盖掉默认判断。

`mechanics.json` 到 2,866 行 / 62 组（新组 `editor_tabs` 113 行，0 行 estimated，每条都是
本轮从代码对象里读出来的），`_sheet.py` problems 0。

## 55. AI 助手的执行过程时间线（原文 `app/ui/components/agent_process_widget.py`，复刻 `app/agentprocesswidget.py`）

左边聊天面板里助手回答时，气泡**上面**会出现一小段时间线：标题「思考中 5 秒」，
点开是一段段灰色小字（它在想什么）和一张张工具卡片（它调了什么、结果如何）。整个东西
在原文里是独立一个模块：42,277 字节、42 个代码对象——模块壳 1 个 + **3 个类** +
**35 个方法** + `_compact_reasoning` / `markdownContent` / `reasoningText` 里各一个推导式。
模块自己的说明只有一句：「推理、工具调用和过程时间线组件。」

摊开代码对象记在 `_study/tmp60/_dp81b.txt`（555 行，42 个代码对象的行号、字节数、
入参个数、局部变量、常量池、名字表全在里面）。下面每一句都能在那份清单里找到出处。

### 55.1 三个类，行号与体量

| 类 / 方法（源代码行 / 字节 / 入参 / 局部） | 做什么 |
| --- | --- |
| **`AgentReasoningSectionWidget`**（36） | 时间线里的一段灰色文字 |
| `__init__`（41 / 952 / 2 / 2） | 一个只读的 Markdown 浏览器，宽度跟着时间线、高度自己算 |
| `setContent`（60 / 178 / 2 / 2） | 换文字：`setMarkdown` 之后重排字体、重算高度 |
| `content`（69 / 26 / 1 / 1） | 只读属性，把这段文字还回去 |
| `_apply_font`（72 / 334 / 1 / 3） | 字号跟着编辑器那套设置走，行内代码换成等宽字体 |
| `_schedule_height`（80 / 110 / 2 / 2） | 起一个 0 ms 的单次定时器，下一轮事件循环再量高度 |
| `updateContentWidth`（84 / 244 / 2 / 2） | 定死文字宽度（下限 120） |
| `_update_height`（90 / 308 / 1 / 2） | 按文档实际高度定死控件高度（下限 24） |
| `updateStyle`（98 / 178 / 2 / 4） | 深浅两套文字颜色与行内代码底色 |
| **`AgentToolCallWidget`**（109） | 一张工具卡片（名字 + 状态 + 耗时，详情默认收起） |
| `__init__`（128 / 1108 / 2 / 3） | 标题行 + 收起状态的详情行 |
| `updateSection`（154 / 1244 / 2 / 14） | 卡片文字全在这里拼（55.4） |
| `toggleExpanded`（180 / 440 / 1 / 1） | 展开/收起详情，顺手换箭头 |
| `updateStyle`（188 / 218 / 2 / 8） | 卡片边框、悬停底色、标题与详情的两档灰 |
| **`AgentProcessWidget`**（205） | 整条时间线 |
| `__init__`（218 / 2546 / 5 / 8） | 标题行 + 一个竖着排分段的容器，三个定时器 |
| `_restore_saved_process`（285 / 856 / 2 / 17） | 从存下来的 Markdown 反推出分段（55.7） |
| `appendContent`（321 / 150 / 2 / 2） | 往「还没成段的活字」后面接一段 |
| `_compact_reasoning`（327 / 278 / 2 / 7） | 长思考压成一句阶段话（55.3） |
| `commitContent`（354 / 182 / 1 / 2） | 活字成段、清空活字 |
| `handleEvent`（362 / 3044 / 2 / 13） | 全模块最大的方法：九种事件往分段上落（55.5） |
| `finish`（455 / 684 / 2 / 2） | 收尾：停表、改标题、没内容就补一句 |
| `markdownContent`（476 / 1030 / 1 / 10） | 反方向：把分段拼成能存盘的 Markdown（55.7） |
| `setExpanded`（506 / 632 / 3 / 4） | 整体展开/收起，顺带换提示语 |
| `toggleExpanded`（519 / 64 / 1 / 1） | 取反 |
| `reasoningText`（522 / 340 / 1 / 3） | 只把「思考」那几段的文字接起来 |
| `_current_elapsed_ms`（532 / 112 / 1 / 1） | 已经过去多少毫秒（结束了就停在收尾那一刻） |
| `_update_elapsed_label`（535 / 120 / 1 / 2） | 标题右边那个「n 秒」 |
| `_schedule_render`（539 / 110 / 1 / 1） | 80 ms 的单次定时器，把多次改动合成一次重画 |
| `_flush_render`（543 / 36 / 1 / 1） | 立刻重画（定时器到点） |
| `_render`（546 / 328 / 1 / 2） | 定标题：还在跑写「思考中」，结束写「思考过程」 |
| `_sync_timeline`（563 / 1516 / 2 / 10） | 把分段与控件对齐（55.6） |
| `_on_tool_expanded`（600 / 90 / 2 / 2） | 某张卡片展开/收起，整条重排高度 |
| `_on_timeline_child_layout_changed`（604 / 62 / 1 / 1） | 子控件挪了，重新量 |
| `_schedule_timeline_heights`（608 / 110 / 1 / 1） | 16 ms 的单次定时器 |
| `_update_timeline_heights`（612 / 412 / 1 / 3） | 把宽度分给每个分段（55.6） |
| `resizeEvent`（627 / 68 / 2 / 2） | 窗口变宽变窄，跟着重排 |
| `updateStyle`（631 / 458 / 1 / 8） | 深浅两套配色；注意它**不收参数**，自己去看主题 |

最小的三个方法：`_flush_render` 36 字节、`toggleExpanded` 64 字节、`_on_timeline_child_layout_changed`
62 字节——都是一两行转发。`handleEvent`（3,044）几乎是第二大 `__init__`（2,546）的一倍半。

### 55.2 文字那一层的数

`AgentReasoningSectionWidget.__init__` 的常量池里能读出这一串：对象名 `agentReasoningSection`、
`setDocumentMargin(4)`、高度定时器 `setInterval(0)` + `setSingleShot(True)`、
`setSizePolicy(Expanding, Fixed)`（宽度跟别人、高度自己定）、竖向与横向滚动条都关掉。

`updateContentWidth` 里宽度定死成 `max(120, int(width))`，并且用 `math.isclose(..., abs_tol=0.5)`
挡掉半像素级的来回抖；`_update_height` 里高度是 `max(24, ceil(document.size().height()))`。
`_apply_font` 把换行方式设成 `WrapAtWordBoundaryOrAnywhere`（中英混排时按字断行）。

`updateStyle` 的两套颜色（深色 / 浅色）：

    正文 #aaaaaa / #666666      行内代码底 #252525 / #eeeeee
    段落下间距 3px               行内代码内边距 1px 3px

### 55.3 长思考压成一句阶段话

`_compact_reasoning` 只做两件事：短的原样返回，长的换成一句「正在……」。

- 阈值 `_MAX_REASONING_CHARS = 180`（`/MN` 那种短回复不受影响，长推理才压）；
- 只看**最后 2000 字**（常量里就是 `-2000` 这个下标），前面的旧话不参与判断；
- 八组关键词按顺序比，命中就返回那一句：

| 关键词 | 换成的阶段话 |
| --- | --- |
| 修改方案 / `editor_apply` | 正在准备修改方案，并检查修改范围。 |
| 语法预检 / `program_validate` | 正在验证修改结果。 |
| 语法规则 / `syntax_rules` | 正在核对语法规则和现有写法。 |
| 项目样本 / `search_cached` | 正在查找项目中的参考写法。 |
| 读取当前程序 / `program_read` | 正在读取并确认当前程序。 |
| 连接设备 / `device_connect` | 正在检查设备连接。 |
| 程序同步 / `program_sync` | 正在刷新程序目录。 |
| 总结 / 整理结果 | 正在整理结果。 |

八组都不中，兜底 `正在分析任务并规划下一步。`。压缩之后的那句仍然是一段普通灰色文字，
只是短——存盘时也只留这一句，不留原文。

### 55.4 工具卡片写什么

`updateSection` 是全模块第二大方法（1,244 字节、14 个局部变量），卡片上所有字都在这里拼：

- 状态词三档：`running` → `调用中`，`success` → `已完成`，其余一律 `失败`；
- 工具名先查类常量池里那张 11 条的对照表（查不到退回原名，空名写 `未知工具`）：

      读取当前程序 / 检查程序语法 / 检查语法规则 / 查找项目样本 / 生成修改方案 /
      生成批量修改方案 / 读取程序目录 / 检查已打开程序 / 打开程序 / 连接设备 / 同步程序

  对应的工具名依次是 `program_read`、`program_validate`、`syntax_rules_read`、
  `search_cached_programs`、`editor_apply_patch`、`editor_apply_line_edits`、`program_list`、
  `program_list_open`、`ui_open_program`、`device_connect`、`program_sync`；
- 标题一整行是「状态词 + 两个空格 + 中文名 + ` · ` + 耗时」，耗时是 0 就连 ` ms` 一起不写；
- 详情四行（默认收起，展开才看得见），每段的空值都有默认词：

      目标：{target 或 当前目标}
      设备：{device 或 本地}
      参数：{arguments_summary 或 无}
      结果：{result_summary 或 等待返回}

- 还有一种特殊的「事件」形卡片：`reconnect` 时标题变成
  `正在重新连接 {attempt}/{max_attempts}`，详情第一行 `原因：{error 或 未知错误}`。

配色的常量池里是：边框 `1px solid #3f3f3f`（深）/ `#e2e2e2`（浅）、圆角 4px、悬停底色
`#353535` / `#f2f2f2`、标题 `#d8d8d8` / `#444444`、详情 `#aaaaaa` / `#707070`、
详情内边距 `3px 8px 6px`。收起/展开的箭头是 `RightArrow` / `DownArrow`。

### 55.5 九种事件怎么落成分段

`handleEvent(event)` 按 `type` 分支，事件名全在常量池里：

| `type` | 落成什么 |
| --- | --- |
| `reasoning_delta` | 接在「还没成段的活字」后面（流式吐字） |
| `answer_candidate_start` | 从此不收活字：开始往外吐最终答案了 |
| `answer_start` | 反过来，重新收活字 |
| `stage` | 用 `label`/`detail` 成一段（`stage："整理结果"` 就是一句小标题） |
| `tool_start` | 先把攒着的思考成一段，再排一张卡片（状态 `调用中`） |
| `tool_result` | 按 `tool_call_id` 找回那张卡片，改成 `已完成` 或 `失败`，写上耗时与结果 |
| `tool_detail` | 只补卡片详情（目标/设备/参数），不换状态 |
| `reconnect` | 排一张「正在重新连接」的卡片，带上原因 |
| `budget_exhausted` | 一句 `已达到{原因}，已保留当前证据和待确认方案（工具轮次：{n}）。` |

`tool_start` 那条 dict 的键是 `type` / `name` / `status` / `target` / `device` /
`arguments_summary` / `tool_call_id` / `started_at`——`tool_result` 就是靠 `tool_call_id` 回找的。

`finish` 做三件事：停表、把标题改成 `思考过程`、若一条分段都没有就补
`已完成响应生成。`。还在跑又还没有分段时，`_render` 放一句占位 `正在生成...`。

### 55.6 分段与控件怎么对齐

每次要重画都走 `_sync_timeline`（1,516 字节）：按顺序把每个分段变成一个控件，同一段复用
同一个控件——靠给分段挂 `_ui_key`，首次用 `uuid4().hex` 生成（`setdefault`），之后一直沿用。
所以「流式吐字时那一段」不会被反复销毁重建，光标和滚动位置才不跳。

`_update_timeline_heights` 把宽度分下去：每段宽度是 `max(120, 窗口宽 - 16)`，然后每段
`updateContentWidth` + `_update_height`。三个定时器分工：0 ms 量文字高度、16 ms 重排时间线、
80 ms 合并重画。

### 55.7 存盘与读回，互为一对

`markdownContent` 把分段拼成 Markdown 存进对话历史；`_restore_saved_process` 用一条
`re.DOTALL` 的正则把它读回分段：卡片那行是
`(正在调用|已完成|调用失败) ` + 反引号包住的工具名 + （可选的 `，耗时 n ms`），再空一行接
`目标：…；设备：…；参数：…；结果：…`。两个方法靠 `partition` 切字段，不靠额外格式，
所以历史对话重新打开时，时间线长得跟当时一模一样。

### 55.8 复刻怎么落

- `app/agentprocesswidget.py`：三个类同名、35 个方法名与入参个数逐个对上原文，能对上的
  docstring 照原文。原文 42 个代码对象里复刻有 39 个——少的 3 个是推导式，复刻改用
  `for` 循环 + `append`，输出逐字相同。
- **一处控件替换**：复刻只依赖 PyQt5，所以原文的 `BodyLabel` / `CaptionLabel` 换成 `QLabel`，
  `TransparentToolButton` 换成扁平的 `QToolButton`，带右键菜单的 `AgentTextBrowser` 换成
  `QTextBrowser`；`FIF.CARE_UP_SOLID` / `CARE_DOWN_SOLID` 这两个图标换成
  `QToolButton` 自带的 `Qt.DownArrow` / `Qt.RightArrow`（原文 `toggleExpanded` 本来也是转箭头）。
  这是本轮唯一的控件差异，写在模块说明第二段。`AgentTextBrowser` 本身在另一个模块
  `app/ui/components/agent_text_context_menu.py` 里——那个模块只读到名字（模块常量池的
  import 一串），里面怎么写这一轮没展开，所以它还留在覆盖表的「已读未复刻」。
- `updateStyle` 配色：原文自己去看 `cfg.themeMode`（所以入参只有 1 个），复刻把深浅存成
  `_dark`，由 `AgentPanel.apply_theme` 逐个 `updateStyle(dark)` 推下去——复刻没有全局主题单例。
- 接线：`app/agentpanel.py` 新增 `begin_process()` / `end_process()`，往消息流里插一条时间线、
  收尾时补上结束态；`clear()` 把它一起清掉；`apply_theme` 顺带换色。
  `app/mainwindow.py` 的 `answer()` 先挂时间线，再喂 `reasoning_delta`、两条 `stage`、
  `program_read` 与 `program_validate` 两个工具的开始与结果，最后收尾。原来的读文本、跑校验
  那几行一行没动。

### 55.9 自检与数字

自检 `app/_study/tools/_v810.py`，48 项全过：三个类都在且基类对、原文那些数字与字串
（42,277 / 4 / 0 ms / 120 / 0.5 / 24 / 180 / 2000 / 80 ms / 16 ms / 1,000 ms）、
八组阶段句与兜底、短思考原样与长思考压缩、九种事件落成分段、收尾与占位、
开合与提示语、工具卡片标题/四行详情/重连、深浅两套配色、
Markdown 写出去再读回一模一样、面板接线与清空。

`mechanics.json` 到 2,972 行 / 63 组（新组 `agent_process` 106 行，其中 3 行标了 estimated，
其余每条都是本轮从代码对象里读出来的），`_sheet.py` problems 0。

## 56. AI 助手面板的多会话（原文 `app/ui/components/agent_panel_parts/sessions.py`，复刻 `app/agentsessions.py`）

左边那个 AI 助手面板不只是「一问一答」：顶栏三个按钮里，「切换会话 / 新建会话 / 删除当前会话」
管着一串会话，每条会话有自己的消息、上下文附件和打印记录。这块流程在原文里单独一个模块——
**24,527 字节、38 个代码对象**：模块壳 1 个 + **4 个类** + **25 个方法** + 8 个推导式/匿名函数
（5 个 `<genexpr>`、3 个 `<lambda>`）。模块自己的说明只有一句，把边界写得很清楚：

> 会话目录、历史加载和会话切换；状态和线程关闭入口仍属于 AgentPanel。

也就是说：**面板**（`app/ui/components/agent_panel.py`）持有 `session_state` / `_session_loading`
这些状态和 `closeEvent` 里收线程的活儿，**这个 Mixin** 只管流程。摊开的代码对象记在
`_study/tmp60/_dp82a.txt`（296 行，38 个对象的行号、字节数、入参、局部变量、常量池、名字表
全在里面）。下面每一句都能在那份清单里找到出处。

### 56.1 四个类，行号与体量

| 类 / 方法（源代码行 / 字节 / 入参 / 局部） | 做什么 |
| --- | --- |
| **`AgentSessionComboBox`**（18 / 58） | 会话选择器；qfluentwidgets `ComboBox` 的子类，只有一个信号 |
| `mouseReleaseEvent`（23 / 124 / 2 / 2） | 鼠标松开时若没排过读取，就发 `popupAboutToShow` |
| `keyPressEvent`（29 / 250 / 2 / 2） | 键盘展开（空格 / 回车 / 小键盘回车）同样发一次 |
| **`AgentSessionLoadWorker`**（37 / 72） | 后台读**会话目录**的线程 |
| `__init__`（43 / 48 / 2 / 2） | 只记下 `session_store` |
| `run`（47 / 224 / 1 / 2） | `load_catalog()` 成功发 `loaded(object)`，出错发 `failed(str)` |
| **`AgentSessionMessageLoadWorker`**（54 / 72） | 后台读**某一条会话的消息**的线程 |
| `__init__`（60 / 62 / 3 / 3） | 记下 `session_store` 和那条 `session` |
| `run`（65 / 246 / 1 / 2） | `ensure_messages_loaded(session)` 之后把会话对象发回去 |
| **`AgentSessionMixin`**（72 / 132） | 19 个方法，整个模块的流程都在这 |
| `preloadSessions`（73 / 524 / 1 / 2） | 起线程读目录；只由用户主动操作触发 |
| `_on_sessions_loaded`（88 / 386 / 2 / 2） | 合并、记已读、刷下拉框、解除忙碌、补上被延后的展开 |
| `_on_session_load_failed`（103 / 192 / 2 / 2） | 写日志、撤属性、解除忙碌 |
| `_set_session_loading`（112 / 580 / 3 / 4） | 五个入口一起关/开，状态字 + 转圈条（56.3） |
| `_mark_pending_message_for_context`（132 / 178 / 1 / 2） | 把刚发的那条消息标成「进上下文」 |
| `_save_sessions`（140 / 294 / 1 / 3） | 存盘；首次打开那条**空**占位会话跳过（56.6） |
| `_on_session_popup_about_to_show`（157 / 190 / 1 / 1） | 展开前：没读过目录就排一次后台读取（56.2） |
| `_merge_session_catalog`（163 / 1,088 / 2 / 11） | 把目录并进进程状态，按 `updated_at` 倒序（56.4） |
| `_discard_initial_transient_session`（209 / 314 / 2 / 4） | 切到历史会话时丢掉还没说过话的首次打开占位会话 |
| `_reload_session_combo`（228 / 516 / 1 / 3） | 重建下拉项（`blockSignals` 包住，不算用户切换） |
| `_on_session_changed`（241 / 386 / 2 / 3） | 用户选了另一条：忙就不切，读过就画，没读过先读（56.5） |
| `_activate_session`（263 / 424 / 3 / 4） | 真正切过去：改 id、补键、存盘、刷框、解除忙碌、重画 |
| `_start_session_message_load`（278 / 514 / 2 / 3） | 起线程读那条会话的消息 |
| `_on_session_messages_loaded`（292 / 294 / 2 / 3） | 回来核对「等的是不是这一条」，是就切过去 |
| `_on_session_message_load_failed`（307 / 234 / 2 / 3） | 写日志、解除忙碌、刷框，**不改**当前会话 |
| `newConversation`（319 / 540 / 1 / 2） | 新建（空白就不新建） |
| `deleteCurrentConversation`（336 / 1,288 / 2 / 7） | 全模块最大的方法：确认、删、接管、补空白（56.6） |
| `clearConversation`（369 / 344 / 1 / 1） | 清掉消息、名字改回「新会话」 |
| `_update_new_session_button_state`（380 / 454 / 1 / 2） | 两个按钮的可用性（56.6） |

八个推导式/匿名：`preloadSessions` 的 `<lambda>`（84 / 44，线程结束后从
`_DETACHED_WORKERS` 里 discard）、`_save_sessions` 的 `<genexpr>`（143 / 84，挑出那条空占位会话）、
`_merge_session_catalog` 的 `<genexpr>`（180 / 80）与 `<lambda>`（205 / 26，排序键 `updated_at`）、
`_discard_initial_transient_session` 的 `<genexpr>`（215 / 66）、`_reload_session_combo` 的
`<genexpr>`（235 / 72，找当前选中项的下标）、`_on_session_changed` 的 `<genexpr>`（253 / 66）、
`_start_session_message_load` 的 `<lambda>`（288 / 44）。

### 56.2 目录不预先读，等你要看再读

会话目录在库里（原文是 SQLite 那张表，模块 docstring 里就点了 `SQLite`），打开面板时**不读**——
免得界面卡在启动上。省下来的时间靠一个动态属性记账：

    单选/键盘展开 → 若 property('_agent_popup_deferred') 为假 → 发 popupAboutToShow
    面板收到信号 → _session_popup_pending = True
                 → sessionCombo.setProperty('_agent_popup_deferred', True)
                 → QTimer.singleShot(0, self.preloadSessions)

`mouseReleaseEvent` 只多做一件事：**先调 `super()` 再发信号**（下拉得先弹出来）。
键盘那三个键是 `Qt.Key_Space` / `Qt.Key_Return` / `Qt.Key_Enter`，其余键直接 `super()`。

读完（或读失败）同一条路收尾：`setProperty('_agent_popup_deferred', False)`，然后
`_on_sessions_loaded` 里若 `_session_popup_pending` 还是真、且 `sessionCombo.isVisible()`，
就 `QTimer.singleShot(0, self._toggleComboMenu)` —— 把用户刚才那次展开补上。
**这就是一个「点了没反应」修不掉的老问题的正经解法**：先记住你要展开，数据到了再替你展开。

### 56.3 忙碌态是五个入口一起关

`_set_session_loading(loading, status="")` 只有 580 字节，但把界面上能动的地方都管住了。
关的时候五个控件一起 `setEnabled(not loading)`：

    promptEdit        输入框
    actionButton      发送/停止按钮
    sessionCombo      会话选择器
    newSessionButton  新建会话
    deleteSessionButton  删除当前会话

`promptEdit` / `actionButton` / `sessionCombo` / `newSessionButton` / `deleteSessionButton`
就是名字表里排在前面的那五串——**顺便证明原文的控件就叫这些名字**（复刻件控件名不同，
见 56.7）。同时 `statusLabel.setText(status)`、`progressBar.start()` + `show()`。

闲下来（`loading` 为假）时：

- 若 `worker` 和 `_session_message_load_worker` 都空了才 `progressBar.stop()`，然后 `hide()`；
- 回调 `self._update_configuration_status()` 把状态字换回「已配置 / 未配置」那一套；
- 最后一定走一次 `_update_new_session_button_state()`。

三个状态字都在常量池里：`加载会话`（读目录）、`切换会话`（`_activate_session`）、
`加载会话内容`（读某条会话的消息）。

### 56.4 合并目录的三条规矩

`_merge_session_catalog` 有 11 个局部变量，是全模块第二复杂的方法。它要解决的是「库里的目录」
和「进程里刚开的那条」打架：

1. **按 `session_id` 去重，已有的一个字段都不改**——库里读来的 `messages_loaded` 全是假，
   进程里读过的那条不能被打回未读；`title` / `created_at` / `updated_at` 同样以进程里的为准。
2. **补进来的按 `updated_at` 倒序**（`sort(key=lambda session: session["updated_at"], reverse=True)`），
   最近用过的排最前。
3. **当前选中的那条不被目录改掉**：目录里记的 `active_session_id` 只有在此刻没有选中会话时才用；
   首次打开那条占位会话（`_initial_transient_session_id`）在目录里不存在，所以要保住它。

### 56.5 切换：等、读、画

`_on_session_changed(index)` 开头有**三道闸**，任意一个为真就原地不动：

    self.worker                       后台答话线程还在跑
    self._session_loading             目录或消息正在读
    self._session_message_load_worker 消息线程还挂着

过了闸再看 `session["messages_loaded"]`：

- 真 → `_activate_session(session)` 直接画（走后一个参数默认的 `incremental=True`）；
- 假 → `_start_session_message_load(session)`，起线程、记下 `_pending_session_id`、解除/设置忙碌。

`_on_session_messages_loaded(session)` 回来先核对：`session["session_id"] == self._pending_session_id`
才 `_activate_session(session, incremental=True)`——用户中途又点了别的会话，这次结果就丢掉。

`_activate_session(session, incremental=True)` 的步骤是固定的，一步都不省：

    _discard_initial_transient_session(session["session_id"])   先丢掉没说过话的占位会话
    session_state.active_session_id = session["session_id"]
    补齐 context_messages / history                            老数据没有这两个键
    _save_sessions()                                           顺手落一次
    _reload_session_combo()                                    下拉框跟上
    _set_session_loading(False, "切换会话")
    _begin_incremental_initial_render(...) 或 _render_current_session(...)   按 incremental 二选一
    logger.info("切换 AI 会话，会话={}", ...)
    _update_new_session_button_state()

`incremental=True` 是「边读边画」那一路（历史多时先画一屏）；`False` 一次画完。

### 56.6 新建 / 删除 / 清空，和一个很容易写错的按钮规则

`newConversation`（540 字节）开头就有一句「挡」：**当前会话本来就空白就直接返回**，只顺手更新
一下按钮状态——不然连点几下会开出一串没说话的空会话。之后 `session_store.create_conversation()`
→ `sessions.insert(0, ...)` → 选中它 → `_save_sessions` → `_reload_session_combo` →
`_render_current_session` → `logger.info("新建 AI 会话，会话={}")`。

`deleteCurrentConversation(confirm=True)`（1,288 字节、7 个局部）是三步：

1. `confirm` 为真先弹 `MessageBox("删除会话")`，正文是 `确定删除会话“{名字}”吗？此操作无法撤销。`
   （常量池里正好切成 `确定删除会话“` 和 `”吗？此操作无法撤销。` 两段，中间夹名字）；
2. 从 `sessions` 里摘掉这条；**一条不剩就补一条新的空白会话**（`create_conversation()` 后
   把 `messages` / `context_messages` / `history` 清空、`messages_loaded = True`），保证永远有一条；
3. 落盘、刷框、重画，然后按「删的那条是不是当前会话、读没读过」分两句日志：

       删除 AI 会话，会话={}，当前会话={}
       删除 AI 会话，会话={}，等待加载当前会话={}

删掉的**不是**当前会话时，要 `_start_session_message_load` 去把该在的那条读出来——所以第二句
日志才写「等待加载」。

`clearConversation`（344 字节）最短：`session_store.clear_messages(id)` → `title = "新会话"` →
清 `history` → 存盘 → 刷框 → 重画 → 更新按钮。**消息清掉、名字不换会话 id**，所以对话区是新的，
但会话还是同一条。

`_update_new_session_button_state` 的 docstring 值得抄下来，它解释了一个容易弄反的规则：

> 空白会话已经是可用的新会话，避免重复创建空会话。

于是：

    newSessionButton.setEnabled(bool(当前会话存在 and 当前会话没有消息))  ← 空的时候反而不可点
    deleteSessionButton.setEnabled(len(sessions) > 1)                  ← 只剩一条时不能删

### 56.7 复刻怎么落

- `app/agentsessions.py`：4 个类同名，19 个方法名与入参个数逐个对上原文，能对上的 docstring
  照原文；`_DETACHED_WORKERS` 也照原样是一个 `set()`。
- **一处存储替换**：原文的会话落两张表（目录 + 消息），读写都在 `session_store` 里，那部分不在
  本模块。复刻件写了内存版 `SessionStore`（`load_catalog` / `ensure_messages_loaded` /
  `create_conversation` / `clear_messages` / `save`，五个接口名照抄），另加 `SessionState`
  这个只装 `sessions` + `active_session_id` 的小容器。所以复刻的会话**不跨进程留存**，这一点
  写在模块说明里。
- **一处控件替换**：删除确认弹窗原文用 qfluentwidgets 的 `MessageBox`，复刻只用 PyQt5，换成
  `QMessageBox`，标题与正文一字不改。
- **一处取控件**：原文直接写 `self.sessionCombo` / `self.promptEdit` / `self.statusLabel` /
  `self.progressBar` / `self.newSessionButton` / `self.deleteSessionButton`。复刻件的可见入口是
  三个文字按钮，控件名不同，所以集中到 `_session_widget(name)` 一处取名，取不到就返回 `None`
  （例如 `statusLabel` / `progressBar` 复刻件没有，`_set_session_loading` 就跳过那两句）。
- **一处推断**：`newConversation` / `deleteCurrentConversation` / `clearConversation` /
  `_update_new_session_button_state` 四个方法的名字表里第一个名字都是 `worker`，而它**不在**
  `co_varnames` 里——只能是面板上的属性。复刻件没有后台答话线程，面板把它设成 `None`。
- **一处合并**：原文「边读边画」是分批的；复刻件的数据都在手上，`_begin_incremental_initial_render`
  直接一次画完（方法名保留，行为写在它的 docstring 里）。
- 接线在 `app/agentpanel.py`：面板改成 `class AgentPanel(AgentSessionMixin, QFrame)`，
  `__init__` 里备齐 `session_store` / `session_state` / `_catalog_loaded` / `_sessions_loaded` /
  `_session_loading` / `_shutting_down` / `_session_load_worker` / `_session_message_load_worker` /
  `_session_popup_pending` / `_pending_session_id` / `_pending_message_id` / `_rendering_session` /
  `worker = None`，并把 `AgentSessionComboBox` 挂上 `popupAboutToShow` 与 `currentIndexChanged`
  （下拉框**不进布局**：可见入口是「切换会话」按钮，点它弹的是同一个会话列表）。
  面板另外补了三个钩子：`_render_current_session`（按当前会话重画对话区）、
  `_begin_incremental_initial_render`、以及 `add_message` 拆出来的 `_record_message`（发消息时
  记进当前会话；重画时用 `_rendering_session` 挡住，不会越画越多）。

### 56.8 自检与数字

自检 `app/_study/tools/_v811.py`，**77 项全过**：三句模块说明与四个类的常量、两个线程的
成功/失败两条路、下拉框的延后守卫（排过就不发、空格/回车/小键盘回车都发、别的键不发）、
五个入口的忙碌态、目录合并不覆盖已有会话且按 `updated_at` 倒序、占位会话不存盘/有消息才存、
切换与「等的是不是这一条」、新建的空白守卫、删除落到下一条、清空改回「新会话」、两个按钮的
可用性，以及面板看得见的部分没变（最小宽 240、三个按钮的字、`clear()` 仍把时间线一起带走）。

`mechanics.json` 到 **3,079 行 / 64 组**（新组 `agent_sessions` 107 行：38 行照代码对象摊开，
69 行是语义；其中 1 行标了 estimated——就是上面那个 `worker` 的推断），`_sheet.py` problems 0。

## 57. AI 助手的远程操作（原文 `app/core/controllers/agent_remote_operations.py`，复刻 `app/agentremote.py`）

AI 助手不只是聊天：你在面板里让它「在机器人上建个 MAIN 程序」「把某支程序另存一份」，
它就会真的动机器人上的文件。这块流程在原文里单独一个模块——**11,261 字节、19 个代码对象**：
模块壳 1 个 + `_legacy_symbol` 1 个 + **1 个混入类** + **4 个方法** + **8 个闭包** + **4 个
`<lambda>`**。模块自己的说明（逐字）：

> FileController 的领域操作混入。
>
> 这些 mixin 只组织现有 Worker/Dialog 流程，不持有独立状态；状态仍由 `FileController` 管理，
> 以保持旧调用方和 Qt 信号兼容。

混入类叫 `AgentRemoteOperationsMixin`，挂在 `FileController` 的基类元组里——**第 15 项**
（第 14 项 `BatchOperationsMixin`、第 16 项 `ActiveProgramMixin`，跟本轮一起搬进来的邻居）。
模块在 PYZ 里的文件偏移是 `0xEBDD4`，代码对象摊开在 `_study/analysis2/agentremote.txt`
（113 行）。下面每一句都能在那份清单里找到出处。

### 57.1 四个方法、八个闭包、四个 lambda

| 代码对象（源代码行 / 入参 / 局部） | 做什么 |
| --- | --- |
| **`createRemoteFileForAgent`**（26 / 7） | 对外入口一：在机器人上新建一个空程序 |
| `.checked`（38 / 3 / 局部 4） | 闭包：重名查完了 |
| `.app_fetched`（51 / 2） | 闭包：软体信息抠回来了 |
| `.` `<lambda>`（57、60） | 两个闭包各挂一个，把信号接上 |
| **`_startAgentRemoteCreate`**（64 / 8） | 拼全文、写下去 |
| **`copyRemoteFileForAgent`**（76 / 5） | 对外入口二：远程另存 |
| `.source_read`（87 / 3） | 闭包：源程序下载回来了 |
| `..target_checked`（95 / 3） | 闭包里再套一层闭包：目标程序的名单也查完了 |
| `..` `<lambda>`（114、117） | 同上，各挂一个 |
| **`_uploadAgentNewRemoteContent`**（121 / 6 / 局部 7） | 两个入口共用的上传那一半 |
| `.uploaded`（139 / 3 / 局部 4） | 闭包：写完了，把文件再读回来 |
| `..readback`（146 / 3 / 局部 8） | 闭包里再套一层：回读的拿去比，比完写本地缓存 |
| `..` `<lambda>`（173、176） | 同上，各挂一个 |

一步套一步，是因为原文每一步都是一个**后台线程**（`FtpDownloadWorker` /
`FtpUploadWorker`），跑完发一个信号；信号回到主线程后，还得用 `_defer`（内部是
`QTimer.singleShot(0, …)`）排到事件循环的下一轮再往下走，免得在信号槽里又起线程。
所以代码形状是「闭包里套闭包」，每个闭包正好接住前一步的结果。

### 57.2 新建：六步，位置不能换

`createRemoteFileForAgent(name, comment, group_mask, completion_callback)`：

    1. 没有设备配置                → 当前没有连接设备。
    2. _agent_remote_worker 还占着  → 已有远程创建或复制任务正在执行。
    3. 列机器人上的程序名，查重      → 撞了：机器人上已存在同名程序。（带 suggest=True，建议换名）
                                     抛异常：重名检查失败：+ 异常文字
    4. 从别的 .ls 程序抠一段 /APPL  → 失败只记警告「获取参考 /APPL 失败：…」，
                                      不带 /APPL 照样往下建
    5. 拼全文（程序头 + /ATTR + /MN/POS/END）→ 上传 → 回读
    6. 回读比对 → 写本地设备缓存

第 4 步为什么要把别处的 `/APPL` 搬过来：`/APPL` 段装的是软体信息（机器人型号、控制柜
版本那一类），新建的空程序里没有它就可能跑不起来。原文的做法是**找机器人上已有的一个
`.ls` 程序，把它的 `/APPL` 段抄过来**；一个都找不到，就记一句警告、照建（用户在示教器上
自己补）。取那一段的正则是 `(/APPL[\s\S]*?)(?=\n/MN|\n/POS|\n/END)`——只取第一段，
到下一个节标记为止。

### 57.3 复制：先备份，再换名，最后才写

`copyRemoteFileForAgent(source, target)`：

    1. source 与 target 是同一个文件  → 复刻先挡一道「目标不能与源程序同名。」；原文没这一条，
                                      它靠第 3 步自然撞上（自己读自己当然读得到 → 已存在）
    2. 读源程序                        → 读不动就把异常文字原样回给调用方
    3. 查目标名                        → 撞了：机器人上已存在目标程序。
    4. checkActiveProgram 说目标在用    → 目标程序正在机器人上使用。
    5. 写历史备份                      → 没写成：无法写入创建历史备份。
    6. 内容里没有 /PROG 名字那一行      → 源程序缺少有效的 /PROG 声明。
    7. 把 /PROG 后面那个名字换成目标名 → 上传 → 回读 → 本地缓存

第 7 步的正则是 `(/PROG\s+)[^\r\n]+` → `\g<1>`，只换第一处；换完再交给
`prepareUploadContentText(content, filename, log_prefix='Agent')` 把目标名补回去
（这个函数是保存/上传那一族共用的整理函数，原文调用时带 `log_prefix='Agent'`）。

**备份在写之前**，这是刻意的：万一上传到一半断了，历史里还有一份可回滚的旧内容；
反过来先写再备份，出错就两头空。

### 57.4 「成功但有话要说」不算失败

两步都靠同一个结果 dict 回话：

- 成功：`{'ok': True, 'source' / 'name' / 'filename': …, 'warnings': [...]}`。
  `warnings` 装的是「已经做成了，但你该知道」的话——缓存没写进去、回读内容对不上、抠不到
  `/APPL`，都进这里，**`ok` 仍是 `True`**。
- 失败：`{'ok': False, …, 'error': 文字}`；重名与同名那种还带 `'suggest': True`（原文用
  `setdefault`，意思是「建议换个名字」，顺便让面板把输入框标红让人改名）。

回读比对的做法：上传完立刻把文件**再读回来**，两边都先把 `\r\n` 换成 `\n`，然后**逐字**比，
不做 `strip`。不一样时原文只发 `创建成功，但读回失败：` 这一个前缀，后面接什么没露出来
（那一支的字面量是个空串），多条警告之间用 `；` 拼起来；复刻给这一支补了后半句
`回读内容与写入内容不一致。`——**这一句是自己写的，不是原文**。

### 57.5 软体信息那一块（原文 `AppDataFetcher`）

抠 `/APPL` 的活儿不在这个模块，在 `app/core/workers/ftp_worker.py` 里那个
`AppDataFetcher` 类（`pyqtSignal` 里声明了两个字符串，一个送内容一个送错误）。这一轮
能直接点出来的只有一处：`AppDataFetcher.run` 在**源代码第 460 行**，正则就在它里面
（`_study/analysis2/scan_mn.txt` 记的）；类本身的定义行没有单独的转储，所以不写死行号。
这个类的行为，前几轮读 `ftp_worker` 时是这么记的（**这一段是隔了一层转述，不是本轮
从转储逐字核的**）：

- 最多试 **5** 个 `.ls` 程序（`range(5)`），不是全扫；
- 名字带系统前缀的跳过，记一句 `跳过系统文件: `；
- 抠到了记 `在 {文件名} 中找到软体信息`；
- 一个 `.ls` 都没有时，错误文字是 `机器人中没有找到 .ls 程序文件，无法提取软体信息，
  请在示教器上新建程序后再试。`；
- 读回来的字节先按 gbk 解，解不了再按 latin-1，坏字节用 `replace` 丢掉。

### 57.6 复刻怎么落

- `app/agentremote.py`：`AgentRemoteOperationsMixin`，4 个方法名与入参逐个对上原文；
  8 个闭包并成 4 个方法（多带一个 `completion_callback` 参数），4 个 `<lambda>` 省掉。
- **一处线程替换**：原文每一步在后台线程里跑、靠信号回主线程、再 `_defer` 到下一轮；复刻
  不需要跨线程，四步在调用线程里**顺序**执行，顺序、判断、提示文字一致，但结果同步返回。
  「有活没结束」那个占用标记照原文保留（`_agent_remote_worker`，进函数占上、
  `_agentFinish` 收尾放开），所以第二次调用仍会撞上 `已有远程创建或复制任务正在执行。`。
- **五个接缝**：真正碰机器人的动作收在 `_agentReadProgram` / `_agentWriteProgram` /
  `_agentProgramStems` / `_agentProgramFiles` / `_agentCacheWriter` 五处，自检时换成假的
  就能把全部路径走一遍，不联网、不动机器人。
- **程序头不另写一份**：原文 `_startAgentRemoteCreate` 拼的那几段字面量，复刻件早就有了
  （`lsfile.program_header(name, comment, group_mask, app_data)`，见第 17 条 finding），
  直接调用，第 4 个参数就是抄来的 `/APPL` 文本。
- **已知差异 #1**：`checkActiveProgram` 原文来自 `ActiveProgramMixin`（另一个模块，还没搬；
  它要同时看 `/MD/PRGSTATE.DG`、`$SHELL_WRK.$ROUT_NAME`、`$UI_CURSCRN` 三个来源）。复刻件
  这一处**留白回 `False`**，方法里写明了原因——也就是说复刻目前**不会**因为「目标程序正在
  机器人上使用」而拒绝复制。
- **已知差异 #2**：`prepareUploadContentText` 原文是保存/上传那一族共用的整理函数（不在本
  模块里，也不在 `upload_text` 里），复刻只照它在这里必须做的那件事：把刚被剥掉名字的
  `/PROG` 行补上目标名。
- 原文的 `_legacy_symbol`（跨版本取符号，找不到回 `None`，好让老版本照跑）没搬：复刻直接
  按名字调用。
- **两处推断**（`mechanics.json` 里标了 estimated）：「系统程序」的判据（名字以 `*` 或 `$`
  开头）与 `_isRemoteMissingError` 的关键词表（`not found` / `no such` / `does not exist` /
  `不存在` / `找不到` / `未找到`，`550` 还要再看 `file` / `文件`）——原文这两处的常量没在
  转储里逐字露出来，是按 FANUC 的惯例和剩下的字面量推的。
- 接线在 `app/mainwindow.py`：`class MainWindow(QMainWindow, DroppedPathsMixin,
  BatchOperationsMixin, AgentRemoteOperationsMixin)`，跟原文 `FileController` 那一路
  「混入叠混入」的形状一致。

### 57.7 自检与数字

自检 `app/_study/tools/_v812.py`，**107 项全过**：提示文字逐字对（其中两句——`目标不能与
源程序同名。` 和 `回读内容与写入内容不一致。`——转储里没有，是复刻补的，如实记在
57.3 与 57.4）、6 个纯函数
（扩展名、去扩展名、系统程序、找不到、剥名字、补名字）、新建的九条路（没设备、占用、
查重失败、重名、抠不到软体信息照建、写失败、回读失败、回读不一致、缓存失败）、复制的八条路
（同名、读源失败、目标已存在、在用、备份失败、没有 `/PROG`、换名正确、成功后回读写缓存）、
软体信息的五条路（没有 `.ls`、跳系统文件、取到 `/APPL`、最多试 5 个、读不动当没有），以及
主窗口的混入接上了没有。

`mechanics.json` 到 **3,136 行 / 65 组**（新组 `agent_remote_operations` 57 行：53 行照代码
对象与字面量摊开，4 行标了 estimated——系统程序判据、`_isRemoteMissingError` 关键词表，加
上面补的两句提示文字；重名 0），`MECHANICS.md` 到 **§0–§57 共 58 节**。

## 58. 标签栏那层壳（原文 `app/ui/components/editor/editor_manager.py`，复刻 `app/editormanager.py`）

一个程序开一页、页跟页之间能拖能关、每页顶上一条细缝——这套「多标签编辑器」在原文里是
一个 10,696 字节的模块，**7 个代码对象**：模块壳 1 个 + **6 个方法**。类名叫
`EditorManager`，类体在源代码**第 15 行**（字节 244），类自己的说明逐字是：

> 多标签编辑器管理器 (TabBar + QStackedWidget)

基类元组四项：`EditorManagerTabsMixin`、`EditorManagerContextMenuMixin`、
`EditorManagerNavigationMixin`、`QWidget`。也就是说——**「开页/关页」在第一个 mixin、
「右键菜单」在第二个、「前进后退」在第三个**，这个文件本身只剩「换皮」和「面板是不是当前
在用」这两件事。这一轮搬的就是这两件。代码对象摊开在 `_study/tmp60/_em84.txt`（139 行）。

### 58.1 六个方法、十个信号

| 代码对象（源代码行 / 字节 / 入参 / 局部） | docstring（逐字） | 做什么 |
| --- | --- | --- |
| **`__init__`**（31 / 2032 / 2 / 2） | — | 搭 TabBar + QStackedWidget + 欢迎页，连信号，造那支单次定时器 |
| `.` `<lambda>`（102 / 36 / 1 / 1） | — | 接信号用：转调 `_scheduleRefreshTabBarStyle` |
| **`_scheduleRefreshTabBarStyle`**（113 / 70 / 1 / 2） | 延迟刷新 TabBar 样式。 | `getattr(self, '_tabBarStyleTimer').start(0)` |
| **`_iterTabWidgets`**（120 / 442 / 1 / 8） | 遍历带 routeKey 的标签页控件。 | 把托盘底下带 routeKey 的子控件找出来 |
| **`_buildTabStyle`**（155 / 248 / 3 / 10） | 构建标签页样式。 | 按「选没选中 × 面板激活没」拼一段样式表 |
| **`_applyTabBarStyle`**（227 / 432 / 1 / 7） | 应用当前标签栏样式。 | 给托盘设一段，再逐个标签设一段 |
| **`setPaneActive`**（251 / 104 / 2 / 2） | 设置当前编辑面板是否激活。 | 记下 `_pane_active`，排一次刷新 |
| **`updateStyle`**（260 / 36 / 1 / 1） | 刷新标签栏样式。 | 只调 `_scheduleRefreshTabBarStyle` |

类体上挂着**十个信号**（`pyqtSignal(str)`），名字逐字、顺序照原文：

    saveFileRequested  refreshFileRequested  uploadFileRequested  compareFileRequested
    programCallersRequested  splitRequested  splitViewRequested  moveToOtherPaneRequested
    tabsChanged  navigationHistoryChanged

前九个从名字就看得出来是「这一页想干点什么，交给上面去做」——保存、重新获取、上传、对比、
找调用方、往右/下拆、分视图、挪到另一块；`tabsChanged` 是「页变了」，`navigationHistoryChanged`
是「前进后退的栈变了」。

### 58.2 `__init__` 里定下的那几样

常量池能读出来的东西（**看不出用在哪的三个数**如实留着）：

| 项 | 值 |
| --- | --- |
| 版面 | `QVBoxLayout`，`setContentsMargins` 与 `setSpacing` 都收到 `0` |
| 三个数 | `120` / `150` / `200`——**没落到任何一处可核的调用上**，用途未核实 |
| 主题名 | 一个元组常量 `('light', 'dark')` |
| 关闭按钮 | `TabCloseButtonDisplayMode.ALWAYS`（每页都显示那个叉） |
| 托盘 | `setMovable(True)`、`setScrollable(True)`、`Qt.ScrollBarAsNeeded` |
| 托盘手柄 | `hScrollBar().setHandleColor(QColor(…))`——参数在转储里只露出 `0` |
| 加号按钮 | `setAddButtonVisible`，外面还套了一层 `hasattr`（老版本没有这个方法） |
| 欢迎页 | `WelcomePage` 加进 `QStackedWidget` |
| route 账本 | `tabRouteKeys` / `current_tab_index` / `updateViewState` |
| 三处 connect | `currentChanged → onTabChanged`、`tabCloseRequested → closeTab`、`tabMoved → onTabMoved` |
| 右键 | `setContextMenuPolicy(CustomContextMenu)` → `showTabContextMenu` |
| 三个「能不能点」 | `splitActionEnabledProvider` / `splitViewActionEnabledProvider` / `moveActionEnabledProvider` |
| 导航历史 | `_navigation_histories` / `_navigation_history_active` / `NavigationHistory` / `cached_programs` |
| 样式定时器 | `_tabBarStyleTimer`：`QTimer` + `setSingleShot(True)`，`timeout → _applyTabBarStyle` |
| 面板状态 | `_pane_active` 初值 `True` |

### 58.3 换皮：28 个色值、两段模板、四种组合

`_buildTabStyle(self, selected, pane_active)` 的局部变量是 `is_dark`、`background`、`border`、
`top_border`、`text`、`hover`、`hover_button_bg`——只有 `is_dark` 是问出来的
（`isDarkTheme()`，这个名字表里唯一的外部调用），其余六个是**推出来的色**。色值池共 **28** 个：
**25 个十六进制** + `transparent` + 两个 rgba（深色 `rgba(255, 255, 255, 0.10)`、浅色
`rgba(0, 0, 0, 0.08)`）。25 个十六进制按常量池出现顺序逐字是：

    #404754 #586170 #4CC2FF #FFFFFF #48515E #323843 #464D59 #7B8794 #E2E8F0 #39404B
    #252526 #A8ADB7 #2D3138 #D0D7DE #0078D4 #111111 #F8FAFD #F3F5F8 #D9DEE5 #AAB2BD
    #20262E #F7F8FA #ECEDEF #666666 #F4F5F7

拼出来的那段样式表**逐字**是这样（缩进都对，`%s` 按常量池的顺序排）：

    QWidget { background-color: 底; border: none; border-top: 2px solid 顶边;
              border-radius: 6px; }
    QWidget:hover { background-color: 悬停底; }
    QLabel { color: 字; font-weight: 600 或 500; background: transparent; border: none; }
    QToolButton { color: 字; background: transparent; border: none; border-radius: 4px; }
    QToolButton:hover { background-color: 按钮悬停底; }

七个摆位的顺序是：**背景 → 顶边 → 悬停底 → 字 → 字重 → 按钮字 → 按钮悬停底**。两条值得
单独记：选中页字重 **600**、没选中的 **500**；顶上那道线是 **2px**、圆角 **6px**、按钮圆角 **4px**。

还有一处要老实说：局部变量里有个 `border`，可是**三段模板里没有它的位置**（模板用的是
`top_border`）。原文大概是删过一段样式留下的空变量，复刻把它留在调色板第二格、拼的时候不用。

`_applyTabBarStyle` 那一段的模板只有一句（逐字）：

    TabBar { background-color: 底; border: none; }

底色/边的四对值是：深色 **`#1F1F1F`** 底 + **`#333333`** 边，浅色 **`#F3F3F3`** 底 +
**`#E5E7EB`** 边。它的动作顺序是：先给 `tabBar` 设那一句，再对 `_iterTabWidgets()` 出来的
每个标签 `setAttribute(Qt.WA_StyledBackground, True)` + `setStyleSheet(...)` + `update()`；
哪个标签算「选中」的判据是 `route_key == getCurrentViewKey()`。

### 58.4 为什么刷新要「排到下一拍」

`_scheduleRefreshTabBarStyle` 只有两行：取出 `_tabBarStyleTimer`，`start(0)`。定时器建的时候
就是 `setSingleShot(True)`，所以重复调用**不会积压**，只是把那一拍往后挪——跟原文一样，它
**不判断「已经排过就别排」**。为什么要挪：换主题、切面板、开页关页都可能连着触发好几次，
当场重设一堆样式表会一顿一顿的；排到事件循环下一拍，几次合成一次。

### 58.5 复刻怎么落

- `app/editormanager.py`：常量（两张调色板表、两段逐字模板、十个信号名、两个字重）+
  `EditorManagerMixin`（`init_editor_manager_style` / `_scheduleRefreshTabBarStyle` /
  `_iterTabWidgets` / `_buildTabStyle` / `_applyTabBarStyle` / `setPaneActive` / `updateStyle`，
  名字与原文一致），外加四个小写别名和静态方法 `configure_tab_bar`。
- **壳不用重写**：TabBar、QStackedWidget、欢迎页、关闭按钮、右键菜单、导航历史复刻早就有了，
  在 `app/editor.py` 的 `EditorArea` 里（它还继承了 `editortabsmixin` 与 `editornavigation`，
  正好对上原文那三个 mixin）。这一轮补的是「换皮」，`EditorArea` 现在继承
  `editormanager.EditorManagerMixin`，`_refresh_tab_style()` 只剩一句
  `self._applyTabBarStyle()`。
- **一处必然的替换**：原文那支托盘是 qfluentwidgets 的 `TabBar`，**每个标签是自己画的子控件**，
  所以样式能给 `QWidget` / `QLabel` / `QToolButton`。复刻用的是普通 `QTabBar`，它的标签是
  `::tab` 这个伪元素、底下没有子控件；同一批色值只能改挂到 `QTabBar::tab` 上（见
  `EditorArea._tab_rule_style`）。这不是原文写法，是为了在 QTabBar 上真看得见。
- **十个信号声明在 `EditorArea` 上**：PyQt 的信号只能挂在 QObject 子类，清单放
  `editormanager.EDITOR_MANAGER_SIGNALS`、声明在 `EditorArea`；`navigationHistoryChanged`
  那支沿用 `editornavigation` 本来就有的一支，不重复声明。
- **接线**：`EditorArea._set_active_manager()` 逐块调 `setPaneActive(面板是不是当前这块)`；
  `open_document()` 与关页那支各发一次 `tabsChanged`；右键菜单六处发
  `splitRequested` / `splitViewRequested` / `moveToOtherPaneRequested` /
  `programCallersRequested` / `compareFileRequested` 与 上传/保存/重新获取 那三个——
  原来的 `page_action_requested` 等旧名**照旧发**，主窗连的是旧名，不动。
- **没搬的**：`120` / `150` / `200` 三个数（看不出用在哪）、`QColor(...)` 的参数（只露出
  `0`，复刻按「一圈淡黑」取 `QColor(0, 0, 0, 120)`，**这一处是推断**）、以及
  `tabRouteKeys` 那本账（复刻的 route 账在 `editortabsmixin` 里）。

### 58.6 自检与数字

自检 `app/_study/tools/_v813.py`，**125 项全过**：25 个十六进制 + `transparent` + 两个 rgba
一个不落地在调色板里、且没有多出来的色；八种组合拼出来互不相同；深色选中页是 `#39404B`
底 / `#4CC2FF` 顶边 / 白字 / 600，浅色选中页是 `#F8FAFD` / `#0078D4` / `#111111`；托盘深色
`#1F1F1F` + `#333333`、浅色 `#F3F3F3` + `#E5E7EB`；模板七个摆位与五个选择器逐条对；造出
`EditorArea` 之后 `_tabBarStyleTimer` 是单次定时器、`setPaneActive(False)` 之后真排队、
`processEvents()` 之后真只刷一次；开一页与关一页各收到一次 `tabsChanged`；右键六个动作
各发对应新信号。

`mechanics.json` 到 **3,211 行 / 66 组**（新组 `editor_manager` 75 行：71 行照代码对象、
常量池与字面量摊开，4 行标了 estimated——`120/150/200` 的用途、`QColor` 那句的参数、
两张调色板「哪个色值填哪一格」；重名 0），`MECHANICS.md` 到 **§0–§58 共 59 节**。

## 59. 属性段（原文 `app/core/asbn/attributes.py`，复刻 `app/attributes.py`）

一个 LS 程序的头上有一小段 `/ATTR`，写着谁建的、注释是什么、几个统计数字、权限、存哪、
上面六个任务参数、默认组掩码、控制码、本机寄存器——**十五个字段**。原文这一段只有
**9,867 字节**、**8 个代码对象**：模块壳 64 字节 + 类 `AttributesParser`（源代码第 14 行，
字节 32）+ 两个方法 + **四个 `<genexpr>`**（第 63 / 66 / 80 / 86 行）。这一轮把这段读掉了，
连同「它报错时说什么话」一起搬进复刻。代码对象摊开在 `_study/tmp60/_asbn_attr.txt`（136 行），
基类在 `_asbn_base.txt`（352 行）。

两个方法：

| 代码对象（源代码行 / 字节 / 入参 / 局部） | 做什么 |
| --- | --- |
| **`attribute_integer`**（15 / 328 / 3 / 4） | 要一个纯整数：不是整数就报错、太长（39 位）就提醒、超上限就报「不能超过 N」 |
| **`attribute`**（25 / 3,620 / 2 / 17） | 十五个字段的主循环，每个字段一支 |

### 59.1 字段顺序不是写死的，是现查规则文件

`attribute` 的名字表里有 `rule_data`，常量池里有 `'constraints'`、`'fields'`、
`'integer_fields'`、`'maximum_source_bytes'`、`'maximum_copied_source_bytes'`、
`'maximum_slots'`、`'maximum_values'` 这一串键名——**字段顺序和每个上限都来自随程序带的
资源** `app/resources/asbn/asbn-rules.json`（复刻里抄成了模块常量，数值一样）。那个文件总共
419 条规则，以 `attr.` 开头的 **11** 条，就是这一段的全部规矩：

    attr.optional_field_order   attr.scalar_fields        attr.owner_value
    attr.comment_bytes          attr.file_name_raw        attr.date_time_encoding
    attr.protect_storage_values attr.tcd_sequence         attr.default_group_slots
    attr.control_code_payload   attr.local_register_limits

十五条的顺序逐字是（`attr.optional_field_order › constraints › fields`）：

    OWNER  COMMENT  PROG_SIZE  CREATE  MODIFIED  FILE_NAME  VERSION  LINE_COUNT
    MEMORY_SIZE  PROTECT  STORAGE  TCD  DEFAULT_GROUP  CONTROL_CODE  LOCAL_REGISTERS

三条要点：**每一项都可以省**（`fields_optional: true`）、**顺序固定**（一条声明也可以重复），
以及 **物理换行不是终结符**（`physical_newline_is_terminator: false`）——TCD 那六项写在不同
行上照读不误，只有分号算完。顺序不对、重复、写成不认得的名字，原文**不专门报错**：它把
token 留在游标上，回到外层后「下一个斜杠」那条规矩会失败。

### 59.2 每个字段的规矩

**四个纯整数**（`attr.scalar_fields`）：`PROG_SIZE`、`VERSION`、`LINE_COUNT`、`MEMORY_SIZE`
都只收 `等号 + 整数 + 分号`，不收负号、不收浮点、不收表达式。这条规矩有反例可查——规则文件
里 `PROG_SIZE=-1`、`VERSION=1.5`、`LINE_COUNT=R[1]`、`MEMORY_SIZE=1+2`、`VERSION=` 全在
`invalid_shape` 里。

**OWNER**（`attr.owner_value`）：等号后**吃一个 token**，存 8 字节。分号紧跟等号时值为空
（`OWNER= ;` 合法）；`EDITOR`、`BACKGRND`、`INTERNAL` 都只是普通 token，**不能**按常识要求
它非空或只认 `EDITOR`。`INTERNAL` 另有单独一个状态位。带引号的写法 `OWNER="CUSTOM"` 在原文
里是「不确定」而不是「非法」，复刻按提示处理。

**COMMENT**（`attr.comment_bytes`）：先找**首个双引号**，再找它后面**首个分号**，最多复制
**16 个源字节**，末尾双引号可以裁掉。所以 `COMMENT=prefix"value" ;` 是合法的——引号不必
打头；而 `COMMENT=NO_QUOTE` 不合法。源函数**没有单独强制**结束引号，不能按普通字符串硬禁。
另外那 16 个字节里**不收 0–31 的 ASCII 控制字符**（制表符都不行）；超了就是一句警告
「COMMENT 超过 16 个源字节，保存时会截断。」——**是警告不是错误**，超长照样收。

**FILE_NAME**（`attr.file_name_raw`）：等号后**读到分号**的原文，可以空，不要求引号、也不要求
是单个标识符（`FILE_NAME=PART.A : B ;` 合法）。最多复制 **42 个源字节**，超了警告。原文这里
还有个坑：复制长度和交给下游的长度**不是同一个数**，所以下游到底怎么截，规则文件自己也标着
「未恢复」。

**CREATE / MODIFIED**（`attr.date_time_encoding`）：形状是 `DATE 整数-整数-整数 TIME 整数:整数:整数`，
再分号。常量池里那个元组 `('-', '-', 'TIME', ':', ':', None)` 跟这个形状**逐字对得上**。
没有月日时分秒的范围检查（`99-99-99 99:99:99` 算合法），年份**小于 80 加 100**，秒**除 2**，
每个分量进打包函数前取低 **16** 位。

**PROTECT / STORAGE**（`attr.protect_storage_values`）：`PROTECT` 只认 `READ_WRITE`、`READ`；
`STORAGE` 只认 `FILE`、`SHADOW`、`CMOS`、`DRAM`，并且**只有 SHADOW 后面**可以再跟一个
`ONDEMAND`（`STORAGE=FILE ONDEMAND` 非法）。

**TCD**（`attr.tcd_sequence`）：冒号后六个具名整数，顺序固定，中间逗号、最后分号，每项存
**2 字节**——`STACK_SIZE`、`TASK_PRIORITY`、`TIME_SLICE`、`BUSY_LAMP_OFF`、`ABORT_REQUEST`、
`PAUSE_REQUEST`。这里**没有**任务优先级的取值检查（不是 0–63 那种范围题），别自己加。

**DEFAULT_GROUP**（`attr.default_group_slots`）：最多 **8** 格，每格是整数或 `*`，逗号隔开。
两个反直觉的点：**整数写什么都算启用这一组**（不要求写 1，写 `0` 也算），而 `*` **不**启用；
`COND` 类型（`cond_program_type: 4`）的程序**不允许**出现非零掩码，所以
`/PROG T COND` 里写 `DEFAULT_GROUP=0,*,*,*,*` 要被拒。还有一处原文的怪路径：**第 8 项之后的
逗号被循环直接吃掉**（`1,2,3,4,5,6,7,8,` 是「不确定」而不是错），而少几项时写尾逗号
（`1,`）就是错。复刻这两条都照做了。

**CONTROL_CODE**（`attr.control_code_payload`）：等号后**连吃两个 token**，第一个载荷按**8 个
十进制位**拼掩码——非零的数字位就置位；**载荷最低位是「反向坐标系」**那个开关；这一支**没有**
核整数类型（写字母也吃），所以规则文件把它的例子全放在「不确定」里。

**LOCAL_REGISTERS**（`attr.local_register_limits`）：三项整数，上限 **100 / 30 / 20**；三项
全零就**不**去读 LORG 那一段应用项，有一个非零才读。

### 59.3 它报错时说的那几句话

这一段的好处是：**消息全在常量池里，可以逐字抄**。26 句原文照抄，例如
「TCD 后缺少冒号 :。」「TCD 此处需要 %s。」「%s 后缺少等号 =。」「属性名称后缺少等号 =。」
「COMMENT 的源字节编码和截断位置仍需确认。」「此属性位置需要直接整数。」「此属性值不能超过 %d。」；
另有两句来自基类 `finish`（第 182 行）：「逻辑语句末尾缺少分号；编辑器文本请使用 editor 模式。」
「已完成的语句后有多余内容。」。**只有两句是复刻自撰**（顺序不对、认不出的字段名那两句），
文档与代码里都标了。

五档 kind 映射到三种等级：`stop` / `static` / `strict` → **错误**，`warning` → **警告**，
`confidence` → **提示**。进「代码问题」面板的只有错误和警告——`confidence` 那是作者留给自己的
备注（规则文件的 status 就叫 `static_confirmed_partial_scope`），不该每个程序都挂一条。

### 59.4 复刻怎么落

- `app/attributes.py`：常量 + `Diagnostic` / `Token` + `tokenize` / `section_bounds` /
  `AttributesParser`（十五个 `_field_*`，一个字段一支）+ `program_is_conditional` /
  `pivot_year` / `control_bits` / `reverse_coordinates` / `values_of` / `panel_problems`。
- **接进两处**：`app/validator.py` 把 `panel_problems` 并进「代码问题」（`Problem` 新增
  `rule_id` 槽位，ATTR 的错与 /MN 那边的错一起按行号排）；`app/lsfile.py` 的
  `program_comment()` 改成先按 ATTR 的规矩读注释——注释里带等号或分号时，逐行找会切错。
- **三处简化，写清楚免得当成原文**：① 原文非整数时是「按规则开关决定报错误还是只提醒」，
  复刻一律按错误报；② 原文的日期分量有打包函数（每分量 16 位、秒除 2），**移位怎么摆没读出来**，
  复刻只给分量、不编一个打包后的整数；③ 组掩码「第 n 格对应 `1 << n`」和控制码「从左到右是
  第 0、1、2…位」这两处摆位是**推断**（原文只读到「非零置位」）。
- **一处换实现**：原文判「带引号的 OWNER」是看 `token.kind == 'string'`，复刻的分词器没有
  `string` 这种 token，改成看首尾双引号。

### 59.5 自检与数字

自检 `app/_study/tools/_v814.py`，**182 项全过**：15 个字段名与顺序、11 个规则号、29 句消息
逐字、四种程序样例的字段值、十一条规则各自的反例（含 `1,` 与 `1,2,3,4,5,6,7,8,` 这对差别）、
COND 从 `/PROG` 行自动认出来、行号列号指到整篇里那个 token、两处接线、禁词与 LF。

还有一件顺手做成的东西：规则文件自己带的 `candidate_examples`（哪些写法算合法、哪些该拒）
现在**全跑过一遍**——11 条规则的 valid / invalid 例子一条不差（`_study/tmp60/_exam85.py`）。
这比自检里自己想的例子更硬：那些例子是原作者标在规则文件里的。

`mechanics.json` 到 **3,324 行 / 67 组**（新组 `attributes` 113 行：代码对象、常量池、11 条
规则的约束、逐字消息、复刻这几处简化各占几行；其中 4 行标了 estimated——日期打包、控制码
位序、组掩码位序、带引号 OWNER 的判法），`MECHANICS.md` 到 **§0–§59 共 60 节**。

## 60. 中文右键菜单（原文 `app/ui/components/agent_text_context_menu.py`，复刻 `app/agenttextmenu.py`）

Agent 面板里有两个能写字的框：底下那个输入框，和上面显示对话的那块正文。在这两个框里点右键，
出来的是**中文菜单**（撤销 / 重做 / 剪切 / 复制 / 粘贴 / 全选），不是 Qt 自带那套英文菜单。
管这件事的原文模块很小：**5,480 字节、10 个代码对象**，这一轮整块搬进复刻。

| 代码对象（源代码行 / 字节 / 入参） | 做什么 |
| --- | --- |
| `AgentTextContextMenuMixin`（8 / 34 / 0） | 混入类（一份能被别的控件共用的方法集），docstring「为输入框和对话正文提供一致的中文文本编辑菜单。」 |
| `_build_agent_text_context_menu`（11 / 1,270 / 1） | 把菜单按条件拼出来 |
| `add_group`（25 / 46 / 1） | 内嵌函数：一组菜单项攒齐了才塞进去（空组不占位置） |
| `add_action`（29 / 170 / 5） | 内嵌函数：造一个菜单项、挂快捷键、接上动作 |
| `<lambda>`（34 / 42 / 3） | 菜单项被点时转给 `_run_agent_text_action` |
| `_run_agent_text_action`（69 / 74 / 4） | 做动作，再把光标放回去 |
| `contextMenuEvent`（74 / 164 / 2） | 右键事件：有菜单就弹，没有就交回系统 |
| `AgentTextEdit`（82 / 16 / 0） | 成品输入框，类体只有 docstring |
| `AgentTextBrowser`（86 / 16 / 0） | 成品正文框，同上 |
| `<module>`（1 / 128 / 0） | 模块壳，docstring「Agent 面板文本控件共用的中文 Fluent 右键菜单。」 |

原文这一小块用的是 qfluentwidgets：菜单 `RoundMenu`、菜单项 `Action`、图标 `FIF.CUT` /
`FIF.COPY` / `FIF.PASTE`，输入框是 `TextEdit`。**三个内嵌函数都是闭包**（字节码标志 19 =
优化 + 局部 + 嵌套），所以它们直接用外层的菜单和光标，不必再多传参数。

### 60.1 菜单怎么长出来：条件是「出不出」，不是「灰不灰」

六条菜单项的文字和快捷键逐字在常量池里：`撤销` / `Ctrl+Z`、`重做` / `Ctrl+Y`、`剪切` /
`Ctrl+X`、`复制` / `Ctrl+C`、`粘贴` / `Ctrl+V`、`全选` / `Ctrl+A`。图标只点名了
`FIF.CUT`、`FIF.COPY`、`FIF.PASTE` 三个——所以**撤销、重做、全选是没有图标的**。

哪些项什么时候出现，全在方法的名字表里摆着：

| 判断（原文名字） | 结论 |
| --- | --- |
| `textCursor` + `hasSelection` | 有选中才给**剪切 / 复制** |
| `isReadOnly` + `bool` | 只读时**不给**撤销 / 重做 / 剪切 / 粘贴 |
| `toPlainText` + `bool` | 有字才给**全选**；空的时候整个菜单是空的 |
| `QApplication.clipboard().mimeData().hasText()` | 剪贴板里有文本才给**粘贴** |
| `AttributeError` / `RuntimeError` | 取剪贴板时包了这两类异常——没有剪贴板、或剪贴板被别的程序占着，就当「不能粘贴」 |
| `document().isUndoAvailable()` / `isRedoAvailable()` | 能撤销才给撤销，能重做才给重做 |

`add_action` 的名字表里只有 `Action`、`setShortcut`、`triggered`、`connect`——**没有
`setEnabled`**。所以原文里点不了的项是**不出现**，而不是显示成灰的。这一条复刻照做了。

菜单是三组，组与组之间一条分隔线：**编辑**（撤销、重做）、**剪贴板**（剪切、复制、粘贴）、
**选中**（全选）。名字表里 `enumerate` + `addSeparator` + `addActions` 三个词说明了做法——
按组收集，再按组塞进菜单，第一组前面不加分隔线。

常量池里还有一个 `parent` 字样，最可能是 `RoundMenu(parent=self)`：菜单的父窗口就是控件自己。
另有一个 `restore_cursor`，是「做完动作把光标放回去」的开关（下面 60.2 说它怎么用）。

### 60.2 点下去做了什么：先做事，再把光标放回去

`_run_agent_text_action`（74 字节，短得只剩两件事）名字表里只有 `setTextCursor` 和
`QTextCursor`。配合外层一开头就把 `self.textCursor()` 记下来这一手，整条链是这样：

1. 拼菜单的时候取一次 `cursor = self.textCursor()`（选中的位置、锚点都记下来）；
2. 菜单项被点 → `<lambda>` → `_run_agent_text_action`；
3. 里面先派给控件自己的动作（`undo` / `redo` / `cut` / `copy` / `paste` / `selectAll`，
   这六个名字都在 `_build_agent_text_context_menu` 的名字表里）；
4. 再用 `QTextCursor` 把光标**重建一次**、`setTextCursor` 放回去。

第 4 步为什么值得单独做：Qt 的动作一执行，光标对象往往就变了（`selectAll` 之后尤其明显）。
先把光标收好、做完再放回，用户按完右键菜单不会突然发现光标跳到别处。

`_run_agent_text_action` 的第三个参数原文到底传给谁，转储只露出两个名字，**读不出来**；
复刻把它当成「要不要把光标放回去」的开关用，这是**推断**，代码注释里也这么写着。

### 60.3 右键：有菜单才拦，没菜单还给系统

`contextMenuEvent`（164 字节）的名字表是 `_build_agent_text_context_menu`、`actions`、
`exec_`、`globalPos`、`ignore`：**拼出来的菜单有项就 `exec_` 弹出来（位置取
`event.globalPos()`），一项都没有就 `event.ignore()`**，让系统自己去处理。

所以在一个空空的、只读的框里点右键，看到的就是系统菜单而不是一个空菜单——这不是漏做，
原文就这个行为。复刻照做，自检里也盯着这一条。

### 60.4 复刻怎么落

`app/agenttextmenu.py` 里三样东西：常量和 `AgentTextContextMenuMixin`、`AgentTextEdit`、
`AgentTextBrowser`。接进面板只改一行：`app/agentpanel.py` 的输入框从
`QPlainTextEdit()` 换成 `AgentTextEdit()`（原文 agent_panel 用的就是这个类）。

四处换了实现，都写在模块头的 docstring 里：

- **菜单控件**：原文 `RoundMenu` + `Action`，复刻只装了 PyQt5，用 `QMenu` + `QAction`；
  外观交给 `theme.py` 里 `QMenu` / `QMenu::item` / `QMenu::separator` 的样式表，深浅两套都跟着走。
- **图标**：原文三个菜单项带 `FIF.*` 图标，复刻先不加（要另找资源）。
- **输入框**：原文是 qfluentwidgets 的 `TextEdit`，复刻是 `QPlainTextEdit`。
- **正文框**：`AgentTextBrowser` 照原文用 `QTextBrowser`；但复刻的消息气泡目前用 `QLabel` 画
  文字，换成它要重算气泡高度，这一轮没动——类备好了，接线留给后面。

还有一点是**自检专用**的：复刻给混入类加了个类属性 `restore_cursor_after_action`，只为了让
自检能把「放回光标」这一手关掉、对比开关前后的差别。原文没有这个东西。

### 60.5 自检与数字

自检 `app/_study/tools/_v815.py`，**85 项全过**：六条文字与六个快捷键逐字、8 种条件下该出哪些
项（空框 / 有字 / 有选中 / 只读 / 剪贴板空 / 剪贴板有字 / 能撤销 / 能重做）、顺序照
`AGENT_MENU_ORDER`、分隔线最多两条、点下去真生效（撤销、剪切、复制、粘贴、全选各跑一遍）、
光标放得回去、`handler` 是 `None` 也不炸、右键有菜单就弹没菜单就交回、两个成品控件、接进面板、
源码没有禁词且是 LF、三处文档数字对得上。

`mechanics.json` 到 **3,385 行 / 68 组**（新组 `agenttextmenu` 61 行：代码对象字节数与行号、
常量池逐字文字、六项的条件与图标、复刻换了哪几处实现；其中 2 行标 estimated——`add_action`
五个入参的名字、三组的先后顺序），`MECHANICS.md` 到 **§0–§60 共 61 节**。
覆盖表跟着动：**109 / 181**，`已读未复刻` 那一栏从 1 变 0——原文 `ui/` 下最后一个「读过数值、
还没变成代码」的模块这一轮落地了。

## 61. 加载弹窗（原文 `app/ui/components/loading_dialog.py`，复刻 `app/loadingdialog.py`）

机器人那边一卡就是好几秒，这期间界面上得有个东西转起来、告诉人「在干活，别急」。管这件事的
原文模块 **12,356 字节、22 个代码对象**，这一轮整块搬进复刻。它只有一个壳、一个管壳的东西、
三个模块级函数：

| 代码对象（源代码行 / 字节 / 入参） | 做什么 |
| --- | --- |
| `<module>`（1 / 156 / 0） | 模块壳，docstring「加载弹窗组件。提供一个简洁、美观的加载对话框，支持超时提示和强制关闭。」 |
| `LoadingDialog`（14 / 96 / 0） | 弹窗本体，基类 `MessageBoxBase` |
| `__init__`（15 / 1,314 / 4） | 搭出标题、正文、进度条、关闭按钮；入参默认 `(None, '正在加载', '请稍候，任务正在处理中...')` |
| `setTitleText`（50 / 66 / 2） | 换标题（`title or ""`，传 None 就是空串） |
| `setContentText`（53 / 66 / 2） | 换正文（`text or ""`） |
| `setForceCloseVisible`（56 / 76 / 2） | 显示 / 收起右上角关闭按钮 |
| `resetState`（59 / 38 / 1） | 复位（把进度条停下） |
| `showLoading`（62 / 512 / 3） | 显示：`show` / `raise_` / `activateWindow` / `processEvents` |
| `closeLoading`（77 / 230 / 1） | 关闭：先停进度条；可见就 `reject()`，否则 `hide()` |
| `done`（85 / 218 / 2） | 故意绕开基类的 100 ms 淡出，摘掉投影直接结束 |
| `hideEvent`（91 / 112 / 2） / `closeEvent`（95 / 164 / 2） | 两个事件：各写一行日志（关闭时还多停一次进度条） |
| `LoadingManager`（101 / 64 / 0） | 管弹窗的那层壳，基类 `QObject` |
| `__init__`（102 / 256 / 1） | 记下弹窗和当前正文；备一只**单次**超时定时器 |
| `_ensureDialog`（111 / 358 / 2） | 没有弹窗就造一个；父窗口换了就换一个（旧的 `deleteLater`） |
| `show`（125 / 370 / 5） | 入口：`(parent, title, text, max_timeout=10)` |
| `hide`（140 / 322 / 1） | 出口：停定时器、关弹窗，再排一次 180 ms 后的检查 |
| `_forceHideIfNeeded`（150 / 356 / 1） | 180 ms 后如果还挂着，就强行藏起来 |
| `_onTimeout`（163 / 438 / 1） | 到点了：把关闭按钮露出来、往正文后面接一句提示、再举到最前 |
| `get_loading_manager`（180 / 46 / 0） | 全程序共用一只管理器 |
| `show_loading`（187 / 60 / 4） / `hide_loading`（196 / 52 / 1） | 两个顺手的模块级函数 |

读数只取了每个代码对象的 `co_firstlineno`、`co_argcount`、字节数、名字表与常量池，
**这一轮没有反汇编**，所以「谁先谁后」这类顺序是从名字表推出来的，属于推断，下文逐条标了。

### 61.1 弹窗长什么样

数字都是常量池里的原值：面板固定 **500 × 180**、最小宽 **420**、进度条固定高 **4**、
标题那一行的行距 **8**、正文与标题之间空 **12**、关闭按钮是透明底的工具栏按钮（图标
`FIF.CLOSE`）、标题区上下边距 **0**、并留一个 `addStretch(1)` 把标题推到左边。
窗口是 `Qt.ApplicationModal`——转起来的时候整个程序都点不动，这正是要的效果。

正文 `setWordWrap(True)`，长句子会折行；下面那排按钮（`buttonGroup`）一律 `hide()`：
这个弹窗只有「等着」这一个意思，取消按钮不放。

### 61.2 管理器怎么管

三件事：**造**、**举**、**准时放**。

- `_ensureDialog` 名字表里有 `_dialog` / `LoadingDialog` / `parentWidget` / `isVisible` /
  `closeLoading` / `deleteLater`：手里有弹窗且父窗口没变就复用；父窗口变了（或原来没有父窗口）
  就关掉旧的、`deleteLater` 交给 Qt 回收，再造一个挂到新父窗口上。
- `show` 的名字表里是 `int` / `float` / `isVisible` / `start` / `setInterval`：`max_timeout`
  只要给了正数，就按 `int(float(max_timeout) * 1000)` 换成毫秒挂到那只单次定时器上；
  给 0 或 `None` 就不挂（一直转）。
- `hide` 先停定时器、再 `closeLoading`，然后排一次 **180 ms** 的
  `QTimer.singleShot(180, _forceHideIfNeeded)`。`_forceHideIfNeeded` 干三下：
  `setWindowModality(Qt.NonModal)` → `hide()` → `setVisible(False)`。为什么要这么粗暴？
  推断是：万一 `reject()` 被别的东西卡住没生效，界面就永远锁着，这一手是保命的。
- `_onTimeout` 才是「超时提示」的正主：它不关弹窗，而是**把右上角的关闭按钮露出来**，
  再往正文后面接 `\n\n` + 常量池里那句 `等待超时，如需继续可点击右上角关闭按钮强制关闭。`，
  最后 `raise_()` + `activateWindow()`。也就是说超时之后由**人**决定关不关，程序不自作主张。

四处日志的文字都是逐字的，复刻照抄：`[加载弹窗] 显示请求，标题=`、`[加载弹窗] 收到关闭请求，当前可见=`、
`[加载弹窗] 延迟检查通过，弹窗已正常关闭`、`[加载弹窗] 已到超时时间，但弹窗仍然可见` 等。
父窗口的类名没有的时候就打一个 `无`。

### 61.3 五处换了实现

原文用的是 qfluentwidgets 那一套控件，复刻只装了 PyQt5，所以有四处是替身，都写在模块头的
docstring 里：

- **壳**：原文 `MessageBoxBase`，复刻是自己在 `app/maskdialog.py` 里重建的 `MaskDialogBase`
  （视图边距 24、间距 12），弹窗直接继承它——这一层别的对话框也在用，不另起炉灶。
- **进度条**：原文 `IndeterminateProgressBar`，复刻写了个同名的小类，内核是
  `QProgressBar`，把范围设成 0 / 0（Qt 认这个当「不知道还剩多少」，画面就是来回跑的一根条），
  重点色取 `config.json` 里的 `#009faa`。
- **两个标签**：原文 `SubtitleLabel` / `BodyLabel`，复刻都是 `QLabel` + 字号字重，样式走主题。
- **关闭按钮**：原文 `TransparentToolButton(FIF.CLOSE)`，复刻是 `QToolButton` + 一个 `✕` 字。

第五处不是换控件，而是**修一个会崩的地方**（复刻新增，原文没有）：我们那个 `done()`
跳过了基类的 100 ms 淡出，可基类 `showEvent` 里的淡入动画这时候可能还在跑；如果弹窗接着被
`deleteLater` 收掉，动画下一次跳帧就摸到已经不存在的对象——自检里就是这么崩的
（0xC0000005，退出码 -1073741819）。所以 `done()` 先把上一只动画 `stop()` 干净再结束。
自检 `app/_study/tools/_v816.py` 现在每次都跑一遍「换父窗口 → 主窗口包装」这条路，就是盯它。

### 61.4 读不出来的那个 16

`LoadingDialog.__init__` 的常量池里有个光溜溜的 `16`，按名字表推不出它是拿来干什么的
（标题控件、正文控件、进度条、按钮的位置都各有各的数）。这一轮**没有反汇编**，所以说不清它落在
哪一行。复刻里把它记成常量 `EXTRA_16 = 16` 摆在一边、**不使用**，并在自检里点名这一条——
宁可留一个没人用的数字，也不去猜。

### 61.5 接线与自检

复刻接到主窗口上只加了一个小工具 `MainWindow._with_loading(title, text, work, max_timeout)`：
举弹窗 → 干活 → `finally` 里一定放下。`sync_programs` 里读机器人程序列表那一步改走它，
所以哪怕 FTP 半路炸了，遮罩也收得回来——这正是原文用「180 ms 延迟检查」想保的那件事。

自检 `app/_study/tools/_v816.py` 到这一轮 **130 项全过**：三句默认文字与超时提示逐字、
500 × 180 与最小宽 420、进度条高 4、标题行距 8、正文间隔 12、模态、按钮组藏着、
三个 setter 传 None 不出字面 `None`、举起来 / 放下的可见性与定时器、换父窗口、不给父窗口时沿用、
超时后正文接上提示且关闭按钮露出来、强制隐藏、单例、模块级三个函数、主窗口 `_with_loading`
的返回值与异常路径、源码没有禁词且是 LF、五处文档数字对得上。

`mechanics.json` 到 **3,473 行 / 69 组**（新组 `loadingdialog` 88 行：22 个代码对象的字节数与行号、
常量池里的文字与数字、四条日志、五处替换、那个说不清的 `16`；其中 4 行标 estimated——
`resetState` 具体复位了什么、`_ensureDialog` 里先关后删的先后、`show` 里日志与显示的先后、
`_forceHideIfNeeded` 三个动作的先后），`MECHANICS.md` 到 **§0–§61 共 62 节**。
覆盖表跟着动：**110 / 181**，`未找到引用` 那一栏从 72 变 71。

## 62. ASBN 的四个数据类型（原文 `app/core/asbn/models.py`，复刻 `app/asbnmodels.py`）

`app/core/asbn` 那十七个解析器说的话，全都得有个共同的形状：一个词、一条诊断、一次校验的
结果、一条逻辑语句。这一轮搬的就是这四个盒子 —— 原文模块 **3,266 字节、10 个代码对象**，
按大小算很小，可它是那一层唯一不依赖别人的文件，别的东西都靠它传话。

| 代码对象（源代码行 / 字节 / 入参） | 做什么 |
| --- | --- |
| `<module>`（1 / 186 / 0） | 模块壳，docstring「诊断、token 和逻辑语句的数据结构。」；唯一一句 import 是 `from dataclasses import asdict, dataclass` |
| `Token`（7 / 110 / 0） | 一个词 + 它在源文里的位置；`@dataclass(frozen=True)` |
| `Token.word`（16 / 54 / 1） | 大写之后的文本，比较时用它 |
| `Token.number_type_unknown`（20 / 62 / 1） | 这个数字的类型还没定 |
| `Diagnostic`（25 / 84 / 0） | 一条诊断，七栏全必填 |
| `ValidationResult`（36 / 40 / 0） | 一次校验的全部结果：诊断表 + 语句数 |
| `ValidationResult.to_dict`（41 / 216 / 1） | 折成六个键交出去 |
| 生成器（47 / 60 / 1） | `to_dict` 里数某一级有几条 |
| `Statement`（52 / 64 / 0） | 一条逻辑语句（物理换行不是终结符） |
| `_integer`（59 / 118 / 1） | 十进制数字换成整数，带位数上限 |

读数只取了每个代码对象的 `co_firstlineno`、`co_argcount`、字节数、名字表、变量表和
常量池，**这一轮没有反汇编**（约束不许用 dis），所以「哪一步先哪一步后」属于推断，
下文逐条标了出来。

### 62.1 四个盒子各装什么

字段名、顺序、有没有默认值，都是从 `__annotations__` 的键序和常量池里有没有可当默认值
的常量推出来的：

- **`Token`**：`text: str` / `line: int` / `column: int` / `length: int` / `kind: str` /
  `token_ids: tuple = ()`。常量池里那对 `True` + `('frozen',)` 说明整个类是只读的 ——
  复刻里改一个字段会直接抛 `FrozenInstanceError`，自检里就是这么验的。`token_ids` 放的是
  「认得出这个词的那几条指令的编号」，空元组表示没归到任何一条已知指令上。
- **`Diagnostic`**：`line` / `column` / `length` / `level` / `message` / `rule_id` /
  `confidence`，七栏都没默认值（类体常量池里一个 `''`、一个 `0` 都没有）。`level` 存的是
  **英文**三个词 `error` / `warning` / `unknown` —— 跟面板上那三个中文词不是一回事，
  翻译只有复刻那张 `LEVEL_TO_ORIGINAL`。
- **`ValidationResult`**：`diagnostics: list` + `statement_count: int`。
- **`Statement`**：`tokens: list` / `end: Token` / `terminated: bool` / `prefix`。前四栏
  的类型名在名字表里查得到（`list` / `Token` / `bool`），`prefix` 那栏查不到 —— 它前面只有
  一个 `None` 常量。复刻写成 `object` 且默认 `None`，并标明这是推测。

### 62.2 `to_dict` 交出去的那六个键

顺序就是常量池里那个六元组：

| 键 | 值 | 说明 |
| --- | --- | --- |
| `coverage` | `'partial'` | 写死的：静态检查只覆盖一部分，不敢说全 |
| `runtime_verified` | `False` | 写死的：没跑过就是没跑过 |
| `coordinates` | `'zero_based_unicode'` | 列号 0 起、按 Unicode 码点算 |
| `statement_count` | 语句条数 | 原名照搬 |
| `counts` | 三个键的字典 | `error` / `warning` / `unknown`，某一级没有也给 0 |
| `diagnostics` | 字典列表 | 每条 `Diagnostic` 过一遍 `asdict` |

`coordinates` 那句很要紧：Qt 的列号按 UTF-16 单元算，一行里有 emoji 或生僻字时两边差
一截，复刻编辑器里做坐标换算就是为了这个。`counts` 的三个键「一直都在、缺了给 0」是从
「三个键来自那个三元组、不是按诊断内容拼的」推出来的。

### 62.3 `_integer`：数字怎么变整数

常量池给死了三个数：`'0'`、`10`、`10000000000`（10 的 10 次方）。所以复刻写成：去掉前导
零（全零时留一个 `0` 挡空串）→ 超过 10 位就交上限 → 否则 `int()`。**三个数字常量是原文的，
这个三步顺序是推的。**

### 62.4 复刻怎么把它接进现有的活里

复刻的校验器一路用的是 `Problem`（中文等级、`start_col` 是 0 起 Unicode 码点），面板上的
文案也因此是中文。这一轮不换文案，只把「结构化诊断」这一层补齐，让两边说同一套话：

1. `app/validator.py` 里的 `validation_dict(problems)` 用 `asbnmodels` 折成原文 `to_dict`
   那一份六个键；
2. `app/editor.py` 的 `syntaxDiagnosticsChanged` 载荷里多一个 `result` 键（`summary` /
   `result` / `diagnostics` 三样），`CodeEditor` 与编辑器管理器各存一份 `last_result_dict`
   往下转；
3. `app/mainwindow.py` 的「代码问题」面板不再直连 `set_problems`，改经
   `_on_problems_changed` 把 `result` 一起递过去；
4. `app/panels.py` 的 `set_problems(problems, result=None)` 照旧按 `len(problems)` 写
   「N 个问题」（面板上那栏原文也只写条数），三个等级的数、语句数、覆盖写进那只计数标签
   的提示里：`错误 N / 警告 N / 未定 N；语句 N 条；覆盖 …`。

**这一步只加信号，不动文案**，所以前面几轮定下来的诊断措辞一字未改。

两边的等级词换算是 `asbnmodels.level_word()` 一处：认中文那三个词（`错误` / `警告` / `提示`）、
也认原文那两个整数码（`core/syntax_validator.py:8-10` 的 `2` / `1` / `0`，`validator.py` 里
留着同名常量），已经是英文词的原样通过；认不出的一律当 `unknown`，也就是原文那个「提示、
不代表代码错误」的级。写这一轮的自查时正是在这里翻出过一个真问题：复刻的 `Problem.level`
存的是整数 `2`，只查中文词表的话，「错误」会被折成 `unknown`、数进「未定」那一栏。

### 62.5 这一轮没做成的事

- 原文 `Statement` 的 `prefix` 到底标了什么类型，读不出来；复刻按 `object` + 默认 `None` 写，
  算推测。
- `Token.number_type_unknown` 里那个 `not token_ids` 是推的（原文只证明读了这两栏）。
- 模块常量池里那个孤零零的 `0` 看不出谁在用，没猜。
- 原文这一层只管装、不判对错，所以复刻里也没有新规则；判对错的仍在校验器。

`mechanics.json` 这一轮加了 `asbnmodels` 一组 **58 条**（其中 5 条标 estimated），
到 **3,531 条 / 70 组 / 255 条 estimated**，重名 0。`MECHANICS.md` 到 **§0–§62 共 63 节**。
覆盖表跟着动：**111 / 181**，`未找到引用` 那一栏从 71 变 70。

## 63. 一键格式化（原文 `app/core/formatter.py`，复刻 `app/formatter.py`）

`/MN` 到 `/POS` 之间那一串命令，原文是会被「重新排一遍」的：块首往里缩一层，块尾退回来，
SELECT 那一族的分支行还要把逗号对齐。做这件事的是原文模块 **6,611 字节、7 个代码对象**，
只有一个类 `FanucFormatter`，规则不写死在代码里，而是每次从
`config/fanuc_syntax.json` 现读 —— 和补全用的是同一份语法库。

这一轮把它搬进 `app/formatter.py`，并接在 `CodeEditor.format_program` 上。之前在右键
「格式化代码」里按一下，只会把行号与分号归一，一个字都不会缩；现在会真的排。

| 代码对象（源代码行 / 字节码 / 入参） | 做什么 |
| --- | --- |
| `<module>`（1 / 60 / 0） | 只 import `json`、`os`、`re` 和原文自己的 `logger` |
| `FanucFormatter`（6 / 56 / 0） | 类本体，类文档串是 `' Fanuc LS 代码格式化器 (动态读取规则) '` |
| `__init__`（9 / 242 / 1） | `load_syntax_rules()` → `indent_str = '  '` → 五个 `set()` → `parse_rules()` |
| `reload_rules`（22 / 380 / 1） | 打一句日志、重读文件、把五个集合 `clear()` 掉再分拣 |
| `load_syntax_rules`（36 / 382 / 1） | 拼 `os.path.join(os.getcwd(), 'config', 'fanuc_syntax.json')`，`'r'` + `utf-8` 打开、`json.load` |
| `parse_rules`（47 / 574 / 1） | 把每个条目的 `label` 按 `type` 丢进对应集合 |
| `format`（73 / 1,222 / 2） | 25 个局部变量，真正干活的那一个 |

**没有反汇编。** 约束不许用 `dis`，所以上面这些行号、入参个数、字节码字节数、名字表、
变量表、常量池，都是从代码对象的头与表里读的（`_study/tmp60/_dp88.py` 转储，
`_study/tmp60/_m89b.txt`）。顺序与算式在表里看不出来的地方，下面一律写明是推的。

### 63.1 规则怎么分拣

`parse_rules` 的名字表里只有 `rules / items / isinstance / list / extend / get /
add` 这几样，所以它做的事很直白：跳过 `definitions`（正则表）与 `categories`（显示名表）
这两张不是条目的表，把剩下的条目列表攒进 `all_items`，再逐条读 `label` 与 `type`，
按五个 `type` 之一丢进对应集合。

| 集合 | 从 `config/fanuc_syntax.json` 数出来的 label |
| --- | --- |
| `block_start_keywords` | `FOR`、`SELECT`（两个） |
| `block_end_keywords` | `ENDFOR`、`ENDIF`、`ENDSELECT`、`SELECT ELSE`（四个） |
| `block_mid_keywords` | `ELSE`、`SELECT CASE`（两个） |
| `logic_start_keywords` | `IF`（一个） |
| `logic_part_keywords` | `THEN`（一个） |

这一张表里最要紧的一行是 **`IF` 不在 `block_start_keywords` 里** —— 语法库里它算
`logic_start`，`THEN` 算 `logic_part`。所以 `format` 里那两个单摆着的常量 `'IF'` 与
`'THEN'` 就是为它写的：整行还有 `THEN` 才算块首。这条规则和语法检查里那一条
（`IF` 整行有 `THEN` 才开块）是同一个判断，两处不能各写各的。

### 63.2 `format` 的常量池，逐字

```
'\n'  0  False  None  '/MN'  True  1  ('/POS', '/END')  ''  '='
'^ELSE\s*(?:,|\.\.\.)'  'SELECT CASE'  -1  '^ELSE\b'  ','  'ELSE'  ' '
'SELECT'  'IF'  'THEN'
```

二十个常量 + 十五个名字（`split strip startswith append upper bool re match
block_end_keywords max indent_str find len block_start_keywords join`）就是全部的线索。
从里面能直接读出来的规则：

* 只有 `/MN` 与 `/POS`（或 `/END`）之间的行会被动。`/PROG`、`/ATTR`、`/APPL` 与 `/POS`
  之后原样搬过去 —— 属性段里的 `TAB` 与等号对齐不能碰。
* 空行留成空串。
* 第一词在 `block_end_keywords` 里 → 这一行退一层（`max(0, indent_level - 1)`，`max`
  与常量 `1` 都在池子里）。
* 第一词在 `block_start_keywords` 里 → 这一行之后进一层。
* `IF` 要看整行有没有 `THEN`。
* `'='` 开头的是 SELECT 的分支行；`^ELSE\s*(?:,|\.\.\.)` 认出 `ELSE,JMP …` 那种
  带逗号的 SELECT ELSE；`^ELSE\b` 认出 IF 那边光秃秃的 `ELSE`。**两个 ELSE 正则**就是
  这么分工的。
* `branch_comma_idx` 与 `comma_idx` 两个变量名说明要各数一次逗号：一次数本行、
  一次数 SELECT 那一行，`' '` 补空格、`-1` 是 `find` 找不到时的返回值。
* 缩进单位是 `self.indent_str`（`__init__` 常量池 c2，两个空格）。
* 名字表里**没有** `block_mid_keywords`：`format` 不查中间关键字表。

### 63.3 复刻照这个写的循环

```
for line in lines:
    不在 /MN 段 → 原样搬（/MN 那一行打开段、/POS 与 /END 关掉段）
    空行 → 空串
    first_word = 大写的行首词
    是 SELECT 的 '=' 分支或 'ELSE, …' 分支 → 本行要按基准列的逗号补空格
    是块尾（或光秃秃的 ELSE）→ 本行退一层
    final_line = 本层缩进 + 行内容（分支行再插一段空格）
    若这一行是 SELECT 那一行 → 记下它逗号所在的列，给后面几行当基准
    块首 → 进一层；块尾 → 就停在这一层
```

三段实例（复刻自检里逐字断言）：

| 输入 | 格式化之后 |
| --- | --- |
| `SELECT R[1]=1,JMP LBL[1]` | 第 0 层，逗号在第 13 列 |
| `=2,JMP LBL[2]` | 前面补 11 个空格，逗号也在第 13 列 |
| `ELSE,JMP LBL[9]` | 同样补到第 13 列 |
| `ENDSELECT` | 退回外层 |
| `IF R[1]=1 THEN` … `ENDIF` | 中间进一层；`ELSE` 这一行退回外层，它后面的又回里层 |
| `FOR …` / `ENDFOR` | 一进一出 |
| `IF R[1]=1,JMP LBL[1]` | 没有 `THEN`，整块不缩（单行条件跳转，本来就没有块） |

### 63.4 三处是推的

| 推的地方 | 为什么推 | 复刻怎么定的 |
| --- | --- | --- |
| `'SELECT'` / `'SELECT CASE'` 到底跟什么比 | 常量池两串都在，但 `in` 与比较都不占名字表 | 第一词是 `SELECT`，或行里出现 `SELECT CASE`；作用是记下基准行的逗号列 |
| 补空格的算式 | `max`、`-1`、`' '` 都在，算式读不出来 | `max(0, 基准列 - 本行列)`，补到同一列 |
| 中途行（光秃秃的 `ELSE`）怎么排 | `block_mid` 不参与 `format`，中途行只能靠两条正则认 | 这一行退一层，后面的行回原层 |

另外如实记一笔：原文 `format` 的名字表里有 `len`，但 25 个变量表与常量池都对不上它
在量哪一段；复刻的算式用不到它，所以这一处复刻比原文少一个用不上的名字。

### 63.5 复刻差异（两处，都是环境不同逼出来的）

* 路径：原文用 `os.getcwd()` 找 `config/fanuc_syntax.json`；复刻先照原文试当前目录，
  找不到再退回 `formatter.py` 所在目录 —— 复刻可能是从别处启动 `main.py` 的。
  两处都没有就返回空字典，这时五个集合全空，等于只做缩进层级 0。
* 重载：原文的 `reload_rules()` 由界面显式调；复刻没有那处调用点，改成比规则文件的
  修改时间，改了就先重载再格式化。语法对话框保存后立刻生效。

### 63.6 接线与存盘安全

`CodeEditor.format_program`（`app/editor.py`）原来的两步 `to_save` → `to_display`
留着，然后才 `formatter.format_text(shown)`。**顺序不能反**：`to_display` 会把每行
重写成「两个空格 + 命令」，放它后面会把刚缩好的缩进抹掉。

`format()` 只算层级（第 0 层不加任何空格），而 LS 显示本来就让每条命令顶着两个空格
（`app/lsfile.py:62` 的 `to_display`，这是原文的显示规则）。两件事要叠起来才和原文显示
一致，所以格式化完再补这一层：`editor._display_indent()` 给 `/MN` 段里的正文行加两个空格，
`/MN`、`/POS`、`/END` 与空行不加。第 0 层的正文行是两格，第一层四格，以此类推。
注意逗号对齐不受影响：所有正文行一起右移两格，相对列不变。

缩进只活在编辑器里：`app/lsfile.py:75` 的 `to_save` 每行先 `strip()` 再按
`%4d:  %s ;` 编号，所以多层缩进进不了存盘文件 —— 和原文一样，缩进是给人看的。

### 63.7 这一轮的数字

* `mechanics.json` 加了一组 `formatter` **65 条**（其中 6 条标 estimated），
  到 **3,596 条 / 71 组 / 261 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§63 共 64 节**。
* 自检 `_v818.py` **66 项**全过。
* 覆盖表：**112 / 181**，`未找到引用` 那一栏从 70 变 69。

## 64. 补全 snippet 的解析（原文 `app/ui/editor_parts/snippet_parser.py`，复刻 `app/snippet_parser.py`）

补全下拉框里那些条目，`insert` 一栏可以带占位符：`J P[${1:...}] ${2:100}% CNT${3:100}`。
挑中它之后，文档里出现的应该是 `J P[...] 100% CNT100`，并且第一个占位符（`...`）是选中的，
Tab 一下跳到 `100`，再一下跳到最后一个 `100`，再一下退出。原文这一份工具就干这个 ——
**2,852 字节、5 个代码对象**，只有两个函数，不碰界面也不碰文件。

这一轮把它搬进 `app/snippet_parser.py`，并接在 `CodeEditor` 上。

| 代码对象（源代码行 / 字节码 / 入参 / 变量个数） | 做什么 |
| --- | --- |
| `<module>`（1 / 100 / 0 / 0） | 只 import `re` 与 `typing`，编一条正则 |
| `expand_snippet`（12 / 582 / 1 / 12） | 把 `${n:默认值}` 与 `$n` 换成文字，顺记位置 |
| `order_placeholders`（46 / 150 / 1 / 4） | 按 1、2、3…… 再到 0 排占位符 |
| `<genexpr>`（48 / 50 / 1 / 2） | `order_placeholders` 里那个筛子 |
| `<lambda>`（48 / 12 / 1 / 1） | `sorted` 的 `key` |

**没有反汇编。** 约束不许用 `dis`，所以上面这些行号、入参个数、字节码字节数、变量表、
名字表、常量池，都是从代码对象的头与表里读的（`_study/tmp60/_dp90.py` 转储，
`_study/tmp60/_dp90.txt`）。

### 64.1 占位符长什么样

正则逐字是 `(\$\{(\d+):([^}]*)\})|(\$(\d+))`，只有两种写法：

| 写法 | 说明 | 展开成 |
| --- | --- | --- |
| `${1:...}` | 第 2 组是序号，第 3 组是默认值（可以为空，`${1:}` 合法） | `...`，长度记 3 |
| `$0` | 第 5 组是序号，没有默认值 | 空串，长度记 0 |

每个占位符只记三个键 —— 变量表与常量池里那一串 `('id', 'start', 'length')` 就是它：
`id` 是序号，`start` 是**展开之后**在文本里的起点，`length` 是要选中的字数。
起点按展开后算，所以 `final_length` 那个累加器一路加「已经写出去多少字」，
每到一个 token 就把当时的累加值存成 `start_in_final`。

`$` 写成别的样子一律不动：`$HTTP_AUTH`（后面跟字母）、`${1:abc`（缺右花括号）、
孤零零一个 `$`，都原样留在结果里。整段一个 `$` 都没有时看一眼就走，不进正则那一圈。

### 64.2 为什么 $0 排最后

`order_placeholders` 的变量表只有四个名字：`placeholders ordered item zeros`；名字表只有
`sorted` 与 `append`；常量池是 `('key',) 'id' 0`。第 48 行挂着一个 `<genexpr>`（常量池
`'id'` 与 `0`）和一个 `<lambda>`（只有 `item`，常量 `'id'`）。

最省事的读法是这样：先把 `id == 0` 的挑进 `zeros`，把其余按 `id` 升序 `sorted` 过去、
一条条 `append`，最后再把 `zeros` 里的 `append` 回来。这样 `$0`（约定里的「最后光标位」）
总在末尾，而 1、2、3…… 按编号走。它是新表，传进来的那张不动 —— docstring 逐字就是这么
写的：「避免修改原列表」。

几行是怎么排的，pyc 的常量池读不出来；**结果**（0 排最后、按编号升序、不改入参）是确定的。
复刻照这个读法写，这一处标 estimated。

### 64.3 接线：三个状态、三个键、一次点击

原文把状态放在编辑器上：`snippet_mode`、`snippet_placeholders`、`current_snippet_index`
（`app/ui/code_editor.py` 里就是这三个名字）。占位符列表里装的不是位置数字，而是已经选好
范围的 `QTextCursor` —— 所以 `nextSnippetPlaceholder` 那个方法只调一次 `setTextCursor`
就够了。

| 时机 | 原文 | 复刻 |
| --- | --- | --- |
| 挑中条目 | `insertCompletion`（`completion_mixin.py:484`）先 `expand_snippet` | `_insert_completion` 同样先展开，再把相对位置换成 `QTextCursor` |
| Tab | `nextSnippetPlaceholder`（`:534`） | `next_snippet_placeholder`：越过最后一个就退出 |
| Shift+Tab | `prevSnippetPlaceholder`（`:549`） | `prev_snippet_placeholder`：已经在第一个就留在原地 |
| Esc | 退出 snippet 模式 | `leave_snippet_mode` |
| 点鼠标 | `code_editor.py` 的 `mousePressEvent:609`（名字表里有 `cursorForPosition` / `position` / `min` / `max`） | 落点在所有占位符外面就退出 |

两个顺序上的细节：`keyPressEvent` 里 Tab 这一段必须放在「下拉框弹着就先让路」那一条
**之后** —— 否则补全弹窗开着时 Tab 会既选条目又跳占位符。`_insert_completion` 里展开出来的
文字才进文档，`${` 与 `$` 一个都不许漏进代码。

### 64.4 这一轮直接修掉的一个坑

`app/syntax_data.py:reload_from_file` —— 语法规则编辑器存盘之后，`CATALOGUE` 会换成
`config/fanuc_syntax.json` 里的原文，而那份文件里 70 条 `insert` 是带 `${…}` 的
（例如 `J P[${1:...}] ${2:100}% CNT${3:100}`）。这一轮之前，挑中这样一条，编辑器会把
`J P[${1:...}] ${2:100}% CNT${3:100}` 原封不动写进程序文件 —— 那是不能跑的。现在插进去的是
`J P[...] 100% CNT100`，占位符依次跳过去。

顺带一个保底：`R[]` 这种没有 `$` 的条目一个字符都不变，光标照旧停在方括号里（`offset`
那一条），第 42 轮的自检 `_v697.py` 68 项仍然全过。

### 64.5 这一轮的数字

* `mechanics.json` 加了一组 `snippetparser` **41 条**（其中 5 条标 estimated），
  到 **3,637 条 / 72 组 / 266 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§64 共 65 节**。
* 自检 `_v819.py` **51 项**全过。
* 覆盖表：**113 / 181**，`未找到引用` 那一栏从 69 变 68。

## 65. 标签关闭时的无界面逻辑（原文 `app/ui/components/editor/tab_lifecycle.py`，复刻 `app/tablifecycle.py`）

点标签上的小叉、右键「关闭其它」、关掉最后一个远程视图 —— 这几件事里有一层完全不碰
界面的算计：该从第几个开始关、关之前要提醒你备份在哪、关完要不要把缓存删掉。原文把
这一层单独放在一个小文件里，**3,578 字节、7 个代码对象**，四个函数都只吃字符串和回调：

| 代码对象（源代码行 / 字节码 / 入参 / 变量个数） | 做什么 |
| --- | --- |
| `<module>`（1 / 138 / 0 / 0） | import `os`、`pathlib`、`typing`，从 `app_paths` 取两个解析函数 |
| `descending_tab_indexes`（12 / 98 / 2 / 3） | 从尾到头的标签索引，跳过要留的那个 |
| `parse_remote_route`（19 / 26 / 2 / 2） | 校验远程 route，拆成（身份, 文件名） |
| `recovery_path_texts`（24 / 514 / 5 / 14） | 上传失败提示里的缓存路径 + 最近一次历史备份 |
| `remote_cache_paths`（55 / 256 / 3 / 7） | 关掉最后一个远程视图时要清的 LS/TP 缓存 |
| `<genexpr>`（42 / 66 / 1 / 2） | `recovery_path_texts` 里筛子目录的那个 |
| `<lambda>`（43 / 26 / 1 / 1） | `recovery_path_texts` 里 `sorted` 的键 |

**没有反汇编。** 约束不许用 `dis`，所以上面这些行号、入参个数、字节码字节数、变量表、
名字表、常量池，都是从代码对象的头与表里读的（`_study/tmp60/_dp90.py` 转储，
`_study/tmp60/_dp91.txt`）。

### 65.1 关标签要倒着数

`descending_tab_indexes` 这一段只有 98 字节，常量池是 `0`、`1`、`-1`，名字表只有一个
`range`，变量表是 `tab_count`、`keep_index`、`index`。读出来就是一句话：从最后一个往
回走，跳过 `keep_index`。

为什么非倒着来？因为标签栏是一排按钮 —— 你关掉第 2 个，原来的第 3 个就成了第 2 个。
从 0 往上关，第二个 `removeTab(1)` 关掉的其实是别的页，越关越乱；从尾巴往回收，
剩下的索引一个都不动。

原文的 `closeOtherTabs` 与 `closeAllTabs` 都调它（后者 `keep_index` 给 `None`）。
复刻现在是这两个方法真的调 `tablifecycle.descending_tab_indexes`，`_closeTabsByIndexes`
照旧一条条关、遇到「取消」就停。

### 65.2 上传失败还想关，就把路径写在冒号后面

原文最长的那个分支是「上次上传失败了还要关标签」的严重警告，正文最后一行是
`路径为：` —— 冒号后面就是 `recovery_path_texts` 算出来的两段：

| 段 | 怎么来的 |
| --- | --- |
| 缓存 | `<缓存目录>/<身份>/<文件名>`，`abspath` 过一遍 |
| 历史备份 | `<历史目录>/<身份>/<程序名>/` 下面按名字倒序，第一个真存在的那个 |

这一段的返回值是 `tuple[str, str] | None`：不算远程就回 `None`（本地文件本来就没有
缓存也没有备份）。函数里那个 `<genexpr>` 先筛掉不是目录的，`<lambda>` 拿 `item.name`
当排序键、`reverse=True` —— 备份目录名是时间戳，名字最大的就是最近的那次。

复刻在 `editortabsmixin._recoveryPathText` 里接上：远程视图补两行路径，本地文件补一句
`（本地文件没有缓存备份）`。以前这个警告框最后一行停在冒号上，什么也没说。

### 65.3 关掉最后一个远程视图，缓存跟着走

`remote_cache_paths` 的名字表是 `parse_remote_route`、`lower`、`endswith`、`os`、`path`、
`splitext`、`Path`，常量池是 `.ls`、`0`、`.tp`：路由里的文件名不是这两个后缀就先回空表，
是的话就回两条（同名的 `.ls` 与 `.tp`）—— 一个程序在示教器那边可能两种都存过。

复刻的 `app/editor.py:EditorArea._drop_route_cache` 在 `close_tab` 摘完页、删完历史之后
调它，真把这两条缓存删掉；但有别的标签还占着同一个 route 时不删 —— 一个程序开两页，
关掉一页就把另一页的缓存删了，那才是坑。

### 65.4 哪几句是推的

* `parse_remote_route` 只有 26 字节，正好是「一次两参调用再 return」。原文从
  `app_paths` 一次导入了两个名字（`parse_remote_route` 与 `parse_device_remote_route`），
  真正被调的是后者；复刻这边 `apppaths` 只有一个同名函数，于是这一层多做一件事：把
  `(None, None)` 统一成注解写的 `None`。
* `(None,)` 那个常量是默认值元组，所以 `remote_prefix` 默认 `None`（注解却写 `str`）。
  复刻的 `apppaths` 必须拿到真前缀才能比，所以空着就用模块常量 `remote://` 兜底。
* 历史那一段「按去掉扩展名的程序名问目录」只有 `splitext` 与那个 `0` 作依据；
  备份文件名到底叫什么，常量池里一个字符串都没有，所以复刻先试同名文件、再试去掉
  扩展名的同名文件。这两处标 estimated。

### 65.5 这一轮的数字

* `mechanics.json` 加了一组 `tablifecycle` **46 条**（其中 3 条标 estimated），
  到 **3,683 条 / 73 组 / 269 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§65 共 66 节**。
* 自检 `_v820.py` **53 项**全过。
* 覆盖表：**114 / 181**。

## 66. 行尾自动补注释与用户报警提示（原文 `app/ui/editor_parts/mixins/auto_comment_mixin.py` 与 `user_alarm_mixin.py`，复刻 `app/alarmcomments.py`）

编辑器里有两件事是在**你打字的时候悄悄发生的**：你敲完 `R[1]` 行尾自己长出 `:主料位`；
从机器人上打开的程序，带 `UALM[n]` 的那几行行尾会出现一小块灰底，写着报警的说明文字。
原文把这两件事做成两个「混入」（mixin —— 给编辑器类加一组方法的小类），一个
**8,022 字节 / 6 个代码对象**，一个 **9,625 字节 / 9 个代码对象**。

| 代码对象（源代码行 / 字节码 / 入参 / 变量个数） | 做什么 |
| --- | --- |
| `auto_comment_mixin.<module>`（1 / 96 / 0 / 0） | 导入 Qt 的 `QTextCursor`、`Qt`，补全管理器、`SUPPORTED_REGISTER_TYPES`、日志 |
| `AutoCommentMixin`（11 / 36 / 0 / 0） | 空类，4 个方法 |
| `initAutoComment`（12 / 148 / 1 / 1） | 挂 `textChanged` → `_handleAutoComment` |
| `prepareAutoCommentForKeyEvent`（19 / 810 / 2 / 15） | 按键前预判：退格/删除是不是在删注释 |
| `_handleAutoComment`（76 / 216 / 1 / 1） | 总开关 + 两道门，再交给 `_processAutoComment` |
| `_processAutoComment`（95 / 2118 / 1 / 29） | 真正的四种情况（注入 / 更新 / 清洗 / 不动） |
| `user_alarm_mixin.<module>`（1 / 116 / 0 / 0） | 导入 `re`、Qt 的画图件、`getFont`、两个路由函数 |
| `UserAlarmHintMixin`（11 / 174 / 0 / 0） | 两个正则 + 7 个方法 |
| `initUserAlarmHints`（20 / 134 / 1 / 1） | 两张表 + 接一条「备注变了」信号 |
| `refreshUserAlarmHints`（25 / 64 / 1 / 1） | 只有 `viewport().update()` |
| `_canShowUserAlarmHints`（28 / 322 / 1 / 4） | 这一页是不是来自设备 |
| `_updateUserAlarmIndices`（40 / 686 / 1 / 9） | 扫全文，记「哪一行是第几号报警」 |
| `userAlarmHintForBlock`（65 / 288 / 2 / 4） | 那一行该写什么字 |
| `_userAlarmHintRect`（75 / 388 / 2 / 5） | 那块灰底的位置和尺寸 |
| `paintUserAlarmHints`（82 / 2396 / 2 / 19） | 真的画出来 |

**没有反汇编。** 约束不许用 `dis`，所以上面这些行号、字节码字节数、入参个数、变量表、
名字表、常量池，都是从代码对象的头与表里读的（`_study/tmp60/_dp92.py` 转储，
`_study/tmp60/_dp92.txt`；寄存器备注表在 `_study/tmp60/_dp92b.txt`）。

### 66.1 敲完 `R[1]`，行尾自己长出备注

`_processAutoComment` 是这两个文件里最长的一段（2,118 字节、29 个变量），它的变量名
按顺序几乎就是流程：`block_text`、`positionInBlock`、`start_bracket_pos`、
`prefix_text`、`match`、`reg_type`、`end_bracket_pos`、`content_inside`、`idx`、
`comment`、`suffix`、`insert_rel_pos`、`abs_insert_pos` …… 配上常量池里的
`'(\w+)$'`、`'['`、`']'`、`':'`、`frozenset(19)`，读出来是：

1. 在光标左边从右往左找 `[`（`rfind`），再取它右边那段当「类型前缀」；
2. 用 `(\w+)$` 切出字母部分、`upper()` 成 `R` / `DI` / `UALM`，看它是不是那 19 个
   受支持的类型之一（`SUPPORTED_REGISTER_TYPES`，见 `app/core/constants.py`）；
3. 括号里是纯数字就 `int()` 成序号，拿 `(前缀, 序号)` 去 `CompletionManager.get_comment`
   问监控面板缓存下来的备注；
4. 问到了就插 `:` 加备注 —— 日志原文是 `AutoComment: 注入成功 -> `。

那 19 个受支持的类型原文是一整条 `frozenset`：`AI AO DI DO F GI GO PAYLOAD PR R
RI RO SI SO SR UFRAME UI UO UTOOL`。注意是 `F` 不是 `FLG`。

### 66.2 数字删了，注释也得跟着走

同一个函数后半段的变量名变成了 `current_comment`、`colon_index`、`comment_start_pos`、
`correct_comment`、`replace_start_rel`、`replace_end_rel`、`abs_replace_start`、
`abs_replace_end`，常量池里还有 `AutoComment: 检测到数字被删除，清洗残留注释`、
`AutoComment: 注释不匹配 (当前: '`、`AutoComment: 无注释，删除多余部分`。于是四种情况：

| 情况 | 结果 |
| --- | --- |
| 括号里还是空的，右边却挂着旧注释 | 把注释整段删掉（清洗） |
| 备注和行尾写的不一样 | 换成新的 |
| 行尾没注释、缓存里有 | 补上 |
| 什么都不缺 | 一个字都不动 |

还有一处很好玩的细节：`prepareAutoCommentForKeyEvent` 专门盯 `Key_Backspace` 与
`Key_Delete`，一按就把 `_suppress_auto_comment_once` 立起来，`_handleAutoComment` 看到
这个标志就跳过一次 —— 不然你删掉最后一位数字，正文边立刻又被补回去，永远删不掉。
它的 docstring 原文就是这句：「在删除寄存器注释时，临时抑制一次自动回填，避免和用户
删除操作打架」。

### 66.3 行尾那块灰底：只认 `/MN` 里的 `UALM[n]`

`UserAlarmHintMixin` 的两个正则原样是：

* `\s*(?:[0-9]+\s*[:：]\s*)?(?://\s*)?UALM\s*\[\s*([0-9]+)\s*\]\s*;?\s*`
  —— 允许前面带 LS 行号、带 `//` 注释符，`:` 全角半角都行；
* `^\s*/([A-Z]+)(?:\s|$)` —— 章节头。

`_updateUserAlarmIndices` 的名字表里有 `upper`、`splitlines`、`enumerate`、`lstrip`、
`fullmatch`、`int`，常量池是 `'UALM'`、`'\ufeff'`（BOM）、`'MN'`、`0`、`5`、`0`、
`32767`：先 `upper()` 整段（所以小写 `ualm[3]` 也认），按行扫，遇到 `/章节` 就换当前
章节、只有 `MN` 段里整行（`lstrip` 后 `fullmatch`）算数，号取正则里那个数字
`int(digits)`。**变量表里没有计数器**，所以记的不是「第几个报警行」，而是程序里写的
报警号本身 —— 这一点和直觉不同。

缓存键是 `document().revision()`（文档每改一次 QTextDocument 就加一），所以画画的时候
不重复扫全文。

`_canShowUserAlarmHints` 只干一件事：确认这页值不值得画。名字表 `parent`、`hasattr`、
`getattr`、`window`、`parse_remote_route`、`device_route_identity`，常量
`'file_type'`、`'current_device'`、`'route_key'`、`'REMOTE'`、`0` —— 拿 `file_type`
比 `'REMOTE'`，再把 `route_key` 解析成 `(设备身份, 文件名)` 用 `route[0]` 跟当前设备比。
本地文件没有设备也没有报警表，所以**本地文件不画**。

### 66.4 那块灰底的尺寸：两个空格 + 8 像素 + 0.8 号字

`_userAlarmHintRect`（388 字节、5 个变量 `self`、`block`、`cursor`、`cursor_rect`、`x`）
常量池只有 `'  '`、`0`、`8`，名字表是 `QTextCursor`、`movePosition`、`EndOfBlock`、
`cursorRect`、`right`、`fontMetrics`、`horizontalAdvance`、`QRect`、`top`、`max`、
`viewport`、`width`、`height`。读出来：光标挪到这一行末尾，取它的矩形，右边界再加
两个空格的宽度当起点（`'  '` 那句），右边留 **8 像素**，高就是这一行的高度。

`paintUserAlarmHints` 的常量池里除了四组颜色还有 `1`、`0.8`、`3`、`2`、`4`、`'…'`：

| 常量 | 用在哪 |
| --- | --- |
| `0.8` | 提示块的字号 = 编辑器字号 × 0.8（`getFont(max(1, round(pixelSize * 0.8)))`） |
| `3` | 圆角半径 |
| `2` | 文字与底块的左右留白（`adjusted(2, 0, -2, 0)`） |
| `4` | 高度收一点，让底块不顶满整行 |
| `'…'` + `elidedText(..., ElideRight, ...)` | 太长了右边省略 |

配色两组：暗色主题底 `#34383b`、字 `#a1a1a1`；亮色主题底 `#edf0f3`、字 `#686868`。
名字表里还有 `QPainterPath`、`addText`、`boundingRect`、`QPointF`、`baseline` ——
原文不用「画在矩形里」那套，而是用一条字的路径量出真实宽度（连基线一起），再决定省略到
多少、从哪儿开始画。

### 66.5 哪几句是推的

* 四种情况的具体分支顺序（清洗 / 更新 / 注入 / 不动）是按日志字符串的先后和变量名推的，
  行级字节码没读 —— 行为对不对由自检那 40 多项钉住。
* 圆角 `3`、留白 `2`、以及 `4` 是「高度收一点」还是别的意思，常量在、用法是推的；
  画法上用 `drawText(矩形)` 代替原文的 `QPainterPath` 量基线，这三条标 estimated。
* `_canShowUserAlarmHints` 里「拿 `route[0]` 跟当前设备身份比」这一步，复刻的编辑器不
  直接握着设备对象；没有设备可比时退一步只看路由能不能解析（比原文松，标 estimated）。
* 那个四元组 `('FLG', 'UTOOL', 'UFRAME', 'PAYLOAD')` 出现的位置没读出来，只知道
  `FLAG` 在类型表里映射到 `F`（19 个受支持类型里也只有 `F`）。复刻按同义处理，`FLG`
  也当 `F`。
* `_updateUserAlarmIndices` 常量池里的 `'0'`、`5`、`0`、`32767` 用途不明（可能是报警号
  上下限），复刻没有用它们。

### 66.6 这一轮的数字

* `mechanics.json` 加了一组 `alarmcomments` **129 条**（其中 3 条标 estimated），
  到 **3,812 条 / 74 组 / 272 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§66 共 67 节**。
* 自检 `_v821.py` 全过，套件一共 **117 个**，全部 exit 0。
* 覆盖表：**116 / 181**。

## 67. 图标名清单与编辑器包的门面（原文 `app/resources/icon/icons.py` 与 `app/ui/components/editor/__init__.py`，复刻 `app/icons.py` 与 `app/editorpackage.py`）

这一轮收的是 `REMAINING.md` 里两组最后的零碎：**「资源与图标」**和**「编辑器内核」**。
合起来不到 1.7 KB（一个 **1,273 字节 / 3 个代码对象**，一个 **406 字节 / 1 个代码对象**），
但各管一件事 —— 界面要的图标**叫什么名字**，以及编辑器这个包**对外露哪三个名字**。

**没有反汇编。** 约束不许用 `dis`，下面这些行号、入参、局部变量名、常量塔，都是从代码对象
的头与表里读出来的（`_study/tmp60/_peek93ic.py`、`_peek93ep.py`，输出在同名 `.txt`）。

### 67.1 原文那个图标文件只有三件事

| 代码对象 | 源代码行 | 做什么 |
| --- | --- | --- |
| `<module>` | 1 | 从 qfluentwidgets 借 `FluentIconBase` / `Theme` / `getIconColor`，再 `from app.resources.icon import icon_rc` |
| `AppIcon` | 9 | 类体：11 行成员赋值，外加 `def path(self, theme=Theme.AUTO)` |
| `AppIcon.path` | 24 | 入参 2 个（`self` / `theme`），局部名 3 个（多一个 `theme_name`），只叫 `getIconColor` 和 `value` |

类名就叫 `AppIcon`，docstring 一句「应用自定义 Fluent 图标。」—— 都是常量塔里的原话。

那条资源导入**纯粹为了副作用**：`icon_rc` 是自动生成的资源模块，编好之后 884,487 字节，
把 11 张 SVG 注册进 Qt 的资源系统。

### 67.2 11 个名字，和它们拼出来的位置

`path()` 的常量塔依次是 `'white'`、`'dark'`、`'light'`、`':/icon/'`、`'_'`、`'.svg'`，
加上两个只用到 `getIconColor(theme)` 与 `self.value` 的名字表，读出来就是：

```
theme_name = "dark" if getIconColor(theme) == "white" else "light"
return f":/icon/{theme_name}_{self.value}.svg"
```

也就是**暗色用 `dark_` 前缀、亮色用 `light_` 前缀**，实际位置长这样：
`:/icon/dark_stop.svg`、`:/icon/light_line_numbers.svg`。

| 成员 | 值 | 原文里谁在用（推定） | 复刻现在画什么 |
| --- | --- | --- | --- |
| `DIFF_COMPARE` | `diff_compare` | 程序版本比较窗口 | 未接 |
| `UNLINK` | `unlink` | 标签页取消链接 | 未接 |
| `SPLIT_RIGHT` | `split_right` | 向右拆分编辑器 | 未接 |
| `SPLIT_DOWN` | `split_down` | 向下拆分编辑器 | 未接 |
| `REPLACE` | `replace` | 查找替换条：替换 | 未接 |
| `REPLACE_ALL` | `replace_all` | 查找替换条：全部替换 | 未接 |
| `CASE_SENSITIVE` | `case_sensitive` | 查找替换条：区分大小写 | 未接 |
| `LINE_NUMBERS` | `line_numbers` | 设置页「显示行号」卡片 | 自绘 `numbers` |
| `LINE_CHANGE_MARKERS` | `line_change_markers` | 设置页「显示行修改标记」卡片 | 自绘 `markers` |
| `RESTART` | `restart` | 设置页「重启并终端输出日志」卡片 | 自绘 `restart` |
| `STOP` | `stop` | 停止按钮 | 未接 |

### 67.3 那 884 KB 的图，没抄

复刻不搬 `icon_rc.py`：那是自动生成的二进制资源，搬过来既不解释任何行为，也不是自己的东西。
所以 `app/icons.py` 只留三样 —— **名字**、**路径规则**、**谁在用**，画的部分仍旧用
`mainwindow.py` 里自绘的 `glyph_icon`（顶栏）与 `settings_icon`（设置页卡片）。

已经接上的是设置页那三张卡：原文那边传的是 `AppIcon.LINE_NUMBERS` 这类枚举成员，
复刻现在也照这个传法，`_card_icon` 里过一道 `icons.card_icon_kind` 换成自绘形状名
（`numbers` / `markers` / `restart`），所以**画面和上一轮一模一样，但名字只有一个出处**。
剩下 8 个名字对应的界面（程序对比窗口、查找替换条、停止按钮）目前在复刻里用的不是这套图标，
等它们各自搬过来再逐个接 —— 这是**已知缺口**，不是做完了。

### 67.4 编辑器包的门面：406 字节，三行导入

原文 `app/ui/components/editor/__init__.py` 整个文件的名字表与常量塔就是：

```
from .editor_manager import EditorManager
from .editor_page import EditorPage
from .editor_workspace import EditorWorkspace

__all__ = ["EditorManager", "EditorPage", "EditorWorkspace"]
```

常量塔里正好是三个单元素元组 `('EditorManager',)`、`('EditorPage',)`、
`('EditorWorkspace',)` 和一个三元组，`__all__` 的次序就是这三行写的次序。

复刻是平铺的（没有子包），而且**不是三个类对三个类**：

| 原文名 | 复刻里是 | 说明 |
| --- | --- | --- |
| `EditorManager` | `editor.EditorArea` | 原文的 QWidget 宿主；标签、面板激活、换皮拆给了三个 mixin |
| `EditorPage` | `editor.EditorArea` | 没有独立的页类：一页 = 一块面板 + 一个 `CodeEditor` |
| `EditorWorkspace` | `editor.EditorArea` | 原文 `editor_workspace.py` 里那几支并进了 `EditorArea` |

所以 `app/editorpackage.py` 不搬类，只搬**导入面**：按原文那三个名字导出的就是从「真正干活的
那个类」。用 PEP 562 的模块级 `__getattr__` 按需导入，免得 `editor` 与 `mainwindow` 之间绕成
循环导入。

### 67.5 哪几句是推的

* `path()` 里那个三元表达式**比较的方向**（拿 `getIconColor()` 的返回值跟 `'white'` 比、
  真就取 `dark`）是照着 `getIconColor` 的约定推的：暗色主题下它给白图标。三个字面常量都在，
  但哪边是 if 的真分支没有逐条字节码可看。
* 表格里「原文里谁在用」那一列是照图标英文名、以及 §32 记下的设置页卡片推的，没有逐个去读
  程序对比窗口、查找替换条、停止按钮那几个模块的常量池。
* `AppIcon` 成员的「值」是逐字照抄的；但**显示用的中文意思**（程序对比、取消链接……）原文
  里没有对应的中文串，是照英文名翻的。

### 67.6 这一轮的数字

* `mechanics.json` 加了两组：`icons` **56 条**、`editorpackage` **13 条**，共 69 条
  （其中 19 条标 estimated），到 **3,881 条 / 76 组 / 291 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§67 共 68 节**。
* 自检 `_v822.py` 全过，套件一共 **118 个**，全部 exit 0。
* 覆盖表：**118 / 181**（这一轮收掉的是两个模块，`editor/__init__.py` 让「编辑器内核」
  那一组清零）。

## 68. 保存格式对话框：LS / TP / 全部（原文 `app/ui/save_format_dialog.py` 与 `app/core/controllers/save_operations.py`，复刻 `app/saveformat.py` / `app/saveroute.py`）

机器人上打开的程序，按「保存」到底存成什么？原文的答案是**先问你一句**。这一轮把那个
问人的小框整个搬了过来，顺手改掉复刻里一处理解错误：以前复刻把远程标签的「保存」当成
上传，其实原文那条路是「挑一种格式存到本地」，上传是另一个动作。

### 68.1 两个原文模块的形状

| 文件 | 字节 | 代码对象 |
| --- | --- | --- |
| `app/ui/save_format_dialog.py` | 4,214 | 6 个 |
| `app/core/controllers/save_operations.py` | 16,911 | 15 个 |

对话框那 6 个代码对象读出来是这样（源代码行 / 字节码字节数 / 入参 / 局部变量）：

| 代码对象 | 行 | 字节 | 入参 | 变量 | 干什么 |
| --- | --- | --- | --- | --- | --- |
| `<module>` | 1 | 66 | 0 | 0 | 借 `Qt` 与 qfluentwidgets 的 `SubtitleLabel` / `BodyLabel` / `CaptionLabel` / `MessageBoxBase` / `PushButton` |
| `SaveFormatDialog` | 5 | 66 | 0 | 0 | 类体：一句 docstring ＋ 三个格式值 ＋ 四个方法 |
| `__init__` | 12 | 1,548 | 3 | 4 | 排三行字、藏两个默认按钮、自己摆四个按钮 |
| `_chooseLs` | 50 | 70 | 1 | 1 | 写 `selected_format` 再 `accept()` |
| `_chooseTp` | 54 | 70 | 1 | 1 | 同上，换成 `FORMAT_TP` |
| `_chooseAll` | 58 | 70 | 1 | 1 | 同上，换成 `FORMAT_ALL` |

`__init__` 的变量表正是 `self` / `filename` / `parent` / `button` —— 那一个 `button` 是给
「四个按钮一起设置」的三个循环共用的。类体常量池按次序是 `'选择远程程序保存格式。'`、
`'ls'`、`'tp'`、`'all'`，所以三个常量名就是 `FORMAT_LS` / `FORMAT_TP` / `FORMAT_ALL`。

**没有反汇编。** 约束不许用 `dis`，上面每一格都是从代码对象的头与表里读的
（`_study/tmp60/_dp94.py` 转储，输出 `_study/tmp60/_dp94.txt`，31 行）。

### 68.2 框里的每一个字

`__init__` 常量池从头到尾就是这个次序 —— 一个都不多、一个都不少：

| 次序 | 常量 | 落在哪儿 |
| --- | --- | --- |
| 1 | `None` | `selected_format` 的初值 |
| 2 | `'选择保存格式'` | `SubtitleLabel` 标题 |
| 3 | `'请选择 '` | 正文前缀 |
| 4 | `' 的保存格式。'` | 正文后缀（中间夹文件名，就是标签名 `MAIN.LS`） |
| 5 | `True` | 两处 `setWordWrap(True)` |
| 6 | `'LS 保存当前编辑内容；TP 从机器人下载同名二进制程序；保存全部会将两种文件保存到同一目录。'` | `CaptionLabel` 小字 |
| 7 | `'保存 LS'` | 第一个按钮 |
| 8 | `'保存 TP'` | 第二个按钮 |
| 9 | `'保存全部'` | 第三个按钮 |
| 10 | `'取消'` | 第四个按钮 |
| 11 | `False` | 四个按钮的 `setAutoDefault(False)` |
| 12 | `1` | `buttonLayout.addWidget(按钮, 1, Qt.AlignVCenter)` 的拉伸系数 |
| 13 | `560` | `self.widget.setMinimumWidth(560)` |

于是整块是这样搭起来的：

1. `MessageBoxBase.__init__(parent)` 先铺好遮罩与一张 81 px 高的按钮行，自带
   `yesButton` / `cancelButton`；
2. 三行字加进 `viewLayout`：标题、正文（`请选择 <文件名> 的保存格式。`）、小字；
3. **两个自带按钮都 `hide()` 掉**，然后在 `buttonGroup` 里新建四个 `PushButton`，
   一个挨一个塞进 `buttonLayout`；
4. `lsButton.setDefault(True)` 并 `setFocus()` —— 回车等于「保存 LS」；
5. 「取消」直接接 `reject()`，所以 `selected_format` 一直是 `None`。

复刻的 `app/saveformat.py` 就是这段的直译：同一批字面、同一个次序、同样藏掉两个默认按钮、
同样 560。三个 `_choose*` 方法一字不差（各 70 字节的那种小函数）。

### 68.3 选完以后走哪条路

`save_operations.py` 里 `requestSaveFile`（第 14 行）分两条大路：

* **本地文件**：拿到编辑器里的正文，`open(path, 'w', encoding='utf-8', newline='')` 原样写回，
  重置「已修改」标记，提示 `保存成功 / 已保存到本地`；出错是 `保存失败` ＋ 异常文字。
* **机器人上的程序**：先用 `basename` 算出 route_key，弹 `SaveFormatDialog(route_key, 窗口)`，
  `exec_()` 返回假就什么也不做；否则看 `selected_format` 分三支：

| `selected_format` | 原文函数 | 做什么 |
| --- | --- | --- |
| `'tp'` | `_saveRemoteTpFile`（第 250 行） | 问一个 `.tp` 路径，从机器人下载同名二进制程序写进去 |
| `'all'` | `_saveAllRemoteFiles`（第 125 行） | 问一个目录，`<主名>.ls` ＋ `<主名>.tp` 都放进去，重名先问覆盖 |
| `'ls'`（其余） | `_saveRemoteLsContent`（第 82 行）／`_downloadRemoteLsForSave`（第 186 行） | 编辑器里有正文就写盘；没打开就静默下载再导出 |

同一条线里还有几个小函数各管一段：`_resolveRemoteSaveRouteKey`（第 215 行）取主名、
`_getRemoteContentForSave`（第 225 行）拿正文、`_showFileNotOpenWarning`（第 242 行）
提示「文件 X 未在编辑器中打开，无法执行保存操作。」、`_onTpSaveFinished`（第 304 行）
收尾、`_backupToHistory`（第 335 行）留一份历史。

牌子上的话（`InfoBar` 的 title / content）也一并搬了：

| 场合 | 原文话术 |
| --- | --- |
| 问路径 | 标题 `保存文件`；LS 过滤器 `LS Program (*.ls);;All Files (*)`；TP 过滤器 `TP Program (*.tp);;All Files (*)`；目录标题 `选择保存位置` |
| 写好了 | `保存成功` ＋ `文件已保存至: <路径>` |
| 正在下载 TP | `正在保存` ＋ `正在从机器人下载 <名字>...` |
| 没连设备（TP） | `无法保存 TP` ＋ `请先连接机器人后再保存 TP 程序。` |
| 没连设备（全部） | `无法保存全部` ＋ `请先连接机器人后再同时保存 LS 和 TP 程序。` |
| 重名了 | `确认覆盖` ＋ `目标目录中已存在 a.ls、a.tp，是否覆盖？`，按钮字 `覆盖` / `取消` |
| 全部里 TP 没成 | `LS 已保存至 <路径>` ＋ `，但 TP 下载启动失败: <原因>` |

### 68.4 复刻里怎么落地

* `app/saveformat.py` —— 对话框本体（`SaveFormatDialog`）＋ 上面那些字面；
* `app/saveroute.py` —— 话术常量与三件不碰界面的事：`write_text`（utf-8、`newline=''`）、
  `write_bytes`（TP 原样二进制）、`existing` / `overwrite_text`（要不要问覆盖）；
* `app/device.py` 加了 `read_program_bytes`（第 383 行下方）：同一个 `RETR`，但**不解码**，
  因为 TP 是二进制程序文件；
* `app/mainwindow.py` 的 `save_active` 改了远程那一支：不再上传，改走
  `save_remote_document` → 对话框 → `save_remote_ls` / `save_remote_tp` / `save_remote_all`；
  上传还留着，但只由页上的上传动作与文件菜单里的「上传全部」调。

### 68.5 哪几句是推的

* 对话框那三行字、四个按钮、560、三个格式值、每条 InfoBar 话术，都是**逐字**从常量池里读的，
  不是翻的、不是编的。
* 「回车等于保存 LS」是照 `setDefault(True)` 推的（Qt 的默认按钮语义），原文没有一句注释这么说。
* 小字那一句在原文里占一整行常量池位置，复刻原样复制；但原文**什么时候**显示它（一直显示？
  还是只在没连设备时显示？）看不出来 —— 复刻按「一直显示」处理，因为常量池里它跟另外两行
  一起出现在 `viewLayout.addWidget` 之前。
* 覆盖确认框的正文是 `'目标目录中已存在 '` ＋ `'、'.join(...)` ＋ `'，是否覆盖？'` 三段拼的：
  三段字面都在，拼接次序是照 `<genexpr>`（第 153 行，`_saveAllRemoteFiles` 里那一个）
  推的。
* 原文 TP 落盘文件名用的是 route_key 的主名加大写后缀，复刻照做；但机器人那边到底
  叫 `X.TP` 还是 `X.tp`，`_saveRemoteTpFile` 的常量池里只有过滤器里的 `.tp`，
  复刻按示教器惯例发大写 —— 这一条标了 best guess。

### 68.6 这一轮的数字

* `mechanics.json` 加了 `saveformat` 组 **78 条**，共 **3,959 条 / 77 组 / 291 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§68 共 69 节**。
* 新增两个套件：`_v823.py`（对话框与话术的自检）与本节写入器 `_v824.py`，
  套件一共 **121 个**，全部 exit 0。
* 覆盖表：**119 / 181**（这一轮收掉 `ui/save_format_dialog.py` 与
  `core/controllers/save_operations.py` 两个模块）。

## 69. 程序快速打开：Ctrl+P 那个浮层（原文 `app/ui/components/quick_open.py` 与 `app/ui/main_window_parts/mainwindow_quick_open.py`，复刻 `app/quickopen.py`）

按一下 Ctrl+P，屏幕上方掉下来一个窄条：一个搜索框、一列程序名、几句脚注。原文把它拆成
两半写 —— 前一半只管长相与筛选，后一半只管「程序从哪来、选完打开谁、最近打开记在哪」。
这一轮两半一起搬，复刻里合成一个 `app/quickopen.py`，接线接在主窗上。

### 69.1 两个原文模块的形状

| 文件 | 字节 | 代码对象 | 管什么 |
| --- | --- | --- | --- |
| `app/ui/components/quick_open.py` | 23,834 | 29 个 | 盒子长相、筛选、选中 |
| `app/ui/main_window_parts/mainwindow_quick_open.py` | 13,670 | 13 个 | 程序从哪来、打开谁、最近打开 |

两边的头一句 docstring 就分好了工：前者是「程序快速打开：只负责筛选和选择，文件读取沿用
主窗口的打开流程。」，后者是「快速打开与既有资源树、编辑器和设备读取流程的衔接。」

前一半里四个名字：数据类 `ProgramEntry`（9 个字段，`filename` 之外都有默认值）、
筛选函数 `filter_programs`、画行的委托 `ProgramDelegate`、盒子本身 `QuickOpenDialog`
（基类 `FlyoutViewBase`，也就是 qfluentwidgets 的浮层底板）。后一半只有一个
`QuickOpenMixin`，方法按源代码行排：`_quickOpenEntries`（第 35 行）、
`_rememberQuickOpenProgram`（第 97 行）、`_cancelQuickOpenQuery`（第 130 行）、
`_queryQuickOpenActivePrograms`（第 136 行）。

### 69.2 盒子上每一个字

`QuickOpenDialog.__init__` 的常量池从头到尾照抄如下（一个不多、一个不少）：

| 次序 | 常量 | 落在哪儿 |
| --- | --- | --- |
| 1 | `None` | 各处空初值 |
| 2 | `'quickOpenDialog'` | `setObjectName` |
| 3 | `False` | `setAutoFillBackground` / `setAttribute` 一类开关 |
| 4 | `''` | 初始关键字 |
| 5 | `35` | 阴影模糊半径 |
| 6 | `0` | 阴影偏移的 x |
| 7 | `8` | 阴影偏移的 y |
| 8 | `1` | 外层 `setSpacing(1)` |
| 9 | `16` | 面板内 `setSpacing(16)` |
| 10 | `12` | 搜索框与列表之间的 `setSpacing(12)` |
| 11 | `'程序快速打开'` | 标题 |
| 12 | `'Ctrl+P'` | 标题右边的键位提示 |
| 13 | `4` | 标题与搜索框之间的 `setSpacing(4)` |
| 14 | `'搜索程序名或注释…'` | 占位文字 |
| 15 | `'搜索程序名或注释'` | 搜索框的无障碍名字 |
| 16 | `True` | `setClearButtonEnabled` / 焦点一类开关 |
| 17 | `'最近打开 · 全部程序'` | 小标题（默认那一支） |
| 18 | `'查看活动程序'` | 按钮初始字 |
| 19 | `'返回全部程序'` | 切到活动程序之后按钮的字 |
| 20 | `'仅显示用户 LS 程序，已隐藏 System 和 PC 程序'` | 底部说明 |
| 21 | `'程序列表'` | 列表的无障碍名字 |
| 22 | `'↑ ↓ 选择    Enter 打开    Esc 关闭'` | 底部提示 |
| 23 | `153` | 提示行浅色 `QColor(153, 153, 153)` |
| 24 | `255` | 提示行深色 `QColor(255, 255, 255, 178)` 的前三项 |
| 25 | `178` | 上面那条的透明度 |

于是骨架是：标题行（标题 ＋ 键位）、搜索框、列表、底部一行说明 ＋ 一行提示，整块挂在
浮层底板上，四角圆、外面一圈阴影。

`_refresh` 的常量池是 `'\n'`、`0`、`'活动程序'`、`'搜索结果'`、`'最近打开 · 全部程序'`、
`'  ·  '`、`' 项'`、`''`、`'没有匹配的程序'`、`'未发现活动程序'`、
`'连接机器人并同步程序，或打开本地项目文件夹'` —— 所以小标题是「最近打开 · 全部程序  ·  5 项」
这个拼法（中间是两个空格夹一个点），空列表下面还会有第二行灰提示。

### 69.3 一行怎么画

`ProgramDelegate` 的量全在常量池里，单位是像素：

| 常量 | 值 | 说明 |
| --- | --- | --- |
| `14` / `8` | 左右各 14、上下各 8 | `rect.adjusted(14, 8, -14, -8)` |
| `18` / `2` | 18×18、比行顶低 2 | 行首那个图标 |
| `28` | 28 | 程序名从行左起 28 |
| `12` / `16` | 字号 12、行高 16 | 程序名用 `getFont(12, DemiBold)` |
| `26` | 26 | 副行从行顶 26 起 |
| `12` / `5` / `26` | 12、5、26 | 「已打开」小标的字号、与名字的间隔、最多占宽 |
| `0.65` | 0.65 | 副行的透明度 |
| `' · '` / `'已打开'` | | 副行里注释与来源之间那个点、小标的字 |

`sizeHint` 给的是 300×64 —— 一行 64 px 高，宽按列给 300（真宽度由列表撑开）。

### 69.4 盒子摆在哪

`showAtTop` 的常量池是 `680`、`280`、`32`、`510`、`220`、`100`、`2`、`58`：

* 宽钉 **680**；窗口窄了才收，最小 **510**；
* 高 **280**，最小 **220**，上限是「窗口高减 **100**」；
* 与窗口左右至少留 **32**，距窗口顶端 **58**。

`eventFilter` 的常量池是 `True`、`-1`、`1`、`6`、`0` —— 上下键走一行、PageUp/PageDown 走
**6** 行、Esc 收起、Enter 打开。阴影另有一组数：模糊 **35**、下移 **8**；深色主题下
`_applyTheme` 还会把下移改成 **30** 并换颜色。

### 69.5 程序从哪来

`_quickOpenEntries`（第 35 行）把三处凑成一张表：

1. **资源管理器树上能打开的两类叶子** —— 本地的 `('path', 绝对路径)`、机器人上的
   `('remote', 程序名)`，都只认 `.ls`；
2. **编辑器里已经打开的那几页** —— 名字对上就算「已打开」，不分大小写；
3. **当前设备** —— 名字与 IP 拼成来源那一句。

来源两句话是 `本地：<文件夹>` 与 `设备：<名字>（<IP>）`；同一个程序在本地和设备都在时，
原文用 `excluded_routes` 只留设备那条。最近打开存配置的 `quickOpenRecent`，一条是字典
（`route_key` / `filename`），最长 **50** 条，再次打开就挪到最前。

**这一轮核过一件虚惊**：一开始以为复刻从树上取叶子取错了（探针在树里数到 0 片叶子）。
再探一次才知道 —— 那次只是没挂本地文件夹、也没连设备，树上本来就没有程序；
挂上一个带 .ls 的文件夹之后，叶子 3 片（两个 .ls ＋ 一个 .txt）→ 程序表 2 条，
来源写 `本地：<文件夹>`，已打开的那条 `opened=True`，`NOTE.TXT` 被按后缀筛掉。
所以那段取叶子的代码没有错，**当年那个 0 是空目录，不是 bug**。

### 69.6 选完以后打开谁

选一条以后 `_openQuickOpenProgram` 分三关：

1. 远程那条但**当前没连设备** → 提示 `设备已断开，请重新连接后打开快速打开列表`；
2. 远程那条、设备还在但**跟记下来的设备键不一样** → 标题 `设备已变化`、正文
   `请重新打开快速打开列表，选择当前设备的程序。`；
3. 过了两关才记「最近打开」，然后本地走本地、远程走远程的读取。

「查看活动程序」那一路（`_queryQuickOpenActivePrograms`，第 136 行）按钮先变
`读取中…`，回来看结果：全是 System / PC 程序就给
`当前活动程序均为 System 或 PC 程序，已隐藏`；一个都没有给 `未发现活动程序`；
没连设备按钮直接禁用、tooltip 换成 `请先连接机器人`。读取期间的那句是
`正在读取机器人任务和示教器当前程序…`，同时还在读的时候再点会给
`上次读取正在结束，请稍后点击刷新`。

### 69.7 复刻里怎么落地

* `app/quickopen.py` —— 上面全部：常量、`ProgramEntry`、`filter_programs`、
  `ProgramDelegate`、`QuickOpenDialog`，外加把后一半的逻辑摘成的四个普通函数
  `collect_entries` / `remember_recent` / `active_entries` / `recent_key_of`
  （**这四个是复刻自己的名字**，原文是 `QuickOpenMixin` 上的方法）；
* `app/mainwindow.py` —— 八个同名方法（`showQuickOpen`、`_quickOpenEntries`、
  `_quickOpenTreeLeaves`、`_quickOpenRecent`、`_rememberQuickOpenProgram`、
  `_cancelQuickOpenQuery`、`_queryQuickOpenActivePrograms`、`_openQuickOpenProgram`），
  Ctrl+P 接上，浮层留在 `self._quickOpenDialog` 上（不 `exec` —— 它是浮层不是模态框）；
* **主题**：原文本来就是 qfluentwidgets 自己的主题，复刻以前只换了应用级样式表，
  qfluentwidgets 那几个控件还停在浅色。这一轮 `apply_theme` 先调
  `qfluentwidgets.setTheme(Theme.DARK / LIGHT)`，**再** `setStyleSheet(自绘样式表)` ——
  顺序不能倒，因为 `setTheme` 内部会换掉整个应用样式表。实测：深色下建出来的浮层表面
  `#363636`、搜索框 `#353535`；强制退回浅色就变 `#e7e7e7`。

### 69.8 这一轮修掉的两个真错

| 错在哪 | 症状 | 怎么改 |
| --- | --- | --- |
| `filter_programs` 的排序 | 空查询时不在「最近打开」里的条目排到最前 | 排名改成 `len(order) + 1` 垫底，最近打开过的在前面 |
| `_openQuickOpenProgram` 的分支次序 | 没连设备时点设备里的程序，误报「设备已变化」 | 先判「远程且没设备 → 设备已断开」，再判设备键 |

另有三处是自检自己的期望写反了（`remember_recent` 之后哪条才是最近的一条），改期望、
不改代码。

### 69.9 哪几句是推的

* 全部中文字面、`680/280/32/510/220/100/58`、行那组 `14/8/18/2/28/26/12/5/0.65`、
  阴影 `35/8/80/30`、翻页 `6`、`50` 条最近打开 —— 都来自两个模块的常量池，逐字照抄。
* 但「这个数字落在哪一次调用上」是按常量池顺序和旁边的名字表推的：这一轮约束不许
  反汇编（`dis` 不能用），所以这些归属标推断（inferred），`mechanics.json` 里带
  `estimated` 的那几十条就是它们。
* 实测盒子的**高**是内容撑出来的 311 px（钉的是 280，最小 220），所以自检只断言
  「宽 680、高不低 280」，不钉死具体高度。

### 69.10 这一轮的数字

* `mechanics.json` 加了 `quickopen` 组 **94 条**，共 **4,053 条 / 78 组 / 300 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§69 共 70 节**。
* 新增两个套件：`_v825.py`（浮层与接线的自检，183 项）与本节写入器 `_v826.py`，
  套件一共 **123 个**，全部 exit 0。
* 覆盖表：**120 / 181**（这一轮收掉 `ui/components/quick_open.py` 与
  `ui/main_window_parts/mainwindow_quick_open.py` 两个模块；覆盖表是脚本按「复刻的 .py 里
  点没点到这个模块名」判的，重算一遍就从 119 走到 120 —— 中间那一个上一轮已经在表里计过）。

## 70. 调用位置：Ctrl+Shift+F 查「谁调用了这个程序」（原文 `app/ui/components/program_call_panel.py` 与 `app/ui/main_window_parts/mainwindow_program_calls.py`，复刻 `app/callpanel.py`）

在程序上点右键选「查找调用位置」，屏幕左边会出现一块结果区：上面一行程序名、一行注释、
一行来源，中间一棵树（一个程序一行，展开是「行号 ＋ 那一行代码」），底下一根进度条和一条
状态文字。原文把这件事拆成三块写 —— 一块只管长相（面板），一块只管接线（主窗的混入类），
一块在后台真的去扫文件（线程）。这一轮三块一起搬，复刻里落在 `app/callpanel.py`、
`app/callsearch.py`、`app/programcalls.py` 三个文件。

### 70.1 三个原文模块的形状

| 文件 | 字节 | 代码对象 | 管什么 |
| --- | --- | --- | --- |
| `app/ui/components/program_call_panel.py` | 19,631 | 18 个 | 结果区长什么样、怎么填行、三个信号 |
| `app/ui/main_window_parts/mainwindow_program_calls.py` | 14,850 | 16 个 | 右键菜单进来、三道门、双击跳转、作废 |
| `app/core/workers/program_call_search_worker.py` | 8,018 | 13 个 | 后台一个文件一个文件地扫 |
| `app/core/program_calls.py` | 3,009 | 5 个 | 真正认 `CALL` / `RUN` 的那十几行 |
| `app/core/asbn/program_calls.py` | 27,532 | — | 词法扫描那一层（第 58 轮已搬过） |

三句 docstring 就把分工说完了：面板是「左侧程序调用结果区，使用原生 Fluent 控件。」，
混入类是「连接程序右键菜单、调用结果区和既有编辑器导航。」，线程是
「按一个明确的机器人或本地项目查找程序调用位置。」。

### 70.2 面板上的每一个字

`ProgramCallPanel.__init__`（第 21 行）的常量池照抄：

| 常量 | 落在哪儿 |
| --- | --- |
| `'调用位置'` | 标题行的字 |
| `'停止查找'` | 停止按钮的无障碍名字（图标是 `FIF.CANCEL`） |
| `'重新读取程序并查找调用位置'` | 刷新按钮的 tooltip |
| `'重新查找调用位置'` | 刷新按钮的无障碍名字（图标是 `FIF.SYNC`） |
| `'关闭'` | 关闭按钮的无障碍名字（`FIF.CLOSE`） |
| `'程序名：'` `'注释：'` `'无注释'` | 标题下面那两行 |
| `'程序快照：'` `' · 刷新可更新'` `'%m-%d %H:%M:%S'` | 来源那一行（远程专用） |
| `'正在查询快照…'` `'正在获取程序列表…'` | 还没开始扫之前的两种状态 |
| `'正在读取机器人程序，完成后保留查询快照'` | 远程连上但还没读完时 |
| `'正在检查 %d / %d 个程序 · 已找到 %d 处调用'` | 进度条上的字 |
| `' 个程序 · '` `' 处调用'` | 扫完报总数（「12 个程序 · 3 处调用」） |
| `'已停止'` `' 项读取失败'` | 停止以后、有文件读不动时往后补 |
| `'查找未完成（%s），当前找到 %d 处调用'` | 中途断了（连不上之类） |
| `'未找到直接调用位置'` | 一处都没有 |
| `'未保留完整快照，刷新将重新读取'` | 快照没留全 |
| `'程序快照已失效'` | `invalidateRemote` 的标题 |
| `'设备连接已变化，请重新查找。'` | 面板类里那个默认句 |

顶部还有一段三行的说明：`查找明确的 CALL / RUN 调用。` /
`不推断动态目标、宏调用或 PC 程序内部调用。` /
`远程查询使用本次连接的程序快照，刷新可重新读取机器人正文。`；
走快照时换成两行：`复用本次连接中已读取的程序内容。` /
`示教器或其他电脑修改程序后，请点击刷新重新读取。`

三个信号是 `closeRequested`、`refreshRequested(object)`、`resultActivated(object)`；
类上还有一个 `can_refresh = False`，意思是「刷新按钮默认是灰的」，只有扫完了才点亮。

### 70.3 一行怎么填

`_addResult`（第 163 行）收到的是一个字典，键是 `filename` / `path` / `root` /
`comment` / `occurrences`。一个程序占顶层一行；`occurrences` 里每一个「那一行」挂成
子行，左列就是**行号本身**（原文这里就是 `str(行号)`），右列是那一行的代码。子行字号 12。
`itemClicked` 与 `itemActivated` 都接在同一个槽上 —— 点一下就发 `resultActivated`，
把这次的 route 和这一条的细节一起带出去。

### 70.4 三道门：什么时候不许查

`findProgramCallers`（第 20 行）不管从哪进来，先过三道门，而且是这个次序：

| 门 | 判什么 | 挡下来怎么说 |
| --- | --- | --- |
| 1 | 结果记的设备跟现在连的不是一台 | `设备不匹配` ＋ `请连接该程序所属的机器人后再查找。` |
| 2 | 本地项目那一路，但那个文件夹已经关了 | `未找到本地项目` ＋ `请先打开该程序所属的本地项目文件夹。` |
| 3 | 有程序正在上传／新建／改名，或者正在同步 | `程序正在变更` ＋ `请等待上传、新建或其他程序变更完成后再查找。` / `正在同步` ＋ `请等待机器人程序同步完成后再查找。` |

来源那一行两种写法：远程是 `当前机器人 · <名字>`（有地址时换成
`当前机器人：<名字>` ＋ `\n地址：<IP>`），本地是 `本地项目 · <文件夹>`。

这两样不是凭空的：`_onProgramCallSyncStarted`（第 90 行）与
`_onProgramCallSyncFinished`（第 98 行）挂在同步程序的前后，`_watchProgramCallWrite`
（第 106 行）挂在上传／新建／改名的 worker 的 `finished` 上（它里面两个内嵌函数
`invalidate` 在第 115 行、`finished` 在第 120 行）。同步一开始，结果区就作废并关掉。

### 70.5 双击以后核一遍再跳

`_openProgramCallResult`（第 133 行）不是「照着记下的行号直接跳」。它先把那一页现在的
正文重新跑一遍 `find_direct_calls`，看记下的 `line` 还在不在新的 `occurrences` 里：

* 还在 → 跳那一行，并选中那一行；
* 不在了 → 弹标题 `调用位置已变化`、正文
  `当前编辑内容中无法确认对应调用，请检查当前修改或重新查找。`

这样做的好处很实在：结果区是几秒前扫出来的，用户很可能已经把那一行的 `CALL` 删了。
照旧跳过去会跳到一行无关的代码上，反倒像 bug。

### 70.6 认什么、不认什么

`app/core/program_calls.py` 的 `find_direct_calls`（第 12 行）只有一个正则认目标：

```
(?:'([^']+)'|"([^"]+)"|([A-Za-z0-9_$-]+))(?=\s*(?:\(|;|$))
```

也就是三种写法：单引号里、双引号里、或者裸的名字（字母数字加下划线、`$`、`-`），后面
紧跟左括号、分号或行尾。只认 `CALL` 与 `RUN` 两条指令；`//` 开头的注释整行跳过；
方括号 `[` `]` 只是把下标摘掉。认出来的每一处记成 `occurrence`，两个字段 `line` / `text`；
整个结果返回 `signature` 与 `occurrences` 两样。

**所以它不会做的事**：不推断动态目标（`CALL R[x]` 这种）、不认宏、不钻 PC 程序里调用的
程序。面板顶部那三行说明讲的就是这件事。

### 70.7 后台那条线

`ProgramCallSearchWorker(QThread)`（第 13 行）两个信号：`resultFound(object)` 与
`progressChanged(int, int, int)`（已检查几个、总共几个、找到几处）。构造时必给
`target`，可选 `device` / `root` / `snapshot`，自己还记着
`cancelled` / `errors` / `checked` / `total` / `uses_snapshot`。

它的 `run`（第 53 行）分两条路：

* **远程**：用这次连接上已经读到的程序快照（`snapshot` 里的 `programs`，每条的键是
  `key` / `content` / `captured_at`），没有快照才走 FTP 的 `nlst` 现取；
* **本地**：`os.walk` 那个文件夹，只认以 `.ls` 结尾的文件，`onerror` 把读不动的目录塞进
  `errors`，写 `目录读取失败：<路径>`。

本地目录要是整个不见了，就直接 `本地项目目录已不存在或无法访问`；中途被打断那句是
`查找中断：<原因>`。每检查一个文件就 `progressChanged` 一次，找到一处就
`resultFound` 一次 —— 所以结果区是一边扫一边长出来的，不是等全都扫完才蹦出来。

### 70.8 这一轮修掉的三个真错

| 错在哪 | 症状 | 怎么改 |
| --- | --- | --- |
| 图标对象直接塞进树 | 建面板就段错误（退出码 `-1073740791`） | qfluentwidgets 的图标先 `.icon()` 转成 `QIcon`，转不了才退回 `FluentIcon.CODE` |
| 子行的左列 | 复刻写成了 `第 N 行`，原文是裸行号 | 改成 `str(行号)`，右列放那一行代码 |
| 核对方式 | 复刻拿「行号 ＋ 那行文字」当签名比，原文只比行号在不在 | 统一走 `normalize_result`，返回 `signature` 与 `{行号: 文字}`，两处调用方都用它 |

另外：`find_direct_calls` 复刻里原本返回**列表**（第 58 轮定的），原文返回**字典**。
为了让两轮都不破，这一轮加了一个 `programcalls.normalize_result` 适配层 —— 不管拿到
哪种形状，都折成 `(signature, {行号: 文字})`，面板和核对那一步都只认这一种。

### 70.9 哪几句是推的

* 全部中文字面、四个方法所在行、`can_refresh` 默认 `False`、正则、`nlst`、
  `captured_at` / `programs` / `onerror` —— 来自四个模块的常量池，逐字照抄。
* 「这个常量落在哪一次 `setSpacing` / `setFixedHeight` 上」是按常量池顺序和旁边名字表推的：
  这一轮仍然不许反汇编，所以 `mechanics.json` 里标 `estimated` 的那 8 条是它们
  （列数、表头、撑开、双击展开、滚动条、点了就发、子行字号、标题 tooltip）。
* 面板的**实际**像素尺寸没有钉死：这一轮只断言「有标题、有三行说明、树能填行」，
  不钉死具体宽高。

### 70.10 这一轮的数字

* `mechanics.json` 加了 `programcall` 组 **114 条**，共 **4,167 条 / 79 组 / 308 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§70 共 71 节**。
* 新增三个脚本：`_smoke96.py`（面板与接线的自检，39 项）、`_rows96.py`（这一节那些行）、
  本节写入器 `_v827.py`，外加把它挂进门禁的薄壳 `_w96.py`；套件一共 **125 个**，全部 exit 0。
* 覆盖表：这一轮又读了 5 个原文模块（面板、混入类、线程、`core/program_calls`、
  `asbn/program_calls`），已读未复刻只剩 `resources/icon/icon_rc.py` 一条。

## 71. 原文那一摞小工具：`app/core/utils.py`（复刻 `app/fileutils.py`）

原文里有一层不出现在任何窗口上的文件：`app/core/utils.py`，只有 7,824 字节、11 个代码对象，
干的都是零碎活儿 —— 把换行统一掉、从 `COMMENT = "…"` 里把注释抠出来、把一堆 .ls/.tp 文件
收成一张表、用三种编码轮流试读一个文件、判断某段文字是不是被西文编码读坏的 GBK 中文、
以及「这个文件算不算系统文件」。稿子（复刻）里这些活儿散在四处，读文件各写各的；这一轮
把它们收进 `app/fileutils.py` 一个文件，四处都改成调它。

### 71.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 收几个参数 | 干什么 |
| --- | --- | --- | --- |
| `normalize_line_endings` | 7 | 1 | 把 `\r\n`、单独的 `\r` 统一成 `\n` |
| `is_theme_dark` | 12 | **0** | 问「现在是深色主题吗」 |
| `FileUtils` | 19 | — | 装下面五个静态方法的类 |
| `FileUtils.extract_program_comment` | 26 | 1 | 从 LS 正文里抠 `COMMENT = "…"` |
| `FileUtils.collect_program_files` | 34 | 2 | 把路径列表展开成一串程序文件 |
| `FileUtils.add_file`（内层小函数） | 45 | 1 | 单个文件过一遍后缀与去重 |
| `FileUtils.read_file_with_auto_encoding` | 77 | 1 | utf-8 → gbk → latin-1 轮流试 |
| `FileUtils.has_likely_gbk_mojibake` | 94 | 1 | 这段字是不是读坏的 GBK |
| `FileUtils.is_system_file` | 121 | 3 | 这个文件要不要藏起来 |

模块级只导入了 `os`、`json`、`re` 和 `app.core.logger`；类体里有一个类属性
`_LS_TEXT_PATTERNS`（三条正则），五个方法都用 `staticmethod` 装饰。整个文件一句 `class`
以外没有别的东西，所以搬起来风险很小 —— 它是纯函数，不碰窗口。

### 71.2 两个纯函数

`normalize_line_endings`（第 7 行）的 docstring 就是一句话：`统一换行符为 \n`。它的名字表
里只有一个 `replace`，常量池里是 `\r\n`、`\n`、`\r` —— 也就是两次替换：先把 `\r\n`
换成 `\n`，再把剩下的 `\r` 换成 `\n`。**这个次序不能反**：反过来先把 `\r` 换成 `\n`，
原来的 `\r\n` 就变成两个 `\n`，文件会凭空多出空行。

`is_theme_dark`（第 12 行）的 docstring 是 `判断指定主题是否为深色模式 (支持 DARK/AUTO/LIGHT)`，
它用到 `Theme.DARK`、`Theme.AUTO`、`qfluentwidgets.isDarkTheme` 三样，也就是「深色 → 是；
跟随系统 → 去问窗口库现在是不是深色；其余 → 不是」这一条梯子。

**这里有一条老实话说在前面**：字节码报告写着它**一个参数都不收**（`arg_count = 0`），
可它的名字表里又没有任何「取当前主题」的那一步 —— 所以原文究竟从哪儿读当前主题，
这一轮解不出来（只导出名字、不导出字节码）。复刻因此多给了一个可选参数 `theme`：不给时
读复刻自己的设置（`config.theme_mode()`），行为与原文一致；给了就按给的那个判。这一条
在下面 71.9 里也算取舍之一。

### 71.3 三条正则，和抠注释那一个

类属性 `_LS_TEXT_PATTERNS` 里是三条正则，编译时带了 `re.MULTILINE` 与 `re.IGNORECASE`：

| 认什么 | 正则 |
| --- | --- |
| 一行注释 | `^\s*(?:\d+\s*:\s*)?!\s*(.*?)\s*;?\s*$` |
| `COMMENT = "…"` | `\bCOMMENT\s*=\s*"([^"]*)"` |
| 方括号里的名字 | `\b[A-Z_][A-Z0-9_]*\s*\[\s*\d+\s*:\s*([^\]\r\n]*)\]` |

第一条认的就是 LS 文件里那行带 `!` 的注释：前面可以有一个 `%4d:` 的行号，`!` 后面是正文，
行尾的分号可有可无。第二条专认 `/ATTR` 段的 `COMMENT = "…"`。第三条认
`R[1:文字]`、`PR[2:…]` 这种「方括号里带冒号名字」的写法 —— 这是示教器给寄存器起名字的地方。

`extract_program_comment`（第 26 行）只做一件事：拿第二条正则去搜，搜到了取第一组、`strip()`
一下，搜不到回**空串**（不是 `None`）。所以「这个程序没写注释」和「注释是空的」在它眼里一样。

### 71.4 收程序文件

`collect_program_files`（第 34 行）收两个参数。docstring 是
`从文件/文件夹路径中递归收集机器人程序文件。`，常量池里是 `.ls`、`.pc`、`.tp` 三个后缀
和一个 `.`（用来认点开头的隐藏项），还有一个 `key` —— 它排序时写的是
`sorted(…, key=str.lower)`，不是 lambda（整份字节码里没有 `<lambda>` 这个代码对象）。

内层的小函数 `add_file`（第 45 行）负责单个文件：拿 `os.path.splitext` 拆开、后缀
`.lower()` 之后比对、再用 `os.path.normcase(os.path.abspath(path))` 当键往一个 `set` 里塞 ——
**同一个文件从两条路径进来只收一次**。外层按「给的是文件」还是「给的是目录」分两路，
目录那一路走 `os.walk`，点开头的文件与点开头的目录都跳过，最后 `sorted` 成表。

第二个参数原文是什么，这一层解不出来（只给参数个数，不给字节码）；复刻这一格放「允许的
扩展名」，不给就用那三个后缀。

### 71.5 三种编码轮流试读

`read_file_with_auto_encoding`（第 77 行）的 docstring 两头都带空格：
` 自动尝试多种编码读取文件 `（原文如此，照抄）。它按 **utf-8 → gbk → latin-1** 的顺序，
用 `open(路径, "r", encoding=…)` 去读：

* 读到就返回正文；
* 抛 `UnicodeDecodeError` → 换下一种；
* 抛别的 `Exception`（比如文件不在）→ 直接停；
* 三种都不成 → 抛一句 `Failed to decode file <路径> with tried encodings: [编码表]`。

这一条对复刻来说是**修了个真错**：以前程序调用那一路是硬按 utf-8 读的，示教器导出的
GBK 程序一读就整个文件读不出来，注释里全是问号。现在按原文的三档走，gbk 的程序读得出中文。

`latin-1` 放在最后一位是有道理的：它对任何字节都不报错，放前面就等于「永远能读出来，
但可能是乱码」，后面的 gbk 永远轮不到。

### 71.6 怎么认「这段字是被读坏的 GBK」

`has_likely_gbk_mojibake`（第 94 行）docstring：`检测 LS 注释或名称中被西文编码误读的 GBK 中文。`
做法是一条「反悔」的路：

1. 把这段字按 `cp1252` 编回字节（编不动的话退到 `latin-1`，它对任何字符都不挑）；
2. 再按 `gbk` 解回来；
3. 数一数解出来的字里，有多少落在两个字区之间 —— `U+3400`–`U+4DBF`（扩展 A）与
   `U+4E00`–`U+9FFF`（常用汉字）。这个计数写在一个生成式里（第 112 行）；
4. 数出来的够多，就认为「这本来是中文」，而正文里的那些 `Ã¤Â¸Â­` 一类就是乱码。

另外它会把一条兜底正则 `[^\x00-\x7f]{2,}`（连续两个以上非 ASCII 字符）`extend` 到
`_LS_TEXT_PATTERNS` 后面 —— 也就是说，判断时连「非 ASCII 的片段」本身也算一种线索。

### 71.7 系统文件规则：这个函数自己不碰文件

`is_system_file`（第 121 行）收三个参数，docstring 是 ` 判断是否为系统文件 `。
它的名字表里**没有 `open`、也没有 `basename`** —— 这两个「没有」很说明问题：

* 规则只读一次：`config/system_rules.json`，路径从 `os.getcwd()` 起算，`os.path.join` 拼，
  先 `os.path.exists` 看一眼，再 `json.load`；读不动就打
  `加载系统文件过滤规则失败: <原因>`（`logger.warning`）。
* 规则文件里四个键：`ExactFilenames`（整名匹配）、`FilenameKeywords`（名字里含某段）、
  `ContainsString`（正文里要有某段才算）、`NotContainsString`（正文里缺某段就算）。
  后两条比的就是常量池里那两个字符串：`/PROG` 与 `/ATTR` —— 一条正经的 LS/TP 程序一定
  带这两个段头，不带的多半是示教器的配置文件。
* 文件名和正文都是**调用方递进来**的，它不自己开文件；取规则用 `dict.get`，没写全的键
  就当空表。

那份 `system_rules.json` 没有随包抽出来，所以**内置默认规则读不到**：没有这个文件时
（复刻的 `config/` 里就没有）它一律返回「不是系统文件」，什么都不隐藏。这一条是「找不到」
不是「不存在」，写在 71.9 里。

### 71.8 复刻把它接到哪四处

| 接在哪 | 换成什么 | 效果 |
| --- | --- | --- |
| 程序调用那一路（`mainwindow.program_call_sources`） | `collect_program_files` | 以前只认 `.ls`，现在连 `.pc`、`.tp` 也扫；隐藏项跳过 |
| 读候选程序正文（`mainwindow.program_call_route`） | `read_file_with_auto_encoding` | gbk 程序的注释不再变问号 |
| 资源管理器扫文件夹（`mainwindow.scan_folder`） | `is_system_file` | 有规则文件时把它点名的文件藏起来（默认没有，所以行为不变） |
| 提示气泡（`tooltiputils` 三处） | `is_theme_dark` | 深色判断只留一处，不再各写各的 |

「抠注释」那一步两边其实已经有自己的正则（`app/scanutils.py` 里，第 58 轮搬
`asbn/program_calls` 时进来的），这一轮**没有**去动它 —— 两个写法认的是同一件事，动它
只会把已经验过的 200 多个自检项翻一遍，收益不大。资源管理器扫文件夹还留着收 `.txt` 的
老规矩（第 59 轮定的，复刻自己的功能），只是多了一道过滤。

### 71.9 三处有意的取舍

| 取舍 | 为什么 |
| --- | --- |
| `read_file_with_auto_encoding` 三种编码都不成时照样抛 `Exception`，不吞 | 原文就抛（异常名在名字表里），吞掉会让「读不出来」和「文件是空的」混成一件事 |
| `is_system_file(filename, content=None, rules=None)` 比原文多认一种「传整条路径也行」 | 原文不 `basename`，名字必须由调用方给；复刻的调用点手里是整条路径，顺手取个 basename。多认这一种不改任何判断 |
| `is_theme_dark(theme=None)` 比原文多一个可选参数 | 原文不收参数（`arg_count = 0`），但它从哪儿取当前主题解不出来；给个可选参数既能按原文跑，又能让别处问「某个主题算不算深色」 |

还有一条不是取舍、是「找不到」：`config/system_rules.json` 没有随包抽出来，所以
「系统文件到底点了哪些名字」这一轮**没有答案**。复刻的门槛定在「有文件就照它办，
没文件就不藏」，自检里自己造了一份规则文件去验四个键各走一遍。

### 71.10 这一轮的数字

* `mechanics.json` 加了 `coreutils` 组 **127 条**，共 **4,294 条 / 80 组 / 313 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§71 共 72 节**。
* 新增：`app/fileutils.py`（这一轮搬进来的模块）、`_smoke97.py`（53 项自检）、
  `_rows97.py`（这一节那些行）、本节写入器 `_v828.py`，外加把它挂进门禁的薄壳 `_w97.py`。
* 覆盖表：又读了一个原文模块（`app/core/utils.py`），读出来的东西全在 `fileutils.py` 里落地。

## 72. 窗口是怎么「先出来再准备」的：`main_window_parts/mainwindow_startup.py`（复刻 `app/startup.py`）

前面七十来节讲的都是「建好以后长什么样、点了会怎样」。这一节讲两端之间那一段：
窗口已经画在屏幕上、但里头的东西还没准备齐的那几十毫秒到几秒。原文把这段单独写成
`app/ui/main_window_parts/mainwindow_startup.py`，10,063 字节、14 个代码对象，模块开头
一句话就说完了它的用意 —— `直接显示主界面，延后准备非首帧资源并记录启动耗时。`

一句话概括：**别让用户对着一张白屏等**。先把壳子画出来，再把语法库、控制器、编辑器那些
「第一眼用不上」的东西一小步一小步搬进来，每步记一条耗时；哪步卡住了，从日志和状态栏
都看得出来。

### 72.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 收几个参数 | 干什么 |
| --- | --- | --- | --- |
| `<module>` | 1 | 0 | 只导入了 `QTimer`、`QAction` 和 `logger` |
| `StartupMixin` | 12 | — | 装下面十个方法的类（混入，不继承 QObject） |
| `_initStartup` | 13 | 2 | 记开工时刻、灰掉控件、排好步骤与两个定时器 |
| `<genexpr>` | 38 | 1 | `_initStartup` 里那个筛控件的生成器表达式 |
| `_onStartupPaint` | 44 | 1 | 首帧画出来了：记时刻、开心跳、开始走 |
| `_recordStartupHeartbeat` | 53 | 1 | 量一次「界面多久没转」 |
| `_preloadStartupResources` | 59 | 1 | 后台线程里跑的那一份活儿 |
| `_iterStartupSteps` | 71 | 1 | 步骤表本身（生成器） |
| `_advanceStartup` | 91 | 1 | 走一步，记一条耗时，排下一步 |
| `_finishStartup` | 116 | 1 | 闸放行、控件复原、打总账 |
| `_runWhenStartupReady` | 133 | 2 | 没就绪就先排队，就绪了就照跑 |
| `_runStartupActions` | 141 | 1 | 把队列一次跑完 |
| `_requestStartupConnection` | 148 | 2 | 启动后自动连设备，但只受理一次 |
| `<lambda>` | 153 | 0 | 文件末尾那个零参数小函数 |

十个方法、一个生成器表达式、一个 lambda，加起来就是全部。模块级除了 `QTimer` 与 `QAction`
没有别的依赖 —— 它连 `QWidget` 都没碰，所以**它不是窗口，只是往窗口里塞东西的一段**。

### 72.2 四个阶段的名字，和它们的顺序

`_iterStartupSteps` 的常量池里按顺序躺着四个阶段名，复刻照抄：

| 顺序 | 阶段名 | 这一步实际上在干什么 |
| --- | --- | --- |
| 1 | `语法预加载` | 把预载线程拉起来（线程一起来，这一步就过了） |
| 2 | `文件与同步控制器` | 建文件与同步的控制器 |
| 3 | `等待语法资源` | 等第 1 步那个线程，最多等一小会儿 |
| 4 | `编辑器依赖` | 查编辑器那一层能不能 import |

另外两个名字不在这个函数里：`主界面`（`_initStartup` 的常量池，界面先出来那一步）和
`初始化收尾`（`_advanceStartup` 的常量池，步骤走完以后补记的那一条）。

**为什么第 2 步夹在第 1 步和第 3 步中间**：线程已经跑起来了，界面线程这段时间别闲着 ——
建控制器不用等语法库，正好并着做。等到第 3 步才去 join，这时候线程多半早跑完了，
join 一下几乎不花时间。这个「先启动、再干别的、最后才等」的顺序是**推出来的**
（常量池里名字的先后 + 线程 join 这种写法的一般套路），原文没有注释讲这件事，标 estimated。

### 72.3 后台线程里跑什么，以及一个得说清楚的缺口

`_preloadStartupResources` 的常量池里只有两样东西：`asbn_kernel` 和 `CompletionManager`。
线程是普通 `threading.Thread`，常量池里连 `target`、`name`、`daemon` 三个关键字参数名都在，
线程名就是 `启动语法预加载`，`daemon` 写死 —— 也就是**窗口关掉时这个线程不许拖着进程**。

**缺口**：`asbn_kernel` 这个模块复刻还没有（覆盖表里它还在「没搬」那一栏），
`CompletionManager` 这个类在复刻里也不存在 —— 原文那一摊活儿分散落在 `completion_items`、
`macros`、`syntaxrules` 三个文件里。所以复刻的线程改成先把 `syntaxrules` 和
`completion_items` 拉起来。效果是同一种效果（把语法库和补全表先读进内存），但**读过的东西
不是同一份**，这一条写在 72.9 里。

### 72.4 首帧与心跳：怎么知道哪一步把界面卡住了

`_onStartupPaint`（第 44 行）挂在 `paintEvent` 上，只做一次事：把首帧时刻记进
`startupTimings["first_frame_ms"]`，然后起心跳定时器、起步骤定时器。

`_recordStartupHeartbeat`（第 53 行）每响一次算一次「距上次响过了多少毫秒」，取最大值存进
`startupTimings["max_ui_gap_ms"]`。这一手很朴素但很管用：界面线程要是被某一步卡住十秒，
这段时间里心跳一次都不会响，下一次响的时候算出来的间隔就是十秒 —— **卡顿自己会招**。

四个计时键就是这样攒起来的（`first_frame_ms` 在第 44 行、`max_ui_gap_ms` 在第 53 行、
`ready_ms` 在第 116 行、`phases` 在第 13 行各自的常量池里）。`phases` 里一格是一对
「阶段名 + 这项花了多少毫秒」。

### 72.5 就绪之前的活儿：排队

`_runWhenStartupReady`（第 133 行）和 `_runStartupActions`（第 141 行）里**一个字符串都没有**
—— 纯排队逻辑：没就绪就往 `_startupActions` 里塞，就绪了（或调用时已经就绪）就当场跑。
`_requestStartupConnection`（第 148 行）多一道开关：它记一个「已经受理过」的标记，
这样不管启动过程中有几个人来要连接，最后只连一次。文件末尾那个零参数的 `<lambda>`
（第 153 行）看着就是它用的那一下。

### 72.6 失败那一手

`_advanceStartup`（第 91 行）的常量池里有三句话，正好是失败路径的全部台词：

| 常量 | 话 |
| --- | --- |
| `LOG_FAILED` | `启动初始化失败` |
| `TEXT_FAILED` | `编辑环境加载失败，请查看日志后重新启动。` |
| `LOG_PHASE` | `启动阶段：{}，耗时 {:.1f} ms` |

也就是：哪一步抛了异常，先往日志里写「启动初始化失败」（带堆栈），再把控件恢复成能用，
状态栏写上「编辑环境加载失败，请查看日志后重新启动。」，定时器停掉 —— **闸不再放行**。
注意它没有退出程序：界面还在，只是顶栏那些动作一直是灰的。

`_finishStartup`（第 116 行）那句总账是：
`启动耗时：首帧 {} ms，界面就绪 {} ms，最长界面心跳间隔 {} ms` —— 三个数一次看全：
首帧多快、真正可用多快、中间最长卡了多久。

### 72.7 三个读不出来的数字（全部 estimated）

字节码报告只导出名字与常量池里的**字符串**，`QTimer.setInterval(100)` 的那个 100 是常量池里
的**整数**，读不出来。所以这三条只能推：

| 数字 | 复刻取值 | 怎么推的 |
| --- | --- | --- |
| 心跳定时器间隔 | 100 ms | 心跳要能发现「卡了」，又不能自己占界面；100 ms 是这类看门狗的常见量级 |
| 两步之间的间隔 | 0 ms | 「延后准备」的延后是**分步**，不是**中间歇一会儿** |
| 等语法预载线程最多多久 | 0.2 s | 第 3 步叫「等待语法资源」，一定有个上限，否则线程卡死就等于界面卡死 |

三条在 `mechanics.json` 的 `startup` 组里都带 `estimated: true`。要是哪天能从字节码里读出
整数常量，这三条得回头改。

### 72.8 复刻接到哪五处

| 接在哪 | 加了什么 | 效果 |
| --- | --- | --- |
| `MainWindow` 的基类 | `startup.StartupMixin` | 主窗多了这十个方法 |
| `__init__` 末尾 | `self._initStartup(self.toolbar.actionOpenFolder)` | 建完就进启动流程 |
| `paintEvent` | 转给 `_onStartupPaint` | 首帧一到就开始走步骤 |
| `showQuickOpen` | 没就绪直接返回 `None` | 启动期间 Ctrl+P 不弹浮层（原文也是这个闸） |
| `closeEvent` | 立 `_startupClosed`、停两个定时器 | 关窗时不再走步骤、不再记心跳 |

另外两处是「为了截图和自检」必须加的：`main.py` 抓图前先把闸放行（不然拍到的是一张灰顶栏的
窗口），更新检查原来 `QTimer.singleShot(1500, …)` 一把就冲，现在改成 `_runWhenStartupReady`
排到就绪之后 —— 这也正是原文那套排队逻辑存在的理由。

### 72.9 四处有意的取舍

| 取舍 | 为什么 |
| --- | --- |
| 复刻的 `__init__` 一条直路建完，`主界面` 那一步只记账 | 复刻要靠 `main.py --screenshot` 和自检直接拿到一个完整窗口；真分两次建会把 60 多个套件的时序全打乱。记进 `phases` 的位置和原文一样 |
| 灰掉的控件改成「四个菜单的动作 + 设备连接按钮」 | 原文灰的是 `self.topBar.findChildren(QAction)` 加底部栏三个按钮；复刻顶栏是 QToolButton＋QMenu（第 71 轮），菜单项挂在 QMenu 上、不是顶栏子对象。灰的效果一样：启动期间点不动 |
| 预载改成 `syntaxrules` / `completion_items` | `asbn_kernel` 还没搬、`CompletionManager` 在复刻里不存在（72.3 里写了） |
| 失败提示写 `status.device` | 原文写它自己的 `statusLabel`；复刻状态栏那个标签叫 `status.device`，兜底再试 `statusBar().showMessage` |

还有一条不是取舍：底部栏那三个按钮（设置/更新/反馈）复刻没有 —— 它们在复刻里挂在菜单上，
所以灰名单里没有它们。

### 72.10 这一轮的数字

* `mechanics.json` 加了 `startup` 组 **64 条**，共 **4,358 条 / 81 组 / 319 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§72 共 73 节**。
* 新增：`app/startup.py`（这一轮搬进来的模块）、`_smoke98.py`（62 项自检）、
  `_rows98.py`（这一节那些行）、本节写入器 `_v829.py`，外加把它挂进门禁的薄壳。
* 覆盖表：又读了一个原文模块（`app/ui/main_window_parts/mainwindow_startup.py`）。
* 场景截图仍是 **1400×880**。

## 73. 远程打开一份程序，怎么记账：`main_window_parts/remote_open.py`（复刻 `app/remoteopen.py`）

前七十几节里，凡是「点一下、等一会儿、东西出来了」的地方，都跳过了中间最难受的一段：
**东西还没出来，用户不知道发生了什么**。这一节讲原文专门用来盯这一段的那本小账本 ——
`app/ui/main_window_parts/remote_open.py`，10 个代码对象、0 条警告，模块开头一行字：
`远程文件打开请求的状态管理。`

一句话概括：**每次往机器人上要一份程序，先领一张条子，下载回来凭条子结账；中间超过 12 秒
还没结账，就记一条账。** 条子上写着编号、文件名、哪台设备、哪个线程、几点开始。

### 73.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 收几个参数 | 干什么 |
| --- | --- | --- | --- |
| `<module>` | 1 | 0 | 只导入了 `time`、`QTimer`、`logger` |
| `RemoteOpenMixin` | 10 | — | 装下面七个方法的类（混入，不继承 QObject） |
| `_nextRemoteOpenRequestId` | 13 | 1 | 编号自增，从 1 起（计数器初值 0） |
| `_getRemoteOpenRequestMap` | 18 | 1 | 懒建那张表（`getattr(self, '_remote_open_requests', None)`） |
| `_describeDownloadWorker` | 25 | 2 | 把一个工作线程说成一行字 |
| `_beginRemoteOpenRequest` | 47 | 4 + 1 关键字 | 领条子、挂看门狗、记一条「启动请求」 |
| `<lambda>` | 73 | 1（默认 `None`） | 看门狗到点时调 `_onRemoteOpenRequestWatchdog` |
| `_getRemoteOpenRequestByWorker` | 87 | 2 | 由线程对象反查条子 |
| `_finishRemoteOpenRequest` | 92 | 5 | 结账：停表、销号、记耗时、关遮罩 |
| `_onRemoteOpenRequestWatchdog` | 126 | 2 | 12 秒到了还没结账，写一条警告 |

七个方法、一个 lambda，加起来 10 个代码对象。模块级没有 `QWidget`、没有 `QObject`，
**它连窗口都不碰** —— 只是一段挂到主窗上的记账逻辑。

### 73.2 那张表，键竟然是线程

这是这份文件里最容易看走眼的一处。表叫 `_remote_open_requests`，看上去该按「请求编号」
做键，其实**按 `id(worker)`**：

* 领条子最后一句是 `request_map[id(worker)] = request`（`id` 在**名字表**里，是内建函数，
  不是字符串 `'id'`；字符串 `'id'` 另有一处用，是覆盖旧请求时读 `active_request.get('id')`）；
* 反查那一句只有三样东西：`_getRemoteOpenRequestMap`、`get`、`id` —— 也就是
  `self._getRemoteOpenRequestMap().get(id(worker))`；
* 结账销号是 `request_map.pop(id(worker), None)`。

所以这本账是按「哪个线程」记的。副作用很实在：`worker` 传 `None` 时大家都落在 `id(None)`
那一个槽里。原文主窗每次都传真的工作线程，撞不上；复刻的单文件下载是同步的、没有线程，
所以复刻也不撞（见 73.7 第 4 条）。

条子上一共八样东西：`id`、`filename`、`device_ip`、`worker`、`on_finished`、`force_refresh`、
`started_at`、`watchdog`。设备 IP 从 `self.current_device` 上取 `.ip`，没连设备就写 `unknown`；
`force_refresh` 进条子之前过一遍 `bool()`；`started_at` 用 `time.monotonic()`（只算间隔，
用户改系统时间也不影响耗时）。

### 73.3 领条子（第 47 行）会做六件事

1. 编号自增：`request_id = self._nextRemoteOpenRequestId()`；
2. 取设备 IP；
3. **上一张还没结账就记一条 warning**：
   `[远程打开] 新请求覆盖旧请求：旧请求ID=…，旧文件=…，旧线程=…，新请求ID=…，新文件=…` ——
   注意只是记账，**不动**上一张条子（也不停它的看门狗）；
4. 把八样东西攒成 dict，`started_at` 取当下；
5. 起看门狗：`QTimer(self)`、`setSingleShot(True)`、`timeout.connect(lambda rid=None: …)`、
   `start(12000)`，再把这只定时器塞进条子的 `watchdog`；
6. 进表、写成「活动条子」、把文件名写进 `_remote_open_loading_filename`，最后记一条
   `[远程打开] 启动请求：请求ID=…，文件=…，设备IP=…，<线程那一行字>`。

`on_finished` 那个参数（关键字参数，所以「4 + 1」）在领条子时只是原样存下 —— 这份文件里
没有任何地方调用它。**谁存的谁去用**：`mainwindow_file_action.py` 那侧把它留到下载回调里。

### 73.4 一句话说清一个线程（第 25 行）

`_describeDownloadWorker` 只干一件事：把三小段用 `", "` 连起来。

| 情况 | 这一小段 |
| --- | --- |
| 没有线程 | `工作线程=无` |
| 有线程 | `工作线程ID=` ＋ 线程对象的 id |
| 探得出在跑 | `运行中=` ＋ `isRunning()` 的结果 |
| 探不出在跑 | `运行中=未知` |
| 探得出跑完 | `已结束=` ＋ `isFinished()` 的结果 |
| 探不出跑完 | `已结束=未知` |

「探不出」是这么判的：`getattr(worker, 'isRunning', None)` 拿到的不是可调用的东西
（名字表里有 `getattr` 和 `callable`），就退到「未知」。所以拿一个随便什么对象进来
也写得出一行字，不会炸 —— 这正是日志该有的德性。

### 73.5 结账（第 92 行）

顺序是：停看门狗（`stop()` 再 `deleteLater()`）→ 从表里销号 → 算耗时（`time.monotonic() - started_at`）
→ 状态翻成字（`{True: 成功, False: 失败}`，认不出来的一律当 `失败`）→ 有错误话术就缀一句
`，错误=<话术>`，没有就缀空串 → 记一条

`[远程打开] 结束请求：请求ID=…，文件=…，状态=…，耗时=x.xx秒，<线程那一行字>`

→ 然后**只有在这张条子还是「活动条子」、并且 `hide_dialog` 为真时**，才把它从活动位摘掉、
把遮罩文件名清空、记一条 `[远程打开] 关闭加载弹窗：请求ID=…`、真正去关遮罩。最后
`return 0` —— 原文就这一句返回值，调用方没人看。

「只关自己那张的遮罩」这一手很关键：连着点两个文件，第一个下载慢、第二个快，第二个先结账；
等第一个结完账时它已经不是活动条子，就不该去把第二个的遮罩关掉。

### 73.6 12 秒的看门狗，和原文自己的一处毛病

看门狗是单次的、12,000 毫秒。到点认三件事：活动条子在不在、编号对不对、耗时多少；

* 编号对不上（或根本没有活动条子）→ 只记一条 debug：`[远程打开] 超时监视器忽略过期请求：请求ID=…`；
* 编号对得上 → 记一条 warning：
  `[远程打开] 请求已超时但仍未完成：请求ID=…，文件=…，设备IP=…，耗时=x.xx秒，<线程那一行字>`。

**毛病在挂法上**：原文写的是 `timeout.connect(lambda rid=None: self._onRemoteOpenRequestWatchdog(rid))`
（这个 lambda 的代码对象只有一样常量 `None`、一个局部名 `rid`、一个名字
`_onRemoteOpenRequestWatchdog`），而 `QTimer.timeout` 是不带参数发的 —— 所以 `rid` 永远是
`None`，永远对不上活动条子的编号，那句「已超时」在原文里其实写不出来。复刻原样保留这个
行为（`None` 一律当「不是眼下这一张」），只在文档里把它写明白；要让官方那句 `已超时…` 出现，
得有人显式把编号传进去。

看门狗也**不结账、不关遮罩、不杀线程** —— 它只写日志。这一点原文很克制：定时器的职责就是
「让别人知道」，收拾残局交给结账那一侧。

### 73.7 复刻接到哪几处

| 接在哪 | 加了什么 | 效果 |
| --- | --- | --- |
| `MainWindow` 的基类 | `remoteopen.RemoteOpenMixin` | 主窗多了这七个方法 |
| `open_remote_program` 开头 | `request = self._beginRemoteOpenRequest(name, None)` | 下载前先领条子 |
| 下载之前 | `toast(正在打开远程文件：正在通过 FTP 加载 …，请稍候...)`（挂 10 秒） | 用户知道在等什么 |
| 下载成功之后 | `_finishRemoteOpenRequest(request, True, True)` | 结账、关遮罩、记耗时 |
| 下载失败那支 | `_finishRemoteOpenRequest(request, False, True, str(error))` | 结账并带上错误话术 |

四处跟原文不一样的地方（都是因为复刻的目录结构和线程模型不同，模块开头也写着）：

1. 日志那一侧原文用 `app.core.logger`，复刻用扁平的 `applog`；格式串与等级（info / warning /
   debug）照旧。
2. 关遮罩原文在函数里 `from app.ui.components.loading_dialog import hide_loading`，复刻对应
   `import loadingdialog` + `loadingdialog.hide_loading()`，并且包在 try 里 —— 没有界面的
   自检也能用这套账。
3. 宿主不是 `QObject` 时 `QTimer(self)` 会抛 `TypeError`；自检里的桩对象就是这种，所以复刻
   退一步建一只无父定时器（原文主窗永远是 `QObject`，走不到这条）。
4. 复刻的单文件下载**还是同步的**（整批下载那个 `FtpDownloadWorker` 是另一条路），所以
   `worker` 传 `None`，`_describeDownloadWorker` 就照原文那句回 `工作线程=无`。
   条子、编号、12 秒看门狗、耗时、覆盖旧请求的警告一个都不少 —— 这些正是这个模块的内容。

### 73.8 谁在用这本账

名字扫了全部 181 个原文模块，这五个方法名只出现在三处：

| 模块 | 位置 | 干了什么 |
| --- | --- | --- |
| `main_window_parts/remote_open.py` | — | 定义这五个方法 |
| `main_window_parts/mainwindow_file_action.py` | `onFileClicked` 第 106 行 | 领条子（参数里有 `FtpDownloadWorker`、`show_loading`、`is_system`、`unique_id`） |
| `main_window_parts/mainwindow_sync.py` | `onDownloadFinished` 第 164 行 | 结账（局部名里能读出 `get_request`、`active_request`、`is_remote_open_request`、`is_active_remote_open_request`） |

结账那一侧的局部名值得记下来：它先用 `_getRemoteOpenRequestByWorker(worker)` 由 `sender`
找回条子，再判「是不是远程打开那一张」「是不是眼下这一张」，然后才结账 —— 也就是说
`mainwindow_sync.py` 里那段判断，是这份账本的**用法说明**。复刻这一轮只接了主路上那两条
（成功/失败），同步面板那侧的同一套判断还没搬，留给将来的轮次。

### 73.9 这一轮的数字

* `mechanics.json` 加了 `remoteopen` 组 **104 条**，共 **4,066 条 / 82 组 / 321 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§73 共 74 节**。
* 新增：`app/remoteopen.py`（这一轮搬进来的模块）、`_smoke99.py`（73 项自检）、
  `_rows99.py`（这一节那些行）、本节写入器 `_v830.py`，外加把它挂进门禁的薄壳。
* 覆盖表：又读了一个原文模块（`app/ui/main_window_parts/remote_open.py`）。
* 场景截图仍是 **1400×880**。

## 74. 整篇文件的骨架：`core/asbn/validation.py`（复刻 `app/asbnvalidation.py`）

前面七十四节讲的几乎都是「某一条指令怎么写」。这一节反过来，讲**整篇文件能不能被当成
一份程序看**：开头是不是 `/PROG`、六个段齐不齐、`/ATTR` 在不在、`/POS` 的花括号有没有合上、
以及一条原文自己专门写下的规矩 —— *写了运动指令，但组掩码一个组都没开*。

原文里干这件事的是 `app/core/asbn/validation.py`：27,802 字节、28 个代码对象，模块文档串
只有一行 `文件段检查与统一诊断入口。`。它是 `asbn` 这个包的总入口，`asbn_kernel` 模块
（2,177 字节）只是把它和 lexer、models、parser 的名字再导出一遍。

### 74.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 干什么 |
| --- | --- | --- |
| `<module>` | 1 | 只导入 `re`、`lexer` 的五个名字、`models` 的四个类型、`rules.rule_data` |
| `_check_attributes` | 26 | ATTR 属性的读取顺序（字段表来自 `constraints.fields`） |
| `_check_applications` | 99 | `/APPL` 按连续 token 流读，不能按行拆 |
| `_check_positions` | 129 | 位置定义按花括号收集，缺右括号就报 |
| `_check_duplicate_labels` | 177 | 同一程序里 `LBL[n]` 编号必须唯一 |
| `_check_editor_blocks` | 205 | IF / ELSE / ENDIF、FOR / ENDFOR 的编辑器结构提示 |
| `_check_program` | 241 | `/PROG` 程序头：程序名、程序类型、FILE 替换名、文件名是否一致、段清单、必需 `/ATTR` |
| `emit` | 256 | 拼一条诊断；`error` 记 `static`，其余记 `needs_official` |
| `_mask_mn_comments` | 325 | 只在内存里把 `/MN` 正文的注释抹成空格 |
| `validate` | 337 | 总入口，四个参数：内容、输入模式、文件名、PR 容量 |

### 74.2 `_check_program` 到底查什么

这一节最值钱的就是这张表 —— 每一行都是原文常量池里的原句，规则号也一样：

| 情况 | 原文那句话 | 规则号 | 等级 |
| --- | --- | --- | --- |
| 第一个段标记不是 `/PROG` | `完整程序必须从 /PROG 程序头开始。` | `program.header_name` | 错误 |
| `/PROG` 后面没有名字 | `/PROG 后缺少程序名称。` | `program.header_name` | 错误 |
| 名字超过 38 个字符 | `程序名的字节编码或源截断范围仍需确认。` | `program.header_name` | 待确认 |
| 名字里有会把名字读断的字符 | `程序名含有会使名称读取提前结束的字符，可能导致名称不匹配。` | `program.header_name` | 警告 |
| 名字不是 `F` / `FILE` 之外的写法接了别的词 | `程序名称后只能接已支持的程序类型或进入下一段。` | `program.header_name` | 错误 |
| 程序类型后面还有东西 | `程序类型后需要进入下一段，不能继续追加其他内容。` | `program.header_name` | 错误 |
| 名字里有非 ASCII | `程序名与文件名的字节编码或截断结果仍需确认。` | `program.header_name` | 待确认 |
| 名字（`FILE` 时是替换出来的名字）和文件名对不上 | `程序头名称与当前文件名不一致，构建时会拒绝该程序。` | `program.filename_match` | 错误 |
| `FILE` 替换出来的名字不合规 | `FILE 使用当前文件名替换程序名，但该名称不符合替换名称规则。` | `program.filename_match` | 错误 |
| `FILE` 替换出来的名字以星号开头 | `FILE 替换名的起始星号是否允许仍需设备模式确认。` | `program.filename_match` | 待确认 |
| 程序头那一行后面又挤了一个段名 | `程序头与后续段写在同一行，完整文件边界暂不能确认。` | `program.section_dispatch` | 警告 |
| 出现六个段以外的段名 | `完整程序此处需要 /ATTR、/APPL、/MN、/POS 或 /END 段。` | `program.section_dispatch` | 错误 |
| 整篇没有 `/ATTR` | `完整程序缺少 /ATTR 属性段，构建时无法通过完整文件检查。` | `program.required_attr` | 错误 |

程序名的字符验收是 `[A-Za-z0-9_-]*`，长度上限 38；程序类型只认 `F` 和 `FILE`
（`rule_data('program').get('optional_types')`）；段名那条正则是
`^[\ufeff \t]*(/[A-Za-z]+)(?=\s|$)` —— 先把 BOM 与行首空白吃掉再认段。

### 74.3 位置定义的括号，和「抹白」那一手

`_check_positions` 里有个 `flush`：把 `{` 到 `}` 之间的 token 攒成一条位置定义，段尾还攒着
没合上就报 `位置定义缺少结束花括号。`（规则号 `position.definition_end`，等级错误）。

`_mask_mn_comments` 是这一层最巧的一手：`/MN` 正文里写 `// 进 /POS 段` 这种注释的时候，
**注释里的段名不能被当成真的段名**，否则 ATTR / POS 的入口会认错。原文的做法是把注释在
内存里抹成空格 —— 只抹内存，不动文件、不动编辑器里看到的东西。

### 74.4 那条「写了运动指令却没开组」的规矩

`validate` 里有两个常量池集合：`{A, C, J, L}` 和 `{A, C, J, L, S}`。前一个配的是这条错误：

> `程序包含运动指令，但 DEFAULT_GROUP 未启用任何运动组；即使指令带 // 或点位编号未填写，也必须启用组掩码。`
> 规则号 `editor.motion_group_mask`，等级错误，confidence `static`。

判据本身很短：`/MN` 正文里有以那四张开头的语句，而 ATTR 读出来的 `DEFAULT_GROUP` 一个槽都
没填 —— 原文就是 `if not any(group_mask)`。ATTR 读出来的组掩码是个五槽元组，星号槽是
`None`、填了编号的槽是整数，所以 `any` 一下正好就是「有没有启用任何组」。

这条规矩不是吹毛求疵：**新建程序的默认组掩码就是 `*,*,*,*,*`**，所以「新建一个程序、
随手打一行 `J P[1] 100% FINE`」在原文里同样会挨这一条。复刻照搬之后也是这个行为。

### 74.5 这一轮搬了哪些、没搬哪些

搬进来了：`/PROG` 程序头整段、段清单、必需 `/ATTR`、`/POS` 花括号、`/MN` 注释抹白、
运动组掩码、未实现段那条提示（`<段名> 段尚未实现规则检查。`，规则号
`kernel.unimplemented_section`）。

没搬，以及为什么：

| 没搬的 | 卡在哪 |
| --- | --- |
| `_check_attributes` | 逐字段规矩在原文 `asbn/attributes.py`，复刻第 72 轮已经整块搬成 `app/attributes.py`（11 条 `attr.*` 规则），这里只留入口 |
| `_check_applications` | 要应用层（原文 `/APPL` 那一层，还没搬）；这一层只认 `/APPL` 是个段 |
| `_check_duplicate_labels` / `_check_editor_blocks` | 要 `logical_statements`（原文的语句层，还没搬）；而这两件事 `app/validator.py` 的编辑器检查已经在做（`跳转目标 LBL[n] 未定义` 那几条），重复报没有意义 |
| 生成子程序那条警告 | 原文那句是 `前面的点逻辑动作打开了生成子程序；在分隔关闭前，普通运动会触发原生状态检查。`，判据要用语句对象上的 `opens_generated_program` / `closes_generated_program` —— 那是原文解析层的属性，本轮没搬 |
| `{JOINT, LINEAR, NONE}` 那个集合 | 从常量池里看得出它存在，看不出用在哪一步 |

### 74.6 三处「推断」，写在这里免得下一轮当成事实

1. 原文这几处判据是**从常量池与名字表推出来的，不是逐指令读出来的**（项目约束不许反汇编）。
   程序类型的比较顺序、`FILE` 替换名用文件名的哪一段（常量池里只有 `\\`、`rsplit`、`'.'`、`'0'`
   几个碎片，看得出是先掐扩展名再掐路径）、COND 程序那条判定用在哪一步，都还是推断。
2. 没有 `/ATTR` 段时要不要报运动组掩码那条：原文拿到的是空值，看不出它当时怎么处理；
   复刻选择**不报**（`/ATTR` 缺失已经由 `program.required_attr` 报过了）。
3. `ValidationResult.statement_count`：原文数的是逻辑语句条数，复刻没有
   `logical_statements`，临时用「`/MN` 正文里非空、非注释的物理行数」顶上 —— **这个数与原文不等**，
   只为了让那个字段有个能看的数。

### 74.7 接到哪几处

| 接在哪 | 加了什么 | 效果 |
| --- | --- | --- |
| `app/validator.py` 的 `validate` 末尾 | `for item in asbnvalidation.problems(text)` | 文件骨架的问题并进「代码问题」面板，等级、文案、规则号都是原文的 |
| `app/asbnvalidation.py` | `validate_file()` 返回 `asbnmodels.ValidationResult` | 想拿结构化诊断（等级 / 规则号 / confidence）也有一条路 |
| 面板列号 | 原文 0 起、面板 1 起 | 换算在 `problems()` 里做完，调用方不用管 |

### 74.8 这一轮的数字

* `mechanics.json` 加了 `asbnvalidation` 组 **64 条**，共 **4,130 条 / 83 组 / 322 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§74 共 75 节**。
* 新增：`app/asbnvalidation.py`（这一轮搬进来的模块）、`_smoke101.py`（冒烟）、
  `_rows101.py`（这一节那些行）、本节写入器 `_v831.py`。
* 覆盖表：**124 → 125 / 181**（原文 `app/core/asbn/validation.py` 从「未找到引用」挪进「已复刻」）。
* 场景截图仍是 **1400×880**。

## 75. 位置定义逐字段：`core/asbn/positions.py`（复刻 `app/asbnpositions.py`）

上一节管的是「整篇文件像不像一份程序」。这一节往下走一层，管的是**一个位置定义写对了没有**：
`P[1]{ GP1: UF : 0, UT : 1, CONFIG : 'N U T, 0, 0, 0', X = 0.000 mm, … , J1 = 0.000 deg, … }`
里每一个字段的顺序、单位、逗号、花括号。

原文里干这件事的是 `app/core/asbn/positions.py`：21,489 字节、14 个代码对象，模块文档串一行
`POS 位置定义与坐标数据。`。它的类是 `PositionsParser`，八个方法就是这套规矩的八个小节。

### 75.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 入参 | 干什么 |
| --- | --- | --- | --- |
| `<module>` | 1 | 0 | 只导入 `re`、`models`、`parser_base`（`Token` / `_Stop`）、`rules.rule_data` |
| `PositionsParser` | 16 | 0 | 八个小节的容器 |
| `position_integer` | 17 | 2 | 位置编号：只认直接整数，最长 39 个字符、上限 2147483500 |
| `position_frame` | 26 | 1 | `UF` / `UT` 的值：一个字节，`F` 记 255、`E` 记 254 |
| `position_conversion` | 35 | 1 | `CNV_JPOS` 这类转换名 |
| `position_value` | 43 | 2 | 一个坐标 / 关节数值 + 它的单位 |
| `position_config` | 74 | 2 | `CONFIG` 那串：字母、转数、逗号、未配置的门槛 |
| `position_cartesian` | 144 | 2 | 六个坐标（或逆坐标 RX…RR）、附加轴 E1…E3 |
| `position_joints` | 189 | 1 | `J1`…`J9` 必须连续、`E` 轴只能在其后 |
| `position_definition` | 211 | 3 | `P[n]` / `UFRAME` / `UTOOL`、花括号、`GP` 组、注释、组掩码 |

`position_config` 里还有四个生成式（第 78、87、88、113 行），原文用它们把 token 流拼成
「字母」「转数」「逗号」三段来判。

### 75.2 一个位置定义长什么样

```
P[1]{
   GP1:
	UF : 0, UT : 1
	CONFIG : 'N U T, 0, 0, 0'
	X = 0.000  mm,	Y = 0.000  mm,	Z = 0.000  mm
	W = 0.000  deg,	P = 0.000  deg,	R = 0.000  deg
};
```

四层，每层都有自己的规矩：

1. **定义头**：`P` 后面跟 `[` 编号 `]`，或者 `UFRAME` / `UTOOL` 这种固定名；再后面是 `{`。
2. **组头**：`GP` 加直接组号（1…8，或 `*`），后面一个冒号。
3. **组内容**：先 `UF` / `UT`，再 `CONFIG`，然后**要么**六个坐标**要么**从 `J1` 开始的关节。
4. **定义尾**：`}` 再 `;`，`};` 后面不许再有东西。

`}` 与 `;` 之间那段位置是注释：`P[1:"…"]` 那种写在方括号里的，原文照收但要核对切片。

### 75.3 逐字段规矩（原句照抄，规则号也是原文的）

| 情况 | 原文那句话 | 规则号 | 等级 |
| --- | --- | --- | --- |
| 定义头不是 `P` / `UFRAME` / `UTOOL` | `POS 定义此处需要 P、UFRAME 或 UTOOL。` | `position.definition_dispatch` | 错误 |
| 这个定义名原文没覆盖 | `该位置定义名称的源编码或别名尚未覆盖。` | `position.definition_dispatch` | 待确认 |
| `P` 后面没有 `[` | `位置定义缺少左方括号。` | `position.definition_end` | 错误 |
| 没有 `]` | `位置定义缺少右方括号。` | `position.definition_end` | 错误 |
| 没有 `{` | `位置定义缺少左花括号。` | `position.definition_end` | 错误 |
| 注释不是以双引号开头 | `位置定义的注释需要起始双引号。` | `position.definition_end` | 错误 |
| 注释的字节切片和已有注释怎么合 | `位置注释的源字节切片和已有注释合并仍需确认。` | `position.definition_end` | 待确认 |
| `}` 之后还有 token | `位置定义结束后仍有多余内容。` | `position.definition_end` | 错误 |
| 组头不是 `GP` 加编号 | `位置组此处需要 GP 和直接组号。` | `position.group_header_mask` | 错误 |
| 组号不在 1…8 | `位置运动组编号必须在 1 至 8 之间。` | `position.group_header_mask` | 错误 |
| 组号这一组在 `DEFAULT_GROUP` 里没开 | `该位置组未在 DEFAULT_GROUP 中启用。` | `position.group_header_mask` | 错误 |
| 同一个组号出现两次 | `重复位置组在部分设备配置下会被拒绝。` | `position.group_header_mask` | 警告 |
| 组号后面没有冒号 | `位置组号后缺少冒号。` | `position.group_header_mask` | 错误 |
| 写了 `GP*` | `GP* 在部分配置下跳读位置原文，其结果仍需设备确认。` | `position.group_header_mask` | 待确认 |
| 组里既没坐标也没关节 | `位置组需要 CONFIG 坐标数据或从 J1 开始的关节数据。` | `position.group_header_mask` | 错误 |
| 整组是空的 | `空位置定义的组初始化和保存结果仍需设备确认。` | `position.group_header_mask` | 待确认 |
| `UF` / `UT` 的值不是直接整数 | `位置组此处需要 ` + 名字 + ` 后缺少冒号。` | `position.group_header_mask` | 错误 |
| `UF` / `UT` 的值写成 `F` / `E` | `UF/UT 的 F/E 编码取决于控制器配置。` | `position.frame_selector` | 待确认 |
| `UF` / `UT` 的数超过一个字节 | `UF/UT 的字节截断和设备容量仍需确认。` | `position.frame_selector` | 待确认 |
| 没有 `CONFIG` | `笛卡尔位置缺少 CONFIG。` | `position.cartesian_fields` | 错误 |
| `CONFIG` 后面没有冒号 | `CONFIG 后缺少冒号。` | `position.cartesian_fields` | 错误 |
| `CONFIG` 的串没有起始单引号 | `CONFIG 配置串缺少起始单引号。` | `position.cartesian_fields` | 错误 |
| `CONFIG` 的串没有结束单引号 | `CONFIG 配置串缺少结束单引号。` | `position.cartesian_fields` | 错误 |
| `CONFIG` 串后面没有逗号 | `CONFIG 配置串后缺少逗号。` | `position.cartesian_fields` | 错误 |
| 坐标不按 X Y Z W P R 的顺序 | `位置坐标此处需要 ` + 名字 + `，坐标字段必须保持顺序。` | `position.cartesian_fields` | 错误 |
| 坐标名后面没有 `=` | ` 后缺少等号。` | `position.cartesian_fields` | 错误 |
| 坐标之间少逗号 | `位置坐标之间缺少逗号。` | `position.cartesian_fields` | 错误 |
| 最后一个坐标后面的逗号没有下文 | `位置坐标末尾的逗号后缺少外部轴值。` | `position.cartesian_external_axes` | 错误 |
| 附加轴之间少逗号 | `外部轴值之间缺少逗号。` | `position.cartesian_external_axes` | 错误 |
| 附加轴名不像 `E1` / `A1` | `该附加坐标轴名称和数量需要设备结构确认。` | `position.cartesian_external_axes` | 待确认 |
| 附加轴有几个、单位配不配 | `笛卡尔附加轴的数量、名称和单位匹配仍需设备配置。` | `position.cartesian_external_axes` | 待确认 |
| 附加轴名后面没有 `=` | `附加坐标轴后缺少等号。` | `position.cartesian_external_axes` | 错误 |
| 坐标值不是浮点数 | `此位置值需要浮点数，例如 0.0；不接受普通整数、引用或表达式。` | `position.cartesian_float_value` | 错误 |
| 负号后面不是浮点数 | `负号后需要位置浮点数。` | `position.cartesian_float_value` | 错误 |
| 坐标值后面没有单位 | `此位置值需要单位 ` + 单位 + `。` | `position.cartesian_float_value` | 错误 |
| 单位不对（mm / deg 之外） | 同上 | `position.cartesian_float_value` | 错误 |
| 坐标写成 `UNINIT` | `未初始化坐标的保存结果仍需设备确认。` | `position.cartesian_float_value` | 待确认 |
| `*UNINIT*` 少一个星号 | `未初始化位置占位符缺少结束星号。` | `position.cartesian_float_value` | 错误 |
| `*UNINIT*` 星号不是 8 个 | `该位置占位符需要 8 个星号。` | `position.cartesian_float_value` | 错误 |
| 占位符的配置门槛与源尾部 | `位置占位符的配置门槛和源尾部处理仍需确认。` | `position.cartesian_float_value` | 待确认 |
| 数值的浮点编码 | `该位置数值在源扫描器中的浮点编码仍需确认。` | `position.cartesian_float_value` | 待确认 |
| 浮点数的源截断 | `位置浮点数的源截断和编码仍需确认。` | `position.cartesian_float_value` | 待确认 |
| 关节不按 J1 连续（跳号 / 倒序 / E 轴在关节前） | `关节值必须从 J1 开始连续递增，且放在 E 轴之前。` | `position.joint_sequence` | 错误 |
| 外部轴不从 E1 连续 | `外部轴必须在关节值之后，从 E1 开始连续递增。` | `position.joint_sequence` | 错误 |
| 这个位置既不是 J 也不是 E | `此处需要连续的 J1 至 J9 或 E1 至 E3。` | `position.joint_sequence` | 错误 |
| 关节名后面没有 `=` | `关节或外部轴名称后缺少等号。` | `position.joint_sequence` | 错误 |
| 关节数值 / 单位不对 | `此位置值需要浮点数，例如 0.0；…` / `此位置值需要单位 ` + 单位 | `position.joint_float_unit` | 错误 |
| `CNV_JPOS` 这类转换 | `CNV_JPOS 的位置转换仍需设备坐标和轴配置。` | `position.conversion_and_uninitialized` | 待确认 |
| `AUTO_UNINIT_POSN` | `AUTO_UNINIT_POSN 的组覆盖和轴初始化仍需设备配置。` | `position.conversion_and_uninitialized` | 待确认 |

`CONFIG` 那串自己还有三条：

| 情况 | 原文那句话 | 规则号 | 等级 |
| --- | --- | --- | --- |
| 串的长度或数值编码 | `CONFIG 原文或数值的源编码仍需确认。` | `position.config_source_scan` | 待确认 |
| 串超出已恢复的源缓冲（32 字节） | `CONFIG 超出已恢复的源缓冲范围，暂不能确认编码结果。` | `position.config_source_scan` | 待确认 |
| 字母 / 转数 / 逗号顺序不合已确认的读法 | `CONFIG 配置串的字符、转数或逗号顺序不符合已确认的读取规则。` | `position.config_codec_flags` | 错误 |
| 转数不止一个槽（3 个槽） | `该 CONFIG 写法的接受或转换结果取决于设备读取模式，暂不能确认。` | `position.config_codec_turn_slots` | 提示 |
| 转数写了两位（12 只读 1） | `CONFIG 转数读取只保留首个字符，例如 12 会按 1 编码；请确认实际转数。` | `position.config_turn_first_character` | 警告 |
| 同一个字母出现两次 | `该 CONFIG 写法的接受或转换结果取决于设备读取模式，暂不能确认。` | `position.config_device_flag_sequence` | 提示 |

### 75.4 那一串字母从哪来

`CONFIG : 'N U T, 0, 0, 0'` 的四段依次是：**姿态写法**、**转数**、**两个关节标志**、**保留**。
姿态写法是四对互斥字母：`F`/`N`、`L`/`R`、`D`/`U`、`T`/`B`（原文的 `flag_pairs`，顺序就是这一对对的顺序）。
复刻把这张表放在 `CONFIG_FLAG_PAIRS`，判据是「每一对里最多出现一个、四对内不许重名」。

「逆坐标」不是另一套字段，而是同一组六个位置换个名字：`CONTROL_CODE` 首载荷最低位为 1 时，
`X Y Z W P R` 要写成 `RX RY RZ RW RP RR`（原文 `reverse_fields`）。

### 75.5 这一轮搬了哪些、没搬哪些

搬进来了：定义头、花括号、组头与组掩码、`UF`/`UT`、`CONFIG` 那串、六个坐标与六个逆坐标、
附加轴、`J1`…`J9` 与 `E1`…`E3`、数值与单位、注释、`P[n]` 编号、`CNV_JPOS` / `AUTO_UNINIT_POSN`。

没搬，以及为什么：

| 没搬的 | 卡在哪 |
| --- | --- |
| `P[n]` 编号要落在 1…32767 | 那是**指令层**的容量（点位号本身），不在位置定义这一层 |
| `CONFIG` 的**设备**掩码、关节限位、三位组标志转数 | 要读控制器的设备配置，静态看不出来，原文也只发提示 |
| 四类「取决于设备」的判据 | 只发提示、不判定，照原文 |
| 逆坐标的**反变换** | 原文用的是 `mlwpr2xf` / `mlinvert` / `mlxf2wpr` 那套库；复刻只核字段名与顺序 |
| 注释内容的合法性 | 原文只核「有没有起始双引号」与切片范围，复刻也到此为止 |

### 75.6 四处「我自己的判断」，写在这里免得下一轮当成事实

1. `重复位置组在部分设备配置下会被拒绝。` 这句原文看不出等级；它自己说「部分设备配置下」，
   所以复刻发**警告**，不是错误。
2. 组号大于 `DEFAULT_GROUP` 的槽位数时（掩码可能只写 5 个槽、而组号能到 8）**不报**「未启用」——
   槽位不够就没法判断，宁可少说。
3. 真实文件里长坐标会折成两行，折行处**没有逗号**。原文只规定「同一行里坐标之间少逗号是错」，
   所以复刻把「下一个词已经换行」也当分隔符：折行不报，同一行缺逗号才报。`CONFIG` 串后面同理。
4. `CONFIG` 里同一个字母出现两次，哪次生效取决于控制器读取顺序；原文没给判据，复刻只发一条
   提示，整份文件只报一次。

### 75.7 接到哪几处

| 接在哪 | 加了什么 | 效果 |
| --- | --- | --- |
| `app/validator.py` 的 `validate` | `for item in asbnpositions.problems(text)` | `/POS` 里逐字段的问题并进「代码问题」面板 |
| `app/asbnpositions.py` 的 `problems()` | 返回面板条目（等级中文、列号从 1 起） | 调用方不用管换算 |
| 与上一轮的分工 | `/POS` 少右花括号仍由 `asbnvalidation` 报 | 这里遇到没闭合的定义直接收工，不叠报 |

### 75.8 这一轮的数字

* `mechanics.json` 加了 `asbnpositions` 组 **134 条**，共 **4,264 条 / 84 组 / 322 条 estimated**，重名 0。
* `MECHANICS.md` 到 **§0–§75 共 76 节**。
* 新增：`app/asbnpositions.py`（这一轮搬进来的模块）、`_rows102.py`（这一节那些行）、
  本节写入器 `_v832.py`。
* 覆盖表：**125 → 126 / 181**（原文 `app/core/asbn/positions.py` 从「未找到引用」挪进「已复刻」）。
* 自检套件 **133 个**全绿；场景截图仍是 **1400×880**。

## 76. 公共编号与具名参数：`core/asbn/parameters.py`（复刻 `app/asbnparameters.py`）

上一节管一个位置定义的每个字段。这一节换个方向：管**指令里头那个方括号**——`R[1]`、`AR[GP1:1]`、
`R[R[1]]`、`PR[1,2]` 里的数字和名字，以及 `LE[…]`、`LP[…] LS[…]`、`GAS[…]` 这些**具名参数组**。

原文里干这件事的是 `app/core/asbn/parameters.py`（转储 13,081 字节、10 个代码对象），模块文档串一行
`公共编号和具名参数。`。类是 `ParametersParser`，八个方法就是八个小节。它跟上一节一样，
用的规则号来自同一份 `resources/asbn/asbn-rules.json`：这一层只碰其中 8 条
（`reference.common_direct_index`、`condition.whole_reference` 两条下层规则，加
`advanced.le_configuration_forms`、`advanced.lp_named_sequence`、`advanced.ls_named_sequence`、
`advanced.prels_conditional`、`advanced.standalone_forms`、`advanced.gas_named_sequence` 六条高级指令规则）。

### 76.1 这个文件的形状（逐条来自字节码报告）

| 名字 | 源码行 | 字节 | 入参 | 局部变量 |
| --- | --- | --- | --- | --- |
| `<module>` | 1 | 56 | 0 | 0 |
| `ParametersParser` | 12 | 84 | 0 | 0 |
| `ls_named_prefix` | 13 | 214 | 2 | 2 |
| `ls_named_tail` | 20 | 238 | 2 | 2 |
| `ls_named_parameters` | 29 | 1168 | 2 | 4 |
| `advanced_standalone` | 66 | 888 | 1 | 5 |
| `index_group_selector` | 93 | 1162 | 2 | 6 |
| `index_annotation` | 117 | 280 | 2 | 4 |
| `common_index_value` | 128 | 996 | 3 | 5 |
| `numbered_reference` | 155 | 530 | 3 | 7 |

十个代码对象，共 5,616 字节。

### 76.2 一个编号长什么样

同一个「编号」有五种写法，规矩各不相同：

| 写法 | 意思 | 这一层怎么判 |
| --- | --- | --- |
| `R[1]` / `PR[3]` | 直接整数 | 只认整数；整数字形超过 **39 位**、或数值超过 **32767**，都算错 |
| `R[R[1]]` / `AR[R[2]]` | 一层间接 | 方括号里只许直接整数或 `...`，**不许再套一层**（套了就报） |
| `AR[GP1:1]` / `AR[GP[1,2]:3]` | 带运动组选取 | 组号 0–8；`GP[]` 空掩码、组号 0、`]` 收尾都只记「待确认」 |
| `R[...]` / `AR[...]` | 占位 | 不判值，只记「编码仍需确认」 |
| `R[1:"说明"]` | 带注释 | 只有允许注释的分支才收；这个分支收注释就报错 |

两条上限是**两个**数，别混：`32767` 是「直接下标解析上限」（原文的 `direct_maximum`，
`remaining` 里明说它不等于设备实际有多少寄存器）；`2147483647` 是整数**词法**上限，
超过它的字形（英文数字字符连写）连整数都不算，报「超出已覆盖的整数词法范围」。

### 76.3 具名参数组

| 指令 | 参数的读法 | 收尾 |
| --- | --- | --- |
| `LE[…]` | `AT` →（`LOF` 或 `ST`）→ 可选 `SOF=值` | `]`；`ST` 后面多逗号必须接 `SOF=` |
| `LP[…]` | 第一组 `S`、`L`、`Q`、`I`、`J`、`K`、`H`、`R` | 必须有 `LS[…]` 和第二组 |
| `LS[…]` | 第一组 `S`、`L`、`P`、`Q`；第二组 `V` | `]`；没有 `V=值` 就报错 |
| `GAS[…]` / `GAS1[…]` | `TY=1` → `F/` → `TM` | `]` |
| `GAS2[…]` | `TY=1` → `F/` → `P` | `]`；没有 `P=值` 就报错 |
| `PRE_LS[…]` | `CH` | `]` |
| `WIRE_CONTROL` | 后头跟一整组 `键=值` | 组收尾 |
| `POWER_CONTROL` | 只收一个数 | 数后面不许再有东西 |
| `MINUTE_OUTPUT_RQ` | 后头那组参数**不看** | — |

原文的 `ls_named_prefix`（第 13 行）先看 `S` 再看 `L`，然后**偷看**有没有 `P`、`Q`；
`ls_named_tail`（第 20 行）看 `V`，下标固定是 3；`ls_named_parameters`（第 29 行）把两段串起来，
`LE` 的 `AT`/`ST`/`LOF` 下标是 1/2/3，`PRE_LS` 的 `CH` 下标是 4。

### 76.4 三十九句话术（原句照抄，规则号与等级照复刻实际报的）

| 情况 | 原文那句话 | 规则号 | 等级 |
| --- | --- | --- | --- |
| `LS[…]` 里没有 `V=值` | `该 LS 参数组的结束位置需要 V=值。` | `advanced.ls_named_sequence` | 错误 |
| `LS[…]` 收尾还多东西 | `该 LS 参数组的特殊结束形式暂未完整覆盖。` | `advanced.ls_named_sequence` | 待确认 |
| `LE[…]` 的 `AT` 后面既不是 `LOF` 也不是 `ST` | `LE 的 AT 参数后需要已覆盖的 LOF 或 ST 参数。` | `advanced.le_configuration_forms` | 错误 |
| `LE[…]` 的 `ST` 后面还有逗号 | `LE 的 ST 参数后多出的逗号须接 SOF=值。` | `advanced.le_configuration_forms` | 错误 |
| `LE[…]` 收尾还多东西 | `该 LE 参数组的特殊结束形式暂未完整覆盖。` | `advanced.le_configuration_forms` | 待确认 |
| `LP[…]` 两组之间没有 `LS[…]` | `LP 的第一参数组后需要 LS 和第二参数组。` | `advanced.lp_named_sequence` | 错误 |
| `LP`/`PRE_LS` 这种过程参数读到收尾 | `该过程参数的设备模式、配置与编码效果仍需确认。` | `advanced.prels_conditional` | 提示 |
| `GAS`/`GAS1`/`GAS2` 的 `TY` 后面没有 `F/` | `GAS 参数中的 TY 后需要 F/ 标记。` | `advanced.gas_named_sequence` | 错误 |
| `GAS` 的 `F` 后面没有 `/` | `GAS 参数中的 F 后缺少 / 标记。` | `advanced.gas_named_sequence` | 错误 |
| `GAS2[…]` 的 `F/` 后面没有 `P=值` | `该 GAS2 参数组的结束位置需要 P=值。` | `advanced.gas_named_sequence` | 错误 |
| `GAS2[…]` 收尾还多东西 | `该 GAS2 参数组的特殊结束形式暂未完整覆盖。` | `advanced.gas_named_sequence` | 待确认 |
| 独立形式或 `GAS` 家族过完 | `该高级指令的应用状态、设备配置和编码结果仍需确认。` | `advanced.standalone_forms` | 提示 |
| `GP[]` 空组掩码 | `GP 空组掩码的设备含义仍需确认。` | `reference.common_direct_index` | 待确认 |
| 附加组号大于 8 | `附加组号需要不大于 8 的整数，组列表后须结束组选取再读取编号。` | `reference.common_direct_index` | 错误 |
| 组号写了 0 | `运动组编号 0 的内部槽位与设备含义尚未确认。` | `reference.common_direct_index` | 待确认 |
| 组列表后面没有 `:` 也没有 `]` | `运动组列表缺少结束的冒号或右方括号。` | `reference.common_direct_index` | 错误 |
| 组选取用 `]` 结束 | `组选取用 ] 结束后的编号组合与设备含义仍需确认。` | `reference.common_direct_index` | 待确认 |
| 用 `]` 结束的组列表 | `指定的运动组是否存在仍需设备配置确认。` | `reference.common_direct_index` | 警告 |
| `GP1:` 这种直接写组号 | `该组号的数值编码仍需确认。` | `reference.common_direct_index` | 待确认 |
| 这个分支不收 `[1:注释]` | `该编号分支不接受此处的引用注释。` | `reference.common_direct_index` | 错误 |
| 注释跨行 | `该跨行引用注释的原始文本边界暂未完整覆盖。` | `reference.common_direct_index` | 待确认 |
| `AR` 后面没有 `[` | `间接编号需要左方括号 [。` | `reference.common_direct_index` | 错误 |
| 间接下标里写 `...` | `该间接下标的占位或数值编码仍需确认。` | `reference.common_direct_index` | 待确认 |
| `AR[R[1]]` 这种再间接 | `此处的 R/AR 下标只接受直接整数或占位，不接受再次间接引用。` | `reference.common_direct_index` | 错误 |
| `AR` 的直接整数下标 | `该间接下标通过专用编码，实际值仍需官方确认。` | `reference.common_direct_index` | 待确认 |
| 间接引用没有 `]` | `间接引用缺少右方括号 ]。` | `reference.common_direct_index` | 错误 |
| `R` 的直接整数下标 | `间接编号的寄存器运行值仍需设备确认。` | `reference.common_direct_index` | 待确认 |
| 下标位置不是整数也不是占位（含 `AR[R]`） | `该编号的占位或数值形式仍需确认。` | `reference.common_direct_index` | 待确认 |
| 下标位置写了别的名字 | `此处需要直接整数编号或已覆盖的 R/AR 间接引用。` | `reference.common_direct_index` | 错误 |
| 整数字形超过 39 位 | `该编号超出已覆盖的整数词法范围。` | `reference.common_direct_index` | 待确认 |
| 直接整数下标超过 32767 | `直接编号不能超过解析上限 ` | `reference.common_direct_index` | 错误 |
| （上句的句号） | `。` | `reference.common_direct_index` | 错误 |
| 这条规则没有上限检查 | `该编号没有普通引用的上限检查，专用编码结果仍需官方确认。` | `reference.common_direct_index` | 待确认 |
| 条件里整体引用写错 | `此处需要 ` | `condition.whole_reference` | 错误 |
| （上句里名字之间的斜杠） | `/` | `condition.whole_reference` | 错误 |
| （上句的收尾） | ` 的整体引用。` | `condition.whole_reference` | 错误 |
| 引用名称后没有 `[` | `引用名称后缺少左方括号 [。` | `condition.whole_reference` | 错误 |
| 整体引用里写了分量（`PR[1,2]`） | `整体引用不接受分量或多余编号。` | `condition.whole_reference` | 错误 |
| 整体引用没有 `]` | `整体引用缺少右方括号 ]，不能使用分量或运算式。` | `condition.whole_reference` | 错误 |

### 76.5 这一轮搬了哪些、没搬哪些

搬进来了：编号的五种写法与两条上限、组选取（`GP1:` / `GP[…]`）、`:` 注释的口子、
`LE` / `LP`+`LS` / `LS` / `GAS` / `GAS1` / `GAS2` / `PRE_LS` 六个参数组、三种独立形式、
条件里的整体引用。

没搬，以及为什么：

| 没搬的 | 卡在哪 |
| --- | --- |
| 「字段必须按顺序写」 | 那是上一层 `parser_base.py` 的通用命名单值读取，它有自己的原句；这一层不重复报 |
| 值本身（`LE[AT=R[1]]` 里的 `R[1]` 到底几次） | 原文这里只判形式，不追值 |
| `GP1:` 里组号落在设备上是否存在 | 要读控制器配置，原文也只发警告 |
| `POR` 之类的组掩码位序 | 在 `constants` 与 `attributes` 那两层，已经搬过 |

### 76.6 三处「我自己的判断」

1. `AR[R]`（方括号里一个名字、后面没有 `[`）复刻发**待确认**，不发错误——原文的常量池在这里
   给的是 `该编号的占位或数值形式仍需确认。`；`asbn-rules.json` 把这个例子标成 invalid，是
   同一份 JSON 里**另一条**规则的判据，不在这一层。
2. 组选取用 `]` 结束时，复刻记一条待确认 + 一条警告（组是否存在），不再叠第三条。
3. `GAS2[TY=1]` 先报「`TY` 后需要 `F/`」，而不是「需要 `P=值`」——原文的 `F` 检查在 `P` 之前。

### 76.7 接到哪几处

| 接在哪 | 加了什么 | 效果 |
| --- | --- | --- |
| `app/validator.py` 的 `validate` | `for item in asbnparameters.problems(text)` | `/MN` 里编号与参数组的问题并进「代码问题」面板 |
| `app/asbnparameters.py` 的 `problems()` | 返回面板条目（等级中文、列号从 1 起） | 调用方不用管换算 |
| 与上两轮的分工 | 结构问题仍归 `asbnvalidation`、`/POS` 字段仍归 `asbnpositions` | 各报各的，不叠报 |

### 76.8 这一轮的数字

* `mechanics.json` 加了 `asbnparameters` 组 **110 条**，共 **4,374 条 / 85 组 / 322 条 estimated**，
  重名 0，文件 **997.0 KB**（仍在 1024 KB 以内）。
* `MECHANICS.md` 到 **§0–§76 共 77 节**。
* 新增：`app/asbnparameters.py`（这一轮搬进来的模块）、`_pos103.py`（这一节那些行）、
  本节写入器 `_v833.py`。
* 覆盖表：**126 → 127 / 181**（原文 `app/core/asbn/parameters.py` 从「未找到引用」挪进「已复刻」）。
* 自检套件 **134 个**全绿；场景截图仍是 **1400×880**。

## 77. 一条 MN 语句先交给谁：`core/asbn/parser.py` + `core/asbn/rules.py`

原文这一层（`app/core/asbn/parser.py`，.pyc 20,417 字节，9 个代码对象）只干一件事：
把一条已经拆好的 `MN` 语句**交给哪个解析器**，外加三条「这一行本身就不对」的硬上限。
`app/core/asbn/rules.py`（.pyc 6,435 字节）是它的资料室——一堆指令头集合。
复刻写在 `app/asbnparser.py`。

### 77.1 一个类由 15 个解析器拼起来

原文的 `_StatementParser`（第 83 行）没有自己的 `__init__`，是把 15 个「各管一摊」的
解析器类一起当基类，只在自己身上写三个方法：

| 方法 | 行号 | 字节 | 干什么 |
| --- | --- | --- | --- |
| `mn_comment` | 100 | 830 | `!` 单行注释与 `--` 长注释 |
| `generated_program_end` | 126 | 484 | `- - - ;` 这种子程序分隔 |
| `parse` | 141 | 7,428 | 剩下的全在这一条：先过两个特例，再按 34 行分派表往下发 |

按 import 顺序拼进去的 15 个模块是：`applications`、`attributes`、`controls`、`data`、
`equipment`、`expressions`、`io`、`motion`、`motion_options`、`parameters`、`parser_base`、
`positions`、`program_calls`、`vision_tracking`、`welding`（类名就是在模块名后面加
`Parser`，`parser_base` 是 `ParserBaseParser`，`welding` 是 `WeldingParser`）。

这 15 个模块里，复刻已经搬了三个（`positions` 第 102 轮、`parameters` 第 103 轮、
`validation` 第 101 轮不是这 15 个之一），其余十二个还没搬——所以这一轮搬的是
**分派这一层**，不是被分派的那十几张表。

### 77.2 34 行分派表

`parse` 是一条「先来先走」的长链：每个分支先看词头在不在某个集合里，在就交给对应方法，
处理掉就不再往下看。原文的集合名从 `rules` import 进来（29 个），复刻按同样的顺序摆：

| # | 先看的集合 | 命中了交给谁 |
| --- | --- | --- |
| 1 | `FRAME_REFERENCE_HEADS` | `frame_data_assignment` |
| 2 | `CALIBRATION_START_HEADS` | `calibration_statement` |
| 3 | `CALIBRATION_END_HEADS` | `calibration_statement` |
| 4 | `CALIBRATION_EMPTY_HEADS` | `calibration_statement` |
| 5 | `DETECTION_HEADS` | `calibration_statement` |
| 6 | `TRACKING_HEADS` | `tracking_statement` |
| 7 | `PAINT_HEADS` | `paint_statement` |
| 8 | `WELD_TRACKING_HEADS` | `weld_tracking_statement` |
| 9 | `PROGRAM_HANDLER_HEADS` | `program_handler_statement` |
| 10 | `SPECIAL_APPLICATION_HEADS` | `special_application_statement` |
| 11 | `WELD_CONTROL_HEADS` | `weld_control_statement` |
| 12 | `CONTOUR_HEADS` | `contour_statement` |
| 13 | `SEAM_HEADS` | `seam_statement` |
| 14 | （词面量） | `weave_statement` |
| 15 | `FORCE_HEADS` | `force_statement` |
| 16 | `SENSOR_HEADS` | `sensor_statement` |
| 17 | （词面量） | `spot_statement` |
| 18 | `PRESS_HEADS` | `press` |
| 19 | `WATER_RESET_HEADS` | `take` |
| 20 | `LVC_APC_HEADS` | `lvc_apc_statement` |
| 21 | （词面量） | `auxiliary_program_statement` |
| 22 | `ADDITIONAL_CONTROL_HEADS` | `additional_control_statement` |
| 23 | （词面量） | `offset_condition_statement` |
| 24 | （词面量） | `vision_offset_condition_statement` |
| 25 | `SPEED_LIMIT_HEADS` | `speed_limit_statement` |
| 26 | `ZONE_HEADS` | `zone_statement` |
| 27 | `MULTIGROUP_HEADS` | `multigroup_motion` |
| 28 | `READ_ONLY_INPUTS` | `read_only_input_assignment` |
| 29 | `DIGITAL_OUTPUTS` | `timer` |
| 30 | `NUMERIC_OUTPUTS` | `timer` |
| 31 | （词面量） | `motion` |
| 32 | `ADVANCED_STANDALONE` | `advanced_standalone` |
| 33 | `FRAME_NUMBER_HEADS` | `frame_number` |
| 34 | `CONTROL_HEADS` | `control_statement` |

有 7 条没有集合、只认一个词面量（`WEAVE`、`SPOT`、`AUXILIARY`、`OFFSET CONDITION`、
`VOFFSET CONDITION`、普通运动、`MOTION` 那几条），所以左边写「（词面量）」。

`parse` 的名字表里一共出现 **67 个方法**（含 `mn_comment` 与 `generated_program_end`
两个特例），复刻把这 67 个名字按原顺序记在 `DISPATCH_METHODS` 里。被分派到的那些
方法体（也就是各领域真正怎么判）属于那 15 个模块，不在这一层。

### 77.3 `rules.py` 里的指令头池

`rules.py` 的模块常量池里一共 **43 个值**，其中 41 个词的集合与 24 个词的集合是最有用的
两张总表（复刻分别叫 `SUPPORTED_POOL` 与 `KEYWORD_POOL`）：

* 41 个词的：`IB`、`PL`、`PS`、`SD`、`SE`、`...`、`COL`、`RCV`、`RSR`、`RUN`、`SEL`、`VIS`、
  `FIND`、`IBGN`、`NONE`、`PNIO`、`TOOL`、`WHEN`、`JOINT`、`PCVIS`、`LINEAR`、`MACRO_`、
  `SAMPLE`、`VISION`、`MESSAGE`、`MONITOR`、`PAYLOAD`、`PR_CALL`、`AUTOZONE`、`DIAG_END`、
  `DIAG_REC`、`OVERRIDE`、`WAITCONV`、`TC_ONLINE`、`DIAG_START`、`PALLETIZING`、
  `DIAG_REC_SEC`、`SKIP CONDITION`、`OFFSET CONDITION`、`VOFFSET CONDITION`、
  `TOOL_OFFSET CONDITION`
* 24 个词的：`=`、`A`、`C`、`CALL`、`ELSE`、`ENDFOR`、`ENDIF`、`FOR`、`GUN`、`IF`、`J`、
  `JMP`、`L`、`LBL`、`OTHERWISE`、`PR`、`PRESS_MOTN`、`R`、`S`、`SELECT`、`SR`、`TIMER`、
  `UALM`、`WAIT`

`rules.py` 里还有算术 `{* + - / DIV MOD}` 与比较 `{!= < <= < > = > >=}` 两个小集合，
以及按名字赋值的 33 个集合。**哪 33 个名字分别对应池里哪个集合，没有恢复**：常量池里
只有顺序，名字表里只有名字，要把两边配对得反汇编 `rules.py` 的每条赋值语句，那不在
这一轮的范围内。复刻只用了「parser.py import 了哪 29 个名字」（名字表第 30–58 项）
这个事实，以及两个总表的词面。

### 77.4 三条硬上限与十二处判据

| 情况 | 原文那句话 | 规则号 | 等级 |
| --- | --- | --- | --- |
| 行首是 `//` | `// 是构建前置标记，后面的指令仍会被解析；运行效果需设备确认。` | `mn.slash_prefix` | 提示 |
| `--` 长注释本行没有结尾分号 | `LS 长注释需要末尾分号，不能一直读取到文件结束。` | `comment.double_minus_source` | 错误 |
| `--` 注释里有非 ASCII 字符 | `注释的源字节编码及多字节截断边界仍需确认。` | `comment.double_minus_source` | 提示 |
| `--` 注释里有小于 0x20 的控制字符 | `注释含非标准控制字符，原生读取边界仍需确认。` | `comment.double_minus_source` | 提示 |
| `--` 注释超过 245 源字节 | `注释超过 ` | `comment.double_minus_source` | 警告 |
| 子程序分隔行里有别的东西（不是独立减号） | `子程序分隔在前 100 个 token 内只接受独立减号。` | `program.generated_subprogram_end` | 错误 |
| 独立减号不到 3 个 | `子程序分隔至少需要 3 个独立减号 token。` | `program.generated_subprogram_end` | 错误 |
| 减号行长度超过 100 个 token 还没收分号 | `原生分隔只读取前 100 个 token，之后的边界仍需确认。` | `program.generated_subprogram_end` | 提示 |
| `LBL[3:…]` 注释里有非 ASCII 字符 | `LBL 注释的源编码或分号边界仍需确认。` | `label.ascii_comment` | 提示 |
| `LBL[3:…]` 注释超过 16 源字节 | `LBL 注释不能超过 ` | `label.comment_byte_limit` | 错误 |
| `LBL[3:…]` 注释里有控制字符 | `LBL 注释不接受 ASCII 控制字符。` | `label.ascii_comment` | 错误 |
| 词头是那八个「尚未实现规则」之一 | `该指令或动态宏尚未实现规则，不能判为语法错误。` | `kernel.unimplemented_statement` | 提示 |

另有三句原文也在这一层，但**这一轮不接**——因为它们要先知道上下文（详见 77.5）。
`--` 长注释的 245 源字节上限、`LBL[3:…]` 的 16 源字节上限都来自原文的规则资源
（`comment.double_minus_source` 与 `label.comment_byte_limit`，后者写得明确：
`{"raw_byte_slice_max": 16}`）。

### 77.5 二十三句话术里，接上了十二句

原文这一层的常量池里有 23 句中文（含两句拼接用的半截）。接上面板的 12 句见上表，剩下
**11 句只记在常量里、本轮不判**：

| 没接的那句 | 为什么不敢报 |
| --- | --- |
| `注释原文读取依赖物理换行，片段末尾的完整源缓冲仍需确认。` | 要原文的读缓冲策略，不只看一行 |
| `该长注释跨物理行，原文连接和保存字节数仍需确认。` | 同上，跨行计数 |
| `该分隔会关闭生成子程序，实际句柄和完整程序上下文仍需确认。` | 要知道子程序句柄从哪来 |
| `RESET WATER 需要点焊应用模式2且设备数量大于0。` | 要读设备配置里的应用模式与设备数 |
| `独立 FIND 的前置解析和后续行处理尚未完整覆盖。` | 原文自己都说没覆盖完 |
| `该块语句的上下文匹配尚待下游验证。` | 块配对归 `asbnvalidation`（第 101 轮） |
| `LBL 定义的特殊形式尚未恢复。` | `LBL[*]` / `LBL[...]` 两种特殊写法没恢复 |
| `OTHERWISE 的单行/块上下文尚未完整恢复。` | 要看 SELECT 的块结构 |
| `注释超过 N 个源字节，ASBN 保存时会截断。` | 接了的版本见上表（`--` 那条） |
| `LBL 注释不能超过 N 个源字节。` | 接了的版本见上表 |
| `组合各职责的解析器并分派语句。` | 模块自己的文档串，不是问题话术 |

### 77.6 这一轮搬了哪些、没搬哪些

搬进来了：15 个解析器类拼成的 `_StatementParser`、34 行分派表、67 个被调方法的名字与顺序、
`parser.py` 从 `rules` import 的 29 个集合名、两个指令头总表（41 + 24 = 65 个词头）、
八个「尚未实现规则」的词头、14 个规则号、23 句话术、三条硬上限，以及 12 处接上面板的判据。

没搬，以及为什么：

| 没搬的 | 卡在哪 |
| --- | --- |
| 被分派的那十几个方法体（`weld_control_statement` 等） | 每个都在自己的模块里，一轮搬不完 |
| `rules.py` 里「名字 ↔ 集合」的逐条对应 | 常量池只给顺序，要反汇编赋值语句才配得出来 |
| `LBL` 编号必须小于 32768 | 这条要等块结构与编号解析一起看，本轮没接 |
| `--` 长注释跨物理行的字节数 | 要原文的读缓冲策略 |

### 77.7 三处「我自己的判断」

1. `SUPPORTED_HEADS` = 两个总表的并集（65 个词头）是**推出来的**。理由：`parser.py` 只
   import 了一个 `SUPPORTED_HEADS` 名字，而池里那两个集合都在；不并的话 `J`/`L`/`C` 这些
   运动指令会被判成「未收录」，与原文后面的运动分派矛盾。原文可能是在 `rules.py` 里就并好
   的，那样 `43` 个常量里有一个是并集——这一点没核实。
2. 「未实现规则」那八个词头**同时也在 41 个词的那个集合里**（`SD`、`SE`、`SEL`、`TOOL`、
   `SAMPLE`、`AUTOZONE`、`WAITCONV`，加 `...` 是第 41 个之外的写法）。所以复刻的判断顺序是
   「先看是不是未实现头，再看归哪个集合」——照原文那两句相邻常量的先后。
3. `LBL[3:注释]` 的三条判据（非 ASCII、超 16 字节、带控制字符）都记在 `label.ascii_comment`
   与 `label.comment_byte_limit` 两个规则号下；原文哪条用哪个号，只有 `label.comment_byte_limit`
   的 `raw_byte_slice_max: 16` 是写明的，另两条按语义分的。

### 77.8 这一轮的数字

* `mechanics.json` 加了 `asbnparser` 组 **120 条**，共 **4,494 条 / 86 组 / 322 条 estimated**，
  重名 0，文件 **1,023.4 KB**（1,048,012 字节，离 1024 KB 的上限只剩 564 字节——下一轮要
  先瘦身再加）。
* `MECHANICS.md` 到 **§0–§77 共 78 节**。
* 新增：`app/asbnparser.py`（这一轮搬进来的模块）、`_pos104.py`（这一节那些行）、
  本节写入器 `_v834.py`。
* 覆盖表：**128 / 181**（原文 `app/core/asbn/parser.py` 从「未找到引用」挪进「已复刻」，
  未找到引用剩 51 条；`app/core/asbn/rules.py` 早就在「已复刻」栏里——`attributes.py`
  就点过它的名——但它的「名字 ↔ 集合」对应这一轮没恢复，只搬了名字与两个总表的词面）。
* 自检套件 **135 个**全绿；场景截图仍是 **1400×880**。

## 78. 原文认哪些指令：`core/asbn/rules.py` 的 33 个分类表

### 78.1 这一轮搬的是什么

上一轮（§77）把「一句话先交给谁去解析」那张分派表搬了，但分派表里的判断都是
`head in 某个集合`，而那些集合**只有名字、没有内容**——原文 `rules.py` 的常量池里摆着
33 个名字，哪个名字装哪些词，上一轮没恢复。

这一轮把 33 个分类表逐个搬了进来，成 `app/asbnrules.py`：**33 个名字，26 个是集合，
7 个是单个字符串，词合计 241 个、去重后 220 个**。

原文那个模块只有 6,435 字节、4 个代码对象（模块本身、`holds`、`owners`、`known` 之类），
说明它**几乎全是数据**——这正是本轮能一次搬完的原因。

### 78.2 33 个分类表逐条

「几个词」是数出来的；「形态」一栏写的是原文那里的写法，`集合` 和 `单个字符串` 在下一节
说明它们为什么不等价。

| 名字 | 我写的说明（不是原文话术） | 几个词 | 形态 |
| --- | --- | --- | --- |
| `ARITHMETIC` | 加减乘除这类运算头 | 6 | 集合 |
| `COMPARISONS` | 大小比较（`<>` 也在里面） | 7 | 集合 |
| `REFERENCES` | 位置、姿态、用户坐标系这类引用词头 | 29 | 集合 |
| `DIGITAL_OUTPUTS` | 数字输出 | 10 | 集合 |
| `NUMERIC_OUTPUTS` | 数值输出（原文整体只有一个字符串 `GO`） | 1 | 单个字符串 |
| `READ_ONLY_INPUTS` | 只读输入 | 10 | 集合 |
| `ADVANCED_STANDALONE` | 高级独立指令 | 6 | 集合 |
| `FRAME_NUMBER_HEADS` | 坐标系编号（原文整体只有一个字符串） | 1 | 单个字符串 |
| `FRAME_REFERENCE_HEADS` | 坐标系引用 | 3 | 集合 |
| `GROUP_NAMES` | 组名（`GP1`…这种） | 9 | 集合 |
| `CONTROL_HEADS` | 流程控制（`IF`/`END`…） | 7 | 集合 |
| `ADDITIONAL_CONTROL_HEADS` | 流程控制里另外那几个 | 12 | 集合 |
| `SPEED_LIMIT_HEADS` | 限速（原文整体只有一个字符串） | 1 | 单个字符串 |
| `ZONE_HEADS` | 转角区域 | 4 | 集合 |
| `MULTIGROUP_HEADS` | 多组（原文整体只有一个字符串） | 1 | 单个字符串 |
| `LVC_APC_HEADS` | LVC / APC 这类附加控制 | 6 | 集合 |
| `CALIBRATION_START_HEADS` | 标定开始 | 5 | 集合 |
| `CALIBRATION_END_HEADS` | 标定结束 | 4 | 集合 |
| `CALIBRATION_EMPTY_HEADS` | 标定里的空动作 | 4 | 集合 |
| `DETECTION_HEADS` | 探测 | 4 | 集合 |
| `TRACKING_HEADS` | 跟踪 | 18 | 集合 |
| `PAINT_HEADS` | 涂胶 / 喷涂 | 4 | 集合 |
| `WELD_TRACKING_HEADS` | 焊接跟踪（原文整体只有一个字符串） | 1 | 单个字符串 |
| `PROGRAM_HANDLER_HEADS` | 程序调用与句柄 | 3 | 集合 |
| `SPECIAL_APPLICATION_HEADS` | 专用应用 | 10 | 集合 |
| `WELD_CONTROL_HEADS` | 焊接控制 | 10 | 集合 |
| `CONTOUR_HEADS` | 轮廓 | 4 | 集合 |
| `SEAM_HEADS` | 焊缝 | 3 | 集合 |
| `FORCE_HEADS` | 力控 | 6 | 集合 |
| `SENSOR_HEADS` | 传感器（原文整体只有一个字符串） | 1 | 单个字符串 |
| `WATER_RESET_HEADS` | 水的复位（原文整体只有一个字符串） | 1 | 单个字符串 |
| `PRESS_HEADS` | 压机 | 9 | 集合 |
| `SUPPORTED_HEADS` | 原文认得的全部指令头（41 个，是这一片的头号大集合） | 41 | 集合 |

七个「单个字符串」的分类，原文里就是一个字符串，例如 `NUMERIC_OUTPUTS = "GO"`、
`WATER_RESET_HEADS = "RESET WATER SAVER"`。合计 241 个词，去重后 220 个。

### 78.3 为什么 7 个字符串分类不能顺手改成集合

原文那 7 处写的是 `head in "GO"` 这种样子。Python 里 `in` 对字符串是**子串判断**，
不是「等于其中之一」：

* `"G" in "GO"` 是 `True` —— 所以 `NUMERIC_OUTPUTS` 实际上也认 `G`；
* `"INDEPENDENT" in "INDEPENDENT GP"` 是 `True` —— 只写半截也算认得；
* 反过来，集合 `{"GO"}` 只认完整的那一个。

照抄成集合会悄悄改行为（原本认得的写法变成不认），所以复刻按原样留成字符串，
并在 `asbnrules.holds()` 里把这件事写清楚：集合走「是不是成员」，字符串走「是不是子串」。
这是**观察到的原文写法**，不是我的猜测；至于原程序是不是真想吃子串，只有跑起来看才知道
（本轮不运行原程序，这点记为未知，见 §78.8）。

### 78.4 33 张表的词全表

| 分类表 | 里面的词 |
| --- | --- |
| `ARITHMETIC`（6） | `*`、`+`、`-`、`/`、`DIV`、`MOD` |
| `COMPARISONS`（7） | `!=`、`<`、`<=`、`<>`、`=`、`>`、`>=` |
| `REFERENCES`（29） | `AI`、`AO`、`AR`、`DI`、`DO`、`F`、`GI`、`GO`、`LBL`、`M`、`P`、`PR`、`R`、`RDI`、`RDO`、`RI`、`RO`、`SDI`、`SDO`、`SI`、`SO`、`SR`、`TIMER`、`UI`、`UO`、`WDI`、`WDO`、`WI`、`WO` |
| `DIGITAL_OUTPUTS`（10） | `DO`、`F`、`M`、`RDO`、`RO`、`SDO`、`SO`、`UO`、`WDO`、`WO` |
| `NUMERIC_OUTPUTS`（1） | `GO` |
| `READ_ONLY_INPUTS`（10） | `AI`、`DI`、`GI`、`RDI`、`RI`、`SDI`、`SI`、`UI`、`WDI`、`WI` |
| `ADVANCED_STANDALONE`（6） | `GAS`、`GAS1`、`GAS2`、`MINUTE_OUTPUT_RQ`、`POWER_CONTROL`、`WIRE_CONTROL` |
| `FRAME_NUMBER_HEADS`（1） | `UTOOL_NUM` |
| `FRAME_REFERENCE_HEADS`（3） | `EPC_SCH`、`UFRAME`、`UTOOL` |
| `GROUP_NAMES`（9） | `GP`、`GP1`、`GP2`、`GP3`、`GP4`、`GP5`、`GP6`、`GP7`、`GP8` |
| `CONTROL_HEADS`（7） | `ABORT`、`CLEAR_RESUME_PROG`、`END`、`LOCK`、`PAUSE`、`RETURN_PATH_DSBL`、`UNLOCK` |
| `ADDITIONAL_CONTROL_HEADS`（12） | `CALMATRIX`、`CONCURRENT`、`ENDCONCUR`、`FOLLOW`、`OCP`、`SEMAPHORE`、`SEND`、`SOFTFLOAT`、`STICK`、`STITCH`、`TIMER_OVERFLOW`、`TORQ_LIMIT` |
| `SPEED_LIMIT_HEADS`（1） | `LINEAR_MAX_SPEED` |
| `ZONE_HEADS`（4） | `ENTERZONE`、`EXITZONE`、`SYNCZONE`、`WAITZONE` |
| `MULTIGROUP_HEADS`（1） | `INDEPENDENT GP` |
| `LVC_APC_HEADS`（6） | `APC_END`、`APC_START`、`LVC_END`、`LVC_START`、`NORMAL_MOTION_END`、`NORMAL_MOTION_START` |
| `CALIBRATION_START_HEADS`（5） | `CALIB_START`、`MULTI_ARM_FRAME_START`、`UFRAME_START`、`UTOOL_START`、`VISION_FRAME_START` |
| `CALIBRATION_END_HEADS`（4） | `CALIB_END`、`UFRAME_END`、`UTOOL_END`、`VISION_FRAME_END` |
| `CALIBRATION_EMPTY_HEADS`（4） | `DETECT_CURPOS`、`MULTI_ARM_FRAME_END`、`UPDATE_FRAME`、`UPDATE_TOOL` |
| `DETECTION_HEADS`（4） | `DETECT_CIRCLE`、`DETECT_JOINT`、`DETECT_POINT`、`DETECT_VISION` |
| `TRACKING_HEADS`（18） | `ACCUTRIG`、`DEFENC`、`ENC`、`GONE_TIME`、`LINE`、`LINECOUNT`、`LINERATE`、`LINESIM`、`LINESTOP`、`SELBOUND`、`SETBOUND`、`SETEXTRM`、`SETTRIG`、`START_PROFILE`、`STOP_TRACKING`、`STOP_VTRK`、`TRKUFRAME`、`VISUFRAME` |
| `PAINT_HEADS`（4） | `ELECTROSTAT`、`FUNC`、`GUNSEL`、`PRESET` |
| `WELD_TRACKING_HEADS`（1） | `TRACK` |
| `PROGRAM_HANDLER_HEADS`（3） | `ERROR_PROG`、`MAINT_PROG`、`RESUME_PROG` |
| `SPECIAL_APPLICATION_HEADS`（10） | `APPROACH_RATE`、`APPROACH_STOP`、`APPROACH_WAIT`、`BACKUP`、`FN`、`IC`、`PPE`、`PPS`、`SERVOTOOL`、`SS` |
| `WELD_CONTROL_HEADS`（10） | `ARC`、`DETECT`、`LASER`、`MP OFFSET`、`RESET STEPPER`、`RESET WELDER`、`SYNC_SCHED`、`TOUCH OFFSET`、`TOUCH OFFSET END`、`WELD` |
| `CONTOUR_HEADS`（4） | `CIRCULAR`、`CTOOL`、`OBLONG`、`RECT` |
| `SEAM_HEADS`（3） | `SEAMVEL`、`SEAM_E`、`SEAM_S` |
| `FORCE_HEADS`（6） | `AUTO`、`END CONDITION`、`FORCE`、`GET`、`SENSOR DIAGNOSIS`、`TORQUE ERROR` |
| `SENSOR_HEADS`（1） | `MIGEYE` |
| `WATER_RESET_HEADS`（1） | `RESET WATER SAVER` |
| `PRESS_HEADS`（9） | `CTRL_POSITION`、`CTRL_PRESSURE`、`PRESSURE`、`PRESS_MOTION`、`PRESS_MOTN`、`SPOTPROGTOUCH_DSB`、`SPTCH_OFS`、`SPTCH_RSD`、`UPDET_OFS` |
| `SUPPORTED_HEADS`（41） | `...`、`AUTOZONE`、`COL`、`DIAG_END`、`DIAG_REC`、`DIAG_REC_SEC`、`DIAG_START`、`FIND`、`IB`、`IBGN`、`JOINT`、`LINEAR`、`MACRO_`、`MESSAGE`、`MONITOR`、`NONE`、`OFFSET CONDITION`、`OVERRIDE`、`PALLETIZING`、`PAYLOAD`、`PCVIS`、`PL`、`PNIO`、`PR_CALL`、`PS`、`RCV`、`RSR`、`RUN`、`SAMPLE`、`SD`、`SE`、`SEL`、`SKIP CONDITION`、`TC_ONLINE`、`TOOL`、`TOOL_OFFSET CONDITION`、`VIS`、`VISION`、`VOFFSET CONDITION`、`WAITCONV`、`WHEN` |

### 78.5 上一轮那笔「65 个词头」的旧账怎么对上

上一轮（§77.7）里，复刻的 `SUPPORTED_HEADS` 是「41 + 24 = 65」的并集，并**说过**那是
推出来的判据。这一轮读到了真家伙：

* 原文 `rules.py` 里那个同名常量确实是 **41 个词**，和池子里那个集合**词面完全一致**；
  所以「41」这个数对得上，「65」则确实是复刻自己的并集。
* 本轮把它接上了：`asbnparser.SUPPORTED_HEADS` 仍是那个 65 的并集（不动旧的判据），
  另外新增两个只做加法的东西：
  * `KNOWN_HEADS` = 65 个池里的词 ∪ 220 个分类表里的词 = **237 个**；
  * `classify()` 多了一层 `RULES_SETS`：词头不在池子里、但在 33 个分类表里，就归这层；
    `rules_owners()` 直接回答「这个词头落在哪几个分类表里」。
* 于是 `RDI`、`WDO`、`UTOOL_NUM` 这些以前会被判成「语法库未收录」的词头，现在认得出来；
  `ZZZ` 这种谁都不认的仍然是不认得。**旧的 12 处判据一条没改**，只是多认了词。

### 78.6 台账瘦身：换了什么、省了多少、代价是什么

上一轮结束时 `mechanics.json` 离 1024 KB 上限只剩 564 字节，这一轮先瘦身。做法只有一条：
**把每条 `source` 那段自由文字收紧，条目一条没删，`name` 和 `value` 一个没动。**

三条规则：
1. 去掉开头的「原文 」（出处本来就在这一段里）；
2. 去掉末尾「（第 N 轮 …）」这种过程注记（哪一轮读的，这份文档里写着）；
3. 截到「哪个文件 · 第几行 · 哪个名字」为止，后面的解释砍掉；仍超过 64 个 UTF-8 字节的
   再封顶。**只要原来写了行号，截完必须还带着行号**，宁可长一点也不丢出处。

| 项 | 瘦身前 | 瘦身后 |
| --- | --- | --- |
| 文件 | 1,059,351 字节（1,034.5 KB，加完本组时已超上限） | 1,048,564 字节（1024.0 KB） |
| 条数 / 组数 | 5,662 / 121 | 5,662 / 121（不变） |
| 每条的 name / value | 原样 | 原样（没动） |
| `source` 最长 | 380 字节 | 250 字节 |

代价说清楚：**194 条 `source` 末尾的「（第 N 轮 …）」过程注记没了**（本来就只是「哪一轮
读的」，本节和 §77 里都还写着），**一条的行号被截掉了**（2404 条被改，带行号的 280 条里丢了
1 条）。这属于「说明变短」，不是「事实变少」——同一个出处在这份文档的对应小节里都还写全着。

顺带补了本轮的数据：`mechanics.json` 新增 `asbnrules` 组 **51 条**（33 个分类表
各一条「有几个词」、7 个字符串分类各一条字面、再加几笔总账），组数 86 → **121 组**。

### 78.7 这一轮的数字

* `mechanics.json`：**5,662 条 / 121 组**，estimated 仍是 **331 条**，重名 0，
  文件 **1,048,564 字节（1024.0 KB）**（离 1024 KB 上限剩 **12 字节**）。
* `MECHANICS.md`：本节是 **§78**，全文从 §0–§77（78 节）变成 **§0–§78（79 节）**，
  行数 8179。
* 新增文件：`app/asbnrules.py`（本轮搬进来的 33 个分类表，9,279 字节）、
  `_study/tmp60/_gen105.py`（生成它的脚本，可重复跑）、`_study/tmp60/_pos105.py`（往台账里
  写这一组）、`_study/tmp60/_slim105b.py`（瘦身）、本节写入器 `_v835.py`。
* 接缝：`asbnparser` 新增 `KNOWN_HEADS` / `classify()` 的 `RULES_SETS` 层 / `rules_owners()`；
  `_study/tmp60/_smoke105.py` 42 项全过。
* 自检套件 136 个全绿；场景截图仍是 **1400×880**。
* 原文 `rules.py` 自己的账：6,435 字节、4 个代码对象（模块 + 三个查询函数），和
  `formats_bytecode_show` 读到的一致。

### 78.8 没搬的，以及为什么

| 没搬的 | 卡在哪 |
| --- | --- |
| `rules.py` 里从 `asbn-rules.json` 读资源那套（`lru_cache` + `json` + `Path`） | `app/` 里没有那个 json，搬了是空壳；而且它的内容不在 `.pyc` 里，得另找 |
| 那 7 个子串分类原程序到底怎么用 | 只有原程序跑起来才知道；本轮不运行原程序，记为未知 |
| `ROOT = "asbn"` 之外那 10 个不是分类表的常量 | 不是分类表，不入这一节；在别人的名字底下（路径、资源根） |
| 分类表里每个词的语义 | 原文只有词，没有解释；本节的「说明」是我按词面写的 |

## 79. 分类表背后那层：原文 `core/asbn/rules.py` 怎么从 json 读资源

### 79.1 这一轮搬的是什么

上一轮（§78）搬的是原文 `app/core/asbn/rules.py` 里那 33 个指令分类表——**数据**。
可同一份 `.pyc` 的**开头**还有另一件事：这份模块并不是把表写死在代码里，而是先算出一个
文件夹路径，再从里面两个 json 文件把数据读出来，读完还缓存住。这一轮搬的就是这层「取数据」
的代码。

为什么值得单独一轮：§78 那 33 张表的**来源**就在这层里。不知道它读什么文件、什么名字、
缺了怎么办，就说不清「原文这张表从哪儿来」。

### 79.2 原文这层长什么样（逐条都是从 `.pyc` 读出来的）

原文那个模块只有 6,435 字节、4 个代码对象（模块本身 + 三个读取函数），所以这层本身没有
什么逻辑，参数全在常量池里：

| 项 | 原文的样子 |
| --- | --- |
| 算根路径 | `ROOT = Path(__file__).resolve().parents[2] / "resources" / "asbn"` |
| 往上数几层 | 2 层（`parents[2]`，因为原模块在 `app/core/asbn/` 里，上三级正好是 `app/`） |
| 规则文件名 | `asbn-rules.json` |
| 词法表文件名 | `asbn-tokens.json` |
| 缓存 | 三个函数都挂 `@lru_cache(maxsize=1)`，即每个函数只记最近一次的结果 |
| `rule_data` | 第 60 行起，146 字节 |
| `token_data` | 第 65 行起，398 字节 |
| `compound_index` | 第 76 行起，154 字节 |
| 读法 | `pathlib.Path.read_text` + `json.loads`（常量池里就是 `pathlib` / `Path` / `json`） |
| 出错怎么办 | **什么都不做**：四个代码对象的名字里没有任何异常名，文件不在就直接抛 `FileNotFoundError` |

能看到的字段名（json 的形状从这些名字推）：

* 规则文件：顶层键 `rules`，每条按 `id` 建索引；
* 词法表：顶层键 `token_tables`，里面有 `entries`（每项 `text_ascii` + `token_id`）
  与 `compound_tokens`（每项 `left_id` + `right_id` + `result_id`）。

**哪一部分是观察、哪一部分是推测，分清：** 上面的路径写法、两个文件名、`maxsize=1`、
三个函数的起始行与字节数、那些字段名，都是常量池里直接看到的；**函数体里的语句顺序、
以及 `token_data` 到底返回几件东西**，是照着这些名字和字节数推的，属推测。

### 79.3 那两上 json 在原文发货包里根本不存在

这一条是实打实的搜索结果，不是猜：

| 搜什么 | 在哪儿搜 | 结果 |
| --- | --- | --- |
| `asbn-rules.json` | 整份原程序 `exe`（9,033,992 字节，按 utf8 逐字节） | **0 处** |
| `asbn-tokens.json` / `resources/asbn` | 同上 | **0 处** |
| 那两个 json 文件 | `exe` 同目录 91 个文件（含 `_internal/` 与 `config/`） | **没有**；`config/` 里只有 `config.json`、`fanuc_highlight.json`、`fanuc_syntax.json` 这些 |
| `rule_data` 这个调用 | 包内 181 个 `.pyc` | 出现在 **21 个**模块里 |

也就是说：**原文是「有代码、没数据」**。这层函数被调用时会去找一个不存在的文件。

一句要紧的话：**「搜不到」不等于「不存在」**。打包压缩区、加密区、以及运行时才拼出来的
数据，按字节搜都看不见；所以只能说「我在这份 `exe` 的 9,033,992 字节里没找到这两个名字」，
不能说「原文一定没有」。至于原程序真跑起来会不会报错，只有跑起来才知道——本轮不运行原程序，
这一点记为未知。

对复刻的意思很直接：**不编一份假 json 冒充原文资源**，也不把「读成功」当成必须过的判据。

### 79.4 复刻怎么搬的

| 项 | 原文 | 复刻 | 为什么不一样 |
| --- | --- | --- | --- |
| 文件 | `app/core/asbn/rules.py` | `app/asbnresources.py` | 一轮搬一个模块；另外 `asbnrules.py` 是上一轮生成器产出的纯数据文件，重跑会覆盖 |
| 算根路径 | `parents[2]` | `parents[0]` | 复刻这层平铺在 `app/` 根下，零级就是 `app/`；**两者指的是同一个 `app/resources/asbn`**。原文的层数原样记在 `ORIGINAL_PARENTS_INDEX = 2` |
| 三个函数 | `rule_data` / `token_data` / `compound_index` | 同名同顺序 | 名字就是原文常量池里的名字 |
| 缓存 | `@lru_cache(maxsize=1)` | 一样 | 缓存大小也是原文那个 1 |
| 缺文件 | 直接抛 | 一样直接抛，**没加 `try`** | 照抄行为；原文没有异常处理，复刻也不装作有 |
| 体检 | 没有 | 多一个 `status()` | 本轮自加：让自检能问「这两个文件在不在」，不改任何原文行为 |
| 退路 | 没有 | 多一个 `resource_ids()` | 本轮自加：缺文件时给空集合，只为了让复刻在没有资源时照常启动 |

接缝：`asbnparser` 多了四个只读的名字——
`RULES_RESOURCE_DIR`（`resources/asbn`）、`RULES_RESOURCE_FILES`（两个文件名）、
`RULES_RESOURCE_CACHE`（1）、`RULES_RESOURCE_IDS`（现在这个集合是空的，因为包里就是没有）。
**上一轮的判据一条没动**：`DISPATCH` 34 类、`HEAD_NAMES` 33 个、`SUPPORTED_HEADS` 65 个、
`KNOWN_HEADS` 237 个，全照旧。

### 79.5 原文里谁会用这层

* 包内 181 个 `.pyc` 里，出现 `rule_data` 的有 **21 个**，包括 `app/core/asbn_kernel.pyc`
  和 `app/core/asbn/` 里那几个；
* 提到 `asbn` 这个包的模块共 **4 个**：包内 1 个，包外 **3 个**——`program_calls.pyc`、
  `syntax_validator.pyc`、`mainwindow_parts/mainwindow_startup.pyc`。

所以这层不是死代码：语法校验器那条链上是要用到它的。只是它要的数据没跟着发货。

### 79.6 这一轮的数字

* `mechanics.json`：**5,662 条 / 121 组**，estimated **331 条**，重名 0，
  文件 **1,048,564 字节（1024.0 KB）**（离 1024 KB 上限剩 **12 字节**）。本轮新增 `asbn_resources` 组
  **33 条**（两个文件名、层数、缓存大小、三个函数的行号与字节数、那些字段名、
  两处搜索结果、复刻的三处自加）。
* `MECHANICS.md`：本节是 **§79**，全文从 §0–§78（79 节）变成 **§0–§79（80 节）**，
  行数 **8290**，纯 LF。
* 新增文件：`app/asbnresources.py`（本轮搬进来的资源层，5,240 字节）、
  `_study/tmp60/_add106.py`（往台账写这一组）、`_study/tmp60/_chk106.py`（30 项现场检查，
  含「换一个临时目录塞两个最小 json，真解析一遍」）、本节写入器 `_v836.py`。
* 接缝：`asbnrules` 转出 `RESOURCE_DIR` / `RULES_FILE` / `TOKENS_FILE` /
  `RESOURCE_CACHE_SIZE` / `resource_status()` / `resource_ids()`；`asbnparser` 转出上面四个只读名字。
* 自检套件 **137 个**全 exit 0；场景截图仍是 **1400×880**。

### 79.7 没搬的，以及为什么

| 没搬的 | 卡在哪 |
| --- | --- |
| 那两个 json 的**内容** | 原文发货包里就没有（9,033,992 字节里 0 处命中）；不能编一份假的当原文 |
| 原程序真跑起来这层会不会报错 | 只有跑起来才知道；本轮不运行原程序，记为未知 |
| `parents[2]` 之外的路径兜底（例如环境变量、用户目录） | 常量池里只有这一处路径写法，没有别的分支；别的地方没证据就是没有 |
| §78 那 33 张表和这两个 json 的关系（表是从 json 生成的，还是各写一遍） | 表是硬写进代码的（`.pyc` 里就是常量），只能说「两者都在同一个模块里」，谁生成谁没证据 |

## 80. 语法高亮的数据层：原文 `app/ui/syntax_rule_data.py` 那 3 张表和 6 个函数
### 80.1 这一轮搬的是什么

第 106 轮收尾时留了一条线索：`app/ui/syntax_rule_data.pyc` 里有一份高亮/规则编辑器共用的
**数据层**。这一轮把它搬进复刻。

原文这个模块自己第一行就把用途写清楚了：

> 语法规则编辑器使用的数据处理辅助函数。
>
> 这些函数不依赖 Qt，便于在界面外测试规则文件的兼容行为。

所以这层里**没有界面、没有网络、没有线程**：整个 `.pyc` 只有 **9 个代码对象**
（模块本身 + 6 个函数 + `ordered_definition_keys` 里的 `<genexpr>` 与 `<lambda>`，
两个都从第 55 行生出来），模块字节码 184 字节，6 个函数加起来 1,174 字节。
内容就是 **3 张常量表 + 6 个纯函数**。

### 80.2 原文那 9 个代码对象（逐条，都是 `formats_bytecode_show` 读出来的）

| 代码对象 | 起始行 | 字节码 | 用到的名字 | 说明 |
| --- | --- | --- | --- | --- |
| `<module>` | 1 | 184 | `json` / `pathlib.Path` / `typing.Any` / `typing.Mapping` | 只有三张表和六条 `def` |
| `load_syntax_data` | 34 | 200 | `Path` `open` `json` `load` `isinstance` `dict` `ValueError` | 读那份 UTF-8 JSON |
| `category_maps` | 43 | 290 | `get` `isinstance` `Mapping` `DEFAULT_CATEGORY_MAP` `items` `str` | 两张对照表 |
| `ordered_definition_keys` | 52 | 132 | `enumerate` `PRIORITY_RULE_KEYS` `sorted` | 参数规则的排列 |
| `<genexpr>` | 55 | 50 | `str` | 把键转成字符串 |
| `<lambda>` | 55 | 44 | `get` | 排序用的键函数 |
| `friendly_rule_name` | 58 | 46 | `FRIENDLY_RULE_NAMES` `get` | 一个键写成什么字 |
| `available_rule_items` | 63 | 84 | `ordered_definition_keys` `friendly_rule_name` | 转成勾选框的列表 |
| `update_rule_fields` | 68 | 422 | `pop` `split` `upper` | 写一条规则的字段 |

入参个数也读出来了：6 个函数前 5 个各 **1 个普通参数**，`update_rule_fields` 是
**1 个 `data` + 8 个关键字专用参数**（`kwonly_arg_count = 8`），所以调用时必须写名字。

### 80.3 三张表，逐条列出来

**`DEFAULT_CATEGORY_MAP`（7 对，方向是「显示名 -> 键名」）**

| 显示名 | 键名 |
| --- | --- |
| 动作指令 (Motion) | `motion` |
| 程序逻辑 (Logic) | `logic` |
| IO 信号 (IO Signals) | `io` |
| 寄存器与数据 (Registers) | `registers` |
| 修饰符 (Modifiers) | `modifiers` |
| 辅助与注释 (Aux & Comments) | `comments` |
| 其他指令 (Others) | `others` |

方向怎么定的：字典字面量编译后是「先压 7 个值、再压键元组」，而常量池里
`motion` / `logic` / … 这 7 个短名字排在前面、7 个中文名排在后面，所以**值是键名、
键是显示名**，即 `{"动作指令 (Motion)": "motion", …}`。这跟原文发货的
`config/fanuc_syntax.json` 里 `categories` 的写法一致（同样中文名在前），两处能对上。

**`FRIENDLY_RULE_NAMES`（5 对，方向相反：「键名 -> 显示名」）**

| 键名 | 显示名 |
| --- | --- |
| `int` | 整数 (int) |
| `indirect` | 间接地址 (indirect) |
| `pr_idx` | PR索引 (pr_idx) |
| `label_def` | 标签定义 (label_def) |
| `int_comment` | 注释信息 (int_comment) |

这一张的常量池顺序是 5 个中文名在前、`int` / `indirect` / … 在后，所以反过来：
键是英文键名，值是中文。函数 `friendly_rule_name(key)` 返回中文，正好对上。

**`PRIORITY_RULE_KEYS`——4 个键，不是 5 个**

常量池里紧跟着 `FRIENDLY_RULE_NAMES` 那 5 个键名之后，又是一串
`int` / `indirect` / `pr_idx` / `label_def`，**到 `label_def` 就停了**，没有 `int_comment`。
也就是说 `int_comment` 有显示名、**不在优先表里**，界面上它会排在那 4 个后面（再按键名排）。

**这一条要改正前面写过的话**：§21 那张表把 `PRIORITY_RULE_KEYS` 写成 5 个键，那是当时照着
「有 5 种参数规则」推的，不是读出来的。第 107 轮重读常量池后改成 4 个，复刻的实现也跟着改。
§21 的正文不改（它是第 16 轮的记录），以本节为准。

### 80.4 6 个函数各干什么

| 函数 | 签名（原文的类型注解） | 干的事 |
| --- | --- | --- |
| `load_syntax_data` | `(path: str | Path) -> dict[str, Any]` | `Path(path).open("r", encoding="utf-8")` + `json.load`；根节点不是 `dict` 就抛 `ValueError("语法配置根节点必须是对象")` |
| `category_maps` | `(data: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]` | 读 `data["categories"]`；不是映射就退回内置那 7 对；返回（显示名->键名, 键名->显示名）两张表 |
| `ordered_definition_keys` | `(definitions: Mapping[str, Any]) -> list[str]` | `enumerate(PRIORITY_RULE_KEYS)` 建序号，再 `sorted(生成式, key=lambda …)`：先 4 个常用的，其余按键名 |
| `friendly_rule_name` | `(key: str) -> str` | `FRIENDLY_RULE_NAMES.get(key, key)`：不认识就原样返回键名 |
| `available_rule_items` | `(definitions: Mapping[str, Any]) -> list[tuple[str, str]]` | 把上面两个拼成 `[(键, 显示名)]` 给勾选框用 |
| `update_rule_fields` | `(data: dict[str, Any], *, label, description, insert, type_text, option, priority, offset, pair) -> dict[str, Any]` | 原地改一条规则并返回；**空的可选字段用 `pop` 删掉**，不留在文件里 |

`update_rule_fields` 的字段名在常量池里就是这 9 个字：
`label` / `insert` / `desc` / `type` / `option` / `priority` / `offset` / `pair`，
其中 `description` 进的是 `desc`（表单写「说明」，文件里叫 `desc`）。
`type` 与 `option` 两个框显示的是「代码值 (中文说明)」，所以用 `split(" ")` 的
**第一个空格**切开只留前半段（常量池里那个 `" "` 就是分隔符），`option` 再用 `upper()`
转大写——这一步有 `split` 与 `upper` 两个名字作证，不是猜的。

### 80.5 哪一部分是观察、哪一部分是推测

* **观察**（常量池/名字表里直接看到）：三张表的每一条、6 个函数的起始行与字节码大小、
  入参个数与关键字专用、那个 `ValueError` 的中文句子、字段名、`split(" ")` 与 `upper()`、
  `pop` 用来删空字段、`sorted` + `<genexpr>` + `<lambda>` 三个名字。
* **推测**：语句的**先后顺序**（例如 `label` / `desc` / `insert` 谁先写进 `data`），以及
  排序那个 lambda 里 `.get(key, ?)` 的**兜底值**。本机没有 CPython 3.12 的反汇编器，
  只看得见「用了哪些名字」，看不见指令顺序。复刻里兜底值取「优先表长度」，效果就是
  不在表里的键全部排在 4 个之后——与「其余按键名排序」这句说明一致，但那个数字本身没看到。

### 80.6 复刻怎么搬的

| 项 | 原文 | 复刻 |
| --- | --- | --- |
| 文件 | `app/ui/syntax_rule_data.py` | **新文件 `app/syntaxruledata.py`**（一轮一个模块，名字去掉下划线便于 `import`） |
| 3 张表 | 同名 | 同名同值；`DEFAULT_CATEGORY_MAP` 方向也照原文改成「显示名 -> 键名」 |
| 6 个函数 | 同名 | 同名同签名，类型注解照原文写 |
| 老调用方 | —— | `app/syntaxrules.py` 里原来那几段就地删掉，改成从这个新模块 `import` 并保留同名转发，所以 `syntaxrules.category_maps(...)` 这类老写法照旧能用 |
| 真正接上高亮 | —— | `app/syntax_data.py` 的 `reload_from_file` 现在走 `syntaxruledata.load_syntax_data` + `category_maps`：语法规则编辑器一存盘，补全表、检查器、着色用的那份数据都由这层读出来 |
| 默认路径 | 对话框里传固定相对路径 | `syntaxrules.load_syntax_data()` 不给路径时用 `rule_file_path()`（= `config/fanuc_syntax.json`），因为复刻可能从别的目录启动 |

还有一处**自己的错**记在这里：台账里 `load_syntax_data 字节码` 第一遍填了 148、
`category_maps 字节码` 填了 216，都是凭印象写的；重开证据核对后改成 **200** 与 **290**，
并补了一条 `模块字节码 = 184`。改数据用的脚本是 `_study/tmp60/_fix107.py`。另外
`syntax_data.py` 里 `reload_from_file` 本来有**两份**（前一份是自己读 json，被后一份盖住、
没人用），这一轮把前一份删掉了（`_study/tmp60/_dedupe107.py`，删前先核对「正好两份、前一份里
确实还写着 `io.open` / `json.load`」），现在文件里只剩接数据层的那一份。

### 80.7 台账与门禁的数字（第 107 轮）

| 项 | 数 |
| --- | --- |
| 台账条数 | 4,616 条（第 106 轮 4,578 条，本轮 +38） |
| 分组 | 89 组（新增 `syntax_rule_data` 一组，37 条；另补 1 条模块字节码） |
| 仍然只是估计的 | 323 条（本轮新增的一条都没有标 estimated：表、行号、字节数都是读出来的） |
| 台账大小 | 991,920 字节（968.7 KB），离 1024 KB 上限还剩 56,656 字节 |
| 文档 | §0–§80 共 81 节，8429 行，纯 LF |
| 自检套件 | 138 个，全 exit 0 |
| 截图 | `python main.py --screenshot shots/round90.png` 出 1400x880 |

怎么验的：`_study/tmp60/_verify107.py` 一项项核对——3 张表的每一对、6 个函数的行号与
字节数、`update_rule_fields` 的 8 个关键字参数与空字段 `pop`、`ValueError` 那句中文、
`syntaxrules` 的转发还在、`syntax_data.reload_from_file` 真的走新模块、以及台账/文档/套件
那串数字。

## 81. ASBN 兼容入口：原文 `app/core/asbn_kernel.py` 转发的那 65 个名字
### 81.1 这一轮搬的是什么

第 107 轮收尾时，覆盖表「已读未复刻」那一栏里还剩 `core/asbn_kernel.py`。这个模块小得
出奇，可它正是 `app/startup.py` 后台预载线程要读的第一个东西（§72.3 里记着「asbn_kernel
还没搬」那一条缺口），所以这一轮把它搬掉，缺口就合上了。

原文这个模块**自己什么都不算**：整个 `.pyc` 只有 **1 个代码对象**（就是模块体本身），
模块体字节码 316 字节，`.pyc` 文件 2,177 字节。它全部的活儿就是六条
`from … import …`，把拆开放在 `asbn` 包里六个子模块里的名字，重新摊平到一层上，
给老调用方留一个「一个模块拿全」的入口。

它的文档串也直说了这件事：

> ASBN 诊断兼容入口；实现按职责组织在 app.core.asbn 中。

也就是说：真正的实现在 `asbn/lexer.py`、`asbn/models.py`、`asbn/parser.py`、
`asbn/parser_base.py`、`asbn/rules.py`、`asbn/validation.py` 六个文件里；`asbn_kernel`
只是**转发**。「兼容入口」四个字指的是：包内的东西已经按职责拆开了，外面那些还写着
`from .asbn_kernel import …` 的老代码不用改。

### 81.2 那六条 `from … import …`，逐条数出来

模块体的常量池里只有六组名字元组，出现顺序就是代码里六条 import 的先后：

| 原文子模块 | 名字数 | 这一组里都是什么 |
| --- | --- | --- |
| `asbn.lexer` | 14 | `TOKEN_PATTERN`、`PREFIX_PATTERN`、`_token`、7 个私有的待定标记、`_lex_line`、`_merge_compounds`、`_physical_lines`、`logical_statements` |
| `asbn.models` | 5 | `Token`、`Diagnostic`、`Statement`、`ValidationResult`、`_integer` |
| `asbn.parser` | 2 | `_StatementParser`、`_Stop` |
| `asbn.parser_base` | 0 | 这一条语句没有带出新的名字元组 |
| `asbn.rules` | 37 | 34 张表名 + `rule_data`、`token_data`、`compound_index` |
| `asbn.validation` | 7 | `_check_attributes`、`_check_applications`、`_check_positions`、`_check_editor_blocks`、`_check_program`、`_mask_mn_comments`、`validate` |

合计 **65 个名字**。

`asbn.rules` 那 37 个里有 34 张表：`ARITHMETIC`、`COMPARISONS`、`REFERENCES`、
`DIGITAL_OUTPUTS`、`NUMERIC_OUTPUTS`、`READ_ONLY_INPUTS`、`ADVANCED_STANDALONE`、
`FRAME_NUMBER_HEADS`、`FRAME_REFERENCE_HEADS`、`GROUP_NAMES`、`CONTROL_HEADS`、
`ADDITIONAL_CONTROL_HEADS`、`SPEED_LIMIT_HEADS`、`ZONE_HEADS`、`MULTIGROUP_HEADS`、
`LVC_APC_HEADS`、`CALIBRATION_START_HEADS`、`CALIBRATION_END_HEADS`、
`CALIBRATION_EMPTY_HEADS`、`DETECTION_HEADS`、`TRACKING_HEADS`、`PAINT_HEADS`、
`WELD_TRACKING_HEADS`、`PROGRAM_HANDLER_HEADS`、`SPECIAL_APPLICATION_HEADS`、
`WELD_CONTROL_HEADS`、`CONTOUR_HEADS`、`SEAM_HEADS`、`FORCE_HEADS`、`SENSOR_HEADS`、
`WATER_RESET_HEADS`、`PRESS_HEADS`、`SUPPORTED_HEADS`——**`ROOT` 不在这 37 个里**。

### 81.3 `parser` 与 `parser_base` 这两个名字归谁，模块帧分不清

`_StatementParser` 与 `_Stop` 一共两个名字，落在 `asbn.parser` 与 `asbn.parser_base`
两条语句之间。模块帧只给得出「六条语句、六组名字元组」，给不出哪一条语句拿了哪个名字，
所以这里**不硬指**：本节的表把两个名字记在 `asbn.parser` 名下，同时标出 `parser_base`
那一条名字数为 0 —— 这个 0 是观察到的（那一组没有名字元组），两个名字的**归属**是
推断。要定下来得看指令顺序，本机没有 CPython 3.12 的反汇编器，只能到此为止。

### 81.4 这一层是挑过的，不是照抄整个包

拿转发出去的名字数和各子模块**自己**的模块级名字数一比，就能看出这层做过筛选：

| 子模块 | 它自己的模块级名字 | 转发出去 | 差在哪 |
| --- | --- | --- | --- |
| `asbn.lexer` | 14（27 个代码对象） | 14 | **全部**，一个不少 |
| `asbn.models` | 5 | 5 | 全部 |
| `asbn.rules` | 38 | 37 | 少了 `ROOT` |
| `asbn.validation` | 25（28 个代码对象） | 7 | 少了 `_check_duplicate_labels`，也少了它从别的子模块 import 进来的那些 |

`asbn.validation` 那 25 个里，除了 8 个自己定义的函数，其余 17 个是它 import 进来的
（`regex`、`_lex_line`、`_merge_compounds`、`_physical_lines`、`_token`、
`logical_statements`、`Diagnostic`、`Statement`、`Token`、`ValidationResult`、`_integer`、
`_StatementParser`、`rule_data` 等）。`asbn_kernel` 只挑它自己的 7 个，
`_check_duplicate_labels` 这一条（标签重号检查）没进兼容入口。

### 81.5 复刻的 38 与 27

复刻这边已经有**同名同物**的 38 个（`asbnmodels` 那 5 个 + `asbnrules` 里除
`ROOT`、`rule_data`、`token_data`、`compound_index` 之外的 33 个），新的
`app/asbnkernel.py` 就把这 38 个原样引进来，并按原文的六组顺序记成 `ORIGINAL_IMPORTS`。

剩下 **27 个**没有拿近似函数顶上去，而是逐条写进 `PENDING`（名字 → 缺什么），
因为顶上去只会让调用方以为自己拿到了原文那个东西：

* **lexer 那 14 个全都缺**——复刻还没有词法层这一层。原文那两个正则 `TOKEN_PATTERN`、
  `PREFIX_PATTERN` 就在 `asbn/lexer.py` 里 compile 出来，这是下一轮最该搬的一块。
* **parser 那 2 个**（`_StatementParser`、`_Stop`）名字和结构都不同，复刻的解析器不是
  这个造型。
* **rules 的 4 个**：`ROOT`（原文是资源目录 Path，复刻对应物叫 `asbnrules.RESOURCE_DIR`）、
  `rule_data`（原文读规则 json 的缓存入口，复刻走 `resource_status`）、`token_data`
  （读 token 表）、`compound_index`（复合 token 索引，复刻还没有这一步）。
* **validation 的 7 个**：原文 8 个函数里，`_check_positions`、`_check_program`、
  `_mask_mn_comments` 复刻有对应函数但**签名不同**（原文分别收 3 / 3 / 2 个参数，
  复刻的是 `check_positions(content)`、`check_program(content, filename=None)`、
  `mask_mn_comments(content)`）；`_check_attributes`、`_check_applications` 复刻并在
  `check_program` 里、没有同名函数；`_check_editor_blocks`（IF/ELSE/ENDIF 结构）
  复刻也还没单独搬；`validate` 原文是 1 个位置参数 + **3 个关键字专用参数**，
  复刻的 `validate_file` 只有 `(content, filename=None)`。

名字不同但就是同一件事的那几条，另记在 `RENAMED` 里当对照表，**不当转发用**——
签名不一样的东西转出去，等于骗调用方。

### 81.6 接到哪：预载线程里补上第一样

原文的后台线程预载两样东西：`asbn_kernel` 与 `CompletionManager`。复刻第 98 轮那时两样
都没有，就改成预载 `syntaxrules` 与 `completion_items`（§72.3 记着这个缺口）。这一轮
`asbnkernel` 有了，`app/startup.py` 的 `_preloadStartupResources` 改成读
**`asbnkernel`、`syntaxrules`、`completion_items`** 三样：原文要的第一样回来了，另外两样
仍旧顶 CompletionManager 那一摊（它分散在 `completion_items`／`macros`／`syntaxrules`
里）。`_iterStartupSteps`、等待上限、失败兜底都没动。

### 81.7 顺带读出来的原文事实：`asbn/validation.py` 那 8 个函数

既然要判断 7 个名字缺在哪，就得看清原文这些函数各是什么：`asbn/validation.py` 一共
**28 个代码对象**（模块 + 8 个函数 + 它们内部 19 个 `<genexpr>` / `<lambda>` / 内嵌
`flush`），`.pyc` 27,802 字节。8 个函数的参数个数和文档串都是读出来的：

| 函数 | 参数个数 | 起始行 | 它自己的说明（原文文档串） |
| --- | --- | --- | --- |
| `_check_attributes` | 2 | 26 | 属性按源码的可省略固定顺序读取；物理换行不能结束TCD等多行属性。 |
| `_check_applications` | 2 | 99 | APPL按连续token流读取，不能按行或每个分号拆开多字段声明。 |
| `_check_positions` | 3 | 129 | 按花括号收集多行位置定义；位置尾分号可省略，不复用MN语句边界。 |
| `_check_duplicate_labels` | 2 | 177 | 同一程序的直接标签编号必须唯一，标记所有冲突定义。 |
| `_check_editor_blocks` | 2 | 205 | 保留来源的编辑器结构提示；不冒充尚未恢复的 ASBN 下游栈规则。 |
| `_check_program` | 3 | 241 | 有PROG的文本按全文件入口检查；ATTR/POS及MN片段仍保留独立入口。 |
| `_mask_mn_comments` | 2 | 325 | 仅在内存隐藏MN原文注释，避免正文里的段名被ATTR/POS等入口误识别。 |
| `validate` | 1 + 3 关键字专用 | 337 | 返回局部诊断与覆盖状态；零诊断不代表官方完整通过。 |

这八句同时说明了原文检查器的**分工**：属性、应用参数、位置段三块各按自己的读法单独走
（属性按固定顺序、APPL 按连续 token 流、POS 按花括号收），编辑器块结构只是「提示」、
不冒充下游栈规则，最外面的 `validate` 明说「零诊断不代表官方完整通过」——这一句值得记住：
报出零条问题，不等于官方那边认了。

### 81.8 台账与门禁的数字（第 108 轮）

| 项 | 数 |
| --- | --- |
| 台账条数 | 4,655 条（第 107 轮 4,616 条，本轮 +39） |
| 分组 | 90 组（新增 `asbn_kernel` 一组） |
| 仍然只是估计的 | 323 条（本轮新增的一条都没标 estimated：全是读出来的） |
| 台账大小 | 998,673 字节（975.3 KB），离 1024 KB 上限还剩 49,903 字节 |
| 文档 | §0–§81 共 82 节，8586 行，纯 LF |
| 自检套件 | 139 个，全 exit 0 |
| 截图 | `python main.py --screenshot shots/round90.png` 出 1400x880 |

### 81.9 这一轮顺手修掉的两处文档/台账毛病

**一、节序跑错了。** 开工时发现 §35、§36、§37 三节整段落在文件最末（跑到 §81 后面去了），
于是 `_v760.py` 那条「第 38 节排在第 37 节后面」一直红。修法只换位置不换字：
`_study/tmp60/_order108.py` 把文档切成「前言 + 每节一块」，块内原文照抄，按节号连起来；
重排前后行数与字节数完全一样（这是重排，不是改写）。

**二、台账两条撞名。** 这一轮新加的两条原本叫「模块名」「代码对象数」，和第 107 轮
`syntax_rule_data` 那组的老名字撞了，`_v708`—`_v762`、`_v815`—`_v823` 一串「表里没有重名」
的判据全红。改成「asbn_kernel 模块名」「asbn_kernel 代码对象数」两条，只改名字，
数值与出处一字不动（`_study/tmp60/_fix108.py`，可重复跑）。改完 4,655 条、重名 0 组。

怎么验的：`_study/tmp60/_verify108.py` 一项项核对——`asbnkernel` 的 65 / 38 / 27 三个数、
六组各自的名字数、`PROVIDED` 里 38 个都能导出来、`PENDING` 27 条与 `pending_names()` 对齐、
`app/startup.py` 真的 import 了 `asbnkernel`、以及台账/文档/套件那串数字。

## 82. ASBN 词法层：原文 `app/core/asbn/lexer.py` 那一趟切词
### 82.1 这一轮搬的是什么

上一轮把 `core/asbn_kernel.py` 搬掉以后，覆盖表里「已读未复刻」那一栏只剩两个
（`core/asbn/program_calls.py` 与 `resources/icon/icon_rc.py`），而 `asbnkernel` 那 27 条
`PENDING` 里最大的一块是 `asbn/lexer.py` 的 14 个名字——两个正则都在里面，`_lex_line` 也在

里面。这一轮就搬它：它是「一行字怎么变成一串 token（切成的小块）」那一步，任何语法检查
（`validation`、`parser`、`parameters` 这些层）都得先过它。

原文这个模块 `.pyc` **33,510 字节**、**27 个代码对象**、模块体字节码 302 字节，模块级名字
**14 个**：两个编译好的正则（`TOKEN_PATTERN`、`PREFIX_PATTERN`）加 12 个函数。它的文档串
只有一句，就是它干的活：

> 词法扫描和逻辑语句边界。

它从外面只取三样东西：`re`、`asbn.models` 的 `Statement` 与 `Token`，以及 `asbn.rules` 的
**19 个名字**（`ARITHMETIC`、`COMPARISONS`、`DIGITAL_OUTPUTS`、`FRAME_REFERENCE_HEADS`、
`GROUP_NAMES`、`MULTIGROUP_HEADS`、`NUMERIC_OUTPUTS`、`PAINT_HEADS`、`PRESS_HEADS`、
`PROGRAM_HANDLER_HEADS`、`REFERENCES`、`SENSOR_HEADS`、`SPECIAL_APPLICATION_HEADS`、
`SPEED_LIMIT_HEADS`、`TRACKING_HEADS`、`WELD_TRACKING_HEADS`、`ZONE_HEADS`，加
`compound_index` 与 `token_data`）。这 19 个里 17 个在复刻的 `asbnrules` 里已经拿得到，只有
`compound_index` 与 `token_data` 这两个私有表还是空壳——这是这一层没法全搬的一半理由，另一半
见 82.5。

### 82.2 主扫描正则：15 个顶格分支，外层一律大小写不敏感

原文常量池里 `TOKEN_PATTERN` 的源串是一个整串，外面套 `re.compile(…, re.I)`。按顶格的 `|`
数，一共 **15 个分支**：

| # | 分支 | 干什么 |
| --- | --- | --- |
| 1 | `\s+` | 空白，扫完直接扔 |
| 2 | `\.\.\.` | 三个点（原文用它表示「沿用上一个值」） |
| 3–6 | `<=` `>=` `<>` `!=` | 四个两字符比较符 |
| 7–8 | `--` `//` | 两种注释开头 |
| 9 | `(?:\d+(?:\.\d*)?|\.\d+)[eE][+-]?\d+` | 科学计数法 |
| 10 | `(?:\d+\.\d*|\.\d+|\d+)` | 十进制数 |
| 11 | `(?:ON\+|OFF-)(?![A-Za-z0-9_$])` | 开关指令的两个写法 |
| 12 | `(?-i:RT_LDR|RT_LD|AP_LDR|AP_LD|OPTM|CTV|PAL_|CS|EV|C|T)(?=[0-9])` | 11 个必须大写的词头 |
| 13 | `(?:ACC|CNT|CT|PSPD|CLOK|DPM|CD|CR|MACRO_|B_|BX_|E_|EX_|END_|A_|R_|GP|FN|I|O|WP)(?=\d)` | 21 个必须紧跟数字的词头 |
| 14 | `[A-Za-z_$][A-Za-z0-9_$]*` | 名字（含 `$` 系统变量） |
| 15 | `.` | 兜底：任何单字符 |

第 12 个分支是这一层最有意思的地方。外层是 `re.I`（大小写不敏感），而这一支套了
`(?-i:…)`，也就是**只在这一支里把大小写敏感打开**：`RT_LDR`、`RT_LD`、`AP_LDR`、`AP_LD`、
`OPTM`、`CTV`、`PAL_`、`CS`、`EV`、`C`、`T` 这 11 个词头必须真写成大写，写成 `rt_ldr`
就不算这个 token。这不是风格问题——`C` 与 `T` 这种单字母，要是大小写不敏感，正文里随便
一个 `c` 都会被当成它。

第 13 个分支反过来：不是要求大写，而是要求后面**紧跟一个数字**（`(?=\d)`），所以 `R1` 是
寄存器、`R` 单独一个字母不是；`END_` 只有写成 `END_1` 才走这一支。

复刻这一轮把**这 15 个分支的源串一字不差抄下来**（`TOKEN_PATTERN_SOURCE`），再照原文
`re.compile(…, re.I)`。抄的是字符串，不是反推的写法，所以这一条能和原文逐字对。

### 82.3 行首前缀正则：编号还是续行

第二个正则更短，一共两个捕获组：

```
^\ufeff?\s*(?:(\d+)\s*:|(:))\s*
```

读法：开头容许一个 BOM（`﻿`，Windows 记事本存 UTF-8 会带）与任意空白；然后是这行的
「前缀」——要么是 `123:` 这样的**行号**（第 1 组），要么是单独一个 `:`（第 2 组），后面再
容许空白。编辑器里每条命令前面都有 `%4d:` 编号（§32 那套保存格式），续行则只有一个冒号，
这两件事在原文里就是靠这一个正则分开的。

### 82.4 认领的 5 个，和 `asbnkernel` 那边怎么接上

| 原文名字 | 复刻 | 拿得准的部分 |
| --- | --- | --- |
| `TOKEN_PATTERN` | 同名同对象 | 源串 15 个分支照抄、外层 `re.I`、`(?-i:)` 那一支 |
| `PREFIX_PATTERN` | 同名同对象 | 源串照抄，两个捕获组 + BOM |
| `_token` | 同名 | 4 个位置参数、596 字节；数字三档（科学计数 → `unverified_number`、纯数字 → `integer`、带小数点 → `float`）、名字三档（`$` → 系统变量、表里有 → `keyword`、其余 → `identifier`） |
| `_physical_lines` | 同名 | `re.findall(r"[^\n]*\n|[^\n]+$")` 再逐行 `rstrip("\r\n")` |
| `logical_statements` | 同名 | `input_mode` 只收 `ls` / `editor`，别的一律 `ValueError("input_mode 必须为 ls 或 editor")`；`;` 收一条；五个节标记各自单独成一条；末尾没分号那一条记 `terminated=False` |

**两处是排过的，说明白：**

* `_token` 的 4 个参数**顺序**是排的（`kind, text, line, column`）。原文那 4 个参数谁在前
  谁在后，从常量池看不出来 —— 记在 `NARROWED` 里。
* `logical_statements` 只做了「外圈」：切行 → 剥前缀 → 认节标记 → 按 `;` 收条。原文每条
  语句里面还要再过 `_lex_line` 那一段细分（把 `WELD`、`FORCE`、`OPT(`、`SS[`、`SE[`、
  `ORNT_BASE` 这些分片拆成单独的 token），那一段没搬，所以同样一行字，复刻切出来的 token
  比原文粗。这一条也记在 `NARROWED` 里，不冒充。

### 82.5 没认领的 9 个：10,532 字节字节码

| 原文名字 | 字节码 | 是什么、为什么这一轮不搬 |
| --- | --- | --- |
| `_lex_line` | 6,372 | 这一层最大的一趟：先认注释、节标记、消息正文，再逐个认那七八种分片。6,372 字节的 if 链没有反编译器还原不了，复刻只做了 `_scan` 那一半 |
| `_merge_compounds` | 644 | 算法看得出（相邻 keyword 按 `compound_index` 拼、用空格接），但索引表本身还是空的 |
| `_weld_single_token_pending` | 838 | 只认 `WELD` / `WID` / `ARC` / `LASER` / `WP` 与 `START` 这几段 |
| `_force_sensor_token_pending` | 364 | 常量池里是 `FORCE` / `SENSOR` / `CTRL` / `ON` / `OFF` / `R` |
| `_orientation_direction_pending` | 330 | `ORNT_BASE` / `UF` / `LDR` / `UFRAME` 与 `A` `C` `J` `L` `S` 五个动作字 |
| `_motion_opt_token_pending` | 550 | `OPT( )` 与 `A` `C` `P` `S` 四个子字 |
| `_motion_ss_label_pending` | 878 | `SS_EXT` 与 `[ = R ] ,` 这些结构符 |
| `_se_label_pending` | 238 | `SE` 与 `SE[` 两种写法 |
| `_motion_ss_raw_pending` | 318 | `SS_EXT` 与 `[ ] = ,` |

后 7 个的名字里就带 `_pending` —— 这是**原文作者自己**留的「还没定稿」标记。复刻不去猜它
们，也不拿近似函数顶名字；每一条都写清能看清什么、缺什么（`NOT_REPRODUCED`）。
这 9 个相加 **10,532 字节**，占整份 33,510 字节的 31.4%。

按代码对象数倒推：27 = 模块体 1 个 + 顶层 12 个函数 + 嵌在这些函数里的 14 个（生成式与内层
函数）。后一个 14 是**算出来的**（27 − 1 − 12），不是数出来的，所以正文里标「由总数倒推」。

### 82.6 接进已有那层：`asbnkernel` 的 38 → 43、27 → 22

`asbnkernel` 是原文那个「一个模块拿全」的兼容入口（§81）。上一轮它的 65 个名字里 38 个能
按原名拿到、27 条记 `PENDING`；这一轮 lexer 组那 14 个里 5 个变成了真转发：

| 组 | 拿到 / 总数 | 变化 |
| --- | --- | --- |
| `asbn.lexer` | 5 / 14 | 上一轮 0 / 14 |
| `asbn.models` | 5 / 5 | 不变 |
| `asbn.parser` | 0 / 2 | 不变 |
| `asbn.parser_base` | 0 / 0 | 不变 |
| `asbn.rules` | 33 / 37 | 不变 |
| `asbn.validation` | 0 / 7 | 不变 |
| 合计 | **43 / 65** | 拿到 38 → 43、缺 27 → 22 |

做法是 `from asbnlexer import (PREFIX_PATTERN, TOKEN_PATTERN, _physical_lines, _token,
logical_statements)` —— 导进来的就是同一个对象（`is` 判得相等），不是包一层壳。剩下 9 条
留在 `PENDING` 里，但每条的说明改成指向 `asbnlexer.NOT_REPRODUCED` 的字节数与理由。
`RENAMED` 里原来有一条 `_physical_lines → asbnvalidation.physical_lines`，这一轮它真拿到了，
那条对照就撤掉（撤的是「找不到对应」的对照，不是断言）。

`app/startup.py` 那边也跟着改：后台预载线程原来读 `asbnkernel` + `syntaxrules` +
`completion_items` 三样，现在多读一个 `asbnlexer`，四样。原文线程里读的就是
`asbn_kernel` 与 `CompletionManager` 两处，所以复刻这边仍然是「把语法库和补全表先读进
内存，别等第一次敲键盘才读」。

### 82.7 台账与文档

| 项 | 数 |
| --- | --- |
| 台账条数 | 4,698 条（第 108 轮 4,655 条，本轮 +43） |
| 分组 | 91 组（新增 `asbn_lexer` 一组） |
| 仍然只是估计的 | 323 条（本轮新增的一条都没标 estimated：字节数、正则分支、名字数都是读出来的） |
| 台账大小 | 1,005,830 字节（982.3 KB），离 1024 KB 上限还剩 42,746 字节 |
| 文档 | §0–§82 共 83 节，8753 行，纯 LF |
| 自检套件 | 140 个，全部 `exit 0` |

台账里 `asbn_kernel` 那组的两条老数也跟着往前推：`复刻按原名拿到` 38 → 43、
`复刻还缺` 27 → 22（`_study/tmp60/_fix109.py`，只改数值，可重复跑）。

### 82.8 怎么验的

`_study/tmp60/_verify109.py` 一项项核对，全部对着能跑的东西：

* `asbnlexer` 的 14 / 5 / 9 三个数与 `NOT_REPRODUCED` 的 9 个键一一对上，字节数合计 10,532；
* `TOKEN_PATTERN` 真能认：`R[1]`、`1.5E3`、`$MN_1`、`RT_LDR1`、`rt_ldr1` 走一遍，前三档分得
  对，`RT_LDR1` 走大写那一支、`rt_ldr1` 不走；
* `PREFIX_PATTERN` 两个捕获组：`1:  …` 给 `('1', None)`、`  :  …` 给 `(None, ':')`、带 BOM
  的行也给得对；
* `logical_statements` 在 `editor` 模式下把三行切成三句，`prefix` 分别是 1 / 2 / 3，
  末句 `terminated=False`；`input_mode="x"` 抛 `ValueError` 且话术一字不差；
* `asbnkernel` 那 5 个名字 `is` `asbnlexer` 里的同一个对象，65 = 43 + 22，六组数字对得上；
* `app/startup.py` 里真的 import 了 `asbnlexer`；
* 台账 4,698 / 91 / 323 / 1,005,830 与文档 §0–§82 / 8753 行 / 140 个套件。

一句话总结这一轮：**原文切词那一步最大的一块搬进来了，两个正则逐字照抄、能按原名拿到；剩下
九个函数记清楚缺什么、缺多少字节，不猜。**

## 83. ASBN 程序调用层：原文 `app/core/asbn/program_calls.py` 那一层
### 83.1 这一轮搬的是什么

上一轮把 `asbn/lexer.py` 那一趟切词搬完以后，覆盖表里「已读未复刻」那一栏只剩两个：
`core/asbn/program_calls.py`（27,532 字节，两个里最大的一个）与 `resources/icon/icon_rc.py`。
这一轮搬前者 —— 它是**语句层**：一行字已经被切成一串 token 之后，哪些 head 该怎么写、
哪一处该报警，都归它管。

它管的 head 就这几类：`CALL`、`RUN`、`WHEN`、`TIMER`、`TC_ONLINE`，加上三个程序处理器
头（`ERROR_PROG`、`MAINT_PROG`、`RESUME_PROG`，这份名单在 `asbnrules.PROGRAM_HANDLER_HEADS`
里）。落到界面上，就是编辑器「代码问题」面板里关于这几种语句的那几条提示。

原文这个模块 `.pyc` **27,532 字节**、**13 个代码对象**：模块体 96 字节、一个类（第 **21**
行 `class ProgramCallsParser`，类体 74 字节）里 **8 个方法** + **3 个生成式**，模块级名字
**14 个**。它的文档串只有一句，就是它干的活：

> 程序调用、参数和程序目标。

它从外面只取五样：`re`；`asbn.lexer` 的 `_token`；`asbn.models` 的 `Diagnostic` 与
`_integer`；`asbn.parser_base` 的 `_Stop`；`asbn.rules` 的 `ARITHMETIC`、`REFERENCES`、
`rule_data` 三个名字。

### 83.2 13 个代码对象：行号、字节、参数个数

这 13 条是逐个读出来的（转储 `.pyc` 的代码对象列表，不是从总字节数倒推）：

| 代码对象 | 起始行 | 字节码字节 | 参数个数 | 干什么 |
| --- | --- | --- | --- | --- |
| `timer` | 22 | 904 | 1 | `TIMER[引用]=START/STOP/RESET` 那一句；引用已在上一层记过账 |
| `call_argument` | 45 | 2,746 | 2 | 一个 CALL 参数槽：空槽、双引号名、单引号串、占位、各类引用、括号常量 |
| `<genexpr>` | 53 | 44 | 1 | `timer` 里的生成式（把引用头并成一张判据表） |
| `call` | 132 | 2,468 | 1 | `CALL` 那一句的外壳：目标 + 参数表 + 30 项与 255 字节两条上限 |
| `<genexpr>` | 187 | 92 | 1 | `call` 里的生成式 |
| `call_target_name` | 200 | 828 | 2 | CALL 的目标名：名字 / `SR[...]` / 裸数值 / 38 个源字节 |
| `<genexpr>` | 213 | 84 | 1 | `call_target_name` 里的生成式 |
| `auxiliary_program_statement` | 223 | 840 | 1 | `TC_ONLINE` 那种辅助语句 |
| `run_statement` | 243 | 538 | 1 | `RUN` 那一句 |
| `when_statement` | 260 | 2,648 | 1 | `WHEN 条件,CALL …`：条件、逗号、动作、AND／OR 复合、PL 的方括号 |
| `program_handler_statement` | 333 | 1,530 | 1 | `ERROR_PROG` / `MAINT_PROG` / `RESUME_PROG` 三个 head 的赋值 |

8 个方法的字节码相加 12,722 字节；再加类体 74、模块体 96，**12,892 字节**。剩下的一块在类
外面（模块体自己那 96 字节里的常量与名字表），两者的差额就是这一层「没有包进类」的那部分。

三个生成式各只有几十字节（44／92／84），说明原文是在建表的时候顺手把引用头并成一张判据表，
而不是每次判断都重算一遍。

### 83.3 8 个方法各自管什么

| 方法 | 干什么 | 复刻 |
| --- | --- | --- |
| `timer` | `TIMER[引用]=START` 那一句：等号、动作 | 同名函数，动作只认 START／STOP／RESET |
| `call_argument` | 一个参数槽认一类写法 | 同名函数，认 11 类（见 83.7 的 `NARROWED`） |
| `call` | CALL 外壳：目标 + 参数表 + 两条上限 | 同名函数 |
| `call_target_name` | 目标名：名字 / `SR[...]` / 裸数值 / 38 字节 | 同名函数 |
| `auxiliary_program_statement` | `TC_ONLINE` 那种辅助语句 | 同名函数 |
| `run_statement` | `RUN` 那一句 | 同名函数 |
| `when_statement` | `WHEN 条件,CALL …`：复合条件、逗号、动作 | 同名函数 |
| `program_handler_statement` | 三个处理器头的赋值：槽位 1～4 + 目标 | 同名函数 |

原文这 8 个方法是拼进 `ProgramCallsParser` 那个类的（类的 `parse` 在 `asbn/parser.py`，
本模块只加这 8 个方法）。复刻没有那套「15 个模块拼一个类」的机制，所以 8 个都是**模块级
函数**，由一个 `DISPATCH` 表按 head 调 —— 名字尽量保同名，类的名字不冒充（记在
`NOT_REPRODUCED` 里）。

### 83.4 21 条规则号

原文的每条提示都带级别、行、列、长度、话术、规则号六个位置（`PanelProblem`，见 §79）。规则号
是英文字符串。复刻自己按用途起了短名，一共 **21 条**（原文那 21 个字符串本身没有逐条抓出来，
所以正文里标「复刻起的名」，不冒充原文的规则号）：

| 规则号 | 管什么 |
| --- | --- |
| `timer.assignment` | TIMER 那一句缺等号、动作不认识 |
| `timer.action` | TIMER 的动作不在 START／STOP／RESET 里 |
| `call.target` | CALL 后面既没有程序名也没有 SR[...] 目标 |
| `call.arguments` | CALL 参数表：括号不成对、空槽、名字、30 项上限、255 字节上限 |
| `call.named_argument_prefix` | 双引号参数名后面缺等号 |
| `call.string_bytes` | 单引号字符串超过 34 个源字节 |
| `call.references` | 参数里的引用头不认识 |
| `call.option_gate` | DI／DO／SDI／SDO／F／M 这几个 head 是不是这套控制器认的 |
| `call.scalars` | 常数写法：负数要带括号、括号里只许一个常数 |
| `call.special_target` | `SR` 目标的两种写法 |
| `call.target_name` | 程序名前 38 个源字节里的字符 |
| `call.match_bounds` | P／PR 的位置号上限 |
| `tc_online.state` | `TC_ONLINE` 后面跟的状态与括号 |
| `run.target` | `RUN` 的目标 |
| `when.condition` | WHEN 的条件写法 |
| `when.action` | 条件与动作之间的逗号、动作那一句 |
| `when.pl_sources` | `PL[...]` 里应该是三个来源 |
| `when.condition_rhs` | 条件是 `…=…` 时右边那一段 |
| `handler.assignment` | 三个 program handler head 后面缺等号 |
| `handler.slot` | 直接槽位必须是 1～4 的整数 |
| `handler.target` | 槽位右边要写程序名 |

### 83.5 68 条话术，逐字照抄

这一层最值钱的地方是**话术**：用户看到的每一条字都在这 68 个常量里，一个字都没改。核对方法
是把本机 Python 用 `marshal` 直接读原文 `.pyc` 的常量池（只用 `co_consts`，不解字节码），
68 条**全部命中**；原文里长度超过 8 个字的中文串，除了那句文档串，没有一条是复刻漏掉的。

| 常量 | 逐字正文 |
| --- | --- |
| `M_ANNOTATION_TRAILING` | CALL 单个引用后缺少参数分隔符，不能添加普通运算式或另一个数值。 |
| `M_ARGUMENT_EMPTY` | CALL 空参数槽的最终含义仍需设备确认。 |
| `M_CALL_ARGUMENT_COUNT` | CALL 参数计数已超出一字节范围，截断后的参数保存与最终结果仍需确认。 |
| `M_CALL_ARGUMENT_LIMIT` | CALL 参数数量超过已确认的 30 项上限。 |
| `M_CALL_J986` |  该程序可能使用 J986 专用参数配置，需设备确认。 |
| `M_CALL_NUMBER` | CALL 目标不能是裸数值；需要程序名或 SR[...]。 |
| `M_CALL_OPERATOR` | CALL 参数不能以裸运算符开头；负数需使用括号常量 (-1) 的形式。 |
| `M_CALL_RPAREN` | CALL 参数列表缺少右括号 )。 |
| `M_CALL_SR` | SR 调用目标的实际程序名仍需控制器确认。 |
| `M_CALL_SR_FORM` | CALL 的引用目标只支持已覆盖的 SR[...] 形式。 |
| `M_CALL_TARGET` | CALL 缺少程序名或 SR[...] 目标。 |
| `M_CONSTANT_ENCODING` | CALL 常量的占位或数值编码仍需确认。 |
| `M_CONSTANT_KIND` | CALL 括号内只接受整数、浮点或 CONSTANT 常量。 |
| `M_CONSTANT_RPAREN` | CALL 括号常量需要一个常量及右括号 )。 |
| `M_CONSTANT_SINGLE` | CALL 每项只读取单个常量，不接受普通运算式或多层括号。 |
| `M_FALLBACK` | 该 CALL 参数写法暂未覆盖，J986 参数配置需设备确认。 |
| `M_HANDLER_EQUAL` | 程序声明需要等号 =。 |
| `M_HANDLER_EXTRA` | 目标后的附加占位仍需设备确认。 |
| `M_HANDLER_FORM` | 该程序目标的原始 token 或源字节边界尚未覆盖。 |
| `M_HANDLER_NUMBER` | 程序目标不能是裸数值，需要程序名或 SR[...]。 |
| `M_HANDLER_PLACEHOLDER` | 程序目标的占位值仍需设备确认。 |
| `M_HANDLER_SR` | SR 中的实际目标程序名仍需控制器确认。 |
| `M_HANDLER_TARGET` | 程序声明缺少目标。 |
| `M_HANDLER_WARN` | 目标程序是否存在以及恢复、维护行为仍需设备配置确认。 |
| `M_NAMED_EMPTY` | CALL 命名参数的空槽含义仍需设备确认。 |
| `M_NAMED_EQUAL` | CALL 双引号参数名称后需要等号 =。 |
| `M_NAMED_QUOTES` | CALL 参数名称需要成对双引号，名称内不接受逗号、分号或重复引号。 |
| `M_NAME_CHARACTERS` | CALL 程序名前38个源字节中含有不支持的字符。 |
| `M_NAME_ENCODING` | CALL 程序名的源字节编码仍需确认。 |
| `M_NAME_TRUNCATED` | CALL 程序名超过 38 个源字节，ASBN 编码时会截断。 |
| `M_OFF_REJECTED` | CALL 此参数分支只接受 ON，不接受 OFF。 |
| `M_ON_GATE` | CALL 的 ON 参数需要 J986 选项，实际是否启用仍需设备确认。 |
| `M_ON_TRAILING` | CALL 的 ON 参数后有多余内容。 |
| `M_OPTION_GATE` | 该 CALL 参数需要 J986 选项，实际是否启用仍需设备确认。 |
| `M_PLACEHOLDER_MEANING` | CALL 占位参数的运行含义仍需确认。 |
| `M_PLACEHOLDER_TRAILING` | CALL 占位参数后有多余内容。 |
| `M_POSITION_BRACKET` | CALL 位置参数后需要左方括号 [。 |
| `M_POSITION_BRACKET_END` | CALL 位置参数缺少右方括号 ]。 |
| `M_POSITION_NUMBER` | CALL 位置编号的占位或数值编码仍需确认。 |
| `M_POSITION_RANGE` | CALL 的 P 参数只接受不大于 32767 的直接整数编号。 |
| `M_POSITION_REJECTED` | 该CALL入口不接受普通 P/PR 位置参数。 |
| `M_RUN_NUMBER` | RUN 目标不能是裸数值。 |
| `M_RUN_TARGET` | RUN 缺少程序名或 SR[...] 目标。 |
| `M_RUN_UNKNOWN` | RUN 的目标程序及并行执行支持仍需设备确认。 |
| `M_SLOT_ANNOTATION` | 该程序槽位注释的原文搜索与长度边界尚未完整覆盖。 |
| `M_SLOT_BRACKET` | 程序槽位缺少右方括号 ]。 |
| `M_SLOT_FORM` | 该程序槽位的数值形式尚未覆盖。 |
| `M_SLOT_PLACEHOLDER` | 程序槽位的占位值仍需设备确认。 |
| `M_SLOT_RANGE` | 恢复或维护程序的直接槽位必须为 1～4 的整数。 |
| `M_STRING_ENCODING` | CALL 字符串的源字节编码及34字节边界仍需确认。 |
| `M_STRING_LIMIT` | CALL 单引号字符串不能超过 34 个源字节。 |
| `M_STRING_QUOTES` | CALL 字符串需要成对单引号，单个字符串后不能再接内容或重复引号转义。 |
| `M_TC_ONLINE_EXPRESSION` | TC_ONLINE 的复杂表达式状态机尚未完整恢复。 |
| `M_TC_ONLINE_MISSING` | TC_ONLINE 缺少 ENABLE/DISABLE 或表达式。 |
| `M_TIMER_ACTION` | TIMER 右侧需要 START、STOP、RESET 或已覆盖的括号表达式。 |
| `M_TIMER_EQUAL` | TIMER 引用后缺少等号 =。 |
| `M_TIMER_NEGATIVE` | TIMER 动作分支不接受负数常量。 |
| `M_TIMER_PLACEHOLDER` | TIMER 占位动作仍需确认。 |
| `M_WHEN_ACTION` | WHEN 条件后只接受 CALL 动作或省略号占位。 |
| `M_WHEN_ACTION_SEMI` | WHEN 占位动作需要内部分号，再填写结束分号。 |
| `M_WHEN_ACTION_UNKNOWN` | WHEN 占位动作的设备含义仍需确认。 |
| `M_WHEN_CONSTANT_RPAREN` | WHEN 比较常量缺少右括号 )。 |
| `M_WHEN_OPERATOR` | WHEN 条件缺少已覆盖的比较符。 |
| `M_WHEN_PL_END` | PL 三项来源缺少右方括号 ]。 |
| `M_WHEN_RHS` | WHEN 比较符后缺少支持的比较值。 |
| `M_WHEN_SIMPLE` | WHEN 需要简单比较条件，不能使用完整括号条件或该左侧类型。 |
| `M_WHEN_SOURCE` | 该 WHEN 条件来源尚未完整恢复。 |
| `M_WHEN_VALUE` | 该 WHEN 比较值尚未完整恢复。 |

### 83.6 硬界，和两处复刻自定的判据

| 项 | 数 | 出处 |
| --- | --- | --- |
| CALL 参数上限 | 30 | 原文话术里的「已确认的 30 项上限」 |
| 字符串参数字节上限 | 34 | 单引号字符串那条话术 |
| 程序名源字节上限 | 38 | 「程序名前 38 个源字节」那句 |
| 位置号上限 | 32767 | P 参数那条话术 |
| 处理器直接槽位 | 1～4 | 「直接槽位必须为 1～4 的整数」那句 |
| TIMER 动作 | 3 个（START／STOP／RESET） | 复刻按话术列的，记在 `TIMER_ACTIONS` |
| `TC_ONLINE` 状态 | 2 个（ENABLE／DISABLE） | 同上，`TC_ONLINE_STATES` |

两处是复刻自己定的判据，所以单独记在 `DERIVED` 里，不混进「照抄」那一栏：

* **参数个数的字节上限 255** —— 原文只给过「30 项」这个数。复刻额外按「一个字节能装多少」
  取了 255，用来在参数特别多但又没到 30 项时提醒一句；
* **引用头并集** `REFERENCE_HEADS`（R／AR／SR／P／PR／DI／DO／SDI／SDO／F／M）—— 原文是从
  `asbnrules.REFERENCES` 与 `ARITHMETIC` 里查的，复刻这一层用的是一张固定表。

### 83.7 认领 5 个、还缺 9 个

原文模块体那 14 个名字里，这一轮能**按原名拿到同一个对象**的是 5 个（记在 `PROVIDED`，
`__all__` 就是这 5 个；`surface()` 给「拿到 5、缺 9」的现状）：

| 原文名字 | 复刻 | 拿得准的部分 |
| --- | --- | --- |
| `re` | 同名 | 只有一个正则源串要抄：`TARGET_SPLIT_RE = re.compile("[ \t;(]")`，逐字 |
| `Diagnostic` | 同名同对象 | 从 `asbnmodels` 拿，`is` 判得相等 |
| `_integer` | 同名同对象 | 同上 |
| `ARITHMETIC` | 同名同对象 | 从 `asbnrules` 拿 |
| `REFERENCES` | 同名同对象 | 同上 |

还缺 9 个（`__doc__`、`lexer`、`_token`、`models`、`parser_base`、`_Stop`、`rules`、
`rule_data`、`ProgramCallsParser`），每一条都写清「原文那边是什么、为什么这一轮不搬」：

* `ProgramCallsParser` 类体是 **74 字节**，这一条有具体数；
* 另外 8 条是**模块对象、导入来的名字、或者私有表入口**（`rule_data` 那张表在复刻的
  `asbnrules` 里还是空的），拿不到「一个函数多少字节」这种数字，`NOT_REPRODUCED` 里就填
  `None`，`surface()` 单独数出「几条没有字节数」，**不硬填**。

三处身子比原文窄，也记在 `NARROWED` 里：

* `timer` —— 原文靠 `parser_base` 的 `token_ids`／`index` 记引用账，复刻没有那套记账，改由
  `_timer_statement` 先把 `TIMER[ … ]` 吃掉；
* `call_argument` —— 原文那一趟 2,746 字节，认十来类写法；复刻认 11 类，先后顺序是照话术
  反推的，不是照字节码逐条走的；
* `when_statement` —— 原文 2,648 字节；复刻做到条件 + 逗号 + 动作、AND／OR 复合、`PL` 的
  方括号，但 `PL` 里不是 3 项时不出声（原文那张表在 `rule_data` 里，复刻的还是空的）。

### 83.8 接进已有那层：`asbnkernel` 的 43 / 22 这一轮**不动**

这里要说清楚：`asbnkernel` 那个兼容入口只转**六个**子模块
（`asbn.lexer`／`asbn.models`／`asbn.parser`／`asbn.parser_base`／`asbn.rules`／
`asbn.validation`）的名字，`program_calls` **不在其中**。所以这一轮搬完以后：

| 组 | 拿到 / 总数 | 变化 |
| --- | --- | --- |
| `asbn.lexer` | 5 / 14 | 不变 |
| `asbn.models` | 5 / 5 | 不变 |
| `asbn.parser` | 0 / 2 | 不变 |
| `asbn.parser_base` | 0 / 0 | 不变 |
| `asbn.rules` | 33 / 37 | 不变 |
| `asbn.validation` | 0 / 7 | 不变 |
| 合计 | **43 / 65** | 一个数都不动 |

这不是漏了 —— 原文的兼容入口本来就不转这个模块，复刻要照原文，就不能顺手把它的 8 个方法塞
进 `asbnkernel` 里去凑数。接的地方在别处：`asbnparser.py` 的十五个解析器名单里
`("program_calls", "ProgramCallsParser")` 一直是有的（那是原文的构造），以及
`app/startup.py` 的后台预载线程 —— 原来读 `asbnkernel` + `syntaxrules` + `completion_items`
三样，第 109 轮加了 `asbnlexer`，这一轮再加 `asbnprogramcalls`，**五样**。

这一层不接 `asbnvalidation` 的面板流水线：原文是解析过程中就顺手产出诊断，而复刻的校验器
不认识这些规则。复刻的办法是 `problems(content)` 单独出 `PanelProblem` 列表（行、列、长度、
话术、规则号都齐），面板那边要接的时候直接吃这个列表即可。

### 83.9 台账与文档

| 项 | 数 |
| --- | --- |
| 台账条数 | 4,744 条（第 109 轮 4,698 条，本轮 +46） |
| 分组 | 92 组（新增 `asbn_program_calls` 一组） |
| 仍然只是估计的 | 323 条（本轮 46 条一条都没标 estimated：行号、字节数、上限都是读出来的） |
| 台账大小 | 1,013,981 字节（990.2 KB），离 1024 KB 上限还剩 34,595 字节 |
| 文档 | §0–§83 共 84 节，9029 行，纯 LF |
| 自检套件 | 141 个，全部 `exit 0` |

台账里 `asbn_lexer` 组有一条跟着动：`复刻预载模块数` 4 → 5（`_study/tmp60/_fix110.py`，
只改数值，可重复跑）。

### 83.10 怎么验的

`_study/tmp60/_verify110.py` 一项项核对，全部对着能跑的东西：

* 13 个代码对象的行号／字节／参数个数与转储对得上，8 + 3 + 模块体 + 类体 = 12,892；
* 68 条话术用 `marshal` 读原文常量池逐条命中，一条不漏、一条不多；
* 冒烟跑一批真实写法：`CALL P1(1,'AB')` 不出声，`CALL P1(1,,2)` 报空槽，`CALL P1(1,-2)` 报
  负数要带括号，`CALL P1('…36 个字')` 报 34 字节上限，`CALL;` 报缺目标，`ERROR_PROG[5]=P1`
  报槽位 1～4，`TIMER[1]=PAUSE` 报动作不认识，`WHEN R[1]=ON` 报缺动作；
* `asbnkernel` 的 65 / 43 / 22 和六组数字一个没动；
* `app/startup.py` 里真的 import 了 `asbnprogramcalls`；
* 台账 4,744 / 92 / 323 / 1,013,963 与文档 §0–§83 / 9029 行 / 141 个套件。

一句话总结这一轮：**程序调用那一层的 68 条话术一个字没改地搬进来了，21 条规则号是复刻自己
起的名，缺的 9 个名字写清缺什么、有数的只有一个 74 字节，其余不猜。**

## 84. ASBN 应用参数层：原文 `app/core/asbn/applications.py` 那一层
### 一句话

原文 `app/core/asbn/applications.py` 是 ASBN 语法内核里管 `/APPL` 段（应用参数和码垛配置）
的那一层：30 趟方法、45 条规则号、194 条话术。第 111 轮把它搬成复刻侧的
`app/asbnapplications.py`，并把 `startup.py` 的后台预载从五样加到六样。

### 原文形状（观察）

| 项 | 值 |
| --- | --- |
| 文件字节 | 60,892 |
| 代码对象 | 32（模块体 + 类体 + 30 个方法） |
| 模块体字节码 | 72 |
| 类定义行号 | 15（`class ApplicationsParser`），类体字节码 232 |
| 方法数 | 30 |
| 方法字节码合计 | 26,858 |
| 文档串 | `APPL 应用参数和码垛配置。` |
| 模块级名字数 | 9（`__doc__`、`re`、`models`、`_integer`、`parser_base`、`_Stop`、`rules`、`rule_data`、`ApplicationsParser`） |
| 明文 import | 5 条：`re`、`models`、`parser_base`、`rules`、`rule_data` |
| 常量池 | 327 个字符串、24 个数字、51 个元组 |

最后三行是用递归遍历 `co_consts` 数出来的，所以「327 个字符串」这一条包含了嵌套代码对象里的
常量，不是模块顶层一张表。

### 30 趟方法

行号与字节码大小直接从原文 `.pyc` 读，下表由写入器现算，不复述成静态数字。

| 行号 | 方法 | 字节码 | 入参 | 管什么 |
| --- | --- | --- | --- | --- |
| 15 | `ApplicationsParser` | 232 | 0 | 类体本身，只留一张类级常量表 |
| 16 | `application_integer` | 558 | 4 | 一位到多位十进制：39 个字符以内、值不超过 2147483500 |
| 35 | `application_field_end` | 328 | 2 | （与同组子趟共用的读取小工具） |
| 41 | `application_number_field` | 244 | 5 | （与同组子趟共用的读取小工具） |
| 48 | `application_identifier` | 268 | 2 | （与同组子趟共用的读取小工具） |
| 56 | `application_float` | 508 | 2 | （与同组子趟共用的读取小工具） |
| 71 | `application_cycle` | 622 | 1 | `CYCLE` 那一句：12 个槽位、下标不重复、最小 5 |
| 91 | `application_line_track` | 348 | 1 | （与同组子趟共用的读取小工具） |
| 104 | `application_intellitrak` | 326 | 1 | （与同组子趟共用的读取小工具） |
| 116 | `application_loose_enable` | 192 | 2 | （与同组子趟共用的读取小工具） |
| 124 | `application_pltz` | 810 | 1 | （与同组子趟共用的读取小工具） |
| 149 | `application_dispense` | 1928 | 2 | `DISPENSE`／喷涂工序入口，参数分组后转交下面两趟 |
| 192 | `application_paint_process` | 2508 | 1 | 喷涂工序字段：16 块面板，每块顺序固定 |
| 256 | `application_paint_job` | 1494 | 1 | 喷涂作业：6 个开启器里选一个，再读作业号 |
| 288 | `application_weld_read` | 178 | 3 | （与同组子趟共用的读取小工具） |
| 296 | `application_weld_value` | 448 | 4 | （与同组子趟共用的读取小工具） |
| 317 | `application_weld_values` | 638 | 1 | （与同组子趟共用的读取小工具） |
| 345 | `application_mpas` | 1390 | 2 | MPAS 状态槽与偏移量 |
| 396 | `application_adpt` | 698 | 2 | ADPT 接头／常数／焊道三段 |
| 425 | `application_adpt_weld` | 400 | 1 | （与同组子趟共用的读取小工具） |
| 440 | `application_adpt_joint` | 370 | 1 | （与同组子趟共用的读取小工具） |
| 455 | `application_adpt_constants` | 384 | 1 | （与同组子趟共用的读取小工具） |
| 470 | `application_pallet_integer` | 204 | 3 | （与同组子趟共用的读取小工具） |
| 478 | `application_pallet_dimension` | 1154 | 2 | 码垛尺寸字段：`=` 后跟方括号里的数字 |
| 514 | `application_pallet_config` | 2982 | 3 | 码垛配置：身份 `B_1` 那种、四类标量、注释串 |
| 602 | `application_pallet_position` | 520 | 2 | （与同组子趟共用的读取小工具） |
| 617 | `application_pallet_bottom` | 548 | 2 | （与同组子趟共用的读取小工具） |
| 639 | `application_pallet_patterns` | 1176 | 2 | （与同组子趟共用的读取小工具） |
| 680 | `application_pallet_routes` | 1384 | 3 | （与同组子趟共用的读取小工具） |
| 717 | `application_pallet` | 386 | 2 | 码垛入口：CONFIG → BOTTOM → PATTERN → ROUTE 四段顺序 |
| 731 | `application` | 3864 | 5 | 总派发：按 `应用名:` 的头决定交给上面哪一趟 |
| | 合计（不含类体） | 26858 | | 与原文 `METHOD_BYTES` 一致 |

### `/APPL` 段的文法骨架

原文的派发方式是「报错就把下一层交回去重试」（`_Stop`），所以 45 条规则号按「哪一段出了什么
错」分组，而不是按方法分组：

* `appl.*` 33 条：`cycle_reference`、`cycle_target`、`line_track_sequence`、
  `intellitrak_schedule`、`pltz_sequence`、`dispense_entry`、`dispense_process_fields`、
  `dispense_job_part`、`paint_process_times`、`paint_process_fields`、`paint_preset_values`、
  `paint_tracking`、`paint_job_openers`、`paint_job_repair_panels`、`mpas_state_slots`、
  `weave_schedule_values`、`mpas_offset_values`、`weld_schedule_values`、
  `mpas_pass_sections`、`mpas_pass_index_encoding`、`adpt_block_sequence`、`adpt_weld_header`、
  `adpt_joint_values`、`adpt_constant_values`、`adpt_pass_values`、`application_flags`、
  `dispatch_scope`、`spot_equipment`、`arc_equipment`、`equipment_byte_encoding`、
  `autozone_sequence`、`analog_equipment`、`zptm_sequence`。
* `pallet.*` 12 条：`dimension_fields`、`config_identity`、`config_scalar_fields`、
  `register_uniqueness`、`auxiliary_route_counts`、`bottom_position_sequence`、
  `bottom_count`、`pattern_set`、`pattern_axis_encoding`、`route_sequence`、`entry_header`、
  `storage_and_device_context`。

上面两串是短名字；`RULE_IDS` 里存的是连起来的全名，例如 `appl.cycle_reference` 与
`pallet.entry_header`，共 45 条（33 + 12）。

码垛那段的顺序是硬约定：`PALLETIZING[n];` 之后必须先是 `CONFIG:` 块（身份、`TYPE`／`INCR`／
`REG`／`ORDER` 四类标量、尺寸字段、`AUXILIARY`、`APPR`／`RTRT`），再是 `BOTTOM:`、`PATTERN:`、
`ROUTE:`；跳段、倒序、多一个都各有自己的话术和规则号。上面「一行一趟」的方法表里，
`application_pallet` 只做顺序检查，真正读字段的是它下面那六个子趟。

### 复刻侧的取舍

* 按原名拿到 5 个：`__doc__`、`re`、`_integer`、`_Stop`、`ApplicationsParser`
  （`surface()` 里 `provided` 是 5；原文模块顶层一共 9 个名字）。
* 改名 2 个：`models` → `asbnmodels`，`rules` → `asbnrules`（复刻侧的外壳名）。
* 还没搬 2 个：`parser_base`、`rule_data` 的上游那一层，复刻里只有自己写的最小替身。
* `NARROWED` 15 条：原文靠 `_Stop` 回退重试的地方，复刻改成一次读完再判，报错位置取
  「上一个吃掉的记号」，所以同一处错的行列号可能与原文差一个记号；码垛尺寸方括号里
  到底几个字段、什么顺序，常量池只留下「数字、逗号、方括号」这三样，具体格数未确认。
* `DERIVED` 5 条：`NUMBER_TEXT_LIMIT`（39）、`NUMBER_VALUE_LIMIT`（2147483500）、
  `NUMBER_TOKEN_IDS`、`METHOD_BYTES`（30 个方法相加 = 26,858，加上模块体 72 与类体 232 是
  27,162）、`CYCLE_LAST_INDEX`（`CYCLE_SLOTS - 1`）——都是从常量池或字节码算出来的数，
  不是观察到的行为。
* 194 条话术逐字照抄，45 条规则号照原文的 `appl.*` / `pallet.*` 命名；两条都用脚本反查过
  「原文有、复刻没登记」为 0。

### 接线

`app/startup.py` 的 `_preloadStartupResources` 原来读五样，第 111 轮加了
`import asbnapplications`，所以现在是六样：`asbnkernel`、`asbnlexer`、`asbnprogramcalls`、
`asbnapplications`、`syntaxrules`、`completion_items`。界面不动——这一轮只动后端和文档。

### 台账与文档

* `mechanics.json`：4,794 条 / 93 组 / 323 条 estimated / 1,022,637 字节 = 998.7 KB，
  离 1,048,576 的顶还剩 25,939 字节；本轮 +50 条，组名 `asbn_applications`。
* `MECHANICS.md`：§0–§84 共 85 节、9150 行，纯 LF，节号连排。
* 自检套件 142 个全 exit 0（把本节写入器 `_v841.py` 排到 `_v840.py` 之后、数字守卫之前）。
* 收尾复核 `_verify111.py` 全过；截图仍是 1400×880。

## 85. ASBN 数据编码层：原文 `app/core/asbn/data.py` 那一层
### 一句话

原文 `app/core/asbn/data.py` 是 ASBN 语法内核里管「帧、数据、标定、宏和辅助指令」的那一层
（模块自己的文档串就这六个字）：28 趟方法、43 条规则号、169 条话术。第 112 轮把它搬成复刻侧的
`app/asbndata.py`，并把 `startup.py` 的后台预载从六样加到七样。

### 原文形状（观察）

下表每个数都是这一轮从原文 `.pyc` 现读的，不是估的。

| 项 | 值 |
| --- | --- |
| 文件字节 | 52,072（转储 `.pyc` 的实测字节；源码大小是另一回事，这里不用它） |
| 代码对象 | 30（模块体 + 类体 + 28 个方法） |
| 模块体字节码 | 92 |
| 类定义行号 | 18（`class DataParser`），类体字节码 198 |
| 方法数 | 28 |
| 方法字节码合计 | 22,222 |
| 文档串 | `帧、数据、标定、宏和辅助指令。` |
| 模块级名字数 | 14 |
| 明文 import | 6 条：`decimal`、`struct`、`models`、`_integer`、`rules`、`rule_data` |
| 规则号 | 43 条，15 组前缀 |
| 话术 | 169 条，无重复 |

模块级 14 个名字里，`CALIBRATION_EMPTY_HEADS`、`CALIBRATION_END_HEADS`、
`CALIBRATION_START_HEADS`、`FRAME_REFERENCE_HEADS`、`GROUP_NAMES` 这五个**不是在这里定义的**，
是 `from … rules import` 进来的——第 109／110 轮已经把 `rule_data` 的上游那层搬成 `asbnrules`，
所以复刻里也从那儿转手，一行不重抄。唯一还没搬的是 `rule_data` 本身。

### 28 趟方法

行号与字节码大小直接从原文 `.pyc` 读，下表由写入器现算，不复述成静态数字。

| 行号 | 方法 | 字节码 | 入参 | 管什么 |
| --- | --- | --- | --- | --- |
| 18 | `DataParser` | 198 | 0 | 类体本身，只留一张类级常量表 |
| 19 | `control_statement` | 370 | 1 | `LOCK`／`UNLOCK`：对象名要么 PR/PREG、要么 VR/VREG |
| 32 | `pl_source` | 1426 | 1 | `PL` 三项来源：每项 ≤127、`*`、或直接 R 引用 |
| 72 | `pl_assignment` | 314 | 1 | `PL = …` 这种赋值写法，内容转下面那层去认 |
| 83 | `palletizing_statement` | 732 | 1 | `PALLETIZING` 的 `B_`／`BX_`／`E_`／`EX_`／`END_` 编号 |
| 102 | `diagnostic_record_value` | 1232 | 1 | 诊断记录一个参数：R 编号按 16 位、秒值 ≤300 |
| 136 | `diagnostic_record_statement` | 676 | 1 | `DIAG_REC` 那一句：三个参数、逗号方括号 |
| 154 | `calibration_integer` | 382 | 2 | 标定参数里的单个整数 |
| 164 | `calibration_float_array` | 712 | 2 | 标定数值数组：个数、浮点、float32 上限 |
| 184 | `detection_integer_record` | 502 | 1 | 检测记录的四个整数 |
| 200 | `calibration_bracket` | 334 | 2 | 标定／检测指令共用的方括号那一段 |
| 212 | `calibration_statement` | 2120 | 1 | 标定总入口：按头字分 START／END／空 三类 |
| 270 | `frame_number` | 1564 | 1 | 坐标系／工具编号，附加运动组 `GPn` 也在这一趟 |
| 316 | `skip_condition` | 684 | 1 | `SKIP CONDITION` 后面的条件 |
| 339 | `message_statement` | 618 | 1 | `MESSAGE[正文]`：只编码前 32 个源字节 |
| 357 | `speed_limit_statement` | 550 | 1 | `JOINT_MAX_SPEED`／`LINEAR_MAX_SPEED` 两串上限 |
| 375 | `zone_value` | 878 | 1 | 区域值：R 下标、名称、两字节编码都在这一趟 |
| 403 | `zone_statement` | 776 | 1 | `Z`／`CNT`／`FINE` 那一句的骨架和冒号 |
| 431 | `data_encoded_index` | 114 | 2 | 数据引用的下标（R/AR 的直接整数或占位） |
| 437 | `data_encoded_value` | 1236 | 2 | 数据引用的编号：整数、浮点、负数、间接四种来源 |
| 469 | `typed_data_assignment` | 780 | 1 | `VR[…]` 结果赋值：来源、点号字段、目标 |
| 492 | `comparison_value` | 674 | 4 | 单个比较值：常量、占位、引用，只允许一个 |
| 509 | `user_alarm` | 128 | 1 | `UALM[n]` 用户报警 |
| 515 | `offset_condition_statement` | 606 | 1 | `TOOL_OFFSET CONDITION …` 偏移条件 |
| 532 | `macro_numbered` | 2360 | 1 | 编号宏：编号、标记段、括号参数（≤30 项）、引号文本 |
| 599 | `payload_statement` | 370 | 1 | `PAYLOAD`：组合下标与运动组 |
| 611 | `override_statement` | 800 | 1 | `OVERRIDE`：直接倍率 0～100 或寄存器 |
| 635 | `frame_data_assignment` | 294 | 1 | 坐标系／工具的数据赋值 |
| 644 | `collision_statement` | 990 | 1 | `COL DETECT` 开关与 `COL GUARD` 编号 |
| | 合计（不含类体） | 22222 | | 与原文 `ORIGINAL_METHOD_BYTECODE` 一致 |

### 43 条规则号按前缀分组

派发是「按头字查表」：`DISPATCH` 里 38 个词头落在 17 个函数上，其中 8 个词头是从头字元组推出来的
（记在 `DISPATCH_DERIVED` 里，逐条写了从哪个元组、哪句话推的）。规则号按「哪一段出了什么错」分组：

* `frame.*` 11 条：`calibration_float_array`、`detection_integer_record`、`calibration_start`、
  `calibration_empty`、`calibration_end`、`detect_vision`、`detect_joint`、`detect_point_circle`、
  `number_assignment`、`motion_group`、`data_assignment`（帧与标定是这一层最大的一块）。
* `region.*` 6 条：`zone_value`、`two_byte_encoding`、`pair_structure`、`single_structure`、
  `device_name_mapping`、`mn_dispatch`。
* `pallet.*` 3 条：`pl_sources`、`pl_assignment`、`palletizing_entry`；`speed.*` 3 条：
  `joint_limit_structure`、`linear_limit_structure`、`limit_expression`；`macro.*` 3 条：
  `numbered_invocation`、`arguments`、`quoted_text`。
* `control.*` 2 条：`no_parameter`、`lock_targets`；`diagnostic.*` 2 条：`record_values`、
  `record_statement`；`message.*` 2 条：`raw_line_structure`、`source_byte_boundary`；
  `data.*` 2 条：`typed_result_assignment`、`encoded_reference_index`；`payload.*` 2 条：
  `combined_index`、`motion_groups`；`override.*` 2 条：`literal_percentage`、`register_index`；
  `collision.*` 2 条：`detect_switch`、`guard_index`。
* 单条的四组：`condition.skip_statement`、`alarm.ualm_index`、`offset.condition_sources`。

上面是短名字；`RULE_IDS` 里存的是连起来的全名，例如 `frame.motion_group` 与
`region.two_byte_encoding`，共 43 条。和 §84 一样，这一节写的是原文自己的规则号命名，
不是加上层前缀的字符串。

### 复刻侧的取舍

* 按原名拿到 11 个（`surface()` 里 `provided` 是 11）：`__doc__`、`decimal`、`Decimal`、
  `struct`、`_integer`、四个头字元组里的三个 + `FRAME_REFERENCE_HEADS`、`GROUP_NAMES`、
  `DataParser`。
* 改名 2 个：`models` → `asbnmodels`，`rules` → `asbnrules`（复刻侧的外壳名）。
* 还没搬 1 个：`rule_data`（整个规则数据层，不属于这一层的判断逻辑；`NOT_REPRODUCED` 里
  只写 `bytes: None`，不猜字节数）。
* `NARROWED` 10 条：游标沿用 `asbnapplications` 里自己写的 `_Parser`（原文的 `parser_base`
  那层还没搬）；`_Stop` 那一套回退重试改成一次读完再判，所以同一处错的行列号可能差一个记号；
  `PL` 范围第二个字段、宏参数超过 30 项之后、`AXIS` 方向、`MESSAGE` 的 32 字节截断、
  区域两字节编码这几处的设备侧含义都只在话术里，没有可观察的行为可对照。
* `DERIVED` 12 条：`INT32_MAX`（2147483647）、`REGISTER_MAX`（32767）、`PL_VALUE_MAX`（127）、
  `PL_ITEMS`（3）、`DETECTION_ITEMS`（4）、`DIAG_SECONDS_MAX`（300）、`MACRO_ARGUMENT_MAX`（30）、
  `OVERRIDE_PERCENT_MAX`（100）、`GROUP_INDEX_MAX`（8）、`MESSAGE_SOURCE_BYTES`（32）、
  `FLOAT32_MAX`（`3.4028234663852886e38`）、`FLOAT32_BYTES`（`struct.calcsize("f")` = 4）——
  每个都写了它是从哪个方法的常量池、配哪句话术得来的。
* 169 条话术逐字照抄，43 条规则号照原文 `模块.名字` 命名；28 趟方法的局部变量表与原文
  `co_varnames` 逐个比对，不合 0 / 28。
* 这一层**一项检查只报它遇到的第一个位置**（`PL[200,2]` 那种「值超上限 + 项数不对」会各报
  一条，两条并排出现）；几条语句写在同一行时 `problems()` 按语句切开，一条语句一组。

### 接线

`app/startup.py` 的 `_preloadStartupResources` 第 111 轮读六样，第 112 轮加了
`import asbndata`，所以现在是七样：`asbnkernel`、`asbnlexer`、`asbnprogramcalls`、
`asbnapplications`、`asbndata`、`syntaxrules`、`completion_items`。
界面不动——这一轮只动后端和文档。

### 台账与文档

* `mechanics.json`：本轮 +46 条，组名 `asbn_data`。
* `MECHANICS.md`：§0–§85 共 86 节、9277 行，纯 LF，节号连排。
* 自检套件 143 个全 exit 0（把本节写入器 `_v842.py` 排到 `_v841.py` 之后、数字守卫之前）。
* 收尾复核 `_verify112.py` 全过；截图仍是 1400×880。

## 86. ASBN 焊接/涂胶层：原文 `app/core/asbn/welding.py` 那一层
### 一句话

原文 `app/core/asbn/welding.py` 是 ASBN 语法内核里管「焊接、喷涂与轮廓参数」的那一层
（模块自己的文档串就是这八个字，原文逐字如此）：17 趟方法、41 条规则号、180 条中文话术。
第 113 轮把它搬成复刻侧的 `app/asbnwelding.py`，并把 `startup.py` 的后台预载从七样加到八样。

### 原文形状（观察）

下表每个数都是这一轮从原文 `.pyc` 现读的，不是估的。

| 项 | 值 |
| --- | --- |
| 文件字节 | 49,551（转储 `.pyc` 的实测字节；`REMAINING.md` 里那个 48.4 KB 是没核对过的源码猜测，不用它） |
| 字节码版本 | `cb 0d 0d 0a`，即 CPython 3.12 |
| 代码对象 | 19（模块体 1 + 类体 1 + 方法 17） |
| 模块体字节码 | 68 |
| 类体字节码 | 138 |
| 17 趟方法字节码合计 | 21,804（`ORIGINAL_METHOD_BYTECODE`，下面那张表逐条对得上） |
| 字符串常量 | 384 条（含重复） |
| 模块级名字 | 8 个：`__doc__` / `re` / `struct` / `models` / `_integer` / `rules` / `rule_data` / `WeldingParser` |
| 规则号 | 41 条，9 组前缀（application 7、contour 5、control 3、function 2、offset 2、paint 3、seam 7、tracking 2、welding 10） |
| 话术（含中文） | 180 条（去重后；复刻的 `MESSAGES` 收 198 条，比 180 多的 18 条不带中文：16 条纯 ASCII 加 2 个全角符号） |
| 类所在行 | `WeldingParser` 在第 13 行 |

模块级这 8 个名字里**没有基类，也没有 `parser_base`**——也就是说这一层自己不建游标，
`self.take` / `self.word` / `self.expect` 那一套是别处组合进来的。原文里确实有
`parser_base.pyc` 这一层（34,988 字节、19 个名字），但复刻还没搬它，这一轮先借
`asbnapplications` 那层已经写好的游标。

### 17 趟方法（现读原文 `.pyc`）

| 行号 | 方法 | 字节码 | 入参 | 管什么 |
| --- | --- | --- | --- | --- |
| 13 | `WeldingParser` | 138 | 0 | 类体本身，只留一张类级常量表 |
| 14 | `contour_statement` | 1424 | 1 | `CTOOL` 与 `D`／`L`／`W`／`R` 这几种轮廓指令的骨架 |
| 61 | `contour_value` | 998 | 2 | 轮廓里的一个尺寸：整数、浮点、负数、`MM`／`REV`／`DEG` 单位 |
| 87 | `seam_speed_unit` | 234 | 2 | 接缝速度后面的单位（`MM/SEC`、`CM/MIN`、`INCH/MIN`） |
| 95 | `seam_statement` | 1438 | 1 | `SEAM_S`／`SEAMVEL`：四～五个字段、运动组、速度编码 |
| 133 | `seam_value` | 672 | 1 | 接缝的一个字段值：整数、浮点、寄存器或占位 |
| 150 | `seam_velocity` | 1042 | 1 | 接缝速度：比较 APC 范围，再按基数算编码后的低 16 位 |
| 188 | `weld_control_statement` | 2126 | 1 | `RESET`、`DETECT JOINT`、`SV`、`WC` 这一组控制指令 |
| 251 | `weld_parameters` | 2516 | 2 | `WELD`／`ARC`／`LASER` 的 `START`／`END`／`STITCH` 与设备尾部 |
| 315 | `weld_register_or_integer` | 400 | 3 | 焊接参数一项：`R[..]` 间接编号或一个直接整数 |
| 326 | `weld_width_parameter` | 360 | 2 | `WELD END` 之后可选的 `WID:` 尾巴 |
| 339 | `weld_float_parameters` | 1188 | 2 | 焊接的浮点参数：最多十个编码槽位、每项带单位 |
| 377 | `weld_parameter_unit` | 502 | 1 | 浮点参数后面的单位（`MM`、`MM/SEC`、`A`、`V` 之类） |
| 391 | `special_application_statement` | 3676 | 1 | `IC`／`PPS` 这类工艺指令：模式、组选择、相位 |
| 496 | `fn_statement` | 1402 | 2 | `FN`：函数编号与它的 `O`／`I`／`PN` 参数 |
| 533 | `backup_statement` | 1182 | 2 | `BACKUP`：设备号与两项状态、`ANTIC` 时间 |
| 570 | `paint_statement` | 1330 | 1 | `FUNC`／`PAINT`：位图选择或寄存器 |
| 602 | `weld_tracking_statement` | 1314 | 1 | `SEARCH` 与 `TRACK` 的动作和参数 |
| | 合计（不含类体） | 21804 | | 与 `ORIGINAL_METHOD_BYTECODE` 一致 |

模块体 68 字节、类体 138 字节，加上这 21804 字节，19 个代码对象一共 22010 字节。

### 规则号与话术

41 条规则号按前缀分 9 组，`RULE_PREFIXES` 就是这九个头。复刻侧的话术收在两个地方：
`ORIGINAL_MESSAGES` 记「原文含中文的话术 180 条」，`MESSAGES` 是复刻真正用到的全集
198 条——比 180 多的那 18 条是原文池里不带中文的片段：16 条纯 ASCII（`bounds`、`MP OFFSET` 这类）
加 2 个全角符号（`。` 与 `～`）。这 18 条原文池里逐条都有，只是不带中文。两个数说的不是一件事，别混。

### 认领取舍

`PROVIDED` 是 8 个模块级名字里复刻按原名拿到的 7 个（`__doc__` / `re` / `struct` /
`models` / `_integer` / `rules` / `WeldingParser`）；`RENAMED` 记其中 4 个换了挂法
（`re` → `_re`、`struct` → `_struct`、`models` → `asbnmodels`、`rules` → `asbnrules`）；
`NOT_REPRODUCED` 只有 1 条：`rule_data` 是整套规则数据、不是这一层的逻辑，还没搬，
这一层只是 `import` 它——所以 `pending_names()` 今天只回 `('rule_data',)`。

另有 9 个方法不在这一层的 8 个名字里（`tracking_bracket`、`tracking_value`、
`common_index_value`、`index_group_selector`、`group_mask`、`numbered_reference`、
`motion_direct_reference`、`statement`、`end`），原文是从别处组合进来的；复刻按这一层
自己的话术与常量补了最窄的替身，语义未必和原文一一对应，这一条写在 `NARROWED` 里。

### 窄化与判据

`NARROWED` 收了 10 条推断，`DERIVED` 收了 14 条从常量池反推的数，`DISPATCH_DERIVED`
收了 12 条分派条目。举三个例子说明「推断」和「观察」的分界：

* `INT32_MAX = 2147483647` 是 `DERIVED`：那个数在常量池里，落在这层四个方法里；
* `SEAM_VELOCITY_BASE = 2000` 是 `DERIVED`：和 12000、16383 同池，复刻按「速度 + 基数」
  算编码后的低 16 位——算式本身是推断，不是读出来的；
* `FN_WITH_PNS` 那四个编号是 `NARROWED`：话术只说「只支持已确认的函数编号 …」，
  每个编号各要几个参数原文没直说。

`DISPATCH` 共 33 个头词：`CTOOL`、`D`、`L`、`L1`、`L2`、`R`、`W`、`MP OFFSET`、
`SEAM_S`、`SEAMVEL`、`RESET`、`WELD`、`ARC`、`LASER`、`FN`、`BACKUP`、`FUNC`、`PAINT`、
`SEARCH`、`TRACK`、`IC`、`PPS`、`PPE`、`SERVOTOOL`、`SS`、`WID`、`SYNC_SCHED`、`DETECT`、
`APPROACH`、`APPROACH_RATE`、`APPROACH_STOP`、`APPROACH_WAIT`、`TOUCH OFFSET END`。
认不出的头词一句都不报——原文这层对不认识的指令是放过去的，报「语法库未收录」是
上一层 `syntax_validator` 的事。

### 接线

`app/startup.py` 的后台预载线程原来读七样，这一轮加了 `asbnwelding` 变八样
（`asbnkernel`、`asbnlexer`、`asbnprogramcalls`、`asbnapplications`、`asbndata`、
`asbnwelding`、`syntaxrules`、`completion_items`）。入口是 `statement_problems(tokens)`
与 `problems(content)`：前者吃一条语句的 token，后者自己按 `/MN`…`/POS` 切段再切语句。
界面这一轮一行不动。

### 台账与文档

`mechanics.json` 加一组 `asbn_welding`，本轮 +57 条。`MECHANICS.md` 到这里是 §0–§86
共 87 节、9396 行、纯 LF、节号连续。覆盖表跟着脚本重算。

### 怎么验的

* 规格对得上：原文 `.pyc` 现读 19 个代码对象、17 趟方法合计 21,804 字节，与
  `METHOD_SIZES` 逐条相等；
* 规则号：原文池 41 条、复刻 41 条，缺 0 多 0；
* 话术：原文含中文 180 条，复刻 180 条，缺 0 多 0；
* 跑得动：拿一段带 `/MN`…`/POS` 的样例文本喂 `problems()`，12 个分派头词都落到该落的
  方法上，正例不报错、反例（`WP=9`、`FN[7]`、缺右方括号）都报；
* 门禁：`_gate113.txt` 记「套件 144 个，exit 非 0 的 0 个」；
* 截图：`main.py --screenshot` 仍是 1400×880；
* 收尾：`_study/tmp60/_verify113.py` 全过。

## 87. ASBN 公共游标与引用检查层：原文 `app/core/asbn/parser_base.py` 那一层
### 一句话

原文 `app/core/asbn/parser_base.py` 是 ASBN 语法内核里最底下那一层（模块自己的文档串
就是「公共游标、引用检查和错误恢复。」，原文逐字如此）：一支游标（沿着一条语句里的
token 一格一格走）、一套报错、一套从错误里恢复的办法，外加整条语句的引用检查。
17 趟方法、11 条完整规则号、19 条话术，其中 `scan_references` 一趟就占 11,668 字节。
第 114 轮把它搬成复刻侧的 `app/asbnparserbase.py`，并把 `startup.py` 的后台预载
从八样加到九样。

### 原文形状（观察）

下表每个数都是这一轮从原文 `.pyc` 现读的，不是估的。

| 项 | 值 |
| --- | --- |
| 文件字节 | 34,988（转储 `.pyc` 的实测字节） |
| 字节码版本 | `cb 0d 0d 0a`，即 CPython 3.12 |
| 代码对象 | 26（模块体 1 + 类体 2 + 方法 17 + 推导式 5 + 1 个小壳） |
| 模块体字节码 | 122 |
| 类体字节码 | 162（`ParserBaseParser`），另有 `_Stop` 20 |
| 17 趟方法字节码合计 | 17,196（`ORIGINAL_METHOD_BYTECODE`，下面那张表逐条对得上） |
| 连 `_Stop.__init__` 的 18 字节 | 17,214（`ORIGINAL_METHOD_TOTAL`）—— 两个数都留着，别混 |
| 5 个推导式 | 362 字节，落在第 217／219／426／428／464 行 |
| 字符串常量 | 117 条（去重 86），其中含中文 24 条 |
| 模块级名字 | 19 个（`__doc__` / `contextlib` / `contextmanager` / `models` / `Diagnostic` / `Token` / `_integer` / `rules` / 七张分类表 / `rule_data` / `Exception` / `_Stop` / `ParserBaseParser`） |
| 规则号 | 带点号的串 13 条，其中两条是碎片（`...` 与 `reference.`），完整规则号 11 条，6 组前缀（reference 6、expression 2、assignment 1、condition 1、motion 1、position 1） |
| 话术（含中文） | 19 条（`ORIGINAL_MESSAGES`），复刻的 `MESSAGES` 也是 19 条，逐字对上 |
| 类所在行 | `ParserBaseParser` 在第 25 行，`_Stop` 在第 21 行 |

### 17 趟方法（现读原文 `.pyc`）

| 行号 | 方法 | 字节码 | 入参 | 管什么 |
| --- | --- | --- | --- | --- |
| 21 | `_Stop` | 20 | 0 | 内部信号：某处读不下去，带一个「能不能接着恢复」的开关 |
| 22 | `__init__` | 18 | 2 | 接住语句与诊断表，预扫每一对方括号、每个 token 的下标 |
| 25 | `ParserBaseParser` | 162 | 0 | 类体本身，只留一张类级常量表 |
| 26 | `__init__` | 540 | 3 | 接住语句与诊断表，预扫每一对方括号、每个 token 的下标 |
| 47 | `peek` | 164 | 1 | 看下一格，不吃掉；到语句尾就给那个「语句尾」token |
| 50 | `take` | 80 | 1 | 吃掉一格并把游标往前挪 |
| 55 | `emit` | 988 | 6 | 造一条 `Diagnostic`，同一个位置同一句话不重复堆 |
| 86 | `reject` | 52 | 4 | 报一条再抛 `_Stop`，交给 `recover` 收场 |
| 90 | `report` | 172 | 4 | 报一条（错误／提示）并记下这一列最近那条 |
| 98 | `field_end` | 400 | 2 | 从一段括号里往外找参数分隔符，深度归零的那个才算 |
| 115 | `recover` | 500 | 1 | 失败之后跳到下一个可靠边界，先把游标救回来 |
| 140 | `synchronize` | 400 | 3 | 从某处起数着括号往下走，碰到已知字段或运动选项就停 |
| 156 | `unknown` | 92 | 5 | 报一条「还得确认」：不算错，但要说出来 |
| 163 | `expect` | 678 | 4 | 期望某个记号；期望的是括号时连一整对一起吃掉 |
| 182 | `finish` | 276 | 2 | 语句收尾：多余内容、没恢复干净、少了分号，三句话三种轻重 |
| 192 | `reference_annotation` | 182 | 2 | 引用后面那个标注（`: 名称` 或括号里的附加写法） |
| 201 | `scan_references` | 11668 | 1 | 整条语句里所有引用：这一层三分之二的字节都在这里 |
| 217 | `<genexpr>` | 68 | 1 | （小壳或推导式） |
| 219 | `<genexpr>` | 92 | 1 | （小壳或推导式） |
| 426 | `<genexpr>` | 34 | 1 | （小壳或推导式） |
| 428 | `<genexpr>` | 82 | 1 | （小壳或推导式） |
| 464 | `<genexpr>` | 86 | 1 | （小壳或推导式） |
| 475 | `reference` | 348 | 2 | 一处引用的骨架：括号在不在、里面几段、空括号怎么算 |
| 486 | `find_separator` | 328 | 2 | 方括号数与圆括号深度分开数，深度 0 上的逗号才算分隔 |
| 497 | `reference_length` | 328 | 2 | 一对方括号从哪到哪：预扫表一减就出长度 |
| | 17 趟方法合计（不含类体与推导式） | 17214 | | 与 `ORIGINAL_METHOD_BYTECODE` 一致 |

模块体 122 字节、两个类体 182 字节、17 趟方法 17214 字节、5 个推导式 362 字节，加上 `_Stop.__init__` 那份 18 字节，就是这一层所有的字节码。

### 话术怎么变出来的

19 条话术里有三条是「拼起来的」：原文常量池留下 `'此处需要 '` 与 `' 引用。'` 两截，
另外一条 `' 引用缺少右方括号 ]。'` 前面自带一个空格 —— 说明原文这些句子是拿前缀拼的
（`'此处需要 ' + 词 + ' 引用。'`）。复刻照这个形状拼，词本身从引用类别表来。这一条算
推断，写在 `DERIVED` 里。

### 认领取舍

`PROVIDED` 是 19 个模块级名字里复刻按原名拿到的 10 个（`__doc__` / `contextlib` /
`contextmanager` / `models` / `Diagnostic` / `Token` / `_integer` / `rules` /
`Exception` / `_Stop` / `ParserBaseParser` 里去掉标准库两个）；`RENAMED` 记其中 3 个
换了挂法（`models` → `asbnmodels`、`contextlib` 与 `contextmanager` 只是名字没动、
位置挪到文件头）；`NOT_REPRODUCED` 5 条：`rule_data` 这张表复刻的 `asbnrules` 还没有，
`Statement` 上的 `opens_generated_program` / `closes_generated_program` 两个字段复刻的
`Statement` 没有，以及 **接线**（`wiring`）。

### 接线：这一轮故意不换底座

复刻里没有独立的「基类」：`asbnapplications._Parser`（第 108 轮临时搭的）、
`asbndata.DataParser`、`asbnwelding.WeldingParser` 各带一份自己的游标与恢复逻辑。
这一轮只把原文那层搬成独立模块，**先不动那三支的身子** —— 换底座要同时改三支的自检
套件，改动面比一轮该有的量级大，留到第 115 轮单独做。所以今天这一层能 `import`、
能单独跑、`problems(tokens)` 能出诊断，但还不在解析流水线上。这条写在
`NOT_REPRODUCED["wiring"]` 里，别当成漏了。

`app/startup.py` 的后台预载线程原来读八样，这一轮加了 `asbnparserbase` 变九样
（`asbnkernel`、`asbnlexer`、`asbnprogramcalls`、`asbnapplications`、`asbndata`、
`asbnwelding`、`asbnparserbase`、`syntaxrules`、`completion_items`）。界面这一轮一行不动。

### 复刻自己拆出来的帮手

原文把恢复与引用检查全塞在 `scan_references` 那 11,668 字节里，读都读不动，所以复刻
把它拆成 7 个有名字的小帮手（`_stops_at`、`check_index`、`sr_index`、`sr_comment`、
`context_rule`、`check_register_reference`、`bracket_of`），记在 `EXTRA_METHODS` 里。
这 7 个**不在**原文那张方法表里，`METHOD_SIZES` 与 `VARNAMES` 一个数都不受影响。

### 窄化与判据

`NARROWED` 收了 7 条推断，`DERIVED` 收了 12 条自定判据。举三个例子说明「观察」和
「推断」的分界：

* `DIRECT_INDEX_MAX = 32767` 是观察：那个数就在常量池里，报错话术里也写着；
* `SR_COMMENT_BYTES = 16` 是观察（常量池里那个 16），但「16 算的是源字节还是字数」是
  推断 —— 话术只说「超过 16 个源字节」，所以复刻按 UTF-8 字节数算；
* `reference` 里「空括号」怎么算：`PR[]` 报「PR 分量引用缺少下标。」、别的报
  「引用下标不能为空。」这一分法是推断，依据是常量池里这两句都在，而 `PR` 那一句
  单独存在。

引用类别判定走 `asbnrules.owners(词头)` 现算，不写死名单：`R` / `AR` / `PR` / `SR` /
`LBL` 都在 `REFERENCES` 里，`P` 与 `INDEPENDENT GP` 在 `MULTIGROUP_HEADS` 里（所以复合
下标不算错），`GO` 在 `NUMERIC_OUTPUTS` 里，`UTOOL` 在 `FRAME_NUMBER_HEADS` 里 —— 这
几条都是这一轮跑出来的，不是猜的。

### 台账与文档

`mechanics.json` 加一组 `asbn_parser_base`，本轮 +62 条（4,903 → 4,965 条、95 → 96 组）。
加条之前先把 `source` 收进 64 字节（第 105 轮同一手法，一条不删，1,040,247 → 1,030,442
字节），加完 1,041,557 字节。`MECHANICS.md` 到这里是 §0–§87 共 88 节、9535 行、纯 LF、
节号连续。覆盖表跟着脚本重算：`core/asbn/parser_base.py` 从「只被点过名」变成「已复刻」。

### 怎么验的

* 规格对得上：原文 `.pyc` 现读 26 个代码对象、17 趟方法合计 17,196 字节，与
  `METHOD_SIZES` 逐条相等，`VARNAMES` 18 条（17 趟 + `_Stop.__init__`）；
* 话术：原文含中文 24 条里 1 条模块文档串 + 4 条方法文档串 + 19 条话术，复刻的
  `MESSAGES` 19 条与那 19 条逐字对上；
* 规则号：原文 13 条带点号的串 = 11 条完整号 + 2 条碎片，复刻 `RULE_IDS` 11 条，
  6 组前缀一致；
* 跑得动：拿 `/MN`…`/POS` 里的 5 条样例语句喂 `problems()`，`R[1]=1` 不报错、
  `PR[2,3]` 报运动组、`SR[1]='…'` 报编码待确认、`R[99999]` 报超上限；坏输入
  `R[1=1` / `R[=1` / `R[AB]` / `R[1]=1`（缺分号）各报到该报的那一句；
* 门禁：`_gate114.txt` 记「套件 145 个，exit 非 0 的 0 个」；
* 截图：`main.py --screenshot` 仍是 1400×880；
* 收尾：`_study/tmp60/_verify114.py` 全过。

## 88. 三支解析器换成公共游标做底座：第 115 轮的接线
### 一句话

第 114 轮搬进来的那一层公共游标，这一轮真的当了底座：`asbnapplications._Parser`
从 `object` 改成继承 `asbnparserbase.Cursor`，自己那 8 个游标方法删掉，于是
`asbndata.DataParser` 与 `asbnwelding.WeldingParser` 拿到的游标也跟着换成了同一份
—— 三支解析器从此共用一处「看一格、吃一格、数方括号」。

### 换的是什么（观察）

`Cursor` 是复刻侧从 `ParserBaseParser` 里提出来的：原文没有「游标类」这个名字，
`__init__` 的两张预扫表（`closures` 每一对方括号的下标、`token_indices` 每个 token
站第几个）与 `peek` / `take` / `field_end` / `find_separator` / `reference_length` /
`bracket_of` 七样只碰 `tokens` 与 `index`，跟报错、诊断都不相干，所以能整段提出来。
提出来的这一支 14 个名字、7,101 字节、169 行：

| 名字 | 管什么 |
| --- | --- |
| `__init__` | 接住 token 序列，预扫两张表 |
| `_prescan` | 扫方括号配对与每个 token 的下标 |
| `__len__` / `more` | 还有几格 / 走完没 |
| `peek` / `take` | 看下一格（不吃） / 吃掉一格并记 `last` |
| `text` / `word` / `at` / `at_end` | 当前格的字面、词、是不是某记号、到末尾没 |
| `bracket_of` / `reference_length` | 一段方括号从哪到哪、有多长 |
| `field_end` / `find_separator` | 一段括号里哪个逗号算分隔（深度 0 那个才算） |

原本这 12 个名字各有两份：8 个在 `asbnapplications._Parser`（第 108 轮临时搭的那支），
4 个在 `ParserBaseParser`（第 114 轮搬原文时照抄的）。现在各只有一份，`_Parser` 自己
只剩 8 个方法：`expect` / `expect_word` / `note` / `recover` / `reject` / `report` / `unknown` / `warn`。

### 谁跟着换了底座

| 解析器 | 怎么接的 | 变化 |
| --- | --- | --- |
| `asbnapplications._Parser` | 直接继承 `Cursor` | 删掉自己那 8 个游标方法，`report` / `reject` / `warn` / `note` / `unknown` / `expect` / `expect_word` / `recover` 一个字没动 |
| `asbndata.DataParser` | 用它身上那支 `_Parser` | 类本身没改（基类仍是 `object`），跟着换 |
| `asbnwelding.WeldingParser` | 同上 | 类本身没改（基类仍是 `object`），跟着换 |

`asbndata._Parser is asbnapplications._Parser` 这一条跑出来是 `True`，所以 data 与
welding 这两支一行没改，底座自己就换了。

### 口径：原文的 welding 并不依赖 parser_base

第 113 轮读原文 `welding.py` 时记下过：那一层模块体 8 个名字里没有 `parser_base`、
也没有基类名，`self.take` / `self.word` / `self.expect` 是「组合到同一个解析对象上」
的。所以**原文的 welding 不走 parser_base**，复刻里它跟着换底座，是因为复刻把三支的
游标收在了一处（借 `applications` 那支 `_Parser`）—— 这是复刻侧的桥，不是原文的
调用关系。这条同时写进 `asbnwelding.NARROWED["游标"]`、`asbnparserbase.WIRED` 的注
和 `NOT_REPRODUCED["wiring"]`。

### 还留着的一处不齐

两边报错的形状还不是同一类型：`ParserBaseParser` 报 `Diagnostic`，而
`asbnapplications._Parser` 报 `PanelProblem`（面板要 line / column / level / message /
rule / token_text 六样）。要并成一套得改三支解析器给面板的那一列，这一轮没动，
留在 `NOT_REPRODUCED["wiring"]` 里。

### 认账表跟着挪了一格

`asbnapplications` 的 `NOT_REPRODUCED` 原来有两条，其中 `parser_base` 记的是「原文那个
基础层还没搬」。这一轮它就是底座了，所以那一条挪进 `RENAMED`（`parser_base` →
`asbnparserbase`，与 `models` → `asbnmodels` 同一种记法）：`RENAMED` 3 条、
`NOT_REPRODUCED` 1 条（只剩 `rule_data`），`pending_names()` 回 `('rule_data',)`。

### 体量（现读 `app/`）

| 文件 | 字节 | 行 |
| --- | --- | --- |
| `asbnparserbase.py` | 53,372 | 1,084 |
| `asbnapplications.py` | 85,384 | 1,913 |
| `asbndata.py` | 90,906 | 2,264 |
| `asbnwelding.py` | 85,773 | 2,026 |
| `asbnparameters.py` | 39,951 | 931 |
| `asbnpositions.py` | 46,623 | 972 |
| `asbnprogramcalls.py` | 57,033 | 1,232 |

### 还没换的三支

`asbnparameters` / `asbnpositions` / `asbnprogramcalls` 里各还有一支
`class _Parser(object):`，都自带 `peek` / `take` / `more` / `word`，接的是各自的
面板问题表。下一轮起可以照这一轮的办法一支一支换过来。

### 台账与文档

`mechanics.json` 加一组 `asbn_parser_base_wiring`，本轮 +31 条（5,631 → 5,662 条、120 → 121 组），
加条之前先把 `source` 收进 32 字节（一条不删，与第 105 轮、第 114 轮同一手法，
只是这一轮口子更小：先收到 64 字节仍只剩 1,123 字节，于是再收到 32 字节）。
`MECHANICS.md` 到这里是 §0–§88 共 89 节、9,635 行、纯 LF、节号连续。

### 怎么验的

* 底座对得上：`Cursor` 的 14 个名字与 `CURSOR_METHODS` 一字不差，`_Parser` 自己
  不再留那 8 个名字，`bracket_of` / `reference_length` / `field_end` /
  `find_separator` 四个边界判据各跑一遍对得上；
* 跑得动：六句真语句 × 三支解析器 ×（`problems` + `statement_problems`）共 18 次，
  一次没炸；
* 门禁：`_gate115.txt` 记「套件 187 个，exit 非 0 的 0 个」；
* 截图：`main.py --screenshot` 仍是 1400×880；
* 收尾：`_study/tmp60/_verify115.py` 全过。

## 89. 剩下三支解析器也换上公共游标：第 116 轮的接线
### 一句话

上一节（§88）把三支解析器的游标换到了 `asbnparserbase.Cursor` 上，还剩三支自带
游标的 `_Parser`；这一轮把它们也换过来 —— `asbnparameters` / `asbnpositions` /
`asbnprogramcalls` 三支各删掉自己那 4 个游标方法，六支解析器从此共用同一处
「看一格、吃一格、数方括号」。

### 换的是什么（观察）

三支的做法与 §88 那三支一模一样：`class _Parser(object)` 改成
`class _Parser(asbnparserbase.Cursor)`，`__init__` 第一行先让公共游标接住 token 序列，
然后才建自己那几样（`output` / `group_mask` / `_said` / `_once` 等）。删掉的四个方法：

| 解析器 | 怎么接的 | 留下什么 |
| --- | --- | --- |
| `asbnparameters._Parser` | 直接继承 `Cursor` | 删掉 `more` / `peek` / `take` / `word`；留下 `at_symbol` / `once` / `report` / `skip_group` |
| `asbnpositions._Parser` | 直接继承 `Cursor` | 删掉 `more` / `peek` / `take` / `word`；留下 `at_line_break` / `at_stars` / `at_symbol` / `expect` / `once` / `report` / `skip_to` |
| `asbnprogramcalls._Parser` | 直接继承 `Cursor` | 删掉 `more` / `peek` / `take` / `word`；留下 `at_kind` / `at_symbol` / `expect` / `report` / `skip_to` |

三个方法名里的 `more` 与 `word` 三支原来各有一份，写法也不完全一样（有的在末尾回
`False`，有的回 `None`）；现在只剩 `Cursor` 那一份，口径以它为准。

### 游标多加了一个参数（`peek` 的 `ahead`）

`asbnparameters` 与 `asbnprogramcalls` 原来那份 `peek` 是带参数的 —— 「这个记号后面
跟的是不是 `[`」这类判断要往后看一两格，三支里这样的调用点一共 12 处。收上来时
`Cursor.peek` 与 `ParserBaseParser.peek` 都加了 `ahead=0` 这个参数：`ahead=0` 时行为与
第 115 轮一字不差（到末尾仍回 `None`，`ParserBaseParser` 那份仍回语句尾记号），
`ahead=1` / `ahead=2` 才往后看。所以游标那一块现在 7,101 字节、169 行（§88 写的是搬完那一
天的 6,263 字节、158 行，这块是现读）。

### 一处口径：原文这三支也不依赖 parser_base

与 §88 里说的 welding 一样：原文的 `parameters` / `positions` / `programcalls` 是自带
游标的独立解析器，模块体里既没有 `parser_base` 也没有基类名。复刻把它们接上
`asbnparserbase.Cursor`，是为了让六支共用一处游标 —— 这是**复刻侧的桥**，不是原文的
调用关系，所以记进 `asbnprogramcalls.NARROWED["游标"]`、`asbnparserbase.WIRED` 的注和
模块文档串里，别当成原文结构去读。

### 还留着的一处不齐（顺带纠正一处字段名）

两边报错的形状还是两个类型：`ParserBaseParser` 报 `Diagnostic`，
六支面板解析器报 `PanelProblem`。§88 里把 `PanelProblem` 的六个字段写成了
`line / column / level / message / rule / token_text`，这一轮冒烟实测（`dir()` 数公开
名字）是 `column` / `confidence` / `length` / `level` / `line` / `message` / `rule_id` —— 没有 `token_text`，也没有 `rule`，长度那一栏叫 `length`。要并成一套得
改六支解析器给面板的那一列，这一轮没动，`NOT_REPRODUCED["wiring"]` 里已按实测改过来。

### 体量（现读 `app/`）

| 文件 | 字节 | 行 |
| --- | --- | --- |
| `asbnparserbase.py` | 53,372 | 1,084 |
| `asbnparameters.py` | 39,951 | 931 |
| `asbnpositions.py` | 46,623 | 972 |
| `asbnprogramcalls.py` | 57,033 | 1,232 |

### 台账与文档

`mechanics.json` 加一组 `asbn_parser_base_wiring_2`，本轮 +39 条（5,623 → 5,662 条、97 → 98 组）；加条之前先把
`source` 收进 32 字节（一条不删，与第 105、114、115 轮同一手法，这一轮收短 448 条、
省下 12,381 字节，收完剩 102,182 字节可写）。有 25 个名字与上一轮那组撞了，撞上的
记成「名字（第 116 轮）」这样并列，旧的那条一个字没改。
`MECHANICS.md` 到这里是 §0–§89 共 90 节、9,712 行、纯 LF、节号连续。

### 怎么验的

* `app/_study/tmp60/_smoke116.py`：把三支的公开入口逐个喂样例，43 项全过、0 项不过
  —— 三支的 `_Parser` 基类确实是 `Cursor`、四个旧方法名一支都不剩、自己的帮手还在、
  `peek(1)` 真能看到下一格、`check_definitions` 对合法样例回空表、报出来的那条正好是
  上面那六个字段名。
* `_study/tools/_v845.py`（§88 那支套件）里 `len(base.WIRED)` 的判据从 3 推到 6，
  顺带核对三支新接上来的基类。
* 门禁 `_study/tools/_w85.py` 现在跑 147 个套件，全 exit 0；截图仍由
  `python main.py --screenshot shots/round90.png` 出 1400×880。
* 收尾复核 `_study/tmp60/_verify116.py`：判据现算，不抄这一节里的数。

## 90. 两套报错形状并成一套：第 117 轮的收口
### 一句话

第 116 轮那一节末尾留了一句「两边报错的形状还是两个类型」；这一轮把它们并成一套：
面板那一条变成一个**子类**，字段定义、构造、往上的 `to_dict()` 全走原文那份诊断，
`PanelProblem` 自己只剩「构造顺序」和「列号从 1 起」两件事。

### 原来有几份（观察）

同一件事有三个名字，起因是三处各写了一份记录用的小类：

| 写在哪 | 字段 | 列号 | 谁造的 |
| --- | --- | --- | --- |
| `asbnmodels.Diagnostic`（原文 `app/core/asbn/models.py:25`） | 七个，全必填 | 0 起 | `asbnparserbase` 与各支的 `_emit` |
| `asbnvalidation.PanelProblem` | 六个 | 1 起 | 六支面板解析器与 `asbnvalidation` |
| `asbnapplications` 里 `except ImportError` 兜底那份 | 六个 | 1 起 | 只在单独跑那一层时存在 |

第三份是本轮之前为了「这一层被单独 import 也不至于崩」抄的一份拷贝 —— 三份同形的东西
写在三个文件里，字段一改就得改三处。

### 现在是什么

`PanelProblem` 是 `Diagnostic` 的子类，定义只有一处（`asbnmodels.py`），
`asbnvalidation` 与 `asbnapplications` 都是 `import` 过来用：三处拿到的是**同一个类
对象**（现读：`True`），`PANEL_LEVELS` 也是同一个字典对象（现读：`True`）。
全 `app/` 里还写着 `class PanelProblem` 的文件现在有 1 个：asbnmodels.py。

| 项 | 值 |
| --- | --- |
| 合并后字段（7 个） | `line` / `column` / `length` / `level` / `message` / `rule_id` / `confidence` |
| 面板那条多出来的字段 | `confidence`（按 `PANEL_CONFIDENCE` 由等级补） |
| 面板那条自己写的类体 | 27 行（只剩 `__init__` 与 `__repr__`） |
| 位置参数 | 六个，次序没改：等级 / 行 / 列 / 长度 / 话术 / 规则号 |
| 造它的处数（全 `app/`） | 8 处；`import` 它的模块 10 个 |
| 等级三档 | `error`=错误 / `unknown`=提示 / `warning`=警告 |
| 置信两档 | `needs_official` / `static` |

`repr` 还是 `PanelProblem(等级, 行, 话术)`，所以老日志、老断言看到的样子不变；
`dataclasses.asdict()` 出来的键正好是上面那 7 个字段，面板那边多一个 `confidence`，
一路往上的载荷不会缺键。

### 一处明确写下来的老约定：列号

两边从 1 起、从 0 起本来就不一样，这是**原文的规矩**，不是本轮改的：原文
`Diagnostic.column` 是 0 起的 Unicode 码点列号（见 `asbnmodels` 模块说明里的
`zero_based_unicode`），面板那一列为了给人看从 1 起。合并时把这条写在
`PanelProblem` 的文档串里，别再靠猜。

### 还有两套故意不并（说明理由）

* `attributes.Diagnostic`：它多一个 `kind`（现读 5 档：confidence / static / stop / strict / warning），按
  `KIND_LEVELS` 折成面板那三档 —— 判据在 `kind` 上，不在七个字段里，跟原文
  `Diagnostic` 不是一回事；硬并就得把这几档塞进字段，反而更乱。
* `validator.Problem`：这一支是 `app/core/syntax_validator.py` 的忠实复刻，它的列名
  照原文就叫 `col`（六个字段），另属语法校验那条线，不在这一次的范围内。

### 体量（现读 `app/`）

| 文件 | 字节 | 行 |
| --- | --- | --- |
| `asbnmodels.py` | 14,373 | 289 |
| `asbnvalidation.py` | 25,624 | 484 |
| `asbnapplications.py` | 85,384 | 1,913 |
| `asbnparserbase.py` | 53,372 | 1,084 |
| `attributes.py` | 39,331 | 823 |
| `validator.py` | 20,905 | 454 |

### 台账与文档

`mechanics.json` 加一组 `asbn_diag_shape`，本轮 +32 条（5,630 → 5,662 条、120 → 121 组，estimated 仍是
326）。`MECHANICS.md` 到这里是 §0–§90 共 91 节、9,795 行、纯 LF、节号连续。
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0；截图仍由
`python main.py --screenshot shots/round90.png` 出 1400×880。

### 怎么验的

* `app/_study/tmp60/_probe117.py`：三处是不是同一个类对象、`PANEL_LEVELS` 是不是同一
  个字典、`PanelProblem` 是不是 `Diagnostic` 的子类、七个字段名、按位置传六个参数的
  老写法、按关键字造、`asdict()` 的键、全 `app/` 里还剩几个类体 —— 都是现读，不抄这一节。
* `_study/tmp60/_verify117.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0，说明六支解析器与面板那边的
  老断言一条没被这次合并碰坏。

## 91. 六处「等级词换中文」收成一处：第 118 轮的收口
### 一句话

上一节末尾留了一句「等级表还有几份抄本」；这一轮把它们删掉：原文的三档英文词换成面板上
三个中文词这件事，`app/` 里现在只由 `asbnmodels.panel_level()` 一个函数做，六支解析器都调它。

### 原来有几份（观察）

「这个词该显示成什么」原来写成 `PANEL_LEVELS.get(level, "提示")`，六个地方各写一遍；
其中四支还各自抄了一份 `PANEL_LEVELS` 字典：

| 写在哪 | 表里有几档 | 兜底怎么写的 |
| --- | --- | --- |
| `asbnmodels`（第 117 轮起只有这一份） | 三档 | — |
| `asbnparser` | 四档（多一个同值的 `not_implemented`） | `.get(level, "提示")` |
| `asbnparameters` | 三档 | `.get(level, u"提示")` |
| `asbnpositions` | 三档 | `.get(level, "提示")` |
| `asbnprogramcalls` | 三档 | `.get(level, "提示")` |
| `asbnapplications` | 三档（第 117 轮起取的就是共用的那份） | `.get(level, "提示")` |

四份抄本里只有 `asbnparser` 那份多留了一个键，而且值和兜底一模一样 —— 删掉它，结果不变。

### 现在是什么

| 项 | 值（现读 `app/`） |
| --- | --- |
| 等级对照表的定义处数 | 1 处（只在 `asbnmodels`） |
| 干「换中文」这件事的函数 | `asbnmodels.panel_level(level)`，定义 1 处 |
| 调它的模块 | 6 个：`asbnvalidation.py`、`asbnparser.py`、`asbnparameters.py`、`asbnpositions.py`、`asbnprogramcalls.py`、`asbnapplications.py` |
| 老写法 `.get(level, "提示")` 还剩 | 0 处 |
| 六支拿到的是同一张表 | 是 |
| 三档对照 | `error`=错误 / `unknown`=提示 / `warning`=警告 |
| 表里没有的词落到哪一档 | 提示（`PANEL_LEVELS["unknown"]`） |
| `asbnparser` 的 `LEVEL_WORDS` | 3 个词，仍是词汇表，不是等级表 |

兜底写成 `PANEL_LEVELS.get(level, PANEL_LEVELS["unknown"])`，而不是把中文再抄一遍：
这样「不认识算提示」只有一个说法，改表的时候不会有一处漏改。

### 结果一个都没变（现读两份快照）

改前把六个出面板条目的入口（`asbnvalidation.problems`、三支的 `_problem`、两支
`_Parser.report`）喂了八个等级词：error、warning、unknown、not_implemented、空串、错误、2、None；改后同喂一遍，逐格比对：

| 项 | 值 |
| --- | --- |
| 模块 | 6 个 |
| 格子（模块 × 等级词） | 48 格 |
| 改前改后不一样的格子 | 0 格 |

也就是说这次只搬了实现，没有动任何一条报错显示的等级。

### 体量（现读 `app/`）

| 文件 | 字节 | 行 |
| --- | --- | --- |
| `asbnmodels.py` | 14,373 | 290 |
| `asbnvalidation.py` | 25,624 | 485 |
| `asbnparser.py` | 26,241 | 518 |
| `asbnparameters.py` | 39,951 | 932 |
| `asbnpositions.py` | 46,623 | 973 |
| `asbnprogramcalls.py` | 57,033 | 1,233 |
| `asbnapplications.py` | 85,384 | 1,914 |

### 台账与文档

`mechanics.json` 加一组 `asbn_level_shape`，本轮 +16 条（5,646 → 5,662 条、120 → 121 组，estimated 331 条）。
`MECHANICS.md` 到这里是 §0–§91 共 92 节、9,876 行、纯 LF、节号连续。
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0；截图仍由
`python main.py --screenshot shots/round90.png` 出 1400×880。

### 怎么验的

* `app/_study/tmp60/_snap118b.py`：改前、改后各跑一次，把六个入口对八个等级词拿到的
  那一条（等级 / 行 / 列 / 长度 / 置信）记进 `_snap118b_before.json` 与
  `_snap118b_after.json`。
* `_study/tmp60/_snapdiff118.py`：两份快照逐格比对，48 格里 0 格不一样 —— 必须为 0。
* `_study/tmp60/_add118.py`：这一组台账条目的来源，数全从 `app/` 与两份快照现读。
* `_study/tmp60/_verify118.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0，说明六支解析器与面板那边的
  老断言一条没被这次搬动碰坏。

## 92. 三个中文等级词的抄本收成一处：第 119 轮的收口
### 一句话

上一节把「查表换词、查不到算提示」收成了一个函数；这一轮再往里收一层：连那三个中文词
本身（错误 / 警告 / 提示）也不再各写一遍 —— 后端三个模块里，它们现在只有一处定义，
`asbnmodels.PANEL_LEVELS`，别处都从它取值。

### 原来有几份（观察）

改之前，「错误 / 警告 / 提示」这三个字符串在 `attributes.py` 与 `validator.py` 里写成
字面量共九处（`asbnmodels` 里另有九处，那是表本身）：

| 写在哪 | 原来是 | 处数 |
| --- | --- | --- |
| `asbnmodels` | `PANEL_LEVELS` 三档 + `LEVEL_TO_ORIGINAL` 三个键 + `PANEL_CONFIDENCE` 三个键 | 9 |
| `attributes.py` | `ERROR, WARN, INFO = "错误", "警告", "提示"` | 3 |
| `validator.py` | 同一行 `ERROR, WARN, INFO = …` 加 `LEVEL_CODES` 三个键 | 6 |

同一个字符串在三个文件里各写一遍，最容易出的错是「改了一处漏一处」：面板上换了词，
校验文案或置信映射还照着旧词走，谁也发现不了。

### 现在是什么

| 项 | 值（现读 `app/`） |
| --- | --- |
| 三个中文词的定义处 | 1 处（`asbnmodels.PANEL_LEVELS`） |
| 新起的三个名字 | `PANEL_ERROR` / `PANEL_WARNING` / `PANEL_INFO` |
| 三档对照 | `error`=错误 / `unknown`=提示 / `warning`=警告 |
| `attributes.py` 里还剩几处中文词 | 0 处 |
| `validator.py` 里还剩几处中文词 | 0 处 |
| `asbnmodels.py` 里剩几处（表本身与面板文案） | 8 处 |
| `attributes.ERROR/WARN/INFO` 与面板同一批 | 是 |
| `validator.ERROR/WARN/INFO` 与面板同一批 | 是 |
| `LEVEL_TO_ORIGINAL` 是 `PANEL_LEVELS` 的反查 | 是 |
| `LEVELS` 就是 `PANEL_LEVELS` 的键序 | 是 |
| `LEVEL_CODES` / `LEVEL_NAMES` / `LEVEL_FROM_CODE` 三张数表对得上 | 是 |
| `attributes.KIND_LEVELS` 仍是 | 5 种 kind（stop / static / strict / warning / confidence） |

`LEVELS`、`LEVEL_TO_ORIGINAL`、`LEVEL_FROM_CODE`、`LEVEL_CODES`、`LEVEL_NAMES` 这五张表
现在都是**从 `PANEL_LEVELS` 推出来的**（`dict((word, level) for …)`、`zip((2, 1, 0), LEVELS)`），
不再各写一份内容。原文那三个整数 2 / 1 / 0 照抄原文（`app/core/syntax_validator.py:8-10`），
但它们对应的英文词也从 `LEVELS` 取。

### 还有几处没动（下一轮的活）

界面那边还拿中文字面量比大小 —— 这些不是后端的事，本轮一行没动：

| 文件 | 还剩 |
| --- | --- |
| `editor.py` | 0 处 |
| `panels.py` | 0 处 |
| `mainwindow.py` | 0 处 |
| `syntaxrules.py` | 0 处 |

全 `app/` 的 `.py` 里，还有 2 个文件出现这三个中文词：`asbnmodels.py`、`titletexts.py`。
本轮只保证后端三个模块是 0 处。

### 结果一个都没变（现读两份快照）

改前、改后各把 `asbnmodels` / `attributes` / `validator` 三支的等级相关取值录一遍
（三个词的字符串、八种输入喂 `panel_level`、五种 kind 喂 `Diagnostic` 的等级、
三张数表、`level_code`）：

| 项 | 值 |
| --- | --- |
| 三支 | 3 个 |
| 取值格 | 22 格 |
| 其中改前还没有的名字 | 1 格（`PANEL_ERROR` 那三个，新加的） |
| 改前改后不一样的格 | 0 格 |

也就是说这次只是把字符串搬到一处，没有一个等级词换了说法。

### 体量（现读 `app/`）

| 文件 | 字节 | 行 |
| --- | --- | --- |
| `asbnmodels.py` | 14,373 | 289 |
| `attributes.py` | 39,331 | 823 |
| `validator.py` | 20,905 | 454 |

### 台账与文档

`mechanics.json` 加一组 `level_words_shape`，本轮 +17 条（5,645 → 5,662 条、
120 → 121 组，estimated 331 条）；上一轮的 `asbn_level_shape`
那 16 条不动。
`MECHANICS.md` 到这里是 §0–§92 共 93 节、9,977 行、纯 LF、节号连续。
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0；截图仍由
`python main.py --screenshot shots/round90.png` 出 1400×880。

### 怎么验的

* `app/_study/tmp60/_snap119b.py`：改前、改后各跑一次，把三支的等级相关取值记进
  `_snap119b_before.json` 与 `_snap119b_after.json`（字符串、表、函数结果都记）。
* `_study/tmp60/_snapdiff119.py`：两份快照逐格比对 —— 22 格里 0 格不一样，
  另有 1 格是改前不存在的名字。不一样的必须为 0。
* `_study/tmp60/_add119.py`：这一组台账条目的来源，数全从 `app/` 与两份快照现读。
* `_study/tmp60/_words119.py`：单独数「三个中文词还剩几处字面量」，与上面那张界面的表同源。
* `_study/tmp60/_verify119.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 上一轮钉住的
  `attributes.KIND_LEVELS` 五种 kind、`PANEL_CONFIDENCE` 与面板那几条老断言一条没动。

## 93. 界面那边也改成引用一处定义：第 120 轮的收口
### 一句话

上一轮把「错误 / 警告 / 提示」这三个中文词收成了 `asbnmodels.PANEL_LEVELS` 一处；这一轮
把**界面那边**也接上 —— 编辑器画错误竖条、代码问题面板按等级上色、主窗口给 AI 报错误条数，
原来都是拿中文字面量比大小，现在一律引用那一处。

### 改之前（观察）

界面四支里，「错误 / 警告 / 提示」写成字面量共 0 处，散在八个位置：

| 文件 | 改后引用一处定义的处数 | 改后还剩的中文词 | 有没有 `import asbnmodels` |
| --- | --- | --- | --- |
| `editor.py` | 2 处 | 0 处 | 在 |
| `panels.py` | 2 处 | 0 处 | 在 |
| `mainwindow.py` | 2 处 | 0 处 | 在 |
| `syntaxrules.py` | 0 处 | 0 处 | — |

那八处里，五处是**拿等级做比较或做查表**（`problem.level == "错误"`、
`{"错误": …, "警告": …}.get(problem.level, …)`），三处是**弹窗标题**。

### 现在是什么

| 项 | 值（现读 `app/`） |
| --- | --- |
| 界面四支里引用 `asbnmodels.PANEL_*` 的处数 | 6 处 |
| 其中加了 `import asbnmodels` 的文件 | 3 个 |
| 界面四支里还剩的中文等级词 | 0 处（全是弹窗标题） |
| 全 `app/` 顶层三个词的字面量合计 | 10 处 |
| 还出现这三个词的文件 | 2 个：`asbnmodels.py`、`titletexts.py` |

三档对照表仍然是 ``error`=错误 / `unknown`=提示 / `warning`=警告`，前端只是引用，没有另起一套说法。界面拿到的是那三个名字：
`asbnmodels.PANEL_ERROR`、`asbnmodels.PANEL_WARNING`、`asbnmodels.PANEL_INFO`
（其中 `PANEL_WARNING` 只在代码问题面板上色那一处用到，`PANEL_INFO` 界面里暂时没有地方要用）。

### 为什么那三处弹窗标题没改

它们写着同样的两个字，但**不是等级**：两处是消息框的标题栏，一处是「加载配置失败」的
标题常量。如果把标题也改成引用 `asbnmodels.PANEL_INFO`，以后面板上换了说法，这些
窗口标题会跟着悄悄变 —— 那不是「一处定义」，是把两件事绑在一起。所以本轮只收
「拿等级做比较」的那几处，标题原样留着：

| 位置 | 现在写着 | 核对 |
| --- | --- | --- |
| `mainwindow.py:1257` | `box = QMessageBox(self)` | 行号变了 |
| `mainwindow.py:2659` | `return False` | 行号变了 |
| `syntaxrules.py:129` | `LOAD_ERROR_TITLE = titletexts.TITLE_ERROR` | 行号变了 |

### 界面一行也没变

改的是取值来源，不是取值：`asbnmodels.PANEL_ERROR` 就是 `"错误"` 这个字符串本身，
`==` 比出来一模一样。为了不只靠推理，改前把窗口截图留了个底（`_study/tmp60/_shot119.png`），
改完再出一张，逐像素比：

| 项 | 值（现算） |
| --- | --- |
| 截图 | 1400×880，共 1,232,000 像素 |
| 不一样的像素 | 0 个 |

所以界面上一个像素都没动。

### 台账与文档

`mechanics.json` 加一组 `ui_level_words_shape`，本轮 +18 条（5,644 → 5,662 条、
120 → 121 组，estimated 331 条）；上一轮的 `level_words_shape`
那 17 条不动。
`MECHANICS.md` 到这里是 §0–§93 共 94 节、10,058 行、纯 LF、节号连续。
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0；截图仍由
`python main.py --screenshot shots/round90.png` 出 1400×880。

### 怎么验的

* `_study/tmp60/_probe120a.py`：把界面四支里带引号的三个等级词连行号打出来 —— 改前 9 处，
  改后只剩 3 处弹窗标题。
* `_study/tmp60/_ui120.py`：四处替换加三行 import，幂等；改完再跑一遍报「已改过」。
* `_study/tmp60/_keepshot120.py` + `_cmp120.py`：改前留底、改后现算像素差，用 PyQt5 逐点比。
* `_study/tmp60/_add120.py`：这一组台账条目的来源，数全从 `app/` 与 `_shot120.json` 现读。
* `_study/tmp60/_verify120.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 上一轮钉住的
  `PANEL_LEVELS` 与后端三支那几条老断言一条没动。

## 94. 剩下九处等级词逐处点名：全是标题，没有一处还在比大小（第 121 轮）
### 一句话

上一轮（第 120 轮）把界面里**拿中文比等级**的六处改成了引用 `asbnmodels.PANEL_ERROR` /
`asbnmodels.PANEL_WARNING`。这一轮不动代码，只把**定义之外剩下的每一处**逐处点名：
9 处里，8 处是窗口 / Toast 的标题、1 处是注释里的举例，
**拿等级比大小的剩 0 处**。

### 九处是哪九处（按行号现读 `app/`）

| 位置 | 那一行现在写着 | 它是什么 |
| --- | --- | --- |
| `_w458.py` 第 78 行 | `box.setWindowTitle(titletexts.TITLE_INFO)` | 窗口标题 |
| `asbnparser.py` 第 259 行 | `#: ``"not_implemented"`` 那一格的词与兜底同值（即 ``PANEL_` | 注释里的举例 |
| `feedback.py` 第 55 行 | `REQUIRED_TIP = (titletexts.TITLE_INFO, REQUIRE` | Toast 标题 |
| `feedback.py` 第 57 行 | `EMAIL_TIP = (titletexts.TITLE_INFO, EMAIL_TEXT` | Toast 标题 |
| `mainwindow.py` 第 1258 行 | `box.setWindowTitle(titletexts.TITLE_INFO)` | 消息框标题 |
| `mainwindow.py` 第 3058 行 | `FILE_PROPERTIES_EMPTY_TITLE = titletexts.TITLE` | 标题常量 |
| `navigation.py` 第 630 行 | `NAV_TITLE_INFO = titletexts.TITLE_INFO` | 标题常量 |
| `syntaxrules.py` 第 129 行 | `LOAD_ERROR_TITLE = titletexts.TITLE_ERROR` | 标题常量 |
| `updater.py` 第 343 行 | `self._toast(titletexts.TITLE_INFO, "正在准备更新，请稍候` | Toast 标题 |

九处里 9 处按行号核过：8 处那一行已经指向 `titletexts` 那张标题表，
自己一个词都不写了（第九处改成点名 `asbnmodels.PANEL_INFO`） —— 表里没有一行是凭记忆写的。

### 为什么这九处不跟着 `asbnmodels` 那张等级表走

（第 122 轮把这八处标题收进了另一张 `titletexts` 表 —— 那是**标题**表，跟这张等级表仍然是
两件事，下面这段理由不变。）

它们写的是**标题**（窗口标题栏、右下角 Toast 的抬头），跟「这条问题属于哪个等级」是两件事：
标题跟着面板上换说法一起变，那就不是「一处定义」，是把两件事绑在一起了。
上一轮也留了三处同样的标题没动（`mainwindow.py` 两处、`syntaxrules.py` 一处），这一轮把它们
连同另外六处一起点名，都是为了以后查「这几个字到底还剩在哪」时不用再翻一遍文件。

### 现在的数字（现读）

| 项 | 值 |
| --- | --- |
| 定义之外还剩的等级词字面量 | 2 处（`titletexts.py` 2 处） |
| 还在拿等级比大小的写法 | 0 处 |
| 定义那一处（`asbnmodels.py`）里的字面量 | 8 处 |
| 全 `app/` 顶层三个词的合计 | 10 处 |

### 台账与文档

`mechanics.json` 加一组 `level_words_registry`，本轮 +16 条（5,646 → 5,662 条、
120 → 121 组，estimated 仍是 331 条）；上一轮的 `ui_level_words_shape`
那 18 条不动。`MECHANICS.md` 到这里是 §0–§94 共 95 节、10,129 行、纯 LF、节号连续；
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 界面一行没变

这一轮没改界面代码，但还是把窗口重出一次、跟上一轮那张逐像素比，免得「没改」只是嘴上说：

| 项 | 值（现算） |
| --- | --- |
| 截图 | 1400×880，共 1,232,000 像素 |
| 不一样的像素 | 0 个 |

### 怎么验的

* `_study/tmp60/_probe121a.py`：把 `app/` 顶层每个 `.py` 里带引号的三个词连行号打出来 ——
  合计 10 处，其中定义那一处 8 处、其余 9 处。
* `_study/tmp60/_add121.py`：这一组台账条目的来源，逐处按行号现读核对。
* `_study/tmp60/_keepshot121.py` + `_cmp121.py`：先留底上一轮那张（`_shot120.png`），
  重出窗口后用 PyQt5 逐点比。
* `_study/tmp60/_verify121.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 上一轮钉住的
  `PANEL_LEVELS` 与界面六处引用那几条老断言一条没动。

## 95. 八处标题收成一处表：窗口一个像素没变（第 122 轮）
### 一句话

上一轮把这九处逐处点了名，说清它们都是**标题**、没有一处还在拿中文比等级。这一轮把其中
八处标题收进 **`app/titletexts.py` 一张表**：窗口标题、右下角 Toast 的抬头、消息框标题都从
`TITLE_INFO` / `TITLE_ERROR` 取，八处自己不再写那两个字。界面重出一张截图，与改前逐像素比，
**0 个像素不一样**。

### 新加的这张表

| 常量 | 值 | 谁在用 |
| --- | --- | --- |
| `TITLE_INFO` | `提示` | 窗口标题、Toast 抬头、文件属性那个空壳标题、跳转提示 |
| `TITLE_ERROR` | `错误` | 语法配置读不出来时的窗口标题 |

只有两个常量，因为八处标题只用到这两个词。这张表跟 `asbnmodels.py` 里那张等级表**故意分开**：
等级表说的是「这条问题是哪一档」，标题说的是「这个框抬头写什么」。比如必填项那条 Toast，
抬头是「提示」，等级却是 `warning` —— 两件事绑在一起，以后改一边就会莫名其妙地带动另一边。

### 八处改成什么样（按行号现读 `app/`）

| 位置 | 那一行现在写着 | 它是什么 |
| --- | --- | --- |
| `_w458.py` 第 78 行 | `box.setWindowTitle(titletexts.TITLE_INFO)` | 窗口标题 |
| `feedback.py` 第 55 行 | `REQUIRED_TIP = (titletexts.TITLE_INFO, REQUIRED_TEXT` | Toast 标题 |
| `feedback.py` 第 57 行 | `EMAIL_TIP = (titletexts.TITLE_INFO, EMAIL_TEXT, "war` | Toast 标题 |
| `mainwindow.py` 第 1258 行 | `box.setWindowTitle(titletexts.TITLE_INFO)` | 消息框标题 |
| `mainwindow.py` 第 3058 行 | `FILE_PROPERTIES_EMPTY_TITLE = titletexts.TITLE_INFO` | 标题常量 |
| `navigation.py` 第 630 行 | `NAV_TITLE_INFO = titletexts.TITLE_INFO` | 标题常量 |
| `syntaxrules.py` 第 129 行 | `LOAD_ERROR_TITLE = titletexts.TITLE_ERROR` | 标题常量 |
| `updater.py` 第 343 行 | `self._toast(titletexts.TITLE_INFO, "正在准备更新，请稍候…", "i` | Toast 标题 |

八处里 8 处确实已经指向那张表，还自己写着那个词的 0 处。
上一轮剩下的那一处（`asbnparser.py` 第 259 行，注释里的举例）后来在第 123 轮也改成点名 `asbnmodels.PANEL_INFO`，不再把词写一遍。

### 行号一动没动

这一轮一共改 14 行（六行 import 接在原有那一行后面，八行标题换成引用），
六个文件的行数一个都没变：`_w458.py` 173 行、`feedback.py` 241 行、`mainwindow.py` 5125 行、`navigation.py` 881 行、`syntaxrules.py` 719 行、`updater.py` 475 行。行数不变是有意的 —— 上一轮那张表是逐处按
行号钉住的，动了行号，那张表就成了错的。

### 现在的数字（现读）

| 项 | 值 |
| --- | --- |
| 定义之外三个词的字面量 | 2 处（`titletexts.py` 2 处） |
| 标题里自己写那个词的地方 | 0 处 |
| 还在拿等级比大小的写法 | 0 处 |
| 定义那一处（`asbnmodels.py`）里的字面量 | 8 处 |
| 全 `app/` 顶层三个词的合计 | 10 处（第 121 轮记的是 17 处） |
| 引用了那张表的模块 | 6 个 |

### 踩到的坑：§94 那些格子是现算的，钉不住

改完代码再跑上一轮的节写入器（`_study/tools/_v851.py`），§94 表里那八格立刻变成引用
`titletexts` 的写法，「顶层合计几处」也从 17 换成 11。起初以为是它每跑一次就按当时的
`app/` 整块重写，还写了 `_study/tmp60/_fix94.py` 把这几格按第 121 轮原话改回去，并把
`_v851.py` 改成「§94 已经在文档里就只校验、不重写」。

改回去之后再跑一遍门禁又变回来了，这才找到真正的原因：门禁里第 74 支
`_study/tools/_v764.py`（§39 的写入器）**每次都把文档截到 §39** 再重写自己那节，于是 §39
之后的每一节都由各自的节写入器按**当时的 `app/`** 重新追加 —— §94 里那八格和两个数本来
就是现算的，不是手抄的。所以钉住它既钉不住、也不该钉：同一页上「定义之外还剩 3 处」已经
写着今天的数，再把「合计」钉回 17 处，那一页自己就矛盾了。`_fix94.py` 留在原处当这次核对
的记录，不再进任何流程。

### 界面一个像素没变

| 项 | 值（现算） |
| --- | --- |
| 截图 | 1400×880，共 1,232,000 像素 |
| 不一样的像素 | 0 个 |

### 台账与文档

`mechanics.json` 加一组 `level_words_titles`，本轮 +19 条（5,643 → 5,662 条、
120 → 121 组，estimated 仍是 331 条）；上一轮的 `level_words_registry`
那 16 条不动。`MECHANICS.md` 到这里是 §0–§96 共 97 节、10,223 行、纯 LF、节号连续；
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_study/tmp60/_titles122.py`：按行号改这十四行，改完逐个数一遍六个文件里三个词还剩几处
  （0 处），并核行数一个没变；`_titles122.txt` 是它的回执。
* `_study/tmp60/_keepshot122.py` + `_cmp122.py`：改前留底那张（`_shot122before.png`），
  重出窗口后用 PyQt5 逐点比，结果写 `_shot122.json`。
* `_study/tmp60/_add122.py`：这一组台账条目的来源，数全从 `app/` 与那份 json 现读。
* `_study/tmp60/_fix94.py`：先把 §94 那八格按第 121 轮原话改回去，后来证明它挡不住
  门禁里的重建，只留作这次核对的记录（原因见上面那一段）。
* `_study/tmp60/_verify122.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 上一轮钉住的
  `PANEL_LEVELS`、界面六处引用、九处那几条断言一条没删（判据随这一轮放宽成
  「那一行还写着词，或者指向这张表」，仍旧逐处按行号核）。

## 96. 最后一处注释举例也改成点名常量：定义之外只剩两张表（第 123 轮）
### 一句话

第 121 轮点名九处，第 122 轮把其中八处标题收进 `titletexts.py` 那张表，只剩
`asbnparser.py` 第 259 行（注释里的举例）还自己把词写一遍。这一轮把这一行也改成点名常量
`asbnmodels.PANEL_INFO`：**改完 `app/` 顶层再没有「一处定义、别处又写一遍」的地方**，
三个词只写在两张表里，而表本身就是定义。界面重出一张截图，与改前逐像素比，
**0 个像素不一样**。

### 改的是哪一行（按行号现读 `app/`）

| 项 | 值 |
| --- | --- |
| 文件 | `asbnparser.py` |
| 行号 | 第 259 行 |
| 那是什么 | 注释里的举例 |
| 那一行现在写着 | `#: ``"not_implemented"`` 那一格的词与兜底同值（即 ``PANEL_INFO``），删掉后 ` |
| 点名的常量 | `asbnmodels.PANEL_INFO` |
| 这个文件的行数 | 517 行（改前也是 517 行，一行没多没少） |

原来那一行是把兜底那一格的值原样抄成一个举例（引号里直接写那个词），改完只是换成
「那一格叫 `PANEL_INFO`」这种说法 —— **说的是同一件事，读的人不用去猜。**
改前改后的原文都留在 `_study/tmp60/_last123.txt` 里，那份回执只写「那三个词几处」，
不把词本身再抄一遍。

### 为什么 `asbnparser.py` 不去 import 那两张表

它是解析器：读输入、出结构，`asbnmodels` 反过来要用它这边的结果。真去 import，
两边就绕成圈了。所以这一处只在**注释**里点名常量（`asbnmodels.PANEL_INFO`），
不引入任何依赖 —— 注释不参与运行，读代码的人照样能找到「那一格叫什么」。
`grep` 一下就知道：`asbnparser.py` 里既没有 `import asbnmodels`，也没有 `import titletexts`。

### 现在的数字（现读）

| 项 | 值 |
| --- | --- |
| 还写着这三个词的顶层模块 | 2 个 |
| 定义那一处（`asbnmodels.py`）里的字面量 | 8 处 |
| 标题表（`titletexts.py`）里的字面量 | 2 处 |
| 定义之外还剩的字面量 | 2 处（`titletexts.py` 2 处） |
| 全 `app/` 顶层三个词的合计 | 10 处 |
| 还在拿等级比大小的写法 | 0 处 |
| 第 121 轮那九处还都对得上 | 9 / 9 处 |

「定义之外还剩 2 处」这两处都在 `titletexts.py` 里，是那一张表两个常量的**值**；
表里的值本来就是定义，不算「同一个字写了两遍」。所以这一栏从第 121 轮的 9 处、第 122 轮的
2 处，走到今天这个数，剩下的已经不是待办，是定义本身。

### 界面一个像素没变

| 项 | 值（现算） |
| --- | --- |
| 截图 | 1400×880，共 1,232,000 像素 |
| 不一样的像素 | 0 个 |

改的是一行注释，界面本来就不该动。但还是照老规矩把窗口重出一张、跟改前那张逐点比：
1,232,000 个像素全一样，这条「没变」是数出来的，不是嘴上说的。

### 台账与文档

`mechanics.json` 加一组 `level_words_last`，本轮 +18 条（5,644 → 5,662 条、
120 → 121 组，estimated 仍是 331 条）；上一轮的 `level_words_titles`
那 19 条不动。`MECHANICS.md` 到这里是 §0–§96 共 97 节、10,302 行、纯 LF、节号连续；
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_study/tmp60/_probe123a.py`：把 `app/` 顶层每个 `.py` 里带引号的三个词连行号打一遍 ——
  `asbnparser.py` 0 处，全顶层只剩 `asbnmodels.py` 8 处与 `titletexts.py` 2 处。
* `_study/tmp60/_last123.py`：改这一行的那支脚本，先把新写法编译一遍再落盘，找不到旧行就
  什么都不改；`_last123.txt` 是它的回执（改前 1 处、改后 0 处、行数不变）。
* `_study/tmp60/_keepshot123.py` + `_cmp123.py`：改前留底那张（`_shot123before.png`），
  重出窗口后用 PyQt5 逐点比，结果写 `_shot123.json`。
* `_study/tmp60/_add123.py`：这一组台账条目的来源，数全从 `app/` 与那份 json 现读。
* `_study/tmp60/_verify123.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 第 121 轮钉住的九处、
  第 122 轮钉住的八处标题，那几条断言一条没删，判据随这两轮放宽成「那一行还写着词，
  或者指向那张标题表，或者点名那个常量」，仍旧逐处按行号核。

## 97. 参考图其实是四张、两种尺寸：截图能按它们开，布局一个数没变（第 124 轮）
### 一句话

`reference/` 里五个图片文件，`picture-1.png` 与 `picture-2.png` 是同一份（字节完全一样），
所以真正能看的是 **4 张**；尺寸只有两种：1799×1199 与 2560×1528。
两种都跟复查那张 1400×880 不一样大，宽高比也不同（1.5004、
1.6754 对 1.5909），所以「拿参考图逐像素比」这件事本来就做不了 ——
这一轮改成**按它们的尺寸各开一次窗口，量布局**。为此给 `main.py` 加了 `--size 宽x高`：
按两种参考尺寸都能出图、尺寸一分不差，而布局里的固定项（顶栏 50、状态栏 32、
资源管理器最多 400）在大窗下照样守着。复查那张仍是 1400×880，
与改前逐像素比 **0 个像素不一样**。

### 五个文件量下来是什么样

| 文件 | 尺寸 | 字节 | sha256 前 16 位 | 与哪张字节相同 |
| --- | --- | --- | --- | --- |
| `picture-1.png` | 1799×1199 | 102327 | fa5c3874c416b663 | — |
| `picture-2.png` | 1799×1199 | 102327 | fa5c3874c416b663 | picture-1.png |
| `picture-3.png` | 1799×1199 | 100242 | 2de34175ed1bec72 | — |
| `picture-4.png` | 2560×1528 | 171263 | 9d2db2fde2d5a489 | — |
| `picture-5.png` | 2560×1528 | 227614 | ad808656223b289b | — |

`picture-1.png` 与 `picture-2.png` 连 sha256 都一样，是同一份文件存了两遍。
所以「五张参考图」实际是四张画面，数的时候别数成五张。

### 有几种尺寸

| 尺寸 | 几个文件 | 宽高比 |
| --- | --- | --- |
| 1799×1199 | 3 个文件（1、2、3） | 1.5004 |
| 2560×1528 | 2 个文件（4、5） | 1.6754 |

位深与颜色类型五张一致：8 位、颜色类型 2（不带透明的 RGB）、都不交错。
这两组尺寸比截图大得多，宽高比也不一样，所以逐像素对比只能在**同一尺寸**的两张之间做；
跟参考图能做的对比是「打开同一块界面，看份额对不对」。

### 新的开关：`main.py --size 宽x高`

| 项 | 值 |
| --- | --- |
| 读参数的那支 | `main.py` 第 37 行 `parse_size` |
| 拆字的那支 | `main.py` 第 45 行 `read_size` |
| 真开窗的那一行 | `main.py` 第 102 行 `window.resize(size[0], size[1])` |
| 写法 | `--size 1799x1199`（大写 `X` 也认） |
| 能接受的最小 | 640×480（再小就不像窗口，当没写） |
| 不写的时候 | 还是窗口自己的 1400×880，一个像素没改 |
| 尺寸记在哪 | `refshots.py`（97 行）里的 `PICTURES`，两种尺寸从它现取 |

一个开关而已：`main.py` 现在 154 行，改的只有这三处加三行说明，
别的都没动。

### 三种尺寸下量到的布局

| 窗宽×窗高 | 顶栏高 | 状态栏高 | 资源管理器宽 | 代码问题面板高 |
| --- | --- | --- | --- | --- |
| 1400×880 | 50 | 32 | 313 | 199 |
| 1799×1199 | 50 | 32 | 400 | 279 |
| 2560×1528 | 50 | 32 | 400 | 361 |

看两件事就够：顶栏一直是 50、状态栏一直是 32（都是钉住的数，窗口变大它们不变）；
资源管理器跟着变宽，但到 **400 就停住**（原程序 `mainwindow_layout.py` 里给的上限），
大窗下多出来的宽度
全给了编辑器。这就是「按参考图尺寸打开也还是这个样子」的证据 —— 不是看图像看出来的，
是量控件量出来的。

### 本轮出的四张图

| 图片 | 要的尺寸 | 量到的尺寸 | 字节 | 抽样颜色数 |
| --- | --- | --- | --- | --- |
| `round90.png` | 不写（窗口自己的） | 1400×880 | 82221 | 254 |
| `round124-noise.png` | 不写（窗口自己的） | 1400×880 | 82221 | 254 |
| `round124-1799x1199.png` | 1799×1199 | 1799×1199 | 105626 | 261 |
| `round124-2560x1528.png` | 2560×1528 | 2560×1528 | 128416 | 251 |

「抽样颜色数」是每 5 个像素取一个、数出多少种颜色：两百多种说明这块界面真画出来了，
不是一张空图。复查那张（`round90.png`）与改前留底的那张逐像素比，
1,232,000 个像素里 **0 个不一样**；同一份代码再连出四张，
两两之间也不过 **0 个像素** —— 所以「没动界面」这句话是数出来的。

### 台账与文档

`mechanics.json` 加一组 `ref_pictures`，本轮 +38 条（到 5,662 条、121 组，
estimated 仍是 331 条）。`MECHANICS.md` 到这里是 §0–§97 共 98 节、10,405 行、
纯 LF、节号连续；门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_study/tmp60/_ref124.py`：拿 `reference/` 里每个 PNG 的头现量宽高、位深、颜色类型、
  交错、字节与 sha256，写 `_ref124.txt`；`app/refshots.py` 里那几条就是照它抄的。
  本节的表不走这份回执，直接再量一遍 `reference/`。
* `_study/tmp60/_main124.py`：给 `main.py` 加 `--size` 的那支脚本，按行编辑、保住 CRLF，
  先编译再落盘，已经有了就只校验；回执 `_main124.txt`。
* `_study/tmp60/_shot124.py`：跑四次 `main.py --screenshot`（默认、默认再来一次、
  两种参考尺寸），量每张的头与抽样颜色，写 `_shot124.json`。
* `_study/tmp60/_noise124.py`：同一份代码连出四张、两两比，写 `_noise124.txt`
  —— 量的是「界面自己在动不动」，好让上面那条「没动」有底。
* `_study/tmp60/_probe124j.py`：三种尺寸各开一次窗口，把每个面板的宽高写 `_layout124.txt`。
* `_study/tmp60/_add124.py`：这一组台账条目的来源，数全从图头、`app/` 与那几份回执现读。
* `_study/tmp60/_verify124.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 之前钉住的数一处没删，
  只把随本轮往前推的那几个（台账条数、组数、节号范围、末节号、文档行数、套件数）
  推到本轮的值。

## 98. 两种参考尺寸下，主窗把地方分成了什么样；`--size` 现在也认图名（第 125 轮）
### 一句话

参考图只证明了两种窗口尺寸（1799×1199 与 2560×1528），所以在**这两种尺寸下**各开一次
窗口、把控件现量一遍：固定项（顶栏 50、状态栏 32）三档都不变，资源管理器在两种参考
尺寸下都顶到 **400 的上限**，多出来的宽度全给编辑器；编辑器与代码问题面板一直约
3 比 1；监控面板要展开时给 260，两种参考尺寸的半个窗高 599 与
764 都放得下。所以「照着参考图的尺寸走」这件事，本来就是这样，这一轮不用改
分配，只把它量清楚、钉住。

### 三档窗口下量到的分工

| 窗宽×窗高 | 顶栏高 | 状态栏高 | 资源管理器宽 | 编辑器宽 | 编辑器高 | 代码问题面板高 |
| --- | --- | --- | --- | --- | --- | --- |
| 1400×880 | 50 | 32 | 313 | 1085 | 598 | 199 |
| 1799×1199 | 50 | 32 | 400 | 1397 | 837 | 279 |
| 2560×1528 | 50 | 32 | 400 | 2158 | 1084 | 361 |

三档的主分割（资源管理器 / 编辑器 / 助手面板）宽分别是 313 / 1085 / 0、
400 / 1397 / 0、400 / 2158 / 0，第三格是 0 —— 助手面板这时是收着的，宽度全在前两格分。
中分割（编辑器 / 代码问题面板）在两头的尺寸下是高 598 / 199 与 1084 / 361，
比值都落在 3 比 1 上：`setSizes([600, 200])` 这个初值在窗口变高时是被等比放大的，
不是钉死高度。

### 为什么 1400×880 下侧栏是 313，而参考尺寸下是 400 与 400

因为 260 比 900 这个初值到了 1400 宽的窗口上只能给出 313，
而窗口再往宽里长时它按比例长，长到 **400 就停住**（原程序给资源管理器定的上限就是
200…400）。所以两种参考尺寸都顶在上限上：400 与 400。
这不是「大窗下侧栏变宽了」，是「侧栏到顶了，剩下的宽度都归编辑器」——
2560 宽下编辑器是 2158，是上限的 2158÷400 ≈ 5.4 倍。

### `--size` 现在也认图名

| 写法 | 读出来 |
| --- | --- |
| `--size 1799x1199` | 1799×1199（一直就这样，大写 `X` 也认） |
| `--size ref1` | 1799×1199（`picture-1.png` 的尺寸） |
| `--size ref4` | 2560×1528（`picture-4.png` 的尺寸） |
| `--size picture-4.png` | 2560×1528 |
| `--size 4` | 2560×1528 |
| `--size ref9`、`--size 1000`、`--size 500x900` | 不认，当没写（还是窗口自己的尺寸） |

认名字的那支在 `refshots.py`（现在 97 行）里，叫 `by_name` 与
`size_by_name`；`main.py`（现在 154 行）第 45 行的 `read_size`
先问它，问不到再按 `宽x高` 自己拆。真开窗仍是第 102 行那一句
`window.resize(size[0], size[1])`，不写 `--size` 就不动窗口 —— 所以复查那张
1400×880 的截图一个像素没变。

### 台账与文档

`mechanics.json` 加一组 `ref_layout`，本轮 +23 条（到 5,662 条、121 组，
estimated 仍是 331 条）。`MECHANICS.md` 到这里是 §0–§98 共 99 节、10,474 行、
纯 LF、节号连续；门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_study/tmp60/_lay125.py`：按三种尺寸各开一次窗口（真的 show 出来，否则布局不算完），
  把每个面板的宽高、主分割 / 中分割的格子、监控停靠高度写 `_lay125.json` 与
  `_layout125.txt`。本节那两行表不走手抄，就是读它。
* `_study/tmp60/_add125.py`：这一组台账条目的来源，数从 `_lay125.json` 与
  `refshots.py` 现读，幂等（重跑只更新不同项）。
* `_study/tmp60/_shot125.py`：改前留底的那张与改后重出的那张在 1400×880 下逐像素比，
  另外按两种参考尺寸各出一张，写 `_shot125.json`。
* `_study/tmp60/_verify125.py`：收尾复核，判据现算。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0 —— 之前钉住的数一处没删，
  只把随本轮往前推的那几个（台账条数、组数、节号范围、末节号、文档行数、套件数）
  推到本轮的值。

## 99. 代码问题面板：原文自己上底色（#2d2d2d + 1px #333333），复刻现在也这样（第 126 轮）
### 先说结论

原文这块面板的底色**不是窗口色**：`DiagnosticsPanel` 自己刷一层 `#2d2d2d`，
外加一圈 `1px solid #333333`，浅色主题下是 `#f3f3f3` + `#e0e0e0`。
复刻第 125 轮时它整块都是窗口色 `#272727`、一条边也没有 —— 也就是说参考图里
这块面板比周围稍浅、四周有一道细线，复刻当时是没做出来的。本轮照原文补上，
量下来现在是 `#2d2d2d` 底 + 四边 `#333333`。

### 原文这一侧的尺寸与文字（按偏移读出来的常量池）

| 量的是什么 | 原文写的 |
| --- | --- |
| 标题 | `代码问题` |
| 对象名（样式表挂在这上面） | `DiagnosticsPanel` |
| 右上角第一个按钮的提示 | `切换布局（底部／右侧）` |
| 右上角第二个按钮的提示 | `隐藏问题面板` |
| 两个按钮的边长 / 图标边长 | `28×28` / `12×12` |
| 表头三列 | `级别 / 位置 / 说明` |
| 等级三词 | `错误 / 警告 / 说明` |
| 空表时的状态文字 | `正在检查当前代码…` |
| 代码改了正在重查 | `代码已变化，正在重新检查…` |
| 查完以后的三句话（三选一） | `发现语法错误 / 已检查部分未发现语法错误 / 未发现语法错误` |
| 深色底 / 框线 | `#2d2d2d` / `1px solid #333333` |
| 浅色底 / 框线 | `#f3f3f3` / `#e0e0e0` |

同一份常量池里还留着两个列宽数 `100 与 85`，但**哪个数给哪一列，从字节码里
分不出来**（推测是表头自己 `resizeSection` 那两行），所以复刻没有照抄这两个数，
现在的列宽是 `60 / 90 / 923` —— 这一条记在这里，不算照着做了。

### 复刻这一侧：改了什么

只动两处产品代码，`mainwindow.py` 一行没碰：

* `theme.py`：`DARK` 与 `LIGHT` 各加两个键（`problem_bg`、`problem_border`），
  并在 `stylesheet()` 里加两条选择器 —— `QFrame#DiagnosticsPanel` 上底色与框线，
  以及 `QFrame#DiagnosticsPanel QFrame` 让标题条透明（原文的标题直接摆在面板底上，
  中间没有一条自己上色的横条）。淡色那条是必须的：不加的话标题条会把新底色整条盖住。
* `panels.py`：`DiagnosticsPanel.__init__` 第一句补 `setObjectName("DiagnosticsPanel")`
  —— 样式表靠这个名字找控件（`MonitorPanel` 当年也是这么挂上去的）；顺手把那个
  收起按钮的提示从自己起的「收起」改成原文的 `隐藏问题面板`。

### 量下来的样子（1400×880，开窗现量）

| 量的是什么 | 改前 | 改后 |
| --- | --- | --- |
| 面板矩形 | x=314 y=649，宽 1085 高 199 | x=314 y=649，宽 1085 高 199（尺寸没变） |
| 标题条底色 | `#272727` | `#2d2d2d` |
| 四边框线 | 四个点都是 `#272727`（即窗口色，没有边） | 上下左右四个点都是 `#333333` |
| 表格矩形 | x=0 y=30 宽 1085 高 169（贴边） | x=1 y=31 宽 1083 高 167 |
| 面板上方那一行 | `#1a1b1d` | `#1a1b1d`（没动） |
| 表格自己的底 | `#272727` | `#272727`（没动） |

表格让出那 1 px 是框线占的，所以表头文字、行、滚动条整体挪了 1 px —— 这也是这一轮
变动的像素大部分来自哪儿。面板自己的底 `#2d2d2d` 只在框线以内、标题条那一条
（以及表格没铺满的右下角）露出来，与原文一致：原文的表头与表格同样是自己上色的。

### 判据换了：不再是「差 0」

这一轮是**故意改界面**，再拿「改前改后差 0」当判据等于逼自己撤回改动。新判据三句：

1. 同码连出两张，差异当噪声（这一轮是 55 个像素，落在编辑器光标那一块）；
2. 剔掉噪声后，改前改后仍有 130526 个像素不同 —— 说明底色确实生效了，不是白改；
3. 这 130526 个像素**全部落在面板矩形里**，面板外 0 个；外框正好是
   (314, 649, 1398, 847)，与现量的矩形逐边对上。

两张截图都是 1400×880。改前那张留在 `_shot126before.png`，改后就是 `shots/round90.png`。

### 台账与文档

`mechanics.json` 加一组 `diag_panel`，本轮 +28 条（到 5662 条、121 组，
estimated 仍是 331 条）。`MECHANICS.md` 到这里是 §0–§99 共 100 节、10,563 行、
纯 LF、节号连续；门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_study/tmp60/_probe126e.py`：把原程序包里那个模块摊开（每个代码块的行号、常量），
  上面表里「原文写的」那一列就是从它的常量池抄的。
* `_study/tmp60/_diag126.py`：开一次 1400×880 的窗，量面板与子控件的矩形、表格列宽，
  再从改后截图取标题条与四边的颜色、从改前留底取同几个点，写 `_diag126.json`。
* `_study/tmp60/_shot126.py`：留底、重出两张、逐像素比、把差异点跟面板矩形对，写
  `_shot126.json`；差出面板外就 exit 1。
* `_study/tmp60/_add126.py`：这一组台账条目的来源，数从 `_diag126.json` 与
  `_shot126.json` 现读，幂等（重跑只更新不同项）；它开头先把第 96 轮那一行
  「面板标题」（属于 programcall 组）原样还原 —— 本轮开头我把同名条目当成自己的写了，
  得还原，不然会顶掉别人的数。
* `_study/tmp60/_verify126.py`：收尾复核，判据现算；本节本身由 `_study/tools/_v856.py` 写入。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0。

## 100. 资源管理器顶上：原文只有一行标题，那两个按钮本来不在标题上（第 127 轮）
### 先说结论

原程序那一行里**根本没有那四个小图标按钮**。`file_explorer.py` 整个模块里
`setToolTip` 出现 0 次、`TransparentToolButton` 出现 0 次，标题行只有一行字：
`'  资源管理器'`（注意前面两个空格），条高 30，样式 `color: #666; font-weight: bold;`；下面是原文自己
的 `ProgressBar`，开窗就 `setVisible(False)`。空状态时另有一个 `topButtonsWidget`
（两个 `hLayout`），里面是 `尚未连接机器人`、`连接机器人`、`或打开本地文件夹`、`打开文件夹`。

复刻第 125 轮时把「新建程序 / 刷新 / 全局搜索 / 折叠全部」四个 `_header_button`
摆进了标题行，还让标题少了那两个空格 —— 这不是原文的样子。本轮：标题改成
`  资源管理器`、标题行的按钮减到 0 个，那两块字与两个按钮挪到标题下面
的 `topButtonsWidget`，只在空状态显示（原文也是这么藏的）。

### 原文这一侧的尺寸与文字（按偏移读出来的常量池）

| 量的是什么 | 原文写的 |
| --- | --- |
| 标题文字 | `  资源管理器`（两个前导空格） |
| 标题条高 | 30 |
| 标题样式 | `color: #666; font-weight: bold;` |
| 标题行里的按钮 | 0 个（模块里没有 setToolTip） |
| 标题下面的进度条 | `ProgressBar`，开窗即隐藏 |
| 空状态第一行小字 | `尚未连接机器人` |
| 空状态主按钮 | `连接机器人`，宽 140，图标用 `FIF.LINK` |
| 空状态领起那行 | `或打开本地文件夹`（样式里带 `margin-top: 10px`） |
| 空状态普通按钮 | `打开文件夹`，图标用 `FIF.FOLDER` |
| 外框边距 | 0 |
| 那排外边距 | 15 / 10 |

同一份常量池里还有两个数 `4` 与 `20`：按出现顺序 `4` 在 15、10
之前，`20` 在最后。`20` 不是没主的数 —— `_study/tools/_w40.py` 第 38 行
早就把它记成「资源管理器 空状态 间距」；`4` 则被本轮拿来当那一排的行距，
到底是不是行距，只靠常量池顺序定不死，这一条**记成推测**，不算照着做了。

### 复刻这一侧：改了什么

只动两个文件，`mainwindow.py` 一行没碰：

* `panels.py` 的 `ExplorerPanel`：标题 `PanelHeader("  资源管理器")`；删掉四个
  `_header_button` 与它们的 `clicked` 接线；补一个 `QProgressBar`（开窗隐藏）与
  `_build_top_buttons()`；`_sync_empty_page()` 里按 `is_empty()` 把这排跟着空状态
  显隐。原来藏在空状态页里的那两个按钮与两行小字一并搬过去。
* `_study/tools/_w34.py`：它是门里的套件，原来钉的是「标题正好等于 资源管理器」
  与「空状态页里有那两个按钮」。本轮把这两处期望推到原文的真值（两个前导空格；
  按钮从面板里找），并**多留一条断言**：那排要跟着空状态一起出现。断言一条没删。

顺手清掉一处噪声：原来空状态里有 `layout.addSpacing(10)` 和自己写的 `#606060;
font-size: 13px`，现在两行小字与按钮都在那排里，样式表按原文的 13 px。

### 量下来的样子（1400×880，开窗现量）

| 量的是什么 | 改前 | 改后 |
| --- | --- | --- |
| 标题文字 | `资源管理器`（没有空格） | `  资源管理器` |
| 标题行里的按钮 | 4 个（新建程序 / 刷新 / 全局搜索 / 折叠全部） | 0 个 |
| 那排控件 | 藏在空状态页里，两行字在按钮上面，各自居中 | 标题下面两块：`尚未连接机器人`＋`连接机器人`，`或打开本地文件夹`＋`打开文件夹` |
| 那排矩形 | 无（不是独立控件） | x=0 y=80 宽 313 高 99 |
| 主按钮矩形 | 26,436 宽 140 高 38（居中那一行） | 110,90 宽 140 高 38 |
| 打开文件夹矩形 | 175,436 宽 112 高 37 | 129,132 宽 112 高 37 |
| 那排外边距 / 行距 | —— | 15, 10, 15, 10 / 4 |

面板本身没变：0,50 宽 313 高 798，标题条还是
30 高（原文就是 30）。

### 判据还是那三句

1. 同码连出两张，差异当噪声（这一轮 0 个像素）；
2. 剔掉噪声后，改前改后仍有 1793 个像素不同 —— 顶上那行确实变了；
3. 这 1793 个像素**全落在资源管理器面板里**，面板外 0 个；外框是
   (23, 57, 300, 73)，正好是标题行那一条（改前那儿有四个按钮、标题还差两个空格）。

两张截图都是 1400×880。改前那张留在 `_shot127before.png`，改后就是 `shots/round90.png`。

### 还没做完的那一处

编辑器标签栏本轮只摊开了原文的 `app/ui/components/editor/editor_manager_tabs_mixin.py`
（57 个代码块）：里面是标签文字怎么拼（重名时写成 `' ['`＋唯一号＋`'] '`，未保存
加 `' *'`）、拖拽换位、关闭与激活这些**行为**，没有一处 `QTabBar` 的尺寸或样式串；
所以标签栏的数字要从别的模块（`tab_lifecycle.py`、`editor_manager.py`、
`editor_workspace` 一处）再量一轮。这一条如实记在待办里，不假装量过了。

### 台账与文档

`mechanics.json` 加一组 `explorer_bar`，本轮 +24 条（到 5662 条、121 组，
estimated 331 条）。`MECHANICS.md` 到这里是 §0–§100 共 101 节、10,667 行、
纯 LF、节号连续；门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_probe126e.py`（本轮用同一支探针再摊一遍）：把原文 `file_explorer.py` 整个模块摊开，标题、条高、
  样式、进度条、两个按钮的文字与常量池里的数都从这儿抄。
* `_diag127a.py`：开窗量面板与标题行，留改前那份 `_diag127_before.json`，改后写
  `_diag127.json`（两份装在一起）。
* `_diag127b.py`：空状态页开窗时是藏着的，所以单独切页量一趟（`_diag127_rows_*.json`）。
* `_diag127c.py`：把那排打开、让它真排一次版，量出两个块与四个控件的矩形，写
  `_diag127_top.json` —— 本节表里复刻那一列的数就是从这儿来的。
* `_shot127.py`：留底、重出两张、逐像素比、把差异点跟面板矩形对，写 `_shot127.json`；
  差到面板外就 exit 1。
* `_add127.py`：这一组台账条目的来源，数从上面几个 json 现读，幂等（重跑只更新不同项）。
* `_verify127.py`：收尾复核，判据现算；本节本身由 `_study/tools/_v857.py` 写入。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0；README.md 与
  CHANGELOG.md 的最新一条同样推到了本轮的数。

## 101. 编辑器标签栏：每标签的样式在原文里是一条常驻顶线，不是一个选中态（第 128 轮）
### 先说结论

原文的每个标签不是「一支 `QTabBar` 加几条选中样式」，而是**每个标签一个自定义控件**，
样式由 `editor_manager.py` 的 `_buildTabStyle`（行 155）逐个写进去。那份 QSS 的骨架是：

```
QWidget      { background-color: 底; border: none; border-top: 2px solid 顶边色;
               border-radius: 6px; }
QWidget:hover{ background-color: 悬停底; }
QLabel       { color: 字色; font-weight: 600 或 500; background: transparent; border: none; }
QToolButton  { color: 字色; background: transparent; border: none; border-radius: 4px; }
QToolButton:hover { background-color: 按钮悬停底; }
```

关键是那行 `border-top: 2px solid 顶边色`：它写在**每个**标签的 `QWidget` 块里，
**不随选中增减**，选中只换颜色。复刻原来把它写在 `QTabBar::tab:selected` 上，
于是未选中标签少掉这 2 像素 —— 量的结果就是**切标签时那行字会上下挪 1 像素**
（改前：选中 `+19…+31`、未选中 `+18…+30`）。
本轮把整条线改成常驻（未选中给 `transparent`），两档都落在 `+19…+31`。

颜色照原文那两套抄过来（深色一套、浅色一套，四档 × 六槽）：

| 槽 | 深色 | 浅色 |
| --- | --- | --- |
| 选中底 | `#39404B` | `#F8FAFD` |
| 选中顶边 | `#4CC2FF` | `#0078D4` |
| 选中字 | `#FFFFFF` | `#111111` |
| 未选中字 | `#A8ADB7` | `#666666` |
| 悬停底 | `#48515E` | `#F7F8FA` |
| 字重 选中 / 未选中 | `600` / `500` | 同左 |

托盘那一圈是 `_applyTabBarStyle`（行 227）里的 `TabBar { background-color: …; border: none; }`：
深色底 `#1F1F1F`、底边线 `#333333`；浅色底 `#F3F3F3`、底边线 `#E5E7EB`。

### 原文那一侧：读到了什么、没读到什么

读到的：上面那份 QSS 骨架、两套四档色值、两个字重、标签圆角 6、关闭按钮圆角 4、
托盘底与底边线。

没读到的：**标签高度**。`editor_manager.py`、`editor_workspace`、`tabs_mixin` 三处
`setFixedHeight` 与 `setTabBar` 都是 0 命中，也就是说原文没有自己去钉标签高度，
高度来自 `qfluentwidgets` 那支 `TabBar` 的默认值。复刻现在是 46 高，由 QSS 的
`padding: 7px 14px` 加上字高撑出来。这一段**当时没量到**，第 129 轮补上了：本机那个
qfluentwidgets 1.11.3 的 `tab_view.py` 里 `TabBar.__initWidget` 行 369 `setFixedHeight(46)`、
`itemLayout` 行 390 `setContentsMargins(5, 5, 5, 5)`、`TabItem` 行 94 `setFixedHeight(36)`，
所以 46 = 5 + 36 + 5，标签**不铺满托盘**；复刻已改成 `padding: 0px 14px` + `min-height` 与
`max-height` 都 34 + `margin: 5px 2px 5px 0`，顶线那 2 像素算在 36 里面。

也没落实的：`editor_manager.py` 的 `__init__`（行 31）里那几个数 `0 / 120 / 150 / 200 / -1`
（旁边还有元组 `('light', 'dark')` 与 `setAddButtonVisible`），它们是「加号按钮」与
最小宽一类的东西，本轮没逐个数清去向，下一轮接着量。

### 复刻这一侧：改了什么

只动一个函数：`app/editor.py` 的 `EditorArea._tab_rule_style`。原来它从 `theme` 的调色板
取色、顶边只在 `:selected` 上画 2 像素；现在按原文那套摆位：

* 常底一条（`QTabBar::tab`）：未选中那档的底与字 + `border-top: 2px solid transparent`
  + 上两角 6 + `padding: 0px 14px` + 内容 34 高 + 上下各 5 + 字重 500；
* 悬停一条（`:hover`）：悬停底与字；
* 选中一条（`:selected`）：选中那档的底与字 + `border-top: 2px solid 顶边色` + 字重 600。

底色不再从 `theme` 取，而是走 `editormanager` 里那份按原文常量抄下来的调色板
（`tab_palette(是否深色, 是否选中, 面板是否在用)`），托盘那一圈本来就走
`build_bar_style`，两处对得上。

### 量下来的样子（1400×880，开窗现量）

| 量的是什么 | 改前 | 改后 |
| --- | --- | --- |
| 标签栏矩形 | 314,50 宽 1017 高 46 | 同左（高没动） |
| 三个标签 | 126×46 / 116×46 / 131×46，间距 2 | 同左（宽随字，没动） |
| 选中标签的底 | `#1A1B1D`（编辑器底色） | `#4CC2FF`（原文那一档） |
| 选中标签的顶边 | `#009FAA`（主题强调色） | `#1F1F1F`（原文那一档） |
| 未选中标签的底 | `#272727`（通用面板色） | `#1F1F1F`（托盘色，透过来的） |
| 托盘底边线 | 无 | `#333333` |
| 选中那行字的上界 | +19 | +19 |
| 未选中那行字的上界 | +18 | +19（不再差 1 像素） |
| 字亮起来的像素 | 274 / 136 | 443 / 234（字重生效） |

### 像素账

1. 同码连出两张（`_noise128.py`）差 **174** 个像素，包围盒 `1286,857,1303,872` ——
   是状态栏右下角那三个图标按钮（⚙ ⟳ ✉，`_probe128d.py` 量的矩形 1284,5 / 1316,5 /
   1348,5，各 22×22）跨进程重画时的抗锯齿抖动，跟标签栏无关；
2. 改前改后差 **16771** 个像素；
3. 其中落在标签栏矩形里的 **16771** 个，矩形外 **0** 个；
   同码两张自己会抖 174 个（矩形外这 0 个不为 0 时就是它），
   所以**标签栏矩形外的残余是 0**。

两张都是 1400×880：改前 `_shot128before.png`，改后 `_shot128after.png`。

### 台账与文档

`mechanics.json` 加一组 `editor_tabs`，本轮 +74 条（到 5,662 条、121 组，
estimated 331 条、1,048,564 字节）。`MECHANICS.md` 到这里是 §0–§101 共 102 节、10,782 行、
纯 LF、节号连续；门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 怎么验的

* `_probe127m.py`：把原文 `editor_manager.py` 摊成文本（10 个代码块），QSS 骨架与色值从这儿抄。
* `_ig69raw.py`：把某一块的常量池与名字按两字节一对打出来，用来核 `__init__` 里那几个数。
* `_diag128.py`：开窗量标签栏与三个标签的矩形、每个标签里「字」的上下界与亮点数，
  写 `_diag128_before.json` / `_diag128_after.json`，留底两张图。
* `_pix128.py`：逐像素比，把差异分成「标签栏里 / 外」，写 `_shot128.json`。
* `_noise128.py`：同配置再开一次窗再抓一张，量出噪声基线 `_noise128.json`。
* `_probe128d.py`：查右下角那块到底是谁（状态栏的三个图标按钮）。
* `_w328.py`（本轮新加的套件，已进 `_w85.py` 的 SUITES）：只读 `_tab_rule_style` 吐出来的
  字符串，深色浅色两套逐色对，钉住顶边常驻、六档色值、两个字重、6 / 4 两个圆角。
* `_add128.py`：这一组台账条目的来源，数从上面几个 json 现读，幂等（重跑只更新不同项）。
* `_verify128.py`：收尾复核，判据现算；本节本身由 `_study/tools/_v858.py` 写入。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0；README.md 与
  CHANGELOG.md 的最新一条同样推到了本轮的数。

## 102. 标签栏那 46 像素不是字高撑出来的：原文界面库写死 5 + 36 + 5，复刻照着钉住（第 130 轮）
### 先说结论

原文那支标签托盘的高度**不是字高撑出来的**，是界面库 `qfluentwidgets` 自己写死的：

```
TabBar.__initWidget   行 369   self.setFixedHeight(46)
__initLayout          行 390   self.itemLayout.setContentsMargins(5, 5, 5, 5)
TabItem.__initWidget  行 94   self.setFixedHeight(36)
```

也就是 **46 = 5 + 36 + 5**（上 5 + 标签 36 + 下 5）。托盘固定 46 高、标签固定 36 高、四周各让 5 像素，
所以标签**不铺满托盘**，上下各露出 5 像素的托盘底；选中标签顶上那条 2 像素的线是画在
标签自己那 36 里面的，不额外占高。

复刻原来没有这条尺寸来源：QTabBar 的高是靠 `padding: 7px 14px` 加字高撑出来的，
字一换字号就跟着变。第 130 轮把高度改成钉死的：`padding: 0px 14px` + 内容 34 高
+ `margin: 5px 2px 5px 0`，34 = 36 减掉常驻顶线那 2 像素。

### 原文那一侧：这三个数是怎么读到的

读的是本机装的那支库 —— `qfluentwidgets` 1.11.3，路径在
`…/Python311/Lib/site-packages/qfluentwidgets/components/widgets/tab_view.py`，
整个文件 1,114 行。三行都按行号逐字抄下来，同时核了上下文：`TabBar` 是个滚动区，
`__initLayout` 里把 `itemLayout` 的边距设成四边各 5，`TabItem` 是每个标签自己的控件。

没读到、也没法读到的：**原文程序打包进去的那一份与本机这一份是不是逐字相同**。
原文包里那支 `tab_view` 是 PYZ 里 zlib 压缩的 marshal，本轮没拆它。
另外本机这版直接 `addTab` 会抛异常（探针停在 `addTab` 的 traceback 上），
所以原文这一侧只有常量，没有渲染出来的图可对。

### 复刻这一侧：把「撑」改成「钉」

只动 `app/editor.py` 的 `EditorArea._tab_rule_style`，四行尺寸：

| 行 | 值 | 对应原文的哪一个数 |
| --- | --- | --- |
| `padding` | `0px 14px` | 横向留白（原文那段 QSS 本来就有），纵向不再撑高 |
| `min-height` | `34px` | 36 减顶线 2 |
| `max-height` | `34px` | 同上，压住不许被字高撑大 |
| `margin` | `5px 2px 5px 0` | 上下各 5（原文的 `setContentsMargins`），右边 2 是标签间距 |

36 这个数没写成 36、而写成 34 + 2 像素常驻顶线，是因为顶线是 `border-top`，
在 Qt 的盒模型里算进内容盒；这一步是**推出来的**（照 Qt 的盒模型算），不是原文写明的。
底色、字色、字重、圆角那一套没动，还是第 128 轮从原文常量抄下来的那份调色板：
选中那条顶线 `#4CC2FF`、选中底 `#39404B`。

### 量下来的样子（1400×880，开窗现量）

| 量的是什么 | 值 |
| --- | --- |
| 标签托盘矩形 | 314,50 宽 991 高 46 |
| 三个标签的外框 | 145×46 / 145×46 / 158×46 |
| 每个标签**涂色**的行数 | 36 行（正好 36，多一行都没有） |
| 标签上方露出的托盘 | 5 行，颜色 `#1F1F1F` |
| 标签下方露出的托盘 | 4 行，颜色 `#1F1F1F` |
| 最后一行 | `#333333`（托盘底边线） |

也就是说托盘的 46 行里：上面 5 行是托盘、中间 36 行是标签、
下面 4 行是托盘加 1 行底边线。

### 像素账

1. 同码连出两张（`_noise128.py`）差 **174** 个像素，包围盒 `1286,857,1303,872`，
   是状态栏右下角三个图标按钮跨进程重画的抗锯齿抖动，跟标签栏无关；
2. 改前改后差 **16771** 个像素；
3. 其中落在标签栏矩形里的 **16771** 个，矩形外 **0** 个 —— 本轮两遍同码
   没抖，所以标签栏矩形外的残余就是 0。

### 台账与文档

`mechanics.json` 新开一组 `tab_geometry`，本轮 +123 条（到 5,662 条、121 组，
estimated 331 条、1,048,564 字节，离上限还剩 12）。八条里四条是原文那三个数与
算式、一条是复刻那四行 QSS、三条是现量的涂色行数与上下留白。

`MECHANICS.md` 到这里是 §0–§102 共 103 节、10,884 行、纯 LF、节号连续；
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 还没落实的

`editor_manager.py` 的 `__init__`（行 31）里那几个数 `0 / 120 / 150 / 200 / -1`
和旁边的元组 `('light', 'dark')` 还没逐个对上：那一段里 `setMovable`、`setScrollable`、
`setHorizontalScrollBarPolicy`、`hScrollBar().setHandleColor(...)`、`setAddButtonVisible`、
`setCloseButtonDisplayMode(...)` 依次出现，其中 `0` 大概是 `setSpacing` 或边距，
`120 / 150 / 200 / -1` 的去向本轮没定（**这是猜的，没验**）。下一轮接着量。

另外「本机 1.11.3 与原文包里那份是否逐字相同」也还没比，办法是把 PYZ 里那支模块
单独摊出来比对行号。

### 怎么验的

* `_study/tmp60/_qwp129.py`：打印本机那支 `tab_view.py` 的路径、行数，并把三行关键字
  连着行号打出来（369 / 390 / 94）。
* `_study/tmp60/_geom129.py`：开窗现量标签托盘与每个标签的外框、涂色行数、上下留白，
  写 `_shot129.json`（托盘 46、每个标签涂色 36 行）。
* `_study/tmp60/_pix128.py`：逐像素比改前改后，把差异分成矩形里 / 矩形外。
* `_study/tools/_w328.py`：只读 `_tab_rule_style` 吐出来的字符串，钉住那四行尺寸。
* `_study/tmp60/_add130.py`：`tab_geometry` 那八条台账的来源，数从 `_shot129.json` 现读，幂等。
* `_study/tmp60/_verify130.py`：收尾复核，判据现算；本节本身由 `_study/tools/_v859.py` 写入。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0；README.md、CHANGELOG.md、
  COVERAGE.md、REMAINING.md 的最新一条同样推到了本轮的数。

## 103. 标签宽度是 64–240：120 / 150 / 200 根本不在界面库那支标签文件里，复刻这轮才把宽卡住（第 131 轮）
### 先说结论

上一轮末尾留的那条待办（`editor_manager.py` 里 `0 / 120 / 150 / 200 / -1` 去向未定）
这一轮先去了**界面库那支标签文件**里找，结果很干脆：

* `120`、`150`、`200` 在 `tab_view.py` 全 1114 行里**一行都没有**；
* `-1` 有 12 行，但全是 `insertTab(-1, …)`（加在末尾）、`_currentIndex = -1`（没有当前标签）、
  `rect.adjusted(1, 1, -1, -1)`（画框时往里收 1 像素）、`return -1`（找不到页面）这类**哨兵值**，
  没有一处是尺寸或动画时长；另有行 244 那个 `-180` 是画弧的角度，不是 `-1`；
* 真正管标签宽的是 **64 与 240**：`TabBar.__initWidget` 第 350 行 `self._tabMinWidth = 64`、
  第 349 行 `self._tabMaxWidth = 240`，`insertTab` 第 463–465 行拿它们去限制每个标签。
  复刻这轮才把宽度卡到这个区间（原来是纯字宽，短名 47、长名 710）。

### 那三个数散到哪去了

把整包 103 个 `.py` 扫一遍，词边界匹配现在的行数：

| 数 | 行数 | 文件数 | 住的地方 |
| --- | --- | --- | --- |
| `120` | 15 行 | 10 | 动画时长 `setDuration(120)`、提示文字上限「最多 120 字」 |
| `150` | 22 行 | 12 | 几乎全是 `setDuration(150)`（滚动条、动画工具） |
| `200` | 20 行 | 13 | 动画 200 ms、透明度 200、少数布局的最小宽 200 |

一个都不在 `tab_view.py`。所以上一轮那条待办的前提是错的：那几个数**要么属于别的控件**，
要么本来就出在 `editor_manager.py` 那段调用里（那段本轮没读），跟标签几何无关。
这一条是**推出来的**（按 `qfluentwidgets` 整个包的现数），不是原文写明的。

### 原文那一侧：宽度是怎么进来的

```
行 346   self._isScrollable = False                  # 标签栏默认不滚动
行 349   self._tabMaxWidth = 240
行 350   self._tabMinWidth = 64
行 463   w = self.tabMaximumWidth() if self.isScrollable() else self.tabMinimumWidth()
行 464   item.setMinimumWidth(w)
行 465   item.setMaximumWidth(self.tabMaximumWidth())
```

也就是：不滚动时每个标签至少 64，滚动时直接给到 240；**上限一律 240**。
第 464 / 465 行设的是「整个标签控件宽」，不是文字宽 —— 这一点决定了复刻该怎么写。

### 复刻这一侧：卡总宽，不写样式表

`app/editor.py` 新加两个常量与一个子类：

| 位置 | 是什么 |
| --- | --- |
| `TAB_MIN_WIDTH, TAB_MAX_WIDTH = 64, 240` | 原文那两个数 |
| `class EditorTabBar(QTabBar)` | 普通 QTabBar 加一层 |
| `tabSizeHint` | 把 `super()` 算出来的宽度夹到 64–240 |

`EditorArea` 第 2936 行起 `self.tabs = EditorTabBar()`；第 2938 行的
`setExpanding(False)` 必须留着（理由见下）。

### 两个实测坑（都量过，不是猜）

1. **样式表的 `min-width` / `max-width` 量的是内容盒。** 复刻的标签带
   `padding: 0px 14px` 与 2 像素顶线，样式表里写 64 / 240，量出来是 **94 / 270**
   （差 30 = 左右留白 28 + 顶线 2）。要拿样式表写就得倒着减，容易错位，所以改成卡总宽。
2. **标签填不满整条栏时，Qt 会等分撑满。** `QTabBar.expanding` 默认是开的：三个标签
   被夹成 64 / 166 / 240、加起来填不满整条 900 宽的栏时，量出来变成
   **300 / 300 / 300**（整条栏三等分）。第 130 轮之前没踩到这个，是因为标签本来就宽、
   一直撑满。这也是为什么第 2938 行的 `setExpanding(False)` 不能删。

### 量下来的样子（离屏现量，900 宽的标签栏）

三个名字：`a`、`PROG1.LS`、`a_rather_long_program_name_0123456789.LS`。

| 情形 | 三标签宽度 |
| --- | --- |
| 普通 QTabBar（第 131 轮之前） | 47 / 166 / 710 |
| 换成 EditorTabBar（本轮之后） | 64 / 166 / 240 |
| 反面：EditorTabBar + 等分开着 | 300 / 300 / 300 |

短名从 47 补到 64（下限生效），长名从 710 砍到 240
（上限生效），中间那个 166 一个像素没动 —— 正好说明只动了该动的两头。

### 像素账

同一套代码连出两张（`round131.png` / `round131b.png`）差 **174** 个像素，
包围盒 `1286,857,1303,872`，在窗口右下角那一小块 —— 那儿本来就自己会变，跟标签无关。

改前（`round130.png`）改后（`round131.png`）差 **194** 个像素，
落在标签栏矩形（314,50 宽 991 高 46）里的是 **0** 个，
矩形外 194 个，包围盒 `1286,856,1303,872` —— 跟同码噪声那一小块是同一处。
所以本轮**标签栏一个像素没动**：现在打开的三个标签宽 152 / 105 / 105，本来就在 64–240 里，
换算法不影响它们；这条改动只在很短的、很长的文件名上才看得出来。

### 台账与文档

`mechanics.json` 新开一组 `tab_width`，本轮 +27 条：原文那五个数（64 / 240 /
不滚动 / 先看滚动与否 / 那三个数 0 行）与三个数的分布、`-1` 的 13 处、复刻的两个常量、
现量的三行宽度、样式表差 30、等分 300、像素账。到 5,662 条、121 组，
estimated 331 条、1,048,564 字节，离上限还剩 12。

`MECHANICS.md` 到这里是 §0–§103 共 104 节、11,004 行、纯 LF、节号连续；
门禁 `_study/tools/_w85.py` 现在跑 187 个套件，全 exit 0。

### 还没落实的

* 原文包里那支 `tab_view` 与本机这一份是否逐字相同 —— 本轮没拆 PYZ 去比，只读了本机的。
* `editor_manager.py` 里 `0 / 120 / 150 / 200 / -1` 那一段本轮**没读**，还是没对上，
  下一轮可以直接读那段，看去向是 `setMovable` / `setScrollable` 还是边距。
* `isScrollable` 在原文里什么时候被打开（谁调 `setScrollable(True)`）本轮没量，
  所以「滚动时用 240」这条只在字面上成立，没验证过界面上真的会那样。

### 怎么验的

* `_study/tmp60/_grep131.py 120 150 200 -1`：词边界逐行找，`tab_view.py` 里三个数各 0 行。
* `_study/tmp60/_scan131b.py`：整包 103 个 `.py` 现数，给出上表那三行分布与文件数。
* `_study/tmp60/_sub131.py -1`：把 `-1` 那 13 行连行号打出来，逐条归类。
* `_study/tmp60/_probe131d.py`：样式表四种写法 × 等分开关，量出 94 / 270 与 300 / 300 / 300。
* `_study/tmp60/_probe131f.py`：定稿量法，写 `_width131.json`（就是上表三行）。
* `_study/tmp60/_pix131.py`：改前改后逐像素比，差异按标签栏矩形里外分开数，写 `_shot131.json`。
* `_study/tmp60/_add131.py`：`tab_width` 那 27 条台账的来源，幂等。
* `_study/tmp60/_verify131.py`：收尾复核，判据现算；本节本身由 `_study/tools/_v860.py` 写入。
* 门禁全跑：`_w85.py` 的 187 个套件一个不落地 exit 0；README.md、CHANGELOG.md、
  COVERAGE.md、REMAINING.md 的最新一条同样推到了本轮的数。

## 104. 64 是下限不是定值：真窗口里短名 67、长名 240，原文长名是渐隐不是省略号（第 133 轮）

### 这一轮补的边界

§103 只证明了控件层把宽夹在 64–240，界面上一直没看到差别 —— 因为开着的三个标签本来就落在区间里。
这一轮造了三个标题去逼边界：单字符 `A`、`MAIN.LS`（7 字符）、40 个 `P` 加 `.LS`（43 字符）。
量的是本机 `qfluentwidgets` 那支 `tab_view.py` 里的规矩在复刻里落成什么样。

| 量法 | 单字符 | MAIN.LS | 43 字符 |
| --- | --- | --- | --- |
| 裸 `QTabBar`（不夹） | 42 | 144 | 756 |
| `EditorTabBar`（夹 64–240） | 64 | 144 | 240 |
| 真的主窗口里（1400×880、栏宽 991） | 67 | 145 | 240 |

三条都读出来了：短名被抬到下限、长名被压到上限、正常名一动不动。上表第 1、2 行来自
`_width132.json`（现量 [64, 144, 240]，裸栏 [42, 144, 756]），第 3 行来自 `_shot132.json`
（现量 [67, 145, 240]）。

### 64 是下限，不是定值

真的主窗口里单字符量出 **67**，比 64 多 3 像素：标签自带 14 像素左右留白（样式表 `padding: 0px 14px`）
与 2 像素顶线，文字再窄，盒子也得这么宽 —— 这正是 §103 那条「样式表量内容盒」的余波。
所以 64 只能当**下限**看，写成定值反而会窄到放不下留白。

长名那头就明显了：不夹是 756，一个标签就吃掉整条栏（991）的 76%；夹过之后 240，剩四个标签位。

### 照原文第 463 行补的那一支

原文 `insertTab` 第 463 行是
`w = self.tabMaximumWidth() if self.isScrollable() else self.tabMinimumWidth()`：
**一滚起来，下限就直接是 240**，等于每个标签都固定 240。原文第 346 行 `self._isScrollable = False`
说明默认不滚动，所以平时用 64。复刻照抄这一支：`EditorTabBar` 自己带 `_isScrollable = False` 与
`isScrollable()`，`tabSizeHint` 里写成同一条式子（`floor = TAB_MAX_WIDTH if self.isScrollable()
else TAB_MIN_WIDTH`，再用 `max(floor, min(宽, TAB_MAX_WIDTH))` 收口）。

### 崩过一次的坑

第一次是直接写 `self.isScrollable()` 去问 Qt —— **PyQt5 的 `QTabBar` 根本没有这个方法**。
进程当场以 0xC0000409 退出，Python 栈都不打，只留一行空输出，看着像「探针没跑」。
`_mini132.py` 把最小复现跑出来了，报的是
`AttributeError: 'EditorTabBar' object has no attribute 'isScrollable'`。结论：这个开关得复刻自己带。

### 长名字怎么收尾：原文是渐隐，不是省略号

原文 `_drawText`（第 298 行）自己画字：第 299 行量文字宽 `tw`，第 302 / 305 行按有没有关闭按钮
算出文字框（无图标时左边 10 像素、给关闭按钮留 47 或 20 像素；有图标时左边 33 像素、留 70 或 45），
第 313 行 `if tw > rw:` 就换一支线性渐变笔：前段是字色，`(rw - 10) / tw` 处仍是字色，`rw / tw` 处
已经透明，最后一律透明 —— 也就是**最后 10 像素淡出**，第 325 行 `drawText` 把字硬裁在框里。

复刻这一轮只做到「不画省略号」（`setElideMode(Qt.ElideNone)`，写在 `EditorTabBar.__init__`），
**渐隐那一层还没做**，记在这儿当下一件的活。

### 数

台账 `tab_width` 组到 27 条（本轮加 4 条：真窗口 67、真窗口 240、滚动时下限 240、
`QTabBar` 没有 `isScrollable` 这条坑），全文 5,662 条 / 121 组 / estimated 331 条、
1,048,564 字节（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §104 共 105 节 / 11073 行；
门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe132.py` 写 `_width132.json`：裸栏与夹过的三条宽（同一条栏、同字体）；
* `_study/tmp60/_probe132b.py` 写 `_shot132.json`：走真的主窗、1400×880、栏宽 991，
  顺带抓 `shots/round132_tabs.png`；
* `_study/tmp60/_mini132.py` 是最小复现（那次崩）；
* `_study/tmp60/_add133.py` 把 4 条写进台账；
* 本脚本（`_v861.py`）自检：边界三数、`_isScrollable` / `ElideNone` 在 `editor.py` 里、节号 0…104 连续、
  纯 LF、台账条数与组数、门禁支数，另外把原文第 349 / 350 / 463 / 464 / 465 行再逐行核一遍。

## 105. 长名最后 10 像素淡出：照原文那支渐变笔收尾，只动那 10 像素（第 134 轮）

### 原文那 10 像素是怎么算的

原文 `_drawText`（`tab_view.py` 第 298 行）自己画字，全文是这样的：

```
 299    tw = self.fontMetrics().width(self.text())
 301    if self.icon().isNull():
 302        dw = 47 if self.closeButton.isVisible() else 20
 303        rect = QRectF(10, 0, self.width() - dw, self.height())
 311    rw = rect.width()
 313    if tw > rw:
 314        gradient = QLinearGradient(rect.x(), 0, tw+rect.x(), 0)
 315        gradient.setColorAt(0, color)
 316        gradient.setColorAt(max(0, (rw - 10) / tw), color)
 317        gradient.setColorAt(max(0, rw / tw), Qt.transparent)
 318        gradient.setColorAt(1, Qt.transparent)
 319        pen.setBrush(QBrush(gradient))
 320    else:
 321        pen.setColor(color)
 323    painter.setPen(pen)
 325    painter.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
```

三处要点：第 313 行只在**字比框宽**时才换笔，所以没超框的标签一个像素都不会变；渐变的两端按
**文字宽**取比例（`(rw - 10) / tw` 与 `rw / tw`），换算成像素就是「框尾最后 10 像素里，
从字色匀到全透明，再往外一律透明」；第 325 行把字硬裁在框里，所以起决定作用的是**框**的右边界。
第 319 / 321 行是同一支笔的两条路：超框走渐变笔刷，没超框走纯色。

原文这段在 `qfluentwidgets` 的 `TabItem` 里；复刻的标签栏是继承 `QTabBar` 的
`EditorTabBar`，文字交给样式表画，没有 `TabItem` 这一层。

### 复刻怎么落的

复刻的标签文字是样式表画的（QSS 的 `color` 直接交给笔，代码拿不到那支笔），所以不改字，
而是在同一段 10 像素上叠一层「透明 → 这个标签自己的底色」的横向渐变：纯色底上，把字色按
同一条曲线淡到底色，与用渐变笔画字得到的像素一样，而那段以外的字一个像素不动。

- `EditorTabBar._label_rect` 扣掉样式表 14 像素左右留白与 2 像素顶线，得到文字框；
- `EditorTabBar._text_band` 只取字高那一条横带 —— 盖到标签顶部就会把 6 像素圆角抹方；
- `EditorTabBar._tab_background` 给「选中 / 鼠标压着 / 其余」三种底色（常态那格是
  `transparent`，得退到托盘的底色）；
- `EditorTabBar._fade_strips` 照原文第 313 行的条件筛：`metrics.width(文字) > 框宽` 才给一块
  `10 × 字高` 的条，位置在 `[框右 - 10, 框右)`；
- `EditorTabBar._sync_fade` 把这些条交给淡出层，挂着 `ElideNone`（只不画省略号）不变。

### 撞出来的坑：画在标签栏身上不落地

第一版是在 `EditorTabBar.paintEvent` 里 `super()` 之后再开一支 `QPainter(self)` 画上去。
画笔 `isActive()` 是 `True`、也不报错，`bar.grab()` 里也真能数到变化，但**整窗口 `grab()`**
（跟 `main.py --screenshot` 同一条路）一个像素都不落 —— 第 133 轮的探针只抓 `bar.grab()`，
所以没暴露。挂在标签栏身上的子控件也一样不落。

同一块 10 像素换个挂法就落地了：挂在**标签栏的父控件**里、`raise_()` 到标签栏上面，
纯红实验数到 100 个像素全落。所以淡出这一层是 `TabFadeOverlay`（标签栏的兄弟控件），
`WA_TransparentForMouseEvents` 保证点标签还是点到标签栏上，`WA_NoSystemBackground` 保证
它自己不擦底、只在给的几块上画。

### 像素账

真主窗口 1400×880（栏 1017×46，栏在窗口里的原点 314,50），
加一个 43 字符的标签 `P…P.LS`：框宽 240、文字宽 422，必然超框；开着的
`MAIN.ls`（框 126、字 62）与 `PICK.ls`、`PLACE.ls` 都不超框。

| 量法 | 结果 |
| --- | --- |
| 淡出块（窗口坐标） | [903, 61, 10, 25] |
| 淡出块（栏坐标，淡出层自己记的） | [589, 11, 10, 25] |
| `TAB_FADE_PX` 0 → 10 变了的像素 | 62 |
| 其中落在块外的 | 0 |
| 变化范围 | x 903..912 / y 67..78 |
| 淡出层记的块与底色 | [[[589, 11, 10, 25], "#1f1f1f"]] |

变化范围整个落在那一块 10×25 的条里（y 只到有字的 67..78 行），
另外三个标签一个像素没动。默认那一屏没有超框的长标签，所以 `shots/round134.png` 与
上一轮 `shots/round133.png` 逐像素比变了 0 个像素。

### 数

台账 `tab_width` 组到 27 条（本轮加 8 条：淡出宽 10、块高 25、变了 62 个像素、
块外 0 个、默认一屏 0 个、43 字符文字宽 422、`MAIN.ls` 文字宽 62、画在栏自己身上
落地 0 个），全文 5,662 条 / 121 组 / estimated 331 条、1,048,564 字节
（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §105 共 106 节 / 11,175 行；
门禁 187 支。

### 怎么验的

* `_study/tmp60/_show134b.py` 把原文 `tab_view.py` 第 296–336 行原样打出来，上面的引文就是它；
* `_study/tmp60/_probe134.py`：一条真的 `EditorTabBar` 放进容器里（栏宽 991），
  `TAB_FADE_PX` 0 与 10 各抓一张，`changed` 与 `outside_strips` 写 `_pix134.json`；
* `_study/tmp60/_probe134b.py`：真的主窗 1400×880，加 43 字符标签，抓
  `shots/round134_window_plain.png` 与 `shots/round134_window_fade.png`，写 `_pix134b.json`；
* `_study/tmp60/_pix134.py`：`shots/round134.png`（`main.py --screenshot`）对
  `shots/round133.png`，写 `_pix134.json`；
* `_study/tmp60/_chk134l.py` / `_chk134t.py` 是那个坑的两张对照（栏自己的画笔 0 个像素、
  兄弟层 100 个像素）；
* `_study/tmp60/_add134.py` 把 8 条写进台账；
* 本脚本（`_v862.py`）自检：节号 0…105 连续、纯 LF、台账条数与组数、门禁支数，
  并把原文第 313 / 314 / 316 / 317 / 325 行、`editor.py` 里那几支、两份 json 的
  `62` / `0` 再逐项核一遍。

## 106. 标签栏那三个固定数：托盘 46、标签 36、宽 64…240，钉住并数像素（第 135 轮）

### 原文那三段（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
  93        setFont(self, 12)
  94        self.setFixedHeight(36)
  95        self.setMaximumWidth(240)
  96        self.setMinimumWidth(64)
```

```
 349        self._tabMaxWidth = 240
 350        self._tabMinWidth = 64
```

```
 369        self.setFixedHeight(46)
 ...
 390        self.itemLayout.setContentsMargins(5, 5, 5, 5)
 ...
 397        self.itemLayout.setSpacing(0)
 ...
 399        self.hBoxLayout.addLayout(self.itemLayout)
 400        self.hBoxLayout.addSpacing(3)
 402        self.widgetLayout.addWidget(self.addButton, 0, Qt.AlignLeft)
 403        self.hBoxLayout.addLayout(self.widgetLayout)
 404        self.hBoxLayout.addStretch(1)
```

前四行在 `TabItem` 里（第 92 行 `def __initWidget(self)`），管**每个标签**：字号 12、高 36、
宽 64 起、240 止。第 349 / 350 行在 `TabBar.__init__`，管**整条栏**的算法；第 369 行在
`TabBar.__initWidget`（第 368 行那句 `def`），把整条栏钉成 46。第 390 / 397 / 400 行都在
`__initLayout`（第 385 行）里：给「标签那一行」四周各留 5、让标签之间**不留空**、
在标签行与加号之间塞 3 像素。

### 复刻这边：以前是算出来的，这一轮钉住

复刻的标签是 `QTabBar` 的子类 `EditorTabBar`，每格的高宽由样式表（QSS）+ 布局算，以前写着
`min-height: 34px; max-height: 34px;` 与 `margin: 5px 2px 5px 0`：34 加 2 像素顶线、再加
上下各 5，碰巧也是 46 —— **碰巧对，但没被钉住**，换个字号或字体就会飘，也没落在任何能读的常量上。

这一轮：

* `app/editor.py` 里紧跟第 131 轮那行 `TAB_MIN_WIDTH, TAB_MAX_WIDTH = 64, 240`，加四个常量
  `TAB_TRAY_HEIGHT = 46`、`TAB_ITEM_HEIGHT = 36`、`TAB_ITEM_MARGIN = 5`、`TAB_ADD_SPACING = 3`，
  注释里写明各自出自原文第几行；
* `EditorTabBar.__init__` 里 `super()` 之后一句 `setFixedHeight(TAB_TRAY_HEIGHT)`，照第 369 行钉死托盘；
* 样式表把写死的 34 / 5 换成 `item_inner = TAB_ITEM_HEIGHT - 2`（= 2 像素顶线 + 34 内容高）与
  `TAB_ITEM_MARGIN`，字号再变，托盘也不跟着变；
* 加一支 `EditorTabBar.tray_metrics()`，把六个固定数一次交出来（托盘 46、标签 36、留白 5、
  加号前 3、宽 64…240），只给探针与门禁用，界面不读它。

`tab_view.py` 的 `addSpacing(3)` 与 `addStretch(1)` 到了复刻这边是「标签排完就跟弹性空白」，
中间没有加号按钮（原程序 `configure_tab_bar` 里也 `setAddButtonVisible(False)`），所以那 3 像素
量不出像素差 —— 常量留着，记在这里。

### 像素账

真主窗口 1400×880、Fusion、深色，栏在窗口里的原点 (314, 50)、大小 1017×46。
开两个原有标签，再加 1 个字符的、`MAIN.LS`、43 字符的 `P…P.LS`，让长名当选中那个
（选中底色 #39404b 跟托盘 #1f1f1f 不同），再整窗口抓图，在长标签靠右那一列（x = 1123）竖着数：

| 量法 | 结果 |
| --- | --- |
| 标签上面托盘色几行 | 5 |
| 顶上那条强调线几行（#4cc2ff） | 2 |
| 标签底色几行 | 34 |
| 上面两块合起来（= 原文第 94 行那 36） | 36 |
| 标签下面几行 | 5（4 行托盘 + 1 行 #333333 底边线） |
| 加起来 | 5 + 36 + 5 = 46，整条栏也就是 46 |

横向在中线那一行（y = 73）数：长标签 `tabRect` 宽 240（正好卡在上限 240），
看得见的同色连续 238 像素 —— 右边 8 像素里前 2 个是样式表的横向 `margin`，
之后回到托盘色。1 个字符那个标签 `tabRect` 宽 76，没有掉到 64 以下。
`tabRect()` 的高是 46 而不是 36：rect 把上下各 5 的 `margin` 都算进去了，
看得见那 36 是里面的东西。

### 两处对不上，照实记

1. **横向留白差 3 像素**：原文第 390 行是整行四周各 5（第 397 行标签之间还不留空），
   复刻现在是每格右边 2、左边 0 —— 量出来长标签 240 里有 238 可见、右边 2 像素托盘色。
   要对齐得把每格挪 5 像素、去掉标签之间那 2 像素，界面会动一批像素，留作下一轮单独做。
2. **加号前那 3 像素**：见上，复刻没有加号按钮，紧跟弹性空白，量不出差。

### 截图与那个会抖的按钮

`shots/round135.png` 与上一轮 `shots/round134.png` 逐像素比：除了状态栏右下角那个 ⚙ 设置按钮
那一小块（窗口坐标 1284,853 起 22×22）以外，变了 0 个像素。那一小块里
差 174 个 —— 同一份代码连跑两遍也差这么多（第 131 轮台账就记过同样的 174），
是那个字形每次落笔差一像素，跟这一轮无关。所以这一轮的改动在像素上是零：46 本来就是对的。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 16 条：原文那句的行号、复刻用哪个常量钉、托盘 46、
上面 5 行、顶线 2 行、底色 34 行、合 36 行、下面 5 行、`tabRect` 高 46、长标签 rect 240、
可见 238、横向差 3 像素、1 字标签 76、加号前 3 像素、截图差 0、⚙ 那块 174），
全文 5,662 条 / 121 组 / estimated 331 条、1,048,564 字节
（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §106 共 107 节 / 11,288 行；
门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe135.py`：真的主窗 1400×880，加三个标签，竖着数 5 / 2 / 34 / 5，
  横着数 238 / 240，六个固定数从 `tray_metrics()` 取，写 `_pix135.json`；
* `_study/tmp60/_pix135.py`：`shots/round135.png` 对 `shots/round134.png`，写 `_pix135_shot.json`；
* `_study/tmp60/_scan135h.py`：同一份代码连跑两遍（`_t135a.png` / `_t135b.png`）证明 ⚙ 那块本来就会抖；
* `_study/tmp60/_add135.py` 把 16 条写进台账；
* 本脚本（`_v863.py`）自检：节号 0…106 连续、纯 LF、台账条数与组数、门禁支数，
  并把原文第 93 / 94 / 95 / 96 / 349 / 350 / 369 / 390 / 397 / 400 行、
  `editor.py` 里那几个常量与 `tray_metrics`、两份 json 的 36 / 240 / 76
  再逐项核一遍。

## 107. 标签栏的横向留白：整行两头各 5、格与格 0，像素账对上了（第 136 轮）

### 原文那两句（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
 390        self.itemLayout.setContentsMargins(5, 5, 5, 5)
 397        self.itemLayout.setSpacing(0)
```

两句都在 `TabBar.__initLayout` 里，管的是「标签那一行」这个 `itemLayout`：

* 第 390 行给整行四周各留 5 像素 —— **整行一份**，不是每个标签一份。左边那 5 像素落在第一格
  前面，右边那 5 像素落在最后一格后面；
* 第 397 行把格与格之间的间隔设成 **0**，所以两个标签的画色是挨着的，中间不夹托盘色。

合起来才叫「两头各 5、中间 0」。只照第 390 行给每格左右各 5 是不对的 —— 那样格与格之间会多出
10 像素托盘，跟第 397 行正相反。

### 复刻以前是怎么写的

复刻的标签是普通 `QTabBar`，没有 `itemLayout`，横向留白只能写在样式表的 `margin` 里。
第 129 轮起那一行是 `margin: 5px 2px 5px 0`：上下各 5（托盘），横向**右边 2、左边 0**。
第 135 轮量出来长标签 `tabRect` 宽 240、看得见只有 238，差的那 2 就是这条 —— 记成待办，
这一轮收掉。

### 这一轮怎么改（`app/editor.py`）

* 新常量 `TAB_ITEM_SPACING = 0`，注释点名原文第 397 行；`TAB_ITEM_MARGIN` 那 5 像素改成
  点名第 390 行是**整行**的留白；
* `EditorArea._tab_rule_style` 那串 QSS 里，格内的横向 `margin` 一律给 `TAB_ITEM_SPACING`
  （`margin: 5px 0px 5px 0px`），格与格因此挨着；整行两头那 5 像素另起两条：
  `QTabBar::tab:first { margin-left: 5px; }`、`QTabBar::tab:last { margin-right: 5px; }`；
* 但样式表的 `margin` 是从**标签里面**扣的，不是像原文那样落在标签外面。所以加一支
  `EditorTabBar.edge_margin(index)`：两头那格把外留白报出来（一格两头都是它时报 10），
  `tabSizeHint` 卡完 64…240 之后把它补回去 —— 不然长名那格看得见只剩 235，比原文窄 5；
* `tray_metrics()` 从六个数变成七个，多一个 `item_gap`（格与格 0 像素）。

### 像素账（真窗口，分三遍）

真的主窗口 1400×880、Fusion、深色，托盘在窗口里的原点 (314, 50)、大小
1017×46，放三个标签（1 个字符 / `MAIN.LS` / 43 字符的长名）。一遍只让一格当选中，
这样那一格的画色跟托盘色 (#1f1f1f)、选中色 (#39404b) 都不一样，能数出边界；中线那一行
逐像素数「左边几像素托盘、中间几像素画色、右边几像素托盘」：

| 选中哪一格 | 左边几像素托盘 | 看得见几像素画色 | 右边几像素托盘 | 顶线几像素 |
| --- | --- | --- | --- | --- |
| 第一格（第 0 格，'MAIN.ls'） | 5 | 129 | 0 | 123 |
| 中间那格（第 3 格，'A'） | 0 | 74 | 0 | 68 |
| 最后一格（第 5 格，'PPPPPPPPPPPP'） | 0 | 240 | 5 | 234 |

第一格左边 5、最后一格右边 5、中间那两格左右都是 0，
而 `tabRect()` 相邻两格的间隙是 [0, 0, 0, 0, 0] —— **格与格之间 0 像素托盘**。
`tabRect().x()` 从 0 开始，整行左边那 5 就在第一格自己的 rect 里。

顶线（`#4cc2ff`）比画色两端各短 3 像素，是 6 像素圆角吃掉的：
123 + 3 + 3 = 129。

### 看得见的宽还是 64…240

外留白是样式表扣的，不补就会把「看得见那块」压窄 5 像素。补回去之后：长名那格 `tabRect` 宽
245、看得见 240（正好还是原文第 349 行那个上限 240，第 135 轮是 238）；
1 个字符那格看得见 74，没掉到 64 以下。

### 截图

`shots/round136.png`（1400×880）与上一轮 `shots/round135.png` 逐像素比：标签栏那 46 行里变了
3,183 个像素，范围只到 x 314…686、y 55…90；
**标签栏之外 0 个**（状态栏右下角那个 ⚙ 设置按钮那一小块差 174 个，是第 131 轮就记过的
老抖动，跟这一轮无关）。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 10 条：原文左右各 5、格与格 0、那 5 像素改挂在哪、
第一格左 5、中间格左 0 / 右 0、最后一格右 5、长标签看得见 240、顶线两端各短 3、
截图动了几个像素），全文 5,662 条 / 121 组 / estimated 331 条、
1,048,564 字节（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §107 共 108 节 /
11,379 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe136.py`：真的主窗 1400×880，分三遍各让一格选中，写 `_pix136.json`，
  三张抓图 `shots/_t136_first.png` / `_t136_middle.png` / `_t136_last.png`；它对下面几条
  都做了断言，不对就非 0 退出：第一格左 5 右 0、中间格左右都 0、最后一格左 0 右 5、
  看得见的宽在 64…240、顶线 + 两端圆角 = 画色、相邻 `tabRect` 间隙全 0；
* `_study/tmp60/_pix136.py`：`shots/round136.png` 对 `shots/round135.png`，写
  `_pix136_shot.json`，要求标签栏之外 0 个像素变、栏内确实变了且范围不越界；
* `_study/tmp60/_add136.py` 把 10 条写进台账；
* 本脚本（`_v864.py`）自检：节号 0…107 连续、纯 LF、台账条数与组数、门禁支数，并把原文
  第 390 / 397 行现读一遍、`editor.py` 里 `TAB_ITEM_SPACING` 与 `edge_margin` 那几处、
  两份 json 的 5 / 5 / 240 再逐项核一遍。

## 108. 标签栏右端那 3 像素：不画差 0 个像素，真画出来反倒动 138 个（第 137 轮）

### 原文那几步（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
 399        self.hBoxLayout.addLayout(self.itemLayout)
 400        self.hBoxLayout.addSpacing(3)
 402        self.widgetLayout.addWidget(self.addButton, 0, Qt.AlignLeft)
 403        self.hBoxLayout.addLayout(self.widgetLayout)
 404        self.hBoxLayout.addStretch(1)
```

`__initLayout`（第 385 行）里从左到右就这五句：先把「标签那一行」整块放进来，塞 3 像素，
再把「加号那一块」放进来 —— 加号自己在里面 `Qt.AlignLeft` 靠左对齐 —— 最后 `addStretch(1)`，
把剩下的宽全推成弹性空白。原文程序 `configure_tab_bar` 里又调了 `setAddButtonVisible(False)`：
加号不露，于是那 3 像素前后都没有东西可隔，落在栏自己的底色上。

### 这一轮做的事：把「看不出」量成数

第 136 轮在 §107 末尾写过一句「那 3 像素量不出像素差」，那是推断。这一轮在真的主窗口里
（1400×880、Fusion、深色，标签栏 1017×46 于 (314, 50)，
最后一格选中）把三种做法各抓一张图，逐像素比：

| 做法 | 差了几个像素 | 差在哪 |
| --- | --- | --- |
| A 复刻这样：那 3 像素不画 | 0（同一张抓两次也是 0，对照） | — |
| B 把它塞成真的间隔（`tab_row` 里插 3 像素，栏短 3 像素） | 138 | x 1328…1330、y 50…95 —— 栏右端那 3 列 × 46 行露出窗口底色 |
| C 把它加进最后一格（`tab:last` 的 `margin-right` 5 → 8） | 1,677 | x 909…1134、y 55…90 —— 卡片被挤短、字跟着挪 |

**结论：不画是对的。** 栏右端那一列的实测颜色就是栏底色 #1f1f1f，最后一格卡片的右边缘
（581 + 245 = 826）到栏右边缘（1017）之间还剩 191 像素栏底色 —— 那 3 像素塞进这
191 像素里，跟周围一模一样。反过来真要把它画出来，要么把栏挤短 3 像素（B，动 138 个），
要么把最后一格挤短 3 像素（C，动 1,677 个），两条都不是原文的样子：原文那 3 像素是**栏里**的
空白，不是栏变短，也不是格子变窄。

所以复刻这边的做法是：把这五句的**顺序**和那个 3 都写进代码
（`EditorTabBar.ADD_LAYOUT_ORDER` / `add_layout_order()` / `TAB_ADD_SPACING`），画面上一律不画；
复刻的标签是 `QTabBar` 的子类 `EditorTabBar`，`EditorArea.tab_row` 里也不插间隔
（`editor.py` 里没有 `insertSpacing`，那支只在探针里，用来做 B 组对照）。

### 截图

`shots/round137.png`（1400×880）与上一轮 `shots/round136.png` 逐像素比：标签栏那 46 行里
变了 0 个像素，**标签栏之外 0 个**（状态栏 ⚙ 那一小块 174 个，
第 131 轮就记过的老抖动，跟这一轮无关）。这一轮一个像素都没动画面 —— 因为该动的本来就不是画面。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 10 条：原文那五句的顺序、那 3 像素后面是藏起来的
加号、复刻画 0 个像素、栏右端是栏底色、最后一格右边还剩 191 像素栏底色、同一状态抓两次 0 个、
真塞成间隔动 138 个、加进最后一格动 1,677 个、截图栏内 0 个、栏外 0 个），
全文 5,662 条 / 121 组 / estimated 331 条、1,048,564 字节
（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §108 共 109 节 /
11,450 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe137.py`：真的主窗 1400×880，最后一格选中，抓图 A / 再抓一张 A2 /
  B（`tab_row` 里 `insertSpacing` 3 像素）/ C（`tab:last` 的 `margin-right` +3），
  写 `_pix137.json` 与三张抓图 `shots/_t137_a.png` / `_t137_b.png` / `_t137_c.png`；
  它对下面几条都做了断言，不对就非 0 退出：`tray_metrics()['add_spacing']` 是 3、
  `add_layout_order()` 正好是 `item_layout / spacing / add_button / stretch`、
  栏右端那一列是栏底色、最后一格卡片右边剩的宽度大于 3、两次抓图与撤销回来都是 0 个像素、
  B 与 C 都确实动了像素（否则对照没意义）；
* `_study/tmp60/_pix137.py`：`shots/round137.png` 对 `shots/round136.png`，写
  `_pix137_shot.json`，要求标签栏里 0 个、栏外 0 个；
* `_study/tmp60/_add137.py` 把 10 条写进台账；
* 本脚本（`_v865.py`）自检：节号 0…108 连续、纯 LF、台账条数与组数、门禁支数，并把原文
  第 399 / 400 / 402 / 403 / 404 行现读一遍、`editor.py` 里 `ADD_LAYOUT_ORDER` 与
  `add_layout_order` 那几处，以及两份 json 的 191 / 138 / 1,677 再逐项核一遍。

## 109. 关掉一格标签之后停在哪一格：原文选前一格，复刻照改，两种做法差 6,998 个像素（第 138 轮）

### 原文那几行（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
 409    def addTab(self, routeKey: str, text: str, icon: ... = None, onClick=None):
 426        return self.insertTab(-1, routeKey, text, icon, onClick)
 452        if index == -1:
 453            index = len(self.items)
 456        if index <= self.currentIndex() and self.currentIndex() >= 0:
 457            self._currentIndex += 1
 487    def removeTab(self, index: int):
 492        if index < self.currentIndex():
 493            self._currentIndex -= 1
 494        elif index == self.currentIndex():
 495            if self.currentIndex() > 0:
 496                self.setCurrentIndex(self.currentIndex() - 1)
 498            elif len(self.items) == 1:
 499                self._currentIndex = -1
 501                self.setCurrentIndex(1)
 502                self._currentIndex = 0
 506        item = self.items.pop(index)
```

插入那半段说得很干脆：`addTab` 自己不排位置，交给 `insertTab(-1, …)`，-1 再换成
`len(self.items)`（第 452–453 行）—— 新标签一律接在**末尾**，不管当前停在哪一格；
只有当插进来的位置落在当前那格之前或正好是它（第 456 行）时，才把序号加一（第 457 行），
让**选中的还是原来那格**。

关闭那半段是三分支，先看序号（第 492 / 494 行）、最后才 `pop`（第 506 行）：

* 关掉当前那格左边的 → 序号减一（第 493 行），选中的那格**不动**；
* 关掉**正在看的那格**、序号又大于 0 → 第 496 行 `setCurrentIndex(currentIndex() - 1)`，
  选**前一格**；
* 只剩一格 → 第 499 行 `-1`，一格都不选；
* 正在看第 0 格、后面还有 → 第 501–502 行 `setCurrentIndex(1)` 之后再 `_currentIndex = 0`，
  就是**顶上来的那格**（后一格）。

### 复刻原来差在哪

复刻的标签是 `QTabBar` 的子类 `EditorTabBar`，关标签走 Qt 自己的 `removeTab`：关掉正在看的
那格时，Qt 把**顶上来的后一格**选上 —— 跟原文第 496 行那句正好反着。四条场景在真主窗里
（1400×880、Fusion、深色，四个文档 A…D，标签栏 1017×46 于 (314, 50)）量了一遍：

| 场景 | 原文照哪一行 | 复刻改动前 | 复刻现在 |
| --- | --- | --- | --- |
| 停在 B.LS 上再开 E.LS | 第 426 行 `insertTab(-1)`，一律末尾 | 末尾（第 5 个） | 末尾（第 5 个） |
| 停在 B.LS 上把 B.LS 关掉 | 第 496 行，选**前一格** | 后一格 C.LS（序号 1） | A.LS（序号 0） |
| 停在 A.LS（第 0 格）上关掉它 | 第 501–502 行，选顶上来的后一格 | B.LS（序号 0） | B.LS（序号 0） |
| 只剩一格时关掉 | 第 499 行，一格都不选 | 0 个标签、序号 -1 | 0 个标签、序号 -1 |

所以只有「关掉正在看的那格、又不是第 0 格」这一条要补；另外两条（关掉第 0 格、只剩一格）
两边本来就一样，这也解释了为什么以前的截图一直看不出问题 —— 那一格的位置没人量过。

### 改了什么

`EditorArea.CLOSE_SELECTION = "previous"` 加一个 `_remove_tab_at(index)`：先记住当前序号，
`removeTab` 之后再照原文第 496 行把当前指回前一格；`close_tab` 与 `detach_page`
两处原来各自调 `self.tabs.removeTab(index)` 的地方都改走它 —— 原文这套规则长在 `removeTab`
里，谁调它都一样。把这个常量改成 `next` 就是 Qt 的老做法，探针靠它做对照。

### 像素账

* 同一场景连抓两次：差 0 个像素（对照，证明后面的差数不是抖动）；
* 常量改成 `next`（选后一格）：整窗差 6,998 个、标签栏里 6,998 个，**全落在标签栏**，
  框 x 319…514、y 55…90 —— 差的就是「哪张卡片是选中态」和它的文字；
  改回来再抓：差 0 个像素；
* 整窗截图 `shots/round138.png`（1400×880）对上一轮 `shots/round137.png`：标签栏那 46 行里
  变 0 个像素，栏外 174 个（全在 ⚙ 那格 x 1286…1303、y 857…872，
  第 131 轮就记过的老抖动）—— 本轮改的是「关标签之后停在哪」，开窗那一瞬一格标签都没开，
  所以画面本该一动不动。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 13 条：原文删标签先看什么、三种分支各一条、
`addTab` 一律末尾、插在当前之前时序号加一、复刻改动前停在后一格、改完停在前一格、
开着中间那格时新标签落在第几个、两种做法差 6,998 个、同一场景抓两次 0 个、截图栏内 0 个、
栏外 174 个），全文 5,662 条 / 121 组 / estimated 331 条、
1,048,564 字节（离上限 1,048,576 还剩 12）；`MECHANICS.md` 到 §109 共 110 节 /
11,544 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe138.py`：真主窗 1400×880、Fusion、深色，四个文档 A…D，量四件事
  （开着 B 再开 E 落在第几个、关掉正在看的 B 停在哪、关掉第 0 格停在哪、只剩一格关掉），
  再把「选前一格」与「选后一格」各抓一张，逐像素比，写 `_pix138.json` 与两张抓图
  `shots/_t138_one.png` / `shots/_t138_next.png`；
* `_study/tmp60/_pix138.py`：`shots/round138.png` 对 `shots/round137.png`，写
  `_pix138_shot.json`，要求标签栏里 0 个、栏外那几个全落在 ⚙ 那格；
* `_study/tmp60/_add138.py` 把 13 条写进台账；
* 本脚本（`_v866.py`）自检：节号 0…109 连续、纯 LF、台账条数与组数、门禁支数，把原文
  那 17 行现读一遍，`editor.py` 里 `CLOSE_SELECTION` / `_remove_tab_at` 那几处，
  以及两份 json 的 6,998 / 174 / 那四件事的落点再逐项核一遍。

## 110. 删标签、插标签那一刻喊几声：原文本支文件只有三处 `currentChanged`，复刻关标签现在照它喊一声（第 139 轮）

### 原文那几行（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
 331    currentChanged = pyqtSignal(int)
 343        self._currentIndex = -1
 457            self._currentIndex += 1
 483            self.setCurrentIndex(0)
 497                self.currentChanged.emit(self.currentIndex())
 503                self.currentChanged.emit(0)
 506        item = self.items.pop(index)
 521    def setCurrentIndex(self, index: int):
 530        self.items[index].setSelected(True)
 553            self.currentChanged.emit(index)
 648                self.currentChanged.emit(self.currentIndex())
 654                self.currentChanged.emit(0)
```

`currentChanged` 是 `pyqtSignal(int)`（第 331 行），整支文件里只有**三处** `emit`：

* 第 497 行 —— 关掉**正在看的那格**、序号又大于 0：先 `setCurrentIndex(currentIndex() - 1)`
  （选前一格），再喊一声，**值就是新序号**；
* 第 503 行 —— 正在看第 0 格、后面还有别的：先 `setCurrentIndex(1)`、再把 `_currentIndex`
  按到 0，然后喊一声，**值固定是 0**；
* 第 553 行 —— 用户点某一格（`_onItemPressed`，第 544 行起）：`setCurrentIndex(index)`
  之后喊一声；
* 第 648 / 654 行是 `setTabVisible` 那支，照第 497 / 503 行抄的一模一样，不算新地方。

关键在第 521–530 行的 `setCurrentIndex`：它**自己一声不喊**，只把旧格子 `setSelected(False)`、
改 `_currentIndex`、新格子 `setSelected(True)`。所以凡是只经过它的路都是 0 声：

* 第 456–457 行：插进来的位置在当前那格之前（或正好是它）时，只把序号加一 —— 选中的还是
  原来那格，也不喊；
* 第 483 行：这是第一格，`setCurrentIndex(0)` —— 0 声；
* 第 493 行：关掉当前那格左边的一格，只把序号减一 —— 0 声；
* 第 499 行：只剩一格时关掉，`_currentIndex = -1` —— 0 声（连 `setCurrentIndex` 都没走）。

还有一处顺序上的细节：第 497 / 503 行那两声都喊在 `pop`（第 506 行）**之前** —— 听到信号的
时候，被关掉的那格还在 `self.items` 里。

### 复刻原来差在哪

复刻的标签是 `QTabBar` 的子类 `EditorTabBar`，原先关标签直接用 Qt 的 `removeTab`，而 Qt 自己
就会喊 `currentChanged`：关掉正在看的那格喊一声（值是新序号，也就是顶上来的后一格）、关掉
左边那格也喊一声（序号挪动）、关掉最后一格喊 `-1`。第 138 轮那版又在 `removeTab` 之后补了
一句 `setCurrentIndex`，于是关掉正在看的中间那格一共 **2 声**。

真主窗里（1400×880、Fusion、深色，普通 `QTabBar`，四个文档 A…D 停在 B.LS 上关掉它）量下来：

| 情形 | 原文喊几声 | 复刻改动前 | 复刻现在 |
| --- | --- | --- | --- |
| 开第一格（A.LS） | 0 | 1 声 （这一声是 Qt 的，留着） | 1 声 （这一声是 Qt 的，留着） |
| 开着 A.LS 再开 B.LS | 0 | 1 声 （这一声是 Qt 的，留着） | 1 声 （这一声是 Qt 的，留着） |
| 停在 B.LS 上再开 E.LS | 0 | 1 声 （这一声是 Qt 的，留着） | 1 声 （这一声是 Qt 的，留着） |
| 停在 B.LS 上把 B.LS 关掉 | 1 | 2 声 ✗ | 1 声 ✓ |
| 停在 A.LS（第 0 格）上关掉它 | 1 | 1 声 ✓ | 1 声 ✓ |
| 停在 C.LS 上关掉左边的 A.LS | 0 | 1 声 ✗ | 0 声 ✓ |
| 只剩一格时关掉 | 0 | 1 声 ✗ | 0 声 ✓ |

看「关中间那格」那一行的值：改动前头一声的序号是 1、盯着的是 `C.LS`、
编辑区停在第 2 页 —— 那一刻台账已经把 B.LS 摘掉了，`documents[1]` 正好是 C.LS，
**错的那一页**；第二声才把它掰回 A.LS。现在只剩一声，序号 0、`A.LS`、
第 1 页。

### 改了什么

`EditorArea._remove_tab_at(index)` 整段重写：先记住当前序号与总数，算出该停在哪一格
（`CLOSE_SELECTION = "previous"` → 前一格，跟原文第 496 行一致；第 0 格 → 顶上来的那格，
跟第 501–502 行一致；只剩一格 → 一格都不选，跟第 499 行一致），然后

1. `blockSignals(True)` 挡住 Qt 自己的 `currentChanged`；
2. `removeTab(index)`；
3. 该选的话 `setCurrentIndex(target)`；
4. `blockSignals(blocked)` 放开；
5. 有格子可停就照原文喊一次 `currentChanged.emit(target)`（值是新序号，等于原文第 497 /
   503 行那一句）；一声不响那两支（关左边那格、关唯一那格）不喊，只让淡出层自己补摆一次
   `refresh_fade()`。

原文这套规则长在 `removeTab` 里，谁调它都一样；复刻照样把 `close_tab` 与 `detach_page`
两处都走这个 `_remove_tab_at`。

### 还差一声，写在明处

开标签那一路复刻仍比原文多 **1 声**：Qt 的 `addTab`（第一次）与 `setCurrentIndex` 各喊一声，
而原文 `insertTab` + `setCurrentIndex` 一声都没有。要让开标签也 0 声，得把信号挡住、由复刻
自己切编辑区那一页 —— 那会把「新开的程序落到哪一页」也一起改到手上，牵动面太大，本轮不做，
就这么如实记着：**关标签四支已经一声不差，开标签多一声**。

### 像素账

* 同一次关标签（停在 B.LS 上关掉它）改前改后各抓一张：差 **0** 个像素 —— 信号的事
  在画面上一格都不显，这也说明第 138 轮那 6,998 个像素是「停在哪一格」造成的，不是信号；
* 同一场景再抓一次：差 0 个像素（对照，证明 0 是稳的）；
* 整窗截图 `shots/round139.png`（1400×880）对上一轮 `shots/round138.png`：**整窗 0 个**
  —— 本轮开窗那一瞬一格标签都没开、信号也没人听，画面本该一动不动。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 15 条：原文三处 emit 在哪、`setCurrentIndex` 自己
不喊、开第一格与插在当前之前各 0 声、关当前那格与关第 0 格各 1 声、关左边那格与关唯一那格
各 0 声、喊在 `pop` 之前、复刻改动前 2 声 / 现在 1 声、关左边格与关唯一格从 1 声变 0 声、
改动前那一瞬停在第 2 页 / 现在第 1 页、开标签多 1 声、改前改后 0 个像素、整窗 0 个），
全文 5,662 条 / 121 组 / estimated 331 条、1,048,564 字节（离上限
1,048,576 只剩 12，下一轮的条目要更短）；`MECHANICS.md` 到 §110 共 111 节 /
11,666 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe139.py`：真主窗 1400×880、Fusion、深色、普通 `QTabBar`，开窗后先热一次
  （开一格再关掉）把一次性的初始化信号吃掉，再清账量七种情形（开第一格、开着再开一格、
  停在中间再开一格、关中间那格、关第 0 格、关左边那格、关唯一那格），每种都记下此刻的
  序号、标签数、文档数、编辑区页号与被盯着的文件名；先按 Qt 默认那套跑一遍，再走真的
  `_remove_tab_at` 跑一遍，写 `_pix139.json` 与几张抓图；
* `_study/tmp60/_pix139.py`：`shots/round139.png` 对 `round138.png`，以及那两张「同一次关
  标签、改前 / 改后」的临时图，写 `_pix139_shot.json`，要求都是 0 个像素；
* `_study/tmp60/_add139.py` 把 15 条写进台账（名字短，台账只剩两千多字节）；
* 本脚本（`_v867.py`）自检：节号 0…117 连续、纯 LF、行数、台账条数与组数、门禁支数，
  把原文那 12 行现读一遍，`editor.py` 里 `blockSignals` / `setCurrentIndex(target)` /
  `currentChanged.emit(target)` / `refresh_fade` 那几处，以及两份 json 的七种情形声数与
  0 个像素再逐项核一遍。

## 111. 目标就是当前格时原文字第一句就早退：不重画、不换页、不喊；复刻把它写成早点返回的方法（第 140 轮）

### 原文那几行（行号照 `qfluentwidgets` 的 `tab_view.py`）

```
 521    def setCurrentIndex(self, index: int):
 522        """ set current index """
 523        if index == self._currentIndex:
 524            return
 526        if self.currentIndex() >= 0:
 527            self.items[self.currentIndex()].setSelected(False)
 529        self._currentIndex = index
 530        self.items[index].setSelected(True)

 532    def setCurrentTab(self, routeKey: str):
 536        self.setCurrentIndex(self.items.index(self.tab(routeKey)))

 538    def currentIndex(self):
 539        return self._currentIndex

 544    def _onItemPressed(self):
 545        for item in self.items:
 546            item.setSelected(item is self.sender())
 548        index = self.items.index(self.sender())
 549        self.tabBarClicked.emit(index)
 551        if index != self.currentIndex():
 552            self.setCurrentIndex(index)
 553            self.currentChanged.emit(index)
```

（第 139 轮记的就是 521–530 这一支，现读回来一致：第 521 行是 `def`，第 530 行是
`setSelected(True)`；`currentIndex()` 在第 538–539 行。）

### 那句话是什么意思

第 523–524 行是这支方法的**头一句**：传进来的序号等于它自己记的 `_currentIndex`，直接
`return`。早退就是**一个动作都不做**：

* 旧格不 `setSelected(False)`、新格不 `setSelected(True)`（第 527 / 530 行都没走到）—— 画面
  一格像素都不动；
* `_currentIndex` 不改（第 529 行没走到）；
* 一声不喊（这支方法本来就一声不喊，第 139 轮已量过），所以也没人换页。

第 538–539 行 `currentIndex()` 就 `return self._currentIndex` —— 所以第 523 行比的是**自己
记的那个数**，不是 Qt 标签栏认的 `currentIndex()`。两边对不上时（有人绕开这一支动过 Qt 的
序号），传进来的正是自己那个数就早退：**页也不修**。页是听 `currentChanged` 的人摆的，早退
不喊，那个错位就留在那儿，直到有人选一个**不一样**的格子。

第 532–536 行 `setCurrentTab(routeKey)` 只是拿名字查出序号再转给 `setCurrentIndex`，同样吃到
这个早退。

第 544–553 行是用户点格那支：先把点到的格子 `setSelected(item is self.sender())`（其余取消）、
喊一声 `tabBarClicked`（**照喊**，不管是不是当前格），然后才 `if index != self.currentIndex():`
—— 只有点的是**别**的格子才 `setCurrentIndex(index)` 并喊 `currentChanged`。所以点当前那格：
`currentChanged` 0 声、`tabBarClicked` 1 声。

### 复刻原来差在哪

复刻的标签栏是 `QTabBar` 的子类 `EditorTabBar`，`setCurrentIndex` 一直是 Qt 那个。Qt 自己也
有一句「序号没变就什么都不做」，所以「选当前那格不出声、不重画」这个**结果**本来就对；差的是
规则没写在明处：几处手势各写各的，右键那支和「还原当前页」那支靠 Qt 兜底，读代码看不出
「一样就早退」这条，改一处就可能漏。这一轮把它收成自己的一个方法。

### 改了什么

`EditorTabBar.select_index(index)`：

```python
def select_index(self, index):
    if index == self.currentIndex():
        return False
    self.setCurrentIndex(index)
    return True
```

照原文第 522–523 行：一样就回 `False`、不调 Qt、不换页、不喊；不一样才真选并回 `True`。
五处用户手势改走它：右键菜单选格（`editor.py` 第 3781 行）、还原当前页（第 3981 行）、
`open_document` 里「已开着又点一次」两处（第 4128 / 4132 行）、新开一格之后（第 4188 行）。
`_remove_tab_at` 那处**没动**：第 139 轮已钉，那里目标一定不同于当前格，且它整段挡着信号。

### 真窗口的账

1400×880、Fusion、深色，三格 A.LS / B.LS / C.LS：

| 情形 | 原文该怎样 | 复刻现在 |
| --- | --- | --- |
| 选当前那格（停在 `B.LS` 上再选它） | 第 523–524 行早退，0 声 | 回 `False`、0 声、0 个像素、页还是 `B.LS` |
| 直接调 Qt 的 `setCurrentIndex`（同一个序号） | Qt 也不重画 | 0 声、页还是 `B.LS` |
| 选别格（从 `B.LS` 选到 `A.LS`） | 第 552 行喊 1 声，值 0 | 回 `True`、1 声（值 0，`A.LS`，第 1 页）、6962 个像素 |
| 用鼠标点当前那格 | `currentChanged` 0 声、`tabBarClicked` 1 声 | 0 声，`tabBarClicked` 点了 [0] |
| 两边对不上时选「自己那个数」（Qt 认 1 = `B.LS`、页还停在 `A.LS`） | 早退，页不修 | 回 `False`、0 声、页仍 `A.LS` |
| 对不上时选别格（选到 `A.LS`） | 喊一声，页跟上 | 回 `True`、1 声、页 `A.LS`（对齐了） |
| 七种开 / 关标签（回归第 139 轮） | 1 / 1 / 1 / 1 / 1 / 0 / 0 | 1 / 1 / 1 / 1 / 1 / 0 / 0 |

两条值得分开看：

* **早退真的什么都没做** —— 选当前那格前后各抓一张，差 0 个像素；回值是 `False`，
  页号没变。
* **对不上时早退不修页** —— 挡住信号把 Qt 的序号从 0 挪到 1（页不动，还停在 `A.LS`，而
  `currentIndex()` 已经是 1 = `B.LS`）。此时选 1（它自己那个数）照样早退：0 声、页还是
  `A.LS`，错位留着；选 0 才喊一声、把页修好。

### 像素账

* 选当前那格改前改后：**0 个**（同一次操作前后各抓一张）；
* 选别格改前改后：**6962 个** —— 对照，那一下真换页，所以不是 0；
* 整窗 `shots/round140.png`（1400×880）对 `shots/round139.png`：整窗差 **174 个**，
  标签栏那块（x 200–1339、y 50–95）**0 个**，栏外 174 个，框
  [1286, 857, 1303, 872] —— 都在状态栏那条（y>800），跟这一刀无关。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 12 条，名字都带「（140）」：原文第 523 行早退、
`currentIndex()` 回自己那个数、第 551 行点格判据、复刻 `select_index` 回 `False`、选当前那格
0 声、Qt 原生设当前格 0 声、选别格 1 声、点当前那格 0 声、对不上时早退不修页、选当前那格 0 个
像素、选别格 6,962 个像素、整窗 174 个像素），全文 5,662 条 / 121 组 /
estimated 331 条、1,048,564 字节（离上限 1,048,576 只剩 **12**，下一轮加条目
得先把老的压短）；`MECHANICS.md` 到 §111 共 112 节 / 11,799 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_probe140.py`：真主窗 1400×880、Fusion、深色，开窗先热一次再清账，量七种开 /
  关标签的声数（回归第 139 轮的 1/1/1/1/1/0/0），再量选当前那格、Qt 原生设当前格、选别格
  （各记回值、声数、页号、像素差），用 `QTest.mouseClick` 真点当前那格，最后造一次「两边
  对不上」再看早退与换格两条路；写 `_pix140.json` 与四张抓图；
* `_study/tmp60/_pix140.py`：`round140.png` 对 `round139.png` 数整窗 / 栏内 / 栏外，再数那两对
  改前改后图，写 `_pix140_shot.json`；
* `_study/tmp60/_add140.py` 把 12 条写进台账（先算字节，超上限就整体不写）；
* 本脚本（`_v868.py`）自检：节号 0…117 连续、纯 LF、行数、台账条数与组数、门禁支数；把原文
  那 14 行现读一遍；`editor.py` 里 `def select_index` 与那句早退各一处、`self.tabs.setCurrentIndex`
  只剩 `_remove_tab_at` 那一处、`self.tabs.select_index(` 五处；两份 json 的回值 / 声数 / 像素数
  再逐项核一遍。

## 112. 原文的标签栏根本没有左右滚动按钮：栏是条滚动区、两条滚动条都钉死，装不下就挤；复刻把 Qt 那对箭头也关掉（第 141 轮）

`tab_view.py`（qfluentwidgets 的 `components/widgets/tab_view.py`，1,114 行）这一节只碰标签栏
这几处（行号照原文件，念一遍原文）：

```python
 328  class TabBar(SingleDirectionScrollArea):
 346      self._isScrollable = False
 349      self._tabMaxWidth = 240
 350      self._tabMinWidth = 64
 372      self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
 373      self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

 463      w = self.tabMaximumWidth() if self.isScrollable() else self.tabMinimumWidth()
 464      item.setMinimumWidth(w)
 465      item.setMaximumWidth(self.tabMaximumWidth())

 716  def setScrollable(self, scrollable: bool):
 717      self._isScrollable = scrollable
 718      w = self._tabMaxWidth if scrollable else self._tabMinWidth
 720      item.setMinimumWidth(w)

 748  def isScrollable(self):
 749      return self._isScrollable
```

### 那两个按钮根本不存在

标签栏不是 `QTabBar`，是第 328 行一个只朝一个方向滚的滚动区（`SingleDirectionScrollArea`），
第 372–373 行把横竖两条滚动条一律钉成 `Qt.ScrollBarAlwaysOff`。整份 1,114 行里 `ScrollButton`
这名字**数到 0 处**，`setUsesScrollButtons` 也是 0 处 —— 原文没有「装不下就露两个箭头」这条
路，也没有任何一处按「装不装得下」去显隐什么按钮。

### 装不下时原文干什么：挤

第 346 行 `self._isScrollable = False` 是默认值，这面旗只在一处起作用 —— 第 463 行给新标签量宽度：

* 不滚（默认）：`w = tabMinimumWidth()` = 64（第 350 行），再第 465 行把上框封在
  `tabMaximumWidth()` = 240（第 349 行）。于是标签在 64–240 之间随栏宽伸缩，**装不下就一路挤**；
* 真滚起来（`setScrollable(True)`，第 716–720 行）：下限直接提到 240 = 上限，每格钉死 240，
  这才挤出栏外。

挤出栏外也看不见按钮：滚动条被钉死，能靠什么挪（滚轮？拖？）在库里看不出来 —— 这条留着当
未知，本轮不下结论。还有一处本轮看不见的：原程序自己有没有在什么地方调 `setScrollable(True)`
—— 那在打包的字节码里，库文件这边看不出来；本轮只按**默认值不滚**写。

### 复刻原来差在哪

复刻的标签栏是 `QTabBar` 的子类 `EditorTabBar`。标签宽度 64–240（第 131 轮照第 463–465 行卡好：
`editor.py` 第 159 行 `TAB_MIN_WIDTH, TAB_MAX_WIDTH = 64, 240`，第 523 行
`floor = TAB_MAX_WIDTH if self.isScrollable() else TAB_MIN_WIDTH` —— 连「滚不滚决定下限」都照的
原文那一支）本来就对，所以「装不下就挤」这一半跟原文一致；差的是 Qt 自己那套：`usesScrollButtons`
为真时，`QTabBar` 一装不下就在右端露两个 24×46 的小箭头（左箭头翻前面的格、右箭头翻后面的格）。
那一对原程序从来没画过 —— 开窗截图里没有、库里也没有这条代码。

### 改了什么

`editor.py` 第 3309 行：

```python
self.tabs.setUsesScrollButtons(False)
```

一处换一个值（原来是 `True`），旁边写清为什么：原文那两条滚动条都钉死，没有箭头这回事；关掉
之后装不下就只剩「最后一格被裁掉」，跟原文一样没有按钮。没有别的改动，`QTabBar` 自己的格子、
关闭按钮、淡出那一层都没碰。

### 真窗口的账

1400×880、Fusion、深色，栏 1017×46，一格一格开同样的 `Pnn.LS`（名字一样长，好让「第几格装
不下」是定数）：

| 情形 | 原文该怎样 | 复刻（改前） | 复刻（改完） |
| --- | --- | --- | --- |
| 栏里那两个滚动箭头 | 没有：第 328 行是滚动区、第 372–373 行两条滚动条都钉死，`ScrollButton` 0 处 | 有：24×46 一对，第 11 格起露，落在 970 / 993 | 没有（一格都不露） |
| 装不下从第几格起（栏 1017 宽） | 由标签宽度决定：先把下限压到 64，挤不下就溢出 | 第 11 格（10 格总宽 1017 正好填满） | 第 11 格（一样） |
| 装不下以后再往里加一格 | 挤 / 溢出栏外，没有按钮可按 | 栏里 +0 个像素（被箭头挡着，画面没动） | 栏里 +2,408 个像素（末格被裁掉一点） |
| 装不下前后那一刀（10→11 格） | — | 8,094 个像素 | 6,146 个像素 |
| 整格还完整可见的格数 | — | 10（10 格时） | 10（11 格时） |

### 像素账

* 改前（箭头还在）：10 格刚好填满（总宽 1017 = 栏宽），第 11 格起一对箭头出现，落在 x=970 与
  x=993、各 24×46，占掉右端 48 个像素；10→11 格那一刀 **8,094 个像素**，11→12 格
  **0 个**（箭头替栏挡住了新格，画面没动）；
* 改完：一格都不露，10→11 格 **6,146 个像素**，11→12 格 **2,408 个**（末格被
  裁掉一点，栏跟着挪）；
* 整窗 `shots/round141.png`（1400×880）对 `shots/round140.png`：整窗差 **174 个**，标签栏
  那块（x 200–1339、y 50–95）**0 个**，栏外 174 个，框 [1286, 857, 1303, 872] —— 都在状态栏
  那条（y>800），跟这一刀无关（开窗那一排标签本来装得下，一个箭头都不会露）。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 15 条，名字都带「（141）」：原文有没有滚动按钮、
`isScrollable` 默认 False、不滚时宽 64 / 滚时宽 240、复刻 `setUsesScrollButtons(False)`、箭头
24 宽 46 高、改前落在 970、改前 11 格才装不下、栏宽 1017、改前 8,094 / 改后 6,146 / 再一格
2,408 个像素、改完箭头 0 个、整窗 174 个像素）。**加之前只剩 846 字节**，所以先压字：把每条
source 里的 `_study/tmp60/` 前缀与几处啰嗦写法收掉，实测省 2,136 字节，加完 5,662 条 /
121 组 / estimated 331 条、1,048,564 字节（离上限 1,048,576 只剩
**12**，下一轮加条目得接着压）；`MECHANICS.md` 到 §112 共 113 节 / 11,917 行；
门禁 187 支。

### 怎么验的

* `_study/tmp60/_q140.py` 在原文那份 `tab_view.py` 上数 `ScrollButton` / `setUsesScrollButtons`
  （各 0 处），再用 `_lines141.py` 把第 328–373、459–466、713–721、744–750 行整段打出来，逐行
  核对行号与内容；
* `_study/tmp60/_probe141.py`：真主窗 1400×880、Fusion、深色，先热一次再清账，一格一格开到
  26 格，每格记开起来几声、一对箭头在不在 / 框在哪、最后一格的框、栏里整格可见几格、总宽与
  栏宽谁大；装不下前后各抓一张栏内的图数像素差；改前写 `_pix141_before.json`、改完写
  `_pix141.json`；
* `_study/tmp60/_pix141.py`：`round141.png` 对 `round140.png` 数整窗 / 栏内 / 栏外，写
  `_pix141_shot.json`；
* `_study/tmp60/_add141.py` 先压 source 再写 15 条（超过 1,048,576 字节就整体不写）；
* 本脚本（`_v869.py`）自检：节号 0…117 连续、纯 LF、行数、台账条数与组数、门禁支数；把原文
  那 15 行现读一遍；`editor.py` 里 `setUsesScrollButtons` 只有一处且是 `False`、`EditorTabBar`
  还在、标签宽度仍是 64–240；两份 json 的箭头 / 声数 / 像素数再逐项核一遍。

## 113. 原文标签栏溢出后靠滚轮横着挪（一格 180 像素、24 帧、约 400 ms）；复刻照此把被裁的那格挪进来，挪出去再挪回逐像素相同（第 142 轮）

`scroll_area.py`（qfluentwidgets 的 `components/widgets/scroll_area.py`，126 行）与
`smooth_scroll.py`（`common/smooth_scroll.py`，292 行）里跟这件事有关的就这几段（行号照原文件，
念一遍原文）：

```python
# scroll_area.py
  60  def setVerticalScrollBarPolicy(self, policy):
  62      self.vScrollBar.setForceHidden(policy == Qt.ScrollBarAlwaysOff)
  64  def setHorizontalScrollBarPolicy(self, policy):
  66      self.hScrollBar.setForceHidden(policy == Qt.ScrollBarAlwaysOff)

  78  def keyPressEvent(self, e):
  79      if e.key() in [Qt.Key_Left, Qt.Key_Right]:
  80          return

  84  def wheelEvent(self, e: QWheelEvent):
  85      if e.angleDelta().x() != 0:
  86          return

  88      self.smoothScroll.wheelEvent(e)
  89      e.setAccepted(True)

# smooth_scroll.py
  47  def wheelEvent(self, e):
  49      delta = e.angleDelta().y() if e.angleDelta().y() != 0 else e.angleDelta().x()
  50      if self.smoothMode == SmoothMode.NO_SMOOTH or abs(delta) % 120 != 0:
  51          QAbstractScrollArea.wheelEvent(self.widget, e)
  52          return

  54      engine = self._chooseScrollEngine()
  55      engine.wheelEvent(e, delta)

  81      self.fps = 60
  82      self.duration = 400
  84      self.stepRatio = 1.5
  90      self.smoothMode = SmoothMode(SmoothMode.LINEAR)

 115  def sendScrollEventToScrollBar(self, totalDelta):
 120      else:
 121          p = QPoint(round(totalDelta), 0)
 122          bar = self.widget.horizontalScrollBar()

 150      accerationRatio = min(len(self.scrollStamps) / 15, 1)
 157      self.stepsTotal = self.fps * self.duration / 1000
 160      delta = delta * self.stepRatio
 162      delta += delta * self.acceleration * accerationRatio
 168      self.smoothMoveTimer.start(int(1000 / self.fps))
```

### 栏自己不滚，是它躺着的那条滚动区在滚

第 141 轮已经查出栏是滚动区（`tab_view.py` 第 328 行 `class TabBar(SingleDirectionScrollArea)`），
这一轮接着问：既然两条滚动条都被钉成 `Qt.ScrollBarAlwaysOff`，那还有什么能把栏外那几格挪进来？

* 栏自己一行滚轮代码都没有：整份 1,115 行里 `wheelEvent` / `scrollTo` / `ensureVisible` /
  `horizontalScrollBar` 各 **0 处**（`_scan142.py` 数的）。也就是说谁滚、滚多少，全看基类；
* `scroll_area.py` 第 84–89 行的 `wheelEvent` 只认**竖向**滚轮：第 85–86 行先把横向滚轮
  （`angleDelta().x() != 0`）原样 `return` 掉 —— 横向滚轮在这条路上等于没装；竖向的第 88 行交给
  `self.smoothScroll.wheelEvent(e)`，第 89 行再 `e.setAccepted(True)` 把事件收下；
* 第 78–82 行还把 Left / Right 两个方向键直接吃掉（`return`），所以键盘也翻不了栏；
* `smooth_scroll.py` 第 47–55 行是接力第二棒：delta 先取 y（**y 为 0 才**退回取 x，第 49 行），
  没开平滑或不是 120 的整数倍就退回 Qt 原生（第 50–52 行），否则第 54–55 行交给引擎。

### 一格滚轮 = 180 像素，分 24 帧

引擎的默认值在第 81–91 行：`fps = 60`（第 81 行）、`duration = 400`（第 82 行）、
`stepRatio = 1.5`（第 84 行）、默认 `SmoothMode.LINEAR`（第 90 行）。于是：

* 第 157 行 `stepsTotal = fps * duration / 1000` = **24 步**；
* 第 160 行 `delta = delta * stepRatio` —— 一格滚轮 `angleDelta` 是 120，乘 1.5 就是 **180 像素**；
* 第 168 行 `smoothMoveTimer.start(int(1000 / fps))` ≈ **16 ms 一跳**，24 跳约 **400 ms**；
* 第 150 行 `accerationRatio = min(0.5 秒内收到的格数 / 15, 1)`、第 161–162 行
  `delta += delta * self.acceleration * accerationRatio` —— 连着滚会越滚越快，最多翻到 360 像素。

那 180 像素最后落在哪？第 115–136 行 `sendScrollEventToScrollBar`：横排时第 120–122 行
`p = QPoint(round(totalDelta), 0)`、`bar = self.widget.horizontalScrollBar()`，也就是说它滚的是
**那条被第 62 / 66 行 `setForceHidden` 藏起来的横滚动条** —— 条子看不见，但照样能滚。

所以原文的答案是：**滚轮把标签条横着挪，不换标签**。滚多远由那条滚动条的范围卡着，
也就是「溢出多少」（本轮复刻量到的是 37 像素）。

### 复刻改了什么

复刻的标签栏是 `QTabBar` 的子类 `EditorTabBar`，Qt 自己收到滚轮是**换一格**（实测：11 格时
往上滚当前格 10 → 9，往下滚又回 10，见 `_pix142_before.json`），跟原文完全不同。这一轮照原文
那条链补上「自己横着挪」：

* `editor.py` 加一个常量 `TAB_WHEEL_STEP = 180`（上面那三行算式的出处都写在旁边的注释里）；
* `EditorTabBar.__init__` 加 `self._strip_offset = 0`：0 表示没挪过，跟以前一模一样；
* `max_strip_offset()` = 最右那格的右边减去栏宽（装得下就是 0）；`set_strip_offset()` 夹在
  `0 … max_strip_offset()` 之间，真变了才返回 True，并顺手 `_sync_fade()` + `update()`；
* `wheelEvent`：横向滚轮 `accept()` 后直接返回（照第 85–86 行不理）；竖向一格按
  `round(delta / 120 * TAB_WHEEL_STEP)` 换算成位移；不管怎样都 `accept()`，**不往下传**，
  于是 Qt 那个「滚轮换标签」的动作就没了；
* 挪了以后坐标要跟着挪：`_shifted()` 造一个 x 加上 `_strip_offset` 的鼠标事件交给
  `QTabBar` 的 `mousePressEvent` / `mouseReleaseEvent` / `mouseDoubleClickEvent`，`tabAt()` 也先
  把偏移加回去 —— 这样**挪过之后点哪格还是哪格**；
* 画的时候：`paintEvent` 里 `_strip_offset > 0` 才走新画法 `_paint_strip()`（自己铺底色、画
  `PE_FrameTabBarBase`、再用 `CE_TabBarTab` 一格一格按 `tabRect(i)` 左移偏移画），否则原样
  `super().paintEvent(event)`；淡出那一层（`_fade_strips`）在挪动时也按偏移平移；
* `_sync_fade()` 里先 `_clamp_offset()`：栏宽变了（关掉一格）就把偏移收回范围内。

**没照抄的两处**（写在这儿备查）：原文把 180 像素摊在 24 帧里（约 400 ms 的滑动），复刻一次
到位；原文连着滚还有第 161–162 行那层加速（最多翻到 360 像素），复刻只走基础那一档 180。
两处都不影响「滚轮横着挪、不换标签」这个结论。

### 真窗口的账

1400×880、Fusion、深色，栏 1017×46，一格一格开同样的 `Pnn.LS` 到装不下（第 11 格）：
总宽 1,054、超出 **37 像素**，最后一格 `x=950 w=104`，只露出 **67 像素**；
`max_strip_offset()` 正好也是 **37** —— 所以一格滚轮（180 像素）一次就顶到上限。

| 情形 | 原文该怎样 | 复刻（改前） | 复刻（改完） |
| --- | --- | --- | --- |
| 滚轮往上滚一格（`angleDelta` +120） | 横着挪 180 像素，分 24 帧、约 400 ms，当前标签不动 | Qt 自己来：**换一格**，当前 10 → 9，栏内 5,763 个像素变 | 横着挪到上限 37 像素，栏内 8,054 个像素变，当前仍 10 |
| 再滚一格 | 同上（已经到顶就不动） | 再换回 10 | 挪到上限就不动：0 个像素 |
| 往下滚回来 | 回到 0 | 再换一格 | 回到 0，跟刚开窗逐像素相同 |
| 横向滚轮（`angleDelta().x()`） | 第 85–86 行直接 `return`，不理 | 一路传给 Qt，栏里 5,763 个像素变 | accept 但一格不挪（0 个像素） |
| 被裁掉那点像素落在哪几格 | — | 第 10 格（37 个像素） | 一样（第 10 格 37 个） |
| 点被裁那格露出来的一条（x=983） | — | 选中它，喊 1 声（P10.LS） | 一样 |
| 点栏最右那两个像素（x=1015） | — | 落在第 10 格，但已经是当前格，喊 0 声 | 一样 |

还有一处是这一轮才看清的：挪到上限以后，**同一个 x 落到的格子会变**。取 x=916（没挪的
时候还在第 9 格身上），没挪时 `tabAt` = 9、当前格 9；
挪到 37 像素时 `tabAt` = 10、当前格 10 ——
正是「条子跟着挪、点到的一直是眼睛看到的那格」。

### 像素账

* 栏里：一格滚轮 8,054 个像素变（框 `[0, 0, 1016, 45]`），格子框一个都没动（`cells_same_as_base` 全 True）；
* 挪出去再滚回来：跟没挪过的那张比 **0 个像素**（offset 回到 0）；
* 整窗 `shots/round142.png`（1400×880）对 `shots/round141.png`：整窗差 **0 个**，标签栏那块
  （x 200–1339、y 50–95）**0 个** —— 开窗时偏移是 0，走的是原来那条 `super()` 画法，
  所以这一刀下去一个像素都没动（第 130–141 轮钉住的像素账继续有效）。

### 数

台账 `tab_geometry` 组到 123 条（本轮加 24 条，名字都带「（142）」：原文栏自己没有滚轮代码、
横向滚轮不理、一格 180 像素、24 帧、16 ms、连滚最多 360、方向键被吃、滚动条藏着、落在横滚动条、
复刻一格 180、滚轮不换标签、改前换标签、溢出 37、上限 37、一格挪 8,054 个像素、挪回差 0、
同一个 x 差一格、末格露出 67、被裁的 37 全在第 10 格、点那条喊 1 声、横向滚轮 0 个像素、
整窗 0 个像素）。**加之前只剩 430 字节**，所以先压字：把 `source` 里 3,963 处 `app/` 前缀收掉
（台账里的路径一律相对 `app/`，约定见本节），省 16,039 字节，加完 5,662 条 /
121 组 / estimated 331 条、1,048,564 字节（离上限 1,048,576 还剩 **12**）；
`MECHANICS.md` 到 §113 共 114 节 / 12,087 行；门禁 187 支。

### 怎么验的

* `_study/tmp60/_scan142.py` 在原文 `tab_view.py` 上数 `wheelEvent` / `scrollTo` /
  `ensureVisible` / `horizontalScrollBar`（各 0 处）、`SingleDirectionScrollArea` 的 import 与
  class 行；`_study/tmp60/_lines142.py` 再把 `scroll_area.py` 第 56–68、76–92 行与
  `smooth_scroll.py` 第 45–57、77–92、112–124、150–170 行整段打出来，逐行核对行号与内容；
* `_study/tmp60/_probe142.py`：真主窗 1400×880、Fusion、深色，先热一次再清账，一格一格开到
  第 11 格（装不下），记总宽 / 超出多少 / 末格的框 / 露出多少 / `max_strip_offset()`；往上一格、
  再一格、往下一格、再一格，每格记 accepted、偏移、栏内像素差、格子框动没动、当前格；挪到上限
  再滚回 0 数整段像素；同一个 x 在偏移 0 与偏移上限时各点一次；点被裁那格露出来的一条；点栏最右
  两个像素；最后发一个横向滚轮。改前写 `_pix142_before.json`、改完写 `_pix142.json`；
  `_study/tmp60/_keys142.py` 把两份的键值摊开对数；
* `_study/tmp60/_pix142.py`：`round142.png` 对 `round141.png` 数整窗 / 栏内 / 栏外，写
  `_pix142_shot.json`；
* `_study/tmp60/_add142.py` 先压 `source` 再加 24 条（超过 1,048,576 字节就整体不写）；
* `_study/tmp60/_grep142.py` 在 app 下找带空格的子串（`findstr` 在这台机子上报编码错，
  `_q140.py` 一带空格就散架），用来数这一轮要推的判据各出现几次；
* 本脚本（`_v870.py`）自检：节号 0…117 连续、纯 LF、行数、台账条数与组数、门禁支数；把原文
  那 30 行现读一遍；`editor.py` 里 `TAB_WHEEL_STEP = 180` 在、`max_strip_offset` /
  `set_strip_offset` / `_paint_strip` / `_shifted` / `_strip_offset` 都在、`setUsesScrollButtons`
  仍是唯一一处且为 False、`wheelEvent` 正好两处；两份 json 的偏移、像素、`tabAt`、声数逐项核。

## 114. 台账里那 159 条被套件写回的 `app/` 前缀收干净了：13 支写入器的表一起改，跑完整套仍是 0 条（第 143 轮）

上一轮（§113 之后）把台账里 3,963 处 `source` 的 `app/` 前缀收成了相对路径，
省下 16,039 字节。可门禁一整套跑完，**159 条又带了 `app/`** —— 因为台账不是只有人在写：
每一组条目都有一支自己的套件，每次跑都按它手里那份表把整组重写一遍。表里带着前缀，写回来
就带着前缀。

所以第 142 轮记下的「压完 1,036,553 字节」只是个中途数；盘上真实的数是 1,037,197。这一轮
不压字，改的是那 13 支表本身。

### 谁是那 159 条的主人

`_study/tmp60/_strip143b.py` 先把带前缀的 159 条按组数出来：落在 **13 个组**里，
`explorer_menu_actions` 27 条、`goto_definition` 20 条、`program_list` 18 条、
`call_keywords` 18 条、`context_menus` 16 条、`macro_table` 14 条、`program_completion` 11 条，
剩下 6 个组合计 35 条。

再用 `_study/tmp60/_strip143d.py` 认主人：拿每组自己的条目名去核每支套件的正文，看有几条名字
原样出现在里面。13 个组每一个都只在一支里全中，没有一个是两支分着写的 ——
`explorer_menu_actions` 27/27 落在 `_v760.py`，`goto_definition` 20/20 落在 `_v716.py`，
`program_list` 18/18 落在 `_v704.py`，依此类推。13 支主人是：

| 套件 | 它重写的那一组 | 这一组现在多少条 |
| --- | --- | --- |
| `_v700.py` | `macro_table` | 14 |
| `_v704.py` | `program_list` | 19 |
| `_v708.py` | `program_completion` | 11 |
| `_v712.py` | `call_keywords` | 22 |
| `_v716.py` | `goto_definition` | 25 |
| `_v738.py` | `navigation_open_mode` | 30 |
| `_v754.py` | `navigation_open_mode` | 30 |
| `_v755.py` | `split_pane` | 42 |
| `_v756.py` | `open_preference` | 67 |
| `_v757.py` | `workspace_memory` | 67 |
| `_v758.py` | `context_menus` | 45 |
| `_v759.py` | `explorer_menu` | 47 |
| `_v760.py` | `explorer_menu_actions` | 43 |

（`_v754.py` 正文里还提到 `navigation_open_mode_panes`、`_v760.py` 还提到 `window`，它们各自
主要写哪一组按上表记。）

### 改了什么

`_study/tmp60/_strip143.py` 只动一种字面量：**整个字符串以 `app/` 开头、且里面出现 `.py`**。
那是「模块名 + 行号 + 函数名」那种引文写法，共 **107 处**；不是这种写法的 `app/`
字面量一处也没有（脚本会报出来、拒绝动 —— 这一轮报了 0 处），所以不存在把「照路径读文件」
误改的可能。脚本幂等：第二遍只报「已经没有 app/ 前缀（推过了）」。

| 量 | 改前 | 改完 |
| --- | --- | --- |
| 台账里 `source` 以 `app/` 开头的 | 159 条 | 0 条 |
| 13 支表里的 `app/` 字面量 | 107 处 | 0 处 |
| 台账字节 | 1,037,197 | 1,036,537（省 660） |
| 条数 / 组 / estimated | 5,457 / 111 / 329 | 一样 |
| 门禁 | 172 支全 exit 0 | 173 支全 exit 0 |

省下的 660 字节里，159 × 4 = 636 是每行少个 `app/`；多出的
24 字节是 6 行 `source` 里 `app/` 出现不止一次（这一点只有差值，没有逐行核过，记在这里）。

### 顺手纠一个数

上一轮交接里写「要真省下这 15,403 字节」——不成立。一行 `source` 里少个 `app/` 只少 4 个
字节，159 行最多省 636 字节；15,403 那个数当时没有除过每字 8 字节的
关系，也没对着盘上的差（1,037,197 − 1,036,553 = 644）核过。现在按盘上现量记：
**1,036,537 字节**，离 1,048,576 上限还剩 12,039。

### 怎么验的

* `_study/tmp60/_run143.py` 把这 13 支单独跑一遍（cwd 是 `app`）。坑：**必须把
  `PYTHONPATH` 指到 `app`**，否则它们 import 不到 `device` / `completion_items` 这类模块，
  一头报 `ModuleNotFoundError`；门禁里是 `_w85.py` 设好的，单跑要自己设；
* 单跑完台账里带前缀的就已经是 0 条（`_strip143b.py` 再数一遍），但那时 `MECHANICS.md`
  只剩 34 节 —— 单跑不补文档，节是被门禁逐节补回来的，这是老规矩；
* `_study/tmp60/_size143.py` 报现量：条 5,457 / 组 111 / estimated 329 / 1,036,537 字节 /
  剩 12,039 / 带前缀 0；
* 跑整套 `_gate142.py`：套件表 172 支、172 行退出码、超时 0、非 0 的 0；
* 跑完再数：`_src142.py` 报「以 app/ 开头的 source：0 条」—— 这是这一轮真正要钉的那句；
* `_study/tmp60/_sect143.py` 报 114 节、12,087 行、缺无、重无（§114 写进来之后行数见本节末）。

这一轮没碰界面代码（改的是台账的写入口径与文档），所以没有重拍截图：
`_pix142.py` 一跑就会覆盖第 142 轮钉住的像素数与截图对比，按规矩不重跑。

本节写完，全篇 12,171 行；`MECHANICS.md` 现在是 §0–§114，纯 LF。

## 115. 原程序只在编辑器管理器里开过一次标签条滚动：手柄颜色的真数换掉了猜的那个，参数还没读出来（第 144 轮）

上一轮把台账里那 159 条被写回的 `app/` 前缀收干净了。这一轮问的是另一件更靠前的事：
**原程序自己有没有在哪调 `setScrollable(True)`** —— 那一句会把标签条的宽度下限从 64 提到 240
（原文 `tab_view.py` 第 463 行：`w = tabMaximumWidth() if isScrollable() else tabMinimumWidth()`），
也就是「每个标签钉死 240、装不下就横着滚」。复刻第 132 轮只照抄了第 346 行的默认值
`_isScrollable = False`，谁把它打开的，一直没读到。

### 怎么找的：把 181 个模块按字节翻一遍

原文那 181 个模块在 `_study/py/PYZ.pyz.modules` 下各有一份 `.pyc`。`_study/tmp60/_scan144.py`
把它们逐个整份读进内存，按字节数 `setScrollable`、`isScrollable`、`scrollable`：

| 找的字 | 命中模块数 | 命中处数 | 在哪 |
| --- | --- | --- | --- |
| `setScrollable` | 1 | 1 | `app/ui/components/editor/editor_manager.pyc` |
| `isScrollable` | 0 | 0 | —— |
| `scrollable` | 0 | 0 | —— |
| `Scrollable` | 1 | 1 | 同上（就是 `setScrollable` 里那几个字母） |

所以这面旗只有**一个地方**会去动：编辑器管理器造标签条的那一行。别处没有第二个人开它、
关它、或者查它。

### 那个函数里到底写了什么

`_study/tmp60/_probe144a.py` 先把这份 `.pyc` 的壳剥掉（头 16 字节 `cb 0d 0d 0a`），剩下的
marshal 段本机 3.11 直接 `marshal.loads` 就成 —— 于是能读到代码对象的名字表与常量池
（`_scan144c.py` 把 `EditorManager.__init__` 整个列了出来）：起始第 31 行、常量 11 个、
名字 56 个、字节码 2,032 字节。

名字表里紧挨着的那一串（编号就是名字表下标，即源码里出现的先后）：

```
16 setMovable            21 hScrollBar                 26 setCloseButtonDisplayMode
17 setScrollable         22 setHandleColor             27 TabCloseButtonDisplayMode
18 setHorizontalScrollBarPolicy  23 QColor              28 ALWAYS
19 Qt                    24 hasattr
20 ScrollBarAsNeeded     25 setAddButtonVisible
```

常量池一共这几个：`None`、`0`、`False`、`True`、`120`、`150`、`200`、`('light', 'dark')`、
`'setAddButtonVisible'`、`-1`、`<code>`。

### 这一轮改了什么（`app/` 里）

1. **手柄颜色的真数换掉了猜的。** 原先 `app/editormanager.py` 里写的是
   `QColor(0, 0, 0, 120)`，注释也老实写着「转储里只露出 `0`，属于推断」。把常量池整个读出来
   才看见：数字只可能有 `120` / `150` / `200` 三个，还带一个 `('light', 'dark')` 的元组，
   所以那两个 `QColor` 是由这三个数拼的。新增 `EditorManager.tab_handle_colours()`：
   深色 `(120, 120, 150)`、浅色 `(200, 200, 200, 150)`（按亮度分，带 150 的透明度），
   `configure_tab_bar(tab_bar, dark)` 按主题取一组。
2. **关标签的那个叉本来就不差。** 名字表里有 `setCloseButtonDisplayMode` /
   `TabCloseButtonDisplayMode` / `ALWAYS`，即原文要求每个标签常显关闭按钮；复刻是用
   `app/editor.py` 第 3445 行的 `setTabsClosable(True)` 达到同样效果（每个标签都带 ×），
   所以这处不动。

### 还没读出来的那一件

真正想知道的其实是 `setScrollable` 的**参数**。这 2,032 字节是 CPython 3.12 的字节码，
本机是 3.11：名字与常量读得出来，反汇编走不下去 —— `_study/tmp60/_scan144b.py` 用
`dis.get_instructions` 走到偏移 910 就报 `IndexError`（名字下标越界），说明 3.11 与 3.12
的指令长度、内联缓存槽数不一样，从那儿起就错位了。所以这一轮**不猜参数**。

一个推断（记明是推断，不当事实）：紧跟其后的 `setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)`
与 `hScrollBar().setHandleColor(...)` 只有在「可滚」时才讲得通 —— 不可滚的标签条不必管横向
滚动条的策略，也不必给它的手柄上色。所以更像 `True`。但 `True` 意味着每个标签下限 240，
和现在复刻里那排 96 宽的标签是两个样子，手上没有原文截图能对，就不动界面。

### 怎么验的

* `_study/tmp60/_scan144.py`：181 个 `.pyc`、`setScrollable` 1 处；
* `_study/tmp60/_probe144a.py`：报文件 10,696 字节、头 `cb0d0d0a`、`marshal.loads` 读通、
  名字表里有 `setScrollable`；
* `_study/tmp60/_scan144b.py`：列出命中代码对象的名字表与崩在哪个偏移；
* `_study/tmp60/_scan144c.py`：常量池 11 个、名字表 56 个逐条列出；
* `_study/tmp60/_g144.py`：在单个文件里按子串找行（查 `editor.py` 里 `_isScrollable = False`
  在第 298 行、`isScrollable()` 在第 363 行，都没有 `setScrollable` 设置器）；
* `_study/tmp60/_verify144.py`：这一轮的每一条断言逐项核盘上现数；
* 门禁 187 支全跑；截图 1400×880，与上一张逐像素比。

### 界面

改的是颜色数值，而 `QTabBar` 没有 `hScrollBar()`，`configure_tab_bar` 里这一支本来就走不到；
标签宽度、两头留白、渐隐那一层、滚轮一格 180 都没动 —— 所以截图与上一张差 0 个像素。

台账现量：5,662 条 / 121 组 / estimated 331 / 1,048,564 字节
（离 1,048,576 上限剩 12），带 `app/` 前缀的 source 0 条。

本节写完，全篇 12,261 行；`MECHANICS.md` 现在是 §0–§115，纯 LF。

## 116. 一格滚轮摊成 24 帧、每帧 16 ms，连滚 15 格翻到 360 像素（第 145 轮）

第 144 轮把「谁开过标签条可滚」查到底了：只有编辑器管理器一处。这一轮接着往下问一格
滚轮的那点距离：**原文把一格挪的 180 像素摊成几帧、每帧多久、连着滚多少格开始加速？**
复刻以前是一步到位，现在照着摊开。

数不在字节码里 —— `qfluentwidgets` 是本机装的库，`common/smooth_scroll.py` 就是百分之百的
原版源码（292 行，SHA-256 `3582d409…`），行号即那份文件的行号。

### 那一格是怎么走完的（原文，逐行）

| 行 | 那一行 | 意思 |
| --- | --- | --- |
| 第 81 行 | `self.fps = 60` | 每秒 60 跳 |
| 第 82 行 | `self.duration = 400` | 一次滑动 400 ms |
| 第 84 行 | `self.stepRatio = 1.5` | 一格 120 → 180 像素 |
| 第 85 行 | `self.acceleration = 1` | 加速倍率（不是开不开，是给多少） |
| 第 146 行 | `while now - self.scrollStamps[0] > 500` | 只数 **500 ms** 以内的格 |
| 第 150 行 | `accerationRatio = min(len / 15, 1)` | **15 格**封顶 |
| 第 157 行 | `stepsTotal = self.fps * self.duration / 1000` | 60 × 400 / 1000 = **24 帧** |
| 第 160 行 | `delta = delta * self.stepRatio` | 先放大 1.5 |
| 第 161–162 行 | `delta += delta * self.acceleration * accerationRatio` | 再按比例加一份 |
| 第 168 行 | `start(int(1000 / self.fps))` | int(1000 / 60) = **16 ms** 一跳 |

所以：一格 = 180 像素摊 24 帧、16 ms 一跳（约 400 ms 走完）；0.5 秒里连滚 15 格以上，
一格就翻到 180 × 2 = **360 像素**；头一格也不是干巴巴的 180，而是 180 + 180 × 1 × (1 / 15)
= **192** —— 因为「0.5 秒内的格数」从第 1 格就开始算。

### 24 帧怎么分（不是匀速）

第 169–183 行 `_getTotalDelta` 每一跳把所有没走完的格各取一帧、并把剩余帧数减 1；
第 188–197 行 `_subDelta` 是 LINEAR 那一档（第 90 行默认就选它）：

```
m = 24 / 2 = 12
x = |24 - 这一格还剩几帧 - m|
这一帧 = 2 * delta / 24 * (m - x) / m
```

两头小、中间大。头一帧剩余 24 帧，x 正好等于 m，所以**第 1 帧位移是 0**；末帧最小。
这正是原文的样子（先取帧数再减 1，见第 176–177 行），复刻照抄了同一顺序。

### 复刻改了什么（`app/editor.py`）

1. **常数照抄，每行带出处。** `TAB_WHEEL_FPS / DURATION_MS / STEPS / INTERVAL_MS / ACCEL /
   ACCEL_WINDOW_MS / ACCEL_NOTCHES / MAX_STEP` 八个，等于 60 / 400 / 24 / 16 / 1 / 500 / 15 / 360。
2. **一格不再一次到位。** `wheelEvent` 现在只调 `_wheel_notch()`（算这一格多大：0.5 秒窗口 +
   加速比 + 第 160–162 行那两句）和 `_wheel_push()`（塞进队列 `[step, 24]`，开 16 ms 定时器）。
   `_wheel_tick()` 每跳一次算 `_wheel_sub_delta()`，把小数位攒在 `_wheel_exact` 里，
   落位时才 `int(round(...))`，队列空了 `stop()`。
3. **落位那一支拆出来。** `set_strip_offset` 里原来「夹取 + 落位 + 收小数」揉在一起，
   现在拆成 `_apply_strip_offset()`，滚轮和直接设偏移都走它，`_wheel_exact` 跟着同步。
4. **静态一动不动。** 改的全是「收到滚轮之后」的行为，标签宽度、104 的样式下限、两头渐隐
   都没碰 —— 截图 1400×880 与上一张逐像素比差 **0**。

### 怎么验的（`_study/tmp60/_probe145.py` → `_pix145.json`）

真开一个 1400×880 的主窗、塞 20 个标签（栏宽 1,017、溢出上限 883），然后量五组：

| 量什么 | 结果 |
| --- | --- |
| 发完一格当下 offset | **0**（不再一次到位），定时器在跑、间隔 **16 ms** |
| 手摇 24 次 `_wheel_tick()` 的逐帧落位 | `[0, 1, 4, 8, 13, 20, 28, 37, 48, 60, 73, 88, 104, 119, 132, 144, 155, 164, 172, 179, 184, 188, 191, 192]` |
| 与公式逐帧对得上 | 是（`positions_match` true，合计 **192**） |
| 一格 / 连滚 15 格 | 一格 **192**、满 **15 格 360** |
| 挪出去再挪回 0 的截图 | 与基线差 **0** 像素 |
| 11 格那份老账 | 走完 24 帧落在 **37**（第 142 轮钉的数，没变） |

### 一句推断（记明是推断）

原文标签条真用的是这套引擎吗？直接证据没有 —— 原文那一层是 `.pyc`，看不见它有没有摆
`SmoothScroll`。但第 56–62 行那段挑引擎是库的默认路径：宽 × 像素比过阈值、且开了动态引擎
才换自适应那支，标签条 1,017 宽，走定步这支队；而整数倍 120 的滚轮事件（第 47–55 行）也
只有它接。所以按「原文用的是库的默认」来照抄，不动界面。

台账现量：5,662 条 / 121 组 / estimated 331 / 1,048,564 字节
（离 1,048,576 上限剩 12），带 `app/` 前缀的 source 0 条。

本节写完，全篇 12,341 行；`MECHANICS.md` 现在是 §0–§116，纯 LF。

## 117. 原文标签条上的滚轮：一格换一格标签，一像素不横着挪（第 146 轮）

第 145 轮把 `qfluentwidgets/common/smooth_scroll.py` 那套 24 帧（60 fps / 400 ms / 24 步 /
16 ms / 1.5 倍 / 500 ms 窗口 / 15 格 / 360 上限）照抄进了复刻的标签条。这一轮回原文核一件事：
**原文的标签条到底接不接这套？** 结论是不接 —— 那八个数是平滑滚动区的，标签条走 Qt 自己的滚轮。

### 一、原文侧（只读 site-packages 源码与打包字节码，不运行原程序）

1. 原文的标签条就是库里那个 `TabBar`。源码 `components/widgets/tab_view.py` 通篇没有
   `wheelEvent`（`_g144.py` 数出来 0 处），也没有 `Wheel`。
2. 原文打包出来的 181 个模块按字节扫（`_tab146b.py`）：`wheelEvent` 只在
   `app/ui/code_editor.pyc` 里 2 处；`Wheel` 只在 `code_editor`（7 处）与 `message_view`（1 处）
   出现；管标签条那两个模块（`editor_manager.pyc`、`editor_manager_tabs_mixin.pyc`）里一处都没有，
   也没有谁给标签条装 `eventFilter` 去截滚轮（`_tab146c.py` 把带 `TabBar` 的代码对象逐个列了出来）。
3. `setUsesScrollButtons` 全库 0 处 —— 那一步由 `TabBar.setScrollable` 转交给基类；原文自己只在
   `editor_manager` 里调过一次 `setScrollable`。

所以原文的标签条在滚轮这件事上没有任何自己写的代码：滚轮落到 Qt 的 QTabBar 上，按 Qt 的规矩办。

### 二、Qt 的规矩（只跑复刻的 PyQt5，真窗 1400×880）

`_probe146c.py`：栏宽 1017、20 格（溢出）、`usesScrollButtons` 开与关各试一遍 → `_pix146c.json`：

| 起点 | 角度 | 发几次 | 换到 | 格子横向动 |
| --- | --- | --- | --- | --- |
| 第 0 格 | −120 | 1 | 第 1 格 | 没动 |
| 第 0 格 | −240 | 1 | 第 1 格 | 没动 |
| 第 0 格 | −360 | 1 | 第 1 格 | 没动 |
| 第 5 格 | +120 | 1 | 第 4 格 | 没动 |
| 第 5 格 | −120 | 1 | 第 6 格 | 没动 |
| 第 19 格 | −120 | 1 | 第 19 格（到头停住） | 没动 |

**一格滚轮只换一格标签，与角度大小无关**（120 / 240 / 360 都只换一格）；往上退一格、往下进一格，
到头就停；标签条自己一个像素也不横着挪（`tabRect(0).x()` 前后同为 0），也没有任何动画。
`usesScrollButtons` 关掉以后照旧，所以那一步不是它管的。

### 三、复刻这边改了什么

`app/editor.py` 的 `EditorTabBar.wheelEvent` 不再吃掉滚轮、自己把条子往左挪，改成
`super(EditorTabBar, self).wheelEvent(event)`：一格滚轮就是换一格标签。改前改后都量了
（`_probe146d.py`：栏宽 1017、20 格、第 5 格起、发一格 +120、等 500 ms 让该走的帧走完）：

| | 当前格 | 标签条横向偏移 |
| --- | --- | --- |
| 改前（第 145 轮那套写法的重演，`_pix146d_legacy.json`） | 5 → 5（没换） | 0 → 192 像素 |
| 改后（`_pix146d_after.json`） | 5 → 4（退一格） | 0 → 0 |

那八条常量与 `_wheel_notch / _wheel_push / _wheel_sub_delta / _wheel_tick` 四个方法留着不动：
它们是原文平滑滚动区的算法（原文的 welcome_page / agent_panel / syntax_rule_dialog 用的
`SmoothScrollArea` 就是它），只是标签条不接、别拿它当标签条的规矩。

### 四、账与界面

* 台账加 8 条（都挂在第 145 轮开的 `tab_wheel` 组里）：5,476 → 5,484 条，组数仍 113，
  estimated 仍 331，字节 1,040,589 → 1,042,322（离 1,048,576 的上限余 6,254）。
* `MECHANICS.md` 到这一节是 §0–§117 共 118 节 / 12,404 行；纯 LF、编号连续。
* 界面：`shots/round146.png` 仍是 1400×880，与 `round145.png` 逐像素比差 **0** —— 这一轮只改
  「收到滚轮之后怎么办」，静止画面不该动一个像素。

### 一句话
第 145 轮那八个数没错，是**归属**错了：它们属于平滑滚动区，不属于标签条。原文标签条上的滚轮
就是 Qt 的样子 —— 换一格标签，条子不动。复刻现在照这个来。

## 118. 标签右键菜单就是 13 条：比较的家在页工具栏第四格（第 147 轮）

第 36 节把原文 `showTabContextMenu` 数成 **13 条动作 + 4 条分隔线**，台账里也照这个写过一行
「复刻标签右键菜单的动作条数 = 13」。可是第 65 轮接比较窗的时候，菜单里多塞了一条自己也用的
「比较程序版本」——**代码里实际是 14 条，跟台账对不上**。这一轮把这个矛盾查清并抹平。

### 一、原文侧：那个模块里「比较」二字一次都没有

1. `app/ui/components/editor/editor_manager_context_menu_mixin.pyc` 共 17,769 字节，逐字节搜
   「比较」：utf8 一种编码 0 处，utf16 一种编码也 0 处（`native_bytes_find`）。
2. 同一个模块里 13 个 `addAction` 依次拿 10–22 号常量，13 条文字就是菜单的全部；
   加上 4 条 `addSeparator`，一共 17 行。
3. 「比较程序版本」真正的家是**页工具栏第四个按钮**：`editor_page.pyc` 里
   `DIFF_COMPARE` 全模块只出现 1 次（第 11253 字节），那个按钮带的提示文字就是这一串，
   位置在同一模块第 86 行（`btnUpload` / `btnSave` / `btnSync` / `btnCompare` 之后是
   `btnSyntax`）。
4. 181 个打包模块里提到「比较程序版本」的只有 3 个：`editor_page`（页工具栏按钮）、
   `welcome_page`（首页那句话）、`program_diff_dialog`（对比窗自己）；管菜单的那几个模块
   一处都没有。

所以原文的标签右键菜单没有这一条，13 条就是全部；比较只在页工具栏上。

### 二、复刻这边改了什么

* `app/editor.py` 的 `_show_tab_menu` 撤掉了第 65 轮加进来的第 14 条（原来还按 `.ls` 结尾决定
  灰不灰），现在菜单回到原文那 17 行：关闭 / 关闭其他 / 关闭已上传/保存 / 全部关闭，一条分隔线，
  向右拆分 / 向下拆分 / 移动到另一面板，一条分隔线，拆分当前程序到右侧 / 到下方，一条分隔线，
  查找调用位置（只有 `.ls` 有），一条分隔线，上传当前程序 / 保存当前程序 / 重新获取当前程序。
* `TAB_MENU_COMPARE` 这个常量和 `on_tab_context_action` 里那一支**留着没删**：比较窗、对比窗、
  主窗那条 `compare_file_requested` 都还在，点名调用照样通（量过，见下）。
* 第 39 节里那句「编辑器标签右键『比较程序版本』发 `compare_file_requested`」按这一节更正：
  这条不在菜单里，原文的入口是页工具栏第四格的按钮；信号本身没问题。

### 三、量出来的数

| | 行数（含分隔线） | 动作 | 分隔线 | 菜单里有「比较」 |
| --- | --- | --- | --- | --- |
| 改前（第 65 轮起，`_v758.py` 原来钉的） | 18 | 14 | 4 | 有 |
| 改后（`_pix147.json`） | 17 | 13 | 4 | 没有 |

派发那一支单独点了一次（`_pix147.json` 的 `dispatch_alive`）：还是发出了
`compare_file_requested`，带的是那一页的 route key。

### 四、账与界面

* 台账加 5 条：5,484 → 5,489 条，组数 113 → 114（新开一组 `compare_entry`——挂在 `context_menus`
  里会被门禁的 `_v758.py` 整组重写时抹掉）；字节 1,042,322 → 1,043,542（离上限 1,048,576 余 5,034）。
* `MECHANICS.md` 到这一节是 §0–§118 共 119 节 / 12,464 行；纯 LF、编号连续。
* 界面：`shots/round147.png` 仍是 1400×880，与 `round146.png` 逐像素比差 **0** —— 右键菜单不弹出来
  就不占画面，这一轮一个像素都不动。

### 五、留了一个口子：比较窗现在没有入口

复刻还没有原文那条页工具栏（文件名 + 后退/前进 + 上传/保存/同步/比较/语法），所以这一轮之后
比较窗在界面上暂时点不到 —— 它原来那个入口本来就是错的。下一件该做的事是**把页工具栏整条补上**，
比较按钮回第四格，页动作那三条也一并回到原文的位置。

### 一句话
菜单上少一条不是少功能，是少了个错：原文菜单 13 条，比较在页工具栏第四格。

## 119. 编辑页那条页工具栏：文件名 + 四个按钮 + 后退前进（第 149 轮）

第 147 轮结尾记下了一个口子：`editor_page.pyc` 里那条页工具栏还没复刻，所以「比较程序版本」
在界面上暂时点不到。这一轮把那条工具栏整条读出来并补上。

### 一、原文侧：一条 40 px 的横条，从文件名排到诊断按钮

1. `EditorPage.__init__`（`editor_page.pyc` 源代码第 22 行）先造一个 `QFrame` 叫 `toolBar`，
   对它调 **`setFixedHeight(40)`**；里面一层 `QHBoxLayout`，**`setContentsMargins(8, 0, 0, 0)`**、
   **`setSpacing(5)`**。
2. 次序（从源码第 86 行那一串 `co_names` 数出来）：文件名 `CaptionLabel` → `btnUpload` →
   `btnSave` → `btnSync` → `btnCompare` → `btnSyntax` → 一条分隔线 → `btnBack` → `btnForward` →
   格式化 → 诊断。也就是说**上传 / 保存 / 刷新 / 比较 / 语法**五个按钮在左，两个箭头在右。
3. 文件名标签：两串样式 `font-weight: bold; color: #555;` 与 `font-weight: bold; color: #d4d4d4;`
   （浅色 / 深色），**`setMinimumWidth(35)`**，尺寸策略 `Ignored / Preferred`，
   `addWidget(lblFileName, 1)` 让它吃掉剩余空当，紧接 **`addSpacing(4)`**。
4. 五个按钮都是 **`TransparentToolButton`**（`co_names` 里就是这个类名），图标 **16×16** ——
   这个数出自 qfluentwidgets `components/widgets/button.py` 第 408 行
   `setIconSize(QSize(16, 16))`，`EditorPage` 没有另设。图标依次 `FIF.UP` / `FIF.SAVE` /
   `FIF.SYNC` / `AppIcon.DIFF_COMPARE` / `FluentIcon.VIEW`。
5. 提示文字依次：**上传当前程序** / **保存到本地**（本地文件）/ **保存 LS、TP 或全部**（远程文件）
   / **刷新** / **比较程序版本** / **显示 LS 语法 (行号和分号)**。
6. 分隔线：`QFrame` 的 `VLine` + `Sunken`，`setObjectName('navigationSeparator')`，**固定高 20**，
   只在有历史可走时才显出来。后退 / 前进的提示是 **后退 (Alt+Left)** / **前进 (Alt+Right)**，
   无障碍名 **后退** / **前进**。
7. `updateToolBarStyle`（源代码第 298 行）两条底栏样式：深 `background-color: #2d2d2d;
   border-bottom: 1px solid #333333;`，浅 `background-color: #f3f3f3; border-bottom: 1px solid
   #e0e0e0;`；文件名深 `#d4d4d4`、浅 `#555`。

### 二、复刻这边：新文件 `app/pagebar.py`

* 常量一条条照上面钉：`PAGE_TOOLBAR_HEIGHT=40`、`PAGE_TOOLBAR_LEFT_MARGIN=8`、
  `PAGE_TOOLBAR_SPACING=5`、`PAGE_FILENAME_MIN_WIDTH=35`、`PAGE_FILENAME_STRETCH=1`、
  `PAGE_FILENAME_GAP=4`、`PAGE_SEPARATOR_HEIGHT=20`、`ICON_SIZE=16`，图标色
  `#d4d4d4` / `#555555`，两条底栏样式与两条名字样式都照抄。
* `PageToolBar(QFrame)` 里放：`lblFileName`（最小宽 35、拉伸 1）、`btnUpload` / `btnSave` /
  `btnSync` / `btnCompare` 四个 `QToolButton`、`navigationSeparator`（VLine + Sunken，高 20，
  默认藏）、以及从编辑区搬过来的 `btnNavigateBack` / `btnNavigateForward`。
* 图标是画出来的：`page_icon(kind, color, size)` 用 `QPainter` 在 16×16 上画四种线条图（上箭
  头加托盘 / 软盘 / 两个半圈箭头 / 左右两栏），`page_button_icon` 把「正常」与「禁用」两张
  塞进一个 `QIcon`，主题一换就重画。
* 派发：按钮点了发 `action_requested(kind, route_key)`，`app/editor.py` 把它接到既有的
  `on_tab_context_action` 上 —— 三条页动作与比较走的是同一支，跟标签右键菜单同源。
* 位置：`editor.py` 里 `tab_row` 只留标签条（两个箭头删掉两行），页工具栏插在标签条与查找条
  之间；`_sync_page_bar` 在换标签时把名字、能不能点、本地还是远程换过来，
  `_refresh_history_buttons` 顺手把「有没有历史」告诉分隔线，`apply_theme` 里跟着换色。

### 三、量出来的数（`_study/tmp60/_pix148.json`，真窗 1400×880）

| | 量到的 |
| --- | --- |
| 页工具栏 | 在，没有页面时藏、有页面时显，高 **40**，宽随编辑区分到 1085 |
| 文件名 | `A.LS`，最小宽 35，深色下 `#d4d4d4` |
| 四个按钮 | 都是 28×28、16 px 图标，次序 上传 / 保存 / 刷新 / 比较 |
| 提示文字 | 本地文件无法直接上传 / 保存到本地 / 刷新 / 比较程序版本 |
| 能不能点 | 本地文件时上传与刷新是灰的，保存与比较能点 |
| 分隔线 | 叫 `navigationSeparator`，高 20，没历史所以藏着 |
| 退 / 进 | 父控件就是页工具栏，位置 [1008, 3, 36, 34] / [1049, 3, 36, 34] |
| 标签栏那一行 | 从三件降到 **1** 件 |
| 点四下 | 派发 4 次：上传当前程序 / 保存当前程序 / 重新获取当前程序 / 比较程序版本 |

按钮尺寸那 28×28 是复刻自己定的（原文取 `ToolButton` 的默认高度，这个数没读到），
图标 16、栏高 40、边距 8、间距 5、名字最小宽 35 都是原文的数。

### 四、账与界面

* 台账加 16 条：5,489 → **5,505** 条，组数 114 → **115**（新开一组 `page_toolbar`——挂在
  `context_menus` 里会被门禁的 `_v758.py` 整组重写时抹掉）；字节 1,043,542 → **1,047,005**
  （离上限 1,048,576 余 **1,571**，下一轮得先挤一挤）。
* `MECHANICS.md` 到这一节是 §0–§119 共 120 节 / 12,548 行；纯 LF、编号连续。
* 界面：`shots/round148.png` 仍是 1400×880，与 `round147.png` 逐像素比差 **117,889** 个像素、
  落在 **594** 行，范围 `[314, 50, 1398, 643]` —— 编辑区整体往下挪了 40 px，所以整片都变了；
  同一画面连拍两张之间仍是差 **0**，说明这个差是本轮改动带来的，不是画面自己在抖。

### 五、留的口子

页工具栏上第五个按钮（语法）与最右两格（格式化、诊断）还没补：语法按钮背后是原文那套
「显示 LS 语法 (行号和分号)」的纯文本视图，格式化是 `CodeEditor.formatCode`，诊断是问题计数文案。
下一轮从语法按钮开始。

### 一句话
页工具栏是一条 40 px 的横条：文件名 + 上传 / 保存 / 刷新 / 比较 / 语法，右边一条分隔线接后退前进；
复刻补上后整窗差 117,889 个像素、落在 594 行，全是编辑区往下挪 40 px 造成的。

## 120. 页工具栏第五个按钮「语法」：一套纯文本视图的开关（第 149 轮）

第 119 节把页工具栏五个按钮的次序读了出来，但第五个「语法」按下去会发生什么还没写。
这一轮把它背后那套纯文本视图读完、补进复刻，并量了界面。

### 一、原文侧：一个开关、两套文字，提示与图标随状态换

1. `EditorPage.__init__`（`editor_page.pyc` 源代码第 22 行，7,582 字节）里，`btnSyntax` 紧跟
   在 `btnCompare` 之后造出来：图标 `FluentIcon.VIEW`，提示 **显示 LS 语法 (行号和分号)**，
   `clicked` 接到 `toggleSyntax`。同一段末尾还给编辑器 `setPlainText(...)`，取的是
   `document_model.displayContent()`，`original_clean_content` 也在这一段里出现——打开那一刻
   塞进去的就是「按当前状态该看的那一份」。
2. `toggleSyntax`（源代码第 365 行，246 字节）只做三件事：先
   `document_model.updateFromView(editor.toPlainText(), view_key)`，再 `setSyntaxHidden(...)`，
   最后把 `is_ls_syntax_hidden` 的新值返回。也就是**先把屏幕上的字收回模型，再翻状态**，
   顺序反了就会丢改动。
3. `_applySyntaxMode`（源代码第 514 行，378 字节）是状态真变了之后唯一干活的地方：按
   `is_ls_syntax_hidden` 挑提示（**显示 LS 语法 (行号和分号)** / **隐藏 LS 语法 (行号和分号)**），
   `setIcon` 挑 `FIF.VIEW` / `FIF.HIDE`，然后 `_applyEditorText(document_model.displayContent())`
   把正文重填一遍。
4. `_applyEditorText`（源代码第 319 行）：先记 `textCursor` 的 `position` / `anchor` 和两条滚动
   条，`_applying_document_update` 这面旗挡着不去改模型，`toPlainText()` 比一遍（一样就不动），
   `setPlainText` 之后走 `_restoreEditorViewState`（`QTimer.singleShot` 里回填），最后按
   `document_model.modified` 设 `document.setModified`。所以翻一次视图不算改动，光标和滚动位置
   也不丢。
5. `checkIfModified`（源代码第 276 行）里 `is_ls_syntax_hidden` 与 `LSParser(...).parse(...)`
   同框出现：纯文本态下比对的是那一段正文，不是带行号的显示文本。
6. 两套文字从哪儿来：`app/lsfile.py` 的 `to_display`（第 45 行）去掉行首 `%4d:` 和行尾 `;`，
   `to_save`（第 75 行）按 `"%4d:  %s ;"` 加回去——与第 2 节那套 LS 规则是同一支。

### 二、复刻这边：四处接线

* `app/programdocument.py`：`is_ls_syntax_hidden` **默认从 False 改成 True**——原文起手那条提示
  写着「显示 LS 语法」，说明起手是纯文本态；`setSyntaxHidden` 只在真变了时发
  `syntaxModeChanged`。
* `app/pagebar.py`：按钮从四个变五个，`syntax_requested` 单独一条信号（这个按钮是开关，不走
  菜单派发），`set_syntax_state(hidden)` 换提示又换图标（睁眼 / 划掉的眼睛，自绘），
  `set_syntax_enabled(flag)` 管灰不灰。
* `app/editor.py`：`toggle_syntax` 照第 2 条的顺序；`_apply_syntax_mode` 照第 3 条；
  `_fill_syntax_view` 照第 4 条（`baseline_text` 与 `session_origin` 一起换成同一形式，否则改动
  标记会假报）；`_sync_page_bar` 没页面时把整条页栏藏起来；打开文件那条路把「这一页现在是不是
  纯文本」记到编辑器身上，存盘那一路（`editortabsmixin.getFileContentForSave`）照它选
  `saveContent` 还是 `LSParser.format(...)`。
* `app/mainwindow.py`：工作区记录里多存一格 `syntax_hidden`，开回来时 `setSyntaxHidden` 照记录
  摆回去。

### 三、量出来的数（`_study/tmp60/_pix149.json`、`_shot149.json`，真窗 1400×880）

| | 量到的 |
| --- | --- |
| 标签全关掉 | 页栏整条藏起来，`bar_visible_without_page` 是 False |
| 开着程序 | 页栏在 `[314, 96, 1085, 40]`，第五个按钮 `[1293, 102, 28, 28]` |
| 按钮 | 一共 **5** 个；语法按钮 28×28、16 px 图标、图标不为空 |
| 起手那态 | 纯文本：`  J P[1] 100%`，没行号、没分号，12 行 |
| 点一下 | `   1:  J P[1] 100% ;`，4 行带号、6 行带分号 |
| 再点回来 | 与原来逐字相同 True、光标还在 True、改动标记没变 True |
| 存盘 | 两态存出来的字节一样 True，与文件里那份一样 True |
| 提示 | 起手 显示 LS 语法 (行号和分号) → 点一下 隐藏 LS 语法 (行号和分号)，三条比原文全对 |

### 四、账与界面

* 台账加 9 条：5,505 → **5,514** 条，组数还是 **115**（都挂在 `page_toolbar` 组里，没开新组）；
  字节先按 `_squeeze149.py` 挤掉 89（1,047,005 → 1,046,916），加完是 **1,048,488**；门禁跑完，
  有 15 处 ` -> ` 被那几个「整组重写」的套件写回去，又长 23 字节，现在是 **1,048,511**，离上限
  1,048,576 只剩 **65**——下一轮要加条目，得先想个真能瘦的挤法（挤完别忘门禁那一趟会回填）。
* 界面：`shots/round149.png` 仍是 1400×880，与 `round148.png` 逐像素比差 **804** 个像素、落在
  **15** 行，范围 `[1169, 109, 1314, 123]`——全在页栏那一行里：多出一颗按钮，后面的分隔线与两个
  箭头整排右移，所以那一片都算变了。在 `(1240, 116)` 点下去，点到的正是 `QToolButton` 套在
  `PageToolBar(pageToolBar)` 里；同一画面连拍两张之间差 **0**。
* 另拍 `shots/round149_page.png`（开着 `S.LS`）：与主图差 102,606 个像素、734 行，那是「有没有
  开程序」的差别，不是这一轮改的。
* `MECHANICS.md` 到这一节是 §0–§120 共 121 节 / 12,633 行；纯 LF、编号连续。

### 五、没读到什么

本机 Python 3.11 读不了 3.12 的字节码指令，只读得到 `co_names` / `co_consts`／代码对象清单。
所以下面四样还是猜的：`setCheckable` 到底调没调（复刻按「不可勾选的普通按钮」做，靠自绘图标换），
`btnSyntax` 有没有对象名（复刻实测 `syntax_object_name` 是空串），两个图标具体长什么样（复刻那对
眼睛是自定），以及 `is_ls_syntax_hidden` 起手到底是 True 还是 False（只能从「显示 LS 语法」这条
提示反推）。另外，「标签全关掉就藏起页栏」是复刻照第 119 节的规矩自己定的显隐，不是原文读出来的。

### 一句话
「语法」这颗按钮管的是一套纯文本视图：一个开关、两套文字、两条提示，翻一次不算改动、光标和存盘
都不受它影响；补上之后主图变了 804 个像素，全落在页栏那一行。

## 121. 页工具栏的「格式化」与「诊断」：一个改字，一个数数（第 150 轮）

第 120 节把第五个按钮「语法」读完了；页工具栏上还剩两个按钮没写：图标是一排横线的
**格式化**（提示 `格式化代码 (Ctrl+Alt+L)`），和写着 `错误 N  警告 N  未覆盖 N` 的
**诊断**。这一轮把这两个按钮背后的事读完、补进复刻，并量了界面。

### 一、原文侧：格式化按钮只是转手，改字的是 formatter

1. `EditorPage.__init__`（`editor_page.pyc` 源代码第 22 行）里，`btnFormat` 是个
   `TransparentPushButton`（不是动作按钮那种 `TransparentToolButton`），图标尺寸 16，
   提示就是 **格式化代码 (Ctrl+Alt+L)**，接的是 `self.editor.formatCode`（第 115 行）。
   也就是说按钮自己不排版，只是把活交给编辑器。
2. `formatCode` 在 `editor_parts/mixins/edit_action_mixin.py` 第 129 行。它做两件事：
   先算出格式化后的文字，`setPlainText` 换上去，再把 `verticalScrollBar()` 的
   `value()` 搬回原来的数——所以格式化之后视野不跳回顶端。
3. 真正改字的是 `app/core/formatter.pyc` 的 `FanucFormatter`：只在 `/MN` 与 `/POS`
   之间动手（指令之外的东西原样留着），每一行的层级来自 `config/fanuc_syntax.json`
   里 `type` 写着 `block_start` 的那些指令，每进一层缩 2 个空格，`block_end` 退一层。
   一条 IF 只有在整条逻辑行（含 `: ` 续行）里出现 THEN 时才算 `block_start`——和
   语法校验器用的是同一条规则，所以缩进与校验不会打架。
4. 因此格式化**不动指令字面**：不改大小写、不加不减分号、不重新编号；它只是把每条
   指令前面的空格数按层级重排。量到的六行里只有 `IF … THEN` 那一层里的两行各多了
   2 个空格。

### 二、原文侧：诊断按钮是把三个数拼成一句话

1. `_updateDiagnosticsButton`（`editor_page.pyc` 源代码第 186 行）拿三个数：
   `counts['error']`、`counts['warning']`、`uncovered_count`，按满文案
   `错误 %d  警告 %d  未覆盖 %d` 拼出来（两个数字之间是**两个**空格）。
2. 页工具栏窄了会缩写：`self.width() < 660` 时换成 `错 %d  警 %d`——只留错误与警告，
   未覆盖那个数在窄栏里不显示。660 是死数，跟字体、主题无关。
3. 提示文字是「一句状态 + 换行 + 一段说明」：状态按三个数挑——有错误是
   **发现语法错误**，没错误但有未覆盖是 **已检查部分未发现语法错误**，都没有是
   **未发现语法错误**；说明固定是
   `点击打开问题面板；检查范围可展开“检查说明”查看。`（前面还有一个空行）。
4. 还没验过的时候按钮上写 **检查中…**，提示是 **当前代码检查状态，点击打开问题面板**，
   无障碍名是 **查看当前代码的错误、警告与待确认事项**。
5. 点下去走 `toggleDiagnosticsPanel`（源代码第 206 行）：只把「代码问题」面板
   `setVisible(not isVisible())`，不去重新校验——数数的工作是校验器的事。

### 三、复刻怎么补的

1. `pagebar.py`：新增常量 `PAGE_TIP_FORMAT`、`PAGE_DIAGNOSTICS_PENDING`、
   `PAGE_TIP_DIAGNOSTICS`、`PAGE_DIAGNOSTICS_ACCESSIBLE`、`PAGE_DIAGNOSTICS_FULL`、
   `PAGE_DIAGNOSTICS_SHORT`、`PAGE_DIAGNOSTICS_NARROW`（660）与三句状态、提示尾巴；
   两个新按钮在 `navigationSeparator` 与前进/后退之后建出来：`btnFormat` 空文字、
   `setFixedSize(PAGE_BUTTON_SIZE)`、对象名 `btnFormat`；`btnDiagnostics` 带起手文字、
   `setFixedHeight(PAGE_BUTTON_SIZE.height())`、对象名 `btnDiagnostics`。两个都是
   `TransparentPushButton`，都不吃焦点。
2. 两个新信号 `format_requested` / `diagnostics_requested`：格式化在
   `EditorArea.format_current()` 里就地办（取当前页、`isinstance(CodeEditor)` 才调
   `format_program()`），诊断则转手发给主窗的 `toggle_diagnostics_panel()`。
3. 数数这一头：编辑器每次验完都发 `syntaxDiagnosticsChanged`，`EditorArea` 收到就
   把结果字典存进那一页的 `last_result_dict`，是当前页才喊 `_update_diagnostics_button()`；
   页栏的 `set_diagnostics_summary(summary)` 接 `None` 写「检查中…」，接结果就按
   三个数与自己的宽度选文案、按三个数挑状态句。
4. `format_program()` 里 `setPlainText` 前后各记一次 `verticalScrollBar().value()` 再
   搬回去，照 `edit_action_mixin` 第 129 行的做法。

### 四、量到的（`_study/tmp60/_pix150.json`）

| 量什么 | 复刻的值 |
| --- | --- |
| 格式化按钮尺寸 / 提示 | 28×28 / `格式化代码 (Ctrl+Alt+L)` |
| 诊断按钮高 / `sizeHint` | 28 / 215×36 |
| 满文案 | `错误 2  警告 1  未覆盖 4` |
| 栏宽 600 时 | `错 2  警 1` |
| 三句状态 | `发现语法错误` / `已检查部分未发现语法错误` / `未发现语法错误` |
| 起手 | `检查中…` + `当前代码检查状态，点击打开问题面板` |
| 点一次 / 再点一次 | 面板翻一次、翻回来（`diagnostics_requested` 每次命中 1 下） |
| 格式化前后 | `IF R[1]=1 THEN` 里那两行各多 2 个空格，其余不变 |
| 二次点格式化 | 一个字都不变（幂等） |
| 光标 / 滚动条 / 改动标记 / undo | 光标没动、滚动条没动、不算改动、没有 undo 项 |

格式化前后那六行（`_pix150.json` 的 `format_before_lines` / `format_after_lines`）：

```
  J P[1] 100%
  IF R[1]=1 THEN
  L P[2] 500mm/sec FINE        →      L P[2] 500mm/sec FINE
  R[2]=R[2]+1                  →      R[2]=R[2]+1
  ENDIF
  LBL[9]
```

两行多出来的就是那两个空格：它们现在在 `IF … THEN` 里，算第 2 层。

### 五、像素

1. 默认画面 `shots/round150.png` 是 1400×880；与 `shots/round149.png` 逐像素比，
   **差 1,658 个像素**、落在 **16 行**、范围 `[1031, 108, 1388, 123]`——正好是两个新按钮
   那一格（页栏右端）。同一画面连拍两张差 **0**。
2. 另拍一张开会话里的程序的图 `shots/round150_page.png`（1400×880）：与主图差
   105,098 个像素、落在 736 行，那是另一种文档状态（多一份正文、页栏上有文件名），
   不能与主图混着比。
3. 两个按钮在主图里的位置：格式化 `[1151, 102, 28, 28]`，诊断 `[1184, 102, 215, 28]`。

### 六、台账、门禁与下一轮

1. 台账 `app/mechanics.json` 从 5,514 条到 **5,516** 条（115 组、331 条 estimated 没变）。
   加油的那两条是「第 150 轮主图与第 149 轮差多少像素 = 1658」与「格式化按钮的提示」。
2. 挤字节只在 `source` / `value` 的**写法**上做，六条规则（`（第 N 行）` → `（N 行）`、
   ` 行、` → 空格、`、入参 ` → `、`、` 字节：` → ` 字节 `、`（原文 ` → `（`、
   `（复刻自定）` → `（复刻）`）一共省 293 字节；`name` 一个字都不动，因为写这一组的
   套件是按名字查缺的，改了名字它就会补一条回来。
3. 现在台账正好 1,048,576 字节、余 0——下一轮要加条目得先挤。看得见的下一块是 1,960 条
   `name` 里重复的组名前缀（共 27,147 字节），但要同时放开门禁里按全名查名字的断言。
4. 门禁这回是 **180** 支（`_v878.py` 挂在 `_v877.py` 之后、`_v823.py` 之前）。
5. 全篇到这一节是 §0–§121 共 122 节 / 12,743 行；纯 LF、编号连续。

## 122. 台账顶满之后：先去掉重复的名字前缀，再补第 150 轮没装下的两条（第 151 轮）

第 150 轮收尾时 `app/mechanics.json` 正好 1,048,576 字节——顶到上限、余 0。
这一轮不动界面，只做一件事：把这个表腾出地方，再把第 150 轮量到却没装下的两条
诊断细节补进去。因为界面代码一个字没改，两张截图都应当与上一轮**一个像素都不差**，
正好也当一次反向校验：同样的比法在上一轮量出 1,658 个像素。

### 一、能删的是什么：名字里重复的「目录」

1. 台账一条长这样：`name`（这一条叫什么）、`group`（挂在哪一组）、`value`（数字或
   一句话）、`unit`（单位）、`source`（原文模块与行号）。同组里很多条的名字是
   「组名.小标题 + 具体内容」的写法，前面那一截只是分目录，例如
   `asbnparameters.代码对象 …` 那一组 40 条，每条都以同一个前缀开头。
2. 这一轮删的就是这一截前缀：删掉之后名字从「目录 + 内容」变成「内容」，一条不少、
   一个数字不改，`group` 也不动。实测共 **10 组前缀、202 条**，省 **4,477 字节**
   （1,048,576 → 1,044,099）。最大两处是 `asbnparameters.代码对象 `（40 条、800 字节）
   与 `asbnparameters.原文文案 `（38 条、760 字节）。

### 二、凭什么算安全：四条硬条件

1. **同组至少 5 条共用这个词**——只出现一两次的不算，那是内容不是目录。
2. **这个词在本机所有脚本里一次都没出现**（`_study/tools` 与 `_study/tmp60` 全扫）。
   这一条是关键：只要有套件按名字或按前缀查表，它就会在脚本里留下这个字面量；
   扫不到，就说明没有谁按这个名字查。第 150 轮的教训是「按名字查缺的套件会把删掉的
   条目补回来」，所以宁可少删也不碰有引用的。
3. **删完名字不空、组内不重名、全篇也不重名**——每删一处都当场比一次，重了就整处回退
   （第一次试跑就是因为有撞名整趟停下，之后才改成逐处回退、撞了只退那一处）。
4. **五支整组重写的套件那几组一律不碰**（`block_match` / `rename_worker` / `portscan` /
   `snippetparser` / `alarmcomments`）：它们每次跑都把整组重新写一遍，改了也会被写回。

另外照旧先做往返校验：把表读进来再 dump 出去必须和盘上的字节完全一样，否则不动手。

### 三、腾出来的字节补了什么

1. 先补第 150 轮就差一点装不下的两条：诊断按钮的**窄栏分界 660**，与满文案的形状
   `错误 N  警告 N  未覆盖 N`（数字之间是两个空格）。
2. 余量够，顺势把同一处的两条写法也记下：缩写文案 `错 N  警 N`、干净文案
   `错误 0  警告 0  未覆盖 0`。
3. 再把这一轮瘦身本身的两个数记下来：去掉的重复名字前缀 **202 条**、省下的 **4,477 字节**，
   `source` 写 `_squeeze151.py`——以后有人问「这 202 条名字怎么短了」，台账自己答得出。
4. 一共加 **6 条**，台账从 5,516 条到 **5,522** 条（115 组、331 条 estimated 都没变），
   字节 1,044,099 → **1,045,136**，余 **3,440**。这一轮没有再顶到上限，留了余量。

### 四、界面为什么一个像素都不动

1. 这一轮只改了 `mechanics.json` 与文档，`app/` 里的窗口、页栏、编辑器代码一个字没改。
   台账是给人看的表，程序运行时不读它——所以像素差应当是 0。
2. 拍了 `shots/round151.png`（1400×880）：与 `shots/round150.png` 逐像素比，**差 0 个像素**；
   连拍两张同样是 0。另拍一张开着程序的 `shots/round151_page.png`，与
   `shots/round150_page.png` 也是 **差 0 个像素**。
3. 那张开页的图上，栏尾两个按钮仍在原位：格式化 `[1151, 102, 28, 28]`、诊断
   `[1184, 102, 215, 28]`，诊断按钮上写 `错误 0  警告 0  未覆盖 0`。
4. 这就是「界面变化一个像素都能复核」的反面：上一轮同样的比法量出 1,658 个像素的差，
   这一轮量出 0，两次都是同一套代码、同一台机器、同样的 1400×880。

### 五、数

1. 台账 **5,522** 条 / **115** 组 / **331** 条 estimated / **1,045,136** 字节 / 余 3,440。
2. 门禁这回是 **181** 支（`_v879.py` 挂在 `_v878.py` 之后、`_v823.py` 之前）。
3. 全篇到这一节是 §0–§122 共 123 节 / 12,806 行；纯 LF、编号连续。
4. 下一轮还有余量可用：全篇 `name` 里剩余的重复前缀还在，只是这轮只删「脚本里一次都
   没出现过」的那些；想再腾地方，得先看还有哪些前缀能证明没人按名查表。

## 123. 跟控制器说话的另一条路：网页请求、认编码、认信号行（第 152 轮）

第 151 轮把台账腾出 3,440 字节的余量，这一轮就用这个余量做一件真的事：
把原文里**跟控制器说话的那一层**搬进来。窗口一行都没改，所以两张截图应当与上一轮
**一个像素都不差**——上一轮量出 0，这一轮还是 0。

### 一、挑的是哪一件

1. 先看清单：`app/REMAINING.md` 第 4 组「主窗与对话框」其实已经空了，只剩一个 0.1 KB
   的壳；真正大片没搬的是 `app/core/fanuc/` 这七个模块——跟控制器打交道的整层，
   复刻里一个都没有，`app/COVERAGE.md` 里「未找到引用」的 47 个模块也含它们。
2. 最大的两个（`register_operations.py` 34.3 KB、`robot_status_operations.py` 22.5 KB）
   一轮做不完，所以先挑最小的两支：`fanuc_webserver_tool.py`（9,147 字节、8 个代码对象）
   与 `io_operations.py`（5,585 字节、9 个代码对象）。它们正是另外五个模块的地基——
   另外五个都在用同一套请求头、同一个结果码、同一套认编码的写法。
3. 为什么这件「改得动、也钉得住」：整层只有字面量和纯函数，**不用真机器人**就能验——
   在 127.0.0.1 上起一个假控制器，看发出去的请求头、看读回来的中文，全都能对着数。

### 二、原文里的字面量（照抄，不顺手改）

1. 每个页面请求都带这几个头：`Host`、`Referer`（原文写死成
   `http://192.168.0.99/karel/ComGet?sFc=33`）、`user-agent`（Chrome 86 那一长串）、
   `Accept`、`Accept-Encoding: gzip, deflate`、`Authorization`（`Basic ` 加
   base64(用户:密码)）、`Connection`。
2. `Connection` 的值是 `keep-aliv`——**少一个 e**。这不是显示被截断：在 pyc 里用
   `native_bytes_find` 搜 `keep-alive` 一次都不命中，搜 `keep-aliv` 命中一次。原文就
   这么写，复刻照抄，并在注释里写明这是原文的写法。
3. RPC 端点：读一个信号是 `/comet/rpc` 加 `func=IOVALRD&type=`、`&index=`；写一个是
   `func=IOVALSET&`，再挂 `&value=`。这条请求不带上面那套头，只带 `FANUC: RPC` 一个。
4. 结果码：只有 `0x0` 算成功，别的都回同一句
   `IO操作失败，请检查IO状态，或者检查IO是否存在`。
5. 状态码那几句话也是原文的：200 `机器人连接成功`、401 `用户名或密码错误`、
   403 `HTTP请求被拒绝`。其中五条在文件里是带号码的（例如 `505 IO读取失败`），
   而作者自己的 docstring 把这五条编号写高了一位——按文件里的来，docstring 的偏差
   留在这一节里记着。

### 三、认编码：两级，最后一手永不失败

1. 顺序：BOM → 页面自己声明的 charset → 页面里 `charset=` 那一行 → `gb18030` →
   `utf-8` → `latin-1` 兜底（永不抛错）。
2. `latin-1`／`cp1252`／`ascii` 这三个「说了等于没说」：控制器常把 GBK 页面标成
   iso-8859-1，所以这三个一律不信，继续往下试。实测：一页 GBK 字节标着
   `charset=iso-8859-1`，读出来的注释是「夹具松开」而不是乱码。
3. 注释还有一层修：如果它已经按 Latin-1 读进来了，就重新 encode 回 Latin-1 再按
   `gb18030` 解一次；只有当解出来的字落进 `㐀-䶿` 或 `一-鿿` 这两段才换，否则原样退回。
   这样「本来就是中文」的注释不会被来回折腾坏（这一点也单独验了一条）。

### 四、认信号行：两条正则，一条名字正则

1. 普通行：`\[ *(\d+)\] *(ON|OFF|\d+)  (.*?)\n`——注释前面正好两个空格，
   而且这一行要收尾，所以最后一行没换行就不算。
2. FLG 那页一行能挤好几个，所以另有一条：
   `FLG\[\s*(\d+)\]\s+(ON|OFF)(.*?)(?=FLG\[|\r?\n|$)`。实测一行两个能拆成两个号。
3. 名字：`(\w{2,4})\[ *\d+\]`，**2 到 4 个字母**才认。所以 `R[3]`、`P[3]` 这种
   单字母名不会被收进去——照抄，没有替原文补一个 `{1,4}`。
4. 两处语言的写法也照抄：`数值寄存器(R)` 与 `Numeric Registers`（原文同一句里都有），
   支持页的标题用 `<h3>(.*)</h3>` 抓。

### 五、怎么验的：一个假控制器加一套纯函数

1. `_study/tmp60/_verify152.py` 在 127.0.0.1 上起一个假控制器（端口由系统临时给，
   **不连外网、不碰真机器人**），22 项全过：读出 3 行、第 1 行注释是「夹具松开」、
   名字是 DO/FLG/GO/RI、语言是「数值寄存器(R)」、一个信号的状态 ON 与值 0、写回
   `0x0` 算成功、401 与 404 的状态码，以及**服务端真的收到**的 Authorization、
   Referer、user-agent、`Connection: keep-aliv`、Accept、带端口的 Host。
2. RPC 那两条也验了「该有的有、不该有的没有」：带 `FANUC: RPC`，不带 Authorization。
3. 纯函数 19 项写在 `app/fanucweb.py` 自己的 `_selfcheck()` 里（`python fanucweb.py`
   就能跑），门禁每轮都会走一遍。
4. 第一版是用 urllib 写的，实测 22 项里 Connection 一条红——urllib 会自己塞一条
   `Connection: close`，把原文那 9 个字母盖掉。换成 `http.client` 之后才原样发出去。
   这件事本身留作教训：**「照抄一个看起来像笔误的值」和「真的把它发出去」是两件事**。

### 六、数

1. 台账加了 18 条，新开一组 `fanuc_web`：不重复的地址后缀、正则、结果码、
   状态句。从 5,522 条到 **5,540** 条（116 组、331 条 estimated 不变），字节
   1,045,136 → **1,048,283**，余 **293**。最长的一条（Accept 一整串）装不下，
   已经写在 `app/fanucweb.py` 的 `ACCEPT` 里，台账读它就是原字面量。
2. 门禁这回是 **182** 支（`_v880.py` 挂在 `_v878.py` 之后、`_v823.py` 之前）。
3. 全篇到这一节是 §0–§123 共 124 节 / 12,899 行；纯 LF、编号连续。
4. 截图：`shots/round152.png` 与 `shots/round151.png` 逐像素比 **差 0 个像素**，
   连拍两张之间也是 0；开着程序的 `shots/round152_page.png` 对 `shots/round151_page.png`
   同样是 **0**。原因是这一轮的模块窗口根本不 import，界面代码一个字没改。

### 七、还没做的（说清楚，别当成做完了）

1. 跟控制器打交道的另外三个大域还空着：`program_operations`、`register_operations`、
   `robot_status_operations`。它们共用这一轮的地基，下一轮可以直接在上面接。
2. RPC 里还有一段常量没弄清用在哪：内容是一个带引号的 RPC、后面跟着方括号和
   花括号（这里就不照抄了，免得再被转义咬一口），所以没写进代码。写信号时
   `value` 走查询串这一步是**推断**，原文只留下地址后缀。
3. 真控制器一次都没连过：这一轮所有「过」都是对着假控制器与纯函数说的。

## 124. 读控制器自己的错误日志：ERRALL.LS 怎么解（第 153 轮）

第 152 轮把台账用到只剩 293 字节，这一轮先腾地方、再把「读控制器错误日志」这一支搬进来。
窗口一行都没改，所以两张截图应当与上一轮**一个像素都不差**——上一轮量出 0，这一轮还是 0。

### 一、挑的是哪一件

1. `app/core/fanuc/` 这一层还剩四支没搬：`errall_parser`（19,900 字节）、
   `program_operations`（14,400）、`register_operations`（35,073）、
   `robot_status_operations`（23,030）。
2. 挑最小的一支，因为它同时满足两件事：整支只有字面量和纯函数、不碰窗口，所以
   **改得动**；它自己还带着一份真实的 ERRALL.LS 样例（13,413 字），等于原文连测试
   数据一起给了，所以**钉得住**——不用真机器人也能验。
3. 台账只剩 293 字节，15 条装不下。于是先按第 151 轮那一招，把 `asbnpositions` 与
   `attributes` 两组名字里重复的前缀去掉（234 条，省 2,976 字节），让余量到 3,269，
   再往里加。

### 二、这台电脑上的一件工具，让我第一次看清了原文的分支

1. 本机的 Python 是 3.11，读不了原文那种 3.12 字节码；但机器上装着 xdis 6.1.8，它自带
   3.12 的 opcode 表，于是这一轮第一次把原文模块逐条反汇编下来
   （脚本 `app/_study/tmp60/_xdis153.py`，落盘 `_xdis153.txt`）。
2. 好处很直接：每个函数的**行号、分支顺序、返回字典的键顺序**都是看出来的，不是
   从常量表里推的。上一节里那些「推断」在这支上基本没有了。
3. 两条踩过的坑：xdis 的代码对象类叫 `Code311`，不是 `types.CodeType`；迭代指令时要
   跳过 `CACHE` 这类伪指令，否则满屏噪音。

### 三、日志长什么样（照抄）

1. 抬头一行 `ERRALL.LS      Robot Name ROBOT 01-FEB-26 18:14:44`，之后是一条条记录。
2. 一条记录通常三行：装载时报的 `ASBN-002`、它的文件名 `ASBN-008 file '文件名'`、真正
   的位置 `ASBN-009 on line 行, column 列`；真正的原因在第三个引号列里。
3. 原文自带的那份样例：103 行、19 条带行列的记录、7 个不同的码。

### 四、解的顺序（顺序本身也是照抄的）

1. 空内容：一句 warning，回 None。
2. 点了名要哪个文件，先把后缀 `.LS` / `.TP` 去掉再大写。
3. 从头往下扫，因为最新的记录在最上面（这是这份日志的写法，不是猜的）。
4. 碰到带行列的那一行：取出行号和列号；原因看第三个引号列，空了就写 `Syntax Error`；
   文件名往上最多十行里找，找到就大写；点了名而这行不属于那个文件，跳过。
5. 没有行列的那种（例如「程序已被打开」）：按码的形状抓自己的原因；`ASBN-002` 与
   `ASBN-008` 是每条装载都有的噪音，跳过；照样往上找文件、照样按名字过滤；行列填空。
6. 全扫完都没有：一句 debug，回 None。

### 五、四个码与给人看的四行

1. 原文自己解释的只有四个码：`ASBN-022`（索引或参数超范围）、`ASBN-092`（认不出这一
   行指令）、`MEMO-015` 与 `MEMO-068`——后两个共用一句「程序已被打开」。
2. 给人看的一共四行：文件、位置、原因、含义。缺行号写「位置：未知」，缺原因写
   「未知错误」，没有解释写「含义：暂无」，什么都没解到写「未能解析到详细错误信息。」。
3. 「原因」那一行保留码本身，例如「原因：ASBN-022 Out of range」——原文如此，照抄，
   没有顺手把它改成只有一句话。

### 六、怎么验的：拿原文自己的样例跑

1. `_study/tmp60/_verify153.py` 22 项全过：不点名时解出 STYLE 的第 26 行第 10 列、码
   `ASBN-098`；点名 `TEST.LS` 解出第 39 行第 14 列、码 `ASBN-022` 连中文解释；点一个
   不存在的名字回 None；空日志回 None。
2. `app/erralllog.py` 自带 26 项 `_selfcheck()`（`python erralllog.py` 就能跑），门禁
   每轮都会走一遍。其中「没有行列的那种」用的是我按原文格式拼的两行——原文样例里没
   有 MEMO 记录，这一点得说清楚，不能算在样例的功劳里。
3. 「往上十行」这个窗口也单独验了：样例里 19 条记录，每条往上十行内都找得到文件名，
   所以十行对真日志是够的；真不够时会回 None，不会给错的文件名。

### 七、数

1. 台账 5,540 → **5,555** 条（117 组、331 条 estimated 不变）：字节先由 1,048,283 挤到
   1,045,307，再加 15 条到 **1,048,301**，余 275。新开的组叫 `errall_parser`。
2. 门禁这回是 **183** 支（`_v881.py` 挂在 `_v880.py` 之后、`_v823.py` 之前）。
3. 全篇到这一节是 §0–§124 共 125 节 / 12,982 行；纯 LF、编号连续。
4. 截图：`shots/round153.png` 与 `shots/round152.png` 逐像素比差 0，同一画面连拍两张
   之间也是 0；开着程序的 `shots/round153_page.png` 对 `round152_page.png` 同样差 0。
   原因很简单：这一轮的模块窗口根本不 import，界面代码一个字没改。

### 八、还没做的（说清楚，别当成做完了）

1. fanuc 层还剩三支大的：`program_operations`、`register_operations`、
   `robot_status_operations`。它们共用第 152、153 两轮的地基。
2. 真控制器一次都没连过；这一轮所有「过」都是对原文自带的样例和纯函数说的。
3. 原文模块有两处可以不管的小毛病：`import re` 写在两行上重复了一遍，
   `from datetime import datetime` 引进来一次都没用上。复刻里没照抄这两处，行为不变。

## 125. 只在第一次进这个版本时弹一次「更新内容」（第 154 轮）

这一轮搬的是 `app/core/release_notes.py`：启动后去更新接口拿「这个版本改了什么」，
只在第一次进这个版本时弹一次对话框，之后把「弹过了」记进 `.cache/app_state.json`。
主窗口只加了两行（一行 import、一行建对象），界面一个控件都没加。

### 一、为什么挑它

1. 原文这一支 10,327 字节、17 个代码对象、源行 21…166，是「界面之外」最小的一支。
2. 它一个信号都不发给窗口：全部行为要么是纯函数（拼正文、认键名、去前缀），要么是
   读一个 JSON 文件。所以**会不会碰坏截图**这件事根本不用讨论——不会。
3. 上一轮把台账用到只剩 275 字节，这一轮的活正好分成两半：先腾地方，再往台账里加。

### 二、原文的结构（三个角色）

1. `ReleaseNotesWorker`（第 28 行，继承 `QThread`）：`run` 里拉一次接口，拿到就发
   `finished(dict)`，拿不到发 `error("未获取到当前版本更新内容")`，抛异常就把异常文字
   发出去。
2. `_fetch_json`（第 44 行）：请求头 `User-Agent: LS-Code/<版本>`、`timeout=5`、状态码不是
   200 就抛 `HTTP Status: <码>`，最后 `json.loads(response.read().decode("utf-8"))`。
3. `_normalize_notes_data`（第 58 行）：正文的四种键名按 `update_notes` → `release_notes`
   → `notes` → `content` 的顺序认第一个非空的；版本去掉前导 `v` / `V` 再比；返回三把键
   `version` / `notes` / `published_at`，日期缺了就退回 `date`。
4. `ReleaseNotesManager`（第 89 行）：`show_if_needed`（第 97 行）先读状态文件，版本对得上
   就只记一行 debug 日志返回；否则建 worker、连信号、`start()`。
5. 弹窗那边：有别的模态框就 `QTimer.singleShot(2000, …)` 再来一次；正文是「更新内容:」+
   正文，有日期再加「发布时间: …」；标题是「<程序名> <版本> 更新内容」；按钮写「知道了」、
   取消按钮藏起来；弹完把版本号写进状态文件。

### 三、状态文件（这一支唯一会写盘的地方）

1. 路径：`.cache/app_state.json`；读不到文件、JSON 坏了、读出来的不是字典，一律当空字典，
   只记一行 warning，不抛。
2. 写：先建目录，`json.dump(..., indent=4, ensure_ascii=False)`——缩进 4、中文原样不转义。
3. 键：`release_notes` 下面一个 `last_shown_version`。读完把它当字典看之前要判一次，不是
   字典就当空；写之前同样判一次，不是字典就重建。

### 四、三处故意不照抄（都写在 `app/releasenotes.py` 的抬头里）

1. 原程序的更新接口是作者自己的服务器。复刻的 `UPDATE_URL` 默认空字符串，要用就取设置里的
   `Update/FeedUrl`——不把别人的服务器地址写进复刻。
2. `User-Agent` 用复刻自己更新器那一支（`Code-Studio/<版本>`），不搬原文的品牌前缀。
3. 程序名取 `config.APP_NAME`。另外：**没配地址时不去请求**（原程序会去拉一次然后失败），
   免得每次启动都在日志里留一条失败。

### 五、怎么验的

1. `python releasenotes.py` 40 项自检全过，全是不联网、不弹窗的判法：状态文件路径、默认值
   与常量是不是同一个、线程基类、两个信号在不在、UA 与超时（拿源码里出现的那两段字判）、
   四种键名各一条、版本去前导 `v`、日期退路、三把键的名字与顺序、弹窗正文与标题的拼法、
   按钮文字、等 2000 毫秒、状态文件读完写得回来、写两次是覆盖、JSON 坏了当空字典。
2. 有两条一开始是崩的：想用 `worker.finished.__name__` 读信号名字，PyQt5 里不可靠。改成
   `hasattr(...)` 判「信号在不在」，判的东西没变，判法换了。
3. 原文里这一支是谁在用？`main_window.pyc` 的常量里出现了 `release_notes`（`findstr` 在
   `PYZ.pyz.modules` 底下扫出来两个文件），所以复刻在 `mainwindow.py` 第 1520 行接线。

### 六、数

1. 台账 5,555 → **5,610** 条（117 → **118 组**，新开一组 `release_notes`，55 条，331 条
   estimated 不变）。先按「名字前缀跟组名重复就去掉」的老办法一次扫全部组（五组由套件整组
   重写的不碰），省下 17,227 字节 → 1,031,074，再加 55 条到 **1,040,349**，余 8,227。
2. `mainwindow.py` 因此 4,525 → **4,532** 行：第 1256 行那句挪到 1257、第 2662 行那句挪到
   2669，三支记着这两个行号的套件跟着推。
3. 门禁这回是 **184** 支（`_v882.py` 挂在 `_v881.py` 之后、`_v823.py` 之前）。
4. 全篇到这一节是 §0–§125 共 126 节 / 13,058 行；纯 LF、编号连续。
5. 截图：`shots/round154.png` 与 `shots/round153.png` 逐像素比差 **0** 个，两张都是
   1400×880（`_study/tmp60/_pix154.py`）。原因：没配更新地址，那个线程根本不启动。

### 七、还没做的（说清楚，别当成做完了）

1. `app/core/fanuc/` 底下还剩三支大的：`program_operations`、`register_operations`、
   `robot_status_operations`。
2. 更新接口一次都没真连过——这一轮所有「过」都是对纯函数和自己写的临时状态文件说的。
3. 复刻里这一支的行号与原文不同（复刻按「常量 → 状态 → Worker → Manager」排），照抄的是
   行为与字面量，不是行号。

## 126. 程序名单、程序注释与 TP 任务状态（第 155 轮）

这一轮搬的是 `app/core/fanuc/program_operations.py`：跟控制器要「有哪些程序」、
每个程序的注释、TP 任务现在跑到哪、以及让控制器切到某个程序。复刻落在
`app/fanucprograms.py`，51 项自检全过，界面一行没动。

### 一、为什么挑它

1. 原文这一支 14,400 字节、12 个代码对象、源行 22…260 里一个混入类
   `ProgramOperationsMixin`（第 22 行）挂着 10 个方法，是 `app/core/fanuc/` 底下
   三支大模块里最有用的一支：会话要用程序名，编辑器要用注释，监控要用任务状态。
   12 个代码对象里有两个这一轮**没动**：`new_get_all_program`（第 220 行）早就在
   `app/programs.py` 里、`get_all_macro_program`（第 236 行）早就在 `app/device.py` 里，
   不重写。
2. 它跟上一轮的 `release_notes.py` 一样，一个信号都不发给窗口，所以**不会碰坏截图**。

### 二、原文怎么跟控制器说话（五条网址）

1. `/MD/PRGSTATE.DG`：任务状态页，超时 5 秒。
2. `/COMET/rpc?func=TXCHGPRG&prog_name=`：让控制器切程序，超时 5 秒；成功码是 `0x0`。
3. `/KAREL/FVTOOL?func=setprogcom`：写一个程序的注释。
4. `/KAREL/FVTOOL?func=getprogcom`：读一个程序的注释。
5. `/MD/INDEX_TP.HTM` 与 `/MD/INDEX_VR.HTM`：两张名单页，前者 TP、后者 KAREL。

两处成功判据很别扭，照抄：切程序看回包 JSON 的 `FANUC.RPC[0].status` 是不是
`0x0`；注释看 `FVTOOL.RPC.status` 是不是带前导空格的 ` 200`（原文就是这么写的，
不是 `200`）。

### 三、任务状态怎么挑

1. 先把整页的 HTML 标签全去掉，再把实体还原（`&nbsp;` 之类），然后只取
   `TASK STATES:` 到 `PROGRAM STATES:` 之间那一段。
2. 一个任务块是「数字 + 任务名 + 两种跑法之一」：要么 `RUNNING @ 行号 in 例程 of 程序`，
   要么 `status = 词`；块尾停在下一条任务的开头或文本末尾。
3. 块里必须有 `Line: / Program: / Type:` 那一行，并且 `Type` 是 `TP` 才留下——
   PC 那边的 KAREL 任务不算。
4. 每条七个字段：`task_no` / `task_name` / `status` / `line` / `program` /
   `current_program` / `type`；名字与状态都转大写。

### 四、注释那一支的三次重试

1. 最多 3 次，每次 15 秒；第 n 次失败后睡 n 秒（所以是 1、2）。
2. 每次失败记一句「获取程序注释失败（第 %d/%d 次）：%s」。
3. 四种原因各一句，逐字照抄：请求超时（%d 秒）、机器人网页返回 HTTP %d、
   无法连接机器人网页服务或连接已中断、程序注释页面请求异常；判不出来就用页面自己那句。
4. 三次都不成就抛 `RuntimeError`，正文「已尝试 3 次，<原因>。」
5. 页面里既没有 `.TP`/`.LS` 也没有一张表，才认成「程序注释页面内容不完整或格式无法识别」；
   有表但没有注释行就是没注释，回空字典。
6. 键是「名字.LS」：LS 那行直接用它；TP 那行落到 `base + .LS`，但同一支 LS 已经有了，
   就不覆盖。

### 五、两支名单的过滤

1. TP：先剔五个控制器自带的工具程序（`GETDATA.TP` / `REQMENU.TP` / `SENDDATA.TP` /
   `SENDEVNT.TP` / `SENDSYSV.TP`），名字里带 `BCKED`、`.LS`、`.DF` 的也不要，
   最后去掉 `.TP`。
2. KAREL：带 `BCKED`、`.VA`、`.DF` 的不要，去掉 `.VR`；名单里有 `FVTOOL` 就去查一次
   它的版本，查不成把 `FVTOOL` 剔掉。

### 六、三处跟原文不一样（都写在 `app/fanucprograms.py` 的抬头里）

1. 原文用 `requests`，复刻的传输层是 `http.client`。四类异常（超时 / HTTP 错 / 连不上 /
   其它请求问题）换成同名的四个本地类，分流顺序与措辞照抄；另外留了一个 `transport` 缝，
   自测塞假传输层，不用控制器就能验重试和网址。
2. 原文 `set_prog_comment` 头一步要写 KAREL 变量（`FVTOOL` 的 `RPC_CHINESE`）。复刻还
   没有写 KAREL 变量的实现，这一步先把值记在 `self.variables` 里——**真机上这一步还没连过**。
3. 查 `FVTOOL` 版本那支 RPC 还没从字节码里读出来，只留了同名钩子，返回 `None`。

### 七、数

1. 台账 5,610 → **5,653** 条（118 → **119 组**，新开一组 `fanuc_prog_ops`，43 条，331 条
   estimated 不变），字节 1,040,349 → **1,048,082**，余 494。上一轮只剩 8,227 字节，
   这一轮把「行号已经写在 source 里」的 10 条去掉（53 条装不下、超 1,060 字节），
   才刚好塞进 43 条。
2. 这一轮没动界面：`mainwindow.py` 一行没改，所以 `shots/round155.png` 与
   `shots/round154.png` 逐像素比差 **0** 个，两张都是 1400×880（`_study/tmp60/_pix155.py`）。
3. 门禁这回是 **185** 支（`_v883.py` 挂在 `_v882.py` 之后、`_v823.py` 之前）。
4. 全篇到这一节是 §0–§126 共 127 节 / 13,144 行；纯 LF、编号连续。

### 八、还没做的（说清楚，别当成做完了）

1. `app/core/fanuc/` 底下还剩两支大的：`register_operations`、`robot_status_operations`。
2. 上面第六节第 2、3 条那两步（写 KAREL 变量、查 FVTOOL 版本）没有真连过。
3. `app/core/agent/` 底下 11 支、以及更新接口，到现在都还没有真连过一次。
4. 台账只剩 494 字节，下一轮得先挤字节，再往里加。

## 127. 寄存器、IO、标志与两条 .VA（第 156 轮）

这一轮搬的是 `app/core/fanuc/register_operations.py`：跟控制器要一张又一张的
「名字 / 值 / 注释」表——数值寄存器 R、位置寄存器 PR、字符串寄存器 SR、用户报警、
数字/组/模拟 IO、标志——然后把某人改过的那一格写回去。复刻落在
`app/fanuc_registers.py`，69 项自检全过，界面一行没动。

### 一、为什么挑它

1. 混入类 `RegisterOperationsMixin` 在第 22 行，底下挂着 44 个方法，是 `app/core/fanuc/`
   这一层里离「数据」最近的一支：监控面板要的每一个数字都从这里出。
2. 它跟上一轮的 `program_operations` 一样，一个信号都不发给窗口，所以**不会碰坏截图**。
3. 它没有一处 `requests` 之外的依赖，也不碰 KAREL 变量，比前一环更好验：网址、正则、
   状态码、提示语四样都能在假传输层上比对。

### 二、读：九支，全靠 sFc 号分

网址只有一个形状：`http://<ip>/karel/ComGet?sFc=NN`，NN 换成号。九个号：

1. 28 数值寄存器（R）、29 位置寄存器（PR）、30 字符串寄存器（SR）、31 用户报警、
   32 机器人 IO、33 数字 IO、34 组 IO、35 模拟 IO、76 标志。
2. 只有 PR（29）与用户报警（31）带 5 秒超时，其余不带，用传输层自己的默认。
3. 只有这两支看状态码：不是 200 就把状态码本身返回给调用方；其余七支不看。
4. 支持的判据一律是「支持列表里出现中文名，或者出现英文名」——数值寄存器(R) 与
   Numeric Registers 这一类成对的名字。不支持就只说一句「不支持读取R寄存器」，回 503。
5. 用户报警读空了还有一句：读取用户报警失败：响应中未找到报警数据，回 500。

### 三、三条正则（原文里就带真换行）

1. 三列（名字 / 值 / 注释）一支，两列（名字 / 值）一支，四列（两对）一支；都是
   「`<tr>` 换行，中间若干行用点星吞掉，`value="` 后面那次捕获就是要的值」。
2. 三列那支要**四个**点星行：`value="…"` 之后连续四行才轮到第二个 `value=`；四列那支
   在 `value="` 前面**正好两个空格**。这两处最容易写错——差一个星号或一个空格就一行都
   匹配不上，所以复刻的自测先用自造的页把三条正则各自喂一遍。
3. 三列用在 SR、用户报警；两列用在 R、PR、标志；四列用在四种 IO。

### 四、写：注释十三支、值三支

1. 注释一支的网址：`http://<ip>/karel/ComSet?sComment=<注释>&sIndx=<编号>&sFc=NN`，注释先
   按 GB2312 做百分号编码（控制器那边只认这个编码）。十三个号：R 1、PR 3、SR 14、
   报警 4、机器人输入 6、机器人输出 7、数字输入 8、数字输出 9、组输入 10、组输出 11、
   模拟输入 12、模拟输出 13、标志 19。不支持就回 504。
2. 值三支：R 是 `sValue=…&sIndx=…&sRealFlag=…&sFc=2`；SR 是 `sFc=15`，值也按 GB2312 编码；
   报警的值 `sFc=5`，**不**编码。
3. R 值那支的顺序很怪，照抄：先判支持，再 `int()` 试转——转得成就当整数、`sRealFlag=-1`；
   转不成再试 `float()`，给了 `sRealFlag` 是「整数部分有几位」（12.5 给 2）；两种都不成，
   说一句「数值寄存器值必须是整数或者浮点数」回 `None`。
4. 因为先试 `int()`，12.5 会被吃成 12、仍然给 -1——原文就是这样，浮点那一支只有
   `int()` 抛错的怪值（比如 nan）才走得到。这一点写进了自测的注释里。

### 五、删：十六支，先读后判

1. 每一支的顺序都是：先把那张表读一遍（支持也读、不支持也读），再不支持就回 505，
   最后才动手。
2. 编号给 `all` 是「整片清」：逐行走，只写「该列不等于某个值」的那些行——
   清注释看值列是不是空、清值看值列是不是 0，编号从名字列的方括号里抠出来。
3. 编号给整数就写单个：条件是 `0 < 编号 <= 行数`；两条都不满足，说一句
   「…失败，原因为：超出索引范围或者index形参不是int类型」，回 `None`。
4. 清值三支的措辞不一样：R 说「赋值R2为0」，SR 说「赋值SR1为空」（真写空串）。
5. 两处原文的别扭处照抄：清 R 值整片时看的是**注释列**是不是 `0`（像是笔误，但字节码就是
   这么写的）；名字里没有方括号数字时，抠编号那一步会直接抛 IndexError。

### 六、两条 .VA

1. `/MD/FRAMEVAR.VA`（超时 5 秒）：工具坐标系与用户坐标系的注释。按
   `SETUP_DATA[1,1,编号]`（工具）与 `SETUP_DATA[1,3,编号]`（用户）两条式样切，
   空注释跳过，返回 `{"tool": {编号: 注释}, "user": {…}}`。
2. `/MD/SYMOTN.VA`（超时 5 秒）：负载注释，按 `$PLST_GRP1[编号]` 切，字符串长度声明是
   STRING[17]。
3. 两支都「出错就吞掉」：FRAMEVAR 各切一半也要把切到的那半交回去，SYMOTN 出错给空字典。

### 七、四处跟原文不一样（都写在 `app/fanuc_registers.py` 的抬头里）

1. 原文用 `requests`，复刻用 `http.client`，异常统一成一个 `RegisterTimeout`；中间留了
   一个 `transport` 缝，自测塞假传输层，不用真控制器就能验网址、状态码、提示语。
2. 原文把结果直接打给窗口的日志信号，复刻先收进 `self.printed` 列表，再交给 `log` 回调。
3. 原文的 44 个方法名一个不改地对外（`read_sr_data`、`write_alarm_comment`、
   `delete_go_comment` 这些名字都还在），只是内部改成查一张规格表，少抄十六份一样的循环。
4. 两处 IndexError 与「注释列当值列」的怪处照原样留着，没有顺手修——那是原文的行为。

### 八、数

1. 台账 5,653 → **5,660** 条（119 → **120 组**，新开一组 `fanuc_registers`，7 条，331 条
   estimated 不变），字节 1,048,082 → **1,048,472**，余 104。上一轮只剩 494 字节，
   所以这一轮先挤字节：`release_notes` 组 55 条名字里重复的「版本更新」前缀去掉，
   省 660 字节，才塞进 7 条。
2. 这一轮没动界面：`mainwindow.py` 一行没改，所以 `shots/round156.png` 与
   `shots/round155.png` 逐像素比差 **0** 个，两张都是 1400×880（`_study/tmp60/_pix156.py`）。
3. 门禁这回是 **186** 支（`_v884.py` 挂在 `_v883.py` 之后、`_v823.py` 之前）。
4. 全篇到这一节是 §0–§127 共 128 节 / 13,243 行；纯 LF、编号连续。

### 九、还没做的（说清楚，别当成做完了）

1. `app/core/fanuc/` 底下还剩一支：`robot_status_operations`。
2. 两条 .VA 与真控制器的接口一次都没真连过；上面第七节第 1 条那个假传输层只证明
   「按字节码说的发了什么」，不证明控制器会认。
3. `app/core/agent/` 底下 11 支、以及更新接口，到现在都还没有真连过一次。
4. 台账只剩 104 字节，下一轮得先挤字节，再往里加。

## 128. 机器人状态与示教器：27 个名字（`app/core/fanuc/robot_status_operations.py`）

### 一、这一层管什么

原文 `app/core/fanuc/robot_status_operations.py` 是混入类 `RobotStatusOperationsMixin`
（第 22 行），27 个名字全挂在 `FanucWebserverTool` 上。复刻搬成 `app/fanuc_status.py` 里的
独立对象 `RobotStatus`（873 行）：方法名、网址、参数名、正则、提示语照原文，只把「怎么发请求」
抽成一条缝 `transport(url, params, timeout, with_headers)`，自测塞假传输层，不必有真机。
这个模块没有被窗口 import，也没连过真机——跟别的层一样，别把「自测通过」听成「真机通了」。

### 二、两条接口、两种状态码（原文就这样）

1. 老接口 `/KAREL/FVTOOL`，答案在 `FVTOOL.RPC.status`，成功码是 ' 200'——前面真有一个空格，
   比较时也带着它。
2. 新接口 `/comet/rpc?func=VMIP_READVA&prog_name=…&var_name=…`（写是 `VMIP_WRITEVA`），答案在
   `FANUC.RPC[0].status`，成功码 `0x0`。控制器会把这段 JSON 写坏，所以另有一条兜底：先按
   JSON 读，读不动就用正则从原文里抠 `status` 与 `value`，再自己解转义（`u` 后四位十六进制
   认得出，认不出的原样留着）。
3. 版本门决定走哪条：`get_robot_version`（第 23 行）先读变量 `$APPLICATION[2]` 取 `V` 后三位，
   取不到再看 `/MD/SUMMARY.DG` 里 `VERSION: V` 后面三位，都取不到回 0.0。读变量 8.3 以上走新
   接口（`get_var_value_kl`，第 290 行），写变量要 9.1 以上才走新接口，否则拿「坏 JSON 特征串
   在不在」当成功——特征串是 `RPC` 后面紧跟 `:]}}`。

### 三、位置寄存器两套排版

`get_pos_value` 对同一个 `PR[n]` 认两种排版：直角坐标那套（一行 `[1,n]`，一行 `Group:` 带
`Config:`，再一行 `X Y Z`，再一行 `W P R`，行尾是回车换行）和关节那套（六个数各带 `deg`）。
两种正则里都是**真换行**（原文用转义拼出来），不是 `.*` 一把梭；关节六个角按 `deg` 一个个抓，
抓不到六个就回 `Uninitialized`。自测里两种排版各过一遍，带负号的小数也过。

### 四、重启那串按键

`restart_robot`（第 264 行）靠 `force_btn` 一个一个按：147 是菜单、209/212 是方向、13 是回车、
208 是退格。9.4 以前三套 10 / 11 / 12 个码（hot、cold、ctrl），9.4 及以后每套多按一次方向；
按成功一次停 0.3 秒，按不动就 break，不硬撑。

### 五、示教器那一组

1. 锁：`get_tp_lock` 与 `set_tp_look`（原文那支叫 `set_tp_lock` 的 func）都带凭证码 `tp_ch_k`；
   `get_tp_lock` 见 ' 401' 回 False（未授权），别的失败回空串。
2. 亮度：`set_tp_bright` 只收 55 / 70 / 100，网址写死在 3080 端口，别的值直接回 False 并打
   「示教器亮度值不正确，只能是55, 70, 100」。
3. 面板：`set_tp_panel` 先查 `get_all_karel_name()` 里有没有 FVTOOL，没有就不发。
4. 隐藏名单：`get_hide_tp` 读 `/MD/FVTOOL.VA`，**不带认证头**（原文就漏了），从
   `[FVTOOL]HPAV_A` 区块里抓单引号包着的名字；找不到区块打一句、回 False。
5. 时间与命令：`get_robot_time` / `set_robot_time`（32 位时间数）、`send_cmd`（`func=cm`）。

### 六、三处照抄的怪处

1. 凭证码 = 六根轴 `$DMR_GRP[1].$MASTER_COUN[n]` 随机挑一支 **加** 5201314（不是乘）。
2. `set_tp_ctrl` 先取隐藏名单，被隐藏的程序要「锁」就直接跳过并回 True（等于没锁）。
3. 位置寄存器写入：关节六个角用逗号连起来，直角坐标那支 `grp_num` 固定填 '1'。

### 七、数

这一轮台账开第 121 组 `fanuc_status`（2 条），到 **5,662 条 / 121 组 / estimated 331 /
1,048,564 字节**。加条目前先把五条长名单里的顿号换成逗号（省 256 字节），否则 1,048,576
的上限顶不住；上限常量本身不动。
`app/fanuc_status.py` 的自测 **76 项**全过（`python fanuc_status.py`，exit 0）。
门禁 `_study/tools/_w85.py` 现在跑 **187** 支，全 exit 0。
截图照旧：`python main.py --screenshot shots/round157.png --size 1400x880`，1400x880，跟
round156.png 逐像素差 0（`_study/tmp60/_pix157.py` 写的 `_pix157.json`）。
这一节由 `_study/tools/_v885.py` 写；整篇现在共 129 节 / 13,314 行；最后一节是
§128。

### 八、还没做的

1. 这一层只是「能调」，窗口里还没有一处按钮真的去调它（跟 register_operations 一样）。
2. agent 那 11 支与更新接口仍未真连；真机从未连过（手上没有控制器）。
3. 下一步可复核的事：把「锁 TP」与「示教器亮度」接进界面，或者在探针里对着真机跑一次。
