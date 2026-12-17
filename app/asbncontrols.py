# -*- coding: utf-8 -*-
"""条件、循环、等待和控制指令。

（上面这一行是原文模块的文档串，一字不差；原文路径 ``app/core/asbn/controls.py``，
转储 ``core/asbn/controls.pyc`` **24,364 字节**，**13 个代码对象**，魔数
``cb 0d 0d 0a``（CPython **3.12**），全部字节码 11,538 字节。``<module>`` 在第 1 行
（96 字节），类 ``ControlsParser`` 在第 17 行（74 字节），9 个方法合计 11,368 字节。）

这一支管的是「代码问题」面板里**控制类语句**那一栏：``SEMAPHORE`` / ``SEND`` /
``TORQ_LIMIT`` / ``STICK`` / ``OCP`` / ``FOLLOW`` 这几条附加控制指令，
无条件 IF 与 IF 块、``WAIT``（含 ``SEMAPHORE`` 与秒数两种形式）、``SELECT`` 与
``SELECT ... ELSE``、``FOR`` 与它的界值。

原文这 9 个方法的逐条指令都摊在 ``_study/tmp60/_raw176_ControlsParser_*.txt``
（按源代码行压成一行的是 ``_sl177_ControlsParser_*.txt``），复刻这里一条条对着写。
原文常量池里 141 条字符串在 ``_study/tmp60/_s176.txt``，本文件里每条话术都能在那份
里逐字找到 —— 找不到的一律不写，写不进去的进 ``NARROWED``。

原文这些方法都读 ``self``（游标、报告、旁注都在 ``self`` 上），复刻照
``asbnmotion.py` 第 175 轮的做法：模块级函数吃一个 ``parser``，类
``ControlsParser`` 只是把名字挂回对象上，方法名与原文一一对应。
"""

import contextlib

import asbnlexer
import asbnparserbase
import asbnprogramcalls
from asbnapplications import _Parser, _Stop
from asbnmodels import _integer
from asbnresources import rule_data
from asbnrules import DIGITAL_OUTPUTS, NUMERIC_OUTPUTS, READ_ONLY_INPUTS

# ---------------------------------------------------------------- 原文的身份
#: 原文路径（``app/`` 那一侧的名字）。
ORIGINAL_MODULE = "app/core/asbn/controls.py"

#: 转储文件的大小与结构（``_pm176.txt`` 第 1 行量的）。
ORIGINAL_BYTES = 24364
CODE_OBJECTS = 13
PYC_MAGIC = "cb0d0d0a"
PYTHON = "3.12"
BYTECODE_TOTAL = 11538

#: ``<module>``（第 1 行）的文档串，一字不差。
ORIGINAL_DOCSTRING = "条件、循环、等待和控制指令。"
MODULE_LINE = 1
MODULE_BYTECODE = 96

#: ``<module>`` 的 ``co_names``，顺序就是池里的顺序（14 条）。
ORIGINAL_NAMES = (
    "__doc__",
    "parser_base",
    "_Stop",
    "decimal",
    "Decimal",
    "struct",
    "models",
    "_integer",
    "rules",
    "DIGITAL_OUTPUTS",
    "NUMERIC_OUTPUTS",
    "READ_ONLY_INPUTS",
    "rule_data",
    "ControlsParser",
)

#: 类的名字、行号、字节码。
CLASS_NAME = "ControlsParser"
CLASS_LINE = 17
CLASS_BYTECODE = 74

#: 原文 ``co_consts`` 里那个 Timer 上限（``additional_control_statement`` 第 49 行用）。
TIMER_OVERFLOW_LIMIT = 2147483647

#: ``TORQ_LIMIT`` 直接数值的上限（第 56 行）与浮点载荷的判定值（第 54 行）。
TORQUE_LIMIT_MAX = 100
TORQUE_FLOAT_CEILING = 101

#: ``TORQ_LIMIT`` 那两句「源编码仍需确认」的触发条件：源文本长度（第 49 行）与 token 号。
TORQUE_TEXT_LENGTH = 39
UNVERIFIED_FLOAT_IDS = (111,)

#: 简单非括号条件最多允许的连接符数（原文从 ``asbn-rules.json`` 读，
#: 话术里把这个数写死了：第 105 行「最多允许 4 个」）。
CONNECTOR_LIMIT = 4

#: ``condition`` 里那两个集合常量（第 172、173 行）：状态词与带符号状态词。
STATE_WORDS = ("ON", "OFF", "ON+", "OFF-")
SIGNED_STATES = ("ON+", "OFF-")

#: 简单条件里「数字 I/O」这一类来源（第 164 / 169 行那两个集合的复刻默认值）。
#: 原文从 ``resources/asbn/asbn-rules.json`` 的 ``constraints`` 读，复刻没有那份 JSON，
#: 用 ``asbnrules`` 里的数字输出表再加 ``GO`` 顶上 —— 见 ``NARROWED``。
DIGITAL_REFERENCES = frozenset(DIGITAL_OUTPUTS) | frozenset(("GO",))

#: 简单条件里「数值寄存器/位置」这一类来源（第 134 行那个集合的复刻默认值）。
NUMERIC_REFERENCES = frozenset(("R", "PR", "AR"))

#: 数字状态条件右侧认的头：数字 I/O 与 ``R``（第 169 行 ``digital | {'R'}``）。
NUMERIC_RHS_HEADS = DIGITAL_REFERENCES | frozenset(("R",))

# ---- 指令头 --------------------------------------------------------------
#: 第 20 行：这些头后面不许带参数，只管 ``finish``。
NO_PARAMETER_HEADS = ("CALMATRIX", "CONCURRENT", "ENDCONCUR")

#: 第 23 行：这些头是「带头名 + 编号」的写法（``SOFTFLOAT[1]`` 一类）。
INDEXED_HEADS = ("SOFTFLOAT", "STITCH", "TIMER_OVERFLOW", "SEMAPHORE")

#: 第 24/25 行那张派发表：头 → 规则号（``SOFTFLOAT`` 与 ``STITCH`` 共用一条规则）。
INDEXED_RULES = {
    "SOFTFLOAT": "control.indexed_modes",
    "STITCH": "control.indexed_modes",
    "TIMER_OVERFLOW": "control.timer_overflow_index",
    "SEMAPHORE": "control.semaphore_state",
}

#: 第 78/79 行那张派发表：``STICK`` / ``OCP`` / ``FOLLOW`` → 规则号。
STATE_RULES = {
    "STICK": "control.stick_detect",
    "OCP": "control.ocp_action",
    "FOLLOW": "control.follow_up",
}

#: 第 26 行：``SOFTFLOAT END`` / ``STITCH END`` 这种两词写法先吃掉两个词。
SIMPLE_END_HEADS = ("SOFTFLOAT", "STITCH")

#: ``additional_control_statement`` 认的全部指令头（第 20/23/39/43/78 行合起来）。
ADDITIONAL_CONTROL_HEADS = NO_PARAMETER_HEADS + INDEXED_HEADS + (
    "SEND", "TORQ_LIMIT") + tuple(STATE_RULES)

#: 这一支认的语句头（``asbnparser.py`` 第 110–125 行的派发表里归到本模块的那些）。
CONTROL_HEADS = ("IF", "FOR", "SELECT", "ELSE", "WAIT")

#: 原文 ``if_statement`` 第 220 行找的那个分隔词、``wait`` 第 254 行找的那个词。
THEN_WORD = "THEN"
TIMEOUT_WORD = "TIMEOUT"

# ---- 规则号（原文常量池逐字，顺序即池里的顺序）----------------------------
RULE_NO_PARAMETERS = "control.additional_no_parameters"
RULE_INDEXED_MODES = "control.indexed_modes"
RULE_TIMER_OVERFLOW = "control.timer_overflow_index"
RULE_SEMAPHORE_STATE = "control.semaphore_state"
RULE_SEND_REGISTER = "control.send_register"
RULE_TORQUE_LIMIT = "control.torque_limit"
RULE_STICK_DETECT = "control.stick_detect"
RULE_OCP_ACTION = "control.ocp_action"
RULE_FOLLOW_UP = "control.follow_up"
RULE_PARENTHESIZED = "expression.parenthesized_states"
RULE_SIMPLE_CONNECTORS = "condition.simple_connectors"
RULE_SIMPLE_COMPARISON = "condition.simple_comparison"
RULE_WAIT_ONLY_OPERANDS = "condition.wait_only_operands"
RULE_PL_SOURCES = "pallet.pl_sources"
RULE_WHOLE_REFERENCE = "condition.whole_reference"
RULE_SIMPLE_RHS = "condition.simple_rhs"
RULE_PL_COMPARISON = "pallet.pl_comparison"
RULE_IF_SYSTEM_ACTION = "if.system_variable_action"
RULE_IF_SR_ALARM = "if.sr_and_alarm_actions"
RULE_IF_IB_ACTIONS = "if.ib_actions"
RULE_IF_INLINE_ACTIONS = "if.inline_actions"
RULE_IF_BLOCK = "if.block_statement"
RULE_SEMAPHORE_STRUCTURE = "wait.semaphore_structure"
RULE_WAIT_SECONDS = "wait.literal_seconds"
RULE_WAIT_FORM = "wait.form_dispatch"
RULE_WAIT_TIMEOUT = "wait.timeout_action"
RULE_SELECT_COMPARISON = "select.comparison_value"
RULE_SELECT_HEAD = "select.head"
RULE_SELECT_CASE = "select.case_action"
RULE_SELECT_OTHERWISE = "select.otherwise"
RULE_FOR_STRUCTURE = "for.statement_structure"
RULE_FOR_BOUND = "for.bound_dispatch"

#: 原文常量池里全部的规则号（32 条，顺序就是池里的顺序）。
RULES = (
    RULE_NO_PARAMETERS,
    RULE_INDEXED_MODES,
    RULE_TIMER_OVERFLOW,
    RULE_SEMAPHORE_STATE,
    RULE_SEND_REGISTER,
    RULE_TORQUE_LIMIT,
    RULE_STICK_DETECT,
    RULE_OCP_ACTION,
    RULE_FOLLOW_UP,
    RULE_PARENTHESIZED,
    RULE_SIMPLE_CONNECTORS,
    RULE_SIMPLE_COMPARISON,
    RULE_WAIT_ONLY_OPERANDS,
    RULE_PL_SOURCES,
    RULE_WHOLE_REFERENCE,
    RULE_SIMPLE_RHS,
    RULE_PL_COMPARISON,
    RULE_IF_SYSTEM_ACTION,
    RULE_IF_SR_ALARM,
    RULE_IF_IB_ACTIONS,
    RULE_IF_INLINE_ACTIONS,
    RULE_IF_BLOCK,
    RULE_SEMAPHORE_STRUCTURE,
    RULE_WAIT_SECONDS,
    RULE_WAIT_FORM,
    RULE_WAIT_TIMEOUT,
    RULE_SELECT_COMPARISON,
    RULE_SELECT_HEAD,
    RULE_SELECT_CASE,
    RULE_SELECT_OTHERWISE,
    RULE_FOR_STRUCTURE,
    RULE_FOR_BOUND,
)

# ---- 话术（原文常量池逐字）-----------------------------------------------
#: ``additional_control_statement`` 那一支（第 33–91 行）。
MSG_SEMAPHORE_EQUALS = "SEMAPHORE 编号后缺少等号 =。"
MSG_SEMAPHORE_PLACEHOLDER = "SEMAPHORE 状态占位的实际值仍需确认。"
MSG_SEMAPHORE_STATE = "SEMAPHORE 右侧需要 ON/OFF 状态。"
MSG_TORQUE_SOURCE = "TORQ_LIMIT 数值的源编码仍需确认。"
MSG_TORQUE_RANGE = "TORQ_LIMIT 直接数值不能超过 100。"
MSG_TORQUE_FLOAT = "TORQ_LIMIT 的浮点载荷、范围和设备编码仍需确认。"
MSG_TORQUE_INDEX = "TORQ_LIMIT 编号分支的设备值与最终效果仍需确认。"
MSG_STICK_DETECT = "STICK 后需要 DETECT，再填写 ON/OFF。"
MSG_STICK_STATE = "STICK DETECT 状态只接受 ON/OFF。"
MSG_OCP_ACTION = "OCP 后需要 START/END。"
MSG_FOLLOW_UP = "FOLLOW 后需要 UP。"

#: ``condition`` 那一支（第 96–184 行）。
MSG_EMPTY_CONDITION = "条件为空，拒绝行为仍需下游或官方对照。"
MSG_MAX_CONNECTORS = "简单非括号条件最多允许 4 个 AND/OR 连接符。"
MSG_MIXED_CONNECTORS = "简单非括号条件不能混用 AND 与 OR。"
MSG_MISSING_CONDITION = "AND/OR 连接符前后缺少条件。"
MSG_MISSING_SOURCE = "简单条件缺少来源。"
MSG_PLACEHOLDER_SOURCE = "简单条件占位来源的实际类型仍需确认。"
MSG_ERR_NUM = "ERR_NUM 不适用于简单 IF 条件。"
MSG_UNCOVERED_LEFT = "该简单条件的左侧类型尚未覆盖。"
MSG_MISSING_OPERATOR = "简单条件缺少已覆盖的比较符 =、<>、<、>、<= 或 >=。"
MSG_MISSING_RHS = "比较符后缺少比较值。"
MSG_PL_COMPARISON = "PL 简单条件只接受等于或不等于比较。"
MSG_PL_RHS = "PL 比较右侧只接受一个整体PL或三项值，不能添加运算式。"
MSG_PL_DATA = "PL 比较的码垛数据和设备内容仍需确认。"
MSG_ON_SIGN = "ON+/OFF- 不适用于简单 IF 条件。"
MSG_NUMERIC_STATE = "该数字状态比较值仍需确认。"
MSG_NUMERIC_RHS = "数字状态条件右侧需要 ON/OFF、数字 I/O 或 R[...]，不接受裸数值。"
MSG_TRAILING_VALUE = "比较值后有多余内容。"

#: ``action`` / ``if_statement`` 那一支（第 194–240 行）。
MSG_SYSTEM_ACTION = "系统变量赋值动作需要使用括号 IF 条件。"
MSG_NO_INLINE_ACTION = " 没有单行 IF 动作入口；需要使用独立语句。"
MSG_IB_ACTION = "IB 不支持作为 IF 动作，请使用独立语句。"
MSG_ACTION_BRANCH = "该动作的参数分支尚未完整恢复。"
MSG_IF_NESTING = "IF/ELSE/ENDIF 的嵌套匹配和 EOF 行为尚待下游验证。"
MSG_IF_STRUCTURE = "IF 条件动作的完整结构尚待确认。"
MSG_UNBRACKETED_ASSIGN = "无括号 IF 条件不进入赋值动作分支。"

#: ``wait`` 那一支（第 249–286 行）。
MSG_SEMAPHORE_TIMEOUT = "WAIT SEMAPHORE 的 TIMEOUT 后需要逗号 ,。"
MSG_SEMAPHORE_DEVICE = "信号量的设备容量和等待结果仍需设备确认。"
MSG_WAIT_CONSTANT = "等待时间常数的源数值和编码仍需确认。"
MSG_REGISTER_WAIT = "寄存器等待时间的实际值尚待确认。"
MSG_WAIT_SEC = "等待时间常数后需要 SEC 单位。"
MSG_WAIT_CLOSE = "等待时间单位缺少右括号 )。"
MSG_WAIT_COMMA = "等待时间的 SEC 单位后应直接结束或接 TIMEOUT，不能先写逗号。"
MSG_TIMEOUT_COMMA = "TIMEOUT 后缺少逗号 ,。"

#: ``select`` / ``select_else`` 那一支（第 289–315 行）。
MSG_SELECT_EQUALS = "SELECT 比较前缺少等号 =。"
MSG_SELECT_VALUE_ACTION = "SELECT 比较值后缺少逗号与动作。"
MSG_SELECT_VALUE = "SELECT 缺少比较值。"
MSG_SELECT_ELSE_COMMA = "SELECT ELSE 动作前缺少逗号 ,。"
MSG_SELECT_ELSE_ACTION = "SELECT ELSE 的逗号后需要 JMP、CALL 动作或 ... 占位符。"

#: ``bound`` / ``for_statement`` 那一支（第 319–346 行）。
MSG_FOR_BOUND = "FOR 缺少界值。"
MSG_FOR_FLOAT = "FOR 界值入口不接受裸浮点数。"
MSG_FOR_MINUS = "FOR 界值入口不接受裸负号；带符号常量需要使用括号形式。"
MSG_FOR_TRAILING = "FOR 的直接常量后有多余内容，该位置不接受裸运算式。"
MSG_FOR_UNKNOWN = "该 FOR 界值形式的完整类型规则尚待确认。"
MSG_FOR_EQUALS = "FOR 循环变量后缺少等号 =。"
MSG_FOR_DIRECTION = "FOR 缺少 TO/DOWNTO。"
MSG_FOR_NESTING = "FOR/ENDFOR 嵌套匹配和运行语义尚待验证。"

#: 名字 → 原文那句话（自检拿它去 ``_s176.txt`` 里逐字核）。
MESSAGES = (
    ("MSG_SEMAPHORE_EQUALS", MSG_SEMAPHORE_EQUALS),
    ("MSG_SEMAPHORE_PLACEHOLDER", MSG_SEMAPHORE_PLACEHOLDER),
    ("MSG_SEMAPHORE_STATE", MSG_SEMAPHORE_STATE),
    ("MSG_TORQUE_SOURCE", MSG_TORQUE_SOURCE),
    ("MSG_TORQUE_RANGE", MSG_TORQUE_RANGE),
    ("MSG_TORQUE_FLOAT", MSG_TORQUE_FLOAT),
    ("MSG_TORQUE_INDEX", MSG_TORQUE_INDEX),
    ("MSG_STICK_DETECT", MSG_STICK_DETECT),
    ("MSG_STICK_STATE", MSG_STICK_STATE),
    ("MSG_OCP_ACTION", MSG_OCP_ACTION),
    ("MSG_FOLLOW_UP", MSG_FOLLOW_UP),
    ("MSG_EMPTY_CONDITION", MSG_EMPTY_CONDITION),
    ("MSG_MAX_CONNECTORS", MSG_MAX_CONNECTORS),
    ("MSG_MIXED_CONNECTORS", MSG_MIXED_CONNECTORS),
    ("MSG_MISSING_CONDITION", MSG_MISSING_CONDITION),
    ("MSG_MISSING_SOURCE", MSG_MISSING_SOURCE),
    ("MSG_PLACEHOLDER_SOURCE", MSG_PLACEHOLDER_SOURCE),
    ("MSG_ERR_NUM", MSG_ERR_NUM),
    ("MSG_UNCOVERED_LEFT", MSG_UNCOVERED_LEFT),
    ("MSG_MISSING_OPERATOR", MSG_MISSING_OPERATOR),
    ("MSG_MISSING_RHS", MSG_MISSING_RHS),
    ("MSG_PL_COMPARISON", MSG_PL_COMPARISON),
    ("MSG_PL_RHS", MSG_PL_RHS),
    ("MSG_PL_DATA", MSG_PL_DATA),
    ("MSG_ON_SIGN", MSG_ON_SIGN),
    ("MSG_NUMERIC_STATE", MSG_NUMERIC_STATE),
    ("MSG_NUMERIC_RHS", MSG_NUMERIC_RHS),
    ("MSG_TRAILING_VALUE", MSG_TRAILING_VALUE),
    ("MSG_SYSTEM_ACTION", MSG_SYSTEM_ACTION),
    ("MSG_NO_INLINE_ACTION", MSG_NO_INLINE_ACTION),
    ("MSG_IB_ACTION", MSG_IB_ACTION),
    ("MSG_ACTION_BRANCH", MSG_ACTION_BRANCH),
    ("MSG_IF_NESTING", MSG_IF_NESTING),
    ("MSG_IF_STRUCTURE", MSG_IF_STRUCTURE),
    ("MSG_UNBRACKETED_ASSIGN", MSG_UNBRACKETED_ASSIGN),
    ("MSG_SEMAPHORE_TIMEOUT", MSG_SEMAPHORE_TIMEOUT),
    ("MSG_SEMAPHORE_DEVICE", MSG_SEMAPHORE_DEVICE),
    ("MSG_WAIT_CONSTANT", MSG_WAIT_CONSTANT),
    ("MSG_REGISTER_WAIT", MSG_REGISTER_WAIT),
    ("MSG_WAIT_SEC", MSG_WAIT_SEC),
    ("MSG_WAIT_CLOSE", MSG_WAIT_CLOSE),
    ("MSG_WAIT_COMMA", MSG_WAIT_COMMA),
    ("MSG_TIMEOUT_COMMA", MSG_TIMEOUT_COMMA),
    ("MSG_SELECT_EQUALS", MSG_SELECT_EQUALS),
    ("MSG_SELECT_VALUE_ACTION", MSG_SELECT_VALUE_ACTION),
    ("MSG_SELECT_VALUE", MSG_SELECT_VALUE),
    ("MSG_SELECT_ELSE_COMMA", MSG_SELECT_ELSE_COMMA),
    ("MSG_SELECT_ELSE_ACTION", MSG_SELECT_ELSE_ACTION),
    ("MSG_FOR_BOUND", MSG_FOR_BOUND),
    ("MSG_FOR_FLOAT", MSG_FOR_FLOAT),
    ("MSG_FOR_MINUS", MSG_FOR_MINUS),
    ("MSG_FOR_TRAILING", MSG_FOR_TRAILING),
    ("MSG_FOR_UNKNOWN", MSG_FOR_UNKNOWN),
    ("MSG_FOR_EQUALS", MSG_FOR_EQUALS),
    ("MSG_FOR_DIRECTION", MSG_FOR_DIRECTION),
    ("MSG_FOR_NESTING", MSG_FOR_NESTING),
)

#: 原文每个方法 → 行号、字节码、指令数、``argcount``、``kwonlyargcount``。
#: 行号/字节/指令数来自 ``_pm176.txt`` 与 ``_raw176_*``（逐条反汇编数出来的）；
#: ``additional_control_statement`` 那两个参数是 ``self`` 与 ``allowed_*`` 之外的写法，
#: 见表里最后两列。
METHOD_TABLE = (
    ("additional_control_statement", 18, 2528, 384, 1, 0),
    ("condition", 94, 2910, 578, 2, 1),
    ("action", 190, 826, 144, 2, 0),
    ("if_statement", 218, 946, 134, 1, 0),
    ("wait", 242, 1940, 277, 1, 0),
    ("select", 288, 464, 70, 1, 0),
    ("select_else", 304, 386, 49, 1, 0),
    ("bound", 317, 466, 89, 2, 0),
    ("for_statement", 333, 718, 116, 1, 0),
)

#: 方法名 → (行, 字节, 指令数)，自检直接对着 METHOD_TABLE 核。
METHOD_BYTES = dict((row[0], (row[1], row[2], row[3])) for row in METHOD_TABLE)

#: 9 个方法的字节码合计（11,538 − 96 − 74）。
METHOD_BYTECODE_SUM = sum(row[2] for row in METHOD_TABLE)


# ---------------------------------------------------------------- 小工具
def _word(token):
    """token 的「词」那一面（大写头名、状态词都在这个字段上）。"""
    return (getattr(token, "word", "") or "").upper()


def _text(token):
    """token 的源文本（标点、数字都看这个）。"""
    return getattr(token, "text", "") or ""


def _kind(token):
    """token 的种类（``integer`` / ``float`` / ``unverified_number`` …）。"""
    return getattr(token, "kind", "") or ""


def _within(word, outputs):
    """``word in outputs``：原文有的那一手是字符串（子串判断），有的是集合。"""
    if isinstance(outputs, str):
        return word in outputs
    return word in (outputs or ())


def _truth(value):
    """原文 ``if x`` 里的真值判定：空列表、``None``、空串都算假。"""
    return bool(value)


def _at_end(parser):
    """游标是不是走到语句末尾了。"""
    return parser.peek() is None


def _peek_word(parser, ahead=0):
    """游标前面第 ``ahead`` 个 token 的词（越界给空串）。"""
    token = parser.peek(ahead)
    return _word(token) if token is not None else ""


def _peek_text(parser, ahead=0):
    """游标前面第 ``ahead`` 个 token 的源文本（越界给空串）。"""
    token = parser.peek(ahead)
    return _text(token) if token is not None else ""


def _index_of(parser, token):
    """某个 token 在语句里的下标（找不到给 -1）。"""
    if token is None:
        return -1
    for position in range(len(parser.tokens)):
        if parser.tokens[position] is token:
            return position
    return -1


def _head_token(parser):
    """语句的第一个 token（原文那句 ``self.tokens[0]``）。"""
    return parser.tokens[0] if parser.tokens else None


# ---------------------------------------------------------------- 桥
class _Rejected(_Stop):
    """``reject`` 用的那一种打断：原文报完不走下一句（见 ``NARROWED``）。"""

    recoverable = False


def _stop(recoverable=True):
    """造一个带 ``recoverable`` 的 ``_Stop``（原文拿它决定吞不吞）。"""
    error = _Stop()
    error.recoverable = recoverable
    return error


@contextlib.contextmanager
def _recover(parser, tokens=None):
    """原文 ``with self.recover(tokens=...)``：这一组读坏了就咽下去。"""
    try:
        yield
    except _Stop:
        pass


def _report(parser, message, rule, token=None):
    """原文 ``self.report(话术, 规则号, token)``。"""
    return parser.report("error", message, rule, token)


def _warn(parser, message, rule, token=None):
    """原文 ``self.emit('warning', 话术, 规则号, token)``。"""
    return parser.report("warning", message, rule, token)


def _unknown(parser, message, token=None):
    """原文 ``self.unknown(话术, 规则号, token)``：不进面板，只记「未确认」。"""
    return parser.unknown(message, token)


def _reject(parser, rule, message, token=None):
    """原文 ``self.reject(话术, 规则号, token)``：报一条，然后打断这一层。"""
    _report(parser, message, rule, token)
    raise _Rejected()


def _expect(parser, text, rule, message):
    """原文 ``self.expect('词', 规则号, 话术)``：吃掉这个词，没有就报。

    原文比的是 ``word``（大写归一），所以 ``WAIT 1.00(sec)`` 里的 ``sec``
    跟 ``SEC`` 是同一个词；复刻的 ``_Parser.expect`` 比的是 ``text``（原样），
    大小写不同时这里先自己吃掉，再交回原路。
    """
    token = parser.peek()
    if (token is not None and _word(token) == text.upper()
            and _text(token) != text):
        parser.take()
        return token
    return parser.expect(text, message, rule)


def _finish(parser, rule):
    """原文 ``self.finish(规则号, ...)``：这一条读完了，把游标推到语句尾。

    原文在这里还会做「尾随内容」的检查，那句检查的话术不在本模块常量池里
    （在 ``parser_base`` 那一支），复刻这里只推游标 —— 见 ``NARROWED``。
    """
    parser.index = len(parser.tokens)


def _numbered_reference(parser, rule, names, annotation=False):
    """原文 ``self.numbered_reference(规则号, {名字}, ...)``：吃掉 ``名字[编号]``。"""
    token = parser.peek()
    if token is None or _word(token) not in names:
        raise _stop(True)
    parser.take()
    if parser.at("["):
        parser.take()
        if not _skip_to(parser, "]"):
            raise _stop(True)
    return token


def _reference(parser, names):
    """原文 ``self.reference({名字})``：吃掉 ``名字[...]`` 整段。"""
    token = parser.peek()
    if token is None or _word(token) not in names:
        raise _stop(True)
    parser.take()
    if parser.at("[", "("):
        opening = _text(parser.peek())
        parser.take()
        closing = "]" if opening == "[" else ")"
        if not _skip_to(parser, closing):
            raise _stop(True)
    return token


def _skip_to(parser, symbol):
    """从游标处一路吃到 ``symbol``（含），吃到给 ``True``。"""
    while parser.more():
        if _text(parser.peek()) == symbol:
            parser.take()
            return True
        parser.take()
    return False


def _find_separator(parser, words):
    """原文 ``self.find_separator({',', ...})``：回下标，找不到回 ``None``。"""
    position = parser.find_separator(tuple(words))
    return position if position >= 0 else None


def _closure_end(parser, opening):
    """``opening`` 处那个 ``[`` 配对的 ``]`` 之后的下标（没有就给语句长度）。

    原文用的是 ``self.closures`` 那张预扫表（``asbnparserbase`` 里叫 ``_prescan``），
    复刻这一层没有那张表，就地数一遍 —— 见 ``NARROWED``。
    """
    depth = 0
    for position in range(opening, len(parser.tokens)):
        text = _text(parser.tokens[position])
        if text in ("[", "("):
            depth += 1
        elif text in ("]", ")"):
            depth -= 1
            if depth <= 0:
                return position + 1
    return len(parser.tokens)


def _split_values(parser, tokens, names):
    """原文 ``self.split_values(tokens, 'AND', 'OR', {...})``：括号外的连接符切开。"""
    parts = []
    connectors = []
    current = []
    depth = 0
    for token in tokens or ():
        text = _text(token)
        if text in ("[", "("):
            depth += 1
        elif text in ("]", ")"):
            if depth > 0:
                depth -= 1
        elif depth == 0 and _word(token) in names:
            parts.append(current)
            connectors.append(token)
            current = []
            continue
        current.append(token)
    parts.append(current)
    return parts, connectors


def _parenthesized(parser, tokens):
    """原文 ``self.parenthesized(tokens)``：括号条件的内部核对。

    那一支在 ``expression.py``（``expression.parenthesized_states`` 这条规则号就是
    它那边的），本轮没搬 —— 这里只把游标推过配对的右括号，见 ``NARROWED``。
    """
    if not tokens:
        return False
    end = _closure_end(parser, parser.index)
    while parser.index < end and parser.more():
        parser.take()
    return True


def _comparison_value(parser, tokens, rule, heads=None):
    """原文 ``self.comparison_value(...)``：比较值那一段的形状核对。

    那一支在 ``expression.py``，本轮没搬，这里只把游标推过比较值，见 ``NARROWED``。
    """
    if not tokens:
        return False
    for _token in tokens:
        if parser.more():
            parser.take()
    return True


def _system_variable(parser, token):
    """原文 ``self.system_variable(token)``：``$`` 系统变量名那一段（未搬）。"""
    if parser.more():
        parser.take()
    return token


def _pl_source(parser):
    """原文 ``self.pl_source()``：``PL[..]`` 右侧的码垛来源（内部没搬）。

    原文这一步吃「一个整体 PL 引用」或「三项值」；本模块只搬了外层两条
    报告（``pallet.pl_comparison`` 的那两条话术），所以这里按这两种形状推到该到的
    位置 —— 见 ``NARROWED``。
    """
    if _word(parser.peek()) == "PL":
        parser.take()
        if parser.at("["):
            parser.take()
            _skip_to(parser, "]")
        return True
    for _ in range(3):
        if not parser.more() or _text(parser.peek()) == ",":
            break
        parser.take()
    return True


def _common_index_value(parser, rule):
    """原文 ``self.common_index_value(规则号)``：编号里那一组值（未搬）。"""
    while parser.more() and _text(parser.peek()) != "]":
        parser.take()
    return True


def _assignment(parser, numeric_output=False):
    """原文 ``self.assignment(...)``：赋值动作（``assignment.py``，本轮没搬）。"""
    while parser.more():
        parser.take()
    return True


def _system_assignment(parser):
    """原文 ``self.system_assignment()``：系统变量赋值（本轮没搬）。"""
    while parser.more():
        parser.take()
    return True


def _read_only_input_assignment(parser):
    """原文 ``self.read_only_input_assignment()``：只读输入赋值（本轮没搬）。"""
    while parser.more():
        parser.take()
    return True


def _ibgn_statement(parser, inline=False):
    """原文 ``self.ibgn_statement(inline=True)``：``IBGN`` 动作（本轮没搬）。"""
    while parser.more():
        parser.take()
    return True


def _call(parser, inline=False):
    """原文 ``self.call(inline=True)``：``CALL`` 那一段。

    这一支在 ``app/asbnprogramcalls.py``（第 1xx 轮搬过），但那一支自带一个
    ``_Parser``（``at_symbol`` / ``skip_to`` / ``output`` 那一套），与这里共用的
    ``asbnapplications._Parser`` 不是同一个类。复刻做法：拿同一批 token 起一个
    那一支的游标，让它跑，再把它的条目与走位接回来 —— 真代码，不是空壳。
    """
    return _delegate(parser, asbnprogramcalls.call)


def _timer(parser):
    """原文 ``self.timer()``：``TIMER`` 那一支（同上，借 ``asbnprogramcalls.timer``）。"""
    return _delegate(parser, asbnprogramcalls.timer)


def _delegate(parser, function):
    """把剩下的 token 交给 ``asbnprogramcalls`` 那一支的游标跑一遍。"""
    inner = asbnprogramcalls._Parser(parser.tokens[parser.index:])
    function(inner)
    parser.index = min(len(parser.tokens), parser.index + int(inner.index))
    for item in getattr(inner, "output", ()):
        parser.problems.append(item)
    return True


# ---------------------------------------------------------------- 9 个方法
def additional_control_statement(parser):
    """原文第 18 行（2,528 字节 / 384 条）：附加控制指令那一片。

    ``CALMATRIX`` / ``CONCURRENT`` / ``ENDCONCUR`` 不许带参数；
    ``SOFTFLOAT`` / ``STITCH`` / ``TIMER_OVERFLOW`` / ``SEMAPHORE`` 带头名编号；
    ``SEND`` 只接 ``R[...]``；``TORQ_LIMIT`` 卡数值与浮点载荷；
    ``STICK`` / ``OCP`` / ``FOLLOW`` 各要一个状态词。
    """
    head = parser.peek()
    word = _word(head)

    if word in NO_PARAMETER_HEADS:
        parser.take()
        return _finish(parser, RULE_NO_PARAMETERS)

    if word in INDEXED_HEADS:
        rule = INDEXED_RULES.get(word, RULE_INDEXED_MODES)
        if word in SIMPLE_END_HEADS and len(parser.tokens) > 1 \
                and _word(parser.tokens[1]) == "END":
            parser.take()
            parser.take()
            return _finish(parser, rule)
        _numbered_reference(parser, rule, {word})
        if word == "SEMAPHORE":
            _expect(parser, "=", rule, MSG_SEMAPHORE_EQUALS)
            value = parser.take()
            if _word(value) == "...":
                _unknown(parser, MSG_SEMAPHORE_PLACEHOLDER, value)
                return _finish(parser, rule)
            if _word(value) not in ("ON", "OFF"):
                _report(parser, MSG_SEMAPHORE_STATE, rule, value)
            return _finish(parser, rule)

    if word == "SEND":
        rule = RULE_SEND_REGISTER
        parser.take()
        _numbered_reference(parser, rule, {"R"})
        return _finish(parser, rule)

    if word == "TORQ_LIMIT":
        rule = RULE_TORQUE_LIMIT
        parser.take()
        value = parser.peek()
        if _kind(value) in ("integer", "float"):
            parser.take()
            if len(_text(value)) > TORQUE_TEXT_LENGTH \
                    or (_kind(value) == "integer"
                        and _integer(value) > TIMER_OVERFLOW_LIMIT):
                _unknown(parser, MSG_TORQUE_SOURCE, value)
            else:
                scalar = _decimal(_text(value))
                if _kind(value) == "float" and scalar is not None \
                        and scalar <= TORQUE_FLOAT_CEILING:
                    scalar = _float32(_text(value), scalar)
                if scalar is not None and scalar > TORQUE_LIMIT_MAX:
                    _report(parser, MSG_TORQUE_RANGE, rule, value)
            if parser.at("%"):
                parser.take()
                return _finish(parser, rule)
        if _kind(value) == "unverified_number" \
                and getattr(value, "token_ids", ()) == UNVERIFIED_FLOAT_IDS:
            parser.take()
            _unknown(parser, MSG_TORQUE_FLOAT, value)
            if parser.at("%"):
                parser.take()
            return _finish(parser, rule)
        if _kind(value) == "unverified_number":
            _unknown(parser, MSG_TORQUE_SOURCE, value)
            return _finish(parser, rule)
        if parser.at("["):
            parser.take()
            with _recover(parser):
                _common_index_value(parser, rule)
            if parser.at("]"):
                parser.take()
            _unknown(parser, MSG_TORQUE_INDEX, value)
        return _finish(parser, rule)

    if word in STATE_RULES:
        rule = STATE_RULES[word]
        parser.take()
        if word == "STICK":
            _expect(parser, "DETECT", rule, MSG_STICK_DETECT)
            value = parser.take()
            if _word(value) not in ("ON", "OFF"):
                _report(parser, MSG_STICK_STATE, rule, value)
            return _finish(parser, rule)
        if word == "OCP":
            value = parser.take()
            if _word(value) not in ("START", "END"):
                _report(parser, MSG_OCP_ACTION, rule, value)
            return _finish(parser, rule)
        _expect(parser, "UP", rule, MSG_FOLLOW_UP)
        return _finish(parser, rule)

    return _finish(parser, "unknown")


def _decimal(text):
    """原文第 53 行：``Decimal(value.text)``，读不动就给 ``None``。"""
    try:
        from decimal import Decimal
        return Decimal((text or "").strip())
    except Exception:
        return None


def _float32(text, fallback):
    """原文第 55 行：``struct.unpack('<f', struct.pack('<f', float(text)))[0]``。"""
    try:
        import struct
        return struct.unpack("<f", struct.pack("<f", float(text)))[0]
    except Exception:
        return fallback


def condition(parser, tokens=None, wait=False):
    """原文第 94 行（2,910 字节 / 578 条）：条件那一段。

    括号条件交给 ``parenthesized``；不带括号的简单条件按 ``AND`` / ``OR`` 切开，
    每一段核对「来源 比较符 比较值」，右侧按数字状态 / ``PL`` 两条路分开看。
    """
    if not tokens:
        _unknown(parser, MSG_EMPTY_CONDITION)
        return

    if _text(tokens[0]) == "(":
        with _recover(parser, tokens=tokens):
            _parenthesized(parser, tokens)
            return
        return

    parts, connectors = _split_values(parser, tokens, {"AND", "OR"})
    limit = _rule_constraint(RULE_SIMPLE_CONNECTORS, "max_connectors",
                             CONNECTOR_LIMIT)
    if len(connectors) > limit:
        anchor = connectors[limit] if len(connectors) > limit else None
        _report(parser, MSG_MAX_CONNECTORS, RULE_SIMPLE_CONNECTORS, anchor)
    words = set(_word(token) for token in connectors)
    if len(words) > 1:
        _report(parser, MSG_MIXED_CONNECTORS, RULE_SIMPLE_CONNECTORS,
                connectors[-1])

    digital = _rule_constraint(RULE_SIMPLE_COMPARISON, "digital_references",
                               DIGITAL_REFERENCES)
    numeric = _rule_constraint(RULE_SIMPLE_COMPARISON, "numeric_references",
                               NUMERIC_REFERENCES)
    operators = set(_rule_constraint(RULE_SIMPLE_COMPARISON, "operators",
                                     ("=", "<>", "<", ">", "<=", ">="))) or set()
    try:
        for part in parts:
            _condition_part(parser, part, connectors, tokens, digital, numeric,
                            operators, wait)
    except _Stop as error:
        if not getattr(error, "recoverable", False):
            raise


def _condition_part(parser, part, connectors, tokens, digital, numeric, operators,
                    wait):
    """``condition`` 里「一段条件」的那一坨（原文第 115–184 行）。"""
    if not part:
        _reject(parser, RULE_SIMPLE_COMPARISON, MSG_MISSING_CONDITION,
                connectors[-1] if connectors else _head_token(parser))
    if part and _text(part[0]) == ":":
        part = part[1:]
    if not part:
        anchor = connectors[-1] if connectors else _head_token(parser)
        _reject(parser, RULE_SIMPLE_COMPARISON, MSG_MISSING_SOURCE, anchor)

    head = part[0]
    start = _index_of(parser, head)
    if start >= 0:
        parser.index = start
    consumed = 1
    if _word(head) == "...":
        _unknown(parser, MSG_PLACEHOLDER_SOURCE, head)
    elif _word(head) == "ERR_NUM":
        if not wait:
            _report(parser, MSG_ERR_NUM, RULE_WAIT_ONLY_OPERANDS, head)
    elif _word(head) == "PL":
        _numbered_reference(parser, RULE_PL_SOURCES, {"PL"})
        consumed = max(1, parser.index - start)
    elif _within(_word(head), digital) or _within(_word(head), numeric):
        _numbered_reference(parser, RULE_WHOLE_REFERENCE, {_word(head)},
                            annotation=_word(head) != "AR")
        consumed = max(1, parser.index - start)
    elif _kind(head) == "system_variable":
        _system_variable(parser, head)
    else:
        _unknown(parser, MSG_UNCOVERED_LEFT, head)
        raise _stop(False)

    if consumed < len(part) and _text(part[consumed]) == ":":
        consumed += 1
    if consumed >= len(part) or _word(part[consumed]) not in (operators | {"..."}):
        anchor = part[min(consumed, len(part) - 1)]
        _reject(parser, RULE_SIMPLE_COMPARISON, MSG_MISSING_OPERATOR, anchor)

    rhs = part[consumed + 1:]
    if rhs and _text(rhs[0]) == ":":
        rhs = rhs[1:]
    if rhs and _text(rhs[-1]) == ":":
        rhs = rhs[:-1]
    if not rhs:
        _reject(parser, RULE_SIMPLE_RHS, MSG_MISSING_RHS, part[consumed])

    if _word(head) == "PL":
        if _word(part[consumed]) not in ("=", "<>"):
            _report(parser, MSG_PL_COMPARISON, RULE_PL_COMPARISON, part[consumed])
        parser.index = max(0, _index_of(parser, rhs[0]))
        _pl_source(parser)
        if parser.index != _index_of(parser, rhs[-1]) + 1:
            _reject(parser, RULE_PL_COMPARISON, MSG_PL_RHS)
        _warn(parser, MSG_PL_DATA, RULE_PL_COMPARISON, head)
        return

    if not _within(_word(head), digital):
        whole = _within(_word(rhs[0]), digital) or _word(rhs[0]) == "PL"
        _comparison_value(parser, rhs,
                          RULE_WHOLE_REFERENCE if whole else RULE_SIMPLE_RHS)
        return

    value = rhs[0]
    if _word(value) in NUMERIC_RHS_HEADS:
        _comparison_value(parser, rhs, RULE_WHOLE_REFERENCE, NUMERIC_RHS_HEADS)
        count = len(rhs)
    elif _word(value) in STATE_WORDS:
        if _word(value) in SIGNED_STATES and not wait:
            _report(parser, MSG_ON_SIGN, RULE_WAIT_ONLY_OPERANDS, value)
        count = 1
    elif _word(value) == "..." or _kind(value) == "identifier" \
            or getattr(value, "number_type_unknown", False):
        _unknown(parser, MSG_NUMERIC_STATE, value)
        raise _stop(False)
    else:
        _reject(parser, RULE_SIMPLE_RHS, MSG_NUMERIC_RHS, value)

    if count < len(rhs):
        _reject(parser, RULE_SIMPLE_RHS, MSG_TRAILING_VALUE, rhs[count])


def _rule_constraint(rule, name, default=None):
    """从 ``rule_data`` 那张表里取一条约束（取不到就用复刻的默认值）。"""
    try:
        table = rule_data() or {}
    except Exception:
        return default
    entry = table.get(rule) if isinstance(table, dict) else None
    if not isinstance(entry, dict):
        return default
    constraints = entry.get("constraints")
    if not isinstance(constraints, dict):
        return default
    return constraints.get(name, default)


def action(parser, allowed_assignments=True):
    """原文第 190 行（826 字节 / 144 条）：``IF`` 后面那个动作。

    系统变量赋值、``SR`` / ``UALM``、只读输入、``JMP`` / ``CALL`` / ``IBGN`` / ``IB``、
    ``R`` / ``PR`` 与数字输出这几条分支走法不同，剩下的进「参数分支未恢复」。
    """
    word = _peek_word(parser)
    if _kind(parser.peek()) == "system_variable":
        if not allowed_assignments:
            _report(parser, MSG_SYSTEM_ACTION, RULE_IF_SYSTEM_ACTION)
        return _system_assignment(parser)
    if word in ("SR", "UALM"):
        _report(parser, word + MSG_NO_INLINE_ACTION, RULE_IF_SR_ALARM)
        return None
    if word in READ_ONLY_INPUTS:
        return _read_only_input_assignment(parser)
    if word == "JMP":
        parser.take()
        return _reference(parser, {"LBL"})
    if word == "CALL":
        return _call(parser, inline=True)
    if word == "IBGN" and _word(_head_token(parser)) == "IF":
        return _ibgn_statement(parser, inline=True)
    if word == "IB" and _word(_head_token(parser)) == "IF":
        _report(parser, MSG_IB_ACTION, RULE_IF_IB_ACTIONS)
        return None
    if allowed_assignments and word in ("R", "PR"):
        return _assignment(parser)
    if allowed_assignments and word in DIGITAL_OUTPUTS:
        return _assignment(parser, True)
    if allowed_assignments and word in NUMERIC_OUTPUTS:
        return _assignment(parser, numeric_output=True)
    _unknown(parser, MSG_ACTION_BRANCH)
    return None


def if_statement(parser):
    """原文第 218 行（946 字节 / 134 条）：``IF`` 块与单行 ``IF``。

    括号条件 + ``THEN`` 那是块语句那一支；带逗号的是单行写法，
    条件在逗号左边，右边是 ``TIMER`` 或一个动作。
    """
    parser.take()
    then = _find_word(parser, THEN_WORD)
    if parser.at("(") and then is not None:
        condition(parser, parser.tokens[parser.index:then])
        parser.then = then
        _unknown(parser, MSG_IF_NESTING, _head_token(parser))
        return _finish(parser, RULE_IF_BLOCK)

    separator = _find_separator(parser, (",",))
    if separator is None:
        _unknown(parser, MSG_IF_STRUCTURE)
        raise _stop(False)
    parenthesized = parser.at("(")
    condition(parser, parser.tokens[parser.index:separator])
    parser.index = separator + 1
    if not parenthesized and _peek_word(parser) in (
            {"R", "PR"} | set(DIGITAL_REFERENCES) | set(NUMERIC_REFERENCES)):
        _report(parser, MSG_UNBRACKETED_ASSIGN, RULE_IF_INLINE_ACTIONS)
    if _peek_word(parser) == "TIMER":
        _timer(parser)
    else:
        action(parser, parenthesized)
    return _finish(parser, RULE_IF_INLINE_ACTIONS)


def _find_word(parser, word):
    """从游标处往右找第一个这个词的 token 的下标（找不到回 ``None``）。"""
    for position in range(parser.index, len(parser.tokens)):
        if _word(parser.tokens[position]) == word:
            return position
    return None


def wait(parser):
    """原文第 242 行（1,940 字节 / 277 条）：``WAIT`` 的两种写法。

    ``WAIT SEMAPHORE[n]`` 那一路要 ``=``、可选的 ``TIMEOUT , LBL[n]``；
    另一路是「秒数 ``SEC``」或「条件」两种，右边都能接 ``, TIMEOUT LBL[n]``。
    """
    parser.take()
    if _peek_word(parser) == "SEMAPHORE":
        rule = RULE_SEMAPHORE_STRUCTURE
        head = _numbered_reference(parser, rule, {"SEMAPHORE"})
        if _peek_word(parser) == TIMEOUT_WORD:
            parser.take()
            _expect(parser, ",", rule, MSG_SEMAPHORE_TIMEOUT)
            _numbered_reference(parser, rule, {"LBL"})
        _warn(parser, MSG_SEMAPHORE_DEVICE, rule, head)
        return _finish(parser, rule)

    timeout = _find_word(parser, TIMEOUT_WORD)
    if timeout is None:
        timeout = len(parser.tokens)
    opening = parser.index
    duration = _peek_kind(parser) in ("integer", "float") \
        or getattr(parser.peek(), "token_ids", ()) == UNVERIFIED_FLOAT_IDS
    if _peek_word(parser) in ("R", "AR"):
        after = _closure_end(parser, opening)
        duration = after < len(parser.tokens) \
            and _word(parser.tokens[after]) in ("SEC", "(")

    if duration:
        if _peek_kind(parser) in ("integer", "float") \
                or getattr(parser.peek(), "token_ids", ()) == UNVERIFIED_FLOAT_IDS:
            value = parser.take()
            if _kind(value) == "unverified_number":
                _unknown(parser, MSG_WAIT_CONSTANT, value)
        else:
            _reference(parser, {"R", "AR"})
            _unknown(parser, MSG_REGISTER_WAIT, _head_token(parser))
        bracketed = parser.at("(")
        if bracketed:
            parser.take()
        _expect(parser, "SEC", RULE_WAIT_SECONDS, MSG_WAIT_SEC)
        if bracketed:
            _expect(parser, ")", RULE_WAIT_SECONDS, MSG_WAIT_CLOSE)
    else:
        condition(parser, parser.tokens[parser.index:timeout], wait=True)
        parser.index = timeout

    if parser.at(","):
        if duration:
            _report(parser, MSG_WAIT_COMMA, RULE_WAIT_TIMEOUT)
        parser.take()
    if _peek_word(parser) == TIMEOUT_WORD:
        parser.take()
        _expect(parser, ",", RULE_WAIT_TIMEOUT, MSG_TIMEOUT_COMMA)
        _reference(parser, {"LBL"})
    rule = RULE_WAIT_TIMEOUT if timeout is not None \
        and timeout < len(parser.tokens) else RULE_WAIT_SECONDS
    return _finish(parser, rule)


def _peek_kind(parser, ahead=0):
    """游标前面第 ``ahead`` 个 token 的种类（越界给空串）。"""
    token = parser.peek(ahead)
    return _kind(token) if token is not None else ""


def select(parser):
    """原文第 288 行（464 字节 / 70 条）：``SELECT R[..] = 值, 动作``。"""
    if _peek_word(parser) == "SELECT":
        parser.take()
        _numbered_reference(parser, RULE_SELECT_COMPARISON, {"R"})
    _expect(parser, "=", RULE_SELECT_HEAD, MSG_SELECT_EQUALS)
    separator = _find_separator(parser, (",",))
    if separator is None:
        _reject(parser, RULE_SELECT_CASE, MSG_SELECT_VALUE_ACTION)
    value = parser.tokens[parser.index:separator]
    if not value:
        _reject(parser, RULE_SELECT_HEAD, MSG_SELECT_VALUE)
    _comparison_value(parser, value, RULE_SELECT_COMPARISON, ("R", "AR"))
    parser.index = separator + 1
    action(parser)
    return _finish(parser, RULE_SELECT_CASE)


def select_else(parser):
    """原文第 304 行（386 字节 / 49 条）：``ELSE , 动作`` 或 ``ELSE , ...``。"""
    parser.take()
    if _peek_word(parser) != "...":
        _expect(parser, ",", RULE_SELECT_OTHERWISE, MSG_SELECT_ELSE_COMMA)
    if _peek_word(parser) == "...":
        parser.take()
    else:
        if _peek_word(parser) not in ("JMP", "CALL", "..."):
            _reject(parser, RULE_SELECT_OTHERWISE, MSG_SELECT_ELSE_ACTION)
        action(parser)
    return _finish(parser, RULE_SELECT_OTHERWISE)


def bound(parser, tokens):
    """原文第 317 行（466 字节 / 89 条）：``FOR`` 的界值入口。

    裸浮点数、裸负号、``CONSTANT`` 后面带东西都不收；只收整数或 ``CONSTANT``。
    """
    if not tokens:
        _reject(parser, RULE_FOR_STRUCTURE, MSG_FOR_BOUND)
    head = tokens[0]
    if _kind(head) == "float" \
            or getattr(head, "token_ids", ()) == UNVERIFIED_FLOAT_IDS:
        _report(parser, MSG_FOR_FLOAT, RULE_FOR_BOUND, head)
    if _text(head) == "-":
        _report(parser, MSG_FOR_MINUS, RULE_FOR_BOUND, head)
    if _kind(head) == "integer" or _word(head) == "CONSTANT":
        if len(tokens) != 1:
            _report(parser, MSG_FOR_TRAILING, RULE_FOR_BOUND, tokens[1])
        return True
    _unknown(parser, MSG_FOR_UNKNOWN, head)
    return False


def for_statement(parser):
    """原文第 333 行（718 字节 / 116 条）：``FOR R[..] = 起 TO/DOWNTO 止``。"""
    parser.take()
    _reference(parser, {"R"})
    _expect(parser, "=", RULE_FOR_STRUCTURE, MSG_FOR_EQUALS)
    direction = _find_separator(parser, ("TO", "DOWNTO"))
    if direction is None:
        _reject(parser, RULE_FOR_STRUCTURE, MSG_FOR_DIRECTION)
    end = len(parser.tokens) if direction is None else direction
    start = len(parser.tokens) if direction is None else direction + 1
    with _recover(parser, tokens=parser.tokens[parser.index:end]):
        bound(parser, parser.tokens[parser.index:end])
    with _recover(parser, tokens=parser.tokens[start:]):
        bound(parser, parser.tokens[start:])
    parser.length = len(parser.tokens)
    _unknown(parser, MSG_FOR_NESTING, _head_token(parser))
    return _finish(parser, RULE_FOR_STRUCTURE)


# ---------------------------------------------------------------- 跑一条语句
#: 语句头 → 这一支的入口（原文 ``parser.py`` 的派发表里归到本模块的那些）。
DISPATCH = {
    "IF": if_statement,
    "FOR": for_statement,
    "SELECT": select,
    "ELSE": select_else,
    "WAIT": wait,
}
for _head in ADDITIONAL_CONTROL_HEADS:
    DISPATCH[_head] = additional_control_statement
del _head

#: 这条语句是不是归本模块管（自检与 ``validator`` 都看它）。
DISPATCH_HEADS = tuple(sorted(DISPATCH))


def _run(tokens):
    """一条语句过一遍分发；返回解析器（``problems`` / ``unknowns`` 都在它身上）。"""
    parser = _Parser(tokens)
    try:
        word = _word(parser.peek())
        handler = DISPATCH.get(word)
        if handler is not None:
            handler(parser)
    except _Stop:
        pass
    return parser


def statement_problems(tokens):
    """一条语句 → 若干 ``PanelProblem``（和面板同一个形）。"""
    if not tokens:
        return []
    if _word(tokens[0]) not in DISPATCH_HEADS:
        return []
    return list(_run(tokens).problems)


def statement_unknowns(tokens):
    """同一条语句上原文那层记下的「未确认」（不进面板，只给自检数）。"""
    if not tokens:
        return []
    if _word(tokens[0]) not in DISPATCH_HEADS:
        return []
    return list(_run(tokens).unknowns)


def _body_tokens(content):
    """``/MN`` 到 ``/POS`` 之间的语句（段标记自己的 prefix 是字符串）。"""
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
    """``   1:  WAIT ... `` 里那个行号和它后面的冒号不属于语句本身，先剔掉。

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


def problems(content):
    """整份程序文本 → 控制这一族的问题条目（进「代码问题」面板）。"""
    found = []
    for tokens in _body_tokens(content):
        found.extend(statement_problems(tokens))
    return found


# ---------------------------------------------------------------- 类外壳
class ControlsParser(object):
    """原文 ``ControlsParser`` 的复刻：把 9 个方法挂回一个对象上。"""

    #: 原文这一支管的那一块。
    KIND = "controls"

    #: 原文类文档串在类体里没有，这里给一句人话。
    DOC = "条件、循环、等待和控制指令。"

    def __init__(self, parser=None):
        self.parser = parser if parser is not None else _Parser(())
        self.then = None
        self.separator = None
        self.timeout = None
        self.length = 0

    @property
    def problems(self):
        """这个实例已经报出来的条目。"""
        return list(getattr(self.parser, "problems", ()))

    @property
    def unknowns(self):
        """原文那层「未确认」（不进面板）。"""
        return list(getattr(self.parser, "unknowns", ()))

    def additional_control_statement(self):
        return additional_control_statement(self.parser)

    def condition(self, tokens=None, wait=False):
        return condition(self.parser, tokens, wait)

    def action(self, allowed_assignments=True):
        return action(self.parser, allowed_assignments)

    def if_statement(self):
        return if_statement(self.parser)

    def wait(self):
        return wait(self.parser)

    def select(self):
        return select(self.parser)

    def select_else(self):
        return select_else(self.parser)

    def bound(self, tokens):
        return bound(self.parser, tokens)

    def for_statement(self):
        return for_statement(self.parser)


# ---------------------------------------------------------------- 覆盖账
#: 原文每个方法 → 复刻落在哪个函数（名字一样，方便对着看）。
SURFACE = (
    ("additional_control_statement", 18, 2528, "additional_control_statement"),
    ("condition", 94, 2910, "condition"),
    ("action", 190, 826, "action"),
    ("if_statement", 218, 946, "if_statement"),
    ("wait", 242, 1940, "wait"),
    ("select", 288, 464, "select"),
    ("select_else", 304, 386, "select_else"),
    ("bound", 317, 466, "bound"),
    ("for_statement", 333, 718, "for_statement"),
)

#: 没照原文做的每一处（做窄了的地方），不许拿猜的东西补。
NARROWED = (
    ("finish 的尾随检查",
     "原文 ``self.finish(规则号, ...)`` 还会查「语句读完还多出内容」，那句话术不在本模块"
     "常量池里（在 ``parser_base`` 那一支），复刻的 ``_finish`` 只把游标推到语句尾。"),
    ("reject 会打断这一层",
     "复刻基类 ``asbnapplications._Parser.reject`` 只报一条然后吃掉一个 token；原文这里"
     "报完必须打断（``condition`` 第 116 行 reject 之后第 118 行立刻用 ``part[0]``，"
     "``bound`` 第 319 行之后立刻用 ``tokens[0]``），所以本模块自己抛 ``_Stop``。"),
    ("numbered_reference / reference 的报错话术",
     "原文这两个帮手在 ``parser_base`` 那一支，它自己那几句话术不在本模块常量池里；"
     "复刻这里只吃 token，缺 ``[`` / ``]`` 就安静打断，不掺别人的话。"),
    ("parenthesized（括号条件内部）",
     "规则号 ``expression.parenthesized_states`` 那一支在 ``expression.py``，本轮没搬；"
     "``_parenthesized`` 只把游标推过配对的右括号。"),
    ("comparison_value（比较值的形状）",
     "同上，``select`` / ``condition`` 都调它；复刻只推游标，不判里面的值。"),
    ("system_variable / pl_source / common_index_value",
     "这三样分别在 ``assignment.py`` 与 ``palletizing.py`` 那一支，本轮没搬；"
     "``_system_variable`` / ``_pl_source`` / ``_common_index_value`` 只吃 token。"),
    ("assignment / system_assignment / read_only_input_assignment / ibgn_statement",
     "``IF`` 的动作里这四支都还没搬（原文的赋值与 IO 那两支模块），"
     "``action`` 认得它们的头，但走进去只是把游标推到语句尾。"),
    ("rule_data 的表格",
     "原文从 ``resources/asbn/asbn-rules.json`` 读 ``constraints``；复刻没有那份 JSON，"
     "``_rule_constraint`` 回默认值（连接符上限 4、比较符六个、数字/数字输出两张集合来自"
     "``asbnrules``）—— 与原文常量池写死的数一致，但路径不同。"),
    ("closures 预扫表",
     "原文 ``wait`` 用 ``self.closures.get(opening, ...)`` 查配对的右括号；复刻这一层没有"
     "那张表，``_closure_end`` 就地数一遍括号。"),
    ("token_indices 记账",
     "原文用 ``self.token_indices[id(token)]`` 记下标来算 ``consumed``；复刻直接用游标"
     "推进了多少格（``parser.index - start``），``+ 10`` 那个偏移量原文没有对应物，"
     "这里按「吃到哪算到哪」处理。"),
    ("two genexpr 的默认值",
     "``if_statement`` 第 220 行与 ``wait`` 第 254 行原文用 ``next(...)`` 没有默认值"
     "（找不到 ``THEN`` / ``TIMEOUT`` 会抛 ``StopIteration``）；复刻的 ``_find_word``"
     "回 ``None``，找不到就不往下查。"),
    ("condition 里那两个集合常量",
     "原文第 172/173 行的两个 ``frozenset`` 常量在反汇编里只看到 ``<set>``，看不到成员；"
     "复刻按话术取 ``ON/OFF/ON+/OFF-`` 与 ``ON+/OFF-`` 两档（见 ``STATE_WORDS``）。"
     "另有一处 ``rhs[0].word in <set>`` 的成员同样没读到，复刻用 ``digital`` 与 ``PL``"
     "两个来源近似。"),
    ("emit 的第三条参数",
     "原文 ``self.emit('warning', 话术, 规则号, token)`` 之后还有别的参数（置信标记一类），"
     "复刻的 ``_warn`` 只报 ``warning`` 级的一条。"),
    ("unknown 的规则号",
     "原文 ``self.unknown(话术, 规则号, token)`` 带规则号；复刻基类 ``unknown(message,"
     " token)`` 不带，规则号只留在本文件的调用点注释里。"),
)

#: 这一支借来的东西（原文有这个、复刻也有，真调用，不是空壳）。
PROVIDED = (
    ("游标", "asbnparserbase.Cursor", "peek / take / at / at_end / more / find_separator"),
    ("报告", "asbnapplications._Parser", "report / expect / unknown / note / warn"),
    ("整数", "asbnmodels._integer", "TORQ_LIMIT 那个 2^31−1 比较"),
    ("集合", "asbnrules", "DIGITAL_OUTPUTS / NUMERIC_OUTPUTS / READ_ONLY_INPUTS"),
    ("规则表", "asbnresources.rule_data", "连接符上限与比较符集合"),
    ("CALL / TIMER", "asbnprogramcalls", "call / timer 真跑一遍，条目并回来"),
    ("语句切分", "asbnlexer.logical_statements", "按 LS 行号与段标记切语句"),
)
