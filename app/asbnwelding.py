# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/welding.py`` 的复刻：焊接、喷涂与轮廓参数。

这一层是 ASBN 语法内核里「焊接/接缝/轮廓/喷涂/焊缝跟踪」那一片的参数检查：
轮廓 CTOOL、接缝 SEAM_S、焊接 WELD/ARC/LASER、焊接重置 RESET、工艺 IC、
FN 函数、BACKUP、喷涂 FUNC、跟踪 SEARCH/TRACK 这些头词后面的结构。

**这一层的数**（都来自 ``_study/py/PYZ.pyz.modules/app/core/asbn/welding.pyc``
的转储，不是源码大小：``REMAINING.md`` 里写的 48.4 KB 是没核对过的源码猜测）：

* 文件 49,551 字节，magic ``cb 0d 0d 0a``（CPython 3.12），模块体字节码 68 字节；
* 19 个代码对象 = 模块体 + 类体 + 17 个方法；
* 类 ``WeldingParser`` 在第 13 行，类体 138 字节；
* 17 个方法的字节码合计 21,804 字节；
* 41 条规则号，9 组前缀（application 7、contour 5、control 3、function 2、
  offset 2、paint 3、seam 7、tracking 2、welding 10）；
* 180 条话术（去重后仍是 180 条），模块级名字 8 个。

**原文这层自己不认识基类**：模块体的 8 个名字是 ``__doc__``、``re``、
``struct``、``models``、``_integer``、``rules``、``rule_data``、``WeldingParser``，
里面没有 ``parser_base``，也没有别的基类名 —— 类体的 20 个名字是三个类自带名
加 17 个方法名。也就是说 ``self.take`` / ``self.word`` / ``self.expect`` 这些
是「组合到同一个解析对象上」的，不在这层的 import 里。复刻借 applications 那层
写好的 ``_Parser``，而那一支第 115 轮起立在 ``asbnparserbase.Cursor`` 上
（也就是原文 ``parser_base`` 那份游标），缺口逐条记在 ``NARROWED``。

``rule_data`` 和上一轮一样是整套规则数据（还不是这一层的逻辑），记在
``NOT_REPRODUCED``；``re`` / ``struct`` 只有 ``re.match('[01]*')`` 与
``struct.unpack('<f')`` 两处用得到，复刻照用。
"""

from __future__ import absolute_import

import re as _re
import struct as _struct

import asbnapplications as _applications
import asbnlexer
import asbnmodels

from asbnapplications import (PanelProblem, STATEMENT_END, _Parser, _Stop,
                              application_integer)
from asbnmodels import _integer

# ---------------------------------------------------------------- 原文的数
ORIGINAL_MODULE = "app/core/asbn/welding.py"
ORIGINAL_BYTES = 49551
ORIGINAL_CODE_OBJECTS = 19
ORIGINAL_MODULE_BYTECODE = 68
ORIGINAL_DOCSTRING = "焊接、喷涂与轮廓参数。"
ORIGINAL_CLASS = "WeldingParser"
ORIGINAL_CLASS_LINE = 13
ORIGINAL_CLASS_BYTECODE = 138
ORIGINAL_METHODS = 17
ORIGINAL_METHOD_BYTECODE = 21804
ORIGINAL_RULE_IDS = 41
ORIGINAL_RULE_PREFIXES = 9
ORIGINAL_MESSAGES = 180
ORIGINAL_NAME_COUNT = 8
ORIGINAL_NAMES = ("__doc__", "re", "struct", "models", "_integer", "rules",
                  "rule_data", "WeldingParser")
ORIGINAL_IMPORTS = ("re", "struct", "models", "_integer", "rules", "rule_data")

#: 常量池里出现的上限（每条都在 ``DERIVED`` 里写明出处）。
INT32_MAX = 2147483647
SCALAR_MAX = 2147483500
REGISTER_MAX = 32767
GROUP_BIT_MAX = 32768
BYTE_MAX = 255
SEAM_APC_MAX = 12000
SEAM_VELOCITY_MAX = 16383
SEAM_VELOCITY_BASE = 2000
FN_NUMBER_LIMIT = 9999
FN_PHASE_LIMIT = 105
WT_FIELDS = 4

# ---------------------------------------------------------------- 话术
#: 轮廓（``contour_statement`` / ``contour_value``）。
_MESSAGES_CONTOUR = (
    "该轮廓指令依赖应用模式、H541/H574、J926及默认运动组配置。",
    "CTOOL 此处只接受 RESET。",
    "此轮廓参数位置需要 ",
    "。",
    "radius",
    "dimension",
    "轮廓尺寸后需要 MM。",
    "轮廓尺寸之后需要 REV。",
    "rotation",
    "REV 数值之后需要 DEG。",
    "此处需要 TYPE1～TYPE6。",
    " 参数组。",
    "此处需要 ",
    " 缺少左方括号 [。",
    "process",
    " 参数之间需要逗号。",
    "该轮廓时间参数后需要 S。",
    "轮廓速度编码后的低16位需要至少为1。",
    "轮廓速度上限来自所选运动组的 SYSTEM/VPR，仍需设备确认。",
    " 缺少右方括号 ]。",
    " 数值之后需要 MM。",
    "轮廓参数占位的执行含义仍需确认。",
    "轮廓参数的源数值编码和范围尚未覆盖。",
    "轮廓参数的源数值编码尚未覆盖。",
    "该轮廓参数需要整数、浮点数或允许位置的占位；负号后只接受数值。",
    "轮廓参数的浮点转换溢出仍需确认。",
    "constraints",
    "bounds",
    "minimum",
    "maximum",
    "该轮廓参数超过已确认的 ",
    "minimum_label",
    "～",
    "maximum_label",
    " 范围。",
)

#: 接缝（``seam_statement`` / ``seam_value`` / ``seam_velocity`` /
#: ``seam_speed_unit``）。
_MESSAGES_SEAM = (
    "该接缝指令依赖应用模式4和 SEAMIF_ENBL 设备设置。",
    "接缝指令缺少左方括号 [。",
    "接缝字段之间需要逗号。",
    "此接缝参数位置需要 ",
    " 后需要等号 =。",
    "time",
    "已启用运动组的 SEAM_S 不读取 V 字段。",
    "无运动组的 SEAM_S 在 S 后需要逗号和 V 字段。",
    "无运动组的 SEAM_S 此处需要 V。",
    "V 后需要等号 =。",
    "SEAM_S 的 V 字段取决于 ATTR DEFAULT_GROUP，代码片段缺少该上下文。",
    "US 后需要等号 =。",
    "接缝参数缺少右方括号 ] 或有多余字段。",
    "接缝此参数只接受整数或占位。",
    "接缝时间的源数值编码及设备 APC 参数范围仍需确认。",
    "接缝参数的源数值编码尚未覆盖。",
    "接缝时间参数需要整数或浮点数。",
    "该接缝参数按16位编码后比较设备 APC 参数范围，仍需配置确认。",
    "SEAMVEL 的 R 缺少左方括号 [。",
    "SEAMVEL 内层 R 缺少左方括号 [。",
    "SEAMVEL 寄存器编号占位的运行值仍需确认。",
    "SEAMVEL 的 R 缺少右方括号 ] 或有多余参数。",
    "SEAMVEL 速度占位的运行值仍需确认。",
    "SEAMVEL ",
    "寄存器编号",
    "速度",
    "编码后的低16位不能超过 ",
    "SEAMVEL 的16位截断或寄存器运行值仍需确认。",
    "该速度后需要 MM/SEC 或 CM/MIN。",
    "速度长度单位后需要 /。",
    "MM 后需要 SEC，CM 后需要 MIN。",
)

#: 焊接重置 / 偏移 / 同步 / 探测（``weld_control_statement``）。
_MESSAGES_CONTROL = (
    "RESET ",
    "RESET STEPPER",
    "焊接重置参数缺少左方括号 [。",
    "焊接重置的首项需要 WC。",
    "WC 后缺少等号 =。",
    " 后缺少等号 =。",
    "焊接重置参数之间缺少逗号。",
    "焊接重置此处需要 ",
    "SV 只写入低8位，截断后的设备含义仍需确认。",
    "焊接重置参数缺少右方括号 ] 或有多余字段。",
    "MP OFFSET",
    "TOUCH OFFSET END",
    "SYNC_SCHED 不接受 END 动作。",
    "SYNC_SCHED 缺少左方括号 [。",
    "SYNC_SCHED 外层注释的错误返回被主入口覆盖，传播尚未闭合。",
    "SYNC_SCHED 缺少右方括号 ]。",
    "DETECT 此处需要 JOINT。",
    "DETECT JOINT 缺少左方括号 [。",
    "DETECT JOINT 的两个编号之间缺少逗号。",
    "DETECT JOINT 的编号编码不能设置第15位，不能使用此直接值或R间接编号。",
    "DETECT JOINT 缺少右方括号 ]。",
    "该指令依赖焊接应用模式、设备或专用选项，当前只检查已确认结构。",
)

#: 焊接参数（``weld_parameters`` 与它调用的四个小方法）。
_MESSAGES_WELD = (
    "WELD 需要 START 或 END。",
    "ARC/LASER 需要 START、END 或 STITCH。",
    "焊接参数缺少左方括号 [。",
    "该焊接指令的应用模式、设备参数表和单位转换仍需配置确认。",
    "WP 的非整数值字段来源尚未确认。",
    "WP 的已确认直接整数值需要 1～8。",
    "WP 后单token分隔位置的原始边界尚未覆盖。",
    "ARC/LASER 单个整数或R参数后需要右方括号 ]。",
    "WELD 首项浮点路径提前返回，其关闭边界和最终构建结果仍需继续确认。",
    "WELD 的两项参数之间缺少逗号。",
    "WELD END 参数后需要右方括号 ]。",
    "WELD 的设备尾部单token边界尚未覆盖。",
    "WELD 的设备尾部浮点路径直接返回，关闭与配置边界仍需确认。",
    "WELD 的多设备尾部需要 E0～E4 或尚待确认的浮点分支。",
    "WELD 的设备尾部后缺少右方括号 ]。",
    "该设备尾部是否需要取决于 $AWSCFG 的设备数量。",
    "WELD START 参数后需要右方括号 ]。",
    "焊接参数的运行值、单位缩放、编号截断及设备执行效果仍需确认。",
    "焊接参数占位值仍需确认。",
    "该焊接参数沿低16位编码，实际值仍需确认。",
    "WELD END 的可选尾部需要 WID。",
    "此 WID 路径需要冒号 :。",
    "WID 后未校验分隔token的原始边界尚未确认。",
    "WID 沿低16位编码，实际值仍需确认。",
    "焊接负号后的单token值字段尚未覆盖。",
    "原负号路径没有浮点类型复查，此单token的数值字段仍需确认。",
    "焊接浮点数的源载荷、设备缩放和范围仍需确认。",
    "焊接浮点数的源编码尚未覆盖。",
    "焊接浮点列表此处需要浮点token或负号分支。",
    "焊接参数超过已确认的10个编码槽位。",
    "焊接浮点参数之间需要逗号，结束时需要右方括号 ]。",
    "焊接浮点列表的结束设备项需要 E0～E4。",
    "结束设备项超过已确认的10个编码槽位。",
    "焊接列表的结束项后需要右方括号 ]。",
    "此焊接浮点参数后不是已确认的单位或分隔符。",
)

#: 工艺 / 专有应用（``special_application_statement`` / ``fn_statement`` /
#: ``backup_statement`` / ``paint_statement`` / ``weld_tracking_statement``）。
_MESSAGES_APPLICATION = (
    "IC COMB 后需要 PAIR。",
    "IC COMB PAIR 需要 ENABLE 或 DISABLE。",
    "IC HAND 后需要 MODEL。",
    "IC HAND MODEL 缺少左方括号 [。",
    "IC HAND MODEL 此处需要 GP。",
    "IC HAND MODEL 的 GP 后缺少冒号 :。",
    "IC HAND MODEL 缺少右方括号 ]。",
    "IC HAND MODEL 后缺少等号 =。",
    "IC 需要 COMB PAIR 或 HAND MODEL。",
    "IC 的设备组合、编号和执行效果仍需确认。",
    "APPROACH 参数缺少左方括号 [。",
    "APPROACH_RATE 此处需要 GP。",
    "APPROACH_RATE 的 GP 后缺少冒号 :。",
    "APPROACH 编号缺少右方括号 ]。",
    "APPROACH 编号后缺少等号 =。",
    "APPROACH_RATE 的占位值仍需确认。",
    "APPROACH_RATE 的值后缺少百分号 %。",
    "APPROACH_STOP 需要 ENABLE、TMP_DISABLE 或占位。",
    "APPROACH_WAIT 需要 ENABLE、DISABLE 或占位。",
    "APPROACH 的编号编码、占位或状态执行效果仍需设备确认。",
    "SERVOTOOL 缺少左方括号 [。",
    "SERVOTOOL 外层注释的错误传播尚未闭合。",
    "SERVOTOOL 缺少右方括号 ]。",
    "SERVOTOOL 的设备配置及整体返回传播仍需确认。",
    "工艺参数缺少左方括号 [。",
    "PPE 首项的原始 token 边界尚未覆盖。",
    "PPE 首项后缺少冒号 :。",
    "工艺参数占位值仍需确认。",
    "工艺参数缺少右方括号 ] 或有多余内容。",
    "该运动工艺参数需要可用设备配置，当前只检查已确认的参数结构。",
    "该工艺指令依赖制造模式及设备配置，当前只检查已确认的参数结构。",
    "SS 的上限来自设备 $SLSETUP[1].MAX_SCH_NO，当前没有实际配置。",
    "FN 只支持已确认的函数编号 20、23、26、80、81、82、105、233、525、526。",
    "FN 参数缺少左方括号 [。",
    "此 FN 函数需要 O 参数。",
    "此 FN 函数需要 I 参数。",
    "FN 105 的两项参数之间缺少逗号。",
    "FN 两项参数之间缺少逗号。",
    "此 FN 函数的第二项需要 I。",
    "FN 三项参数之间缺少逗号。",
    "此 FN 参数的允许范围来自设备 $TUIEFN 配置。",
    "FN 参数缺少右方括号 ] 或有多余参数。",
    "FN 需要设备 $TUIEFN 配置，参数结构已检查，实际效果仍需确认。",
    "BACKUP 缺少左方括号 [。",
    "BACKUP 的 E 后缺少等号 =。",
    "BACKUP 的设备编号上限来自 $SPOTNUMEQ。",
    "BACKUP 的 B 后缺少等号 =。",
    "BACKUP 两项状态之间缺少逗号。",
    "BACKUP 状态需要 CLOSE、OPEN、O 或星号等已确认的状态。",
    "BACKUP 状态对缺少右圆括号 )。",
    "BACKUP 的 B 状态后缺少逗号。",
    "BACKUP 的 B 状态后需要 ANTIC。",
    "BACKUP 的 ANTIC 后缺少等号 =。",
    "BACKUP 缺少右方括号 ] 或有多余内容。",
    "BACKUP 依赖制造模式2和点焊设备配置，当前只检查局部结构。",
    "喷涂参数缺少左方括号 [。",
    "FUNC 参数的原始数值编码尚未覆盖。",
    "FUNC 需要直接整数文本。",
    "FUNC 的前缀读取和截断结果仍需设备确认。",
    "喷涂参数的寄存器运行值仍需设备确认。",
    "喷涂指令缺少参数。",
    "该喷涂参数的原始 token 边界尚未覆盖。",
    "ASBN 未限制此处的值类型，实际参数及截断结果仍需设备确认。",
    "喷涂参数缺少右方括号 ] 或有多余内容。",
    "喷涂指令要求对应的制造模式和设备选项。",
    "SEARCH ON 缺少左方括号 [。",
    "SEARCH ON 的四项参数需要逗号分隔。",
    "SEARCH ON 需要四项参数。",
    "SEARCH ON 参数的原始 token 边界尚未覆盖。",
    "SEARCH ON 缺少右方括号 ] 或有多余参数。",
    "SEARCH ON 的实际参数含义仍需设备确认。",
    "SEARCH 需要 ON、START 或 END 动作。",
    "TRACK 需要 END、TAST、AVC、DPM、MIGEYE 或 SENSOR 动作。",
    "搜索和焊缝跟踪的制造模式及设备选项仍需确认。",
)

#: 这一层能看到的话术全集。原文常量池里含中文的字符串去重后 180 条
#: （``ORIGINAL_MESSAGES``），复刻的 ``MESSAGES`` 还多 18 条不带中文的片段
#: （16 条纯 ASCII，如 ``bounds`` / ``MP OFFSET``；2 个全角符号 ``。`` 与 ``～``，
#: 原文池里逐条都有），所以 198 条；带中文的那 180 条与原文一条不多一条不少。
MESSAGES = (ORIGINAL_DOCSTRING,) + _MESSAGES_CONTOUR + _MESSAGES_SEAM \
    + _MESSAGES_CONTROL + _MESSAGES_WELD + _MESSAGES_APPLICATION

# ---------------------------------------------------------------- 规则号
RULE_IDS = (
    # application（7 条）
    "application.backup_equipment",
    "application.backup_structure",
    "application.mn_gate",
    "application.ppe_value",
    "application.pps_value",
    "application.servotool_value",
    "application.ss_value",
    # contour（5 条）
    "contour.configuration",
    "contour.ctool_reset",
    "contour.scalar_value",
    "contour.speed",
    "contour.structure",
    # control（3 条）
    "control.approach_assignment",
    "control.approach_state",
    "control.ic_structure",
    # function（2 条）
    "function.fn_parameters",
    "function.fn_pns_target",
    # offset（2 条）
    "offset.mp_structure",
    "offset.touch_structure",
    # paint（3 条）
    "paint.func_bitmap",
    "paint.mn_mode",
    "paint.selector_value",
    # seam（7 条）
    "seam.configuration",
    "seam.end_structure",
    "seam.group_velocity",
    "seam.integer_value",
    "seam.start_structure",
    "seam.time_value",
    "seam.velocity",
    # tracking（2 条）
    "tracking.search_structure",
    "tracking.weld_structure",
    # welding（10 条）
    "welding.arc_parameters",
    "welding.detect_joint",
    "welding.float_parameters",
    "welding.mn_configuration",
    "welding.parameter_units",
    "welding.reset_stepper",
    "welding.reset_welder",
    "welding.sync_schedule",
    "welding.weld_parameters",
    "welding.wid_parameter",
)

RULE_PREFIXES = ("application", "contour", "control", "function", "offset",
                 "paint", "seam", "tracking", "welding")

# ---------------------------------------------------------------- 头词与槽位
CONTOUR_FIELD_NAMES = ("D", "W", "L", "L1", "L2", "R")
CONTOUR_FORMS = ("CIRCULAR", "OBLONG", "RECT")
CONTOUR_PROCESS = ("PIERCE", "CUT")
SEAM_FIELDS = ("SD", "P", "T", "S")
WELD_ACTIONS = ("START", "END")
ARC_ACTIONS = ("START", "END", "STITCH")
FN_HEADS = (20, 23, 26, 80, 81, 82, 105, 233, 525, 526)
FN_WITH_PNS = (80, 81, 82, 233)
BACKUP_STATES = ("CLOSE", "OPEN", "O", "*")
APPROACH_STATES = ("ENABLE", "TMP_DISABLE")
TRACK_ACTIONS = ("END", "TAST", "AVC", "DPM", "MIGEYE", "SENSOR")
SEARCH_ACTIONS = ("ON", "START", "END")
PAINT_FUNC_PATTERN = _re.compile(r"[01]*")


# ---------------------------------------------------------------- 窄替身
# 下面这九个名字原文这层自己不认识（模块体的 8 个名字里没有基类，也没有
# ``parser_base``）：``tracking_bracket`` / ``tracking_value`` /
# ``common_index_value`` / ``index_group_selector`` / ``group_mask`` /
# ``numbered_reference`` / ``motion_direct_reference`` / ``statement`` /
# ``end`` 都是「组合到同一个解析对象上」的别处方法。这一轮按本文件自己的
# 话术与常量补最窄的替身，逐条记在 ``NARROWED``。
def _skip_equals(parser):
    """跳过可选的等号：``O=1`` / ``O 1`` 两种写法复刻都收（原文边界未确认）。"""
    if parser.at("="):
        parser.take()
        return True
    return False


def _skip_comma(parser):
    """跳过可选的逗号：原文这处要不要逗号还没核到，复刻两种写法都收。"""
    if parser.at(","):
        parser.take()
        return True
    return False


def tracking_bracket(parser, rule, message):
    """原文 ``tracking_bracket``：要一个左方括号 ``[``。"""
    if parser.at("["):
        parser.take()
        return True
    parser.report("error", message, rule)
    return False


def end(parser, rule, message):
    """原文 ``end``：要一个右方括号 ``]``，多余内容也算错。"""
    if parser.at("]"):
        parser.take()
        if parser.at_end():
            return True
        parser.report("error", message, rule)
        parser.recover(rule)
        return False
    parser.report("error", message, rule)
    parser.recover(rule)
    return False


def statement(parser):
    """原文 ``statement``：这一条语句剩下的 token（复刻只给文本）。"""
    out = []
    while parser.more() and not parser.at(STATEMENT_END):
        token = parser.take()
        if token is not None:
            out.append(token.text)
    return " ".join(out)


def motion_direct_reference(parser, rule, message):
    """原文 ``motion_direct_reference``：``R[n]`` 这种直接编号。

    常量池里 ``R``、``[``、``]``、``...`` 与「占位值仍需确认」都在
    ``weld_register_or_integer`` 里，所以复刻把它定成：``R`` + ``[`` +
    整数或 ``...`` + ``]``，返回整数（占位返回 ``None``）。
    """
    if not parser.at("R"):
        return None
    parser.take()
    if not tracking_bracket(parser, rule, message):
        return None
    token = parser.peek()
    if token is not None and token.text == "...":
        parser.take()
        parser.unknown("焊接参数占位值仍需确认。")
        value = None
    else:
        value = application_integer(parser, rule, 0, INT32_MAX)
    if not parser.at("]"):
        parser.report("error", message, rule)
        parser.recover(rule)
        return value
    parser.take()
    return value


def numbered_reference(parser, rule, maximum=None):
    """原文 ``numbered_reference``：``PR[i]`` / ``R[i]`` / ``LBL[i]`` 这类编号。

    复刻只做最窄的两层：``PR`` 或 ``R`` 后面跟一个方括号整数，返回整数。
    """
    head = parser.word()
    if head not in ("PR", "R"):
        return None
    parser.take()
    if head == "R" and parser.at("["):
        parser.take()
        token = parser.peek()
        if token is not None and token.text == "...":
            parser.take()
            parser.unknown("焊接参数占位值仍需确认。")
            value = None
        else:
            value = application_integer(
                parser, rule, 0, REGISTER_MAX if maximum is None else maximum)
        if parser.at("]"):
            parser.take()
        else:
            parser.recover(rule)
        return value
    return None


def common_index_value(parser, rule, minimum=0, maximum=REGISTER_MAX):
    """原文 ``common_index_value``：一个非负整数（占位返回 ``None``）。"""
    token = parser.peek()
    if token is None:
        parser.report("error", "焊接参数占位值仍需确认。", rule)
        raise _Stop()
    if token.text == "...":
        parser.take()
        parser.unknown("焊接参数占位值仍需确认。")
        return None
    if getattr(token, "kind", "") != "integer":
        if getattr(token, "number_type_unknown", False):
            parser.unknown("该焊接参数沿低16位编码，实际值仍需确认。")
        parser.report("error", "焊接参数占位值仍需确认。", rule, token)
        raise _Stop()
    return application_integer(parser, rule, minimum, maximum)


def index_group_selector(parser, rule):
    """原文 ``index_group_selector``：``GP:`` 后面那个组号。

    ``weld_parameters`` 与 ``special_application_statement`` 都只用到
    ``GP`` 与 ``:``，所以复刻定成「吃 ``GP``、要冒号、读一个组号」。
    """
    if parser.word() == "GP":
        parser.take()
    if parser.at(":"):
        parser.take()
    else:
        return None
    return common_index_value(parser, rule)


def group_mask(parser, rule):
    """原文 ``group_mask``：``1,*`` 这种组掩码。

    原文的掩码表在 ``rules`` 那层（还没搬），复刻只按字面取：若干段
    ``1`` 或 ``*``，用逗号隔开，返回去掉空白的字符串。
    """
    parts = []
    while parser.more() and not parser.at(STATEMENT_END):
        token = parser.take()
        if token is None:
            break
        if token.text == "]":
            parser.index -= 1
            break
        parts.append(token.text)
    return "".join(parts)


def tracking_value(parser, rule, message):
    """原文 ``tracking_value``：跟踪参数里的一个值。

    常量池里成对出现 ``string`` / ``system_variable`` / ``annotation`` /
    ``unverified_number``，所以复刻把它定成「接受这四档中的一个，其余记错」。
    """
    token = parser.peek()
    if token is None:
        parser.report("error", message, rule)
        return None
    kind = getattr(token, "kind", "")
    if kind in ("integer", "float", "string", "system_variable",
                "annotation"):
        parser.take()
        return token.text
    if kind == "unverified_number":
        parser.take()
        parser.unknown("该喷涂参数的原始 token 边界尚未覆盖。")
        return token.text
    parser.report("error", message, rule, token)
    parser.take()
    return None


def weld_register_or_integer(parser, rule, maximum=REGISTER_MAX):
    """原文行 315（400 字节）：``R[..]`` 间接编号，或者一个直接整数。"""
    value = motion_direct_reference(parser, rule, "焊接参数占位值仍需确认。")
    if value is not None:
        return value
    token = parser.peek()
    if token is not None and getattr(token, "kind", "") == "annotation":
        parser.take()
        parser.unknown("焊接参数占位值仍需确认。")
        return None
    if token is not None and token.text == "...":
        parser.take()
        parser.unknown("焊接参数占位值仍需确认。")
        return None
    if token is not None and getattr(token, "number_type_unknown", False):
        parser.unknown("该焊接参数沿低16位编码，实际值仍需确认。")
    return application_integer(parser, rule, 0, maximum)


def weld_width_parameter(parser, rule):
    """原文行 326（360 字节）：WELD END 之后可选的 ``WID:`` 尾部。"""
    if not parser.at(":"):
        return None
    parser.take()
    token = parser.peek()
    if token is not None and getattr(token, "kind", "") == "unverified_number":
        parser.unknown("WID 沿低16位编码，实际值仍需确认。")
        parser.take()
        parser.report("error", "WID 后未校验分隔token的原始边界尚未确认。", rule)
        raise _Stop()
    return application_integer(parser, rule, 0, REGISTER_MAX)


def weld_parameter_unit(parser, rule):
    """原文行 377（502 字节）：浮点参数后面那个单位或分隔符。"""
    token = parser.peek()
    if token is None:
        parser.report("error", "此焊接浮点参数后不是已确认的单位或分隔符。", rule)
        return False
    if token.text in (",", "]", "/") or getattr(token, "kind", "") == "identifier":
        if token.text != "/":
            return True
        parser.take()
        return weld_parameter_unit(parser, rule)
    parser.report("error", "此焊接浮点参数后不是已确认的单位或分隔符。", rule)
    return False


# ---------------------------------------------------------------- 轮廓
def contour_value(parser, bound=None):
    """原文行 61（998 字节）：一个轮廓参数（整数、浮点或 ``...`` 占位）。

    ``bound`` 是一张表（常量池里的 ``constraints`` / ``bounds`` / ``minimum``
    / ``maximum`` / ``minimum_label`` / ``maximum_label`` 就是它的键）。
    """
    rule = "contour.scalar_value"
    bound = bound or {}
    negative = False
    token = parser.peek()
    if token is not None and token.text == "...":
        parser.take()
        parser.unknown("轮廓参数占位的执行含义仍需确认。")
        return None
    if token is not None and token.text == "-":
        parser.take()
        negative = True
        token = parser.peek()
    if token is None:
        parser.report("error",
                      "该轮廓参数需要整数、浮点数或允许位置的占位；"
                      "负号后只接受数值。", rule)
        raise _Stop()
    if getattr(token, "number_type_unknown", False):
        parser.unknown("轮廓参数的源数值编码和范围尚未覆盖。")
        parser.report("error", "轮廓参数的源数值编码尚未覆盖。", rule, token)
        parser.take()
        raise _Stop()
    if getattr(token, "kind", "") == "integer":
        value = _integer(token)
        parser.take()
        scalar = -value if negative else value
    elif getattr(token, "kind", "") == "float":
        text = token.text
        parser.take()
        try:
            scalar = _struct.unpack("<f", _struct.pack("<f", float(text)))[0]
        except (OverflowError, ValueError):
            parser.unknown("轮廓参数的浮点转换溢出仍需确认。")
            return None
        if negative:
            scalar = -scalar
    else:
        parser.take()
        parser.report("error",
                      "该轮廓参数需要整数、浮点数或允许位置的占位；"
                      "负号后只接受数值。", rule, token)
        raise _Stop()
    limits = bound.get("bounds") or (bound.get("minimum"), bound.get("maximum"))
    if limits and limits[0] is not None and limits[1] is not None:
        low, high = limits
        if scalar < low or scalar > high:
            parser.report(
                "error",
                "该轮廓参数超过已确认的 "
                + str(bound.get("minimum_label", low)) + "～"
                + str(bound.get("maximum_label", high)) + " 范围。", rule, token)
    return scalar


def contour_statement(parser):
    """原文行 14（1,424 字节）：``CTOOL`` 与 ``D/W/L/L1/L2/R`` 这些轮廓头词。"""
    rule = "contour.structure"
    parser.warn("contour.configuration",
                "该轮廓指令依赖应用模式、H541/H574、J926及默认运动组配置。")
    parser.take()
    word = parser.word()
    if word == "CTOOL":
        parser.take()
        if parser.word() != "RESET":
            parser.report("error", "CTOOL 此处只接受 RESET。",
                          "contour.ctool_reset")
            parser.recover(rule)
            return
        parser.take()
        return
    for name in CONTOUR_FIELD_NAMES:
        if parser.at_end():
            return
        if name in ("D", "W", "L", "L1", "L2"):
            bound = {"constraints": ("contour", name),
                     "bounds": (0, REGISTER_MAX),
                     "minimum_label": "0",
                     "maximum_label": str(REGISTER_MAX)}
            contour_value(parser, bound)
            if name == "D":
                if parser.word() == "MM":
                    parser.take()
                else:
                    parser.report("error", "轮廓尺寸后需要 MM。", rule)
                if parser.word() == "REV":
                    parser.take()
                    contour_value(parser, {"bounds": (0, 360),
                                           "minimum_label": "0",
                                           "maximum_label": "360"})
                    if parser.word() == "DEG":
                        parser.take()
                    else:
                        parser.report("error", "REV 数值之后需要 DEG。", rule)
                else:
                    parser.report("error", "轮廓尺寸之后需要 REV。", rule)
            continue
        # R：形状（CIRCULAR/OBLONG/RECT）或者半径
        word = parser.word()
        if word in CONTOUR_FORMS:
            parser.take()
            if word == "CIRCULAR":
                contour_value(parser, {"bounds": (0, REGISTER_MAX)})
            elif word == "OBLONG":
                contour_value(parser, {"bounds": (0, REGISTER_MAX)})
                if parser.at(","):
                    parser.take()
                contour_value(parser, {"bounds": (0, REGISTER_MAX)})
            else:
                while parser.more() and not parser.at_end():
                    contour_value(parser, {"bounds": (0, REGISTER_MAX)})
                    if parser.at(","):
                        parser.take()
                        continue
                    break
            continue
        contour_value(parser, {"bounds": (0, REGISTER_MAX)})
        if parser.word() == "MM":
            parser.take()
        break
    if parser.word().startswith("TYPE"):
        parser.take()
    else:
        parser.report("error", "此处需要 TYPE1～TYPE6。", rule)
    word = parser.word()
    if word in CONTOUR_PROCESS:
        parser.take()
        if not tracking_bracket(parser, rule, word + " 缺少左方括号 [。"):
            parser.recover(rule)
            return
        while parser.more() and not parser.at_end():
            token = parser.peek()
            if token is None or getattr(token, "kind", "") not in (
                    "integer", "identifier", "keyword", "float"):
                parser.report("error", word + " 参数之间需要逗号。", rule)
                break
            parser.take()
            if parser.at(","):
                parser.take()
                continue
            break
        if not end(parser, rule, word + " 缺少右方括号 ]。"):
            return
    else:
        parser.report("error", "此处需要 " + "PIERCE/CUT" + " 参数组。", rule)
    if parser.word() == "T":
        parser.take()
        if parser.word() == "S":
            parser.take()
        else:
            parser.report("error", "该轮廓时间参数后需要 S。", rule)
    if parser.at_end():
        return
    velocity = application_integer(parser, "contour.speed", 0, 65535)
    if velocity is not None and velocity < 1:
        parser.report("error", "轮廓速度编码后的低16位需要至少为1。",
                      "contour.speed")
    parser.unknown("轮廓速度上限来自所选运动组的 SYSTEM/VPR，仍需设备确认。")
    if parser.at("MM"):
        parser.take()
        if parser.word() in ("SEC", "MIN"):
            parser.take()
        else:
            parser.report("error", " 数值之后需要 MM。", rule)
    if parser.more() and not parser.at_end():
        parser.report("error", " 缺少右方括号 ]。", rule)
        parser.recover(rule)


# ---------------------------------------------------------------- 接缝
def seam_speed_unit(parser, rule):
    """原文行 87（234 字节）：速度之后的 ``MM/SEC`` 或 ``CM/MIN``。"""
    word = parser.word()
    if word in ("MM", "CM"):
        parser.take()
    else:
        parser.report("error", "该速度后需要 MM/SEC 或 CM/MIN。", rule)
        return False
    if not parser.at("/"):
        parser.report("error", "速度长度单位后需要 /。", rule)
        return False
    parser.take()
    unit = parser.word()
    if word == "MM" and unit == "SEC":
        parser.take()
        return True
    if word == "CM" and unit == "MIN":
        parser.take()
        return True
    parser.report("error", "MM 后需要 SEC，CM 后需要 MIN。", rule)
    return False


def seam_value(parser, rule, time_field=False, signed=False):
    """原文行 133（672 字节）：接缝的一个参数（只收整数或占位）。"""
    token = parser.peek()
    if token is not None and token.text == "...":
        parser.take()
        return None
    negative = False
    if token is not None and token.text == "-":
        parser.take()
        negative = True
        token = parser.peek()
    if token is None:
        parser.report("error", "接缝此参数只接受整数或占位。", rule)
        raise _Stop()
    if getattr(token, "number_type_unknown", False):
        parser.unknown("接缝时间的源数值编码及设备 APC 参数范围仍需确认。")
        parser.report("error", "接缝参数的源数值编码尚未覆盖。", rule, token)
        parser.take()
        raise _Stop()
    kind = getattr(token, "kind", "")
    if kind == "integer":
        value = _integer(token)
        parser.take()
        if negative:
            value = -value
        if time_field:
            parser.unknown("该接缝参数按16位编码后比较设备 APC 参数范围，"
                           "仍需配置确认。")
        return value
    if kind == "float" and time_field:
        parser.take()
        try:
            return float(token.text)
        except ValueError:
            parser.report("error", "接缝时间参数需要整数或浮点数。", rule, token)
            return None
    parser.take()
    parser.report("error", "接缝此参数只接受整数或占位。", rule, token)
    raise _Stop()


def seam_velocity(parser, rule):
    """原文行 150（1,042 字节）：``SEAMVEL`` 后面的速度（直接值或 ``R[i]``）。"""
    negative = False
    if parser.at("-"):
        parser.take()
        negative = True
    indirect = None
    if parser.at("R"):
        parser.take()
        if not tracking_bracket(parser, rule, "SEAMVEL 的 R 缺少左方括号 [。"):
            parser.recover(rule)
            return None
        token = parser.peek()
        if token is not None and token.text == "R":
            parser.take()
            if not tracking_bracket(parser, rule,
                                    "SEAMVEL 内层 R 缺少左方括号 [。"):
                parser.recover(rule)
                return None
            if parser.at("..."):
                parser.take()
                parser.unknown("SEAMVEL 寄存器编号占位的运行值仍需确认。")
            else:
                indirect = application_integer(parser, rule, 0, REGISTER_MAX)
            if parser.at("]"):
                parser.take()
            else:
                parser.report("error",
                              "SEAMVEL 的 R 缺少右方括号 ] 或有多余参数。", rule)
        else:
            indirect = application_integer(parser, rule, 0, REGISTER_MAX)
            if parser.at("]"):
                parser.take()
            else:
                parser.report("error",
                              "SEAMVEL 的 R 缺少右方括号 ] 或有多余参数。", rule)
    value = None
    if parser.at("..."):
        parser.take()
        parser.unknown("SEAMVEL 速度占位的运行值仍需确认。")
    elif parser.at_end():
        parser.report("error", "SEAMVEL 速度占位的运行值仍需确认。", rule)
        return None
    else:
        value = application_integer(parser, rule, 0, SEAM_VELOCITY_MAX)
        if negative and value is not None:
            value = -value
    unit = parser.word()
    if unit in ("MM", "CM"):
        seam_speed_unit(parser, rule)
    maximum = SEAM_VELOCITY_MAX
    if value is not None and (value + SEAM_VELOCITY_BASE) > 65535:
        parser.report(
            "error",
            "编码后的低16位不能超过 " + str(maximum) + "。", rule)
    parser.unknown("SEAMVEL 的16位截断或寄存器运行值仍需确认。")
    return value if indirect is None else indirect


def seam_statement(parser):
    """原文行 95（1,438 字节）：``SEAM_S``（接缝开始/结束）与 ``SEAMVEL``。"""
    rule = "seam.start_structure"
    head = parser.word()
    parser.take()
    if head == "SEAMVEL":
        parser.report("error", "接缝指令缺少左方括号 [。", rule)
        return
    parser.warn("seam.configuration",
                "该接缝指令依赖应用模式4和 SEAMIF_ENBL 设备设置。")
    if not tracking_bracket(parser, rule, "接缝指令缺少左方括号 [。"):
        parser.recover(rule)
        return
    for index, field in enumerate(SEAM_FIELDS):
        if parser.at_end():
            break
        if field == "S" and parser.word() == "V":
            parser.take()
            parser.unknown("已启用运动组的 SEAM_S 不读取 V 字段。")
            if parser.at("="):
                parser.take()
                seam_velocity(parser, "seam.group_velocity")
            return
        word = parser.word()
        if word != field:
            parser.report("error", "此接缝参数位置需要 " + field + "。", rule)
            parser.recover(rule)
            return
        parser.take()
        if not parser.at("="):
            parser.report("error", field + " 后需要等号 =。", rule)
            parser.recover(rule)
            return
        parser.take()
        if field == "T":
            seam_value(parser, "seam.time_value", time_field=True)
        elif field == "S":
            seam_value(parser, "seam.integer_value", signed=True)
            if parser.at(","):
                parser.take()
            else:
                parser.report(
                    "error",
                    "无运动组的 SEAM_S 在 S 后需要逗号和 V 字段。", rule)
        else:
            seam_value(parser, "seam.integer_value")
        if index < len(SEAM_FIELDS) - 1 and field != "S":
            if parser.at(","):
                parser.take()
            else:
                parser.report("error", "接缝字段之间需要逗号。", rule)
                parser.recover(rule)
                return
    if parser.word() == "V":
        parser.take()
        parser.unknown("无运动组的 SEAM_S 此处需要 V。")
        if parser.at("="):
            parser.take()
        else:
            parser.report("error", "V 后需要等号 =。", rule)
        seam_velocity(parser, "seam.group_velocity")
    if parser.word() == "US":
        parser.take()
        if parser.at("="):
            parser.take()
            seam_value(parser, "seam.integer_value")
        else:
            parser.report("error", "US 后需要等号 =。", rule)
    end(parser, rule, "接缝参数缺少右方括号 ] 或有多余字段。")


# ---------------------------------------------------------------- 焊接重置等
def weld_control_statement(parser):
    """原文行 188（2,126 字节）：``RESET``、``MP OFFSET``、``SYNC_SCHED``
    和 ``DETECT JOINT`` 这几个头词都落在这一趟里。"""
    rule = "welding.reset_stepper"
    head = parser.word().upper()
    parser.take()
    if head.startswith("RESET"):
        if head == "RESET STEPPER":
            rule = "welding.reset_stepper"
        else:
            rule = "welding.reset_welder"
        if not tracking_bracket(parser, rule, "焊接重置参数缺少左方括号 [。"):
            parser.recover(rule)
            return
        if parser.word() != "WC":
            parser.report("error", "焊接重置的首项需要 WC。", rule)
            parser.recover(rule)
            return
        parser.take()
        if not parser.at("="):
            parser.report("error", "WC 后缺少等号 =。", rule)
            parser.recover(rule)
            return
        parser.take()
        weld_register_or_integer(parser, rule)
        while parser.at(","):
            parser.take()
            word = parser.word()
            if not word:
                parser.report("error", "焊接重置参数之间缺少逗号。", rule)
                parser.recover(rule)
                return
            parser.take()
            if not parser.at("="):
                parser.report("error", word + " 后缺少等号 =。", rule)
                parser.recover(rule)
                return
            parser.take()
            if word == "SV":
                weld_register_or_integer(parser, rule, BYTE_MAX)
                parser.unknown("SV 只写入低8位，截断后的设备含义仍需确认。")
            else:
                if not parser.at_end():
                    parser.unknown("焊接重置此处需要 " + word + "。")
                weld_register_or_integer(parser, rule)
        end(parser, rule, "焊接重置参数缺少右方括号 ] 或有多余字段。")
        return
    if head in ("MP OFFSET", "TOUCH OFFSET END"):
        rule = "offset.mp_structure" if head == "MP OFFSET" \
            else "offset.touch_structure"
        if not tracking_bracket(parser, rule, "焊接重置参数缺少左方括号 [。"):
            parser.recover(rule)
            return
        numbered_reference(parser, rule)
        while parser.at(","):
            parser.take()
            numbered_reference(parser, rule)
        end(parser, rule, "焊接重置参数缺少右方括号 ] 或有多余字段。")
        return
    if head == "SYNC_SCHED":
        rule = "welding.sync_schedule"
        if parser.word() == "END":
            parser.report("error", "SYNC_SCHED 不接受 END 动作。", rule)
            parser.recover(rule)
            return
        if not tracking_bracket(parser, rule, "SYNC_SCHED 缺少左方括号 [。"):
            parser.recover(rule)
            return
        if parser.at(":"):
            parser.take()
            parser.unknown("SYNC_SCHED 外层注释的错误返回被主入口覆盖，"
                           "传播尚未闭合。")
            raise _Stop()
        common_index_value(parser, rule)
        if parser.at(","):
            parser.take()
            common_index_value(parser, rule, 0, INT32_MAX)
        end(parser, rule, "SYNC_SCHED 缺少右方括号 ]。")
        return
    if head == "DETECT":
        rule = "welding.detect_joint"
        if parser.word() != "JOINT":
            parser.report("error", "DETECT 此处需要 JOINT。", rule)
            parser.recover(rule)
            return
        parser.take()
        if not tracking_bracket(parser, rule, "DETECT JOINT 缺少左方括号 [。"):
            parser.recover(rule)
            return
        first = common_index_value(parser, rule, 0, REGISTER_MAX)
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "DETECT JOINT 的两个编号之间缺少逗号。", rule)
        second = numbered_reference(parser, rule)
        if second is None and parser.more() and not parser.at_end():
            second = common_index_value(parser, rule, 0, REGISTER_MAX)
        if first is not None and first & GROUP_BIT_MAX:
            parser.report(
                "error",
                "DETECT JOINT 的编号编码不能设置第15位，"
                "不能使用此直接值或R间接编号。", rule)
        end(parser, rule, "DETECT JOINT 缺少右方括号 ]。")
        parser.warn("welding.mn_configuration",
                    "该指令依赖焊接应用模式、设备或专用选项，"
                    "当前只检查已确认结构。")
        return
    parser.warn("welding.mn_configuration",
                "该指令依赖焊接应用模式、设备或专用选项，当前只检查已确认结构。")


# ---------------------------------------------------------------- 焊接参数
def weld_float_parameters(parser, rule, equipment_tail=False):
    """原文行 339（1,188 字节）：焊接参数的浮点列表与结束设备项。"""
    slots = 0
    while parser.more() and not parser.at_end():
        token = parser.peek()
        if token is None:
            break
        if token.text == "]":
            return slots
        if token.text == ",":
            parser.take()
            continue
        if getattr(token, "kind", "") == "float":
            parser.take()
            parser.unknown("焊接浮点数的源载荷、设备缩放和范围仍需确认。")
            slots += 1
        elif token.text == "-":
            parser.take()
            nxt = parser.peek()
            if nxt is None:
                parser.unknown("焊接负号后的单token值字段尚未覆盖。")
                parser.report("error", "焊接浮点列表此处需要浮点token或负号分支。",
                              rule, token)
                raise _Stop()
            parser.take()
            if getattr(nxt, "kind", "") == "float":
                parser.unknown("原负号路径没有浮点类型复查，"
                               "此单token的数值字段仍需确认。")
            else:
                parser.report("error", "焊接浮点列表此处需要浮点token或负号分支。",
                              rule, nxt)
            slots += 1
        elif getattr(token, "number_type_unknown", False):
            parser.take()
            parser.unknown("焊接浮点数的源编码尚未覆盖。")
            parser.report("error", "焊接浮点列表此处需要浮点token或负号分支。",
                          rule, token)
            raise _Stop()
        else:
            parser.report("error", "焊接浮点列表此处需要浮点token或负号分支。",
                          rule, token)
            parser.take()
            raise _Stop()
        if slots > 10:
            parser.report("error", "焊接参数超过已确认的10个编码槽位。", rule)
        if not parser.at(",") and not parser.at("]"):
            parser.report(
                "error",
                "焊接浮点参数之间需要逗号，结束时需要右方括号 ]。", rule)
            parser.recover(rule)
            return slots
    if equipped_e(parser, rule) is None:
        parser.report("error", "焊接浮点列表的结束设备项需要 E0～E4。", rule)
    if equipment_tail:
        parser.unknown("该设备尾部是否需要取决于 $AWSCFG 的设备数量。")
    return slots


def equipped_e(parser, rule):
    """WELD 的设备尾部 ``E0``～``E4``（返回编号，读不到给 ``None``）。"""
    word = parser.word()
    if not word.startswith("E") or len(word) != 2 or word[1] not in "01234":
        return None
    parser.take()
    if parser.at(":"):
        parser.take()
        return common_index_value(parser, rule, 0, INT32_MAX)
    return int(word[1])


def weld_parameters(parser):
    """原文行 251（2,516 字节）：``WELD`` / ``ARC`` / ``LASER`` 的参数。"""
    head = parser.word()
    rule = "welding.arc_parameters" if head in ("ARC", "LASER") \
        else "welding.weld_parameters"
    parser.take()
    actions = ARC_ACTIONS if head in ("ARC", "LASER") else WELD_ACTIONS
    action = parser.word()
    if action not in actions:
        parser.report("error", "WELD 需要 START 或 END。" if head == "WELD"
                      else "ARC/LASER 需要 START、END 或 STITCH。", rule)
        parser.recover(rule)
        return
    parser.take()
    parser.warn("welding.mn_configuration",
                "该焊接指令的应用模式、设备参数表和单位转换仍需配置确认。")
    if not tracking_bracket(parser, rule, "焊接参数缺少左方括号 [。"):
        parser.recover(rule)
        return
    token = parser.peek()
    if token is not None and parser.word() == "WP":
        parser.take()
        if parser.at("="):
            parser.take()
            parser.unknown("WP 与编号之间是否写等号，原文边界尚未确认；"
                           "复刻两种写法都收。")
        token = parser.peek()
        if token is None or getattr(token, "kind", "") != "integer":
            if token is not None and getattr(token, "number_type_unknown", False):
                parser.unknown("WP 的非整数值字段来源尚未确认。")
            parser.report("error", "WP 的已确认直接整数值需要 1～8。", rule, token)
            raise _Stop()
        value = application_integer(parser, rule, 1, 8)
        parser.unknown("WP 后单token分隔位置的原始边界尚未覆盖。")
        if parser.at(","):
            parser.take()
            equipped_e(parser, rule)
        elif not parser.at("]"):
            parser.report("error", "WELD 的两项参数之间缺少逗号。", rule)
        end(parser, rule, "WELD END 参数后需要右方括号 ]。")
        return
    if token is not None and getattr(token, "kind", "") == "float":
        parser.take()
        parser.unknown("WELD 首项浮点路径提前返回，其关闭边界和最终构建结果"
                       "仍需继续确认。")
        return
    weld_register_or_integer(parser, rule)
    if parser.at(","):
        parser.take()
        if action == "END":
            if parser.at(":"):
                weld_width_parameter(parser, "welding.wid_parameter")
            else:
                equipped_e(parser, rule)
            end(parser, rule, "WELD END 参数后需要右方括号 ]。")
            return
        weld_float_parameters(parser, rule, equipment_tail=True)
        end(parser, rule, "WELD 的设备尾部后缺少右方括号 ]。")
        return
    if action == "START":
        end(parser, rule, "WELD START 参数后需要右方括号 ]。")
        return
    end(parser, rule, "ARC/LASER 单个整数或R参数后需要右方括号 ]。")


def weld_parameter_units(parser, rule):
    """``weld_parameter_unit`` 的对外名（一个浮点参数后面的单位）。"""
    return weld_parameter_unit(parser, rule)


# ---------------------------------------------------------------- 工艺与专有应用
def fn_statement(parser, head=None):
    """原文行 496（1,402 字节）：``FN`` 函数编号与它的参数。"""
    rule = "function.fn_parameters"
    parser.take()
    nested = False
    if parser.at("["):
        parser.take()
        nested = True
        parser.unknown("FN 的编号写在方括号里还是括号外，原文边界尚未确认；"
                       "复刻两种写法都收。")
    token = parser.peek()
    number = None
    if token is not None and getattr(token, "kind", "") == "integer":
        number = _integer(token)
    if number not in FN_HEADS:
        parser.report(
            "error",
            "FN 只支持已确认的函数编号 20、23、26、80、81、82、105、233、525、526。",
            rule, token)
        raise _Stop()
    parser.take()
    if not nested:
        if not tracking_bracket(parser, rule, "FN 参数缺少左方括号 [。"):
            parser.recover(rule)
            return number
    if number == 105:
        _skip_comma(parser)
        if parser.word() == "O":
            parser.take()
            _skip_equals(parser)
        else:
            parser.report("error", "此 FN 函数需要 O 参数。", rule)
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "FN 105 的两项参数之间缺少逗号。", rule)
        if parser.word() == "I":
            parser.take()
            _skip_equals(parser)
        else:
            parser.report("error", "此 FN 函数需要 I 参数。", rule)
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
        end(parser, rule, "FN 参数缺少右方括号 ] 或有多余参数。")
        return number
    if number in FN_WITH_PNS:
        _skip_comma(parser)
        if parser.word() == "O":
            parser.take()
            _skip_equals(parser)
        else:
            parser.report("error", "此 FN 函数需要 O 参数。", rule)
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "FN 两项参数之间缺少逗号。", rule)
        if parser.word() == "I":
            parser.take()
            _skip_equals(parser)
        else:
            parser.report("error", "此 FN 函数的第二项需要 I。", rule)
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "FN 三项参数之间缺少逗号。", rule)
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
        value = application_integer(parser, "function.fn_pns_target", 0,
                                    FN_NUMBER_LIMIT)
        end(parser, rule, "FN 参数缺少右方括号 ] 或有多余参数。")
        parser.unknown("此 FN 参数的允许范围来自设备 $TUIEFN 配置。")
        return value
    _skip_comma(parser)
    if parser.word() == "O":
        parser.take()
        application_integer(parser, rule, 0, FN_NUMBER_LIMIT)
    end(parser, rule, "FN 参数缺少右方括号 ] 或有多余参数。")
    return number


def backup_statement(parser):
    """原文行 533（1,182 字节）：``BACKUP`` 的设备号与两项状态。"""
    rule = "application.backup_structure"
    parser.take()
    if not tracking_bracket(parser, rule, "BACKUP 缺少左方括号 [。"):
        parser.recover(rule)
        return
    if parser.word() == "E":
        parser.take()
    else:
        parser.report("error", "BACKUP 的 E 后缺少等号 =。", rule)
    if parser.at("="):
        parser.take()
    parser.unknown("BACKUP 的设备编号上限来自 $SPOTNUMEQ。")
    application_integer(parser, "application.backup_equipment", 1, 2,
                        signed=True)
    if parser.at(","):
        parser.take()
    if parser.at("("):
        parser.take()
        state = parser.word()
        if state not in BACKUP_STATES:
            parser.report(
                "error",
                "BACKUP 状态需要 CLOSE、OPEN、O 或星号等已确认的状态。", rule)
            parser.take()
        else:
            parser.take()
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "BACKUP 两项状态之间缺少逗号。", rule)
        second = parser.word()
        if second not in BACKUP_STATES:
            parser.report(
                "error",
                "BACKUP 状态需要 CLOSE、OPEN、O 或星号等已确认的状态。", rule)
            parser.take()
        else:
            parser.take()
        if parser.at(")"):
            parser.take()
        else:
            parser.report("error", "BACKUP 状态对缺少右圆括号 )。", rule)
        if parser.at(","):
            parser.take()
        else:
            parser.report("error", "BACKUP 的 B 状态后缺少逗号。", rule)
        if parser.word() == "ANTIC":
            parser.take()
        else:
            parser.report("error", "BACKUP 的 B 状态后需要 ANTIC。", rule)
        if parser.at("="):
            parser.take()
        else:
            parser.report("error", "BACKUP 的 ANTIC 后缺少等号 =。", rule)
        application_integer(parser, rule, 0, INT32_MAX)
    end(parser, rule, "BACKUP 缺少右方括号 ] 或有多余内容。")
    parser.warn("application.mn_gate",
                "BACKUP 依赖制造模式2和点焊设备配置，当前只检查局部结构。")


def paint_statement(parser):
    """原文行 570（1,330 字节）：``FUNC``/``PAINT`` 的参数（位图或寄存器）。"""
    rule = "paint.selector_value"
    head = parser.word()
    parser.take()
    if head == "FUNC":
        rule = "paint.func_bitmap"
    if not tracking_bracket(parser, rule, "喷涂参数缺少左方括号 [。"):
        parser.recover(rule)
        return
    token = parser.peek()
    if token is None:
        parser.report("error", "喷涂指令缺少参数。", rule)
        parser.recover(rule)
        return
    if getattr(token, "kind", "") == "unverified_number":
        parser.unknown("FUNC 参数的原始数值编码尚未覆盖。")
        parser.take()
        parser.report("error", "FUNC 需要直接整数文本。", rule, token)
        raise _Stop()
    if head == "FUNC" and getattr(token, "kind", "") == "integer":
        text = token.text
        parser.take()
        if PAINT_FUNC_PATTERN.match(text) is None:
            parser.report("error", "FUNC 需要直接整数文本。", rule, token)
        parser.unknown("FUNC 的前缀读取和截断结果仍需设备确认。")
        slot = _integer(token)
        if slot > BYTE_MAX:
            parser.report("error", "FUNC 需要直接整数文本。", rule, token)
        if parser.at(","):
            parser.take()
            numbered = numbered_reference(parser, rule)
            if numbered is None and parser.more() and not parser.at_end():
                common_index_value(parser, rule)
        end(parser, rule, "喷涂参数缺少右方括号 ] 或有多余内容。")
        return
    if parser.word() == "R":
        parser.take()
        parser.unknown("喷涂参数的寄存器运行值仍需设备确认。")
        numbered_reference(parser, rule)
    else:
        tracking_value(parser, rule, "ASBN 未限制此处的值类型，"
                                     "实际参数及截断结果仍需设备确认。")
    while parser.at(","):
        parser.take()
        tracking_value(parser, rule, "该喷涂参数的原始 token 边界尚未覆盖。")
    end(parser, rule, "喷涂参数缺少右方括号 ] 或有多余内容。")
    parser.warn("paint.mn_mode", "喷涂指令要求对应的制造模式和设备选项。")


def weld_tracking_statement(parser):
    """原文行 602（1,314 字节）：``SEARCH`` 与 ``TRACK`` 的动作和参数。"""
    head = parser.word()
    rule = "tracking.search_structure" if head == "SEARCH" \
        else "tracking.weld_structure"
    parser.take()
    action = parser.word()
    if head == "SEARCH":
        if action not in SEARCH_ACTIONS:
            parser.report("error", "SEARCH 需要 ON、START 或 END 动作。", rule)
            parser.recover(rule)
            return
        parser.take()
        if action != "ON":
            if parser.at("PR"):
                parser.take()
                numbered_reference(parser, rule)
            end(parser, rule, "SEARCH ON 缺少右方括号 ] 或有多余参数。")
            return
        if not tracking_bracket(parser, rule, "SEARCH ON 缺少左方括号 [。"):
            parser.recover(rule)
            return
        count = 0
        while count < WT_FIELDS and not parser.at_end():
            tracking_value(parser, rule,
                           "SEARCH ON 参数的原始 token 边界尚未覆盖。")
            count += 1
            if count < WT_FIELDS:
                if parser.at(","):
                    parser.take()
                else:
                    parser.report("error", "SEARCH ON 的四项参数需要逗号分隔。",
                                  rule)
                    break
        if count != WT_FIELDS:
            parser.report("error", "SEARCH ON 需要四项参数。", rule)
        end(parser, rule, "SEARCH ON 缺少右方括号 ] 或有多余参数。")
        parser.unknown("SEARCH ON 的实际参数含义仍需设备确认。")
        return
    if action not in TRACK_ACTIONS:
        parser.report(
            "error",
            "TRACK 需要 END、TAST、AVC、DPM、MIGEYE 或 SENSOR 动作。", rule)
        parser.recover(rule)
        return
    parser.take()
    if not tracking_bracket(parser, rule, "SEARCH ON 缺少左方括号 [。"):
        parser.recover(rule)
        return
    if parser.word() == "RPM":
        parser.take()
        application_integer(parser, rule, 0, INT32_MAX)
    else:
        common_index_value(parser, rule, 0, INT32_MAX)
    end(parser, rule, "SEARCH ON 缺少右方括号 ] 或有多余参数。")
    parser.warn("tracking.search_structure",
                "搜索和焊缝跟踪的制造模式及设备选项仍需确认。")


def special_application_statement(parser):
    """原文行 391（3,676 字节）：``IC``、``APPROACH``、``SERVOTOOL``、
    ``IC`` 的工艺参数与 ``BACKUP`` 都从这里分流。"""
    head = parser.word().upper()
    if head == "BACKUP":
        return backup_statement(parser)
    parser.take()
    if head == "IC":
        rule = "control.ic_structure"
        family = parser.word()
        if family == "COMB":
            parser.take()
            if parser.word() != "PAIR":
                parser.report("error", "IC COMB 后需要 PAIR。", rule)
            else:
                parser.take()
            state = parser.word()
            if state not in ("ENABLE", "DISABLE"):
                parser.report("error",
                              "IC COMB PAIR 需要 ENABLE 或 DISABLE。", rule)
                parser.recover(rule)
                return
            parser.take()
            common_index_value(parser, rule)
            parser.unknown("IC 的设备组合、编号和执行效果仍需确认。")
            return
        if family == "HAND":
            parser.take()
            if parser.word() != "MODEL":
                parser.report("error", "IC HAND 后需要 MODEL。", rule)
                parser.recover(rule)
                return
            parser.take()
            if not tracking_bracket(parser, rule, "IC HAND MODEL 缺少左方括号 [。"):
                parser.recover(rule)
                return
            if parser.word() != "GP":
                parser.report("error", "IC HAND MODEL 此处需要 GP。", rule)
            else:
                parser.take()
            if parser.at(":"):
                parser.take()
            else:
                parser.report("error", "IC HAND MODEL 的 GP 后缺少冒号 :。", rule)
            common_index_value(parser, rule)
            end(parser, rule, "IC HAND MODEL 缺少右方括号 ]。")
            if parser.at("="):
                parser.take()
                application_integer(parser, rule, 0, INT32_MAX)
            else:
                parser.report("error", "IC HAND MODEL 后缺少等号 =。", rule)
            parser.unknown("IC 的设备组合、编号和执行效果仍需确认。")
            return
        parser.report("error", "IC 需要 COMB PAIR 或 HAND MODEL。", rule)
        parser.recover(rule)
        return
    if head.startswith("APPROACH"):
        state = parser.word()
        if state == "RATE":
            rule = "control.approach_assignment"
        else:
            rule = "control.approach_state"
        if not tracking_bracket(parser, rule, "APPROACH 参数缺少左方括号 [。"):
            parser.recover(rule)
            return
        if parser.word() == "GP":
            parser.take()
            if parser.at(":"):
                parser.take()
            else:
                parser.report("error", "APPROACH_RATE 的 GP 后缺少冒号 :。", rule)
        if state in APPROACH_STATES or state == "DISABLE":
            parser.take()
            end(parser, rule, "APPROACH 编号缺少右方括号 ]。")
            if parser.at("="):
                parser.take()
            else:
                parser.report("error", "APPROACH 编号后缺少等号 =。", rule)
            if parser.at("..."):
                parser.take()
                parser.unknown("APPROACH_RATE 的占位值仍需确认。")
                return
            application_integer(parser, rule, 0, 100)
            if not parser.at("%"):
                parser.report("error", "APPROACH_RATE 的值后缺少百分号 %。", rule)
            else:
                parser.take()
            return
        numbered_reference(parser, rule)
        end(parser, rule, "APPROACH 编号缺少右方括号 ]。")
        if parser.at("="):
            parser.take()
        else:
            parser.report("error", "APPROACH 编号后缺少等号 =。", rule)
        if parser.at("..."):
            parser.take()
            parser.unknown("APPROACH_RATE 的占位值仍需确认。")
            return
        application_integer(parser, rule, 0, 100)
        parser.unknown("APPROACH 的编号编码、占位或状态执行效果仍需设备确认。")
        return
    if head == "SERVOTOOL":
        rule = "application.servotool_value"
        if parser.word() == "END":
            parser.take()
        if not tracking_bracket(parser, rule, "SERVOTOOL 缺少左方括号 [。"):
            parser.recover(rule)
            return
        if parser.at(":"):
            parser.take()
            parser.unknown("SERVOTOOL 外层注释的错误传播尚未闭合。")
            raise _Stop()
        numbered_reference(parser, rule)
        while parser.at(","):
            parser.take()
            numbered_reference(parser, rule)
        end(parser, rule, "SERVOTOOL 缺少右方括号 ]。")
        parser.unknown("SERVOTOOL 的设备配置及整体返回传播仍需确认。")
        return
    if head == "FN":
        return fn_statement(parser, head)
    # PPS / PPE / SS：三条工艺参数头词共用一套结构
    rule = "application.pps_value" if head == "PPS" else "application.ppe_value"
    if head == "SS":
        rule = "application.ss_value"
    if not tracking_bracket(parser, rule, "工艺参数缺少左方括号 [。"):
        parser.recover(rule)
        return
    token = parser.peek()
    if head == "PPE":
        if token is not None and getattr(token, "kind", "") in (
                "string", "system_variable", "annotation"):
            parser.take()
            parser.unknown("PPE 首项的原始 token 边界尚未覆盖。")
        else:
            parser.report("error", "PPE 首项的原始 token 边界尚未覆盖。", rule)
        if parser.at(":"):
            parser.take()
        else:
            parser.report("error", "PPE 首项后缺少冒号 :。", rule)
    if parser.at("..."):
        parser.take()
        parser.unknown("工艺参数占位值仍需确认。")
    else:
        common_index_value(parser, rule, 0, FN_PHASE_LIMIT)
    if parser.at(","):
        parser.take()
        if head == "SS":
            parser.unknown("SS 的上限来自设备 $SLSETUP[1].MAX_SCH_NO，"
                           "当前没有实际配置。")
        common_index_value(parser, rule, 0, INT32_MAX)
    end(parser, rule, "工艺参数缺少右方括号 ] 或有多余内容。")
    if head == "SS":
        parser.warn("application.mn_gate",
                    "该运动工艺参数需要可用设备配置，"
                    "当前只检查已确认的参数结构。")
    else:
        parser.warn("application.mn_gate",
                    "该工艺指令依赖制造模式及设备配置，"
                    "当前只检查已确认的参数结构。")


# ---------------------------------------------------------------- 表
#: 原文 17 个方法的顺序、首行与字节码大小（``name, line, bytes``）。
METHOD_SIZES = (
    ("contour_statement", 14, 1424),
    ("contour_value", 61, 998),
    ("seam_speed_unit", 87, 234),
    ("seam_statement", 95, 1438),
    ("seam_value", 133, 672),
    ("seam_velocity", 150, 1042),
    ("weld_control_statement", 188, 2126),
    ("weld_parameters", 251, 2516),
    ("weld_register_or_integer", 315, 400),
    ("weld_width_parameter", 326, 360),
    ("weld_float_parameters", 339, 1188),
    ("weld_parameter_unit", 377, 502),
    ("special_application_statement", 391, 3676),
    ("fn_statement", 496, 1402),
    ("backup_statement", 533, 1182),
    ("paint_statement", 570, 1330),
    ("weld_tracking_statement", 602, 1314),
)

METHOD_NAMES = tuple(name for name, _, _ in METHOD_SIZES)

#: 每个方法的局部变量表（原文 ``co_varnames``，顺序照抄）。
VARNAMES = {
    "contour_statement": ("self", "rule", "head", "fields", "field", "kind",
                          "name", "token", "value", "bound"),
    "contour_value": ("self", "bound", "placeholder", "rule", "negative",
                      "value", "scalar", "limits"),
    "seam_speed_unit": ("self", "rule", "length"),
    "seam_statement": ("self", "head", "rule", "fields", "i", "field",
                       "following_v"),
    "seam_value": ("self", "time", "signed", "rule", "value"),
    "seam_velocity": ("self", "rule", "negative", "indirect", "nested",
                      "value", "number", "_", "unit", "maximum"),
    "weld_control_statement": ("self", "head", "name", "rule", "field",
                               "maximum", "token", "value", "end", "i"),
    "weld_parameters": ("self", "head", "weld", "rule", "action", "equipment",
                        "slots", "value", "separator", "tail"),
    "weld_register_or_integer": ("self", "rule", "maximum", "token", "value"),
    "weld_width_parameter": ("self", "separator", "rule", "token", "value"),
    "weld_float_parameters": ("self", "slots", "equipment_tail", "rule",
                              "value", "tail"),
    "weld_parameter_unit": ("self", "rule", "unit"),
    "special_application_statement": ("self", "inline", "head", "name", "rule",
                                      "family", "state", "allowed", "end",
                                      "selector"),
    "fn_statement": ("self", "head", "rule", "_", "number", "pns", "value"),
    "backup_statement": ("self", "head", "rule", "equipment_rule", "token",
                         "_", "branch", "pair", "i", "state"),
    "paint_statement": ("self", "head", "rule", "value", "prefix"),
    "weld_tracking_statement": ("self", "head", "rule", "action", "i", "value"),
}

#: 头词 → 这一层的那一趟（原文的分派表在 ASBN 内核那边）。
DISPATCH = {
    "CTOOL": contour_statement,
    "D": contour_statement,
    "W": contour_statement,
    "L": contour_statement,
    "L1": contour_statement,
    "L2": contour_statement,
    "R": contour_statement,
    "SEAM_S": seam_statement,
    "SEAMVEL": seam_statement,
    "RESET": weld_control_statement,
    "MP OFFSET": weld_control_statement,
    "TOUCH OFFSET END": weld_control_statement,
    "SYNC_SCHED": weld_control_statement,
    "DETECT": weld_control_statement,
    "WELD": weld_parameters,
    "ARC": weld_parameters,
    "LASER": weld_parameters,
    "WID": weld_parameters,
    "IC": special_application_statement,
    "APPROACH": special_application_statement,
    "APPROACH_RATE": special_application_statement,
    "APPROACH_STOP": special_application_statement,
    "APPROACH_WAIT": special_application_statement,
    "SERVOTOOL": special_application_statement,
    "PPS": special_application_statement,
    "PPE": special_application_statement,
    "SS": special_application_statement,
    "FN": fn_statement,
    "BACKUP": backup_statement,
    "FUNC": paint_statement,
    "PAINT": paint_statement,
    "SEARCH": weld_tracking_statement,
    "TRACK": weld_tracking_statement,
}

#: 分派里推断出来的那几条：写清是怎么定的。
DISPATCH_DERIVED = {
    "CTOOL": "话术里只有「CTOOL 此处只接受 RESET。」与规则号 contour.ctool_reset。",
    "D/W/L/L1/L2/R": "六个字面量都在 contour_statement 的常量池里，"
                     "顺序与 CONTOUR_FIELD_NAMES 一致；哪一种排第几位是推断。",
    "SEAM_S": "规则号 seam.start_structure / seam.end_structure 与字面量 SEAM_S 同池；"
              "开始与结束的区分靠 SEAM 后面的字段，不在头词里。",
    "SEAMVEL": "SEAMVEL 的字面量在 seam_statement 池里，"
               "复刻把它当独立头词先接住（原文可能是 SEAM_S 里的一支）。",
    "RESET": "常量池里 'RESET ' 与 'RESET STEPPER' 两种写法，"
             "规则号 welding.reset_stepper / welding.reset_welder 各一条。",
    "MP OFFSET": "常量池里就是这一整个字面量，配规则号 offset.mp_structure。",
    "TOUCH OFFSET END": "常量池里是一个字符串 'TOUCH OFFSET END'，"
                        "配规则号 offset.touch_structure。",
    "SYNC_SCHED": "字面量与规则号 welding.sync_schedule 都在这一池。",
    "DETECT": "'DETECT 此处需要 JOINT。' 与规则号 welding.detect_joint 说明了头词。",
    "WID": "WID 只在 WELD END 之后出现（「WELD END 的可选尾部需要 WID。」），"
           "当独立头词接住是复刻的取舍。",
    "APPROACH": "常量池里只有 'APPROACH_' 前缀与 APPROACH_RATE / APPROACH_STOP，"
                "复刻按前缀分派。",
    "PAINT": "常量池里只有 FUNC 与规则号 paint.func_bitmap / paint.mn_mode，"
             "PAINT 这个头词是按规则号前缀补的。",
}

#: 只当别人的右值被调用、没有自己头词的几个方法。
HELPER_METHODS = ("contour_value", "seam_value", "seam_velocity",
                  "weld_register_or_integer", "weld_width_parameter",
                  "weld_float_parameters", "weld_parameter_unit")

# ---------------------------------------------------------------- 认领与缺口
PROVIDED = ("__doc__", "re", "struct", "models", "_integer", "rules",
            "WeldingParser")

#: 改了名的：原文 ``models`` / ``rules`` 是相对导入的模块名。
RENAMED = {
    "models": "asbnmodels",
    "re": "_re",
    "struct": "_struct",
    "rules": "asbnrules（这一层只用到前缀表，见 NARROWED）",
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
    "游标": "原文这层自己不带游标（8 个模块级名字里没有 parser_base，也没有基类名），"
            "self.take / self.word / self.expect 这些是组合到同一个解析对象上的；"
            "复刻借 applications 那层的 _Parser，而那一支第 115 轮起立在 "
            "``asbnparserbase.Cursor`` 上 —— 也就是原文 ``parser_base`` 那份游标，"
            "接线方式仍是「借一处」，不是原文那种「组合进来」。",
    "九个外来方法": "tracking_bracket / tracking_value / common_index_value / "
                    "index_group_selector / group_mask / numbered_reference / "
                    "motion_direct_reference / statement / end 都不在这一层的 8 个"
                    "名字里，原文是别处组合进来的；复刻按本文件自己的话术与常量"
                    "补最窄替身，语义未必一一对应。",
    "number_type_unknown": "原文是 Token 的方法（models 那层行 20），复刻的 Token "
                           "把它做成了属性，所以代码里不再带括号。",
    "word": "同上：原文 Token.word 在常量池里以调用形式出现，复刻是属性。",
    "规范头词": "CONTOUR_FORMS / FN_HEADS / BACKUP_STATES 这些表按常量池里的字面量"
                "拼，顺序与原文一一对应不到（没有反编译器）。",
    "退回": "原文 reject 报完会吃掉 token、recover 跳到分号之后；复刻照这个手感，"
            "但每个分支跳过多少原文没直说。",
    "空分支": "weld_parameter_unit 的「/ 之后再一个单位」是复刻补的递归，"
              "常量池里只有 'identifier' 与 '分隔符' 两种说法。",
    "轮廓形状": "CIRCULAR/OBLONG/RECT 三种形状后面的参数个数原文没在常量池里说，"
                "复刻按「圆一个、椭圆两个、矩形若干」写。",
    "设备尾部": "WELD 的 E0～E4 设备尾部与 $AWSCFG 的关系只记旁注，"
                "具体上限没恢复。",
    "FN 编号表": "FN 的十个编号写在话术里（「只支持已确认的函数编号 …」），"
                 "每个编号各要几个参数原文没有直说，FN_WITH_PNS 是复刻定的。",
}

#: 从常量池直接推出来的东西（每条都写明是怎么推的）。
DERIVED = {
    "INT32_MAX": "常量池里的 2147483647 出现在 weld_control_statement / "
                 "weld_parameters / paint_statement / weld_tracking_statement。",
    "SCALAR_MAX": "常量池里的 2147483500 出现在 contour_value 与 seam_value，"
                  "比 int32 上限小 147，说明作者自己留了余量。",
    "REGISTER_MAX": "常量池里的 32767 出现在 weld_register_or_integer 与 "
                    "weld_width_parameter，话术写明「沿低16位编码」。",
    "GROUP_BIT_MAX": "常量池里的 32768 出现在 weld_control_statement，"
                     "话术写明「不能设置第15位」。",
    "BYTE_MAX": "常量池里的 255 出现在 weld_control_statement 与 paint_statement，"
                "话术写明「SV 只写入低8位」。",
    "SEAM_APC_MAX": "常量池里的 12000 出现在 seam_velocity，"
                    "话术写「比较设备 APC 参数范围」。",
    "SEAM_VELOCITY_MAX": "常量池里的 16383（14 位全 1）出现在 seam_velocity，"
                         "话术写「编码后的低16位不能超过」。",
    "SEAM_VELOCITY_BASE": "常量池里的 2000 与 12000、16383 同池，"
                          "复刻按「速度 + 基数」算编码后低 16 位。",
    "FN_NUMBER_LIMIT": "常量池里的 9999 与 10000 出现在 fn_statement。",
    "FN_PHASE_LIMIT": "常量池里的 100 与 105 出现在 special_application_statement "
                      "与 fn_statement，一处是百分数、一处是 FN 编号。",
    "WT_FIELDS": "常量池里的 4 出现在 weld_tracking_statement，"
                 "话术写「需要四项参数」。",
    "SLOTS": "常量池里的 10 出现在 weld_float_parameters，"
             "话术写「超过已确认的10个编码槽位」。",
    "FLOAT32": "原文 import 了 struct，contour_value 的常量池里有 '<f'，"
               "所以浮点按 float32 打包再解回来。",
    "PAINT_FUNC_PATTERN": "常量池里的 '[01]*' 只出现在 paint_statement，"
                          "用 re.match 走一遍。",
}

METHOD_ORDER = METHOD_NAMES


# ---------------------------------------------------------------- 对外入口
def _statement_tokens(tokens):
    """去掉行首「N :」和句末分号，只留这条语句真正的内容。

    原文那层从 ``parser_base`` 拿到的 token 已经切好；复刻的词法器把行号与
    分号也留在流里，所以在这一处截一下（这一处是复刻自己加的接线，不是原文的
    哪一趟方法；原文 ``parser_base`` 那层还没搬，见 ``NOT_REPRODUCED``）。
    """
    items = list(tokens or ())
    while items and getattr(items[-1], "text", "") == STATEMENT_END:
        items.pop()
    if len(items) >= 2 and getattr(items[0], "kind", "") == "integer" \
            and getattr(items[1], "text", "") == ":":
        items = items[2:]
    return items


def statement_problems(tokens):
    """一条语句的 token → 若干 ``PanelProblem``（和面板同一个形）。"""
    parser = _Parser(_statement_tokens(tokens))
    head = parser.word()
    function = DISPATCH.get(head)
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
    """整段程序文本 → 这一层认的那些语句上的全部问题。"""
    out = []
    for tokens in body_statements(content):
        out.extend(statement_problems(tokens))
    return out


class WeldingParser(object):
    """原文那个类（第 13 行，类体 138 字节）：17 个方法挂在它身上。"""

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

    def contour_statement(self):
        return contour_statement(self.parser)

    def contour_value(self, bound=None):
        return contour_value(self.parser, bound)

    def seam_speed_unit(self, rule):
        return seam_speed_unit(self.parser, rule)

    def seam_statement(self):
        return seam_statement(self.parser)

    def seam_value(self, rule, time_field=False, signed=False):
        return seam_value(self.parser, rule, time_field, signed)

    def seam_velocity(self, rule):
        return seam_velocity(self.parser, rule)

    def weld_control_statement(self):
        return weld_control_statement(self.parser)

    def weld_parameters(self):
        return weld_parameters(self.parser)

    def weld_register_or_integer(self, rule, maximum=REGISTER_MAX):
        return weld_register_or_integer(self.parser, rule, maximum)

    def weld_width_parameter(self, rule):
        return weld_width_parameter(self.parser, rule)

    def weld_float_parameters(self, rule, equipment_tail=False):
        return weld_float_parameters(self.parser, rule, equipment_tail)

    def weld_parameter_unit(self, rule):
        return weld_parameter_unit(self.parser, rule)

    def special_application_statement(self):
        return special_application_statement(self.parser)

    def fn_statement(self, head=None):
        return fn_statement(self.parser, head)

    def backup_statement(self):
        return backup_statement(self.parser)

    def paint_statement(self):
        return paint_statement(self.parser)

    def weld_tracking_statement(self):
        return weld_tracking_statement(self.parser)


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
        "rules": ORIGINAL_RULE_IDS,
        "rule_prefixes": ORIGINAL_RULE_PREFIXES,
        "messages": ORIGINAL_MESSAGES,
        "names": ORIGINAL_NAME_COUNT,
        "provided": len(PROVIDED),
        "renamed": len(RENAMED),
        "not_reproduced": len(NOT_REPRODUCED),
        "narrowed": len(NARROWED),
        "derived": len(DERIVED),
        "dispatch": len(DISPATCH),
        "derived_dispatch": len(DISPATCH_DERIVED),
        "helpers": len(HELPER_METHODS),
        "limits": {
            "INT32_MAX": INT32_MAX,
            "SCALAR_MAX": SCALAR_MAX,
            "REGISTER_MAX": REGISTER_MAX,
            "GROUP_BIT_MAX": GROUP_BIT_MAX,
            "BYTE_MAX": BYTE_MAX,
            "SEAM_APC_MAX": SEAM_APC_MAX,
            "SEAM_VELOCITY_MAX": SEAM_VELOCITY_MAX,
            "FN_NUMBER_LIMIT": FN_NUMBER_LIMIT,
            "WT_FIELDS": WT_FIELDS,
        },
    }


__all__ = ["contour_statement", "contour_value", "seam_speed_unit",
           "seam_statement", "seam_value", "seam_velocity",
           "weld_control_statement", "weld_parameters",
           "weld_register_or_integer", "weld_width_parameter",
           "weld_float_parameters", "weld_parameter_unit",
           "special_application_statement", "fn_statement", "backup_statement",
           "paint_statement", "weld_tracking_statement", "WeldingParser",
           "RULE_IDS", "RULE_PREFIXES", "MESSAGES", "METHOD_SIZES",
           "METHOD_NAMES", "VARNAMES", "DISPATCH", "DISPATCH_DERIVED",
           "HELPER_METHODS", "PROVIDED", "RENAMED", "NOT_REPRODUCED",
           "NARROWED", "DERIVED", "problems", "statement_problems",
           "body_statements", "pending_names", "surface"]
