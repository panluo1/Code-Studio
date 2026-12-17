# -*- coding: utf-8 -*-
"""表达式、系统变量和赋值。

（上面这一行是原文模块的文档串，逐字来自 ``app/core/asbn/expressions.py`` 的
``co_consts[0]``。原文转储 36,650 字节、20 个代码对象，魔数 ``cb 0d 0d 0a``
（CPython 3.12）。

这个模块管「等号右边」和「等号左边是不是能写」：``$系统变量 = ...`` 的右侧、
``R/AR/PR/SR`` 与数字量 / 数值量输出的赋值、括号表达式、系统变量名的字符集、
``PULSE`` 时间、字符串函数、只读输入被当赋值目标 ……

原文的结构是 ``class ExpressionsParser`` 里 16 个方法（第 19–492 行），外加模块
级三个共享小件（``_integer`` 等），两个 ``<genexpr>``。复刻照 ``asbnio.py`` /
``asbncontrols.py`` 的老办法：方法写成模块级函数、名字一一对应，最后绑回
``ExpressionsParser`` 上；``problems(tokens)`` 与 ``problems_of(content)`` 给
``validator`` 用。
"""

import asbncontrols
import asbnmodels
from asbnapplications import _Parser, _Stop
from asbnrules import (
    ARITHMETIC,
    COMPARISONS,
    DIGITAL_OUTPUTS,
    NUMERIC_OUTPUTS,
    READ_ONLY_INPUTS,
    REFERENCES,
)

# ---------------------------------------------------------------- 原文身份数
#: 原文模块路径（复刻里没有这份源码，只有打包进 .exe 的字节码）。
ORIGINAL_PATH = "app/core/asbn/expressions.py"

#: 转储出来的 .pyc 字节数。
PYC_BYTES = 36650

#: 文件头魔数（CPython 3.12）。
PYC_MAGIC = "cb0d0d0a"

#: 编出这份字节码的 Python 版本。
PYTHON = "3.12"

#: 20 个代码对象里全部字节码字节数（模块体 + 类体 + 16 个方法 + 2 个生成器）。
BYTECODE_TOTAL = 15858

#: 模块文档串（上面那一行）。
ORIGINAL_DOCSTRING = "表达式、系统变量和赋值。"

#: 模块体在第 1 行，模块体自己的字节码 88 字节。
MODULE_LINE = 1
MODULE_BYTECODE = 88

#: 模块 ``co_names``，14 条，按池里顺序。
ORIGINAL_NAMES = (
    "__doc__", "decimal", "Decimal", "models", "_integer", "rules",
    "ARITHMETIC", "COMPARISONS", "DIGITAL_OUTPUTS", "NUMERIC_OUTPUTS",
    "READ_ONLY_INPUTS", "REFERENCES", "rule_data", "ExpressionsParser",
)

#: 类名、类体行号与字节码。
CLASS_NAME = "ExpressionsParser"
CLASS_LINE = 18
CLASS_BYTECODE = 132

#: 类 ``co_names``，19 条，按池里顺序（三个名字前缀 + 16 个方法名）。
CLASS_NAMES = (
    "__name__", "__module__", "__qualname__", "system_variable",
    "system_assignment", "expression", "expression_operator", "parenthesized",
    "math_register_arguments", "read_only_input_assignment", "flag_assignment",
    "placeholder_assignment", "numeric_value", "split_values", "pulse",
    "string_function", "output_value_end", "assignment",
    "pr_position_expression",
)

#: 16 个方法：（名字, 首行, 字节数）。
METHOD_TABLE = (
    ("system_variable", 19, 544),
    ("system_assignment", 47, 1716),
    ("expression", 83, 1444),
    ("expression_operator", 134, 190),
    ("parenthesized", 144, 3248),
    ("math_register_arguments", 262, 498),
    ("read_only_input_assignment", 278, 300),
    ("flag_assignment", 289, 488),
    ("placeholder_assignment", 301, 518),
    ("numeric_value", 314, 974),
    ("split_values", 347, 296),
    ("pulse", 358, 530),
    ("string_function", 377, 646),
    ("output_value_end", 393, 760),
    ("assignment", 409, 2396),
    ("pr_position_expression", 492, 994),
)

#: 16 个方法的字节数和。
METHOD_BYTES_SUM = 15542

#: 两个生成器表达式：（code 对象名, 所属方法, 行号, 字节数）。它们不算方法。
#: 3.12 里生成器表达式的 code 对象也叫 ``<genexpr>``，所属方法看外层。
GENEXPR_TABLE = (
    ("<genexpr>", "parenthesized", 224, 62),
    ("<genexpr>", "string_function", 382, 34),
)

#: 生成器字节数和。
GENEXPR_BYTES_SUM = 96

# ---------------------------------------------------------------- 规则号
RULE_SYSTEM_VARIABLE_RAW_NAME = "system_variable.raw_name"
RULE_SYSTEM_VARIABLE_NAME = "system_variable.name_encoding"
RULE_SYSTEM_ASSIGNMENT = "system_variable.assignment_rhs"
RULE_PLAIN_OPERAND_SEQUENCE = "expression.numeric_operand_dispatch"
RULE_PLAIN_OPERATOR_LIMIT = "expression.plain_operator_limit"
RULE_PLAIN_OPERATOR_FAMILIES = "expression.plain_operator_families"
RULE_PARENTHESIZED_STATES = "expression.parenthesized_states"
RULE_PARENTHESIZED_SOURCES = "expression.parenthesized_sources"
RULE_MATH_ARGUMENTS = "expression.math_register_arguments"
RULE_SR_STATEMENT = "assignment.sr_statement"
RULE_RHS_DISPATCH = "assignment.rhs_dispatch"
RULE_SR_REFERENCE = "assignment.sr_reference"
RULE_NUMERIC_OPERAND = "expression.numeric_operand_dispatch"
RULE_READ_ONLY_INPUT = "assignment.read_only_input_target"
RULE_UNIMPLEMENTED_STATEMENT = "kernel.unimplemented_statement"
RULE_FLAG_ASSIGNMENT = "assignment.flag_statement"
RULE_PLACEHOLDER_ASSIGNMENT = "assignment.placeholder_statement"
RULE_PULSE_DURATION = "output.pulse_duration"
RULE_STRING_ARGUMENTS = "assignment.string_function_arguments"
RULE_DIGITAL_RHS = "output.digital_rhs"
RULE_NUMERIC_RHS = "output.numeric_rhs"
RULE_EQUALS_TERMINATOR = "assignment.equals_and_terminator"
RULE_SYSTEM_VARIABLE_SOURCE = "assignment.system_variable_source"
RULE_PR_WHOLE_RHS = "assignment.pr_whole_rhs"
RULE_PR_FRAME_SOURCE = "assignment.pr_frame_source"
RULE_KNOWN_TERMINATOR = "assignment.known_terminator"
RULE_PR_POSITION = "assignment.pr_position_expression"
RULE_PR_POSITION_TERMINAL = "assignment.pr_position_terminal_rejection"
RULE_PARENTHESIS_BALANCE = "editor.parenthesis_balance"
RULE_COMMON_DIRECT_INDEX = "reference.common_direct_index"

#: 30 个规则号，按池里顺序（后两条是别处也用的：面板括号结构、引用编号）。
RULES = (
    RULE_SYSTEM_VARIABLE_RAW_NAME,
    RULE_SYSTEM_VARIABLE_NAME,
    RULE_SYSTEM_ASSIGNMENT,
    RULE_PLAIN_OPERAND_SEQUENCE,
    RULE_PLAIN_OPERATOR_LIMIT,
    RULE_PLAIN_OPERATOR_FAMILIES,
    RULE_PARENTHESIZED_STATES,
    RULE_PARENTHESIZED_SOURCES,
    RULE_MATH_ARGUMENTS,
    RULE_SR_STATEMENT,
    RULE_RHS_DISPATCH,
    RULE_SR_REFERENCE,
    RULE_NUMERIC_OPERAND,
    RULE_READ_ONLY_INPUT,
    RULE_UNIMPLEMENTED_STATEMENT,
    RULE_FLAG_ASSIGNMENT,
    RULE_PLACEHOLDER_ASSIGNMENT,
    RULE_PULSE_DURATION,
    RULE_STRING_ARGUMENTS,
    RULE_DIGITAL_RHS,
    RULE_NUMERIC_RHS,
    RULE_EQUALS_TERMINATOR,
    RULE_SYSTEM_VARIABLE_SOURCE,
    RULE_PR_WHOLE_RHS,
    RULE_PR_FRAME_SOURCE,
    RULE_KNOWN_TERMINATOR,
    RULE_PR_POSITION,
    RULE_PR_POSITION_TERMINAL,
    RULE_PARENTHESIS_BALANCE,
    RULE_COMMON_DIRECT_INDEX,
)

#: 规则号 → 中文名（复刻自己起的人话，原文没有这一层）。
RULE_NAMES = {
    RULE_SYSTEM_VARIABLE_RAW_NAME: "系统变量原文",
    RULE_SYSTEM_VARIABLE_NAME: "系统变量名称字符集",
    RULE_SYSTEM_ASSIGNMENT: "系统变量赋值右侧",
    RULE_PLAIN_OPERAND_SEQUENCE: "非括号表达式的操作数序列",
    RULE_PLAIN_OPERATOR_LIMIT: "非括号表达式的运算符上限",
    RULE_PLAIN_OPERATOR_FAMILIES: "非括号表达式的运算符族",
    RULE_PARENTHESIZED_STATES: "括号表达式状态",
    RULE_PARENTHESIZED_SOURCES: "括号表达式的操作数来源",
    RULE_MATH_ARGUMENTS: "数学函数寄存器参数",
    RULE_SR_STATEMENT: "SR 赋值语句",
    RULE_RHS_DISPATCH: "等号右侧分派",
    RULE_SR_REFERENCE: "SR 引用",
    RULE_NUMERIC_OPERAND: "数值操作数分派",
    RULE_READ_ONLY_INPUT: "只读输入当赋值目标",
    RULE_UNIMPLEMENTED_STATEMENT: "尚未覆盖的语句形式",
    RULE_FLAG_ASSIGNMENT: "F/M 标志赋值",
    RULE_PLACEHOLDER_ASSIGNMENT: "占位赋值",
    RULE_PULSE_DURATION: "PULSE 时间",
    RULE_STRING_ARGUMENTS: "字符串函数参数",
    RULE_DIGITAL_RHS: "数字输出右侧",
    RULE_NUMERIC_RHS: "数值量输出右侧",
    RULE_EQUALS_TERMINATOR: "等号与语句终止",
    RULE_SYSTEM_VARIABLE_SOURCE: "系统变量来源",
    RULE_PR_WHOLE_RHS: "PR 整体赋值右侧",
    RULE_PR_FRAME_SOURCE: "PR 坐标系来源",
    RULE_KNOWN_TERMINATOR: "已知终止形式",
    RULE_PR_POSITION: "PR 位置表达式",
    RULE_PR_POSITION_TERMINAL: "PR 位置表达式的终止项",
    RULE_PARENTHESIS_BALANCE: "括号结构（编辑器侧）",
    RULE_COMMON_DIRECT_INDEX: "引用直接编号",
}

# ---------------------------------------------------------------- 话术
MSG_SYSTEM_VARIABLE_RAW = "系统变量原文的源字节编码仍需确认。"
MSG_SYSTEM_VARIABLE_CHARS = "系统变量名称含有不支持的字符或名称内部空白。"
MSG_SYSTEM_VARIABLE_LONG = "系统变量原文超过 511 个源字节。"
MSG_SYSTEM_VARIABLE_PLACEHOLDER = "系统变量占位名称需要设备确认。"
MSG_SYSTEM_VARIABLE_STATIC = "系统变量是否存在、能否读写及值类型仍需设备配置确认。"
MSG_SYSTEM_VARIABLE_TRUNCATE = "系统变量名称超过 31 个源字节，ASBN 编码时会截断。"

MSG_SYSTEM_EQUALS = "系统变量赋值缺少等号 =。"
MSG_SYSTEM_VALUE = "系统变量赋值右侧缺少值。"
MSG_SYSTEM_PLACEHOLDER_VALUE = "系统变量赋值的占位值需要设备确认。"
MSG_SYSTEM_CONSTANT = "CONSTANT 的实际编码值需要设备确认。"
MSG_SYSTEM_NUMBER = "该系统变量赋值数值的源编码仍需确认。"
MSG_SYSTEM_NUMERIC_ONLY = "系统变量赋值此处分派只接受数值常量。"

MSG_OPERAND_NEEDED = "缺少操作数。"
MSG_OPERAND_COLONS = "操作数边界不能连续出现多个冒号。"
MSG_SR_OPERAND_SOURCE = "该 SR 操作数的源数值编码尚未完整覆盖。"
MSG_OPERAND_OPERATOR = "运算符前缺少操作数。"
MSG_OPERAND_KIND = "该操作数的类型或特殊表达式尚未恢复。"
MSG_EXPRESSION_REST = "普通表达式的后续形式尚待确认。"
MSG_OPERAND_ADJACENT = "相邻操作数之间缺少运算符。"
MSG_SR_TAIL = "已完成的 SR 表达式后应结束语句，不能添加其他内容。"
MSG_OPERATOR_OPERAND = "运算符后缺少操作数。"

MSG_PLAIN_OPERATOR_LIMIT = "普通非括号表达式最多允许 5 个运算符。"
MSG_PLAIN_OPERATOR_MIXED = "普通非括号表达式不能混用 +/- 与 */DIV/MOD。"

MSG_EXPRESSION_COLONS = "表达式边界不能连续出现多个冒号。"
MSG_COMMA_TAIL = "独立赋值表达式的逗号退出后应直接结束语句。"
MSG_COMMA_VALUE = "该赋值表达式使用逗号退出，最终编码和值仍需官方确认。"
MSG_CLOSED_TIMEOUT = "独立赋值表达式后需要分号，不能接 TIMEOUT 或 THEN。"
MSG_CLOSED_OPEN = "闭合括号后不能直接再开始括号表达式。"
MSG_NEGATIVE_CONSTANT = "括号负数的完整常量形式尚待确认。"
MSG_ARITHMETIC_REPEAT = "括号表达式中不能连续出现算术运算符。"
MSG_COMPARISON_OPERAND = "比较符前的操作数或表达式不完整。"
MSG_LOGICAL_OPERAND = "逻辑连接符前缺少完整操作数。"
MSG_RESERVED_OPERAND = "完整括号表达式不接受 P、LBL 或裸 VR 作为操作数。"
MSG_PAREN_ADJACENT = "括号表达式中相邻操作数之间缺少运算符。"
MSG_CLOSED_FUNCTION = "已闭合的括号表达式后不能直接添加数学函数。"
MSG_FUNCTION_RANGE = "数学函数参数跨越当前解析范围，暂不能完整检查。"
MSG_REFERENCE_BRACKET = "括号操作数的引用名称后缺少左方括号 [。"
MSG_CLOSED_REFERENCE = "已闭合的括号表达式后不能直接添加引用操作数。"
MSG_PAREN_REFERENCE_RANGE = "括号引用跨越当前解析范围，暂不能完整检查。"
MSG_REFERENCE_RANGE = "该引用跨越当前解析范围，暂不能完整检查。"
MSG_CLOSED_SYSTEM_VARIABLE = "已闭合的括号表达式后不能直接添加系统变量。"
MSG_KEYWORD_OPERAND = "完整表达式不接受此关键字作为操作数或后续内容。"
MSG_PARENTHESIZED_REST = "该括号表达式的扩展操作数或后续形式尚未恢复。"
MSG_ASSIGNMENT_FULL = "独立赋值需要完整表达式；ON/OFF、R 等简写应写在圆括号内。"
MSG_PARENTHESIS_BALANCE = "括号数量不匹配；这是编辑器结构检查，尚无官方行为对照。"
MSG_COMPARISON_CLOSED = "比较符后直接闭合括号，疑似缺少比较值；官方拒绝行为尚未确认。"
MSG_PARENTHESIZED_STATIC = "括号表达式已检查已知引用；完整状态与最终类型尚待官方对照。"

MSG_MATH_BRACKET = "数学函数参数需要左方括号 [，不能使用圆括号。"
MSG_MATH_COMMA = "ATAN2 的两个寄存器参数之间缺少逗号。"
MSG_MATH_REFERENCE = "数学函数参数只接受 R/AR 引用，不能使用裸常量或其他寄存器。"
MSG_MATH_CLOSE = "数学函数参数缺少右方括号 ]，或存在多余参数。"
MSG_MATH_STATIC = "数学函数的寄存器运行值、结果范围及设备效果仍需确认。"

MSG_READ_ONLY_INPUT = " 是只读输入，不能作为赋值目标；只能在条件或表达式中读取。"
MSG_INPUT_UNCOVERED = "该输入引用的语句形式尚未覆盖，当前写法待确认。"

MSG_FLAG_EQUALS = "F/M 标志赋值目标后缺少等号 =。"
MSG_FLAG_VALUE = "F/M 标志赋值右侧缺少完整表达式。"

MSG_PLACEHOLDER_EQUALS = "占位赋值目标后缺少等号 =。"
MSG_PLACEHOLDER_VALUE = "占位赋值右侧缺少完整表达式。"
MSG_PLACEHOLDER_TARGET = "赋值目标是占位内容，实际目标和运行效果仍需确认。"

MSG_NUMBER_NEEDED = "缺少数值。"
MSG_NUMBER_CLOSE = "括号常量缺少右括号 )。"
MSG_NUMBER_SINGLE = "该位置只接受单层括号常量。"
MSG_FLOAT_PAYLOAD = "该浮点常量的数值载荷仍需确认。"
MSG_NEGATIVE_FLOAT_PAYLOAD = "该负浮点常量的数值载荷仍需确认。"
MSG_NUMBER_DYNAMIC = "该数值的动态或占位形式仍需确认。"
MSG_NUMBER_OR_REFERENCE = "此处需要数值常量或该分支支持的寄存器引用。"
MSG_NUMBER_TAIL = "单个数值后有多余内容；该位置不接受普通运算式。"

MSG_PULSE_SOURCE = "该脉冲时间的数值编码和范围仍需确认。"
MSG_PULSE_NUMBER = "PULSE 逗号后需要非负时间常数。"
MSG_PULSE_RANGE = "PULSE 时间常数应为 0～25.5 秒（整数最大为 25）。"
MSG_PULSE_UNIT = "PULSE 时间常数后需要 SEC 单位。"

MSG_STRING_ARITY = " 需要 "
MSG_STRING_ARITY_TAIL = " 个参数，参数之间使用逗号分隔。"
MSG_STRING_TAIL = "字符串函数的单个参数后有多余内容；该位置不接受普通运算式。"
MSG_STRING_STATIC = "字符串函数参数的最终类型和返回值仍需控制器确认。"

MSG_ASSIGN_EQUALS = "赋值目标后缺少等号 =。"
MSG_ASSIGN_VALUE = "赋值右侧缺少操作数。"
MSG_DIGITAL_REST = "该数字输出分支的附加参数或占位行为尚未完整恢复。"
MSG_DIGITAL_NUMBER = "数字输出右侧不接受裸数值；需要 ON/OFF、R/AR 等已确认分支。"
MSG_PR_WHOLE_NUMBER = "PR 整体赋值需要位置来源，不能使用裸数值、状态或普通数值引用。"
MSG_PR_FRAME_WARN = "PR坐标系来源的设备编号、位置类型和运行值仍需确认。"
MSG_PR_SOURCE_REST = "PR 整体赋值的来源类型和设备约束尚未完整恢复。"
MSG_SR_STATIC = "SR 容量、内容和最终值类型仍需设备配置确认。"

MSG_PR_POSITION_WARN = "PR位置来源的运动组、位置数据和运行类型仍需设备确认。"
MSG_PR_POSITION_NUMBER = "PR位置运算此处需要位置来源，不能使用数值或此关键字。"
MSG_PR_POSITION_REST = "此位置运算原子的分派和最终错误返回仍需确认。"
MSG_PR_POSITION_LIMIT = "PR位置运算最多包含6项位置来源和5个运算符。"

#: 全部话术（自检逐条回原文字节码常量池核）。
MESSAGES = (
    MSG_SYSTEM_VARIABLE_RAW,
    MSG_SYSTEM_VARIABLE_CHARS,
    MSG_SYSTEM_VARIABLE_LONG,
    MSG_SYSTEM_VARIABLE_PLACEHOLDER,
    MSG_SYSTEM_VARIABLE_STATIC,
    MSG_SYSTEM_VARIABLE_TRUNCATE,
    MSG_SYSTEM_EQUALS,
    MSG_SYSTEM_VALUE,
    MSG_SYSTEM_PLACEHOLDER_VALUE,
    MSG_SYSTEM_CONSTANT,
    MSG_SYSTEM_NUMBER,
    MSG_SYSTEM_NUMERIC_ONLY,
    MSG_OPERAND_NEEDED,
    MSG_OPERAND_COLONS,
    MSG_SR_OPERAND_SOURCE,
    MSG_OPERAND_OPERATOR,
    MSG_OPERAND_KIND,
    MSG_EXPRESSION_REST,
    MSG_OPERAND_ADJACENT,
    MSG_SR_TAIL,
    MSG_OPERATOR_OPERAND,
    MSG_PLAIN_OPERATOR_LIMIT,
    MSG_PLAIN_OPERATOR_MIXED,
    MSG_EXPRESSION_COLONS,
    MSG_COMMA_TAIL,
    MSG_COMMA_VALUE,
    MSG_CLOSED_TIMEOUT,
    MSG_CLOSED_OPEN,
    MSG_NEGATIVE_CONSTANT,
    MSG_ARITHMETIC_REPEAT,
    MSG_COMPARISON_OPERAND,
    MSG_LOGICAL_OPERAND,
    MSG_RESERVED_OPERAND,
    MSG_PAREN_ADJACENT,
    MSG_CLOSED_FUNCTION,
    MSG_FUNCTION_RANGE,
    MSG_REFERENCE_BRACKET,
    MSG_CLOSED_REFERENCE,
    MSG_PAREN_REFERENCE_RANGE,
    MSG_REFERENCE_RANGE,
    MSG_CLOSED_SYSTEM_VARIABLE,
    MSG_KEYWORD_OPERAND,
    MSG_PARENTHESIZED_REST,
    MSG_ASSIGNMENT_FULL,
    MSG_PARENTHESIS_BALANCE,
    MSG_COMPARISON_CLOSED,
    MSG_PARENTHESIZED_STATIC,
    MSG_MATH_BRACKET,
    MSG_MATH_COMMA,
    MSG_MATH_REFERENCE,
    MSG_MATH_CLOSE,
    MSG_MATH_STATIC,
    MSG_READ_ONLY_INPUT,
    MSG_INPUT_UNCOVERED,
    MSG_FLAG_EQUALS,
    MSG_FLAG_VALUE,
    MSG_PLACEHOLDER_EQUALS,
    MSG_PLACEHOLDER_VALUE,
    MSG_PLACEHOLDER_TARGET,
    MSG_NUMBER_NEEDED,
    MSG_NUMBER_CLOSE,
    MSG_NUMBER_SINGLE,
    MSG_FLOAT_PAYLOAD,
    MSG_NEGATIVE_FLOAT_PAYLOAD,
    MSG_NUMBER_DYNAMIC,
    MSG_NUMBER_OR_REFERENCE,
    MSG_NUMBER_TAIL,
    MSG_PULSE_SOURCE,
    MSG_PULSE_NUMBER,
    MSG_PULSE_RANGE,
    MSG_PULSE_UNIT,
    MSG_STRING_ARITY,
    MSG_STRING_ARITY_TAIL,
    MSG_STRING_TAIL,
    MSG_STRING_STATIC,
    MSG_ASSIGN_EQUALS,
    MSG_ASSIGN_VALUE,
    MSG_DIGITAL_REST,
    MSG_DIGITAL_NUMBER,
    MSG_PR_WHOLE_NUMBER,
    MSG_PR_FRAME_WARN,
    MSG_PR_SOURCE_REST,
    MSG_SR_STATIC,
    MSG_PR_POSITION_WARN,
    MSG_PR_POSITION_NUMBER,
    MSG_PR_POSITION_REST,
    MSG_PR_POSITION_LIMIT,
)

# ---------------------------------------------------------------- 钉住的数
#: 系统变量原文最多 511 个源字节（原文那个 ``511`` 直接印在话术里）。
SYSTEM_VARIABLE_MAXIMUM_SOURCE = 511

#: 系统变量名的上限 31 个源字节（同上）。
SYSTEM_VARIABLE_MAXIMUM_NAME = 31

#: 系统变量名允许的字符（原文那一长串）。
SYSTEM_VARIABLE_CHARACTERS = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$,.@[]_"
)

#: 非括号表达式最多 5 个运算符（原文 ``maximum_operators`` 的默认值，也印在话术里）。
PLAIN_OPERATOR_MAXIMUM = 5

#: 运算符的两族。
PLAIN_OPERATOR_ADD = "add"
PLAIN_OPERATOR_MULTIPLY = "multiply"

#: PULSE 时间上限：25.5 秒，整数写法最大 25。
PULSE_MAXIMUM_SECONDS = 25.5
PULSE_MAXIMUM_INTEGER = 25

#: PR 位置运算最多 6 项来源、5 个运算符。
PR_POSITION_MAXIMUM_ATOMS = 6

#: 语句里用来收尾的词。
STATEMENT_TERMINATORS = ("TIMEOUT", "THEN")

#: 字符串函数名（原文在 ``assignment`` 里点名，常量池里只有这三个）。
STRING_FUNCTIONS = ("STRLEN", "SUBSTR", "FINDSTR")

#: 字符串函数的参数个数。原文从规则表的 ``arities`` 里查，复刻读不到那张表
#: （见 ``NARROWED``），留这个空槽给调用方填；填了才做个数检查。
ARITIES_OVERRIDE = {}

#: 括号里不接受的保留操作数（``!``、``P``、``LBL``、裸 ``VR``）。
PARENTHESIZED_RESERVED = ("!", "P", "LBL", "VR")

#: 逻辑连接词。
LOGICAL_OPERATORS = ("AND", "OR")

#: 括号里上一次读到的东西：算术、比较、都没有。
PAREN_ARITHMETIC = "arithmetic"
PAREN_COMPARISON = "comparison"

#: 数值量输出（原文 ``NUMERIC_OUTPUTS`` 是一个字符串，``in`` 是子串判断；
#: 复刻只认 ``GO`` 这个词，见 ``NARROWED``）。
NUMERIC_HEADS = ("GO",)

#: 可以当赋值目标头的引用词（原文按 ``REFERENCES`` 分派）。
#: 数值量输出（``GO``）自己那一支也在 ``assignment`` 里，所以一并算头。
ASSIGNMENT_HEADS = tuple(sorted(
    set(DIGITAL_OUTPUTS) | set(READ_ONLY_INPUTS) | set(NUMERIC_HEADS)
    | {"AR", "PR", "R", "SR"}
))

#: 走 ``flag_assignment`` 那一支的两个头（``F`` 里子、``M`` 里子）。
FLAG_HEADS = ("F", "M")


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


def _at_end(parser):
    """游标后面还有没有 token。"""
    return parser.peek() is None


def _peek_text(parser):
    """游标那个 token 的原文。"""
    return _text(parser.peek())


def _peek_word(parser):
    """游标那个 token 的词（大写）。"""
    return _word(parser.peek())


def _int_of(token):
    """token 的整数值，读不出来回 ``None``（原文用 ``models._integer``）。"""
    if token is None:
        return None
    try:
        return asbnmodels._integer(token)
    except (TypeError, ValueError, AttributeError):
        return None


def _lookup(path, default=None):
    """按路径读原文那张规则表；复刻没有那份 JSON 就回 ``default``。

    ``resources/asbn/asbn-rules.json`` 不在复刻里（见 ``NARROWED``），所以凡是
    读表的地方都落到默认值：读不到就不做范围检查，只记「未确认」。
    """
    try:
        import asbnresources
        return asbnresources.rule_data(path, default)
    except Exception:
        return default


class _Rejected(_Stop):
    """``reject`` 用的那一种打断：原文报完不走下一句。"""

    recoverable = False


def _report(parser, message, rule, token=None):
    """原文 ``self.report(话术, 规则号, token)``：记一条「错误」。"""
    return parser.report("error", message, rule, token)


def _warn(parser, message, rule, token=None):
    """原文 ``self.emit('warning', 话术, 规则号, token)``。"""
    return parser.report("warning", message, rule, token)


def _unknown(parser, message, token=None):
    """原文 ``self.unknown(话术, token)``：不进面板，只记「未确认」。"""
    return parser.unknown(message, token)


def _reject(parser, rule, message, token=None):
    """原文 ``self.reject(话术, 规则号, token)``：报一条，然后打断这一层。"""
    _report(parser, message, rule, token)
    raise _Rejected()


def _expect(parser, text, rule, message):
    """原文 ``self.expect('词', 规则号, 话术)``：吃掉这个词，没有就报。"""
    token = parser.peek()
    if token is not None and _word(token) == text.upper() and _text(token) != text:
        parser.take()
        return token
    if token is not None and _text(token) == text:
        parser.take()
        return token
    _report(parser, message, rule, token)
    return None


def _finish(parser):
    """这一条读完了，把游标推到语句尾。"""
    parser.index = len(parser.tokens)


def _skip_to(parser, symbol):
    """从游标处一路吃到 ``symbol``（含），吃到给 ``True``。"""
    while parser.more():
        if _text(parser.peek()) == symbol:
            parser.take()
            return True
        parser.take()
    return False


def _index_group(parser):
    """吃掉一段 ``[ … ]``（含方括号）；没有方括号就什么都不吃。

    顺带把「有没有收口」记在 ``parser.group_closed`` 上：语句切片里 ``]`` 跑到
    范围外时它是 ``False``（原文那三句「跨越当前解析范围」就是说这件事）。
    """
    if _peek_text(parser) != "[":
        parser.group_closed = True
        return False
    closed = _skip_to(parser, "]")
    parser.group_closed = closed
    return True


def _current_rule(parser):
    """这一层该用哪个规则号（原文有些方法不自己带，用调用处那一个）。"""
    return getattr(parser, "rule", None) or RULE_EQUALS_TERMINATOR


def _is_operator(token):
    """是不是算术运算符。"""
    if token is None:
        return False
    return _text(token) in ARITHMETIC or _word(token) in ARITHMETIC


def _is_comparison(token):
    """是不是比较符。"""
    if token is None:
        return False
    return _text(token) in COMPARISONS or _word(token) in COMPARISONS


def _same_statement_head(parser):
    """这条语句归不归本模块管（返回分支名或 ``None``）。"""
    token = parser.peek()
    if token is None:
        return None
    if _kind(token) == "system_variable":
        return "system_variable"
    if _text(token) == "...":
        return "placeholder_assignment"
    word = _word(token)
    if word in READ_ONLY_INPUTS:
        return "read_only_input_assignment"
    if word in ASSIGNMENT_HEADS:
        return "assignment"
    return None


# ---------------------------------------------------------------- 系统变量
def system_variable(parser, annotation=False):
    """原文第 19 行（544 字节）：``$名称`` 这一段。

    原文读的是 token 原文：先按 ``" \\t:\\r\\n"`` 削尾，再判 511 字节上限、
    名称字符集、31 字节截断，占位名称记「未确认」，最后落一条静态置信旁注。
    返回名称部分（去掉了开头的 ``$``）。
    """
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_SYSTEM_VARIABLE_RAW_NAME, MSG_SYSTEM_VARIABLE_RAW)
    parser.take()
    raw = _text(token).rstrip(" \t:\r\n")
    #: 原文把 ``...`` 当原名的一部分（``$NAME...`` 是示教器上的占位写法）。复刻的
    #: 分词器把 ``...`` 单独切出来了，这里补回去，好让下面那条占位分支能走到。
    if _peek_text(parser) == "...":
        parser.take()
        raw += "..."
    if not raw:
        _reject(parser, RULE_SYSTEM_VARIABLE_RAW_NAME, MSG_SYSTEM_VARIABLE_RAW,
                token)
    if len(raw) > SYSTEM_VARIABLE_MAXIMUM_SOURCE:
        _report(parser, MSG_SYSTEM_VARIABLE_LONG, RULE_SYSTEM_VARIABLE_RAW_NAME,
                token)
        return raw[1:]
    name = raw[1:] if raw[:1] == "$" else raw
    bad = [ch for ch in name if ch not in SYSTEM_VARIABLE_CHARACTERS]
    if not name or bad:
        _report(parser, MSG_SYSTEM_VARIABLE_CHARS, RULE_SYSTEM_VARIABLE_NAME,
                token)
    elif len(name) > SYSTEM_VARIABLE_MAXIMUM_NAME:
        _warn(parser, MSG_SYSTEM_VARIABLE_TRUNCATE, RULE_SYSTEM_VARIABLE_NAME,
              token)
    if "..." in raw:
        _unknown(parser, MSG_SYSTEM_VARIABLE_PLACEHOLDER, token)
    _unknown(parser, MSG_SYSTEM_VARIABLE_RAW, token)
    parser.note(RULE_SYSTEM_VARIABLE_RAW_NAME, MSG_SYSTEM_VARIABLE_STATIC)
    return name


def system_assignment(parser):
    """原文第 47 行（1,716 字节）：``$名称 = 值`` 的右侧。

    右侧只认四种：``...`` 占位、``CONSTANT``、``R/AR/PR`` 引用、以及带可选负号
    的单层括号数值常量；别的一律报「只接受数值常量」。
    """
    rule = RULE_SYSTEM_ASSIGNMENT
    system_variable(parser)
    if not _expect(parser, "=", rule, MSG_SYSTEM_EQUALS):
        return None
    if _at_end(parser):
        _reject(parser, rule, MSG_SYSTEM_VALUE)
    token = parser.peek()
    text = _text(token)
    word = _word(token)
    if text == "...":
        parser.take()
        _unknown(parser, MSG_SYSTEM_PLACEHOLDER_VALUE, token)
        return None
    if word == "CONSTANT":
        parser.take()
        _skip_to(parser, ")")
        _unknown(parser, MSG_SYSTEM_CONSTANT, token)
        return None
    if word in ("R", "AR", "PR"):
        parser.take()
        _index_group(parser)
        return word
    if text == "-":
        parser.take()
    if _peek_text(parser) == "(":
        parser.take()
        value = _peek_text(parser)
        parser.take()
        if _peek_text(parser) == ")":
            parser.take()
        else:
            _report(parser, MSG_NUMBER_CLOSE, rule)
        token = parser.peek() or parser.last
        if value not in ("", ")") and value[:1].isdigit():
            _unknown(parser, MSG_SYSTEM_NUMBER, token)
            return None
    token = parser.peek()
    if _kind(token) in ("integer", "float", "unverified_number"):
        parser.take()
        _unknown(parser, MSG_SYSTEM_NUMBER, token)
        return None
    _reject(parser, rule, MSG_SYSTEM_NUMERIC_ONLY, token)


# ---------------------------------------------------------------- 表达式
def expression(parser, count=0, *, inline=False):
    """原文第 83 行（1,444 字节）：非括号的「操作数 (运算符 操作数)*」。

    吃到语句尾或读到不是运算符的东西为止；``inline`` 时剩下的内容记「未确认」。
    """
    rule = RULE_PLAIN_OPERAND_SEQUENCE
    family = None
    atoms = 0
    want_operand = True
    while parser.more():
        token = parser.peek()
        text = _text(token)
        if text == ":":
            parser.take()
            if _peek_text(parser) == ":":
                _report(parser, MSG_OPERAND_COLONS, rule, token)
            continue
        if want_operand and atoms == 0 and _is_comparison(token):
            parser.take()
            _report(parser, MSG_OPERAND_OPERATOR, rule, token)
            continue
        if want_operand:
            if not _operand(parser):
                if atoms == 0:
                    _reject(parser, rule, MSG_OPERAND_NEEDED, token)
                _reject(parser, RULE_RHS_DISPATCH, MSG_OPERAND_ADJACENT, token)
            atoms += 1
            want_operand = False
            continue
        if _is_comparison(token):
            parser.take()
            if atoms == 0:
                _report(parser, MSG_OPERAND_OPERATOR, rule, token)
            family = None
            want_operand = True
            continue
        family = expression_operator(parser, atoms - 1, family)
        if family is None:
            if inline and (_word(token) in STATEMENT_TERMINATORS
                           or _kind(token) == "keyword"):
                break
            if atoms == 0:
                _reject(parser, rule, MSG_OPERAND_NEEDED, token)
            _reject(parser, RULE_RHS_DISPATCH, MSG_OPERAND_ADJACENT, token)
        want_operand = True
    if atoms == 0:
        _reject(parser, rule, MSG_OPERAND_NEEDED)
    if want_operand:
        _report(parser, MSG_OPERATOR_OPERAND, rule, None)
    if inline and parser.more():
        _unknown(parser, MSG_EXPRESSION_REST, parser.peek())
    return atoms


def expression_operator(parser, count=0, family=None, strict=False):
    """原文第 134 行（190 字节）：读一个算术运算符，顺带管两族混用与 5 个上限。

    返回 ``"add"`` / ``"multiply"``；游标处不是算术运算符就回 ``None``。
    """
    token = parser.peek()
    if token is None:
        return None
    text = _text(token)
    word = _word(token)
    if text in ("+", "-"):
        this_family = PLAIN_OPERATOR_ADD
    elif text in ("*", "/") or word in ("DIV", "MOD"):
        this_family = PLAIN_OPERATOR_MULTIPLY
    else:
        return None
    parser.take()
    if count >= PLAIN_OPERATOR_MAXIMUM:
        _report(parser, MSG_PLAIN_OPERATOR_LIMIT, RULE_PLAIN_OPERATOR_LIMIT,
                token)
    if family is not None and family != this_family:
        _report(parser, MSG_PLAIN_OPERATOR_MIXED, RULE_PLAIN_OPERATOR_FAMILIES,
                token)
    return this_family


def _operand(parser, nested=False):
    """读一个操作数（``expression`` / ``parenthesized`` 共用）。

    吃到了回 ``True``；游标处不是操作数就一个 token 都不吃、回 ``False``。
    ``nested`` 表示「现在在括号里」，只影响记在哪个规则号上。
    """
    token = parser.peek()
    if token is None:
        return False
    text = _text(token)
    word = _word(token)
    kind = _kind(token)
    if text == "(":
        parenthesized(parser)
        return True
    if text == "-":
        parser.take()
        if _kind(parser.peek()) in ("integer", "float", "unverified_number"):
            parser.take()
        return True
    if word in ("R", "AR", "PR", "P", "TIMER", "SR"):
        parser.take()
        opened = _index_group(parser)
        if opened and not parser.group_closed:
            if nested:
                _report(parser, MSG_PAREN_REFERENCE_RANGE,
                        RULE_PARENTHESIZED_SOURCES, token)
            else:
                _report(parser, MSG_REFERENCE_RANGE, RULE_COMMON_DIRECT_INDEX,
                        token)
        if word == "SR":
            _unknown(parser, MSG_SR_OPERAND_SOURCE, token)
            nxt = parser.peek()
            if nxt is not None and not _is_operator(nxt):
                _report(parser, MSG_SR_TAIL, RULE_SR_STATEMENT, nxt)
        return True
    if kind in ("integer", "float", "unverified_number"):
        parser.take()
        return True
    if kind == "system_variable":
        system_variable(parser)
        return True
    if kind == "identifier":
        parser.take()
        if _peek_text(parser) in ("[", "("):
            if word in STRING_FUNCTIONS:
                string_function(parser, word)
            else:
                math_register_arguments(parser, word)
            return True
        if word in REFERENCES:
            _report(parser, MSG_REFERENCE_BRACKET, RULE_COMMON_DIRECT_INDEX,
                    token)
            return True
        _unknown(parser, MSG_OPERAND_KIND, token)
        return True
    return False


def parenthesized(parser, depth=0, *, inline=False):
    """原文第 144 行（3,248 字节，全模块最大）：一段括号表达式。

    读法：``(`` 之后循环「操作数 / 运算符 / 比较符 / 逻辑词」，遇到 ``)`` 收口、
    遇到 ``,`` 退出并把「逗号退出」这件事交给调用处。返回 ``("closed"|"comma",
    操作数个数)``。
    """
    rule = RULE_PARENTHESIZED_STATES
    if _peek_text(parser) == "(":
        parser.take()
    atoms = 0
    family = None
    want_operand = True
    state = "open"
    while parser.more():
        token = parser.peek()
        text = _text(token)
        word = _word(token)
        if text == ":":
            parser.take()
            if _peek_text(parser) == ":":
                _report(parser, MSG_EXPRESSION_COLONS, rule, token)
            continue
        if text == ")":
            parser.take()
            state = "closed"
            if want_operand and atoms:
                if family == PAREN_COMPARISON:
                    _warn(parser, MSG_COMPARISON_CLOSED, RULE_PARENTHESIS_BALANCE,
                          token)
                else:
                    _report(parser, MSG_ARITHMETIC_REPEAT, rule, token)
            break
        if text == ",":
            parser.take()
            state = "comma"
            break
        if want_operand:
            if text == "(":
                parenthesized(parser, depth + 1)
                atoms += 1
                want_operand = False
                family = None
                continue
            if text == "-":
                parser.take()
                if _kind(parser.peek()) in ("integer", "float",
                                            "unverified_number"):
                    taken = parser.take()
                    _unknown(parser, MSG_NEGATIVE_CONSTANT, taken)
                atoms += 1
                want_operand = False
                continue
            if _is_comparison(token):
                parser.take()
                _report(parser, MSG_COMPARISON_OPERAND, rule, token)
                continue
            if word in LOGICAL_OPERATORS:
                parser.take()
                _report(parser, MSG_LOGICAL_OPERAND, rule, token)
                continue
            if word in PARENTHESIZED_RESERVED:
                parser.take()
                _report(parser, MSG_RESERVED_OPERAND, rule, token)
                _index_group(parser)
                atoms += 1
                want_operand = False
                continue
            if _operand(parser, True):
                atoms += 1
                want_operand = False
                family = None
                continue
            _reject(parser, rule, MSG_PARENTHESIZED_REST, token)
        if _is_comparison(token) or word in LOGICAL_OPERATORS:
            parser.take()
            if atoms == 0:
                _report(parser, MSG_COMPARISON_OPERAND, rule, token)
            family = PAREN_COMPARISON
            want_operand = True
            continue
        new_family = expression_operator(parser, atoms - 1, None)
        if new_family is not None:
            family = PAREN_ARITHMETIC
            want_operand = True
            continue
        if text == "[":
            _report(parser, MSG_PAREN_ADJACENT, rule, token)
            _index_group(parser)
            atoms += 1
            continue
        if _kind(token) == "identifier" or _kind(token) == "keyword":
            _report(parser, MSG_KEYWORD_OPERAND, rule, token)
            parser.take()
            _skip_to(parser, ")")
            continue
        break
    if state == "open":
        _warn(parser, MSG_PARENTHESIS_BALANCE, RULE_PARENTHESIS_BALANCE, None)
    _unknown(parser, MSG_PARENTHESIZED_STATIC, parser.peek())
    if inline and parser.more():
        _unknown(parser, MSG_PARENTHESIZED_REST, parser.peek())
    return state, atoms


def _closed_tail(parser, state):
    """括号收口之后还跟着什么：原文那几支「已闭合的…不能再接…」。"""
    token = parser.peek()
    if token is None:
        return
    text = _text(token)
    word = _word(token)
    kind = _kind(token)
    if state == "comma":
        _unknown(parser, MSG_COMMA_VALUE, token)
        if text != ";":
            _report(parser, MSG_COMMA_TAIL, RULE_PARENTHESIZED_STATES, token)
        return
    if word in STATEMENT_TERMINATORS:
        _report(parser, MSG_CLOSED_TIMEOUT, RULE_EQUALS_TERMINATOR, token)
        return
    if text == "(":
        _report(parser, MSG_CLOSED_OPEN, RULE_PARENTHESIZED_STATES, token)
        return
    if text == "[":
        _report(parser, MSG_CLOSED_REFERENCE, RULE_PARENTHESIZED_SOURCES, token)
        _index_group(parser)
        return
    if kind == "system_variable":
        _report(parser, MSG_CLOSED_SYSTEM_VARIABLE, RULE_PARENTHESIZED_SOURCES,
                token)
        return
    if kind == "identifier" and _word(parser.peek(1)) not in REFERENCES:
        _report(parser, MSG_CLOSED_FUNCTION, RULE_PARENTHESIZED_SOURCES, token)


# ---------------------------------------------------------------- 数学函数
def math_register_arguments(parser, name=""):
    """原文第 262 行（498 字节）：``SIN[R[1]]`` 这种「函数[寄存器]」。

    参数只收 ``R``/``AR`` 引用；``ATAN2`` 两个引用之间必须有逗号；圆括号是错的写法；
    缺右方括号或多出参数都报一条。
    """
    rule = RULE_MATH_ARGUMENTS
    if _peek_text(parser) == "(":
        _report(parser, MSG_MATH_BRACKET, rule)
        _skip_to(parser, ")")
        _unknown(parser, MSG_MATH_STATIC, None)
        return 0
    if _peek_text(parser) != "[":
        _unknown(parser, MSG_MATH_STATIC, None)
        return 0
    parser.take()
    atoms = 0
    comma_seen = False
    while parser.more() and _peek_text(parser) != "]":
        token = parser.peek()
        text = _text(token)
        word = _word(token)
        if text == ",":
            comma_seen = True
            parser.take()
            continue
        if word in ("R", "AR"):
            parser.take()
            opened = _index_group(parser)
            if opened and not parser.group_closed:
                _report(parser, MSG_FUNCTION_RANGE, rule, token)
                return atoms + 1
            atoms += 1
            continue
        if _kind(token) in ("integer", "float", "unverified_number"):
            _report(parser, MSG_MATH_REFERENCE, rule, token)
            parser.take()
            atoms += 1
            continue
        if word in REFERENCES:
            _report(parser, MSG_MATH_REFERENCE, rule, token)
            parser.take()
            _index_group(parser)
            atoms += 1
            continue
        _report(parser, MSG_MATH_REFERENCE, rule, token)
        parser.take()
        atoms += 1
    if _peek_text(parser) == "]":
        parser.take()
    else:
        _report(parser, MSG_MATH_CLOSE, rule)
    if name.upper() == "ATAN2" and atoms >= 2 and not comma_seen:
        _report(parser, MSG_MATH_COMMA, rule)
    _unknown(parser, MSG_MATH_STATIC, None)
    return atoms


# ---------------------------------------------------------------- 专用赋值
def read_only_input_assignment(parser):
    """原文第 278 行（300 字节）：``RI[1] = ...`` 这类只读输入被当目标。

    有 ``=`` 就报「是只读输入」；没有就记「语句形式尚未覆盖」。
    """
    rule = RULE_READ_ONLY_INPUT
    token = parser.peek()
    head = _word(token) or _text(token).upper()
    parser.take()
    _index_group(parser)
    if _peek_text(parser) == "=":
        parser.take()
        _reject(parser, rule, head + MSG_READ_ONLY_INPUT, token)
    _unknown(parser, MSG_INPUT_UNCOVERED, token)
    _report(parser, MSG_INPUT_UNCOVERED, RULE_UNIMPLEMENTED_STATEMENT, token)
    return None


def flag_assignment(parser, head_taken=False):
    """原文第 289 行（488 字节）：``F[1] = ON`` / ``M[2] = ...``。

    ``F``/``M`` 虽然也在 ``DIGITAL_OUTPUTS`` 里，原文给它们单开一支：等号后必须
    有完整表达式。``assignment`` 认出 ``F``/``M`` 就把游标交给这一支
    （``head_taken`` 为真时目标已经读完）。
    """
    rule = RULE_FLAG_ASSIGNMENT
    if not head_taken:
        parser.take()
        _index_group(parser)
    if not _expect(parser, "=", rule, MSG_FLAG_EQUALS):
        return None
    if _at_end(parser):
        _reject(parser, rule, MSG_FLAG_VALUE)
    if _peek_word(parser) in ("ON", "OFF"):
        parser.take()
        return "state"
    return expression(parser)


def placeholder_assignment(parser):
    """原文第 301 行（518 字节）：``... = 值`` 这种占位赋值。"""
    rule = RULE_PLACEHOLDER_ASSIGNMENT
    token = parser.take()
    if not _expect(parser, "=", rule, MSG_PLACEHOLDER_EQUALS):
        return None
    if _at_end(parser):
        _reject(parser, rule, MSG_PLACEHOLDER_VALUE)
    _unknown(parser, MSG_PLACEHOLDER_TARGET, token)
    return expression(parser, 0, inline=True)


# ---------------------------------------------------------------- 数值
def numeric_value(parser, minimum=None, maximum=None, allow_reference=False):
    """原文第 314 行（974 字节）：一处「只收数值」的位置。

    ``minimum``/``maximum`` 给范围（读不到规则表时是 ``None``，不查范围）。
    返回读到的整数值或 ``None``。
    """
    token = parser.peek()
    if token is None:
        _reject(parser, _current_rule(parser), MSG_NUMBER_NEEDED)
    text = _text(token)
    word = _word(token)
    kind = _kind(token)
    if text == "...":
        parser.take()
        _unknown(parser, MSG_NUMBER_DYNAMIC, token)
        return None
    if text == "-":
        parser.take()
        if _peek_text(parser) == "(":
            _reject(parser, _current_rule(parser), MSG_NUMBER_SINGLE, token)
        sign = -1
        token = parser.peek()
        if token is None:
            _reject(parser, _current_rule(parser), MSG_NUMBER_NEEDED)
        text = _text(token)
        word = _word(token)
        kind = _kind(token)
    else:
        sign = 1
    if _peek_text(parser) == "(":
        parser.take()
        inner = parser.peek()
        parser.take()
        if _peek_text(parser) == ")":
            parser.take()
        else:
            _report(parser, MSG_NUMBER_CLOSE, _current_rule(parser), token)
        if _kind(inner) == "float":
            _unknown(parser, MSG_NEGATIVE_FLOAT_PAYLOAD if sign < 0
                     else MSG_FLOAT_PAYLOAD, inner)
        value = _int_of(inner)
        if value is not None:
            value *= sign
        return value
    if allow_reference and word in ("R", "AR", "PR"):
        parser.take()
        _index_group(parser)
        _unknown(parser, MSG_NUMBER_DYNAMIC, token)
        return None
    if kind == "integer":
        parser.take()
        value = _int_of(token)
        if value is not None:
            value *= sign
            if minimum is not None and value < minimum:
                _report(parser, MSG_NUMBER_OR_REFERENCE, _current_rule(parser),
                        token)
            elif maximum is not None and value > maximum:
                _report(parser, MSG_NUMBER_OR_REFERENCE, _current_rule(parser),
                        token)
        nxt = parser.peek()
        if nxt is not None:
            tail = _text(nxt)
            if (tail not in (",", ")", "]", ";") and not _is_operator(nxt)
                    and _word(nxt) != "SEC"):
                _report(parser, MSG_NUMBER_TAIL, _current_rule(parser), nxt)
        return value
    if kind == "float":
        parser.take()
        _unknown(parser, MSG_NEGATIVE_FLOAT_PAYLOAD if sign < 0
                 else MSG_FLOAT_PAYLOAD, token)
        return None
    if kind == "unverified_number":
        parser.take()
        _unknown(parser, MSG_NUMBER_DYNAMIC, token)
        return None
    _reject(parser, _current_rule(parser), MSG_NUMBER_OR_REFERENCE, token)
    return None


def split_values(parser, count=1, closing=None):
    """原文第 347 行（296 字节）：按逗号读固定个数的值。

    这一支原文一句话术都没有，只做结构（读够 ``count`` 个、按需吃掉 ``closing``）。
    """
    values = []
    for _ in range(max(0, count)):
        if _at_end(parser):
            break
        if _peek_text(parser) == ",":
            parser.take()
        token = parser.take()
        if token is None:
            break
        values.append(token)
    if closing is not None and _peek_text(parser) == closing:
        parser.take()
    return values


def pulse(parser):
    """原文第 358 行（530 字节）：``PULSE , 时间 SEC``。

    逗号后一个非负常数，浮点最大 25.5 秒、整数最大 25，后面必须跟 ``SEC``。
    """
    rule = RULE_PULSE_DURATION
    parser.rule = rule
    if _peek_text(parser) == ",":
        parser.take()
    token = parser.peek()
    if token is None or _kind(token) not in ("integer", "float",
                                             "unverified_number"):
        _reject(parser, rule, MSG_PULSE_NUMBER, token)
    parser.take()
    _unknown(parser, MSG_PULSE_SOURCE, token)
    value = None
    if _kind(token) == "float":
        try:
            value = float(_text(token))
        except ValueError:
            value = None
        limit = PULSE_MAXIMUM_SECONDS
    else:
        value = _int_of(token)
        limit = PULSE_MAXIMUM_INTEGER
    if value is not None and (value < 0 or value > limit):
        _report(parser, MSG_PULSE_RANGE, rule, token)
    if _peek_word(parser) == "SEC":
        parser.take()
    else:
        _report(parser, MSG_PULSE_UNIT, rule, parser.peek())
    return value


def string_function(parser, name=""):
    """原文第 377 行（646 字节）：``STRLEN(...)`` / ``SUBSTR(...)`` / ``FINDSTR(...)``。

    参数个数原文按规则表里的 ``arities`` 查（复刻读不到那张表，见 ``NARROWED``），
    所以只做结构：读到 ``)`` 为止，单个参数后还有内容就报一条。
    """
    rule = RULE_STRING_ARGUMENTS
    if _peek_text(parser) == "(":
        _skip_to(parser, ")")
        _unknown(parser, MSG_STRING_STATIC, None)
        return 0
    _index_group(parser)
    if not parser.more():
        _unknown(parser, MSG_STRING_STATIC, None)
        return 0
    arities = ARITIES_OVERRIDE or _lookup(
        ("assignment.string_function_arguments", "constraints", "arities"),
        {}) or {}
    expected = arities.get(name.upper())
    if isinstance(expected, int):
        counted = 0
        while parser.more() and _peek_text(parser) != ")":
            counted += 1
            numeric_value(parser, None, None, True)
            if _peek_text(parser) == ",":
                continue
            break
        if counted != expected:
            _report(parser, name + MSG_STRING_ARITY + str(expected)
                    + MSG_STRING_ARITY_TAIL, rule, parser.peek())
        if _peek_text(parser) == ")":
            parser.take()
        _unknown(parser, MSG_STRING_STATIC, None)
        return counted
    if _peek_text(parser) == ")":
        parser.take()
    token = parser.peek()
    if token is not None:
        _report(parser, MSG_STRING_TAIL, rule, token)
    _unknown(parser, MSG_STRING_STATIC, None)
    return 1


def output_value_end(parser):
    """原文第 393 行（760 字节）：数字输出右侧那个值读完之后收尾。

    这一支原文一句话术都没有：它只吃 ``R/AR`` 引用、``( … )``、``PULSE , n SEC``
    和 ``-`` 这类尾巴。
    """
    token = parser.peek()
    if token is None:
        return None
    text = _text(token)
    word = _word(token)
    if text == "(":
        parenthesized(parser)
        return "expression"
    if word in ("R", "AR"):
        parser.take()
        _index_group(parser)
        return word
    if word == "PULSE":
        parser.take()
        pulse(parser)
        return "pulse"
    if text == "-":
        parser.take()
        if _kind(parser.peek()) in ("integer", "float"):
            parser.take()
        return "negative"
    return None


# ---------------------------------------------------------------- PR 位置
def pr_position_expression(parser):
    """原文第 492 行（994 字节）：``PR[1] = PR[2] + P[3]`` 这种位置运算。

    最多 6 项来源、5 个运算符；数值或关键字当来源要报；读不完的记「未确认」。
    """
    rule = RULE_PR_POSITION
    _warn(parser, MSG_PR_POSITION_WARN, rule, parser.peek())
    atoms = 0
    operators = 0
    while parser.more():
        token = parser.peek()
        text = _text(token)
        word = _word(token)
        if text in ("+", "-"):
            parser.take()
            operators += 1
            continue
        if word in ("P", "PR", "AR", "JPOS", "LPOS"):
            parser.take()
            if word in ("P", "PR", "AR"):
                _index_group(parser)
            atoms += 1
            continue
        if _kind(token) in ("integer", "float", "unverified_number") or (
                word in ("ON", "OFF")):
            _report(parser, MSG_PR_POSITION_NUMBER, RULE_PR_POSITION_TERMINAL,
                    token)
            parser.take()
            atoms += 1
            continue
        _unknown(parser, MSG_PR_POSITION_REST, token)
        parser.take()
    if atoms > PR_POSITION_MAXIMUM_ATOMS or operators > PR_POSITION_MAXIMUM_ATOMS - 1:
        _report(parser, MSG_PR_POSITION_LIMIT, rule, parser.peek())
    return atoms


# ---------------------------------------------------------------- 赋值
def assignment(parser, head="", rule=None, *, strict_tail=False, whole_pr=False):
    """原文第 409 行（2,396 字节）：``R[1] = ...`` / ``DO[1] = ON`` / ``PR[1] = ...``。

    这是本模块的正门：先看等号左边是数字量输出、数值量输出还是寄存器，再按种类分派
    右侧——``ON``/``OFF``、``PULSE``、引用、括号表达式、系统变量、PR 位置来源。
    """
    rule = rule or RULE_EQUALS_TERMINATOR
    parser.rule = rule
    token = parser.take()
    name = head or _word(token) or _text(token).upper()
    _index_group(parser)
    if name == "PR" and whole_pr:
        return _pr_whole(parser, rule)
    if name in FLAG_HEADS:
        return flag_assignment(parser, True)
    if not _expect(parser, "=", rule, MSG_ASSIGN_EQUALS):
        return None
    if _at_end(parser):
        _reject(parser, rule, MSG_ASSIGN_VALUE)
    right = parser.peek()
    rtext = _text(right)
    rword = _word(right)
    rkind = _kind(right)
    if name in DIGITAL_OUTPUTS:
        if rword in ("ON", "OFF"):
            parser.take()
            output_value_end(parser)
            return "state"
        if rword in ("R", "AR"):
            parser.take()
            _index_group(parser)
            return rword
        if rtext == "PULSE":
            parser.take()
            return pulse(parser)
        if rtext == "(":
            state, _atoms = parenthesized(parser)
            _closed_tail(parser, state)
            return "expression"
        if rtext == "...":
            parser.take()
            _unknown(parser, MSG_DIGITAL_REST, right)
            return None
        if rkind in ("integer", "float", "unverified_number") or rtext == "-":
            _report(parser, MSG_DIGITAL_NUMBER, RULE_DIGITAL_RHS, right)
            return output_value_end(parser)
        _unknown(parser, MSG_DIGITAL_REST, right)
        return output_value_end(parser)
    if name in NUMERIC_HEADS or name in NUMERIC_OUTPUTS:
        if rtext == "(":
            state, atoms = parenthesized(parser)
            _closed_tail(parser, state)
            return atoms
        if rkind in ("integer", "float", "unverified_number") or rtext == "-":
            return numeric_value(parser, None, None, False)
        if rtext == "...":
            parser.take()
            _unknown(parser, MSG_DIGITAL_REST, right)
            return None
        return expression(parser, 0, inline=True)
    if name == "SR":
        if rword in STRING_FUNCTIONS:
            parser.take()
            string_function(parser, rword)
            _unknown(parser, MSG_SR_STATIC, right)
            return "string"
        if rword == "SR":
            parser.take()
            _index_group(parser)
            _unknown(parser, MSG_SR_STATIC, right)
            return "copy"
        if rtext == "..." or rtext == "\"\"" or rkind == "string":
            parser.take()
            _unknown(parser, MSG_SR_STATIC, right)
            return "literal"
        _report(parser, MSG_SR_TAIL, RULE_SR_STATEMENT, right)
        return None
    if name == "PR":
        return _pr_whole(parser, rule)
    # R / AR：右侧可以是数值、引用、括号表达式、系统变量
    if rkind == "system_variable":
        system_variable(parser)
        _unknown(parser, MSG_NUMBER_DYNAMIC, right)
        return "system"
    if rtext == "(":
        state, _atoms = parenthesized(parser)
        _closed_tail(parser, state)
        return "expression"
    if rtext == "...":
        parser.take()
        _report(parser, MSG_ASSIGNMENT_FULL, rule, right)
        return None
    return expression(parser, 0, inline=True)


def _pr_whole(parser, rule):
    """``PR[n] = 位置来源`` 那一支（原文在 ``assignment`` 里，规则号 ``pr_whole_rhs``）。"""
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_PR_WHOLE_RHS, MSG_ASSIGN_VALUE)
    text = _text(token)
    word = _word(token)
    kind = _kind(token)
    if word in ("P", "PR", "AR", "JPOS", "LPOS"):
        if word in ("JPOS", "LPOS"):
            parser.take()
            return pr_position_expression(parser)
        parser.take()
        _index_group(parser)
        if _is_operator(parser.peek()):
            return pr_position_expression(parser)
        return word
    if word in ("UFRAME", "UTOOL", "UFRAME_NUM", "UTOOL_NUM"):
        parser.take()
        _index_group(parser)
        _warn(parser, MSG_PR_FRAME_WARN, RULE_PR_FRAME_SOURCE, token)
        return word
    if kind in ("integer", "float", "unverified_number", "string") or (
            word in ("ON", "OFF")):
        _reject(parser, RULE_PR_WHOLE_RHS, MSG_PR_WHOLE_NUMBER, token)
    if text == "(":
        state, atoms = parenthesized(parser)
        _closed_tail(parser, state)
        return atoms
    _unknown(parser, MSG_PR_SOURCE_REST, token)
    return None


# ---------------------------------------------------------------- 跑一条语句
def _bodies():
    """模块级函数 → 它们管得着的那一类语句头（给 ``DISPATCH`` 与自检看）。"""
    return {
        "system_variable": system_assignment,
        "placeholder_assignment": placeholder_assignment,
        "read_only_input_assignment": read_only_input_assignment,
        "assignment": assignment,
    }


#: 「语句头类别 → 入口」：和原文类里那几支一一对应。
DISPATCH = _bodies()

#: 这条语句归不归本模块管（自检与 ``validator`` 都看它）。
DISPATCH_HEADS = tuple(sorted(DISPATCH))


def _run(tokens):
    """一条语句过一遍分发；返回解析器（``problems`` / ``unknowns`` 都在它身上）。"""
    parser = _Parser(tokens)
    try:
        name = _same_statement_head(parser)
        if name is not None:
            DISPATCH[name](parser)
    except _Stop:
        pass
    return parser


def statement_problems(tokens):
    """一条语句 → 若干 ``PanelProblem``（和面板同一个形）。"""
    if not tokens:
        return []
    parser = _Parser(tokens)
    if _same_statement_head(parser) is None:
        return []
    return list(_run(tokens).problems)


def statement_unknowns(tokens):
    """同一条语句上原文那层记下的「未确认」（不进面板，只给自检数）。"""
    if not tokens:
        return []
    parser = _Parser(tokens)
    if _same_statement_head(parser) is None:
        return []
    return list(_run(tokens).unknowns)


def body_statements(content):
    """``/MN``…``/POS`` 之间的每条语句（借 ``asbncontrols`` 那份切法）。"""
    return asbncontrols.body_statements(content)


def problems(content):
    """整份程序 → 若干 ``PanelProblem``（``validator`` 走这一条）。"""
    items = []
    for tokens in body_statements(content):
        items.extend(statement_problems(tokens))
    return items


# ---------------------------------------------------------------- 对象外壳
class ExpressionsParser(object):
    """原文 ``ExpressionsParser`` 的复刻：把 16 个方法挂回一个对象上。"""

    #: 原文这一支管的那一块。
    KIND = "expression"

    #: 类体里没有文档串，这里给一句人话。
    DOC = "表达式、系统变量和赋值。"

    def __init__(self, parser=None):
        self.parser = parser if parser is not None else _Parser(())

    @property
    def problems(self):
        """这个实例已经报出来的条目。"""
        return list(getattr(self.parser, "problems", ()))

    @property
    def unknowns(self):
        """这个实例记下的「未确认」。"""
        return list(getattr(self.parser, "unknowns", ()))

    # ---- 16 个方法：名字与原文一一对应（都是模块级函数绑回来）
    system_variable = system_variable
    system_assignment = system_assignment
    expression = expression
    expression_operator = expression_operator
    parenthesized = parenthesized
    math_register_arguments = math_register_arguments
    read_only_input_assignment = read_only_input_assignment
    flag_assignment = flag_assignment
    placeholder_assignment = placeholder_assignment
    numeric_value = numeric_value
    split_values = split_values
    pulse = pulse
    string_function = string_function
    output_value_end = output_value_end
    assignment = assignment
    pr_position_expression = pr_position_expression


# ---------------------------------------------------------------- 对账表
#: 16 个方法逐一列出（名 / 原文行 / 字节）。
#: 默认配置下确实不会触发的两句：都出自规则表 ``arities`` 那一支的拼句碎片。
UNREACHABLE = (
    MSG_STRING_ARITY,
    MSG_STRING_ARITY_TAIL,
)

SURFACE = tuple(
    "%s  原文第 %d 行  %d 字节" % row
    for row in METHOD_TABLE
)

#: 这一轮**没搬**或**只搬了一半**的地方，逐条写清差什么。
NARROWED = (
    "规则表：原文从 resources/asbn/asbn-rules.json 读好几处约束"
    "（maximum_source_bytes / maximum_name_bytes / maximum_operators / arities / "
    "functions / valid_terminators / trailing_message / known_position_source_tokens / "
    "deferred_tokens / nonterminal_token_ids / whole_pr）。复刻没有这份 JSON，"
    "这些键全部落到默认值：能靠话术里印着的数钉住的（511 / 31 / 5 / 25.5 / 25 / 6）"
    "照钉，其余一律不做范围检查、只记「未确认」，不上面板。",
    "数学函数表：原文认哪些名字是数学函数，靠的是规则表里那份 functions 名单。"
    "复刻读不到，所以 _operand 看到「标识符 + 左方括号」时，把不在 REFERENCES 里、"
    "也不是字符串函数的名字当函数名交给 math_register_arguments；"
    "这样 SIN[R[1]] 不会被冤枉，SIN[5] 会按「只接受 R/AR 引用」报出来。",
    "字符串函数参数个数：话术是「<名> 需要 <n> 个参数，参数之间使用逗号分隔。」，"
    "n 来自规则表的 arities。复刻读不到那张表，所以这句（连同它前后两段拼句）"
    "在默认配置下不会触发；真触发的条件只有 arities 里有整数。",
    "split_values（原文第 347 行）与 output_value_end（原文第 393 行）两支："
    "原文池里这两支一句话术都没有，只有结构动作。复刻照「吃掉这段尾巴」实现，"
    "但它们**确切的调用点**没从字节码里读出来（哪一处调哪一支），按 assignment 的"
    "分支顺序摆的，属于推断。",
    "parenthesized 的 3,248 字节里，操作数来源那一串分支（引用 / 系统变量 / 数学函数 / "
    "关键字 / 保留词）的顺序是按常量池里的先后排的，不是逐条读出来的；"
    "所以「已闭合的括号表达式后不能直接添加…」三句的触发条件比原文宽，"
    "宁可少报不冤枉。",
    "NUMERIC_OUTPUTS 在原文里是一个字符串，`head in NUMERIC_OUTPUTS` 是子串判断"
    "（所以 G / O 这两个词也会走进数值量那一支）。复刻只认 GO 一个词，"
    "少认的那两个词不会误报，只是不会报。",
    "「数字输出右侧不接受裸数值」这句：原文只对确认过的分支放行（ON/OFF、R/AR、"
    "PULSE、括号表达式），复刻按同一张单子放行，单子之外的（比如 P[...]）"
    "只记「未确认」，不报错。",
    "_Stop 的 recoverable：原文 reject 之后要不要往下走由它决定，"
    "复刻的 _Parser.reject 只报一条不打断，所以本模块自己抛 _Rejected。",
    "关键字参数：原文四个 kwonly（annotation / inline / strict_tail / whole_pr）"
    "是从类体常量池里推出来的，含义按名字理解，没有逐条读调用处。",
)

#: 这一轮**已经做到**的（每条都能在自检里找到对应断言）。
PROVIDED = (
    "原文 16 个方法的行号与字节数（METHOD_TABLE）、2 个生成器、"
    "模块体 88 与类体 132 字节、14 条模块 co_names、16 条类 co_names",
    "30 个规则号与 87 条话术全部逐字回到 expressions.pyc 常量池核过（_t178.py 第 4–6 节）",
    "系统变量赋值 / 占位赋值 / 只读输入当目标 / 数字量输出 / 数值量输出 / "
    "R·AR·PR·SR 赋值 / PULSE 时间 / 字符串函数 / 括号表达式 / 数学函数参数 / "
    "PR 位置运算十二支的分支与报告",
    "非括号表达式的 5 个运算符上限与两族混用检查",
    "接进 validator.validate → 「代码问题」面板（自检把 problems 换成计数器验过一次）",
)
