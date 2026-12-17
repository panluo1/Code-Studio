# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/motion.py`` 的复刻：运动语句的位置、速度、终止方式。

原文这一支是 ``_StatementParser`` 的一个混入（mixin，只负责一类语句的语法），
只管「运动这一族语句长什么样」，不自己扫全文。复刻照这一层搬，接法是这一处：

    app/validator.py 里 ``asbnmotion.problems(content)`` 的结果并进同一个
    ``problems`` 列表 → 通向窗口下方的「代码问题」面板。

原文体量（``_study/py/PYZ.pyz.modules/app/core/asbn/motion.pyc`` 实测）：

* 文件 27,706 字节，pyc 头 ``cb 0d 0d 0a``（CPython 3.12），14 个 code 对象；
* 模块文档串 ``运动位置、速度、终止方式与公共参数。``；
* 导入 ``Decimal``、``Token``、``_integer``、``rule_data`` 四个名字；
* 类 ``MotionParser`` 在源文件第 14 行，11 个方法 + 1 个生成器。

复刻与原文的区别（都记在 :data:`NARROWED` 里，一条不少）：

* 原文 ``emit(等级, 话术, 规则, 词)`` / ``report(...)`` / ``reject(...)`` 三个出口，
  复刻收成一个 ``report(等级, 话术, 规则, 词)``；原文 ``reject`` 报完不打断流程，
  所以复刻这里也只用 ``report("error", ...)``，绝不改成「报一条就丢一个词」。
* 原文 ``unknown(...)``（「仍需确认」的旁注）不进面板，复刻同样只记旁注。
* ``finish`` / ``reference`` / ``reference_annotation`` / ``motion_modifier_heads`` /
  ``motion_modifiers`` 这些方法属于**别的**模块（parser_base、motion_options），
  这个文件只按原文的调用方式提供一个最小桥；桥的实现和原文不同时都列进 NARROWED。
"""

import contextlib

import asbnlexer
from asbnapplications import _Parser, _Stop
from asbnmodels import _integer
from asbnresources import rule_data


# ---------------------------------------------------------------- 原文账目
#: 原文模块在包里的路径（PYZ 里同名同路径）。
ORIGINAL_MODULE = "app/core/asbn/motion.py"

#: ``motion.pyc`` 的字节数（``_pm175.py`` 与 ``_cut175.py`` 一致）。
ORIGINAL_BYTES = 27706

#: pyc 头四个字节：``cb 0d 0d 0a`` = CPython 3.12 的 magic。
ORIGINAL_PYC_MAGIC = "cb0d0d0a"

#: 打包用的 Python 版本。
ORIGINAL_PYTHON = "3.12"

#: 模块文档串（常量池第 0 条，逐字）。
ORIGINAL_DOCSTRING = "运动位置、速度、终止方式与公共参数。"

#: 模块级 import 的四个名字（三个 from-import 组 + Decimal）。
ORIGINAL_IMPORTS = ("Decimal", "Token", "_integer", "rule_data")

#: code 对象总数。
ORIGINAL_CODE_OBJECTS = 14

#: 模块本体在源文件第 1 行、类体在第 14 行。
MODULE_LINE = 1
CLASS_NAME = "MotionParser"
CLASS_LINE = 14

#: 14 个 code 对象：限定名 / 源文件首行 / 字节数 / 位置参数个数 / 关键字专用参数个数。
METHOD_TABLE = (
    ("<module>", 1, 76, 0, 0),
    (CLASS_NAME, 14, 98, 0, 0),
    ("MotionParser.motion", 15, 1038, 1, 1),
    ("MotionParser.motion_pr_capacity", 48, 604, 2, 0),
    ("MotionParser.motion_pr_capacity.<locals>.<genexpr>", 59, 86, 1, 0),
    ("MotionParser.motion_termination", 65, 938, 2, 0),
    ("MotionParser.motion_circular_middle", 98, 1850, 1, 0),
    ("MotionParser.motion_speed", 148, 2798, 2, 0),
    ("MotionParser.multigroup_motion", 233, 1106, 1, 0),
    ("MotionParser.motion_literal", 267, 254, 3, 0),
    ("MotionParser.motion_direct_reference", 277, 786, 4, 2),
    ("MotionParser.motion_whole_reference", 300, 1076, 3, 0),
    ("MotionParser.motion_skip", 329, 496, 1, 0),
    ("MotionParser.motion_advanced_parameter", 344, 990, 4, 0),
)

#: 名字 → 字节数，方便自检逐条核。
METHOD_BYTES = dict((row[0], row[2]) for row in METHOD_TABLE)


# ---------------------------------------------------------------- 规则号
#: 下面 19 个规则号全部逐字出自 ``motion.pyc`` 的常量池。
RULE_BASIC_ORDER = "motion.basic_order"
RULE_A_S_SINGLE_POSITION = "motion.a_s_single_position"
RULE_CIRCULAR_POSITIONS = "motion.circular_positions"
RULE_PR_DEVICE_CAPACITY = "position.pr_device_capacity"
RULE_CNT_LITERAL = "motion.cnt_literal"
RULE_CNT_REGISTER = "motion.cnt_register"
RULE_CD_CR = "motion.cd_cr"
RULE_CIRCULAR_MIDDLE = "motion.circular_middle_offset"
RULE_INTEGER_SPEED = "motion.integer_speed_encoding"
RULE_SPEED_REGISTER = "motion.speed_register_source"
RULE_SPECIAL_SPEED = "motion.special_speed_mode"
RULE_JOINT_UNITS = "motion.joint_speed_units"
RULE_LINEAR_UNITS = "motion.linear_speed_units"
RULE_PERCENT_SPEED = "motion.literal_percent_speed"
RULE_FLOAT_SPEED = "motion.floating_speed_conversion"
RULE_MULTIGROUP_SEGMENTS = "motion.multigroup_segments"
RULE_MULTIGROUP_MASK = "motion.multigroup_mask"
RULE_MULTIGROUP_HEAD = "motion.multigroup_head"
RULE_SKIP_TARGET = "motion.skip_target"

#: 19 个，一个不多一个不少（自检按这个数核）。
RULES = (
    RULE_BASIC_ORDER,
    RULE_A_S_SINGLE_POSITION,
    RULE_CIRCULAR_POSITIONS,
    RULE_PR_DEVICE_CAPACITY,
    RULE_CNT_LITERAL,
    RULE_CNT_REGISTER,
    RULE_CD_CR,
    RULE_CIRCULAR_MIDDLE,
    RULE_INTEGER_SPEED,
    RULE_SPEED_REGISTER,
    RULE_SPECIAL_SPEED,
    RULE_JOINT_UNITS,
    RULE_LINEAR_UNITS,
    RULE_PERCENT_SPEED,
    RULE_FLOAT_SPEED,
    RULE_MULTIGROUP_SEGMENTS,
    RULE_MULTIGROUP_MASK,
    RULE_MULTIGROUP_HEAD,
    RULE_SKIP_TARGET,
)


# ---------------------------------------------------------------- 话术
#: 原文 ``motion``（行 15）::
MSG_DEVICE_SUPPORT = "该运动的设备支持、跟踪配置与完整程序状态仍需确认。"
MSG_POSITION_MISSING = "运动指令缺少位置引用。"
MSG_POSITION_FORM = "该专用运动位置形式尚未恢复。"
MSG_TERMINATION_MISSING = "运动指令缺少已确认的 FINE/CNT/CD/CR 终止方式。"

#: 原文 ``motion_pr_capacity``（行 48）。
MSG_PR_LIMIT = "PR[%s] 超出当前设备的 PR 索引上限 %s。"

#: 原文 ``motion_termination``（行 65）。
MSG_CNT_RANGE = "CNT 常数应为 0～100 的整数。"
MSG_CNT_REGISTER_RANGE = "CNT R[...] 的直接下标必须小于 256。"
MSG_CNT_REGISTER_DEVICE = "CNT 寄存器形式的设备可用性尚待确认。"
MSG_CNT_MISSING = "CNT 后需要整数或 R[...]。"
MSG_CD_CR_ON_JOINT = "J 运动不接受 CD/CR 终止方式。"
MSG_CD_CR_RANGE = "CD/CR 后需要不大于 1000 的整数。"
MSG_TERMINATION_UNKNOWN = "运动指令缺少已确认的 FINE/CNT/CD/CR 终止方式。"

#: 原文 ``motion_circular_middle``（行 98）。
MSG_CIRCULAR_REFERENCE = "C两点间的 %s 逗号后需要 %s 引用。"
MSG_CIRCULAR_LBRACKET = "圆弧偏移引用缺少左方括号 [。"
MSG_CIRCULAR_INDIRECT_LBRACKET = "圆弧偏移的间接编号缺少左方括号 [。"
MSG_CIRCULAR_OUTER = "圆弧偏移引用的外层注释或编号结构不符，或缺少右方括号 ]。"
MSG_CIRCULAR_INDIRECT_HOLE = "圆弧偏移R编号的原token边界仍需确认。"
MSG_CIRCULAR_INDIRECT_NOT_INT = "此R编号不是整数，原入口保留初始编号0；实际偏移结果需确认。"
MSG_CIRCULAR_INDIRECT_AR = "圆弧偏移AR占位的实际编号仍需确认。"
MSG_CIRCULAR_INDIRECT_OVERLAP = "圆弧偏移的间接编号与16位类型标志重叠，实际编号需确认。"
MSG_CIRCULAR_RBRACKET = "圆弧偏移间接编号后缺少右方括号 ]。"
MSG_CIRCULAR_HOLE = "圆弧偏移占位的实际编号仍需确认。"
MSG_CIRCULAR_TRUNCATED = "圆弧偏移编号只保存低16位，实际编号可能改变。"
MSG_CIRCULAR_TAIL = "圆弧偏移后需要第二位置，或逗号后的专用引用。"
MSG_CIRCULAR_DEVICE = "圆弧偏移位置与设备数据仍需确认。"
MSG_CIRCULAR_SECOND = "圆弧运动此处需要第二个P/PR位置。"

#: 原文 ``motion_speed``（行 148）。
MSG_SPEED_MISSING = "运动位置后缺少速度、单位和终止方式。"
MSG_SPEED_KIND = "运动速度需要直接数值、R 引用或已确认的特殊速度模式。"
MSG_SPEED_R_DEVICE = "速度寄存器的运行值及专用编号编码仍需设备确认。"
MSG_SPEED_R_LBRACKET = "速度 R 引用缺少左方括号 [。"
MSG_SPEED_R_RBRACKET = "速度 R 引用缺少右方括号 ]。"
MSG_SPECIAL_SPEED_DEVICE = "特殊速度模式的实际速度与设备配置仍需确认。"
MSG_SPEED_IDENTIFIER = "该运动速度的源词法或编码尚未确认。"
MSG_SPEED_UNITS = "运动速度单位应为 %s。"
MSG_SPEED_ENCODED_RANGE = "速度经过编码后的值超出该单位允许的范围。"
MSG_SPEED_TWO_BYTE = "速度经过双字节编码，源数值与保存值不同，实际效果仍需确认。"
MSG_FLOAT_BRANCH = "该浮点速度不属于已确认的 INCH/SEC/MSEC 分支。"
MSG_FLOAT_PAYLOAD = "该浮点速度的数值载荷及编码范围仍需确认。"
MSG_FLOAT_CONVERSION = "该浮点速度超出已覆盖的整数转换范围。"
MSG_FLOAT_RANGE = "浮点速度经过缩放、舍入后的编码超出该单位允许的范围。"
MSG_FLOAT_TRUNCATED = "浮点速度经过双字节截取，实际保存值与设备效果仍需确认。"
MSG_FLOAT_SOURCE = "该浮点速度的源编码及整数转换仍需确认。"

#: 原文 ``multigroup_motion``（行 233）。
MSG_GROUP_GP = "多组运动的每一段需要独立的 GP 和直接组号。"
MSG_GROUP_SOURCE = "该运动组号的源整数编码尚未确认。"
MSG_GROUP_KIND = "多组运动此处需要直接整数组号，不能用引用、浮点或占位。"
MSG_GROUP_SUFFIX = "GP 与组号连写的数字后缀拆分取决于程序上下文，仍需设备确认。"
MSG_GROUP_MASK = "该组号沿专用位移掩码编码，实际设备含义仍需确认。"
MSG_GROUP_WORD = "该运动类型的动态词法尚未确认。"
MSG_GROUP_MOTION = "多组运动的每一段只接受 J 或 L 运动。"
MSG_GROUP_TAIL = "多组运动的该后续选项尚未恢复，暂不能完整检查。"
MSG_GROUP_DEVICE = "多组运动的模式、实际组配置和组合执行结果仍需设备确认。"

#: 原文 ``motion_literal``（行 267）。
MSG_LITERAL_UNKNOWN = "该运动参数的数值形式仍需确认。"
MSG_LITERAL_KIND = "该运动选项需要直接整数参数。"
MSG_LITERAL_RANGE = "该运动参数应为 0～%s 的整数。"

#: 原文 ``motion_direct_reference``（行 277）。
MSG_DIRECT_ANNOTATION = "该参数不接受引用注释。"
MSG_DIRECT_ONE = "该参数只接受一个直接整数下标。"
MSG_DIRECT_PLACEHOLDER = "该参数的占位或数值编码仍需确认。"
MSG_DIRECT_KIND = "该参数需要直接整数下标。"
MSG_DIRECT_SOURCE = "该参数下标的源整数编码尚未覆盖。"
MSG_DIRECT_RANGE = "该参数下标应为 0～%s 的整数。"
MSG_DIRECT_TWO_BYTE = "该下标通过专用双字节编码，实际值仍需官方确认。"

#: 原文 ``motion_whole_reference``（行 300）。
MSG_WHOLE_MISSING = "该运动参数需要 %s[...] 引用。"
MSG_WHOLE_ANNOTATION = "该运动参数分支不接受引用注释。"
MSG_WHOLE_INDEX = "该运动参数缺少引用下标。"
MSG_WHOLE_GROUP = "该运动参数的运动组或特殊下标仍需确认。"
MSG_WHOLE_LIMIT = "该运动参数的直接下标不能超过 32767。"
MSG_WHOLE_INDIRECT = "该运动参数的间接下标运行值仍需设备确认。"
MSG_WHOLE_UNKNOWN = "该运动参数的数值形式仍需确认。"
MSG_WHOLE_FORM = "此处需要整体引用的整数或 %s 间接下标，不能使用分量或运算式。"

#: 原文 ``motion_skip``（行 329）。
MSG_SKIP_COMMA = "SKIP/SKIPJUMP 后缺少逗号和 LBL[...] 目标。"
MSG_SKIP_EQUAL = "SKIP 位置捕获缺少等号和 JPOS/LPOS。"
MSG_SKIP_CAPTURE = "SKIP 位置捕获需要 JPOS 或 LPOS。"

#: 原文 ``motion_advanced_parameter``（行 344）。
MSG_ADVANCED_LBRACKET = "该高级参数需要左方括号 [。"
MSG_ADVANCED_NAME = "此处需要 %s 参数。"
MSG_ADVANCED_EQUAL = "%s 参数后缺少等号 =。"
MSG_ADVANCED_REGISTER = "高级运动参数的寄存器运行值仍需设备确认。"
MSG_ADVANCED_UNKNOWN = "该高级运动参数的数值格式仍需确认。"
MSG_ADVANCED_KIND = "该高级运动参数需要单个数值或 R 的直接整数引用。"
MSG_ADVANCED_TWO_BYTE = "该高级运动参数使用双字节编码，大数的实际结果仍需官方确认。"
MSG_ADVANCED_COMMA = "该高级参数后缺少逗号 ,。"
MSG_ADVANCED_RBRACKET = "该高级参数后有多余内容或缺少右方括号 ]。"

#: 桥自己用的一句（原文属于 parser_base 那一支，见 NARROWED）。
MSG_TRAILING = "已完成的语句后有多余内容。"

#: 所有话术模板/整句，供自检逐条到常量池里比。
MESSAGES = (
    MSG_DEVICE_SUPPORT,
    MSG_POSITION_MISSING,
    MSG_POSITION_FORM,
    MSG_TERMINATION_MISSING,
    MSG_PR_LIMIT,
    MSG_CNT_RANGE,
    MSG_CNT_REGISTER_RANGE,
    MSG_CNT_REGISTER_DEVICE,
    MSG_CNT_MISSING,
    MSG_CD_CR_ON_JOINT,
    MSG_CD_CR_RANGE,
    MSG_TERMINATION_UNKNOWN,
    MSG_CIRCULAR_REFERENCE,
    MSG_CIRCULAR_LBRACKET,
    MSG_CIRCULAR_INDIRECT_LBRACKET,
    MSG_CIRCULAR_OUTER,
    MSG_CIRCULAR_INDIRECT_HOLE,
    MSG_CIRCULAR_INDIRECT_NOT_INT,
    MSG_CIRCULAR_INDIRECT_AR,
    MSG_CIRCULAR_INDIRECT_OVERLAP,
    MSG_CIRCULAR_RBRACKET,
    MSG_CIRCULAR_HOLE,
    MSG_CIRCULAR_TRUNCATED,
    MSG_CIRCULAR_TAIL,
    MSG_CIRCULAR_DEVICE,
    MSG_CIRCULAR_SECOND,
    MSG_SPEED_MISSING,
    MSG_SPEED_KIND,
    MSG_SPEED_R_DEVICE,
    MSG_SPEED_R_LBRACKET,
    MSG_SPEED_R_RBRACKET,
    MSG_SPECIAL_SPEED_DEVICE,
    MSG_SPEED_IDENTIFIER,
    MSG_SPEED_UNITS,
    MSG_SPEED_ENCODED_RANGE,
    MSG_SPEED_TWO_BYTE,
    MSG_FLOAT_BRANCH,
    MSG_FLOAT_PAYLOAD,
    MSG_FLOAT_CONVERSION,
    MSG_FLOAT_RANGE,
    MSG_FLOAT_TRUNCATED,
    MSG_FLOAT_SOURCE,
    MSG_GROUP_GP,
    MSG_GROUP_SOURCE,
    MSG_GROUP_KIND,
    MSG_GROUP_SUFFIX,
    MSG_GROUP_MASK,
    MSG_GROUP_WORD,
    MSG_GROUP_MOTION,
    MSG_GROUP_TAIL,
    MSG_GROUP_DEVICE,
    MSG_LITERAL_UNKNOWN,
    MSG_LITERAL_KIND,
    MSG_LITERAL_RANGE,
    MSG_DIRECT_ANNOTATION,
    MSG_DIRECT_ONE,
    MSG_DIRECT_PLACEHOLDER,
    MSG_DIRECT_KIND,
    MSG_DIRECT_SOURCE,
    MSG_DIRECT_RANGE,
    MSG_DIRECT_TWO_BYTE,
    MSG_WHOLE_MISSING,
    MSG_WHOLE_ANNOTATION,
    MSG_WHOLE_INDEX,
    MSG_WHOLE_GROUP,
    MSG_WHOLE_LIMIT,
    MSG_WHOLE_INDIRECT,
    MSG_WHOLE_UNKNOWN,
    MSG_WHOLE_FORM,
    MSG_SKIP_COMMA,
    MSG_SKIP_EQUAL,
    MSG_SKIP_CAPTURE,
    MSG_ADVANCED_LBRACKET,
    MSG_ADVANCED_NAME,
    MSG_ADVANCED_EQUAL,
    MSG_ADVANCED_REGISTER,
    MSG_ADVANCED_UNKNOWN,
    MSG_ADVANCED_KIND,
    MSG_ADVANCED_TWO_BYTE,
    MSG_ADVANCED_COMMA,
    MSG_ADVANCED_RBRACKET,
)


# ---------------------------------------------------------------- 表
#: 运动语句的头（``J``/``L``/``C`` 是三种插补，``A``/``S`` 原文也走这一支）。
MOTION_HEADS = ("A", "C", "J", "L", "S")

#: 位置引用只认这两个开头。
POSITION_HEADS = ("P", "PR")

#: 终止方式的开头。
TERMINATION_HEADS = ("FINE", "CNT", "CD", "CR")

#: 圆弧中间那块偏移（``C P[1] , VOFFSET ... P[2]``）。
CIRCULAR_MIDDLE_HEADS = ("VR", "VOFFSET", "PR")

#: 原文 ``MULTIGROUP_HEADS``（``rules.py`` 常量池，16 条全在这）。
MULTIGROUP_HEADS = (
    "AO",
    "GO",
    "UFRAME_NUM",
    "UTOOL_NUM",
    "JOINT_MAX_SPEED",
    "LINEAR_MAX_SPEED",
    "SIMULTANEOUS GP",
    "INDEPENDENT GP",
    "SEARCH",
    "TRACK",
    "SENSOR",
    "MIGEYE",
    "RESET WATER",
    "RESET WATER SAVER",
    "WEAVE",
    "SPOT",
)

#: 单位表取不到时用的兜底（原文从 ``resources/asbn/asbn-rules.json`` 取）。
JOINT_UNITS = ("%", "sec", "msec", "mm/sec", "cm/min", "inch/min", "deg/sec")
LINEAR_UNITS = ("mm/sec", "cm/min", "inch/min", "sec", "msec", "%")

#: 两点之间写逗号时，逗号后面允许跟的专用引用。
CIRCULAR_SECOND_HEADS = ("P", "PR")

#: ``SKIP`` 位置捕获能用的两个词。
SKIP_CAPTURE_WORDS = ("JPOS", "LPOS")

#: 运动语句末尾还能接的两个修饰词（``… FINE SKIP,LBL[1]``）。
SKIP_WORDS = ("SKIP", "SKIPJUMP")

#: 高级参数（``PR[...]=``/``R[...]=`` 那一支）允许的两种形式。
ADVANCED_MODES = (1, 2, 4)

#: ``PR`` 的下标上限与 ``CNT R[...]`` 的下标上限（原文各有一处硬数）。
PR_INDEX_LIMIT = 32767
CNT_REGISTER_LIMIT = 256
CD_CR_LIMIT = 1000
ADVANCED_ENCODING_LIMIT = 65536
INT_SOURCE_LIMIT = 2147483647
CONTINUOUS_CNT_DEFAULT = 100


# ---------------------------------------------------------------- 小工具
def _word(token):
    """token 的词（大写），没有就回空串。"""
    return getattr(token, "identifier", "") or ""


def _text(token):
    """token 的原文，没有就回空串。"""
    return getattr(token, "text", "") or ""


def _kind(token):
    """token 的种类（``integer``/``float``/``identifier``…）。"""
    return getattr(token, "kind", "") or ""


def _safe_integer(token):
    """``asbnmodels._integer`` 套一层：不是数字就回 ``None``，不抛异常。"""
    try:
        return _integer(token)
    except (TypeError, ValueError, AttributeError):
        number = _text(token)
        try:
            return int(number, 10)
        except (TypeError, ValueError):
            return None


class Span(object):
    """一段跨多个 token 的范围（报告下划线用），字段和 token 同名。"""

    __slots__ = ("text", "line", "column", "length", "kind")

    def __init__(self, text, line, column, length, kind):
        self.text = text
        self.line = line
        self.column = column
        self.length = length
        self.kind = kind

    def __repr__(self):
        return "Span(%r, line=%r, column=%r, length=%r)" % (
            self.text, self.line, self.column, self.length)


def _span(first, last):
    """把 ``first`` 到 ``last`` 拼成一个范围（原文 59 行那个生成式的意图）。"""
    column = getattr(first, "column", 0) or 0
    tail = getattr(last, "column", 0) or 0
    tail_length = getattr(last, "length", 0) or 0
    width = tail + tail_length - column
    if width <= 0:
        width = getattr(first, "length", 1) or 1
    return Span(_text(first), getattr(first, "line", 0) or 0, column, width,
                _kind(first))


def _lookup(path, default=None):
    """按路径读规则表；复刻没有那个 JSON 就回 ``default``。"""
    try:
        table = rule_data()
    except Exception:
        return default
    for key in path:
        if not isinstance(table, dict) or key not in table:
            return default
        table = table[key]
    return table


def _unit_constraints(rule):
    """某条速度规则下「单位 → 约束」的表；取不到回 ``{}``。"""
    table = _lookup((rule, "constraints", "units"), None)
    if isinstance(table, dict):
        return table
    return {}


def _annotation_index(parser, tokens):
    """引用里注释从第几个 token 开始（原文 ``reference_annotation`` 回下标）。"""
    depth = 0
    for offset, token in enumerate(tokens):
        text = _text(token)
        if text in ("[", "("):
            depth += 1
        elif text in ("]", ")"):
            depth -= 1
        elif depth == 0 and _kind(token) == "annotation":
            return offset
    return len(tokens)


def _reference_span(tokens):
    """``R[1]`` 这种「一个完整引用」占几个 token；不是完整引用就回 0。"""
    if not tokens:
        return 0
    if len(tokens) == 1:
        return 1
    if _text(tokens[1]) not in ("[", "("):
        return 0
    depth = 0
    for offset, token in enumerate(tokens):
        text = _text(token)
        if text in ("[", "("):
            depth += 1
        elif text in ("]", ")"):
            depth -= 1
            if depth == 0:
                return offset + 1
    return 0


def _span_of(parser, start):
    """从 ``start`` 到当前读头的一段 token（越界就到底）。"""
    return list(parser.tokens[start:parser.index])


# ---------------------------------------------------------------- 桥
@contextlib.contextmanager
def _recover(parser):
    """原文 ``with self.recover(...)``：这一组读坏了就咽下去，不炸整条语句。"""
    try:
        yield
    except _Stop:
        pass


def _reference(parser, names):
    """原文 ``self.reference({...})``：吃掉 ``名字[...]`` 整段，回名字那个 token。"""
    token = parser.peek()
    if token is None or _word(token) not in names:
        raise _Stop()
    parser.take()
    opening = parser.peek()
    if opening is not None and _text(opening) in ("[", "("):
        depth = 0
        while parser.more():
            item = parser.take()
            text = _text(item)
            if text in ("[", "("):
                depth += 1
            elif text in ("]", ")"):
                depth -= 1
                if depth <= 0:
                    break
    return token


def _finish(parser, rule):
    """原文 ``self.finish(rule)``：语句读完了还多出内容就报一句。"""
    if parser.index < len(parser.tokens):
        parser.report("error", MSG_TRAILING, rule, parser.peek())


def _modifier_heads(motion_word):
    """原文 ``self.motion_modifier_heads(motion)`` 的桥：见 NARROWED 第 5 条。"""
    return ()


def _index_annotation(parser, rule, allowed=True):
    """原文 ``self.index_annotation(rule, allowed=...)`` 的桥：跳过引用里的标注。"""
    token = parser.peek()
    if token is not None and _kind(token) == "annotation":
        parser.take()
    return allowed


# ---------------------------------------------------------------- 11 个方法
def _skip_continuation(parser):
    """LS 的继续行标记 ``:`` 在 token 流里仍是一个 token，跨行语句要跳过它。"""
    while _word(parser.peek()) == ":" or _text(parser.peek()) == ":":
        parser.take()


def motion(parser, inline=False):
    """原文行 15（1,038 字节）：``J/L/C/A/S`` 一个运动语句的整段顺序。"""
    head = parser.take()
    if head is None:
        return None
    motion_word = _word(head)
    rule = RULE_BASIC_ORDER
    if motion_word in ("A", "S"):
        parser.report("warning", MSG_DEVICE_SUPPORT, RULE_A_S_SINGLE_POSITION,
                      head)
    count = 2 if motion_word == "C" else 1
    for position_index in range(count):
        _skip_continuation(parser)
        if parser.index >= len(parser.tokens):
            parser.report("error", MSG_POSITION_MISSING,
                          RULE_CIRCULAR_POSITIONS if motion_word == "C"
                          else rule, head)
            return None
        if motion_word == "C" and position_index == 1:
            motion_circular_middle(parser)
            _skip_continuation(parser)
        if _word(parser.peek()) not in POSITION_HEADS:
            parser.unknown(MSG_POSITION_FORM)
            raise _Stop()
        start = parser.index
        position = _reference(parser, POSITION_HEADS)
        if _word(position) == "PR" and position is not None:
            motion_pr_capacity(parser, start)
    with _recover(parser):
        motion_speed(parser, motion_word)
    termination_kind = None
    termination_value = None
    modifier_heads = _modifier_heads(motion_word)
    if _word(parser.peek()) in modifier_heads:
        parser.report("error", MSG_TERMINATION_MISSING, rule, parser.peek())
    elif parser.peek() is None:
        parser.report("error", MSG_TERMINATION_MISSING, rule, head)
    else:
        with _recover(parser):
            termination_kind, termination_value = motion_termination(
                parser, motion_word)
    if _word(parser.peek()) in SKIP_WORDS:
        parser.take()
        with _recover(parser):
            motion_skip(parser)
    if not inline:
        _finish(parser, rule)
    return termination_kind, termination_value


def motion_pr_capacity(parser, start):
    """原文行 48（604 字节）：``PR[号]`` 不能超出设备给的 PR 索引上限。"""
    capacity = getattr(parser, "pr_capacity", None)
    if capacity is None:
        return None
    rule = RULE_PR_DEVICE_CAPACITY
    reference = _span_of(parser, start)
    inner = reference[2:-1]
    inner = inner[:_annotation_index(parser, inner)]
    if len(inner) != 1 or _kind(inner[0]) != "integer":
        return None
    number = _safe_integer(inner[0])
    if number is None or number <= capacity:
        return None
    first = reference[0]
    last = reference[-1] if len(reference) > 1 else first
    parser.report("error", MSG_PR_LIMIT % (_text(inner[0]), capacity), rule,
                  _span(first, last))
    return None


def motion_termination(parser, motion_word):
    """原文行 65（938 字节）：``FINE``/``CNT``/``CD``/``CR`` 四种终止方式。"""
    termination = parser.take()
    if termination is None:
        parser.report("error", MSG_TERMINATION_UNKNOWN, RULE_BASIC_ORDER)
        return None, None
    termination_value = None
    word = _word(termination)
    if word == "FINE":
        return word, termination_value
    if word == "CNT":
        value = parser.peek()
        if value is None:
            parser.report("error", MSG_CNT_MISSING, RULE_CNT_LITERAL)
            return word, termination_value
        if _kind(value) == "integer":
            parser.take()
            termination_value = _safe_integer(value)
            maximum = _lookup((RULE_CNT_LITERAL, "constraints", "max"), None)
            if maximum is None:
                maximum = CONTINUOUS_CNT_DEFAULT
            if termination_value is not None and termination_value > maximum:
                parser.report("error", MSG_CNT_RANGE, RULE_CNT_LITERAL, value)
        elif _word(value) == "R":
            parser.take()
            parser.expect("[", MSG_CIRCULAR_INDIRECT_LBRACKET,
                          RULE_CNT_REGISTER)
            inner = parser.peek()
            if inner is not None and _kind(inner) == "integer":
                number = _safe_integer(inner)
                if number is None or number >= CNT_REGISTER_LIMIT:
                    parser.report("error", MSG_CNT_REGISTER_RANGE,
                                  RULE_CNT_REGISTER, inner)
                else:
                    parser.unknown(MSG_CNT_REGISTER_DEVICE)
                parser.take()
            parser.expect("]", MSG_CIRCULAR_RBRACKET, RULE_CNT_REGISTER)
        else:
            parser.report("error", MSG_CNT_MISSING, RULE_CNT_LITERAL, value)
        return word, termination_value
    if word in ("CD", "CR"):
        if motion_word == "J":
            parser.report("error", MSG_CD_CR_ON_JOINT, RULE_CD_CR, termination)
        value = parser.take()
        if value is None or _kind(value) != "integer":
            parser.report("error", MSG_CD_CR_RANGE, RULE_CD_CR, value)
        else:
            number = _safe_integer(value)
            if number is None or number > CD_CR_LIMIT:
                parser.report("error", MSG_CD_CR_RANGE, RULE_CD_CR, value)
        return word, termination_value
    parser.report("error", MSG_TERMINATION_UNKNOWN, RULE_BASIC_ORDER,
                  termination)
    return word, termination_value


def motion_circular_middle(parser):
    """原文行 98（1,850 字节）：``C`` 两点之间那段偏移引用。"""
    rule = RULE_CIRCULAR_MIDDLE
    head = parser.peek()
    if head is None or _word(head) not in CIRCULAR_MIDDLE_HEADS:
        return None
    parser.take()
    if _text(parser.peek()) != ",":
        return None
    parser.take()
    head_word = _word(head)
    if head_word == "VOFFSET":
        name = "VOFFSET"
    elif head_word == "VR":
        name = "VR"
    else:
        name = "PR"
    start = parser.index
    parser.expect(name, MSG_CIRCULAR_REFERENCE % (head_word, name), rule, head)
    parser.expect("[", MSG_CIRCULAR_LBRACKET, rule, head)
    source = parser.peek()
    if source is None:
        return None
    if _word(source) in ("R", "AR"):
        parser.take()
        parser.expect("[", MSG_CIRCULAR_INDIRECT_LBRACKET, rule, source)
        value = parser.take()
        if value is None:
            return None
        if _text(value) == "...":
            parser.unknown(MSG_CIRCULAR_INDIRECT_AR)
        else:
            number = _safe_integer(value)
            limit = PR_INDEX_LIMIT + 1 if _word(source) == "R" else 16384
            if number is None:
                parser.unknown(MSG_CIRCULAR_INDIRECT_NOT_INT)
            elif number >= limit:
                parser.report("warning", MSG_CIRCULAR_INDIRECT_OVERLAP, rule,
                              value)
            _index_annotation(parser, rule, allowed=(_word(source) == "R"))
        parser.expect("]", MSG_CIRCULAR_RBRACKET, rule, source)
    elif _text(source) == "...":
        parser.take()
        parser.unknown(MSG_CIRCULAR_HOLE)
        _index_annotation(parser, rule)
    else:
        parser.take()
        number = _safe_integer(source)
        if number is not None and number >= ADVANCED_ENCODING_LIMIT:
            parser.unknown(MSG_CIRCULAR_TRUNCATED)
        _index_annotation(parser, rule)
    if _text(parser.peek()) != "]":
        parser.report("error", MSG_CIRCULAR_OUTER, rule, head)
        raise _Stop()
    parser.take()
    if name == "PR":
        motion_pr_capacity(parser, start)
    if _word(parser.peek()) not in CIRCULAR_SECOND_HEADS:
        parser.report("error", MSG_CIRCULAR_TAIL, rule, head)
        parser.report("warning", MSG_CIRCULAR_DEVICE, rule, head)
    if _text(parser.peek()) == ":":
        parser.take()
        if _word(parser.peek()) not in CIRCULAR_SECOND_HEADS:
            parser.report("error", MSG_CIRCULAR_SECOND, rule, head)
            return None
        _reference(parser, CIRCULAR_SECOND_HEADS)
    return None


def motion_speed(parser, motion_word):
    """原文行 148（2,798 字节）：位置后面那个速度、单位、终止方式的顺序。"""
    speed = parser.peek()
    if speed is None:
        parser.report("error", MSG_SPEED_MISSING, RULE_BASIC_ORDER)
        return None
    integer_rule = RULE_INTEGER_SPEED
    if _kind(speed) in ("integer", "float"):
        parser.take()
    elif _word(speed) == "R":
        rule = RULE_SPEED_REGISTER
        parser.take()
        parser.expect("[", MSG_SPEED_R_LBRACKET, rule, speed)
        inner = parser.peek()
        if inner is not None and _kind(inner) == "integer":
            number = _safe_integer(inner)
            if number is not None and number > PR_INDEX_LIMIT:
                parser.unknown(MSG_DIRECT_TWO_BYTE)
            parser.take()
        else:
            parser.unknown(MSG_DIRECT_PLACEHOLDER)
        _index_annotation(parser, rule)
        parser.expect("]", MSG_SPEED_R_RBRACKET, rule, speed)
        parser.unknown(MSG_SPEED_R_DEVICE)
    elif _word(speed) in ("MAX_SPEED", "WELD_SPEED"):
        parser.take()
        parser.unknown(MSG_SPECIAL_SPEED_DEVICE)
    if motion_word != "J" and _word(speed) == "WELD_SPEED":
        return None
    if parser.index >= len(parser.tokens):
        parser.report("error", MSG_SPEED_MISSING, RULE_BASIC_ORDER, speed)
        return None
    if _kind(speed) in ("identifier", "unverified_number"):
        parser.unknown(MSG_SPEED_IDENTIFIER)
        return None
    if _kind(speed) not in ("integer", "float") and _word(speed) not in (
            "R", "MAX_SPEED", "WELD_SPEED"):
        parser.report("error", MSG_SPEED_KIND, RULE_BASIC_ORDER, speed)
        return None
    unit = parser.take()
    unit_word = _word(unit)
    if _text(parser.peek()) == "/":
        parser.take()
        unit_word = unit_word + "/" + _word(parser.take())
    units_rule = RULE_JOINT_UNITS if motion_word == "J" else RULE_LINEAR_UNITS
    allowed = _lookup((units_rule, "constraints", "units"), None)
    if isinstance(allowed, dict):
        allowed = tuple(allowed)
    elif not isinstance(allowed, (list, tuple)):
        allowed = JOINT_UNITS if motion_word == "J" else LINEAR_UNITS
    if allowed:
        allowed_text = tuple(str(entry).lower() for entry in allowed)
        if unit_word.lower() not in allowed_text:
            parser.report("error", MSG_SPEED_UNITS % "、".join(allowed),
                          units_rule, unit)
            return None
    if _kind(speed) == "integer":
        constraint = _unit_constraints(integer_rule).get(unit_word.lower())
        encoded = _safe_integer(speed)
        if isinstance(constraint, dict):
            maximum = constraint.get("maximum")
            scale = constraint.get("scale")
            scale = 1 if scale is None else scale
            scaled = None
            if encoded is not None:
                scaled = encoded * scale
            if maximum is not None and scaled is not None and (
                    scaled < 1 or scaled > maximum):
                parser.report("error", MSG_SPEED_ENCODED_RANGE, integer_rule,
                              speed)
                return None
        if encoded is not None and encoded > ADVANCED_ENCODING_LIMIT - 1:
            parser.unknown(MSG_SPEED_TWO_BYTE)
        return None
    constraints = _unit_constraints(RULE_FLOAT_SPEED)
    if _kind(speed) == "unverified_number":
        parser.unknown(MSG_FLOAT_PAYLOAD)
        return None
    if constraints and unit_word.lower() not in constraints:
        parser.report("error", MSG_FLOAT_BRANCH, RULE_FLOAT_SPEED, unit)
        return None
    try:
        value = float(_text(speed))
    except (TypeError, ValueError):
        parser.unknown(MSG_FLOAT_SOURCE)
        return None
    if value < 0 or value >= INT_SOURCE_LIMIT:
        parser.unknown(MSG_FLOAT_CONVERSION)
        return None
    constraint = constraints.get(unit_word.lower()) if constraints else None
    if isinstance(constraint, dict):
        scale = constraint.get("scale")
        maximum = constraint.get("maximum")
        if scale is not None and maximum is not None:
            scaled = int(round(value * scale * 1000))
            if scaled < 1 or scaled > maximum:
                parser.report("error", MSG_FLOAT_RANGE, RULE_FLOAT_SPEED, speed)
                return None
    if value * 1000 >= ADVANCED_ENCODING_LIMIT:
        parser.unknown(MSG_FLOAT_TRUNCATED)
    return None


def multigroup_motion(parser):
    """原文行 233（1,106 字节）：``GP`` 分段的多组运动。"""
    head = parser.take()
    rule = RULE_MULTIGROUP_SEGMENTS
    while _word(parser.peek()) == "GP":
        group_head = parser.peek()
        parser.expect("GP", MSG_GROUP_GP, rule, group_head)
        group = parser.take()
        if group is None:
            return None
        number = _safe_integer(group)
        if (_kind(group) == "unverified_number" or _word(group) == "..."
                or number is None or len(_text(group)) > 39
                or number > INT_SOURCE_LIMIT):
            parser.unknown(MSG_GROUP_SOURCE)
        if _kind(group) != "integer":
            parser.report("error", MSG_GROUP_KIND, rule, group)
        else:
            if (_text(group_head) and getattr(group, "line", None)
                    == getattr(group_head, "line", None)
                    and getattr(group, "column", None)
                    == (getattr(group_head, "column", 0) or 0)
                    + (getattr(group_head, "length", 0) or 0)):
                parser.unknown(MSG_GROUP_SUFFIX)
            if number is None or not 1 <= number <= 8:
                parser.unknown(MSG_GROUP_MASK)
        token = parser.peek()
        if _word(token) not in ("J", "L"):
            if token is not None and _kind(token) == "identifier":
                parser.unknown(MSG_GROUP_WORD)
            parser.report("error", MSG_GROUP_MOTION, rule, token)
            return None
        motion(parser, inline=True)
        if _word(parser.peek()) != "GP":
            break
    if parser.index < len(parser.tokens):
        parser.unknown(MSG_GROUP_TAIL)
        return None
    parser.report("warning", MSG_GROUP_DEVICE, RULE_MULTIGROUP_HEAD, head)
    _finish(parser, rule)
    return None


def motion_literal(parser, rule, maximum=None):
    """原文行 267（254 字节）：一个直接整数参数。"""
    token = parser.take()
    if token is None:
        parser.report("error", MSG_LITERAL_UNKNOWN, rule)
        return None
    number = _safe_integer(token)
    if _kind(token) == "unverified_number" or _word(token) == "...":
        parser.unknown(MSG_LITERAL_UNKNOWN)
        return token
    if _kind(token) != "integer":
        parser.report("error", MSG_LITERAL_KIND, rule, token)
        return token
    if maximum is not None and number is not None and number > maximum:
        parser.report("error", MSG_LITERAL_RANGE % maximum, rule, token)
    return token


def motion_direct_reference(parser, name, rule, maximum=None, annotation=False,
                            placeholder=False):
    """原文行 277（786 字节）：``名字[一个整数]``。"""
    start = parser.index
    _reference(parser, (name,))
    inner = _span_of(parser, start)
    inner = inner[2:-1] if len(inner) > 2 else []
    comment = _annotation_index(parser, inner)
    if comment < len(inner) and not annotation:
        parser.report("error", MSG_DIRECT_ANNOTATION, rule, inner[comment])
    inner = inner[:comment]
    if len(inner) != 1:
        parser.report("error", MSG_DIRECT_ONE, rule,
                      parser.tokens[start] if start < len(parser.tokens) else None)
        return None
    value = inner[0]
    if _kind(value) == "unverified_number" or (placeholder and _word(value) == "..."):
        parser.unknown(MSG_DIRECT_PLACEHOLDER)
        return None
    if _kind(value) != "integer":
        parser.report("error", MSG_DIRECT_KIND, rule, value)
        return None
    number = _safe_integer(value)
    if len(_text(value)) > 39 or number is None or number > INT_SOURCE_LIMIT:
        parser.unknown(MSG_DIRECT_SOURCE)
        return None
    if number is not None and number > PR_INDEX_LIMIT:
        parser.unknown(MSG_DIRECT_TWO_BYTE)
        return None
    if maximum is not None and number is not None and number > maximum:
        parser.report("error", MSG_DIRECT_RANGE % maximum, rule, value)
    return None


def motion_whole_reference(parser, name, rule):
    """原文行 300（1,076 字节）：整段引用（``LBL[...]``/``PR[...]``）。"""
    if _word(parser.peek()) != name:
        parser.report("error", MSG_WHOLE_MISSING % name, rule, parser.peek())
    start = parser.index
    _reference(parser, (name,))
    inner = _span_of(parser, start)
    inner = inner[2:-1] if len(inner) > 2 else []
    comment = _annotation_index(parser, inner)
    if comment < len(inner) and name != "PR":
        parser.report("error", MSG_WHOLE_ANNOTATION, rule, inner[comment])
    inner = inner[:comment]
    if not inner:
        parser.report("error", MSG_WHOLE_INDEX, rule,
                      parser.tokens[start] if start < len(parser.tokens) else None)
        return None
    if name == "PR" and rule == RULE_SKIP_TARGET:
        indirect_names = ("AR", "R")
    else:
        indirect_names = ("R",)
    number = _safe_integer(inner[0])
    if _word(inner[0]).startswith("GP") or _word(inner[0]) in ("NUMREG", "..."):
        parser.unknown(MSG_WHOLE_GROUP)
    elif len(inner) == 1 and _kind(inner[0]) == "integer":
        if number is not None and number > PR_INDEX_LIMIT:
            parser.report("error", MSG_WHOLE_LIMIT, rule, inner[0])
    elif (_word(inner[0]) in indirect_names
          and _reference_span(inner) == len(inner)):
        parser.unknown(MSG_WHOLE_INDIRECT)
    elif _kind(inner[0]) == "unverified_number":
        parser.unknown(MSG_WHOLE_UNKNOWN)
    else:
        parser.report("error", MSG_WHOLE_FORM % "/".join(indirect_names), rule,
                      inner[0])
    if name == "PR":
        motion_pr_capacity(parser, start)
    return None


def motion_skip(parser):
    """原文行 329（496 字节）：``SKIP`` 的目标与位置捕获。"""
    rule = RULE_SKIP_TARGET
    parser.expect(",", MSG_SKIP_COMMA, rule)
    with _recover(parser):
        motion_whole_reference(parser, "LBL", rule)
    if _text(parser.peek()) != ",":
        return None
    parser.take()
    with _recover(parser):
        motion_whole_reference(parser, "PR", rule)
    parser.expect("=", MSG_SKIP_EQUAL, rule)
    value = parser.take()
    if value is None or _word(value) not in SKIP_CAPTURE_WORDS:
        parser.report("error", MSG_SKIP_CAPTURE, rule, value)
        return None
    return None


def motion_advanced_parameter(parser, name, mode, rule):
    """原文行 344（990 字节）：``[AT=2]`` 这一类高级参数。"""
    if mode in (1, 4):
        parser.expect("[", MSG_ADVANCED_LBRACKET, rule)
    elif _text(parser.peek()) == ",":
        parser.take()
    if name:
        parser.expect(name, MSG_ADVANCED_NAME % name, rule)
        parser.expect("=", MSG_ADVANCED_EQUAL % name, rule)
    value = parser.peek()
    if value is None:
        return None
    if _word(value) == "R":
        with _recover(parser):
            motion_direct_reference(parser, "R", rule, None, annotation=False)
        parser.unknown(MSG_ADVANCED_REGISTER)
    else:
        parser.take()
        if _kind(value) == "unverified_number":
            parser.unknown(MSG_ADVANCED_UNKNOWN)
        elif _kind(value) not in ("integer", "float"):
            parser.report("error", MSG_ADVANCED_KIND, rule, value)
        else:
            try:
                number = float(_text(value))
            except (TypeError, ValueError):
                number = None
            if number is not None and number * 1000 >= ADVANCED_ENCODING_LIMIT:
                parser.unknown(MSG_ADVANCED_TWO_BYTE)
    if mode in (1, 2):
        if name in ("AT", "ST") and _text(parser.peek()) == "]":
            return _text(parser.take())
        return _text(parser.take())
    return _text(parser.take())


# ---------------------------------------------------------------- 分发
#: 语句头 → 这一支的入口（原文在 ``parser.py`` 第 311 行按 ``MULTIGROUP_HEADS``
#: 先试多组，再按运动头走 ``motion``）。
DISPATCH = {
    "J": motion,
    "L": motion,
    "C": motion,
    "A": motion,
    "S": motion,
}
for _head in MULTIGROUP_HEADS:
    DISPATCH[_head] = multigroup_motion
del _head

DISPATCH_HEADS = tuple(sorted(DISPATCH))


def _run(tokens, pr_capacity=None):
    """一条语句过一遍分发；返回解析器（``problems`` / ``unknowns`` 都在它身上）。"""
    parser = _Parser(tokens)
    parser.pr_capacity = pr_capacity
    try:
        word = parser.word()
        if word in MULTIGROUP_HEADS:
            multigroup_motion(parser)
        elif word in MOTION_HEADS:
            motion(parser)
    except _Stop:
        pass
    return parser


def statement_problems(tokens, pr_capacity=None):
    """一条运动语句 → 若干 ``PanelProblem``（和面板同一个形）。"""
    if not tokens:
        return []
    word = _word(tokens[0])
    if word not in MULTIGROUP_HEADS and word not in MOTION_HEADS:
        return []
    return list(_run(tokens, pr_capacity).problems)


def statement_unknowns(tokens, pr_capacity=None):
    """同一条语句上原文那层记下的「未确认」（不进面板，只给自检数）。"""
    if not tokens:
        return []
    word = _word(tokens[0])
    if word not in MULTIGROUP_HEADS and word not in MOTION_HEADS:
        return []
    return list(_run(tokens, pr_capacity).unknowns)


def _body_tokens(content):
    """``/MN`` 到 ``/POS`` 之间的语句（段标记自己的 prefix 是字符串，照 vision 那支认）。"""
    try:
        statements = asbnlexer.logical_statements(content or "")
    except Exception:
        return []
    inside = False
    groups = []
    for statement in statements:
        prefix = (getattr(statement, "prefix", None) or "").strip("/").upper()
        if prefix:
            if prefix == "MN":
                inside = True
            elif prefix in ("POS", "END", "ATTR", "PROG", "APPL"):
                inside = False
            continue
        if not inside:
            continue
        tokens = getattr(statement, "tokens", None)
        if tokens:
            groups.append(_strip_line_number(tokens))
    return groups


def _strip_line_number(tokens):
    """``   1:  J P[1] … `` 里那个行号和它后面的冒号不属于语句本身，先剔掉。

    末尾那个 ``;`` 同理（``logical_statements`` 把它留在了 token 流里）。
    """
    rows = list(tokens)
    if len(rows) >= 2 and _kind(rows[1]) == "operator" \
            and _text(rows[1]) == ":" and _kind(rows[0]) == "integer":
        rows = rows[2:]
    while rows and _text(rows[-1]) == ";":
        rows = rows[:-1]
    return rows


def body_statements(content):
    """公开的小口子：``/MN``…``/POS`` 之间的每条语句（给自检数条目用）。"""
    return _body_tokens(content)


def problems(content, pr_capacity=None):
    """整份程序文本 → 运动这一族的问题条目（进「代码问题」面板）。"""
    found = []
    for tokens in _body_tokens(content):
        found.extend(statement_problems(tokens, pr_capacity=pr_capacity))
    return found


# ---------------------------------------------------------------- 类外壳
class MotionParser(object):
    """原文 ``MotionParser`` 的复刻：把 11 个方法挂回一个对象上。

    原文这些方法都读 ``self``（读头、报告、旁注都在 ``self`` 上），复刻这里
    ``self.parser`` 就是那个 ``_Parser``，方法逐个转给模块级函数。
    """

    #: 原文 ``document``：类文档串在类体里没有，这里给一句人话。
    KIND = "motion"

    def __init__(self, parser=None):
        self.parser = parser if parser is not None else _Parser(())

    @property
    def problems(self):
        """这个实例已经报出来的条目。"""
        return list(getattr(self.parser, "problems", ()))

    @property
    def unknowns(self):
        """原文 ``self.unknowns`` 那层「未确认」（不进面板）。"""
        return list(getattr(self.parser, "unknowns", ()))

    def motion(self, inline=False):
        return motion(self.parser, inline=inline)

    def motion_pr_capacity(self, start):
        return motion_pr_capacity(self.parser, start)

    def motion_termination(self, motion_word):
        return motion_termination(self.parser, motion_word)

    def motion_circular_middle(self):
        return motion_circular_middle(self.parser)

    def motion_speed(self, motion_word):
        return motion_speed(self.parser, motion_word)

    def multigroup_motion(self):
        return multigroup_motion(self.parser)

    def motion_literal(self, rule, maximum=None):
        return motion_literal(self.parser, rule, maximum)

    def motion_direct_reference(self, name, rule, maximum=None, annotation=False,
                                placeholder=False):
        return motion_direct_reference(self.parser, name, rule, maximum,
                                       annotation, placeholder)

    def motion_whole_reference(self, name, rule):
        return motion_whole_reference(self.parser, name, rule)

    def motion_skip(self):
        return motion_skip(self.parser)

    def motion_advanced_parameter(self, name, mode, rule):
        return motion_advanced_parameter(self.parser, name, mode, rule)


# ---------------------------------------------------------------- 覆盖账
#: 原文每个方法 → 复刻落在哪个函数（名字一样，方便对着看）。
SURFACE = (
    ("motion", 15, 1038, "motion"),
    ("motion_pr_capacity", 48, 604, "motion_pr_capacity"),
    ("motion_termination", 65, 938, "motion_termination"),
    ("motion_circular_middle", 98, 1850, "motion_circular_middle"),
    ("motion_speed", 148, 2798, "motion_speed"),
    ("multigroup_motion", 233, 1106, "multigroup_motion"),
    ("motion_literal", 267, 254, "motion_literal"),
    ("motion_direct_reference", 277, 786, "motion_direct_reference"),
    ("motion_whole_reference", 300, 1076, "motion_whole_reference"),
    ("motion_skip", 329, 496, "motion_skip"),
    ("motion_advanced_parameter", 344, 990, "motion_advanced_parameter"),
)

#: 故意没照抄的地方：原文做法 / 复刻做法（每条都能被自检数到）。
NARROWED = (
    ("emit(等级, …) / report(…) / reject(规则, 话术, 词) 三个出口",
     "复刻的 _Parser 只有一个 report(等级, 话术, 规则, 词)；原文 reject 报完继续往下走，"
     "所以复刻也只 report(\"error\", …)，不改成「报一条吃一个词」"),
    ("unknown(...) 记「仍需确认」的旁注，不进面板",
     "复刻同样只记 parser.unknowns；面板上看不到这些，是有意的"),
    ("self.finish(rule) / self.reference({...}) / self.reference_length(...) / "
     "self.index_annotation(...) 属于 parser_base 那一支",
     "复刻的 Cursor.finish 会把「话术」当等级传，所以这里自己写了 _finish / "
     "_reference / _reference_span / _index_annotation 四个最小桥，话术沿用原文那句；"
     "_reference 只把名字后面的 […] 整段吞掉，不核「P 后面漏写 [号]」——那一句属于 "
     "parser.py 的 reference()，不在这一支的常量池里，本轮也没搬"),
    ("self.motion_modifier_heads(motion) / self.motion_modifiers(...) 在 "
     "motion_options 那一支（还没复刻）",
     "_modifier_heads 回空元组，所以「运动指令缺少已确认的 FINE/CNT/CD/CR 终止方式」"
     "这一句只在语句读到结尾时出现；ACC/EV 那一串修饰词仍不检查"),
    ("motion_speed 的整数/浮点编码细节：原文按 "
     "rule_data()[\"motion.integer_speed_encoding\"][\"constraints\"][\"units\"] 逐单位取 "
     "scale/maximum，并用 Decimal 与 struct 复算编码后的位型",
     "复刻没有 resources/asbn/asbn-rules.json（表取不到就回 {}），所以 scale/maximum "
     "那两处范围检查只在表存在时生效；浮点那一支按「数值→整数→16 位」的意图写，"
     "位型复算没有照抄，所以「实际保存值」一律进旁注而不进面板"),
    ("motion_circular_middle 行 110-137 用三层嵌套区分 R/AR、占位和直接整数",
     "复刻按这三类各写一条分支，话术和规则号逐字对上；嵌套层次按跳跃目标还原，"
     "逐句顺序可能与原文有一两行之差"),
    ("原文 multigroup 前先 self.scan_references()（parser.py 行 312）",
     "复刻的 Cursor 在构造时已经扫过括号，这一步省掉"),
    ("原文的 Token(...) 在 pr_capacity 里重建一个跨 token 的范围",
     "复刻用 Span 类给 report 传 line/column/length，面板下划线照样覆盖整段引用"),
)


#: 这一支对外提供的名字（门禁和文档照着数）。
PROVIDED = (
    "motion",
    "motion_pr_capacity",
    "motion_termination",
    "motion_circular_middle",
    "motion_speed",
    "multigroup_motion",
    "motion_literal",
    "motion_direct_reference",
    "motion_whole_reference",
    "motion_skip",
    "motion_advanced_parameter",
    "statement_problems",
    "statement_unknowns",
    "body_statements",
    "problems",
    "MotionParser",
)
