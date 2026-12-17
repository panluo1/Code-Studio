# -*- coding: utf-8 -*-
"""程序调用、参数和程序目标。

（上面这一行是原文模块的文档串，一字不差；原文路径 ``app/core/asbn/program_calls.py``，
转储 ``core/asbn/program_calls.pyc`` **27,532 字节**，**13 个代码对象**，模块体字节码 96 字节，
类 ``ProgramCallsParser`` 的类体 74 字节。）

原文这一层接的是「一条语句已经是某个 head 开头的了，下面这些怎么读」：``CALL`` 的
程序名和参数表、``RUN`` 的目标、``WHEN`` 的比较条件与动作、``TC_ONLINE`` 的状态、
``ERROR_PROG`` 一族的程序槽位，以及 ``TIMER`` 右边那个动作。原文的 8 个方法：

===========================  ======  ======  ==============================
原文方法                      源码行  字节码  这一轮复刻到什么程度
===========================  ======  ======  ==============================
``call``                       132   2,468  整条：目标（程序名 / SR[...]）＋参数表
``call_argument``               45   2,746  按原文那条 if 链的顺序走，见下（NARROWED 记了哪几类没复原）
``call_target_name``           200     828  整条：按 ``[ \\t;(]`` 取第一段、ASCII、38 字节
``run_statement``              243     538  整条：程序名 / SR[...] / 裸数值 / 占位
``when_statement``             260   2,648  整条：左侧来源、比较符、右侧值、AND/OR、动作
``program_handler_statement``  333   1,530  整条：槽位 1～4、等号、目标、目标后的占位
``auxiliary_program_statement`` 223     840  整条：``TC_ONLINE`` 的 ENABLE/DISABLE 或表达式
``timer``                       22     904  整条：等号、START/STOP/RESET、括号表达式、负数
===========================  ======  ======  ==============================

模块体的名字表 14 条（``__doc__``、``re``、``lexer``、``_token``、``models``、``Diagnostic``、
``_integer``、``parser_base``、``_Stop``、``rules``、``ARITHMETIC``、``REFERENCES``、
``rule_data``、``ProgramCallsParser``）—— 也就是说原文还从 ``rules`` 取了一张 ``rule_data``
表；复刻的 ``asbnrules.rule_data`` 仍是空的（上一轮记过），这一层没用到它，只记在这里。

**逐字照抄的东西**：21 个规则号（``call.target``、``call.argument_list`` …）和全部 68 句
中文话术，一个标点没改；``re.split`` 用的那条源串 ``[ \\t;(]``；``34``／``38``／``30``／
``32767``／槽位 ``1～4`` 这些界。话术里的数字直接来自原文（例如「前38个源字节」）。

**四件是我自己的判断**（原文常量池里没直接说，逐条记下来）：

1. 参数表「已确认的 30 项上限」那句里的 ``30`` 直接抄了；紧随其后的「超出一字节范围」
   那句没有具体数，按**一个字节**取 ``255``。这条只发提示，不影响上面那个错误。
2. ``call_argument`` 里 ``P`` 与 ``PR`` 两条分支的先后：原文先收 ``R/AR/SR`` 这一族，
   再进 ``P/PR``。``PR`` 在 ``CALL`` 的参数位上原文直接拒（「不接受普通 P/PR 位置参数」），
   ``P`` 走 ``P[编号]``；``DI/DO/SDI/SDO/F/M`` 一律只发一条「需要 J986 选项」的**警告**
   —— 这几种到底能不能写，取决于控制器选件，复刻不去猜。
3. ``timer`` 在原文的分派表里挂在 ``DIGITAL_OUTPUTS``／``NUMERIC_OUTPUTS`` 两个集合上，
   而它的第一条话术是「TIMER 引用后缺少等号 =」—— 说明引用已经被上一层吃掉了。复刻没有
   ``parser_base`` 那套 ``token_ids``／``index`` 记账，所以这里把 ``timer`` 挂成
   「head 是 ``TIMER`` 的那条语句，引用之后」来调，见 ``NARROWED``。
4. ``when_statement`` 里 ``PL`` 的三项来源：原文只给了「缺少右方括号 ]」一句，还说
   ``rule_data`` 里那张表控制三项；复刻数到不是 3 项时**不出声**（宁可少说），只报括号。

与其它轮的模块一样：这里不接面板校验的流水线（``asbnvalidation`` 不认识这一层），
由 ``problems()`` 单独给出 ``PanelProblem`` 列，套件直接测这个函数。
"""
from __future__ import print_function

import re

import asbnrules
import asbnparserbase
from asbnrules import ARITHMETIC, REFERENCES            # noqa: F401  原文也拿这两个
from asbnmodels import Diagnostic, PANEL_LEVELS, _integer, panel_level  # noqa: F401  原文也拿这两个
from asbnvalidation import PanelProblem

#: 这一层的公开名字（``__all__`` 见文件末尾，按 ``PROVIDED`` 收口，和第 109 轮同形）。
PUBLIC_NAMES = [
    "ORIGINAL_MODULE", "ORIGINAL_BYTES", "ORIGINAL_CODE_OBJECTS", "ORIGINAL_DOCSTRING",
    "ORIGINAL_NAME_COUNT", "ORIGINAL_IMPORTS", "METHOD_SIZES", "CLASS_LINE",
    "MODULE_BODY_BYTES", "CLASS_BODY_BYTES",
    "RULE_TIMER", "RULE_TIMER_ACTION", "RULE_CALL_TARGET", "RULE_CALL_ARGUMENTS",
    "RULE_NAMED_PREFIX", "RULE_STRING_BYTES", "RULE_REFERENCES", "RULE_OPTION_GATE",
    "RULE_SCALARS", "RULE_SPECIAL_TARGET", "RULE_TARGET_NAME", "RULE_MATCH_BOUNDS",
    "RULE_TC_ONLINE", "RULE_RUN", "RULE_WHEN", "RULE_CONDITION", "RULE_PL_SOURCES",
    "RULE_CONDITION_RHS", "RULE_HANDLER_ASSIGNMENT", "RULE_HANDLER_SLOT",
    "RULE_HANDLER_TARGET", "RULE_IDS",
    "M_TIMER_EQUAL", "M_TIMER_NEGATIVE", "M_TIMER_PLACEHOLDER", "M_TIMER_ACTION",
    "M_ARGUMENT_EMPTY", "M_NAMED_QUOTES", "M_NAMED_EQUAL", "M_NAMED_EMPTY",
    "M_STRING_QUOTES", "M_STRING_ENCODING", "M_STRING_LIMIT", "M_POSITION_REJECTED",
    "M_OPTION_GATE", "M_POSITION_BRACKET", "M_POSITION_NUMBER", "M_POSITION_RANGE",
    "M_POSITION_BRACKET_END", "M_ANNOTATION_TRAILING", "M_ON_TRAILING", "M_ON_GATE",
    "M_OFF_REJECTED", "M_PLACEHOLDER_TRAILING", "M_PLACEHOLDER_MEANING",
    "M_CONSTANT_RPAREN", "M_CONSTANT_SINGLE", "M_CONSTANT_ENCODING", "M_CONSTANT_KIND",
    "M_FALLBACK", "M_CALL_TARGET", "M_CALL_NUMBER", "M_CALL_SR", "M_CALL_SR_FORM",
    "M_CALL_RPAREN", "M_CALL_ARGUMENT_LIMIT", "M_CALL_ARGUMENT_COUNT", "M_CALL_OPERATOR",
    "M_CALL_J986", "M_NAME_ENCODING", "M_NAME_CHARACTERS", "M_NAME_TRUNCATED",
    "M_TC_ONLINE_MISSING", "M_TC_ONLINE_EXPRESSION", "M_RUN_TARGET", "M_RUN_NUMBER",
    "M_RUN_UNKNOWN", "M_WHEN_SOURCE", "M_WHEN_SIMPLE", "M_WHEN_OPERATOR", "M_WHEN_PL_END",
    "M_WHEN_CONSTANT_RPAREN", "M_WHEN_VALUE", "M_WHEN_RHS", "M_WHEN_ACTION_SEMI",
    "M_WHEN_ACTION_UNKNOWN", "M_WHEN_ACTION",
    "M_SLOT_BRACKET", "M_SLOT_PLACEHOLDER", "M_SLOT_RANGE", "M_SLOT_FORM",
    "M_SLOT_ANNOTATION", "M_HANDLER_EQUAL", "M_HANDLER_TARGET", "M_HANDLER_NUMBER",
    "M_HANDLER_SR", "M_HANDLER_FORM", "M_HANDLER_PLACEHOLDER", "M_HANDLER_EXTRA",
    "M_HANDLER_WARN",
    "ARGUMENT_LIMIT", "ARGUMENT_COUNT_BYTES", "STRING_ARGUMENT_BYTES", "TARGET_NAME_BYTES",
    "POSITION_LIMIT", "HANDLER_SLOTS", "TIMER_ACTIONS", "TC_ONLINE_STATES",
    "REFERENCE_HEADS", "GATED_REFERENCE_HEADS", "ANNOTATION_LIMITS",
    "TARGET_SPLIT_RE", "DISPATCH", "NARROWED", "Token", "tokenize", "statements",
    "call_argument", "call", "call_target_name", "run_statement", "when_statement",
    "program_handler_statement", "auxiliary_program_statement", "timer",
    "statement_problems", "problems",
]

# ---------------------------------------------------------------- 原文的名片
ORIGINAL_MODULE = "app/core/asbn/program_calls.py"
ORIGINAL_BYTES = 27532
ORIGINAL_CODE_OBJECTS = 13
ORIGINAL_DOCSTRING = "程序调用、参数和程序目标。"
ORIGINAL_NAME_COUNT = 14
ORIGINAL_IMPORTS = (("re", ()),
                    ("asbn.lexer", ("_token",)),
                    ("asbn.models", ("Diagnostic", "_integer")),
                    ("asbn.parser_base", ("_Stop",)),
                    ("asbn.rules", ("ARITHMETIC", "REFERENCES", "rule_data")))
MODULE_BODY_BYTES = 96
CLASS_BODY_BYTES = 74
CLASS_LINE = 21

#: 方法名 → (源码行, 字节码字节数)。8 个方法 + 3 个生成式（``<genexpr>``）一起正好 13 个
#: 代码对象里的 11 个，剩下两个是模块体和类体。
METHOD_SIZES = {
    "timer": (22, 904),
    "call_argument": (45, 2746),
    "<genexpr>:53": (53, 44),
    "call": (132, 2468),
    "<genexpr>:187": (187, 92),
    "call_target_name": (200, 828),
    "<genexpr>:213": (213, 84),
    "auxiliary_program_statement": (223, 840),
    "run_statement": (243, 538),
    "when_statement": (260, 2648),
    "program_handler_statement": (333, 1530),
}

# ---------------------------------------------------------------- 原文的规则号
RULE_TIMER = "timer.assignment"
RULE_TIMER_ACTION = "timer.action_rhs"
RULE_CALL_TARGET = "call.target"
RULE_CALL_ARGUMENTS = "call.argument_list"
RULE_NAMED_PREFIX = "call.named_argument_prefix"
RULE_STRING_BYTES = "call.string_argument_bytes"
RULE_REFERENCES = "call.reference_arguments"
RULE_OPTION_GATE = "call.option_argument_gate"
RULE_SCALARS = "call.scalar_arguments"
RULE_SPECIAL_TARGET = "call.special_target_schema"
RULE_TARGET_NAME = "call.target_name_bytes"
RULE_MATCH_BOUNDS = "call.special_target_match_bounds"
RULE_TC_ONLINE = "control.tc_online_state"
RULE_RUN = "program.run_target"
RULE_WHEN = "event.when_condition_action"
RULE_CONDITION = "condition.simple_comparison"
RULE_PL_SOURCES = "pallet.pl_sources"
RULE_CONDITION_RHS = "condition.simple_rhs"
RULE_HANDLER_ASSIGNMENT = "program.handler_assignment"
RULE_HANDLER_SLOT = "program.handler_slot"
RULE_HANDLER_TARGET = "program.handler_target"

RULE_IDS = (RULE_TIMER, RULE_TIMER_ACTION, RULE_CALL_TARGET, RULE_CALL_ARGUMENTS,
            RULE_NAMED_PREFIX, RULE_STRING_BYTES, RULE_REFERENCES, RULE_OPTION_GATE,
            RULE_SCALARS, RULE_SPECIAL_TARGET, RULE_TARGET_NAME, RULE_MATCH_BOUNDS,
            RULE_TC_ONLINE, RULE_RUN, RULE_WHEN, RULE_CONDITION, RULE_PL_SOURCES,
            RULE_CONDITION_RHS, RULE_HANDLER_ASSIGNMENT, RULE_HANDLER_SLOT,
            RULE_HANDLER_TARGET)

# ---------------------------------------------------------------- 原文的话术（逐字）
M_TIMER_EQUAL = "TIMER 引用后缺少等号 =。"
M_TIMER_NEGATIVE = "TIMER 动作分支不接受负数常量。"
M_TIMER_PLACEHOLDER = "TIMER 占位动作仍需确认。"
M_TIMER_ACTION = "TIMER 右侧需要 START、STOP、RESET 或已覆盖的括号表达式。"

M_ARGUMENT_EMPTY = "CALL 空参数槽的最终含义仍需设备确认。"
M_NAMED_QUOTES = "CALL 参数名称需要成对双引号，名称内不接受逗号、分号或重复引号。"
M_NAMED_EQUAL = "CALL 双引号参数名称后需要等号 =。"
M_NAMED_EMPTY = "CALL 命名参数的空槽含义仍需设备确认。"
M_STRING_QUOTES = "CALL 字符串需要成对单引号，单个字符串后不能再接内容或重复引号转义。"
M_STRING_ENCODING = "CALL 字符串的源字节编码及34字节边界仍需确认。"
M_STRING_LIMIT = "CALL 单引号字符串不能超过 34 个源字节。"
M_POSITION_REJECTED = "该CALL入口不接受普通 P/PR 位置参数。"
M_OPTION_GATE = "该 CALL 参数需要 J986 选项，实际是否启用仍需设备确认。"
M_POSITION_BRACKET = "CALL 位置参数后需要左方括号 [。"
M_POSITION_NUMBER = "CALL 位置编号的占位或数值编码仍需确认。"
M_POSITION_RANGE = "CALL 的 P 参数只接受不大于 32767 的直接整数编号。"
M_POSITION_BRACKET_END = "CALL 位置参数缺少右方括号 ]。"
M_ANNOTATION_TRAILING = "CALL 单个引用后缺少参数分隔符，不能添加普通运算式或另一个数值。"
M_ON_TRAILING = "CALL 的 ON 参数后有多余内容。"
M_ON_GATE = "CALL 的 ON 参数需要 J986 选项，实际是否启用仍需设备确认。"
M_OFF_REJECTED = "CALL 此参数分支只接受 ON，不接受 OFF。"
M_PLACEHOLDER_TRAILING = "CALL 占位参数后有多余内容。"
M_PLACEHOLDER_MEANING = "CALL 占位参数的运行含义仍需确认。"
M_CONSTANT_RPAREN = "CALL 括号常量需要一个常量及右括号 )。"
M_CONSTANT_SINGLE = "CALL 每项只读取单个常量，不接受普通运算式或多层括号。"
M_CONSTANT_ENCODING = "CALL 常量的占位或数值编码仍需确认。"
M_CONSTANT_KIND = "CALL 括号内只接受整数、浮点或 CONSTANT 常量。"
M_FALLBACK = "该 CALL 参数写法暂未覆盖，J986 参数配置需设备确认。"

M_CALL_TARGET = "CALL 缺少程序名或 SR[...] 目标。"
M_CALL_NUMBER = "CALL 目标不能是裸数值；需要程序名或 SR[...]。"
M_CALL_SR = "SR 调用目标的实际程序名仍需控制器确认。"
M_CALL_SR_FORM = "CALL 的引用目标只支持已覆盖的 SR[...] 形式。"
M_CALL_RPAREN = "CALL 参数列表缺少右括号 )。"
M_CALL_ARGUMENT_LIMIT = "CALL 参数数量超过已确认的 30 项上限。"
M_CALL_ARGUMENT_COUNT = "CALL 参数计数已超出一字节范围，截断后的参数保存与最终结果仍需确认。"
M_CALL_OPERATOR = "CALL 参数不能以裸运算符开头；负数需使用括号常量 (-1) 的形式。"
M_CALL_J986 = " 该程序可能使用 J986 专用参数配置，需设备确认。"

M_NAME_ENCODING = "CALL 程序名的源字节编码仍需确认。"
M_NAME_CHARACTERS = "CALL 程序名前38个源字节中含有不支持的字符。"
M_NAME_TRUNCATED = "CALL 程序名超过 38 个源字节，ASBN 编码时会截断。"

M_TC_ONLINE_MISSING = "TC_ONLINE 缺少 ENABLE/DISABLE 或表达式。"
M_TC_ONLINE_EXPRESSION = "TC_ONLINE 的复杂表达式状态机尚未完整恢复。"

M_RUN_TARGET = "RUN 缺少程序名或 SR[...] 目标。"
M_RUN_NUMBER = "RUN 目标不能是裸数值。"
M_RUN_UNKNOWN = "RUN 的目标程序及并行执行支持仍需设备确认。"

M_WHEN_SOURCE = "该 WHEN 条件来源尚未完整恢复。"
M_WHEN_SIMPLE = "WHEN 需要简单比较条件，不能使用完整括号条件或该左侧类型。"
M_WHEN_OPERATOR = "WHEN 条件缺少已覆盖的比较符。"
M_WHEN_PL_END = "PL 三项来源缺少右方括号 ]。"
M_WHEN_CONSTANT_RPAREN = "WHEN 比较常量缺少右括号 )。"
M_WHEN_VALUE = "该 WHEN 比较值尚未完整恢复。"
M_WHEN_RHS = "WHEN 比较符后缺少支持的比较值。"
M_WHEN_ACTION_SEMI = "WHEN 占位动作需要内部分号，再填写结束分号。"
M_WHEN_ACTION_UNKNOWN = "WHEN 占位动作的设备含义仍需确认。"
M_WHEN_ACTION = "WHEN 条件后只接受 CALL 动作或省略号占位。"

M_SLOT_BRACKET = "程序槽位缺少右方括号 ]。"
M_SLOT_PLACEHOLDER = "程序槽位的占位值仍需设备确认。"
M_SLOT_RANGE = "恢复或维护程序的直接槽位必须为 1～4 的整数。"
M_SLOT_FORM = "该程序槽位的数值形式尚未覆盖。"
M_SLOT_ANNOTATION = "该程序槽位注释的原文搜索与长度边界尚未完整覆盖。"
M_HANDLER_EQUAL = "程序声明需要等号 =。"
M_HANDLER_TARGET = "程序声明缺少目标。"
M_HANDLER_NUMBER = "程序目标不能是裸数值，需要程序名或 SR[...]。"
M_HANDLER_SR = "SR 中的实际目标程序名仍需控制器确认。"
M_HANDLER_FORM = "该程序目标的原始 token 或源字节边界尚未覆盖。"
M_HANDLER_PLACEHOLDER = "程序目标的占位值仍需设备确认。"
M_HANDLER_EXTRA = "目标后的附加占位仍需设备确认。"
M_HANDLER_WARN = "目标程序是否存在以及恢复、维护行为仍需设备配置确认。"

# ---------------------------------------------------------------- 原文的界
#: 「已确认的 30 项上限」—— 话术里写着 30。
ARGUMENT_LIMIT = 30
#: 「已超出一字节范围」—— 一个字节能数的参数个数，取 255（见模块说明第 1 条）。
ARGUMENT_COUNT_BYTES = 255
#: 单个单引号字符串 34 个源字节。
STRING_ARGUMENT_BYTES = 34
#: 程序名只比对前 38 个源字节。
TARGET_NAME_BYTES = 38
#: ``P[编号]`` 只接受不大于 32767 的直接整数。
POSITION_LIMIT = 32767
#: ``ERROR_PROG`` 一族的直接槽位。
HANDLER_SLOTS = (1, 2, 3, 4)
TIMER_ACTIONS = frozenset(("STOP", "RESET", "START"))
TC_ONLINE_STATES = frozenset(("ENABLE", "DISABLE"))
REFERENCE_HEADS = frozenset(("R", "AR", "SR", "P", "PR", "DI", "DO", "SDI", "SDO", "F", "M"))
#: 需要 J986 选项才谈得上的那几种（原文只发警告）。
GATED_REFERENCE_HEADS = frozenset(("DI", "DO", "SDI", "SDO", "F", "M"))
#: 注释括号里的长度界（``maximum_target_name_source_bytes`` 附近那几条）。
ANNOTATION_LIMITS = {"number_digits": 10, "comment_bytes": 32, "sources": 3}

#: ``call_target_name`` 里 ``re.split`` 用的源串，一字不差。
TARGET_SPLIT_RE = re.compile("[ \t;(]")

#: 一句话说清楚「原文常量池里没有、是我判的」（正文见模块说明）。
NARROWED = {
    "timer": "原文靠 parser_base 的 token_ids/index 记账，复刻按「head 是 TIMER、引用已吃过」来调。",
    "call_argument": "P/PR 两支的先后与 DI/DO/SDI/SDO/F/M 只发警告，是照话术推的。",
    "when_statement": "PL 三项来源不数个数（原文只说右括号），少于三项不出声。",
    "ARGUMENT_COUNT_BYTES": "一字节取 255，原文没给具体数。",
}

# ---------------------------------------------------------------- 词与语句
#: 原文等级到面板等级的译法只在 ``asbnmodels`` 里写一份（第 118 轮起）。

#: 多字符运算符先认，否则 ``>=`` 会被切成两个 ``>``。
_OPERATORS = (">=", "<=", "<>", "!=", "==", ">", "<", "=", "+", "-", "*", "/")
_MULTI_CHARACTER = tuple(item for item in _OPERATORS if len(item) > 1)
_SYMBOLS = frozenset("[](),:;")


class Token(object):
    """一个词（原文 ``models.Token`` 的替身）：种类、原文、行号、列号（都 0 起）。"""

    __slots__ = ("kind", "text", "line", "column")

    def __init__(self, kind, text, line, column):
        self.kind = kind
        self.text = text
        self.line = line
        self.column = column

    def __repr__(self):
        return "Token(%s, %r, %d:%d)" % (self.kind, self.text, self.line, self.column)


def tokenize(text, line=1):
    """把一段源文切成 ``Token`` 列表（空白略过，换行只用来记行号）。

    原文用的是整套 lexer（复刻上一轮那个 ``asbnlexer``）；这里要认的东西更少：
    单引号字符串、双引号参数名、词、整数、浮点、``...``、比较符与符号。字符串与参数名
    的引号留在 ``kind`` 里（``string`` / ``open_string`` / ``quoted`` / ``open_quoted``），
    内容不含引号 —— 原文那几条「成对引号」的话术正好照这个判。
    """
    tokens = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        if char == "\n":
            line += 1
            index += 1
            continue
        if char in " \t\f\v\r":
            index += 1
            continue
        start = index
        if char == "'":
            index += 1
            while index < size and text[index] != "'" and text[index] != "\n":
                index += 1
            inner = text[start + 1:index]
            if index < size and text[index] == "'":
                index += 1
                tokens.append(Token("string", inner, line, start))
            else:
                tokens.append(Token("open_string", inner, line, start))
            continue
        if char == '"':
            index += 1
            while index < size and text[index] != '"' and text[index] != "\n":
                index += 1
            inner = text[start + 1:index]
            if index < size and text[index] == '"':
                index += 1
                tokens.append(Token("quoted", inner, line, start))
            else:
                tokens.append(Token("open_quoted", inner, line, start))
            continue
        if char == "$":
            index += 1
            while index < size and (text[index].isalnum() or text[index] in "_"):
                index += 1
            tokens.append(Token("system", text[start:index], line, start))
            continue
        if text.startswith("...", index):
            index += 3
            tokens.append(Token("ellipsis", "...", line, start))
            continue
        matched = None
        for candidate in _MULTI_CHARACTER:
            if text.startswith(candidate, index):
                matched = candidate
                break
        if matched:
            index += len(matched)
            tokens.append(Token("operator", matched, line, start))
            continue
        if char.isalpha() or char == "_":
            index += 1
            while index < size and (text[index].isalnum() or text[index] in "_."):
                index += 1
            tokens.append(Token("identifier", text[start:index], line, start))
            continue
        if char.isdigit():
            seen_dot = False
            index += 1
            while index < size:
                if text[index].isdigit():
                    index += 1
                elif text[index] == "." and not seen_dot:
                    seen_dot = True
                    index += 1
                else:
                    break
            tokens.append(Token("float" if seen_dot else "integer",
                                text[start:index], line, start))
            continue
        if char in _SYMBOLS:
            index += 1
            tokens.append(Token("symbol", char, line, start))
            continue
        if char == "-":
            index += 1
            tokens.append(Token("minus", char, line, start))
            continue
        if char in _OPERATORS:
            index += 1
            tokens.append(Token("operator", char, line, start))
            continue
        index += 1
        tokens.append(Token("other", char, line, start))
    return tokens


def statements(tokens):
    """按 ``;`` 切逻辑语句（``;`` 自己留在那一句的最后）。

    原文的语句边界在 lexer 那一层（上一轮搬过），这里只做「已经切好了」的样子。
    """
    current = []
    for token in tokens:
        current.append(token)
        if token.kind == "symbol" and token.text == ";":
            yield current
            current = []
    if current:
        yield current


# ---------------------------------------------------------------- 解析与报告
class _Parser(asbnparserbase.Cursor):
    """跟着 token 走的一个小游标；报告都落在 ``self.output``。

    第 116 轮起 ``more`` / ``peek`` / ``take`` / ``word`` 这四件直接用
    ``asbnparserbase.Cursor`` 那一份，与另外五支解析器共用一处实现；这一支只留
    ``at_symbol`` / ``at_kind`` / ``expect`` / ``skip_to`` / ``report`` 这些本模块
    自己的活儿。借的是复刻侧的桥 —— 原文 ``programcalls.py`` 并不依赖 ``parser_base``。
    """

    def __init__(self, tokens):
        asbnparserbase.Cursor.__init__(self, tokens)
        self.output = []
        self._said = set()

    # -- 走位：more / peek / take / word 都在 asbnparserbase.Cursor 上 ---------
    def at_symbol(self, symbol):
        token = self.peek()
        return token is not None and token.kind == "symbol" and token.text == symbol

    def at_kind(self, kind):
        token = self.peek()
        return token is not None and token.kind == kind

    def expect(self, symbol):
        token = self.peek()
        if token is not None and token.text == symbol \
                and token.kind in ("symbol", "operator"):
            self.take()
            return True
        return False

    def skip_to(self, symbol):
        while self.more():
            if self.at_symbol(symbol):
                self.take()
                return True
            self.take()
        return False

    def report(self, level, message, rule, token, length=None):
        anchor = token or (self.tokens[-1] if self.tokens else None)
        line = anchor.line if anchor is not None else 1
        column = anchor.column if anchor is not None else 0
        size = max(1, int(length if length is not None
                          else (len(anchor.text) if anchor is not None else 1)))
        key = (rule, line, column, message)
        if key in self._said:
            return
        self._said.add(key)
        self.output.append(PanelProblem(panel_level(level), int(line),
                                        int(column) + 1, size, message, rule))


# ---------------------------------------------------------------- 小工具
def _source_bytes(text):
    """一段原文的「源字节」数：能按 UTF-8 编就按 UTF-8 数。"""
    return len(text.encode("utf-8"))


def _plain_name(text):
    """程序名允许的字符（原文只比对前 38 个源字节里的这些）。"""
    return all(char.isalnum() or char in "_." for char in text)


def _quoted_field(token):
    """``call_target_name`` 的那一刀：按 ``[ \\t;(]`` 取第一段。

    原文手里是整段源文，所以能按这些分隔符切；复刻的 token 已经把空白切掉了，
    于是这里对 token 原文再切一次 —— 两者对真实文件的结果一样。
    """
    return TARGET_SPLIT_RE.split(token.text, 1)[0] if token is not None else ""


def _trailing(parser, message, rule, token):
    """引用／参数读完以后，后面只能是 ``,`` 或 ``)``。"""
    if not parser.more():
        return True
    if parser.at_symbol(",") or parser.at_symbol(")"):
        return True
    parser.report("error", message, rule, parser.peek() or token)
    return False


# ---------------------------------------------------------------- 一层层往下走
def timer(parser):
    """``timer``（第 22 行，904 字节）：``TIMER[引用]`` 之后那个 ``= 动作``。

    引用被上一层吃掉，这里只认等号与右边：``START``／``STOP``／``RESET`` 三种动作，
    或者一个已覆盖的括号表达式；``...`` 与负数各有自己那句。
    """
    if not parser.expect("="):
        parser.report("error", M_TIMER_EQUAL, RULE_TIMER, parser.peek())
        return False
    token = parser.peek()
    if token is None:
        parser.report("error", M_TIMER_ACTION, RULE_TIMER_ACTION, parser.last)
        return False
    if token.kind == "identifier" and token.text.upper() in TIMER_ACTIONS:
        parser.take()
        return True
    if token.kind == "symbol" and token.text == "(":
        parser.take()
        while parser.more() and not parser.at_symbol(")"):
            inner = parser.peek()
            if inner is not None and inner.kind == "ellipsis":
                parser.report("unknown", M_TIMER_PLACEHOLDER, RULE_TIMER_ACTION, inner)
            parser.take()
        if not parser.expect(")"):
            parser.report("error", M_TIMER_ACTION, RULE_TIMER_ACTION, token)
            return False
        return True
    if token.kind == "minus":
        parser.take()
        parser.report("error", M_TIMER_NEGATIVE, RULE_TIMER_ACTION, token)
        return False
    if token.kind == "ellipsis":
        parser.take()
        parser.report("unknown", M_TIMER_PLACEHOLDER, RULE_TIMER_ACTION, token)
        return True
    parser.report("error", M_TIMER_ACTION, RULE_TIMER_ACTION, token)
    return False


def _constant_parens(parser, anchor):
    """``( 常量 )``：CALL 的负数与括号常量都走这一支。"""
    opening = parser.take()
    inner = parser.peek()
    negative = False
    if inner is not None and inner.kind == "minus":
        parser.take()
        negative = True
        inner = parser.peek()
    if inner is None or (inner.kind not in ("integer", "float")
                         and inner.text.upper() != "CONSTANT"):
        parser.report("error", M_CONSTANT_KIND, RULE_SCALARS, inner or opening)
        return False
    parser.take()
    if inner.kind == "identifier":
        parser.report("unknown", M_CONSTANT_ENCODING, RULE_SCALARS, inner)
    if not parser.expect(")"):
        parser.report("error", M_CONSTANT_RPAREN, RULE_SCALARS, parser.peek() or inner)
        return False
    if negative:
        return _trailing(parser, M_CONSTANT_SINGLE, RULE_SCALARS, inner)
    return _trailing(parser, M_CONSTANT_SINGLE, RULE_SCALARS, inner)


def call_argument(parser):
    """``call_argument``（第 45 行，2,746 字节）：``CALL`` 括号里的**一项**。

    原文是一个二十来条分支的 if 链，按出现顺序大致是：空槽 → 双引号参数名 →
    单引号字符串 → 占位 → ``R/AR/SR`` → ``P/PR`` → ``DI/DO/SDI/SDO/F/M`` → ``ON/OFF``
    → 占位后多余内容 → 括号常量 → 其它（回一句「暂未覆盖」）。这里照这个顺序走。
    """
    token = parser.peek()
    if token is None or (token.kind == "symbol" and token.text in (",", ")")):
        parser.report("unknown", M_ARGUMENT_EMPTY, RULE_CALL_ARGUMENTS, token)
        return False

    # -- 双引号参数名 ---------------------------------------------------
    if token.kind == "quoted":
        parser.take()
        if not token.text or any(char in token.text for char in ',;"') \
                or token.text.startswith('"') or token.text.endswith('"'):
            parser.report("error", M_NAMED_QUOTES, RULE_NAMED_PREFIX, token)
            return False
        if not parser.expect("="):
            parser.report("error", M_NAMED_EQUAL, RULE_NAMED_PREFIX,
                          parser.peek() or token)
            return False
        if parser.peek() is None or parser.at_symbol(",") or parser.at_symbol(")"):
            parser.report("unknown", M_NAMED_EMPTY, RULE_CALL_ARGUMENTS, parser.last)
            return True
        return call_argument(parser)
    if token.kind == "open_quoted":
        parser.take()
        parser.report("error", M_NAMED_QUOTES, RULE_NAMED_PREFIX, token)
        return False

    # -- 单引号字符串 ---------------------------------------------------
    if token.kind in ("string", "open_string"):
        parser.take()
        if token.kind == "open_string":
            parser.report("error", M_STRING_QUOTES, RULE_STRING_BYTES, token)
            return False
        if not all(ord(char) < 128 for char in token.text):
            parser.report("unknown", M_STRING_ENCODING, RULE_STRING_BYTES, token)
        if _source_bytes(token.text) > STRING_ARGUMENT_BYTES:
            parser.report("error", M_STRING_LIMIT, RULE_STRING_BYTES, token)
        return _trailing(parser, M_STRING_QUOTES, RULE_STRING_BYTES, token)

    # -- 占位 -----------------------------------------------------------
    if token.kind == "ellipsis":
        parser.take()
        if not _trailing(parser, M_PLACEHOLDER_TRAILING, RULE_CALL_ARGUMENTS, token):
            return False
        parser.report("unknown", M_PLACEHOLDER_MEANING, RULE_CALL_ARGUMENTS, token)
        return True

    # -- R / AR / SR / P / PR / DI / DO / SDI / SDO / F / M --------------
    if token.kind == "identifier" and token.text.upper() in REFERENCE_HEADS:
        head = token.text.upper()
        parser.take()
        if head in ("R", "AR", "SR"):
            if parser.at_symbol("["):
                parser.take()
                if not parser.skip_to("]"):
                    parser.report("error", M_ANNOTATION_TRAILING, RULE_REFERENCES, token)
                    return False
            return _trailing(parser, M_ANNOTATION_TRAILING, RULE_REFERENCES, token)
        if head == "PR":
            parser.report("error", M_POSITION_REJECTED, RULE_REFERENCES, token)
            if parser.at_symbol("["):
                parser.skip_to("]")
            return True
        if head == "P":
            if not parser.at_symbol("["):
                parser.report("error", M_POSITION_BRACKET, RULE_REFERENCES, token)
                return False
            parser.take()
            number = parser.peek()
            if number is None or number.kind != "integer":
                parser.report("unknown", M_POSITION_NUMBER, RULE_REFERENCES,
                              number or token)
            else:
                parser.take()
                if int(number.text) > POSITION_LIMIT:
                    parser.report("error", M_POSITION_RANGE, RULE_REFERENCES, number)
            if not parser.expect("]"):
                parser.report("error", M_POSITION_BRACKET_END, RULE_REFERENCES,
                              parser.peek() or number or token)
                return False
            return _trailing(parser, M_ANNOTATION_TRAILING, RULE_REFERENCES, token)
        # DI / DO / SDI / SDO / F / M —— 要 J986 选件，只发警告
        parser.report("warning", M_OPTION_GATE, RULE_OPTION_GATE, token)
        if parser.at_symbol("["):
            parser.take()
            if not parser.skip_to("]"):
                parser.report("error", M_POSITION_BRACKET_END, RULE_REFERENCES, token)
                return False
        return _trailing(parser, M_ANNOTATION_TRAILING, RULE_REFERENCES, token)

    # -- ON / OFF -------------------------------------------------------
    if token.kind == "identifier" and token.text.upper() in ("ON", "OFF"):
        head = token.text.upper()
        parser.take()
        if head == "OFF":
            parser.report("error", M_OFF_REJECTED, RULE_SCALARS, token)
            return False
        parser.report("warning", M_ON_GATE, RULE_OPTION_GATE, token)
        return _trailing(parser, M_ON_TRAILING, RULE_SCALARS, token)

    # -- 括号里的常量 ---------------------------------------------------
    negative = False
    if token.kind == "symbol" and token.text == "(":
        return _constant_parens(parser, token)
    if token.kind == "minus":
        parser.take()
        negative = True
        token = parser.peek()
        if token is None or token.kind not in ("integer", "float"):
            parser.report("error", M_CALL_OPERATOR, RULE_SCALARS, parser.last)
            return False
    if token is not None and token.kind in ("integer", "float"):
        parser.take()
        if negative:
            parser.report("error", M_CONSTANT_SINGLE, RULE_SCALARS, token)
            return False
        if parser.at_symbol("("):
            return _constant_parens(parser, token)
        return True

    # -- CONSTANT / 其它 -------------------------------------------------
    if token.kind == "identifier" and token.text.upper() == "CONSTANT":
        parser.take()
        parser.report("unknown", M_CONSTANT_ENCODING, RULE_SCALARS, token)
        return _trailing(parser, M_CONSTANT_SINGLE, RULE_SCALARS, token)

    parser.take()
    parser.report("unknown", M_FALLBACK + M_CALL_J986, RULE_SPECIAL_TARGET, token)
    return False


def call_target_name(parser):
    """``call_target_name``（第 200 行，828 字节）：程序名只比对前 38 个源字节。"""
    token = parser.peek()
    if token is None or token.kind not in ("identifier", "integer"):
        parser.report("error", M_CALL_TARGET, RULE_CALL_TARGET, token)
        return None
    parser.take()
    name = _quoted_field(token)
    if not all(ord(char) < 128 for char in name):
        parser.report("unknown", M_NAME_ENCODING, RULE_TARGET_NAME, token)
    if not _plain_name(name):
        parser.report("error", M_NAME_CHARACTERS, RULE_TARGET_NAME, token)
    if _source_bytes(name) > TARGET_NAME_BYTES:
        parser.report("warning", M_NAME_TRUNCATED, RULE_MATCH_BOUNDS, token)
    return name


def call(parser):
    """``call``（第 132 行，2,468 字节）：``CALL`` 之后的目标与参数表。"""
    token = parser.peek()
    if token is None:
        parser.report("error", M_CALL_TARGET, RULE_CALL_TARGET, parser.last)
        return False
    if token.kind == "identifier" and token.text.upper() == "SR":
        parser.take()
        if not parser.at_symbol("["):
            parser.report("error", M_CALL_SR_FORM, RULE_CALL_TARGET,
                          parser.peek() or token)
            return False
        parser.take()
        if not parser.skip_to("]"):
            parser.report("error", M_CALL_SR_FORM, RULE_CALL_TARGET, token)
            return False
        parser.report("unknown", M_CALL_SR, RULE_CALL_TARGET, token)
    elif token.kind in ("integer", "float"):
        parser.take()
        parser.report("error", M_CALL_NUMBER, RULE_CALL_TARGET, token)
        return False
    elif call_target_name(parser) is None:
        return False

    if not parser.at_symbol("("):
        return True
    opening = parser.take()
    count = 0
    limit_said = False
    bytes_said = False
    if parser.at_symbol(")"):
        parser.take()
        return True
    while True:
        if not parser.more():
            parser.report("error", M_CALL_RPAREN, RULE_CALL_ARGUMENTS, opening)
            return False
        if parser.at_symbol(","):
            parser.report("unknown", M_ARGUMENT_EMPTY, RULE_CALL_ARGUMENTS, parser.peek())
            parser.take()
            continue
        start = parser.peek()
        if start is not None and start.kind == "minus" \
                and parser.peek(1) is not None and parser.peek(1).kind == "integer" \
                and parser.peek(2) is not None \
                and not (parser.peek(2).kind == "symbol" and parser.peek(2).text == "("):
            parser.report("error", M_CALL_OPERATOR, RULE_SCALARS, start)
            parser.take()
            parser.take()
        elif not call_argument(parser):
            return False
        count += 1
        if count > ARGUMENT_LIMIT and not limit_said:
            parser.report("error", M_CALL_ARGUMENT_LIMIT, RULE_CALL_ARGUMENTS, start)
            limit_said = True
        if count > ARGUMENT_COUNT_BYTES and not bytes_said:
            parser.report("unknown", M_CALL_ARGUMENT_COUNT, RULE_CALL_ARGUMENTS, start)
            bytes_said = True
        if not parser.more():
            parser.report("error", M_CALL_RPAREN, RULE_CALL_ARGUMENTS, opening)
            return False
        if parser.at_symbol(")"):
            parser.take()
            return True
        if not parser.at_symbol(","):
            parser.report("error", M_CALL_RPAREN, RULE_CALL_ARGUMENTS, parser.peek())
            return False
        parser.take()
        if not parser.more():
            parser.report("error", M_CALL_RPAREN, RULE_CALL_ARGUMENTS, opening)
            return False
        if parser.at_symbol(")"):
            parser.report("unknown", M_ARGUMENT_EMPTY, RULE_CALL_ARGUMENTS, parser.peek())
            parser.take()
            return True


def run_statement(parser):
    """``run_statement``（第 243 行，538 字节）：``RUN`` 的目标。"""
    token = parser.peek()
    if token is None:
        parser.report("error", M_RUN_TARGET, RULE_RUN, parser.last)
        return False
    if token.kind == "identifier" and token.text.upper() == "SR":
        parser.take()
        if not parser.at_symbol("["):
            parser.report("error", M_RUN_TARGET, RULE_RUN, parser.peek() or token)
            return False
        parser.take()
        if not parser.skip_to("]"):
            parser.report("error", M_RUN_TARGET, RULE_RUN, token)
            return False
        parser.report("unknown", M_RUN_UNKNOWN, RULE_RUN, token)
        return True
    if token.kind in ("integer", "float"):
        parser.take()
        parser.report("error", M_RUN_NUMBER, RULE_RUN, token)
        return False
    if token.kind == "ellipsis":
        parser.take()
        parser.report("unknown", M_RUN_UNKNOWN, RULE_RUN, token)
        return True
    if token.kind == "identifier":
        parser.take()
        parser.report("unknown", M_RUN_UNKNOWN, RULE_RUN, token)
        return True
    parser.take()
    parser.report("error", M_RUN_TARGET, RULE_RUN, token)
    return False


def _condition_left(parser):
    """``WHEN`` 左侧那一段：来源、``[引用]``、``PL`` 的三项。"""
    token = parser.peek()
    if token is None:
        parser.report("error", M_WHEN_SIMPLE, RULE_CONDITION, parser.last)
        return False
    if token.kind == "symbol" and token.text == "(":
        parser.report("error", M_WHEN_SIMPLE, RULE_CONDITION, token)
        return False
    if token.kind == "identifier" and token.text.upper() == "PL":
        parser.take()
        if not parser.at_symbol("["):
            parser.report("error", M_WHEN_PL_END, RULE_PL_SOURCES, token)
            return False
        parser.take()
        count = 0
        while parser.more() and not parser.at_symbol("]"):
            if parser.at_symbol(","):
                parser.take()
                continue
            parser.take()
            count += 1
        if not parser.expect("]"):
            parser.report("error", M_WHEN_PL_END, RULE_PL_SOURCES, token)
            return False
        return True
    if token.kind == "identifier" and token.text.upper() in asbnrules.REFERENCES:
        parser.take()
        if parser.at_symbol("["):
            parser.take()
            if not parser.skip_to("]"):
                parser.report("error", M_WHEN_OPERATOR, RULE_CONDITION, token)
                return False
        return True
    if token.kind == "system":
        parser.take()
        return True
    if token.kind == "identifier" and token.text.upper() == "ERR_NUM":
        parser.take()
        return True
    if token.kind == "identifier":
        parser.take()
        parser.report("unknown", M_WHEN_SOURCE, RULE_CONDITION, token)
        return True
    parser.take()
    parser.report("error", M_WHEN_SIMPLE, RULE_CONDITION, token)
    return False


def _condition_rhs(parser):
    """``WHEN`` 比较符右边那一个值（括号常量、负数、数字、占位）。"""
    token = parser.peek()
    if token is None:
        parser.report("error", M_WHEN_RHS, RULE_CONDITION_RHS, parser.last)
        return False
    if token.kind == "symbol" and token.text == "(":
        parser.take()
        inner = parser.peek()
        if inner is None or (inner.kind not in ("integer", "float", "identifier", "system")):
            parser.report("error", M_WHEN_RHS, RULE_CONDITION_RHS, inner or token)
            return False
        parser.take()
        if not parser.expect(")"):
            parser.report("error", M_WHEN_CONSTANT_RPAREN, RULE_CONDITION_RHS,
                          parser.peek() or inner)
            return False
        return True
    if token.kind == "minus":
        parser.take()
        inner = parser.peek()
        if inner is None or inner.kind not in ("integer", "float"):
            parser.report("error", M_WHEN_RHS, RULE_CONDITION_RHS, token)
            return False
        parser.take()
        return True
    if token.kind in ("integer", "float"):
        parser.take()
        return True
    if token.kind in ("string", "quoted", "system"):
        parser.take()
        return True
    if token.kind == "identifier" and token.text.upper() in ("ON", "OFF", "ON+", "OFF-",
                                                       "CONSTANT", "INFINITE"):
        parser.take()
        return True
    if token.kind == "ellipsis":
        parser.take()
        parser.report("unknown", M_WHEN_VALUE, RULE_CONDITION_RHS, token)
        return True
    parser.report("error", M_WHEN_RHS, RULE_CONDITION_RHS, token)
    return False


def when_statement(parser):
    """``when_statement``（第 260 行，2,648 字节）：``WHEN`` 条件 + 动作。

    左侧只收「简单比较」：``REFERENCES`` 里那些来源、``PL`` 三项、系统变量、
    ``ERR_NUM``；一进来就是 ``(`` 的整串条件原文直接拒。比较符必须在
    ``COMPARISONS`` 里，右边一个值；中间可以用 ``AND``／``OR`` 接着写。最后
    要么 ``CALL …``，要么 ``...``，要么什么都不写。
    """
    if not _condition_left(parser):
        return False
    while True:
        token = parser.peek()
        if token is None or token.kind != "operator" \
                or token.text not in asbnrules.COMPARISONS:
            parser.report("error", M_WHEN_OPERATOR, RULE_CONDITION,
                          token or parser.last)
            return False
        parser.take()
        if not _condition_rhs(parser):
            return False
        if parser.word() in ("AND", "OR"):
            parser.take()
            if not _condition_left(parser):
                return False
            continue
        break
    token = parser.peek()
    if token is not None and token.kind == "symbol" and token.text == ",":
        parser.take()
        token = parser.peek()
    if token is None or (token.kind == "symbol" and token.text == ";"):
        return True
    if token.kind == "identifier" and token.text.upper() == "CALL":
        parser.take()
        return call(parser)
    if token.kind == "ellipsis":
        parser.take()
        parser.report("unknown", M_WHEN_ACTION_UNKNOWN, RULE_WHEN, token)
        return True
    if token.kind == "symbol" and token.text == ":":
        parser.take()
        parser.report("error", M_WHEN_ACTION_SEMI, RULE_WHEN, token)
        return False
    parser.report("error", M_WHEN_ACTION, RULE_WHEN, token)
    return False


def program_handler_statement(parser, head=None):
    """``program_handler_statement``（第 333 行，1,530 字节）。

    ``ERROR_PROG[1]``／``MAINT_PROG``／``RESUME_PROG`` 一族：槽位必须是 ``1～4`` 的直接
    整数，随后一个等号，再一个程序名或 ``SR[...]``；目标后面只允许 ``...`` 占位。
    """
    anchor = head or parser.last
    if parser.at_symbol("["):
        opening = parser.take()
        token = parser.peek()
        if token is None:
            parser.report("error", M_SLOT_BRACKET, RULE_HANDLER_SLOT, opening)
            return False
        if token.kind == "ellipsis":
            parser.take()
            parser.report("unknown", M_SLOT_PLACEHOLDER, RULE_HANDLER_SLOT, token)
        elif token.kind == "integer":
            parser.take()
            if int(token.text) not in HANDLER_SLOTS:
                parser.report("error", M_SLOT_RANGE, RULE_HANDLER_SLOT, token)
        else:
            parser.take()
            parser.report("unknown", M_SLOT_FORM, RULE_HANDLER_SLOT, token)
        if parser.at_symbol(":"):
            parser.take()
            while parser.more() and not parser.at_symbol("]"):
                parser.take()
            parser.report("unknown", M_SLOT_ANNOTATION, RULE_HANDLER_SLOT, token)
        if not parser.expect("]"):
            parser.report("error", M_SLOT_BRACKET, RULE_HANDLER_SLOT,
                          parser.peek() or anchor)
            return False
    if not parser.expect("="):
        parser.report("error", M_HANDLER_EQUAL, RULE_HANDLER_ASSIGNMENT,
                      parser.peek() or anchor)
        return False
    token = parser.peek()
    if token is None:
        parser.report("error", M_HANDLER_TARGET, RULE_HANDLER_TARGET, anchor)
        return False
    if token.kind in ("integer", "float"):
        parser.take()
        parser.report("error", M_HANDLER_NUMBER, RULE_HANDLER_TARGET, token)
        return False
    if token.kind == "identifier" and token.text.upper() == "SR":
        parser.take()
        if parser.at_symbol("["):
            parser.take()
            parser.skip_to("]")
        parser.report("unknown", M_HANDLER_SR, RULE_HANDLER_TARGET, token)
    elif token.kind == "ellipsis":
        parser.take()
        parser.report("unknown", M_HANDLER_PLACEHOLDER, RULE_HANDLER_TARGET, token)
    elif token.kind == "identifier":
        parser.take()
        if _source_bytes(token.text) > TARGET_NAME_BYTES:
            parser.report("unknown", M_HANDLER_FORM, RULE_HANDLER_TARGET, token)
        parser.report("warning", M_HANDLER_WARN, RULE_HANDLER_TARGET, token)
    else:
        parser.take()
        parser.report("unknown", M_HANDLER_FORM, RULE_HANDLER_TARGET, token)
    if parser.more() and not (parser.at_symbol(";") or parser.at_symbol(")")):
        extra = parser.peek()
        parser.take()
        parser.report("unknown", M_HANDLER_EXTRA, RULE_HANDLER_TARGET, extra)
    return True


def auxiliary_program_statement(parser):
    """``auxiliary_program_statement``（第 223 行，840 字节）：``TC_ONLINE`` 的状态。

    ``TC_ONLINE`` 后面要么 ``ENABLE``／``DISABLE``，要么一个括号表达式（状态机没恢复，
    只发提示）；什么都没有就是那句「缺少 ENABLE/DISABLE 或表达式」。
    """
    token = parser.peek()
    if token is None or (token.kind == "symbol" and token.text == ";"):
        parser.report("error", M_TC_ONLINE_MISSING, RULE_TC_ONLINE, parser.last)
        return False
    if token.kind in ("symbol", "operator") and token.text == "=":
        parser.take()
        token = parser.peek()
        if token is None or (token.kind == "symbol" and token.text == ";"):
            parser.report("error", M_TC_ONLINE_MISSING, RULE_TC_ONLINE, parser.last)
            return False
    if token.kind == "identifier" and token.text.upper() in TC_ONLINE_STATES:
        parser.take()
        return True
    if token.kind == "symbol" and token.text == "(":
        parser.take()
        if not parser.skip_to(")"):
            parser.report("error", M_TC_ONLINE_MISSING, RULE_TC_ONLINE, token)
            return False
        parser.report("unknown", M_TC_ONLINE_EXPRESSION, RULE_TC_ONLINE, token)
        return True
    if token.kind == "identifier" and token.text.upper() in ("MONITOR", "END"):
        return True
    parser.take()
    parser.report("error", M_TC_ONLINE_MISSING, RULE_TC_ONLINE, token)
    return False


def _timer_statement(parser, head=None):
    """``TIMER`` 那一句的外壳：先把 ``TIMER[引用]`` 吃掉，再交给 ``timer``。

    原文是分派表把 ``DIGITAL_OUTPUTS``／``NUMERIC_OUTPUTS`` 的语句交给 ``timer``，
    引用在上一层就已经记过账；复刻没有那套记账，于是这里补一步（见 ``NARROWED``）。
    """
    anchor = head or parser.last
    if parser.at_symbol("["):
        parser.take()
        if not parser.skip_to("]"):
            parser.report("error", M_TIMER_EQUAL, RULE_TIMER, anchor)
            return False
    return timer(parser)


#: 「head → 交给谁」。原文这几条的分派在 ``parse`` 里，这里按 head 走同一批方法。
DISPATCH = {
    "CALL": call,
    "RUN": run_statement,
    "WHEN": when_statement,
    "TIMER": _timer_statement,
    "TC_ONLINE": auxiliary_program_statement,
}
for _head in sorted(asbnrules.PROGRAM_HANDLER_HEADS):
    DISPATCH[_head] = program_handler_statement
del _head


def statement_problems(tokens):
    """一条逻辑语句的问题（head 不在这一层就返回空表）。"""
    head_token = tokens[0] if tokens else None
    if head_token is None or head_token.kind != "identifier":
        return []
    head = head_token.text.upper()
    handler = DISPATCH.get(head)
    if handler is None:
        return []
    parser = _Parser(tokens)
    parser.take()
    if handler is program_handler_statement:
        handler(parser, head_token)
    elif handler is _timer_statement:
        handler(parser, head_token)
    else:
        handler(parser)
    return parser.output


def problems(content):
    """一整段源文的 ``PanelProblem`` 列表（只出这一层认得的那些 head）。"""
    output = []
    for tokens in statements(tokenize(content)):
        output.extend(statement_problems(tokens))
    return output


# ---------------------------------------------------------------- 认领了，但身子窄
#: 名字拿到了（``asbnkernel`` 那边会真转发），但实现比原文窄 —— 每条都写明窄在哪。
NARROWED = {
    "timer": "原文的分派表把 DIGITAL_OUTPUTS／NUMERIC_OUTPUTS 两个集合整类送进 timer，引用已经由 "
             "parser_base 的 token_ids／index 记过账；复刻没有那套记账，改由 _timer_statement 先吃掉 "
             "TIMER[ … ]，所以只在 head 是 TIMER 时走得到",
    "call_argument": "原文那一趟 2,746 字节字节码；复刻认 11 类写法（空槽／双引号名／单引号串／占位／"
                     "R·AR·SR／PR／P／门选项／ON·OFF／括号常量／兜底），先后顺序是照话术反推的，"
                     "不是照字节码逐条走的",
    "when_statement": "原文 2,648 字节；复刻照话术做到 条件 + 逗号 + 动作、AND／OR 复合、PL 的方括号，"
                      "但 PL 里不是 3 项时不出声（原文那张表在 rule_data 里，复刻的还是空的）",
    "游标": "第 116 轮起 _Parser 的 more／peek／take／word 借 asbnparserbase.Cursor "
            "（复刻侧自己提出来的那一层）；原文 programcalls.py 的走位写在自己类里，没有这层依赖",
}

#: 复刻自己定的判据，原文没有能对上的名字。
DERIVED = {
    "ARGUMENT_COUNT_BYTES": "255 —— CALL 参数个数按「一字节能装多少」估的上限。原文只说过参数表"
                            "「超过已确认的 30 项上限」，30 是原文的，255 是复刻的",
    "REFERENCE_HEADS": "CALL 参数里见得到的引用头并集（R／AR／SR／P／PR／DI／DO／SDI／SDO／F／M）；"
                       "原文是从 asbnrules.REFERENCES 与 ARITHMETIC 里查的",
}

# ---------------------------------------------------------------- 没认领的 9 个
#: 名字 → 原文那边它是什么、为什么这一轮不搬。``bytes`` 是那个代码对象的字节码字节数；
#: 拿不到具体数字的写 ``None``，``surface()`` 会把它们单独数出来，不硬填。
NOT_REPRODUCED = {
    "__doc__": {
        "bytes": None,
        "why": "原文的文档串只有一句「程序调用、参数和程序目标。」；复刻这个模块要把 13 个代码对象"
               "和 21 条规则号说清楚，__doc__ 是自己的长说明，原文那句记在 ORIGINAL_DOCSTRING 里",
    },
    "lexer": {
        "bytes": None,
        "why": "原文 ``from .lexer import _token`` 里的模块对象；复刻这一层的模块叫 asbnlexer，"
               "名字不同（见 RENAMED）",
    },
    "_token": {
        "bytes": None,
        "why": "原文用它把一行切成解析器吃的 token；复刻这一层自带 Token／tokenize，没有走 "
               "asbnlexer._token 的记账方式",
    },
    "models": {
        "bytes": None,
        "why": "原文 ``from .models import Diagnostic, _integer`` 里的模块对象；复刻叫 asbnmodels",
    },
    "parser_base": {
        "bytes": None,
        "why": "原文解析基类那一层（token_ids／index／_Stop 记账）；复刻没有这一层，等价的事分散在 "
               "asbnparser 与本模块的 _Parser 里",
    },
    "_Stop": {
        "bytes": None,
        "why": "原文解析器用的停机标记异常；复刻的 _Parser 用返回值表示停，没有这个对象",
    },
    "rules": {
        "bytes": None,
        "why": "原文 ``from .rules import ARITHMETIC, REFERENCES, rule_data`` 里的模块对象；"
               "复刻叫 asbnrules",
    },
    "rule_data": {
        "bytes": None,
        "why": "原文读 asbn-rules.json 的 lru_cache 入口（在 asbnkernel 里也还是 PENDING）；"
               "复刻的 asbnrules 只有 resource_status，没有这张表",
    },
    "ProgramCallsParser": {
        "bytes": 74,
        "why": "原文那个类由 15 个 mixin 拼成（parse 在 asbn/parser.py，本模块只加 8 个方法）；"
               "复刻没有同名类，8 个方法都是模块级函数，由 DISPATCH 按 head 调",
    },
}

#: 复刻里名字不同、但就是同一件事的对应关系。**只作对照**，不用同名转发顶上去。
RENAMED = {
    "lexer": "asbnlexer",
    "models": "asbnmodels",
    "rules": "asbnrules",
    "_token": "asbnlexer._token（有，但这一层的 token 是 Token／tokenize 自己切的）",
    "parser_base": "（复刻没有这一层）",
    "rule_data": "asbnrules.resource_status（原表仍是 PENDING）",
    "ProgramCallsParser": "（8 个模块级函数 + DISPATCH）",
}

#: 原文那 14 个模块级名字里，这一轮真能按原名拿到的 5 个。
PROVIDED = ("re", "Diagnostic", "_integer", "ARITHMETIC", "REFERENCES")

#: 原文模块体的名字表，按 ``names`` 里的先后（``__doc__`` 也在里面）。
_names = ("__doc__", "re", "lexer", "_token", "models", "Diagnostic", "_integer",
          "parser_base", "_Stop", "rules", "ARITHMETIC", "REFERENCES", "rule_data",
          "ProgramCallsParser")
assert len(_names) == ORIGINAL_NAME_COUNT

__all__ = list(PROVIDED)


def pending_names():
    """这一层还拿不到的 9 个，按原文模块体的先后给。"""
    return tuple(name for name in _names if name not in PROVIDED)


def surface():
    """这一层的现状：14 个名字里拿到几个、缺几个、缺的各自多大。"""
    missing = pending_names()
    known = {name: NOT_REPRODUCED[name]["bytes"] for name in missing
             if NOT_REPRODUCED[name]["bytes"] is not None}
    return {
        "module": ORIGINAL_MODULE,
        "original_code_objects": ORIGINAL_CODE_OBJECTS,
        "total": ORIGINAL_NAME_COUNT,
        "provided": len(PROVIDED),
        "pending": len(missing),
        "pending_bytes": known,
        "pending_bytes_unknown": len(missing) - len(known),
        "pending_bytecode": sum(known.values()),
    }

