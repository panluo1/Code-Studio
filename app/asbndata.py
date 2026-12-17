# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/data.py`` 的复刻：帧、数据、标定、宏和辅助指令。

原文这份文件 52,072 字节、30 个代码对象：

* 模块体 92 字节，文档串是「帧、数据、标定、宏和辅助指令。」；
* ``DataParser`` 在第 18 行，类体 198 字节，身上挂着 28 个方法；
* 28 个方法合计 22,222 字节，名字、行号和字节数逐条记在 ``METHOD_SIZES``。

原文模块体只认 14 个名字：

``__doc__``、``decimal``、``Decimal``、``struct``、``models``、``_integer``、
``rules``、``CALIBRATION_EMPTY_HEADS``、``CALIBRATION_END_HEADS``、
``CALIBRATION_START_HEADS``、``FRAME_REFERENCE_HEADS``、``GROUP_NAMES``、
``rule_data``、``DataParser``。

也就是说：五张头词表不是这份文件自己写的，是从 ``rules`` 里 import 进来的
（``asbnrules`` 那层已经搬过，五张表都在）；``rule_data`` 还是 PENDING
（``NOT_REPRODUCED``）。原文的常量池里能直接看到的只有这几样：

* ``from decimal import Decimal``（浮点按十进制文本解析，不走二进制浮点）；
* ``from .models import _integer``（数字文本 → 整数，正负号自己认）；
* ``struct``（浮点按 float32 打包，``struct.calcsize('f')`` 是 4 字节）；
* 43 个规则号、169 句中文话术、几张限制数（``2147483647``、``32767``、
  ``127``、``300``、``30``、``100``、``8``、``32``、``3``、``4``）。

**这一层的形状**：28 个方法各自从「已经吃掉的头词」往后读一条语句余下的
部分；读到不合形的地方就报一句原文的话术、并带上那个分支的规则号；读到
「词法/编码还没覆盖」的地方只在 ``unknowns`` 里记一条旁注，不往面板上写。
``DataParser`` 原文**没有基类**（类体代码里只有 ``__name__`` / ``__module__`` /
``__qualname__`` 和 28 个方法名），所以复刻也不给它基类，游标放在
``self.parser`` 里。

**推断的部分**（原文是 CPython 3.12 字节码，本地没有 3.12 的反编译器）：
每个方法内部的分支顺序是按常量池顺序、局部变量表（记在 ``VARNAMES``）和它
那句中文话术倒推的；头词到方法的对应（``DISPATCH``）按原文里出现过的字面量
摆；拼出来的话术按常量池里的碎片原位拼。哪些地方还原不到位的，逐条记在
``NARROWED`` 里，连为什么。
"""

import decimal
import struct
from decimal import Decimal

import asbnlexer
import asbnmodels as models
import asbnrules as rules
from asbnapplications import STATEMENT_END, PanelProblem, _Parser, _Stop
from asbnmodels import _integer

# ---------------------------------------------------------------- 原文的形状
ORIGINAL_MODULE = "app/core/asbn/data.py"
ORIGINAL_BYTES = 52072
ORIGINAL_CODE_OBJECTS = 30
ORIGINAL_MODULE_BYTECODE = 92
ORIGINAL_DOCSTRING = "帧、数据、标定、宏和辅助指令。"
ORIGINAL_CLASS = "DataParser"
ORIGINAL_CLASS_LINE = 18
ORIGINAL_CLASS_BYTECODE = 198
ORIGINAL_METHODS = 28
ORIGINAL_METHOD_BYTECODE = 22222
ORIGINAL_RULES = 43
ORIGINAL_MESSAGES = 169
ORIGINAL_NAME_COUNT = 14
ORIGINAL_NAMES = (
    "__doc__", "decimal", "Decimal", "struct", "models", "_integer", "rules",
    "CALIBRATION_EMPTY_HEADS", "CALIBRATION_END_HEADS",
    "CALIBRATION_START_HEADS", "FRAME_REFERENCE_HEADS", "GROUP_NAMES",
    "rule_data", "DataParser",
)
ORIGINAL_IMPORTS = ("decimal", "struct", "models", "_integer", "rules", "rule_data")

#: 原文从 ``rules`` 那层拿过来的五张头词表（这里照原名摆着，值来自 asbnrules）。
CALIBRATION_EMPTY_HEADS = rules.CALIBRATION_EMPTY_HEADS
CALIBRATION_END_HEADS = rules.CALIBRATION_END_HEADS
CALIBRATION_START_HEADS = rules.CALIBRATION_START_HEADS
FRAME_REFERENCE_HEADS = rules.FRAME_REFERENCE_HEADS
GROUP_NAMES = rules.GROUP_NAMES

# ---------------------------------------------------------------- 限制数
INT32_MAX = 2147483647
REGISTER_MAX = 32767          # 16 位寄存器上限
PL_VALUE_MAX = 127            # PL 三项值里直接整数的上限
PL_ITEMS = 3                  # PL 方括号来源固定三项
DETECTION_ITEMS = 4           # 检测记录固定四项
DIAG_SECONDS_MAX = 300        # 诊断记录秒值上限
MACRO_ARGUMENT_MAX = 30       # 宏参数上限
OVERRIDE_PERCENT_MAX = 100    # OVERRIDE 直接倍率上限
GROUP_INDEX_MAX = 8           # 附加运动组编号上限
MESSAGE_SOURCE_BYTES = 32     # MESSAGE 只编码前 32 个源字节
FLOAT32_BYTES = struct.calcsize("f")
FLOAT32_MAX = decimal.Decimal("3.4028234663852886e38")
ASCII_MAX = 127

# ---------------------------------------------------------------- 43 个规则号
RULE_CONTROL_NO_PARAMETER = "control.no_parameter"
RULE_CONTROL_LOCK_TARGETS = "control.lock_targets"
RULE_PL_SOURCES = "pallet.pl_sources"
RULE_PL_ASSIGNMENT = "pallet.pl_assignment"
RULE_PALLETIZING_ENTRY = "pallet.palletizing_entry"
RULE_DIAG_RECORD_VALUES = "diagnostic.record_values"
RULE_DIAG_RECORD_STATEMENT = "diagnostic.record_statement"
RULE_CALIBRATION_FLOAT_ARRAY = "frame.calibration_float_array"
RULE_DETECTION_INTEGER_RECORD = "frame.detection_integer_record"
RULE_CALIBRATION_START = "frame.calibration_start"
RULE_CALIBRATION_EMPTY = "frame.calibration_empty"
RULE_CALIBRATION_END = "frame.calibration_end"
RULE_DETECT_VISION = "frame.detect_vision"
RULE_DETECT_JOINT = "frame.detect_joint"
RULE_DETECT_POINT_CIRCLE = "frame.detect_point_circle"
RULE_FRAME_NUMBER = "frame.number_assignment"
RULE_FRAME_MOTION_GROUP = "frame.motion_group"
RULE_SKIP_STATEMENT = "condition.skip_statement"
RULE_MESSAGE_RAW_LINE = "message.raw_line_structure"
RULE_MESSAGE_SOURCE_BYTES = "message.source_byte_boundary"
RULE_SPEED_JOINT_STRUCTURE = "speed.joint_limit_structure"
RULE_SPEED_LINEAR_STRUCTURE = "speed.linear_limit_structure"
RULE_SPEED_LIMIT_EXPRESSION = "speed.limit_expression"
RULE_ZONE_VALUE = "region.zone_value"
RULE_ZONE_TWO_BYTE = "region.two_byte_encoding"
RULE_ZONE_PAIR = "region.pair_structure"
RULE_ZONE_SINGLE = "region.single_structure"
RULE_ZONE_DEVICE_NAME = "region.device_name_mapping"
RULE_ZONE_MN_DISPATCH = "region.mn_dispatch"
RULE_DATA_TYPED_ASSIGNMENT = "data.typed_result_assignment"
RULE_DATA_ENCODED_INDEX = "data.encoded_reference_index"
RULE_UALM_INDEX = "alarm.ualm_index"
RULE_OFFSET_CONDITION = "offset.condition_sources"
RULE_MACRO_NUMBERED = "macro.numbered_invocation"
RULE_MACRO_ARGUMENTS = "macro.arguments"
RULE_MACRO_QUOTED_TEXT = "macro.quoted_text"
RULE_PAYLOAD_COMBINED_INDEX = "payload.combined_index"
RULE_PAYLOAD_MOTION_GROUPS = "payload.motion_groups"
RULE_OVERRIDE_LITERAL = "override.literal_percentage"
RULE_OVERRIDE_REGISTER = "override.register_index"
RULE_FRAME_DATA_ASSIGNMENT = "frame.data_assignment"
RULE_COLLISION_DETECT = "collision.detect_switch"
RULE_COLLISION_GUARD = "collision.guard_index"

RULE_IDS = (
    RULE_CONTROL_NO_PARAMETER, RULE_CONTROL_LOCK_TARGETS,
    RULE_PL_SOURCES, RULE_PL_ASSIGNMENT, RULE_PALLETIZING_ENTRY,
    RULE_DIAG_RECORD_VALUES, RULE_DIAG_RECORD_STATEMENT,
    RULE_CALIBRATION_FLOAT_ARRAY, RULE_DETECTION_INTEGER_RECORD,
    RULE_CALIBRATION_START, RULE_CALIBRATION_EMPTY, RULE_CALIBRATION_END,
    RULE_DETECT_VISION, RULE_DETECT_JOINT, RULE_DETECT_POINT_CIRCLE,
    RULE_FRAME_NUMBER, RULE_FRAME_MOTION_GROUP, RULE_SKIP_STATEMENT,
    RULE_MESSAGE_RAW_LINE, RULE_MESSAGE_SOURCE_BYTES,
    RULE_SPEED_JOINT_STRUCTURE, RULE_SPEED_LINEAR_STRUCTURE,
    RULE_SPEED_LIMIT_EXPRESSION, RULE_ZONE_VALUE, RULE_ZONE_TWO_BYTE,
    RULE_ZONE_PAIR, RULE_ZONE_SINGLE, RULE_ZONE_DEVICE_NAME,
    RULE_ZONE_MN_DISPATCH, RULE_DATA_TYPED_ASSIGNMENT,
    RULE_DATA_ENCODED_INDEX, RULE_UALM_INDEX, RULE_OFFSET_CONDITION,
    RULE_MACRO_NUMBERED, RULE_MACRO_ARGUMENTS, RULE_MACRO_QUOTED_TEXT,
    RULE_PAYLOAD_COMBINED_INDEX, RULE_PAYLOAD_MOTION_GROUPS,
    RULE_OVERRIDE_LITERAL, RULE_OVERRIDE_REGISTER,
    RULE_FRAME_DATA_ASSIGNMENT, RULE_COLLISION_DETECT, RULE_COLLISION_GUARD,
)

# ---------------------------------------------------------------- 169 句话术
# 控制指令
M_CONTROL_OBJECTS = "LOCK/UNLOCK 需要 PR/PREG 或 VR/VREG 对象名。"
M_CONTROL_PLACEHOLDER = "控制指令占位的设备语义仍需确认。"
# PL 来源与赋值
M_PL_SOURCE_DYNAMIC = "该 PL 来源的动态名称或源编码尚未覆盖。"
M_PL_SOURCE_NEEDS = "PL 来源需要 PL[...] 或三项方括号值。"
M_PL_REGISTER = "PL 三项值的 R 编号、运行值及注释保存仍需设备确认。"
M_PL_INTEGER_SOURCE = "该 PL 整数的源编码尚未覆盖。"
M_PL_INTEGER_LIMIT = "PL 三项值的直接整数不能超过 127。"
M_PL_RANGE_LIMIT = "PL 范围的第二个整数不能超过 127。"
M_PL_RANGE_TYPE = "PL 范围第二字段的类型未被原入口校验，实际编码仍需确认。"
M_PL_TRIPLE_SOURCE = "该 PL 三项值的源词法尚未覆盖。"
M_PL_EACH_ITEM = "PL 每项需要不大于127的整数、星号或直接 R 引用。"
M_PL_THREE_ITEMS = "PL 方括号来源固定需要三项，中间以逗号分隔。"
M_PL_RBRACKET = "PL 三项来源缺少右方括号 ]，或有多余项。"
M_PL_EQUALS = "PL 赋值目标后缺少等号 =。"
M_PL_CONTENT = "PL 的码垛数据、寄存器值和实际设备内容仍需确认。"
# PALLETIZING
M_PALLETIZING_DYNAMIC = "PALLETIZING 的动态或非ASCII动作名及源模式仍需确认。"
M_PALLETIZING_ACTIONS = "PALLETIZING 需要 B_、BX_、E_、EX_ 或 END_ 动作编号。"
M_PALLETIZING_SOURCE = "PALLETIZING 编号的源编码尚未覆盖。"
M_PALLETIZING_NUMBER = "PALLETIZING 动作后需要直接整数编号。"
M_PALLETIZING_BYTE = "PALLETIZING 按编号低字节查找设备PLCG应用，应用是否存在仍需配置确认。"
# 诊断记录
M_DIAG_REGISTER16 = "诊断记录寄存器编号按16位编码，实际容量与运行值仍需设备确认。"
M_DIAG_PLACEHOLDER = "诊断记录占位参数的实际值仍需确认。"
M_DIAG_DYNAMIC = "诊断记录参数的动态名称或源数值编码尚未覆盖。"
M_DIAG_SECONDS_PAYLOAD = "诊断记录秒值的数值载荷和范围仍需确认。"
M_DIAG_LIMIT_HEAD = "诊断记录的"
M_DIAG_SECONDS_LABEL = "秒值"
M_DIAG_INTEGER_LABEL = "直接整数参数"
M_DIAG_LIMIT_MIDDLE = "不能超过 "
M_DIAG_LIMIT_END = "。"
M_DIAG_SECONDS_LIMIT = "诊断记录的秒值不能超过 300。"
M_DIAG_ARGUMENT_KINDS = ("诊断记录需要直接整数、R/AR直接编号或占位；"
                         "秒值另接受浮点数。")
M_DIAG_LBRACKET = "诊断记录参数缺少左方括号 [。"
M_DIAG_COMMA = "诊断记录的参数之间缺少逗号。"
M_DIAG_THIRD = "DIAG_REC 需要第三个参数。"
M_DIAG_RBRACKET = "诊断记录缺少右方括号 ]，或参数数量不正确。"
M_DIAG_DEVICE = "诊断记录的设备对象、记录过程和执行效果仍需设备确认。"
# 标定
M_CALIB_INTEGER_SOURCE = "该标定参数的源数值编码尚未覆盖。"
M_CALIB_INTEGER_PLACEHOLDER = "该标定参数的占位值仍需设备确认。"
M_CALIB_INTEGER_KIND = "该标定参数需要直接整数。"
M_CALIB_FLOAT_LPAREN = "标定数值数组缺少左圆括号 (。"
M_CALIB_FLOAT_HEAD = "该标定数组需要 "
M_CALIB_FLOAT_TAIL = " 项，以逗号分隔。"
M_CALIB_FLOAT_SOURCE = "该标定浮点数的源编码尚未覆盖。"
M_CALIB_FLOAT_KIND = ("标定数组需要浮点类型的数值，例如 1.0；"
                      "此处不接受整数、引用或正号。")
M_CALIB_FLOAT_PAYLOAD = "该标定浮点数的数值载荷仍需确认。"
M_CALIB_FLOAT32 = "该标定浮点数的float32编码仍需确认。"
M_CALIB_FLOAT_RPAREN = "标定数组缺少右圆括号 )，或参数数量不正确。"
M_DETECTION_LPAREN = "检测记录缺少左圆括号 (。"
M_DETECTION_ITEMS = "检测记录固定需要四项整数，以逗号分隔。"
M_DETECTION_RPAREN = "检测记录缺少右圆括号 )，或有多余项。"
M_DETECTION_RECORD = "检测记录的编号截断和实际保存值仍需设备确认。"
M_CALIBRATION_LBRACKET = "标定或检测指令缺少左方括号 [。"
M_CALIBRATION_NAME = "标定结束方式缺少名称或占位。"
M_CALIBRATION_RBRACKET = "标定或检测指令缺少右方括号 ]，或有多余内容。"
M_AXIS_AFTER_JOINT = "DETECT_JOINT 编号后需要 AXIS。"
M_AXIS_LPAREN = "AXIS 参数缺少左圆括号 (。"
M_AXIS_COMMA = "AXIS 编号后缺少逗号。"
M_AXIS_DIRECTION = "AXIS 方向只接受正号、负号或占位。"
M_AXIS_DIRECTION_PLACEHOLDER = "AXIS 方向占位仍需设备确认。"
M_AXIS_RPAREN = "AXIS 方向后缺少右圆括号 )。"
M_DETECT_METHOD_NAME = "点或圆检测缺少坐标方式名称。"
M_DETECT_LBRACKET = "检测坐标方式后缺少左方括号 [。"
M_DETECT_AXIS_NAME = "检测坐标方式缺少轴名称。"
M_DETECT_RBRACKET = "检测轴后缺少右方括号 ]。"
M_CALIBRATION_DEVICE = "标定或检测指令的设备支持、编号容量和执行结果仍需配置确认。"
# 帧编号与运动组
M_GROUP_RBRACKET = "运动组选取缺少右方括号 ]。"
M_GROUP_EMPTY = "运动组选取不能为空。"
M_GROUP_FORM = "该运动组选取形式尚未恢复。"
M_GROUP_LIMIT = "附加运动组编号不能超过 8。"
M_GROUP_ZERO = "运动组编号 0 的内部槽位与设备含义尚未确认。"
M_GROUP_EXTENDED = "该运动组选取的扩展形式尚未恢复。"
M_GROUP_MEMBERS = "运动组选取只接受已确认的组名、整数和逗号。"
M_GROUP_DEVICE = "实际运动组是否存在仍需设备配置确认。"
M_NO_EQUALS = " 后缺少等号 =。"
M_NUMBER_REGISTER = "编号寄存器的运行值仍需设备确认。"
M_NUMBER_FORM = "该编号的占位或数值形式仍需确认。"
M_NUMBER_EXTENDED = "该编号来源的扩展形式尚未恢复。"
M_NUMBER_KINDS = "编号右侧需要整数或已覆盖的 R/AR 来源，不接受浮点、负号和 ON/OFF。"
M_NUMBER_CONFIG = "坐标系或工具的最大编号来自设备配置，当前只检查写法。"
# SKIP
M_SKIP_CONDITION = "SKIP CONDITION 缺少条件。"
M_SKIP_PARENTHESES = "SKIP CONDITION 的括号条件尚未恢复。"
M_SKIP_COLON = "该条件中的附加冒号消费路径尚未完整恢复。"
# MESSAGE
M_MESSAGE_LBRACKET = "MESSAGE 后缺少左方括号 [ 和消息正文。"
M_MESSAGE_RAW_LINE = "MESSAGE 的消息正文须在同一物理行以右方括号 ] 结束。"
M_MESSAGE_BYTES = "MESSAGE 只编码前 32 个源字节，超长内容会被截断。"
M_MESSAGE_SOURCE = "MESSAGE 的长度按源文件字节计算；中文编码和显示效果仍需构建确认。"
M_MESSAGE_BOUNDARY = "MESSAGE 的完整 LS 换行边界与设备效果仍需构建确认。"
# 速度限制
M_SPEED_GROUP_MEANING = "该线性速度组选取的设备含义仍需确认。"
M_SPEED_EQUALS = "速度限制目标后缺少等号 =。"
M_SPEED_DEVICE = "速度限制的实际数值范围和运动组配置仍需设备确认。"
# 区域
M_ZONE_PAYLOAD = "该区域载荷的源编码及词法切片尚未确认。"
M_ZONE_INTEGER_SOURCE = "该区域数值的源整数编码尚未覆盖。"
M_ZONE_TWO_BYTE = ("该区域数值沿两字节编码，不使用普通引用的32767上限；"
                   "设备含义仍需确认。")
M_ZONE_LBRACKET = "区域 R 值缺少左方括号 [。"
M_ZONE_SUBSCRIPT = "该区域 R 下标的占位或源数值编码仍需确认。"
M_ZONE_SUBSCRIPT_KINDS = "区域 R 下标只接受直接整数或占位，不接受再次间接、分量或运动组。"
M_ZONE_SUBSCRIPT_BYTES = "区域 R 下标沿专用两字节编码，其设备含义仍需确认。"
M_ZONE_RBRACKET = "区域 R 值缺少右方括号 ]。"
M_ZONE_REGISTER = "区域 R 值取决于寄存器运行值。"
M_ZONE_ENTRY = "原区域入口未编码此载荷，实际构建效果仍需确认。"
M_ZONE_OPEN = "区域指令后缺少左方括号 [。"
M_ZONE_NAME_SOURCE = "该区域名称的源编码及词法切片尚未确认。"
M_ZONE_NAME_MEANING = "区域名称按原文首字符匹配，是否存在和启用仍需设备区域表确认。"
M_ZONE_DESCRIPTOR = "该区域描述符未进入名称映射分支，设备含义仍需确认。"
M_ZONE_COLON = "区域名称后缺少冒号 :。"
M_ZONE_COMMA = "区域值后需要逗号 , 或右方括号 ]。"
M_ZONE_CLOSE = "区域值后缺少右方括号 ]，不能追加运算式或其他参数。"
M_ZONE_DEVICE = "区域控制依赖设备配置和实际区域值，当前只确认局部结构。"
# 数据
M_DATA_LBRACKET = "数据引用缺少左方括号 [。"
M_DATA_RBRACKET = "数据编号缺少右方括号 ]，不接受组选择、注释或分量。"
M_DATA_INDIRECT_LBRACKET = "数据间接编号缺少左方括号 [。"
M_DATA_INDIRECT_SOURCE = "数据间接编号的源数值编码尚未覆盖。"
M_DATA_INDIRECT_KINDS = "数据间接编号只接受 R/AR 的直接整数或占位下标。"
M_DATA_INDIRECT_CLOSE = "数据间接编号需要右方括号 ]，不能添加注释或再次间接。"
M_DATA_INDIRECT_REGISTER = "数据间接编号的寄存器实际值仍需设备确认。"
M_DATA_NEGATIVE_SOURCE = "数据负数编号的源数值类型尚未覆盖。"
M_DATA_NEGATIVE_TOKEN = "该数据编号的负号分支只接受浮点 token，不能使用裸负整数。"
M_DATA_FLOAT_PAYLOAD = "数据浮点编号的数值载荷和两字节编码仍需确认。"
M_DATA_SOURCE = "数据编号的源数值切片和编码尚未覆盖。"
M_DATA_KINDS = "数据编号需要整数、浮点、占位或已覆盖的 R/AR 间接编号。"
M_DATA_TWO_BYTE = "数据编号采用专用两字节编码，实际结果仍需官方确认。"
M_VR_EQUALS = "VR 结果赋值缺少等号 =。"
M_VR_SOURCE = "结果来源需要 VR 数据引用。"
M_VR_FIELD = "VR 结果引用后需要点号和结果字段。"
M_VR_FIELD_PENDING = "该 VR 结果字段尚未恢复，暂不能完整检查。"
M_VR_TARGET_HEAD = " 结果需要 "
M_VR_TARGET_TAIL = " 赋值目标。"
M_VR_DEVICE = "VR 结果字段、数据容量与最终值类型仍需设备配置确认。"
# 比较值、报警、偏移条件
M_COMPARISON_EXTRA = "单个比较值后有多余内容，不能使用分量或普通运算式。"
M_COMPARISON_CONSTANT = "该比较常量的占位值或源数值编码仍需确认。"
M_UALM_DEVICE = "用户报警编号是否存在及报警内容仍需设备配置确认。"
M_OFFSET_PLACEHOLDER = "偏移条件的占位来源仍需设备确认。"
M_OFFSET_KINDS = "偏移条件需要 PR 整体引用或省略号占位。"
M_OFFSET_DEVICE = "偏移引用和坐标/工具编号的设备容量、内容仍需确认。"
# 宏
M_MACRO_SOURCE = "该宏编号的源数值切片和编码尚未覆盖。"
M_MACRO_NUMBER = "MACRO_ 后需要直接整数编号。"
M_MACRO_REGISTRY = "宏编号按字节编码，是否注册及其实际执行目标仍需设备宏表确认。"
M_MACRO_MARKER = "编号宏的首段标记未被原解析器校验，实际调用含义仍需确认。"
M_MACRO_RPAREN = "宏参数段缺少结束右括号 )。"
M_MACRO_QUOTE = "宏文本参数需要单引号，不能使用双引号。"
M_MACRO_STRING_BOUNDARY = "宏字符串的跨行或缺引号边界暂未完整覆盖。"
M_MACRO_STRING_ENCODING = "宏字符串的源字节编码与设备编码仍需确认。"
M_MACRO_NUMBER_SOURCE = "宏数值参数的完整词法及编码尚未覆盖。"
M_MACRO_CONSTANT = "宏常量参数需要数值或 CONSTANT；括号内不能使用表达式或引用。"
M_MACRO_CONSTANT_PAYLOAD = "CONSTANT 参数的实际零值编码和设备含义仍需确认。"
M_MACRO_FLOAT_PAYLOAD = "宏浮点参数的数值载荷仍需确认。"
M_MACRO_PAREN_CLOSE = "括号常量需要右括号 )，不能添加运算式。"
M_MACRO_EMPTY_SLOT = "原宏解析器会计入这个空参数槽位，传递含义仍需官方确认。"
M_MACRO_ALLOWED = ("宏参数需要数值、括号常量、R/AR 整体引用或单引号文本；"
                   "负数需写成独立括号常量。")
M_MACRO_SEPARATOR = "宏参数后需要逗号或结束右括号 )。"
M_MACRO_LIMIT = "宏参数超过 30 项：ASBN 此处输出超限信息，但完整构建结果仍需官方确认。"
M_MACRO_LIMIT_COUNT = "超限分支的参数字节计数和后续游标尚未完整恢复。"
# PAYLOAD / OVERRIDE
M_PAYLOAD_LBRACKET = "PAYLOAD 后缺少左方括号 [。"
M_PAYLOAD_RBRACKET = "PAYLOAD 编号后需要右方括号 ]，不能添加运算式或逗号。"
M_PAYLOAD_DEVICE = "PAYLOAD 负载编号是否可用及负载数据仍需设备配置确认。"
M_OVERRIDE_EQUALS = "OVERRIDE 后缺少等号 =。"
M_OVERRIDE_REGISTER = "OVERRIDE 寄存器的实际倍率仍需运行时确认。"
M_OVERRIDE_PLACEHOLDER = "OVERRIDE 的占位语义仍需确认。"
M_OVERRIDE_SOURCE = "该 OVERRIDE 值的整数词法与编码仍需确认。"
M_OVERRIDE_RANGE = "OVERRIDE 的直接倍率需要 0～100 的整数。"
M_OVERRIDE_PERCENT = "OVERRIDE 的直接倍率后缺少百分号 %。"
# 帧数据赋值与碰撞
M_FRAME_REFERENCE_EQUALS = " 引用后缺少等号 =。"
M_FRAME_REFERENCE_DEVICE = "该坐标系、工具或过程数据及运动组仍需设备配置确认。"
M_COL_DETECT = "COL DETECT 后需要 ON 或 OFF。"
M_COL_GUARD_SEGMENT = "COL GUARD 缺少其首段分隔内容。"
M_COL_GUARD_MEANING = "该 COL GUARD 首段分隔形式的设备含义仍需确认。"
M_COL_GUARD_DEFAULT = "COL GUARD 的省略值走默认编码，实际含义仍需确认。"
M_COL_MACRO = "该 COL 模式或宏暂未覆盖。"
M_COL_MODE = "COL 后需要已覆盖的 DETECT 或 GUARD 模式。"
M_COL_DEVICE = "碰撞检测的支持、阈值与运动组仍需设备配置确认。"

_MESSAGES_CONTROL = (M_CONTROL_OBJECTS, M_CONTROL_PLACEHOLDER)
_MESSAGES_PL = (
    M_PL_SOURCE_DYNAMIC, M_PL_SOURCE_NEEDS, M_PL_REGISTER, M_PL_INTEGER_SOURCE,
    M_PL_INTEGER_LIMIT, M_PL_RANGE_LIMIT, M_PL_RANGE_TYPE, M_PL_TRIPLE_SOURCE,
    M_PL_EACH_ITEM, M_PL_THREE_ITEMS, M_PL_RBRACKET, M_PL_EQUALS, M_PL_CONTENT,
)
_MESSAGES_PALLETIZING = (
    M_PALLETIZING_DYNAMIC, M_PALLETIZING_ACTIONS, M_PALLETIZING_SOURCE,
    M_PALLETIZING_NUMBER, M_PALLETIZING_BYTE,
)
_MESSAGES_DIAGNOSTIC = (
    M_DIAG_REGISTER16, M_DIAG_PLACEHOLDER, M_DIAG_DYNAMIC,
    M_DIAG_SECONDS_PAYLOAD, M_DIAG_LIMIT_HEAD, M_DIAG_SECONDS_LABEL,
    M_DIAG_INTEGER_LABEL, M_DIAG_LIMIT_MIDDLE, M_DIAG_SECONDS_LIMIT,
    M_DIAG_ARGUMENT_KINDS, M_DIAG_LBRACKET, M_DIAG_COMMA, M_DIAG_THIRD,
    M_DIAG_RBRACKET, M_DIAG_DEVICE,
)
_MESSAGES_CALIBRATION = (
    M_CALIB_INTEGER_SOURCE, M_CALIB_INTEGER_PLACEHOLDER, M_CALIB_INTEGER_KIND,
    M_CALIB_FLOAT_LPAREN, M_CALIB_FLOAT_HEAD, M_CALIB_FLOAT_TAIL,
    M_CALIB_FLOAT_SOURCE, M_CALIB_FLOAT_KIND, M_CALIB_FLOAT_PAYLOAD,
    M_CALIB_FLOAT32, M_CALIB_FLOAT_RPAREN, M_DETECTION_LPAREN,
    M_DETECTION_ITEMS, M_DETECTION_RPAREN, M_DETECTION_RECORD,
    M_CALIBRATION_LBRACKET, M_CALIBRATION_NAME, M_CALIBRATION_RBRACKET,
    M_AXIS_AFTER_JOINT, M_AXIS_LPAREN, M_AXIS_COMMA, M_AXIS_DIRECTION,
    M_AXIS_DIRECTION_PLACEHOLDER, M_AXIS_RPAREN, M_DETECT_METHOD_NAME,
    M_DETECT_LBRACKET, M_DETECT_AXIS_NAME, M_DETECT_RBRACKET,
    M_CALIBRATION_DEVICE,
)
_MESSAGES_FRAME = (
    M_GROUP_RBRACKET, M_GROUP_EMPTY, M_GROUP_FORM, M_GROUP_LIMIT,
    M_GROUP_ZERO, M_GROUP_EXTENDED, M_GROUP_MEMBERS, M_GROUP_DEVICE,
    M_NO_EQUALS, M_NUMBER_REGISTER, M_NUMBER_FORM, M_NUMBER_EXTENDED,
    M_NUMBER_KINDS, M_NUMBER_CONFIG,
)
_MESSAGES_SKIP = (M_SKIP_CONDITION, M_SKIP_PARENTHESES, M_SKIP_COLON)
_MESSAGES_MESSAGE = (
    M_MESSAGE_LBRACKET, M_MESSAGE_RAW_LINE, M_MESSAGE_BYTES,
    M_MESSAGE_SOURCE, M_MESSAGE_BOUNDARY,
)
_MESSAGES_SPEED = (M_SPEED_GROUP_MEANING, M_SPEED_EQUALS, M_SPEED_DEVICE)
_MESSAGES_ZONE = (
    M_ZONE_PAYLOAD, M_ZONE_INTEGER_SOURCE, M_ZONE_TWO_BYTE, M_ZONE_LBRACKET,
    M_ZONE_SUBSCRIPT, M_ZONE_SUBSCRIPT_KINDS, M_ZONE_SUBSCRIPT_BYTES,
    M_ZONE_RBRACKET, M_ZONE_REGISTER, M_ZONE_ENTRY, M_ZONE_OPEN,
    M_ZONE_NAME_SOURCE, M_ZONE_NAME_MEANING, M_ZONE_DESCRIPTOR, M_ZONE_COLON,
    M_ZONE_COMMA, M_ZONE_CLOSE, M_ZONE_DEVICE,
)
_MESSAGES_DATA = (
    M_DATA_LBRACKET, M_DATA_RBRACKET, M_DATA_INDIRECT_LBRACKET,
    M_DATA_INDIRECT_SOURCE, M_DATA_INDIRECT_KINDS, M_DATA_INDIRECT_CLOSE,
    M_DATA_INDIRECT_REGISTER, M_DATA_NEGATIVE_SOURCE, M_DATA_NEGATIVE_TOKEN,
    M_DATA_FLOAT_PAYLOAD, M_DATA_SOURCE, M_DATA_KINDS, M_DATA_TWO_BYTE,
)
_MESSAGES_VR = (
    M_VR_EQUALS, M_VR_SOURCE, M_VR_FIELD, M_VR_FIELD_PENDING,
    M_VR_TARGET_HEAD, M_VR_TARGET_TAIL, M_VR_DEVICE,
)
_MESSAGES_COMPARISON = (M_COMPARISON_EXTRA, M_COMPARISON_CONSTANT)
_MESSAGES_ALARM = (M_UALM_DEVICE,)
_MESSAGES_OFFSET = (
    M_OFFSET_PLACEHOLDER, M_OFFSET_KINDS, M_OFFSET_DEVICE,
)
_MESSAGES_MACRO = (
    M_MACRO_SOURCE, M_MACRO_NUMBER, M_MACRO_REGISTRY, M_MACRO_MARKER,
    M_MACRO_RPAREN, M_MACRO_QUOTE, M_MACRO_STRING_BOUNDARY,
    M_MACRO_STRING_ENCODING, M_MACRO_NUMBER_SOURCE, M_MACRO_CONSTANT,
    M_MACRO_CONSTANT_PAYLOAD, M_MACRO_FLOAT_PAYLOAD, M_MACRO_PAREN_CLOSE,
    M_MACRO_EMPTY_SLOT, M_MACRO_ALLOWED, M_MACRO_SEPARATOR, M_MACRO_LIMIT,
    M_MACRO_LIMIT_COUNT,
)
_MESSAGES_PAYLOAD = (
    M_PAYLOAD_LBRACKET, M_PAYLOAD_RBRACKET, M_PAYLOAD_DEVICE,
)
_MESSAGES_OVERRIDE = (
    M_OVERRIDE_EQUALS, M_OVERRIDE_REGISTER, M_OVERRIDE_PLACEHOLDER,
    M_OVERRIDE_SOURCE, M_OVERRIDE_RANGE, M_OVERRIDE_PERCENT,
)
_MESSAGES_COLLISION = (
    M_COL_DETECT, M_COL_GUARD_SEGMENT, M_COL_GUARD_MEANING,
    M_COL_GUARD_DEFAULT, M_COL_MACRO, M_COL_MODE, M_COL_DEVICE,
)
_MESSAGES_FRAME_DATA = (M_FRAME_REFERENCE_EQUALS, M_FRAME_REFERENCE_DEVICE)

#: 原文那 169 句中文话术，按方法分组的顺序。（拼出来的那几句按碎片留着。）
MESSAGES = (
    _MESSAGES_CONTROL + _MESSAGES_PL + _MESSAGES_PALLETIZING
    + _MESSAGES_DIAGNOSTIC + _MESSAGES_CALIBRATION + _MESSAGES_FRAME
    + _MESSAGES_SKIP + _MESSAGES_MESSAGE + _MESSAGES_SPEED
    + _MESSAGES_ZONE + _MESSAGES_DATA + _MESSAGES_VR
    + _MESSAGES_COMPARISON + _MESSAGES_ALARM + _MESSAGES_OFFSET
    + _MESSAGES_MACRO + _MESSAGES_PAYLOAD + _MESSAGES_OVERRIDE
    + _MESSAGES_COLLISION + _MESSAGES_FRAME_DATA
)

# ---------------------------------------------------------------- 方法表
METHOD_SIZES = (
    ("control_statement", 19, 370),
    ("pl_source", 32, 1426),
    ("pl_assignment", 72, 314),
    ("palletizing_statement", 83, 732),
    ("diagnostic_record_value", 102, 1232),
    ("diagnostic_record_statement", 136, 676),
    ("calibration_integer", 154, 382),
    ("calibration_float_array", 164, 712),
    ("detection_integer_record", 184, 502),
    ("calibration_bracket", 200, 334),
    ("calibration_statement", 212, 2120),
    ("frame_number", 270, 1564),
    ("skip_condition", 316, 684),
    ("message_statement", 339, 618),
    ("speed_limit_statement", 357, 550),
    ("zone_value", 375, 878),
    ("zone_statement", 403, 776),
    ("data_encoded_index", 431, 114),
    ("data_encoded_value", 437, 1236),
    ("typed_data_assignment", 469, 780),
    ("comparison_value", 492, 674),
    ("user_alarm", 509, 128),
    ("offset_condition_statement", 515, 606),
    ("macro_numbered", 532, 2360),
    ("payload_statement", 599, 370),
    ("override_statement", 611, 800),
    ("frame_data_assignment", 635, 294),
    ("collision_statement", 644, 990),
)
METHOD_NAMES = tuple(name for name, _, _ in METHOD_SIZES)

#: 每个方法的局部变量表（原文 ``co_varnames``），用来核对分支顺序。
VARNAMES = {
    "control_statement": ("self", "head", "rule", "target"),
    "pl_source": ("self", "rule", "position", "value", "second"),
    "pl_assignment": ("self", "rule", "head"),
    "palletizing_statement": ("self", "rule", "head", "selector", "number"),
    "diagnostic_record_value": ("self", "seconds", "rule", "value", "maximum",
                                "scalar"),
    "diagnostic_record_statement": ("self", "rule", "head"),
    "calibration_integer": ("self", "rule", "placeholder", "value"),
    "calibration_float_array": ("self", "count", "rule", "position", "value"),
    "detection_integer_record": ("self", "rule", "position"),
    "calibration_bracket": ("self", "rule", "method"),
    "calibration_statement": ("self", "head", "rule", "count", "_"),
    "frame_number": ("self", "head", "rule", "opening", "close", "groups",
                     "group", "value"),
    "skip_condition": ("self", "rule", "tokens", "normalized", "depth", "i",
                       "token"),
    "message_statement": ("self", "head", "rule", "raw", "trimmed", "body"),
    "speed_limit_statement": ("self", "head", "rule", "opening", "separator"),
    "zone_value": ("self", "rule", "value", "number"),
    "zone_statement": ("self", "head", "rule", "descriptor", "separator"),
    "data_encoded_index": ("self", "rule"),
    "data_encoded_value": ("self", "rule", "value", "index", "negative"),
    "typed_data_assignment": ("self", "separator", "rule", "target", "field",
                              "spec"),
    "comparison_value": ("self", "tokens", "rule", "references", "head",
                         "payload"),
    "user_alarm": ("self", "rule", "head"),
    "offset_condition_statement": ("self", "head", "rule", "frame"),
    "macro_numbered": ("self", "rule", "head", "number", "marker", "count",
                       "value", "parenthesized", "separator"),
    "payload_statement": ("self", "rule", "head"),
    "override_statement": ("self", "head", "rule", "value"),
    "frame_data_assignment": ("self", "head", "rule"),
    "collision_statement": ("self", "head", "qualifier", "rule", "value",
                            "marker", "has_group"),
}

#: 原文里当「对象/目标名」用的那几个词（话术里点名的就是这四个）。
CONTROL_TARGETS = ("PR", "PREG", "VR", "VREG")
#: PALLETIZING 认的动作前缀（话术里点名的五个）。
PALLETIZING_ACTIONS = ("B_", "BX_", "E_", "EX_", "END_")
#: 帧引用里能当右值来源的词。
NUMBER_SOURCES = ("R", "AR", "CONSTANT")
#: 宏参数括号里允许的东西。
MACRO_BARE = ("CONSTANT",)


# ---------------------------------------------------------------- 小工具
def _placeholder(token):
    """``...`` 那个占位；原文的 ``placeholder`` 分支。"""
    return token is not None and token.text == "..."


def _number(token):
    """token 是个数字（整数或浮点）就返回它，否则 None。"""
    if token is None:
        return None
    kind = getattr(token, "kind", "")
    if kind in ("integer", "float"):
        try:
            return _integer(token)
        except (AttributeError, TypeError, ValueError):
            return None
    return None


def _float_number(token):
    if token is None or getattr(token, "kind", "") != "float":
        return None
    try:
        return decimal.Decimal(token.text)
    except (ArithmeticError, ValueError):
        return None


def _limit_notice(label, maximum):
    """拼出「诊断记录的 X 不能超过 N。」——原文常量池里就是三段加一个数。"""
    return M_DIAG_LIMIT_HEAD + label + M_DIAG_LIMIT_MIDDLE + str(maximum) + M_DIAG_LIMIT_END


def _skip_line_number(parser):
    """跳过 LS 行首那个「行号 : 」，复刻的 token 流里它确实在。"""
    seen = 0
    while seen < 2 and parser.more():
        token = parser.peek()
        if seen == 0 and getattr(token, "kind", "") == "integer":
            parser.take()
            seen = 1
            continue
        if seen == 1 and token is not None and token.text == ":":
            parser.take()
            seen = 2
            continue
        break
    return seen


def _take_group(parser, rule, open_text, close_text, open_message,
                close_message, members_message):
    """读一个 ``[ ... ]``：缺左括号、缺右括号、成员不合形各报一句原文话术。"""
    if not parser.at(open_text):
        parser.report("error", open_message, rule)
        return ()
    parser.take()
    items = []
    while parser.more() and not parser.at(close_text):
        token = parser.take()
        if token is None:
            break
        if token.text == STATEMENT_END:
            parser.report("error", members_message, rule, token)
            return tuple(items)
        if token.text == ",":
            continue
        items.append(token)
    if not parser.at(close_text):
        parser.report("error", close_message, rule)
        return tuple(items)
    parser.take()
    return tuple(items)


def _unwrap_register(parser, rule, message, allow_placeholder=True):
    """读一个 ``R[...]`` / ``AR[...]`` 来源；编号本身的编码还没覆盖。"""
    word = parser.word()
    if word in ("R", "AR"):
        parser.take()
        if not parser.at("["):
            parser.report("error", message, rule)
            return word
        parser.take()
        inner = 0
        while parser.more() and not parser.at("]"):
            token = parser.peek()
            if _placeholder(token) and allow_placeholder:
                parser.take()
                inner += 1
                continue
            if _number(token) is None:
                parser.report("error", message, rule)
                parser.take()
                break
            parser.take()
            inner += 1
        if parser.at("]"):
            parser.take()
        else:
            parser.report("error", message, rule)
        if not inner:
            parser.report("error", message, rule)
        return word
    return None


# ---------------------------------------------------------------- 28 个方法
def control_statement(parser):
    """原文行 19（370 字节）：``LOCK`` / ``UNLOCK`` 的对象选择。"""
    rule = RULE_CONTROL_NO_PARAMETER
    head = parser.word()
    if head not in ("LOCK", "UNLOCK"):
        return None
    parser.take()
    if parser.at_end():
        parser.take()
        parser.unknown(M_CONTROL_PLACEHOLDER)
        return rule
    if _placeholder(parser.peek()):
        parser.take()
        parser.unknown(M_CONTROL_PLACEHOLDER)
        return rule
    rule = RULE_CONTROL_LOCK_TARGETS
    target = parser.peek()
    name = getattr(target, "text", "").upper()
    if name not in CONTROL_TARGETS:
        parser.report("error", M_CONTROL_OBJECTS, rule, target)
        parser.take()
        return rule
    parser.take()
    _take_group(parser, rule, "[", "]", M_CONTROL_OBJECTS, M_CONTROL_OBJECTS,
                M_CONTROL_OBJECTS)
    while parser.more() and not parser.at_end():
        parser.take()
    return rule


def pl_source(parser):
    """原文行 32（1,426 字节）：``PL[...]`` 那三项来源。"""
    rule = RULE_PL_SOURCES
    position = 0
    if parser.word() == "PL":
        parser.take()
    if parser.at_end():
        parser.report("error", M_PL_SOURCE_NEEDS, rule)
        return rule
    if not parser.at("["):
        token = parser.peek()
        if token is not None and getattr(token, "kind", "") == "identifier":
            parser.unknown(M_PL_SOURCE_DYNAMIC)
        parser.report("error", M_PL_SOURCE_NEEDS, rule, token)
        parser.recover(rule)
        return rule
    parser.take()
    while parser.more() and not parser.at("]"):
        token = parser.peek()
        if token.text == ",":
            parser.take()
            position += 1
            continue
        value = _number(token)
        if value is not None:
            parser.take()
            if value > PL_VALUE_MAX:
                parser.report("error",
                              M_PL_RANGE_LIMIT if position else M_PL_INTEGER_LIMIT,
                              rule, token)
            else:
                parser.unknown(M_PL_INTEGER_SOURCE)
            if position == 1:
                parser.unknown(M_PL_RANGE_TYPE)
            if 0 < position and value > PL_VALUE_MAX:
                pass
            continue
        if getattr(token, "text", "") == "*":
            parser.take()
            parser.unknown(M_PL_TRIPLE_SOURCE)
            continue
        if _placeholder(token):
            parser.take()
            parser.unknown(M_PL_TRIPLE_SOURCE)
            continue
        if _unwrap_register(parser, rule, M_PL_EACH_ITEM):
            parser.unknown(M_PL_REGISTER)
            continue
        parser.report("error", M_PL_EACH_ITEM, rule, token)
        parser.take()
    if not parser.at("]"):
        parser.report("error", M_PL_RBRACKET, rule)
        return rule
    parser.take()
    if position + 1 < PL_ITEMS:
        parser.report("error", M_PL_THREE_ITEMS, rule)
    return rule


def pl_assignment(parser):
    """原文行 72（314 字节）：``PL = ...`` 的赋值目标。"""
    rule = RULE_PL_ASSIGNMENT
    head = parser.word()
    if head == "PL":
        parser.take()
    if parser.at("="):
        parser.take()
    else:
        parser.report("error", M_PL_EQUALS, rule)
        return rule
    parser.unknown(M_PL_CONTENT)
    while parser.more() and not parser.at_end():
        parser.take()
    return RULE_PL_SOURCES


def pl_statement(parser):
    """``PL`` 开头到底是来源还是赋值：看头词后面是 ``[`` 还是 ``=``。"""
    tokens = parser.tokens
    index = parser.index
    for offset in range(index, min(index + 4, len(tokens))):
        text = getattr(tokens[offset], "text", "")
        if text == "=":
            return pl_assignment(parser)
        if text == "[":
            return pl_source(parser)
        if text.upper() not in ("PL",):
            break
    return pl_source(parser)


def palletizing_statement(parser):
    """原文行 83（732 字节）：``PALLETIZING`` 后面的动作与编号。"""
    rule = RULE_PALLETIZING_ENTRY
    head = parser.word()
    if head == "PALLETIZING":
        parser.take()
    selector = parser.peek()
    word = getattr(selector, "text", "")
    if selector is None:
        parser.report("error", M_PALLETIZING_ACTIONS, rule)
        return rule
    if getattr(selector, "kind", "") not in ("identifier", "keyword"):
        parser.unknown(M_PALLETIZING_DYNAMIC)
        parser.report("error", M_PALLETIZING_ACTIONS, rule, selector)
        parser.take()
        return rule
    if not word.upper().startswith(PALLETIZING_ACTIONS):
        parser.report("error", M_PALLETIZING_ACTIONS, rule, selector)
        parser.take()
        return rule
    parser.take()
    if parser.at("-"):
        parser.take()
        parser.unknown(M_PALLETIZING_SOURCE)
    number = parser.peek()
    value = _number(number)
    if value is None:
        parser.report("error", M_PALLETIZING_NUMBER, rule, number)
        if number is not None:
            parser.take()
        return rule
    parser.take()
    parser.unknown(M_PALLETIZING_BYTE)
    return rule


def diagnostic_record_value(parser, seconds=False):
    """原文行 102（1,232 字节）：诊断记录的一个参数。

    局部变量 ``seconds rule value maximum scalar``：``seconds`` 说这一位是不是
    那个「秒值」，``scalar`` 说这一位能不能当单个数。
    """
    rule = RULE_DIAG_RECORD_VALUES
    maximum = DIAG_SECONDS_MAX if seconds else INT32_MAX
    value = parser.peek()
    if value is None or parser.at_end():
        parser.report("error", M_DIAG_ARGUMENT_KINDS, rule)
        return rule
    if _placeholder(value):
        parser.take()
        parser.unknown(M_DIAG_PLACEHOLDER)
        return rule
    if _unwrap_register(parser, rule, M_DIAG_ARGUMENT_KINDS):
        parser.unknown(M_DIAG_REGISTER16)
        return rule
    number = _number(value)
    if number is not None:
        parser.take()
        if number > maximum:
            label = M_DIAG_SECONDS_LABEL if seconds else M_DIAG_INTEGER_LABEL
            parser.report("error", _limit_notice(label, maximum), rule, value)
        return rule
    decimal_value = _float_number(value)
    if decimal_value is not None:
        if not seconds:
            parser.report("error", M_DIAG_ARGUMENT_KINDS, rule, value)
            parser.take()
            return rule
        parser.take()
        parser.unknown(M_DIAG_SECONDS_PAYLOAD)
        if decimal_value > DIAG_SECONDS_MAX:
            parser.report("error", M_DIAG_SECONDS_LIMIT, rule, value)
        return rule
    parser.unknown(M_DIAG_DYNAMIC)
    parser.report("error", M_DIAG_ARGUMENT_KINDS, rule, value)
    parser.take()
    return rule


def diagnostic_record_statement(parser):
    """原文行 136（676 字节）：``DIAG_END`` / ``DIAG_REC_SEC`` / ``DIAG_REC``。"""
    rule = RULE_DIAG_RECORD_STATEMENT
    head = parser.word()
    if head not in ("DIAG_REC", "DIAG_REC_SEC", "DIAG_END"):
        return None
    parser.take()
    if not parser.at("["):
        parser.report("error", M_DIAG_LBRACKET, rule)
        parser.recover(rule)
        return rule
    parser.take()
    count = 0
    while parser.more() and not parser.at("]"):
        if parser.at(","):
            parser.take()
            continue
        if count:
            if not parser.at(",") and not parser.at_end():
                pass
            if parser.index and getattr(parser.tokens[parser.index - 1], "text",
                                        "") != ",":
                parser.report("error", M_DIAG_COMMA, rule)
        diagnostic_record_value(parser, seconds=(count == 1))
        count += 1
        if parser.at_end():
            break
        if parser.at(","):
            parser.take()
            continue
        if parser.at("]"):
            break
        parser.report("error", M_DIAG_COMMA, rule)
        parser.take()
    if head == "DIAG_REC" and count < 3:
        parser.report("error", M_DIAG_THIRD, rule)
    if not parser.at("]"):
        parser.report("error", M_DIAG_RBRACKET, rule)
    else:
        parser.take()
    parser.unknown(M_DIAG_DEVICE)
    return rule


def calibration_integer(parser):
    """原文行 154（382 字节）：标定的一个直接整数参数。"""
    placeholder = _placeholder(parser.peek())
    if placeholder:
        parser.take()
        parser.unknown(M_CALIB_INTEGER_PLACEHOLDER)
        return None
    token = parser.peek()
    value = _number(token)
    if value is None:
        parser.unknown(M_CALIB_INTEGER_SOURCE)
        parser.report("error", M_CALIB_INTEGER_KIND, RULE_CALIBRATION_START,
                      token)
        if token is not None and not parser.at_end():
            parser.take()
        return RULE_CALIBRATION_START
    if value > INT32_MAX:
        parser.report("error", M_CALIB_INTEGER_KIND, RULE_CALIBRATION_START,
                      token)
    parser.take()
    parser.unknown(M_CALIB_INTEGER_SOURCE)
    return None


def calibration_float_array(parser, count=0):
    """原文行 164（712 字节）：标定的浮点数组 ``(a, b, c)``。"""
    rule = RULE_CALIBRATION_FLOAT_ARRAY
    position = 0
    if not parser.at("("):
        parser.report("error", M_CALIB_FLOAT_LPAREN, rule)
        return rule
    parser.take()
    while parser.more() and not parser.at(")") and not parser.at_end():
        token = parser.peek()
        if token.text == ",":
            parser.take()
            position += 1
            continue
        value = _float_number(token)
        if value is None:
            if token.text == "-":
                parser.take()
                inner = parser.peek()
                if _float_number(inner) is not None:
                    parser.take()
                    parser.unknown(M_CALIB_FLOAT_SOURCE)
                    position += 1
                    continue
            parser.report("error", M_CALIB_FLOAT_KIND, rule, token)
            parser.take()
            continue
        parser.take()
        parser.unknown(M_CALIB_FLOAT_PAYLOAD)
        if value.copy_abs() > FLOAT32_MAX:
            parser.report("error", M_CALIB_FLOAT_KIND, rule, token)
        parser.unknown(M_CALIB_FLOAT32)
        position += 1
    if not parser.at(")"):
        parser.report("error", M_CALIB_FLOAT_RPAREN, rule)
    else:
        parser.take()
    if count and position + 1 != count:
        parser.report("error",
                      M_CALIB_FLOAT_HEAD + str(count) + M_CALIB_FLOAT_TAIL,
                      rule)
    return rule


def detection_integer_record(parser):
    """原文行 184（502 字节）：检测记录固定四项整数。"""
    rule = RULE_DETECTION_INTEGER_RECORD
    if not parser.at("("):
        parser.report("error", M_DETECTION_LPAREN, rule)
        return rule
    parser.take()
    position = 0
    while parser.more() and not parser.at(")") and not parser.at_end():
        token = parser.peek()
        if token.text == ",":
            parser.take()
            continue
        if token.text in ("+", "-"):
            parser.take()
            continue
        if _number(token) is None and not _placeholder(token):
            parser.report("error", M_DETECTION_ITEMS, rule, token)
            parser.take()
            continue
        parser.take()
        position += 1
    if not parser.at(")"):
        parser.report("error", M_DETECTION_RPAREN, rule)
    else:
        parser.take()
    if position < DETECTION_ITEMS:
        parser.report("error", M_DETECTION_ITEMS, rule)
    parser.unknown(M_DETECTION_RECORD)
    return rule


def calibration_bracket(parser, method=None):
    """原文行 200（334 字节）：标定/检测指令后面那个 ``[名称]``。"""
    rule = RULE_CALIBRATION_START if method in CALIBRATION_START_HEADS else \
        RULE_CALIBRATION_END
    if not parser.at("["):
        parser.report("error", M_CALIBRATION_LBRACKET, rule)
        return rule
    parser.take()
    if not parser.more() or parser.at("]"):
        parser.report("error", M_CALIBRATION_NAME, rule)
    else:
        token = parser.peek()
        if _placeholder(token) or getattr(token, "kind", "") in (
                "identifier", "keyword", "integer"):
            parser.take()
        else:
            parser.report("error", M_CALIBRATION_NAME, rule, token)
            parser.take()
    while parser.more() and not parser.at("]") and not parser.at_end():
        parser.take()
    if not parser.at("]"):
        parser.report("error", M_CALIBRATION_RBRACKET, rule)
    else:
        parser.take()
    return rule


def calibration_statement(parser):
    """原文行 212（2,120 字节）：标定与检测指令的总入口。"""
    head = parser.word()
    rule = RULE_CALIBRATION_START
    if head in CALIBRATION_EMPTY_HEADS:
        parser.take()
        rule = RULE_CALIBRATION_EMPTY
        _calibration_tail(parser, rule)
        return rule
    if head in CALIBRATION_START_HEADS:
        parser.take()
        rule = RULE_CALIBRATION_START
        _calibration_tail(parser, rule, named=True)
        return rule
    if head in CALIBRATION_END_HEADS:
        parser.take()
        rule = RULE_CALIBRATION_END
        calibration_bracket(parser, head)
        _calibration_tail(parser, rule)
        return rule
    if head == "DETECT_VISION":
        parser.take()
        rule = RULE_DETECT_VISION
        _calibration_tail(parser, rule)
        parser.unknown(M_CALIBRATION_DEVICE)
        return rule
    if head == "DETECT_JOINT":
        parser.take()
        rule = RULE_DETECT_JOINT
        if not parser.at("["):
            parser.report("error", M_CALIBRATION_LBRACKET, rule)
        else:
            parser.take()
            while parser.more() and not parser.at("]") and not parser.at_end():
                parser.take()
            if parser.at("]"):
                parser.take()
            else:
                parser.report("error", M_CALIBRATION_RBRACKET, rule)
        if parser.word() != "AXIS":
            parser.report("error", M_AXIS_AFTER_JOINT, rule)
        else:
            parser.take()
            if not parser.at("("):
                parser.report("error", M_AXIS_LPAREN, rule)
            else:
                parser.take()
                count = 0
                while parser.more() and not parser.at(")") and not parser.at_end():
                    token = parser.peek()
                    if token.text == ",":
                        parser.take()
                        continue
                    if token.text in ("+", "-"):
                        parser.take()
                        if _number(parser.peek()) is None:
                            parser.report("error", M_AXIS_DIRECTION, rule)
                        else:
                            parser.take()
                        count += 1
                        continue
                    if _placeholder(token):
                        parser.take()
                        parser.unknown(M_AXIS_DIRECTION_PLACEHOLDER)
                        count += 1
                        continue
                    if _number(token) is not None:
                        parser.take()
                        parser.report("error", M_AXIS_COMMA, rule, token)
                        count += 1
                        continue
                    parser.report("error", M_AXIS_DIRECTION, rule, token)
                    parser.take()
                if not parser.at(")"):
                    parser.report("error", M_AXIS_RPAREN, rule)
                else:
                    parser.take()
        parser.unknown(M_CALIBRATION_DEVICE)
        return rule
    if head in ("DETECT_CIRCLE", "DETECT_POINT"):
        parser.take()
        rule = RULE_DETECT_POINT_CIRCLE
        method = parser.peek()
        if method is None or parser.at_end():
            parser.report("error", M_DETECT_METHOD_NAME, rule)
            return rule
        parser.take()
        if not parser.at("["):
            parser.report("error", M_DETECT_LBRACKET, rule)
        else:
            parser.take()
            if not parser.more() or parser.at("]"):
                parser.report("error", M_DETECT_AXIS_NAME, rule)
            else:
                parser.take()
            while parser.more() and not parser.at("]") and not parser.at_end():
                parser.take()
            if not parser.at("]"):
                parser.report("error", M_DETECT_RBRACKET, rule)
            else:
                parser.take()
        parser.unknown(M_CALIBRATION_DEVICE)
        return rule
    return None


def _calibration_tail(parser, rule, named=False):
    """标定指令后面那一串参数（原文每个分支都走一遍）。"""
    while parser.more() and not parser.at_end():
        token = parser.peek()
        if token.text == "[":
            calibration_bracket(parser)
            continue
        if token.text == "(":
            detection_integer_record(parser)
            continue
        if _placeholder(token):
            parser.take()
            parser.unknown(M_CALIB_INTEGER_PLACEHOLDER)
            continue
        if _number(token) is not None:
            calibration_integer(parser)
            continue
        if _unwrap_register(parser, rule, M_NUMBER_KINDS):
            parser.unknown(M_NUMBER_REGISTER)
            continue
        parser.take()
    parser.unknown(M_CALIBRATION_DEVICE)
    return rule


def frame_number(parser):
    """原文行 270（1,564 字节）：``UFRAME`` / ``UTOOL`` 的编号赋值。"""
    head = parser.word()
    if head not in FRAME_REFERENCE_HEADS and head not in ("UFRAME_NUM",
                                                          "UTOOL_NUM"):
        return None
    parser.take()
    rule = RULE_FRAME_NUMBER
    groups = 0
    if parser.at("["):
        rule = RULE_FRAME_MOTION_GROUP
        parser.take()
        group = None
        while parser.more() and not parser.at("]") and not parser.at_end():
            token = parser.peek()
            text = getattr(token, "text", "")
            if text == ",":
                parser.take()
                continue
            if text.upper() in GROUP_NAMES:
                parser.take()
                groups += 1
                continue
            value = _number(token)
            if value is not None:
                parser.take()
                if value == 0:
                    parser.unknown(M_GROUP_ZERO)
                elif value > GROUP_INDEX_MAX:
                    parser.report("error", M_GROUP_LIMIT, rule, token)
                groups += 1
                continue
            if text == "...":
                parser.take()
                parser.unknown(M_GROUP_EXTENDED)
                groups += 1
                continue
            parser.report("error", M_GROUP_MEMBERS, rule, token)
            parser.take()
        if not parser.at("]"):
            parser.report("error", M_GROUP_RBRACKET, rule)
        else:
            parser.take()
        if not groups:
            parser.report("error", M_GROUP_EMPTY, rule)
        parser.unknown(M_GROUP_DEVICE)
        rule = RULE_FRAME_MOTION_GROUP
    if parser.at(":"):
        rule = RULE_FRAME_NUMBER
        parser.take()
    if not parser.at("="):
        parser.report("error", head + M_NO_EQUALS, rule)
        parser.unknown(M_NUMBER_FORM)
        return rule
    parser.take()
    rule = RULE_FRAME_NUMBER
    token = parser.peek()
    if token is None or parser.at_end():
        parser.report("error", M_NUMBER_KINDS, rule)
        return rule
    if _placeholder(token):
        parser.take()
        parser.unknown(M_NUMBER_FORM)
        return rule
    if token.text == "-":
        parser.take()
        if _number(parser.peek()) is not None:
            parser.take()
        parser.report("error", M_NUMBER_KINDS, rule, token)
        return rule
    source = _unwrap_register(parser, rule, M_NUMBER_KINDS)
    if source is not None:
        parser.unknown(M_NUMBER_REGISTER)
        if parser.at_end():
            parser.unknown(M_NUMBER_CONFIG)
        return rule
    if parser.word() in NUMBER_SOURCES:
        parser.take()
        if parser.word() == "CONSTANT" and parser.at("("):
            parser.take()
            while parser.more() and not parser.at(")") and not parser.at_end():
                parser.take()
            if parser.at(")"):
                parser.take()
        parser.unknown(M_NUMBER_REGISTER)
        return rule
    if _number(token) is not None:
        parser.take()
        parser.unknown(M_NUMBER_CONFIG)
        return rule
    parser.report("error", M_NUMBER_KINDS, rule, token)
    parser.take()
    return rule


def skip_condition(parser):
    """原文行 316（684 字节）：``SKIP CONDITION ...``。"""
    rule = RULE_SKIP_STATEMENT
    if parser.word() == "SKIP":
        parser.take()
    if parser.word() == "CONDITION":
        parser.take()
    if parser.at_end():
        parser.report("error", M_SKIP_CONDITION, rule)
        return rule
    tokens = []
    depth = 0
    while parser.more() and not parser.at_end():
        token = parser.take()
        text = getattr(token, "text", "")
        if text == "(":
            depth += 1
            parser.unknown(M_SKIP_PARENTHESES)
        elif text == ")":
            depth -= 1
            if depth < 0:
                parser.report("error", M_SKIP_PARENTHESES, rule, token)
                depth = 0
        elif text == ":":
            parser.unknown(M_SKIP_COLON)
        tokens.append(text)
    if depth:
        parser.report("error", M_SKIP_PARENTHESES, rule)
    if not tokens:
        parser.report("error", M_SKIP_CONDITION, rule)
    return rule


def message_statement(parser):
    """原文行 339（618 字节）：``MESSAGE[正文]``，按源字节计长度。"""
    rule = RULE_MESSAGE_RAW_LINE
    head = parser.word()
    if head == "MESSAGE":
        parser.take()
    if not parser.at("["):
        parser.report("error", M_MESSAGE_LBRACKET, rule)
        return rule
    opening = parser.take()
    body = []
    while parser.more() and not parser.at("]") and not parser.at_end():
        token = parser.take()
        if getattr(token, "line", None) != getattr(opening, "line", None):
            parser.report("error", M_MESSAGE_RAW_LINE, rule, token)
            break
        body.append(getattr(token, "text", ""))
    if parser.at("]"):
        parser.take()
    else:
        parser.report("error", M_MESSAGE_RAW_LINE, rule)
    trimmed = "".join(body).strip()
    if len(trimmed.encode("utf-8")) > MESSAGE_SOURCE_BYTES:
        parser.warn(RULE_MESSAGE_SOURCE_BYTES, M_MESSAGE_BYTES)
    parser.unknown(M_MESSAGE_SOURCE)
    parser.unknown(M_MESSAGE_BOUNDARY)
    return rule


def speed_limit_statement(parser):
    """原文行 357（550 字节）：``JOINT_MAX_SPEED`` 一类速度上限。"""
    head = parser.word()
    if head != "JOINT_MAX_SPEED" and not head.endswith("_MAX_SPEED"):
        return None
    parser.take()
    rule = (RULE_SPEED_JOINT_STRUCTURE if head == "JOINT_MAX_SPEED"
            else RULE_SPEED_LINEAR_STRUCTURE)
    if head != "JOINT_MAX_SPEED":
        parser.unknown(M_SPEED_GROUP_MEANING)
    opening = 0
    while parser.more() and not parser.at_end():
        token = parser.peek()
        if token.text == "[":
            parser.take()
            opening += 1
            parser.unknown(M_SPEED_GROUP_MEANING)
            continue
        if token.text == "]":
            parser.take()
            opening = max(0, opening - 1)
            continue
        if token.text == "=":
            parser.take()
            break
        if token.text == ":":
            parser.take()
            continue
        separator = getattr(token, "text", "")
        if separator and not _number(token) and not _placeholder(token):
            parser.unknown(M_SPEED_LIMIT_EXPRESSION)
        parser.take()
    else:
        parser.report("error", M_SPEED_EQUALS, rule)
        return rule
    if parser.at_end():
        parser.report("error", M_SPEED_EQUALS, rule)
        return rule
    if _unwrap_register(parser, rule, M_SPEED_EQUALS) is not None:
        parser.unknown(M_SPEED_DEVICE)
        return rule
    if _number(parser.peek()) is not None:
        parser.unknown(M_SPEED_DEVICE)
        parser.take()
        return rule
    if _placeholder(parser.peek()):
        parser.take()
        parser.unknown(M_SPEED_DEVICE)
        return rule
    parser.report("error", M_SPEED_EQUALS, rule)
    parser.take()
    return rule


def zone_value(parser):
    """原文行 375（878 字节）：区域指令右边的值（含 ``R[...]``）。"""
    rule = RULE_ZONE_VALUE
    token = parser.peek()
    if token is None or parser.at_end():
        parser.report("error", M_ZONE_PAYLOAD, rule)
        return rule
    if _placeholder(token):
        parser.take()
        parser.unknown(M_ZONE_PAYLOAD)
        return rule
    if _unwrap_register(parser, rule, M_ZONE_PAYLOAD):
        parser.unknown(M_ZONE_REGISTER)
        return rule
    number = _number(token)
    if number is None:
        if getattr(token, "kind", "") == "float":
            parser.take()
            parser.unknown(M_ZONE_PAYLOAD)
            return rule
        parser.report("error", M_ZONE_INTEGER_SOURCE, rule, token)
        parser.take()
        return rule
    parser.take()
    if number > REGISTER_MAX:
        parser.unknown(M_ZONE_TWO_BYTE)
    parser.unknown(M_ZONE_INTEGER_SOURCE)
    return rule


def zone_statement(parser):
    """原文行 403（776 字节）：``A[...]`` / ``Z[...]`` 那类区域控制。"""
    head = parser.word()
    if head not in ("A", "Z"):
        return None
    parser.take()
    rule = RULE_ZONE_PAIR if head == "Z" else RULE_ZONE_SINGLE
    if parser.at("["):
        parser.take()
        descriptor = parser.peek()
        if descriptor is None or parser.at("]"):
            parser.report("error", M_ZONE_NAME_MEANING, rule)
        else:
            if getattr(descriptor, "kind", "") not in (
                    "identifier", "keyword", "integer"):
                parser.unknown(M_ZONE_NAME_SOURCE)
            parser.take()
            parser.unknown(M_ZONE_NAME_MEANING)
        if not parser.at(":"):
            parser.report("error", M_ZONE_COLON, rule)
            parser.unknown(M_ZONE_DESCRIPTOR)
        else:
            parser.take()
            rule = RULE_ZONE_MN_DISPATCH
            zone_value(parser)
            separator = parser.peek()
            while parser.more() and not parser.at_end() and not parser.at("]"):
                if parser.at(","):
                    parser.take()
                    rule = RULE_ZONE_PAIR
                    zone_value(parser)
                    continue
                parser.report("error", M_ZONE_COMMA, rule, parser.peek())
                parser.take()
        if not parser.at("]"):
            parser.report("error", M_ZONE_CLOSE, rule)
        else:
            parser.take()
        parser.unknown(M_ZONE_DEVICE)
        return rule
    parser.report("error", M_ZONE_OPEN, rule)
    parser.unknown(M_ZONE_ENTRY)
    return rule


def data_encoded_index(parser):
    """原文行 431（114 字节）：数据引用后面那个方括号编号。"""
    rule = RULE_DATA_ENCODED_INDEX
    if not parser.at("["):
        parser.report("error", M_DATA_LBRACKET, rule)
        return rule
    parser.take()
    parser.unknown(M_DATA_SOURCE)
    while parser.more() and not parser.at("]") and not parser.at_end():
        token = parser.peek()
        if token.text in (",", ":"):
            parser.report("error", M_DATA_RBRACKET, rule, token)
            parser.take()
            continue
        parser.take()
    if not parser.at("]"):
        parser.report("error", M_DATA_RBRACKET, rule)
        return rule
    parser.take()
    return rule


def data_encoded_value(parser):
    """原文行 437（1,236 字节）：数据编号本身（含 ``R[...]`` 间接）。"""
    rule = RULE_DATA_ENCODED_INDEX
    value = parser.peek()
    if value is None or parser.at_end():
        parser.report("error", M_DATA_KINDS, rule)
        return rule
    if _placeholder(value):
        parser.take()
        parser.unknown(M_DATA_SOURCE)
        return rule
    if value.text == "-":
        parser.take()
        parser.unknown(M_DATA_NEGATIVE_SOURCE)
        inner = parser.peek()
        if _float_number(inner) is not None:
            parser.take()
            parser.unknown(M_DATA_FLOAT_PAYLOAD)
            return rule
        parser.report("error", M_DATA_NEGATIVE_TOKEN, rule, inner)
        if inner is not None:
            parser.take()
        return rule
    word = parser.word()
    if word in ("R", "AR"):
        parser.take()
        if not parser.at("["):
            parser.report("error", M_DATA_INDIRECT_LBRACKET, rule)
            return rule
        parser.take()
        index = parser.peek()
        if _placeholder(index):
            parser.take()
            parser.unknown(M_DATA_INDIRECT_SOURCE)
        elif _number(index) is not None:
            parser.take()
            parser.unknown(M_DATA_INDIRECT_SOURCE)
        else:
            parser.report("error", M_DATA_INDIRECT_KINDS, rule, index)
            if index is not None:
                parser.take()
        if not parser.at("]"):
            parser.report("error", M_DATA_INDIRECT_CLOSE, rule)
        else:
            parser.take()
        parser.unknown(M_DATA_INDIRECT_REGISTER)
        return rule
    number = _number(value)
    if number is not None:
        parser.take()
        parser.unknown(M_DATA_TWO_BYTE if number > REGISTER_MAX else M_DATA_SOURCE)
        return rule
    if _float_number(value) is not None:
        parser.take()
        parser.unknown(M_DATA_FLOAT_PAYLOAD)
        return rule
    parser.report("error", M_DATA_KINDS, rule, value)
    parser.take()
    return rule


def typed_data_assignment(parser):
    """原文行 469（780 字节）：``VR[...].字段 = 目标`` 那种结果赋值。"""
    rule = RULE_DATA_TYPED_ASSIGNMENT
    if parser.word() == "VR":
        parser.take()
    if not parser.at("["):
        parser.report("error", M_VR_SOURCE, rule)
        return rule
    parser.take()
    while parser.more() and not parser.at("]") and not parser.at_end():
        parser.take()
    if not parser.at("]"):
        parser.report("error", M_VR_SOURCE, rule)
        return rule
    parser.take()
    rule = RULE_DATA_ENCODED_INDEX
    field = parser.peek()
    if field is None or field.text != ".":
        parser.report("error", M_VR_FIELD, rule)
        return rule
    parser.take()
    name = parser.peek()
    if name is None or parser.at_end():
        parser.report("error", M_VR_FIELD, rule)
        return rule
    parser.take()
    if getattr(name, "kind", "") not in ("identifier", "keyword"):
        parser.unknown(M_VR_FIELD_PENDING)
    if not parser.at("="):
        parser.report("error", M_VR_EQUALS, rule)
        parser.unknown(M_VR_DEVICE)
        return rule
    parser.take()
    target = parser.peek()
    if target is None or parser.at_end():
        parser.report("error",
                      str(name.text) + M_VR_TARGET_HEAD + "VR" + M_VR_TARGET_TAIL,
                      rule)
        return rule
    if _unwrap_register(parser, rule, M_VR_TARGET_TAIL.strip()) is None:
        value = parser.word()
        if value and value in ("PR", "VR", "R", "AR"):
            parser.take()
            data_encoded_index(parser)
        elif _placeholder(target):
            parser.take()
        else:
            parser.report("error",
                          str(name.text) + M_VR_TARGET_HEAD + "VR" + M_VR_TARGET_TAIL,
                          rule, target)
            parser.take()
    parser.unknown(M_VR_DEVICE)
    return rule


def comparison_value(parser):
    """原文行 492（674 字节）：比较式右侧只许一个值。"""
    tokens = parser.tokens
    rule = None
    head = parser.word()
    if head in ("R", "AR"):
        parser.take()
        if parser.at("["):
            data_encoded_index(parser)
            rule = RULE_DATA_ENCODED_INDEX
    token = parser.peek()
    if token is None or parser.at_end():
        return rule
    if token.text == "-":
        parser.take()
        token = parser.peek()
        if _number(token) is None and _float_number(token) is None:
            parser.report("error", M_COMPARISON_EXTRA, RULE_DATA_KINDS, token)
            return rule
        parser.take()
    elif parser.word() == "CONSTANT":
        parser.take()
        if parser.at("("):
            parser.take()
            inner = parser.peek()
            while parser.more() and not parser.at(")") and not parser.at_end():
                parser.take()
            if parser.at(")"):
                parser.take()
            else:
                parser.report("error", M_COMPARISON_EXTRA, RULE_DATA_KINDS)
            parser.unknown(M_COMPARISON_CONSTANT)
            return rule
        parser.unknown(M_COMPARISON_CONSTANT)
        return rule
    elif _number(token) is not None or _float_number(token) is not None:
        parser.take()
    elif _placeholder(token):
        parser.take()
        parser.unknown(M_COMPARISON_CONSTANT)
        return rule
    payload = parser.peek()
    if payload is not None and not parser.at_end() and not parser.at(")"):
        parser.report("error", M_COMPARISON_EXTRA, RULE_DATA_KINDS, payload)
        while parser.more() and not parser.at_end() and not parser.at(")"):
            parser.take()
    return rule


def user_alarm(parser):
    """原文行 509（128 字节）：``UALM[...]``。"""
    rule = RULE_UALM_INDEX
    head = parser.word()
    if head != "UALM":
        return None
    parser.take()
    if not parser.at("["):
        parser.report("error", M_DATA_LBRACKET, rule)
    else:
        parser.take()
        index = parser.peek()
        if _placeholder(index):
            parser.take()
        elif _number(index) is not None:
            parser.take()
        else:
            parser.report("error", M_DATA_KINDS, rule, index)
            if index is not None:
                parser.take()
        while parser.more() and not parser.at("]") and not parser.at_end():
            parser.take()
        if not parser.at("]"):
            parser.report("error", M_DATA_RBRACKET, rule)
        else:
            parser.take()
    parser.unknown(M_UALM_DEVICE)
    return rule


def offset_condition_statement(parser):
    """原文行 515（606 字节）：``TOOL_OFFSET CONDITION ...``。"""
    rule = RULE_OFFSET_CONDITION
    head = parser.word()
    if head != "TOOL_OFFSET":
        return None
    parser.take()
    if parser.word() == "CONDITION":
        parser.take()
    frame = parser.peek()
    if frame is None or parser.at_end():
        parser.report("error", M_OFFSET_KINDS, rule)
        return rule
    if _placeholder(frame):
        parser.take()
        parser.unknown(M_OFFSET_PLACEHOLDER)
        parser.unknown(M_OFFSET_DEVICE)
        return rule
    if parser.word() == "PR":
        parser.take()
        data_encoded_index(parser)
        parser.unknown(M_OFFSET_DEVICE)
        return rule
    parser.report("error", M_OFFSET_KINDS, rule, frame)
    parser.take()
    while parser.more() and not parser.at_end():
        parser.take()
    parser.unknown(M_OFFSET_DEVICE)
    return rule


def macro_numbered(parser):
    """原文行 532（2,360 字节）：``MACRO_12(...)`` 与它的一串参数。"""
    rule = RULE_MACRO_NUMBERED
    head = parser.word()
    if not head.startswith("MACRO_"):
        return None
    parser.take()
    number = parser.peek()
    value = _number(number)
    if value is None:
        parser.unknown(M_MACRO_SOURCE)
        parser.report("error", M_MACRO_NUMBER, rule, number)
        if number is not None:
            parser.take()
        return rule
    parser.take()
    parser.unknown(M_MACRO_REGISTRY)
    if parser.at(".") or parser.at(":"):
        parser.take()
        parser.unknown(M_MACRO_MARKER)
    if not parser.at("("):
        parser.report("error", M_MACRO_RPAREN, rule)
        return rule
    parser.take()
    rule = RULE_MACRO_ARGUMENTS
    count = 0
    while parser.more() and not parser.at(")") and not parser.at_end():
        token = parser.peek()
        if token.text == ",":
            parser.take()
            continue
        if _placeholder(token):
            parser.take()
            parser.unknown(M_MACRO_EMPTY_SLOT)
            count += 1
            continue
        if getattr(token, "kind", "") == "string" or token.text in ("'", '"'):
            if token.text == '"':
                parser.report("error", M_MACRO_QUOTE, RULE_MACRO_QUOTED_TEXT,
                              token)
                parser.take()
                continue
            parser.take()
            parser.unknown(M_MACRO_STRING_BOUNDARY)
            parser.unknown(M_MACRO_STRING_ENCODING)
            rule = RULE_MACRO_QUOTED_TEXT
            count += 1
            continue
        if token.text == "(":
            parser.take()
            inner = parser.peek()
            if inner is not None and not parser.at(")"):
                parser.take()
                parser.unknown(M_MACRO_CONSTANT_PAYLOAD)
            while parser.more() and not parser.at(")") and not parser.at_end():
                parser.take()
            if parser.at(")"):
                parser.take()
            else:
                parser.report("error", M_MACRO_PAREN_CLOSE, rule)
            count += 1
            continue
        if token.text == "-":
            parser.report("error", M_MACRO_ALLOWED, rule, token)
            parser.take()
            continue
        if _unwrap_register(parser, rule, M_MACRO_ALLOWED) is not None:
            count += 1
            continue
        if parser.word() in MACRO_BARE:
            parser.take()
            parser.unknown(M_MACRO_CONSTANT_PAYLOAD)
            count += 1
            continue
        number_value = _number(token)
        if number_value is not None:
            parser.take()
            parser.unknown(M_MACRO_NUMBER_SOURCE)
            count += 1
            continue
        if _float_number(token) is not None:
            parser.take()
            parser.unknown(M_MACRO_FLOAT_PAYLOAD)
            count += 1
            continue
        parser.report("error", M_MACRO_ALLOWED, rule, token)
        parser.take()
    if not parser.at(")"):
        parser.report("error", M_MACRO_RPAREN, rule)
    else:
        parser.take()
    if count > MACRO_ARGUMENT_MAX:
        parser.report("error", M_MACRO_LIMIT, rule)
        parser.unknown(M_MACRO_LIMIT_COUNT)
    return rule


def payload_statement(parser):
    """原文行 599（370 字节）：``PAYLOAD[...]``。"""
    rule = RULE_PAYLOAD_COMBINED_INDEX
    head = parser.word()
    if head != "PAYLOAD":
        return None
    parser.take()
    if not parser.at("["):
        parser.report("error", M_PAYLOAD_LBRACKET, rule)
        return rule
    parser.take()
    index = parser.peek()
    if _placeholder(index):
        parser.take()
    elif _number(index) is not None:
        parser.take()
    else:
        parser.report("error", M_PAYLOAD_RBRACKET, rule, index)
        if index is not None:
            parser.take()
    while parser.more() and not parser.at("]") and not parser.at_end():
        token = parser.take()
        if token.text == ",":
            rule = RULE_PAYLOAD_MOTION_GROUPS
            parser.unknown(M_PAYLOAD_DEVICE)
            continue
        parser.report("error", M_PAYLOAD_RBRACKET, rule, token)
    if not parser.at("]"):
        parser.report("error", M_PAYLOAD_RBRACKET, rule)
    else:
        parser.take()
    parser.unknown(M_PAYLOAD_DEVICE)
    return rule


def override_statement(parser):
    """原文行 611（800 字节）：``OVERRIDE = 50%`` 或寄存器倍率。"""
    rule = RULE_OVERRIDE_LITERAL
    head = parser.word()
    if head != "OVERRIDE":
        return None
    parser.take()
    if not parser.at("="):
        parser.report("error", M_OVERRIDE_EQUALS, rule)
        return rule
    parser.take()
    value = parser.peek()
    if value is None or parser.at_end():
        parser.report("error", M_OVERRIDE_RANGE, rule)
        return rule
    if _placeholder(value):
        parser.take()
        parser.unknown(M_OVERRIDE_PLACEHOLDER)
        return rule
    if _unwrap_register(parser, rule, M_OVERRIDE_RANGE) is not None:
        rule = RULE_OVERRIDE_REGISTER
        parser.unknown(M_OVERRIDE_REGISTER)
        return rule
    number = _number(value)
    if number is None:
        parser.unknown(M_OVERRIDE_SOURCE)
        parser.report("error", M_OVERRIDE_RANGE, rule, value)
        parser.take()
        return rule
    parser.take()
    if number < 0 or number > OVERRIDE_PERCENT_MAX:
        parser.report("error", M_OVERRIDE_RANGE, rule, value)
    if not parser.at("%"):
        parser.report("error", M_OVERRIDE_PERCENT, rule)
    else:
        parser.take()
    return rule


def frame_data_assignment(parser):
    """原文行 635（294 字节）：``EPC_SCH[...] = PR[...]``。"""
    rule = RULE_FRAME_DATA_ASSIGNMENT
    head = parser.word()
    if head != "EPC_SCH":
        return None
    parser.take()
    if parser.at("["):
        while parser.more() and not parser.at("]") and not parser.at_end():
            parser.take()
        if parser.at("]"):
            parser.take()
        else:
            parser.report("error", head + M_FRAME_REFERENCE_EQUALS, rule)
            return rule
    if not parser.at("="):
        parser.report("error", head + M_FRAME_REFERENCE_EQUALS, rule)
        return rule
    parser.take()
    if parser.word() == "PR":
        parser.take()
        data_encoded_index(parser)
    else:
        while parser.more() and not parser.at_end():
            parser.take()
    parser.unknown(M_FRAME_REFERENCE_DEVICE)
    return rule


def collision_statement(parser):
    """原文行 644（990 字节）：``COL DETECT ON|OFF`` 与 ``COL GUARD``。"""
    rule = RULE_COLLISION_DETECT
    head = parser.word()
    if head != "COL":
        return None
    parser.take()
    qualifier = parser.word()
    if qualifier == "DETECT":
        parser.take()
        marker = parser.word()
        if marker not in ("ON", "OFF"):
            parser.report("error", M_COL_DETECT, rule)
            parser.unknown(M_COL_DEVICE)
            return rule
        parser.take()
        has_group = 0
        while parser.more() and not parser.at_end():
            token = parser.peek()
            if token.text == "[":
                parser.take()
                has_group += 1
                while parser.more() and not parser.at("]") and not parser.at_end():
                    parser.take()
                if parser.at("]"):
                    parser.take()
                continue
            if token.text == ",":
                parser.take()
                continue
            parser.unknown(M_COL_DEVICE)
            parser.take()
        if not has_group:
            parser.unknown(M_COL_DEVICE)
        return rule
    if qualifier == "GUARD":
        parser.take()
        rule = RULE_COLLISION_GUARD
        value = parser.peek()
        if value is None or parser.at_end():
            parser.report("error", M_COL_GUARD_SEGMENT, rule)
            return rule
        if parser.at("="):
            parser.take()
            parser.unknown(M_COL_GUARD_DEFAULT)
            if _number(parser.peek()) is not None:
                parser.take()
            parser.unknown(M_COL_DEVICE)
            return rule
        if parser.at("["):
            parser.take()
            while parser.more() and not parser.at("]") and not parser.at_end():
                parser.take()
            if parser.at("]"):
                parser.take()
            parser.unknown(M_COL_GUARD_MEANING)
            parser.unknown(M_COL_DEVICE)
            return rule
        if _number(value) is not None or _placeholder(value):
            parser.take()
            parser.unknown(M_COL_GUARD_DEFAULT)
            parser.unknown(M_COL_DEVICE)
            return rule
        parser.report("error", M_COL_MODE, rule, value)
        parser.take()
        return rule
    parser.unknown(M_COL_MACRO)
    parser.report("error", M_COL_MODE, rule, parser.peek())
    return rule


# ---------------------------------------------------------------- 分派
#: 头词 → 方法。原文这层没有一张字面量表（分派在上层的 ASBN 内核里），
#: 这里的每一条都能在原文的常量池或 ``rules`` 的头词表里找到依据。
DISPATCH = {
    "LOCK": control_statement,
    "UNLOCK": control_statement,
    "PL": pl_statement,
    "PALLETIZING": palletizing_statement,
    "DIAG_REC": diagnostic_record_statement,
    "DIAG_REC_SEC": diagnostic_record_statement,
    "DIAG_END": diagnostic_record_statement,
    "MESSAGE": message_statement,
    "SKIP": skip_condition,
    "JOINT_MAX_SPEED": speed_limit_statement,
    "LINEAR_MAX_SPEED": speed_limit_statement,
    "UALM": user_alarm,
    "TOOL_OFFSET": offset_condition_statement,
    "PAYLOAD": payload_statement,
    "OVERRIDE": override_statement,
    "COL": collision_statement,
    "VR": typed_data_assignment,
    "A": zone_statement,
    "Z": zone_statement,
    "DETECT_VISION": calibration_statement,
    "DETECT_JOINT": calibration_statement,
    "DETECT_CIRCLE": calibration_statement,
    "EPC_SCH": frame_data_assignment,
}
for _head in sorted(CALIBRATION_START_HEADS | CALIBRATION_EMPTY_HEADS
                    | CALIBRATION_END_HEADS):
    DISPATCH[_head] = calibration_statement
for _head in sorted(FRAME_REFERENCE_HEADS - set(["EPC_SCH"])):
    DISPATCH.setdefault(_head, frame_number)
del _head

#: 分派里有推断成分的那几条：写清楚是怎么定的。
DISPATCH_DERIVED = {
    "LINEAR_MAX_SPEED": "话术里有「该线性速度组选取…」，规则号 speed.linear_limit_structure 与 JOINT_MAX_SPEED 成对。",
    "A": "zone_statement 的常量池里有字面量 'A' 和 'Z'，按首字符匹配（原文话术也这么说）。",
    "Z": "同上。",
    "VR": "typed_data_assignment 的常量池里有 'VR'。",
    "EPC_SCH": "frame_data_assignment 的常量池里有 'EPC_SCH' 和 'PR'。",
    "PL": "pl_source / pl_assignment 共用一个头词；后面是 [ 走来源，是 = 走赋值。",
    "UFRAME": "UFRAME / UTOOL 来自 rules.FRAME_REFERENCE_HEADS，frame_number 的常量池里没有任何自己的头词。",
    "UTOOL": "同上。",
}

#: 没有头词、只当别人的右值被调用到的两个方法。
HELPER_METHODS = ("data_encoded_index", "data_encoded_value",
                  "comparison_value")


# ---------------------------------------------------------------- 对外入口
def statement_problems(tokens):
    """一条语句的 token → 若干 ``PanelProblem``（和面板同一个形）。"""
    parser = _Parser(tokens)
    _skip_line_number(parser)
    head = parser.word()
    function = DISPATCH.get(head)
    if function is None:
        return []
    if head in ("MACRO_",) or head.startswith("MACRO_"):
        function = macro_numbered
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
    """整段程序文本 → 这一层认的那些语句上的全部问题。"""
    out = []
    for tokens in body_statements(content):
        out.extend(statement_problems(tokens))
    return out


class DataParser(object):
    """原文那个类（第 18 行，类体 198 字节）：28 个方法挂在它身上。"""

    def __init__(self, tokens=None):
        self.parser = _Parser(tokens)
        _skip_line_number(self.parser)

    @property
    def problems(self):
        return self.parser.problems

    @property
    def unknowns(self):
        return self.parser.unknowns

    def control_statement(self):
        return control_statement(self.parser)

    def pl_source(self):
        return pl_source(self.parser)

    def pl_assignment(self):
        return pl_assignment(self.parser)

    def palletizing_statement(self):
        return palletizing_statement(self.parser)

    def diagnostic_record_value(self, seconds=False):
        return diagnostic_record_value(self.parser, seconds)

    def diagnostic_record_statement(self):
        return diagnostic_record_statement(self.parser)

    def calibration_integer(self):
        return calibration_integer(self.parser)

    def calibration_float_array(self, count=0):
        return calibration_float_array(self.parser, count)

    def detection_integer_record(self):
        return detection_integer_record(self.parser)

    def calibration_bracket(self, method=None):
        return calibration_bracket(self.parser, method)

    def calibration_statement(self):
        return calibration_statement(self.parser)

    def frame_number(self):
        return frame_number(self.parser)

    def skip_condition(self):
        return skip_condition(self.parser)

    def message_statement(self):
        return message_statement(self.parser)

    def speed_limit_statement(self):
        return speed_limit_statement(self.parser)

    def zone_value(self):
        return zone_value(self.parser)

    def zone_statement(self):
        return zone_statement(self.parser)

    def data_encoded_index(self):
        return data_encoded_index(self.parser)

    def data_encoded_value(self):
        return data_encoded_value(self.parser)

    def typed_data_assignment(self):
        return typed_data_assignment(self.parser)

    def comparison_value(self):
        return comparison_value(self.parser)

    def user_alarm(self):
        return user_alarm(self.parser)

    def offset_condition_statement(self):
        return offset_condition_statement(self.parser)

    def macro_numbered(self):
        return macro_numbered(self.parser)

    def payload_statement(self):
        return payload_statement(self.parser)

    def override_statement(self):
        return override_statement(self.parser)

    def frame_data_assignment(self):
        return frame_data_assignment(self.parser)

    def collision_statement(self):
        return collision_statement(self.parser)


# ---------------------------------------------------------------- 认领与缺口
#: 原文那 14 个名字里，复刻按原名认领下来的（``rule_data`` 除外）。
PROVIDED = (
    "__doc__", "decimal", "Decimal", "struct", "_integer",
    "CALIBRATION_EMPTY_HEADS", "CALIBRATION_END_HEADS",
    "CALIBRATION_START_HEADS", "FRAME_REFERENCE_HEADS", "GROUP_NAMES",
    "DataParser",
)

#: 改了名的：原文 ``models`` / ``rules`` 是相对导入的模块名。
RENAMED = {
    "models": "asbnmodels",
    "rules": "asbnrules",
}

#: 没搬的：``rule_data`` 那层还是 PENDING（整个规则数据表）。
NOT_REPRODUCED = {
    "rule_data": {
        "bytes": None,
        "why": "rule_data 是整套规则数据（不是这一层的逻辑），还没搬；"
               "这一层只是 import 它。",
    },
}

#: 还原不到位的部分，逐条写清为什么。
NARROWED = {
    "游标": "原文这层自己不带游标（它的 14 个名字里没有 parser_base），"
            "用的是 ``models`` 那层的东西；复刻借 applications 那层的 ``_Parser``，"
            "而那一支第 115 轮起立在 ``asbnparserbase.Cursor`` 上，所以"
            "「看一格 / 吃一格」这一套就是原文 ``parser_base`` 那一份，"
            "只是每个分支跳过多少仍未必一一对应。",
    "models": "原文 import 了 ``models`` 却一次也没在常量池里露出它被用来做什么，"
              "复刻只借它的 ``_integer``。",
    "reject/recover": "原文的 ``reject`` 报完会吃掉那个 token、``recover`` 跳到"
                      "分号之后；复刻照这个手感写，但每个分支里跳过多少"
                      "原文没有直说。",
    "分派表": "原文这层没有分派表（头词到方法在 ASBN 内核那边），"
              "``DISPATCH`` 是按字面量和头词表摆的，推断的那几条记在 "
              "``DISPATCH_DERIVED``。",
    "话术拼接": "原文有几句是常量池里的碎片拼起来的（「诊断记录的」+ 标签 + "
                "「不能超过 」+ 数 + 「。」、标定数组的项数、「 后缺少等号 =。」"
                "「 结果需要 / 赋值目标。」），复刻按碎片原位拼，拼出来的整句"
                "和原文一致。",
    "PL 范围": "``pl_source`` 的 varnames 只有 position/value/second，"
               "「范围」那个第二字段的类型检查原文自己说没校验，复刻也只记旁注。",
    "宏超限": "宏参数超过 30 项时原文会输出超限信息，但超限分支的字节计数和"
              "游标没恢复，记在 unknowns 里。",
    "AXIS": "``DETECT_JOINT`` 后面 AXIS 的方向位原文只认正负号和占位，"
            "复刻照这个写；每个方向位的设备含义没恢复。",
    "MESSAGE 截断": "MESSAGE 只编码前 32 个源字节，超长只报一条警告；"
                    "截断后的字节和换行边界没恢复。",
    "两字节编码": "区域与数据编号的「专用两字节编码」只记旁注，"
                  "具体编码和 32767 之外的上限没恢复。",
}

#: 从常量池直接推出来的东西（每条都写明是怎么推的）。
DERIVED = {
    "INT32_MAX": "常量池里的 2147483647 出现在 pl_source / diagnostic_record_value / "
                 "calibration_integer / data_encoded_value / macro_numbered。",
    "REGISTER_MAX": "常量池里的 32767 出现在 diagnostic_record_value 与 "
                    "data_encoded_value，话术写明「按16位编码」。",
    "PL_VALUE_MAX": "常量池里的 127 出现在 pl_source，话术写明「不能超过 127」。",
    "PL_ITEMS": "常量池里的 3 出现在 pl_source，话术写明「固定需要三项」。",
    "DETECTION_ITEMS": "常量池里的 4 出现在 detection_integer_record，"
                       "话术写明「固定需要四项整数」。",
    "DIAG_SECONDS_MAX": "常量池里的 300 出现在 diagnostic_record_value，"
                        "话术写明「秒值不能超过 300」。",
    "MACRO_ARGUMENT_MAX": "常量池里的 30 出现在 macro_numbered，"
                          "话术写明「超过 30 项」。",
    "OVERRIDE_PERCENT_MAX": "常量池里的 100 出现在 override_statement，"
                            "话术写明「需要 0～100 的整数」。",
    "GROUP_INDEX_MAX": "常量池里的 8 出现在 frame_number，话术写明「不能超过 8」。",
    "MESSAGE_SOURCE_BYTES": "常量池里的 32 出现在 message_statement，"
                            "话术写明「只编码前 32 个源字节」。",
    "FLOAT32_MAX": "常量池里的 3.4028234663852886e38 出现在 "
                   "calibration_float_array，正是 float32 的上限。",
    "FLOAT32_BYTES": "原文 import 了 struct，浮点按 float32 打包；"
                     "struct.calcsize('f') 是 4。",
}

#: 28 个方法的名字（原文类体里的顺序）。
METHOD_ORDER = METHOD_NAMES


def pending_names():
    """这一层还没认领的名字。"""
    return tuple(sorted(NOT_REPRODUCED))


def surface():
    """一眼看清这一层摆了什么。"""
    return {
        "module": ORIGINAL_MODULE,
        "bytes": ORIGINAL_BYTES,
        "code_objects": ORIGINAL_CODE_OBJECTS,
        "class": ORIGINAL_CLASS,
        "class_line": ORIGINAL_CLASS_LINE,
        "methods": ORIGINAL_METHODS,
        "method_bytecode": ORIGINAL_METHOD_BYTECODE,
        "rules": ORIGINAL_RULES,
        "messages": ORIGINAL_MESSAGES,
        "names": ORIGINAL_NAME_COUNT,
        "provided": len(PROVIDED),
        "renamed": len(RENAMED),
        "not_reproduced": len(NOT_REPRODUCED),
        "narrowed": len(NARROWED),
        "derived": len(DERIVED),
        "dispatch": len(DISPATCH),
        "helpers": len(HELPER_METHODS),
        "limits": {
            "INT32_MAX": INT32_MAX,
            "REGISTER_MAX": REGISTER_MAX,
            "PL_VALUE_MAX": PL_VALUE_MAX,
            "PL_ITEMS": PL_ITEMS,
            "DETECTION_ITEMS": DETECTION_ITEMS,
            "DIAG_SECONDS_MAX": DIAG_SECONDS_MAX,
            "MACRO_ARGUMENT_MAX": MACRO_ARGUMENT_MAX,
            "OVERRIDE_PERCENT_MAX": OVERRIDE_PERCENT_MAX,
            "GROUP_INDEX_MAX": GROUP_INDEX_MAX,
            "MESSAGE_SOURCE_BYTES": MESSAGE_SOURCE_BYTES,
            "FLOAT32_BYTES": FLOAT32_BYTES,
        },
    }


__all__ = list(PROVIDED) + ["RULE_IDS", "MESSAGES", "METHOD_SIZES",
                            "METHOD_NAMES", "VARNAMES", "DISPATCH",
                            "DISPATCH_DERIVED", "HELPER_METHODS", "PROVIDED",
                            "RENAMED", "NOT_REPRODUCED", "NARROWED", "DERIVED",
                            "problems", "statement_problems", "body_statements",
                            "pending_names", "surface"]
