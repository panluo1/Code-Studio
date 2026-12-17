# -*- coding: utf-8 -*-
"""``/POS`` 位置定义的逐字段检查。

对应原文 ``app/core/asbn/positions.py``（转储 ``core\\asbn\\positions.pyc`` 21,489 字节，
14 个代码对象）。模块文档串是 ``POS 位置定义与坐标数据。``，上游取 ``re``、
``models.Token``、``_integer``、解析层基类 ``ParserBase`` 和 ``rules.rule_data``，
对外只发一个 ``PositionsParser`` 类。

上一轮（第 101 轮）接的是**整篇文件的骨架**：``/POS`` 里的花括号少了会报
``位置定义缺少结束花括号。``。这一轮接着往花括号**里面**走，一个位置定义
（``P[1]{ … };``、``UFRAME[1]{ … };``、``UTOOL[1]{ … };``）逐字段核对。

=============== ======= ===========================================================
源方法            源行     管什么
=============== ======= ===========================================================
``position_integer``      17   位置编号 / UF / UT：要直接整数，长度与数值都有上限
``position_frame``        26   组里的 ``UF : 0, UT : 1``（UFRAME / UTOOL 编号）
``position_conversion``   35   ``CNV_JPOS``（位置转换，要设备坐标与轴配置）
``position_value``        43   一个坐标/关节数值 + 它的单位
``position_config``       74   ``CONFIG : 'N U T, 0, 0, 0'`` 这串的编解码
``position_cartesian``   144   ``CONFIG`` 之后固定的 X/Y/Z/W/P/R 六个坐标
``position_joints``      189   ``J1`` 起连续递增的关节值，再接 ``E1`` 起的附加轴
``position_definition``  211   一个定义的外层：名字、``[`` 编号 ``]``、``{`` 组 ``}``
=============== ======= ===========================================================

**本轮搬进来的范围**：定义外层（P / UFRAME / UTOOL 分派、方括号、花括号、可选注释、
``GP`` 组头、组号范围与「组有没有在 DEFAULT_GROUP 里启用」、重复组）、
``UF`` / ``UT`` 两个编号、``CONFIG`` 那串单引号文本与它的字母/转数槽位、
``CONFIG`` 之后的六个坐标与单位、``J1``… 与 ``E1``… 的连续性与单位、
``R`` 之后的附加轴、``CNV_JPOS`` / ``AUTO_UNINIT_POSN`` 两个特殊词。

**没搬的部分**（写在这里，免得以后以为已经做了）：

1. ``position.p_literal_index``（``P[n]`` 在 ``/MN`` 指令里 1～32767）与
   ``position.pr_device_capacity``（``PR`` 上限取设备变量）属于**指令层**，不在这个
   模块里 —— 这个模块只管 ``/POS`` 段里的定义。原文的 ``definition_end`` 也明说了
   「``P`` 编号截为低 16 位，不在此处施加 ``/MN`` 的 1 至 32767 上限」，所以这里
   不查那个上限。
2. ``CONFIG`` 的设备掩码（``mlstr2cf`` 那套 F/N、L/R、D/U、B/T 按设备配置取值）、
   关节限位、三字节转数与浮点格式化：原文这几处都要读控制器配置，本复刻没有设备，
   所以只做**不依赖设备**的那一半，其余发「仍需确认」的提示，见下面第 3 条。
3. 「取决于设备」的四类判据一律**不发错误**、只发提示（原文的 ``unknown``）：
   ``UF`` 允许 0 而 ``UT`` 必须大于 0（``ut_minimum_when_configured``）、
   关节实际轴数与 J/E 数量（``require_six_joints_without_device: false`` ——
   原文自己就说了「不能默认所有组都是六轴」）、关节单位与轴类型是否匹配
   （``axis_unit_match_depends_on_configuration``）、``GP*`` 的跳读范围。
   所以**不要**指望这里报「UT 写了 0」或「只写了三个关节」。
4. 逆坐标（``CONTROL_CODE`` 首载荷最低位为 1 时坐标换成 ``RX``…``RR``）只核**字段名
   与顺序**，真正的坐标反变换（原文调 ``mlwpr2xf`` / ``mlinvert`` / ``mlxf2wpr``）
   没有：那条提示是 ``逆坐标字段需要对应 CONTROL_CODE 和坐标变换配置。``
5. 注释（``P[1:"注释"]``）只核双引号在不在，32 字节切片与「和已有位置注释合并」
   仍是原文没定死的部分（提示 ``位置注释的源字节切片和已有注释合并仍需确认。``）。

文案、规则号、等级全部是原文常量池里的原句（下面每条都注了出自哪个方法）：

* ``POS 定义此处需要 P、UFRAME 或 UTOOL。`` — ``position_definition``，规则 ``position.definition_dispatch``
* ``该位置定义名称的源编码或别名尚未覆盖。`` — 同上，提示
* ``位置编号此处需要直接整数。`` — ``position_integer``
* ``位置编号的源数值编码仍需确认。`` — 同上（编号超过 39 个字符或 2147483500）
* ``位置定义缺少左方括号。`` / ``位置定义缺少右方括号。`` / ``位置定义缺少左花括号。``
  / ``位置定义缺少右花括号。`` / ``位置定义结束后仍有多余内容。`` — ``position_definition``，
  规则 ``position.definition_end``
* ``位置定义的注释需要起始双引号。`` / ``位置注释的源字节切片和已有注释合并仍需确认。`` — 同上
* ``位置组此处需要 GP 和直接组号。`` / ``位置运动组编号必须在 1 至 8 之间。``
  / ``该位置组未在 DEFAULT_GROUP 中启用。`` / ``重复位置组在部分设备配置下会被拒绝。``
  / ``位置组号后缺少冒号。`` / ``位置组需要 CONFIG 坐标数据或从 J1 开始的关节数据。``
  / ``GP* 在部分配置下跳读位置原文，其结果仍需设备确认。``
  / ``空位置定义的组初始化和保存结果仍需设备确认。`` — ``position_definition``，
  规则 ``position.group_header_mask``
* ``UF/UT 的 F/E 编码取决于控制器配置。`` / ``UF/UT 的字节截断和设备容量仍需确认。``
  — ``position_frame``，规则 ``position.frame_selector``
* ``笛卡尔位置缺少 CONFIG。`` / ``CONFIG 后缺少冒号。`` / ``CONFIG 配置串缺少起始单引号。``
  / ``CONFIG 配置串缺少结束单引号。`` / ``CONFIG 配置串后缺少逗号。`` /
  ``位置坐标此处需要 `` + 字段名 + ``，坐标字段必须保持顺序。`` /
  ``X 后缺少等号。``（`= ` 前面是字段名，常量池里那句就是「 后缺少等号。」）/
  ``位置坐标之间缺少逗号。`` / ``逆坐标字段需要对应 CONTROL_CODE 和坐标变换配置。``
  — ``position_cartesian``，规则 ``position.cartesian_fields``
* ``此位置值需要浮点数，例如 0.0；不接受普通整数、引用或表达式。`` /
  ``负号后需要位置浮点数。`` / ``位置浮点数的源截断和编码仍需确认。`` /
  ``该位置数值在源扫描器中的浮点编码仍需确认。`` / ``未初始化坐标的保存结果仍需设备确认。`` /
  ``未初始化位置占位符缺少结束星号。`` / ``该位置占位符需要 8 个星号。`` /
  ``位置占位符的配置门槛和源尾部处理仍需确认。`` / ``此位置值需要单位 `` + 单位 + ``。``
  — ``position_value``，笛卡尔走 ``position.cartesian_float_value``，
  关节走 ``position.joint_float_unit``
* ``关节值必须从 J1 开始连续递增，且放在 E 轴之前。`` /
  ``外部轴必须在关节值之后，从 E1 开始连续递增。`` /
  ``此处需要连续的 J1 至 J9 或 E1 至 E3。`` / ``关节或外部轴名称后缺少等号。``
  — ``position_joints``，规则 ``position.joint_sequence``
* ``位置坐标末尾的逗号后缺少外部轴值。`` / ``外部轴值之间缺少逗号。`` /
  ``该附加坐标轴名称和数量需要设备结构确认。`` /
  ``笛卡尔附加轴的数量、名称和单位匹配仍需设备配置。`` / ``附加坐标轴后缺少等号。``
  — ``position_cartesian``，规则 ``position.cartesian_external_axes``
* ``CONFIG 原文或数值的源编码仍需确认。`` / ``CONFIG 超出已恢复的源缓冲范围，暂不能确认编码结果。``
  — ``position_config``，规则 ``position.config_source_scan``
* ``CONFIG 配置串的字符、转数或逗号顺序不符合已确认的读取规则。``
  — 同上，规则 ``position.config_codec_flags``
* ``该 CONFIG 写法的接受或转换结果取决于设备读取模式，暂不能确认。``
  — 同上，规则 ``position.config_codec_turn_slots``
* ``CONFIG 转数读取只保留首个字符，例如 12 会按 1 编码；请确认实际转数。``
  — 同上，等级 ``warning``，规则 ``position.config_turn_first_character``
* ``CNV_JPOS 的位置转换仍需设备坐标和轴配置。`` / ``AUTO_UNINIT_POSN 的组覆盖和轴初始化仍需设备配置。``
  — ``position_conversion`` / ``position_definition``，规则 ``position.conversion_and_uninitialized``

数字也全是原文的：编号最长 ``39`` 个字符、数值上限 ``2147483500``、``UF``/``UT`` 各存
一个字节（``255``；字母 ``F`` 记 ``255``、``E`` 记 ``254``）、组号 ``1``…``8``、
坐标六项 ``X Y Z W P R`` 配单位 ``MM MM MM DEG DEG DEG``（逆坐标换 ``RX RY RZ RW RP RR``，
``CONTROL_CODE`` 首载荷最低位为 ``1`` 时走这条）、关节名 ``J1``…``J9``、附加轴名
``E1``…``E3``、未初始化占位符 ``UNINIT`` / ``*UNINIT*`` / 八个星号、``CONFIG`` 源缓冲
``32`` 字节（最多拼 ``31`` 个字符）、转数最多 ``3`` 个槽位。

四条**我自己的判断**（原文常量池里没直接说，记在这里）：

1. ``重复位置组在部分设备配置下会被拒绝。`` 这句原文的等级看不出来；它自己说「部分
   设备配置下」，所以这里发**警告**而不是错误。
2. 组号大于 ``DEFAULT_GROUP`` 槽位数时（掩码可能只写 5 个槽、而组号能到 8）
   **不报**「未启用」—— 槽位不够就没法判断，宁可少说。
3. 真实 ``.LS`` 里一组长坐标折成两行，折行处**没有逗号**；原文的规则只说「坐标之间
   缺逗号」是错，所以这里把「下一个词已经换行」也当分隔符，**同一行**缺逗号才报错。
   十字（``CONFIG`` 串后面）同理。原文没写这条豁免，是为了让真实文件不被误报。
4. ``CONFIG`` 里同一个字母出现两次（例如 ``'N U N'``），哪次生效取决于控制器读取顺序，
   原文没给规矩，这里只发一条**提示**（``position.config_device_flag_sequence``，
   整份文件只报一次）。

与骨架层（上一轮那个模块）的分工：``/POS`` 段里少了右花括号，由骨架层报
``位置定义缺少结束花括号。``；这里遇到没闭合的定义**直接收工、不再重复报**。
"""
from __future__ import print_function

import re

import attributes
import asbnparserbase
from asbnmodels import PANEL_LEVELS, panel_level
from asbnvalidation import LINE_NO, PanelProblem, SECTION_RE, physical_lines

__all__ = [
    "DEFINITION_HEADS", "NAME_MAX_CHARACTERS", "INTEGER_MAX", "FRAME_F", "FRAME_E",
    "MIN_GROUP", "MAX_GROUP", "CARTESIAN_FIELDS", "CARTESIAN_UNITS", "REVERSE_FIELDS",
    "JOINT_NAMES", "EXTERNAL_NAMES", "STAR_COUNT", "PLACEHOLDERS",
    "CONFIG_FLAG_PAIRS", "CONFIG_FLAG_LETTERS", "CONFIG_TURN_SLOTS",
    "CONFIG_BUFFER_BYTES", "CONFIG_MAXIMUM_CHARACTERS", "COMING_TEXT_MAXIMUM_BYTES",
    "RULE_DISPATCH", "RULE_END", "RULE_GROUP", "RULE_FRAME", "RULE_CARTESIAN",
    "RULE_VALUE", "RULE_EXTERNAL", "RULE_JOINTS", "RULE_JOINT_VALUE",
    "RULE_CONFIG_SCAN", "RULE_CONFIG_FLAGS", "RULE_CONFIG_SLOTS", "RULE_CONFIG_TURN",
    "RULE_CONVERSION", "Token", "PositionDefinition", "position_lines", "tokenize",
    "split_definitions", "check_definitions", "problems",
]

# ---------------------------------------------------------------- 原文的规则号
RULE_DISPATCH = "position.definition_dispatch"
RULE_END = "position.definition_end"
RULE_GROUP = "position.group_header_mask"
RULE_FRAME = "position.frame_selector"
RULE_CARTESIAN = "position.cartesian_fields"
RULE_VALUE = "position.cartesian_float_value"
RULE_EXTERNAL = "position.cartesian_external_axes"
RULE_JOINTS = "position.joint_sequence"
RULE_JOINT_VALUE = "position.joint_float_unit"
RULE_CONFIG_SCAN = "position.config_source_scan"
RULE_CONFIG_FLAGS = "position.config_codec_flags"
RULE_CONFIG_SLOTS = "position.config_codec_turn_slots"
RULE_CONFIG_TURN = "position.config_turn_first_character"
RULE_CONFIG_FLAG_DEVICE = "position.config_device_flag_sequence"
RULE_CONVERSION = "position.conversion_and_uninitialized"

# ---------------------------------------------------------------- 原文的常量池原句
M_DISPATCH_HEADS = "POS 定义此处需要 P、UFRAME 或 UTOOL。"
M_DISPATCH_ENCODING = "该位置定义名称的源编码或别名尚未覆盖。"
M_INTEGER_KIND = "位置编号此处需要直接整数。"
M_INTEGER_ENCODING = "位置编号的源数值编码仍需确认。"
M_END_LEFT_BRACKET = "位置定义缺少左方括号。"
M_END_RIGHT_BRACKET = "位置定义缺少右方括号。"
M_END_LEFT_BRACE = "位置定义缺少左花括号。"
M_END_RIGHT_BRACE = "位置定义缺少右花括号。"
M_END_TRAILING = "位置定义结束后仍有多余内容。"
M_ANNOTATION_QUOTE = "位置定义的注释需要起始双引号。"
M_ANNOTATION_SLICE = "位置注释的源字节切片和已有注释合并仍需确认。"
M_GROUP_HEAD = "位置组此处需要 GP 和直接组号。"
M_GROUP_RANGE = "位置运动组编号必须在 1 至 8 之间。"
M_GROUP_NOT_ENABLED = "该位置组未在 DEFAULT_GROUP 中启用。"
M_GROUP_DUPLICATE = "重复位置组在部分设备配置下会被拒绝。"
M_GROUP_COLON = "位置组号后缺少冒号。"
M_GROUP_NEEDS_DATA = "位置组需要 CONFIG 坐标数据或从 J1 开始的关节数据。"
M_GROUP_WILDCARD = "GP* 在部分配置下跳读位置原文，其结果仍需设备确认。"
M_GROUP_EMPTY = "空位置定义的组初始化和保存结果仍需设备确认。"
M_FRAME_LETTER = "UF/UT 的 F/E 编码取决于控制器配置。"
M_FRAME_BYTES = "UF/UT 的字节截断和设备容量仍需确认。"
M_FRAME_COLON = " 后缺少冒号。"
M_FRAME_COMMA = " 编号后缺少逗号。"
M_CARTESIAN_CONFIG = "笛卡尔位置缺少 CONFIG。"
M_CONFIG_COLON = "CONFIG 后缺少冒号。"
M_CONFIG_OPEN_QUOTE = "CONFIG 配置串缺少起始单引号。"
M_CONFIG_CLOSE_QUOTE = "CONFIG 配置串缺少结束单引号。"
M_CONFIG_COMMA = "CONFIG 配置串后缺少逗号。"
M_CARTESIAN_NEXT = "位置坐标此处需要 "
M_CARTESIAN_ORDER = "，坐标字段必须保持顺序。"
M_CARTESIAN_EQUAL = " 后缺少等号。"
M_CARTESIAN_COMMA = "位置坐标之间缺少逗号。"
M_CARTESIAN_REVERSE = "逆坐标字段需要对应 CONTROL_CODE 和坐标变换配置。"
M_VALUE_FLOAT = "此位置值需要浮点数，例如 0.0；不接受普通整数、引用或表达式。"
M_VALUE_MINUS = "负号后需要位置浮点数。"
M_VALUE_LENGTH = "位置浮点数的源截断和编码仍需确认。"
M_VALUE_UNVERIFIED = "该位置数值在源扫描器中的浮点编码仍需确认。"
M_VALUE_UNINIT = "未初始化坐标的保存结果仍需设备确认。"
M_VALUE_STAR_END = "未初始化位置占位符缺少结束星号。"
M_VALUE_STAR_COUNT = "该位置占位符需要 8 个星号。"
M_VALUE_STAR_TAIL = "位置占位符的配置门槛和源尾部处理仍需确认。"
M_VALUE_UNIT = "此位置值需要单位 "
M_JOINT_ORDER = "关节值必须从 J1 开始连续递增，且放在 E 轴之前。"
M_EXTERNAL_ORDER = "外部轴必须在关节值之后，从 E1 开始连续递增。"
M_JOINT_SEQUENCE = "此处需要连续的 J1 至 J9 或 E1 至 E3。"
M_JOINT_EQUAL = "关节或外部轴名称后缺少等号。"
M_EXTERNAL_TRAILING = "位置坐标末尾的逗号后缺少外部轴值。"
M_EXTERNAL_COMMA = "外部轴值之间缺少逗号。"
M_EXTERNAL_STRUCTURE = "该附加坐标轴名称和数量需要设备结构确认。"
M_EXTERNAL_CONFIGURATION = "笛卡尔附加轴的数量、名称和单位匹配仍需设备配置。"
M_EXTERNAL_EQUAL = "附加坐标轴后缺少等号。"
M_CONFIG_SOURCE = "CONFIG 原文或数值的源编码仍需确认。"
M_CONFIG_BUFFER = "CONFIG 超出已恢复的源缓冲范围，暂不能确认编码结果。"
M_CONFIG_FLAGS = "CONFIG 配置串的字符、转数或逗号顺序不符合已确认的读取规则。"
M_CONFIG_SLOTS = "该 CONFIG 写法的接受或转换结果取决于设备读取模式，暂不能确认。"
M_CONFIG_TURN = "CONFIG 转数读取只保留首个字符，例如 12 会按 1 编码；请确认实际转数。"
M_CONVERSION = "CNV_JPOS 的位置转换仍需设备坐标和轴配置。"
M_AUTO_UNINIT = "AUTO_UNINIT_POSN 的组覆盖和轴初始化仍需设备配置。"

#: 定义外层认的三个词（``position_definition`` 的 ``definition_heads``）。
DEFINITION_HEADS = ("P", "UFRAME", "UTOOL")

#: 编号最多 39 个字符、数值上限 2147483500（``position_integer`` 常量池）。
NAME_MAX_CHARACTERS = 39
INTEGER_MAX = 2147483500

#: ``UF`` / ``UT`` 各存一个字节；字母 F 记 255、E 记 254（``position_frame``）。
FRAME_F = 255
FRAME_E = 254
FRAME_MAXIMUM = 255

#: 组号范围（``maximum_unconfigured_group`` 是 8）。
MIN_GROUP = 1
MAX_GROUP = 8

#: 笛卡尔六个坐标与它们的单位（``position.cartesian_fields`` 的 ``fields`` / ``units``）。
CARTESIAN_FIELDS = ("X", "Y", "Z", "W", "P", "R")
CARTESIAN_UNITS = ("MM", "MM", "MM", "DEG", "DEG", "DEG")

#: 逆坐标的六个名字（``reverse_fields``）；``CONTROL_CODE`` 首载荷最低位为 1 时用这组。
REVERSE_FIELDS = ("RX", "RY", "RZ", "RW", "RP", "RR")
REVERSE_PAYLOAD_BIT = 1

#: 关节名与附加轴名（``joint_names`` / ``external_names``）。
JOINT_NAMES = tuple("J%d" % index for index in range(1, 10))
EXTERNAL_NAMES = ("E1", "E2", "E3")

#: 未初始化占位符：``UNINIT``、``*UNINIT*``、八个星号。
PLACEHOLDERS = ("UNINIT", "*UNINIT*")
STAR_COUNT = 8

#: ``CONFIG`` 那串的编解码：四对标志字母与转数槽位。
CONFIG_FLAG_PAIRS = (("F", "N"), ("L", "R"), ("D", "U"), ("T", "B"))
CONFIG_FLAG_LETTERS = frozenset("FNLRDUTB")
CONFIG_TURN_SLOTS = 3
CONFIG_BUFFER_BYTES = 32
CONFIG_MAXIMUM_CHARACTERS = 31

#: 位置定义里注释原文只留 32 字节（``position.definition_end`` 的 ``comment_source_bytes``）。
COMING_TEXT_MAXIMUM_BYTES = 32

#: ``GP\d+`` 那种写法（``position_definition`` 里 ``fullmatch`` 用的那一条）。
GROUP_WORD_RE = re.compile(r"GP(\d+)\Z", re.IGNORECASE)

#: 附加坐标轴名（``position_cartesian`` 里 ``fullmatch`` 用的 ``[EA][1-9]\\d*``）。
EXTERNAL_AXIS_RE = re.compile(r"[EA][1-9]\d*\Z")

#: 关节名 / 附加轴名逐项比对用。
JOINT_WORD_RE = re.compile(r"J[1-9]\Z")
EXTERNAL_WORD_RE = re.compile(r"E[1-3]\Z")

#: 面板等级换算与骨架层完全同一套（原文 ``emit`` 那三个英文词）。
#: 原文等级到面板等级的译法只在 ``asbnmodels`` 里写一份（第 118 轮起）。


class Token(object):
    """一个词（原文 ``models.Token`` 的替身）：种类、原文、行号、列号（都 0 起）。"""

    __slots__ = ("kind", "text", "line", "column")

    def __init__(self, kind, text, line, column):
        self.kind = kind
        self.text = text
        self.line = line
        self.column = column

    def __repr__(self):
        return "Token(%s, %r, %d:%d)" % (self.kind, self.text, self.line, self.column)


class PositionDefinition(object):
    """一条位置定义在原文里的位置（行号 / 列号 / 结束行号），给面板跳转用。"""

    __slots__ = ("head", "number", "line", "end_line", "end_column", "problems")

    def __init__(self, head, number, line):
        self.head = head
        self.number = number
        self.line = line
        self.end_line = line
        self.end_column = 0
        self.problems = 0

    def __repr__(self):
        return "PositionDefinition(%s[%s], 行 %d)" % (self.head, self.number, self.line)


# ---------------------------------------------------------------- 取 /POS 段的正文
def position_lines(content):
    """``(行号, 去掉 LS 行号后的正文)``，只出 ``/POS`` 段里的行。

    原文这一段由 ``_check_positions`` 把 ``/POS`` 到下一个段之间的 token 攒起来；
    这里按行给出去掉 ``   12:  `` 那种行号前缀后的正文（原文的 lexer 拿到的本来就是
    没有行号的源文，剥行号是复刻这边的等价物）。
    """
    in_positions = False
    for number, text in physical_lines(content):
        body = text
        match = LINE_NO.match(body)
        if match:
            body = match.group(1)
        marker = SECTION_RE.match(body)
        if marker:
            in_positions = marker.group(1) == "/POS"
            continue
        if in_positions:
            yield number, body


def tokenize(content):
    """把 ``/POS`` 段的正文切成 ``Token`` 列表（空白全部略过）。

    原文用的是整套 lexer；这里够用的最小集合：认字母词、整数、浮点、``-``、
    ``'…'`` 单引号文本、``"`` 双引号（位置注释用）、星号串、``[ ] { } , : ; =``
    这几个符号。其余字符当 ``other`` 交出去，由下面各层按原文的话术报。
    """
    tokens = []
    for number, text in position_lines(content):
        index = 0
        size = len(text)
        while index < size:
            char = text[index]
            if char in " \t\f\v":
                index += 1
                continue
            start = index
            if char == "'":
                index += 1
                while index < size and text[index] != "'":
                    index += 1
                inner = text[start + 1:index]
                if index < size:
                    index += 1
                    tokens.append(Token("string", inner, number, start))
                else:
                    tokens.append(Token("open_string", inner, number, start))
                continue
            if char.isalpha() or char == "_":
                index += 1
                while index < size and (text[index].isalnum() or text[index] in "_."):
                    index += 1
                tokens.append(Token("identifier", text[start:index], number, start))
                continue
            if char.isdigit():
                seen_dot = False
                index += 1
                while index < size:
                    if text[index].isdigit():
                        index += 1
                    elif text[index] == "." and not seen_dot:
                        seen_dot = True
                        index += 1
                    else:
                        break
                tokens.append(Token("float" if seen_dot else "integer",
                                    text[start:index], number, start))
                continue
            if char == "-":
                index += 1
                tokens.append(Token("minus", char, number, start))
                continue
            if char == "*":
                index += 1
                while index < size and text[index] == "*":
                    index += 1
                tokens.append(Token("stars", text[start:index], number, start))
                continue
            if char == ".":
                # 第 203 轮：`.131` 这种「没有整数部分的浮点」控制器就是这么写的
                # （`W = -175.004 deg, P = .131 deg, R = -1.551 deg`）。原来这个点会
                # 落到下面的 other 兜底，位置值那一关就报「此位置值需要浮点数」。
                if index + 1 < size and text[index + 1].isdigit():
                    index += 1
                    while index < size and text[index].isdigit():
                        index += 1
                    tokens.append(Token("float", text[start:index], number, start))
                    continue
                # 「...」占位符（未初始化位置的那种写法）
                index += 1
                while index < size and text[index] == ".":
                    index += 1
                tokens.append(Token("ellipsis", text[start:index], number, start))
                continue
            if char in "[]{},:;=\"":
                index += 1
                tokens.append(Token("symbol", char, number, start))
                continue
            index += 1
            tokens.append(Token("other", char, number, start))
    return tokens


# ---------------------------------------------------------------- 解析与报告
class _Parser(asbnparserbase.Cursor):
    """跟着 token 走的一个小游标；报告都落在 ``self.output``。

    第 116 轮起 ``more`` / ``peek`` / ``take`` / ``word`` 这四件直接用
    ``asbnparserbase.Cursor`` 那一份，与另外五支解析器共用一处实现；这一支只留
    ``at_symbol`` / ``at_stars`` / ``at_line_break`` / ``skip_to`` / ``expect``
    ``report`` 这些本模块自己的活儿。借的是复刻侧的桥 —— 原文 ``positions.py``
    并不依赖 ``parser_base``。
    """

    def __init__(self, tokens, group_mask, reverse_coordinates):
        asbnparserbase.Cursor.__init__(self, tokens)
        self.output = []
        self.group_mask = group_mask
        self.reverse = reverse_coordinates
        self._said = set()
        self._once = set()

    # -- 走位：more / peek / take / word 都在 asbnparserbase.Cursor 上 ---------
    def at_symbol(self, symbol):
        token = self.peek()
        return token is not None and token.kind == "symbol" and token.text == symbol

    def at_stars(self):
        token = self.peek()
        return token is not None and token.kind == "stars"

    def at_line_break(self):
        """下一个词是不是已经换行了（真实 .LS 里一组长坐标会折成两行）。"""
        token = self.peek()
        return token is not None and self.last is not None and token.line > self.last.line

    def expect(self, symbol):
        if self.at_symbol(symbol):
            self.take()
            return True
        return False

    def skip_to(self, symbol):
        """跳到某个符号（含它本身）为止；没找到就跳到末尾。"""
        while self.more():
            if self.at_symbol(symbol):
                self.take()
                return True
            self.take()
        return False

    # -- 报告 ------------------------------------------------------------
    def report(self, level, message, rule, token, length=1):
        anchor = token or (self.tokens[-1] if self.tokens else None)
        line = anchor.line if anchor is not None else 1
        column = anchor.column if anchor is not None else 0
        key = (rule, line, column, message)
        if key in self._said:
            return
        self._said.add(key)
        self.output.append(_problem(level, line, column, length, message, rule))

    def once(self, level, message, rule, token, length=1):
        """一整个文件只报一次的话（附加轴那两条「取决于设备」的提示）。"""
        key = (rule, message)
        if key in self._once:
            return
        self._once.add(key)
        self.report(level, message, rule, token, length)


def _problem(level, line, column, length, message, rule):
    """原文 ``emit`` 的等价物，直接出面板要的形状（等级中文、列号 1 起）。"""
    return PanelProblem(panel_level(level), int(line), int(column) + 1,
                        max(1, int(length or 1)), message, rule)


def _reverse_coordinates(control_code):
    """``CONTROL_CODE`` 首载荷最低位为 1 时坐标换成逆坐标那一组。

    ``attributes.values_of`` 给的 ``CONTROL_CODE`` 是 ``('00000000', '00000000')``
    这样的两个载荷；原文读的是**首载荷的低位**（``reverse_control_payload_bit: 1``）。
    """
    if not control_code:
        return False
    first = control_code[0] if isinstance(control_code, (tuple, list)) else str(control_code)
    try:
        return bool(int(str(first).strip(), 16) & REVERSE_PAYLOAD_BIT)
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------- 一层层往下走
def _conversion(parser):
    """``CNV_JPOS``（位置转换）：要设备坐标与轴配置才能算，所以只发提示。"""
    if parser.word() != "CNV_JPOS":
        return
    token = parser.take()
    parser.report("unknown", M_CONVERSION, RULE_CONVERSION, token, len(token.text))
    if parser.word() in ("ON", "OFF"):
        parser.take()


def _position_integer(parser, rule):
    """``position_integer``：要直接整数；``F`` 记 255、``E`` 记 254。"""
    token = parser.peek()
    if token is None:
        return None
    if token.kind == "identifier" and token.text.upper() in ("F", "E"):
        parser.take()
        parser.report("unknown", M_FRAME_LETTER, rule, token, 1)
        return FRAME_F if token.text.upper() == "F" else FRAME_E
    if token.kind != "integer":
        parser.report("error", M_INTEGER_KIND, rule, token, 1)
        return None
    parser.take()
    value = int(token.text)
    if len(token.text) > NAME_MAX_CHARACTERS or value > INTEGER_MAX:
        parser.report("unknown", M_INTEGER_ENCODING, rule, token, len(token.text))
    return value


def _frame(parser):
    """``position_frame``：组里的 ``UF : 0, UT : 1``。``UT`` 后面不用逗号。"""
    for name in ("UF", "UT"):
        token = parser.take()
        if not parser.expect(":"):
            parser.report("error", name + M_FRAME_COLON, RULE_GROUP,
                          parser.peek() or token, len(name))
            return False
        value = parser.peek()
        number = _position_integer(parser, RULE_FRAME)
        if value is not None and value.kind == "integer" and number is not None:
            if number > FRAME_MAXIMUM:
                parser.report("unknown", M_FRAME_BYTES, RULE_FRAME, value, len(value.text))
        if name == "UF":
            if not parser.expect(","):
                parser.report("error", name + M_FRAME_COMMA, RULE_GROUP,
                              value or token, len(name))
                return False
    return True


def _value(parser, units, cartesian):
    """``position_value``：一个坐标 / 关节数值，再加一个单位。

    ``cartesian`` 为真走 ``position.cartesian_float_value``，否则走
    ``position.joint_float_unit``；两处的文案一模一样，规则号不同。
    """
    rule = RULE_VALUE if cartesian else RULE_JOINT_VALUE
    token = parser.peek()
    if token is None:
        return False
    if token.kind == "minus":
        parser.take()
        token = parser.peek()
        if token is None or token.kind != "float":
            parser.report("error", M_VALUE_MINUS, rule, token, 1)
            return False
        parser.take()
        if len(token.text) > NAME_MAX_CHARACTERS:
            parser.report("unknown", M_VALUE_LENGTH, rule, token, len(token.text))
    elif token.kind == "float":
        parser.take()
        if len(token.text) > NAME_MAX_CHARACTERS:
            parser.report("unknown", M_VALUE_LENGTH, rule, token, len(token.text))
    elif token.kind == "integer":
        parser.take()
        if int(token.text) > INTEGER_MAX:
            parser.report("unknown", M_VALUE_UNVERIFIED, rule, token, len(token.text))
        else:
            parser.report("error", M_VALUE_FLOAT, rule, token, len(token.text))
    elif token.kind == "identifier" and token.text.upper() in PLACEHOLDERS:
        parser.take()
        parser.report("unknown", M_VALUE_UNINIT, rule, token, len(token.text))
    elif token.kind == "stars":
        parser.take()
        if len(token.text) < STAR_COUNT:
            parser.report("error", M_VALUE_STAR_END, rule, token, len(token.text))
        if len(token.text) != STAR_COUNT:
            parser.report("error", M_VALUE_STAR_COUNT, rule, token, len(token.text))
        parser.report("unknown", M_VALUE_STAR_TAIL, rule, token, len(token.text))
    else:
        parser.report("error", M_VALUE_FLOAT, rule, token, 1)
        return False
    if not units:
        return True
    expected = units[0]
    article = parser.peek()
    if article is None:
        parser.report("error", M_VALUE_UNIT + "/".join(units) + "。", rule, token, len(expected))
        return False
    if article.kind != "identifier" or article.text.upper() not in units:
        parser.report("error", M_VALUE_UNIT + "/".join(units) + "。", rule, article,
                      len(expected))
        return False
    parser.take()
    return True


def _config_text(parser, token):
    """``position_config``：只做不依赖设备的那半 —— 字母、转数槽位、首个字符。"""
    text = token.text
    if not text.strip():
        return                      # 空串原文直接跳过
    if len(text) > CONFIG_MAXIMUM_CHARACTERS:
        parser.report("unknown", M_CONFIG_BUFFER, RULE_CONFIG_SCAN, token, len(text))
        return
    head, _, tail = text.partition(",")
    letters = [part for part in head.split() if part]
    if len(letters) == 1 and len(letters[0]) > 1:
        # 写成 ``NUT`` 这种没空格的：接受与否取决于设备读取模式，别当错误。
        parser.report("unknown", M_CONFIG_SLOTS, RULE_CONFIG_SLOTS, token, len(text))
        letters = list(letters[0])
    for letter in letters:
        if len(letter) != 1 or letter.upper() not in CONFIG_FLAG_LETTERS:
            parser.report("error", M_CONFIG_FLAGS, RULE_CONFIG_FLAGS, token, len(text))
            return
    if len(letters) > CONFIG_TURN_SLOTS:
        parser.report("error", M_CONFIG_FLAGS, RULE_CONFIG_FLAGS, token, len(text))
        return
    if len(set(letter.upper() for letter in letters)) != len(letters):
        # 同一个字母出现两次：哪一次生效取决于控制器读取顺序。
        parser.once("unknown", M_CONFIG_SLOTS, RULE_CONFIG_FLAG_DEVICE, token, len(text))
    if not tail:
        return
    slots = [part.strip() for part in tail.split(",")]
    if len(slots) > CONFIG_TURN_SLOTS:
        parser.report("error", M_CONFIG_FLAGS, RULE_CONFIG_FLAGS, token, len(text))
        return
    for slot in slots:
        if not slot:
            continue
        body = slot[1:] if slot[:1] in "+-" else slot
        if not body.isdigit():
            parser.report("unknown", M_CONFIG_SOURCE, RULE_CONFIG_SCAN, token, len(text))
            return
        if len(body) > 1:
            parser.report("warning", M_CONFIG_TURN, RULE_CONFIG_TURN, token, len(text))


def _external_axes(parser):
    """``R`` 之后那串附加坐标轴（``E1`` 起，单位 MM）。"""
    if not parser.at_symbol(","):
        return
    comma = parser.take()
    token = parser.peek()
    if token is None or token.kind != "identifier" or not EXTERNAL_AXIS_RE.match(token.text.upper()):
        parser.report("error", M_EXTERNAL_TRAILING, RULE_EXTERNAL, token or comma, 1)
        return
    while parser.more():
        token = parser.peek()
        if (token is None or token.kind != "identifier"
                or not EXTERNAL_AXIS_RE.match(token.text.upper())):
            return
        parser.take()
        parser.once("unknown", M_EXTERNAL_STRUCTURE, RULE_EXTERNAL, token, len(token.text))
        if not parser.expect("="):
            parser.report("error", M_EXTERNAL_EQUAL, RULE_EXTERNAL,
                          parser.peek() or token, len(token.text))
            return
        if not _value(parser, ("MM",), True):
            return
        parser.once("unknown", M_EXTERNAL_CONFIGURATION, RULE_EXTERNAL, token,
                    len(token.text))
        if not parser.at_symbol(","):
            return
        separator = parser.take()
        nxt = parser.peek()
        if nxt is None or (nxt.kind == "symbol" and nxt.text == "}"):
            return
        if not (nxt.kind == "identifier" and EXTERNAL_AXIS_RE.match(nxt.text.upper())):
            parser.report("error", M_EXTERNAL_COMMA, RULE_EXTERNAL, nxt or separator, 1)
            return


def _cartesian(parser):
    """``CONFIG`` 加六个固定坐标（``position_cartesian``）。"""
    rule = RULE_CARTESIAN
    if parser.word() != "CONFIG":
        parser.report("error", M_CARTESIAN_CONFIG, rule, parser.peek(), 1)
        return False
    token = parser.take()
    if not parser.expect(":"):
        parser.report("error", M_CONFIG_COLON, rule, parser.peek() or token, 1)
        return False
    text = parser.peek()
    if text is None:
        parser.report("error", M_CONFIG_CLOSE_QUOTE, rule, token, 1)
        return False
    if text.kind == "open_string":
        parser.take()
        parser.report("error", M_CONFIG_CLOSE_QUOTE, rule, text, 1)
        return False
    if text.kind != "string":
        parser.report("error", M_CONFIG_OPEN_QUOTE, rule, text, 1)
        return False
    parser.take()
    _config_text(parser, text)
    if not parser.expect(","):
        # 真实 .LS 里 CONFIG 后面就换行，换行也算分隔（同一行才要求逗号）。
        if not parser.at_line_break():
            parser.report("error", M_CONFIG_COMMA, rule, text, 1)
    fields = REVERSE_FIELDS if parser.reverse else CARTESIAN_FIELDS
    if parser.reverse:
        parser.once("unknown", M_CARTESIAN_REVERSE, rule, token, len(fields[0]))
    for position, name in enumerate(fields):
        current = parser.peek()
        if current is None or (current.kind == "symbol" and current.text == "}"):
            parser.report("error", M_CARTESIAN_NEXT + name + M_CARTESIAN_ORDER, rule,
                          current or text, len(name))
            return False
        if parser.word() != name:
            parser.report("error", M_CARTESIAN_NEXT + name + M_CARTESIAN_ORDER, rule,
                          current, len(name))
            return False
        parser.take()
        if not parser.expect("="):
            parser.report("error", name + M_CARTESIAN_EQUAL, rule,
                          parser.peek() or current, len(name))
            return False
        if not _value(parser, (CARTESIAN_UNITS[position],), True):
            return False
        if position < len(fields) - 1:
            if not parser.expect(","):
                if not parser.at_line_break():
                    parser.report("error", M_CARTESIAN_COMMA, rule,
                                  parser.peek() or current, 1)
                    return False
    _external_axes(parser)
    return True


def _joints(parser):
    """``J1`` 起连续递增的关节值，后面接 ``E1`` 起的附加轴（``position_joints``）。"""
    rule = RULE_JOINTS
    joints = 0
    external = 0
    while parser.more():
        token = parser.peek()
        if token.kind != "identifier":
            return True
        word = token.text.upper()
        if JOINT_WORD_RE.match(word):
            if external or joints >= len(JOINT_NAMES) or word != JOINT_NAMES[joints]:
                parser.report("error", M_JOINT_ORDER, rule, token, len(word))
                return False
            joints += 1
        elif EXTERNAL_WORD_RE.match(word):
            if (not joints or external >= len(EXTERNAL_NAMES)
                    or word != EXTERNAL_NAMES[external]):
                parser.report("error", M_EXTERNAL_ORDER, rule, token, len(word))
                return False
            external += 1
        else:
            return True
        parser.take()
        if not parser.expect("="):
            parser.report("error", M_JOINT_EQUAL, rule, parser.peek() or token, len(word))
            return False
        if not _value(parser, ("DEG", "MM"), False):
            return False
        if not parser.at_symbol(","):
            return True
        comma = parser.take()
        nxt = parser.peek()
        if nxt is None or (nxt.kind == "symbol" and nxt.text == "}"):
            parser.report("error", M_JOINT_SEQUENCE, rule, nxt or comma, 1)
            return False
        if nxt.kind == "identifier" and (JOINT_WORD_RE.match(nxt.text.upper())
                                   or EXTERNAL_WORD_RE.match(nxt.text.upper())):
            continue
        parser.report("error", M_JOINT_SEQUENCE, rule, nxt, 1)
        return False
    return True


def _group(parser, seen):
    """一个 ``GPn:`` 组。返回 False 表示这一组没法继续，外层该收工。"""
    token = parser.take()
    number = None
    wildcard = False
    if token.kind == "identifier":
        text = token.text.upper()
        if text == "GP":
            following = parser.peek()
            if following is not None and following.kind == "stars":
                parser.take()
                wildcard = True
            elif following is not None and following.kind == "integer":
                parser.take()
                number = int(following.text)
        else:
            match = GROUP_WORD_RE.match(text)
            if match:
                number = int(match.group(1))
    if wildcard:
        parser.report("unknown", M_GROUP_WILDCARD, RULE_GROUP, token, 2)
        return False
    if number is None:
        parser.report("error", M_GROUP_HEAD, RULE_GROUP, token, max(1, len(token.text)))
        return False
    width = max(2, len(token.text))
    if not MIN_GROUP <= number <= MAX_GROUP:
        parser.report("error", M_GROUP_RANGE, RULE_GROUP, token, width)
    elif parser.group_mask is not None:
        slots = parser.group_mask
        if 0 < number <= len(slots) and not slots[number - 1]:
            parser.report("error", M_GROUP_NOT_ENABLED, RULE_GROUP, token, width)
    if number in seen:
        parser.report("warning", M_GROUP_DUPLICATE, RULE_GROUP, token, width)
    seen.add(number)
    if not parser.expect(":"):
        parser.report("error", M_GROUP_COLON, RULE_GROUP, parser.peek() or token, 1)
        return False
    # 第 203 轮：`_frame` 一次吃掉 `UF :0, UT :1`，但**不消费 UT 后面那个逗号**；
    # 控制器写的是 `UF :0,UT :1,   CONFIG : '…'`，那个逗号留在这儿会让后面的判断
    # 读到 ","，于是整组被判成「没有坐标数据」。
    while parser.word() in ("UF", "UT"):
        if not _frame(parser):
            return False
        if parser.at_symbol(","):
            parser.take()
    word = parser.word()
    if JOINT_WORD_RE.match(word) or EXTERNAL_WORD_RE.match(word):
        return _joints(parser)
    if word == "CONFIG" or parser.at_symbol("}"):
        return _cartesian(parser)
    parser.report("error", M_GROUP_NEEDS_DATA, RULE_GROUP, parser.peek() or token, 1)
    return False


def _body(parser):
    """名字后面那个 ``{ … }``。返回有没有读到收尾的 ``}``。"""
    if parser.at_symbol("}"):
        token = parser.take()
        parser.report("unknown", M_GROUP_EMPTY, RULE_GROUP, token, 1)
        return True
    _conversion(parser)
    if parser.word() == "AUTO_UNINIT_POSN":
        token = parser.take()
        parser.report("unknown", M_AUTO_UNINIT, RULE_CONVERSION, token, len(token.text))
    seen = set()
    while parser.more():
        if parser.at_symbol("}"):
            parser.take()
            return True
        if parser.at_symbol(";"):
            parser.take()
            continue
        mark = parser.index
        if not _group(parser, seen):
            parser.skip_to("}")
            return True
        if parser.index == mark:
            parser.take()
    return False


def _definition(parser):
    """一个位置定义的外层（``position_definition``）。"""
    head_token = parser.peek()
    if head_token is None:
        return
    if head_token.kind != "identifier":
        parser.report("error", M_DISPATCH_HEADS, RULE_DISPATCH, head_token, 1)
        parser.skip_to(";")
        return
    head = head_token.text.upper()
    if head not in DEFINITION_HEADS:
        if not head_token.text.isascii():
            parser.report("unknown", M_DISPATCH_ENCODING, RULE_DISPATCH, head_token,
                          len(head_token.text))
        else:
            parser.report("error", M_DISPATCH_HEADS, RULE_DISPATCH, head_token,
                          len(head_token.text))
        parser.skip_to(";")
        return
    parser.take()
    _conversion(parser)
    if not parser.expect("["):
        parser.report("error", M_END_LEFT_BRACKET, RULE_END, parser.peek() or head_token, 1)
        parser.skip_to(";")
        return
    _position_integer(parser, RULE_END)
    _annotation(parser)
    if not parser.expect("]"):
        parser.report("error", M_END_RIGHT_BRACKET, RULE_END, parser.peek() or head_token, 1)
        parser.skip_to(";")
        return
    if not parser.expect("{"):
        parser.report("error", M_END_LEFT_BRACE, RULE_END, parser.peek() or head_token, 1)
        parser.skip_to(";")
        return
    if not _body(parser):
        # 段尾没闭合：骨架层那条「位置定义缺少结束花括号。」在报，这里不重复。
        return
    parser.expect(";")
    token = parser.peek()
    if token is not None and (token.kind in ("integer", "float")
                              or (token.kind == "symbol" and token.text in "=,:")):
        parser.report("error", M_END_TRAILING, RULE_END, token, 1)
        parser.skip_to(";")


def _annotation(parser):
    """``P[1:"注释"]`` 里的注释：只核双引号在不在。"""
    token = parser.peek()
    if token is None:
        return
    if token.kind != "symbol" or token.text not in (":", '"'):
        return                      # 没写注释：右方括号由外层核
    if token.text == ":":
        parser.take()               # 真实 .LS 写 ``P[1:"注释"]``，冒号可省
        token = parser.peek()
        if token is None:
            return
    if token.kind != "symbol" or token.text != '"':
        parser.report("error", M_ANNOTATION_QUOTE, RULE_END, token, 1)
        while parser.more() and not parser.at_symbol("]"):
            parser.take()           # 一路跳到右方括号前，别再叠一条
        return
    parser.take()
    while parser.more():
        current = parser.peek()
        if current.kind == "symbol" and current.text in ('"', "]"):
            if current.text == '"':
                parser.take()
            break
        parser.take()
    parser.report("unknown", M_ANNOTATION_SLICE, RULE_END, token, 1)


# ---------------------------------------------------------------- 总入口
def check_definitions(content, filename=None):
    """把 ``/POS`` 段里每个定义都走一遍，返回面板要的问题列表。

    ``filename`` 与原文一样备着（原文的 ``PositionsParser`` 也吃它），这一层用不上。
    """
    tokens = tokenize(content)
    if not tokens:
        return []
    values = attributes.values_of(content)
    parser = _Parser(tokens, values.get("DEFAULT_GROUP"),
                     _reverse_coordinates(values.get("CONTROL_CODE")))
    while parser.more():
        mark = parser.index
        if parser.at_symbol(";") or parser.at_symbol("}") or parser.at_symbol("]"):
            parser.take()
            continue
        _definition(parser)
        if parser.index == mark:
            parser.take()
    return parser.output


def split_definitions(content):
    """只给「这个文件里有哪几条位置定义」：外层名字、编号、行号。"""
    tokens = tokenize(content)
    found = []
    index = 0
    size = len(tokens)
    while index < size:
        token = tokens[index]
        if token.kind == "identifier" and token.text.upper() in DEFINITION_HEADS:
            if (index + 1 < size and tokens[index + 1].kind == "symbol"
                    and tokens[index + 1].text == "["):
                number = None
                if index + 2 < size and tokens[index + 2].kind == "integer":
                    number = int(tokens[index + 2].text)
                found.append(PositionDefinition(token.text.upper(), number, token.line))
        index += 1
    return found


def problems(content, filename=None):
    """给 ``代码问题`` 面板用的名字，与骨架层那个模块保持一致。"""
    return check_definitions(content, filename)
