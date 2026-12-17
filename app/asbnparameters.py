# -*- coding: utf-8 -*-
"""``/MN`` 指令里公共编号与具名参数的规矩。

对应原文 ``app/core/asbn/parameters.py``（转储 ``core\\asbn\\parameters.pyc`` 13,081 字节、
10 个代码对象）。模块文档串就一句 ``"公共编号和具名参数。"``；上游只取 ``models``（词法模型）、
``_integer``（整数词法）和同包 ``rules`` 里的 ``GROUP_NAMES``（组名表）与 ``rule_data``
（规则表，最终来自 ``resources/asbn/asbn-rules.json``，419 条规则）。原文这个模块按类
``ParametersParser`` 的 8 个方法分工：

===========================================  ==========================================
原文方法（源码行）                           干的事
===========================================  ==========================================
``ls_named_prefix``（第 30 行）              ``LS`` 组的前段：``S``、``L``、可选 ``P``
``ls_named_tail``（第 64 行）                ``LS`` 组的后段：``Q`` 与条件 ``V``
``ls_named_parameters``（第 148 行）         ``LS`` 的整组，前后段串起来
``advanced_standalone``（第 226 行）         ``WIRE_CONTROL`` / ``POWER_CONTROL`` /
                                             ``MINUTE_OUTPUT_RQ`` / ``PRE_LS`` 的独立入口
``index_group_selector``（第 289 行）        ``GP1:`` / ``GP[…]`` 组选取
``index_annotation``（第 365 行）            方括号里的 ``:`` 注释
``common_index_value``（第 412 行）          普通编号：直接整数、``R``/``AR`` 一层间接
``numbered_reference``（第 456 行）          条件里的「整体引用」（``condition.whole_reference``）
===========================================  ==========================================

模块级还有 ``_integer``（第 8 行）和 ``rule_data``（第 26 行）两个数据入口。

**这一层只报原文这个模块自己的话术**：命名字段的先后顺序、「值必须是整数」这类由上一层
``parser_base.py`` 的通用命名单值读取负责（它有自己的原句），这里不重复报；所以
``LS[L=1,S=2,…]`` 这种**顺序**错在面板里不会由本轮这段代码出声——这是取舍，不是漏读。
反过来 ``PR[1,2]`` 这类位置寄存器分量在下标里是合法的，只有条件里的**整体引用**才拦。

原句逐条照抄常量池（下面的 ``M_`` 常量），规则号照抄 ``asbn-rules.json`` 的 ``id``。
``rule_data('constraints')`` 给的数（``direct_maximum`` 32767、``group`` 1–8 等）也原样搬进
``DIRECT_MAXIMUM`` / ``GROUP_MAX`` 这些常量。
"""

import re

import attributes
import asbnparserbase
from asbnmodels import PANEL_LEVELS, panel_level
from asbnvalidation import LINE_NO, PanelProblem, SECTION_RE, physical_lines

__all__ = [
    "RULE_DIRECT_INDEX", "RULE_WHOLE_REF", "RULE_LS", "RULE_LE", "RULE_LP",
    "RULE_PRELS", "RULE_STANDALONE", "RULE_GAS", "RULE_COUNT",
    "PANEL_LEVELS", "DIRECT_MAXIMUM", "INTEGER_MAX", "GROUP_MIN", "GROUP_MAX",
    "CONDITION_LEFT_NAMES", "CONDITION_RIGHT_NAMES", "REFERENCE_NAMES",
    "INDIRECT_NAMES", "NO_ANNOTATION_NAMES", "PLACEHOLDERS", "NAMED_HEADS",
    "CONDITION_HEADS", "LS_NAMES", "LE_FIRST", "LE_MODES", "LE_SECOND", "LE_LAST",
    "LP_FIRST_SEQUENCE", "LP_SECOND_SEQUENCE", "LP_SECOND_HEAD",
    "GAS_HEADS", "GAS_FIRST", "GAS_MARK", "GAS_MARK_SYMBOL", "GAS_MIDDLE",
    "GAS_END", "GAS2_END", "STANDALONE_HEADS", "SINGLE_SCALAR_HEADS",
    "NO_PARAMETER_HEADS", "PRELS_HEAD", "GROUP_WORD_RE",
    "parameters_of", "check_parameters", "problems",
]

# ---------------------------------------------------------------- 规则号（照抄 json 的 id）
RULE_DIRECT_INDEX = "reference.common_direct_index"
RULE_WHOLE_REF = "condition.whole_reference"
RULE_LS = "advanced.ls_named_sequence"
RULE_LE = "advanced.le_configuration_forms"
RULE_LP = "advanced.lp_named_sequence"
RULE_PRELS = "advanced.prels_conditional"
RULE_STANDALONE = "advanced.standalone_forms"
RULE_GAS = "advanced.gas_named_sequence"

#: 原文这个模块带过来的规则号个数（``asbn-rules.json`` 里都是 ``status`` 为
#: ``static_confirmed_partial_scope``、``runtime_verified`` 为 false 的那些）。
RULE_COUNT = 8

# ---------------------------------------------------------------- 原句（常量池逐条照抄）
M_LS_NEEDS_V = u"该 LS 参数组的结束位置需要 V=值。"
M_LS_SPECIAL = u"该 LS 参数组的特殊结束形式暂未完整覆盖。"
M_LE_AT_NEXT = u"LE 的 AT 参数后需要已覆盖的 LOF 或 ST 参数。"
M_LE_ST_COMMA = u"LE 的 ST 参数后多出的逗号须接 SOF=值。"
M_LE_SPECIAL = u"该 LE 参数组的特殊结束形式暂未完整覆盖。"
M_LP_NEEDS_LS = u"LP 的第一参数组后需要 LS 和第二参数组。"
M_PROCESS_CONFIG = u"该过程参数的设备模式、配置与编码效果仍需确认。"
M_GAS_TY_MARK = u"GAS 参数中的 TY 后需要 F/ 标记。"
M_GAS_F_SLASH = u"GAS 参数中的 F 后缺少 / 标记。"
M_GAS2_NEEDS_P = u"该 GAS2 参数组的结束位置需要 P=值。"
M_GAS2_SPECIAL = u"该 GAS2 参数组的特殊结束形式暂未完整覆盖。"
M_ADVANCED_CONFIG = u"该高级指令的应用状态、设备配置和编码结果仍需确认。"
M_GROUP_EMPTY = u"GP 空组掩码的设备含义仍需确认。"
M_GROUP_RANGE = u"附加组号需要不大于 8 的整数，组列表后须结束组选取再读取编号。"
M_GROUP_ZERO = u"运动组编号 0 的内部槽位与设备含义尚未确认。"
M_GROUP_END = u"运动组列表缺少结束的冒号或右方括号。"
M_GROUP_AFTER = u"组选取用 ] 结束后的编号组合与设备含义仍需确认。"
M_GROUP_EXISTS = u"指定的运动组是否存在仍需设备配置确认。"
M_GROUP_ENCODING = u"该组号的数值编码仍需确认。"
M_ANNOTATION_DENIED = u"该编号分支不接受此处的引用注释。"
M_ANNOTATION_LINES = u"该跨行引用注释的原始文本边界暂未完整覆盖。"
M_INDIRECT_BRACKET = u"间接编号需要左方括号 [。"
M_INDIRECT_PLACEHOLDER = u"该间接下标的占位或数值编码仍需确认。"
M_INDIRECT_DOUBLE = u"此处的 R/AR 下标只接受直接整数或占位，不接受再次间接引用。"
M_INDIRECT_SPECIAL = u"该间接下标通过专用编码，实际值仍需官方确认。"
M_INDIRECT_RIGHT = u"间接引用缺少右方括号 ]。"
M_INDIRECT_RUNTIME = u"间接编号的寄存器运行值仍需设备确认。"
M_INDEX_FORM = u"该编号的占位或数值形式仍需确认。"
M_INDEX_KIND = u"此处需要直接整数编号或已覆盖的 R/AR 间接引用。"
M_INTEGER_RANGE = u"该编号超出已覆盖的整数词法范围。"
M_MAXIMUM_PREFIX = u"直接编号不能超过解析上限 "
M_MAXIMUM_SUFFIX = u"。"
M_NO_LIMIT = u"该编号没有普通引用的上限检查，专用编码结果仍需官方确认。"
M_WHOLE_PREFIX = u"此处需要 "
M_WHOLE_NAME_SEPARATOR = u"/"
M_WHOLE_SUFFIX = u" 的整体引用。"
M_WHOLE_BRACKET = u"引用名称后缺少左方括号 [。"
M_WHOLE_COMPONENT = u"整体引用不接受分量或多余编号。"
M_WHOLE_RIGHT = u"整体引用缺少右方括号 ]，不能使用分量或运算式。"

# ---------------------------------------------------------------- 判据里的数字与集合
#: ``reference.common_direct_index.constraints.parser_max``：直接整数下标的上限。
#: 原文的 ``remaining`` 里写明「这个上限不等于设备实际寄存器数量」。
DIRECT_MAXIMUM = 32767

#: 整数词法上限（与 ``positions`` 里同一个数，常量池 2147483500）。
INTEGER_MAX = 2147483647

#: ``index_group_selector``：附加组号 0–8，0 只记提示。
GROUP_MIN = 0
GROUP_MAX = 8
#: ``index_group_selector`` / ``common_index_value`` 里整数字形的长度上限。
INTEGER_DIGITS = 39

#: ``condition.whole_reference.constraints.numeric_left_names``。
CONDITION_LEFT_NAMES = frozenset((u"R", u"AR", u"SR", u"AI", u"AO", u"GI", u"GO"))
#: ``condition.whole_reference.constraints.numeric_right_names``。
CONDITION_RIGHT_NAMES = frozenset((u"R", u"AR", u"SR"))

#: 这一层认得的寄存器/信号名（``common_index_value`` 的调用方传名字进来，原文按名字族
#: 决定后面读不读方括号，这里用一张表代替）。
REFERENCE_NAMES = frozenset((
    u"R", u"AR", u"SR", u"PR", u"VR", u"AI", u"AO", u"GI", u"GO", u"DI", u"DO",
    u"RI", u"RO", u"UI", u"UO", u"SI", u"SO", u"WI", u"WO", u"WS", u"WA", u"WSI",
))

#: 间接编号只认 ``R``/``AR``（``constraints`` 里只列这两种，且只允许一层）。
INDIRECT_NAMES = frozenset((u"R", u"AR"))

#: ``argument_register_annotation_allowed: false``：AR 不接受注释回退。
NO_ANNOTATION_NAMES = frozenset((u"AR",))

#: ``*`` 占位（原文 lexer 的星号 token）。
PLACEHOLDERS = (u"*", u"...")

#: 走命名字段序列的指令头（原文 ``advanced_standalone`` 的分派表 + ``LS``/``LE``/``LP``）。
NAMED_HEADS = frozenset((
    u"LS", u"LE", u"LP", u"PRE_LS", u"GAS", u"GAS1", u"GAS2",
    u"WIRE_CONTROL", u"POWER_CONTROL", u"MINUTE_OUTPUT_RQ",
))

#: 简单条件的语句头：这些语句里的编号走 ``numbered_reference``（整体引用）。
CONDITION_HEADS = frozenset((u"WAIT", u"IF", u"SKIP"))

LS_NAMES = (u"S", u"L", u"P", u"Q", u"V")
LE_FIRST = u"AT"
LE_MODES = (u"LOF", u"ST")
LE_SECOND = u"ST"
LE_LAST = u"SOF"

#: ``advanced.lp_named_sequence.constraints.first_sequence``（``?`` 是可省）。
LP_FIRST_SEQUENCE = (u"S", u"L", u"P?", u"Q", u"I", u"J", u"K", u"H?", u"R")
#: ``…second_sequence``：第二组是内部那个 ``LS``。
LP_SECOND_SEQUENCE = (u"S", u"L", u"P?", u"Q", u"V?")
LP_SECOND_HEAD = u"LS"

GAS_HEADS = (u"GAS", u"GAS1", u"GAS2")
GAS_FIRST = u"TY"
GAS_MARK = u"F"
GAS_MARK_SYMBOL = u"/"
GAS_MIDDLE = u"P"
GAS_END = u"TM"
GAS2_END = u"P"

STANDALONE_HEADS = (u"WIRE_CONTROL", u"POWER_CONTROL", u"MINUTE_OUTPUT_RQ")
SINGLE_SCALAR_HEADS = (u"POWER_CONTROL",)
NO_PARAMETER_HEADS = (u"MINUTE_OUTPUT_RQ",)
PRELS_HEAD = u"PRE_LS"

#: 组选取的两种写法：``GP1``（带号）与 ``GP[1,2]``（带表）。
GROUP_WORD_RE = re.compile(r"^GP(\d*)$")

#: 原文等级到面板等级的译法只在 ``asbnmodels`` 里写一份（第 118 轮起）。


# ---------------------------------------------------------------- 词法
class Token(object):
    """一个词法单位：``kind`` 是种类，``text`` 是原文，``line``/``column`` 是位置。"""

    __slots__ = ("kind", "text", "line", "column")

    def __init__(self, kind, text, line, column):
        self.kind = kind
        self.text = text
        self.line = line
        self.column = column

    def __repr__(self):
        return "Token(%s %r @%d:%d)" % (self.kind, self.text, self.line, self.column)


def instruction_lines(content):
    """``(行号, 去掉 LS 行号后的正文)``，只出 ``/MN`` 段里的行。

    ``/MN`` 到下一个段标记（通常是 ``/POS``）之间是指令区。原文的 lexer 拿到的本来就是
    没有行号的源文，剥 ``   12:  `` 那种前缀是复刻这边的等价物。
    """
    in_motion = False
    for number, text in physical_lines(content):
        body = text
        match = LINE_NO.match(body)
        if match:
            body = match.group(1)
        marker = SECTION_RE.match(body)
        if marker:
            in_motion = marker.group(1) == "/MN"
            continue
        if in_motion:
            yield number, body


def tokenize(content):
    """把 ``/MN`` 段的正文切成 ``Token`` 列表。

    原文用整套 lexer；这里够用的最小集合：字母词（带 ``_`` 与 ``.``）、整数、浮点、
    ``-``、单引号文本、星号串、以及 ``[ ] { } , : ; = /`` 这几个符号。其余字符当
    ``other`` 交出去——这一层不靠它们判错。
    """
    tokens = []
    for number, text in instruction_lines(content):
        index = 0
        size = len(text)
        while index < size:
            char = text[index]
            if char in " \t\f\v":
                index += 1
                continue
            start = index
            if char == "'":
                index += 1
                while index < size and text[index] != "'":
                    index += 1
                inner = text[start + 1:index]
                if index < size:
                    index += 1
                    tokens.append(Token("string", inner, number, start))
                else:
                    tokens.append(Token("open_string", inner, number, start))
                continue
            if char.isalpha() or char == "_":
                index += 1
                while index < size and (text[index].isalnum() or text[index] in "_."):
                    index += 1
                tokens.append(Token("word", text[start:index], number, start))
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
                                    text[start:index], number, start))
                continue
            if char == "-":
                index += 1
                tokens.append(Token("minus", char, number, start))
                continue
            if char == "*":
                index += 1
                while index < size and text[index] == "*":
                    index += 1
                tokens.append(Token("stars", text[start:index], number, start))
                continue
            if char == ".":
                # 第 203 轮：`.131` 这种「没有整数部分的浮点」控制器就是这么写的
                # （`P = .131 deg`、`R = -1.551 deg`）。原来只有「数字开头」才算数，
                # 于是这里的点被当成单个 `.` 交出去，位置值那一关就报
                # 「此位置值需要浮点数」。
                if index + 1 < size and text[index + 1].isdigit():
                    index += 1
                    while index < size and text[index].isdigit():
                        index += 1
                    tokens.append(Token("float", text[start:index], number, start))
                    continue
                # 原文的占位符是三连点「...」（common_index_value 里拿来比对的常量）。
                index += 1
                while index < size and text[index] == ".":
                    index += 1
                tokens.append(Token("ellipsis", text[start:index], number, start))
                continue
            if char in "[]{},:;=/":
                index += 1
                tokens.append(Token("symbol", char, number, start))
                continue
            index += 1
            tokens.append(Token("other", char, number, start))
    return tokens


# ---------------------------------------------------------------- 解析与报告
class _Parser(asbnparserbase.Cursor):
    """跟着 token 走的一个小游标；报告都落在 ``self.output``。

    第 116 轮起 ``more`` / ``peek`` / ``take`` / ``word`` 这四件直接用
    ``asbnparserbase.Cursor`` 那一份，与另外五支解析器共用一处实现；这一支只留
    ``at_symbol`` / ``skip_group`` / ``report`` / ``once`` 这些本模块自己的活儿。
    借的是复刻侧的桥 —— 原文 ``parameters.py`` 并不依赖 ``parser_base``。
    """

    def __init__(self, tokens, group_mask=None):
        asbnparserbase.Cursor.__init__(self, tokens)
        self.output = []
        self.group_mask = group_mask
        self.head = None
        self.condition_references = 0
        self._said = set()
        self._once = set()

    # -- 游标：more / peek / take / word 都在 asbnparserbase.Cursor 上 ---------
    def at_symbol(self, text):
        token = self.peek()
        return token is not None and token.kind == "symbol" and token.text == text

    def skip_group(self):
        """吃掉一个 ``[ … ]``（含方括号）；找不到右括号就吃到语句末尾。"""
        while self.more():
            token = self.take()
            if token.kind == "symbol" and token.text == "]":
                return True
            if token.kind == "symbol" and token.text == ";":
                self.index -= 1
                return False
        return False

    # -- 报告 ------------------------------------------------------------
    def report(self, level, message, rule, token, length=1):
        anchor = token or (self.tokens[-1] if self.tokens else None)
        line = anchor.line if anchor is not None else 1
        column = anchor.column if anchor is not None else 0
        key = (rule, line, column, message)
        if key in self._said:
            return
        self._said.add(key)
        self.output.append(_problem(level, line, column, length, message, rule))

    def once(self, level, message, rule, token, length=1):
        """整个文件只报一次的话（组掩码、间接值这些「取决于设备」的提示）。"""
        key = (rule, message)
        if key in self._once:
            return
        self._once.add(key)
        self.report(level, message, rule, token, length)


def _problem(level, line, column, length, message, rule):
    """原文 ``emit`` 的等价物：直接出面板要的形状（等级中文、列号 1 起）。"""
    return PanelProblem(panel_level(level), int(line), int(column) + 1,
                        max(1, int(length or 1)), message, rule)


# ---------------------------------------------------------------- 小组件
def _maximum_message():
    return M_MAXIMUM_PREFIX + str(DIRECT_MAXIMUM) + M_MAXIMUM_SUFFIX


def _integer_token(parser, token, rule):
    """整数 token 的两道闸：原文按**字形长度 39** 和 2147483647 两条常量判。"""
    if len(token.text) > INTEGER_DIGITS:
        parser.report("error", M_INTEGER_RANGE, rule, token, len(token.text))
        return None
    value = int(token.text)
    if value > INTEGER_MAX:
        parser.report("error", M_INTEGER_RANGE, rule, token, len(token.text))
        return None
    return value


def _whole_message(names):
    return M_WHOLE_PREFIX + M_WHOLE_NAME_SEPARATOR.join(names) + M_WHOLE_SUFFIX


def _group_enabled(mask, number):
    """组掩码里第 ``number`` 组开没开；没有掩码回 ``None``。

    掩码有两种形状：``attributes.values_of`` 给的 ``(1, None, None, None, None)`` 元组，
    以及 ``DEFAULT_GROUP`` 原文里的 ``1,*,*,*,*`` 字符串。
    """
    if not mask:
        return None
    if isinstance(mask, (tuple, list)):
        if number < 1 or number > len(mask):
            return False
        return mask[number - 1] is not None
    parts = [part.strip() for part in str(mask).replace(u"，", u",").split(u",")]
    if number < 1 or number > len(parts):
        return False
    return parts[number - 1] not in (u"", u"0")


def _value(parser):
    """读一个命名字段等号右边：``(种类, 直接整数下标或 None)``。"""
    token = parser.peek()
    if token is None:
        return "none", None
    if token.kind in ("integer", "float"):
        parser.take()
        return token.kind, None
    if token.kind in ("stars", "ellipsis"):
        parser.take()
        return "stars", None
    if token.kind == "minus":
        parser.take()
        return _value(parser)
    if token.kind == "word":
        parser.take()
        word = token.text.upper()
        number = None
        if word in REFERENCE_NAMES and parser.at_symbol("["):
            parser.take()
            inner = parser.peek()
            if inner is not None and inner.kind == "integer":
                number = int(inner.text)
                parser.take()
            _skip_to_close(parser)
            return "reference", number
        return "word", None
    if token.kind == "symbol" and token.text in ("]", ","):
        return "none", None
    parser.take()
    return "other", None


def _skip_to_close(parser):
    while parser.more():
        token = parser.take()
        if token.kind == "symbol" and token.text == "]":
            return True
        if token.kind == "symbol" and token.text == ";":
            parser.index -= 1
            return False
    return False


def _fields(parser):
    """读 ``[ 名=值 , 名=值 … ]``：返回 ``(字段表, 收尾状态, 末尾逗号, 起始 token)``。"""
    start = parser.peek()
    fields = []
    trailing = False
    closed = False
    if not parser.at_symbol("["):
        return fields, False, False, start
    parser.take()
    while parser.more():
        token = parser.peek()
        if token.kind == "symbol" and token.text == "]":
            parser.take()
            closed = True
            break
        if token.kind == "symbol" and token.text == ";":
            break
        if token.kind == "symbol" and token.text == ",":
            trailing = True
            parser.take()
            continue
        trailing = False
        if token.kind == "word":
            name_token = parser.take()
            kind = "none"
            number = None
            if parser.at_symbol("="):
                parser.take()
                kind, number = _value(parser)
            fields.append({"name": name_token.text.upper(), "token": name_token,
                           "kind": kind, "index": number})
            continue
        parser.take()
    return fields, closed, trailing, start


# ---------------------------------------------------------------- LS / LE / LP
def _ls(parser, need_value=True, warn=True):
    """``LS`` 的整组：``S``、``L``、可选 ``P``、``Q``、条件 ``V``。

    ``need_value`` 为真时（``LS`` 单独出现）读不到 ``V`` 就报「结束位置需要 V=值」；
    为假时（``LP`` 内部那个 ``LS``）``V`` 可省，这是 ``lp_named_sequence`` 的
    ``second_sequence``。
    """
    parser.take()
    fields, closed, trailing, start = _fields(parser)
    names = [item["name"] for item in fields if item["name"] in LS_NAMES]
    odd = [item["name"] for item in fields if item["name"] not in LS_NAMES]
    anchor = fields[-1]["token"] if fields else start
    for item in fields:
        if item["kind"] == "reference" and item["index"] is not None:
            if int(item["index"]) > DIRECT_MAXIMUM:
                # 命名字段的值不受普通引用的 32767 上限约束（ordinary_register_max_applicable false）。
                parser.report("unknown", M_NO_LIMIT, RULE_LS, item["token"], 1)
    if not closed or trailing or odd:
        parser.report("unknown", M_LS_SPECIAL, RULE_LS, anchor, 1)
    elif need_value and "V" not in names and "Q" in names:
        parser.report("error", M_LS_NEEDS_V, RULE_LS, anchor, 1)
    if warn:
        parser.report("unknown", M_PROCESS_CONFIG, RULE_LS, start, 1)


def _le(parser):
    """``LE`` 的配置形态：首字段 ``AT``，随后 ``LOF``（模式14）或 ``ST``（可选 ``SOF``）。"""
    parser.take()
    fields, closed, trailing, start = _fields(parser)
    names = [item["name"] for item in fields]
    anchor = fields[-1]["token"] if fields else start
    if names:
        if names[0] != LE_FIRST:
            parser.report("error", M_LE_AT_NEXT, RULE_LE, fields[0]["token"], 1)
        elif len(names) > 1 and names[1] not in LE_MODES:
            parser.report("error", M_LE_AT_NEXT, RULE_LE, fields[1]["token"], 1)
        elif len(names) > 2 and names[1] == LE_SECOND and names[2] != LE_LAST:
            parser.report("unknown", M_LE_SPECIAL, RULE_LE, fields[2]["token"], 1)
    if not closed:
        parser.report("unknown", M_LE_SPECIAL, RULE_LE, anchor, 1)
    elif trailing:
        if LE_SECOND in names and LE_LAST not in names:
            parser.report("error", M_LE_ST_COMMA, RULE_LE, anchor, 1)
        else:
            parser.report("unknown", M_LE_SPECIAL, RULE_LE, anchor, 1)
    parser.report("unknown", M_PROCESS_CONFIG, RULE_LE, start, 1)


def _lp(parser):
    """``LP``：第一组读完后必须跟 ``LS`` 和第二组。"""
    parser.take()
    fields, closed, trailing, start = _fields(parser)
    anchor = fields[-1]["token"] if fields else start
    if trailing and closed:
        parser.report("unknown", M_LS_SPECIAL, RULE_LP, anchor, 1)
    token = parser.peek()
    after = parser.peek(1)
    if (closed and not trailing and token is not None and token.kind == "word"
            and token.text.upper() == LP_SECOND_HEAD and after is not None
            and after.kind == "symbol" and after.text == "["):
        _ls(parser, need_value=False, warn=False)
    else:
        parser.report("error", M_LP_NEEDS_LS, RULE_LP, anchor, 1)
        if not closed:
            parser.skip_group()
    parser.report("unknown", M_PROCESS_CONFIG, RULE_LP, start, 1)


# ---------------------------------------------------------------- GAS / 独立入口
def _gas(parser, head):
    """``GAS``/``GAS1``：``TY`` → 强制 ``F/`` → 可选 ``P`` → ``TM``；``GAS2``：``F/`` 后可选 ``P`` 收尾。"""
    token = parser.take()
    if not parser.at_symbol("["):
        parser.report("unknown", M_ADVANCED_CONFIG, RULE_GAS, token, len(token.text))
        return
    parser.take()
    if parser.word() == GAS_FIRST:
        parser.take()
        if parser.at_symbol("="):
            parser.take()
            _value(parser)
    if parser.at_symbol(","):
        parser.take()
    if parser.word() == GAS_MARK:
        parser.take()
        if parser.at_symbol(GAS_MARK_SYMBOL):
            parser.take()
        else:
            parser.report("error", M_GAS_F_SLASH, RULE_GAS, token, len(token.text))
            parser.skip_group()
            parser.report("unknown", M_ADVANCED_CONFIG, RULE_GAS, token, len(token.text))
            return
    else:
        parser.report("error", M_GAS_TY_MARK, RULE_GAS, token, len(token.text))
        parser.skip_group()
        parser.report("unknown", M_ADVANCED_CONFIG, RULE_GAS, token, len(token.text))
        return
    if parser.at_symbol(","):
        parser.take()
    if head == "GAS2":
        if parser.at_symbol("]"):
            parser.report("error", M_GAS2_NEEDS_P, RULE_GAS, token, len(token.text))
            parser.take()
        elif parser.word() == GAS2_END:
            parser.take()
            if parser.at_symbol("="):
                parser.take()
                _value(parser)
            if not parser.at_symbol("]"):
                parser.report("unknown", M_GAS2_SPECIAL, RULE_GAS, token, len(token.text))
                parser.skip_group()
            else:
                parser.take()
        else:
            parser.report("unknown", M_GAS2_SPECIAL, RULE_GAS, token, len(token.text))
            parser.skip_group()
    else:
        if parser.word() == GAS_MIDDLE:
            parser.take()
            if parser.at_symbol("="):
                parser.take()
                _value(parser)
            if parser.at_symbol(","):
                parser.take()
        if parser.word() == GAS_END:
            parser.take()
            if parser.at_symbol("="):
                parser.take()
                _value(parser)
            if not parser.at_symbol("]"):
                parser.skip_group()
            else:
                parser.take()
        else:
            parser.skip_group()
    parser.report("unknown", M_ADVANCED_CONFIG, RULE_GAS, token, len(token.text))


def _standalone(parser, head):
    """``WIRE_CONTROL``：``[TY=值,SP=值]``；``POWER_CONTROL``：单值；``MINUTE_OUTPUT_RQ``：无参数。"""
    token = parser.take()
    if head in NO_PARAMETER_HEADS:
        if parser.at_symbol("["):
            parser.skip_group()
    elif not parser.at_symbol("["):
        pass
    elif head in SINGLE_SCALAR_HEADS:
        parser.skip_group()
    else:
        _fields(parser)
    parser.report("unknown", M_ADVANCED_CONFIG, RULE_STANDALONE, token, len(token.text))


def _prels(parser):
    """``PRE_LS``：要么没有参数，要么只有一个 ``[CH=值]``；读不读 ``CH`` 取决于设备配置。"""
    token = parser.take()
    if parser.at_symbol("["):
        parser.skip_group()
    parser.report("unknown", M_ADVANCED_CONFIG, RULE_PRELS, token, len(token.text))


# ---------------------------------------------------------------- 组选取与编号
def _group_selector(parser):
    """``index_group_selector``：``GP1:`` 或 ``GP[1,2]:``，读完后才是真正的编号。"""
    token = parser.take()
    word = token.text.upper()
    match = GROUP_WORD_RE.match(word)
    numbers = []
    if match and match.group(1):
        numbers.append(int(match.group(1)))
        parser.report("unknown", M_GROUP_ENCODING, RULE_DIRECT_INDEX, token, len(token.text))
        if parser.at_symbol(":"):
            parser.take()
        else:
            parser.report("error", M_GROUP_END, RULE_DIRECT_INDEX, token, len(token.text))
    elif parser.at_symbol("["):
        parser.take()
        empty = True
        closed = False
        while parser.more():
            current = parser.peek()
            if current.kind == "symbol" and current.text == "]":
                parser.take()
                closed = True
                break
            if current.kind == "symbol" and current.text == ";":
                break
            if current.kind == "integer":
                numbers.append(int(current.text))
                empty = False
                parser.take()
                continue
            parser.take()
        if empty:
            parser.report("unknown", M_GROUP_EMPTY, RULE_DIRECT_INDEX, token, len(token.text))
        if not closed:
            parser.report("error", M_GROUP_END, RULE_DIRECT_INDEX, token, len(token.text))
        else:
            parser.report("unknown", M_GROUP_AFTER, RULE_DIRECT_INDEX, token, len(token.text))
            parser.once("warning", M_GROUP_EXISTS, RULE_DIRECT_INDEX, token, len(token.text))
            if parser.at_symbol(":"):
                parser.take()
            else:
                parser.report("error", M_GROUP_END, RULE_DIRECT_INDEX, token, len(token.text))
    else:
        parser.report("unknown", M_GROUP_EMPTY, RULE_DIRECT_INDEX, token, len(token.text))
        if parser.at_symbol(":"):
            parser.take()
    for number in numbers:
        if number > GROUP_MAX:
            parser.report("error", M_GROUP_RANGE, RULE_DIRECT_INDEX, token, len(token.text))
        elif number == GROUP_MIN:
            parser.report("unknown", M_GROUP_ZERO, RULE_DIRECT_INDEX, token, len(token.text))
        elif _group_enabled(parser.group_mask, number) is False:
            parser.once("unknown", M_GROUP_EXISTS, RULE_DIRECT_INDEX, token, len(token.text))


def _annotation(parser, name, whole, rule, token):
    """方括号里的 ``:`` 注释；``AR`` 不接受（``argument_register_annotation_allowed``）。"""
    if name in NO_ANNOTATION_NAMES:
        parser.report("error", M_ANNOTATION_DENIED, rule, token, 1)
    closed = False
    while parser.more():
        current = parser.peek()
        if current.kind == "symbol" and current.text == "]":
            parser.take()
            closed = True
            break
        if current.kind == "symbol" and current.text == ";":
            break
        parser.take()
    if not closed:
        parser.report("unknown", M_ANNOTATION_LINES, rule, token, 1)


def _close_indirect(parser, rule, token):
    while parser.more():
        current = parser.peek()
        if current.kind == "symbol" and current.text == "]":
            parser.take()
            return True
        if current.kind == "symbol" and current.text in (",", ";"):
            break
        parser.take()
    parser.report("error", M_INDIRECT_RIGHT, rule, token, len(token.text))
    return False


def _tail(parser, name, whole, rule, token):
    """下标后面：``]`` 收尾、``:`` 注释、``,`` 分量（只有整体引用才拦）。"""
    while parser.more():
        current = parser.peek()
        if current.kind == "symbol" and current.text == "]":
            parser.take()
            return
        if current.kind == "symbol" and current.text == ";":
            return
        if current.kind == "symbol" and current.text == ":":
            parser.take()
            _annotation(parser, name, whole, rule, current)
            return
        if current.kind == "symbol" and current.text == ",":
            if whole:
                parser.report("error", M_WHOLE_COMPONENT, rule, current, 1)
            parser.skip_group()
            return
        if whole:
            parser.report("error", M_WHOLE_RIGHT, rule, token, 1)
        return
    if whole:
        parser.report("error", M_WHOLE_RIGHT, rule, token, 1)


def _indirect(parser, name, whole, rule):
    """``R[R[1]]`` 这种一层间接：只许直接整数或占位，不许再来一层。"""
    outer = parser.take()
    if not parser.at_symbol("["):
        parser.report("error", M_INDIRECT_BRACKET, rule, outer, len(outer.text))
        return
    parser.take()
    current = parser.peek()
    after = parser.peek(1)
    if (current is not None and current.kind == "word"
            and current.text.upper() in REFERENCE_NAMES
            and after is not None and after.kind == "symbol" and after.text == "["):
        parser.report("error", M_INDIRECT_DOUBLE, rule, current, len(current.text))
        parser.skip_group()
        _close_indirect(parser, rule, outer)
        _tail(parser, name, whole, rule, outer)
        return
    if current is not None and current.kind == "integer":
        value = _integer_token(parser, current, rule)
        parser.take()
        if value is not None and value > DIRECT_MAXIMUM:
            parser.report("error", _maximum_message(), rule, current, len(current.text))
        if name in NO_ANNOTATION_NAMES:
            # AR 的间接下标走专用编码，实际值原文也没敢定。
            parser.report("unknown", M_INDIRECT_SPECIAL, rule, outer, len(outer.text))
        else:
            parser.report("unknown", M_INDIRECT_RUNTIME, rule, outer, len(outer.text))
    elif current is not None and current.kind in ("stars", "ellipsis"):
        parser.take()
        parser.report("unknown", M_INDIRECT_PLACEHOLDER, rule, current, len(current.text))
    elif current is not None and current.kind == "symbol" and current.text == ":":
        parser.take()
        _annotation(parser, name, whole, rule, current)
    _close_indirect(parser, rule, outer)
    _tail(parser, name, whole, rule, outer)


def _index(parser, name, whole, rule, token):
    """方括号里第一个位置上的编号：组选取、直接整数、间接引用、占位。"""
    word = parser.word() or u""
    ahead = parser.peek(1)
    if GROUP_WORD_RE.match(word):
        if word != u"GP":
            _group_selector(parser)
        elif ahead is not None and ahead.kind == "symbol" and ahead.text in ("[", ":"):
            _group_selector(parser)
    current = parser.peek()
    if current is None:
        return
    if current.kind == "integer":
        value = _integer_token(parser, current, rule)
        parser.take()
        if value is not None and value > DIRECT_MAXIMUM:
            parser.report("error", _maximum_message(), rule, current, len(current.text))
        _tail(parser, name, whole, rule, current)
        return
    if current.kind == "float":
        # 下标位置上出现浮点属于上层词法的事，这里只提示形式没确认。
        parser.take()
        parser.report("unknown", M_INDEX_FORM, rule, current, len(current.text))
        _tail(parser, name, whole, rule, current)
        return
    if current.kind in ("stars", "ellipsis"):
        parser.take()
        message = M_INDIRECT_PLACEHOLDER if name in INDIRECT_NAMES else M_INDEX_FORM
        parser.report("unknown", message, rule, current, len(current.text))
        _tail(parser, name, whole, rule, current)
        return
    if current.kind == "minus":
        parser.take()
        _tail(parser, name, whole, rule, current)
        return
    if (current.kind == "word" and current.text.upper() in INDIRECT_NAMES
            and parser.peek(1) is not None and parser.peek(1).kind == "symbol"
            and parser.peek(1).text == "["):
        _indirect(parser, name, whole, rule)
        return
    if current.kind == "word":
        parser.take()
        if name in INDIRECT_NAMES:
            # AR[R] 这种：原文不当错，只说「形式仍需确认」。
            parser.report("unknown", M_INDEX_FORM, rule, current, len(current.text))
        elif whole:
            names = (CONDITION_LEFT_NAMES if parser.condition_references == 0
                     else CONDITION_RIGHT_NAMES)
            parser.report("error", _whole_message(sorted(names)[:3]), rule, current,
                          len(current.text))
        else:
            parser.report("error", M_INDEX_KIND, rule, current, len(current.text))
        _tail(parser, name, whole, rule, current)
        return
    parser.take()
    if whole:
        parser.report("error", M_WHOLE_RIGHT, rule, token, len(token.text))


def _reference(parser, name, whole):
    """一个寄存器/信号引用：名字 + ``[ 编号 ]``。"""
    token = parser.take()
    rule = RULE_WHOLE_REF if whole else RULE_DIRECT_INDEX
    if not parser.at_symbol("["):
        if whole:
            parser.report("error", M_WHOLE_BRACKET, rule, token, len(token.text))
        return
    parser.take()
    if whole:
        parser.condition_references += 1
    _index(parser, name, whole, rule, token)


# ---------------------------------------------------------------- 一条语句一条语句走
def _statement(parser):
    """走到一个 ``;`` 为止，路上按名字分派。每转一圈保证至少吃掉一个 token。"""
    while parser.more():
        mark = parser.index
        current = parser.peek()
        if current.kind == "symbol" and current.text == ";":
            parser.take()
            parser.head = None
            parser.condition_references = 0
            continue
        if parser.head is None and current.kind == "word":
            parser.head = current.text.upper()
        if current.kind == "word":
            word = current.text.upper()
            after = parser.peek(1)
            if word in NAMED_HEADS:
                if word == PRELS_HEAD:
                    _prels(parser)
                elif word in GAS_HEADS:
                    _gas(parser, word)
                elif word == "LS":
                    _ls(parser)
                elif word == "LE":
                    _le(parser)
                elif word == "LP":
                    _lp(parser)
                else:
                    _standalone(parser, word)
            elif GROUP_WORD_RE.match(word) and (
                    word != u"GP" or (after is not None and after.kind == "symbol"
                                      and after.text in ("[", ":"))):
                _group_selector(parser)
            elif word in REFERENCE_NAMES and after is not None \
                    and after.kind == "symbol" and after.text == "[":
                _reference(parser, word, parser.head in CONDITION_HEADS)
        if parser.index == mark:
            parser.take()


# ---------------------------------------------------------------- 对外入口
def parameters_of(content):
    """只给「这个文件里出现了哪些高级命名参数头」：``(头, 行号)`` 列表。"""
    found = []
    for token in tokenize(content):
        if token.kind == "word" and token.text.upper() in NAMED_HEADS:
            found.append((token.text.upper(), token.line))
    return found


def check_parameters(content, filename=None):
    """把 ``/MN`` 段走一遍，返回面板要的问题列表。

    ``filename`` 与原文一样备着（原文的 ``ParametersParser`` 也吃它），这一层用不上。
    """
    tokens = tokenize(content)
    if not tokens:
        return []
    values = attributes.values_of(content)
    parser = _Parser(tokens, values.get("DEFAULT_GROUP"))
    while parser.more():
        mark = parser.index
        _statement(parser)
        if parser.index == mark:
            parser.take()
    return parser.output


def problems(content, filename=None):
    """给 ``代码问题`` 面板用的名字，与骨架层、``positions`` 那个模块保持一致。"""
    return check_parameters(content, filename)
