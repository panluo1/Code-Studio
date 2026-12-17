# -*- coding: utf-8 -*-
"""运动附加选项与定时动作。

（上面这一行是原文模块的文档串，逐字来自 ``app/core/asbn/motion_options.py`` 的
``co_consts[0]``。原文转储 51,259 字节、24 个代码对象，魔数 ``cb 0d 0d 0a``
（CPython 3.12）。第 180 轮搬进来。）

这个模块管「运动附加选项」：一条运动语句末尾那些方括号、圆括号里的修饰项。

* ``PR_CALL``    —— 运动里的程序调用；
* ``VIA``        —— 途经点；
* ``SS`` / ``SE`` / ``SS_EXT`` —— 速度倍率（含扩展的三项形式）；
* ``OPT`` / ``ALIM`` / ``CS`` / ``CTV`` —— 优化、加速度上限、转角速度；
* ``EV`` / ``IND`` —— 事件与数字量；
* ``OPTM`` / ``WV`` / ``SYNCTIME`` / ``ORNT_BASE`` / ``SEARCH`` / ``GUN`` / ``NOM``；
* 直接输出（``DO[i]=…`` 那种）与定时/定距动作。

原文的结构是 ``class MotionOptionsParser`` 里 22 个方法（第 26–688 行）。复刻照
``asbnequipment.py`` 的老办法：方法写成模块级函数、名字一一对应，最后绑回
``MotionOptionsParser`` 上；``problems(content)`` 与 ``statement_problems(tokens)``
给 ``validator`` 用。

读字节码时挖出来的一个硬事实（值得记一笔）：这份 ``.pyc`` 里 ``COMPARE_OP``
之后跟 4 个 0 字节（两个 CACHE）而**后面没有条件跳跃**的地方，本模块 78 处；
``CONTAINS_OP`` 之后几乎处处都有跳跃。也就是说这些比较的结果在字节码里没有被
消费掉——原文要么真有一堆「比较了不用」的语句，要么产出这份字节码的工具在那
一处吞了跳跃指令。复刻按「比较守住后面那几句」的意图写（``_skim180.py`` 的
转储是证据，见 CHANGELOG 第 180 轮）。

NARROWED（本轮没能逐条钉死、按「宁可少报」处理的地方）：

* 规则表：原文用 ``rule_data()[规则键]["constraints"]`` 取数。复刻仓里没有
  ``resources/asbn/asbn-rules.json``（``asbnresources.rule_data()`` 一调就抛
  ``FileNotFoundError``），所以 ``FALLBACK_RULES`` 把每个键用到的字段按原文常量
  池里的字面量补了一份，取不到就回落。
* ``motion_program_call``（350 条指令）的十句话术全搬了，括号参数只接到能确认
  的 ``=`` 形式、30 项计数上限和双引号名称。
* ``motion_timed``（376 条指令）的十五句话术全搬了，动作分支只搬 ``R`` 引用、
  整数/小数、``TB`` / ``BEFORE`` 和直接输出三类。
* ``motion_modifiers`` 是最大的一个（986 条指令、33 个局部名）。分发顺序照字节码
  里 ``LOAD_CONST`` 的先后搬：PR_CALL → VIA → SS_EXT → SE/SS → OPT → ALIM → CS
  → CTV → EV/IND → OPTM → 圆载头 → SYNCTIME → WV → ORNT_BASE → SEARCH → GUN →
  NOM → 高级组 → 直接输出 → 定时/定距。每一支之后原文都 ``continue``。
* ``motion_modifier_heads`` 在原文里是「从规则表算这批运动头」的小helper，
  复刻按它在类体里的位置和 ``rule_data`` 的用法重写，字段名取 ``heads``。
"""

import asbnapplications
import asbncontrols
import asbnmodels
import asbnresources
from asbnapplications import PanelProblem, _Parser, _Stop, application_integer

# ---------------------------------------------------------------- 原文身份数
#: 原文模块路径（复刻里没有这份源码，只有打包进 .exe 的字节码）。
ORIGINAL_PATH = "app/core/asbn/motion_options.py"

#: 转储出来的 .pyc 字节数。
PYC_BYTES = 51259

#: 文件头魔数（CPython 3.12）。
PYC_MAGIC = "cb0d0d0a"

#: 编出这份字节码的 Python 版本。
PYTHON = "3.12"

#: 模块文档串（上面那一行）。
ORIGINAL_DOCSTRING = "运动附加选项与定时动作。"

#: 24 个代码对象：模块体 + 类体 + 20 个方法 + 2 个生成器表达式。
CODE_OBJECTS = 24

#: 原文模块体 import / 引用的名字（``co_names`` 里看到的那几个）。
IMPORTED_NAMES = ("_Stop", "struct", "models", "_integer", "rules",
                  "DIGITAL_OUTPUTS", "NUMERIC_OUTPUTS", "rule_data")

#: 原文类名与它在源码里的行号。
CLASS_NAME = "MotionOptionsParser"
CLASS_LINE = 25

#: 方法 → 原文源码行号（``co_firstlineno``）。
METHOD_LINES = {
    "motion_modifier_heads": 26,
    "motion_word_value": 38,
    "motion_optimization_time": 46,
    "motion_circular_load": 54,
    "motion_synchronization_time": 70,
    "motion_wave_parameter": 83,
    "motion_orientation_modifier": 99,
    "motion_search_modifier": 126,
    "motion_gun_modifier": 147,
    "motion_opt_parameters": 190,
    "motion_acceleration_limit": 215,
    "motion_corner_speed": 247,
    "motion_corner_velocity": 262,
    "motion_ev_parameter": 287,
    "motion_program_scalar": 299,
    "motion_program_call": 311,
    "motion_program_call.<genexpr>": 355,
    "motion_via_modifier": 373,
    "motion_ss_extended": 403,
    "motion_modifiers": 432,
    "motion_timed": 645,
    "motion_timed.<genexpr>": 658,
}

#: 方法 → 字节码字节数（``len(co_code)``）。
METHOD_BYTES = {
    "motion_modifier_heads": 442,
    "motion_word_value": 190,
    "motion_optimization_time": 234,
    "motion_circular_load": 544,
    "motion_synchronization_time": 378,
    "motion_wave_parameter": 486,
    "motion_orientation_modifier": 1004,
    "motion_search_modifier": 762,
    "motion_gun_modifier": 1490,
    "motion_opt_parameters": 944,
    "motion_acceleration_limit": 1000,
    "motion_corner_speed": 400,
    "motion_corner_velocity": 888,
    "motion_ev_parameter": 316,
    "motion_program_scalar": 396,
    "motion_program_call": 2732,
    "motion_program_call.<genexpr>": 64,
    "motion_via_modifier": 1148,
    "motion_ss_extended": 1052,
    "motion_modifiers": 5282,
    "motion_timed": 2362,
    "motion_timed.<genexpr>": 58,
}

#: 方法 → 指令条数（``_m180.txt`` 数出来的）。
METHOD_INSTRUCTIONS = {
    "motion_modifier_heads": 53,
    "motion_word_value": 29,
    "motion_optimization_time": 43,
    "motion_circular_load": 96,
    "motion_synchronization_time": 59,
    "motion_wave_parameter": 67,
    "motion_orientation_modifier": 145,
    "motion_search_modifier": 124,
    "motion_gun_modifier": 215,
    "motion_opt_parameters": 132,
    "motion_acceleration_limit": 146,
    "motion_corner_speed": 80,
    "motion_corner_velocity": 141,
    "motion_ev_parameter": 53,
    "motion_program_scalar": 43,
    "motion_program_call": 350,
    "motion_program_call.<genexpr>": 19,
    "motion_via_modifier": 171,
    "motion_ss_extended": 171,
    "motion_modifiers": 986,
    "motion_timed": 376,
    "motion_timed.<genexpr>": 16,
}

#: 类体里那 22 个方法名，按原文行号排。
METHOD_ORDER = tuple(sorted(METHOD_LINES, key=lambda name: METHOD_LINES[name]))

# ---------------------------------------------------------------- 规则键
#: 原文常量池里以 ``motion.`` 开头的规则键，共 38 个。
RULES = (
    "motion.optimization_time",
    "motion.synchronization_time",
    "motion.wave_parameter",
    "motion.orientation_base",
    "motion.opt_parameters",
    "motion.acceleration_limit",
    "motion.corner_speed",
    "motion.corner_velocity",
    "motion.ev_parameter",
    "motion.pr_call_modifier",
    "motion.via_modifier",
    "motion.ss_extended_parameter",
    "motion.ss_se_parameters",
    "motion.a_s_single_position",
    "motion.modifier_duplicate_flags",
    "motion.circular_load_parameters",
    "motion.advanced_modifier_groups",
    "motion.output_clause",
    "motion.timed_parameter",
    "motion.joint_disallowed_modifiers",
    "motion.search_modifier",
    "motion.gun_modifier",
    "motion.advanced_option_forms",
    "motion.known_suffix",
    "motion.nom_modifier",
    "motion.epc_reference",
    "motion.ls_schedule_parameter",
    "motion.timed_output_conflict",
    "motion.output_count",
    "motion.acc_parameter",
    "motion.ct_integer",
    "motion.pspd_parameter",
    "motion.clok_parameter",
    "motion.dpm_parameter",
    "motion.offset_reference",
    "motion.coord_reference",
    "motion.rampto_parameter",
    "motion.timed_action",
)

#: 常用的那几把键单独给个名字（省得正文里到处写全串）。
RULE_OPTIMIZATION_TIME = "motion.optimization_time"
RULE_SYNCHRONIZATION_TIME = "motion.synchronization_time"
RULE_WAVE_PARAMETER = "motion.wave_parameter"
RULE_ORIENTATION_BASE = "motion.orientation_base"
RULE_OPT_PARAMETERS = "motion.opt_parameters"
RULE_ACCELERATION_LIMIT = "motion.acceleration_limit"
RULE_CORNER_SPEED = "motion.corner_speed"
RULE_CORNER_VELOCITY = "motion.corner_velocity"
RULE_EV_PARAMETER = "motion.ev_parameter"
RULE_PR_CALL_MODIFIER = "motion.pr_call_modifier"
RULE_VIA_MODIFIER = "motion.via_modifier"
RULE_SS_EXTENDED_PARAMETER = "motion.ss_extended_parameter"
RULE_SS_SE_PARAMETERS = "motion.ss_se_parameters"
RULE_A_S_SINGLE_POSITION = "motion.a_s_single_position"
RULE_MODIFIER_DUPLICATE_FLAGS = "motion.modifier_duplicate_flags"
RULE_CIRCULAR_LOAD_PARAMETERS = "motion.circular_load_parameters"
RULE_ADVANCED_MODIFIER_GROUPS = "motion.advanced_modifier_groups"
RULE_OUTPUT_CLAUSE = "motion.output_clause"
RULE_TIMED_PARAMETER = "motion.timed_parameter"
RULE_JOINT_DISALLOWED_MODIFIERS = "motion.joint_disallowed_modifiers"
RULE_SEARCH_MODIFIER = "motion.search_modifier"
RULE_GUN_MODIFIER = "motion.gun_modifier"
RULE_ADVANCED_OPTION_FORMS = "motion.advanced_option_forms"
RULE_KNOWN_SUFFIX = "motion.known_suffix"
RULE_NOM_MODIFIER = "motion.nom_modifier"
RULE_EPC_REFERENCE = "motion.epc_reference"
RULE_LS_SCHEDULE_PARAMETER = "motion.ls_schedule_parameter"
RULE_TIMED_OUTPUT_CONFLICT = "motion.timed_output_conflict"
RULE_OUTPUT_COUNT = "motion.output_count"
RULE_ACC_PARAMETER = "motion.acc_parameter"
RULE_CT_INTEGER = "motion.ct_integer"
RULE_RAMPTO_PARAMETER = "motion.rampto_parameter"
RULE_TIMED_ACTION = "motion.timed_action"

#: 原文常量池里出现的几个数（当阈值用）。
SHORT_LIMIT = 32768         # 16 位有符号的上界。
UNSIGNED_LIMIT = 65536      # 16 位无符号的上界。
BYTE_LIMIT = 256            # 一个字节的编号上限。
NUMBER_VALUE_LIMIT = 2147483647
OUTPUT_COUNT_LIMIT = 10     # 运动里直接输出的上限（话术里写着 10）。
PR_CALL_ARGUMENT_LIMIT = 30 # PR_CALL 参数分隔计数上限（话术里写着 30）。

#: 占位 token 的原文（原文常量池里那个三点）。
PLACEHOLDER = "..."

#: 数字型 token 的几种「边界」词法种类（原文用 frozenset 比）。
NUMBER_BOUNDARIES = ("annotation", "string", "system_variable")
NUMBER_BOUNDARIES_WITH_END = ("annotation", "string", "end", "system_variable")

#: 原文 ``rule_data()[键]`` 的可选回落。字段名与原文 ``constraints`` 那一段一致。
FALLBACK_RULES = {
    RULE_OPTIMIZATION_TIME: {"constraints": {"minimum": 0, "maximum": SHORT_LIMIT}},
    RULE_SYNCHRONIZATION_TIME: {"constraints": {"minimum": 0}},
    RULE_WAVE_PARAMETER: {"constraints": {"minimum": 0}},
    RULE_ORIENTATION_BASE: {
        "constraints": {"supported_motion_readers": ("L", "C", "J", "A", "S")},
        "directions": ("X", "Y", "Z"),
    },
    RULE_OPT_PARAMETERS: {"constraints": {"fields": ("S", "A", "C", "P"),
                                          "slots": 2}},
    RULE_ACCELERATION_LIMIT: {
        "constraints": {"supported_motion_readers": ("L", "C", "J", "A", "S")},
    },
    RULE_CORNER_SPEED: {"constraints": {"supported_motion_readers": ("L", "C", "J")}},
    RULE_CORNER_VELOCITY: {"constraints": {"minimum": 0}},
    RULE_EV_PARAMETER: {"constraints": {"minimum": 0, "maximum": SHORT_LIMIT}},
    RULE_PR_CALL_MODIFIER: {"constraints": {"minimum": 0}},
    RULE_VIA_MODIFIER: {"constraints": {"supported_motion_readers": ("L", "C"),
                                        "terminations": ("CNT", "FINE", "DEFAULT")}},
    RULE_SS_EXTENDED_PARAMETER: {"constraints": {"minimum": 0,
                                                 "maximum": SHORT_LIMIT}},
    RULE_SS_SE_PARAMETERS: {"constraints": {"minimum": 0}},
    RULE_A_S_SINGLE_POSITION: {"constraints": {"modifier_kind": "single"},
                               "flags": 0},
    RULE_MODIFIER_DUPLICATE_FLAGS: {"constraints": {"flags": 0}},
    RULE_CIRCULAR_LOAD_PARAMETERS: {
        "supported_motion_readers": ("L", "C"),
        "bracket_minimum": 0,
        "literal_minimum": 1,
        "head_tokens": ("CIRCLE", "CIRCULAR"),
        "rejected_token_ids": (),
    },
    RULE_ADVANCED_MODIFIER_GROUPS: {"groups": ()},
    RULE_OUTPUT_CLAUSE: {"constraints": {"maximum": OUTPUT_COUNT_LIMIT}},
    RULE_TIMED_PARAMETER: {"constraints": {"minimum": 0}},
    RULE_JOINT_DISALLOWED_MODIFIERS: {
        "names": ("PR_CALL", "VIA", "SS", "SE", "SS_EXT", "OPT", "ALIM", "CS",
                  "CTV", "EV", "IND", "OPTM", "WV", "SYNCTIME", "ORNT_BASE",
                  "SEARCH", "GUN", "NOM"),
        "heads": ("VIA", "SS", "SE", "SS_EXT", "OPT", "ALIM", "CS", "CTV",
                  "EV", "IND", "OPTM", "WV", "SYNCTIME", "ORNT_BASE", "SEARCH",
                  "GUN", "NOM"),
        "aliases": (),
    },
    RULE_SEARCH_MODIFIER: {"constraints": {"axis": ("X", "Y", "Z"),
                                           "offsets": 3}},
    RULE_GUN_MODIFIER: {"constraints": {"states": ("ON", "OFF", "COFF"),
                                        "contactor_states": ("OPEN", "CLOSE", "*")}},
    RULE_ADVANCED_OPTION_FORMS: {"constraints": {"forms": ()}},
    RULE_KNOWN_SUFFIX: {"constraints": {"suffixes": ()}},
    RULE_NOM_MODIFIER: {"constraints": {}},
    RULE_EPC_REFERENCE: {"constraints": {}},
    RULE_ACC_PARAMETER: {"constraints": {"minimum": 0, "maximum": BYTE_LIMIT}},
    RULE_CT_INTEGER: {"constraints": {"minimum": 0, "maximum": SHORT_LIMIT}},
    RULE_RAMPTO_PARAMETER: {"constraints": {"minimum": 0, "maximum": SHORT_LIMIT}},
    RULE_TIMED_ACTION: {"constraints": {}},
    RULE_TIMED_OUTPUT_CONFLICT: {"constraints": {}},
    RULE_OUTPUT_COUNT: {"constraints": {"maximum": OUTPUT_COUNT_LIMIT}},
    RULE_LS_SCHEDULE_PARAMETER: {"constraints": {}},
}

# ---------------------------------------------------------------- 复刻旁注
#: 规则表取不到时回落这件事本身要写在明面上。
NOTE_RULE_FALLBACK = ("复刻仓里没有 resources/asbn/asbn-rules.json，规则表用常量池"
                      "里的字面量补了一份回落；取到就走原文那份。")

#: 这份字节码的怪处（见模块文档串）。
NOTE_COMPARE_TAIL = ("原文 78 处 COMPARE_OP 之后没有条件跳跃，复刻按「比较守住后面"
                     "几句」的意图写，效果等价待设备确认。")

#: 分发顺序的出处。
NOTE_DISPATCH_ORDER = "motion_modifiers 的分发顺序照字节码里 LOAD_CONST 的先后搬。"

# ---------------------------------------------------------------- 话术
# motion_word_value
MSG_WORD_VALUE_16BIT = "该运动参数按16位保存或添加标志，编码结果与实际效果需确认。"
# motion_optimization_time
MSG_OPTM_EFFECT = "OPTM 的优化效果仍需设备确认。"
# motion_circular_load
MSG_CIRCULAR_ENTRY = "该负载参数的此运动类型入口尚未确认。"
MSG_CIRCULAR_BRACKETS = "负载参数的方括号中只接受单个整数，且需要闭合。"
MSG_CIRCULAR_EFFECT = "该运动负载参数的实际取值与运动效果仍需设备确认。"
# motion_synchronization_time
MSG_SYNCTIME_PARENS = "SYNCTIME 需要圆括号参数。"
MSG_SYNCTIME_GI = "SYNCTIME 第一项需要 GI 引用。"
MSG_SYNCTIME_LBRACKET = "SYNCTIME 的 GI 编号缺少左方括号 [。"
MSG_SYNCTIME_RBRACKET = "SYNCTIME 的 GI 编号缺少右方括号 ] 或有多余内容。"
MSG_SYNCTIME_COMMA = "SYNCTIME 的 GI 引用后缺少逗号 ,。"
MSG_SYNCTIME_RPAREN = "SYNCTIME 末尾缺少右圆括号 )。"
MSG_SYNCTIME_ENCODING = "SYNCTIME 的有符号16位编码和实际同步效果仍需设备确认。"
# motion_wave_parameter
MSG_WV_OPENING = "WV 需要左方括号或占位开头。"
MSG_WV_R_LBRACKET = "WV 的 R 参数缺少左方括号 [。"
MSG_WV_R_RBRACKET = "WV 的 R 参数缺少右方括号 ] 或有多余内容。"
MSG_WV_RBRACKET = "WV 参数缺少右方括号 ] 或有多余内容。"
MSG_WV_ENCODING = "WV 的16位编码与寄存器实际取值仍需设备确认。"
# motion_orientation_modifier
MSG_ORNT_ENTRY = "ORNT_BASE 的此运动类型入口尚未确认。"
MSG_ORNT_LBRACKET = "ORNT_BASE 参数缺少左方括号 [。"
MSG_ORNT_NUMBER_BOUNDARY = "ORNT_BASE 编号的原文token边界尚未覆盖。"
MSG_ORNT_NUMBER_TYPE = "ORNT_BASE 编号类型的零消息码和实际编码仍需确认。"
MSG_ORNT_NUMBER_OVERFLOW = "ORNT_BASE 编号的源整数溢出尚未覆盖。"
MSG_ORNT_NUMBER_WRAP = "ORNT_BASE 编号达到256后会编码为0，实际含义仍需设备确认。"
MSG_ORNT_COMMA = "ORNT_BASE 编号后缺少逗号 ,。"
MSG_ORNT_SLOT_BOUNDARY = "ORNT_BASE 方向槽的原文token边界尚未覆盖。"
MSG_ORNT_DIRECTION = "ORNT_BASE 的此方向未匹配X/Y/Z，会编码为0，设备含义仍需确认。"
MSG_ORNT_RBRACKET = "ORNT_BASE 参数缺少右方括号 ] 或有多余内容。"
MSG_ORNT_CONFIRM = "ORNT_BASE 的类型选择、零编码和设备执行效果仍需确认。"
# motion_search_modifier
MSG_SEARCH_LBRACKET = "运动 SEARCH 缺少左方括号 [。"
MSG_SEARCH_AXIS = "运动 SEARCH 此处需要 X、Y、Z 或占位。"
MSG_SEARCH_RBRACKET = "运动 SEARCH 缺少右方括号 ]。"
MSG_SEARCH_COMMA = "SEARCH 的三个浮点值及末项整数之间需要逗号。"
MSG_SEARCH_RPAREN = "SEARCH 参数缺少右圆括号 )。"
MSG_SEARCH_EFFECT = "运动 SEARCH 的轴向、偏移值和末项非零标志的设备效果仍需确认。"
# motion_gun_modifier
MSG_GUN_STATE = "运动 GUN 状态需要 ON、OFF 或 COFF。"
MSG_GUN_EXTRA_RPAREN = "GUN 状态附加值缺少右圆括号 )。"
MSG_GUN_FORM = "运动 GUN 状态形式取决于设备配置；附加值还可能被喷涂预处理结果替换。"
MSG_GUN_NEEDED = "运动 GUN 此处需要等号状态或 CONTACTOR。"
MSG_GUN_CONTACTOR_LBRACKET = "GUN CONTACTOR 缺少左方括号 [。"
MSG_GUN_E_EQUALS = "E 后缺少等号 =。"
MSG_GUN_E_COMMA = "E 设备编号后缺少逗号 ,。"
MSG_GUN_CONTACTOR_STATE = "CONTACTOR 状态需要 OPEN、CLOSE 或 *。"
MSG_GUN_CONTACTOR_SECOND = "CONTACTOR 第二状态需要 OPEN、CLOSE 或 *。"
MSG_GUN_CONTACTOR_COMMA = "CONTACTOR 的此括号形式需要逗号及第二状态。"
MSG_GUN_CONTACTOR_RBRACKET = "GUN CONTACTOR 缺少右方括号 ] 或有多余参数。"
MSG_GUN_CONTACTOR_CONFIRM = "GUN CONTACTOR 的设备编号上限、单或双状态形式仍需设备配置确认。"
# motion_opt_parameters
MSG_OPT_FIELDS = "OPT 缺少完整字段或结束右括号。"
MSG_OPT_FIELD_BOUNDARY = "OPT字段的原文token边界仍需确认。"
MSG_OPT_LETTERS = "OPT括号内需要 S、A、C 或 P 字段。"
MSG_OPT_SLOT = "OPT此槽的原文token边界或结束行为仍需确认。"
MSG_OPT_LOW16 = "OPT字段仅保存低16位，大数的编码结果仍需确认。"
MSG_OPT_CONFIRM = "OPT字段覆盖、非整数token编码及实际优化效果仍需设备确认。"
# motion_acceleration_limit
MSG_ALIM_ENTRY = "ALIM的此运动类型入口尚未确认。"
MSG_ALIM_LPAREN = "ALIM缺少左圆括号 (。"
MSG_ALIM_R_LBRACKET = "ALIM的R来源缺少左方括号 [。"
MSG_ALIM_R_AGAIN = "ALIM再次R来源缺少左方括号 [。"
MSG_ALIM_R_TOKEN = "ALIM再次R分支此处还需要一个R token。"
MSG_ALIM_R_RBRACKET = "ALIM的R来源缺少右方括号 ] 或有多余内容。"
MSG_ALIM_LOW8 = "ALIM附加整数只保存低8位，编码后的数值可能改变。"
MSG_ALIM_RPAREN = "ALIM缺少右圆括号 ) 或有多余内容。"
MSG_ALIM_CONFIRM = "ALIM的编号编码与实际加速度限制仍需设备确认。"
# motion_corner_speed
MSG_CS_ENTRY = "CS的此运动类型入口尚未确认。"
MSG_CS_CNT_COMBO = "CS与CNT寄存器组合读取保留的编译上下文，仍需确认。"
MSG_CS_TERMINATION = "CS需要CD终止方式或直接CNT100。"
MSG_CS_EFFECT = "CS的设备执行效果仍需确认。"
# motion_corner_velocity
MSG_CTV_FLOAT = "CTV的浮点载荷及设备转换仍需确认。"
MSG_CTV_LEXICAL = "CTV源数值的词法及转换仍需确认。"
MSG_CTV_VALUE = "CTV需要直接整数、小数或直接R引用。"
MSG_CTV_CONFIRM = "CTV的数值转换和实际运动效果仍需设备确认。"
# motion_ev_parameter
MSG_EV_DOT = "IND后缺少 .EV。"
MSG_EV_NAME = "IND.后需要EV。"
MSG_EV_LOW2 = "EV只写两字节数值，大数的编码结果可能改变。"
MSG_EV_PERCENT = "EV直接整数后缺少百分号 %。"
MSG_EV_CONFIRM = "EV的数值编码与设备含义仍需确认。"
# motion_program_scalar
MSG_PSCALAR_RPAREN = "此处的括号只读取一个常量，末尾需要右括号 )。"
# motion_program_call
MSG_PRCALL_TARGET = "运动 PR_CALL 需要程序名或 SR[...] 目标。"
MSG_PRCALL_SR_ONLY = "运动 PR_CALL 的引用目标只支持 SR[...]。"
MSG_PRCALL_CONFIRM = "运动 PR_CALL 的程序目标、选项和运行结果仍需设备确认。"
MSG_PRCALL_NO_ARGS = "运动 PR_CALL 的 SR/占位程序目标后不进入括号参数分支。"
MSG_PRCALL_J986 = "此运动 PR_CALL 参数需要 J986 选项。"
MSG_PRCALL_QUOTE = "PR_CALL 参数名称需要成对双引号，名称内不接受逗号、分号或重复引号。"
MSG_PRCALL_EQUALS = "PR_CALL 双引号参数名称后需要等号 =。"
MSG_PRCALL_DYNAMIC = "运动 PR_CALL 参数的动态词法来源尚未恢复。"
MSG_PRCALL_REJECT = "此运动 PR_CALL 入口不接受该参数类型或裸运算符。"
MSG_PRCALL_COUNT = "运动 PR_CALL 参数分隔计数超过 30，按一字节计数检查。"
# motion_via_modifier
MSG_VIA_ENTRY = "VIA 的此运动入口尚未确认。"
MSG_VIA_SCRA = "VIA 需要 SCRA 选项，实际设备配置仍需确认。"
MSG_VIA_FIRST = "VIA 括号首项需要 CNT、FINE 或 DEFAULT。"
MSG_VIA_ORDER_PREFIX = "VIA 此项按顺序需要 "
MSG_VIA_ORDER_SUFFIX = "，不能跳过前项。"
MSG_VIA_NAME_PREFIX = "VIA 的 "
MSG_VIA_EQUALS_SUFFIX = " 后缺少等号 =。"
MSG_VIA_Z = "VIA 的 Z 需要单个常量、括号常量或 R/AR 引用。"
MSG_VIA_RPAREN = "VIA 参数结束处需要右括号 )，最多按顺序读取四项。"
# motion_ss_extended
MSG_SSEXT_CONFIRM = "SS_EXT 的可用性、设备数量和首项编号上限仍需配置确认。"
MSG_SSEXT_LBRACKET = "SS_EXT 后需要左方括号 [。"
MSG_SSEXT_FIELDS = "SS_EXT 缺少字段标签和值。"
MSG_SSEXT_LABEL = "SS_EXT 标签的源编码及单token边界尚未恢复。"
MSG_SSEXT_EQUALS = "SS_EXT 每个单token标签后需要等号 =。"
MSG_SSEXT_FIRST = "SS_EXT 首项占位的实际编号仍需设备确认。"
MSG_SSEXT_LOW16 = "SS_EXT 首项只保存低16位，大数的实际编号可能改变。"
MSG_SSEXT_TRAILER = "SS_EXT 需要三项标签和值，使用逗号分隔并以 ] 结束。"
# motion_modifiers
MSG_MOD_J_PREFIX = "J 运动不接受 "
MSG_MOD_OPTION_SUFFIX = " 选项。"
MSG_MOD_PRCALL_OUTPUT = "运动 PR_CALL 与直接输出不能混用。"
MSG_MOD_DUPLICATE = "该运动参数重复或与前面的同组参数冲突。"
MSG_MOD_SS_GROUP = "SS、SE、SS_EXT 共用运动参数组，实际设备支持仍需配置确认。"
MSG_MOD_NOM_DUPLICATE = "NOM 运动选项不能重复。"
MSG_MOD_NOM_CONFIRM = "NOM 会触发专用程序行转换，设备配置和转换结果仍需确认。"
MSG_MOD_EPC_CONFIRM = "EPC 的设备支持与运动组配置仍需确认。"
MSG_MOD_ADVANCED_DUPLICATE = "该高级运动选项重复或与前面的同组选项冲突。"
MSG_MOD_ADVANCED_CONFIRM = "该高级运动选项的适用形式与效果仍需设备配置确认。"
MSG_MOD_OUTPUT_PRCALL = "运动直接输出与 PR_CALL 或定时/定距动作不能混用。"
MSG_MOD_OUTPUT_TIMED = "定时/定距动作与运动中的直接输出不能混用。"
MSG_MOD_OUTPUT_LIMIT = "运动中的直接输出超过已确认的 10 项最大上限。"
MSG_MOD_OUTPUT_CONFIG = "运动直接输出的数量上限还受设备配置限制。"
MSG_MOD_TIMED_DUPLICATE = "定时/定距动作不能重复，也不能与直接输出混用。"
MSG_MOD_TAIL = "运动选项后有多余数值、状态或符号。"
MSG_MOD_OPTION_DUPLICATE = "该运动选项重复或与前面的选项冲突。"
MSG_MOD_ACC_CONFIRM = "ACC 寄存器的实际运行值仍需设备确认。"
MSG_MOD_CT_CONFIRM = "CT 大数的双字节编码结果仍需官方确认。"
MSG_MOD_RAMPTO_CONFIRM = "RAMPTO 寄存器的运行值和设备支持仍需确认。"
MSG_MOD_RAMPTO_NEEDS = "RAMPTO 需要括号数值或 R[...]。"
MSG_MOD_RAMPTO_FORM = "RAMPTO 的占位或数值形式仍需确认。"
MSG_MOD_RAMPTO_SINGLE = "RAMPTO 括号中需要单个数值，不接受负号或运算式。"
MSG_MOD_RAMPTO_CLOSE = "RAMPTO 括号中只接受单个数值，且必须闭合。"
# motion_timed
MSG_TIMED_R_ONLY = "定时参数只接受单层 R 间接引用。"
MSG_TIMED_REGISTER = "定时/定距寄存器参数的运行值仍需设备确认。"
MSG_TIMED_FLOAT = "该浮点参数的转换溢出仍需官方确认。"
MSG_TIMED_FORMAT = "该定时/定距参数的数值格式仍需确认。"
MSG_TIMED_NONNEGATIVE = "定时/定距参数需要非负数值或 R 引用。"
MSG_TIMED_INT = "该参数的整数转换或乘法溢出行为仍需官方确认。"
MSG_TIMED_TB = "TB/BEFORE 使用 MM 取决于编译器设备上下文。"
MSG_TIMED_UNIT_PREFIX = "该定时/定距选项需要 "
MSG_TIMED_UNIT_SUFFIX = " 单位。"
MSG_TIMED_RANGE = "该定时/定距常量超过该分支允许的范围。"
MSG_TIMED_PLACEHOLDER = "该定时/定距动作使用占位，最终动作仍需确认。"
MSG_TIMED_COMMA = "定时/定距参数后缺少逗号和执行动作。"
MSG_TIMED_SPS = "该定时动作需要 P-SPS 形式。"
MSG_TIMED_DOTLOGIC = "点逻辑动作会生成子程序，其打开结果和完整连接仍需确认。"
MSG_TIMED_ACTION = "该定时/定距动作只接受已确认的输出、CALL 或点逻辑分支。"

#: 模块里所有话术（自检拿它和原文常量池对）。顺序与上面写的一致。
MESSAGES = (
    MSG_WORD_VALUE_16BIT, MSG_OPTM_EFFECT,
    MSG_CIRCULAR_ENTRY, MSG_CIRCULAR_BRACKETS, MSG_CIRCULAR_EFFECT,
    MSG_SYNCTIME_PARENS, MSG_SYNCTIME_GI, MSG_SYNCTIME_LBRACKET,
    MSG_SYNCTIME_RBRACKET, MSG_SYNCTIME_COMMA, MSG_SYNCTIME_RPAREN,
    MSG_SYNCTIME_ENCODING,
    MSG_WV_OPENING, MSG_WV_R_LBRACKET, MSG_WV_R_RBRACKET, MSG_WV_RBRACKET,
    MSG_WV_ENCODING,
    MSG_ORNT_ENTRY, MSG_ORNT_LBRACKET, MSG_ORNT_NUMBER_BOUNDARY,
    MSG_ORNT_NUMBER_TYPE, MSG_ORNT_NUMBER_OVERFLOW, MSG_ORNT_NUMBER_WRAP,
    MSG_ORNT_COMMA, MSG_ORNT_SLOT_BOUNDARY, MSG_ORNT_DIRECTION,
    MSG_ORNT_RBRACKET, MSG_ORNT_CONFIRM,
    MSG_SEARCH_LBRACKET, MSG_SEARCH_AXIS, MSG_SEARCH_RBRACKET,
    MSG_SEARCH_COMMA, MSG_SEARCH_RPAREN, MSG_SEARCH_EFFECT,
    MSG_GUN_STATE, MSG_GUN_EXTRA_RPAREN, MSG_GUN_FORM, MSG_GUN_NEEDED,
    MSG_GUN_CONTACTOR_LBRACKET, MSG_GUN_E_EQUALS, MSG_GUN_E_COMMA,
    MSG_GUN_CONTACTOR_STATE, MSG_GUN_CONTACTOR_SECOND,
    MSG_GUN_CONTACTOR_COMMA, MSG_GUN_CONTACTOR_RBRACKET,
    MSG_GUN_CONTACTOR_CONFIRM,
    MSG_OPT_FIELDS, MSG_OPT_FIELD_BOUNDARY, MSG_OPT_LETTERS, MSG_OPT_SLOT,
    MSG_OPT_LOW16, MSG_OPT_CONFIRM,
    MSG_ALIM_ENTRY, MSG_ALIM_LPAREN, MSG_ALIM_R_LBRACKET, MSG_ALIM_R_AGAIN,
    MSG_ALIM_R_TOKEN, MSG_ALIM_R_RBRACKET, MSG_ALIM_LOW8, MSG_ALIM_RPAREN,
    MSG_ALIM_CONFIRM,
    MSG_CS_ENTRY, MSG_CS_CNT_COMBO, MSG_CS_TERMINATION, MSG_CS_EFFECT,
    MSG_CTV_FLOAT, MSG_CTV_LEXICAL, MSG_CTV_VALUE, MSG_CTV_CONFIRM,
    MSG_EV_DOT, MSG_EV_NAME, MSG_EV_LOW2, MSG_EV_PERCENT, MSG_EV_CONFIRM,
    MSG_PSCALAR_RPAREN,
    MSG_PRCALL_TARGET, MSG_PRCALL_SR_ONLY, MSG_PRCALL_CONFIRM,
    MSG_PRCALL_NO_ARGS, MSG_PRCALL_J986, MSG_PRCALL_QUOTE,
    MSG_PRCALL_EQUALS, MSG_PRCALL_DYNAMIC, MSG_PRCALL_REJECT,
    MSG_PRCALL_COUNT,
    MSG_VIA_ENTRY, MSG_VIA_SCRA, MSG_VIA_FIRST, MSG_VIA_ORDER_PREFIX,
    MSG_VIA_ORDER_SUFFIX, MSG_VIA_NAME_PREFIX, MSG_VIA_EQUALS_SUFFIX,
    MSG_VIA_Z, MSG_VIA_RPAREN,
    MSG_SSEXT_CONFIRM, MSG_SSEXT_LBRACKET, MSG_SSEXT_FIELDS, MSG_SSEXT_LABEL,
    MSG_SSEXT_EQUALS, MSG_SSEXT_FIRST, MSG_SSEXT_LOW16, MSG_SSEXT_TRAILER,
    MSG_MOD_J_PREFIX, MSG_MOD_OPTION_SUFFIX, MSG_MOD_PRCALL_OUTPUT,
    MSG_MOD_DUPLICATE, MSG_MOD_SS_GROUP, MSG_MOD_NOM_DUPLICATE,
    MSG_MOD_NOM_CONFIRM, MSG_MOD_EPC_CONFIRM, MSG_MOD_ADVANCED_DUPLICATE,
    MSG_MOD_ADVANCED_CONFIRM, MSG_MOD_OUTPUT_PRCALL, MSG_MOD_OUTPUT_TIMED,
    MSG_MOD_OUTPUT_LIMIT, MSG_MOD_OUTPUT_CONFIG, MSG_MOD_TIMED_DUPLICATE,
    MSG_MOD_TAIL, MSG_MOD_OPTION_DUPLICATE, MSG_MOD_ACC_CONFIRM,
    MSG_MOD_CT_CONFIRM, MSG_MOD_RAMPTO_CONFIRM, MSG_MOD_RAMPTO_NEEDS,
    MSG_MOD_RAMPTO_FORM, MSG_MOD_RAMPTO_SINGLE, MSG_MOD_RAMPTO_CLOSE,
    MSG_TIMED_R_ONLY, MSG_TIMED_REGISTER, MSG_TIMED_FLOAT, MSG_TIMED_FORMAT,
    MSG_TIMED_NONNEGATIVE, MSG_TIMED_INT, MSG_TIMED_TB,
    MSG_TIMED_UNIT_PREFIX, MSG_TIMED_UNIT_SUFFIX, MSG_TIMED_RANGE,
    MSG_TIMED_PLACEHOLDER, MSG_TIMED_COMMA, MSG_TIMED_SPS, MSG_TIMED_DOTLOGIC,
    MSG_TIMED_ACTION,
)

#: 五个只在原文用来取字段、没单独成函数的规则键（补齐 38 个）。
RULE_PSPD_PARAMETER = "motion.pspd_parameter"
RULE_CLOK_PARAMETER = "motion.clok_parameter"
RULE_DPM_PARAMETER = "motion.dpm_parameter"
RULE_OFFSET_REFERENCE = "motion.offset_reference"
RULE_COORD_REFERENCE = "motion.coord_reference"

# ---------------------------------------------------------------- 小工具
def _word(token):
    """token 的「词」（大写形式由调用方自己转）。"""
    return getattr(token, "word", "") or ""


def _text(token):
    """token 的原文。"""
    return getattr(token, "text", "") or ""


def _kind(token):
    """token 的词法种类。"""
    return getattr(token, "kind", "") or ""


def _unverified(token):
    """这个数是不是「类型还没认出来」。"""
    test = getattr(token, "number_type_unknown", None)
    if callable(test):
        return bool(test())
    return _kind(token) == "unverified_number"


def _upper(token):
    """token 的原文转大写（原文到处这么比）。"""
    return (_word(token) or _text(token)).upper()


def _report(parser, token, rule, message, level="error"):
    """记一条面板条目（原文 ``report(level, message, rule, token)``）。"""
    parser.report(level, message, rule, token)
    return None


def _warn(parser, token, rule, message):
    """一条 warning 级面板条目。"""
    parser.report("warning", message, rule, token)
    return None


def _unknown(parser, message, token=None):
    """原文 ``unknown(...)``：只记旁注，不进面板。"""
    parser.unknown(message, token)
    return None


def _emit(parser, level, message, rule, token, confidence=None):
    """原文 ``emit(level, message, rule, token, confidence)``。"""
    emit = getattr(parser, "emit", None)
    if not callable(emit):
        parser.report(level, message, rule, token)
        return None
    if confidence is None:
        emit(level, message, rule, token)
    else:
        try:
            emit(level, message, rule, token, confidence)
        except TypeError:
            emit(level, message, rule, token)
    return None


def _expect(parser, text, rule, message):
    """要求下一个 token 就是 ``text``。"""
    return parser.expect(text, message, rule)


def _at(parser, text):
    """下一个 token 的原文是不是 ``text``。"""
    test = getattr(parser, "at", None)
    if callable(test):
        return bool(test(text))
    return _text(parser.peek()) == text


def _finish(parser):
    """本条语句剩下的 token 全跳过。"""
    guard = 0
    while parser.more() and guard < 4096:
        parser.take()
        guard += 1
    return None


def _rule_table(key):
    """``rule_data()[键]``；取不到就回落到 ``FALLBACK_RULES``。"""
    try:
        data = asbnresources.rule_data()
    except Exception:
        data = None
    if isinstance(data, dict):
        table = data.get(key)
        if isinstance(table, dict):
            return table
    return FALLBACK_RULES.get(key, {})


def _constraints(key):
    """原文那一段 ``constraints``；没有就把它上面的散字段并进来。"""
    table = _rule_table(key)
    merged = {}
    inner = table.get("constraints")
    if isinstance(inner, dict):
        merged.update(inner)
    for name, value in table.items():
        if name == "constraints":
            continue
        merged.setdefault(name, value)
    return merged


def _readers(key):
    """这条规则允许的运动头（``supported_motion_readers``）。"""
    readers = _constraints(key).get("supported_motion_readers") or ()
    return tuple(str(item).upper() for item in readers)


def _number(parser, rule, minimum=0, maximum=SHORT_LIMIT, signed=False):
    """``application_integer`` 的薄包：没 token 时不抛。"""
    try:
        return application_integer(parser, rule, minimum, maximum, signed)
    except _Stop:
        return None


def _integer_value(token):
    """token 的整数值；认不出就 None。"""
    convert = getattr(asbnmodels, "_integer", None)
    if callable(convert):
        try:
            value = convert(token)
        except Exception:
            return None
        if isinstance(value, tuple):
            return value[0] if value else None
        return value
    try:
        return int(_text(token))
    except (TypeError, ValueError):
        return None


def _skip_group(parser, opening, closing):
    """跳过一对括号（含里层）。"""
    depth = 0
    guard = 0
    while parser.more() and guard < 256:
        guard += 1
        text = _text(parser.take())
        if text == opening:
            depth += 1
        elif text == closing:
            depth -= 1
            if depth <= 0:
                return True
    return False


# ---------------------------------------------------------------- 方法
def motion_modifier_heads(parser, motion):
    """原文第 26 行：这个运动接受哪些附加选项头。"""
    heads = set()
    for key in (RULE_JOINT_DISALLOWED_MODIFIERS, RULE_ADVANCED_MODIFIER_GROUPS,
                RULE_CIRCULAR_LOAD_PARAMETERS):
        for name in _rule_table(key).get("heads", ()):
            heads.add(str(name).upper())
    if str(motion or "").upper() in ("A", "S"):
        for name in _rule_table(RULE_JOINT_DISALLOWED_MODIFIERS).get("names", ()):
            heads.add(str(name).upper())
    return tuple(sorted(heads))


def _mark(parser):
    """解析器走到第几个 token（用来确认这一步有没有前进）。"""
    for name in ("index", "position", "pos", "cursor"):
        value = getattr(parser, name, None)
        if isinstance(value, int):
            return value
    count = getattr(parser, "taken", None)
    if isinstance(count, int):
        return count
    return None


def _ensure_progress(parser, before):
    """上面那条路一个 token 都没吃，就自己吃一个，免得原地打转。"""
    after = _mark(parser)
    if before is not None and after is not None:
        if after > before:
            return None
    if parser.more():
        parser.take()
    return None


def motion_word_value(parser, rule, warning_threshold=BYTE_LIMIT):
    """原文第 38 行：一个「词 + 16 位整数」的附加参数。"""
    if _text(parser.peek()) == PLACEHOLDER:
        parser.take()
    if _at(parser, "["):
        _skip_group(parser, "[", "]")
        return parser.peek()
    token = parser.peek()
    before = _mark(parser)
    value = _number(parser, rule, 0, SHORT_LIMIT)
    _ensure_progress(parser, before)
    if value is not None and warning_threshold is not None:
        if value >= warning_threshold:
            _emit(parser, "warning", MSG_WORD_VALUE_16BIT, rule, token, "static")
    return token



def motion_optimization_time(parser):
    """原文第 46 行：``OPTM`` 后面那一串。"""
    rule = RULE_OPTIMIZATION_TIME
    minimum = _constraints(rule).get("minimum", 0)
    guard = 0
    while parser.more() and guard < 8:
        guard += 1
        if _text(parser.peek()) == PLACEHOLDER:
            parser.take()
        value = _number(parser, rule, minimum, SHORT_LIMIT)
        if not _at(parser, ","):
            _unknown(parser, MSG_OPTM_EFFECT, parser.peek())
            break
        parser.take()
        _unknown(parser, MSG_OPTM_EFFECT, parser.peek())
        if value is None:
            break
    return None


def motion_circular_load(parser, motion=None):
    """原文第 54 行：圆周运动里的负载参数。"""
    rule = RULE_CIRCULAR_LOAD_PARAMETERS
    constraints = _constraints(rule)
    readers = _readers(rule)
    if readers and str(motion or "").upper() not in readers:
        _unknown(parser, MSG_CIRCULAR_ENTRY, parser.peek())
    if _at(parser, "["):
        parser.take()
        _number(parser, rule, constraints.get("bracket_minimum", 0), UNSIGNED_LIMIT)
        _expect(parser, "]", rule, MSG_CIRCULAR_BRACKETS)
        if _at(parser, "]"):
            parser.take()
    elif _text(parser.peek()) == PLACEHOLDER:
        parser.take()
    else:
        _number(parser, rule, constraints.get("literal_minimum", 1), UNSIGNED_LIMIT)
    _unknown(parser, MSG_CIRCULAR_EFFECT, parser.peek())
    return None


def motion_synchronization_time(parser):
    """原文第 70 行：``SYNCTIME(GI[…], …)``。"""
    rule = RULE_SYNCHRONIZATION_TIME
    if not _at(parser, "("):
        _report(parser, parser.peek(), rule, MSG_SYNCTIME_PARENS)
        _finish(parser)
        return None
    parser.take()
    if _upper(parser.peek()) != "GI":
        _report(parser, parser.peek(), rule, MSG_SYNCTIME_GI)
        _finish(parser)
        return None
    parser.take()
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_SYNCTIME_LBRACKET)
        _finish(parser)
        return None
    parser.take()
    _number(parser, rule, 0, SHORT_LIMIT, True)
    _expect(parser, "]", rule, MSG_SYNCTIME_RBRACKET)
    if _at(parser, "]"):
        parser.take()
    if not _at(parser, ","):
        _report(parser, parser.peek(), rule, MSG_SYNCTIME_COMMA)
        _finish(parser)
        return None
    parser.take()
    _number(parser, rule, 0, SHORT_LIMIT, True)
    _expect(parser, ")", rule, MSG_SYNCTIME_RPAREN)
    if _at(parser, ")"):
        parser.take()
    _unknown(parser, MSG_SYNCTIME_ENCODING, parser.peek())
    return None


def motion_wave_parameter(parser):
    """原文第 83 行：``WV[…]``。"""
    rule = RULE_WAVE_PARAMETER
    opening = parser.peek()
    if _text(opening) != "[" and _text(opening) != PLACEHOLDER:
        _report(parser, opening, rule, MSG_WV_OPENING)
        _finish(parser)
        return None
    if _upper(opening) == "R":
        parser.take()
        if not _at(parser, "["):
            _report(parser, parser.peek(), rule, MSG_WV_R_LBRACKET)
            _finish(parser)
            return None
        parser.take()
        _number(parser, rule, 0, UNSIGNED_LIMIT, True)
        _expect(parser, "]", rule, MSG_WV_R_RBRACKET)
        if _at(parser, "]"):
            parser.take()
    else:
        parser.take()
        _number(parser, rule, 0, UNSIGNED_LIMIT)
        _expect(parser, "]", rule, MSG_WV_RBRACKET)
        if _at(parser, "]"):
            parser.take()
    _unknown(parser, MSG_WV_ENCODING, parser.peek())
    return None


def motion_orientation_modifier(parser, motion=None):
    """原文第 99 行：``ORNT_BASE[编号, 方向]``。"""
    rule = RULE_ORIENTATION_BASE
    directions = tuple(str(item).upper()
                       for item in _rule_table(rule).get("directions", ()))
    readers = _readers(rule)
    if readers and str(motion or "").upper() not in readers:
        _unknown(parser, MSG_ORNT_ENTRY, parser.peek())
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_ORNT_LBRACKET)
        _finish(parser)
        return None
    parser.take()
    number = parser.peek()
    if _unverified(number) or _kind(number) in NUMBER_BOUNDARIES:
        _unknown(parser, MSG_ORNT_NUMBER_BOUNDARY, number)
        _finish(parser)
        return None
    value = _integer_value(number)
    parser.take()
    if value is None:
        _unknown(parser, MSG_ORNT_NUMBER_TYPE, number)
    elif value > NUMBER_VALUE_LIMIT:
        _unknown(parser, MSG_ORNT_NUMBER_OVERFLOW, number)
    elif value >= BYTE_LIMIT:
        _warn(parser, number, rule, MSG_ORNT_NUMBER_WRAP)
    if not _at(parser, ","):
        _report(parser, parser.peek(), rule, MSG_ORNT_COMMA)
        _finish(parser)
        return None
    parser.take()
    slot = parser.peek()
    if _unverified(slot) or _kind(slot) in NUMBER_BOUNDARIES:
        _unknown(parser, MSG_ORNT_SLOT_BOUNDARY, slot)
        _finish(parser)
        return None
    if _upper(slot) not in directions and _text(slot) != PLACEHOLDER:
        _unknown(parser, MSG_ORNT_DIRECTION, slot)
    parser.take()
    if not _at(parser, "]"):
        _report(parser, parser.peek(), rule, MSG_ORNT_RBRACKET)
        _finish(parser)
        return None
    parser.take()
    _unknown(parser, MSG_ORNT_CONFIRM, parser.peek())
    return None


def motion_search_modifier(parser):
    """原文第 126 行：``SEARCH`` 的轴向与偏移。"""
    rule = RULE_SEARCH_MODIFIER
    constraints = _constraints(rule)
    axes = tuple(str(item).upper() for item in constraints.get("axis", ()))
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_SEARCH_LBRACKET)
        _finish(parser)
        return None
    parser.take()
    if _text(parser.peek()) in ("+", "-"):
        parser.take()
    axis = parser.peek()
    if _upper(axis) not in axes and _text(axis) != PLACEHOLDER:
        _report(parser, axis, rule, MSG_SEARCH_AXIS)
    parser.take()
    if not _at(parser, "]"):
        _report(parser, parser.peek(), rule, MSG_SEARCH_RBRACKET)
        _finish(parser)
        return None
    parser.take()
    if _at(parser, "("):
        parser.take()
        for index in range(int(constraints.get("offsets", 3))):
            _number(parser, rule, -NUMBER_VALUE_LIMIT, NUMBER_VALUE_LIMIT, True)
            if _at(parser, ","):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_SEARCH_COMMA)
                _finish(parser)
                return None
        _number(parser, rule, 0, BYTE_LIMIT)
        _expect(parser, ")", rule, MSG_SEARCH_RPAREN)
        if _at(parser, ")"):
            parser.take()
    _unknown(parser, MSG_SEARCH_EFFECT, parser.peek())
    return None


def motion_gun_modifier(parser):
    """原文第 147 行：``GUN`` 的开关与接触器。"""
    rule = RULE_GUN_MODIFIER
    constraints = _constraints(rule)
    states = tuple(str(item).upper() for item in constraints.get("states", ()))
    contactor = tuple(str(item).upper()
                      for item in constraints.get("contactor_states", ()))
    if _at(parser, "="):
        parser.take()
        state = parser.peek()
        if _upper(state) not in states:
            _report(parser, state, rule, MSG_GUN_STATE)
        else:
            parser.take()
        if _at(parser, "("):
            parser.take()
            if _at(parser, ")"):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_GUN_EXTRA_RPAREN)
                _finish(parser)
                return None
        _unknown(parser, MSG_GUN_FORM, parser.peek())
        return None
    if _upper(parser.peek()) == "CONTACTOR":
        parser.take()
        if not _at(parser, "["):
            _report(parser, parser.peek(), rule, MSG_GUN_CONTACTOR_LBRACKET)
            _finish(parser)
            return None
        parser.take()
        if _upper(parser.peek()) == "E":
            parser.take()
            if not _at(parser, "="):
                _report(parser, parser.peek(), rule, MSG_GUN_E_EQUALS)
                _finish(parser)
                return None
            parser.take()
            _number(parser, rule, 0, BYTE_LIMIT)
            if not _at(parser, ","):
                _report(parser, parser.peek(), rule, MSG_GUN_E_COMMA)
                _finish(parser)
                return None
            parser.take()
        state = parser.peek()
        if _upper(state) not in contactor:
            _report(parser, state, rule, MSG_GUN_CONTACTOR_STATE)
        else:
            parser.take()
        if _at(parser, ","):
            parser.take()
            second = parser.peek()
            if _upper(second) not in contactor:
                _report(parser, second, rule, MSG_GUN_CONTACTOR_SECOND)
            else:
                parser.take()
        elif _at(parser, "("):
            _report(parser, parser.peek(), rule, MSG_GUN_CONTACTOR_COMMA)
        if not _at(parser, "]"):
            _report(parser, parser.peek(), rule, MSG_GUN_CONTACTOR_RBRACKET)
            _finish(parser)
            return None
        parser.take()
        _unknown(parser, MSG_GUN_CONTACTOR_CONFIRM, parser.peek())
        return None
    _report(parser, parser.peek(), rule, MSG_GUN_NEEDED)
    _finish(parser)
    return None


def motion_opt_parameters(parser):
    """原文第 190 行：``OPT(S…)`` 那类字段。"""
    rule = RULE_OPT_PARAMETERS
    constraints = _constraints(rule)
    letters = tuple(str(item).upper() for item in constraints.get("fields", ()))
    slots = int(constraints.get("slots", 2))
    if not _at(parser, "("):
        _report(parser, parser.peek(), rule, MSG_OPT_FIELDS)
        _finish(parser)
        return None
    parser.take()
    guard = 0
    while parser.more() and not _at(parser, ")") and guard < 32:
        guard += 1
        letter = parser.peek()
        head_letter = _upper(letter)
        if head_letter[:1] not in letters or len(head_letter) > 2:
            _report(parser, letter, rule, MSG_OPT_LETTERS)
            _finish(parser)
            return None
        parser.take()
        if _at(parser, ","):
            parser.take()
        for _slot in range(slots):
            token = parser.peek()
            if not _text(token):
                break
            if _unverified(token):
                _unknown(parser, MSG_OPT_FIELD_BOUNDARY, token)
            value = _number(parser, rule, 0, NUMBER_VALUE_LIMIT, True)
            if value is not None and value >= UNSIGNED_LIMIT:
                _warn(parser, token, rule, MSG_OPT_LOW16)
            if value is None:
                break
            following = parser.peek(1)
            if _at(parser, ",") and following is not None:
                if _upper(following)[:1] in letters and len(_upper(following)) <= 2:
                    break
                parser.take()
                continue
            break
        if _at(parser, ","):
            parser.take()

    if not _at(parser, ")"):
        _report(parser, parser.peek(), rule, MSG_OPT_FIELDS)
        _finish(parser)
        return None
    parser.take()
    _unknown(parser, MSG_OPT_CONFIRM, parser.peek())
    return None


def motion_acceleration_limit(parser, motion=None):
    """原文第 215 行：``ALIM(…)``。"""
    rule = RULE_ACCELERATION_LIMIT
    readers = _readers(rule)
    if readers and str(motion or "").upper() not in readers:
        _unknown(parser, MSG_ALIM_ENTRY, parser.peek())
    if not _at(parser, "("):
        _report(parser, parser.peek(), rule, MSG_ALIM_LPAREN)
        _finish(parser)
        return None
    parser.take()
    guard = 0
    while parser.more() and not _at(parser, ")") and guard < 16:
        guard += 1
        if _upper(parser.peek()) == "R":
            parser.take()
            if not _at(parser, "["):
                _report(parser, parser.peek(), rule,
                        MSG_ALIM_R_LBRACKET if guard == 1 else MSG_ALIM_R_AGAIN)
                _finish(parser)
                return None
            parser.take()
            _number(parser, rule, 0, UNSIGNED_LIMIT, True)
            if _at(parser, "]"):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_ALIM_R_RBRACKET)
                _finish(parser)
                return None
        else:
            token = parser.peek()
            value = _number(parser, rule, 0, NUMBER_VALUE_LIMIT, True)
            if value is not None and value >= BYTE_LIMIT:
                _warn(parser, token, rule, MSG_ALIM_LOW8)
        if _at(parser, ","):
            parser.take()
            continue
        break
    if not _at(parser, ")"):
        _report(parser, parser.peek(), rule, MSG_ALIM_RPAREN)
        _finish(parser)
        return None
    parser.take()
    _unknown(parser, MSG_ALIM_CONFIRM, parser.peek())
    return None


def motion_corner_speed(parser, motion=None):
    """原文第 247 行：``CS`` 的转角速度。"""
    rule = RULE_CORNER_SPEED
    readers = _readers(rule)
    if readers and str(motion or "").upper() not in readers:
        _unknown(parser, MSG_CS_ENTRY, parser.peek())
    head = _upper(parser.peek())
    if head == "CD":
        parser.take()
        _number(parser, rule, 0, SHORT_LIMIT)
    elif head == "CNT":
        parser.take()
        if _upper(parser.peek()) == "R":
            _unknown(parser, MSG_CS_CNT_COMBO, parser.peek())
            motion_word_value(parser, rule, SHORT_LIMIT)
        else:
            _number(parser, rule, 0, 100)
    else:
        _report(parser, parser.peek(), rule, MSG_CS_TERMINATION)
    _unknown(parser, MSG_CS_EFFECT, parser.peek())
    return None


def motion_corner_velocity(parser):
    """原文第 262 行：``CTV`` 的转角速度值。"""
    rule = RULE_CORNER_VELOCITY
    token = parser.peek()
    if _kind(token) == "float":
        parser.take()
        _unknown(parser, MSG_CTV_FLOAT, token)
    elif _unverified(token):
        parser.take()
        _unknown(parser, MSG_CTV_LEXICAL, token)
    elif _upper(token) == "R":
        parser.take()
        if _at(parser, "["):
            parser.take()
            _number(parser, rule, 0, UNSIGNED_LIMIT, True)
            if _at(parser, "]"):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_CTV_VALUE)
                _finish(parser)
                return None
        else:
            _report(parser, parser.peek(), rule, MSG_CTV_VALUE)
            _finish(parser)
            return None
    elif _kind(token) == "integer":
        _number(parser, rule, 0, SHORT_LIMIT)
    else:
        _report(parser, token, rule, MSG_CTV_VALUE)
        _finish(parser)
        return None
    _unknown(parser, MSG_CTV_CONFIRM, parser.peek())
    return None


def motion_ev_parameter(parser):
    """原文第 287 行：``IND.EV……``。"""
    rule = RULE_EV_PARAMETER
    if not _at(parser, "."):
        _report(parser, parser.peek(), rule, MSG_EV_DOT)
        _finish(parser)
        return None
    parser.take()
    token = parser.peek()
    if not _upper(token).startswith("EV"):
        _report(parser, token, rule, MSG_EV_NAME)
        _finish(parser)
        return None
    parser.take()
    tail = _text(token)[2:]
    value = None
    if tail:
        try:
            value = int(tail)
        except ValueError:
            value = None
    else:
        value = _number(parser, rule, 0, NUMBER_VALUE_LIMIT, True)
    if value is not None and value >= UNSIGNED_LIMIT:
        _warn(parser, token, rule, MSG_EV_LOW2)
    if _at(parser, "%"):
        parser.take()
    elif value is not None and not tail and not _at(parser, "%"):
        _report(parser, parser.peek(), rule, MSG_EV_PERCENT)
        _finish(parser)
        return None
    _unknown(parser, MSG_EV_CONFIRM, parser.peek())
    return None



def motion_program_scalar(parser):
    """原文第 299 行：括号里一个常量。"""
    if not _at(parser, "("):
        _finish(parser)
        return None
    parser.take()
    parser.take()
    if _at(parser, ")"):
        parser.take()
    else:
        _report(parser, parser.peek(), RULE_PR_CALL_MODIFIER,
                MSG_PSCALAR_RPAREN)
        _finish(parser)
    return None


def motion_program_call(parser):
    """原文第 311 行：运动里的 ``PR_CALL``。"""
    rule = RULE_PR_CALL_MODIFIER
    target = parser.peek()
    if not _text(target):
        _report(parser, target, rule, MSG_PRCALL_TARGET)
        _finish(parser)
        return None
    taken = parser.take()
    if _upper(taken) == "SR":
        if not _at(parser, "["):
            _report(parser, parser.peek(), rule, MSG_PRCALL_SR_ONLY)
            _finish(parser)
            return None
        parser.take()
        _number(parser, rule, 0, UNSIGNED_LIMIT)
        if _at(parser, "]"):
            parser.take()
        else:
            _report(parser, parser.peek(), rule, MSG_PRCALL_SR_ONLY)
            _finish(parser)
            return None
        _unknown(parser, MSG_PRCALL_NO_ARGS, target)
        _unknown(parser, MSG_PRCALL_CONFIRM, target)
        return None
    if _text(taken) == PLACEHOLDER:
        _unknown(parser, MSG_PRCALL_NO_ARGS, target)
        _unknown(parser, MSG_PRCALL_CONFIRM, target)
        return None
    if not _at(parser, "("):
        _unknown(parser, MSG_PRCALL_CONFIRM, target)
        skip = 0
        while parser.more() and skip < 64 and not _at(parser, ")"):
            skip += 1
            parser.take()
        if _at(parser, ")"):
            parser.take()
        return None
    parser.take()
    count = 0
    guard = 0
    while parser.more() and not _at(parser, ")") and guard < 128:
        guard += 1
        count += 1
        token = parser.peek()
        if count > PR_CALL_ARGUMENT_LIMIT:
            _warn(parser, token, rule, MSG_PRCALL_COUNT)
        if _text(token) == '"':
            parser.take()
            name = parser.peek()
            if not _text(name):
                _report(parser, name, rule, MSG_PRCALL_QUOTE)
                _finish(parser)
                return None
            parser.take()
            if _at(parser, '"'):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_PRCALL_QUOTE)
                _finish(parser)
                return None
            if not _at(parser, "="):
                _report(parser, parser.peek(), rule, MSG_PRCALL_EQUALS)
                _finish(parser)
                return None
            parser.take()
            _pr_call_value(parser, rule)
        elif _kind(token) in ("integer", "float", "unverified_number",
                              "identifier"):
            parser.take()
            if _at(parser, "="):
                parser.take()
                _pr_call_value(parser, rule)
            elif count == 1:
                _unknown(parser, MSG_PRCALL_J986, token)
        else:
            _report(parser, token, rule, MSG_PRCALL_REJECT)
            _finish(parser)
            return None
        if _at(parser, ","):
            parser.take()
            continue
        break
    if _at(parser, ")"):
        parser.take()
    _unknown(parser, MSG_PRCALL_CONFIRM, target)
    return None


def _pr_call_value(parser, rule):
    """``PR_CALL`` 参数等号右边的一个值。"""
    token = parser.peek()
    if not _text(token):
        return None
    if _unverified(token):
        _unknown(parser, MSG_PRCALL_DYNAMIC, token)
    parser.take()
    if _at(parser, "("):
        _skip_group(parser, "(", ")")
    return None


#: ``VIA`` 里三项的固定顺序。
VIA_ORDER = ("X", "Y", "Z")

#: 定时/定距里认得的单位词。
TIMED_UNITS = ("MM", "TB", "BEFORE", "MM/S", "S", "MS")

#: 定时/定距后面认得的执行动作。
TIMED_ACTIONS = ("DO", "GO", "AO", "RO", "CALL", "SPS", "P-SPS", "DOUT")


def motion_via_modifier(parser, motion=None):
    """原文第 373 行：``VIA … (CNT…, X=…, Y=…, Z=…)``。"""
    rule = RULE_VIA_MODIFIER
    readers = _readers(rule)
    constraints = _constraints(rule)
    terminations = tuple(str(item).upper()
                         for item in constraints.get("terminations", ()))
    if readers and str(motion or "").upper() not in readers:
        _unknown(parser, MSG_VIA_ENTRY, parser.peek())
    if _upper(parser.peek()) != "SCRA":
        _unknown(parser, MSG_VIA_SCRA, parser.peek())
    else:
        parser.take()
    if not _at(parser, "("):
        _report(parser, parser.peek(), rule, MSG_VIA_RPAREN)
        _finish(parser)
        return None
    parser.take()
    first = parser.peek()
    head_first = _upper(first)
    if head_first not in terminations and not head_first.startswith("CNT"):
        _report(parser, first, rule, MSG_VIA_FIRST)
        _finish(parser)
        return None
    parser.take()
    if head_first == "CNT":
        _number(parser, rule, 0, 100)
    elif head_first.startswith("CNT"):
        inline = _integer_value(first)
        if inline is None or inline < 0 or inline > 100:
            _report(parser, first, rule, MSG_VIA_FIRST)
    if _at(parser, ","):
        parser.take()
    for name in VIA_ORDER:
        if _upper(parser.peek()) != name:
            _report(parser, parser.peek(), rule,
                    MSG_VIA_ORDER_PREFIX + name + MSG_VIA_ORDER_SUFFIX)
            _finish(parser)
            return None
        parser.take()
        if not _at(parser, "="):
            _report(parser, parser.peek(), rule,
                    MSG_VIA_NAME_PREFIX + name + MSG_VIA_EQUALS_SUFFIX)
            _finish(parser)
            return None
        parser.take()
        if name == "Z":
            _via_value(parser, rule, True)
        else:
            _via_value(parser, rule, False)
        if _at(parser, ","):
            parser.take()
            continue
        break
    if not _at(parser, ")"):
        _report(parser, parser.peek(), rule, MSG_VIA_RPAREN)
        _finish(parser)
        return None
    parser.take()
    return None


def _via_value(parser, rule, is_z):
    """``VIA`` 某一项的值。"""
    token = parser.peek()
    if _upper(token) in ("R", "AR"):
        parser.take()
        if _at(parser, "["):
            parser.take()
            _number(parser, rule, 0, SHORT_LIMIT, True)
            if _at(parser, "]"):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_VIA_Z)
        return None
    if _at(parser, "("):
        parser.take()
        _number(parser, rule, 0, SHORT_LIMIT, True)
        if _at(parser, ")"):
            parser.take()
        return None
    if _text(token) == PLACEHOLDER:
        parser.take()
        return None
    value = _number(parser, rule, 0, NUMBER_VALUE_LIMIT, True)
    if is_z and value is None:
        _report(parser, token, rule, MSG_VIA_Z)
    return None


def motion_ss_extended(parser):
    """原文第 403 行：``SS_EXT[…]`` 三项。"""
    rule = RULE_SS_EXTENDED_PARAMETER
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_SSEXT_LBRACKET)
        _finish(parser)
        return None
    parser.take()
    for step in range(3):
        label = parser.peek()
        if not _text(label):
            _report(parser, label, rule, MSG_SSEXT_FIELDS)
            break
        parser.take()
        if _unverified(label) or _kind(label) not in ("identifier", "keyword",
                                                      "integer"):
            _unknown(parser, MSG_SSEXT_LABEL, label)
        if not _at(parser, "="):
            _report(parser, parser.peek(), rule, MSG_SSEXT_EQUALS)
            _finish(parser)
            return None
        parser.take()
        token = parser.peek()
        if _text(token) == PLACEHOLDER:
            parser.take()
            _unknown(parser, MSG_SSEXT_FIRST, token)
        else:
            value = _number(parser, rule, 0, NUMBER_VALUE_LIMIT, True)
            if value is not None and value >= SHORT_LIMIT:
                _warn(parser, token, rule, MSG_SSEXT_LOW16)
        if step < 2:
            if _at(parser, ","):
                parser.take()
                continue
            _report(parser, parser.peek(), rule, MSG_SSEXT_TRAILER)
            _finish(parser)
            return None
    if _at(parser, "]"):
        parser.take()
    else:
        _report(parser, parser.peek(), rule, MSG_SSEXT_TRAILER)
        _finish(parser)
        return None
    _unknown(parser, MSG_SSEXT_CONFIRM, parser.peek())
    return None


def motion_timed(parser, motion=None):
    """原文第 645 行：定时/定距动作。"""
    rule = RULE_TIMED_PARAMETER
    value_token = parser.peek()
    if not _text(value_token):
        _report(parser, value_token, rule, MSG_TIMED_FORMAT)
        _finish(parser)
        return None
    if _upper(value_token) == "R":
        parser.take()
        if not _at(parser, "["):
            _report(parser, parser.peek(), rule, MSG_TIMED_FORMAT)
            _finish(parser)
            return None
        parser.take()
        if _upper(parser.peek()) == "R":
            _report(parser, parser.peek(), rule, MSG_TIMED_R_ONLY)
            _finish(parser)
            return None
        _number(parser, rule, 0, UNSIGNED_LIMIT)
        if not _at(parser, "]"):
            _report(parser, parser.peek(), rule, MSG_TIMED_FORMAT)
            _finish(parser)
            return None
        parser.take()
        _unknown(parser, MSG_TIMED_REGISTER, value_token)
    elif _kind(value_token) == "float":
        parser.take()
        _unknown(parser, MSG_TIMED_FLOAT, value_token)
    elif _kind(value_token) in ("integer", "unverified_number"):
        parser.take()
        if _unverified(value_token):
            _unknown(parser, MSG_TIMED_FORMAT, value_token)
        if _text(value_token).startswith("-"):
            _report(parser, value_token, rule, MSG_TIMED_NONNEGATIVE)
        elif _integer_value(value_token) is not None:
            if _integer_value(value_token) >= NUMBER_VALUE_LIMIT:
                _warn(parser, value_token, rule, MSG_TIMED_RANGE)
        if _at(parser, "%"):
            parser.take()
        _unknown(parser, MSG_TIMED_INT, value_token)
    else:
        _report(parser, value_token, rule, MSG_TIMED_NONNEGATIVE)
        _finish(parser)
        return None
    unit = _upper(parser.peek())
    if unit in TIMED_UNITS:
        parser.take()
        if unit in ("TB", "BEFORE"):
            _unknown(parser, MSG_TIMED_TB, value_token)
            if _upper(parser.peek()) in TIMED_UNITS:
                parser.take()
            else:
                _report(parser, parser.peek(), rule,
                        MSG_TIMED_UNIT_PREFIX + "MM" + MSG_TIMED_UNIT_SUFFIX)
    if not _at(parser, ","):
        _report(parser, parser.peek(), rule, MSG_TIMED_COMMA)
        _finish(parser)
        return None
    parser.take()
    action = parser.peek()
    head = _upper(action)
    if head in TIMED_ACTIONS:
        parser.take()
        if head in ("SPS", "P-SPS"):
            _unknown(parser, MSG_TIMED_SPS, action)
        if head == "CALL":
            _unknown(parser, MSG_TIMED_DOTLOGIC, action)
    elif _text(action) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_TIMED_PLACEHOLDER, action)
    else:
        _report(parser, action, rule, MSG_TIMED_ACTION)
        _finish(parser)
        return None
    return None


def _output_clause(parser):
    """运动里的直接输出：``DO[i]=ON`` 这种。"""
    head = _upper(parser.peek())
    parser.take()
    if _at(parser, "["):
        parser.take()
        while parser.more() and not _at(parser, "]"):
            parser.take()
        if _at(parser, "]"):
            parser.take()
    if _at(parser, "="):
        parser.take()
        if parser.more():
            parser.take()
    return head


def _rampto_parameter(parser):
    """``RAMPTO`` 那一支。"""
    rule = RULE_RAMPTO_PARAMETER
    token = parser.peek()
    if _text(token) == PLACEHOLDER:
        parser.take()
        _unknown(parser, MSG_MOD_RAMPTO_FORM, token)
        return None
    if _upper(token) in ("R", "AR"):
        parser.take()
        if _at(parser, "["):
            parser.take()
            _number(parser, rule, 0, SHORT_LIMIT, True)
            if _at(parser, "]"):
                parser.take()
            else:
                _report(parser, parser.peek(), rule, MSG_MOD_RAMPTO_NEEDS)
                _finish(parser)
            _unknown(parser, MSG_MOD_RAMPTO_CONFIRM, token)
            return None
        _report(parser, parser.peek(), rule, MSG_MOD_RAMPTO_NEEDS)
        _finish(parser)
        return None
    if _at(parser, "("):
        parser.take()
        inner = parser.peek()
        if _text(inner) in ("-", "+", "="):
            _report(parser, inner, rule, MSG_MOD_RAMPTO_SINGLE)
            _finish(parser)
            return None
        _number(parser, rule, 0, SHORT_LIMIT, True)
        if _at(parser, ")"):
            parser.take()
        else:
            _report(parser, parser.peek(), rule, MSG_MOD_RAMPTO_CLOSE)
            _finish(parser)
        return None
    _report(parser, token, rule, MSG_MOD_RAMPTO_NEEDS)
    _finish(parser)
    return None


def motion_modifiers(parser, motion):
    """原文第 432 行：把一条运动语句后面的附加选项吃干净。"""
    rule = RULE_JOINT_DISALLOWED_MODIFIERS
    disallowed = set(str(name).upper()
                     for name in _rule_table(rule).get("names", ()))
    seen = set()
    groups = set()
    outputs = 0
    has_call = False
    has_timed = False
    guard = 0
    while parser.more() and guard < 512:
        guard += 1
        token = parser.peek()
        head = _upper(token)
        if not head:
            parser.take()
            continue
        if head in (";", ";"):
            break
        if head == "PR_CALL":
            has_call = True
            if outputs:
                _report(parser, token, RULE_PR_CALL_MODIFIER,
                        MSG_MOD_PRCALL_OUTPUT)
            parser.take()
            opened = _at(parser, "(")
            if opened:
                parser.take()
            before = _mark(parser)
            motion_program_call(parser)
            _ensure_progress(parser, before)
            if opened and _at(parser, ")"):
                parser.take()
            continue
        handler = MODIFIER_HEADS.get(head)
        if handler is not None:
            if str(motion or "").upper() == "J" and head in disallowed:
                _report(parser, token, rule,
                        MSG_MOD_J_PREFIX + head + MSG_MOD_OPTION_SUFFIX)
            if head in seen:
                _report(parser, token, RULE_MODIFIER_DUPLICATE_FLAGS,
                        MSG_MOD_DUPLICATE)
            seen.add(head)
            if head in ("SS", "SE", "SS_EXT"):
                if groups and "SS" in groups:
                    _report(parser, token, RULE_SS_SE_PARAMETERS,
                            MSG_MOD_SS_GROUP)
                groups.add("SS")
            if head == "NOM":
                _unknown(parser, MSG_MOD_NOM_CONFIRM, token)
            if head == "EPC":
                _unknown(parser, MSG_MOD_EPC_CONFIRM, token)
            if head == "ACC":
                _unknown(parser, MSG_MOD_ACC_CONFIRM, token)
            if head == "CT":
                _unknown(parser, MSG_MOD_CT_CONFIRM, token)
            #: 选项头在这里吃掉，下面每一支只读它自己的参数。
            parser.take()
            before = _mark(parser)
            handler(parser, motion)
            _ensure_progress(parser, before)
            continue
        if head in OUTPUT_HEADS:
            outputs += 1
            if has_call:
                _report(parser, token, RULE_OUTPUT_CLAUSE,
                        MSG_MOD_OUTPUT_PRCALL)
            if has_timed:
                _report(parser, token, RULE_OUTPUT_CLAUSE,
                        MSG_MOD_OUTPUT_TIMED)
            if outputs > OUTPUT_COUNT_LIMIT:
                _warn(parser, token, RULE_OUTPUT_COUNT, MSG_MOD_OUTPUT_LIMIT)
            _unknown(parser, MSG_MOD_OUTPUT_CONFIG, token)
            before = _mark(parser)
            _output_clause(parser)
            _ensure_progress(parser, before)
            continue
        if head in TIMED_ACTIONS or head in ("TIMER", "TIMED", "DISTANCE"):
            has_timed = True
            if outputs:
                _report(parser, token, RULE_TIMED_OUTPUT_CONFLICT,
                        MSG_MOD_OUTPUT_TIMED)
            if "TIMED" in seen:
                _report(parser, token, RULE_TIMED_ACTION,
                        MSG_MOD_TIMED_DUPLICATE)
            seen.add("TIMED")
            parser.take()
            before = _mark(parser)
            motion_timed(parser, motion)
            _ensure_progress(parser, before)
            continue
        if seen:
            _unknown(parser, MSG_MOD_TAIL, token)
        break
    return None


#: 运动里认得的直接输出头。
OUTPUT_HEADS = ("DO", "GO", "AO", "RO", "DOUT", "GOUT", "UO", "UOUT")


def _single(function):
    """把「只吃 parser」的方法包成「吃 parser + motion」。"""
    def call(parser, motion=None):
        return function(parser)
    call.__name__ = getattr(function, "__name__", "call")
    return call


def _ss_parameter(parser, motion=None):
    """``SE`` / ``SS`` 共用的一格速度倍率。"""
    return motion_word_value(parser, RULE_SS_SE_PARAMETERS, SHORT_LIMIT)


def _plain_parameter(rule):
    """规则表里只有一个整数的那些头（``NOM`` / ``EPC`` / ``ACC`` / ``CT``）。

    原文这几格跟着数值走；复刻里遇到下一个选项头或语句末尾就当作「这一格没写」，
    交给上层判重复，避免对干净程序误报。
    """
    def call(parser, motion=None):
        token = parser.peek()
        if token is None or not _text(token):
            return None
        if _upper(token) in OPTION_HEADS:
            return None
        if _kind(token) not in ("integer", "float", "unverified_number"):
            return None
        return motion_word_value(parser, rule, BYTE_LIMIT)
    return call


#: ``motion_modifiers`` 的分发顺序（照字节码里 ``LOAD_CONST`` 的先后）。
MODIFIER_HEADS = {
    "VIA": motion_via_modifier,
    "SS_EXT": _single(motion_ss_extended),
    "SE": _ss_parameter,
    "SS": _ss_parameter,
    "OPT": _single(motion_opt_parameters),
    "ALIM": motion_acceleration_limit,
    "CS": motion_corner_speed,
    "CTV": _single(motion_corner_velocity),
    "IND": _single(motion_ev_parameter),
    "OPTM": _single(motion_optimization_time),
    "SYNCTIME": _single(motion_synchronization_time),
    "WV": _single(motion_wave_parameter),
    "ORNT_BASE": motion_orientation_modifier,
    "SEARCH": _single(motion_search_modifier),
    "GUN": _single(motion_gun_modifier),
    "NOM": _plain_parameter(RULE_NOM_MODIFIER),
    "EPC": _plain_parameter(RULE_EPC_REFERENCE),
    "ACC": _plain_parameter(RULE_ACC_PARAMETER),
    "CT": _plain_parameter(RULE_CT_INTEGER),
    "RAMPTO": _single(_rampto_parameter),
}


#: 分发里那批头（给自检用）。
MODIFIER_HEADS_ORDER = tuple(MODIFIER_HEADS)

#: 圆载那几个头（原文从规则表算，见 ``motion_modifier_heads``）。
CIRCULAR_HEADS = ("CIRCLE", "CIRCULAR")


def _body_statements(content):
    """``/MN``…``/POS`` 之间的每条语句（借 ``asbncontrols`` 那份切法）。"""
    return asbncontrols.body_statements(content)


def _skip_prefix(parser):
    """跳过位置、速度和终止方式三段，停在第一个附加选项头上。

    原文的 ``motion_modifiers`` 是「调用方已经吃掉前面几段」之后才调的；
    复刻这边由语句入口统一切语句，所以这一段在这里补。
    """
    guard = 0
    while parser.more() and guard < 64:
        guard += 1
        head = _upper(parser.peek())
        if head in OPTION_HEADS:
            return head
        text = _text(parser.peek())
        if text == "[":
            _skip_group(parser, "[", "]")
            continue
        if text == "(":
            _skip_group(parser, "(", ")")
            continue
        parser.take()
    return ""


def _run(tokens):
    """一条语句 → 跳过前段 → 过一遍 ``motion_modifiers``；返回解析器。"""
    parser = _Parser(tokens)
    try:
        head = _upper(parser.peek())
        if head in MOTION_HEADS:
            parser.take()
            _skip_prefix(parser)
            motion_modifiers(parser, head)
    except _Stop:
        pass
    return parser



def statement_problems(tokens):
    """一条语句 → 若干 ``PanelProblem``。"""
    if not tokens:
        return []
    return list(_run(tokens).problems)


def problems(content):
    """整份程序 → 若干 ``PanelProblem``（``validator`` 走这一条）。"""
    items = []
    for tokens in _body_statements(content):
        items.extend(statement_problems(tokens))
    return items


#: 运动语句的几个头（原文只在运动语句上跑附加选项）。
MOTION_HEADS = ("J", "L", "C", "A", "S")

#: 前段之后可能出现的所有附加选项头（含直接输出与定时/定距）。
OPTION_HEADS = frozenset(MODIFIER_HEADS) | frozenset(OUTPUT_HEADS) | frozenset(
    ("PR_CALL", "TIMER", "TIMED", "DISTANCE")) | frozenset(TIMED_ACTIONS)


# ---------------------------------------------------------------- 对象外壳
class MotionOptionsParser(object):
    """原文 ``MotionOptionsParser`` 的复刻：把 22 个方法挂回一个对象上。"""

    #: 原文这一支管的那一块。
    KIND = "motion_options"

    #: 面板上那一列的说明。
    DOC = ORIGINAL_DOCSTRING

    def __init__(self, parser=None):
        self.parser = parser if parser is not None else _Parser(())

    def _call(self, function, *args, **kwargs):
        return function(self.parser, *args, **kwargs)

    def motion_modifier_heads(self, motion):
        return self._call(motion_modifier_heads, motion)

    def motion_word_value(self, rule, warning_threshold=BYTE_LIMIT):
        return self._call(motion_word_value, rule, warning_threshold)

    def motion_optimization_time(self):
        return self._call(motion_optimization_time)

    def motion_circular_load(self, motion=None):
        return self._call(motion_circular_load, motion)

    def motion_synchronization_time(self):
        return self._call(motion_synchronization_time)

    def motion_wave_parameter(self):
        return self._call(motion_wave_parameter)

    def motion_orientation_modifier(self, motion=None):
        return self._call(motion_orientation_modifier, motion)

    def motion_search_modifier(self):
        return self._call(motion_search_modifier)

    def motion_gun_modifier(self):
        return self._call(motion_gun_modifier)

    def motion_opt_parameters(self):
        return self._call(motion_opt_parameters)

    def motion_acceleration_limit(self, motion=None):
        return self._call(motion_acceleration_limit, motion)

    def motion_corner_speed(self, motion=None):
        return self._call(motion_corner_speed, motion)

    def motion_corner_velocity(self):
        return self._call(motion_corner_velocity)

    def motion_ev_parameter(self):
        return self._call(motion_ev_parameter)

    def motion_program_scalar(self):
        return self._call(motion_program_scalar)

    def motion_program_call(self):
        return self._call(motion_program_call)

    def motion_via_modifier(self, motion=None):
        return self._call(motion_via_modifier, motion)

    def motion_ss_extended(self):
        return self._call(motion_ss_extended)

    def motion_modifiers(self, motion):
        return self._call(motion_modifiers, motion)

    def motion_timed(self, motion=None):
        return self._call(motion_timed, motion)


__all__ = [
    "ORIGINAL_PATH",
    "PYC_BYTES",
    "PYC_MAGIC",
    "PYTHON",
    "ORIGINAL_DOCSTRING",
    "CODE_OBJECTS",
    "IMPORTED_NAMES",
    "CLASS_NAME",
    "CLASS_LINE",
    "METHOD_LINES",
    "METHOD_BYTES",
    "METHOD_INSTRUCTIONS",
    "METHOD_ORDER",
    "MESSAGES",
    "RULES",
    "PLACEHOLDER",
    "SHORT_LIMIT",
    "UNSIGNED_LIMIT",
    "BYTE_LIMIT",
    "NUMBER_VALUE_LIMIT",
    "OUTPUT_COUNT_LIMIT",
    "PR_CALL_ARGUMENT_LIMIT",
    "FALLBACK_RULES",
    "NOTE_RULE_FALLBACK",
    "NOTE_COMPARE_TAIL",
    "NOTE_DISPATCH_ORDER",
    "MOTION_HEADS",
    "MODIFIER_HEADS",
    "MODIFIER_HEADS_ORDER",
    "OUTPUT_HEADS",
    "VIA_ORDER",
    "TIMED_UNITS",
    "TIMED_ACTIONS",
    "CIRCULAR_HEADS",
    "motion_modifier_heads",
    "motion_word_value",
    "motion_optimization_time",
    "motion_circular_load",
    "motion_synchronization_time",
    "motion_wave_parameter",
    "motion_orientation_modifier",
    "motion_search_modifier",
    "motion_gun_modifier",
    "motion_opt_parameters",
    "motion_acceleration_limit",
    "motion_corner_speed",
    "motion_corner_velocity",
    "motion_ev_parameter",
    "motion_program_scalar",
    "motion_program_call",
    "motion_via_modifier",
    "motion_ss_extended",
    "motion_modifiers",
    "motion_timed",
    "problems",
    "statement_problems",
    "MotionOptionsParser",
]

