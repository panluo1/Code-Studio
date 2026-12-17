# 剩余清单
> 这张表是脚本算出来的，跑 `python -u -X utf8 _study/tmp60/_cov60.py` 重新生成；别手改，改了下次跑就没了。

`COVERAGE.md` 说「已经碰过哪些」，这份说「还剩哪些、先做哪个」。分组是按原文目录＋功能切的，顺序是建议（推断），不是原文有这种分法。

## 一、数字
- 原文 `app/` 下 **181** 个模块；已有复刻代码 **153** 个，只做了一部分 **0** 个，读过没落代码 **1** 个，本次扫描没找到引用 **27** 个。
- 没到「已复刻」的合计 **28** 个（部分 0 + 读过 1 + 没找到引用 27）；其中 **27** 个、452.6 KB 按用户要求暂缓（AI 助手那一层），不算进待办。剩下的 **1** 个、863.8 KB 才是真待办，占全部体量的 **21.4%**——这就是「还差多少活」能给出的最硬的一个数。
- 但体量不等于工期：一个 3 KB 的对话框可能比 50 KB 的常量表更费时间。
- **按用户要求暂缓的 27 个、452.6 KB**（AI 助手那一层）：不算进上面的待办，也不删记录——明细表里一行不少；要恢复就从 `core/agent/client.py` 接着往下做。

## 二、六组，按建议顺序

| 顺序 | 组 | 待办模块 | 体量 |
| --- | --- | --- | --- |
| 1 | 编辑器内核 | 0 | 0.0 KB |
| 2 | 设备与文件收发 | 0 | 0.0 KB |
| 3 | 语法内核（ASBN） | 0 | 0.0 KB |
| 4 | 主窗与对话框 | 0 | 0.0 KB |
| 5 | AI 助手 | 0 | 0.0 KB |
| 6 | 资源与图标 | 1 | 863.8 KB |

### 1. 编辑器内核（剩 0 个，0.0 KB）

**这一组是什么**：打字时手会碰到的那些：行号、折叠、缩进参考线、块匹配、查找替换条、快速打开、语法高亮器本体、加载遮罩、提示气泡、格式化、补全 snippet 的占位符跳转。

**还差什么**（以下是判断，不是原文写的）：
- 第 62 轮把行号、配对高亮、查找替换、背景图、语法高亮器五块在 `editor.py` / `panels.py` 里写了原文模块名，并核过原文的函数名——所以这几个从「没找到引用」变成「已复刻」或「部分」；缩进参考线、自动注释、用户报警、加载遮罩、格式化后来一轮一轮补；到第 89 轮格式化（`core/formatter.py` → `formatter.py`）也进来了，第 90 轮补全 snippet 的解析（`ui/editor_parts/snippet_parser.py` → `snippet_parser.py`）、第 91 轮标签关闭的无界面逻辑（`ui/components/editor/tab_lifecycle.py` → `tablifecycle.py`）、第 92 轮自动注释与用户报警这两块（`ui/editor_parts/mixins/auto_comment_mixin.py` 与 `user_alarm_mixin.py` → `alarmcomments.py`，编辑器里叫 initAutoComment / initUserAlarmHints 的那几支也接上了）、第 93 轮图标名清单（`resources/icon/icons.py` → `icons.py`，11 个名字与拼路径的规则）与编辑器包的导入面（`ui/components/editor/__init__.py` → `editorpackage.py`，原文三个名字落到复刻那个 `EditorArea`）、第 94 轮「保存时问你要哪种格式」那一框（`ui/save_format_dialog.py` → `saveformat.py`，四个按钮与那句小字照抄）与保存那条线的话术与落盘（`core/controllers/save_operations.py` → `saveroute.py`，LS / TP / 全部三支）、第 95 轮 Ctrl+P 那个浮层（`ui/components/quick_open.py` → `quickopen.py`，筛选、行绘制、盒子尺寸照抄）与它跟资源树/设备/最近打开的衔接（`ui/main_window_parts/mainwindow_quick_open.py` → `mainwindow.py` 上的同名八个方法）也进来了。
- 第 96 轮「调用位置」结果区（`ui/components/program_call_panel.py` → `callpanel.py`，标题、三行说明、快照那行、状态与进度照抄）与接线的八个方法（`ui/main_window_parts/mainwindow_program_calls.py` → `callsearch.py` 加 `mainwindow.py`，三道门与双击前核对），后台那条线（`core/workers/program_call_search_worker.py` → `programcalls.py`）也进来了。
- 第 97 轮那几条谁都在用的小工具（`core/utils.py` → `fileutils.py`：换行归一、深浅主题判断、从程序文本里抠注释、把一堆路径收成 .ls/.pc/.tp 清单、读文件时按 utf-8 → gbk → latin-1 试编码、认「这段 GBK 是不是读错了」、照 `config/system_rules.json` 判系统文件）也搬进来了，顺手修掉一个真 bug：原文那段「按顺序试编码」在复刻里把编码当成了 `buffering` 传，等于只试过 utf-8。
- 第 98 轮窗口「先出来再准备」那一段（`ui/main_window_parts/mainwindow_startup.py` → `startup.py`：四个阶段名与顺序、首帧与心跳、就绪前排队、失败话术）也搬进来了，第 99 轮接着搬「远程打开一份程序怎么记账」那一段（`ui/main_window_parts/remote_open.py` → `remoteopen.py`：请求编号、按线程记的条子表、12 秒看门狗、耗时与「覆盖旧请求」的警告）。
- 剩下那些 mixin 大多**已经有对应实现、只是没在注释里写模块名**，所以先进 `editor.py` 按关键词核对，缺的补上，别推倒重写。
- `highlighter.py` 决定关键字/数字/注释的颜色分不分得对，属于「看着一样」的基础。

这一组已经清空。

### 2. 设备与文件收发（剩 0 个，0.0 KB）

**这一组是什么**：跟示教器打交道的那一层：FTP 上传下载、Web Server 的状态/寄存器/IO 读写、后台 worker、把程序按格式重组、版本说明、更新包、日志与崩溃处理、路径（备份放在哪）。

**还差什么**（以下是判断，不是原文写的）：
- 复刻的 `device.py` 已经能登录 FTP、探测端口、读写程序；**寄存器/IO 的实时读写还没接**（`register_operations.py`、`io_operations.py`、`robot_status_operations.py`），这条接上，「监控面板」从摆设变成真数据。
- `formatter.py` 决定存盘时行号/分号怎么摆，复刻现在按 `lsfile.py` 里的规则做，要不要再跟原文对一遍，看 `MECHANICS.md` 已有的节。
- `app_paths.py` 第 76 轮补完了（`apppaths.py`：缓存/历史/更新器目录都从它出，备份放 `<工作目录>/.cache/history/…`），所以这条只剩「以后真要搬到用户数据目录再改一处」。
- `core/controllers/batch_operations.py` 第 77 轮补完了（`batchops.py`：三条动作的确认、保存目录、带时间戳的子目录、进度文字与三条结果消息都照原文），「下载全部」不再走主窗口里那个自己拼的私有方法。
- `core/update_package.py` 第 78 轮补完了（`updatepackage.py`：清单四条判据、包路径、1 MiB 分块的摘要、装包前的六道关都照原文，`updater.py` 里原来自己抄的那一份退成转发）。
- `release_notes.py` / `crash_handler.py` 是「用户不常看但出事时救命」的一批（`logger.py` 那一块第 74 轮已经补完：11 个公开名字接在 `applog.py` 里）。

这一组已经清空。

### 3. 语法内核（ASBN）（剩 0 个，0.0 KB）

这一组已经清空：最后一个 `core/asbn/motion_options.py`（50.1 KB）在第 180 轮搬成 `asbnmotionoptions.py`，接在 `validator.py` 里 `asbnequipment` 之后。

**这一组是什么**：原文的语句解析内核：把一行 TP 指令拆成「动作 + 位置 + 选项 + 末尾修饰」，再判断参数合不合法。按领域分了焊接、视觉跟踪、码垛（applications）、运动选项、IO、控制、设备属性等十几个表。

**还差什么**（以下是判断，不是原文写的）：
- 第 121 轮不动代码，只把「定义之外还写着那三个字」的九处逐处点名（八处是窗口与 Toast 的标题、一处是 `asbnparser.py` 的注释举例，拿等级比大小的 0 处）：台账加一组 `level_words_registry` 16 条（5,118 → 5,134 条、102 → 103 组、estimated 仍是 326），`MECHANICS.md` 加 §94 成 §0–§94 共 95 节 / 10,125 行，门禁 151 → 152 个套件；窗口照旧重出一张，跟上一轮那张逐像素比 1,232,000 个像素、差 0 个。
- 第 120 轮把界面那三支也接到同一处定义上（界面收口，界面一个像素没变）：编辑器画错误竖线、代码问题面板按等级上色、主窗口给 AI 助手报条数，原来都拿中文（错误 / 警告 / 提示）比大小，这一轮改成引用 `asbnmodels.PANEL_ERROR` / `PANEL_WARNING`，界面里的等级字面量 6 处 → 0 处，`editor.py` / `panels.py` / `mainwindow.py` 各加一行 `import asbnmodels`；两个消息框标题与 `LOAD_ERROR_TITLE` 这三处写着同样的字却是标题，故意没动。改前改后截图逐像素比 1,232,000 个像素、差 0 个。同一轮台账加 18 条（组 `ui_level_words_shape`，5,100 → 5,118 条、101 → 102 组、estimated 仍是 326），MECHANICS.md 加 §93。
- 第 119 轮把三个中文等级词本身也收成一处（后端收口，不改界面）：`PANEL_LEVELS` 里那三格（错误 / 警告 / 提示）原来在 `attributes` 的 `ERROR`/`WARN`/`INFO` 与 `validator` 的三个常量里又各写了一遍字面量。这一轮 `PANEL_LEVELS` 是唯一的写法，另开 `PANEL_ERROR` / `PANEL_WARNING` / `PANEL_INFO` 三个名字直接指向表里那三格，`PANEL_CONFIDENCE` 的键换成它们，`validator.LEVEL_CODES` / `LEVEL_NAMES` 由 `LEVELS` 现推；`attributes.py` 与 `validator.py` 里的中文等级字面量九处 → 0 处。改前改后各喂八个等级词给三支：22 格、不一样的 0 格，只多一格（新名字 `PANEL_ERROR`，改前没有）。同一轮台账加 17 条（组 `level_words_shape`，5,083 → 5,100 条、100 → 101 组、estimated 仍是 326），MECHANICS.md 加 §92。
- 第 118 轮把「等级词换中文」收成一处（后端收口，不改界面）：「这个词显示成什么」原来写成 `PANEL_LEVELS.get(level, "提示")`，六处各写一遍，其中四支解析器还各自抄了一份 `PANEL_LEVELS` 字典（`asbnparser` 那份多留一个同值的 `not_implemented`）。这一轮只在 `asbnmodels` 里留一张表和一个小函数 `panel_level(level)`，兜底写成 `PANEL_LEVELS.get(level, PANEL_LEVELS["unknown"])`，四份抄来的表删掉，六个调用点全改成调它。改前改后各拿八个等级词喂六个出面板条目的入口：6 × 8 = 48 格，不一样的 0 格，六支拿到的是同一个字典对象、同一个函数对象。`asbnparser` 的 `LEVEL_WORDS`（词汇表）留着。同一轮台账加 16 条（组 `asbn_level_shape`，5,067 → 5,083 条、99 → 100 组、estimated 仍是 326），MECHANICS.md 加 §91。
- 第 117 轮把两套报错形状并成一套（后端收口，不改界面）：`asbnvalidation.PanelProblem` 不再自己写字段，改成 `asbnmodels.Diagnostic` 的子类 —— 字段定义只有原文那一份（七个：`line` / `column` / `length` / `level` / `message` / `rule_id` / `confidence`），面板那一条只留两件事：位置参数的次序（等级 / 行 / 列 / 长度 / 话术 / 规则号，老写法不用改）与「列号从 1 起」的约定。`confidence` 按 `PANEL_CONFIDENCE` 由等级补齐，一路往上的 `to_dict()` 不会缺键。`asbnapplications` 里那份 `except ImportError` 的兜底拷贝删掉了，改成从 `asbnmodels` 取；三处 `import` 到的是同一个类对象、`PANEL_LEVELS` 是同一个字典对象，全 `app/` 里 `class PanelProblem` 只剩一处。仍分开的两套各有理由：`attributes.Diagnostic` 多一个 `kind`（五档，按 `KIND_LEVELS` 折成面板三档），`validator.Problem` 是 `core/syntax_validator.py` 的忠实复刻、列名照原文叫 `col`。同一轮台账加 32 条（组 `asbn_diag_shape`，5,035 → 5,067 条、98 → 99 组、estimated 仍是 326），MECHANICS.md 加 §90。
- 第 116 轮把剩下三支也接上同一个底座（接线收尾，不改界面）：`asbnparameters._Parser` / `asbnpositions._Parser` / `asbnprogramcalls._Parser` 各从继承 `object` 改成继承 `asbnparserbase.Cursor`，各自那 4 个游标方法（`more` / `peek` / `take` / `word`）删掉、改用底座上的同名方法，三支自己的帮手（`report` / `once` / `at_symbol` / `skip_to` 等）一个字没动。为收上这几支，`Cursor.peek` 与 `ParserBaseParser.peek` 都加了 `ahead=0` 参数（原来两家的 `peek` 就要往后看一两格，这样的调用点三支里共 12 处），`ahead=0` 时行为与第 115 轮一字不差；底座那一块变成 7,101 字节 / 169 行 / 14 个方法。`WIRED` 3 条 → 6 条，`surface()` 的 `wired` 跟着变 6；`NARROWED` 加一条「游标」说明这是复刻侧的桥。同一轮台账加 39 条（组 `asbn_parser_base_wiring_2`，4,996 → 5,035 条、97 → 98 组、estimated 324 → 326），加条前先把 448 条 `source` 收到 32 字节（958,775 → 946,394 字节）。还纠正了一处旧字面：`PanelProblem` 六字段实测是 `line` / `column` / `length` / `level` / `message` / `rule_id`，没有 `token_text`（§88 那段记的是当时的写法，没回改）。
- 第 115 轮把这一层真的当了底座（接线，不改界面）：`asbnapplications._Parser` 从继承 `object` 改成继承 `asbnparserbase.Cursor`，自己那 8 个游标名（`__len__` / `more` / `peek` / `take` / `text` / `word` / `at` / `at_end`）删掉、改用底座上的同名方法，`Cursor` 那一块 6,263 字节 / 158 行 / 14 个方法；报错那九个帮手（`report` / `reject` / `warn` / `note` / `unknown` / `expect` / `expect_word` / `recover`）和 `PanelProblem` 六字段一字没动；`asbndata.DataParser` 与 `asbnwelding.WeldingParser` 自己不带游标，本来就借 applications 那支，于是跟着一起立在同一个底座上（复刻侧的桥，不是原文调用关系）。`asbnparserbase.WIRED` 记这 3 个消费者，`surface()` 多两个键 `cursor_methods` / `wired`；`RENAMED` 3 条（`models` / `parser_base` / `rules`）、`NOT_REPRODUCED` 只剩 1 条（`rule_data`）。底座与原文仍差一处并写进文档串：走到末尾时 `peek` 给 `None`，原文给语句尾那个记号。同一轮台账加 31 条（组 `asbn_parser_base_wiring`，4,965 → 4,996 条、96 → 97 组、estimated 323 → 324），加条前先把 4,323 条 `source` 收到 32 字节，现在 936.3 KB。
- 第 114 轮搬的是「公共游标、引用检查和错误恢复」这一层（`core/asbn/parser_base.py` → `asbnparserbase.py`：原文 34,988 字节、26 个代码对象、17 个方法、方法字节码合计 17,196（连 `_Stop.__init__` 的 18 字节是 17,214），模块体 122 字节、类体 162 字节；一只能往前、能回退一格、能整队列存取的记号游标，一段三支解析器共用的引用检查（寄存器引用、间接下标 `R[R[1]]`、复合下标 `P[1,2]`、`SR` 注释的 16 字节上限），一套出错后跳到下一条语句接着读的恢复流程；11 条规则号与 19 条中文话术逐字照抄，11/11 与 19/19 命中，原文带点号的串其实是 13 条（另 2 条是碎片 `...` 与 `reference.`）；11,668 字节的 `scan_references` 拆成 7 个有名字的帮手，方法表与字节码合计一个数没动；这一轮只搬没接线，三支解析器仍各带自己的游标，换底座留到第 115 轮；`startup.py` 预载多读一个 `asbnparserbase`，八样变九样。同一轮台账加 62 条，1015.9 KB → 1017.1 KB）。
- 第 113 轮搬的是「焊接、喷涂与轮廓参数」那一层（`core/asbn/welding.py` → `asbnwelding.py`：原文 49,551 字节、19 个代码对象、类在第 13 行、17 个方法、方法字节码合计 21,804，模块体 68 字节、类体 138 字节；轮廓（`CTOOL`／`D`／`L`／`W`／`R`）、接缝（`SEAM_S`／`SEAMVEL`）、焊接控制（`RESET`／`DETECT JOINT`／`SV`／`WC`）、`WELD`／`ARC`／`LASER` 的起弧与收弧、`IC`／`PPS` 工艺指令、`FN`、`BACKUP`、`FUNC`／`PAINT`、`SEARCH`／`TRACK` 都归它管；41 条规则号（9 组前缀）与 180 条中文话术逐字照抄，用 `marshal` 读原文常量池核对，41/41 与 180/180 命中；复刻话术表 198 条比 180 多 18 条不带中文的片段（16 条纯 ASCII 加 2 个全角符号）；认领 7 个名字、改名 4 个、仍缺 1 个（`rule_data`），10 条窄化与 14 条自定判据都写了理由。`parser_base` 这一层原文有（34,988 字节、19 个名字）而复刻还没搬，先借 `asbnapplications` 的游标；`startup.py` 预载多读一个 `asbnwelding`，七样变八样。同一轮台账加 57 条，1006.7 KB → 1015.9 KB）。
- 第 112 轮搬的是「帧、数据、标定、宏和辅助指令」那一层（`core/asbn/data.py` → `asbndata.py`：原文 52,072 字节、30 个代码对象、类在第 18 行、28 个方法、方法字节码合计 22,222，模块体 92 字节、类体 198 字节；`LOCK`／`UNLOCK`、`PL`、`PALLETIZING`、`DIAG_REC`、标定与检测、坐标系与工具编号、`SKIP CONDITION`、`MESSAGE`、限速、区域、数据引用、比较值、`UALM`、编号宏、`PAYLOAD`、`OVERRIDE`、`COL` 都归它管；43 条规则号与 169 条中文话术逐字照抄，用 `marshal` 读原文常量池逐条核对，169/169 与 43/43 命中；认领 11 个名字、改名 2 个、仍缺 1 个（`rule_data`），10 条窄化与 12 条自定判据都写了理由。`asbnkernel` 只转六个子模块、不含这一个，所以 43 / 22 一个数都不动；`startup.py` 预载多读一个 `asbndata`，六样变七样。同一轮台账加 52 条，998.7 KB → 1006.7 KB）。
- 第 111 轮搬的是「`/APPL` 段：应用参数和码垛配置」那一层（`core/asbn/applications.py` → `asbnapplications.py`：原文 60,892 字节、32 个代码对象、类在第 15 行、30 个方法、方法字节码合计 26,858，模块体 72 字节、类体 232 字节；`CYCLE`、`DISPENSE`／喷涂、`MPAS`、`ADPT`、`ZPTM` 与码垛的 `CONFIG`／`BOTTOM`／`PATTERN`／`ROUTE` 四段都归它管，45 条规则号（`appl.*` 33 条、`pallet.*` 12 条）与 194 条中文话术逐字照抄，用 `marshal` 读原文常量池逐条核对，194/194 与 45/45 命中；认领 5 个名字，仍缺 2 个——`parser_base` 与 `rule_data` 的上游那一层只写了最小替身。码垛尺寸方括号里到底几个字段、什么顺序，常量池只留下「数字、逗号、方括号」三样，已记进 `NARROWED`，不拿近似凑。`asbnkernel` 只转六个子模块、不含这一个，所以 43 / 22 一个数都不动；`startup.py` 预载多读一个 `asbnapplications`，五样变六样。同一轮台账加 50 条，990.2 KB → 998.7 KB）。
- 第 110 轮搬的是「程序调用、参数和程序目标」那一层（`core/asbn/program_calls.py` → `asbnprogramcalls.py`：原文 27,532 字节、13 个代码对象、类在第 21 行、8 个方法 + 3 个生成式，模块体 96 字节、类体 74 字节；`CALL` / `RUN` / `WHEN` / `TIMER` / `TC_ONLINE` 与三个程序处理器头（`ERROR_PROG` / `MAINT_PROG` / `RESUME_PROG`）的写法与提示都归它管。这一轮认领 5 个名字——`re`（只有一个正则源串要抄：`TARGET_SPLIT_RE`）、`Diagnostic`、`_integer`、`ARITHMETIC`、`REFERENCES`；68 条中文话术逐字照抄，用 `marshal` 读原文常量池逐条核对，68/68 命中；还缺 9 个名字，其中只有 `ProgramCallsParser` 类体有具体字节数（74），其余拿不到数就写 `None`。`asbnkernel` 只转六个子模块、不含这一个，所以 43 / 22 一个数都不动；`startup.py` 预载多读一个 `asbnprogramcalls`。同一轮台账加 46 条，982.3 KB → 990.2 KB）。
- 第 109 轮搬的是「原文怎么把一行字切成 token」（`core/asbn/lexer.py` → `asbnlexer.py`：原文 14 个名字、27 个代码对象、模块体 302 字节，转储 `.pyc` 33,510 字节；这一轮认领 5 个——两个正则的源串一字不差照抄（主正则 15 个顶格分支、外层 `re.I`，里面 `(?-i:RT_LDR|RT_LD|AP_LDR|AP_LD|OPTM|CTV|PAL_|CS|EV|C|T)` 那一支把「必须大写」压在大小写不敏感之上；行首编号/续行那一条 `^\ufeff?\s*(?:(\d+)\s*:|(:))\s*`）加 `_token`、`_physical_lines`、`logical_statements`（`input_mode` 只收 ls / editor、`;` 收一条、五个节标记单独成条、末条没分号记 `terminated=False`）；剩下 9 个照旧记缺——`_lex_line` 一趟 6,372 字节、`_merge_compounds` 644 字节、七个名字里带 `_pending` 的私有函数，合计 10,532 字节字节码没有反编译器还原不了，不拿近似函数顶。接进已有那层：`asbnkernel` 里 lexer 组那 14 个名字，5 个改成真转发，复刻拿到的名字 38 → 43、缺的 27 → 22；`startup.py` 预载多读一个 `asbnlexer`。同一轮台账加 43 条，975.3 KB → 982.3 KB）。
- 第 107 轮搬的是语法高亮背后那层「规则数据怎么读、怎么写」（`ui/syntax_rule_data.py` → `syntaxruledata.py`：原文 9 个代码对象、184 字节模块体，3 张表——显示名到键名的 `DEFAULT_CATEGORY_MAP` 7 对、键名到中文的 `FRIENDLY_RULE_NAMES` 5 对、排序用的 `PRIORITY_RULE_KEYS` 只有 4 个（int / indirect / pr_idx / label_def，不含 int_comment）——加 6 个函数 `load_syntax_data`（34）/ `category_maps`（43）/ `ordered_definition_keys`（52）/ `friendly_rule_name`（58）/ `available_rule_items`（63）/ `update_rule_fields`（68），最后一支是 1 个数据参数加 8 个关键字参数（label / desc / insert / type / option / priority / offset / pair），空值用 `pop` 删、`type` 与 `option` 取 `split(" ")[0]`、option 再 `upper()`；复刻里 `syntaxrules.py` 的老名字全部改成转发，`syntax_data.py` 读文件那一步换成问它，同一轮台账加 38 条，962.0 KB → 968.7 KB），
- 第 106 轮搬的是那 33 张分类表背后「怎么把数据读进来」那一层（`core/asbn/rules.py` → `asbnresources.py`：根路径 `Path(__file__).resolve().parents[2] / "resources" / "asbn"`、两个文件名 `asbn-rules.json` / `asbn-tokens.json`、三个函数 `rule_data` （原文第 60 行）/ `token_data`（65）/ `compound_index`（76）全挂 `@lru_cache(maxsize=1)`，一个 `try` 都没有；查下来的要紧事实是原文发货那个 exe （9,033,992 字节）里根本没有这两个 json，按 utf8 搜 0 处，所以复刻搬的是「怎么读」、不编假数据，缺文件的 `FileNotFoundError` 照原样留着；同一轮台账加 33 条，952.5 KB → 962.0 KB），第 105 轮搬的是「原文认哪些指令」那 33 张分类表（`core/asbn/rules.py` → `asbnrules.py`：33 个名字 = 26 个集合 + 7 个单个字符串，词合计 241 个、去重 220 个，和上一轮照抄的 41 个池子词面完全一致；7 张写成字符串的按原样留着，因为原文的 `head in 字符串` 是子串判断，改成集合会悄悄改行为。接进已有那层：`KNOWN_HEADS` 237 个词头、`classify()` 多一层 `RULES_SETS`、「语法库未收录」会先问原文的规则表），同一轮还把台账每条 `source` 收紧，1,023.4 KB → 952.5 KB。
- 第 104 轮搬的是「一条语句先交给谁」那层分派（`core/asbn/parser.py` 与 `core/asbn/rules.py` → `asbnparser.py`：15 个解析器类拼成一个 `_StatementParser`、34 行分派表、29 个指令头集合从 `rules` 进来、43 个常量拼出的指令头池，14 条规则号与 23 句原文话术照抄；接进面板的是 `//` 前置、`--` 长注释要末尾分号且不超 245 源字节、`- - -` 子程序分隔至少三个减号且只看前 100 个 token、`LBL[3:注释]` 注释不超 16 源字节且不许 ASCII 控制字符、八个「尚未实现规则」的词头，共 12 处判据）。`rules.py` 当轮只顺出 33 个集合的名字与顺序（哪个名字里装哪些词是第 105 轮才对上的）。
- 第 103 轮搬的是方括号里那个编号与具名参数（`core/asbn/parameters.py` → `asbnparameters.py`：`R[1]` / `AR[GP1:1]` / `R[R[1]]` / `R[...]` 五种编号写法、`32767` 与「39 位整数」两条上限，加 `LE[…]`、`LP[…] LS[…]`、`LS[…]`、`GAS[…]` / `GAS1[…]` / `GAS2[…]`、`PRE_LS[CH=…]` 与 `WIRE_CONTROL` / `POWER_CONTROL` / `MINUTE_OUTPUT_RQ` 三种独立写法，8 条规则号与 39 句原文话术照抄，也接进「代码问题」面板）。
- 第 102 轮接着搬 `/POS` 里每个字段的规矩（`core/asbn/positions.py` → `asbnpositions.py`：`P[1]{GP1: UF/UT CONFIG 六个坐标 / J1…J9 / E1…E3}` 的写法与顺序，坐标值必须带单位、关节必须从 J1 连续、`CONFIG` 字母/转数/逗号、定义名称与花括号，15 条规则号与 58 条原文话术照抄，也接进「代码问题」面板）。
- 第 101 轮先把这层骨架检查搬进来了（`core/asbn/validation.py` → `asbnvalidation.py`：`/PROG` 程序头、六个段的清单、缺 `/ATTR`、`/POS` 花括号、`/MN` 注释抹白、「写了运动指令却没开组掩码」那一条，16 条原文话术与 7 条规则号照抄，并接进「代码问题」面板）。真正的语句拆解（`parser` 那一层与参数表）还是下一步。
- 复刻现在走的是 `validator.py` 里的规则表（够用但浅）：指令名、块配对、跳转标签都查了，**没查参数个数与取值范围**。这块补上，「代码问题」面板才算完整。
- 这批模块的常量池里全是合法参数名，适合一条条抄进 `mechanics.json`，是性价比最高的一块。
- 建议先做 `parser.py` + `parser_base.py` + `models.py` + `rules.py`（框架），再按领域铺表。

| 模块 | 体量 | 关键词出现在 | 建议 |
| --- | --- | --- | --- |
| `core/asbn/motion_options.py` | 50.1 KB | `asbnmotion.py` | 第 180 轮已搬成 `asbnmotionoptions.py`，参数个数与取值的检查随之补上 |

### 4. 主窗与对话框（剩 0 个，0.0 KB）

**这一组是什么**：主窗口剩下的部件与独立对话框：程序对比、保存格式选择、拖入文件的确认、后台活动提示、启动流程、远程打开、AI 面板之外的那些窗口。

**还差什么**（以下是判断，不是原文写的）：
- `program_diff_dialog.py` + `program_diff_rendering.py` 是「程序对比」整块，复刻还没有这个对话框，是这一组里最显眼的一块。
- `mainwindow_startup.py`（第 98 轮）和 `remote_open.py`（第 99 轮）都已经搬进来了：启动的四个阶段、以及远程打开的那本账（编号、条子、12 秒看门狗）都在复刻里；剩下的简化处是下载本身还是同步的，没有真的工作线程。
- `dropped_paths_dialog.py` + `dropped_paths.py` 是「拖进来的东西怎么办」的整套判断（第 73 轮已经补完那张遮罩面板）。

| 模块 | 体量 | 关键词出现在 | 建议 |
| --- | --- | --- | --- |
| `ui/components/monitor_parts/__init__.py` | 0.1 KB | `monitorparts.py` | 第 181 轮已搬成 `monitorparts.py`：原文这是空包标记（0 个名字、0 个字面量、4 字节字节码），复刻也只有一个只有注释的空模块，在 `panels.py` 顶部 import 一次 |

这一组已经清空。

### 5. AI 助手（剩 0 个，0.0 KB）

**这一组是什么**：AI 助手背后真正干活的那层：请求客户端、会话、工具执行（让 AI 去改文件、读监控、动设备）、工具路由与注册、程序分析、证据收集。

**还差什么**（以下是判断，不是原文写的）：
- 复刻的 `agentpanel.py` 只做了**面板与配置页**（外观、渠道保存都齐），背后发请求、执行工具的代码还没有——所以现在点发送是不会有回答的。
- 这一组五百多 KB 字节码，而且真正跑起来需要联网，建议放在最后，并把「不联网就只做静态复刻」写清楚。
- `tool_executor_*.py` 六个文件是同一套工具的六个领域，适合一起做。

| 模块 | 体量 | 关键词出现在 | 建议 |
| --- | --- | --- | --- |
| `core/agent/__init__.py` | 0.3 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/client.py` | 36.7 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/core.py` | 23.6 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/evidence.py` | 10.5 KB | `startup.py` | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/history.py` | 4.5 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/program_analysis.py` | 33.3 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/tool_executor.py` | 12.9 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/tool_executor_device.py` | 18.2 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/tool_executor_editor.py` | 38.3 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/tool_executor_execution.py` | 6.9 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/tool_executor_program.py` | 38.0 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent/worker.py` | 12.4 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent_runtime.py` | 39.9 KB | `agentprocesswidget.py` | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `core/agent_sessions.py` | 31.1 KB | `agentpanel.py` | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/agent_host/__init__.py` | 0.3 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/agent_host/monitor_comment_worker.py` | 6.4 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/components/agent_panel_parts/__init__.py` | 0.2 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/components/agent_proposal_widget.py` | 20.2 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tool_router.py` | 13.9 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/__init__.py` | 0.2 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/common.py` | 0.2 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/lifecycle.py` | 18.1 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/monitor.py` | 5.1 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/project_program.py` | 16.9 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/settings.py` | 18.5 KB | `config.py` | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/agent_host_tools/ui.py` | 19.3 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |
| `ui/main_window_parts/mainwindow_agent.py` | 26.6 KB | — | **暂缓**（按用户要求先不做；要恢复先从 `core/agent/client.py` 接着做） |

### 6. 资源与图标（剩 1 个，863.8 KB）

**这一组是什么**：打包进去的图标资源（一整块 Qt 资源表 + 一份图标枚举）。

**还差什么**（以下是判断，不是原文写的）：
- `icon_rc.py` 是自动生成的资源表（860 多 KB 里几乎全是图像数据），不需要「复刻」，需要的是**同形状的替代图标**：复刻现在用系统自带图标顶替。
- `icons.py` 只有 1 KB，是图标名枚举，值得抄一遍，好让界面上按名字取图标。

| 模块 | 体量 | 关键词出现在 | 建议 |
| --- | --- | --- | --- |
| `resources/icon/icon_rc.py` | 863.8 KB | — | 自动生成的资源表：不抄它，要的是一套同形状的替代图标 |

## 三、能直接拿来排期的三条
1. **先把「看着不一样」的地方收尾**（第 1、4 组）：编辑器内核与那几个对话框，做完界面上就没有明显缺块了。
2. **再做「能连上真机才有意义」的那批**（第 3 组）：寄存器/IO 实时读写接上，监控面板才有真数据——这条也需要一台示教器才能验。
3. **AI 助手（第 5 组）放最后**：体量五百多 KB，而且不联网就只能在纸面上复刻。

## 四、这份清单怎么保鲜
- 每做掉一块，就把复刻里引用原文模块的那行注释写上模块名，再跑一次 `python -u -X utf8 _study/tmp60/_cov60.py`，`COVERAGE.md` 与这份清单会自己变短。
- `_study/tools/_v762.py` 守着它们：行数必须还是原文真实的模块数、标签只有那几种、剩下的模块必须在这份清单里都出现过，否则判失败。
