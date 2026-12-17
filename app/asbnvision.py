# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/vision_tracking.py`` 的复刻：视觉、跟踪与 VIS/PCVIS 指令。

原文这一支是 ``_StatementParser`` 的一个混入（mixin）：它只管「视觉/跟踪这一族
语句长什么样」，不自己扫全文。复刻照这一层搬，接法是这一处：

    app/validator.py 的 :func:`app.validator.validate` —— 在
    ``asbnpositions.problems(text)`` 那一行旁边调 :func:`problems`，
    于是这些消息进**代码问题面板**（和原文一样是「视觉/跟踪类指令」那一栏）。

原文的尺度（``_study/py/PYZ.pyz.modules/app/core/asbn/vision_tracking.pyc``）：
23,085 字节、13 个代码对象、CPython 3.12 字节码；模块文档串是「视觉与跟踪指令。」，
只 ``from … import (_integer,)`` 与 ``from … import (rule_data,)``，另外引 ``models``
和 ``rules``；类 ``VisionTrackingParser`` 在第 11 行（类体 76 字节），10 个方法：

    行 12  tracking_value                      1,002 字节
    行 39  tracking_bracket                      330
    行 49  tracking_statement                  1,506
    行 105 vision_program_source                 850
    行 129 vision_statement                    1,712
    行 184 vis_statement                         798
    行 209 vis_legacy_placeholder_statement      758
    行 235 pcvis_index_value                     650
    行 254 pcvis_statement                     1,588（内部还有一个行 258 的 outer）
    行 300 vision_offset_condition_statement     190

复刻只改三处「管道」：原文的 ``expect(词, 规则, 话术)`` 在复刻的
``asbnapplications._Parser`` 上是 ``expect(词, 话术, 规则)``；原文的
``emit(等级, 话术, 规则, 词)`` / ``report(话术, 规则, 词)`` 收成复刻的
``report(等级, 话术, 规则, 词)``；原文 ``reject`` 只报错不吃词，复刻的
``reject(规则, 话术)`` 会顺手吃一个词，所以这里一律用 ``report`` 代替
``reject``。原文结尾那句 ``finish(规则, strict=True)``（parser_base 那一层
负责收语句尾巴）复刻的 ``_Parser`` 没有，见 ``NARROWED``。

规则号（原文常量池逐字）：tracking.selection_definition / tracking.encoder_state /
tracking.line_status_register / tracking.stop / tracking.frame_reference /
tracking.gone_time / tracking.profile_boundary / tracking.mode_forms /
vision.program_source / vision.action_structure / vision.value_source /
vision.mn_modes / vision.vis_known_actions / vision.vis_legacy_named_parameters /
vision.vis_legacy_program_source / vision.pcvis_index / vision.pcvis_structure /
offset.vision_source / data.encoded_reference_index。
"""

import asbnapplications
import asbndata
import asbnlexer
from asbnapplications import STATEMENT_END, _Parser, _Stop
from asbnmodels import _integer
from asbnrules import TRACKING_HEADS
from asbnresources import rule_data

#: 原文模块与它的体量（``_cr172.py`` 量的是源代码行，这里是字节码）。
ORIGINAL_MODULE = "app/core/asbn/vision_tracking.py"
ORIGINAL_BYTES = 23085
CODE_OBJECTS = 13
PYC_MAGIC = "cb0d0d0a"
PYTHON_VERSION = "3.12"
DOCSTRING = "视觉与跟踪指令。"

#: 模块层常量池里的 6 个名字与 2 个导入。
MODULE_NAMES = ("__doc__", "models", "_integer", "rules", "rule_data",
                "VisionTrackingParser")
IMPORTS = ("models", "_integer", "rules", "rule_data")

CLASS_NAME = "VisionTrackingParser"
CLASS_LINE = 11
CLASS_BYTES = 76

#: 每个方法（限定名, 原文行号, 字节码字节数, 参数个数）——``_mt174.py`` 量的。
METHOD_TABLE = (
    ("<module>", 1, 52, 0),
    ("VisionTrackingParser", 11, 76, 0),
    ("VisionTrackingParser.tracking_value", 12, 1002, 2),
    ("VisionTrackingParser.tracking_bracket", 39, 330, 3),
    ("VisionTrackingParser.tracking_statement", 49, 1506, 1),
    ("VisionTrackingParser.vision_program_source", 105, 850, 1),
    ("VisionTrackingParser.vision_statement", 129, 1712, 1),
    ("VisionTrackingParser.vis_statement", 184, 798, 1),
    ("VisionTrackingParser.vis_legacy_placeholder_statement", 209, 758, 1),
    ("VisionTrackingParser.pcvis_index_value", 235, 650, 1),
    ("VisionTrackingParser.pcvis_statement", 254, 1588, 1),
    ("VisionTrackingParser.pcvis_statement.outer", 258, 192, 2),
    ("VisionTrackingParser.vision_offset_condition_statement", 300, 190, 1),
)

#: 规则号（逐字）。
RULE_INDEX_VALUE = "tracking.index_value"
RULE_SELECTION_DEFINITION = "tracking.selection_definition"
RULE_ENCODER_STATE = "tracking.encoder_state"
RULE_LINE_STATUS = "tracking.line_status_register"
RULE_STOP = "tracking.stop"
RULE_FRAME_REFERENCE = "tracking.frame_reference"
RULE_GONE_TIME = "tracking.gone_time"
RULE_PROFILE_BOUNDARY = "tracking.profile_boundary"
RULE_MODE_FORMS = "tracking.mode_forms"
RULE_PROGRAM_SOURCE = "vision.program_source"
RULE_ACTION_STRUCTURE = "vision.action_structure"
RULE_VALUE_SOURCE = "vision.value_source"
RULE_MN_MODES = "vision.mn_modes"
RULE_VIS_ACTIONS = "vision.vis_known_actions"
RULE_VIS_LEGACY_PARAMS = "vision.vis_legacy_named_parameters"
RULE_VIS_LEGACY_SOURCE = "vision.vis_legacy_program_source"
RULE_PCVIS_INDEX = "vision.pcvis_index"
RULE_PCVIS_STRUCTURE = "vision.pcvis_structure"
RULE_OFFSET_SOURCE = "offset.vision_source"
RULE_DATA_REFERENCE_INDEX = "data.encoded_reference_index"

#: 常量池里出现的数字，逐个照抄。
INT32_MAX = 2147483647
REGISTER_MAX = 32767
TEXT_LIMIT = 39
NAME_BYTES = 34
PCVIS_PROGRAM_TOKEN_IDS = (111,)

#: 指令头集合（原文这个模块自己不带集合，``TRACKING_HEADS`` 来自 rules 那一支）。
SELBOUND_HEADS = ("SELBOUND", "DEFENC")
ENCODER_HEADS = ("ENC", "LINE", "LINESIM")
LINE_STATUS_HEADS = ("LINECOUNT", "LINERATE", "LINESTOP")
STOP_HEADS = ("STOP_VTRK", "STOP_TRACKING")
FRAME_HEADS = ("TRKUFRAME", "VISUFRAME")
TRACK_SLOTS = ("TRACK", "LNSCH")
BOUND_SLOTS = ("BOUND",)
SENSOR_SLOTS = ("SENSOR", "SNRSCH")
R_SLOTS = ("R",)
PR_SLOTS = ("PR",)
ON_OFF_STATES = ("ON", "OFF")
PLACEHOLDER_WORDS = ("...", "*")
SOURCE_WORDS = ("AR", "SR")
LASER_WORDS = ("LASER1", "LASER2")
QUEUE_HEADS = ("GET_QUEUE", "INIT_QUEUE")
PASSFAIL_HEADS = ("GET_PASSFAIL", "GET_NFOUND")
READING_HEADS = ("GET_READING", "GET_OFFSET")
PARAM_HEADS = ("SET_PARAM", "OVERRIDE")
FIND_HEADS = ("RUN_FIND", "DETECT")

#: 一个「跟踪/视觉」语句收尾时那句提示挂的规则号——原文是字面量，不是 ``rule``。
MODE_FORM_RULE = "tracking.mode_forms"

#: 全部话术，逐字。``SURFACE`` 里按方法分组，测试按这两张表核对。
MSG_NEEDS = "此处需要 "
MSG_SLASH = "/"
MSG_FULL_STOP = "。"

# tracking_value（行 12）
MSG_VALUE_LBRACKET = "间接编号需要左方括号 [。"
MSG_INDIRECT_PLACEHOLDER = "该间接编号的数值或占位仍需确认。"
MSG_R_INDEX_KINDS = "跟踪指令的 R 下标只接受直接整数或占位。"
MSG_INDEX_TWO_BYTE = "该下标使用两字节编码，实际编号仍需设备确认。"
MSG_INDEX_ANNOTATION = "跟踪编号注释的设备缓存和关闭括号读取仍需构建确认。"
MSG_INDEX_CROSS_LINE = "跨行跟踪编号注释的原文边界尚未覆盖。"
MSG_VALUE_RBRACKET = "间接编号缺少右方括号 ]。"
MSG_INDEX_RUNTIME = "间接编号的寄存器运行值仍需设备确认。"
MSG_INDEX_FORM = "该跟踪编号的占位或数值形式仍需确认。"
MSG_INDEX_KINDS = "跟踪编号需要直接整数、占位或 R 间接编号。"
MSG_INDEX_NO_LIMIT = "该编号没有普通引用的上限检查，两字节编码仍需确认。"

# tracking_bracket（行 39）
MSG_BRACKET_LBRACKET = "跟踪参数缺少左方括号 [。"
MSG_BRACKET_RBRACKET = "跟踪参数缺少右方括号 ] 或有多余内容。"

# tracking_statement（行 49）
MSG_ENC_EQUALS = "ENC 状态前需要等号 =。"
MSG_STATE_MISSING = "跟踪指令缺少状态参数。"
MSG_STATE_BOUNDARY = "该状态的原始 token 边界尚未覆盖。"
MSG_STATE_OFF = "ASBN 将非 ON 的单个状态 token 编码为关闭，其实际用途仍需确认。"
MSG_TRACKING_WARNING = "跟踪指令的编号、编码器和设备选项仍需配置确认。"
MSG_TRACKING_SUPPORT = "跟踪指令的语言模式和设备支持尚未完整确认。"

# vision_program_source（行 105）
MSG_SOURCE_SR_AR = "视觉程序名称需要读取 SR/AR 的实际值。"
MSG_SOURCE_NUMBER = "视觉程序来源的源数值类型仍需确认。"
MSG_SOURCE_ALIAS = "该视觉程序来源可能是动态别名，暂未覆盖。"
MSG_SOURCE_KINDS = "视觉程序来源需要单引号名称、SR 或 AR 整体引用。"
MSG_SOURCE_QUOTE = "视觉程序名称的缺引号或跨行原文边界仍需确认。"
MSG_SOURCE_ENCODING = "视觉程序名称的源编码和 34 字节长度仍需确认。"
MSG_SOURCE_TOO_LONG = "视觉程序名称不能超过 34 个源字节。"
MSG_SOURCE_ELLIPSIS = "视觉程序名称的省略号按空文本编码，实际效果仍需确认。"

# vision_statement（行 129）
MSG_ACTION_ALIAS = "该视觉动作的动态别名尚未覆盖。"
MSG_ACTION_MISSING = "VISION 后需要已确认的视觉动作。"
MSG_QUEUE_VR = "GET_QUEUE 的队列编号后需要 VR 结果引用。"
MSG_TIMEOUT_COMMA = "TIMEOUT 后需要逗号，再填写 LBL 跳转。"
MSG_RESULT_R = " 的程序来源后需要 R 结果引用。"
MSG_READING_SR = "GET_READING 的程序来源后需要 SR 编号。"
MSG_RESULT_NEEDS = " 此处需要 "
MSG_RESULT_TAIL = " 结果引用。"
MSG_RESULT_JMP = " 的结果引用后需要 JMP LBL 跳转。"
MSG_JMP_LBL = "视觉结果跳转需要 LBL 编号。"
MSG_CALIB_REQUEST = "CAMERA_CALIB 的程序来源后需要 REQUEST。"
MSG_REQUEST_EQUALS = "REQUEST 后需要等号 =。"
MSG_LASER_NEEDS = "LASER 此处需要 "
MSG_PARAM_TAIL = " 参数。"
MSG_EQUALS_TAIL = " 后需要等号 =。"
MSG_VISION_WARNING = "视觉程序、结果容量和设备选项仍需配置确认。"

# vis_statement（行 184）
MSG_VIS_MODERN = "VIS 此动作需要现代试读入口成功，源语言表和全局模式仍需确认。"
MSG_VIS_CLEAR = "VIS CLEAR_MONITOR 的设备支持仍需配置确认。"
MSG_VIS_LEGACY = "此 VIS 动作的旧程序文本读取或新旧入口差异尚未完整覆盖。"
MSG_VIS_ALIAS = "该 VIS 动作可能是动态别名，尚未覆盖。"
MSG_VIS_MISSING = "VIS 后需要已确认的视觉动作。"

# vis_legacy_placeholder_statement（行 209）
MSG_LEGACY_EMPTY = "旧 VIS 程序来源占位按空文本编码，实际效果仍需官方确认。"
MSG_LEGACY_LBRACKET = "旧 VIS 程序来源后缺少命名参数左方括号 [。"
MSG_LEGACY_NEEDS = "旧 VIS 此处需要 "
MSG_LEGACY_ORDER = "，参数顺序不能调换。"
MSG_LEGACY_RBRACKET = "旧 VIS 命名参数缺少右方括号 ]，或有多余内容。"
MSG_LEGACY_WARNING = "旧 VIS 的程序目标、参数容量和设备支持仍需配置确认。"

# pcvis_index_value（行 235）
MSG_PCVIS_LBRACKET = "PCVIS 间接编号缺少左方括号 [。"
MSG_PCVIS_SOURCE = "PCVIS 编号的源数值编码尚未覆盖。"
MSG_PCVIS_KINDS = "PCVIS 编号需要直接整数、占位或 R 的直接整数/占位下标。"
MSG_PCVIS_TWO_BYTE = "PCVIS 编号采用专用两字节编码，实际结果仍需确认。"
MSG_PCVIS_RBRACKET = "PCVIS 间接编号缺少右方括号 ]，不接受注释或再次间接。"
MSG_PCVIS_RUNTIME = "PCVIS 间接编号需要读取 R 的实际值。"

# pcvis_statement（行 254）
MSG_PCVIS_RUN = "PCVIS 后需要 RUN。"
MSG_PCVIS_TARGET_LEX = "PCVIS 程序目标的源词法或截断尚未覆盖。"
MSG_PCVIS_TARGET_KINDS = "PCVIS RUN 的程序目标不能使用整数或浮点 token。"
MSG_PCVIS_TARGET_PLACEHOLDER = "PCVIS 程序目标占位的实际含义仍需确认。"
MSG_PCVIS_PARAM_LBRACKET = "PCVIS 程序目标后缺少参数左方括号 [。"
MSG_PCVIS_ST = "PCVIS 参数首先需要 ST。"
MSG_PCVIS_ST_EQUALS = "ST 后需要等号 =。"
MSG_PCVIS_ST_R = "ST 值需要 R 引用。"
MSG_PCVIS_ST_R_LBRACKET = "ST 的 R 引用缺少左方括号 [。"
MSG_PCVIS_ST_R_RBRACKET = "ST 的 R 引用缺少右方括号 ]。"
MSG_PCVIS_ST_COMMA = "ST 值后需要逗号，再填写 OF。"
MSG_PCVIS_OF = "ST 值之后需要 OF 参数。"
MSG_PCVIS_OF_EQUALS = "OF 后需要等号 =。"
MSG_PCVIS_OF_PR = "OF 值需要 PR 引用。"
MSG_PCVIS_OF_PR_LBRACKET = "OF 的 PR 引用缺少左方括号 [。"
MSG_PCVIS_OF_PR_RBRACKET = "OF 的 PR 引用缺少右方括号 ]。"
MSG_PCVIS_TAIL_PLACEHOLDER = "PCVIS 尾部占位的实际含义仍需确认。"
MSG_PCVIS_PARAM_RBRACKET = "PCVIS 参数缺少外层右方括号 ]，或尾部有多余内容。"
MSG_PCVIS_WARNING = "PCVIS 程序目标、结果内容与设备模式仍需配置确认。"

# vision_offset_condition_statement（行 300）
MSG_OFFSET_VR = "VOFFSET CONDITION 需要 VR 数据引用。"
MSG_OFFSET_WARNING = "视觉偏移数据、编号容量和设备选项仍需配置确认。"

#: 方法 → 它常量池里的全部字符串（逐字，按常量池顺序）。
SURFACE = (
    ("<module>", (
        DOCSTRING, "_integer", "rule_data", CLASS_NAME,
    )),
    (CLASS_NAME, (
        CLASS_NAME, RULE_INDEX_VALUE,
    )),
    ("tracking_value", (
        "R", "[", MSG_VALUE_LBRACKET, "...", MSG_INDIRECT_PLACEHOLDER, "integer",
        MSG_R_INDEX_KINDS, MSG_INDEX_TWO_BYTE, "annotation", MSG_INDEX_ANNOTATION,
        ":", MSG_INDEX_CROSS_LINE, "]", MSG_VALUE_RBRACKET, MSG_INDEX_RUNTIME,
        MSG_INDEX_FORM, MSG_INDEX_KINDS, MSG_INDEX_NO_LIMIT,
    )),
    ("tracking_bracket", (
        MSG_NEEDS, MSG_SLASH, MSG_FULL_STOP, "[", MSG_BRACKET_LBRACKET, "]",
        MSG_BRACKET_RBRACKET,
    )),
    ("tracking_statement", (
        RULE_SELECTION_DEFINITION, "SELBOUND", RULE_ENCODER_STATE, "ENC", "=",
        MSG_ENC_EQUALS, "LINESIM", "R", "[", MSG_STATE_MISSING,
        "unverified_number", MSG_STATE_BOUNDARY, MSG_STATE_OFF,
        RULE_LINE_STATUS, RULE_STOP, RULE_FRAME_REFERENCE, "GONE_TIME",
        RULE_GONE_TIME, RULE_PROFILE_BOUNDARY, "constraints", "parameter_names",
        ":", "warning", MSG_TRACKING_WARNING, RULE_MODE_FORMS, MSG_TRACKING_SUPPORT,
    )),
    ("vision_program_source", (
        RULE_PROGRAM_SOURCE, "SR", MSG_SOURCE_SR_AR, MSG_SOURCE_NUMBER, "string",
        "'", "identifier", MSG_SOURCE_ALIAS, MSG_SOURCE_KINDS, MSG_SOURCE_QUOTE,
        MSG_SOURCE_ENCODING, MSG_SOURCE_TOO_LONG, "...", MSG_SOURCE_ELLIPSIS,
    )),
    ("vision_statement", (
        RULE_ACTION_STRUCTURE, "constraints", "action_tokens", "identifier",
        MSG_ACTION_ALIAS, MSG_ACTION_MISSING, "GET_QUEUE", RULE_VALUE_SOURCE, "VR",
        MSG_QUEUE_VR, "TIMEOUT", ",", MSG_TIMEOUT_COMMA, "LBL", "INIT_QUEUE", "R",
        MSG_RESULT_R, "GET_NFOUND", "CAMERA_VIEW", "GET_OFFSET", "GET_READING",
        "SR", MSG_READING_SR, MSG_RESULT_NEEDS, MSG_RESULT_TAIL, "JMP",
        MSG_RESULT_JMP, MSG_JMP_LBL, "CAMERA_CALIB", "REQUEST", MSG_CALIB_REQUEST,
        "=", MSG_REQUEST_EQUALS, "LASER", MSG_LASER_NEEDS, MSG_PARAM_TAIL,
        MSG_EQUALS_TAIL, "warning", MSG_VISION_WARNING, RULE_MN_MODES,
    )),
    ("vis_statement", (
        RULE_VIS_ACTIONS, "constraints", "modern_only_actions", MSG_VIS_MODERN,
        RULE_MN_MODES, "CLEAR_MONITOR", "warning", MSG_VIS_CLEAR, "legacy_actions",
        "...", MSG_VIS_LEGACY, "identifier", MSG_VIS_ALIAS, MSG_VIS_MISSING,
    )),
    ("vis_legacy_placeholder_statement", (
        RULE_VIS_LEGACY_PARAMS, MSG_LEGACY_EMPTY, RULE_VIS_LEGACY_SOURCE,
        "constraints", "fields", "[", MSG_LEGACY_LBRACKET, MSG_LEGACY_NEEDS,
        MSG_LEGACY_ORDER, "=", MSG_EQUALS_TAIL, ",", ":", "]", MSG_LEGACY_RBRACKET,
        "warning", MSG_LEGACY_WARNING, RULE_MN_MODES,
    )),
    ("pcvis_index_value", (
        RULE_PCVIS_INDEX, "R", "[", MSG_PCVIS_LBRACKET, "integer", MSG_PCVIS_SOURCE,
        "...", MSG_PCVIS_KINDS, MSG_PCVIS_TWO_BYTE, "]", MSG_PCVIS_RBRACKET,
        MSG_PCVIS_RUNTIME,
    )),
    ("pcvis_statement", (
        RULE_PCVIS_STRUCTURE, "RUN", MSG_PCVIS_RUN, ":", "string",
        MSG_PCVIS_TARGET_LEX, MSG_PCVIS_TARGET_KINDS, "...",
        MSG_PCVIS_TARGET_PLACEHOLDER, "[", MSG_PCVIS_PARAM_LBRACKET, "ST",
        MSG_PCVIS_ST, "=", MSG_PCVIS_ST_EQUALS, "R", MSG_PCVIS_ST_R,
        MSG_PCVIS_ST_R_LBRACKET, "]", MSG_PCVIS_ST_R_RBRACKET, ",", MSG_PCVIS_ST_COMMA,
        "OF", MSG_PCVIS_OF, MSG_PCVIS_OF_EQUALS, "PR", MSG_PCVIS_OF_PR,
        MSG_PCVIS_OF_PR_LBRACKET, MSG_PCVIS_OF_PR_RBRACKET,
        MSG_PCVIS_TAIL_PLACEHOLDER, MSG_PCVIS_PARAM_RBRACKET, "warning",
        MSG_PCVIS_WARNING,
    )),
    ("vision_offset_condition_statement", (
        RULE_OFFSET_SOURCE, "VR", MSG_OFFSET_VR, RULE_DATA_REFERENCE_INDEX,
        "warning", MSG_OFFSET_WARNING,
    )),
    ("pcvis_statement.outer", (
        ":",
    )),
)

#: 原文这几处要从 ``asbn-rules.json`` 现取的表，复刻没有那个文件（见 ``NARROWED``）。
CONSTRAINT_TABLES = {
    RULE_ACTION_STRUCTURE: ("constraints", "action_tokens"),
    RULE_VIS_ACTIONS: ("constraints", "modern_only_actions"),
    RULE_VIS_LEGACY_SOURCE: ("constraints", "fields"),
    RULE_PROFILE_BOUNDARY: ("constraints", "parameter_names"),
}

#: 这一轮明确「没照原文做」的地方（每行：位置 / 原文 / 复刻怎么办）。
NARROWED = (
    ("rule_data()",
     "原文从 resources/asbn/asbn-rules.json 现取 constraints 表",
     "复刻的 app/resources 是空的，:func:`constraints` 取不到就回 {}；"
     "取不到时那几处「动作不在表里就报错」的判断一律跳过（宁可不说，也不误报）"),
    ("finish(rule, strict=True)",
     "原文语句结尾由 parser_base 的 finish 收尾并检查多余 token",
     "复刻的 _Parser 没有 finish，语句尾巴多余内容这一轮不报"),
    ("reject(话术, 规则, 词)",
     "原文 reject 只报一条错误、不吃词",
     "复刻的 _Parser.reject(规则, 话术) 会吃词，所以这里统一用 report，"
     "吃不吃词由上下文自己 take"),
    ("numbered_reference(规则, 词集, annotation=…)",
     "原文在 parameters.py 第 456 行，自带一套话术（本模块常量池里没有）",
     "复刻只认 SR/AR 后面一个 [整数]（或 … 占位），左/右括号借本模块"
     "「间接编号」那两句，其余只吃词不报"),
    ("data_encoded_index / data_encoded_value",
     "原文带规则号参数（如 vision.value_source）",
     "复刻直接调 asbndata 的同名函数（那里自带规则号 data.encoded_index），"
     "所以面板「规则」一列显示的是 data 那一支的号"),
    ("vis_legacy_placeholder_statement",
     "原文按 fields 表逐字段读「名字 = 值」",
     "没有 fields 表时只报「旧 VIS 程序来源占位」并停（不猜字段名）"),
    ("pcvis_statement.outer",
     "原文行 258 有个内部函数 outer（192 字节，常量只有 ':'）",
     "复刻照「读一个 R[...] / PR[...]」这个用途重写；具体分支是推断"),
    ("类体常量 ('tracking.index_value',)",
     "原文类体常量池里有这一条（KW_NAMES 形），用途未判明",
     "复刻只把它记成常量 RULE_INDEX_VALUE，不当默认值用"),
    ("vision_offset_condition_statement 的 'CONDITION'",
     "原文这个语句由分派器按两个字（VOFFSET CONDITION）认，"
     "它自己的名字表里没有 word/peek，所以 CONDITION 那一个词不是它吃的",
     "复刻的分派只认首词，所以这里自己跳过 'CONDITION' 与一个可选的逗号 —— "
     "两种写法（VOFFSET CONDITION VR[1] / VOFFSET VR[1]）都放过，属于推断"),
)


# ---------------------------------------------------------------- 工具
def constraints(rule):
    """``rule_data()[rule]['constraints']``；原文文件不在就回 ``{}``。"""
    try:
        return rule_data()[rule]["constraints"]
    except (KeyError, OSError, ValueError):
        return {}


def numbered_reference(parser, rule, names=None, annotation=True):
    """原文 ``numbered_reference``：``SR[…]`` / ``AR[…]`` 这类整体引用。"""
    token = parser.take()
    if names is not None and token is not None and token.word not in names:
        parser.report("error", MSG_NEEDS + MSG_SLASH.join(names) + MSG_FULL_STOP,
                      rule, token)
    parser.expect("[", MSG_VALUE_LBRACKET, rule)
    inner = parser.take()
    if inner is not None and getattr(inner, "word", "") == "...":
        parser.unknown(MSG_INDIRECT_PLACEHOLDER, inner)
    elif inner is not None and getattr(inner, "kind", "") != "integer":
        parser.report("error", MSG_R_INDEX_KINDS, rule, inner)
    parser.expect("]", MSG_VALUE_RBRACKET, rule)
    if annotation:
        parser.unknown(MSG_INDEX_ANNOTATION, inner)
    return None


def data_encoded_index(parser, rule=None):
    """原文 ``data_encoded_index``：``R[…]`` 形式的编号；直接借 data 那一支。"""
    return asbndata.data_encoded_index(parser)


def data_encoded_value(parser, rule=None):
    """原文 ``data_encoded_value``：``VR[…]`` 这类值；直接借 data 那一支。"""
    return asbndata.data_encoded_value(parser)


# ---------------------------------------------------------------- 10 个方法
def tracking_value(parser, rule=RULE_INDEX_VALUE):
    """原文行 12（1,002 字节）：跟踪指令里的一个编号（直接整数 / 占位 / ``R[…]``）。"""
    value = parser.take()
    if value is None:
        return None
    if value.word == "R":
        parser.expect("[", MSG_VALUE_LBRACKET, rule)
        index = parser.take()
        if index is None:
            return None
        if getattr(index, "number_type_unknown", False) or index.word == "...":
            parser.unknown(MSG_INDIRECT_PLACEHOLDER, index)
        elif getattr(index, "kind", "") != "integer":
            parser.report("error", MSG_R_INDEX_KINDS, rule, index)
        elif len(index.text) > TEXT_LIMIT or _integer(index) > REGISTER_MAX:
            parser.unknown(MSG_INDEX_TWO_BYTE, index)
        following = parser.peek()
        if following is not None and getattr(following, "kind", "") == "annotation":
            parser.take()
            parser.unknown(MSG_INDEX_ANNOTATION, value)
        elif following is not None and following.text == ":":
            parser.unknown(MSG_INDEX_CROSS_LINE, value)
        else:
            parser.expect("]", MSG_VALUE_RBRACKET, rule)
            parser.unknown(MSG_INDEX_RUNTIME, value)
            return None
    if value.word in PLACEHOLDER_WORDS or getattr(value, "number_type_unknown", False):
        parser.unknown(MSG_INDEX_FORM, value)
        return None
    if getattr(value, "kind", "") != "integer":
        parser.report("error", MSG_INDEX_KINDS, rule, value)
        return None
    if len(value.text) > TEXT_LIMIT or _integer(value) > REGISTER_MAX:
        parser.unknown(MSG_INDEX_NO_LIMIT, value)
        return None
    return None


def tracking_bracket(parser, rule, names=None):
    """原文行 39（330 字节）：``名字 [编号]`` 那一段。"""
    if names is not None:
        name = parser.take()
        if name is not None and name.word not in names:
            parser.report("error", MSG_NEEDS + MSG_SLASH.join(names) + MSG_FULL_STOP,
                          rule, name)
    parser.expect("[", MSG_BRACKET_LBRACKET, rule)
    tracking_value(parser, rule)
    parser.expect("]", MSG_BRACKET_RBRACKET, rule)
    return None


def tracking_statement(parser):
    """原文行 49（1,506 字节）：18 个跟踪类语句头共用的分派。"""
    head = parser.take()
    rule = RULE_PROFILE_BOUNDARY
    if head is None:
        return None
    name = head.word
    if name in SELBOUND_HEADS:
        rule = RULE_SELECTION_DEFINITION
        if name == "SELBOUND":
            tracking_bracket(parser, rule, TRACK_SLOTS)
            tracking_bracket(parser, rule, BOUND_SLOTS)
        else:
            tracking_bracket(parser, rule)
            tracking_bracket(parser, rule, SENSOR_SLOTS)
    elif name in ENCODER_HEADS:
        rule = RULE_ENCODER_STATE
        tracking_bracket(parser, rule)
        if name == "ENC":
            parser.expect("=", MSG_ENC_EQUALS, rule)
        elif name == "LINESIM" and parser.at("="):
            following = parser.peek()
            after = parser.tokens[parser.index + 1:parser.index + 3]
            if len(after) != 2 or after[0].word != "R" or after[1].text != "[":
                parser.take()
        state = parser.take()
        if state is None:
            parser.report("error", MSG_STATE_MISSING, rule, following)
        elif getattr(state, "kind", "") in ("string", "system_variable") \
                or getattr(state, "number_type_unknown", False) \
                or (len(state.text) > TEXT_LIMIT
                    and getattr(state, "kind", "") != "unverified_number"):
            parser.unknown(MSG_STATE_BOUNDARY, state)
        if state is not None and state.word not in ON_OFF_STATES:
            parser.unknown(MSG_STATE_OFF, state)
        if name == "LINESIM":
            tracking_bracket(parser, rule, R_SLOTS)
    elif name in LINE_STATUS_HEADS:
        rule = RULE_LINE_STATUS
        tracking_bracket(parser, rule)
        tracking_bracket(parser, rule, R_SLOTS)
    elif name in STOP_HEADS:
        rule = RULE_STOP
    elif name in FRAME_HEADS:
        rule = RULE_FRAME_REFERENCE
        slots = [TRACK_SLOTS, PR_SLOTS]
        for position, names in enumerate(slots):
            if position == 1 and parser.at(":"):
                parser.take()
            tracking_bracket(parser, rule, names)
    elif name == "GONE_TIME":
        rule = RULE_GONE_TIME
        slots = [None, TRACK_SLOTS, PR_SLOTS, ("TRIG",)]
        for names in slots:
            tracking_bracket(parser, rule, names)
    else:
        rule = RULE_PROFILE_BOUNDARY
        table = constraints(rule).get("parameter_names") or {}
        for names in table.get(name) or ():
            tracking_bracket(parser, rule, names)
    parser.report("warning", MSG_TRACKING_WARNING, RULE_MODE_FORMS, head)
    parser.unknown(MSG_TRACKING_SUPPORT, head)
    return None


def quoted_name(parser, rule, message_kinds):
    """``'名字'`` 那一段。复刻的词法器把它拆成 ``'``、名字、``'`` 三个 token。

    原文的 token 是一个带引号的整体（``text[1:-1]`` 取名字、``startswith("'")``
    判断引号），这里按复刻的切法读，检查和话术一条不少。
    """
    value = parser.peek()
    if value is None or value.text != "'":
        if value is not None and getattr(value, "kind", "") == "identifier":
            parser.unknown(MSG_SOURCE_ALIAS, value)
        parser.report("error", message_kinds, rule, value)
        parser.take()
        return None
    parser.take()
    name = parser.take()
    if parser.at("'"):
        parser.take()
    else:
        parser.unknown(MSG_SOURCE_QUOTE, value)
    body = getattr(name, "text", "") or ""
    if not body.isascii():
        parser.unknown(MSG_SOURCE_ENCODING, value)
    elif len(body) > NAME_BYTES:
        parser.report("error", MSG_SOURCE_TOO_LONG, rule, value)
    if body == "...":
        parser.unknown(MSG_SOURCE_ELLIPSIS, value)
    return name


def vision_program_source(parser):
    """原文行 105（850 字节）：``VISION`` 后面那个程序来源。"""
    rule = RULE_PROGRAM_SOURCE
    value = parser.peek()
    if value is None:
        return None
    if value.word in SOURCE_WORDS:
        numbered_reference(parser, rule, (value.word,), annotation=(value.word == "SR"))
        parser.unknown(MSG_SOURCE_SR_AR, value)
        return None
    if getattr(value, "number_type_unknown", False):
        parser.unknown(MSG_SOURCE_NUMBER, value)
    quoted_name(parser, rule, MSG_SOURCE_KINDS)
    return None


def vision_statement(parser):
    """原文行 129（1,712 字节）：``VISION <动作>, …`` 这一长串分支。"""
    head = parser.take()
    rule = RULE_ACTION_STRUCTURE
    action = parser.take()
    if action is None:
        return None
    tokens = constraints(rule).get("action_tokens")
    if tokens is not None and action.word not in tokens:
        if getattr(action, "kind", "") == "identifier":
            parser.unknown(MSG_ACTION_ALIAS, action)
        parser.report("error", MSG_ACTION_MISSING, rule, action)
    name = action.word
    if name in QUEUE_HEADS:
        vision_program_source(parser)
    if name == "GET_QUEUE":
        data_encoded_value(parser, RULE_VALUE_SOURCE)
        parser.expect("VR", MSG_QUEUE_VR, rule)
        data_encoded_index(parser, RULE_VALUE_SOURCE)
        if parser.word() == "TIMEOUT":
            parser.take()
            parser.expect(",", MSG_TIMEOUT_COMMA, rule)
            numbered_reference(parser, rule, ("LBL",), annotation=False)
    elif name == "INIT_QUEUE":
        data_encoded_value(parser, RULE_VALUE_SOURCE)
    elif name in PASSFAIL_HEADS:
        parser.expect("R", MSG_RESULT_R, rule)
        data_encoded_index(parser, RULE_VALUE_SOURCE)
    elif name in READING_HEADS:
        if name == "GET_READING":
            parser.expect("SR", MSG_READING_SR, rule)
        else:
            parser.expect("SR", MSG_RESULT_NEEDS + "SR" + MSG_RESULT_TAIL, rule)
        data_encoded_index(parser, RULE_VALUE_SOURCE)
    elif name == "CAMERA_VIEW":
        parser.expect("JMP", MSG_RESULT_JMP, rule)
        numbered_reference(parser, rule, ("LBL",), annotation=False)
    elif name == "CAMERA_CALIB":
        parser.expect("REQUEST", MSG_CALIB_REQUEST, rule)
        parser.expect("=", MSG_REQUEST_EQUALS, rule)
        parser.take()
    elif name in PARAM_HEADS:
        head_word = parser.take()
        if head_word is not None and head_word.word == "LASER":
            for laser in LASER_WORDS:
                parser.expect(laser, MSG_LASER_NEEDS + laser + MSG_PARAM_TAIL, rule)
                parser.expect("=", laser + MSG_EQUALS_TAIL, rule)
                parser.take()
                if laser == LASER_WORDS[0]:
                    parser.expect(",", MSG_LASER_NEEDS + LASER_WORDS[1]
                                  + MSG_PARAM_TAIL, rule)
    elif name in FIND_HEADS:
        parser.take()
    parser.report("warning", MSG_VISION_WARNING, RULE_MN_MODES, head)
    return None


def vis_statement(parser):
    """原文行 184（798 字节）：``VIS``（老写法）与动作名分开看。"""
    rule = RULE_VIS_ACTIONS
    action = parser.tokens[1] if len(parser.tokens) > 1 else None
    if action is None:
        return None
    spec = constraints(rule)
    modern = spec.get("modern_only_actions") or ()
    legacy = spec.get("legacy_actions") or ()
    if action.word in modern:
        parser.unknown(MSG_VIS_MODERN, parser.peek())
        vision_statement(parser)
        return None
    if action.word == "CLEAR_MONITOR":
        head = parser.take()
        parser.take()
        parser.report("warning", MSG_VIS_CLEAR, rule, head)
        return None
    if action.word in legacy:
        if len(parser.tokens) > 2 and parser.tokens[2].word == "...":
            vis_legacy_placeholder_statement(parser)
            return None
        parser.unknown(MSG_VIS_LEGACY, action)
        return None
    if getattr(action, "kind", "") == "identifier":
        parser.unknown(MSG_VIS_ALIAS, action)
    parser.report("error", MSG_VIS_MISSING, rule, action)
    return None


def vis_legacy_placeholder_statement(parser):
    """原文行 209（758 字节）：旧 VIS 的 ``[名字 = 值, …]``。"""
    head = parser.take()
    parser.take()
    parser.unknown(MSG_LEGACY_EMPTY, head)
    parser.expect("[", MSG_LEGACY_LBRACKET, RULE_VIS_LEGACY_PARAMS)
    fields = constraints(RULE_VIS_LEGACY_SOURCE).get("fields")
    if not fields:
        parser.unknown(MSG_VIS_LEGACY, head)
        return None
    for index, name in enumerate(fields):
        if index and not parser.expect(",", MSG_LEGACY_NEEDS + name
                                    + MSG_LEGACY_ORDER, RULE_VIS_LEGACY_PARAMS):
            return None
        parser.expect(name, MSG_LEGACY_NEEDS + name + MSG_LEGACY_ORDER,
                      RULE_VIS_LEGACY_PARAMS)
        parser.expect("=", name + MSG_EQUALS_TAIL, RULE_VIS_LEGACY_PARAMS)
        parser.take()
    parser.expect("]", MSG_LEGACY_RBRACKET, RULE_VIS_LEGACY_PARAMS)
    parser.report("warning", MSG_LEGACY_WARNING, RULE_MN_MODES, head)
    return None


def pcvis_index_value(parser):
    """原文行 235（650 字节）：``PCVIS`` 的编号（直接整数 / 占位 / ``R[…]``）。"""
    rule = RULE_PCVIS_INDEX
    value = parser.peek()
    if value is None:
        return None
    if value.word == "R":
        parser.take()
        parser.expect("[", MSG_PCVIS_LBRACKET, rule)
        inner = parser.take()
        if inner is None:
            return None
        if getattr(inner, "kind", "") != "integer":
            if getattr(inner, "number_type_unknown", False) or inner.word == "...":
                parser.unknown(MSG_PCVIS_KINDS, inner)
            else:
                parser.report("error", MSG_PCVIS_SOURCE, rule, inner)
        elif len(inner.text) > TEXT_LIMIT or _integer(inner.text) > INT32_MAX:
            parser.unknown(MSG_PCVIS_TWO_BYTE, inner)
        elif _integer(inner.text) > REGISTER_MAX:
            parser.unknown(MSG_PCVIS_TWO_BYTE, inner)
        parser.expect("]", MSG_PCVIS_RBRACKET, rule)
        parser.unknown(MSG_PCVIS_RUNTIME, inner)
        return None
    if getattr(value, "number_type_unknown", False) or value.word in PLACEHOLDER_WORDS:
        parser.take()
        parser.unknown(MSG_PCVIS_KINDS, value)
        return None
    if getattr(value, "kind", "") != "integer":
        parser.report("error", MSG_PCVIS_KINDS, rule, value)
        parser.take()
        return None
    parser.take()
    if len(value.text) > TEXT_LIMIT or _integer(value) > REGISTER_MAX:
        parser.unknown(MSG_PCVIS_TWO_BYTE, value)
    return None


def pcvis_statement(parser):
    """原文行 254（1,588 字节）：``PCVIS RUN <目标> [ST = R[…], OF = PR[…]]``。"""
    rule = RULE_PCVIS_STRUCTURE
    head = parser.take()
    if head is None:
        return None
    parser.expect("RUN", MSG_PCVIS_RUN, rule)

    def outer(name, missing, reference, reference_message, open_message,
              close_message):
        """``ST`` / ``OF`` 后面那一个 ``名字[编号]``（原文行 258 的那个内部函数）。"""
        parser.expect(name, missing, rule)
        parser.expect("=", name + MSG_EQUALS_TAIL, rule)
        target = parser.take()
        if target is not None and target.word != reference:
            parser.report("error", reference_message, rule, target)
        parser.expect("[", open_message, rule)
        parser.take()
        parser.expect("]", close_message, rule)
        return target

    program = parser.peek()
    if program is not None:
        if getattr(program, "number_type_unknown", False):
            parser.unknown(MSG_PCVIS_TARGET_LEX, program)
        if program.text == "'":
            parser.take()
            name = parser.take()
            if parser.at("'"):
                parser.take()
            else:
                parser.unknown(MSG_PCVIS_TARGET_LEX, program)
            if getattr(name, "word", "") == "...":
                parser.unknown(MSG_PCVIS_TARGET_PLACEHOLDER, program)
        elif program.word == "...":
            parser.unknown(MSG_PCVIS_TARGET_PLACEHOLDER, program)
            parser.take()
        else:
            parser.report("error", MSG_PCVIS_TARGET_KINDS, rule, program)
            parser.take()
    parser.expect("[", MSG_PCVIS_PARAM_LBRACKET, rule)
    if not parser.at("]"):
        outer("ST", MSG_PCVIS_ST, "R", MSG_PCVIS_ST_R,
              MSG_PCVIS_ST_R_LBRACKET, MSG_PCVIS_ST_R_RBRACKET)
        parser.expect(",", MSG_PCVIS_ST_COMMA, rule)
        outer("OF", MSG_PCVIS_OF, "PR", MSG_PCVIS_OF_PR,
              MSG_PCVIS_OF_PR_LBRACKET, MSG_PCVIS_OF_PR_RBRACKET)
    parser.expect("]", MSG_PCVIS_PARAM_RBRACKET, rule)
    parser.report("warning", MSG_PCVIS_WARNING, rule, head)
    return None


def vision_offset_condition_statement(parser):
    """原文行 300（190 字节）：``VOFFSET CONDITION, VR[…]``。"""
    rule = RULE_OFFSET_SOURCE
    head = parser.take()
    if head is None:
        return None
    if parser.at("CONDITION"):
        parser.take()
    if parser.at(","):
        parser.take()
    parser.expect("VR", MSG_OFFSET_VR, rule)
    data_encoded_index(parser, RULE_DATA_REFERENCE_INDEX)
    parser.report("warning", MSG_OFFSET_WARNING, rule, head)
    return None


# ---------------------------------------------------------------- 接线
def _statement_tokens(tokens):
    """去掉行首「N :」和句末的分号哨兵（和 ``asbnwelding`` 同一套接线）。"""
    items = list(tokens or ())
    while items and getattr(items[-1], "text", "") == STATEMENT_END:
        items.pop()
    if len(items) >= 2 and getattr(items[0], "kind", "") == "integer" \
            and getattr(items[1], "text", "") == ":":
        items = items[2:]
    return items


#: 语句头 → 处理方法（原文 ``parse`` 里那几条字面量判断，逐条对上）。
DISPATCH = {}
for _head in sorted(TRACKING_HEADS):
    DISPATCH[_head] = tracking_statement
DISPATCH["VISION"] = vision_statement
DISPATCH["VIS"] = vis_statement
DISPATCH["PCVIS"] = pcvis_statement
DISPATCH["VOFFSET"] = vision_offset_condition_statement
del _head


def statement_problems(tokens):
    """一条语句的 token → 若干 ``PanelProblem``（和面板同一个形）。"""
    parser = _Parser(_statement_tokens(tokens))
    function = DISPATCH.get(parser.word())
    if function is None:
        return []
    try:
        function(parser)
    except _Stop:
        pass
    return parser.problems


def body_statements(content):
    """程序正文里的语句（跳过 /PROG、/ATTR、/APPL 这些段标记）。"""
    out = []
    for statement in asbnlexer.logical_statements(content or ""):
        prefix = (getattr(statement, "prefix", None) or "").upper()
        if prefix:
            continue
        tokens = getattr(statement, "tokens", None)
        if tokens:
            out.append(tokens)
    return out


def problems(content):
    """整段程序文本 → 视觉/跟踪这一层认的那些语句上的全部问题。"""
    out = []
    for tokens in body_statements(content):
        out.extend(statement_problems(tokens))
    return out


class VisionTrackingParser(object):
    """原文那个类（第 11 行，类体 76 字节）：10 个方法挂在它身上。"""

    def __init__(self, tokens=None):
        self.parser = _Parser(tokens)

    def __len__(self):
        return len(self.parser)

    @property
    def problems(self):
        return self.parser.problems

    @property
    def unknowns(self):
        return self.parser.unknowns

    def tracking_value(self, rule=RULE_INDEX_VALUE):
        return tracking_value(self.parser, rule)

    def tracking_bracket(self, rule, names=None):
        return tracking_bracket(self.parser, rule, names)

    def tracking_statement(self):
        return tracking_statement(self.parser)

    def vision_program_source(self):
        return vision_program_source(self.parser)

    def vision_statement(self):
        return vision_statement(self.parser)

    def vis_statement(self):
        return vis_statement(self.parser)

    def vis_legacy_placeholder_statement(self):
        return vis_legacy_placeholder_statement(self.parser)

    def pcvis_index_value(self):
        return pcvis_index_value(self.parser)

    def pcvis_statement(self):
        return pcvis_statement(self.parser)

    def vision_offset_condition_statement(self):
        return vision_offset_condition_statement(self.parser)
