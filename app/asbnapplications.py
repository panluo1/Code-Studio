# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/applications.py`` 的复刻：APPL 段的「应用参数和码垛配置」。

原文这份文件 60,892 字节、32 个代码对象：

* 模块体 72 字节，文档串是「APPL 应用参数和码垛配置。」；
* ``ApplicationsParser`` 在第 15 行，类体 232 字节，下面 30 个方法；
* 模块级名字 9 个（``__doc__ re models _integer parser_base _Stop rules
  rule_data ApplicationsParser``），import 5 条（``re`` / ``models`` /
  ``parser_base`` / ``rules`` / ``rule_data``）；
* 30 个方法字节码合计 26,858 字节，都记在 ``METHOD_SIZES`` 里（名称、起始行、字节数）。

这一层管的是 ``/APPL`` 段里那一串「应用声明」：周期参考、跟踪、涂胶、喷涂、
多层焊接（MPAS）、自适应焊接（ADPT）、码垛（PALLETIZING）。每条语句都是
``头词 参数 ;`` 的样子，所以每个方法就是「按顺序把该出现的词吃掉，不合适就报一句」。

**逐字照抄的部分**：45 条规则号、常量池里全部中文话术（``MESSAGES``）、
各处上下限与关键字集合、``METHOD_SIZES``。

**推断的部分**（原文是字节码，本地没有 3.12 的反编译器）：每个方法内部的分支
顺序是按常量池顺序、局部变量表和它调用的基础方法还原的；还原不到位的逐条记在
``NARROWED`` 里，连同为什么。原文 ``parser_base`` 那层第 114 轮已搬成
``asbnparserbase``，第 115 轮起这一层的 ``_Parser`` 直接立在它的
``Cursor`` 上（游标与边界三件共用一份），``expect`` / ``recover`` / ``report``
三样的语义仍在 ``NARROWED`` 里说明。
"""

import re

import asbnlexer
import asbnparserbase

# ---------------------------------------------------------------- 原文的形状
ORIGINAL_MODULE = "app/core/asbn/applications.py"
ORIGINAL_BYTES = 60892
ORIGINAL_CODE_OBJECTS = 32
ORIGINAL_DOCSTRING = "APPL 应用参数和码垛配置。"
ORIGINAL_CLASS = "ApplicationsParser"
ORIGINAL_CLASS_LINE = 15
ORIGINAL_NAME_TABLE = ("__doc__", "re", "models", "_integer", "parser_base",
                       "_Stop", "rules", "rule_data", "ApplicationsParser")
ORIGINAL_NAME_COUNT = len(ORIGINAL_NAME_TABLE)
ORIGINAL_IMPORTS = ("re", "models", "parser_base", "rules", "rule_data")
MODULE_BODY_BYTES = 72
CLASS_BODY_BYTES = 232

#: 30 个方法：(名字, 起始行, 字节码字节数)。原文顺序，一个不落。
METHOD_SIZES = (
    ("application_integer", 16, 558),
    ("application_field_end", 35, 328),
    ("application_number_field", 41, 244),
    ("application_identifier", 48, 268),
    ("application_float", 56, 508),
    ("application_cycle", 71, 622),
    ("application_line_track", 91, 348),
    ("application_intellitrak", 104, 326),
    ("application_loose_enable", 116, 192),
    ("application_pltz", 124, 810),
    ("application_dispense", 149, 1928),
    ("application_paint_process", 192, 2508),
    ("application_paint_job", 256, 1494),
    ("application_weld_read", 288, 178),
    ("application_weld_value", 296, 448),
    ("application_weld_values", 317, 638),
    ("application_mpas", 345, 1390),
    ("application_adpt", 396, 698),
    ("application_adpt_weld", 425, 400),
    ("application_adpt_joint", 440, 370),
    ("application_adpt_constants", 455, 384),
    ("application_pallet_integer", 470, 204),
    ("application_pallet_dimension", 478, 1154),
    ("application_pallet_config", 514, 2982),
    ("application_pallet_position", 602, 520),
    ("application_pallet_bottom", 617, 548),
    ("application_pallet_patterns", 639, 1176),
    ("application_pallet_routes", 680, 1384),
    ("application_pallet", 717, 386),
    ("application", 731, 3864),
)
METHOD_BYTES = sum(size for _, _, size in METHOD_SIZES)
METHOD_COUNT = len(METHOD_SIZES)

# ---------------------------------------------------------------- 45 条规则号
RULE_CYCLE_REFERENCE = "appl.cycle_reference"
RULE_CYCLE_TARGET = "appl.cycle_target"
RULE_LINE_TRACK = "appl.line_track_sequence"
RULE_INTELLITRAK = "appl.intellitrak_schedule"
RULE_PLTZ = "appl.pltz_sequence"
RULE_DISPENSE_ENTRY = "appl.dispense_entry"
RULE_DISPENSE_PROCESS = "appl.dispense_process_fields"
RULE_DISPENSE_JOB = "appl.dispense_job_part"
RULE_PAINT_TIMES = "appl.paint_process_times"
RULE_PAINT_FIELDS = "appl.paint_process_fields"
RULE_PAINT_PRESET = "appl.paint_preset_values"
RULE_PAINT_TRACKING = "appl.paint_tracking"
RULE_PAINT_OPENERS = "appl.paint_job_openers"
RULE_PAINT_PANELS = "appl.paint_job_repair_panels"
RULE_MPAS_STATE = "appl.mpas_state_slots"
RULE_WEAVE_VALUES = "appl.weave_schedule_values"
RULE_MPAS_OFFSET = "appl.mpas_offset_values"
RULE_WELD_VALUES = "appl.weld_schedule_values"
RULE_MPAS_PASSES = "appl.mpas_pass_sections"
RULE_MPAS_PASS_INDEX = "appl.mpas_pass_index_encoding"
RULE_ADPT_BLOCKS = "appl.adpt_block_sequence"
RULE_ADPT_WELD = "appl.adpt_weld_header"
RULE_ADPT_JOINT = "appl.adpt_joint_values"
RULE_ADPT_CONSTANTS = "appl.adpt_constant_values"
RULE_ADPT_PASS = "appl.adpt_pass_values"
RULE_APPLICATION_FLAGS = "appl.application_flags"
RULE_DISPATCH_SCOPE = "appl.dispatch_scope"
RULE_SPOT_EQUIPMENT = "appl.spot_equipment"
RULE_ARC_EQUIPMENT = "appl.arc_equipment"
RULE_EQUIPMENT_BYTES = "appl.equipment_byte_encoding"
RULE_AUTOZONE = "appl.autozone_sequence"
RULE_ANALOG = "appl.analog_equipment"
RULE_ZPTM = "appl.zptm_sequence"
RULE_PALLET_DIMENSION = "pallet.dimension_fields"
RULE_PALLET_IDENTITY = "pallet.config_identity"
RULE_PALLET_SCALARS = "pallet.config_scalar_fields"
RULE_PALLET_REGISTER = "pallet.register_uniqueness"
RULE_PALLET_ROUTE_COUNTS = "pallet.auxiliary_route_counts"
RULE_PALLET_BOTTOM = "pallet.bottom_position_sequence"
RULE_PALLET_BOTTOM_COUNT = "pallet.bottom_count"
RULE_PALLET_PATTERNS = "pallet.pattern_set"
RULE_PALLET_AXIS = "pallet.pattern_axis_encoding"
RULE_PALLET_ROUTES = "pallet.route_sequence"
RULE_PALLET_HEADER = "pallet.entry_header"
RULE_PALLET_STORAGE = "pallet.storage_and_device_context"

RULE_IDS = (
    RULE_CYCLE_REFERENCE, RULE_CYCLE_TARGET, RULE_LINE_TRACK, RULE_INTELLITRAK,
    RULE_PLTZ, RULE_DISPENSE_ENTRY, RULE_DISPENSE_PROCESS, RULE_DISPENSE_JOB,
    RULE_PAINT_TIMES, RULE_PAINT_FIELDS, RULE_PAINT_PRESET, RULE_PAINT_TRACKING,
    RULE_PAINT_OPENERS, RULE_PAINT_PANELS, RULE_MPAS_STATE, RULE_WEAVE_VALUES,
    RULE_MPAS_OFFSET, RULE_WELD_VALUES, RULE_MPAS_PASSES, RULE_MPAS_PASS_INDEX,
    RULE_ADPT_BLOCKS, RULE_ADPT_WELD, RULE_ADPT_JOINT, RULE_ADPT_CONSTANTS,
    RULE_ADPT_PASS, RULE_APPLICATION_FLAGS, RULE_DISPATCH_SCOPE,
    RULE_SPOT_EQUIPMENT, RULE_ARC_EQUIPMENT, RULE_EQUIPMENT_BYTES,
    RULE_AUTOZONE, RULE_ANALOG, RULE_ZPTM, RULE_PALLET_DIMENSION,
    RULE_PALLET_IDENTITY, RULE_PALLET_SCALARS, RULE_PALLET_REGISTER,
    RULE_PALLET_ROUTE_COUNTS, RULE_PALLET_BOTTOM, RULE_PALLET_BOTTOM_COUNT,
    RULE_PALLET_PATTERNS, RULE_PALLET_AXIS, RULE_PALLET_ROUTES,
    RULE_PALLET_HEADER, RULE_PALLET_STORAGE,
)
RULE_COUNT = len(RULE_IDS)

# ---------------------------------------------------------------- 话术（逐字）
# 通用数值与字段
M_INT_SOURCE = "应用参数的源数值编码仍需确认。"
M_INT_DIRECT = "此应用参数需要直接整数。"
M_RANGE_PREFIX = "此应用参数需要 "
M_RANGE_ATLEAST = "不小于 "
M_RANGE_TILDE = "～"
M_RANGE_SUFFIX = " 的整数。"
M_FIELD_END = "应用设置末尾缺少分号。"
M_NEEDS_PREFIX = "应用设置此处需要 "
M_NEEDS_SUFFIX = "。"
M_AFTER_COLON_SPACE = " 后缺少冒号 :。"
M_IDENT_SOURCE = "应用名称的源编码或动态别名仍需确认。"
M_IDENT_PLAIN = "此应用位置需要普通名称，不能用已知关键字或数值替代。"
M_FLOAT_SOURCE = "应用浮点参数的源数值编码仍需确认。"
M_FLOAT_DIRECT = "此应用参数需要直接浮点常量，例如 1.0。"

# 周期 / 跟踪 / 调度
M_CYCLE_EQUAL = " 后缺少等号 =。"
M_CYCLE_COUNT = "CYCLE_REFERENCE 需要 5～12 个直接整数。"
M_CYCLE_END = "周期参数末尾缺少分号或有多余内容。"
M_LT_HEAD = "此处需要 LINE_TRACK。"
M_LT_TITLE_END = "LINE_TRACK 标题末尾缺少分号。"
M_LT_CONTINUE_NEEDS = "跟踪设置此处需要 CONTINUE_TRACK_AT_PROG_END。"
M_LT_CONTINUE_COLON = "跟踪继续开关后缺少冒号 :。"
M_LT_CONTINUE_VALUE = "跟踪继续开关需要 TRUE 或 FALSE。"
M_LT_END = "跟踪设置末尾缺少分号。"
M_IT_NEEDS_SCHEDULE = "INTELLITRAK 此处需要 SCHEDULE。"
M_IT_NEEDS_NUMBER = "INTELLITRAK 此处需要 NUMBER。"
M_IT_COLON = "INTELLITRAK 调度号后缺少冒号 :。"
M_IT_BYTE = "INTELLITRAK 调度号减一后写入一字节，可能回绕；实际配置需确认。"
M_IT_END = "INTELLITRAK 调度号末尾缺少分号或有多余内容。"

# 姿控（PLTZ）
M_PLTZ_ENABLE = "PLTZ_MODE_ENABLE 需要 TRUE 或 FALSE。"
M_PLTZ_PI = "J4TURN 的正负号后需要 PI。"
M_PLTZ_J4TURN = "J4TURN 需要 +PI、-PI 或 ZERORAD。"
M_PLTZ_ORIENT = "ORIENT 需要 UPWARDS 或 DOWNWARDS。"
M_PLTZ_END = "PLTZ 数据末尾缺少分号。"

# 涂胶
M_DISPENSE_TWO_CYCLES = "涂胶应用入口最多读取两个周期声明。"
M_DISPENSE_PROCESS_HEAD = "涂胶 PROCESS 应用此处需要 DISPENSE_PROCESS。"
M_DISPENSE_FIELD_NEEDS = "涂胶过程此处需要 "
M_DISPENSE_BYTE = "涂胶参数写入一字节会被截断，实际设备配置需确认。"
M_DISPENSE_PROCESS_END = "涂胶过程参数末尾缺少分号或有多余内容。"
M_DISPENSE_JOB_HEAD = "涂胶 JOB 应用此处需要 DISPENSE_JOB。"
M_PART_ID_MISSING = "涂胶作业缺少 PART_ID。"
M_PART_ID_COLON = "PART_ID 后缺少冒号 :。"
M_PART_ID_END = "PART_ID 末尾缺少分号或有多余内容。"
M_DISPENSE_REST = "涂胶应用入口之后的内容或来源模式仍需确认。"

# 喷涂
M_PAINT_PROCESS_HEAD = "喷涂 PROCESS 应用此处需要 PAINT_PROCESS。"
M_PAINT_PROCESS_TITLE_END = "PAINT_PROCESS 标题末尾缺少分号。"
M_PAINT_TIME_NEEDS = "喷涂过程此处需要 "
M_PAINT_UNINIT_STAR = "未初始化喷涂时间缺少结尾星号。"
M_PAINT_UNINIT_EIGHT = "未初始化喷涂时间此处需要完整的八个星号。"
M_PRESET_COLON = "PRESET 参数名后缺少冒号 :。"
M_TRACKING_COLON = "TRACKING_PROCESS 后缺少冒号 :。"
M_TRACKING_VALUE = "TRACKING_PROCESS 需要 YES 或 NO。"
M_TRACKING_DEVICE = "喷涂跟踪需要设备启用对应跟踪类型，实际配置需确认。"
M_TRACKING_END = "启用喷涂跟踪后缺少分号。"
M_TRACKING_CONTINUE_NEEDS = "喷涂跟踪此处需要 CONTINUE_TRACK_AT_PROG_END。"
M_TRACKING_CONTINUE_COLON = "跟踪继续开关后缺少冒号 :。"
M_PAINT_JOB_HEAD = "喷涂 JOB 应用此处需要 PAINT_JOB。"
M_OPENERS_SIX = "喷涂作业需要六个 OPENER_ 开启器声明。"
M_OPENER_COLON = "开启器目标前缺少冒号 :。"
M_OPENER_BYTES = "开启器名称写入相邻八字节区域，长名称的保存结果需确认。"
M_OPENER_END = "开启器声明末尾缺少分号或有多余内容。"
M_PANELS_SIXTEEN = "喷涂作业需要十六组 REPAIR_PANEL_DATA_ 修补数据。"
M_PANEL_LBRACKET = "修补数据编号缺少左方括号。"
M_PANEL_RBRACKET = "修补数据编号缺少右方括号。"
M_PANEL_TITLE_END = "修补数据标题末尾缺少分号。"
M_PAINT_JOB_NEXT = "喷涂作业固定数据之后应进入下一段。"

# 焊接（多层 / 自适应）
M_WELD_READ_EDGE = "焊接数据读取到段边界，跨段消费与最终保存结果仍需确认。"
M_WELD_SOURCE = "焊接数据的源数值载荷仍需确认。"
M_MPAS_STATE_TOKEN = "MPAS状态直接保存token的整数载荷，此数值编码仍需确认。"
M_WELD_VALUE_EARLY = "焊接数据读取器在此提前返回，实际保存结果需要确认。"
M_WELD_MINUS_KIND = "焊接偏移负号后的载荷没有重新检查数值类型，保存结果需确认。"
M_WELD_SOLO_MINUS = "焊接列表把独立负号直接作为一项读取，未合并后面的数值，保存结果需确认。"
M_ADAPTIVE_BYTE = "自适应焊接参数写入一字节会被截断，保存结果需确认。"
M_ADAPTIVE_PACKED = "此自适应焊接槽写入整数载荷的低字节，浮点载荷结果需确认。"
M_MPAS_HEAD_EARLY = "MPAS标题读取器在此提前返回，后续保存结果需确认。"
M_MPAS_STATE_16 = "多层焊接状态写入16位会被截断，保存结果需确认。"
M_MPAS_PASSES_255 = "多层焊接层数超过255，而读取和保存循环计数只有一字节，处理结果需确认。"
M_MPAS_PASSES_REST = "多层焊接层数及字节循环结果尚未确认，后续应用数据需确认。"
M_MPAS_LIST_EARLY = "多层焊接列表读取器在此提前返回，实际保存结果需确认。"
M_MPAS_PASS_INDEX = "焊接层号取低字节后减一；该值可能截断或写到已分配层数据之外。"
M_MPAS_PASS_EARLY = "焊接层号后的读取器提前返回，实际保存结果需确认。"
M_ADPT_HEAD_EARLY = "ADPT标题读取器在此提前返回，后续保存结果需确认。"
M_ADPT_BLOCK_EARLY = "自适应焊接块读取器在此提前返回，实际保存结果需确认。"
M_ADPT_PASS_EARLY = "自适应焊接层数据读取器在此提前返回，实际保存结果需确认。"
M_ADPT_PASS_COUNT = "自适应焊接层数据依赖已读取的多层焊接层数，当前层数或保存结果需确认。"

# 码垛
M_PALLET_LOW_PREFIX = "码垛参数保存低"
M_PALLET_LOW_SUFFIX = "位，原值可能被截断，实际设备结果需确认。"
M_PALLET_NEEDS = "码垛配置此处需要 "
M_PALLET_AFTER_EQUAL = " 后缺少等号。"
M_PALLET_LBRACKET = " 缺少左方括号。"
M_PALLET_RBRACKET = " 缺少右方括号或有多余配置。"
M_PALLET_END = " 末尾缺少分号。"
M_DIMENSION_LAYERS = "码垛层分组只保存低7位，数量计算可能改变。"
M_CONFIG_HEAD = "码垛数据此处需要 CONFIG。"
M_CONFIG_COLON = "码垛 CONFIG 后缺少冒号。"
M_CONFIG_PALLETIZING = "码垛 CONFIG 此处需要 PALLETIZING。"
M_CONFIG_KIND = "码垛配置类型需要 B_、BX_、E_ 或 EX_。"
M_CONFIG_NUMBER = "码垛配置编号必须与标题编号的低字节一致。"
M_CONFIG_QUOTE = "码垛配置原文需要双引号注释。"
M_CONFIG_END = "码垛 CONFIG 末尾缺少分号。"
M_CONFIG_TYPE_NEEDS = "码垛配置此处需要 TYPE。"
M_CONFIG_TYPE_EQUAL = "TYPE 后缺少等号。"
M_CONFIG_TYPE_VALUE = "码垛 TYPE 需要 PALLET 或 DEPALLET。"
M_CONFIG_TYPE_END = "TYPE 末尾缺少分号。"
M_CONFIG_INCR_NEEDS = "码垛配置此处需要 INCR。"
M_CONFIG_INCR_EQUAL = "INCR 后缺少等号。"
M_CONFIG_INCR_END = "INCR 末尾缺少分号。"
M_CONFIG_REG_NEEDS = "码垛配置此处需要 REG。"
M_CONFIG_REG_EQUAL = "REG 后缺少等号。"
M_CONFIG_REG_SEVEN = "码垛寄存器保存低7位，实际设备编号需确认。"
M_CONFIG_REG_DUPLICATE = "码垛配置重复使用 REG "
M_CONFIG_REG_DUPLICATE_TAIL = "（保存低7位后的编号）。"
M_CONFIG_REG_END = "REG 末尾缺少分号。"
M_CONFIG_ORDER_NEEDS = "码垛配置此处需要 ORDER。"
M_CONFIG_ORDER_EQUAL = "ORDER 后缺少等号。"
M_CONFIG_ORDER_VALUE = "码垛 ORDER 需要行、列、层的六种排列之一。"
M_CONFIG_ORDER_END = "ORDER 末尾缺少分号。"
M_CONFIG_AUX_NEEDS = "码垛配置此处需要 AUXILIARY。"
M_CONFIG_AUX_EQUAL = "AUXILIARY 后缺少等号。"
M_CONFIG_AUX_LBRACKET = "AUXILIARY 缺少左方括号。"
M_CONFIG_AUX_VALUE = "码垛 AUXILIARY 需要 YES 或 NO。"
M_CONFIG_AUX_FIX = "码垛辅助点配置需要 FIX 或 INTER。"
M_CONFIG_AUX_RBRACKET = "AUXILIARY 缺少右方括号。"
M_CONFIG_AUX_END = "AUXILIARY 末尾缺少分号。"
M_CONFIG_APPR_END = " 末尾缺少分号。"
M_CONFIG_PATTERN_EQUAL = "码垛图案数量后缺少等号。"
M_CONFIG_PATTERN_END = "码垛图案数量末尾缺少分号。"
M_POSITION_LBRACE = "码垛位置缺少左花括号。"
M_POSITION_GP = "码垛位置此处需要 GP。"
M_POSITION_GP_COLON = "码垛位置组号后缺少冒号。"
M_POSITION_NEEDS = "码垛位置此处需要 "
M_POSITION_FRAME_COLON = " 后缺少冒号。"
M_POSITION_COMMA = " 编号后缺少逗号。"
M_POSITION_RBRACE = "码垛位置缺少右花括号或有多余坐标。"
M_POSITION_END = "码垛位置末尾缺少分号。"
M_BOTTOM_HEAD = "码垛配置后此处需要 BOTTOM 或 BTM。"
M_BOTTOM_COLON = "码垛底部位置标题后缺少冒号。"
M_BOTTOM_P = "码垛底部数据此处需要 P。"
M_BOTTOM_LBRACKET = "码垛底部位置缺少左方括号。"
M_BOTTOM_THREE = "码垛底部位置需要三个整数编号。"
M_BOTTOM_RBRACKET = "码垛底部位置缺少右方括号。"
M_BOTTOM_COUNT = "码垛配置需要 "
M_BOTTOM_COUNT_MIDDLE = " 个底部位置，实际读取到 "
M_BOTTOM_COUNT_TAIL = " 个。"
M_PATTERN_COLON = "码垛图案标题后缺少冒号。"
M_PATTERN_HEAD = "码垛图案数据此处需要 PATTERN 或 PTN。"
M_PATTERN_LBRACKET = "码垛图案编号缺少左方括号。"
M_PATTERN_DUPLICATE = "码垛图案编号重复。"
M_PATTERN_AFTER = "码垛图案编号后此处需要 "
M_PATTERN_AXIS_SEVEN = "码垛图案区间端点仅保存低7位，实际图案需确认。"
M_PATTERN_AXIS_16 = "码垛图案轴值保存低16位，实际图案需确认。"
M_PATTERN_THREE = "码垛图案需要三个轴选择值。"
M_PATTERN_RBRACKET = "码垛图案数据缺少右方括号。"
M_PATTERN_END = "码垛图案数据末尾缺少分号。"
M_PATTERN_COVER = "码垛图案没有覆盖配置声明的全部编号。"
M_ROUTE_HEAD = "码垛数据此处需要 ROUTE。"
M_ROUTE_COLON = "码垛路径标题后缺少冒号。"
M_ROUTE_BYTE = "码垛路径点数求和后保存低8位，实际路径数量会改变。"
M_ROUTE_LBRACKET = "码垛路径块缺少左方括号。"
M_ROUTE_ANNOTATION = "码垛路径块注释的原始读取结果仍需确认。"
M_ROUTE_RBRACKET = "码垛路径块缺少右方括号。"
M_ROUTE_LBRACE = "码垛路径块缺少左花括号。"
M_ROUTE_MULTI = "多个码垛图案需要显式路径块。"
M_ROUTE_P = "码垛路径位置此处需要 P。"
M_ROUTE_POS_LBRACKET = "码垛路径位置缺少左方括号。"
M_ROUTE_NEEDS = "码垛路径此处需要 "
M_ROUTE_ORDER = " 位置，接近、底部和撤退顺序必须匹配配置。"
M_ROUTE_NUMBER = "码垛路径此处需要编号 "
M_ROUTE_POS_RBRACKET = "码垛路径位置缺少右方括号。"
M_ROUTE_RBRACE = "码垛路径块缺少右花括号。"
M_ROUTE_END = "码垛路径块末尾缺少分号。"
M_PALLET_HEAD = "码垛应用此处需要 PALLETIZING。"
M_PALLET_TITLE_LBRACKET = "码垛标题缺少左方括号。"
M_PALLET_TITLE_RBRACKET = "码垛标题缺少右方括号。"
M_PALLET_TITLE_END = "码垛标题末尾缺少分号。"
M_PALLET_STORAGE = "码垛VPR配置、已有PLCG应用、坐标转换和最终保存仍需设备确认。"

# 应用总入口
M_FLAG_VALUE = "应用开关此处需要 TRUE 或 FALSE。"
M_DISPATCH_SOURCE = "此作业/过程的来源应用模式仍需确认。"
M_WELD_EQUIPMENT_HEAD = "焊接设备声明此处需要 WELDING。"
M_WELD_EQUIPMENT_NAME = "焊接设备声明此处需要 EQUIPMENT。"
M_ARC_SLOT_COMMA = "ARC 设备槽之间缺少逗号。"
M_WELD_NUMBER = "焊接设备声明此处需要 NUMBER。"
M_WELD_NUMBER_COLON = "焊接设备号后缺少冒号 :。"
M_WELD_NUMBER_BYTE = "焊接设备号写入一字节，会被截断；实际设备需确认。"
M_AUTOZONE_END = "AUTOZONE 标题末尾缺少分号。"
M_AUTOZONE_ENABLED_NEEDS = "AUTOZONE 此处需要 AUTOZONE_ENABLED。"
M_AUTOZONE_ENABLED_COLON = "AUTOZONE_ENABLED 后缺少冒号 :。"
M_AUTOZONE_ENABLED_VALUE = "AUTOZONE_ENABLED 缺少值。"
M_AUTOZONE_ENABLED_END = "AUTOZONE_ENABLED 末尾缺少分号。"
M_AUTOZONE_SCHEDULE_NEEDS = "AUTOZONE 此处需要 AUTOZONE_SCHEDULE_NUMBER。"
M_AUTOZONE_SCHEDULE_COLON = "AUTOZONE 调度号后缺少冒号 :。"
M_ANALOG_NEEDS = "ANALOG 设备声明此处需要 "
M_APPL_REST = "此应用声明或数据块尚未完整恢复，后续应用内容需确认。"
M_APPL_END = "应用声明末尾缺少分号或有多余内容。"

#: ZPTM 标题后应有的分号（原文 ``application`` 的常量池）。
M_ZPTM_END = "ZPTM 标题末尾缺少分号。"
#: 全部话术（按上面出现的顺序；每条都能在原文常量池里找到）。
MESSAGES = (
    M_INT_SOURCE, M_INT_DIRECT, M_RANGE_PREFIX, M_RANGE_ATLEAST, M_RANGE_TILDE,
    M_RANGE_SUFFIX, M_FIELD_END, M_NEEDS_PREFIX, M_NEEDS_SUFFIX,
    M_AFTER_COLON_SPACE, M_IDENT_SOURCE, M_IDENT_PLAIN, M_FLOAT_SOURCE,
    M_FLOAT_DIRECT, M_CYCLE_EQUAL, M_CYCLE_COUNT, M_CYCLE_END, M_LT_HEAD,
    M_LT_TITLE_END, M_LT_CONTINUE_NEEDS, M_LT_CONTINUE_COLON,
    M_LT_CONTINUE_VALUE, M_LT_END, M_IT_NEEDS_SCHEDULE, M_IT_NEEDS_NUMBER,
    M_IT_COLON, M_IT_BYTE, M_IT_END, M_PLTZ_ENABLE, M_PLTZ_PI, M_PLTZ_J4TURN,
    M_PLTZ_ORIENT, M_PLTZ_END, M_DISPENSE_TWO_CYCLES, M_DISPENSE_PROCESS_HEAD,
    M_DISPENSE_FIELD_NEEDS, M_DISPENSE_BYTE, M_DISPENSE_PROCESS_END,
    M_DISPENSE_JOB_HEAD, M_PART_ID_MISSING, M_PART_ID_COLON, M_PART_ID_END,
    M_DISPENSE_REST, M_PAINT_PROCESS_HEAD, M_PAINT_PROCESS_TITLE_END,
    M_PAINT_TIME_NEEDS, M_PAINT_UNINIT_STAR, M_PAINT_UNINIT_EIGHT,
    M_PRESET_COLON, M_TRACKING_COLON, M_TRACKING_VALUE, M_TRACKING_DEVICE,
    M_TRACKING_END, M_TRACKING_CONTINUE_NEEDS, M_TRACKING_CONTINUE_COLON,
    M_PAINT_JOB_HEAD, M_OPENERS_SIX, M_OPENER_COLON, M_OPENER_BYTES,
    M_OPENER_END, M_PANELS_SIXTEEN, M_PANEL_LBRACKET, M_PANEL_RBRACKET,
    M_PANEL_TITLE_END, M_PAINT_JOB_NEXT, M_WELD_READ_EDGE, M_WELD_SOURCE,
    M_MPAS_STATE_TOKEN, M_WELD_VALUE_EARLY, M_WELD_MINUS_KIND,
    M_WELD_SOLO_MINUS, M_ADAPTIVE_BYTE, M_ADAPTIVE_PACKED, M_MPAS_HEAD_EARLY,
    M_MPAS_STATE_16, M_MPAS_PASSES_255, M_MPAS_PASSES_REST, M_MPAS_LIST_EARLY,
    M_MPAS_PASS_INDEX, M_MPAS_PASS_EARLY, M_ADPT_HEAD_EARLY,
    M_ADPT_BLOCK_EARLY, M_ADPT_PASS_EARLY, M_ADPT_PASS_COUNT,
    M_PALLET_LOW_PREFIX, M_PALLET_LOW_SUFFIX, M_PALLET_NEEDS,
    M_PALLET_AFTER_EQUAL, M_PALLET_LBRACKET, M_PALLET_RBRACKET, M_PALLET_END,
    M_DIMENSION_LAYERS, M_CONFIG_HEAD, M_CONFIG_COLON, M_CONFIG_PALLETIZING,
    M_CONFIG_KIND, M_CONFIG_NUMBER, M_CONFIG_QUOTE, M_CONFIG_END,
    M_CONFIG_TYPE_NEEDS, M_CONFIG_TYPE_EQUAL, M_CONFIG_TYPE_VALUE,
    M_CONFIG_TYPE_END, M_CONFIG_INCR_NEEDS, M_CONFIG_INCR_EQUAL,
    M_CONFIG_INCR_END, M_CONFIG_REG_NEEDS, M_CONFIG_REG_EQUAL,
    M_CONFIG_REG_SEVEN, M_CONFIG_REG_DUPLICATE, M_CONFIG_REG_DUPLICATE_TAIL,
    M_CONFIG_REG_END, M_CONFIG_ORDER_NEEDS, M_CONFIG_ORDER_EQUAL,
    M_CONFIG_ORDER_VALUE, M_CONFIG_ORDER_END, M_CONFIG_AUX_NEEDS,
    M_CONFIG_AUX_EQUAL, M_CONFIG_AUX_LBRACKET, M_CONFIG_AUX_VALUE,
    M_CONFIG_AUX_FIX, M_CONFIG_AUX_RBRACKET, M_CONFIG_AUX_END,
    M_CONFIG_APPR_END, M_CONFIG_PATTERN_EQUAL, M_CONFIG_PATTERN_END,
    M_POSITION_LBRACE, M_POSITION_GP, M_POSITION_GP_COLON, M_POSITION_NEEDS,
    M_POSITION_FRAME_COLON, M_POSITION_COMMA, M_POSITION_RBRACE,
    M_POSITION_END, M_BOTTOM_HEAD, M_BOTTOM_COLON, M_BOTTOM_P,
    M_BOTTOM_LBRACKET, M_BOTTOM_THREE, M_BOTTOM_RBRACKET, M_BOTTOM_COUNT,
    M_BOTTOM_COUNT_MIDDLE, M_BOTTOM_COUNT_TAIL, M_PATTERN_COLON,
    M_PATTERN_HEAD, M_PATTERN_LBRACKET, M_PATTERN_DUPLICATE, M_PATTERN_AFTER,
    M_PATTERN_AXIS_SEVEN, M_PATTERN_AXIS_16, M_PATTERN_THREE,
    M_PATTERN_RBRACKET, M_PATTERN_END, M_PATTERN_COVER, M_ROUTE_HEAD,
    M_ROUTE_COLON, M_ROUTE_BYTE, M_ROUTE_LBRACKET, M_ROUTE_ANNOTATION,
    M_ROUTE_RBRACKET, M_ROUTE_LBRACE, M_ROUTE_MULTI, M_ROUTE_P,
    M_ROUTE_POS_LBRACKET, M_ROUTE_NEEDS, M_ROUTE_ORDER, M_ROUTE_NUMBER,
    M_ROUTE_POS_RBRACKET, M_ROUTE_RBRACE, M_ROUTE_END, M_PALLET_HEAD,
    M_PALLET_TITLE_LBRACKET, M_PALLET_TITLE_RBRACKET, M_PALLET_TITLE_END,
    M_PALLET_STORAGE, M_FLAG_VALUE, M_DISPATCH_SOURCE, M_WELD_EQUIPMENT_HEAD,
    M_WELD_EQUIPMENT_NAME, M_ARC_SLOT_COMMA, M_WELD_NUMBER,
    M_WELD_NUMBER_COLON, M_WELD_NUMBER_BYTE, M_AUTOZONE_END,
    M_AUTOZONE_ENABLED_NEEDS, M_AUTOZONE_ENABLED_COLON,
    M_AUTOZONE_ENABLED_VALUE, M_AUTOZONE_ENABLED_END,
    M_AUTOZONE_SCHEDULE_NEEDS, M_AUTOZONE_SCHEDULE_COLON, M_ANALOG_NEEDS,
    M_APPL_REST, M_APPL_END, M_ZPTM_END,
)
MESSAGE_COUNT = len(MESSAGES)

# ---------------------------------------------------------------- 数字与词表
#: 数值字面量的源字符数上限（原文常量池 39）。
NUMBER_TEXT_LIMIT = 39
#: 数值绝对值上限（原文常量池 2147483500，是 32 位有符号里能塞进一字节编号的量级）。
NUMBER_VALUE_LIMIT = 2147483500
#: 原文把数字 token 记成哪一类（常量池 (111,)）。
NUMBER_TOKEN_IDS = (111,)
#: 周期声明里的槽位数与最少条数。
CYCLE_SLOTS = 12
CYCLE_MINIMUM = 5
CYCLE_LAST_INDEX = 11
#: 调度号、帧号这类一字节字段的上限。
BYTE_LIMIT = 255
SHORT_LIMIT = 65535
SEVEN_BIT_LIMIT = 127
#: 涂胶入口最多两个周期声明。
DISPENSE_CYCLE_LIMIT = 2
#: 喷涂未初始化时间是八个星号。
PAINT_UNINIT_STARS = 8
PAINT_UNINIT_REST = 7
#: 喷涂作业的开启器与修补数据组数。
PAINT_OPENERS = 6
PAINT_PANELS = 16
#: 开启器名称占相邻八字节。
OPENER_NAME_BYTES = 8
#: 喷涂 PRESET 槽位与取值范围。
PAINT_PRESET_LIMIT = 40
PAINT_PRESET_MINIMUM = 1
#: 码垛尺寸字段的位数与取值范围。
DIMENSION_BITS = 16
DIMENSION_MINIMUM = 2
DIMENSION_MAXIMUM = 296
DIMENSION_LAYERS_MASK = 127
DIMENSION_LAYERS_DEFAULT = 1
#: 码垛寄存器号是低七位。
PALLET_REGISTER_MASK = 127
PALLET_REGISTER_BITS = 16
#: 码垛图案轴值的位数与三个轴选择值。
PATTERN_AXIS_BITS = 16
PATTERN_AXIS_COUNT = 3
PATTERN_AXIS_MASK = 127
#: 码垛路径点数的低八位。
ROUTE_MASK = 255
ROUTE_COUNT_MASK = 241
#: 码垛底部位置的编号个数。
BOTTOM_NUMBERS = 3
BOTTOM_LAST_INDEX = 2
BOTTOM_MINIMUM_COUNT = 0
BOTTOM_STEP = 1
#: 自适应焊接常量表长度与数字上限。
ADPT_CONSTANT_COUNT = 222
ADPT_CONSTANT_LIMIT = 222
#: 应用开关的第一条/最后一条的下标。
APPLICATION_FLAGS = 1
#: 常量池里那几个关键字集合，逐个照抄。
CONFIG_KINDS = ("B_", "BX_", "E_", "EX_")
PALLET_TYPES = ("PALLET", "DEPALLET")
PALLET_ORDERS = ("RCL", "RLC", "CLR", "CRL", "LRC", "LCR")
PALLET_DIMENSIONS = ("ROWS", "COLUMNS", "LAYERS")
PALLET_MODES = ("LINE", "FREE")
PALLET_GROUP_MODES = ("FIX", "INTER")
PALLET_AUXILIARY = ("YES", "NO")
PALLET_ROUTE_HEADS = ("APPR", "RTRT")
PALLET_PATTERN_HEADS = ("PATTERN", "PTN")
BOTTOM_HEADS = ("BOTTOM", "BTM")
PATTERN_HEADS = ("PATTERN", "PTN")
TRUTH = ("TRUE", "FALSE")
HEADED_MODES = ("JOB", "PROCESS")
CYCLE_HEADS = ("CYCLE_REFERENCE", "CYCLE_TARGET")
EQUIPMENT_KINDS = ("SPOT", "ARC")
ANALOG_HEADS = ("PRO", "-", "FLO", "EQUIPMENT", "NUMBER", ":")
INTELLITRAK_HEADS = ("INTELLITRAK", "INTELLITRAK_SCHEDULE")
LOOSE_HEADS = ("CORNER_SPEED_HEADER", "PLTZ_MODE_HEADER")
WELD_BLOCKS = ("MPAS", "ADPT")
TRACKING_HEADS = ("TRACKING_PROCESS", "LINE_TRACK")
PAINT_TIMES = ("LAST_CYCLE_TIME", "LAST_GUN_ON_TIME")
LINE_TRACK_NUMBERS = ("LINE_TRACK_SCHEDULE_NUMBER", "LINE_TRACK_BOUNDARY_NUMBER")
DISPENSE_FIELDS = ("DEFAULT_USER_FRAME", "DEFAULT_TOOL_FRAME", "EQUIPMENT_NUMBER")
#: 焊接列表的条目数（原文常量池 7 / 9 / 5 / 8，按三种列表分派）。
WEAVE_VALUES = 7
OFFSET_VALUES = 9
SCHEDULE_VALUES = 5
PACKED_VALUES = 8
WELD_SIGNALS = 3
#: 段边界与收尾。
STATEMENT_END = ";"
COMMA = ","
COLON = ":"
EQUALS = "="
#: 名称允许的字符（原文常量池里的正则源串）。
IDENTIFIER_PATTERN = "[A-Za-z_][A-Za-z0-9_$]*"
IDENTIFIER_RE = re.compile(IDENTIFIER_PATTERN)
# ---------------------------------------------------------------- 公共零件
#: 原文 ``parser_base.PANEL_LEVELS`` 那三档。第 117 轮起面板那一条的形状只有一份，
#: 定义在 ``asbnmodels``（``PanelProblem`` 是 ``Diagnostic`` 的子类）；``asbnvalidation``
#: 只是把它转出来。这里先问 ``asbnvalidation``，问不到就直接问 ``asbnmodels`` ——
#: 两条路的都是**同一个**类对象与同一个字典对象，不再有第二份拷贝。
#: 第 118 轮起「等级词换中文、表里没有算提示」也只由 ``asbnmodels.panel_level`` 一处管。
try:  # pragma: no cover - 只是导入
    from asbnvalidation import PANEL_LEVELS, PanelProblem
except ImportError:  # pragma: no cover - 单独跑这一层时兜底
    from asbnmodels import PANEL_LEVELS, PanelProblem
from asbnmodels import panel_level


class _Stop(Exception):
    """原文的 ``_Stop``：常量池里 ``('stop',)`` 那几处用它打断一层读取。"""


def _integer(text):
    """原文的 ``_integer``：把一段数字源文本变成整数，带正负号。"""
    body = (text or "").strip()
    sign = 1
    if body[:1] in ("+", "-"):
        if body[0] == "-":
            sign = -1
        body = body[1:]
    value = 0
    for char in body:
        if not ("0" <= char <= "9"):
            break
        value = value * 10 + (ord(char) - 48)
    return sign * value


def _range_text(low, high):
    """范围话术的中间那段：只给下限时用「不小于 N」，否则「N～M」。"""
    if high >= NUMBER_VALUE_LIMIT:
        return M_RANGE_ATLEAST + str(low)
    return "%d%s%d" % (low, M_RANGE_TILDE, high)


class _Parser(asbnparserbase.Cursor):
    """原文 ``parser_base`` 那层的游标：第 115 轮起直接立在那一层上。

    游标这一段（两格预扫表、``peek`` / ``take`` / ``text`` / ``word`` / ``at`` /
    ``at_end`` / ``bracket_of`` / ``reference_length`` / ``field_end`` /
    ``find_separator``）现在从 ``asbnparserbase.Cursor`` 来，本类只剩报错：

    * ``report`` / ``reject`` / ``warn`` 记一条 ``PanelProblem``（面板那一列的
      六个字段），``note`` / ``unknown`` 只记旁注；
    * ``expect`` / ``expect_word`` 是「要求它出现」；
    * ``recover`` 跳到下一个分号之后（原文那个名字，语义见 ``NARROWED``）。

    ``asbndata.DataParser`` 与 ``asbnwelding.WeldingParser`` 拿的都是这一支，
    所以三支解析器共用 ``parser_base`` 那一份游标。
    """

    def __init__(self, tokens=None):
        asbnparserbase.Cursor.__init__(self, tokens)
        self.problems = []
        self.unknowns = []
        self.notes = []

    def report(self, level, message, rule, token=None):
        token = self.peek() if token is None else token
        if token is None:
            token = self.last
        line = getattr(token, "line", 0) or 0
        column = (getattr(token, "column", 0) or 0) + 1
        length = getattr(token, "length", 0) or 1
        self.problems.append(PanelProblem(panel_level(level), line,
                                          column, max(1, length), message, rule))
        return self.problems[-1]

    def reject(self, rule, message):
        """当前位置报一条错误，然后吃掉这个 token（原文 ``reject`` 的手感）。"""
        problem = self.report("error", message, rule)
        self.take()
        return problem

    def warn(self, rule, message):
        return self.report("warning", message, rule)

    def note(self, rule, message):
        """置信标记：原文 ``emit(..., 'static', confidence=...)`` 那一类旁注。"""
        self.notes.append((rule, message))
        return message

    def unknown(self, message, token=None, token_ids=None):
        """「仍需确认」的旁注（原文 ``unknown``），不进面板。"""
        self.unknowns.append(message)
        return message

    def expect(self, text, message, rule, level="error"):
        if self.at(text):
            self.take()
            return True
        self.report(level, message, rule)
        return False

    def expect_word(self, word, message, rule, level="error"):
        if self.word() == word.upper():
            self.take()
            return True
        self.report(level, message, rule)
        return False

    def recover(self, rule):
        """跳到下一个分号之后；没有分号就吃到语句尾。"""
        while self.more():
            token = self.take()
            if token is not None and token.text == STATEMENT_END:
                return True
        return False


# ---------------------------------------------------------------- 30 个方法
def application_integer(parser, rule, minimum=0, maximum=NUMBER_VALUE_LIMIT,
                        signed=False):
    """原文行 16（558 字节）：读一个整数，顺带卡上下限。

    局部变量是 ``rule minimum maximum signed negative token value bounds`` ——
    负号自己吃（``'-'`` 在常量池里），不是整数就记一句「源数值编码仍需确认」，
    再按「直接整数」报错。
    """
    negative = False
    if parser.at("-"):
        parser.take()
        negative = True
    token = parser.peek()
    if token is None or getattr(token, "kind", "") != "integer":
        if token is not None and getattr(token, "kind", "") == "unverified_number":
            parser.unknown(M_INT_SOURCE, token, NUMBER_TOKEN_IDS)
        parser.report("error", M_INT_DIRECT, rule, token)
        raise _Stop()
    value = _integer(token.text)
    parser.take()
    if negative:
        value = -value
    low, high = minimum, maximum
    if high < low:
        low, high = high, low
    if value < low or value > high:
        parser.report("error", M_RANGE_PREFIX + _range_text(low, high)
                      + M_RANGE_SUFFIX, rule, token)
    return value


def application_field_end(parser, rule):
    """原文行 35（328 字节）：一句「本该有分号」。"""
    if parser.at(STATEMENT_END):
        parser.take()
        return True
    parser.report("error", M_FIELD_END, rule)
    parser.recover(rule)
    return False


def application_number_field(parser, name, rule, maximum=BYTE_LIMIT, minimum=0):
    """原文行 41（244 字节）：``名字 : 数字 ;`` 三段式。"""
    parser.expect_word(name, M_NEEDS_PREFIX + name + M_NEEDS_SUFFIX, rule)
    if not parser.expect(COLON, name + M_AFTER_COLON_SPACE, rule):
        parser.recover(rule)
        return None
    value = application_integer(parser, rule, minimum, maximum, True)
    application_field_end(parser, rule)
    return value


def application_identifier(parser, rule):
    """原文行 48（268 字节）：这里要一个普通名称，不能是关键字或数字。"""
    token = parser.peek()
    ok = (token is not None and getattr(token, "kind", "") == "identifier"
          and IDENTIFIER_RE.fullmatch(token.text) is not None)
    if not ok:
        parser.unknown(M_IDENT_SOURCE, token)
        parser.report("error", M_IDENT_PLAIN, rule, token)
        raise _Stop()
    parser.take()
    return token.text


def application_float(parser, rule):
    """原文行 56（508 字节）：读一个浮点常量（整数也收，转成浮点）。"""
    negative = False
    if parser.at("-"):
        parser.take()
        negative = True
    token = parser.peek()
    if token is None or getattr(token, "kind", "") not in ("integer", "float"):
        if token is not None and getattr(token, "kind", "") == "unverified_number":
            parser.unknown(M_FLOAT_SOURCE, token, NUMBER_TOKEN_IDS)
        parser.report("error", M_FLOAT_DIRECT, rule, token)
        raise _Stop()
    value = float(token.text)
    parser.take()
    if negative:
        value = -value
    return float(value)


def application_cycle(parser):
    """原文行 71（622 字节）：``CYCLE_REFERENCE=n,n,...;``。

    第一个整数是条数（0 表示写满 12 个），少于 5 条报一句；后面逐个逗号分开。
    """
    head = parser.take()
    rule = RULE_CYCLE_REFERENCE
    head_text = "" if head is None else head.text.upper()
    if not parser.expect(EQUALS, head_text + M_CYCLE_EQUAL, rule):
        parser.recover(rule)
        return None
    first = application_integer(parser, rule, 0, CYCLE_SLOTS, False)
    count = CYCLE_SLOTS if first == 0 else first
    if count < CYCLE_MINIMUM:
        parser.report("error", M_CYCLE_COUNT, rule)
    for _ in range(max(0, count - 1)):
        if not parser.at(COMMA):
            break
        parser.take()
        if parser.at("-") or getattr(parser.peek(), "kind", "") in ("integer",
                                                                   "float"):
            application_integer(parser, RULE_CYCLE_TARGET, 0, CYCLE_LAST_INDEX,
                                True)
        else:
            application_float(parser, RULE_CYCLE_TARGET)
    if not parser.expect(STATEMENT_END, M_CYCLE_END, rule):
        parser.recover(rule)
    return count


def application_line_track(parser):
    """原文行 91（348 字节）：跟踪设置的三个字段。"""
    rule = RULE_LINE_TRACK
    parser.expect_word("LINE_TRACK", M_LT_HEAD, rule)
    parser.expect(STATEMENT_END, M_LT_TITLE_END, rule)
    for name in LINE_TRACK_NUMBERS:
        application_number_field(parser, name, rule, BYTE_LIMIT, 0)
    if parser.at(STATEMENT_END):
        parser.take()
        return
    head = parser.word()
    if head != "CONTINUE_TRACK_AT_PROG_END":
        parser.report("error", M_LT_CONTINUE_NEEDS, rule)
    parser.take()
    parser.expect(COLON, M_LT_CONTINUE_COLON, rule)
    value = parser.word()
    parser.take()
    if value not in TRUTH:
        parser.report("error", M_LT_CONTINUE_VALUE, rule)
    if not parser.expect(STATEMENT_END, M_LT_END, rule):
        parser.recover(rule)


def application_intellitrak(parser):
    """原文行 104（326 字节）：``INTELLITRAK SCHEDULE NUMBER : n ;``。"""
    rule = RULE_INTELLITRAK
    parser.take()
    parser.expect_word("SCHEDULE", M_IT_NEEDS_SCHEDULE, rule)
    parser.expect_word("NUMBER", M_IT_NEEDS_NUMBER, rule)
    parser.expect(COLON, M_IT_COLON, rule)
    value = application_integer(parser, rule, 0, BYTE_LIMIT + 1, False)
    parser.warn(rule, M_IT_BYTE)
    if not parser.expect(STATEMENT_END, M_IT_END, rule):
        parser.recover(rule)
    return value


def application_loose_enable(parser, field=None):
    """原文行 116（192 字节）：松散开关，头词后最多再吃四个 token。"""
    parser.take()
    for _ in range(4):
        if not parser.more() or parser.at(STATEMENT_END):
            break
        parser.take()
    if parser.at(STATEMENT_END):
        parser.take()
    return field


def application_pltz(parser):
    """原文行 124（810 字节）：姿控的三条声明。"""
    rule = RULE_PLTZ
    while parser.more() and not parser.at(STATEMENT_END):
        head = parser.word()
        if head == "PLTZ_MODE_ENABLE":
            parser.take()
            if not parser.expect(COLON, "PLTZ_MODE_ENABLE" + M_AFTER_COLON_SPACE,
                                 rule):
                break
            value = parser.word()
            parser.take()
            if value not in TRUTH:
                parser.report("error", M_PLTZ_ENABLE, rule)
        elif head == "J4TURN":
            parser.take()
            if parser.at("+", "-"):
                parser.take()
                if parser.word() == "PI":
                    parser.take()
                else:
                    parser.report("error", M_PLTZ_PI, rule)
            elif parser.word() == "ZERORAD":
                parser.take()
            else:
                parser.report("error", M_PLTZ_J4TURN, rule)
        elif head == "ORIENT":
            parser.take()
            value = parser.word()
            parser.take()
            if value not in ("UPWARDS", "DOWNWARDS"):
                parser.report("error", M_PLTZ_ORIENT, rule)
        else:
            break
    if not parser.expect(STATEMENT_END, M_PLTZ_END, rule):
        parser.recover(rule)


def application_dispense(parser, program_type=None):
    """原文行 149（1,928 字节）：涂胶入口 —— 跟踪、至多两个周期、PROCESS 或 JOB。"""
    rule = RULE_DISPENSE_ENTRY
    if parser.word() == "LINE_TRACK":
        application_line_track(parser)
    for _ in range(DISPENSE_CYCLE_LIMIT):
        if parser.word() not in CYCLE_HEADS:
            break
        application_cycle(parser)
    if parser.word() in CYCLE_HEADS:
        parser.reject(rule, M_DISPENSE_TWO_CYCLES)
    if parser.word() in HEADED_MODES:
        mode = parser.word()
        parser.take()
        if mode == "PROCESS":
            rule = RULE_DISPENSE_PROCESS
            parser.expect_word("DISPENSE_PROCESS", M_DISPENSE_PROCESS_HEAD, rule)
            if parser.word() == "INTELLITRAK_SCHEDULE":
                application_intellitrak(parser)
            for name in DISPENSE_FIELDS:
                if parser.word() != name:
                    continue
                parser.take()
                if not parser.expect(COLON, name + M_AFTER_COLON_SPACE, rule):
                    parser.recover(rule)
                    continue
                application_integer(parser, rule, 0, BYTE_LIMIT, False)
                parser.warn(rule, M_DISPENSE_BYTE)
                if not parser.expect(STATEMENT_END, M_DISPENSE_PROCESS_END, rule):
                    parser.recover(rule)
            return
        rule = RULE_DISPENSE_JOB
        parser.expect_word("DISPENSE_JOB", M_DISPENSE_JOB_HEAD, rule)
        if parser.word() != "PART_ID":
            parser.reject(rule, M_PART_ID_MISSING)
        else:
            parser.take()
            parser.expect(COLON, M_PART_ID_COLON, rule)
            application_integer(parser, rule, 0, BYTE_LIMIT, False)
            if not parser.expect(STATEMENT_END, M_PART_ID_END, rule):
                parser.recover(rule)
        return
    if parser.more() and not parser.at(STATEMENT_END):
        parser.unknown(M_DISPENSE_REST)
        parser.recover(rule)


def application_paint_process(parser):
    """原文行 192（2,508 字节）：喷涂过程的时间、预置与跟踪。"""
    rule = RULE_PAINT_TIMES
    if parser.word() == "LINE_TRACK":
        application_line_track(parser)
    parser.expect_word("PAINT_PROCESS", M_PAINT_PROCESS_HEAD, rule)
    parser.expect(STATEMENT_END, M_PAINT_PROCESS_TITLE_END, rule)
    for name in PAINT_TIMES:
        parser.expect_word(name, M_PAINT_TIME_NEEDS + name + M_NEEDS_SUFFIX, rule)
        parser.expect(COLON, name + M_AFTER_COLON_SPACE, rule)
        if parser.word() == "UNINIT":
            parser.take()
            if not parser.expect("*", M_PAINT_UNINIT_STAR, rule):
                parser.recover(rule)
                continue
            for _ in range(PAINT_UNINIT_REST):
                if not parser.expect("*", M_PAINT_UNINIT_EIGHT, rule):
                    break
        else:
            application_float(parser, rule)
        application_field_end(parser, rule)
    rule = RULE_PAINT_FIELDS
    while parser.word().startswith("PRESET_"):
        name = parser.take().text
        parser.expect(COLON, M_PRESET_COLON, rule)
        application_float(parser, RULE_PAINT_PRESET)
        application_field_end(parser, RULE_PAINT_PRESET)
        del name
    if parser.word() == "TRACKING_PROCESS":
        rule = RULE_PAINT_TRACKING
        parser.take()
        parser.expect(COLON, M_TRACKING_COLON, rule)
        value = parser.word()
        parser.take()
        if value not in ("YES", "NO"):
            parser.report("error", M_TRACKING_VALUE, rule)
        elif value == "YES":
            parser.warn(rule, M_TRACKING_DEVICE)
        if not parser.expect(STATEMENT_END, M_TRACKING_END, rule):
            parser.recover(rule)
    if parser.word() == "LINE_TRACK":
        for name in LINE_TRACK_NUMBERS:
            application_number_field(parser, name, rule, BYTE_LIMIT, 0)
        if parser.word() == "CONTINUE_TRACK_AT_PROG_END":
            parser.take()
            parser.expect(COLON, M_TRACKING_CONTINUE_COLON, rule)
            value = parser.word()
            parser.take()
            if value not in TRUTH:
                parser.report("error", M_LT_CONTINUE_VALUE, rule)
        else:
            parser.report("error", M_TRACKING_CONTINUE_NEEDS, rule)


def application_paint_job(parser):
    """原文行 256（1,494 字节）：喷涂作业 —— 六个开启器加十六组修补数据。"""
    rule = RULE_PAINT_OPENERS
    parser.expect_word("PAINT_JOB", M_PAINT_JOB_HEAD, rule)
    opened = 0
    for _ in range(PAINT_OPENERS):
        if not parser.word().startswith("OPENER_"):
            break
        parser.take()
        if not parser.expect(COLON, M_OPENER_COLON, rule):
            parser.recover(rule)
            continue
        application_identifier(parser, rule)
        parser.note(rule, M_OPENER_BYTES)
        parser.warn(rule, M_OPENER_BYTES)
        if not parser.expect(STATEMENT_END, M_OPENER_END, rule):
            parser.recover(rule)
        opened += 1
    if opened != PAINT_OPENERS:
        parser.report("error", M_OPENERS_SIX, rule)
    rule = RULE_PAINT_PANELS
    panels = 0
    for _ in range(PAINT_PANELS):
        if not parser.word().startswith("REPAIR_PANEL_DATA_"):
            break
        parser.take()
        if not parser.expect("[", M_PANEL_LBRACKET, rule):
            parser.recover(rule)
            continue
        application_integer(parser, rule, 1, PAINT_PANELS, False)
        parser.expect("]", M_PANEL_RBRACKET, rule)
        if not parser.expect(STATEMENT_END, M_PANEL_TITLE_END, rule):
            parser.recover(rule)
        for name in PAINT_TIMES + LINE_TRACK_NUMBERS:
            application_number_field(parser, name, rule, BYTE_LIMIT, 0)
        panels += 1
    if parser.more() and not parser.at(STATEMENT_END):
        parser.unknown(M_PAINT_JOB_NEXT)


def application_weld_read(parser, rule, count):
    """原文行 288（178 字节）：连读 ``count`` 个焊接数据 token。"""
    values = []
    for _ in range(count):
        if not parser.more() or parser.at(STATEMENT_END):
            parser.unknown(M_WELD_READ_EDGE)
            raise _Stop()
        values.append(parser.take())
    return values


def application_weld_value(parser, token, rule, kinds=("integer", "float")):
    """原文行 296（448 字节）：把一个焊接数据 token 变成数值。"""
    kind = getattr(token, "kind", "")
    if kind == "unverified_number":
        parser.unknown(M_WELD_SOURCE, token, NUMBER_TOKEN_IDS)
        raise _Stop()
    if kind not in kinds:
        parser.report("error", M_WELD_VALUE_EARLY, rule, token)
        return False
    if rule == RULE_MPAS_STATE:
        parser.note(rule, M_MPAS_STATE_TOKEN)
    if kind == "float":
        return float(token.text)
    return _integer(token.text)


def application_weld_values(parser, weave=None, offset=None, packed=None, rule=None):
    """原文行 317（638 字节）：三种焊接列表（编织 / 偏移 / 打包）。"""
    rule = rule or RULE_WEAVE_VALUES
    count = WEAVE_VALUES
    kinds = ("integer", "float")
    if offset:
        rule, count, kinds = RULE_MPAS_OFFSET, OFFSET_VALUES, ("float", "-")
    elif packed:
        rule, count, kinds = RULE_WELD_VALUES, PACKED_VALUES, ("float",)
    values = []
    for i in range(count):
        if i:
            if not parser.at(COMMA):
                break
            parser.take()
        token = parser.peek()
        if token is None:
            break
        if token.text == "-":
            parser.unknown(M_WELD_SOLO_MINUS, token)
            parser.take()
            values.append(-1)
            continue
        values.append(application_weld_value(parser, token, rule, kinds))
        parser.take()
    parser.note(rule, M_WELD_MINUS_KIND)
    if packed:
        parser.warn(RULE_WELD_VALUES, M_ADAPTIVE_BYTE)
        parser.note(rule, M_ADAPTIVE_PACKED)
    return values


def application_mpas(parser, context=None):
    """原文行 345（1,390 字节）：多层焊接的状态槽与层数据。"""
    rule = RULE_MPAS_STATE
    parser.take()
    parser.unknown(M_MPAS_HEAD_EARLY)
    state = {}
    for _ in range(4):
        if parser.at_end():
            break
        name = parser.word()
        parser.take()
        if not parser.expect(COLON, name + M_AFTER_COLON_SPACE, rule):
            break
        token = parser.peek()
        if token is None:
            break
        state[name] = application_weld_value(parser, token, rule, ("integer",))
        parser.take()
        parser.warn(rule, M_MPAS_STATE_16)
    parser.expect(STATEMENT_END, M_APPL_END, rule)
    rule = RULE_MPAS_PASSES
    passes = state.get("MPAS_NUM_PASSES", 0)
    if passes > BYTE_LIMIT:
        parser.warn(rule, M_MPAS_PASSES_255)
        parser.unknown(M_MPAS_PASSES_REST)
        raise _Stop()
    sections = {}
    for _ in range(passes or 0):
        if parser.word() not in ("PASS_WEAV_SCH", "PASS_PASS_OFS"):
            break
        name = parser.take().text.upper()
        parser.expect(COLON, name + M_AFTER_COLON_SPACE, RULE_MPAS_PASSES)
        value = application_integer(parser, RULE_MPAS_PASS_INDEX, 1, BYTE_LIMIT, False)
        sections[name] = value - 1
        parser.warn(RULE_MPAS_PASS_INDEX, M_MPAS_PASS_INDEX)
        application_weld_values(parser, weave=(name == "PASS_WEAV_SCH"),
                                offset=(name == "PASS_PASS_OFS"), rule=RULE_MPAS_PASSES)
        if not parser.expect(STATEMENT_END, M_MPAS_LIST_EARLY, RULE_MPAS_PASSES):
            parser.recover(RULE_MPAS_PASSES)
    if passes:
        parser.unknown(M_MPAS_PASS_EARLY)
    return {"state": state, "sections": sections}


def application_adpt(parser, context=None):
    """原文行 396（698 字节）：自适应焊接的四个块。"""
    rule = RULE_ADPT_BLOCKS
    parser.take()
    parser.unknown(M_ADPT_HEAD_EARLY)
    blocks = []
    for _ in range(4):
        head = parser.word()
        if head == "ADPT_WELD":
            application_adpt_weld(parser)
        elif head == "ADPT_JOINT":
            application_adpt_joint(parser)
        elif head == "ADPT_CONST":
            application_adpt_constants(parser)
        elif head == "ADPT_PASS_DATA":
            passes = 0 if not context else context.get("passes", 0)
            if not passes:
                parser.unknown(M_ADPT_PASS_COUNT)
                raise _Stop()
            for _ in range(passes):
                application_weld_values(parser, packed=True, rule=RULE_ADPT_PASS)
        else:
            break
        if not parser.expect(STATEMENT_END, M_ADPT_BLOCK_EARLY, rule):
            parser.recover(rule)
            break
        blocks.append(head)
    parser.unknown(M_ADPT_PASS_EARLY)
    return blocks


def application_adpt_weld(parser):
    """原文行 425（400 字节）：``ADPT_WELD`` 那四五个槽。"""
    rule = RULE_ADPT_WELD
    parser.take()
    for _ in range(4):
        if parser.at_end():
            break
        application_weld_value(parser, parser.peek(), rule, ("integer",))
        parser.take()
    application_weld_values(parser, weave=True, rule=rule)
    if not parser.expect(STATEMENT_END, M_ADPT_BLOCK_EARLY, rule):
        parser.recover(rule)


def application_adpt_joint(parser):
    """原文行 440（370 字节）：``ADPT_JOINT`` 的三组值。"""
    rule = RULE_ADPT_JOINT
    parser.take()
    for _ in range(3):
        if parser.at_end():
            break
        application_weld_values(parser, packed=True, rule=rule)
        application_weld_value(parser, parser.peek(), rule, ("integer",))
        parser.take()
    if not parser.expect(STATEMENT_END, M_ADPT_BLOCK_EARLY, rule):
        parser.recover(rule)


def application_adpt_constants(parser):
    """原文行 455（384 字节）：``ADPT_CONST`` 的常量表。"""
    rule = RULE_ADPT_CONSTANTS
    parser.take()
    index = 0
    while not parser.at_end() and index < ADPT_CONSTANT_COUNT:
        token = parser.peek()
        if token is None or getattr(token, "kind", "") not in ("integer", "float"):
            parser.unknown(M_ADPT_BLOCK_EARLY, token)
            break
        parser.take()
        index += 1
    application_integer(parser, rule, 0, ADPT_CONSTANT_LIMIT, True)
    if not parser.expect(STATEMENT_END, M_ADPT_BLOCK_EARLY, rule):
        parser.recover(rule)
    return index


def application_pallet_integer(parser, rule, bits=PALLET_REGISTER_BITS, signed=False):
    """原文行 470（204 字节）：码垛整数，装不进 ``bits`` 位就提醒一句。"""
    high = (1 << (bits - 1)) - 1 if signed else (1 << bits) - 1
    low = -(1 << (bits - 1)) if signed else 0
    value = application_integer(parser, RULE_PALLET_ROUTE_COUNTS, low, high, signed)
    encoded = value & ((1 << bits) - 1)
    fits = low <= value <= high
    if not fits:
        parser.warn(rule, M_PALLET_LOW_PREFIX + str(bits) + M_PALLET_LOW_SUFFIX)
    return encoded


def application_pallet_dimension(parser, name, rule):
    """原文行 478（1,154 字节）：``ROWS = [ n , 模式 ] ;`` 这种尺寸字段。"""
    parser.expect_word(name, M_PALLET_NEEDS + name + M_NEEDS_SUFFIX, rule)
    if not parser.expect(EQUALS, name + M_PALLET_AFTER_EQUAL, rule):
        parser.recover(rule)
        return None
    if not parser.expect("[", name + M_PALLET_LBRACKET, rule):
        parser.recover(rule)
        return None
    size = application_pallet_integer(parser, rule, DIMENSION_BITS, False)
    mode = None
    consumed = 0
    layers_per_pattern = DIMENSION_LAYERS_DEFAULT
    while parser.more() and not parser.at("]"):
        if parser.at(COMMA):
            parser.take()
            continue
        head = parser.word()
        if head in PALLET_MODES and consumed == 0:
            mode = head
            parser.take()
        elif head in PALLET_GROUP_MODES and consumed <= 1:
            mode = mode or head
            parser.take()
        elif head == "LAYERS":
            parser.take()
            value = application_pallet_integer(parser, rule, 16, False)
            layers_per_pattern = max(1, value & DIMENSION_LAYERS_MASK)
            parser.warn(rule, M_DIMENSION_LAYERS)
        elif getattr(parser.peek(), "kind", "") == "integer":
            application_pallet_integer(parser, rule, DIMENSION_BITS, False)
        else:
            break
        consumed += 1
    parser.expect("]", name + M_PALLET_RBRACKET, rule)
    if not parser.expect(STATEMENT_END, name + M_PALLET_END, rule):
        parser.recover(rule)
    return {"name": name, "size": size, "mode": mode,
            "layers_per_pattern": layers_per_pattern}


def application_pallet_config(parser, index=0, registers=None):
    """原文行 514（2,982 字节）：一条码垛配置（``CONFIG:PALLETIZING-B_1`` 起）。

    局部变量表里是 ``kind token value comment register order name dimensions
    auxiliary option route_counts patterns bottom_count …`` —— 也就是先认身份，
    再逐个认 TYPE / INCR / REG / ORDER / AUXILIARY / APPR·RTRT / PATTERN。
    """
    registers = set() if registers is None else registers
    rule = RULE_PALLET_IDENTITY
    parser.expect_word("CONFIG", M_CONFIG_HEAD, rule)
    parser.expect(COLON, M_CONFIG_COLON, rule)
    parser.expect_word("PALLETIZING", M_CONFIG_PALLETIZING, rule)
    kind = None
    if parser.at("-"):
        parser.take()
        token = parser.peek()
        prefix = (token.text if token is not None else "").upper()
        if prefix not in CONFIG_KINDS:
            parser.report("error", M_CONFIG_KIND, rule)
        else:
            kind = prefix
        parser.take()
        number = application_pallet_integer(parser, rule, 8, False)
        if (number & BYTE_LIMIT) != (index & BYTE_LIMIT):
            parser.report("error", M_CONFIG_NUMBER, rule)
    if parser.at('"'):
        parser.take()
        while parser.more() and not parser.at('"'):
            parser.take()
        parser.take()
    else:
        parser.report("error", M_CONFIG_QUOTE, rule)
    parser.expect(STATEMENT_END, M_CONFIG_END, rule)
    rule = RULE_PALLET_SCALARS
    config = {"kind": kind, "type": None, "incr": None, "register": None,
              "order": None, "auxiliary": None, "dimensions": [],
              "route_counts": {}, "patterns": 0, "bottom": 0}
    while parser.more() and not parser.at(STATEMENT_END):
        head = parser.word()
        if head == "TYPE":
            parser.take()
            parser.expect(EQUALS, M_CONFIG_TYPE_EQUAL, rule)
            value = parser.word()
            parser.take()
            if value not in PALLET_TYPES:
                parser.report("error", M_CONFIG_TYPE_VALUE, rule)
            config["type"] = value
            if not parser.expect(STATEMENT_END, M_CONFIG_TYPE_END, rule):
                parser.recover(rule)
        elif head == "INCR":
            parser.take()
            parser.expect(EQUALS, M_CONFIG_INCR_EQUAL, rule)
            config["incr"] = application_pallet_integer(parser, rule, 16, True)
            if not parser.expect(STATEMENT_END, M_CONFIG_INCR_END, rule):
                parser.recover(rule)
        elif head == "REG":
            parser.take()
            parser.expect(EQUALS, M_CONFIG_REG_EQUAL, rule)
            value = application_pallet_integer(parser, RULE_PALLET_REGISTER, 7, False)
            register = value & PALLET_REGISTER_MASK
            parser.warn(RULE_PALLET_REGISTER, M_CONFIG_REG_SEVEN)
            if register in registers:
                parser.report("error", M_CONFIG_REG_DUPLICATE + str(register)
                              + M_CONFIG_REG_DUPLICATE_TAIL, RULE_PALLET_REGISTER)
            registers.add(register)
            config["register"] = register
            if not parser.expect(STATEMENT_END, M_CONFIG_REG_END, rule):
                parser.recover(rule)
        elif head == "ORDER":
            parser.take()
            parser.expect(EQUALS, M_CONFIG_ORDER_EQUAL, rule)
            value = parser.word()
            parser.take()
            if value not in PALLET_ORDERS:
                parser.report("error", M_CONFIG_ORDER_VALUE, rule)
            config["order"] = value
            if not parser.expect(STATEMENT_END, M_CONFIG_ORDER_END, rule):
                parser.recover(rule)
        elif head == "AUXILIARY":
            parser.take()
            parser.expect(EQUALS, M_CONFIG_AUX_EQUAL, rule)
            parser.expect("[", M_CONFIG_AUX_LBRACKET, rule)
            value = parser.word()
            parser.take()
            if value not in PALLET_AUXILIARY:
                parser.report("error", M_CONFIG_AUX_VALUE, rule)
            parser.expect(COMMA, M_CONFIG_AUX_VALUE, rule)
            option = parser.word()
            parser.take()
            if option not in PALLET_GROUP_MODES:
                parser.report("error", M_CONFIG_AUX_FIX, rule)
            parser.expect("]", M_CONFIG_AUX_RBRACKET, rule)
            config["auxiliary"] = (value, option)
            if not parser.expect(STATEMENT_END, M_CONFIG_AUX_END, rule):
                parser.recover(rule)
        elif head in PALLET_ROUTE_HEADS:
            parser.take()
            parser.expect(EQUALS, head + M_PALLET_AFTER_EQUAL, rule)
            counts = {}
            for name in PALLET_DIMENSIONS:
                if parser.word() != name:
                    continue
                parser.take()
                counts[name] = application_pallet_integer(parser, rule, 16, False)
            config["route_counts"][head] = counts
            if not parser.expect(STATEMENT_END, head + M_CONFIG_APPR_END, rule):
                parser.recover(rule)
        elif head in PALLET_PATTERN_HEADS:
            parser.take()
            if not parser.expect(EQUALS, M_CONFIG_PATTERN_EQUAL, rule):
                parser.recover(rule)
                break
            config["patterns"] = application_integer(parser, rule, 1, BYTE_LIMIT,
                                                     False)
            if not parser.expect(STATEMENT_END, M_CONFIG_PATTERN_END, rule):
                parser.recover(rule)
        elif head in PALLET_DIMENSIONS:
            name = parser.take().text.upper()
            config["dimensions"].append(application_pallet_dimension(parser, name, rule))
        else:
            parser.report("error", M_PALLET_NEEDS + head + M_NEEDS_SUFFIX, rule)
            parser.recover(rule)
            break
    return config


def application_pallet_position(parser, rule=RULE_PALLET_ROUTES):
    """原文行 602（520 字节）：``{GP:n,UF:…,UT:…,x,y,z,…}`` 这样一个位置。"""
    parser.expect("{", M_POSITION_LBRACE, rule)
    parser.expect_word("GP", M_POSITION_GP, rule)
    parser.expect(COLON, M_POSITION_GP_COLON, rule)
    group = application_integer(parser, rule, 0, PALLET_REGISTER_MASK, False)
    parser.expect(COMMA, M_POSITION_COMMA, rule)
    frames = []
    for name in ("UF", "UT"):
        if parser.word() != name:
            continue
        parser.take()
        parser.expect(COLON, name + M_POSITION_FRAME_COLON, rule)
        frames.append(application_integer(parser, rule, 0, PALLET_REGISTER_MASK,
                                          False))
        if not parser.at("}"):
            parser.expect(COMMA, name + M_POSITION_COMMA, rule)
    while parser.more() and not parser.at("}"):
        if parser.at(COMMA):
            parser.take()
            continue
        if getattr(parser.peek(), "kind", "") in ("integer", "float"):
            application_float(parser, rule)
            continue
        break
    parser.expect("}", M_POSITION_RBRACE, rule)
    if not parser.expect(STATEMENT_END, M_POSITION_END, rule):
        parser.recover(rule)
    return {"group": group, "frames": frames}


def application_pallet_bottom(parser, count=0, rule=RULE_PALLET_BOTTOM):
    """原文行 617（548 字节）：底部位置（``BOTTOM: P[0,0,0] {…};``）。"""
    head = parser.word()
    if head not in BOTTOM_HEADS:
        parser.reject(rule, M_BOTTOM_HEAD)
        return 0
    parser.take()
    parser.expect(COLON, M_BOTTOM_COLON, rule)
    actual = 0
    for _ in range(max(0, count)):
        if parser.word() != "P":
            parser.reject(rule, M_BOTTOM_P)
            break
        parser.take()
        parser.expect("[", M_BOTTOM_LBRACKET, rule)
        for i in range(BOTTOM_NUMBERS):
            application_pallet_integer(parser, rule, PATTERN_AXIS_BITS, False)
            if i < BOTTOM_LAST_INDEX:
                parser.expect(COMMA, M_BOTTOM_THREE, rule)
        parser.expect("]", M_BOTTOM_RBRACKET, rule)
        application_pallet_position(parser, rule)
        actual += 1
    if actual != count:
        parser.report("error", M_BOTTOM_COUNT + str(count) + M_BOTTOM_COUNT_MIDDLE
                      + str(actual) + M_BOTTOM_COUNT_TAIL, RULE_PALLET_BOTTOM_COUNT)
    return actual


def application_pallet_patterns(parser, count=0, rule=RULE_PALLET_PATTERNS):
    """原文行 639（1,176 字节）：``PATTERN:`` 下面每个图案三个轴选择值。"""
    parser.expect_word("PATTERN", M_PATTERN_HEAD, rule)
    parser.expect(COLON, M_PATTERN_COLON, rule)
    seen = set()
    for _ in range(max(0, count)):
        head = parser.word()
        if head not in PATTERN_HEADS:
            parser.reject(rule, M_PATTERN_HEAD)
            break
        parser.take()
        parser.expect("[", M_PATTERN_LBRACKET, rule)
        number = application_integer(parser, rule, 1, BYTE_LIMIT, False)
        if number in seen:
            parser.report("error", M_PATTERN_DUPLICATE, rule)
        seen.add(number)
        endpoint = parser.text()
        if endpoint not in ("]", "=", "["):
            parser.report("error", M_PATTERN_AFTER + endpoint + M_NEEDS_SUFFIX, rule)
        for axis in range(PATTERN_AXIS_COUNT):
            if parser.at("]"):
                break
            if parser.at(COMMA):
                parser.take()
            token = parser.peek()
            if token is None:
                break
            if token.text in ("*", "-"):
                parser.take()
                if getattr(parser.peek(), "kind", "") == "integer":
                    parser.take()
                parser.warn(rule, M_PATTERN_AXIS_SEVEN)
            elif getattr(token, "kind", "") == "integer":
                value = application_integer(parser, rule, 0, SHORT_LIMIT, False)
                if value > SEVEN_BIT_LIMIT:
                    parser.warn(rule, M_PATTERN_AXIS_16)
            else:
                break
            del axis
        if not parser.at("]"):
            parser.report("error", M_PATTERN_THREE, rule)
        parser.expect("]", M_PATTERN_RBRACKET, rule)
        if not parser.expect(STATEMENT_END, M_PATTERN_END, rule):
            parser.recover(rule)
    if count and len(seen) != count:
        parser.report("error", M_PATTERN_COVER, rule)
    return seen


def application_pallet_routes(parser, patterns=0, counts=None, rule=None):
    """原文行 680（1,384 字节）：``ROUTE:`` 下面的路径块。"""
    rule = RULE_PALLET_ROUTES if rule is None else rule
    parser.expect_word("ROUTE", M_ROUTE_HEAD, rule)
    parser.expect(COLON, M_ROUTE_COLON, rule)
    total = 0
    if counts:
        total = sum(value for value in counts.values() if isinstance(value, int))
        parser.note(rule, M_ROUTE_BYTE)
        if total > SEVEN_BIT_LIMIT:
            parser.warn(rule, M_ROUTE_BYTE)
    blocks = 0
    while parser.word() in PALLET_ROUTE_HEADS:
        head = parser.take().text.upper()
        parser.expect("[", M_ROUTE_LBRACKET, rule)
        if not parser.expect_word(head, head + M_NEEDS_SUFFIX, rule):
            parser.recover(rule)
            continue
        parser.expect("]", M_ROUTE_RBRACKET, rule)
        parser.expect("{", M_ROUTE_LBRACE, rule)
        for _ in range(WELD_SIGNALS):
            application_pallet_position(parser, rule)
        parser.expect("}", M_ROUTE_RBRACE, rule)
        if not parser.expect(STATEMENT_END, M_ROUTE_END, rule):
            parser.recover(rule)
        blocks += 1
    if patterns > 1 and not blocks:
        parser.report("error", M_ROUTE_MULTI, rule)
    parser.unknown(M_ROUTE_ANNOTATION)
    return blocks


def application_pallet(parser, registers=None):
    """原文行 717（386 字节）：``PALLETIZING[n];`` 之后再读四段。"""
    rule = RULE_PALLET_HEADER
    parser.expect_word("PALLETIZING", M_PALLET_HEAD, rule)
    parser.expect("[", M_PALLET_TITLE_LBRACKET, rule)
    index = application_pallet_integer(parser, rule, 8, False)
    parser.expect("]", M_PALLET_TITLE_RBRACKET, rule)
    parser.expect(STATEMENT_END, M_PALLET_TITLE_END, rule)
    parser.unknown(M_PALLET_STORAGE)
    parser.note(RULE_PALLET_STORAGE, M_PALLET_STORAGE)
    config = application_pallet_config(parser, index, registers)
    bottom = application_pallet_bottom(parser, config.get("bottom", 0),
                                       RULE_PALLET_BOTTOM)
    patterns = application_pallet_patterns(parser, config.get("patterns", 0))
    routes = application_pallet_routes(parser, config.get("patterns", 0),
                                       config.get("route_counts"))
    return {"index": index, "config": config, "bottom": bottom,
            "patterns": patterns, "routes": routes}


#: 应用总入口认的开关名（原文常量池里的那几个 ``*_HEADER`` / ``ENABLE_*``）。
APPLICATION_FLAG_HEADS = ("AUTO_SINGULARITY_HEADER", "ENABLE_SINGULARITY_AVOIDANCE",
                          "ENABLE_CORNER_SPEED", "AUTOZONE_ENABLED")


def _application_equipment(parser, kind, rule):
    """``application`` 里焊接设备那一段（原文是内联代码，这里拆成帮手）。"""
    parser.take()
    parser.expect_word("EQUIPMENT", M_WELD_EQUIPMENT_NAME, rule)
    parser.expect_word("ARC", M_ARC_SLOT_COMMA, rule)
    slots = []
    while parser.more() and not parser.at(STATEMENT_END):
        if parser.at(COMMA):
            parser.take()
            continue
        if parser.at("*"):
            parser.take()
            slots.append(None)
            continue
        if parser.word() == "NUMBER":
            parser.take()
            parser.expect(COLON, M_WELD_NUMBER_COLON, rule)
            value = application_integer(parser, rule, 0, BYTE_LIMIT, False)
            parser.warn(RULE_EQUIPMENT_BYTES, M_WELD_NUMBER_BYTE)
            slots.append(value)
            continue
        parser.report("error", M_WELD_NUMBER, rule)
        parser.take()
    parser.expect(STATEMENT_END, M_APPL_END, rule)
    return {"kind": kind, "slots": slots}


def _application_autozone(parser):
    """``AUTOZONE_ENABLED / AUTOZONE_SCHEDULE_NUMBER`` 这两句。"""
    rule = RULE_AUTOZONE
    while parser.word() in ("AUTOZONE_ENABLED", "AUTOZONE_SCHEDULE_NUMBER"):
        head = parser.take().text.upper()
        if head == "AUTOZONE_ENABLED":
            parser.expect(COLON, M_AUTOZONE_ENABLED_COLON, rule)
            if not parser.more():
                parser.report("error", M_AUTOZONE_ENABLED_VALUE, rule)
            value = parser.word()
            parser.take()
            if value not in TRUTH:
                parser.report("error", M_AUTOZONE_ENABLED_VALUE, rule)
            if not parser.expect(STATEMENT_END, M_AUTOZONE_ENABLED_END, rule):
                parser.recover(rule)
        else:
            parser.expect(COLON, M_AUTOZONE_SCHEDULE_COLON, rule)
            application_integer(parser, rule, 0, BYTE_LIMIT, False)
            if not parser.expect(STATEMENT_END, M_AUTOZONE_END, rule):
                parser.recover(rule)


def _application_analog(parser):
    """``ANALOG PRO / FLO / EQUIPMENT NUMBER`` 这一句。"""
    rule = RULE_ANALOG
    while parser.more() and not parser.at(STATEMENT_END):
        if parser.at(COMMA):
            parser.take()
            continue
        head = parser.word()
        if head in ("PRO", "FLO", "EQUIPMENT", "NUMBER"):
            parser.take()
            continue
        if head:
            parser.report("error", M_ANALOG_NEEDS + head + M_NEEDS_SUFFIX, rule)
            break
        parser.take()
    if not parser.expect(STATEMENT_END, M_APPL_END, rule):
        parser.recover(rule)


def _application_zptm(parser):
    """``ZPTM_MOTION_OPTIMIZATION`` 这一句。"""
    rule = RULE_ZPTM
    parser.take()
    parser.expect(STATEMENT_END, M_ZPTM_END, rule)
    return rule


def application(parser, program_type=None, mode=None, weld_context=None,
                pallet_registers=None):
    """原文行 731（3,864 字节）：``/APPL`` 段的语句总入口。

    局部变量表是 ``flags head value rule token word name maximum context`` ——
    先收一串 ``TRUE``/``FALSE`` 开关，再按头词分派到上面各段。
    """
    rule = RULE_APPLICATION_FLAGS
    flags = set()
    while parser.word() in APPLICATION_FLAG_HEADS:
        head = parser.take().text.upper()
        parser.expect(COLON, head + M_AFTER_COLON_SPACE, rule)
        value = parser.word()
        parser.take()
        if value not in TRUTH:
            parser.report("error", M_FLAG_VALUE, rule)
        elif value == "TRUE":
            flags.add(head)
        if not parser.expect(STATEMENT_END, M_APPL_END, rule):
            parser.recover(rule)
    head = parser.word()
    if not head:
        return None
    if head in HEADED_MODES:
        parser.unknown(M_DISPATCH_SOURCE)
        parser.note(RULE_DISPATCH_SCOPE, M_DISPATCH_SOURCE)
        return application_dispense(parser, program_type)
    if head in CYCLE_HEADS:
        return application_cycle(parser)
    if head in ("SPOT", "ARC"):
        kind_rule = RULE_SPOT_EQUIPMENT if head == "SPOT" else RULE_ARC_EQUIPMENT
        return _application_equipment(parser, head, kind_rule)
    if head == "WELDING":
        parser.take()
        parser.expect_word("EQUIPMENT", M_WELD_EQUIPMENT_HEAD, rule)
        return _application_equipment(parser, "WELDING", RULE_ARC_EQUIPMENT)
    if head in ("AUTOZONE_INTERFERENCE_AVOID", "AUTOZONE_ENABLED",
                "AUTOZONE_SCHEDULE_NUMBER"):
        if head == "AUTOZONE_INTERFERENCE_AVOID":
            parser.take()
            parser.expect(STATEMENT_END, M_AUTOZONE_END, RULE_AUTOZONE)
        return _application_autozone(parser)
    if head == "ANALOG":
        return _application_analog(parser)
    if head in INTELLITRAK_HEADS:
        return application_intellitrak(parser)
    if head == "ZPTM_MOTION_OPTIMIZATION":
        return _application_zptm(parser)
    if head == "LINE_TRACK":
        return application_line_track(parser)
    if head in LOOSE_HEADS:
        return application_loose_enable(parser, head)
    if head == "PLTZ_MODE_ENABLE" or head in ("J4TURN", "ORIENT"):
        return application_pltz(parser)
    if head == "PAINT_PROCESS":
        return application_paint_process(parser)
    if head == "PAINT_JOB":
        return application_paint_job(parser)
    if head == "MPAS":
        return application_mpas(parser, weld_context)
    if head == "ADPT":
        return application_adpt(parser, weld_context)
    if head == "PALLETIZING":
        return application_pallet(parser, pallet_registers)
    parser.unknown(M_APPL_REST)
    parser.report("error", M_APPL_END, rule)
    parser.recover(rule)
    return None


#: 头词 → 方法（原文 ``application`` 里那一串比较，这里摆成表）。
DISPATCH = {
    "CYCLE_REFERENCE": application_cycle,
    "CYCLE_TARGET": application_cycle,
    "LINE_TRACK": application_line_track,
    "INTELLITRAK": application_intellitrak,
    "INTELLITRAK_SCHEDULE": application_intellitrak,
    "CORNER_SPEED_HEADER": application_loose_enable,
    "PLTZ_MODE_HEADER": application_loose_enable,
    "PLTZ_MODE_ENABLE": application_pltz,
    "J4TURN": application_pltz,
    "ORIENT": application_pltz,
    "PAINT_PROCESS": application_paint_process,
    "PAINT_JOB": application_paint_job,
    "MPAS": application_mpas,
    "ADPT": application_adpt,
    "PALLETIZING": application_pallet,
}
DISPATCH_HEADS = tuple(DISPATCH)


# ---------------------------------------------------------------- 对外入口
def statement_problems(tokens):
    """一条 ``/APPL`` 语句 → 若干 ``PanelProblem``（和面板同一个形）。"""
    parser = _Parser(tokens)
    try:
        application(parser)
    except _Stop:
        pass
    return parser.problems


def section_tokens(content):
    """把 ``/APPL`` 段里的 token 按出现顺序接成一条流。

    原文那层 parser 就是一条 ``self.tokens`` 加一个 ``self.index``，字段之间
    用分号隔开、并不另起语句；所以复刻也接成一条流，行号列号才落在原文位置。
    """
    tokens = []
    inside = False
    for statement in asbnlexer.logical_statements(content or ""):
        prefix = (getattr(statement, "prefix", None) or "").upper()
        name = prefix.lstrip("/")
        if name == "APPL":
            inside = True
            continue
        if name in ("MN", "POS", "END", "ATTR", "PROG"):
            inside = False
            continue
        if not inside or not getattr(statement, "tokens", None):
            continue
        tokens.extend(statement.tokens)
    return tokens


def problems(content):
    """整段程序文本 → ``/APPL`` 段里的全部问题（行号列号都从原文来）。"""
    return statement_problems(section_tokens(content))


class ApplicationsParser(object):
    """原文那个类（第 15 行，类体 232 字节）：30 个方法挂在它身上。"""

    def __init__(self, tokens=None):
        self.parser = _Parser(tokens)

    # --- 九个基础读取 ---------------------------------------------------
    def application_integer(self, rule, minimum=0, maximum=NUMBER_VALUE_LIMIT,
                            signed=False):
        return application_integer(self.parser, rule, minimum, maximum, signed)

    def application_field_end(self, rule):
        return application_field_end(self.parser, rule)

    def application_number_field(self, name, rule, maximum=BYTE_LIMIT, minimum=0):
        return application_number_field(self.parser, name, rule, maximum, minimum)

    def application_identifier(self, rule):
        return application_identifier(self.parser, rule)

    def application_float(self, rule):
        return application_float(self.parser, rule)

    def application_cycle(self):
        return application_cycle(self.parser)

    def application_line_track(self):
        return application_line_track(self.parser)

    def application_intellitrak(self):
        return application_intellitrak(self.parser)

    def application_loose_enable(self, field=None):
        return application_loose_enable(self.parser, field)

    def application_pltz(self):
        return application_pltz(self.parser)

    # --- 涂胶与喷涂 -----------------------------------------------------
    def application_dispense(self, program_type=None):
        return application_dispense(self.parser, program_type)

    def application_paint_process(self):
        return application_paint_process(self.parser)

    def application_paint_job(self):
        return application_paint_job(self.parser)

    # --- 焊接 -----------------------------------------------------------
    def application_weld_read(self, rule, count):
        return application_weld_read(self.parser, rule, count)

    def application_weld_value(self, token, rule, kinds=("integer", "float")):
        return application_weld_value(self.parser, token, rule, kinds)

    def application_weld_values(self, weave=None, offset=None, packed=None,
                                rule=None):
        return application_weld_values(self.parser, weave, offset, packed, rule)

    def application_mpas(self, context=None):
        return application_mpas(self.parser, context)

    def application_adpt(self, context=None):
        return application_adpt(self.parser, context)

    def application_adpt_weld(self):
        return application_adpt_weld(self.parser)

    def application_adpt_joint(self):
        return application_adpt_joint(self.parser)

    def application_adpt_constants(self):
        return application_adpt_constants(self.parser)

    # --- 码垛 -----------------------------------------------------------
    def application_pallet_integer(self, rule, bits=PALLET_REGISTER_BITS,
                                   signed=False):
        return application_pallet_integer(self.parser, rule, bits, signed)

    def application_pallet_dimension(self, name, rule):
        return application_pallet_dimension(self.parser, name, rule)

    def application_pallet_config(self, index=0, registers=None):
        return application_pallet_config(self.parser, index, registers)

    def application_pallet_position(self, rule=RULE_PALLET_ROUTES):
        return application_pallet_position(self.parser, rule)

    def application_pallet_bottom(self, count=0, rule=RULE_PALLET_BOTTOM):
        return application_pallet_bottom(self.parser, count, rule)

    def application_pallet_patterns(self, count=0, rule=RULE_PALLET_PATTERNS):
        return application_pallet_patterns(self.parser, count, rule)

    def application_pallet_routes(self, patterns=0, counts=None, rule=None):
        return application_pallet_routes(self.parser, patterns, counts, rule)

    def application_pallet(self, registers=None):
        return application_pallet(self.parser, registers)

    def application(self, program_type=None, mode=None, weld_context=None,
                    pallet_registers=None):
        return application(self.parser, program_type, mode, weld_context,
                           pallet_registers)


# ---------------------------------------------------------------- 认账
#: 名字拿到了，但身子比原文窄 —— 每条写明窄在哪。
NARROWED = {
    "_Parser": "第 115 轮起立在 ``asbnparserbase.Cursor`` 上：游标与边界三件照原文那一层来；"
               "留下的窄处是 ``expect`` / ``recover`` / ``unknown`` 三样的语义 —— "
               "expect 对不上只报一条不吞 token，recover 跳到下一个分号之后",
    "application_integer": "常量池里 39 与 2147483500 两个数按「源文本长度上限」与"
                           "「数值上限」用；原文那句 2147483500 到底卡在哪一步确认不了",
    "application_cycle": "第一个整数当条数（0 作满 12 条）、少于 5 条报一句，是按常量池"
                         "里 0/12/1/11/5 与那句「需要 5～12 个」推的；原文的循环边界"
                         "（1 与 11 怎么用）确认不了",
    "application_loose_enable": "192 字节只够吃头词再吃最多四个 token，原文吃几个、"
                                "吃不吃到分号确认不了",
    "application_dispense": "顺序照常量池（LINE_TRACK → 至多两个周期 → PROCESS/JOB）；"
                            "「来源模式」那一段的分支确认不了",
    "application_paint_process": "时间与 PRESET_ 两段按常量池顺序还原；PRESET 的名字表"
                                 "原文从 ``rule_data['constraints']['fields']`` 取，复刻"
                                 "改成「凡是以 PRESET_ 开头就收」，条数与上限（40 / 1）待定",
    "application_paint_job": "十六组修补数据内部固定字段的具体名字表没还原，复刻复用"
                             "喷涂时间与跟踪那几组名字",
    "application_weld_values": "四种列表的条目数（7 / 9 / 5 / 8）是按常量池里四个整数"
                               "分派到编织、偏移、打包三种的，哪种配哪个数确认不了",
    "application_mpas": "状态槽个数（4）、按层循环的次序都按常量池与局部变量表还原；"
                        "原文这层自己就写着「读取器提前返回」，保存结果本来就没定",
    "application_adpt": "四个块按常量池里的 ADPT_WELD / ADPT_JOINT / ADPT_CONST / "
                        "ADPT_PASS_DATA 分派；每块内部槽位数量确认不了",
    "application_pallet_dimension": "``[ 尺寸 , 模式 ]`` 里模式与 LAYERS 分组的先后按"
                                    "常量池还原；296 与 2 的用法确认不了",
    "application_pallet_config": "身份段之后逐个认 TYPE / INCR / REG / ORDER / "
                                 "AUXILIARY / APPR·RTRT / PATTERN，顺序照常量池；"
                                 "注释必须带双引号这一点是照那句话术定的",
    "application_pallet_patterns": "三个轴里 ``*`` 与 ``-`` 后面那个整数怎么取（区间端点）"
                                   "确认不了，复刻只记旁注",
    "application_pallet_routes": "路径块里三个位置（接近 / 底部 / 撤退）是按那句"
                                 "「接近、底部和撤退顺序必须匹配配置」定的；块内注释与"
                                 "块数的对应确认不了",
    "application": "头词分派那张表是按常量池里出现过的头词摆的；原文是一串内联比较，"
                   "先后与「先收几个开关」的具体条件确认不了",
}

#: 从常量池推出来的数（不是原文直接写着的上下限）。
DERIVED = {
    "NUMBER_TEXT_LIMIT": "常量池 39",
    "NUMBER_VALUE_LIMIT": "常量池 2147483500",
    "NUMBER_TOKEN_IDS": "常量池 (111,)",
    "METHOD_BYTES": "30 个方法字节码相加 = 26,858（模块体 72 + 类体 232 = 27,162）",
    "CYCLE_LAST_INDEX": "CYCLE_SLOTS - 1",
}

#: 名字换了，但这一层真在用（原文 ``import`` 的那几个模块）。
RENAMED = {
    "models": "asbnmodels",
    "parser_base": "asbnparserbase",
    "rules": "asbnrules",
}

#: 拿不到的 1 个：原文那个名字这一轮还没有对应物。
#: （``parser_base`` 第 114 轮搬成 ``asbnparserbase``，第 115 轮这一层的
#:  ``_Parser`` 直接立在它上面，所以从这一栏挪进了 ``RENAMED``。）
NOT_REPRODUCED = {
    "rule_data": {
        "bytes": None,
        "why": "原文从 ``rule_data['constraints']`` 取喷涂与应用的字段表；"
               "``asbnrules`` 那份表仍是 PENDING，复刻改按头词前缀认",
    },
}

#: 这一轮真能按原名拿到的 5 个。
PROVIDED = ("__doc__", "re", "_integer", "_Stop", "ApplicationsParser")

#: 原文那 9 个名字，按模块体 ``co_names`` 的先后。
_names = ("__doc__", "re", "models", "_integer", "parser_base", "_Stop", "rules",
          "rule_data", "ApplicationsParser")
assert len(_names) == ORIGINAL_NAME_COUNT

#: 30 个方法的名字，按原文顺序（``METHOD_SIZES`` 的第一列）。
METHOD_NAMES = tuple(name for name, _, _ in METHOD_SIZES)
assert len(METHOD_NAMES) == METHOD_COUNT

__all__ = ["ApplicationsParser", "DISPATCH", "DERIVED", "METHOD_NAMES",
           "METHOD_SIZES", "MESSAGES", "NARROWED", "NOT_REPRODUCED",
           "RULE_IDS", "problems", "statement_problems", "pending_names",
           "surface"]


def pending_names():
    """这一层还拿不到的 1 个，按原文模块体的先后给。"""
    return tuple(name for name in _names
                 if name not in PROVIDED and name not in RENAMED)


def surface():
    """这一层的现状：9 个名字里拿到几个、缺几个，30 个方法多大、45 条规则号。"""
    missing = pending_names()
    return {
        "module": ORIGINAL_MODULE,
        "original_code_objects": ORIGINAL_CODE_OBJECTS,
        "total": ORIGINAL_NAME_COUNT,
        "provided": len(PROVIDED),
        "renamed": len(RENAMED),
        "pending": len(missing),
        "pending_names": missing,
        "pending_bytes_unknown": len(missing),
        "method_count": METHOD_COUNT,
        "method_bytes": METHOD_BYTES,
        "rule_ids": RULE_COUNT,
        "messages": MESSAGE_COUNT,
    }

