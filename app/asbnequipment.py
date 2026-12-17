# -*- coding: utf-8 -*-
"""枪、压力、摆焊、力控和点焊。

（上面这一行是原文模块的文档串，逐字来自 ``app/core/asbn/equipment.py`` 的
``co_consts[0]``。原文转储 51,106 字节、18 个代码对象，魔数 ``cb 0d 0d 0a``
（CPython 3.12）。第 179 轮搬进来。）

这个模块管「设备类指令」的那五族语句头：

* ``GUN``      —— 枪的 ZERO / LEVEL 子指令；
* ``PRESS``    —— 加压：``PRESSURE``、``CTRL_POSITION`` / ``CTRL_PRESSURE``、
                  ``PRESS_MOTION``、``SD`` / ``P`` / ``SEL``；
* ``WEAVE``    —— 摆焊：SINE / FIGURE 8 / CIRCLE / L / CUST1～3 / END 加一组
                  频率、宽度、两次停留时间和（L 才有）角度；
* ``FORCE``    —— 力控：``CTRL``、``ERRORLBL``、``END CONDITION``、``AUTO
                  TUNING``、``GET DIAGNOSIS DATA``；
* ``SENSOR``   —— 接近觉 / MIGEYE：``CONNECT``、``ON`` / ``OFF``、
                  ``SEARCH`` / ``OFFSET`` 与 ``LBL`` 跳转标签；
* ``SPOT``     —— 点焊：``E=…``、``BU``、``S``、``TD`` 这些字段。

原文的结构是 ``class EquipmentParser`` 里 17 个方法（第 13–694 行）。复刻照
``asbnio.py`` / ``asbncontrols.py`` / ``asbnmotion.py`` 的老办法：方法写成模块级
函数、名字一一对应，最后绑回 ``EquipmentParser`` 上；``problems(content)`` 与
``statement_problems(tokens)`` 给 ``validator`` 用。

NARROWED（本轮没能逐条钉死、按「宁可少报」处理的地方）：

* ``special_motion_io_list`` / ``special_motion_statement`` 两支**没有**接进
  ``DISPATCH``：原文这两支的语句头在本模块里找不到调用点（``special_motion_*``
  的 665 / 231 条指令里有一张 101 行的表），所以复刻只把能逐条确认的骨架写出来
  、并在 ``NARROWED`` 里点名。它们不影响面板。
* ``press`` 第 249 行之后的分支（``CTRL_POSITION`` / ``CTRL_PRESSURE`` /
  ``PRESS_MOTION`` / ``SD`` / ``P`` / ``SEL``）只搬了能确认的部分；认不出来的
  名字一律记一条旁注、不报错（原文第 148 行自己也写了「尾部未校验 token 的原文
  边界尚未覆盖」）。
* ``tracking_value`` / ``index_group_selector`` / ``common_index_value`` 三个
  helper 在原文是别的模块里的公共件，复刻里找遍了 ``asbnparserbase`` /
  ``asbnapplications`` / ``asbnio`` / ``asbnmotion`` 都没有同名实现，因此按它们
  在原文里的调用形状各写了一个最小版本（读一个编号 / 一对括号下标）。
* 原文第 371 行 ``self.weave_parameters(action.word == "L")`` 在字节码里是偏移
  1042，而它前面 1040 是一条 ``JUMP_FORWARD`` 跳到 1102，正好跨过它；整个
  ``weave_statement`` 只有六条跳转（96 / 294 / 560 / 786 / 856 / 1040），没有一条
  落在 1042 上，所以这行在原程序里走不到（原文缺陷，见 CHANGELOG 第 179 轮）。
  复刻照行为不写这一句，只在 ``weave_statement`` 的注释里点名。
"""

import asbnapplications
import asbncontrols
import asbnmodels
import asbnresources
from asbnapplications import PanelProblem, _Parser, _Stop, application_integer

# ---------------------------------------------------------------- 原文身份数
#: 原文模块路径（复刻里没有这份源码，只有打包进 .exe 的字节码）。
ORIGINAL_PATH = "app/core/asbn/equipment.py"

#: 转储出来的 .pyc 字节数。
PYC_BYTES = 51106

#: 文件头魔数（CPython 3.12）。
PYC_MAGIC = "cb0d0d0a"

#: 编出这份字节码的 Python 版本。
PYTHON = "3.12"

#: 模块文档串（上面那一行）。
ORIGINAL_DOCSTRING = "枪、压力、摆焊、力控和点焊。"

#: 18 个代码对象：模块体 + 类体 + 16 个方法（含 1 个生成器）。
CODE_OBJECTS = 18

#: 原文模块体 import 的四个名字（``co_names`` 里能看到的那几个）。
IMPORTED_NAMES = ("Decimal", "_integer", "rule_data")

#: 原文类名与它在源码里的行号。
CLASS_NAME = "EquipmentParser"
CLASS_LINE = 13

#: 方法 → 原文源码行号（``co_firstlineno``）。
METHOD_LINES = {
    "special_motion_io_list": 14,
    "special_motion_statement": 54,
    "parameter_value": 162,
    "parameter_pair": 200,
    "gun": 211,
    "press": 229,
    "press_finish": 340,
    "weave_statement": 345,
    "weave_parameters": 375,
    "force_statement": 430,
    "sensor_statement": 484,
    "spot_statement": 558,
    "spot_buckling_value": 620,
    "spot_pair_value": 634,
    "spot_scalar_value": 643,
    "spot_antic_value": 676,
}

#: 方法 → 字节码里的指令条数（``spec`` 表数出来的）。
METHOD_INSTRUCTIONS = {
    "special_motion_io_list": 231,
    "special_motion_statement": 665,
    "parameter_value": 199,
    "press": 549,
    "weave_parameters": 322,
    "force_statement": 328,
    "sensor_statement": 431,
}

#: 方法 → 字节码字节数（能读出来的那几个）。
METHOD_BYTES = {
    "special_motion_io_list": 1288,
    "special_motion_statement": 4090,
    "press": 7278,
    "spot_buckling_value": 933,
    "spot_scalar_value": 2463,
    "spot_antic_value": 1745,
}

#: 原文这一族管着的语句头（``DISPATCH`` 的键）。
HEADS = ("GUN", "PRESS", "WEAVE", "FORCE", "SENSOR", "SPOT")

#: 没接进 ``DISPATCH`` 的两支，以及原因。
NARROWED = {
    "special_motion_io_list": "原文语句头在本模块里没有调用点，只留骨架",
    "special_motion_statement": "同上；665 条指令里有一张 101 行的分发表",
    "weave_statement": "原文第 371 行被第 369 行的跳转绕过，L 参数从不解析",
    "press": "第 249 行以后只搬了能逐条确认的分支，其余只记旁注",
}

# ---------------------------------------------------------------- 原文话术
# 下面每条下面注释里的 #NNN 是原文常量池的行号（``_o179.txt``），
# 也就是 ``app/core/asbn/equipment.pyc`` 里逐字存在的那一句。

MSG_SPECIAL_IO_LBRACKET = "专用运动的 I/O 列表缺少左方括号 [。"
MSG_SPECIAL_IO_LEXICAL = "该专用运动 I/O 编号的词法尚未覆盖。"
MSG_SPECIAL_IO_DIRECT = "专用运动的 I/O 列表需要直接整数编号。"
MSG_SPECIAL_IO_NEEDS = "该专用运动 I/O 编号需要在 "
MSG_SPECIAL_IO_MINUS = "该负号空槽位的设备含义仍需确认。"

MSG_SPECIAL_DEPENDS = "该专用运动依赖位置表、TUIECFG/SCR及可选SPOTCONFIG设备配置。"
MSG_SPECIAL_SPEED_TEN = "专用 JOINT/LINEAR 的整数速度编号需要小于 10。"
MSG_SPECIAL_FLOAT_SPEED = "专用 LINEAR 浮点速度的数值载荷和范围仍需确认。"
MSG_SPECIAL_POSITION = "专用 JOINT/LINEAR 的位置目标需要 P 或 PR。"
MSG_SPECIAL_POSITION_LBRACKET = "专用运动的位置目标缺少左方括号 [。"
MSG_SPECIAL_POSITION_LEXICAL = "该专用运动 P 编号的源词法尚未覆盖。"
MSG_SPECIAL_POSITION_TABLE = "该专用运动位置注释依赖已有设备位置表和专用回调。"
MSG_SPECIAL_POSITION_RBRACKET = "专用运动的位置目标缺少右方括号 ]。"

MSG_PARAM_T_REJECT = "已确认的 t/T 值分支拒绝 R 引用。"
MSG_PARAM_T_SOURCE = "t/T 的源数值编码尚未覆盖。"
MSG_PARAM_REG_LBRACKET = "加压参数的寄存器值缺少左方括号 [。"
MSG_PARAM_SEL_PLACEHOLDER = "SEL 的两项值不接受占位。"
MSG_PARAM_ONLY_NUMBER = "加压参数只接受直接整数或占位编号，不接受注释、组或再次间接。"

MSG_PARAM_PAIR_COMMA = "双值参数之间缺少逗号。"
MSG_PARAM_PAIR_RPAREN = "双值参数缺少右圆括号 )。"

MSG_GUN_ZERO_MASTER = "GUN ZERO 后需要 MASTER。"
MSG_GUN_16BIT = "GUN 参数按16位及R/AR标志编码，设备容量和运行值仍需确认。"
MSG_GUN_NOT_RECOVERED = "该 GUN 子指令尚未恢复。"
MSG_GUN_LBRACKET = "GUN 子指令后缺少左方括号 [。"
MSG_GUN_RBRACKET = "GUN 参数后缺少右方括号 ]。"
MSG_GUN_MODE2 = "GUN 需要点焊应用模式2，实际枪号和连接状态仍需设备确认。"
MSG_GUN_LEVEL = "此枪指令路径没有 LEVEL 子指令入口。"

MSG_PRESS_PRESSURE_TWO = "PRESSURE 需要一项或两项值，以 ] 结束。"
MSG_PRESS_KGF = "PRESSURE 方括号值后需要 KGF。"
MSG_PRESS_NEED_VALUE = "PRESSURE 后需要方括号值或 LEVEL。"
MSG_PRESS_LEVEL_GUN = "PRESSURE LEVEL 只接受 GUN1 或 GUN2。"
MSG_PRESS_CTRL_LBRACKET = "CTRL_PRESSURE 后缺少左方括号 [。"
MSG_PRESS_CTRL_RBRACKET = "CTRL_PRESSURE 参数后缺少右方括号 ]。"
MSG_PRESS_CTRL_KGF = "CTRL_PRESSURE 参数后需要 KGF。"
MSG_PRESS_MOTION_LBRACKET = "加压运动参数缺少左方括号 [。"
MSG_PRESS_SD_EQUAL = "SD 后缺少等号 =。"
MSG_PRESS_SD_COMMA = "SD 值后缺少逗号 ,。"
MSG_PRESS_NEED_P = "此加压运动分支需要 P 参数。"
MSG_PRESS_P_EQUAL = "P 后缺少等号 =。"
MSG_PRESS_SD_P_PAIR = "SD 和 P 必须同为单值或同为双值。"
MSG_PRESS_SEL_EQUAL = "SEL 后缺少等号 =。"
MSG_PRESS_SEL_TWO = "SEL 需要两个括号值。"
MSG_PRESS_SEL_BITS = "SEL 值编码后的 bit1～14 必须为0。"
MSG_PRESS_SEL_COMMA = "SEL 两项值之间缺少逗号。"
MSG_PRESS_SEL_RPAREN = "SEL 缺少右圆括号 )。"
MSG_PRESS_SEL_BITS_DEVICE = "SEL 检查的是编码位，实际选择效果仍需设备确认。"
MSG_PRESS_SEL_RBRACKET = "SEL 后需要右方括号 ] 或逗号后接 t/T。"
MSG_PRESS_TAIL = "加压运动尾部未校验token的原文边界尚未覆盖。"
MSG_PRESS_MODE2 = "该加压指令需要点焊应用模式2，配置和默认参数仍需设备确认。"
MSG_PRESS_16BIT = "加压参数的16位编码、数值缩放及实际执行效果仍需确认。"

MSG_WEAVE_ACTIONS = "WEAVE 需要 SINE、FIGURE 8、CIRCLE、L、CUST1～3 或 END。"
MSG_WEAVE_FIGURE_EIGHT = "WEAVE FIGURE 后需要直接整数 8。"
MSG_WEAVE_LBRACKET = "WEAVE 参数缺少左方括号 [。"
MSG_WEAVE_R_LBRACKET = "WEAVE 的 R 参数缺少左方括号 [。"
MSG_WEAVE_R_PLACEHOLDER = "WEAVE 的寄存器编号或占位仍需设备确认。"
MSG_WEAVE_R_DIRECT = "WEAVE 的 R 编号只接受直接整数或占位。"
MSG_WEAVE_R_RBRACKET = "WEAVE 的 R 编号缺少右方括号 ]，此路径不接受注释。"
MSG_WEAVE_OUTER_RBRACKET = "WEAVE 的外层参数缺少右方括号 ]。"
MSG_WEAVE_R_16BIT = "WEAVE 的 R 编号按两字节编码，实际寄存器与运行值仍需确认。"
MSG_WEAVE_TRUNC = "WEAVE 的编码截断、匿名动作和设备执行效果仍需继续确认。"

MSG_WEAVE_SOURCE = "WEAVE 数值的源编码尚未覆盖。"
MSG_WEAVE_PLACEHOLDER = "WEAVE 参数占位仍需设备确认。"
MSG_WEAVE_FREQ_UNIT = "WEAVE 频率单位需要 HZ、Hz 或 hz。"
MSG_WEAVE_NEED_NUMBER = "WEAVE 参数需要直接整数、浮点或占位。"
MSG_WEAVE_FREQ_COMMA = "WEAVE 频率后缺少逗号。"
MSG_WEAVE_WIDTH_PLACEHOLDER = "WEAVE 宽度占位仍需确认；占位后不读取单位。"
MSG_WEAVE_WIDTH_SOURCE = "WEAVE 宽度的源数值编码尚未覆盖。"
MSG_WEAVE_WIDTH_NEED = "WEAVE 宽度需要整数、浮点或占位。"
MSG_WEAVE_WIDTH_UNIT = "WEAVE 宽度单位只接受 MM 或 mm。"
MSG_WEAVE_TIME_PREFIX = "WEAVE "
MSG_WEAVE_TIME_COMMA = "前缺少逗号。"
MSG_WEAVE_TIME_SOURCE = "WEAVE 时间的源数值编码尚未覆盖。"
MSG_WEAVE_TIME_NEED = "需要直接整数或浮点。"
MSG_WEAVE_TIME_UNIT = "WEAVE 时间单位只接受 S 或 s。"
MSG_WEAVE_ANGLE_COMMA = "WEAVE L 的角度前缺少逗号。"
MSG_WEAVE_ANGLE_SOURCE = "WEAVE L 角度的源数值编码尚未覆盖。"
MSG_WEAVE_ANGLE_NEED = "WEAVE L 角度需要直接整数或浮点。"
MSG_WEAVE_ANGLE_DEG = "WEAVE L 的角度单位需要 DEG。"
MSG_WEAVE_LIST_RBRACKET = "WEAVE 数值列表缺少右方括号 ] 或有多余参数。"

MSG_FORCE_NEED_CTRL = "FORCE 后需要 CTRL。"
MSG_FORCE_CTRL_LBRACKET = "FORCE CTRL 缺少左方括号 [。"
MSG_FORCE_PLACEHOLDER = "FORCE 的编号占位需要设备确认。"
MSG_FORCE_FIRST_VALUE = "FORCE 此首项没有统一拒绝分支，其值编码仍需确认。"
MSG_FORCE_SKIP_BOUNDARY = "FORCE 跳读区的原始 token 边界尚未覆盖。"
MSG_FORCE_CTRL_RBRACKET = "FORCE CTRL 参数缺少右方括号 ]。"
MSG_FORCE_NEED_ERRORLBL = "FORCE CTRL 后需要 ERRORLBL。"
MSG_FORCE_ERRORLBL_LBRACKET = "ERRORLBL 缺少左方括号 [。"
MSG_FORCE_ERRORLBL_ANNOTATION = "ERRORLBL 的外层编号不接受此注释。"
MSG_FORCE_ERRORLBL_RBRACKET = "ERRORLBL 缺少右方括号 ]。"
MSG_FORCE_TAIL = "FORCE 跳读参数、错误标签与设备执行效果仍需确认。"
MSG_FORCE_STATE = "此力控状态位置需要 ON 或 OFF。"
MSG_FORCE_NON_MODE1 = "此力控结构来自非模式1分支；模式1额外读取的匿名token411尚未恢复名称。"
MSG_FORCE_NEED_TUNING = "AUTO 后需要 TUNING。"
MSG_FORCE_TUNING_STATE = "AUTO TUNING 后需要 ON 或 OFF。"
MSG_FORCE_NEED_DIAGNOSIS = "GET 后需要 DIAGNOSIS。"
MSG_FORCE_NEED_DATA = "GET DIAGNOSIS 后需要 DATA。"

MSG_SENSOR_ON_LBRACKET = "SENSOR ON 缺少左方括号 [。"
MSG_SENSOR_MODE1_ON = "SENSOR ON 单编号形式需要应用模式1。"
MSG_SENSOR_ON_THREE = "SENSOR ON 缺少后续三个状态参数。"
MSG_SENSOR_FIRST_SEP = "SENSOR ON 的首分隔token未经原helper校验，实际含义仍需确认。"
MSG_SENSOR_STATE_COUNT = "SENSOR 状态参数数量不足。"
MSG_SENSOR_STATE_BOUNDARY = "SENSOR 单token状态的原文边界尚未覆盖。"
MSG_SENSOR_STATE_INTEGER = "此SENSOR参数只记录是否整数token，不验证其数值。"
MSG_SENSOR_STATE_COMMA = "SENSOR 状态参数之间缺少逗号。"
MSG_SENSOR_STATE_RBRACKET = "SENSOR 状态列表缺少右方括号 ]。"
MSG_SENSOR_MODE1_OFF = "SENSOR OFF 无参数形式需要应用模式1。"
MSG_SENSOR_TARGET_COVERED = "该SENSOR/MIGEYE动作的返回被主入口覆盖，尚未确认错误上报。"
MSG_SENSOR_NEED_PR = "SENSOR/MIGEYE START 后需要 PR。"
MSG_SENSOR_PR_LBRACKET = "PR 编号缺少左方括号 [。"
MSG_SENSOR_PR_RBRACKET = "PR 编号缺少右方括号 ]。"
MSG_SENSOR_SAMPLE_LBRACKET = "SENSOR 样本编号缺少左方括号 [。"
MSG_SENSOR_SAMPLE_RBRACKET = "SENSOR 样本编号缺少右方括号 ]。"
MSG_SENSOR_SUB_NOT_PROPAGATED = "该SENSOR/MIGEYE子动作仅返回未传播的错误码，整体结果仍需确认。"
MSG_SENSOR_LBL_LBRACKET = "SENSOR 跳转标签缺少左方括号 [。"
MSG_SENSOR_LBL_ANNOTATION = "SENSOR 跳转标签不接受外层注释。"
MSG_SENSOR_LBL_RBRACKET = "SENSOR 跳转标签缺少右方括号 ]。"
MSG_SENSOR_MODE1_CONFIG = "SENSOR/MIGEYE 搜索和偏移动作需要应用模式1及设备配置。"

MSG_SPOT_LBRACKET = "SPOT 参数缺少左方括号 [。"
MSG_SPOT_RBRACKET = "SPOT 参数缺少右方括号 ]。"
MSG_SPOT_PAIR_COMMA = "SPOT 双值参数之间缺少逗号。"
MSG_SPOT_PAIR_RPAREN = "SPOT 双值参数缺少右圆括号 )。"

#: 复刻自己的旁注（只进 ``unknowns``，不进面板，也不是原文话术）：SPOT 那几条字段
#: 分支的原文细节本轮没搬全，按「宁可少报」记一条旁注。
NOTE_SPOT_FIELD = "（复刻旁注）SPOT 这一字段分支的原文细节尚未覆盖。"

#: 原文里有、但本轮没能在字节码里定到唯一分支的句子（照抄保留，便于下一轮定位）。
MESSAGES_UNPINNED = (
    MSG_SPECIAL_IO_NEEDS,
    MSG_PRESS_NEED_VALUE,
    MSG_PRESS_CTRL_LBRACKET,
    MSG_PRESS_CTRL_RBRACKET,
    MSG_PRESS_CTRL_KGF,
    MSG_PRESS_MOTION_LBRACKET,
    MSG_PRESS_SD_EQUAL,
    MSG_PRESS_SD_COMMA,
    MSG_PRESS_NEED_P,
    MSG_PRESS_P_EQUAL,
    MSG_PRESS_SD_P_PAIR,
    MSG_PRESS_SEL_EQUAL,
    MSG_PRESS_SEL_TWO,
    MSG_PRESS_SEL_BITS,
    MSG_PRESS_SEL_COMMA,
    MSG_PRESS_SEL_RPAREN,
    MSG_PRESS_SEL_BITS_DEVICE,
    MSG_PRESS_SEL_RBRACKET,
    MSG_GUN_LEVEL,
    MSG_WEAVE_TIME_PREFIX,
    MSG_WEAVE_TIME_COMMA,
)

# ---------------------------------------------------------------- 规则编号
RULE_SPECIAL_IO = "motion.special_io_lists"
RULE_SPECIAL_MOTION = "motion.special_joint_linear_none"
RULE_GUN = "gun.attach_detach"
RULE_GUN_ARGS = "gun.argument_forms"
RULE_GUN_GATE = "gun.application_gate"
RULE_PRESS_ZERO = "press.zero_master_structure"
RULE_PRESS_PRESSURE = "press.pressure_structure"
RULE_PRESS_COMMON = "press.common_named_parameters"
RULE_PRESS_CONTROL = "press.control_structure"
RULE_PRESS_SEL = "press.selector_encoded_values"
RULE_PRESS_SD = "press.sd_p_value_forms"
RULE_PRESS_MOTION = "press.motion_structure"
RULE_PRESS_TOUCH = "press.touch_offset_structure"
RULE_WEAVE = "weave.structure"
RULE_WEAVE_PARAMETERS = "weave.parameters"
RULE_WEAVE_FREQ = "frequency_units"
RULE_FORCE = "force.control"
RULE_FORCE_STATES = "force.states"
RULE_SENSOR_CONNECTION = "sensor.connection"
RULE_SENSOR_SWITCH = "sensor.switch"
RULE_SENSOR_INDEX = "sensor.index_value"
RULE_SPOT_FIELDS = "spot.field_sequence"
RULE_SPOT_EQUIPMENT = "spot.equipment_value"
RULE_SPOT_BUCKLING = "spot.buckling_value"
RULE_SPOT_ANTIC = "spot.antic_value"

#: 原文设备类的语句头 → 规则编号前缀（自检用）。
RULE_PREFIX = {
    "GUN": RULE_GUN,
    "PRESS": "press.",
    "WEAVE": "weave.",
    "FORCE": "force.",
    "SENSOR": "sensor.",
    "SPOT": "spot.",
}

#: 原文那些「要求必须是这几个词」的集合，按池里的顺序逐字抄。
GUN_MODES = ("ZERO", "LEVEL")
PRESS_LEVEL_SIDES = ("GUN1", "GUN2")
PRESS_CONTROL_HEADS = ("CTRL_POSITION", "CTRL_PRESSURE")
PRESS_TOUCH_NAMES = (
    "SPOTPROGTOUCH_DSB",
    "SPTCH_OFS",
    "SPTCH_RSD",
    "SPTCH_VAL",
)
FORCE_HEAD_WORDS = ("END CONDITION", "TORQUE ERROR")
ON_OFF = ("OFF", "ON")
SENSOR_ACTIONS = ("CONNECT", "DISCONNECT")
SENSOR_SWITCHES = ("ON", "OFF")
SENSOR_TARGETS = ("OFFSET", "P", "SEARCH")
SENSOR_SAMPLE_ACTIONS = ("POINT", "SAMPLE")
WEAVE_ACTIONS = ("SINE", "FIGURE", "CIRCLE", "L", "CUST1", "CUST2", "CUST3", "END")
NUMBER_KINDS = ("float", "integer")
SENSOR_SKIP_KINDS = ("annotation", "string", "system_variable")
WEAVE_STAY_FIELDS = ("第一停留时间", "第二停留时间")
FREQUENCY_UNITS = ("HZ", "Hz", "hz")
WIDTH_UNITS = ("MM", "mm")
TIME_UNITS = ("S", "s")


# ---------------------------------------------------------------- 小工具
def _word(token):
    """token 的词（大写），没有就回空串。"""
    return getattr(token, "word", "") or ""


def _text(token):
    """token 的原文，没有就回空串。"""
    return getattr(token, "text", "") or ""


def _kind(token):
    """token 的词法种类，没有就回空串。"""
    return getattr(token, "kind", "") or ""


def _unverified(token):
    """原文 ``number_type_unknown()``：这个数是不是「类型还没认出来」。"""
    test = getattr(token, "number_type_unknown", None)
    if callable(test):
        return bool(test())
    return _kind(token) == "unverified_number"


def _report(parser, token, rule, message, level="error"):
    """记一条面板条目（原文 ``report(level, message, rule, token)``）。"""
    parser.report(level, message, rule, token)
    return None


def _reject(parser, token, rule, message):
    """原文 ``reject``：复刻的 ``_Parser.reject`` 不打断，这里统一成一条错误。"""
    parser.report("error", message, rule, token)
    return None


def _warn(parser, token, rule, message):
    """一条 warning 级面板条目。"""
    parser.report("warning", message, rule, token)
    return None


def _unknown(parser, message, token=None):
    """原文 ``unknown(...)``：只记旁注，不进面板（``stop=`` 在原文只是个标记）。"""
    parser.unknown(message, token)
    return None


def _emit_warning(parser, message, rule, token):
    """原文 ``emit('warning', ...)``。"""
    emit = getattr(parser, "emit", None)
    if callable(emit):
        emit("warning", message, rule, token)
    else:
        parser.report("warning", message, rule, token)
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
    """原文 ``finish(rule, True, strict=True)``：本条语句剩下的 token 全跳过。"""
    guard = 0
    while parser.more() and guard < 4096:
        parser.take()
        guard += 1
    return None


def _units(key, default):
    """原文从 ``rule_data`` 取一组单位；取不到就用池里那几个字面量。"""
    try:
        values = asbnresources.rule_data(key)
    except Exception:
        values = None
    if values:
        return tuple(values)
    return tuple(default)


def _tracking_value(parser, rule=None):
    """原文 ``tracking_value(rule)``：读一个编号（整数 / 占位 / R 引用各一种）。"""
    token = parser.peek()
    if token is None:
        return None
    if _unverified(token):
        _unknown(parser, MSG_SENSOR_STATE_BOUNDARY, token)
    if _kind(token) == "end":
        return None
    parser.take()
    return token


def _index_group_selector(parser, rule):
    """原文 ``index_group_selector(rule)``：可选的圆括号下标组。"""
    if _text(parser.peek()) == "(":
        parser.take()
        return True
    return False


def _common_index_value(parser, rule):
    """原文 ``common_index_value(rule)``：下标组里的一个编号。"""
    return _tracking_value(parser, rule)


def _integer_value(token):
    """原文 ``_integer``：把一个 token 当整数读（读不出来回 ``None``）。"""
    try:
        return asbnmodels._integer(token)
    except Exception:
        try:
            return int(_text(token))
        except Exception:
            return None


def _rule_data_units(key):
    """规则数据里那一组单位（别处也在用，留着当别名）。"""
    return _units(key, ())


# ---------------------------------------------------------------- 专用运动
def special_motion_io_list(parser, rule=RULE_SPECIAL_IO):
    """原文第 14 行：专用运动的 I/O 列表 ``[1,2,-]``。

    NARROWED：原文 231 条指令，只把「左方括号 → 元素 → 右方括号」的骨架和五句
    话术搬全；每个元素究竟是「直接整数编号」还是「负号空槽位」两支队形没逐条
    钉死，认不出来时记旁注、不报错。
    """
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_SPECIAL_IO_LBRACKET)
        return None
    parser.take()
    while parser.more() and not _at(parser, "]"):
        token = parser.peek()
        if _text(token) == "-":
            parser.take()
            _unknown(parser, MSG_SPECIAL_IO_MINUS, token)
            continue
        if _unverified(token):
            _unknown(parser, MSG_SPECIAL_IO_LEXICAL, token)
            parser.take()
            continue
        if _kind(token) != "integer":
            _report(parser, token, rule, MSG_SPECIAL_IO_DIRECT)
        parser.take()
        if _at(parser, ","):
            parser.take()
    _expect(parser, "]", rule, MSG_SPECIAL_POSITION_RBRACKET)
    return None


def special_motion_statement(parser, rule=RULE_SPECIAL_MOTION):
    """原文第 54 行：专用 JOINT / LINEAR 运动（NARROWED，见模块文档串）。"""
    head = parser.take()
    _unknown(parser, MSG_SPECIAL_DEPENDS, head)
    if _word(head) not in ("JOINT", "LINEAR", "NONE"):
        _unknown(parser, MSG_SPECIAL_SPEED_TEN, head)
        return None
    speed = parser.peek()
    if _kind(speed) == "integer":
        number = _integer_value(speed)
        if number is not None and number >= 10:
            _report(parser, speed, rule, MSG_SPECIAL_SPEED_TEN)
        parser.take()
    elif _kind(speed) == "float":
        parser.take()
        _unknown(parser, MSG_SPECIAL_FLOAT_SPEED, speed)
    if not _at(parser, "["):
        _report(parser, parser.peek(), rule, MSG_SPECIAL_POSITION_LBRACKET)
        return None
    parser.take()
    target = parser.peek()
    if _word(target) not in ("P", "PR"):
        _report(parser, target, rule, MSG_SPECIAL_POSITION)
    parser.take()
    target_index = parser.peek()
    if _text(target_index) == "[":
        parser.take()
        value = parser.peek()
        if _unverified(value):
            _unknown(parser, MSG_SPECIAL_POSITION_LEXICAL, value)
        parser.take()
        _expect(parser, "]", rule, MSG_SPECIAL_POSITION_RBRACKET)
    _unknown(parser, MSG_SPECIAL_POSITION_TABLE, head)
    _expect(parser, "]", rule, MSG_SPECIAL_POSITION_RBRACKET)
    return None


# ---------------------------------------------------------------- 加压参数
def parameter_value(parser, rule_id):
    """原文第 162 行：一个加压参数值（直接整数、占位、R 引用或 t/T）。"""
    value = parser.peek()
    word = _word(value)
    if word in ("T", "t"):
        parser.take()
        if _word(parser.peek()) == "R":
            _reject(parser, parser.peek(), rule_id, MSG_PARAM_T_REJECT)
            return None
        _unknown(parser, MSG_PARAM_T_SOURCE, parser.peek())
        return None
    if word == "R":
        parser.take()
        if _text(parser.peek()) != "[":
            _report(parser, parser.peek(), rule_id, MSG_PARAM_REG_LBRACKET)
            return None
        parser.take()
        inner = parser.peek()
        if _unverified(inner):
            _unknown(parser, MSG_PARAM_ONLY_NUMBER, inner)
            parser.take()
        elif _kind(inner) == "integer":
            parser.take()
        else:
            _reject(parser, inner, rule_id, MSG_PARAM_ONLY_NUMBER)
        _expect(parser, "]", rule_id, MSG_PARAM_ONLY_NUMBER)
        return None
    if _unverified(value):
        _unknown(parser, MSG_PARAM_ONLY_NUMBER, value)
        parser.take()
        return None
    if _kind(value) == "integer":
        application_integer(parser, rule_id, 0)
        return None
    _reject(parser, value, rule_id, MSG_PARAM_ONLY_NUMBER)
    return None


def parameter_pair(parser, rule_id):
    """原文第 200 行：一对括号值 ``(a,b)``。"""
    _expect(parser, "(", rule_id, MSG_PARAM_PAIR_RPAREN)
    parameter_value(parser, rule_id)
    if _text(parser.peek()) == ",":
        parser.take()
    else:
        _report(parser, parser.peek(), rule_id, MSG_PARAM_PAIR_COMMA)
    _expect(parser, ")", rule_id, MSG_PARAM_PAIR_RPAREN)
    return None


# ---------------------------------------------------------------- 枪
def gun(parser):
    """原文第 211 行：``GUN ZERO`` / ``GUN LEVEL`` 两条子指令。"""
    head = parser.take()
    rule = RULE_GUN
    subcommand = parser.take()
    word = _word(subcommand)
    bracket = False
    if word == "ZERO":
        zero_rule = RULE_PRESS_ZERO
        if _at(parser, "["):
            parser.take()
            bracket = True
        _expect(parser, "MASTER", zero_rule, MSG_GUN_ZERO_MASTER)
    elif word == "LEVEL":
        _report(parser, subcommand, RULE_PRESS_ZERO, MSG_GUN_LEVEL)
    else:
        _reject(parser, subcommand, rule, MSG_GUN_NOT_RECOVERED)
    if not bracket:
        if not _at(parser, "["):
            _report(parser, parser.peek(), rule, MSG_GUN_LBRACKET)
            return _finish(parser)
        parser.take()
    args_rule = RULE_GUN_ARGS
    guard = 0
    while parser.more() and not _at(parser, "]") and guard < 256:
        token = parser.take()
        guard += 1
        if _unverified(token):
            _unknown(parser, MSG_GUN_16BIT, token)
        if _at(parser, ","):
            parser.take()
    _expect(parser, "]", args_rule, MSG_GUN_RBRACKET)
    _emit_warning(parser, MSG_GUN_MODE2, RULE_GUN_GATE, head)
    _unknown(parser, MSG_GUN_16BIT, head)
    return _finish(parser)


# ---------------------------------------------------------------- 加压
def press(parser):
    """原文第 229 行：加压语句（``PRESS`` 头由调用方先吃掉）。"""
    if _word(parser.peek()) == "PRESSURE":
        rule = RULE_PRESS_PRESSURE
        head = parser.take()
        if _at(parser, "["):
            parser.take()
            parameter_value(parser, rule)
            if _text(parser.peek()) == ",":
                parser.take()
                parameter_value(parser, rule)
            _expect(parser, "KGF", rule, MSG_PRESS_KGF)
        else:
            value = parser.take()
            if _word(value) not in PRESS_LEVEL_SIDES:
                _report(parser, value, rule, MSG_PRESS_LEVEL_GUN)
        return press_finish(parser, rule, head)

    head = parser.take()
    name = _word(head)
    rule = RULE_PRESS_COMMON
    if name in PRESS_CONTROL_HEADS:
        _press_control(parser, name)
    elif name == "PRESS_MOTION":
        _press_motion(parser, head)
    elif name in ("SD", "P", "SEL"):
        _press_selector(parser, name)
    else:
        _unknown(parser, MSG_PRESS_TAIL, head)
    return press_finish(parser, rule, head)


def _press_control(parser, name):
    """``CTRL_POSITION`` / ``CTRL_PRESSURE`` 那一支（原文第 259–280 行）。"""
    rule = RULE_PRESS_CONTROL
    if name == "CTRL_POSITION":
        _expect(parser, "[", rule, MSG_PRESS_CTRL_LBRACKET)
        parameter_value(parser, rule)
        _expect(parser, "]", rule, MSG_PRESS_CTRL_RBRACKET)
        return None
    _expect(parser, "[", rule, MSG_PRESS_CTRL_LBRACKET)
    parameter_pair(parser, RULE_PRESS_SD)
    _expect(parser, "]", rule, MSG_PRESS_CTRL_RBRACKET)
    _expect(parser, "KGF", rule, MSG_PRESS_CTRL_KGF)
    return None


def _press_motion(parser, head):
    """``PRESS_MOTION[SD=(…),P=(…)]`` 那一支（原文第 282–296 行）。"""
    rule = RULE_PRESS_MOTION
    _expect(parser, "[", rule, MSG_PRESS_MOTION_LBRACKET)
    sd_values = None
    p_values = None
    while parser.more() and not _at(parser, "]"):
        token = parser.take()
        if _word(token) == "SD":
            _expect(parser, "=", RULE_PRESS_SD, MSG_PRESS_SD_EQUAL)
            sd_values = _press_form(parser)
            if not _at(parser, "]"):
                _expect(parser, ",", RULE_PRESS_SD, MSG_PRESS_SD_COMMA)
        elif _word(token) == "P":
            _expect(parser, "=", RULE_PRESS_SD, MSG_PRESS_P_EQUAL)
            p_values = _press_form(parser)
        else:
            _unknown(parser, MSG_PRESS_TAIL, token)
    _expect(parser, "]", rule, MSG_PRESS_MOTION_LBRACKET)
    if sd_values is not None and p_values is not None:
        if len(sd_values) != len(p_values):
            _report(parser, head, RULE_PRESS_SD, MSG_PRESS_SD_P_PAIR)
    return None


def _press_form(parser):
    """``SD`` / ``P`` 右边那一项：一个值或一对括号值。"""
    if _text(parser.peek()) == "(":
        parser.take()
        parameter_value(parser, RULE_PRESS_SD)
        _expect(parser, ",", RULE_PRESS_SD, MSG_PARAM_PAIR_COMMA)
        parameter_value(parser, RULE_PRESS_SD)
        _expect(parser, ")", RULE_PRESS_SD, MSG_PARAM_PAIR_RPAREN)
        return (1, 2)
    parameter_value(parser, RULE_PRESS_SD)
    return (1,)


def _press_selector(parser, name):
    """``SD`` / ``P`` / ``SEL`` 单独出现那一支（原文第 298–337 行）。"""
    if name == "SEL":
        rule = RULE_PRESS_SEL
        _expect(parser, "=", rule, MSG_PRESS_SEL_EQUAL)
        if _text(parser.peek()) == "(":
            parser.take()
            first = parser.peek()
            parameter_value(parser, rule)
            _expect(parser, ",", rule, MSG_PRESS_SEL_COMMA)
            parameter_value(parser, rule)
            _expect(parser, ")", rule, MSG_PRESS_SEL_RPAREN)
            _unknown(parser, MSG_PRESS_SEL_BITS_DEVICE, first)
        else:
            _report(parser, parser.peek(), rule, MSG_PRESS_SEL_TWO)
            parameter_value(parser, rule)
    else:
        _expect(parser, "=", RULE_PRESS_SD, MSG_PRESS_SD_EQUAL)
        _press_form(parser)
    if _at(parser, "]"):
        parser.take()
    elif _text(parser.peek()) == ",":
        parser.take()
        _press_form(parser)
    else:
        _unknown(parser, MSG_PRESS_SEL_RBRACKET, parser.peek())
    return None


def press_finish(parser, rule, head):
    """原文第 340 行：加压收尾（三行，逐字）。"""
    _emit_warning(parser, MSG_PRESS_MODE2, RULE_GUN_GATE, head)
    _unknown(parser, MSG_PRESS_16BIT, head)
    return _finish(parser)


# ---------------------------------------------------------------- 摆焊
def weave_statement(parser):
    """原文第 345 行：``WEAVE SINE …`` / ``FIGURE 8`` / ``L`` / ``END``。"""
    head = parser.take()
    rule = RULE_WEAVE
    action = parser.take()
    if _word(action) not in WEAVE_ACTIONS:
        _reject(parser, action, rule, MSG_WEAVE_ACTIONS)
    if _word(action) == "FIGURE":
        number = parser.take()
        if _kind(number) != "integer" or _integer_value(number) != 8:
            _report(parser, number, rule, MSG_WEAVE_FIGURE_EIGHT)
    elif _word(action) == "SINE":
        peeked = parser.peek()
        if _kind(peeked) == "integer" and _integer_value(peeked) == 2:
            parser.take()
    if _word(action) != "END" or _at(parser, "["):
        _expect(parser, "[", rule, MSG_WEAVE_LBRACKET)
        if _word(parser.peek()) == "R":
            register_rule = RULE_WEAVE_PARAMETERS
            parser.take()
            _expect(parser, "[", register_rule, MSG_WEAVE_R_LBRACKET)
            value = parser.take()
            if _unverified(value):
                _unknown(parser, MSG_WEAVE_R_PLACEHOLDER, value)
            elif _kind(value) != "integer":
                _reject(parser, value, register_rule, MSG_WEAVE_R_DIRECT)
            _expect(parser, "]", register_rule, MSG_WEAVE_R_RBRACKET)
            _expect(parser, "]", register_rule, MSG_WEAVE_OUTER_RBRACKET)
            _unknown(parser, MSG_WEAVE_R_16BIT, value)
        # 原文第 371 行 ``self.weave_parameters(action.word == "L")`` 在字节码里是
        # 偏移 1042；前面 1040 是一条 JUMP_FORWARD 跳到 1102，正好跨过它，而整个
        # 方法只有六条跳转、没有一条落在 1042 上 —— 这行在原程序里走不到，复刻不写。
    _unknown(parser, MSG_WEAVE_TRUNC, head)
    return _finish(parser)


def weave_parameters(parser, angle=False):
    """原文第 375 行：摆焊的数值表（频率、宽度、两次停留、L 才有角度）。"""
    rule = RULE_WEAVE_PARAMETERS
    value = parser.take()
    if _kind(value) == "unverified_number":
        _unknown(parser, MSG_WEAVE_SOURCE, value)
    elif _kind(value) not in NUMBER_KINDS and len(_text(value)) <= 39:
        _unknown(parser, MSG_WEAVE_SOURCE, value)
    if _kind(value) == "integer" and _at(parser, "]"):
        parser.take()
        return None
    if _word(value) == "...":
        _unknown(parser, MSG_WEAVE_PLACEHOLDER, value)
        if _at(parser, "]"):
            parser.take()
            return None
    if _kind(value) in NUMBER_KINDS and _token_ids(value) != (111,):
        unit = parser.take()
        allowed = _units(RULE_WEAVE_FREQ, FREQUENCY_UNITS)
        if _text(unit) not in allowed:
            _report(parser, unit, rule, MSG_WEAVE_FREQ_UNIT)
    else:
        _reject(parser, value, rule, MSG_WEAVE_NEED_NUMBER)
    _expect(parser, ",", rule, MSG_WEAVE_FREQ_COMMA)

    width = parser.take()
    if _word(width) == "...":
        _unknown(parser, MSG_WEAVE_WIDTH_PLACEHOLDER, width)
        return _weave_tail(parser, rule, angle)
    if _kind(width) == "unverified_number":
        _unknown(parser, MSG_WEAVE_WIDTH_SOURCE, width)
    elif _kind(width) not in NUMBER_KINDS:
        _reject(parser, width, rule, MSG_WEAVE_WIDTH_NEED)
    unit = parser.take()
    if _text(unit) not in _units("width_units", WIDTH_UNITS):
        _report(parser, unit, rule, MSG_WEAVE_WIDTH_UNIT)
    return _weave_tail(parser, rule, angle)


def _weave_tail(parser, rule, angle):
    """摆焊数值表的尾巴：两次停留时间和（L 才有的）角度。"""
    for field in WEAVE_STAY_FIELDS:
        message = MSG_WEAVE_TIME_PREFIX + field + MSG_WEAVE_TIME_COMMA
        _expect(parser, ",", rule, message)
        value = parser.take()
        if _kind(value) == "unverified_number":
            _unknown(parser, MSG_WEAVE_TIME_SOURCE, value)
        elif _kind(value) not in NUMBER_KINDS:
            _reject(parser, value, rule,
                    MSG_WEAVE_TIME_PREFIX + field + MSG_WEAVE_TIME_NEED)
        unit = parser.take()
        if _text(unit) not in _units("time_units", TIME_UNITS):
            _report(parser, unit, rule, MSG_WEAVE_TIME_UNIT)
    if angle:
        _expect(parser, ",", rule, MSG_WEAVE_ANGLE_COMMA)
        value = parser.take()
        if _kind(value) == "unverified_number":
            _unknown(parser, MSG_WEAVE_ANGLE_SOURCE, value)
        elif _kind(value) not in NUMBER_KINDS:
            _reject(parser, value, rule, MSG_WEAVE_ANGLE_NEED)
        _expect(parser, "DEG", rule, MSG_WEAVE_ANGLE_DEG)
    _expect(parser, "]", rule, MSG_WEAVE_LIST_RBRACKET)
    return None


def _token_ids(token):
    """token 的 ``token_ids``（原文拿它和 ``(111,)`` 比）。"""
    ids = getattr(token, "token_ids", None)
    if ids is None:
        return ()
    try:
        return tuple(ids)
    except Exception:
        return ()


# ---------------------------------------------------------------- 力控
def force_statement(parser):
    """原文第 430 行：``FORCE CTRL …`` / ``END CONDITION`` / ``AUTO TUNING`` / ``GET``。"""
    head = parser.take()
    if _word(head) == "FORCE":
        sub = parser.take()
        if _word(sub) == "CTRL":
            return _force_control(parser, sub)
        return _force_tail(parser, _word(sub), sub)
    return _force_tail(parser, _word(head), head)


def _force_control(parser, token):
    """``FORCE CTRL[…]`` 那一支（原文第 434–464 行）。"""
    rule = RULE_FORCE
    _expect(parser, "[", rule, MSG_FORCE_CTRL_LBRACKET)
    value = parser.peek()
    if _kind(value) == "integer":
        _recover(parser, rule, 0, 32767)
    elif _word(value) == "R":
        with _recover_block(parser):
            _motion_direct_reference(parser, "R", rule)
    elif _word(value) == "...":
        parser.take()
        _unknown(parser, MSG_FORCE_PLACEHOLDER, value)
    else:
        _unknown(parser, MSG_FORCE_FIRST_VALUE, value)
    _skip_force_tokens(parser, rule)
    _expect(parser, "]", rule, MSG_FORCE_CTRL_RBRACKET)
    if _text(parser.peek()) == ":":
        parser.take()
    _expect(parser, "ERRORLBL", rule, MSG_FORCE_NEED_ERRORLBL)
    _expect(parser, "[", rule, MSG_FORCE_ERRORLBL_LBRACKET)
    _index_group_selector(parser, rule)
    with _recover_block(parser):
        _common_index_value(parser, rule)
    if _kind(parser.peek()) == "annotation" or _text(parser.peek()) == ":":
        _report(parser, parser.peek(), rule, MSG_FORCE_ERRORLBL_ANNOTATION)
    _expect(parser, "]", rule, MSG_FORCE_ERRORLBL_RBRACKET)
    _unknown(parser, MSG_FORCE_TAIL, token)
    return _finish(parser)


def _force_tail(parser, name, token):
    """``END CONDITION`` / ``TORQUE ERROR`` / ``AUTO TUNING`` / ``GET …`` 那几支。"""
    if name in ("END", "TORQUE"):
        if _word(parser.peek()) in ("CONDITION", "ERROR"):
            name = name + " " + _word(parser.take())
    if name in FORCE_HEAD_WORDS:
        rule = RULE_FORCE_STATES
        state = parser.peek()
        if _word(state) not in ON_OFF:
            _report(parser, state, rule, MSG_FORCE_STATE)
        else:
            parser.take()
        _emit_warning(parser, MSG_FORCE_NON_MODE1, rule, token)
        return _finish(parser)
    rule = RULE_FORCE
    if name == "AUTO":
        _expect(parser, "TUNING", rule, MSG_FORCE_NEED_TUNING)
        state = parser.peek()
        if _word(state) not in ON_OFF:
            _report(parser, state, rule, MSG_FORCE_TUNING_STATE)
        else:
            parser.take()
        return _finish(parser)
    if name == "GET":
        _expect(parser, "DIAGNOSIS", rule, MSG_FORCE_NEED_DIAGNOSIS)
        _expect(parser, "DATA", rule, MSG_FORCE_NEED_DATA)
    return _finish(parser)


class _recover_block(object):
    """原文 ``with self.recover():``：块里抛 ``_Stop`` 就吞掉，接着往下走。"""

    def __init__(self, parser):
        self.parser = parser

    def __enter__(self):
        return self.parser

    def __exit__(self, kind, value, trace):
        return kind is not None and issubclass(kind, _Stop)


def _recover(parser, rule, minimum, maximum):
    """原文 ``application_integer(rule, minimum, maximum)`` 的短路版。"""
    with _recover_block(parser):
        application_integer(parser, rule, minimum, maximum)
    return None


def _motion_direct_reference(parser, word, rule):
    """原文 ``motion_direct_reference(...)``（力控那一支只要读一个编号）。"""
    token = parser.peek()
    if token is not None and _kind(token) == "unverified_number":
        _unknown(parser, MSG_FORCE_PLACEHOLDER, token)
    parser.take()
    return token


def _skip_force_tokens(parser, rule):
    """原文第 449–452 行：``]`` 之前那段「跳读区」。"""
    guard = 0
    while parser.more() and not _at(parser, "]") and guard < 512:
        token = parser.take()
        guard += 1
        if _kind(token) in SENSOR_SKIP_KINDS or _unverified(token):
            continue
        _unknown(parser, MSG_FORCE_SKIP_BOUNDARY, token)
    return None


# ---------------------------------------------------------------- 接近觉
def sensor_statement(parser):
    """原文第 484 行：``SENSOR`` 的连接、开关、搜索/偏移和 ``LBL``。"""
    head = parser.take()
    if _word(head) == "SENSOR" and _word(parser.peek()) in SENSOR_ACTIONS:
        parser.take()
        return _finish_with(parser, RULE_SENSOR_CONNECTION)
    if _word(head) == "SENSOR" and _word(parser.peek()) in SENSOR_SWITCHES:
        rule = RULE_SENSOR_SWITCH
        action = parser.take()
        if _word(action) == "ON" and _at(parser, "["):
            _expect(parser, "[", rule, MSG_SENSOR_ON_LBRACKET)
            count = 4
            if _word(action) == "ON":
                with _recover_block(parser):
                    _tracking_value(parser, RULE_SENSOR_INDEX)
                if _at(parser, "]"):
                    parser.take()
                    _emit_warning(parser, MSG_SENSOR_MODE1_ON, rule, head)
                    return _finish_with(parser, rule)
                separator = parser.take()
                if _kind(separator) == "end":
                    _reject(parser, separator, rule, MSG_SENSOR_ON_THREE)
                if _text(separator) != ",":
                    _unknown(parser, MSG_SENSOR_FIRST_SEP, separator)
                count = 3
            for index in range(count):
                value = parser.take()
                if _kind(value) == "end":
                    _reject(parser, value, rule, MSG_SENSOR_STATE_COUNT)
                if _kind(value) in SENSOR_SKIP_KINDS or _unverified(value):
                    _unknown(parser, MSG_SENSOR_STATE_BOUNDARY, value)
                if _kind(value) != "integer":
                    _unknown(parser, MSG_SENSOR_STATE_INTEGER, value)
                if index + 1 < count:
                    _expect(parser, ",", rule, MSG_SENSOR_STATE_COMMA)
            _expect(parser, "]", rule, MSG_SENSOR_STATE_RBRACKET)
        else:
            _emit_warning(parser, MSG_SENSOR_MODE1_OFF, rule, head)
        return _finish_with(parser, rule)

    rule = RULE_SENSOR_INDEX
    target = parser.take()
    if _word(target) not in SENSOR_TARGETS:
        _unknown(parser, MSG_SENSOR_TARGET_COVERED, target)
    action = parser.take()
    if _word(action) == "START":
        _expect(parser, "PR", rule, MSG_SENSOR_NEED_PR)
        _expect(parser, "[", rule, MSG_SENSOR_PR_LBRACKET)
        with _recover_block(parser):
            _tracking_value(parser, RULE_SENSOR_INDEX)
        _expect(parser, "]", rule, MSG_SENSOR_PR_RBRACKET)
    elif _word(action) in SENSOR_SAMPLE_ACTIONS and _word(target) != "OFFSET":
        _expect(parser, "[", rule, MSG_SENSOR_SAMPLE_LBRACKET)
        with _recover_block(parser):
            _tracking_value(parser, RULE_SENSOR_INDEX)
        _expect(parser, "]", rule, MSG_SENSOR_SAMPLE_RBRACKET)
    elif _word(action) != "END":
        _unknown(parser, MSG_SENSOR_SUB_NOT_PROPAGATED, action)
    if _word(parser.peek()) == "LBL":
        parser.take()
        _expect(parser, "[", rule, MSG_SENSOR_LBL_LBRACKET)
        _index_group_selector(parser, rule)
        with _recover_block(parser):
            _common_index_value(parser, rule)
        if _kind(parser.peek()) == "annotation" or _text(parser.peek()) == ":":
            _report(parser, parser.peek(), rule, MSG_SENSOR_LBL_ANNOTATION)
        _expect(parser, "]", rule, MSG_SENSOR_LBL_RBRACKET)
    _emit_warning(parser, MSG_SENSOR_MODE1_CONFIG, rule, head)
    return _finish_with(parser, rule)


def _finish_with(parser, rule):
    """原文 ``finish(rule, True, strict=True)``。"""
    return _finish(parser)


# ---------------------------------------------------------------- 点焊
def spot_statement(parser):
    """原文第 558 行：``SPOT[E=…]`` 那一条设备参数语句。"""
    head = parser.take()
    rule = RULE_SPOT_EQUIPMENT
    _expect(parser, "[", rule, MSG_SPOT_LBRACKET)
    guard = 0
    while parser.more() and not _at(parser, "]") and guard < 512:
        field = parser.take()
        guard += 1
        name = _word(field)
        if name == "E":
            value_rule = RULE_SPOT_FIELDS
            if _text(parser.peek()) == "=":
                parser.take()
            else:
                _unknown(parser, NOTE_SPOT_FIELD, parser.peek())
            application_integer(parser, value_rule, 0)
        elif name == "BU":
            spot_buckling_value(parser, field)
        elif name == "S":
            spot_scalar_value(parser, field, "data")
        elif name == "TD":
            spot_scalar_value(parser, field, "delay")
        else:
            _unknown(parser, NOTE_SPOT_FIELD, field)
        if _text(parser.peek()) == ",":
            parser.take()
    _expect(parser, "]", rule, MSG_SPOT_RBRACKET)
    return _finish(parser)


def spot_buckling_value(parser, field, rule=RULE_SPOT_BUCKLING):
    """原文第 620 行：``BU`` 那一段（命名 / 旧写法两种外形）。"""
    current_form = "named" if _word(field) == "BU" else "legacy"
    if _word(field) != "BU":
        _unknown(parser, NOTE_SPOT_FIELD, field)
    if current_form == "named":
        spot_pair_value(parser, "buckling", rule)
    return None


def spot_pair_value(parser, family, rule):
    """原文第 634 行：一对或单个点焊值。"""
    pair = _text(parser.peek()) == "("
    if pair:
        parser.take()
    spot_scalar_value(parser, rule, family)
    if pair:
        _expect(parser, ",", rule, MSG_SPOT_PAIR_COMMA)
        spot_scalar_value(parser, rule, family)
        _expect(parser, ")", rule, MSG_SPOT_PAIR_RPAREN)
    return None


def spot_scalar_value(parser, rule, family):
    """原文第 643 行：点焊的一个标量值（``*`` / ``H`` / ``L`` / ``M`` 那几种）。"""
    value = parser.peek()
    word = _word(value)
    if family in ("buckling", "pressure"):
        if word == family or (family == "buckling" and word in ("O", "*")):
            parser.take()
            return None
    if family == "data" or word == "R":
        parser.take()
        if _unverified(parser.peek()):
            _unknown(parser, NOTE_SPOT_FIELD, parser.peek())
        return None
    if word in ("*", "H", "L", "M"):
        parser.take()
        _unknown(parser, NOTE_SPOT_FIELD, value)
        return None
    parser.take()
    if _unverified(value):
        _unknown(parser, NOTE_SPOT_FIELD, value)
    return None


def spot_antic_value(parser, rule=RULE_SPOT_ANTIC):
    """原文第 676 行：``SPOT`` 的提前量一项。"""
    if _text(parser.peek()) == "=":
        parser.take()
        with _recover_block(parser):
            application_integer(parser, rule, 0)
        return None
    if _text(parser.peek()) == "(":
        parser.take()
    else:
        _unknown(parser, NOTE_SPOT_FIELD, parser.peek())
        return None
    for wanted in ("B", "="):
        if _text(parser.peek()) == wanted:
            parser.take()
        else:
            _unknown(parser, NOTE_SPOT_FIELD, parser.peek())
    return None


# ---------------------------------------------------------------- 跑一条语句
def _bodies():
    """语句头 → 管它那一支（给 ``DISPATCH`` 与自检看）。"""
    return {
        "GUN": gun,
        "PRESS": press,
        "WEAVE": weave_statement,
        "FORCE": force_statement,
        "SENSOR": sensor_statement,
        "SPOT": spot_statement,
    }


DISPATCH = _bodies()

#: 语句头，按字母序（``DISPATCH`` 的键）。
DISPATCH_HEADS = tuple(sorted(DISPATCH))

#: 原文 ``press`` 的语句头在调用方就已经吃掉，其余四支自己 ``take``。
HEAD_TAKEN_BY_CALLER = ("PRESS",)


def _run(tokens):
    """一条语句过一遍分发；返回解析器（``problems`` / ``unknowns`` 都在它身上）。"""
    parser = _Parser(tokens)
    try:
        head = _word(parser.peek())
        body = DISPATCH.get(head)
        if body is not None:
            if head in HEAD_TAKEN_BY_CALLER:
                parser.take()
            body(parser)
    except _Stop:
        pass
    return parser


def statement_problems(tokens):
    """一条语句 → 若干 ``PanelProblem``（和面板同一个形）。"""
    if not tokens:
        return []
    return list(_run(tokens).problems)


def _body_statements(content):
    """``/MN``…``/POS`` 之间的每条语句（借 ``asbncontrols`` 那份切法）。"""
    return asbncontrols.body_statements(content)


def problems(content):
    """整份程序 → 若干 ``PanelProblem``（``validator`` 走这一条）。"""
    items = []
    for tokens in _body_statements(content):
        items.extend(statement_problems(tokens))
    return items


# ---------------------------------------------------------------- 对象外壳
class EquipmentParser(object):
    """原文 ``EquipmentParser`` 的复刻：把 17 个方法挂回一个对象上。"""

    #: 原文这一支管的那一块。
    KIND = "equipment"

    #: 面板上那一列的说明。
    DOC = "枪、压力、摆焊、力控和点焊。"

    def __init__(self, parser=None):
        self.parser = parser if parser is not None else _Parser(())

    def _call(self, function, *args, **kwargs):
        result = function(self.parser, *args, **kwargs)
        return result

    def special_motion_io_list(self, rule=RULE_SPECIAL_IO):
        return self._call(special_motion_io_list, rule)

    def special_motion_statement(self, rule=RULE_SPECIAL_MOTION):
        return self._call(special_motion_statement, rule)

    def parameter_value(self, rule_id):
        return self._call(parameter_value, rule_id)

    def parameter_pair(self, rule_id):
        return self._call(parameter_pair, rule_id)

    def gun(self):
        return self._call(gun)

    def press(self):
        return self._call(press)

    def press_finish(self, rule, head):
        return self._call(press_finish, rule, head)

    def weave_statement(self):
        return self._call(weave_statement)

    def weave_parameters(self, angle=False):
        return self._call(weave_parameters, angle)

    def force_statement(self):
        return self._call(force_statement)

    def sensor_statement(self):
        return self._call(sensor_statement)

    def spot_statement(self):
        return self._call(spot_statement)

    def spot_buckling_value(self, field, rule=RULE_SPOT_BUCKLING):
        return self._call(spot_buckling_value, field, rule)

    def spot_pair_value(self, family, rule):
        return self._call(spot_pair_value, family, rule)

    def spot_scalar_value(self, rule, family):
        return self._call(spot_scalar_value, rule, family)

    def spot_antic_value(self, rule=RULE_SPOT_ANTIC):
        return self._call(spot_antic_value, rule)

    #: 挂回对象上的方法名（自检对着原文的 16 个方法数）。
    method_names = tuple(METHOD_LINES)
    method_body_keys = tuple(sorted(DISPATCH))


#: 复刻这一层对外给的名字。
__all__ = (
    "CODE_OBJECTS",
    "DISPATCH",
    "DISPATCH_HEADS",
    "EquipmentParser",
    "HEADS",
    "MESSAGES_UNPINNED",
    "METHOD_BYTES",
    "METHOD_INSTRUCTIONS",
    "METHOD_LINES",
    "NARROWED",
    "ORIGINAL_DOCSTRING",
    "ORIGINAL_PATH",
    "PYC_BYTES",
    "PYC_MAGIC",
    "PYTHON",
    "problems",
    "statement_problems",
)
