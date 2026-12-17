# Code Studio — 发那科机器人程序 IDE（复刻）

一个用 Python + PyQt5 写的桌面程序，复刻 `LS Code v26.11.10` 的主要界面和工作方式：
资源管理器、LS/TP 程序编辑区（语法高亮、补全、查找替换）、代码问题面板、
监控面板、深/浅色主题、无边框标题栏和工具栏。

原程序本身也是 Python + PyQt5 + qfluentwidgets 打包出来的（PyInstaller），
所以这里用同一套界面库重写，外观和操作最接近。**没有使用 Rust**：这台电脑上
没有装 Rust 工具链（`cargo` / `rustc` 都找不到），而 Python 3.11 + PyQt5 已就绪。

## 运行

```
cd app
python main.py
```

第一次用需要 PyQt5：

```
pip install PyQt5
```

想看我每一轮改了什么，打开 **`CHANGELOG.md`**（用大白话写的，最新的在最上面）。
要查某个数值的出处，看 `MECHANICS.md`；要查一条条数值本身，看 `mechanics.json`。
想知道**还差多少**——原文 `app/` 下那 181 个模块哪个已经复刻、哪个只是读过、哪个还没碰——
看 `COVERAGE.md`（覆盖表）和 `REMAINING.md`（剩余清单）。

## 现在到哪了

一句话（第 181 轮重算，之后每轮跟着 `COVERAGE.md` 一起改）：**原文 181 个模块里 153 个已经照着重做过**
（153 / 181，按个数 84.5%，按体量 67.4%），0 个做了一半，1 个读过数值还没变成代码
（`resources/icon/icon_rc.py`，是自动生成的图标资源，只记了体积不打算抄），27 个这次扫描没找到引用
（不是没读，是有的功能整块写进了别的文件、没写模块名，要一个个核对）。按用户要求**AI 助手那 27 个模块
（452.6 KB）暂缓**，排到最后，不算进待办；扣掉它，真正要动的是 1 个模块、863.8 KB。

已经能用的部分（都能在窗口里直接点）：

| 部分 | 状态 |
| --- | --- |
| 窗口骨架 | 无边框标题栏 + 顶部一行 50 px 工具栏、文件/编辑/工具/帮助 四张菜单、32 px 状态栏、左资源管理器 / 右编辑器、底部代码问题面板 |
| 编辑器 | LS 行号与 `;` 的显示↔保存互转、语法高亮（配色取自原程序的配色表）、补全弹窗、查找替换、代码块匹配、缩进参考线、缩放、背景图 |
| 补全占位符 | 语法库里 `J P[${1:...}] ${2:100}% CNT${3:100}` 这种条目，挑中之后插进代码的是 `J P[...] 100% CNT100`：第一块自动选中，Tab 跳下一块、Shift+Tab 回上一块、Esc 或点到别处就退出；`R[]` 这种没有占位符的照旧（第 90 轮补的，见 `CHANGELOG.md`） |
| 代码问题 | 语法检查：未收录指令（提示）、块未闭合 / 多余闭合、SELECT 分支顺序、未定义的 `LBL[n]`、注释长度 32 / 64 上限、系统变量与赋值 / 表达式分派那一族（第 178 轮补的，见 `CHANGELOG.md`）、设备类那六族 `GUN` / `PRESS` / `WEAVE` / `FORCE` / `SENSOR` / `SPOT`（第 179 轮补的，见 `CHANGELOG.md`）、运动后面那一串附加选项 `SE` / `SS` / `ALIM` / `ORNT_BASE` / `CS` / `CTV` / `IND.EV` / `PR_CALL` / `SYNCTIME` / `VIA` / `WV` / `TIMER` / `OPT` 与直接输出（第 180 轮补的，见 `CHANGELOG.md`）；`/ATTR` 那一段的十五个字段（第 85 轮补的，见 `CHANGELOG.md`） |
| 一键格式化 | 右键「格式化代码」或 Ctrl+Alt+L：只在 `/MN` … `/POS` 之间动，块首进一层、块尾退回来、`IF` 要带 `THEN` 才算块首、`SELECT` 那一族的分支行逗号对齐；规则从 `config/fanuc_syntax.json` 现读（第 89 轮补的，见 `CHANGELOG.md`） |
| 前进 / 后退 | 编辑位置导航链（第 79 轮补的，见 `CHANGELOG.md`） |
| 快速打开 | Ctrl+P 弹出的小框：一边打字一边把资源树里的程序和「最近打开」筛成一张表，空格分词、`>` 之后只搜程序、回车打开；680 宽、条目自绘、三句空结果话（第 95 轮补的，见 `CHANGELOG.md`） |
| 调用位置 | 程序上右键「查找调用位置」或 Ctrl+Shift+F：左边浮出一块结果区，一个程序一行、展开是「行号 ＋ 那一行代码」，进度条一边扫一边走，点一下跳到那一行；只认明确的 `CALL` / `RUN`，不推断动态目标（第 96 轮补的，见 `CHANGELOG.md`） |
| 标签页 | 开 / 关 / 拖动换位 / 改名 / 按前缀批量关、同名文件加 `[目录]`、改过的缀 ` *`（第 80 轮补的）；标签栏的底色、选中那条线、延时刷新（第 84 轮补的）；关标签时倒着数索引、上传失败的警告框补上缓存与最近备份路径、关掉最后一个远程视图顺手清缓存（第 91 轮补的）；每标签顶边那 2 像素在原文里是常驻的，选中只换颜色 —— 复刻照此改成常驻（第 128 轮补的）；整行两头各留 5 像素、格与格 0 像素（第 136 轮补的）；右端那 3 像素落在栏底色里、不画（第 137 轮定的）；关掉正在看的那格改选前一格、开新标签接在末尾（第 138 轮对的，见 `CHANGELOG.md`）；删/插标签那一刻那声信号照原文只喊一次、喊在挑好格子之后，关左边那格与关唯一那格一声不响（第 139 轮对的）；目标就是当前格时不换页、不喊信号，早退比的是自己那个序号（第 140 轮对的）；装不下时不露滚动箭头、只把最后一格挤出去（第 141 轮对的）；装不下以后靠滚轮把条子横着挪（一格 180 像素、分 24 帧的原样没照抄，当前格不动），挪过之后点哪格还是哪格（第 142 轮对的，见 `CHANGELOG.md`） |
| 新建程序 | 「新建 LS 程序」对话框与文件头（`/PROG` … `/MN` … `/POS` … `/END`）照原程序拼 |
| 连机器人 | 设备连接表单、FTP 登录与写入权限测试、Web Server 探测、强制解锁 KAREL 权限；连上之后那个网页工具一个对象三用（网页 / 状态 / 寄存器）并交给监控面板，程序表与宏表也从它身上要（第 164–165 轮补的，见 `CHANGELOG.md`） |
| 监控面板 | 13 类监控项、1 秒一次轮询、失败与耗时的配色；**真的去机器人读**：每秒按槽里选的类型起一个采集线程（原文 `monitor_worker.py`），读回来按名字填进表格，连接失败/状态码不对/异常各说各的话；改注释那条写回也走原文的写入线程（`monitor_write_worker.py`），8 种回话判定逐条照抄（第 159 轮补的，见 `CHANGELOG.md`） |
| AI 助手面板（**按用户要求暂缓，只保现状不再加功能**） | 会话、附件、权限两档、面板内的「模型配置」页（不把 Key 写盘）、回答时那段时间线（思考分段 + 工具卡片，第 81 轮补的）、多会话（会话目录后台读、切换、新建、删除、清空，第 82 轮补的）、让它在机器人上新建或另存程序（第 83 轮补的）、输入框与对话正文的中文右键菜单（撤销/重做/剪切/复制/粘贴/全选，第 86 轮补的） |
| 加载弹窗 | 机器人那边卡着的时候界面上转起来的那层遮罩：500×180 无按钮面板、来回跑的进度条、举起来的时候整个程序点不动；超时不自己关，而是露出关闭按钮并提示「等待超时，如需继续可点击右上角关闭按钮强制关闭。」（第 87 轮补的，见 `CHANGELOG.md`） |
| 诊断的底子 | 一套结构化诊断的盒子（`Token` / `Diagnostic` / `ValidationResult` / `Statement`）：行号、0 起 Unicode 列号、等级、规则号、置信度，外加一次校验折成「六个键」（`coverage` / `runtime_verified` / `coordinates` / `statement_count` / `counts` / `diagnostics`）；「代码问题」面板照旧写条数，等级明细在提示里（第 88 轮补的，见 `CHANGELOG.md`） |
| 其它 | 端口扫描、TP转LS 说明框、设置页、更新检查、意见反馈、日志导出 |

文档这边的数字：`mechanics.json` **5,662 条 / 121 组**（每条都带原程序的模块与行号），
`MECHANICS.md` **§0–§128 共 129 节 / 13,314 行**。自检套件 **187 个全绿**（`_study/tools/_w85.py`），
`python main.py` 起得来，`python main.py --screenshot shots/round90.png` 出来是 1400×880。
最近一轮（第 181 轮）搬的是监控面板那一包最后一块：原文 `app/ui/components/monitor_parts/__init__.py`。
拆开看它就是**空包标记**——反汇编只有一个 `<module>` 代码对象，字节码 4 字节（一句 `return None`），
名字表 0 项、字面量表 0 项，连模块文档串都没有，整个 `.pyc` 才 140 字节。它的作用只是让
`from app.ui.components.monitor_parts.monitor_panel import …` 这种写法成立。
所以复刻的 `app/monitorparts.py` **只有注释**：注释不进字节码，编译出来跟原文一样是空模块
（0 个名字、0 个字面量），不多一句也不少一句；调用点在 `app/panels.py` 顶部 import 一次。
这也让「主窗与对话框」那一组清零，真正剩下的待办只剩图标资源表一个。
上一轮（第 180 轮）补的是运动语句后面那一串附加选项：原文 `app/core/asbn/motion_options.py`
（51,259 字节、24 个代码对象、一个类 `MotionOptionsParser`），管的是 `SE` / `SS` / `SS_EXT` 的速度倍率、
`NOM` / `EPC` / `ACC` / `CT` 这几个带一个整数的选项、`ALIM`（编号加加速度限制）、`ORNT_BASE` 的方向基准、
`CS` / `CTV` 的转角、`IND.EV…`、`PR_CALL(…)` 的程序调用参数表、`SYNCTIME`、`VIA SCRA`、`WV`、
`TIMER` / 定时定距动作（时间或距离 + 单位，再加一个动作）、`OPT` 字段，以及运动后面直接跟的 `DO[1]=ON` 这类输出。
复刻是 `app/asbnmotionoptions.py`（1,991 行 / 77,084 字节）：38 个规则号与 141 条话术逐字照抄，
每条话术都能在 `motion_options.pyc` 的常量池里找到整句出处（`_study/tmp60/_k180.py`：整句命中 141 条、没出处 0 条）。
它接在 `validator.py` 里 `asbnequipment` 后面，所以「代码问题」面板现在会指出
`RAMPTO(-5)` 括号里不接受负号、`SYNCTIME` 第一项要 `GI` 引用、`PR_CALL` 不能和输出混着写之类的问题；
写得对的语句一条不报（`_study/tmp60/_t180.py` 35 项全过：18 条干净语句 0 报错、7 条错写各报对）。
上一轮（第 179 轮）补的是「枪、压力、摆焊、力控和点焊」这一族：原文 `app/core/asbn/equipment.py`
（51,106 字节、18 个代码对象、一个类 `EquipmentParser` 挂 16 个方法），管的是 `GUN` 的 `ZERO[MASTER]` 与各子指令、
`PRESS` 的 `PRESSURE`/`CTRL`/`SD`·`P`/`SEL`/`SPOTPROGTOUCH_DSB`/`PRESS_MOTION`、`WEAVE` 的几个动作词与数值表、
`FORCE` 的 `CTRL … ERRORLBL[…]` 和 `END CONDITION`/`TORQUE ERROR`/`AUTO TUNING`/`GET DIAGNOSIS DATA`、
`SENSOR` 的开关与跳转标签、`SPOT` 的 `E`/`BU`/`S`/`TD`/提前量。复刻是 `app/asbnequipment.py`：25 个规则号
（`motion.special_io_lists` … `spot.antic_value`）与 121 条话术逐字照抄，每条都能在 `equipment.pyc` 的常量池里
找到出处（`_study/tmp60/_k179.py`：整句或 6 个字以上的连续片段都算，没出处 0 条）；16 个方法的行号、字节数、
指令条数（1,288 / 4,090 / 7,278 …）一条不差地记在 `METHOD_LINES` / `METHOD_BYTES` / `METHOD_INSTRUCTIONS` 里。
写得对的语句一条不报，真写错的地方照报：`GUN BLA[1]` 报「该 GUN 子指令尚未恢复。」、`WEAVE FIGURE 7[…]` 报
「WEAVE FIGURE 后需要直接整数 8。」、`FORCE END CONDITION MAYBE` 报「此力控状态位置需要 ON 或 OFF。」。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在又多看这一层。`_study/tmp60/_t179.py` **171 项全过**。
一处原文自己的毛病照抄进来：`WEAVE` 的数值表（`weave_parameters`，原文第 375 行）在第 371 行被调用，
那句在字节码里是偏移 1042，前面 1040 是一条 `JUMP_FORWARD` 跳到 1102、正好跨过它，而整个
`weave_statement` 只有六条跳转、没有一条落在 1042 上 —— 所以在原程序里这行**走不到**，复刻照此不接，
只留方法本体，另用 `_t179.py` 直接喂 token 核它自己那几条判断。截图 1400×880 与上一轮逐像素**差 0**
（这一轮只多一层校验，界面一处没动）。
上一轮（第 178 轮）补的是「表达式、系统变量和赋值」这一族：原文 `app/core/asbn/expressions.py`
（36,650 字节、20 个 code 对象、一个类 `ExpressionsParser` 挂 16 个方法），管的是 `$X = …` 这种系统变量赋值、
`RI` 当赋值目标、`F` / `M` 标志、`DO` / `GO` / `R` / `AR` / `PR` / `SR` 的右侧、`PULSE` 延时、数学函数参数、
`SUBSTR` 这类字符串函数、括号表达式与 `PR` 位置运算。复刻是 `app/asbnexpressions.py`：30 个规则号
（`system_variable.raw_name` … `assignment.pr_position_expression`）与 87 条话术逐字照抄，连模块 docstring
一共 118 条字符串，全部能在 `expressions.pyc` 的常量池里找到；16 个方法的行号与字节数一条不差地记在
`METHOD_TABLE` 里（合计 15,542 字节），两个 `<genexpr>` 也解出来核过（`parenthesized` 第 224 行 62 字节、
`string_function` 第 382 行 34 字节），加模块体 88 + 类体 132 + 生成器 96 正好是这个模块的 15,858 字节。
写得对的语句一条不报，真写错的地方照报：`R[1]=<5` 报「运算符前缺少操作数。」、`F[1] ON` 报
「F/M 标志赋值目标后缺少等号 =。」、`RI[1]=ON` 报「RI 是只读输入，不能作为赋值目标；只能在条件或表达式中读取。」、
`$X = FOO` 报「系统变量赋值此处分派只接受数值常量。」、`R[1]=SIN[5]` 报「数学函数参数只接受 R/AR 引用，不能使用裸常量或其他寄存器。」。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在又多看这一层。`_study/tmp60/_t178.py` **265 项全过**；
干净程序 0 条、故意写错 6 条全部由本模块认领。十处缺口写在 `asbnexpressions.NARROWED` 里，最要紧一条是原文从
`resources/asbn/asbn-rules.json` 读的那十来处约束复刻读不到，所以只有话术里印着的数（511 / 31 / 5 / 25.5 / 25 / 6）
照钉，其余不猜范围；`SUBSTR` 参数个数那两句因此默认不会触发，已在 `asbnexpressions.UNREACHABLE` 里写明原因。
截图 1400×880 与上一轮逐像素**差 0**（这一层只在面板刷新时才走，界面一处不动）。
上一轮（第 177 轮）补的是「通信、I/O 与专用过程」这一族语句：原文 `app/core/asbn/io.py`
（35,751 字节、14 个 code 对象、一个类 `IoParser` 挂 12 个方法），管的是 `PS` / `RCV` / `RSR` / `PNIO` /
`IBGN` / `IB` / `LVC` / `APC` 这八支，外带 `AUTOZONE` / `SAMPLE` / `WAITCONV`、`SD`·`SEL` 的 `CONTACTOR`、
`SE`、`TOOL` 这些专用过程。复刻是 `app/asbnio.py`：19 个规则号（`ps.signed_parameters` … `control.tool_attachment`）
与 125 条话术逐字照抄（连模块 docstring 共 126 条字符串，全部能在 `io.pyc` 的常量池里找到）；
12 个方法的行号、字节数、指令条数（1,842 / 708 / 712 / 492 / 646 / 1,002 / 3,146 / 870 / 794 / 1,156 / 388 / 3,902）
一条不差地记在 `METHOD_TABLE` 里，合计 15,658 字节，加上模块体与类体 108 + 108 正好等于整个模块的 15,874 字节。
写得对的语句一条不报，真写错的地方照报：`PS R[0] R[1]` 报「PS 参数的直接 R/AR 编号应为 1～16383。」、
`RSR[1] ENABLE` 报「RSR 目标后缺少等号 =。」、`IBGN START[20]` 报「IBGN 编号应为 0～16；REC 模式还允许 99。」、
`IB ATTACH 300 2` 报「IB 的第一个整数编号不能超过 255。」、`LVC[1] 50` 报
「LVC/APC 模型编号后的参数缺少百分号 %，或参数数量不符。」。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在除了骨架、位置、分派、视觉、运动、控制，
还看这一层。`_study/tmp60/_t177.py` **303 项全过**（含 45 条走派发、7 条直接入口、1 条只在 IF 动作里才报的
逐条触发，以及把 `asbnio.problems` 换成计数器、面板刷新确实走一次）。九条缺口写在 `asbnio.NARROWED` 里，
最要紧一条是原文 `IB` 那支还有四句更细的话术没搬——宁可不说，也不误报。
截图 1400×880 与上一轮逐像素**差 0**（这一层只在面板刷新时才走，界面一处不动）。
上一轮（第 176 轮）补的是「控制」这一族语句：原文 `app/core/asbn/controls.py`（24,364 字节、
13 个 code 对象、一个类 `ControlsParser` 挂 9 个方法），管的是 `IF` / `WAIT` / `FOR` / `SELECT` / `ELSE`
这五支，外带 `SEMAPHORE` / `STICK` / `OCP` / `FOLLOW` / `CALMATRIX` / `CONCURRENT` 这些控制指令与
`TORQ_LIMIT` 之类的限值写法。复刻是 `app/asbncontrols.py`：32 个规则号（`condition.simple_rhs` …
`for.statement_structure`）与 56 条话术逐字照抄（连同模块 docstring 共 57 条字符串，全部能在
`controls.pyc` 的常量池里找到）；9 个方法的行号、字节数、指令条数（384 / 578 / 144 / 134 / 277 / 70 / 49 / 89 / 116）
一条不差地记在 `METHOD_TABLE` 里，两个 `<genexpr>` 也解出来核过——`wait` 里那个就是「找 `TIMEOUT` 这个词的下标」。
写得对的语句一条不报，真写错的地方照报：`SEMAPHORE[1] ON` 报「SEMAPHORE 编号后缺少等号 =。」、
`IF DO[1]=5` 报「数字状态条件右侧需要 ON/OFF、数字 I/O 或 R[...]，不接受裸数值。」、`FOR R[1] = 1.5 TO 10` 报
「FOR 界值入口不接受裸浮点数。」、`WAIT 1` 报「等待时间常数后需要 SEC 单位。」。顺手还核出原文两个细节：
`expect` 比的是大写归一后的词（所以 `WAIT 1.00(sec)` 的小写 `sec` 是合法的），以及 `TIMEOUT` 后面必须紧跟逗号
（`WAIT 1 SEC , TIMEOUT LBL[1]` 会被原文自己报「TIMEOUT 后缺少逗号 ,。」，而
`WAIT SEMAPHORE[1]=ON TIMEOUT LBL[1]` 报的是另一句「WAIT SEMAPHORE 的 TIMEOUT 后需要逗号 ,。」）——
复刻照抄，不改成「更好用的写法」。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在除了骨架、位置、分派、视觉、运动，还看这一层。
`_study/tmp60/_t176.py` **229 项全过**（含把 `asbncontrols.problems` 换成计数器，面板刷新确实走一次）；
十四条缺口写在 `asbncontrols.NARROWED` 里，最要紧一条是原文 `IF` 的括号条件里面那一整段没搬，只推游标不判内容——
宁可不说，也不误报。截图 1400×880 与上一轮逐像素**差 0**（这一层只在面板刷新时才走，界面一处不动）。
上一轮（第 175 轮）补的是「运动」这一族指令：原文 `app/core/asbn/motion.py`（27,706 字节、
14 个 code 对象、一个类 `MotionParser` 挂 11 个方法），管的是 `J` / `L` / `C` / `A` / `S` 五种运动语句上
「位置、速度、单位、终止方式」这几段，外加 `PR[号]` 的容量、`C` 两点之间那段偏移引用和 `SKIP,LBL[1]` 尾巴。
复刻是 `app/asbnmotion.py`：19 个规则号（`motion.basic_order` … `motion.skip_target`）与 81 条话术逐字照抄，
14 个 code 对象的行号、字节数、参数个数一条不差地记在 `METHOD_TABLE` 里；`rules.pyc` 里那 16 条多组前缀
（`SIMULTANEOUS GP` / `JOINT_MAX_SPEED` / `MIGEYE` …）也逐条核过在池子里。写得对的语句一条不报，
真写错的地方照报：`J` 就报「运动指令缺少位置引用。」、`J P[1] 100% CNT 150` 报
「CNT 常数应为 0～100 的整数。」、`J P[1] 100% CD4` 报「J 运动不接受 CD/CR 终止方式。」、
`J PR[999] …`（面板给的上限 10）报「PR[999] 超出当前设备的 PR 索引上限 10。」。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在除了骨架、位置、分派、视觉，还看这一层。
`_study/tmp60/_t175.py` **121 项全过**（含把 `asbnmotion.problems` 换成计数器，面板刷新确实走一次）；
八条缺口写在 `asbnmotion.NARROWED` 里，最要紧一条是原文有几处走 `parser_base` 的 `reference` / `reject`，
复刻只做了最小桥，所以「`P` 后面漏写 `[号]`」这类仍然不报 —— 宁可不说，也不误报。
截图 1400×880 与上一轮逐像素**差 0**（这一层只在面板刷新时才走，界面一处不动）。
上一轮（第 174 轮）补的是「视觉与跟踪」这一族指令：原文 `app/core/asbn/vision_tracking.py`
（23,085 字节、13 个 code 对象、一个类 `VisionTrackingParser` 挂 10 个方法），管的是 `VISION` / `VIS` /
`PCVIS` / `VOFFSET` 这四种写法和 18 个跟踪类语句头（`SELBOUND` / `ENC` / `LINECOUNT` / `STOP_VTRK` /
`TRKUFRAME` / `GONE_TIME` …）。复刻是 `app/asbnvision.py`：20 个规则号（`tracking.index_value` …
`data.encoded_reference_index`）与 60 多条话术逐字照抄，13 个 code 对象的行号与字节数一条不差地记在
`METHOD_TABLE` 里；样例五句话各吐一条「还得确认」（`视觉程序、结果容量和设备选项仍需配置确认。` /
`PCVIS 程序目标、结果内容与设备模式仍需配置确认。` / `跟踪指令的编号、编码器和设备选项仍需配置确认。` /
`视觉偏移数据、编号容量和设备选项仍需配置确认。` / `VIS CLEAR_MONITOR 的设备支持仍需配置确认。`），
真写错的地方照报（`VOFFSET` 后面不是 `VR` 就报、`PCVIS` 后没有 `RUN` 就报、程序名超 34 源字节就报）。
**真接上了**：「代码问题」面板那条 `validator.validate` 现在除了骨架、位置、分派三层，还看这一层。
`_study/tmp60/_t174.py` **89 项全过**（含把 `asbnvision.problems` 换成计数器，面板刷新确实走一次）；
九条缺口写在 `asbnvision.NARROWED` 里，最重要一条是原文那几处要从 `resources/asbn/asbn-rules.json`
现取的动作表在复刻里没有，于是「动作不在表里就报错」一律跳过——宁可不说，也不误报。
截图 1400×880 与上一轮逐像素**差 0**（这一层只在面板刷新时才走，界面一处不动）。
上一轮（第 173 轮）补的是 ASBN 这个包的门口：原文 `app/core/asbn/__init__.py` 只有 266 字节、一个 code 对象
（模块体 20 字节）、4 个常量、3 个名字，换成源码就三行 —— 一句文档串
「独立 ASBN 局部规则内核；只读文本，不导入 Qt 或 FANUC DLL。」、`from .validation import validate`、
`__all__ = ("validate",)`。复刻是 `app/asbnpackage.py`：文档串、导出面、门口那支 `validate` 的签名
`(content, *, input_mode=0, filename=None, pr_capacity=None)` 逐字照抄（连那个关键字专用的 `*` 也照抄 ——
原文 code 对象上写着 argcount=1、kwonly=3，写 `validate(text, 0)` 是跑不起来的），调用原样转给
`asbnvalidation.validate_file`（原文 `validate`，第 337 行）。门口背后那一支的整个流程也记了下来（21 步、
行号 339→387）：`input_mode` 第 340 行交给 `logical_statements`，`pr_capacity` 第 377 行当关键字交给
`_StatementParser(group_mask=…, pr_capacity=…)`——这两个参数原文真用，所以门口照收；两支复刻都还没搬，
于是收下但不改结果，八条缺口一条条写在 `asbnpackage.NARROWED` 里，不假装。**真接上了**：「代码问题」面板那条
`asbnvalidation.problems` 现在每次刷新都从这扇门进（原文别处也是从包根拿 `validate`），原来直接调
`validate_file` 那一行已经删掉。`_study/tmp60/_t173.py` **83 项全过**（含三条：把 `asbnpackage.validate` 换成
计数器，面板刷新确实走一次门；`input_mode` 0/1/2 与 `pr_capacity` 不填/10/0 结果一样，把「还没搬」钉成事实；
照原文给第二个位置参数会被拒），
截图 1400×880 与上一轮逐像素**差 0**（门口只在面板刷新时才走，界面一处不动）。
上一轮（第 172 轮）把「按需读活动程序」这一层搬完了：`app/core/workers/active_program_worker.pyc`（8 个 code 对象）
现在是 `app/activeprogramworker.py`——`ActiveProgramWorker`（信号 `resultReady = pyqtSignal(list, str)`、
`__init__` 只存 `device`、`run` 里三处 `isInterruptionRequested()` 早退、失败一律回
「活动程序读取失败，请检查设备连接和 HTTP 访问权限」）与它旁边那支 `read_active_programs(server, cancelled=lambda: False)`
逐条对上：先问示教器主画面 `$SHELL_WRK.$ROUT_NAME`，再问两张运行画面 `$UI_CURSCRN[1,1].$SP_ID` / `[2,1]`，
屏幕号等于 `'64'`（先去空白）才去问 `$UI_DEFPROG[1]` / `[2]`，读回来的名字 `strip` → `strip('"')` → `upper`，
只认 `.LS` / `.TP` 结尾、`rsplit('.', 1)` 取名字、`-` 开头的跳过；任务表读失败记「任务状态读取失败」，
每一格读失败记「示教器第二画面读取失败」这类句子。**真挂上了**：`mainwindow.py` 的
`_queryQuickOpenActivePrograms` 不再用替身，改成起这个线程（`copy.copy(device)` 再走），回调里三处不认
（令牌换了 / 快打开框已经关了 / 设备端点变了），按名字 + `device_key` 只换那一行的 `status`，
没对上的攒成「未找到…」；`SYSTEM` / `PC` 这种系统程序不报「未找到」，改说「活动程序可能在资源管理器中已隐藏」。
两处**显式标注的替身**（原文写法不同，注释里写清了）：系统程序按名字认，不走原文那两棵 `root_remote_sys` /
`root_remote_pc`；原文借 `FileController._start_worker` 登记 + `finished` 上挂 cleanup，复刻没有那层对象，
改成内嵌 `release()`（属性还指着自己才清、`deleteLater()`）。`_study/tmp60/_t172.py` **92 项全过**，
门禁 **187 支全 exit 0**，截图 1400×880 与上一轮逐像素**差 0**（这条只在点开快速打开才会走）。
覆盖表跟着重算：143 → **144 / 181（79.6%，按体量 61.3%）**，真待办 11 → **10 个、1108.2 KB**，
「设备与文件收发」这一组清零。台账这轮**不加条目**、`MECHANICS.md` **不开新节**（只余 12 字节）。

上一轮（第 171 轮）搬的是「发给机器人之前先把文本洗一遍」这一层：`app/core/controllers/upload_text.pyc`
（12 个 code 对象、9 个函数）现在是 `app/uploadtext.py`——函数名、`format_upload_text` / `encode_upload_content` /
`find_matching_paren` / `split_top_level_args` / `strip_named_call_argument` / `sanitize_call_named_args` /
`collapse_fanuc_wrapped_logical_expressions` / `sanitize_upload_content_text` / `prepare_upload_content_text`
九个名、`__all__`（原文按字母序排的 9 条）、六个函数那个 `log_prefix="FileController"` 默认值都逐条对上。
`prepare_upload_content_text` 就是原文那两步：先 `format_upload_text` 用 `LSParser.format` 重排 `/MN` … `/POS`
（名字不是 `.ls` 或内容为空就原样返回，重排抛异常只记一条 warning 再退回原文），再
`sanitize_upload_content_text` 依次去机器人自动塞进来的引用注释、洗 CALL 里的参数声明名（`"参数"=99` → `99`）、
把被括号拉断的 `AND` / `OR` 续行并回一行、给 SELECT 的 `ELSE ...` 补逗号；最后 `encode_upload_content`
先按 gbk 编、编不了退 latin-1 并把怪字符换成 `?`，`.ls` 程序还会在日志里留一份「40 个减号 + 正文 + 40 个减号」。
三句提示照抄原文：「检测到代码段包含注释，正在执行全量清洗...」「检测到 CALL 参数声明，正在执行参数名清洗...」
「检测到 N 条逻辑表达式续行，已合并为单行。」。**真挂上了**：`device.upload_program_text` 现在先
`prepare_upload_content_text` 再 `encode_upload_content` 再 `ftp.storbinary("STOR 名字", …)`，不再写死 utf-8；
`mainwindow.py`（单文件上传）与 `agentremote.py`（AI 助手那条）两条路都走它。顺手修掉一个真 bug：复刻
`progdiff.py` 那条 SELECT ELSE 占位符正则原来漏了原文 `program_comparison.py:123` 的
`flags=re.MULTILINE | re.IGNORECASE`，等于只认整段首尾那一行，这次按字节码补上。`_study/tmp60/_t171.py`
**113 项全过**，门禁 **187 支全 exit 0**，截图 1400×880 与上一轮逐像素**差 0**（这条链路只在真发文件时才走）。
覆盖表跟着重算：142 → **143 / 181（79.0%，按体量 61.2%）**，真待办 12 → **11 个、1112.9 KB**。
台账这轮**不加条目**、`MECHANICS.md` **不开新节**（只余 12 字节）。

上一轮（第 170 轮）把原文的崩溃兜底整只搬过来了：`app/core/crash_handler.pyc`（17 个 code 对象）现在
是 `app/crashhandler.py`，15 个名字与首行逐条对上——`_open_crash_log_file`（:31）开
`app-crash_年月日_时分秒.log`（行缓冲，异常退出也不丢最后几行）、`_write_crash_report`（:45）写
「80 个等号 + 时间 | 标题 + 附行 + Exception type/value + traceback + 换行」并顺手 `fsync`、
`_show_error_dialog`（:82）用 qfluentwidgets 的 `MessageBox`（按钮文字改成「确定」、藏掉取消，
`fatal=True` 时 `QTimer.singleShot(0, quit)`，qfluentwidgets 起不来就退回 `QMessageBox.critical`）、
`_qt_message_level_name`（:116，认不出就给 `QtMsg(n)`）、`_should_ignore_qt_message`（:124，只在
`win32` + `Qt 5.15.` 上丢那条 `QPixmap::scaled: Pixmap is a null pixmap`）、`warning_hook`（:141）、
`qt_message_handler`（:158，六行「Qt message type/message/file/line/function/category」＋按级别分流）、
`install_exception_hook`（:202，`faulthandler.enable(…, all_threads=True)` 失败也留一行
「启用 faulthandler 失败」）、三个钩子 `exception_hook`（:212「未捕获主线程异常」「程序发生严重错误」）、
`threading_exception_hook`（:223「未捕获 threading.Thread 异常」带线程名）、`unraisable_hook`（:244
「未捕获 unraisable 异常」带 `Object: repr`）、`install_runtime_message_handlers`（:263 先 warning 再 Qt）、
`install_error_interceptors`（:269 两只一起装）。**真的挂上了**：`main.py` 的 `def main()` 里一进去就
`import crashhandler` + `install_error_interceptors()`；跑一次 `--screenshot` 就在 `logs/` 里多出一个
`app-crash_…log`，这就是「真用到」的证据。`_study/tmp60/_t170.py` **73 项全过**，门禁 **187 支全 exit 0**，
截图 1400×880 与上一轮逐像素**差 0**。两处故意不同：日志文件名把产品名换成 `app-crash_`，`applog.logger`
补了 `critical` 一档（原文是第三方日志库自带）。覆盖表跟着重算：141 → **142 / 181（78.5%，按体量 60.9%）**，
真待办 13 → **12 个、1124.3 KB**。

上一轮（第 169 轮）把编辑菜单里那条「切换注释显示」真的接到机器人身上了：点一下先去读写机器人的变量
`$MNDSP_CMNT`（`TRUE` / `1` 算开，`FALSE` / `0` 算关，认不出的原话是「无法识别 $MNDSP_CMNT 状态: …」，
读失败、写失败各有各的话），把值写反之后，把**当前打开、看得见的远程 LS 程序**按「当前面板排头 → 别的面板 →
看不见的」顺序一个个重新下载，解析出正文换进编辑器（顺手落缓存、清掉修改标记、重跑语法检查、刷新标签标题），
最后弹一条汇总：全成功是「注释显示已开启」＋「已刷新 N 个已打开程序。」3 秒；有失败标题后面缀「，部分刷新失败」，
正文先列前 5 行「- 名字: 原因」再补「... 以及其他 M 个文件」，5 秒；没有能刷的就只说一句
「当前没有已打开的远程 LS 程序需要刷新。」。没连机器人、有没保存的改动、或者点了取消，都在写变量之前就拦住。
原文事实取自 `mainwindow_sync.pyc` 的 `setRemoteCommentDisplayEnabled`（:377）、`CommentDisplaySetWorker.run`
（:20）、`_onCommentRefreshDownloaded`（:589）、`_finishCommentRefresh`（:619）、
`_collectOpenedRemoteLsFiles`（:442）、`_getVisibleRemoteLsRouteKeys`（:483）。`_study/tmp60/_t169.py` **87 项全过**，
门禁 **187 支全 exit 0**，截图 1400×880 与上一轮逐像素**差 0**（菜单不展开，界面不变）。

上一轮（第 168 轮）把「注释到底显示在哪儿」查清了：不是对话框，就贴在资源管理器里机器人那几行程序名的行尾。
用 xdis 反汇编原文 3.12 字节码读到两只函数 —— `file_explorer.pyc:442` 的 `updateFileComments`：逐个孩子取
`data(0, Qt.UserRole)` 当文件名，`filename.upper()` 在注释表里才动手，把行文改成 `"{名字}  [{注释}]"`
（注释先 `strip()`，空的跳过），末尾记 `已更新 N 条程序注释`（N 是**收到的条数**，不是贴上去的行数，照抄）；
以及 `mainwindow_sync.pyc:137` 的 `SyncMixin.onCommentsFetched`，整个函数只有一句
`self.fileExplorer.updateFileComments(comments)`。同一轮也把上一轮我写错的两句话改对了：原文
`_onCommentsFetched`（sync_controller.pyc:271）不是「不是 dict 就弹条」，而是先把非 dict 换成 `{}`、记
`program_comments_ready = True`；出错的 InfoBar 正文是「程序列表已更新，但未能加载程序注释。\n<原因>\n可稍后点击
"同步程序"重试。」、时长 **8000**（不是我写的 4000），而那串「程序列表已更新，但程序注释获取失败：<原因>」是
logger.warning 打的、不是正文。复刻现在照这个走，同步完注释会真的出现在树上行尾。`_study/tmp60/_t166.py`
**56 项全过**，门禁 **187 支全 exit 0**，截图 1400×880 与上一轮逐像素**差 0**（没连机器人时树上没有远程行）。

上一轮（第 167 轮）把「取不到程序注释」这条路也照原文接上了，并顺手核清了一件旧账。
原文 `sync_controller.pyc` 里已经读到：同步之后会起两只附加抓取线程（第 246 行
`_start_metadata_fetchers`），一只取程序表＋宏表，另一只是 `CommentFetcher`（第 11 行，`run` 第 19 行
调 `get_program_comments()`），失败发 `resultReady(None, "程序注释获取异常，请稍后重试。")`；
`_onCommentsFetched`（第 271 行）拿到不是字典就弹 InfoBar，标题「程序注释获取失败」、正文
「程序列表已更新，但程序注释获取失败：<原因>」，成功则记「成功获取 N 条程序注释」。复刻的
`refresh_program_comments()` 现在照这几句话走：不是字典就按坏页处理、失败落 WARN 并弹那条 InfoBar、
成功记条数，没连或断开时仍然直接返回 0。另外**改了上一轮的一个说法**：`set_prog_comment` /
`get_prog_comment` 在原文里也只出现在 `program_operations.pyc` 一个文件里（各 2 次，就是类体里的名字
加函数自己的名字），也就是说原文自己也没有调用者——这不是复刻的缺口，照抄就是对的；而
`txchgprg` 原文有两只真调用者（`active_program.pyc`、`upload_operations.pyc`）。
`_study/tmp60/_t166.py` **38 项全过**，门禁 **187 支全 exit 0**，截图 1400×880 与上一轮逐像素**差 0**。

上一轮（第 166 轮）让 `Programs` 那套程序操作第一次真的被人用。原文
`program_operations.py` 那一整套（改注释 `set_prog_comment`、读注释 `get_program_comments`、
`TXCHGPRG`、TP 任务表）复刻早就写好了，可整份程序里没有一处调它——造得出来却没人用。这一轮给它一个
固定的落脚点：`device.WebTool` 上多一个 `programs` 属性（一个连接只造一个 `fanucprograms.Programs`，
跟状态、寄存器、程序表共用同一个网页对象，它自己的 `tool` 就是这条连接），再加两支顺手的方法
`program_comments()` / `prgstate_tp_tasks()`；主窗口「同步程序」末尾多一步 `refresh_program_comments()`：
有工具就取一次注释表（INDEX_TP.HTM，最多试 3 次）、没有工具（没连、断开之后）直接返回 0、失败只落一行
WARN。原文这张注释表是哪支 worker 触发的还没核到，所以复刻先挂在同步末尾——这条是推断，记在
`CHANGELOG.md` 里。`_study/tmp60/_t166.py` **22 项全过**（一个连接只造一个对象、它落在同一个网页对象上、
注释表与任务表都从那一个替身过、同步里真的叫了一次、失败只落 WARN、没连与断开都返回 0 不填表）；
`device.py` 自检仍 41 项、`fanucprograms.py` 60 项、门禁 **187 支全 exit 0**；截图仍是 1400×880，
与第 165 轮逐像素**差 0**（`_study/tmp60/_pix166.py`）。

上一轮（第 165 轮）让「程序操作」也走那个连接了。原文 `program_operations.py` 把
`new_get_all_program`（第 220 行，读 `/MD/PRGSTATE.DG` 得「名字 类型」两列）与
`get_all_macro_program`（第 236 行，读 `/MD/SYSMACRO.VA` 得「宏名 → 程序名」）都挂在那一个 tool 上，
由它自己的 `robot_ip` 拼网址；复刻的 `device.WebTool` 现在也有这两支，主窗口的「取程序表」与「取宏表」
先问 `self.web_tool`，只有没有工具（没连、断开之后）才回落到原来的 `devicemod.fetch_*`。取法仍是原文那种
裸 GET（只拼 IP、不带 Web Port、不带认证头，5 秒守护照留），所以线上的请求一个字节没变，只是「谁来取」
收拢到了同一个对象上——为此把 `device.py` 里 `web_text` 的取数部分抽成 `_read_text` 与 `plain_text`。
`device.py` 自检到 41 项（这一轮新 6 项：只拼 IP 不带 Web Port、仍带 5 秒守护、程序表按原文路径要、
程序名与类型两列、宏表也从这台机器要、宏名与程序名成对），`_study/tmp60/_t164.py` 到 19 项（新 4 项核
主窗口真的调 `tool.new_get_all_program()` / `tool.get_all_macro_program()`、回落那行还在、工具上有这两支）。
截图仍是 1400×880，与第 164 轮逐像素差 0（`_study/tmp60/_pix165.py`）。

上一轮（第 164 轮）把「连上之后到底用哪个连接」接上了。原文那条流程造出来的 `FanucWebserverTool`
一个对象同时管网页、寄存器、状态；复刻的 `device.WebTool` 现在也是这么三用：网页交 `fanucweb.WebServer`、
27 支状态/变量交 `fanuc_status.RobotStatus`、读寄存器交 `fanuc_registers.Registers`，三者共用一个网页对象
（所以 cookie、超时、IP 都是同一份），并按名字把两半边的方法接上来，老名字 `read_r_data` / `get_var_value`
照样能叫；`web.tool` 指回它自己，`fanucprograms.Programs(web=…)` 于是自动落在它上面，不用另喂一个。
连上的结果里多了一个 `tool` 键，`devicedlg.py` 跟着 `deviceConnected` 发出去，主窗口存成 `self.web_tool`
并把它交给监控面板（`monitor.set_device(config, tool=tool)`）—— 面板拿到就用同一个对象读，拿不到（早先的调用、
断开之后）照旧自己造一个；断开时 `self.web_tool` 清空、面板也放下。为此 `panels.MonitorPanel.set_device`
多了一个可选参数 `tool=None`，旧签名照样能用。`device.py` 自检到 36 项（这一轮新 7 项：工具跟着结果走、
没好上来时是 None、寄存器/状态/程序三边都能按老名字叫、没有的名字照旧报 `AttributeError`），
新写的 `_study/tmp60/_t164.py` 16 项全过（真建一个面板，断言「塞进去的就是它」「不塞就自己造」「断开就放下」，
再核主窗口与对话框那几行接上了）。截图仍是 1400×880，与第 163 轮逐像素差 0（`_study/tmp60/_pix164.py`）。
还没跟真机器人连过：这一层是照原文结构搭的，真机上的状态码与寄存器回话仍然只有单测替身见过。

上一轮（第 163 轮）把「设备连接」那条流程按原文对齐了。原文 `core/workers/device_connect_worker.py`
第 114 行造的不是一次裸探测，而是一个 `FanucWebserverTool` 对象（`web_tool_cls(host_str, karel_user,
karel_password)`，`host_str` 是 `ip:port` 一整串），状态码由它的 `check_connect_status()` 给、版本号由它的
`robot_version` 给；复刻的 `device.py` 现在也有这么一层 `WebTool`（网页交给 `fanucweb.WebServer`，RPC 与
版本号交给 `fanuc_status.RobotStatus`，中间那层 `fanuc_status.WebTransport` 负责把整条网址剥成 path 再发，
非 GET 就明确报错）。跟着补上两件真东西：**强制解锁 KAREL 权限**改成原文的做法——写 `*SYSTEM*` 的
`$HTTP_AUTH[2].$TYPE = '3'`（以前是拿 basic auth 把探测重试一次，那不是原文的做法，控制器不认这个）；
**`robot_version`** 不再写死空串，照原文 `getattr(robot_server, 'robot_version', 0.0)` 取。401/403/404
三句正文照原文一字不改，其余状态码那句 `Web server 响应异常: %d` 去掉了多打的 `HTTP `。`connect_device`
还补上原文自己的三个注入口（`ftp_connection_factory` / `write_access_validator` / `web_tool_cls`），
调用方一个都没改，所以这条以前只能接真机器人跑的流程现在能离线测：`_study/tmp60/_t161.py` 新加 29 项
断言全过（网址前缀被剥掉、非 GET 报错、200 算连上且版本号跟着回来、401/403/404/500 四种正文、解锁成功
与失败两条、没允许解锁就不写变量），这些检查也写进了 `device.py` 自己的自检（`python -u -X utf8
device.py` 29 项全过），`fanuc_status.py` 与 `fanucprograms.py` 自检也仍全过，
门禁 **187 支全 0**；`shots/round163.png` 1400×880，与 `round162.png` 逐像素差 **0**（这轮改的地方
不联网就走不到，界面没动）。`RobotStatus` 那 27 支还是没有被主程序新建过——下一步就是把连上之后
那一处接上它。
最近一轮（第 162 轮）把 `fanucprograms.py` 里两支「只留了个空钩子」的方法接上真东西：
`set_prog_comment` 头一步要写的 KAREL 变量（`set_var_value('FVTOOL', 'RPC_CHINESE', …)`）
现在走第 161 轮搬的那支 `GET /comet/rpc?func=VMIP_WRITEVA…`（中文按 GBK 百分号编码，
status 是 `0x0` 才算写进去），`get_all_karel_name` 里见 FVTOOL 就调的那支
`check_fvtool_version` 也改成了真请求（`GET /KAREL/FVTOOL?func=getver`，答 `' 200'` 才取版本号；
它要是抛异常，这支照原文把 FVTOOL 从名单里剔掉）。构造 `Programs` 时给 `tool=` 就启用，
也能从 web 对象身上取；没给就还是老行为——只在本地记一笔、不联网，所以界面这条路没变。
`fanucprograms.py` 自检从 52 项加到 **60 项全过**，`_study/tmp60/_cov162.py` 顺手把 fanuc 那四块
重数一遍：`program_operations` 11 支、`register_operations` 44 支、`errall_parser` 4 支**全都在**，
`io_operations` 只差一个 mixin 类名——fanuc 这一层其实基本搬完了。不过 `RobotStatus` 除了自检
之外还没被哪段代码新建过，27 支搬完了、界面上暂时没有一处会走到它，这是下一件要接的事。
`shots/round162.png` 1400×880，与 `round161.png` 逐像素差 **0**。
最近一轮（第 161 轮）把 `core/fanuc/robot_status_operations.py` 剩下的 22 支搬完了，
这一块到此 **27 / 27**：原文那一类 `RobotStatusOperationsMixin` 下的每个方法，复刻的
`app/fanuc_status.py` 里都有同名同入参的一支（`_study/tmp60/_cov161.py` 逐支对照报
「缺 0 支」）。网址怎么拼也照原文：新加的帮手 `_rpc_get` 按 requests 的规矩排参数
（键按字典序、`None` 的键不写、列表逐个写、空格变 `+`），`_rpc_json` 只负责把正文解析开。
`_study/tmp60/_t161.py` 88 项断言全过，`fanuc_status.py` 自己那套自检也还是全过。
另外把第 160 轮整份覆盖时弄丢的 `Answer`、`RobotStatus` 按当时探针用到的接口补回最小一份，
`_study/tmp60/_j157.py` 重新跑得通；覆盖表因此从 140 / 181 回到 **141 / 181**，「部分」一栏归零。
界面这一轮没动，`shots/round161.png` 与 `round160.png` 逐像素差 **0**。
最近一轮（第 160 轮）补的是「变量监控」读值那条路。原文 `app/core/fanuc/robot_status_operations.py`
（22.5 KB、25 个方法）里，读一个变量只用得上三个：`_decode_fanuc_rpc_string`（第 70 行，手写一遍
JSON 转义解码——认识的那几种换掉，不认识的连反斜杠一起留下，四位十六进制那支用 `chr(int(..., 16))`）、
`_parse_readva_response`（第 121 行，先按 JSON 取 `FANUC` → `RPC` 第一项的 status / value；坏 JSON 再
退回两条正则捞，两条都捞不到就把 json 那个异常原样往上扔）、`get_var_value`（第 137 行，
`GET /comet/rpc?func=VMIP_READVA&prog_name=…&var_name=…`，超时 5 秒，status 是 `0x0` 才算成，
值只有一个回车换行就当空串，其余回 False，连不上打两句再回 False）。复刻新写 `app/fanuc_status.py`
（混入类 `RobotStatusOperationsMixin`，26 项自检），`fanuc_registers.py` 的 `Registers` 改成继承它，
于是监控面板里「变量监控 变量」那一格不再一律走失败路径——自检 `_study/tmp60/_t160.py` 22 项里，
假传输层回一条真回文就填出值 `7`，第二条回连接异常就如实写「读取失败」，网址、超时、状态判定、
空值规则都逐条量过。这一轮还有一件得照实说的事：上一轮（第 157 轮）已经把
`robot_status_operations.py` 的 27 个名字搬成了 `fanuc_status.py` 里的 `RobotStatus`（873 行、
76 项自检），本轮开工时没先看一眼文件就整份覆盖，那 873 行只剩下读变量三支（`Answer` /
`RobotStatus` 这两个类没了）。所以覆盖表把这一行放回**「部分」**，「已复刻」从 141 降到 **140**；
下一轮第一件事是从原文 `robot_status_operations.pyc`（23.0 KB、25 个方法）把 `RobotStatus` 重搬回来。
原文那个模块还剩 22 个方法——读版本、关节／
笛卡尔位置、`check_rpc_status`、`check_fvtool_version`、`set_var_value`、`del_pos_value`、`force_btn`、
`restart_robot`、TP 控制与锁定、亮度、时间、`send_cmd` 等等——都还没搬。
再往前一轮（第 159 轮）把监控面板从「摆设」接上了真数据：新写 `monitorworker.py`——原文
`app/core/workers/monitor_worker.pyc` 与 `monitor_write_worker.pyc` 两个线程（4 + 5 个代码对象），
文字一句不换（`连接失败或不支持: {状态码}`、`读取失败, 代码: {代码}`、`采集异常: {异常}`、
`机器人拒绝了写入请求` 等）；面板每秒按两个槽里各自选的类型起采集线程（同类型不叠着跑），
读回来的行按名字（`R[1]` / `DIN[1]` / 变量那一行）填进表格，状态条写 `状态: 成功/失败` 与毫秒并照
500 / 2000 ms 换色；改注释那条写回也改走原文的写入线程，8 条回话判定逐条照抄；`fanuc_registers.py`
补了 `read_support_type`（有名字回 200、一个都没有回 503）与 `get_io_status_list` 两条桥。
没连机器人时照旧 `状态: --` 与 `--`，不编假数据；当时「变量监控」那类因为 `get_var_value` 还没搬，
每行如实走成原文的失败路径（`读取失败`）——第 160 轮把它补上了。`COVERAGE.md` 跟着重算：139 → 141 / 181
（第 160 轮更正为 140 / 181，见上）。
再再往前一轮（第 158 轮）没搬新模块，只把排期改了：用户要求 **AI 助手先不做**，于是 `COVERAGE.md` /
`REMAINING.md` 的生成脚本（`_study/tmp60/_cov60.py`）多了一条判据——AI 那 27 个模块、452.6 KB（含
`core/agent/`、`ui/agent_host/`、`agent_host_tools/` 与主窗那几个 `mainwindow_agent` 部件）标成
`暂缓`，不算进「还差多少」，明细表里照旧一行不少；顺带把两张表按当前代码重算了一遍（上一版是第 149 轮数的 133 / 181，实际已经 139 / 181）。
明细表一行没删，要恢复就把 `_cov60.py` 里的 `PAUSED` 去掉再跑一次。
第 157 轮补上的是页工具栏第五个按钮**「语法」**。原文 `editor_page.pyc` 第 22 行
里 `btnSyntax` 跟在 `btnCompare` 之后，图标 `FluentIcon.VIEW`、提示「显示 LS 语法 (行号和分号)」；
`toggleSyntax`（第 365 行）先把屏幕上的字收回模型再翻状态，`_applySyntaxMode`（第 514 行）按状态换
提示和图标再把正文重填一遍，`_applyEditorText`（第 319 行）用 `QTimer.singleShot` 回填光标与滚动位置，
所以翻一次视图不算改动、光标不丢。这套视图就是「去掉 `%4d:` 行号与行尾 `;` 的纯文本」与「按
`"%4d:  %s ;"` 补回去」两份文字在切。复刻在 `app/pagebar.py` 加第五个按钮、`app/editor.py` 接上三支
函数、`app/programdocument.py` 把 `is_ls_syntax_hidden` 默认改成 True、`app/mainwindow.py` 的工作区多存
一格 `syntax_hidden`；`_pix149.py` 量到按钮 5 个、语法按钮 28×28、起手纯文本 `  J P[1] 100%`、点一下
变 `   1:  J P[1] 100% ;`、再点回来逐字相同且存盘两态一致。台账加 9 条，现在是 **5,514 条 / 115 组 /
331 estimated / 1,048,511 字节**（离上限只剩 65），文档 **§0–§120 共 121 节 / 12,633 行**，自检套件
**179 个**全绿；截图 `shots/round149.png`（1400×880）与 `round148.png` 逐像素差 **804** 个像素、落在
**15** 行，全在页栏那一行（多出一颗按钮，后面的分隔线与箭头右移），连拍两张之间差 0。
再往前一轮（第 148 轮）补上的是编辑页那条**页工具栏**。原文 `editor_page.pyc` 第 22 行把
`toolBar` 造成 `QFrame` 并 `setFixedHeight(40)`，里面 `QHBoxLayout` 是
`setContentsMargins(8, 0, 0, 0)` / `setSpacing(5)`；次第是文件名 `CaptionLabel`（最小宽 35、拉伸 1、
后面留 4 px）→ 上传 → 保存 → 刷新 → 比较 → 语法 → 一条分隔线 → 后退 → 前进 → 格式化 → 诊断。五个
按钮都是 `TransparentToolButton`，图标 16×16（qfluentwidgets `button.py:408`），分隔线
`navigationSeparator` 固定高 20、只在有历史时显出来。复刻新增 `app/pagebar.py`，照尺寸补上文件名 +
上传 / 保存 / 刷新 / 比较四个按钮 + 搬进来的后退 / 前进；`_pix148.py` 在真窗里量到栏高 40、按钮
28×28、标签行从三件降到一件、点四下派发 4 次。台账加 16 条（新开一组 `page_toolbar`），现在是
**5,505 条 / 115 组 / 331 estimated / 1,047,005 字节**（离上限只剩 1,571），文档 **§0–§119 共
120 节 / 12,548 行**，自检套件 **178 个**全绿；截图 `shots/round148.png`（1400×880）与
`round147.png` 逐像素差 **117,889** 个像素、落在 **594** 行（页工具栏占 40 px，编辑区整体下移），
同一画面连拍两张之间仍是差 0。
最近一轮（第 147 轮）核的是标签右键菜单：原文里**没有**「比较程序版本」这一条。管菜单那个模块
（`editor_manager_context_menu_mixin.pyc`，17,769 字节）里 13 个 `addAction` 加 4 个 `addSeparator`，
按字节扫「比较」0 处；比较的家是**页工具栏第四个按钮** `btnCompare`
（`editor_page.pyc` 里 `DIFF_COMPARE` 只出现 1 处，第 86 行）。181 个打包模块里提「比较程序版本」
的只有 `editor_page` / `welcome_page` / `program_diff_dialog` 三个，菜单那几个模块一处都没有。
于是把第 65 轮加进去的那一条撤掉，菜单回到 **13 条动作 + 4 条分隔线 = 17 行**
（`_pix147.py` → `_pix147.json`：17 / 13 / 4，菜单里没有「比较」）；常量 `TAB_MENU_COMPARE`、
派发支、比较窗与对比窗都留着，点名调派发支 `compare_file_requested` 照旧发出
（`dispatch_alive` 是 `True`），下一轮补页工具栏时 `btnCompare` 直接接这根线。台账加 5 条（新开一组
`compare_entry`，因为 `_v758.py` 每次整组重写 `context_menus`），现在是
**5,489 条 / 114 组 / 331 estimated / 1,043,542 字节**（离上限还剩 5,034），文档 **§0–§118 共
119 节 / 12,464 行**，自检套件 **177 个**全绿；截图 `shots/round147.png`（1400×880）与
`round146.png` 逐像素差 **0**。顺带堵了个老坑：单支节写入器 `--redo` 每跑一次会多留一行空行，
`_len147.py` 三种算法量出真数 12,464，`_v875.py` 已改成先 `rstrip` 再补一个换行。
最近一轮（第 146 轮）回头核的是「原文标签条到底接不接那套 24 帧」：结论是不接。
原文的标签条就是库里那个 `TabBar`，源码 `components/widgets/tab_view.py` 通篇没有 `wheelEvent`，
打包出来的 181 个模块里 `wheelEvent` 只在 `app/ui/code_editor.pyc` 出现（2 处），管标签条那两个模块
一处都没有；`setUsesScrollButtons` 全库 0 处，可滚那面旗是 `TabBar.setScrollable` 转交基类的。
所以原文标签条上的滚轮就是 Qt 的样子：**一格滚轮只换一格标签**（120 / 240 / 360 都一样），
往上退一格、往下进一格，到头停住，标签条自己一个像素也不横着挪、也没有动画
（`_probe146c.py` → `_pix146c.json` 十组）。复刻的 `EditorTabBar.wheelEvent` 现在只调一句
`super()`：改前量到「当前格 5 → 5、偏移 0 → 192 像素」，改后是「当前格 5 → 4、偏移 0 → 0」
（`_probe146d.py` → `_pix146d_legacy.json` / `_pix146d_after.json`）。第 145 轮那八条常量与四个
方法留着不动，它们是原文平滑滚动区的算法，只是标签条不接。台账加 8 条（`tab_wheel` 组），现在是
**5,484 条 / 113 组 / 331 estimated / 1,042,322 字节**（离上限还剩 6,254），文档 **§0–§117 共
118 节 / 12,404 行**，自检套件 **176 个**全绿；截图 `shots/round146.png`（1400×880）与
`round145.png` 逐像素差 **0**。
最近一轮（第 145 轮）问的是那一格横向滑动本身：原文 `qfluentwidgets/common/smooth_scroll.py`
第 81–85 行写着 `fps = 60`、`duration = 400`、`stepRatio = 1.5`、`acceleration = 1`，于是第 157 行的
`stepsTotal` 是 **24 帧**、第 168 行 `start(int(1000 / fps))` 是 **每帧 16 ms**（一格约 400 ms）；
第 146 行只留最近 **500 ms** 的滚轮时刻戳，第 150 行 `min(len / 15, 1)` 是连滚 **15 格**加速拉满，
第 160–162 行把一格 120 的滚轮折成 180 像素、满加速翻到 **360**；第 188–197 行那档 `LINEAR` 是
头一帧 0、中间最大、末帧最小的曲线，24 帧加起来正好一格。这一整套照抄进了复刻的标签条
（`editor.py` 八条常量 + 每 16 ms 一跳的定时器），`_probe145.py` 在真 1400×880 窗里量到的落位序列是
`0, 1, 4, 8, 13, … 184, 188, 191, 192`（合计 192），连滚 15 格一格 360，来回滚一趟回原位不积漂移。
静态画面里没有滚轮这回事，所以界面一个像素没变：另拍的 `shots/round145.png`（1400×880）跟
`round144.png` 逐像素差 **0**。台账新开 `tab_wheel` 一组 11 条，现在是 **5,476 条 / 113 组 /
331 estimated / 1,040,589 字节**（离上限还剩 7,987），文档 **§0–§116 共 117 节 / 12,341 行**，
自检套件 **175 个**全绿。
最近一轮（第 144 轮）问的是「标签条可滚」这面旗是谁打开的：原文 181 个模块里，
`setScrollable` 只有 **1 个模块、1 处** —— `ui/components/editor/editor_manager.pyc` 的
`EditorManager.__init__`（源第 31 行起）。那份 `.pyc` 的 marshal 段本机读得动，于是常量池与名字表整个
看得见（常量 **11** 个、名字 **56** 个、字节码 **2,032** 字节）：数字只有 `120` / `150` / `200`，
还带一个 `('light', 'dark')` 的元组，所以复刻里原先猜的 `QColor(0, 0, 0, 120)` 换成了真数 ——
深色 `(120, 120, 150)`、浅色 `(200, 200, 200, 150)`（按亮度认主题这一处是推断）。名字表里还有
`setCloseButtonDisplayMode` + `ALWAYS`，说明每格常显关闭按钮，复刻本来就这样，不动。参数是 `True`
还是 `False` **读不到**：那 2,032 字节是 CPython 3.12 的字节码，本机只有 3.11，反汇编走到偏移 910
就错位（`py -3.12` 没装），所以标签宽度逻辑没动。台账新开 `tab_handle` 一组 8 条，现在是
**5,465 条 / 112 组 / 331 estimated / 1,038,515 字节**（离上限还剩 10,061），文档 **§0–§115 共 116 节 /
12,261 行**，自检套件 **174 个**全绿。界面代码等于没动，另拍的 `shots/round144.png`（1400×880）
跟 `round143.png` 逐像素差 **0**。
最近一轮（第 143 轮）问的是上一轮留下的尾巴：那 159 条带 `app/` 前缀的 `source` 为什么老是
写回来。答案是台账每一组条目都由一支自己的套件按它手里那份表整组重写，表里原来就写着带前缀的
路径 —— 这样的主人一共 **13 支**。拿条目名去核每支套件的正文，13 个组每组都只在一支里全中，
没有两组分写的，所以改法很干脆：只把「整个字符串以 `app/` 开头、里面又出现 `.py`」的那种字面量
收成相对路径（别的 `app/` 字面量本轮数到 0 处，脚本也会报出来并拒绝动）。门禁整套跑完以后再数，
带前缀 **159 → 0 条**，台账 **1,037,197 → 1,036,537 字节**（省 **660**，离上限还剩 **12,039**），
条数仍是 5,457 条 / 111 组 / 329 estimated。上一轮记的「该省 15,403 字节」是按字符数错的算法：
一行少写一个 `app/` 只少 4 字节，159 行最多 636；实测 660，多的 24 说明有若干行的 `app/` 出现不止
一次（没有逐行核过，按推断记）。界面一个像素没动，所以没重跑 `_pix142.py`（它一跑就会盖掉第 142
轮钉住的像素数），`shots/round142.png` 仍是 1400×880。`_v871.py` 补了 §114，文档现在是
**§0–§114 共 115 节 / 12,171 行**，自检套件 **173 个**全绿。
界面代码一行没改，另拍的 `shots/round143.png`（1400×880）跟 `round142.png`
逐像素差 **0**。
最近一轮（第 142 轮）问的是另一个方向：没有滚动箭头，那栏外那几格靠什么挪进来。原文标签栏自己
**一行滚轮代码都没有**（整份 1,115 行里 `wheelEvent` / `scrollTo` / `ensureVisible` /
`horizontalScrollBar` 各 0 处），能滚是因为它是一条 `SingleDirectionScrollArea`（只朝一个方向滚的
滚动区）：`scroll_area.py` 第 84–89 行的 `wheelEvent` 把横向滚轮（第 85–86 行）原样 `return` 掉、竖向
的第 88 行交给 `smooth_scroll.wheelEvent`；`smooth_scroll.py` 第 160 行 `delta * stepRatio`（1.5）把一格
滚轮 120 变成 **180 像素**，第 157 行算出 **24 步**、第 168 行每步约 16 ms（合计约 400 ms），第 150 /
161–162 行连着滚还能加速到 360；最后第 120–122 行落在**那条被第 62 / 66 行 `setForceHidden` 藏起来的
横滚动条**上 —— 条子看不见，但滚轮能把标签条横着挪，**当前标签不动**。复刻的 `QTabBar` 收到滚轮是
换一格（实测 10 → 9 → 10），所以 `editor.py` 这一轮补上 `TAB_WHEEL_STEP = 180` 与 `_strip_offset`
那套：一格滚轮横挪 180 像素（上限就是溢出多少，本轮 11 格量到 37 像素）、横向滚轮收下但不挪、
`tabAt` 与三个鼠标事件先把偏移加回去（**挪过之后点哪格还是哪格**，同一个 x 从第 9 格变成第 10 格）。
真窗口里一格滚轮栏内 8,054 个像素变、格子框一个没动、当前格仍是第 10 格；挪出去再滚回来跟没挪过
逐像素相同；`shots/round142.png` 对上一轮整窗差 **0** 个像素（开窗偏移是 0，走原来的画法，所以
第 130–141 轮钉住的像素账继续有效）。原文那 400 ms 的滑动与连滚加速是复刻故意没照抄的两处，
写在 `editor.py` 的注释里。这会儿台账只剩 430 字节，所以先把 `source` 里 3,963 处 `app/` 前缀收掉
（省 16,039 字节，台账路径一律相对 `app/`）再加 24 条 `tab_geometry`（99 → 123 条）。**注意**：
门禁整套跑完以后有 159 条被各自的写入器（`_v755.py` 这类套件自带的那份表）按原样写了回去，
所以台账现在落定在 **5,457 条 / 111 组 / 329 estimated / 1,037,197 字节**（离上限还剩 11,379）；
要把那 159 条也收掉得连写入器的表一起改，留在下一轮 —— 下一轮（第 143 轮）已经这么做了：13 支
写入器的表一起收，带前缀 159 → 0 条，台账落定在 1,036,537 字节（余 12,039），见下面第 143 轮那段。
最近一轮（第 141 轮）问的是标签栏装不下以后会不会冒出左右两个滚动按钮：原文 `tab_view.py` 里
根本没有那两个东西 —— 标签栏是第 328 行 `class TabBar(SingleDirectionScrollArea)`（一条只朝一个
方向滚的滚动区），第 372–373 行把横竖两条滚动条都钉成 `Qt.ScrollBarAlwaysOff`，整份 1,114 行里
`ScrollButton` 与 `setUsesScrollButtons` 各数到 0 处。装不下时它靠**挤**：第 463 行「不滚就用
`tabMinimumWidth()`、滚就用 `tabMaximumWidth()`」，于是默认（第 346 行 False）每个标签先压到 64
（第 350 行）、往 240（第 349 行）封顶，一路挤到挤不下就溢出栏外。复刻的 `QTabBar` 宽度 64–240
本来就照这条卡着，差的是 Qt 在装不下时自己露的两个 24×46 箭头：真窗口里改前第 11 格起露在
x=970 / 993，10→11 格差 8,094 个像素；`editor.py` 第 3309 行改成
`self.tabs.setUsesScrollButtons(False)` 之后一格都不露，10→11 格 6,146 个像素、11→12 格 2,408 个；
`shots/round141.png` 对上一轮整窗差 174 像素（全在状态栏那条，标签栏内 0）。开标签仍比原文多一声
（Qt 的 `addTab` 自己喊），继续留着。
最近一轮（第 139 轮）数的是删/插标签那一刻那声信号：原文 `tab_view.py` 里
`currentChanged` 一共 9 处，`setCurrentIndex`（第 521–530 行）自己一声不喊，插在当前之前只把
序号加一（第 456–457 行）、开第一格（第 483 行）、关左边那格（第 493 行）、只剩一格（第 499 行）
也都是 0 声；只有关掉正在看的那格（第 496–497 行）与关掉第 0 格（第 501–503 行）各喊一声，
而且喊的时候格子还在 `items` 里（第 506 行才摘）。复刻原来靠 Qt 自己喊，关一格喊两声、第一声
还落在「文档已摘、标签未换」的半截状态里（真窗口量到停在第 2 页 C.LS，错的页）。改成先用
`blockSignals(True)` 挑好格子、再只喊一声之后，七种情形里四种关上（2→1、1→0），那一瞬停在
第 1 页 A.LS。画面一个像素没动：同一次关标签改前改后差 0 个，`shots/round139.png` 对上一轮
整窗 0 个。开标签仍比原文多一声（Qt 的 `addTab` 自己喊的，压平要接管「新开的程序落到哪一页」，
改动面太大，留着并记在文档里）。
最近一轮（第 138 轮）对的是标签栏的位置规则：原文 `tab_view.py` 的 `insertTab`
把 -1 换成 `len(self.items)`（第 452–453 行），新标签一律接在**末尾**；`removeTab`（第 487 行）
关掉正在看的那格且序号大于 0 时走第 496 行 `setCurrentIndex(currentIndex() - 1)`，选**前一格**，
只剩一格就一格不选（第 499 行），正在看第 0 格则选顶上来的那格（第 501–502 行）。
复刻原来靠 Qt 自己的 `removeTab`，选的是后一格；改成 `CLOSE_SELECTION = "previous"` 之后
四条场景逐条对上。真窗口里两种做法差 6,998 个像素（全在标签栏，框 x 319…514、y 55…90），
同一场景连抓两次差 0 个。
最近一轮（第 137 轮）量的是标签栏右端那 3 像素：原文排布局时在标签行与加号之间塞了
`addSpacing(3)`，而加号在原程序里是藏着的（`setAddButtonVisible(False)`），这 3 像素照样留着。
复刻没有加号，真窗口量下来那 3 像素落在托盘底色 `#1F1F1F` 上、最后一格右边还余 191 像素栏底色，
不画看不出；真塞进布局（间隔 3）会动 138 个像素、塞进最后一格会动 1,677 个，都不是原文的样子。
所以复刻仍不画，只把顺序与那个 3 写进代码（`ADD_LAYOUT_ORDER` / `TAB_ADD_SPACING = 3`）。
最近一轮（第 127 轮）改的是资源管理器顶上那行：标题 `'  资源管理器'`（两个前导空格）、条高 30、
标题行上没有按钮（原文整个模块里 `setToolTip` 与 `TransparentToolButton` 各 0 次），
空状态那排（尚未连接机器人 / 或打开本地文件夹）挪到标题条下面。
最近一轮（第 128 轮）改的是编辑器标签栏：原文每个标签的样式里 `border-top: 2px` 是**常驻**的，
选中只换颜色，复刻原来把它画在选中态上，切标签时那行字会上下挪 1 像素；
现在连未选中也留着这 2 像素（透明），配色换成原文那两套（深 `#39404B` / `#4CC2FF`、
浅 `#F8FAFD` / `#0078D4`），字重 600 / 500。
最近一轮（第 129 轮）补的是标签高度：原文那支托盘的高不是它自己写的，是界面库写死的
46 = 上 5 + 标签 36 + 下 5（qfluentwidgets 1.11.3 的 `tab_view.py` 里 `TabBar` 行 369
`setFixedHeight(46)`、`itemLayout` 行 390 `setContentsMargins(5, 5, 5, 5)`、`TabItem` 行 94
`setFixedHeight(36)`）；复刻原来靠 `padding: 7px 14px` 把 46 撑出来，现在标签自己 36
（含 2 像素顶线）、上下各留 5，切标签时字不挪。
最近一轮（第 134 轮）补的是上一轮记进 §104 的那件活：原文长名**最后 10 像素淡出**。
原文 `tab_view.py` 第 298 行 `_drawText` 自己画字，第 299 行量字宽、第 303 行算文字框（左边 10 像素、
给关闭按钮留 47 或 20）、第 313 行只在「字比框宽」时换成线性渐变笔 —— `(rw - 10) / tw` 处仍是字色、
`rw / tw` 处已透明，就是**框尾最后 10 像素由字色匀到透明**。复刻的标签栏没有 `TabItem` 那一层，
于是在标签栏上面盖一层 `TabFadeOverlay`（标签栏的兄弟控件、`raise_()` 到上面），只在超框时
把那一小段用底色渐变盖回去。**踩到个看不见的坑**：画在标签栏自己的 `paintEvent` 里、
或者挂成它的子控件，`bar.grab()` 数得到、整窗口 `grab()` 却一个像素都不落；改成兄弟层才落下来。
像素账：改前改后整窗口**变 62 个像素**、范围 [903, 67, 912, 78]（就是那块 10×25）、**块外 0 个**；
四个标签超框标志 `[False, False, False, True]`，长标签框宽 240 / 字宽 422。
台账 `tab_width` 19 → 27 条，到 5,342 条 / 111 组、1,026,352 字节（离上限只剩 22,224）；
节写入器 `_v862.py` 补 §105，文档到 106 节 / 11,175 行；门禁套件 163 → 164；默认界面截图
跟上一轮逐像素比 **0 个像素变**。
最近一轮（第 133 轮，接着第 132 轮的实测）把「64 / 240 在界面上长什么样」量了出来：
造了单字符 / 7 字符 / 43 字符三个标题，裸标签栏是 **42 / 144 / 756**，夹过之后 **64 / 144 / 240**，
真的主窗口里是 **67 / 145 / 240** —— 所以 **64 是下限不是定值**（多出的 3 像素是标签自带留白与顶线），
长名不夹会一个吃掉整条栏的 76%。照原文第 463 行补了「滚动时下限直接 240」那一支
（`EditorTabBar` 自带 `_isScrollable`，因为 PyQt5 的 `QTabBar` 没有 `isScrollable()`，
直调会让进程 0xC0000409 崩掉）。还翻到原文 `_drawText`（第 298 行）长名是**最后 10 像素渐隐**、
不画省略号，复刻这轮先做到「不画省略号」（`setElideMode(Qt.ElideNone)`），渐隐留作下一件活。
台账 `tab_width` 15 → 19 条，到 5,334 条 / 111 组、1,024,003 字节（只剩 24,573）；节写入器
`_v861.py` 补 §104，文档到 105 节 / 11,073 行；门禁套件 162 → 163。
最近一轮（第 131 轮）把标签栏那几个数的去向查清了：`tab_view.py` 里管宽度的是
**64 / 240**（行 349 / 350，行 463–465 设到整个标签控件上），上一轮担心的 `120 / 150 / 200`
在那支 1,114 行的文件里**一行都没有**（散在动画里），`-1` 的 12 行全是哨兵值。复刻新增
`EditorTabBar` 把标签宽夹到 64–240（宽度不写进样式表，因为样式表量的是内容盒，会变成
94/270；也不能删 `setExpanding(False)`，否则标签等分会变成 300/300/300）。台账新开一组
`tab_width` 15 条，到 5,330 条 / 111 组、1,022,885 字节（离上限还剩 25,691）；节写入器
`_v860.py` 补 §103，文档到 104 节 / 11,004 行；门禁套件 161 → 162。这一轮界面其实没变
（现在开着的三个标签本来就落在 64–240 里），标签栏矩形里 0 个像素变。
最近一轮（第 130 轮）把标签栏那几个数单独记了一组：台账新开 `tab_geometry` 8 条
（托盘 46、每标签 36、上下各 5、算式 5 + 36 + 5 = 46、复刻那四行 QSS、复刻现量的涂色 36 行
与上下 5 行），台账从 5,307 条 / 109 组到 5,315 条 / 110 组、文件 1,018,664 字节
（离上限还剩 29,912）；节写入器 `_v859.py` 补 §102，文档到 103 节 / 10,884 行；
门禁套件 160 → 161。
想按参考图的尺寸看界面：`python main.py --size 1799x1199`（两种都支持，见下一段）。
`reference/` 里那几张参考图是 1799×1199 与 2560×1528 拍的，尺寸记在 `refshots.py` 一处
（第 124 轮加的；那五张里有一对其实是同一张，所以是四张画面）。

这张表第 100 轮瘦过一遍：原 4462 条里有 396 条是「原文里有哪些名字」的目录式条目（函数清单行、
依赖与常量清单、反编译出的局部变量表），它们不改变界面上看到的行为，删掉后文件从 1043 KB 降到 933 KB，
数值、阈值、颜色、开关和用户看得见的文案一条没动。第 101 轮又加回 64 条（整篇文件骨架检查那些），
第 102 轮再加 134 条（位置定义逐字段那些），第 103 轮再加 110 条（公共编号与具名参数那些），
第 104 轮再加 120 条（指令分派与指令头池那些），
第 105 轮把每条 `source` 的说明收紧（条数、`name`、`value` 一条没动）腾出 82 KB，
再加 51 条（33 个指令分类表那些）；
第 106 轮再加 33 条（`core/asbn/rules.py` 那层读 json 的资源读取），
第 107 轮再加 38 条（`ui/syntax_rule_data.py` 那 3 张表与 6 个函数），
第 108 轮再加 39 条（`core/asbn_kernel.py` 转发的那 65 个名字与 `asbn/validation.py` 那 8 个
函数的文档串），第 109 轮再加 43 条（`core/asbn/lexer.py` 那层切词：字节、名字、两个正则、
认领 5 个、缺 9 个与它们的字节），第 110 轮再加 46 条（`core/asbn/program_calls.py` 那层程序
调用：13 个代码对象的行号与字节、68 条话术、认领 5 个、缺 9 个），第 111 轮再加 50 条（`core/asbn/applications.py` 那层应用参数与码垛：32 个代码对象的行号、
字节码与入参、45 条规则号、194 条话术、认领 5 个、缺 2 个），
第 112 轮再加 52 条（`core/asbn/data.py` 那层帧／数据／标定／宏：30 个代码对象、28 个方法的行号与字节码、
43 条规则号、169 条话术、11 个上限、认领 11 个、缺 1 个），
第 113 轮再加 57 条（`core/asbn/welding.py` 那层焊接／喷涂／轮廓：19 个代码对象、17 个方法的行号与
字节码、41 条规则号、180 条话术、9 个上限、认领 7 个、缺 1 个），
第 114 轮再加 62 条（`core/asbn/parser_base.py` 那层公共游标、引用检查与错误恢复：26 个代码对象、
17 个方法的行号与字节码、11 条规则号、19 条话术、7 张分类表、7 个自写帮手），那一轮收尾时 1017.1 KB，
离 1024 KB 门槛只剩 7,019 字节（第 114 轮先按第 105 轮的手法把 2006 条 `source` 收到 64 字节腾出
9,805 字节，再加这一组的 62 条，条数一条没删）；第 115 轮再加 31 条（接线那一组
`asbn_parser_base_wiring`：`Cursor` 14 个方法、`WIRED` 3 个消费者、`RENAMED` 3 条、`NOT_REPRODUCED`
1 条），加条之前先把 4,323 条 `source` 收到 32 字节（1,047,453 → 946,418 字节；之后门禁里有套件按自己的
格式把整份写回，变成 958,795 字节；再把 8 条被收掉模块行号的 `source` 补回来，落到 958,775 字节）；
第 116 轮再加 39 条（新组 `asbn_parser_base_wiring_2`：三支的基类与留下的帮手、`peek` 的 `ahead`
参数与 12 处调用点、`WIRED` 6 条、`PanelProblem` 六字段、冒烟与门禁的项数），加条之前把 448 条
`source` 再收一遍到 32 字节（958,775 → 946,394 字节），
第 117 轮再加 32 条（组 `asbn_diag_shape`：把面板那条的形状并到原文的诊断上，字段、等级折算、
列号约定、还分开的两套各自的理由），
第 118 轮再加 16 条（组 `asbn_level_shape`：等级表只剩一处定义、六支同一个兜底函数、改前改后
48 格一个不差、骨架层删掉的同值条目），
第 119 轮再加 17 条（组 `level_words_shape`：中文等级词的来源只剩一处、界面那几处还写着字面量、
三个新名字与原表是同一批、两张反查表怎么推的、快照 22 格一个不差），
第 120 轮再加 18 条（组 `ui_level_words_shape`：界面改成引用一处定义、还剩几个弹窗标题、
改前改后截图差 0 个像素、门禁几个套件），
第 121 轮再加 16 条（组 `level_words_registry`：定义之外剩下的九处逐处点名、
几处是标题几处是注释、还有几处在比大小、截图差几个像素），
第 122 轮再加 19 条（组 `level_words_titles`：八处标题收进一张表、几处已改引、
还留着几处字面量、改前改后截图差几个像素、门禁几个套件），
第 123 轮再加 18 条（组 `level_words_last`：最后一处注释改成点名常量、定义之外还剩几处、
几个文件还写着那三个词、改前改后截图差几个像素、门禁几个套件），
现在是 **990,209 字节 = 967.0 KB**（门禁跑完现测），离 1024 KB 顶还剩 58,367 字节，
条数一条没删。

这一轮（第 123 轮）做的是**把最后一处注释举例也改成点名常量**（代码只动 1 行，界面一个像素没变）：
`app/asbnparser.py` 第 259 行原来把兜底那一格的值原样抄成一个举例（引号里直接写那个词），
现在改成点名 `asbnmodels.PANEL_INFO` —— 说的是同一件事，读的人不用猜；这个文件一行没多没少。
它**没有**去 import 那两张表：它是解析器，`asbnmodels` 反过来要用它，真去 import 就绕成圈了；
注释不参与运行，读代码的人照样找得到那一格叫什么。
改完 `app/` 顶层还写着这三个词的地方是 2 个文件 10 处：`asbnmodels.py` 8 处（等级表的定义）
加 `titletexts.py` 2 处（标题表两个常量的值）—— **定义之外再没有一处自己写一遍**，
**拿等级比大小的仍 0 处**。
台账加一组 `level_words_last` 18 条，`MECHANICS.md` 加 §96，节数 96 → 97、行数 10,223 → 10,302；
门禁 153 → 154 个套件。窗口照旧重出一张，跟改前那张逐像素比 **1,232,000 个像素，差 0 个**。
顺手修好两处会拦住门禁的旧判据：§95 那支写入器原来钉着「§94 合计 11 处」和「§95 自己是最后一节」，
这一轮 `asbnparser` 不再写词、§96 又接在后面，两处都改成现读，断言一条没删。
下一轮的路：拿 `reference/` 里那五张图再核一遍界面，或者挑一个还没复刻的模块接着做。
上一轮（第 122 轮）做的是**把八处标题收进一张表**：新加的 `app/titletexts.py` 里只有两个常量
（`TITLE_INFO`、`TITLE_ERROR`），窗口标题、右下角 Toast 的抬头、消息框标题都从它取，
八处自己不再写那两个字。为什么标题不跟等级表合用一张：必填项那条 Toast 抬头是「提示」、
等级却是 `warning`，两件事绑在一起，以后改一边就会莫名其妙地带动另一边。
改完 `app/` 顶层那三个词只剩 3 处字面量（新表里两个常量的值 + `asbnparser.py` 那处注释），
**拿等级比大小的仍是 0 处**。一共只改 14 行，六个文件行数一个没变（上一轮那张表是按行号钉的）。
台账加一组 `level_words_titles` 19 条，`MECHANICS.md` 加 §95，节数 95 → 96、行数 10,125 → 10,223；
门禁 152 → 153 个套件。窗口照旧重出一张，跟改前那张逐像素比 **1,232,000 个像素，差 0 个**。
顺带记一笔这轮查清的一件事：§94 里那八格和两个数**是现算的，不是手抄的**。
`_study/tools/_v764.py`（§39 那个节写入器）每跑一次就把文档截到 §39 再重写自己那节，
于是 §39 之后每一节都由各自的写入器按**当时的 `app/`** 重新追加 —— 这一轮改完代码，
§94 那八格自己就变成引用 `titletexts` 的写法、「顶层合计」也从 17 换成 11。
先前写了 `_study/tmp60/_fix94.py` 想把它按第 121 轮原话钉回去，跑完门禁才发现钉不住、
也不该钉（同一页上「定义之外还剩 3 处」已经是今天的数，钉回去这一页就自相矛盾）。
`_fix94.py` 留在原处当这次核对的记录；`_v851.py` 改成「§94 已经在文档里就只校验、不重写」，
手工重跑不再动它，`_v852.py` 也不再拿旧数字当判据。
下一轮的路：把 `asbnparser.py` 那处注释举例也走一遍，或者拿 `reference/` 里那五张图再核一遍界面。
上一轮（第 121 轮）做的是**把剩下那九处逐处点名**（只加台账与一节文档，代码一行没动）：
上一轮清完界面里拿中文比等级的六处之后，`app/` 顶层还写着那三个字的只剩九处——
八处是窗口与 Toast 的标题（`_w458.py`、`feedback.py` 两处、`mainwindow.py` 两处、
`navigation.py`、`syntaxrules.py`、`updater.py`），一处是 `asbnparser.py` 的注释举例；
**拿等级比大小的剩 0 处**。标题为什么不跟着改：标题跟「这条问题属于哪个等级」是两件事，
绑在一起会让窗口标题跟着面板换说法一起变。
台账加一组 `level_words_registry` 16 条，`MECHANICS.md` 加 §94，
节数 94 → 95、行数 10,058 → 10,125；门禁 151 → 152 个套件。
窗口照旧重出一张，跟上一轮那张逐像素比 **1,232,000 个像素，差 0 个**。
下一轮的路：拿 `reference/` 里那五张图再核一遍界面，或者改做一轮界面。
上一轮（第 120 轮）做的是**把界面那边也接到这一处上**（只换取值来源，界面一个像素没变）：
编辑器画错误竖条、代码问题面板按等级上色、主窗口给 AI 助手报错误条数，原来都是拿中文
（错误／警告／提示）比大小，现在一律引用 `asbnmodels` 的 `PANEL_ERROR`／`PANEL_WARNING`——
**6 处字面量变成 0 处**，`editor.py`、`panels.py`、`mainwindow.py` 各加一行 `import asbnmodels`。
有三个地方写着同样的字却不是等级（两个消息框标题、一个「加载配置失败」的标题常量），
故意没动：那是窗口标题，跟着面板换说法会莫名其妙地改名。
改前把窗口截图留了个底，改完再出一张，逐像素比 **1400×880 共 1,232,000 个像素，差 0 个**。
覆盖表仍**没动，133 / 181**。下一轮的路：把界面里那三处弹窗标题与剩下的散处
（`feedback.py`／`navigation.py`／`updater.py`／`asbnparser.py` 的注释）各自按「标题」与
「等级」分清楚，或者改做一轮界面。
上一轮（第 119 轮）做的是**把三个中文等级词也收成一处**（后端收口，界面一行没动，禁词也没添）：
界面上的三个中文词（错误／警告／提示）原来在三个后端文件里各写了一遍字面量——`asbnmodels`
的等级表里有一份，`attributes` 的 `ERROR`／`WARN`／`INFO` 和 `validator` 的那三个常量里又各写一遍。
这一轮 `asbnmodels.PANEL_LEVELS` 成了**唯一**的写法，另开三个名字 `PANEL_ERROR`／`PANEL_WARNING`／
`PANEL_INFO`（值就是表里那三格）；`attributes` 与 `validator` 的这三个常量改成对着这三个名字取，
`PANEL_CONFIDENCE` 的键也换成这三个名字，`validator` 的 `LEVEL_CODES`／`LEVEL_NAMES` 由 `LEVELS`
现推。于是这三个中文词在后端只出现在表里那三格：`attributes.py` 与 `validator.py` 里的中文等级
字面量从九处降到 **0 处**（全 `app/` 还剩 23 处，界面那四个文件占 9 处，是下一轮的事）。
改之前先拿八个等级词把三支各喂一遍、记下拿到的值，改完同喂一遍：**22 格，不一样的 0 格**，
另 1 格是这一轮新加的名字（`asbnmodels.PANEL_ERROR`），改前不存在。
覆盖表**没动，仍是 133 / 181**。下一轮的路：界面那四个文件（`editor.py`／`panels.py`／
`mainwindow.py`／`syntaxrules.py`）里还写着 9 处中文等级字面量，可以照这一轮的办法也收过去，
或者改做一轮界面。
上一轮（第 118 轮）做的是**把「等级词换中文」收成一处**（后端收口，界面一行没动，禁词也没添）：
原文那一层把报错分三档（`error`／`warning`／`unknown`），面板上显示的是三个中文词
（错误／警告／提示）。「这个词显示成什么」原来写成 `PANEL_LEVELS.get(level, "提示")`，六处各写
一遍，其中四支解析器还各自抄了一份 `PANEL_LEVELS` 字典（`asbnparser` 那份多留了一个同值的
`not_implemented`）。这一轮只在 `asbnmodels` 里留一张表和一个小函数 `panel_level(level)`，兜底写成
`PANEL_LEVELS.get(level, PANEL_LEVELS["unknown"])`——「不认识算提示」只有一个说法；四份抄来的表
删掉，六个调用点全改成调这个函数。改之前先拿八个等级词（含空串、中文、数字、`None` 这种表里
没有的）把六个出面板条目的入口各喂一遍、记下拿到的那一条，改完同喂一遍：6 个模块 × 8 个词
= **48 格，改前改后不一样的 0 格**，报错显示的等级一个字没变；六支拿到的是同一个字典对象、
同一个函数对象。`asbnparser` 的 `LEVEL_WORDS`（三个词）留着——那是词汇表，不是等级表。
覆盖表**没动，仍是 133 / 181**。下一轮的路：`asbnvalidation` 里那九个报错帮手的 `rule_id` 与
话术表还没跟 `attributes` 的 `KIND_LEVELS` 对齐，两处各有一份「哪档算错误」的映射，这是后端里
最后一处两套写法；也可以改做一轮界面。
上一轮（第 117 轮）做的是**把两套报错形状并成一套**（后端收口，界面一行没动，禁词也没添）：
`asbnvalidation.PanelProblem` 不再自己写字段，改成 `asbnmodels.Diagnostic` 的子类——字段定义
只剩原文那一份（七个：`line`／`column`／`length`／`level`／`message`／`rule_id`／`confidence`），
面板那一条只留两件事：位置参数的次序（等级／行／列／长度／话术／规则号，六支解析器里的老写法
一个字不用改）与「列号从 1 起」的约定（原文 `Diagnostic.column` 是 0 起的码点列号，这条写在
文档串里，别靠猜）。`confidence` 按 `PANEL_CONFIDENCE` 由等级补齐，所以一路往上的 `to_dict()`
不会缺键。`asbnapplications` 里那份 `except ImportError` 的兜底拷贝删掉了、改成从 `asbnmodels`
取：三处 `import` 到的是同一个类对象、`PANEL_LEVELS` 是同一个字典对象，全 `app/` 里
`class PanelProblem` 只剩一处。仍分开的两套各有理由——`attributes.Diagnostic` 多一个 `kind`
（五档，按 `KIND_LEVELS` 折成面板三档），`validator.Problem` 是 `core/syntax_validator.py` 的
忠实复刻、列名照原文就叫 `col`。覆盖表**没动，仍是 133 / 181**。
上一轮（第 116 轮）把剩下三支也接到那层公共游标上——`asbnparameters._Parser`、
`asbnpositions._Parser`、`asbnprogramcalls._Parser` 各删掉自己那 4 个游标方法
（`more`／`peek`／`take`／`word`），改成继承 `asbnparserbase.Cursor`；`Cursor.peek` 与
`ParserBaseParser.peek` 都加了 `ahead=0` 参数（三支里要往后看一两格的调用点共 12 处），
`ahead=0` 时行为与第 115 轮一字不差。`WIRED` 从 3 条变 6 条，`surface()` 的 `wired` 跟着变 6。
三支的公开入口与界面一行没动。顺手纠正一处：`PanelProblem` 六字段那一轮实测是
`line`／`column`／`length`／`level`／`message`／`rule_id`（第 115 轮记成 `rule` 与
`token_text`），已按实测改在模块与 §89 里。
上一轮（第 115 轮）做的是**接线**——把三支 ASBN 解析器换到第 114 轮搬进来的那层
公共游标（`app/asbnparserbase.py`，原文 `core/asbn/parser_base.py`）做底座，界面一行没动：
`asbnapplications._Parser` 从继承 `object` 改成继承 `asbnparserbase.Cursor`，自己那 8 个游标方法
（`__len__`／`more`／`peek`／`take`／`text`／`word`／`at`／`at_end`）删掉、改用底座上的同名方法，
底座那一支（`class Cursor` 到 `WIRED`／`wired_consumers()`，即 `class _Stop` 之前）7,101 字节 / 169 行 / 14 个方法（第 115 轮记的是 6,263 字节 / 158 行，第 116 轮给 `peek` 加了 `ahead`）；报错那九个帮手与 `PanelProblem` 六字段一字没动，
`asbnapplications` 的认账表变成 `RENAMED` 3 条（`models`／`parser_base`／`rules`）、
`NOT_REPRODUCED` 只剩 1 条（`rule_data`）。`asbndata.DataParser` 与 `asbnwelding.WeldingParser`
本来就不带自己的游标，借的是 applications 那支，于是跟着立在同一个底座上——这是复刻侧的桥，
不是原文的调用关系，两家的模块文档串都写明了。`asbnparserbase` 另加 `WIRED`（3 个消费者）与
`wired_consumers()`，`surface()` 多两个键 `cursor_methods`／`wired`。与原文仍差一处并在文档串里写明：
走到末尾时 `peek` 给 `None`，原文给语句尾那个记号。覆盖表**没动，仍是 133 / 181**——原文
`core/asbn/parser_base.py` 早先就被 `attributes.py` 点了名，算在「已复刻」里了，
「没找到引用」也还是 47 条。下一轮有两条路：把 `Diagnostic` 与 `PanelProblem` 两套报错形状并成一套，
或者把 `asbnparameters`／`asbnpositions`／`asbnprogramcalls` 里那三支还自带 `peek`／`take` 的
`_Parser` 照这一轮的办法换过来。
上一轮（第 114 轮）补的是**原文解析器的公共底座**——原文
`core/asbn/parser_base.py`（转储 `.pyc` 34,988 字节 / 26 个代码对象，17 个方法、方法字节码合计
17,196 字节，模块文档串「公共游标、引用检查和错误恢复。」），复刻落在 `app/asbnparserbase.py`：
一只往前走、可回退一格、可整队列存取的记号游标，一段把三支解析器共用的引用检查（寄存器、间接下标、
复合下标、SR 注释字节数），和一套「出错后跳到下一条语句接着读」的恢复流程。11 条规则号与 19 条中文
提示逐字照抄，用 `marshal` 读原文常量池逐条核对，11/11 与 19/19 命中；原文常量池里带点号的串有 13 条，
其中 2 条是碎片（`...` 与 `reference.`），所以完整规则号是 11 条——两个数都写在模块里。这一轮**只搬、
没接线**：`asbnapplications`／`asbndata`／`asbnwelding` 三支眼下各带一份自己的游标与恢复流程，
换底座要连它们三家的自检一起改，留到第 115 轮单独做。`app/startup.py` 的
后台预载多读一个 `asbnparserbase`，八样变九样。覆盖表**不变，仍是 133 / 181**——原文
`core/asbn/parser_base.py` 早先就被 `attributes.py` 点了名，算在「已复刻」里了，
「没找到引用」也还是 47 条。
上一轮（第 113 轮）补的是**原文「焊接、喷涂与轮廓参数」那一层**——原文
`core/asbn/welding.py`（转储 `.pyc` 49,551 字节 / 19 个代码对象，类在第 13 行、17 个方法、方法字节码
合计 21,804，模块体 68 字节、类体 138 字节；字节数取自转储的 `.pyc`，不是源码大小），复刻落在
`app/asbnwelding.py`：轮廓（`CTOOL`／`D`／`L`／`W`／`R`）、接缝（`SEAM_S`／`SEAMVEL`）、焊接控制
（`RESET`／`DETECT JOINT`／`SV`／`WC`）、`WELD`／`ARC`／`LASER` 的起弧与收弧、`IC`／`PPS` 工艺指令、
`FN`、`BACKUP`、`FUNC`／`PAINT`、`SEARCH`／`TRACK` 都归它管。41 条规则号（9 组前缀，最大一族是
`welding.*` 的 10 条）与 180 条中文提示逐字照抄，用 `marshal` 读原文常量池逐条核对，180/180 与
41/41 命中；复刻话术表 198 条比 180 多 18 条不带中文的片段（16 条纯 ASCII 加 2 个全角符号，
原文池里逐条都有，只是不带中文）。
按原名拿到 7 个（`__doc__`、`re`、`struct`、`models`、`_integer`、`rules`、`WeldingParser`），
改名 4 个（`re`／`struct`／`models`／`rules`），只缺 1 个（`rule_data`）；原文有 `parser_base` 那一层
（34,988 字节、19 个名字）而复刻还没搬，这一层先借 `asbnapplications` 的游标，另 9 个外来方法补了
最窄的替身——替身只是按这一层的话术与常量写的，算推断，都记在 `NARROWED` 里。`app/startup.py` 的
后台预载多读一个 `asbnwelding`，七样变八样。覆盖表随之 **133 / 181**，「没找到引用」从 48 条降到 47 条。
上一轮（第 112 轮）补的是**原文「帧、数据、标定、宏和辅助指令」那一层**——原文
`core/asbn/data.py`（转储 `.pyc` 52,072 字节 / 30 个代码对象，类在第 18 行、28 个方法、方法字节码
合计 22,222，模块体 92 字节、类体 198 字节；字节数取自转储的 `.pyc`，不是源码大小），
复刻落在 `app/asbndata.py`：`LOCK`／`UNLOCK`、`PL` 三项来源、`PALLETIZING`
编号、`DIAG_REC`、标定与检测记录、坐标系与工具编号（含附加运动组）、`SKIP CONDITION`、`MESSAGE`、
限速两串、区域值与两字节编码、数据引用、比较值、`UALM`、编号宏、`PAYLOAD`、`OVERRIDE`、`COL` 都归它管。
最值钱的仍是**话术与规则号**：43 条规则号（分 15 组前缀，最大一族是 `frame.*` 的 11 条）与 169 条
中文提示逐字照抄，用 `marshal` 读原文常量池逐条核对，169/169 与 43/43 命中；28 趟方法的入参表
（`co_varnames`）逐个比对，不合 0 / 28。按原名拿到 11 个（五个头字表里那四个 ＋ `GROUP_NAMES`、
`Decimal`、`struct` 这些），改名 2 个（`models` → `asbnmodels`、`rules` → `asbnrules`），
只缺 1 个（`rule_data`，整层规则数据不属这层的判断逻辑，不猜字节）；11 个上限写成常量并注明
它出自哪个方法的常量池、配哪句话术，10 条窄化（游标沿用上一轮自写的替身、`_Stop` 那套回退重试
改成一次读完再判、`MESSAGE` 的 32 字节截断与区域两字节编码只有话术没有可对照的行为）都写清了理由。
`asbnkernel` 只转六个子模块、不含这一个，所以 43 / 22 **一个数都不动**；`app/startup.py` 的后台
预载多读一个 `asbndata`，六样变七样。覆盖表随之 **132 / 181**，「没找到引用」从 49 条降到 48 条。
上一轮（第 111 轮）补的是**原文 `/APPL` 段「应用参数和码垛配置」那一层**——原文
`core/asbn/applications.py`（60,892 字节 / 32 个代码对象，类在第 15 行、30 个方法、方法字节码
合计 26,858，模块体 72 字节、类体 232 字节），复刻落在 `app/asbnapplications.py`：`CYCLE` 那一句、
`DISPENSE`／喷涂工序与作业、`MPAS` 状态槽、`ADPT` 接头、`ZPTM`、应用开关与设备头，以及码垛的
`CONFIG`／`BOTTOM`／`PATTERN`／`ROUTE` 四段顺序。这一层最值钱的还是**话术与规则号**：45 条规则号
（`appl.*` 33 条、`pallet.*` 12 条）与 194 条中文提示逐字照抄，用 `marshal` 读原文常量池逐条
核对，194/194 与 45/45 命中；按原名拿到 5 个，还缺 2 个（`parser_base`、`rule_data` 的上游只写了
最小替身），15 条窄化与 5 条自定判据都写清了理由——码垛尺寸方括号里到底几个字段、什么顺序，
常量池里只留下「数字、逗号、方括号」三样，就没硬凑。`asbnkernel` 只转六个子模块、不含这一个，
所以 43 / 22 **一个数都不动**；`app/startup.py` 的后台预载多读一个 `asbnapplications`（共六样）。
当时覆盖表随之 **131 / 181**。
上一轮（第 110 轮）补的是**原文语句层那一截「程序调用、参数和程序目标」**——原文
`core/asbn/program_calls.py`（27,532 字节 / 13 个代码对象，类在第 21 行、8 个方法 + 3 个生成式，
模块体 96 字节、类体 74 字节），复刻落在 `app/asbnprogramcalls.py`：`CALL`（目标、参数表、
30 项与 255 字节两条上限、负数要带括号、单引号串 34 字节）、`RUN`、`WHEN 条件,CALL …`（逗号、
`AND`/`OR` 复合、`PL[...]`）、`TIMER[引用]=START/STOP/RESET`、`TC_ONLINE`，外加三个程序处理器头
（`ERROR_PROG` / `MAINT_PROG` / `RESUME_PROG`，槽位 1～4 + 程序名）。这一层最值钱的是**话术**：
68 条中文提示逐字照抄，用 `marshal` 直接读原文常量池逐条核对，68/68 命中；按原名拿到 5 个
（`re`、`Diagnostic`、`_integer`、`ARITHMETIC`、`REFERENCES`），还缺 9 个写清缺什么，只有
`ProgramCallsParser` 类体有具体字节数（74），其余不硬填。`asbnkernel` 只转六个子模块、不含这一个，
所以 43 / 22 **一个数都不动**；`app/startup.py` 的后台预载多读一个 `asbnprogramcalls`（共五样）。
覆盖表随之 **130 / 181**，「已读未复刻」从 2 条变 1 条（只剩自动生成的图标资源）。
上一轮（第 109 轮）补的是**原文「一行字怎么切成 token」那一步**——原文
`core/asbn/lexer.py`，复刻落在 `app/asbnlexer.py`：`.pyc` 33,510 字节、27 个代码对象、
模块体 302 字节、14 个模块级名字（两个编译好的正则 + 12 个函数）。两个正则的源串是一字
不差抄下来的：主扫描那支 **15 个顶格分支**，外层 `re.I` 但第 12 支套了 `(?-i:…)`，把那 11
个词头（`RT_LDR` 到 `T`）单独改成大小写敏感；第 13 支那 21 个词头要求紧跟数字；行首那支
两个捕获组，`123:` 是行号、单独一个 `:` 是续行，还容许一个 BOM。按原名拿到 **5 个**
（两个正则 + `_token` / `_physical_lines` / `logical_statements`），剩下 **9 个**记清字节
（合计 10,532）与理由——`_lex_line` 一个就 6,372 字节，还有 7 个名字里带 `_pending`（原文
作者自己没定稿），不拿近似函数顶。这一下 `app/asbnkernel.py` 的转发从 38 个变成 **43 个**、
`PENDING` 从 27 条变 **22 条**；`app/startup.py` 的后台预载也多读一个 `asbnlexer`（共四样）。
上一轮（第 108 轮）补的是**原文那个「一个模块拿全」的兼容入口**——原文
`core/asbn_kernel.py`，复刻落在 `app/asbnkernel.py`。它自己什么都不算：整个 `.pyc` 只有
1 个代码对象（模块体，316 字节字节码，文件 2,177 字节），全是六条 `from … import …`，
把拆在 `asbn` 包里六个子模块的名字摊平到一层，一共 **65 个**（lexer 14、models 5、
parser 2、parser_base 0、rules 37、validation 7）。复刻这边同名同物的一共 **38 个**
（models 那 5 个 + rules 里除 `ROOT` / `rule_data` / `token_data` / `compound_index`
之外的 33 个），剩下 **27 个**没有拿近似函数顶上去，而是逐条写进 `PENDING` 说清缺什么
（第 109 轮搬完词法层以后是 43 个拿到、22 条 `PENDING`）
——最大的一块是 lexer 那 14 个（复刻还没有词法层这一层，原文那两个正则 `TOKEN_PATTERN` /
`PREFIX_PATTERN` 就在 `asbn/lexer.py` 里 compile 出来）。顺带把 `app/startup.py` 的后台
预载补成 `asbnkernel` + `syntaxrules` + `completion_items`：原文线程预载的第一样回来了。
上一轮（第 107 轮）补的是**语法高亮背后那层「规则数据怎么读、怎么写」**——原文
`ui/syntax_rule_data.py`，复刻落在 `app/syntaxruledata.py`：9 个代码对象、184 字节模块体，
3 张表（显示名到键名的 `DEFAULT_CATEGORY_MAP` 7 对、键名到中文的 `FRIENDLY_RULE_NAMES` 5 对、
排序用的 `PRIORITY_RULE_KEYS` 只有 4 个：int / indirect / pr_idx / label_def，不含 int_comment），
6 个函数 `load_syntax_data` / `category_maps` / `ordered_definition_keys` / `friendly_rule_name` /
`available_rule_items` / `update_rule_fields`；最后一支是 1 个数据参数加 8 个关键字参数
（label / desc / insert / type / option / priority / offset / pair），空值用 `pop` 删掉，
`type` 与 `option` 取 `split(" ")[0]`、option 再 `upper()`。`app/syntaxrules.py` 里原来那几个同名
名字一个没删，全改成转发；`app/syntax_data.py` 读文件那一步也改成问它。
上一轮（第 106 轮）补的是**分类表背后那层「从 json 读资源」的代码**——原文
`core/asbn/rules.py` 顶上那一段，复刻落在 `app/asbnresources.py`：根路径是
`Path(__file__).resolve().parents[2] / "resources" / "asbn"`，两个文件名
`asbn-rules.json` / `asbn-tokens.json`，三个函数 `rule_data` / `token_data` /
`compound_index` 都挂 `@lru_cache(maxsize=1)`，没有一个 `try`。查下来有个要紧事实：
**原文发货的那个 exe（9,033,992 字节）里根本没有这两个 json**（按 utf8 搜 0 处），
exe 旁边也只有 `config/`——所以复刻搬的是「怎么读」，不编假数据冒充原文资源，
缺文件时的 `FileNotFoundError` 也照原样留着。
上一轮（第 105 轮）补的是**「原文认哪些指令」那 33 张分类表**——原文
`core/asbn/rules.py`，复刻落在 `app/asbnrules.py`：33 个名字（26 个集合 + 7 个单个字符串），
词合计 241 个、去重后 220 个，最长的那张 `SUPPORTED_HEADS` 有 41 个词（和上一轮照抄的池子
词面完全一致）。7 张写成字符串的（`GO`、`INDEPENDENT GP` 这种）按原样留着，因为原文的
`head in "GO"` 是**子串**判断，改成集合会悄悄改变行为。`asbnparser` 因此多了 `KNOWN_HEADS`
（237 个词头）与 `classify()` 的 `RULES_SETS` 层，「语法库未收录」那条提示会先问原文的规则表，
所以 `RDI`、`UTOOL_NUM` 这类词头不再被误标。
上一轮（第 104 轮）补的是**「一句话先交给谁去解析」那层分派**——原文
`core/asbn/parser.py` 加 `core/asbn/rules.py`，复刻落在 `app/asbnparser.py`：15 个解析器类别
拼成一个总解析器、34 行分派表、67 个被调方法的名字与顺序、两个指令头总表（41 + 24 = 65 个词头）、
8 个「尚未实现规则」的词头、14 条规则号与 23 句原话。接在「代码问题」面板里的判据是
`//` 前置、`--` 长注释（要结尾分号、不超 245 源字节、不许控制字符）、`- - -` 子程序分隔
（至少三个独立减号、只看前 100 个 token）、`LBL[3:注释]`（不超 16 源字节、不许控制字符）。
`rules.py` 里「名字 ↔ 集合」的逐条对应没恢复（常量池只给顺序），只搬了名字与两个总表的词面。
上一轮（第 103 轮）补的是**「方括号里那个编号和那些具名参数写对了没有」那一段**——原文
`core/asbn/parameters.py`，复刻落在 `app/asbnparameters.py`：`R[1]` / `AR[GP1:1]` / `R[R[1]]` /
`R[...]` 五种编号写法，`32767` 与「39 位整数」这两条上限，加 `LE[…]`、`LP[…] LS[…]`、`LS[…]`、
`GAS[…]` / `GAS1[…]` / `GAS2[…]`、`PRE_LS[CH=…]`，以及 `WIRE_CONTROL`、`POWER_CONTROL`、
`MINUTE_OUTPUT_RQ` 三种独立写法。8 条规则号、39 句原话，接在同一个面板里。
上一轮（第 102 轮）补的是**「一个位置定义里每个字段写对了没有」那一段**——原文
`core/asbn/positions.py`，复刻落在 `app/asbnpositions.py`：`P[1]{ GP1: UF/UT, CONFIG, 六个坐标
（或逆坐标 RX…RR）/ J1…J9 + E1…E3 }` 的四层写法，坐标值必须带单位、关节必须从 J1 连续、
`CONFIG` 那串的字母与转数、定义名与花括号、组号必在 1–8 且要在 `DEFAULT_GROUP` 里开着、
`GP*` 与未初始化占位符这类要看设备的情况只发提示。15 条规则号、58 句原话，接在同一个面板里。
再往前（第 101 轮）补的是**「整篇文件的骨架对不对」那一段**——原文
`core/asbn/validation.py`，复刻落在 `app/asbnvalidation.py`：`/PROG` 程序头（程序名、程序类型、
FILE 替换名、文件名是否一致）、六个段的清单与必需 `/ATTR`、`/POS` 里每个位置的括号是否配平、
`/MN` 里被注释掉的文字不参与判断、以及「写了运动指令但组掩码一个组都没开」那一条。
它接在「代码问题」面板里，等级用原文的分级（错误 / 警告 / 提示），消息是原文那 16 句原话。
再往前（第 99 轮）补的是**「远程打开一份程序，怎么记账」那一段**——
原文 `ui/main_window_parts/remote_open.py`，复刻落在 `app/remoteopen.py`：每点开机器人上的一份程序，
先领一张条子（编号、文件名、哪台设备、哪个线程、几点开始），下载回来凭条子结账、记耗时；
条子表按「哪个线程」记（`id(worker)`），上一张还没结账就记一条覆盖警告；另有 12 秒的单次看门狗，
到点只写日志、不替你收拾。原文看门狗挂成 `lambda rid=None`、而定时器不发参数，所以那句
「已超时」实际上写不出来——复刻照抄这个行为，并在 `MECHANICS.md` §73 里写明。
复刻的单文件下载还是同步的，所以条子上的线程写「工作线程=无」。
`ui/` 那一摞「读过数值还没变成代码」的模块仍是 0，覆盖表是 **133 / 181**。
下一步从剩下 48 个还没到「已复刻」的里一个个核对，看哪些其实是整块写进了别的文件。

截图（不需要人看着，自动开窗、抓图、退出）：

```
python main.py --screenshot shots/now.png
```

## 文件

| 文件 | 作用 |
| --- | --- |
| `main.py` | 入口，含 `--screenshot` 抓图模式 |
| `mainwindow.py` | 主窗口：标题栏、工具栏菜单、状态栏、分割布局、各种对话框 |
| `editor.py` | 编辑器：行号槽、语法高亮、补全弹窗、查找替换、代码块匹配、缩放 |
| `editornavigation.py` | 编辑器「前进 / 后退」那一层：拍位置、记一笔、找页、把光标与滚动条摆回去（照原程序同名混入类） |
| `editortabsmixin.py` | 编辑器「标签页」那一层：有哪些页、谁排第几、拖动换位、关闭时问什么、同名文件加目录前缀、改过的缀 ` *`（照原程序同名混入类） |
| `editormanager.py` | 编辑器「标签栏换皮」那一层：28 个色值、八种组合、托盘那两句样式表、延时刷新（单次定时器）、面板激活（照原程序 `editor/editor_manager.py`） |
| `panels.py` | 资源管理器、代码问题、监控面板、AI 助手面板 |
| `agentprocesswidget.py` | AI 回答时那段时间线：思考分段 + 工具卡片，展开/收起、长思考压成一句、存盘 Markdown 与读回互为逆运算（照原程序同名模块） |
| `agentsessions.py` | AI 助手面板的「多会话」那一层：会话目录后台读、切换、新建、删除、清空、两个按钮的可用性、忙碌时五个入口一起关（照原程序 `agent_panel_parts/sessions.py`） |
| `agentremote.py` | AI 助手的**远程操作**：在机器人上新建空程序（查重名、抠一段 `/APPL` 软体信息、上传、回读比对、写本地缓存）、远程另存（先备份、只换 `/PROG` 那个名字、再上传回读）（照原程序 `controllers/agent_remote_operations.py`） |
| `welcome.py` | 没有打开文件时的欢迎页 |
| `theme.py` | 深/浅色配色、语法配色、所有控件样式表 |
| `syntax_data.py` | FANUC 指令表、补全目录、语法正则 |
| `lsfile.py` | LS 文件读写规则（行号 `   1:  … ;` 与显示互转）、新程序正文、示例程序 |
| `formatter.py` | 一键格式化（自动缩进）：只在 `/MN` … `/POS` 之间动，块首进一层、块尾退回来、`IF` 带 `THEN` 才算块首、`SELECT` 分支逗号对齐；规则从 `config/fanuc_syntax.json` 现读、改了自动重载（照原程序 `core/formatter.py`，6,611 字节 / 7 个代码对象） |
| `snippet_parser.py` | 补全条目里 `${1:默认值}` / `$0` 这类占位符的解析：把 `${n:…}` 换成默认值、`$n` 换成空、记下每块的起点与字数，`$0` 排最后；`CodeEditor` 据此在插入之后逐块跳（照原程序 `ui/editor_parts/snippet_parser.py`，2,852 字节 / 5 个代码对象） |
| `newfile.py` | 「新建 LS 程序」对话框（名字/注释/组掩码，规则照原程序） |
| `tablifecycle.py` | 标签关闭时的无界面逻辑：从尾到头的标签索引（免得越关越乱）、上传失败警告里补上缓存与最近一次历史备份路径、关掉最后一个远程视图要清的 LS/TP 缓存（照原程序 `ui/components/editor/tab_lifecycle.py`，3,578 字节 / 7 个代码对象） |
| `alarmcomments.py` | 编辑器里两个「打字时悄悄发生」的事：敲完 `R[1]` 行尾补上寄存器备注、删掉数字就把注释收回去（照原程序 `ui/editor_parts/mixins/auto_comment_mixin.py`，8,022 字节 / 6 个代码对象）；远程程序里 `UALM[n]` 那几行行尾画一块灰底写报警名（照原程序 `user_alarm_mixin.py`，9,625 字节 / 9 个代码对象） |
| `icons.py` | 原程序自己那套图标名（11 个，`diff_compare` … `stop`）与拼资源路径的规则：深色用 `dark_` 前缀、图标色是 `white`；复刻里缺图，就按名字画同样形状的图标（照原程序 `resources/icon/icons.py`，1,273 字节 / 3 个代码对象） |
| `editorpackage.py` | 原程序 `ui/components/editor/__init__.py` 那个「包门面」：`EditorManager` / `EditorPage` / `EditorWorkspace` 三个名字在复刻里都指到 `EditorArea`（照原程序，406 字节 / 1 个代码对象） |
| `saveformat.py` | 「机器人上的程序按保存，要哪种格式」那个小框：标题、正文、那句小字、四个按钮（保存 LS / 保存 TP / 保存全部 / 取消）、最小宽 560，自带的一对默认按钮藏起来（照原程序 `ui/save_format_dialog.py`，4,214 字节 / 6 个代码对象） |
| `saveroute.py` | 保存那条线的全部话术与三件落盘的事：路径怎么拼、utf-8 且不转换换行、TP 原样二进制、重名先问覆盖（照原程序 `core/controllers/save_operations.py`，16,911 字节 / 15 个代码对象） |
| `callpanel.py` | 「调用位置」结果区那块面板：标题 + 三行说明 + 程序名/注释/快照三行 + 一棵树（一个程序一行，展开是行号与那一行代码）+ 进度条与状态，三个信号（关闭 / 刷新 / 点了某一条），扫完才点亮刷新（照原程序 `ui/components/program_call_panel.py`） |
| `callsearch.py` | 「调用位置」的流程：右键进来以后先过三道门（设备对不对 → 本地项目还在不在 → 有没有程序正在改或正在同步），换好来源那一行的说法，再决定是查快照还是查本地文件；双击前还要拿现在的正文核一遍（照原程序 `ui/main_window_parts/mainwindow_program_calls.py`） |
| `programcalls.py` | 真正认 `CALL` / `RUN` 的那一层：三种目标写法（单引号、双引号、裸名字）的正则、跳过 `//` 注释、摘掉方括号下标、每一处记成「行号 ＋ 那一行代码」；另加一个 `normalize_result` 适配层（照原程序 `core/program_calls.py` 与 `core/workers/program_call_search_worker.py`） |
| `quickopen.py` | Ctrl+P 那个浮层：条目数据（`ProgramEntry`）、空格分词的筛选与排序（`filter_programs`）、自绘的行（`ProgramDelegate`）、盒子本身（`QuickOpenDialog`：680 宽、搜索框 + 范围标签 + 结果表 + 回车打开），再加上从「最近打开」和资源树里收集条目、认系统程序、记最近打开这几个普通函数（照原程序 `ui/components/quick_open.py`，23,834 字节 / 29 个代码对象） |
| `loadingdialog.py` | 加载弹窗与管它的那层：面板 500×180、最小宽 420、进度条高 4、超时提示、180 ms 延迟强制隐藏（照原程序 `ui/components/loading_dialog.py`，12,356 字节 / 22 个代码对象） |
| `validator.py` | 语法检查，产生“代码问题”里的提示；`validation_dict()` 把一批问题折成原文 `ValidationResult.to_dict()` 那一份 |
| `asbnmodels.py` | 诊断的四个盒子与一个数字小工具（`Token` / `Diagnostic` / `ValidationResult` / `Statement` / `_integer`），外加复刻这边的两张换算：中文等级⇄英文等级、`Problem`→`Diagnostic`（照原程序 `core/asbn/models.py`，3,266 字节 / 10 个代码对象） |
| `asbnkernel.py` | 原文那个「一个模块拿全」的兼容入口：六条 `from … import …` 转发出的 65 个名字，复刻里同名同物的 43 个原样引进来，剩下 22 个逐条写明缺什么（照原程序 `core/asbn_kernel.py`，2,177 字节 / 1 个代码对象） |
| `asbnlexer.py` | 原文「一行字怎么切成 token」那一步：主扫描正则（15 个顶格分支、外层不分大小写、其中 11 个词头那一支单独改成大小写敏感）+ 行首正则（行号 `123:` 还是续行 `:`，容许 BOM）+ `_token` / `_physical_lines` / `logical_statements` 三个函数；剩 9 个函数（10,532 字节字节码）逐条写明缺什么（照原程序 `core/asbn/lexer.py`，33,510 字节 / 27 个代码对象） |
| `attributes.py` | `/ATTR` 属性段那十五个字段的读取规矩（顺序、上限、日期、组掩码、控制码、本机寄存器）与原文那几句提示（照原程序 `core/asbn/attributes.py`） |
| `asbnprogramcalls.py` | 原文语句层那一截「程序调用、参数和程序目标」：`CALL`（目标 / 参数表 / 30 项与 255 字节两条上限）、`RUN`、`WHEN 条件,CALL …`、`TIMER[…]`、`TC_ONLINE` 与三个程序处理器头；68 条中文提示逐字照抄，21 条规则号是复刻起的名（照原程序 `core/asbn/program_calls.py`，27,532 字节 / 13 个代码对象） |
| `portscanner.py` | 「帮助 → 获取仿真环境端口」：枚举本机监听端口，Web / FTP 双向探测，按文件内容哈希配对成一台设备 |
| `guide.py` | 「工具 → TP转LS」的说明框（原程序这一项本来也只是说明框） |
| `config.py` | 统一设置仓库：主题、界面缩放、字号、FTP 超时、自动同步、日志、更新地址，存 `%LOCALAPPDATA%\CodeStudio\config.json` |
| `updater.py` | 检查更新：读更新清单、后台下载、算 SHA-256、验 zip 结构，再交给独立更新器（默认不联网，地址自己填） |
| `feedback.py` | 「问题反馈」弹窗：文案和尺寸照原程序，内容存本地 JSON，不上传 |
| `applog.py` | 运行日志与「导出调试日志」（`logs/app-年月日.log`，导出成 zip） |
| `CHANGELOG.md` | **每一轮改了什么**，用大白话写在最前面，最新的在最上面 |
| `MECHANICS.md` / `mechanics.json` | 从原程序里读出来的机制说明与数值（每条都带原程序的模块:行号） |
| `COVERAGE.md` | 原文 `app/` 下 181 个模块的**覆盖表**：逐个标已复刻 / 已读未复刻 / 未找到引用，附体量、抠了几条数值、复刻里哪个文件引用它 |
| `REMAINING.md` | **剩余清单**：按六组列出还没复刻的模块、这一组是什么、还差什么、建议先做哪个 |

## 这些规则是怎么拿到的

原程序是 PyInstaller 打的包，业务代码是 `PYZ.pyz` 里 918 个 Python 模块
（CPython 3.12 字节码，其中 181 个在 `app/` 下）。我用配套脚本把字节码解成
指令、常量和名字，逐个函数读出来，**没有运行原程序**。所以 `MECHANICS.md` 里
每个数值后面都能指到原程序的具体函数和源代码行号（例如 LS 保存格式在
`app/core/ls_parser.py` 的 `LSParser.format`，注释长度上限 32/64 在
`app/core/syntax_validator.py` 的 `validate`）。

## 与原程序不同的地方

* 顶部工具栏一行 50 px，和原程序一致；分割条的初始像素是估计值（原程序运行时算出来，
  配置文件里没有存）。
* 机器人连接、FTP 上传下载、端口扫描都会真的发请求，但只在**本地网络**里试过，
  没有对真机（示教器）跑过；AI 助手是本地规则回答，不联网。
* 设备列表里的密码和原程序一样是明文存的。
* 端口扫描的结果信号改名叫 `scan_finished`：原程序叫 `finished`，那会盖掉 Qt 自己的
  同名信号。扫描说明块里的产品名写成“仿真软件”，不抄品牌。
* 「工具 → TP转LS」原程序会弹一个「前往」按钮打开作者自己的网站，这里只留「关闭」，
  不放链接和联系方式；「关于」同理，不写作者名、邮箱和站点。
* 自动更新是真的（读你填的地址或程序目录的 `updates/latest.json`），但**默认不连任何服务器**，
  也不会去连原程序作者自己的更新接口；打包的独立更新器命令行参数是按原程序的结构推断的，
  没验过。意见反馈不上传，存到程序目录的 `feedback/`；界面缩放改完要重启才生效（Qt 的限制）。
* 程序**启动后不会自己去联网、也不会自己弹窗**：设置里的「启动时检查更新」默认关着，
  要检查就点状态栏的 ⟳。

## 说明

* `app/_study/` 是分析原程序时解出来的临时文件（原程序的字节码和反汇编清单），
  可以整个删掉，程序运行完全不需要它；分发前建议删掉。
* `app/_tmpfolder/`、`app/__pycache__/` 也是临时目录，同样可以删。
* `shots/` 里是自动截图。
