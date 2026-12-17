"""The problems the editor reports under 代码问题.

The rules and the wording come from the original's checker
(app/core/syntax_validator.py); each message below was read from that module.
"""

import re

import asbncontrols
import asbnequipment
import asbnexpressions
import asbnio
import asbnmodels
import asbnmotion
import asbnmotionoptions
import asbnparameters
import asbnparser
import asbnpositions
import asbnvalidation
import asbnvision
import attributes
import macros
from syntax_data import BLOCK_PAIRS, CLOSERS, HEADS, REGISTER_NAMES

COMMENT_LIMIT_REMARK = 32     # SyntaxValidator._validate_existing: '!' lines
COMMENT_LIMIT_CODE = 64       # any other statement
#: 三个中文等级词不再在这里写：第 119 轮起从 ``asbnmodels.PANEL_LEVELS`` 取，
#: 跟「代码问题」面板、跟 ``attributes.ERROR`` 是同一批字符串。
ERROR, WARN, INFO = asbnmodels.PANEL_ERROR, asbnmodels.PANEL_WARNING, asbnmodels.PANEL_INFO

LINE_NO = re.compile(r"^\s*\d+:\s*(.*)$")
LABEL_DEF = re.compile(r"^LBL\s*\[(\d+)(?::.*)?\]")
SELECT_ELSE = re.compile(r"^ELSE\s*(?:,|\.\.\.)", re.I)   # SELECT's ELSE, / ELSE...
THEN_RE = re.compile(r"\bTHEN\b", re.I)
CONTINUATION = re.compile(r"^\s*[:：]")


def _logical_line_has_then(body, index):
    """The line plus its ':' continuation lines, as SyntaxValidator does it."""
    text = body[index][1]
    cursor = index + 1
    while cursor < len(body) and CONTINUATION.match(body[cursor][1]):
        text += " " + body[cursor][1]
        cursor += 1
    return bool(THEN_RE.search(text))
LABEL_USE = re.compile(r"LBL\[(\d+)\]")
ASSIGN = re.compile(r"^([A-Za-z_$][\w.$]*)(\s*\[[^\]]*\])?\s*=")
COMMENT_PART = re.compile(r"(!.*|--.*|//.*)")
SELECT_BRANCH = re.compile(r"^=\s*([^,]+),")


# 原文 app/core/syntax_validator.py:8-10 的 SyntaxError 用整数分等级：
# LEVEL_ERROR = 2，LEVEL_WARNING = 1，LEVEL_INFO = 0。复刻一路用「错误 / 警告 / 提示」
# 三个词（面板与校验文案都按词走），所以这里留一份同名常量和一个逐词翻译的小函数，
# 需要按原文那样比大小的代码就用它，两边数值一致。第 119 轮起下面两张表都由
# asbnmodels.PANEL_LEVELS 推出来，不再抄一遍中文词或英文词。
LEVEL_ERROR = 2
LEVEL_WARNING = 1
LEVEL_INFO = 0
LEVEL_CODES = {ERROR: LEVEL_ERROR, WARN: LEVEL_WARNING, INFO: LEVEL_INFO}
LEVEL_NAMES = dict(zip((LEVEL_ERROR, LEVEL_WARNING, LEVEL_INFO), asbnmodels.LEVELS))


def level_code(level):
    """等级的词换成原文那个整数；本来就是整数就照给。"""
    if isinstance(level, int):
        return level
    return LEVEL_CODES.get(level, LEVEL_INFO)


class Problem:
    __slots__ = ("level", "line", "col", "message", "length", "rule_id")

    def __init__(self, level, line, col, message, length=1, rule_id=None):
        self.level = level
        self.line = line        # 1-based line in the displayed text
        self.col = col
        self.message = message
        self.length = max(1, int(length or 1))
        # ATTR 那一段的问题带规则号（attr.*），/MN 这边的照旧留空
        self.rule_id = rule_id

    # 原文语法错误对象（app/core/syntax_validator.py:12 的 SyntaxError）的字段名是
    # line_num / start_col / length；混入类照这三个名字取数，所以这边也照样给一份。
    @property
    def line_num(self):
        return self.line

    @property
    def start_col(self):
        return max(0, self.col - 1)

    def __repr__(self):
        return "Problem(%s, %s, %r)" % (self.level, self.line, self.message)


def char_width(text):
    width = 0
    for char in text:
        width += 2 if ord(char) > 0x2E7F else 1
    return width


_REMARK_SPACE = " \t\r\n\v\f"


def _remark_width(comment):
    """注释正文的计宽。记号 ``!`` / ``--`` 和结尾分号都不算进 32 / 64。"""
    text = comment.lstrip(_REMARK_SPACE)
    if text.startswith("!"):
        body = text[1:]
        limit = COMMENT_LIMIT_REMARK
    elif text.startswith("--"):
        body = text[2:]
        limit = COMMENT_LIMIT_CODE
    else:
        return 0, COMMENT_LIMIT_CODE
    body = body.strip(_REMARK_SPACE)
    if body.endswith(";"):
        body = body[:-1].rstrip(_REMARK_SPACE)
    width = 0
    for char in body:
        width += 1 if char.isascii() else 2
    return width, limit


def _strip_comment(line):
    match = COMMENT_PART.search(line)
    if not match:
        return line, ""
    return line[:match.start()], line[match.start():]


def _head_of(text):
    # 第 203 轮：`(` 也算分隔符——`TC_ONLINE(...)` 这类带括号的 label，首词应该取到
    # `TC_ONLINE`，否则拿整串去查 HEADS 查不到，被报成「语法库未收录的指令」。
    token = re.split(r"[\s\[=,;(]", text.strip(), 1)
    return token[0].strip().upper() if token else ""


def _is_known(head):
    if not head:
        return True
    if head in HEADS:
        return True
    if head.startswith("$"):
        return True
    if _head_of(head) in HEADS:
        return True
    # 原文 CompletionManager.set_macros 里 KEYWORDS.add(宏名)：宏名也算已知行首，
    # 所以拿宏名当指令写不会被标「语法库未收录」（app/core/completion.py:155）。
    if macros.MACRO_KEYWORDS:
        if head.upper() in macros.MACRO_KEYWORDS \
                or _head_of(head).upper() in macros.MACRO_KEYWORDS:
            return True
    if ASSIGN.match(head):
        # register / IO / system variable assignment
        base = ASSIGN.match(head).group(1).upper()
        return base in REGISTER_NAMES or base.startswith("$")
    if head in ("=", ":", ",", ")", "}"):
        return True
    # 原文 rules.py 那 33 个分类表认得的词头（第 105 轮搬的 asbnrules，接在 asbnparser
    # 的 KNOWN_HEADS 上）：语法库没写、但原文自己的规则表认得，就不算「未收录」。
    if asbnparser.supported(head):
        return True
    return False


class SyntaxValidator:
    """原文 app/core/syntax_validator.py 的 SyntaxValidator。

    原文的类在构造时收一份语法库关键字（`SyntaxValidator(CompletionManager.get_valid_keywords())`），
    之后每次 `validate(...)` 给回一批 SyntaxError。复刻的判定规则全在本模块的 validate()
    里，类只是照原文的形状把关键字拿在手上；options 是 runSyntaxValidation 收上来的设备选项
    （file_type / current_device），复刻的规则用不上，收下只为签名对齐。
    """

    def __init__(self, keywords=None):
        self.keywords = set(keywords or ())

    def validate(self, text, **options):
        return validate(text)

    # 原文 app/core/syntax_validator.py:126 的 validation_summary：把一批诊断折成
    # 一个字典交给界面。六个键是原文的（status / coverage / runtime_verified /
    # counts / uncovered_count / unknown_by_rule），其中 counts 的三个小键也是原文
    # 常量池里的 'error' / 'warning' / 'unknown'，status 的两个值是 'has_errors' /
    # 'partial'。coverage 与 unknown_by_rule 怎么算没读出来（原文那段在行 130-134，
    # 只有指令数没有操作数），这边按「已认得的指令占多少」估一个，注释里写明是估的。
    def validation_summary(self, diagnostics):
        counts = {"error": 0, "warning": 0, "unknown": 0}
        uncovered = 0
        by_rule = {}
        for item in diagnostics:
            key = LEVEL_NAMES.get(level_code(getattr(item, "level", "")), "unknown")
            counts[key] += 1
            if key == "unknown":
                uncovered += 1
            rule = getattr(item, "rule_id", None)
            if rule:
                by_rule[rule] = by_rule.get(rule, 0) + 1
        total = len(diagnostics) or 1
        status = "has_errors" if counts["error"] else ("partial" if uncovered else "ok")
        return {
            "status": status,
            "coverage": round(1.0 - float(uncovered) / total, 4),
            "runtime_verified": False,
            "counts": counts,
            "uncovered_count": uncovered,
            "unknown_by_rule": by_rule,
        }


# 原文 app/core/asbn/models.py 的 ValidationResult.to_dict 那一份：六键、顺序照原文
# （coverage / runtime_verified / coordinates / statement_count / counts / diagnostics）。
# 复刻的校验器交出的是 Problem（中文等级），这里经 asbnmodels 换成原文的
# Diagnostic（英文等级）再折成那个字典；编辑器把结果挂到 syntaxDiagnosticsChanged
# 的载荷里，「代码问题」面板拿它给计数。
def validation_dict(problems, statement_count=0):
    """A ValidationResult.to_dict() shape for a batch of Problems."""
    return asbnmodels.result_from_problems(problems, statement_count).to_dict()


def validate(text):
    """Return the problems for a program's display text."""
    problems = []
    lines = text.split("\n")
    section = None
    body = []                       # (line index, code, comment)
    for index, raw in enumerate(lines):
        stripped = raw.strip()
        if stripped.startswith("/"):
            tail = stripped[1:].split()[0].upper() if len(stripped) > 1 else ""
            section = tail
            continue
        if section != "MN":
            continue
        match = LINE_NO.match(raw)
        shown = match.group(1) if match else raw
        code, comment = _strip_comment(shown)
        body.append((index, code, comment))

    stack = []                      # (opener, line number)
    label_defs = set()
    label_uses = []
    select_seen = False
    select_else = False
    select_else_count = 0

    for pos, (index, code, comment) in enumerate(body):
        lineno = index + 1
        text_code = code.strip()
        col = len(code) - len(code.lstrip()) + 1

        if comment and not text_code:
            # 原文只在语句第一个词就是注释记号时才量长度：``!`` 本身、
            # 首尾空白和结尾分号都不算。32 个减号的分隔行刚好等于上限，不画波浪线。
            width, limit = _remark_width(comment)
            if width > limit:
                problems.append(Problem(
                    WARN, lineno, col,
                    " 注释长度为 %d，超过上限 %d（中文计 2，英文、数字计 1）。"
                    "仍可上传，但超出部分会被截断。" % (width, limit),
                    rule_id="editor.comment_length"))
        if not text_code:
            continue

        head = _head_of(text_code)

        # jump targets are collected on every line, including one-line IF forms
        for match in LABEL_USE.finditer(text_code):
            if head == "LBL" and match.start() == 0:
                continue                      # this is the definition, not a jump
            label_uses.append((match.group(1), lineno, col))
        if head == "LBL":
            definition = LABEL_DEF.match(text_code)
            if definition:
                label_defs.add(definition.group(1))
            continue

        if head in CLOSERS:
            opener = CLOSERS[head]
            if not stack:
                problems.append(Problem(
                    ERROR, lineno, col,
                    "多余的 %s，没有匹配的 %s" % (head, opener)))
            elif stack[-1][0] != opener:
                expected = BLOCK_PAIRS[stack[-1][0]]
                problems.append(Problem(
                    ERROR, lineno, col,
                    "结构不匹配：期望 %s (匹配行 %d 的 %s)，但找到了 %s"
                    % (expected, stack[-1][1], stack[-1][0], head)))
                # the original reports and keeps the stack as it was
            else:
                stack.pop()
                if opener == "SELECT":
                    select_seen, select_else = False, False
            continue

        if head == "IF":
            if _logical_line_has_then(body, pos):
                stack.append(("IF", lineno))
            # no THEN anywhere in this logical line (the line plus its ':'
            # continuation lines) and no one-line action: the original does not
            # open a block here, so a following ENDIF is reported as a stray one.
            continue

        if head in BLOCK_PAIRS:
            stack.append((head, lineno))
            if head == "SELECT":
                select_seen, select_else, select_else_count = True, False, 0
            continue

        if head == "THEN":
            problems.append(Problem(
                ERROR, lineno, col, "THEN 不能单独作为语句开头 (必须跟随在 IF 语句后)"))
            continue
        if head == "ELSE":
            if SELECT_ELSE.match(text_code):          # 'ELSE,' / 'ELSE...'
                if not select_seen:
                    problems.append(Problem(
                        ERROR, lineno, col,
                        "SELECT ELSE 分支前必须先有 SELECT 指令"))
                else:
                    select_else = True
                    select_else_count += 1
                    if select_else_count > 1:
                        problems.append(Problem(
                            ERROR, lineno, col,
                            "SELECT 结构中只能有一个 ELSE 分支"))
                continue
            inside_if = any(entry[0] == "IF" for entry in stack)
            if not inside_if:
                problems.append(Problem(
                    ERROR, lineno, col, "ELSE 必须出现在 IF...ENDIF 块内部"))
            if select_seen:
                select_else = True
                select_else_count += 1
                if select_else_count > 1:
                    problems.append(Problem(
                        ERROR, lineno, col, "SELECT 结构中只能有一个 ELSE 分支"))
            continue
        if head == "OTHERWISE":
            if select_seen:
                select_else = True
            continue
        branch = SELECT_BRANCH.match(text_code)
        if branch:
            if not select_seen:
                problems.append(Problem(
                    ERROR, lineno, col,
                    "SELECT 分支语句 (=...) 前必须先有 SELECT 指令"))
            elif select_else:
                problems.append(Problem(
                    ERROR, lineno, col,
                    "SELECT 分支语句 (=...) 不能出现在 ELSE 之后"))
            continue
        if not _is_known(head):
            problems.append(Problem(
                INFO, lineno, col,
                "语法库未收录的指令 '%s'；该提示不代表代码错误。" % head))

    for opener, lineno in stack:
        problems.append(Problem(
            ERROR, lineno, 1,
            "代码块 %s 未闭合 (缺少 %s)" % (opener, BLOCK_PAIRS[opener])))
    for label, lineno, col in label_uses:
        if label not in label_defs:
            problems.append(Problem(
                ERROR, lineno, col, "跳转目标 LBL[%s] 未定义" % label))

    # /ATTR 那一段（属性声明）另有一套规矩，来自原文 app/core/asbn/attributes.py
    # 与 resources/asbn/asbn-rules.json 的 11 条 attr.* 规则；判据和文案都在
    # attributes 模块里，这里只把「错误 / 警告」并进来，行号是整篇里的行号。
    for item in attributes.panel_problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # /MN 指令里的公共编号与具名参数（原文 app/core/asbn/parameters.py，第 103 轮搬的）：
    # 组选取 GP1:/GP[1,2]:、R/AR 的间接下标与占位、LE/LP/LS/GAS 的具名参数组、
    # PRE_LS 的 CH、独立形式指令（WIRE_CONTROL 等）。原文这一层只给「仍需确认」的提示，
    # 真报错的是同一份常量里的十来句；判据、文案、等级都在 asbnparameters 里。
    for item in asbnparameters.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 整篇文件骨架的检查（原文 app/core/asbn/validation.py，第 101 轮搬的）：
    # /PROG 程序头、段清单、必需 /ATTR、/POS 花括号、运动组掩码。原文的规则号
    # 原样带过来（program.* / position.definition_end / editor.motion_group_mask），
    # 面板的列号 1 起、原文 0 起，换算在 asbnvalidation.problems 里做好了。
    for item in asbnvalidation.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # /POS 位置定义里面的逐字段检查（原文 app/core/asbn/positions.py，第 102 轮搬的）：
    # 组的 GP 号与 DEFAULT_GROUP 掩码、UF/UT、CONFIG 那串、X/Y/Z/W/P/R 六项与单位、
    # J1 起的关节值、E 轴。规则号仍是 position.* 原样，撞车（同一行同一列同一句）
    # 由 asbnpositions 自己按 (规则号, 行, 列, 文案) 去重，不会和上面骨架层重复报。
    for item in asbnpositions.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 语句分派那三条硬上限（原文 app/core/asbn/parser.py，第 104 轮搬的）：
    # // 前置标记、-- 长注释要末尾分号且不超 245 源字节、- - - ; 子程序分隔至少三个
    # 减号、LBL[3:注释] 注释不超 16 源字节，以及八个「尚未实现规则」的词头。
    # 判据、文案、等级、规则号都在 asbnparser 里；去重靠它自己的
    # (规则号, 行, 列, 文案) 四元组，不会和上面几层重复报同一句。
    for item in asbnparser.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 视觉/跟踪这一族语句（原文 app/core/asbn/vision_tracking.py，第 174 轮搬的）：
    # VISION / VIS / PCVIS / VOFFSET 与 18 个跟踪类语句头。话术、规则号、等级
    # 都是原文常量池里的字；这几句在面板上就是「视觉/跟踪类指令」那一栏。
    for item in asbnvision.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 运动指令那一族（原文 app/core/asbn/motion.py，第 175 轮搬的）：J/L/C/A/S 的位置、
    # 速度、单位、FINE/CNT/CD/CR 终止方式，PR 索引上限，多组运动前缀。话术、规则号、
    # 等级都是原文常量池里的字；面板上的「运动指令」那一栏就是它。
    for item in asbnmotion.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 条件、循环、等待和控制指令那一族（原文 app/core/asbn/controls.py，第 176 轮搬的）：
    # IF/ELSE/ENDIF、FOR、SELECT、WAIT、SEMAPHORE、TORQ_LIMIT、STICK、OCP、FOLLOW、
    # SOFTFLOAT、CONCURRENT 等，连同简单条件的 AND/OR 连接符与数字状态比较。
    # 话术、规则号、等级都是原文常量池里的字；面板上的「控制指令」那一栏就是它。
    for item in asbncontrols.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 通信、I/O 和专用过程那一族（原文 app/core/asbn/io.py，第 177 轮搬的）：
    # PS/RCV/RSR/PNIO/IBGN/IB/LVC/APC，加上 AUTOZONE、SAMPLE、WAITCONV、
    # SD/SEL 的 CONTACTOR、SE、TOOL。话术、规则号、等级同样是原文常量池里的字。
    for item in asbnio.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 表达式、系统变量和赋值那一族（原文 app/core/asbn/expressions.py，第 178 轮搬的）：
    # $系统变量 = 值、R/AR/PR/SR 赋值、DO/GO 等输出、PULSE 时间、字符串函数、
    # 括号表达式与数学函数参数、只读输入被当赋值目标。
    # 话术、规则号、等级同样是原文常量池里的字。
    for item in asbnexpressions.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 设备类那一族（原文 app/core/asbn/equipment.py，第 179 轮搬的）：GUN、PRESS、
    # WEAVE、FORCE、SENSOR、SPOT 六条语句头 —— 枪的 ZERO/LEVEL、加压的压力与
    # CTRL/SD/P/SEL、摆焊的频率宽度与两次停留时间、力控的 CTRL/ERRORLBL 和各状态、
    # SENSOR 的开关与跳转标签、SPOT 的字段。话术、规则号、等级同样是原文常量池里的字。
    for item in asbnequipment.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    # 运动附加选项那一族（原文 app/core/asbn/motion_options.py，第 180 轮搬的）：
    # SE/SS/SS_EXT 速度倍率、NOM/EPC/ACC/CT、ORNT_BASE 方向、SEARCH、GUN、OPT 字段、
    # ALIM 加速度上限、CS/CTV 转角、IND.EV、PR_CALL、VIA SCRA、SYNCTIME、WV、
    # TIMER/TIMED/DISTANCE 定时定距动作以及运动里的直接输出。话术、规则号、等级
    # 同样是原文常量池里的字。
    for item in asbnmotionoptions.problems(text):
        problems.append(Problem(
            item.level, item.line, item.column, item.message,
            item.length, item.rule_id))

    problems.sort(key=lambda item: (item.line, item.col))
    return problems
