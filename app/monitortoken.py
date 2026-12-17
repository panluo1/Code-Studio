# -*- coding: utf-8 -*-
"""监控项写法：DIN[3]、DOUT[1:抓手]、UALM[7] —— 照原程序 app/core/monitor_token.py 重建。

原程序这个模块只做纯文本的三件事：

1. 用一个正则从程序文本里认出「监控项写法」：类型名 + 方括号序号，方括号里
   还允许带一段 :注释（例如 DOUT[1:抓手]）。
2. 把认出来的文字包成一个 MonitorToken（类型、序号、标签、属于哪一类）。
3. 给「查找引用」造一个只认这一项的搜索式。

字面量来源：原程序模块 monitor_token.pyc 的常量池里，类型名依次是
数值寄存器 / 位置寄存器 / 字符串寄存器 / DIN / DOUT / GIN / GOUT / UI / UO /
FLG / RI / RO / UALM，正则由 ``re.compile(r"\\b(" + "|".join(按长度排好的类型名) +
r")\\s*\\[\\s*(\\d+)(?:\\s*:[^\\]]*)?\\s*\\]")`` 拼成（常量池里就是 "\\b(" 与
"|" 与 ")\\s*\\[\\s*(\\d+)(?:\\s*:[^\\]]*)?\\s*\\]" 这三段），UALM 的标签是
「用户报警」，三类分别是 register / io / alarm。

没有证据的部分不编：常量池里除了这 13 个长名，**还有 8 个短码** —— 寄存器三种的
R / PR / SR，IO 的 DI / DO / GI / GO / F（UI、UO、RI、RO 的短码跟长名同名，所以只多出
这几个）；模块的名字表里还有 ``keys`` / ``sorted`` / ``len``，字符串里还有 ``key`` 与
``reverse``，说明长名和短码是两张对照表，匹配式是用 ``sorted(..., key=len,
reverse=True)`` 拼的。短码归到哪个长名是按对照表顺序一一对应的（推断，见 MECHANICS
§15.7）：R→数值寄存器、PR→位置寄存器、SR→字符串寄存器、DI→DIN、DO→DOUT、GI→GIN、
GO→GOUT、F→FLG、UI/UO/RI/RO 同名。复刻把长名和短码都认，并且一律归到长名那一类，
所以 ``R[5]`` 和 ``数值寄存器[5]`` 指向监控面板里同一行。

一处诚实的差别：原程序 ``_build_token`` 只用「大写后的类型名是否在两张长名元组里」判类，
所以短码在原文里到底算哪一类，从名字表看不出来（它只可能落到 io）；复刻反过来先归一成
长名再判类，所以 ``R[5]`` 落在「数值寄存器」上。这一层是复刻的选择，记在 MECHANICS §15.7。
"""

import re

# app/core/monitor_token.pyc 常量池里的 13 个类型名
REGISTER_MONITOR_TYPES = ("数值寄存器", "位置寄存器", "字符串寄存器")
IO_MONITOR_TYPES = ("DIN", "DOUT", "GIN", "GOUT", "UI", "UO", "FLG", "RI", "RO")
ALARM_MONITOR_TYPE = "UALM"
SUPPORTED_MONITOR_TYPES = (REGISTER_MONITOR_TYPES + IO_MONITOR_TYPES
                           + (ALARM_MONITOR_TYPE,))

# 短码 → 长名（monitor_token.pyc 常量池里长名和短码各一组；方向是推断的）
REGISTER_ALIASES = {"R": "数值寄存器", "PR": "位置寄存器", "SR": "字符串寄存器"}
IO_ALIASES = {"DI": "DIN", "DO": "DOUT", "GI": "GIN", "GO": "GOUT",
              "UI": "UI", "UO": "UO", "F": "FLG", "RI": "RI", "RO": "RO"}
MONITOR_TYPE_ALIASES = dict(REGISTER_ALIASES)
MONITOR_TYPE_ALIASES.update(IO_ALIASES)

# 三类 token（monitor_token.py 里 _build_token 的 register / io / alarm）
TOKEN_KIND_REGISTER = "register"
TOKEN_KIND_IO = "io"
TOKEN_KIND_ALARM = "alarm"
ALARM_LABEL = "用户报警"                  # _build_token 里 UALM 的 label

# 右键菜单三件的后半句（前半句是 token 本身），前两句原程序在
# monitor_slot_widget.py:390 附近，第三句在 edit_action_mixin.py:145 的 showContextMenu
OPEN_IN_MONITOR = "在监控面板中打开 "
REFERENCE_IN_FILE = "在当前文件中查找引用 "
REFERENCE_IN_ALL = "在全部程序中查找引用 "

# 按长度倒序排后再拼进正则（原文 sorted(..., key=len, reverse=True)），
# 长名字（数值寄存器）与长码（PR）不会被短名字（RI / R）抢先切掉
_TOKEN_ALTERNATION = tuple(sorted(set(SUPPORTED_MONITOR_TYPES)
                                  | set(MONITOR_TYPE_ALIASES), key=len, reverse=True))
MONITOR_TOKEN_PATTERN = re.compile(
    r"\b(" + "|".join(_TOKEN_ALTERNATION) + r")\s*\[\s*(\d+)(?:\s*:[^\]]*)?\s*\]",
    re.IGNORECASE)


class MonitorToken(object):
    """一个认出来的监控项。

    type        文本里的那个类型名（大写，跟原文 _build_token 一样 upper 过）
    index       方括号里的序号
    label       写给人看的「类型名[序号]」，UALM 例外，是「用户报警」
    kind        register / io / alarm 三类之一
    monitor_type 监控面板里对应的那一个类型（面板用它找监控位）
    """

    def __init__(self, type, index, kind=None, label=None):
        self.type = str(type)
        self.index = int(index)
        self.kind = kind or monitor_token_kind(self.type)
        self.monitor_type = MONITOR_TYPE_ALIASES.get(self.type, self.type)
        self.label = label or "%s[%d]" % (self.type, self.index)

    def __eq__(self, other):
        return (isinstance(other, MonitorToken) and other.type == self.type
                and other.index == self.index and other.kind == self.kind)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((self.type, self.index, self.kind))

    def __repr__(self):
        return "<MonitorToken %s %s>" % (self.label, self.kind)


def monitor_token_kind(type_name):
    """这个类型名（长名或短码）属于三类里的哪一类。"""
    text = str(type_name)
    upper = text.upper()
    if upper == ALARM_MONITOR_TYPE:
        return TOKEN_KIND_ALARM
    if text in REGISTER_MONITOR_TYPES or upper in REGISTER_MONITOR_TYPES \
            or upper in REGISTER_ALIASES:
        return TOKEN_KIND_REGISTER
    return TOKEN_KIND_IO


def build_monitor_token(type_name, index):
    """把正则里拿到的两段拼成 MonitorToken（原文 _build_token，第 46 行）。"""
    upper = str(type_name).upper()
    if upper == ALARM_MONITOR_TYPE:
        return MonitorToken(ALARM_MONITOR_TYPE, index, TOKEN_KIND_ALARM, ALARM_LABEL)
    return MonitorToken(upper, index, monitor_token_kind(upper))


def parse_monitor_token(text):
    """整段文字正好是一个监控项时返回它，否则 None（原文 parse_monitor_token，第 80 行）。"""
    if not text:
        return None
    match = MONITOR_TOKEN_PATTERN.fullmatch(str(text).strip())
    if match is None:
        return None
    return build_monitor_token(match.group(1), int(match.group(2)))


def find_monitor_token_at(text, position):
    """光标（第 position 个字）落在某个监控项上时返回它（原文同名函数）。"""
    if not text:
        return None
    text = str(text)
    position = max(0, min(int(position), len(text)))
    for match in MONITOR_TOKEN_PATTERN.finditer(text):
        start, end = match.span()
        if start <= position <= end:
            return build_monitor_token(match.group(1), int(match.group(2)))
    return None


def build_monitor_token_search_pattern(token):
    """「查找引用」用的正则：只认这一项，序号后允许 :注释（原文同名函数，第 100 行）。"""
    return re.compile(
        r"\b" + re.escape(token.type) + r"\s*\[\s*" + str(int(token.index))
        + r"(?:\s*:[^\]]*)?\s*\]",
        re.IGNORECASE | re.DOTALL)
