# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/rules.py`` 的 33 个指令分类表（第 105 轮搬）。

这 33 个名字就是原文模块里唯一的实质内容：分派器（上一轮搬的 ``asbnparser.py``）
拿它们判断「一行开头的词是不是这一类指令」。原文把每个分类写成 ``frozenset({...})``，
只有 7 个单元素分类写成了一个字符串（``NUMERIC_OUTPUTS = "GO"`` 这种），
而 ``head in 字符串`` 在 Python 里是**子串**判断 —— 这一点照原样保留，不改成集合。

生成方式：读 ``_study/py/PYZ.pyz.modules/app/core/asbn/rules.pyc`` 的 marshal 常量池，
按 ``LOAD_CONST`` → ``STORE_NAME`` 的顺序对上名字（脚本 ``_study/tmp60/_gen105.py``，可重复跑）。

第 106 轮补上了同一个原文模块里的另一半：模块顶部那层「从 json 读资源」的代码，
现在在 ``app/asbnresources.py``（``ROOT`` / 两个文件名 / ``@lru_cache(maxsize=1)``
的 ``rule_data`` ``token_data`` ``compound_index``）。这个文件把它的三样东西转出来，
好让「分类表」与「资源」两件事在文档里各有出处。
"""

from __future__ import absolute_import

import asbnresources

#: 原文模块及其体量，好让文档里的数字有出处。
ORIGINAL_MODULE = "app/core/asbn/rules.py"
ORIGINAL_BYTES = 6435
CODE_OBJECTS = 4

#: 33 个名字，按原文字面顺序。
SET_NAMES = (
    "ARITHMETIC",
    "COMPARISONS",
    "REFERENCES",
    "DIGITAL_OUTPUTS",
    "NUMERIC_OUTPUTS",
    "READ_ONLY_INPUTS",
    "ADVANCED_STANDALONE",
    "FRAME_NUMBER_HEADS",
    "FRAME_REFERENCE_HEADS",
    "GROUP_NAMES",
    "CONTROL_HEADS",
    "ADDITIONAL_CONTROL_HEADS",
    "SPEED_LIMIT_HEADS",
    "ZONE_HEADS",
    "MULTIGROUP_HEADS",
    "LVC_APC_HEADS",
    "CALIBRATION_START_HEADS",
    "CALIBRATION_END_HEADS",
    "CALIBRATION_EMPTY_HEADS",
    "DETECTION_HEADS",
    "TRACKING_HEADS",
    "PAINT_HEADS",
    "WELD_TRACKING_HEADS",
    "PROGRAM_HANDLER_HEADS",
    "SPECIAL_APPLICATION_HEADS",
    "WELD_CONTROL_HEADS",
    "CONTOUR_HEADS",
    "SEAM_HEADS",
    "FORCE_HEADS",
    "SENSOR_HEADS",
    "WATER_RESET_HEADS",
    "PRESS_HEADS",
    "SUPPORTED_HEADS",
)

#: 有的分类在原文里是一个字符串而不是集合。
SINGLE_WORD_SETS = (
    "NUMERIC_OUTPUTS",
    "FRAME_NUMBER_HEADS",
    "SPEED_LIMIT_HEADS",
    "MULTIGROUP_HEADS",
    "WELD_TRACKING_HEADS",
    "SENSOR_HEADS",
    "WATER_RESET_HEADS",
)

# ARITHMETIC：算术运算符，用于表达式
ARITHMETIC = frozenset({
    "*", "+", "-", "/", "DIV", "MOD",
})

# COMPARISONS：比较运算符，用于 IF/SELECT 的条件
COMPARISONS = frozenset({
    "!=", "<", "<=", "<>", "=", ">", ">=",
})

# REFERENCES：能被引用的数据类别简称（寄存器、IO、位置、计时器等）
REFERENCES = frozenset({
    "AI", "AO", "AR", "DI", "DO", "F", "GI", "GO", "LBL", "M", "P", "PR", "R", "RDI",
    "RDO", "RI", "RO", "SDI", "SDO", "SI", "SO", "SR", "TIMER", "UI", "UO", "WDI",
    "WDO", "WI", "WO",
})

# DIGITAL_OUTPUTS：可写的数字量输出类别
DIGITAL_OUTPUTS = frozenset({
    "DO", "F", "M", "RDO", "RO", "SDO", "SO", "UO", "WDO", "WO",
})

# NUMERIC_OUTPUTS：可写的数值输出类别（原文只写了这一个词）
NUMERIC_OUTPUTS = "GO"  # 原文这里就是一个字符串，`head in` 是子串判断

# READ_ONLY_INPUTS：只读的输入类别
READ_ONLY_INPUTS = frozenset({
    "AI", "DI", "GI", "RDI", "RI", "SDI", "SI", "UI", "WDI", "WI",
})

# ADVANCED_STANDALONE：独立执行的高级指令
ADVANCED_STANDALONE = frozenset({
    "GAS", "GAS1", "GAS2", "MINUTE_OUTPUT_RQ", "POWER_CONTROL", "WIRE_CONTROL",
})

# FRAME_NUMBER_HEADS：坐标系编号写法
FRAME_NUMBER_HEADS = "UTOOL_NUM"  # 原文这里就是一个字符串，`head in` 是子串判断

# FRAME_REFERENCE_HEADS：引用坐标系的头
FRAME_REFERENCE_HEADS = frozenset({
    "EPC_SCH", "UFRAME", "UTOOL",
})

# GROUP_NAMES：运动组名
GROUP_NAMES = frozenset({
    "GP", "GP1", "GP2", "GP3", "GP4", "GP5", "GP6", "GP7", "GP8",
})

# CONTROL_HEADS：程序控制类
CONTROL_HEADS = frozenset({
    "ABORT", "CLEAR_RESUME_PROG", "END", "LOCK", "PAUSE", "RETURN_PATH_DSBL", "UNLOCK",
})

# ADDITIONAL_CONTROL_HEADS：补充的程序控制类
ADDITIONAL_CONTROL_HEADS = frozenset({
    "CALMATRIX", "CONCURRENT", "ENDCONCUR", "FOLLOW", "OCP", "SEMAPHORE", "SEND",
    "SOFTFLOAT", "STICK", "STITCH", "TIMER_OVERFLOW", "TORQ_LIMIT",
})

# SPEED_LIMIT_HEADS：速度上限写法
SPEED_LIMIT_HEADS = "LINEAR_MAX_SPEED"  # 原文这里就是一个字符串，`head in` 是子串判断

# ZONE_HEADS：区域进出类
ZONE_HEADS = frozenset({
    "ENTERZONE", "EXITZONE", "SYNCZONE", "WAITZONE",
})

# MULTIGROUP_HEADS：多组同时动作的写法
MULTIGROUP_HEADS = "INDEPENDENT GP"  # 原文这里就是一个字符串，`head in` 是子串判断

# LVC_APC_HEADS：LVC / APC 起止段
LVC_APC_HEADS = frozenset({
    "APC_END", "APC_START", "LVC_END", "LVC_START", "NORMAL_MOTION_END",
    "NORMAL_MOTION_START",
})

# CALIBRATION_START_HEADS：标定段的开头
CALIBRATION_START_HEADS = frozenset({
    "CALIB_START", "MULTI_ARM_FRAME_START", "UFRAME_START", "UTOOL_START",
    "VISION_FRAME_START",
})

# CALIBRATION_END_HEADS：标定段的结尾
CALIBRATION_END_HEADS = frozenset({
    "CALIB_END", "UFRAME_END", "UTOOL_END", "VISION_FRAME_END",
})

# CALIBRATION_EMPTY_HEADS：不改标定、只更新数值的写法
CALIBRATION_EMPTY_HEADS = frozenset({
    "DETECT_CURPOS", "MULTI_ARM_FRAME_END", "UPDATE_FRAME", "UPDATE_TOOL",
})

# DETECTION_HEADS：检测类
DETECTION_HEADS = frozenset({
    "DETECT_CIRCLE", "DETECT_JOINT", "DETECT_POINT", "DETECT_VISION",
})

# TRACKING_HEADS：跟踪类
TRACKING_HEADS = frozenset({
    "ACCUTRIG", "DEFENC", "ENC", "GONE_TIME", "LINE", "LINECOUNT", "LINERATE",
    "LINESIM", "LINESTOP", "SELBOUND", "SETBOUND", "SETEXTRM", "SETTRIG",
    "START_PROFILE", "STOP_TRACKING", "STOP_VTRK", "TRKUFRAME", "VISUFRAME",
})

# PAINT_HEADS：涂装类
PAINT_HEADS = frozenset({
    "ELECTROSTAT", "FUNC", "GUNSEL", "PRESET",
})

# WELD_TRACKING_HEADS：焊接跟踪（原文只写了这一个词）
WELD_TRACKING_HEADS = "TRACK"  # 原文这里就是一个字符串，`head in` 是子串判断

# PROGRAM_HANDLER_HEADS：程序调用/恢复类
PROGRAM_HANDLER_HEADS = frozenset({
    "ERROR_PROG", "MAINT_PROG", "RESUME_PROG",
})

# SPECIAL_APPLICATION_HEADS：专用应用类
SPECIAL_APPLICATION_HEADS = frozenset({
    "APPROACH_RATE", "APPROACH_STOP", "APPROACH_WAIT", "BACKUP", "FN", "IC", "PPE",
    "PPS", "SERVOTOOL", "SS",
})

# WELD_CONTROL_HEADS：焊接控制类
WELD_CONTROL_HEADS = frozenset({
    "ARC", "DETECT", "LASER", "MP OFFSET", "RESET STEPPER", "RESET WELDER",
    "SYNC_SCHED", "TOUCH OFFSET", "TOUCH OFFSET END", "WELD",
})

# CONTOUR_HEADS：轮廓类
CONTOUR_HEADS = frozenset({
    "CIRCULAR", "CTOOL", "OBLONG", "RECT",
})

# SEAM_HEADS：焊缝类
SEAM_HEADS = frozenset({
    "SEAMVEL", "SEAM_E", "SEAM_S",
})

# FORCE_HEADS：力控类
FORCE_HEADS = frozenset({
    "AUTO", "END CONDITION", "FORCE", "GET", "SENSOR DIAGNOSIS", "TORQUE ERROR",
})

# SENSOR_HEADS：传感器类（原文只写了这一个词）
SENSOR_HEADS = "MIGEYE"  # 原文这里就是一个字符串，`head in` 是子串判断

# WATER_RESET_HEADS：复位水气（原文只写了一个短语）
WATER_RESET_HEADS = "RESET WATER SAVER"  # 原文这里就是一个字符串，`head in` 是子串判断

# PRESS_HEADS：压装类
PRESS_HEADS = frozenset({
    "CTRL_POSITION", "CTRL_PRESSURE", "PRESSURE", "PRESS_MOTION", "PRESS_MOTN",
    "SPOTPROGTOUCH_DSB", "SPTCH_OFS", "SPTCH_RSD", "UPDET_OFS",
})

# SUPPORTED_HEADS：语法库认得的单条指令头（并集之外剩下的那批）
SUPPORTED_HEADS = frozenset({
    "...", "AUTOZONE", "COL", "DIAG_END", "DIAG_REC", "DIAG_REC_SEC", "DIAG_START",
    "FIND", "IB", "IBGN", "JOINT", "LINEAR", "MACRO_", "MESSAGE", "MONITOR", "NONE",
    "OFFSET CONDITION", "OVERRIDE", "PALLETIZING", "PAYLOAD", "PCVIS", "PL", "PNIO",
    "PR_CALL", "PS", "RCV", "RSR", "RUN", "SAMPLE", "SD", "SE", "SEL",
    "SKIP CONDITION", "TC_ONLINE", "TOOL", "TOOL_OFFSET CONDITION", "VIS", "VISION",
    "VOFFSET CONDITION", "WAITCONV", "WHEN",
})


#: 名字 → 它那几个词（字符串分类当成一个词，方便数与比）。
BY_NAME = {
    name: (frozenset({globals()[name]}) if isinstance(globals()[name], str)
           else globals()[name])
    for name in SET_NAMES
}

#: 33 个分类里出现过的所有词（去重，按字母序），用来问「这个头原文认不认」。
ALL_WORDS = frozenset(
    word for name in SET_NAMES for word in BY_NAME[name]
)

#: 每个分类有几个词（照着数出来的，文档里直接引这些数）。
SIZES = {name: len(BY_NAME[name]) for name in SET_NAMES}


def holds(name, head):
    """原文那句 ``head in 某个分类`` 的等价写法。

    集合分类是成员判断；那 7 个写成字符串的分类照原样做**子串**判断，
    所以 ``holds("NUMERIC_OUTPUTS", "G")`` 也是真 —— 这是原文的行为，不修饰。
    """
    value = globals().get(name)
    word = str(head or "").strip().upper()
    if isinstance(value, str):
        return word in value
    if value is None:
        return False
    return word in value


def owners(head):
    """这个词头落在哪些分类里（按 ``SET_NAMES`` 的顺序，可能不止一个）。"""
    return [name for name in SET_NAMES if holds(name, head)]


def known(head):
    """原文这 33 个分类里出现过它没有。"""
    word = str(head or "").strip().upper()
    if word in ALL_WORDS:
        return True
    return any(holds(name, word) for name in SINGLE_WORD_SETS)


# --- 资源层（第 106 轮搬，原文在 asbnresources.py 那一份里） --------------------

#: 原文 rules.py 顶部算出来的资源文件夹与两个文件名。
RESOURCE_DIR = asbnresources.RESOURCE_DIR
RULES_FILE = asbnresources.RULES_FILE
TOKENS_FILE = asbnresources.TOKENS_FILE

#: 原文三个读取函数的缓存大小（``@lru_cache(maxsize=1)``）。
RESOURCE_CACHE_SIZE = asbnresources.CACHE_SIZE


def resource_status():
    """这层要用的两个 json 在不在（正文见 ``asbnresources.status``）。"""
    return asbnresources.status()


def resource_ids():
    """有 ``asbn-rules.json`` 就返回它的 ``id`` 集合，没有就空集合。

    **原文没有这条退路**：原文的 ``rule_data()`` 文件不在就抛 ``FileNotFoundError``。
    这里多一层「没有就当空」只是不想让复刻在没有那两个资源文件时炸掉；
    拿到的确实不是空集合时，说明是有人把资源放进了 ``app/resources/asbn``。
    """
    if not asbnresources.status()["rules_present"]:
        return frozenset()
    return frozenset(asbnresources.rule_data())


