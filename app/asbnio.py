# -*- coding: utf-8 -*-
"""通信、I/O 和专用过程指令。

（上面这一行是原文模块的文档串，一字不差；原文路径 ``app/core/asbn/io.py``，
转储 ``core/asbn/io.pyc`` **35,751 字节**，**14 个代码对象**，魔数 ``cb 0d 0d 0a``
（CPython **3.12**），全部字节码 15,874 字节。``<module>`` 在第 1 行（108 字节），
类 ``IoParser`` 在第 23 行（108 字节），12 个方法合计 15,658 字节。）

这一支管的是「代码问题」面板里**通信、I/O 与专用过程**那一栏：``PS`` / ``RCV`` /
``RSR`` / ``PNIO`` / ``IBGN`` / ``IB`` / ``LVC`` / ``APC`` 这八条指令，加上
``remaining_mn_statement`` 里那一把专用过程指令——``AUTOZONE`` / ``SAMPLE`` /
``WAITCONV`` / ``SD``/``SEL`` 的 ``CONTACTOR`` / ``SE`` / ``TOOL``。

原文这 12 个方法的逐条指令都摊在 ``_study/tmp60/_cnt177.txt``（每个方法的行号、
字节数、指令条数），复刻这里一条条对着写。原文常量池里的字符串在
``_study/tmp60/_s177.txt``，本文件里每条话术、每个规则号都能在那份里逐字找到——
找不到的一律不写，写不进去的进 ``NARROWED``。

原文这些方法都读 ``self``（游标、报错、旁注都在 ``self`` 上），复刻照
``asbnmotion.py``（第 175 轮）与 ``asbncontrols.py``（第 176 轮）的做法：模块级函数
吃一个 ``parser``，类 ``IoParser`` 只是把名字挂回对象上，方法名与原文一一对应。
"""

import contextlib
import re
import struct

import asbncontrols
import asbnlexer
from asbnapplications import _Parser, _Stop
from asbnmodels import _integer
from asbnresources import rule_data
from asbnrules import ARITHMETIC, REFERENCES

# ---------------------------------------------------------------- 原文的身份
#: 原文路径（``app/`` 那一侧的名字）。
ORIGINAL_MODULE = "app/core/asbn/io.py"

#: 转储文件的大小与结构（``_cnt177.txt`` 那一轮量的）。
ORIGINAL_BYTES = 35751
CODE_OBJECTS = 14
PYC_MAGIC = "cb0d0d0a"
PYTHON = "3.12"
BYTECODE_TOTAL = 15874

#: ``<module>``（第 1 行）的文档串，一字不差。
ORIGINAL_DOCSTRING = "通信、I/O 和专用过程指令。"
MODULE_LINE = 1
MODULE_BYTECODE = 108

#: ``<module>`` 的 ``co_names``，顺序就是池里的顺序（16 条）。
ORIGINAL_NAMES = (
    "__doc__",
    "re",
    "struct",
    "lexer",
    "_lex_line",
    "models",
    "Statement",
    "Token",
    "_integer",
    "parser_base",
    "_Stop",
    "rules",
    "ARITHMETIC",
    "REFERENCES",
    "rule_data",
    "IoParser",
)

#: 类 ``IoParser`` 在第 23 行，类体 108 字节。
CLASS_NAME = "IoParser"
CLASS_LINE = 23
CLASS_BYTECODE = 108

# ---------------------------------------------------------------- 数
#: ``PS`` 的 R/AR 参数编号范围（原文那句「1～16383」）。
PS_REFERENCE_MINIMUM = 1
PS_REFERENCE_MAXIMUM = 16383

#: ``PS`` 两种单位的词与它们各自的单位记号。
PS_UNIT_DISTANCE = "distance"
PS_UNIT_TIME = "time"
PS_UNIT_WORDS = {PS_UNIT_DISTANCE: "MM", PS_UNIT_TIME: "SEC"}

#: ``PS`` 常量两种单位的名字（拼范围话术用）。
PS_UNIT_NAMES = {PS_UNIT_DISTANCE: "距离", PS_UNIT_TIME: "时间"}

#: ``PS`` 常量按单位收的种类（距离只收整数，时间整数浮点都收）。
PS_SIGNED_KINDS = {PS_UNIT_DISTANCE: ("integer",), PS_UNIT_TIME: ("integer", "float")}

#: ``IB`` 的编号上限（原文「第一个整数编号不能超过 255」与「均应为 0～255」）。
IB_NUMBER_LIMIT = 255

#: ``IBGN`` 的编号范围与 ``REC`` 模式多出来的那个数。
IBGN_NUMBER_MINIMUM = 0
IBGN_NUMBER_MAXIMUM = 16
IBGN_REC_LIMIT = 99

#: ``LVC``/``APC`` 的模型编号是「有符号 16 位」。
LVC_SIGNED_MINIMUM = -32768
LVC_SIGNED_MAXIMUM = 32767

#: 占位符（原文各处 ``...``）。
PLACEHOLDER = "..."

#: ``IB`` 那两条正则，原文常量池里一字不差。
IB_SCIENTIFIC_PATTERN = r"(?:\d+(?:\.\d*)?|\.\d+)[eE][+-]?\d+"
IB_INTEGER_PATTERN = r"^[\t\r\n\v\f]*([+-]?)([0-9]+)"
IB_SCIENTIFIC = re.compile(IB_SCIENTIFIC_PATTERN)
IB_INTEGER_HEAD = re.compile(IB_INTEGER_PATTERN)

# ---------------------------------------------------------------- 规则号
#: 原文常量池里的规则号（每条都能在 ``io.pyc`` 的常量里逐字找到）。
RULE_PS_SIGNED = "ps.signed_parameters"
RULE_PS_ACTION = "ps.action_dispatch"
RULE_RCV = "control.receive_register_labels"
RULE_RSR = "control.rsr_assignment"
RULE_PNIO = "control.pnio_attach_detach"
RULE_IBGN = "control.ibgn_entry"
RULE_IBGN_IF = "if.ib_actions"
RULE_IB = "control.ib_attach_detach"
RULE_IB_TEXT = "control.ib_original_text"
RULE_IB_RAW = "ib_text"
RULE_LVC = "control.lvc_apc_motion"
RULE_INDEX = "reference.common_direct_index"
RULE_PR_COMPONENT = "reference.pr_component"
RULE_AUTOZONE = "control.autozone_statement"
RULE_SAMPLE = "control.sample_statement"
RULE_WAITCONV = "control.waitconv_statement"
RULE_CONTACTOR = "press.contactor_statement"
RULE_SE = "press.se_statement"
RULE_TOOL = "control.tool_attachment"

#: 本模块用到的规则号（自检逐个回原文常量池核）。
RULES = (
    RULE_PS_SIGNED,
    RULE_PS_ACTION,
    RULE_RCV,
    RULE_RSR,
    RULE_PNIO,
    RULE_IBGN,
    RULE_IBGN_IF,
    RULE_IB,
    RULE_IB_TEXT,
    RULE_IB_RAW,
    RULE_LVC,
    RULE_INDEX,
    RULE_PR_COMPONENT,
    RULE_AUTOZONE,
    RULE_SAMPLE,
    RULE_WAITCONV,
    RULE_CONTACTOR,
    RULE_SE,
    RULE_TOOL,
)

RULE_NAMES = {
    RULE_PS_SIGNED: "PS_SIGNED",
    RULE_PS_ACTION: "PS_ACTION",
    RULE_RCV: "RCV",
    RULE_RSR: "RSR",
    RULE_PNIO: "PNIO",
    RULE_IBGN: "IBGN",
    RULE_IBGN_IF: "IBGN_IF",
    RULE_IB: "IB",
    RULE_IB_TEXT: "IB_TEXT",
    RULE_IB_RAW: "IB_RAW",
    RULE_LVC: "LVC",
    RULE_INDEX: "INDEX",
    RULE_PR_COMPONENT: "PR_COMPONENT",
    RULE_AUTOZONE: "AUTOZONE",
    RULE_SAMPLE: "SAMPLE",
    RULE_WAITCONV: "WAITCONV",
    RULE_CONTACTOR: "CONTACTOR",
    RULE_SE: "SE",
    RULE_TOOL: "TOOL",
}

# ---------------------------------------------------------------- 话术
# ``PS`` 参数（原文第 24 行那一支）
MSG_PS_OPEN = "PS 的 R/AR 参数缺少左方括号 [。"
MSG_PS_PLACEHOLDER = "PS 参数编号占位的实际值仍需确认。"
MSG_PS_REF_RANGE = "PS 参数的直接 R/AR 编号应为 1～16383。"
MSG_PS_REF_ALIAS = "PS 参数编号的别名或源编码仍需确认。"
MSG_PS_REF_ONLY = "PS 参数只接受直接 R/AR 编号或占位，不能使用组、分量或间接引用。"
MSG_PS_CLOSE = "PS 参数引用缺少右方括号 ]，或带有多余参数。"
MSG_PS_REGISTER = "PS 寄存器参数的设备容量、运行值和注释保存仍需确认。"
MSG_PS_SIGNED_SOURCE = "PS 有符号常量的源数值编码仍需确认。"
MSG_PS_TIME_UNVERIFIED = "PS 时间常量的数值载荷和范围仍需确认。"
MSG_PS_SIGNED_KIND = "PS 距离的符号后需要整数，时间的符号后需要整数或浮点数。"
MSG_PS_RANGE_OVERFLOW = "PS 常量的源数值或符号运算溢出仍需确认。"
MSG_PS_RANGE_HEAD = "PS "
MSG_PS_RANGE_MIDDLE = "常量应为 "
MSG_PS_RANGE_DASH = "～"
MSG_PS_RANGE_TAIL = "。"
MSG_PS_FLOAT_OVERFLOW = "PS 浮点常量的转换溢出仍需官方确认。"
MSG_PS_DYNAMIC = "PS 参数的动态别名或源数值格式尚未完整恢复。"
MSG_PS_SIGN = "PS 常量前需要显式 + 或 -；也可使用直接 R/AR 参数。"
MSG_PS_UNIT_HEAD = "参数后需要 "
MSG_PS_UNIT_TAIL = " 单位。"

# ``PS`` 语句（原文第 75 行）
MSG_PS_ACTION_PLACEHOLDER = "PS 动作的占位或动态别名尚未完整恢复。"
MSG_PS_ACTION = "PS 参数后需要该入口支持的赋值、输出、IF 或 TC_ONLINE 动作。"
MSG_PS_EFFECT = "PS 参数的最终编码及动作执行效果仍需官方确认。"

# ``RCV``（原文第 93 行）
MSG_RCV_SOURCE = "RCV 来源的动态别名尚未覆盖，当前只确认 R 引用入口。"
MSG_RCV_TAIL = "RCV 的首个标签后只能结束语句或接 TIMEOUT。"
MSG_RCV_EFFECT = "RCV 的设备接收效果、寄存器值和标签目标仍需确认。"

# ``RSR``（原文第 113 行）
MSG_RSR_EQUALS = "RSR 目标后缺少等号 =。"
MSG_RSR_STATE_SOURCE = "RSR 状态的动态别名或源数值编码尚未覆盖。"
MSG_RSR_RIGHT = ("RSR 右侧需要 ENABLE/DISABLE 或专用占位分支，"
                 "不能使用 ON/OFF、裸数值或 R 来源。")
MSG_RSR_EFFECT = "RSR 的设备状态、编号容量及占位值仍需确认。"

# ``PNIO``（原文第 131 行）
MSG_PNIO_DYNAMIC = "PNIO 动作的动态别名尚未覆盖。"
MSG_PNIO_ACTION = "PNIO 后需要 ATTACH 或 DETACH 动作。"
MSG_PNIO_PARTIAL = "PNIO 编号及后续参数的完整检查仍需官方构建确认。"
MSG_PNIO_PLACEHOLDER = "PNIO 编号占位编码为 0，实际设备效果仍需确认。"
MSG_PNIO_ALIAS = "PNIO 编号的动态别名或源数值编码尚未覆盖。"
MSG_PNIO_NUMBER = "PNIO 动作后需要直接整数编号或省略号占位。"
MSG_PNIO_EFFECT = "PNIO 附加或解除的实际执行效果仍需设备确认。"

# ``IBGN``（原文第 153 行）
MSG_IBGN_DYNAMIC = "IBGN 动作的动态别名尚未覆盖。"
MSG_IBGN_ACTION = "IBGN 后需要 START 或 END，前面可加 REC。"
MSG_IBGN_IN_IF = "IF 动作内不支持 IBGN END 或 REC END，请使用独立语句。"
MSG_IBGN_OPEN = "IBGN 动作编号缺少左方括号 [。"
MSG_IBGN_SOURCE = "IBGN 编号的源数值编码尚未覆盖。"
MSG_IBGN_PLACEHOLDER = "IBGN 编号占位的实际含义仍需设备确认。"
MSG_IBGN_NUMBER = "IBGN 编号需要直接整数或省略号占位。"
MSG_IBGN_RANGE = "IBGN 编号应为 0～16；REC 模式还允许 99。"
MSG_IBGN_CLOSE = "IBGN 编号缺少右方括号 ]，或有多余内容。"
MSG_IBGN_WARN = "IBGN 的设备支持和执行状态仍需配置确认。"

# ``IB``（原文第 181 行）
MSG_IB_DYNAMIC = "IB 动作的动态别名尚未覆盖。"
MSG_IB_ACTION = "IB 后需要 ATTACH 或 DETACH。"
MSG_IB_MISSING = "IB 动作后缺少编号或省略号占位。"
MSG_IB_TOO_LONG = "IB 原文超过已确认的源缓冲范围，当前无法完整检查。"
MSG_IB_UNREADABLE = "IB 动作后缺少可读取的编号。"
MSG_IB_PLACEHOLDER_END = "IB 编号占位后应直接结束语句。"
MSG_IB_PLACEHOLDER_ZERO = "IB 编号占位编码为零，实际效果仍需设备确认。"
MSG_IB_INT_SOURCE = "IB 整数的源数值类型尚未覆盖。"
MSG_IB_FIRST_LIMIT = "IB 的第一个整数编号不能超过 255。"
MSG_IB_SECOND_LEX = "IB 第二个整数的源词法尚未覆盖。"
MSG_IB_TWO_INT = "IB 整数写法需要连续两项直接整数。"
MSG_IB_SECOND_SOURCE = "IB 第二个整数的源数值类型尚未覆盖。"
MSG_IB_TWO_EFFECT = "IB 双整数写法的实际编号和后续原文仍需确认。"
MSG_IB_DECIMAL_BOTH = "IB 小数编号必须在小数点两侧都有整数编号。"
MSG_IB_DECIMAL_READ = "IB 小数点两侧都需要可读取的整数编号。"
MSG_IB_DECIMAL_RANGE = "IB 小数点两侧的编号均应为 0～255。"
MSG_IB_ENCODING = "IB 编号的原文查找、字节编码和后续内容仍需确认。"
MSG_IB_ALIAS = "IB 编号的动态别名或源数值类型尚未覆盖。"
MSG_IB_NUMBER = "IB 编号需要两项直接整数、小数形式编号或省略号占位。"
MSG_IB_WARN = "IB 的设备支持和附加、解除效果仍需配置确认。"

# ``LVC``/``APC``（原文第 245 行）
MSG_LVC_OPEN = "LVC/APC 开始指令的模型编号缺少左方括号 [。"
MSG_LVC_SIGNED16 = "原模型编号截为有符号 16 位，不能套普通编号上限；实际编码仍需确认。"
MSG_LVC_PLACEHOLDER = "LVC/APC 模型占位编码为 0，实际模型含义仍需确认。"
MSG_LVC_ALIAS = "LVC/APC 模型编号的别名或源数值编码尚未覆盖。"
MSG_LVC_ONLY_INT = "LVC/APC 模型编号需要直接整数或省略号，不接受 R/AR、组或分量。"
MSG_LVC_CLOSE = "LVC/APC 模型编号缺少右方括号 ]，不能添加注释或运算。"
MSG_LVC_LIMIT_HEAD = "模型编号须与设备的 "
MSG_LVC_LIMIT_TAIL = " 比较，当前缺少该配置。"
MSG_LVC_PERCENT = "LVC/APC 模型编号后的参数缺少百分号 %，或参数数量不符。"
MSG_LVC_PARTIAL = "开始指令的附加参数已作局部结构检查，完整含义和设备效果仍需确认。"
MSG_LVC_END = "该运动模式结束或切换指令的实际效果仍需设备确认。"

# 数值来源（原文第 273 / 298 / 332 行那三支）
MSG_PR_OPEN = "PR 引用缺少左方括号 [。"
MSG_PR_COMPONENT = "PR 分量引用缺少下标。"
MSG_PR_WHOLE = "PR 数值来源必须指定分量，不能使用整体 PR。"
MSG_PR_CLOSE = "PR 引用缺少右方括号 ]，或存在多余分量。"
MSG_NUMERIC_REF = "数值引用的运行值、类型和设备容量仍需确认。"
MSG_NUMERIC_PLACEHOLDER = "占位数值的实际类型和值仍需确认。"
MSG_NUMERIC_CONST = "该常量的源数值编码仍需确认。"
MSG_NUMERIC_PAREN_SINGLE = "该数值来源只接受单常量及可选负号，括号内不能使用引用或运算式。"
MSG_NUMERIC_CONST_RANGE = "该常量超出已覆盖的源数值编码范围。"
MSG_NUMERIC_PAREN_CLOSE = "单常量括号缺少右括号 )，括号内不能添加运算式。"
MSG_NUMERIC_DYNAMIC = "该动态数值来源尚未恢复。"
MSG_NUMERIC_NEEDED = "此处需要已支持的数值来源，不能使用状态、文本、标志或整体位置。"

# 其余 ``/MN`` 专用过程（原文第 347 行 ``remaining_mn_statement``）
MSG_AZ_OPEN = "AUTOZONE START 缺少左方括号 [。"
MSG_AZ_DYNAMIC = "AUTOZONE 的动态编号名称尚未恢复。"
MSG_AZ_CLOSE = "AUTOZONE START 缺少右方括号 ] 或有多余参数。"
MSG_AZ_ACTION = "AUTOZONE 后需要 START 或 END。"
MSG_AZ_EFFECT = "AUTOZONE 的调度编号与设备执行效果仍需确认。"
MSG_SAMPLE_OPEN = "SAMPLE START 缺少左方括号 [。"
MSG_SAMPLE_REF = "SAMPLE 的寄存器运行值仍需设备确认。"
MSG_SAMPLE_CLOSE = "SAMPLE START 缺少右方括号 ] 或有多余参数。"
MSG_SAMPLE_ACTION = "SAMPLE 后需要 START 或 END。"
MSG_SAMPLE_ENCODING = "SAMPLE 使用双字节编码，采样效果与编码后的值仍需确认。"
MSG_WAITCONV_OPEN = "WAITCONV 缺少左方括号 [。"
MSG_WAITCONV_REF = "WAITCONV 的寄存器运行值与引用注释缓存仍需确认。"
MSG_WAITCONV_CLOSE = "WAITCONV 缺少右方括号 ] 或有多余参数。"
MSG_WAITCONV_ENCODING = "WAITCONV 的符号位与编号采用专用编码，设备效果仍需确认。"
MSG_CONTACTOR_NEEDED = "SD/SEL 后需要 CONTACTOR。"
MSG_CONTACTOR_OPEN = "CONTACTOR 缺少左方括号 [。"
MSG_CONTACTOR_EQUALS = "WC 后缺少等号 =。"
MSG_CONTACTOR_COMMA = "WC 编号后缺少逗号 ,。"
MSG_CONTACTOR_STATE = "CONTACTOR 此处需要 CLOSE 或 OPEN。"
MSG_CONTACTOR_CLOSE = "CONTACTOR 缺少右方括号 ]。"
MSG_CONTACTOR_WARN = "SD/SEL CONTACTOR 需要应用模式2和可用的焊接设备配置。"
MSG_SE_BOUNDARY = "SE 首字段的原文 token 边界尚未覆盖。"
MSG_SE_COLON = "SE 首字段后缺少冒号 :。"
MSG_SE_REF = "SE 的寄存器运行值仍需设备确认。"
MSG_SE_PLACEHOLDER = "SE 的值占位仍需设备确认。"
MSG_SE_CLOSE = "SE 缺少右方括号 ] 或有多余参数。"
MSG_SE_ENTRY = "SE 首字段未经原入口校验，实际设备含义仍需确认。"
MSG_SE_DEVICE = "运动 SE 需要至少一个焊接设备；默认设备来自配置。"
MSG_SE_MODE5 = "SE 需要应用模式5及至少一个焊接设备；默认设备来自配置。"
MSG_TOOL_ACTION = "TOOL 后需要 ATTACH 或 DETACH。"
MSG_TOOL_OPEN = "TOOL 动作缺少左方括号 [。"
MSG_TOOL_REF = "TOOL 的寄存器运行值仍需设备确认。"
MSG_TOOL_PLACEHOLDER = "TOOL 的工具编号占位仍需确认。"
MSG_TOOL_CLOSE = "TOOL 动作缺少右方括号 ] 或有多余参数。"
MSG_TOOL_MASK = "TOOL 的编号经过专用掩码编码，工具容量和执行效果仍需设备确认。"

#: 本模块写出来的话术（自检逐条回原文常量池核；按名字排，方便对数）。
MESSAGES = (
    ("MSG_PS_OPEN", MSG_PS_OPEN),
    ("MSG_PS_PLACEHOLDER", MSG_PS_PLACEHOLDER),
    ("MSG_PS_REF_RANGE", MSG_PS_REF_RANGE),
    ("MSG_PS_REF_ALIAS", MSG_PS_REF_ALIAS),
    ("MSG_PS_REF_ONLY", MSG_PS_REF_ONLY),
    ("MSG_PS_CLOSE", MSG_PS_CLOSE),
    ("MSG_PS_REGISTER", MSG_PS_REGISTER),
    ("MSG_PS_SIGNED_SOURCE", MSG_PS_SIGNED_SOURCE),
    ("MSG_PS_TIME_UNVERIFIED", MSG_PS_TIME_UNVERIFIED),
    ("MSG_PS_SIGNED_KIND", MSG_PS_SIGNED_KIND),
    ("MSG_PS_RANGE_OVERFLOW", MSG_PS_RANGE_OVERFLOW),
    ("MSG_PS_RANGE_HEAD", MSG_PS_RANGE_HEAD),
    ("MSG_PS_RANGE_MIDDLE", MSG_PS_RANGE_MIDDLE),
    ("MSG_PS_RANGE_DASH", MSG_PS_RANGE_DASH),
    ("MSG_PS_RANGE_TAIL", MSG_PS_RANGE_TAIL),
    ("MSG_PS_FLOAT_OVERFLOW", MSG_PS_FLOAT_OVERFLOW),
    ("MSG_PS_DYNAMIC", MSG_PS_DYNAMIC),
    ("MSG_PS_SIGN", MSG_PS_SIGN),
    ("MSG_PS_UNIT_HEAD", MSG_PS_UNIT_HEAD),
    ("MSG_PS_UNIT_TAIL", MSG_PS_UNIT_TAIL),
    ("MSG_PS_ACTION_PLACEHOLDER", MSG_PS_ACTION_PLACEHOLDER),
    ("MSG_PS_ACTION", MSG_PS_ACTION),
    ("MSG_PS_EFFECT", MSG_PS_EFFECT),
    ("MSG_RCV_SOURCE", MSG_RCV_SOURCE),
    ("MSG_RCV_TAIL", MSG_RCV_TAIL),
    ("MSG_RCV_EFFECT", MSG_RCV_EFFECT),
    ("MSG_RSR_EQUALS", MSG_RSR_EQUALS),
    ("MSG_RSR_STATE_SOURCE", MSG_RSR_STATE_SOURCE),
    ("MSG_RSR_RIGHT", MSG_RSR_RIGHT),
    ("MSG_RSR_EFFECT", MSG_RSR_EFFECT),
    ("MSG_PNIO_DYNAMIC", MSG_PNIO_DYNAMIC),
    ("MSG_PNIO_ACTION", MSG_PNIO_ACTION),
    ("MSG_PNIO_PARTIAL", MSG_PNIO_PARTIAL),
    ("MSG_PNIO_PLACEHOLDER", MSG_PNIO_PLACEHOLDER),
    ("MSG_PNIO_ALIAS", MSG_PNIO_ALIAS),
    ("MSG_PNIO_NUMBER", MSG_PNIO_NUMBER),
    ("MSG_PNIO_EFFECT", MSG_PNIO_EFFECT),
    ("MSG_IBGN_DYNAMIC", MSG_IBGN_DYNAMIC),
    ("MSG_IBGN_ACTION", MSG_IBGN_ACTION),
    ("MSG_IBGN_IN_IF", MSG_IBGN_IN_IF),
    ("MSG_IBGN_OPEN", MSG_IBGN_OPEN),
    ("MSG_IBGN_SOURCE", MSG_IBGN_SOURCE),
    ("MSG_IBGN_PLACEHOLDER", MSG_IBGN_PLACEHOLDER),
    ("MSG_IBGN_NUMBER", MSG_IBGN_NUMBER),
    ("MSG_IBGN_RANGE", MSG_IBGN_RANGE),
    ("MSG_IBGN_CLOSE", MSG_IBGN_CLOSE),
    ("MSG_IBGN_WARN", MSG_IBGN_WARN),
    ("MSG_IB_DYNAMIC", MSG_IB_DYNAMIC),
    ("MSG_IB_ACTION", MSG_IB_ACTION),
    ("MSG_IB_MISSING", MSG_IB_MISSING),
    ("MSG_IB_TOO_LONG", MSG_IB_TOO_LONG),
    ("MSG_IB_UNREADABLE", MSG_IB_UNREADABLE),
    ("MSG_IB_PLACEHOLDER_END", MSG_IB_PLACEHOLDER_END),
    ("MSG_IB_PLACEHOLDER_ZERO", MSG_IB_PLACEHOLDER_ZERO),
    ("MSG_IB_INT_SOURCE", MSG_IB_INT_SOURCE),
    ("MSG_IB_FIRST_LIMIT", MSG_IB_FIRST_LIMIT),
    ("MSG_IB_SECOND_LEX", MSG_IB_SECOND_LEX),
    ("MSG_IB_TWO_INT", MSG_IB_TWO_INT),
    ("MSG_IB_SECOND_SOURCE", MSG_IB_SECOND_SOURCE),
    ("MSG_IB_TWO_EFFECT", MSG_IB_TWO_EFFECT),
    ("MSG_IB_DECIMAL_BOTH", MSG_IB_DECIMAL_BOTH),
    ("MSG_IB_DECIMAL_READ", MSG_IB_DECIMAL_READ),
    ("MSG_IB_DECIMAL_RANGE", MSG_IB_DECIMAL_RANGE),
    ("MSG_IB_ENCODING", MSG_IB_ENCODING),
    ("MSG_IB_ALIAS", MSG_IB_ALIAS),
    ("MSG_IB_NUMBER", MSG_IB_NUMBER),
    ("MSG_IB_WARN", MSG_IB_WARN),
    ("MSG_LVC_OPEN", MSG_LVC_OPEN),
    ("MSG_LVC_SIGNED16", MSG_LVC_SIGNED16),
    ("MSG_LVC_PLACEHOLDER", MSG_LVC_PLACEHOLDER),
    ("MSG_LVC_ALIAS", MSG_LVC_ALIAS),
    ("MSG_LVC_ONLY_INT", MSG_LVC_ONLY_INT),
    ("MSG_LVC_CLOSE", MSG_LVC_CLOSE),
    ("MSG_LVC_LIMIT_HEAD", MSG_LVC_LIMIT_HEAD),
    ("MSG_LVC_LIMIT_TAIL", MSG_LVC_LIMIT_TAIL),
    ("MSG_LVC_PERCENT", MSG_LVC_PERCENT),
    ("MSG_LVC_PARTIAL", MSG_LVC_PARTIAL),
    ("MSG_LVC_END", MSG_LVC_END),
    ("MSG_PR_OPEN", MSG_PR_OPEN),
    ("MSG_PR_COMPONENT", MSG_PR_COMPONENT),
    ("MSG_PR_WHOLE", MSG_PR_WHOLE),
    ("MSG_PR_CLOSE", MSG_PR_CLOSE),
    ("MSG_NUMERIC_REF", MSG_NUMERIC_REF),
    ("MSG_NUMERIC_PLACEHOLDER", MSG_NUMERIC_PLACEHOLDER),
    ("MSG_NUMERIC_CONST", MSG_NUMERIC_CONST),
    ("MSG_NUMERIC_PAREN_SINGLE", MSG_NUMERIC_PAREN_SINGLE),
    ("MSG_NUMERIC_CONST_RANGE", MSG_NUMERIC_CONST_RANGE),
    ("MSG_NUMERIC_PAREN_CLOSE", MSG_NUMERIC_PAREN_CLOSE),
    ("MSG_NUMERIC_DYNAMIC", MSG_NUMERIC_DYNAMIC),
    ("MSG_NUMERIC_NEEDED", MSG_NUMERIC_NEEDED),
    ("MSG_AZ_OPEN", MSG_AZ_OPEN),
    ("MSG_AZ_DYNAMIC", MSG_AZ_DYNAMIC),
    ("MSG_AZ_CLOSE", MSG_AZ_CLOSE),
    ("MSG_AZ_ACTION", MSG_AZ_ACTION),
    ("MSG_AZ_EFFECT", MSG_AZ_EFFECT),
    ("MSG_SAMPLE_OPEN", MSG_SAMPLE_OPEN),
    ("MSG_SAMPLE_REF", MSG_SAMPLE_REF),
    ("MSG_SAMPLE_CLOSE", MSG_SAMPLE_CLOSE),
    ("MSG_SAMPLE_ACTION", MSG_SAMPLE_ACTION),
    ("MSG_SAMPLE_ENCODING", MSG_SAMPLE_ENCODING),
    ("MSG_WAITCONV_OPEN", MSG_WAITCONV_OPEN),
    ("MSG_WAITCONV_REF", MSG_WAITCONV_REF),
    ("MSG_WAITCONV_CLOSE", MSG_WAITCONV_CLOSE),
    ("MSG_WAITCONV_ENCODING", MSG_WAITCONV_ENCODING),
    ("MSG_CONTACTOR_NEEDED", MSG_CONTACTOR_NEEDED),
    ("MSG_CONTACTOR_OPEN", MSG_CONTACTOR_OPEN),
    ("MSG_CONTACTOR_EQUALS", MSG_CONTACTOR_EQUALS),
    ("MSG_CONTACTOR_COMMA", MSG_CONTACTOR_COMMA),
    ("MSG_CONTACTOR_STATE", MSG_CONTACTOR_STATE),
    ("MSG_CONTACTOR_CLOSE", MSG_CONTACTOR_CLOSE),
    ("MSG_CONTACTOR_WARN", MSG_CONTACTOR_WARN),
    ("MSG_SE_BOUNDARY", MSG_SE_BOUNDARY),
    ("MSG_SE_COLON", MSG_SE_COLON),
    ("MSG_SE_REF", MSG_SE_REF),
    ("MSG_SE_PLACEHOLDER", MSG_SE_PLACEHOLDER),
    ("MSG_SE_CLOSE", MSG_SE_CLOSE),
    ("MSG_SE_ENTRY", MSG_SE_ENTRY),
    ("MSG_SE_DEVICE", MSG_SE_DEVICE),
    ("MSG_SE_MODE5", MSG_SE_MODE5),
    ("MSG_TOOL_ACTION", MSG_TOOL_ACTION),
    ("MSG_TOOL_OPEN", MSG_TOOL_OPEN),
    ("MSG_TOOL_REF", MSG_TOOL_REF),
    ("MSG_TOOL_PLACEHOLDER", MSG_TOOL_PLACEHOLDER),
    ("MSG_TOOL_CLOSE", MSG_TOOL_CLOSE),
    ("MSG_TOOL_MASK", MSG_TOOL_MASK),
)

# ---------------------------------------------------------------- 方法表
#: 原文 12 个方法的（名字, 首行, 字节码字节数, 指令条数），``_cnt177.txt`` 量的。
METHOD_TABLE = (
    ("ps_parameter", 24, 1842, 353),
    ("ps_statement", 75, 708, 108),
    ("receive_statement", 93, 712, 99),
    ("rsr_statement", 113, 492, 79),
    ("pnio_statement", 131, 646, 104),
    ("ibgn_statement", 153, 1002, 167),
    ("ib_statement", 181, 3146, 511),
    ("lvc_apc_statement", 245, 870, 147),
    ("numeric_source_reference", 273, 794, 128),
    ("numeric_source_operand", 298, 1156, 182),
    ("numeric_source_expression", 332, 388, 55),
    ("remaining_mn_statement", 347, 3902, 654),
)

#: 12 个方法的字节码字节数和（不含模块体与类体）。
METHOD_BYTES_SUM = 15658

#: 12 个方法的指令条数和。
METHOD_BYTECODE_SUM = 2587


# ---------------------------------------------------------------- 小工具
def _word(token):
    """token 的词（大写），没有就回空串。"""
    return getattr(token, "word", "") or ""


def _text(token):
    """token 的原文，没有就回空串。"""
    return getattr(token, "text", "") or ""


def _kind(token):
    """token 的种类（``integer``/``float``/``identifier``…）。"""
    return getattr(token, "kind", "") or ""


def _at_end(parser):
    """游标后面还有没有 token。"""
    return parser.peek() is None


def _int_of(token):
    """token 的整数值，读不出来回 ``None``。

    原文用 ``models._integer``（吃 token，不吃字符串——这一点复刻里同名同姓）。
    """
    if token is None:
        return None
    try:
        return _integer(token)
    except (TypeError, ValueError, AttributeError):
        return None


def _lookup(path, default=None):
    """按路径读原文那张规则表；复刻没有那份 JSON 就回 ``default``。

    ``resources/asbn/asbn-rules.json`` 不在复刻里（见 ``NARROWED``），所以这一支
    目前一律回 ``default``：读到表的地方就有更细的检查，读不到就只记「未确认」。
    """
    try:
        table = rule_data()
    except Exception:
        return default
    for key in path:
        if not isinstance(table, dict) or key not in table:
            return default
        table = table[key]
    return table


# ---------------------------------------------------------------- 桥
class _Rejected(_Stop):
    """``reject`` 用的那一种打断：原文报完不走下一句（见 ``NARROWED``）。"""

    recoverable = False


def _stop(recoverable=True):
    """造一个带 ``recoverable`` 的 ``_Stop``。"""
    error = _Stop()
    error.recoverable = recoverable
    return error


@contextlib.contextmanager
def _recover(parser):
    """原文 ``with self.recover(...)``：这一组读坏了就咽下去。"""
    try:
        yield
    except _Stop:
        pass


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
    """原文 ``self.expect('词', 规则号, 话术)``：吃掉这个词，没有就报。

    原文比的是 ``word``（大写归一），复刻的 ``_Parser.expect`` 比的是 ``text``
    （原样）；大小写不同时这里先自己吃掉，再交回原路（与 ``asbncontrols`` 同一手）。
    """
    token = parser.peek()
    if (token is not None and _word(token) == text.upper()
            and _text(token) != text):
        parser.take()
        return token
    return parser.expect(text, message, rule)


def _finish(parser, rule):
    """原文 ``self.finish(规则号, ...)``：这一条读完了，把游标推到语句尾。"""
    parser.index = len(parser.tokens)


def _skip_to(parser, symbol):
    """从游标处一路吃到 ``symbol``（含），吃到给 ``True``。"""
    while parser.more():
        if _text(parser.peek()) == symbol:
            parser.take()
            return True
        parser.take()
    return False


# ---------------------------------------------------------------- PS
def ps_parameter(parser, unit=PS_UNIT_DISTANCE):
    """原文第 24 行（1,842 字节 / 353 条）。

    两种写法：``R[编号]``/``AR[编号]``（1～16383，或 ``...`` 占位），或者带显式
    ``+``/``-`` 的常量（距离只收整数、时间整数浮点都收），后面必须跟单位词
    ``MM``/``SEC``。返回 ``("reference"|"constant", 值)`` 两元组，读坏了回 ``None``。
    """
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_PS_SIGNED, MSG_PS_SIGN)
    word = _word(token)
    if word in ("R", "AR"):
        parser.take()
        if not parser.at("["):
            _reject(parser, RULE_PS_SIGNED, MSG_PS_OPEN, token)
        parser.take()
        inner = parser.peek()
        value = None
        if inner is None:
            _reject(parser, RULE_PS_SIGNED, MSG_PS_REF_ONLY, token)
        if _text(inner) == PLACEHOLDER:
            parser.take()
            _unknown(parser, MSG_PS_PLACEHOLDER, inner)
        elif _kind(inner) == "integer":
            value = _int_of(inner)
            parser.take()
            if value is None or value < PS_REFERENCE_MINIMUM \
                    or value > PS_REFERENCE_MAXIMUM:
                _report(parser, MSG_PS_REF_RANGE, RULE_PS_SIGNED, inner)
        elif _kind(inner) == "identifier":
            _unknown(parser, MSG_PS_REF_ALIAS, inner)
            _reject(parser, RULE_PS_SIGNED, MSG_PS_REF_ONLY, inner)
        else:
            _reject(parser, RULE_PS_SIGNED, MSG_PS_REF_ONLY, inner)
        # 组、分量、间接引用都在这两支之后就被挡掉（原文那句「不能使用组、分量」）。
        if parser.at(",", "(", ":"):
            _reject(parser, RULE_PS_SIGNED, MSG_PS_REF_ONLY, parser.peek())
        if not parser.at("]"):
            _reject(parser, RULE_PS_SIGNED, MSG_PS_CLOSE, parser.peek())
        parser.take()
        _unknown(parser, MSG_PS_REGISTER, token)
        return ("reference", value)

    # 常量那一支：符号必须显式写出来。
    sign = _text(token)
    if sign in ("+", "-"):
        parser.take()
        negative = sign == "-"
    else:
        if _kind(token) == "identifier":
            _unknown(parser, MSG_PS_DYNAMIC, token)
        _reject(parser, RULE_PS_SIGNED, MSG_PS_SIGN, token)
        negative = False
    value_token = parser.peek()
    if value_token is None:
        _reject(parser, RULE_PS_SIGNED, MSG_PS_SIGNED_KIND, token)
    kinds = PS_SIGNED_KINDS.get(unit, ("integer",))
    if _kind(value_token) not in kinds:
        if _kind(value_token) == "unverified_number" and unit == PS_UNIT_TIME:
            _unknown(parser, MSG_PS_TIME_UNVERIFIED, value_token)
        elif _kind(value_token) == "identifier":
            _unknown(parser, MSG_PS_SIGNED_SOURCE, value_token)
        _reject(parser, RULE_PS_SIGNED, MSG_PS_SIGNED_KIND, value_token)
    text = _text(value_token)
    try:
        value = float(text) if _kind(value_token) == "float" else int(text, 10)
    except (TypeError, ValueError):
        _unknown(parser, MSG_PS_SIGNED_SOURCE, value_token)
        _reject(parser, RULE_PS_SIGNED, MSG_PS_SIGNED_KIND, value_token)
        value = 0.0
    parser.take()
    if negative:
        value = -value
    # 范围：原文从规则表 ``ps.signed_parameters.constraints`` 取上下限。
    constraints = _lookup(["ps", "signed_parameters", "constraints"], None) or {}
    limits = constraints.get(unit) if isinstance(constraints, dict) else None
    if isinstance(limits, (list, tuple)) and len(limits) == 2:
        low, high = limits[0], limits[1]
        if value < low or value > high:
            name = PS_UNIT_NAMES.get(unit, "")
            _report(parser, MSG_PS_RANGE_HEAD + name + MSG_PS_RANGE_MIDDLE
                    + ("%s" % low) + MSG_PS_RANGE_DASH + ("%s" % high)
                    + MSG_PS_RANGE_TAIL, RULE_PS_SIGNED, value_token)
    # 浮点常量原文按 ``struct.pack('<f')`` 过一遍，溢出会抛。
    if isinstance(value, float):
        try:
            struct.pack("<f", value)
        except (OverflowError, ValueError):
            _unknown(parser, MSG_PS_RANGE_OVERFLOW, value_token)
            _report(parser, MSG_PS_FLOAT_OVERFLOW, RULE_PS_SIGNED, value_token)
    expected = PS_UNIT_WORDS.get(unit, "MM")
    if not _expect(parser, expected, RULE_PS_SIGNED,
                   MSG_PS_UNIT_HEAD + expected + MSG_PS_UNIT_TAIL):
        return None
    return ("constant", value)


def ps_statement(parser):
    """原文第 75 行（708 字节 / 108 条）：``PS <参数> <动作>``。"""
    head = parser.take()
    unit = PS_UNIT_DISTANCE
    for token in parser.tokens[parser.index:]:
        if _word(token) == PS_UNIT_WORDS[PS_UNIT_TIME]:
            unit = PS_UNIT_TIME
            break
    with _recover(parser):
        ps_parameter(parser, unit)
    token = parser.peek()
    if token is None:
        _report(parser, MSG_PS_ACTION, RULE_PS_ACTION, head)
        return _finish(parser, RULE_PS_ACTION)
    word = _word(token)
    if word in REFERENCES or word in ("IF", "TC_ONLINE"):
        _unknown(parser, MSG_PS_EFFECT, head)
    elif _kind(token) == "identifier":
        _unknown(parser, MSG_PS_ACTION_PLACEHOLDER, token)
    else:
        _unknown(parser, MSG_PS_ACTION_PLACEHOLDER, token)
    return _finish(parser, RULE_PS_ACTION)


# ---------------------------------------------------------------- RCV
def receive_statement(parser):
    """原文第 93 行（712 字节 / 99 条）：``RCV R[..] , LBL[..] [TIMEOUT]``。"""
    head = parser.take()
    token = parser.peek()
    if token is None or _word(token) != "R":
        if token is not None and _kind(token) == "identifier":
            _unknown(parser, MSG_RCV_SOURCE, token)
        _reject(parser, RULE_RCV, MSG_RCV_SOURCE, token or head)
    parser.take()
    if parser.at("["):
        parser.take()
        if not _skip_to(parser, "]"):
            raise _stop(True)
    if parser.at(","):
        parser.take()
    else:
        # 逗号那一句不在本模块常量池里（在 ``parser_base`` 那一支），见 ``NARROWED``。
        _unknown(parser, MSG_RCV_TAIL, parser.peek())
    if _word(parser.peek()) != "LBL":
        _reject(parser, RULE_RCV, MSG_RCV_TAIL, parser.peek())
    parser.take()
    if parser.at("["):
        parser.take()
        if not _skip_to(parser, "]"):
            raise _stop(True)
    if not _at_end(parser) and _word(parser.peek()) != "TIMEOUT":
        _report(parser, MSG_RCV_TAIL, RULE_RCV, parser.peek())
    elif _word(parser.peek()) == "TIMEOUT":
        parser.take()
    _unknown(parser, MSG_RCV_EFFECT, head)
    return _finish(parser, RULE_RCV)


# ---------------------------------------------------------------- RSR
def rsr_statement(parser):
    """原文第 113 行（492 字节 / 79 条）：``RSR[..] = ENABLE|DISABLE|...``。"""
    head = parser.take()
    if parser.at("["):
        parser.take()
        if not _skip_to(parser, "]"):
            raise _stop(True)
    _expect(parser, "=", RULE_RSR, MSG_RSR_EQUALS)
    token = parser.peek()
    word = _word(token)
    if word in ("ENABLE", "DISABLE"):
        parser.take()
    elif _text(token) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_RSR_STATE_SOURCE, token)
    else:
        if token is not None and _kind(token) == "identifier":
            _unknown(parser, MSG_RSR_STATE_SOURCE, token)
        _reject(parser, RULE_RSR, MSG_RSR_RIGHT, token)
    _unknown(parser, MSG_RSR_EFFECT, head)
    return _finish(parser, RULE_RSR)


# ---------------------------------------------------------------- PNIO
def pnio_statement(parser):
    """原文第 131 行（646 字节 / 104 条）：``PNIO ATTACH|DETACH 编号``。"""
    head = parser.take()
    token = parser.peek()
    action = _word(token)
    if action not in ("ATTACH", "DETACH"):
        if token is not None and _kind(token) == "identifier":
            _unknown(parser, MSG_PNIO_DYNAMIC, token)
        _reject(parser, RULE_PNIO, MSG_PNIO_ACTION, token or head)
    parser.take()
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_PNIO, MSG_PNIO_NUMBER, head)
    if _text(token) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_PNIO_PLACEHOLDER, token)
    elif _kind(token) == "integer":
        parser.take()
        _unknown(parser, MSG_PNIO_PARTIAL, token)
    elif _kind(token) == "identifier":
        _unknown(parser, MSG_PNIO_ALIAS, token)
        _reject(parser, RULE_PNIO, MSG_PNIO_NUMBER, token)
    else:
        _reject(parser, RULE_PNIO, MSG_PNIO_NUMBER, token)
    _unknown(parser, MSG_PNIO_EFFECT, head)
    return _finish(parser, RULE_PNIO)


# ---------------------------------------------------------------- IBGN
def ibgn_statement(parser, inline=False):
    """原文第 153 行（1,002 字节 / 167 条）：``IBGN [REC] START|END [编号]``。"""
    head = parser.take()
    record = False
    if _word(parser.peek()) == "REC":
        parser.take()
        record = True
    token = parser.peek()
    action = _word(token)
    if action not in ("START", "END"):
        if token is not None and _kind(token) == "identifier":
            _unknown(parser, MSG_IBGN_DYNAMIC, token)
        _reject(parser, RULE_IBGN, MSG_IBGN_ACTION, token or head)
    parser.take()
    if action == "END":
        if inline:
            _report(parser, MSG_IBGN_IN_IF, RULE_IBGN_IF, head)
        return _finish(parser, RULE_IBGN)
    if not parser.at("["):
        _reject(parser, RULE_IBGN, MSG_IBGN_OPEN, parser.peek())
    parser.take()
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_IBGN, MSG_IBGN_NUMBER, head)
    if _text(token) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_IBGN_PLACEHOLDER, token)
    elif _kind(token) == "integer":
        value = _int_of(token)
        parser.take()
        high = IBGN_REC_LIMIT if record else IBGN_NUMBER_MAXIMUM
        if value is None or value < IBGN_NUMBER_MINIMUM or value > high:
            _report(parser, MSG_IBGN_RANGE, RULE_IBGN, token)
    elif _kind(token) == "identifier":
        _unknown(parser, MSG_IBGN_SOURCE, token)
        _reject(parser, RULE_IBGN, MSG_IBGN_NUMBER, token)
    else:
        _reject(parser, RULE_IBGN, MSG_IBGN_NUMBER, token)
    if not parser.at("]"):
        _report(parser, MSG_IBGN_CLOSE, RULE_IBGN, parser.peek())
    else:
        parser.take()
    _warn(parser, MSG_IBGN_WARN, RULE_IBGN, head)
    return _finish(parser, RULE_IBGN)


# ---------------------------------------------------------------- IB
def ib_statement(parser):
    """原文第 181 行（3,146 字节 / 511 条）：``IB ATTACH|DETACH 编号``。

    编号有三种写法（原文都在常量池里）：两项直接整数、小数形式（``1 . 2``）、
    或 ``...`` 占位；原文还要回到原行文本里按两条正则重新对一遍（见 ``NARROWED``）。
    """
    head = parser.take()
    token = parser.peek()
    action = _word(token)
    if action not in ("ATTACH", "DETACH"):
        if token is not None and _kind(token) == "identifier":
            _unknown(parser, MSG_IB_DYNAMIC, token)
        _reject(parser, RULE_IB, MSG_IB_ACTION, token or head)
    parser.take()
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_IB, MSG_IB_MISSING, head)
    if _text(token) == PLACEHOLDER:
        parser.take()
        if not _at_end(parser):
            _report(parser, MSG_IB_PLACEHOLDER_END, RULE_IB_TEXT, parser.peek())
        _unknown(parser, MSG_IB_PLACEHOLDER_ZERO, token)
        _warn(parser, MSG_IB_WARN, RULE_IB, head)
        return _finish(parser, RULE_IB)
    if _kind(token) == "integer":
        value = _int_of(token)
        if value is None or value > IB_NUMBER_LIMIT:
            _report(parser, MSG_IB_FIRST_LIMIT, RULE_IB_TEXT, token)
        parser.take()
        after = parser.peek()
        if after is not None and _kind(after) == "integer":
            second = parser.take()
            second_value = _int_of(second)
            if second_value is None or second_value > IB_NUMBER_LIMIT:
                _report(parser, MSG_IB_FIRST_LIMIT, RULE_IB_TEXT, second)
            _unknown(parser, MSG_IB_TWO_EFFECT, second)
        elif after is not None and _text(after) == ".":
            parser.take()
            frac = parser.peek()
            if frac is None or _kind(frac) != "integer":
                _report(parser, MSG_IB_DECIMAL_READ, RULE_IB_TEXT, frac)
            else:
                frac_value = _int_of(frac)
                if frac_value is None or frac_value > IB_NUMBER_LIMIT:
                    _report(parser, MSG_IB_DECIMAL_RANGE, RULE_IB_TEXT, frac)
                parser.take()
                _unknown(parser, MSG_IB_ENCODING, frac)
        else:
            _unknown(parser, MSG_IB_ENCODING, token)
        _warn(parser, MSG_IB_WARN, RULE_IB, head)
        return _finish(parser, RULE_IB)
    if _kind(token) == "identifier":
        _unknown(parser, MSG_IB_ALIAS, token)
        _reject(parser, RULE_IB, MSG_IB_NUMBER, token)
    _reject(parser, RULE_IB, MSG_IB_NUMBER, token)


# ---------------------------------------------------------------- LVC / APC
def lvc_apc_statement(parser):
    """原文第 245 行（870 字节 / 147 条）：``LVC[模型] %…`` / ``APC[模型] %…``。"""
    head = parser.take()
    token = parser.peek()
    word = _word(token)
    if word == "END":
        parser.take()
        _unknown(parser, MSG_LVC_END, head)
        return _finish(parser, RULE_LVC)
    if not parser.at("["):
        _reject(parser, RULE_LVC, MSG_LVC_OPEN, token or head)
    parser.take()
    token = parser.peek()
    if token is None:
        _reject(parser, RULE_LVC, MSG_LVC_ONLY_INT, head)
    if _text(token) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_LVC_PLACEHOLDER, token)
    elif _kind(token) == "integer":
        value = _int_of(token)
        parser.take()
        if value is not None and (value < LVC_SIGNED_MINIMUM
                                 or value > LVC_SIGNED_MAXIMUM):
            _unknown(parser, MSG_LVC_SIGNED16, token)
    elif _kind(token) == "identifier":
        _unknown(parser, MSG_LVC_ALIAS, token)
        _reject(parser, RULE_LVC, MSG_LVC_ONLY_INT, token)
    else:
        _reject(parser, RULE_LVC, MSG_LVC_ONLY_INT, token)
    if not parser.at("]"):
        _reject(parser, RULE_LVC, MSG_LVC_CLOSE, parser.peek())
    parser.take()
    # 「模型编号须与设备的 <变量> 比较」那句要读规则表里的变量名，复刻没有那份表。
    variables = _lookup(["lvc_apc", "model_limit_variables"], None)
    if isinstance(variables, (list, tuple)) and variables:
        _unknown(parser, MSG_LVC_LIMIT_HEAD + str(variables[0])
                 + MSG_LVC_LIMIT_TAIL, head)
    if not _at_end(parser) and not parser.at("%"):
        _report(parser, MSG_LVC_PERCENT, RULE_LVC, parser.peek())
    while parser.at("%"):
        parser.take()
        if not _at_end(parser):
            parser.take()
    _unknown(parser, MSG_LVC_PARTIAL, head)
    return _finish(parser, RULE_LVC)


# ---------------------------------------------------------------- 数值来源
def numeric_source_reference(parser, annotation=False, whole_pr=False):
    """原文第 273 行（794 字节 / 128 条）：``PR[..]`` / ``AR[..]`` / ``TIMER[..]``。"""
    token = parser.peek()
    word = _word(token)
    if word not in ("PR", "AR", "TIMER", "TIMER_OVERFLOW"):
        raise _stop(False)
    parser.take()
    if not parser.at("["):
        _reject(parser, RULE_INDEX, MSG_PR_OPEN, token)
    parser.take()
    if parser.at("]"):
        # 整体 PR：原文这一支不允许（``PR 数值来源必须指定分量``）。
        _report(parser, MSG_PR_WHOLE, RULE_PR_COMPONENT, token)
        parser.take()
        return token
    if _text(parser.peek()) != PLACEHOLDER and _kind(parser.peek()) != "integer":
        if _kind(parser.peek()) == "identifier":
            _unknown(parser, MSG_PR_COMPONENT, parser.peek())
        _reject(parser, RULE_PR_COMPONENT, MSG_PR_COMPONENT, parser.peek())
    parser.take()
    if parser.at(","):
        parser.take()
        if _text(parser.peek()) != PLACEHOLDER \
                and _kind(parser.peek()) != "integer":
            _reject(parser, RULE_PR_COMPONENT, MSG_PR_COMPONENT, parser.peek())
        parser.take()
    elif word == "PR" and not whole_pr:
        _report(parser, MSG_PR_COMPONENT, RULE_PR_COMPONENT, token)
    if not parser.at("]"):
        _report(parser, MSG_PR_CLOSE, RULE_PR_COMPONENT, parser.peek())
        _skip_to(parser, "]")
    else:
        parser.take()
    return token


def numeric_source_operand(parser, annotation=False, whole_pr=False):
    """原文第 298 行（1,156 字节 / 182 条）：一个数值来源（引用 / 常量 / 单常量括号）。"""
    token = parser.peek()
    if token is None:
        raise _stop(False)
    word = _word(token)
    text = _text(token)
    kind = _kind(token)
    if word in ("PR", "AR", "TIMER", "TIMER_OVERFLOW"):
        return numeric_source_reference(parser, annotation, whole_pr)
    if word in ("F", "M", "P", "LBL"):
        parser.take()
        if parser.at("["):
            parser.take()
            _skip_to(parser, "]")
        _unknown(parser, MSG_NUMERIC_REF, token)
        return token
    if word in REFERENCES and word not in ("R",):
        # 状态、文本、标志、整体位置都在这一支被挡掉（原文那句「不能使用状态、文本…」）。
        _reject(parser, RULE_INDEX, MSG_NUMERIC_NEEDED, token)
    if word == "R":
        parser.take()
        if parser.at("["):
            parser.take()
            _skip_to(parser, "]")
        _unknown(parser, MSG_NUMERIC_REF, token)
        return token
    if text == "$":
        parser.take()
        _unknown(parser, MSG_NUMERIC_DYNAMIC, token)
        return token
    if text == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_NUMERIC_PLACEHOLDER, token)
        return token
    if text == "(":
        parser.take()
        negative = False
        if parser.at("-"):
            parser.take()
            negative = True
        inner = parser.peek()
        if inner is None or _kind(inner) not in ("integer", "float"):
            if inner is not None and _kind(inner) == "unverified_number":
                _unknown(parser, MSG_NUMERIC_CONST, inner)
            elif inner is not None and _kind(inner) == "identifier":
                _unknown(parser, MSG_NUMERIC_DYNAMIC, inner)
            _reject(parser, RULE_INDEX, MSG_NUMERIC_PAREN_SINGLE, inner)
        parser.take()
        if not parser.at(")"):
            _reject(parser, RULE_INDEX, MSG_NUMERIC_PAREN_CLOSE, parser.peek())
        parser.take()
        return token
    if text == "-":
        parser.take()
        inner = parser.peek()
        if inner is None or _kind(inner) not in ("integer", "float"):
            if inner is not None and _kind(inner) == "unverified_number":
                _unknown(parser, MSG_NUMERIC_CONST, inner)
            _reject(parser, RULE_INDEX, MSG_NUMERIC_NEEDED, inner)
        parser.take()
        return token
    if word == "CONSTANT":
        parser.take()
        if parser.at("("):
            parser.take()
            if not _at_end(parser):
                parser.take()
            if not parser.at(")"):
                _reject(parser, RULE_INDEX, MSG_NUMERIC_PAREN_CLOSE, parser.peek())
            parser.take()
        _unknown(parser, MSG_NUMERIC_CONST, token)
        return token
    if kind == "integer":
        parser.take()
        return token
    if kind == "float":
        parser.take()
        _unknown(parser, MSG_NUMERIC_CONST, token)
        return token
    if kind == "unverified_number":
        parser.take()
        _unknown(parser, MSG_NUMERIC_CONST, token)
        return token
    if kind == "identifier":
        _unknown(parser, MSG_NUMERIC_DYNAMIC, token)
        raise _stop(False)
    _reject(parser, RULE_INDEX, MSG_NUMERIC_NEEDED, token)


def numeric_source_expression(parser, warn_reference=RULE_INDEX):
    """原文第 332 行（388 字节 / 55 条）：数值来源之间用算术符号连起来。

    原文这个 ``warn_reference`` 参数吃的是「拿哪条规则号记警告」，它默认那条在本模块
    常量池里没有（``expression_operator`` 在别的模块里，复刻没有这条规则号），所以复刻
    的默认值是 ``RULE_INDEX``；这一支本身只连式子，不乱记。
    """
    del warn_reference                                     # 只为对上原文签名
    token = numeric_source_operand(parser)
    while parser.more():
        text = _text(parser.peek())
        word = _word(parser.peek())
        if text in ARITHMETIC or word in ARITHMETIC:
            parser.take()
            with _recover(parser):
                numeric_source_operand(parser)
            continue
        if text == ":":
            parser.take()
            return token
        break
    return token


# ---------------------------------------------------------------- 其余 /MN 过程
def _autozone(parser, head):
    """``AUTOZONE START[…]`` / ``AUTOZONE END``。"""
    token = parser.peek()
    action = _word(token)
    if action == "START":
        parser.take()
        if not parser.at("["):
            _reject(parser, RULE_AUTOZONE, MSG_AZ_OPEN, token)
        parser.take()
        inner = parser.peek()
        if inner is not None and _kind(inner) == "identifier":
            _unknown(parser, MSG_AZ_DYNAMIC, inner)
        elif inner is not None and _kind(inner) == "integer":
            parser.take()
        if not parser.at("]"):
            _report(parser, MSG_AZ_CLOSE, RULE_AUTOZONE, parser.peek())
        else:
            parser.take()
    elif action == "END":
        parser.take()
    else:
        _reject(parser, RULE_AUTOZONE, MSG_AZ_ACTION, token or head)
    _unknown(parser, MSG_AZ_EFFECT, head)
    return _finish(parser, RULE_AUTOZONE)


def _sample(parser, head):
    """``SAMPLE START[R[…]]`` / ``SAMPLE END``。"""
    token = parser.peek()
    action = _word(token)
    if action == "START":
        parser.take()
        if not parser.at("["):
            _reject(parser, RULE_SAMPLE, MSG_SAMPLE_OPEN, token)
        parser.take()
        if _word(parser.peek()) == "R":
            inner = parser.take()
            if parser.at("["):
                parser.take()
                _skip_to(parser, "]")
            _unknown(parser, MSG_SAMPLE_REF, inner)
        if not parser.at("]"):
            _report(parser, MSG_SAMPLE_CLOSE, RULE_SAMPLE, parser.peek())
        else:
            parser.take()
        _unknown(parser, MSG_SAMPLE_ENCODING, head)
    elif action == "END":
        parser.take()
        _unknown(parser, MSG_SAMPLE_ENCODING, head)
    else:
        _reject(parser, RULE_SAMPLE, MSG_SAMPLE_ACTION, token or head)
    return _finish(parser, RULE_SAMPLE)


def _waitconv(parser, head):
    """``WAITCONV[编号]``。"""
    if not parser.at("["):
        _reject(parser, RULE_WAITCONV, MSG_WAITCONV_OPEN, parser.peek())
    parser.take()
    if _word(parser.peek()) == "R":
        inner = parser.take()
        if parser.at("["):
            parser.take()
            _skip_to(parser, "]")
        _unknown(parser, MSG_WAITCONV_REF, inner)
    elif _kind(parser.peek()) == "integer":
        parser.take()
    if not parser.at("]"):
        _report(parser, MSG_WAITCONV_CLOSE, RULE_WAITCONV, parser.peek())
    else:
        parser.take()
    _unknown(parser, MSG_WAITCONV_ENCODING, head)
    return _finish(parser, RULE_WAITCONV)


def _contactor(parser, head):
    """``SD``/``SEL CONTACTOR[WC 编号 , CLOSE|OPEN]``。"""
    token = parser.peek()
    if _word(token) != "CONTACTOR":
        _reject(parser, RULE_CONTACTOR, MSG_CONTACTOR_NEEDED, token or head)
    parser.take()
    if not parser.at("["):
        _reject(parser, RULE_CONTACTOR, MSG_CONTACTOR_OPEN, parser.peek())
    parser.take()
    if _word(parser.peek()) == "WC":
        parser.take()
    if _kind(parser.peek()) == "integer":
        parser.take()
    # 原文对 ``=`` 与 ``,`` 的顺序各有一句；这支的确切顺序见 ``NARROWED``。
    if parser.at("="):
        parser.take()
    if parser.at(","):
        parser.take()
    token = parser.peek()
    if _word(token) not in ("CLOSE", "OPEN"):
        _report(parser, MSG_CONTACTOR_STATE, RULE_CONTACTOR, token)
    else:
        parser.take()
    if not parser.at("]"):
        _report(parser, MSG_CONTACTOR_CLOSE, RULE_CONTACTOR, parser.peek())
    else:
        parser.take()
    _warn(parser, MSG_CONTACTOR_WARN, RULE_CONTACTOR, head)
    return _finish(parser, RULE_CONTACTOR)


def _se(parser, head):
    """``SE[首字段 : 值]``（首字段原样、值是一位数值来源）。"""
    if not parser.at("["):
        _unknown(parser, MSG_SE_BOUNDARY, head)
        return _finish(parser, RULE_SE)
    parser.take()
    seen_colon = False
    while parser.more() and not parser.at("]", ":"):
        parser.take()
    if parser.at(":"):
        parser.take()
        seen_colon = True
    else:
        _report(parser, MSG_SE_COLON, RULE_SE, parser.peek())
    if seen_colon:
        token = parser.peek()
        if _text(token) == PLACEHOLDER:
            parser.take()
            _unknown(parser, MSG_SE_PLACEHOLDER, token)
        elif _word(token) == "R":
            inner = parser.take()
            if parser.at("["):
                parser.take()
                _skip_to(parser, "]")
            _unknown(parser, MSG_SE_REF, inner)
        elif _text(token) == "-":
            parser.take()
            if not _at_end(parser):
                parser.take()
            _unknown(parser, MSG_SE_PLACEHOLDER, token)
        elif _kind(token) in ("integer", "float"):
            parser.take()
            _unknown(parser, MSG_SE_PLACEHOLDER, token)
    if not parser.at("]"):
        _report(parser, MSG_SE_CLOSE, RULE_SE, parser.peek())
    else:
        parser.take()
    _unknown(parser, MSG_SE_ENTRY, head)
    _unknown(parser, MSG_SE_DEVICE, head)
    _unknown(parser, MSG_SE_MODE5, head)
    return _finish(parser, RULE_SE)


def _tool(parser, head):
    """``TOOL ATTACH|DETACH[R[…]]``。"""
    token = parser.peek()
    if _word(token) not in ("ATTACH", "DETACH"):
        _reject(parser, RULE_TOOL, MSG_TOOL_ACTION, token or head)
    parser.take()
    if not parser.at("["):
        _reject(parser, RULE_TOOL, MSG_TOOL_OPEN, parser.peek())
    parser.take()
    inner = parser.peek()
    if _word(inner) in ("R", "AR"):
        parser.take()
        if parser.at("["):
            parser.take()
            _skip_to(parser, "]")
        _unknown(parser, MSG_TOOL_REF, inner)
    elif _text(inner) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_TOOL_PLACEHOLDER, inner)
    elif _kind(inner) == "integer":
        parser.take()
    if not parser.at("]"):
        _report(parser, MSG_TOOL_CLOSE, RULE_TOOL, parser.peek())
    else:
        parser.take()
    _unknown(parser, MSG_TOOL_MASK, head)
    return _finish(parser, RULE_TOOL)


def remaining_mn_statement(parser, inline=False):
    """原文第 347 行（3,902 字节 / 654 条）：``/MN`` 里剩下那一把专用过程指令。"""
    head = parser.take()
    word = _word(head)
    if word == "AUTOZONE":
        return _autozone(parser, head)
    if word == "SAMPLE":
        return _sample(parser, head)
    if word == "WAITCONV":
        return _waitconv(parser, head)
    if word in ("SD", "SEL"):
        return _contactor(parser, head)
    if word == "SE":
        return _se(parser, head)
    if word == "TOOL":
        return _tool(parser, head)
    raise _stop(False)


# ---------------------------------------------------------------- 跑一条语句
#: 语句头 → 这一支的入口（原文派发表里归到 ``io.py`` 的那些）。
DISPATCH = {
    "PS": ps_statement,
    "RCV": receive_statement,
    "RSR": rsr_statement,
    "PNIO": pnio_statement,
    "IBGN": ibgn_statement,
    "IB": ib_statement,
    "LVC": lvc_apc_statement,
    "APC": lvc_apc_statement,
    "AUTOZONE": remaining_mn_statement,
    "SAMPLE": remaining_mn_statement,
    "WAITCONV": remaining_mn_statement,
    "SD": remaining_mn_statement,
    "SEL": remaining_mn_statement,
    "SE": remaining_mn_statement,
    "TOOL": remaining_mn_statement,
}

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


def body_statements(content):
    """``/MN``…``/POS`` 之间的每条语句（借 ``asbncontrols`` 那份切法）。"""
    return asbncontrols.body_statements(content)


def problems(content):
    """整份程序文本 → 通信 / I/O / 专用过程这一族的问题条目。"""
    found = []
    for tokens in body_statements(content):
        found.extend(statement_problems(tokens))
    return found


# ---------------------------------------------------------------- 类外壳
class IoParser(object):
    """原文 ``IoParser`` 的复刻：把 12 个方法挂回一个对象上。"""

    #: 原文这一支管的那一块。
    KIND = "io"

    #: 原文类文档串在类体里没有，这里给一句人话。
    DOC = "通信、I/O 和专用过程指令。"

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

    # ---- 12 个方法：名字与原文一一对应（都是模块级函数绑回来）
    ps_parameter = ps_parameter
    ps_statement = ps_statement
    receive_statement = receive_statement
    rsr_statement = rsr_statement
    pnio_statement = pnio_statement
    ibgn_statement = ibgn_statement
    ib_statement = ib_statement
    lvc_apc_statement = lvc_apc_statement
    numeric_source_reference = numeric_source_reference
    numeric_source_operand = numeric_source_operand
    numeric_source_expression = numeric_source_expression
    remaining_mn_statement = remaining_mn_statement


# ---------------------------------------------------------------- 对账表
#: 12 个方法逐一列出（名 / 原文行 / 字节 / 指令条数）。
SURFACE = tuple(
    "%s  原文第 %d 行  %d 字节  %d 条指令" % row
    for row in METHOD_TABLE
)

#: 这一轮**没搬**或**只搬了一半**的地方，逐条写清差什么。
NARROWED = (
    "规则表：原文多处读 resources/asbn/asbn-rules.json（ps.signed_parameters 的上下限、"
    "ps.action_dispatch 的动作名、lvc_apc 的模型上限变量）。复刻没有这份 JSON，所以"
    "这三处只做结构检查，范围与动作名一律记「未确认」，不上面板。",
    "PS 常量的源数值编码：原文把常量按单位打成字节（struct '<f' 那一步也在池里），"
    "复刻只做「符号必须显式、种类按单位、浮点按 float32 试打包」三步，编码没复刻。",
    "IB 的原文回读：原文会拿 _lex_line / Token / 两条正则回原行文本里重新对一遍"
    "（源缓冲超长还会报「超过已确认的源缓冲范围」），复刻只看 token 流，"
    "那两条正则抄下来了但没拿去回读原文，MSG_IB_TOO_LONG 那句不会报；"
    "跟着那段回读一起留着不用的还有「第二个整数的源词法」「双整数写法需要连续两项」"
    "「小数点两侧都必须有整数编号」三句。",
    "RCV 的逗号：原文要求「首个标签前有逗号」，那一句话术在 parser_base 那一支、"
    "不在本模块常量池里，复刻这里只记「未确认」，不上面板。",
    "CONTACTOR 的 = 与 , ：原文对这两处分两句报，复刻按「有就吃、没有也不报」处理"
    "（哪一处对应哪一句没从字节码里读出来）。",
    "SE 首字段：原文对首字段有专门的 token 边界核对，复刻只把游标推到冒号，"
    "首字段本身不判（MSG_SE_BOUNDARY 只在缺左方括号时用到）。",
    "IBGN / IB / CONTACTOR 的配置告警：三句「仍需配置确认」原样抄下来了；"
    "IBGN 与 IB 两句按原文常量池里的 'warning' 记成警告，CONTACTOR 那句也是警告，"
    "SE 的两句设备要求只记「未确认」（分不清池里那个 'warning' 属谁）。",
    "_Stop 的 recoverable：原文 reject 之后要不要往下走由 _Stop.recoverable 决定，"
    "复刻的 _Parser.reject 只报一条不打断，所以本模块自己抛 _Rejected。",
    "关键字参数：原文几个方法的 kwonly（inline / annotation / whole_pr / warn_reference）"
    "是从类体常量池里那四个字符串推出来的，含义按名字理解，没有逐条读调用处。",
)

#: 这一轮**已经做到**的（每条都能在自检里找到对应断言）。
PROVIDED = (
    "原文 12 个方法的行号、字节数、指令条数（METHOD_TABLE）与两个文档串、16 条 co_names",
    "20 个规则号与 129 条话术全部逐字回到 io.pyc 常量池核过（_t177.py 第 2–4 节）",
    "PS / RCV / RSR / PNIO / IBGN / IB / LVC / APC 八条指令的分支与报告",
    "AUTOZONE / SAMPLE / WAITCONV / SD / SEL / SE / TOOL 七支专用过程的报告",
    "数值来源三支（PR/AR/TIMER 引用、单常量括号、算术连接）",
    "接进 validator.validate → 「代码问题」面板（自检把 problems 换成计数器验过一次）",
)
