# -*- coding: utf-8 -*-
"""词法扫描和逻辑语句边界。

（上面这一行是原文模块的文档串，一字不差；原文路径 ``app/core/asbn/lexer.py``，
转储 ``core/asbn/lexer.pyc`` 33,510 字节，**27 个代码对象**，模块体字节码 302 字节。）

原文这一层只从两个地方取名字：``re``，以及 ``asbn.models`` 的 ``Statement`` / ``Token``；
另外从 ``asbn.rules`` 取 19 张表（``ARITHMETIC`` … ``compound_index``）。它自己不读文件、
不碰界面，纯字符串 → token → 逻辑语句。

复刻这一轮只认领**能逐字对照的 5 个名字**（见 ``PROVIDED``）：

* ``TOKEN_PATTERN`` / ``PREFIX_PATTERN`` —— 两个正则的**源串一字不差**（从模块常量池抄的），
  并且照原文那样 ``re.compile(…, re.I)``；主正则里那几个 ``(?-i:…)`` 分片就是把
  「这几个词头必须大写」压在大小写不敏感的整条之上，所以外层一定得带 ``re.I``。
* ``_physical_lines`` —— 切物理行的正则与 ``rstrip("\r\n")`` 都是常量池里看得到的。
* ``_token`` —— 数字/名字/关键字这几档按常量池里的正则与字符串还原；签名按 4 个位置参数
  排，但原文那 4 个参数的先后顺序反推不出来（见 ``NARROWED``）。
* ``logical_statements`` —— 外圈那几条规则是常量池里的字符串直接说出来的：
  ``input_mode`` 只收 ``ls`` / ``editor``（否则 ``ValueError('input_mode 必须为 ls 或 editor')``）、
  开头的 BOM、``editor`` 模式下用 ``PREFIX_PATTERN`` 剥行号或认续行冒号、``;`` 收尾、
  节标记 ``/MN`` ``/POS`` ``/END`` ``/ATTR`` ``/APPL``。

**没有认领的 9 个**：``_lex_line``（原文最大的一个函数，6,372 字节字节码，一趟长 if 链）、
``_merge_compounds``，以及 7 个名字里就带 ``_pending`` 的私有函数。原文作者自己把这 7 个
命名成 ``_…_pending``，也就是「还没定稿」；它们各自认哪几段词头从常量池能看清
（``WELD``/``WID``、``FORCE``/``SENSOR``、``OPT(``、``SS[``、``SE[``、``ORNT_BASE``/``UFRAME``），
但 838/364/330/550/878/238/318 字节的判断链没法凭常量池逐条还原，所以照旧记在
``NOT_REPRODUCED`` 里 —— 不拿近似函数顶上去。
"""
from __future__ import print_function

import re

import asbnmodels
import asbnrules

# ---------------------------------------------------------------- 原文那层的样子
ORIGINAL_MODULE = "app/core/asbn/lexer.py"
ORIGINAL_BYTES = 33510
ORIGINAL_CODE_OBJECTS = 27
ORIGINAL_MODULE_BYTECODE = 302
ORIGINAL_DOCSTRING = "词法扫描和逻辑语句边界。"
ORIGINAL_NAME_COUNT = 14

#: 原文模块体从 ``re`` 之外取的三个名字（``Statement`` / ``Token`` 两个，加上 ``re``）。
ORIGINAL_IMPORTS = (("re", ()), ("asbn.models", ("Statement", "Token")))

#: 原文模块体从 ``asbn.rules`` 取的 19 个名字，按常量池先后。
ORIGINAL_RULE_NAMES = (
    "ARITHMETIC", "COMPARISONS", "DIGITAL_OUTPUTS", "FRAME_REFERENCE_HEADS",
    "GROUP_NAMES", "MULTIGROUP_HEADS", "NUMERIC_OUTPUTS", "PAINT_HEADS",
    "PRESS_HEADS", "PROGRAM_HANDLER_HEADS", "REFERENCES", "SENSOR_HEADS",
    "SPECIAL_APPLICATION_HEADS", "SPEED_LIMIT_HEADS", "TRACKING_HEADS",
    "WELD_TRACKING_HEADS", "ZONE_HEADS", "compound_index", "token_data")

# ---------------------------------------------------------------- 两个正则（源串照抄）
#: 原文 ``TOKEN_PATTERN = re.compile(<这一串>, re.I)``。常量池里就是这一个字符串，
#: 里面 14 个 ``|`` 分片依次是：空白、``...``、比较符、``--``/``//``、科学计数、
#: 十进制数、``ON+``/``OFF-``、必须大写的一批词头、必须紧跟数字的一批词头、
#: 名字、以及兜底的 ``.``（任何单字符）。
TOKEN_PATTERN_SOURCE = (
    r"\s+|\.\.\.|<=|>=|<>|!=|--|//"
    r"|(?:\d+(?:\.\d*)?|\.\d+)[eE][+-]?\d+"
    r"|(?:\d+\.\d*|\.\d+|\d+)"
    r"|(?:ON\+|OFF-)(?![A-Za-z0-9_$])"
    r"|(?-i:RT_LDR|RT_LD|AP_LDR|AP_LD|OPTM|CTV|PAL_|CS|EV|C|T)(?=[0-9])"
    r"|(?:ACC|CNT|CT|PSPD|CLOK|DPM|CD|CR|MACRO_|B_|BX_|E_|EX_|END_|A_|R_|GP|FN|I|O|WP)"
    r"(?=\d)"
    r"|[A-Za-z_$][A-Za-z0-9_$]*|."
)

#: 原文 ``PREFIX_PATTERN``：行首的「``123:``」或单独一个「``:``」（续行），前面容许 BOM 与空白。
PREFIX_PATTERN_SOURCE = r"^\ufeff?\s*(?:(\d+)\s*:|(:))\s*"

TOKEN_PATTERN = re.compile(TOKEN_PATTERN_SOURCE, re.I)
PREFIX_PATTERN = re.compile(PREFIX_PATTERN_SOURCE)

#: 原文 ``_physical_lines`` 用的那条正则，以及它 ``rstrip`` 的东西。
PHYSICAL_LINE_PATTERN = re.compile(r"[^\n]*\n|[^\n]+$")
PHYSICAL_LINE_STRIP = "\r\n"

#: 科学计数法那一档（``_token`` 常量池里的那条）。
SCIENTIFIC_NUMBER_PATTERN = re.compile(r"[0-9]+(?:\.[0-9]*)?[eE][+-]?[0-9]+")

#: 节标记：原文在 ``logical_statements`` 里按 ``^/[A-Z]+(?:\s|$)`` 认，然后单独处理这五个。
SECTION_PATTERN = re.compile(r"^/[A-Z]+(?:\s|$)")
SECTION_NAMES = ("/MN", "/ATTR", "/POS", "/APPL", "/END")

#: 逻辑语句里出现的 token 种类。都在原文 ``_lex_line`` / ``logical_statements`` 的常量池里。
KINDS = (
    "identifier", "keyword", "integer", "float", "unverified_number",
    "operator", "punct", "string", "system_variable", "annotation",
    "mn_prefix", "mn_comment", "mn_comment_text", "message_text",
    "message_continuation", "attribute_text", "ib_text", "continuation",
)

#: 比较/算术那些两字符与单字符算符（``TOKEN_PATTERN`` 第 1、3 分片已经把它们分出来了）。
OPERATORS = ("<=", ">=", "<>", "!=", "+", "-", "*", "/", "=", "<", ">", "(", ")",
             "[", "]", ",", ":", ";", "#")

#: 名字要当关键字看，得先在这些词头里 —— 原文是查 ``token_data`` 这张表。
#: 复刻的 ``asbnrules`` 里 ``token_data`` 仍是 PENDING，所以这里只用得上
#: ``SUPPORTED_HEADS`` 那份词头表（33 张指令表里能拿到的那些）。
KEYWORD_HEADS = frozenset(asbnrules.SUPPORTED_HEADS)

#: 数字的三档（``_token`` 常量池：``unverified_number`` / ``float`` / ``integer``）。
UNVERIFIED_NUMBER = "unverified_number"
INTEGER = "integer"
FLOAT = "float"

_TOKEN_KIND_PATTERN = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*\Z")


# ---------------------------------------------------------------- 5 个认领的名字
def _token(kind, text, line, column):
    """原文 ``_token``（行 42）：把一段原文变成 ``Token``，顺手定死数字与名字的档。

    原文收 4 个位置参数、字节码 596 字节；常量池里有 ``"."``、``"e"``、``"$"``
    三个字符和上面那三档数字名 —— 说明它在做这几件事：

    * 数字：带 ``e``/``E`` 指数的算 ``unverified_number``（原文那条科学计数正则），
      纯数字算 ``integer``，带小数点算 ``float``；
    * 名字：以 ``$`` 开头的是系统变量，在 ``token_data`` 里查得到的是 ``keyword``，
      其余是 ``identifier``。

    复刻把上面这几件照做，但**参数顺序是排过的**（见 ``NARROWED``）：原文那 4 个参数
    的先后反推不出来，这里定成 ``(kind, text, line, column)``。
    """
    if kind in ("number", UNVERIFIED_NUMBER, INTEGER, FLOAT):
        if SCIENTIFIC_NUMBER_PATTERN.fullmatch(text):
            kind = UNVERIFIED_NUMBER
        elif text.isdigit():
            kind = INTEGER
        else:
            kind = FLOAT
    elif kind == "identifier":
        if text.startswith("$"):
            kind = "system_variable"
        elif text.upper() in KEYWORD_HEADS:
            kind = "keyword"
        else:
            kind = "identifier"
    return asbnmodels.Token(text=text, line=line, column=column,
                            length=len(text), kind=kind)


def _physical_lines(text):
    """原文 ``_physical_lines``（行 422）：按物理换行切开，行尾的 ``\\r\\n`` 去掉。

    原文只做两件事：``re.findall(r"[^\\n]*\\n|[^\\n]+$", text)``，然后逐行
    ``rstrip("\\r\\n")``。复刻一样 —— 空串给空表，末行没有换行也算一行。
    """
    return [line.rstrip(PHYSICAL_LINE_STRIP)
            for line in PHYSICAL_LINE_PATTERN.findall(text)]


def _kind_of(word):
    """一段原文该算哪一档 —— 复刻自己的分档，原文那套在 ``_lex_line`` 里（没搬）。"""
    if word == "...":
        return "continuation"
    if word in ("--", "//"):
        return "mn_prefix"
    if word in OPERATORS:
        return "operator"
    if SCIENTIFIC_NUMBER_PATTERN.fullmatch(word):
        return UNVERIFIED_NUMBER
    if word[0].isdigit() or (word[0] == "." and len(word) > 1):
        return "number"
    if word.startswith(("'", '"')):
        return "string"
    if _TOKEN_KIND_PATTERN.match(word):
        return "identifier"
    return "punct"


def _scan(text, line, column=0):
    """复刻自己的「扫一行」：拿 ``TOKEN_PATTERN`` 走一遍，产出 ``Token``。

    **这不是原文那个 ``_lex_line``** —— 原文那一个是 6,372 字节的一趟长 if 链，
    把 ``WELD``/``FORCE``/``OPT(``/``SS[``/``SE[``/``ORNT_BASE`` 这些分片逐个认过去。
    这里只走通「正则切片 + 定档」这一半，所以 ``_lex_line`` 这个名字照旧记缺。
    """
    tokens = []
    position = 0
    while position < len(text):
        match = TOKEN_PATTERN.match(text, position)
        if match is None or match.end() <= position:
            break
        start = position
        word = match.group(0)
        position = match.end()
        if word.isspace():
            continue
        tokens.append(_token(_kind_of(word), word, line, column + start))
    return tokens


def logical_statements(text, input_mode="ls"):
    """原文 ``logical_statements``（行 427）：正文 → 逻辑语句；物理换行不是终结符。

    拿得准、照做的（都是常量池里直接说出来的）：

    * ``input_mode`` 只收 ``"ls"`` 与 ``"editor"``，别的给
      ``ValueError("input_mode 必须为 ls 或 editor")``（原文那句一字不差）；
    * ``editor`` 模式下先用 ``PREFIX_PATTERN`` 剥行首编号，单独一个冒号的是**续行**，
      接到上一条后面（中间垫一个空格）；
    * 逻辑语句以 ``;`` 收尾；没有 ``;`` 的最后一条``terminated`` 是 ``False``；
    * 开头的 BOM 与 ``\\ufeff`` 都丢掉；
    * 节标记 ``/MN`` ``/POS`` ``/END`` ``/ATTR`` ``/APPL`` 单独成一条，``prefix`` 记它的名字。

    没照做的：原文 ``_lex_line`` 那一趟里的每一条指令分片（``message_text`` /
    ``mn_comment`` / ``IB`` / ``annotation`` …），以及 ``_merge_compounds`` 的复合词
    合并。这两块要等 ``_pending`` 那 7 个函数定了才谈得上「照原文」。
    """
    if input_mode not in ("ls", "editor"):
        raise ValueError("input_mode 必须为 ls 或 editor")

    statements = []
    buffer_tokens = []
    buffer_prefix = None

    def flush():
        if buffer_tokens:
            statements.append(asbnmodels.Statement(
                tokens=list(buffer_tokens), end=buffer_tokens[-1],
                terminated=True, prefix=buffer_prefix))
            del buffer_tokens[:]

    def push(tokens):
        """一条语句以 ``;`` 收尾；``;`` 自己留在那一段的最后。"""
        for token in tokens:
            buffer_tokens.append(token)
            if token.kind == "operator" and token.text == ";":
                flush()

    for number, physical in enumerate(_physical_lines(text), 1):
        line = physical
        if number == 1 and line.startswith("\ufeff"):
            line = line[1:]
        prefix = None
        if input_mode == "editor":
            match = PREFIX_PATTERN.match(line)
            if match is not None:
                prefix = int(match.group(1)) if match.group(1) is not None else ":"
                line = line[match.end():]

        stripped = line.strip()
        if not stripped:
            continue
        if SECTION_PATTERN.match(stripped):
            head = stripped.split()[0]
            if head in SECTION_NAMES:
                flush()
                buffer_prefix = None
                statements.append(asbnmodels.Statement(
                    tokens=[], end=None, terminated=False, prefix=head))
                continue

        tokens = _scan(line, number)
        if prefix == ":":
            # 续行：接到当前这条逻辑语句后面（物理换行不是终结符）。
            push(tokens)
            continue
        if not buffer_tokens:
            buffer_prefix = prefix
        push(tokens)
    # 末尾没写分号的那一段照样成一条，但 terminated 记 False（原文靠这个判「缺 ;」）。
    if buffer_tokens:
        statements.append(asbnmodels.Statement(
            tokens=list(buffer_tokens), end=buffer_tokens[-1],
            terminated=False, prefix=buffer_prefix))
    return statements


# ---------------------------------------------------------------- 认领了，但身子窄
#: 名字拿到了（``asbnkernel`` 那边会真转发），但实现比原文窄 —— 每条都写明窄在哪。
NARROWED = {
    "_token": "原文 4 个位置参数的先后反推不出来，复刻定成 (kind, text, line, column)；"
              "原文还带跨行标记那一档，复刻没有",
    "logical_statements": "外圈规则照做（input_mode 只收 ls/editor、editor 剥编号与续行冒号、"
                          "; 收尾、五个节标记单独成条）；每一条指令的分片没照做，"
                          "所以在带 _lex_line 那种细分之前，语句里的 token 比原文粗",
}

# ---------------------------------------------------------------- 没认领的 9 个
#: 名字 → 原文那边它是什么、常量池能看清什么、为什么这一轮不搬。
NOT_REPRODUCED = {
    "_lex_line": {
        "bytes": 6372,
        "why": "原文这一层最大的一趟：先认注释/节标记/消息正文，再逐个认 "
               "WELD、FORCE、OPT(、SS[、SE[、ORNT_BASE 等分片。6,372 字节字节码的 "
               "if 链没有反编译器就没法逐条还原，复刻只做了 _scan 那一半",
    },
    "_merge_compounds": {
        "bytes": 644,
        "why": "算法看得出（相邻 keyword 按 compound_index 拼、用空格接、按先后排序），"
               "但索引表本身还是空的：asbnrules 里 compound_index 仍是 PENDING，"
               "没有表就合不出东西来",
    },
    "_weld_single_token_pending": {
        "bytes": 838,
        "why": "名字里带 _pending 是原文作者自己留的；常量池能看清它只认 "
               "WELD/WID/ARC/LASER/WP 与 START 这几段，判断链没法凭常量池还原",
    },
    "_force_sensor_token_pending": {
        "bytes": 364,
        "why": "同上；常量池里是 FORCE/SENSOR/CTRL/ON/OFF/R 这几个词",
    },
    "_orientation_direction_pending": {
        "bytes": 330,
        "why": "同上；常量池里是 ORNT_BASE/UF/LDR/UFRAME 与 A/C/J/L/S 五个动作字",
    },
    "_motion_opt_token_pending": {
        "bytes": 550,
        "why": "同上；常量池里是 OPT( ) 与 A/C/P/S 四个子字",
    },
    "_motion_ss_label_pending": {
        "bytes": 878,
        "why": "同上；常量池里是 SS_EXT 与 [ = R ] , 这些结构符",
    },
    "_se_label_pending": {
        "bytes": 238,
        "why": "同上；常量池里是 SE 与 SE[ 两种写法",
    },
    "_motion_ss_raw_pending": {
        "bytes": 318,
        "why": "同上；常量池里是 SS_EXT 与 [ ] = ,",
    },
}

#: 这一轮真能按原名拿到的 5 个。
PROVIDED = ("TOKEN_PATTERN", "PREFIX_PATTERN", "_token", "_physical_lines",
            "logical_statements")

#: 原文那 14 个名字，按 ``asbnkernel.LEXER_NAMES`` 的先后。
_names = ("TOKEN_PATTERN", "PREFIX_PATTERN", "_token",
          "_weld_single_token_pending", "_force_sensor_token_pending",
          "_orientation_direction_pending", "_motion_opt_token_pending",
          "_motion_ss_label_pending", "_se_label_pending",
          "_motion_ss_raw_pending", "_lex_line", "_merge_compounds",
          "_physical_lines", "logical_statements")
assert len(_names) == ORIGINAL_NAME_COUNT

__all__ = list(PROVIDED)


def pending_names():
    """这一层还拿不到的 9 个，按原文模块体的先后给。"""
    return tuple(name for name in _names if name not in PROVIDED)


def surface():
    """这一层的现状：14 个名字里拿到几个、缺几个、缺的各自多大。"""
    missing = pending_names()
    return {
        "module": ORIGINAL_MODULE,
        "original_code_objects": ORIGINAL_CODE_OBJECTS,
        "total": ORIGINAL_NAME_COUNT,
        "provided": len(PROVIDED),
        "pending": len(missing),
        "pending_bytes": {name: NOT_REPRODUCED[name]["bytes"] for name in missing},
        "pending_bytecode": sum(NOT_REPRODUCED[name]["bytes"] for name in missing),
    }


def tokenize(text, line=1):
    """复刻自己的入口：一行正文 → token 表（给台账与自检用，不是原文的名字）。"""
    return _scan(text, line)
