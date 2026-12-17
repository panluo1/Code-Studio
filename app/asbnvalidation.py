# -*- coding: utf-8 -*-
"""文件级段检查与统一诊断入口。

对应原文 ``app/core/asbn/validation.py``（转储 ``core\\asbn\\validation.pyc`` 27,802 字节，
28 个代码对象）。模块文档串是 ``文件段检查与统一诊断入口。``，上游只取 ``re``、
``lexer`` 里的四个名字（``_lex_line`` / ``_merge_compounds`` / ``_physical_lines`` /
``_token`` / ``logical_statements``）和 ``models`` 里那四个类型，下游是
``parser``（这里用它拼 ``_StatementParser``）和 ``rules.rule_data``（读
``asbn-rules.json`` 里的 ``constraints`` / ``sections`` / ``optional_types`` /
``replacement_forbidden_characters``）。

这一层管的不是某一条指令的写法，而是**整篇文件的骨架**：

=============== ========= ============================================================
源函数            源行       管什么
=============== ========= ============================================================
``_check_program``   241     ``/PROG`` 程序头（程序名、程序类型、FILE 替换名、文件名是否一致）、
                            段清单是否都是六个段之一、有没有 ``/ATTR``
``_check_attributes`` 26     ATTR 属性的读取顺序（``constraints.fields``），本复刻另有
                            ``app/attributes.py`` 已整体搬过，这里只留入口
``_check_applications`` 99   ``/APPL`` 按连续 token 流读，不能按行拆
``_check_positions``  129    位置定义按花括号收集，缺右括号要报
``_check_duplicate_labels`` 177  同一程序里 ``LBL[n]`` 编号必须唯一
``_check_editor_blocks`` 205  IF / ELSE / ENDIF、FOR / ENDFOR 的编辑器结构提示
``_mask_mn_comments`` 325   只在内存里把 ``/MN`` 正文的注释抹成空格
``validate``          337    上面这些的总入口，外加运动组掩码那条
=============== ========= ============================================================

**本轮搬进来的范围**（第 101 轮）：``/PROG`` 程序头、段清单、必需 ``/ATTR``、
``/POS`` 花括号、``/MN`` 注释抹白、运动组掩码。``_check_attributes`` 与
``_check_applications`` 的逐字段规矩在原文是另外两个解析器
（属性层 / 应用层）的事，``app/attributes.py`` 第 72 轮已经
整块搬完；``_check_duplicate_labels`` / ``_check_editor_blocks`` 要 ``logical_statements``
（原文的语句层，还没搬），而同样的两件事 ``app/validator.py`` 的编辑器检查
已经在做（``跳转目标 LBL[n] 未定义`` 那几条），这里就不重复报。见本文件末尾
「还没搬的部分」。

文案、规则号、等级、confidence 全部是原文常量池里的原句（下面每条都注了哪个函数）：

* ``完整程序必须从 /PROG 程序头开始。`` — ``_check_program``，规则 ``program.header_name``，等级 ``error``
* ``/PROG 后缺少程序名称。`` — 同上
* ``程序名的字节编码或源截断范围仍需确认。`` — 同上，等级 ``unknown``（confidence ``needs_official``）
* ``程序名含有会使名称读取提前结束的字符，可能导致名称不匹配。`` — 同上，等级 ``warning``
* ``程序名称后只能接已支持的程序类型或进入下一段。`` — 同上，等级 ``error``
* ``程序类型后需要进入下一段，不能继续追加其他内容。`` — 同上，等级 ``error``
* ``程序名与文件名的字节编码或截断结果仍需确认。`` — 同上，等级 ``unknown``
* ``程序头名称与当前文件名不一致，构建时会拒绝该程序。`` — 同上，规则 ``program.filename_match``
* ``FILE 使用当前文件名替换程序名，但该名称不符合替换名称规则。`` — 同上
* ``FILE 替换名的起始星号是否允许仍需设备模式确认。`` — 同上，等级 ``unknown``
* ``程序头与后续段写在同一行，完整文件边界暂不能确认。`` — 同上，规则 ``program.section_dispatch``
* ``完整程序此处需要 /ATTR、/APPL、/MN、/POS 或 /END 段。`` — 同上，等级 ``error``
* ``完整程序缺少 /ATTR 属性段，构建时无法通过完整文件检查。`` — 同上，规则 ``program.required_attr``
* ``位置定义缺少结束花括号。`` — ``_check_positions.flush``，规则 ``position.definition_end``，等级 ``error``
* ``程序包含运动指令，但 DEFAULT_GROUP 未启用任何运动组；即使指令带 // 或点位编号未填写，也必须启用组掩码。``
  — ``validate``，规则 ``editor.motion_group_mask``，等级 ``error``，confidence ``static``
* `` 段尚未实现规则检查。`` — ``validate`` 里那个生成器，规则 ``kernel.unimplemented_section``，
  等级 ``unknown``；它前面拼的是段名本身（所以那句文案开头有一个空格）

数字也是原文的：程序名最长 ``38`` 个字符（``len(name) > 38`` 走「仍需确认」那条）、
程序类型只认 ``F`` 与 ``FILE``（``rule_data('program')`` 的 ``optional_types``）、
段名正则 ``^[\\ufeff \\t]*(/[A-Za-z]+)(?=\\s|$)``（BOM 与行首空白先吃掉）、
运动指令的首词集合 ``{A, C, J, L}``（``_check_program`` 与 ``validate`` 里那个
``frozenset(4)``）。

诚实交代（重要）：

1. 原文这几处判据是**从常量池与名字表推出来的，不是逐指令读出来的**（项目约束不许
   反汇编）：程序类型的比较顺序、``FILE`` 替换名到底用文件名的哪一段（常量池里只有
   ``'\\\\'``、``rsplit``、``'.'``、``'0'`` 这几个碎片，看得出是先掐扩展名再掐路径）、
   ``^/PROG\\s+\\S+\\s+COND`` 那条 COND 判定用在哪一步，都还是**推断**。
2. ``validate`` 里还有两个常量池集合：``frozenset(5)`` = ``{A, C, J, L, S}`` 配
   ``warning`` 与规则 ``program.generated_subprogram_end``（文案
   ``前面的点逻辑动作打开了生成子程序；在分隔关闭前，普通运动会触发原生状态检查。``），
   以及 ``frozenset(3)`` = ``{JOINT, LINEAR, NONE}``。前一条要用语句对象上的
   ``opens_generated_program`` / ``closes_generated_program``（那是原文解析层的
   属性，本轮没搬），后一个看不出用在哪 —— 两条都**没实现**，记在「还没搬的部分」。
3. ``statement_count`` 在原文是 ``len(statements)``（逻辑语句条数）；本复刻没有
   ``logical_statements``，所以这里用「``/MN`` 正文里非空、非注释的物理行数」代替，
   **这个数与原文不等**，只为让 ``ValidationResult.to_dict()`` 有个能看的数。
"""
from __future__ import print_function

import os
import re

import attributes
from asbnmodels import Diagnostic, ValidationResult

__all__ = [
    "SECTION_RE", "SECTIONS", "PROGRAM_NAME_MAX_LENGTH", "PROGRAM_TYPES",
    "MOTION_HEADS", "MOTION_HEADS_WITH_STOP",
    "RULE_HEADER", "RULE_FILENAME", "RULE_DISPATCH", "RULE_REQUIRED_ATTR",
    "RULE_POSITION_END", "RULE_MOTION_MASK", "RULE_UNIMPLEMENTED",
    "MESSAGE_HEADER_ORDER", "MESSAGE_HEADER_NAME", "MESSAGE_HEADER_ENCODING",
    "MESSAGE_HEADER_CHARACTERS", "MESSAGE_HEADER_TYPE", "MESSAGE_HEADER_TYPE_TAIL",
    "MESSAGE_FILENAME_ENCODING", "MESSAGE_FILENAME_MATCH",
    "MESSAGE_FILE_SUBSTITUTION", "MESSAGE_FILE_STAR", "MESSAGE_SAME_LINE",
    "MESSAGE_SECTION_UNKNOWN", "MESSAGE_REQUIRED_ATTR", "MESSAGE_POSITION_END",
    "MESSAGE_MOTION_MASK", "MESSAGE_UNIMPLEMENTED",
    "PanelProblem", "physical_lines", "section_markers", "mask_mn_comments",
    "check_program", "check_positions", "motion_group_mask_problems",
    "validate_file", "problems",
]

# ---------------------------------------------------------------- 原文的数字与表
#: 段名正则（原文 _check_program / _check_attributes / _check_positions 共用的那一条）。
SECTION_RE = re.compile("^[\ufeff \t]*(/[A-Za-z]+)(?=\\s|$)")

#: 六个段；``_check_program`` 里那句「完整程序此处需要 /ATTR、/APPL、/MN、/POS 或 /END 段。」
#: 点名的就是这六个（``rule_data('program').get('sections')``）。
SECTIONS = ("/PROG", "/ATTR", "/APPL", "/MN", "/POS", "/END")

#: 程序名长度上限（``_check_program`` 常量池里的 38）。
PROGRAM_NAME_MAX_LENGTH = 38

#: 程序头里认得的程序类型（``rule_data('program').get('optional_types')``）。
PROGRAM_TYPES = ("F", "FILE")

#: 程序名字符验收（``_check_program`` 常量池 ``[A-Za-z0-9_-]*``）。
PROGRAM_NAME_CHARS = re.compile("[A-Za-z0-9_-]*")

#: ``validate`` 里 ``frozenset(4)``：这四张开头的语句算「运动指令」。A 弧、C 圆、J 关节、L 直线。
MOTION_HEADS = frozenset(("A", "C", "J", "L"))

#: ``validate`` 里 ``frozenset(5)``：生成子程序那条用的五张（多了 S）。该规则要语句对象，本轮没接。
MOTION_HEADS_WITH_STOP = frozenset(("A", "C", "J", "L", "S"))

#: ``/MN`` 正文里的两种注释记号（``_mask_mn_comments`` 常量池）。
COMMENT_MARKERS = ("!!", "//")

#: 编辑器正文前面那截 LS 行号（``   12:  ``），取首词前先掐掉。
LINE_NO = re.compile("^\\s*\\d+[:：]\\s*(.*)$")

RULE_HEADER = "program.header_name"
RULE_FILENAME = "program.filename_match"
RULE_DISPATCH = "program.section_dispatch"
RULE_REQUIRED_ATTR = "program.required_attr"
RULE_POSITION_END = "position.definition_end"
RULE_MOTION_MASK = "editor.motion_group_mask"
RULE_UNIMPLEMENTED = "kernel.unimplemented_section"

MESSAGE_HEADER_ORDER = "完整程序必须从 /PROG 程序头开始。"
MESSAGE_HEADER_NAME = "/PROG 后缺少程序名称。"
MESSAGE_HEADER_ENCODING = "程序名的字节编码或源截断范围仍需确认。"
MESSAGE_HEADER_CHARACTERS = "程序名含有会使名称读取提前结束的字符，可能导致名称不匹配。"
MESSAGE_HEADER_TYPE = "程序名称后只能接已支持的程序类型或进入下一段。"
MESSAGE_HEADER_TYPE_TAIL = "程序类型后需要进入下一段，不能继续追加其他内容。"
MESSAGE_FILENAME_ENCODING = "程序名与文件名的字节编码或截断结果仍需确认。"
MESSAGE_FILENAME_MATCH = "程序头名称与当前文件名不一致，构建时会拒绝该程序。"
MESSAGE_FILE_SUBSTITUTION = "FILE 使用当前文件名替换程序名，但该名称不符合替换名称规则。"
MESSAGE_FILE_STAR = "FILE 替换名的起始星号是否允许仍需设备模式确认。"
MESSAGE_SAME_LINE = "程序头与后续段写在同一行，完整文件边界暂不能确认。"
MESSAGE_SECTION_UNKNOWN = "完整程序此处需要 /ATTR、/APPL、/MN、/POS 或 /END 段。"
MESSAGE_REQUIRED_ATTR = "完整程序缺少 /ATTR 属性段，构建时无法通过完整文件检查。"
MESSAGE_POSITION_END = "位置定义缺少结束花括号。"
MESSAGE_MOTION_MASK = ("程序包含运动指令，但 DEFAULT_GROUP 未启用任何运动组；"
                       "即使指令带 // 或点位编号未填写，也必须启用组掩码。")
MESSAGE_UNIMPLEMENTED = " 段尚未实现规则检查。"

#: 进 ``代码问题`` 面板的等级换算：原文三个英文词 → 面板三个中文词。
#: 第 117 轮起这张表只有一份，定义在 ``asbnmodels``（面板那一条也一起搬过去了），
#: 这里只是把它取过来，``asbnvalidation.PANEL_LEVELS`` 还是同一个字典对象。
from asbnmodels import PANEL_CONFIDENCE, PANEL_LEVELS, PanelProblem, panel_level  # noqa: E402


# ---------------------------------------------------------------- 原文的公共零件
def physical_lines(content):
    """原文 ``lexer._physical_lines`` 的替身：``(1 起的行号, 行文本)``。

    原文那个函数还顺手记了每行的列偏移；这一层只按行号定位，够用。
    """
    return list(enumerate((content or "").splitlines(), 1))


def section_markers(content):
    """``(行号, 段名, 行文本, 段标记结束列)``，按出现顺序。

    原文 ``_check_program`` 里那个 ``markers`` 就是它：每行先 ``lstrip`` 掉 BOM 与空白，
    再用 ``SECTION_RE`` 认 ``/XXX``。
    """
    markers = []
    for number, text in physical_lines(content):
        match = SECTION_RE.match(text)
        if match:
            markers.append((number, match.group(1), text, match.end()))
    return markers


def _emit(diagnostics, level, message, rule, line, column=0, length=1,
          confidence=None):
    """原文各处的 ``emit``：拼一条 ``Diagnostic`` 塞进列表。

    原文 ``emit`` 行 256 的常量池是 ``error`` / ``static`` / ``needs_official`` ——
    所以 confidence 的规矩是「错误算静态确认，别的都是还得问官方」。这里照抄，
    需要另写时用 ``confidence`` 覆盖（``kernel.unimplemented_section`` 那两条就是）。
    """
    if confidence is None:
        confidence = "static" if level == "error" else "needs_official"
    diagnostics.append(Diagnostic(line=int(line), column=int(column),
                                  length=max(1, int(length or 1)),
                                  level=level, message=message,
                                  rule_id=rule, confidence=confidence))


def _head_of(text):
    """一行程序正文的第一个词（大写）；认不出给空串。

    编辑器里的正文带着 ``   12:  `` 这种 LS 行号，先掐掉再取首词（原文的 lexer 拿到的
    是已经去掉行号的源文，所以这一步是复刻这边的等价物）。
    """
    body = text or ""
    match = LINE_NO.match(body)
    if match:
        body = match.group(1)
    match = re.match(r"([A-Za-z]+)", body.lstrip())
    return match.group(1).upper() if match else ""


def _mask_comment_text(text):
    """把一行里的 ``!!`` 或 ``//`` 注释抹成等长空格；双引号里的不算注释。

    原文 ``_mask_mn_comments`` 是把整篇按语句 token 重拼的（``rstrip`` + ``join`` +
    ``\\r\\n``），因为它的注释边界来自 lexer；这里没有 lexer，就按行抹 —— **结果等价，
    做法不同**，所以只用来「别把注释里的段名当段名」。
    """
    quote = False
    cut = None
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            quote = not quote
        elif not quote:
            if text.startswith(COMMENT_MARKERS[0], index) \
                    or text.startswith(COMMENT_MARKERS[1], index):
                cut = index
                break
        index += 1
    if cut is None:
        return text
    return text[:cut] + " " * (len(text) - cut)


def mask_mn_comments(content):
    """只在 ``/MN`` 段里抹注释，其余段原样；返回整篇文本。

    原文文档串：``仅在内存隐藏MN原文注释，避免正文里的段名被ATTR/POS等入口误识别。``
    """
    out = []
    in_mn = False
    for number, text in physical_lines(content):
        match = SECTION_RE.match(text)
        if match:
            in_mn = match.group(1) == "/MN"
            out.append(text)
            continue
        out.append(_mask_comment_text(text) if in_mn else text)
    return "\r\n".join(out)


# ---------------------------------------------------------------- /PROG 程序头
def check_program(content, filename=None):
    """原文 ``_check_program``（行 241）：返回 ``(诊断, 是不是有 /PROG 的整篇)``。

    「是不是整篇」= 原文那个布尔返回值：没有 ``/PROG``、或者第一个段标记不是
    ``/PROG``，都算不是整篇（``False``），其余解析器照旧各管各的段。
    """
    diagnostics = []
    markers = section_markers(content)
    if not any(section == "/PROG" for _, section, _, _ in markers):
        return diagnostics, False
    if markers[0][1] != "/PROG":
        _emit(diagnostics, "error", MESSAGE_HEADER_ORDER, RULE_HEADER, 1, 0, 1)
        return diagnostics, False

    number, _, text, end = markers[0]
    header = text[end:]
    name_match = re.match(r"\s+([^\s]+)", header)
    if not name_match:
        _emit(diagnostics, "error", MESSAGE_HEADER_NAME, RULE_HEADER, number, end, 1)
        return diagnostics, True

    name = name_match.group(1)
    name_column = end + name_match.start(1)
    if len(name) > PROGRAM_NAME_MAX_LENGTH:
        _emit(diagnostics, "unknown", MESSAGE_HEADER_ENCODING, RULE_HEADER,
              number, name_column, len(name))
    elif not PROGRAM_NAME_CHARS.fullmatch(name):
        _emit(diagnostics, "warning", MESSAGE_HEADER_CHARACTERS, RULE_HEADER,
              number, name_column, len(name))
    if not name.isascii():
        _emit(diagnostics, "unknown", MESSAGE_FILENAME_ENCODING, RULE_HEADER,
              number, name_column, len(name))

    # 程序类型：只能是 F 或 FILE，而且后面必须马上进下一段。
    tail = header[name_match.end():]
    rest = tail.strip()
    kind = None
    kind_column = name_column + len(name) + (len(tail) - len(tail.lstrip()))
    if rest and not rest.startswith("/"):
        kind_match = re.match(r"[^\s/]+", rest)
        kind = (kind_match.group(0).upper() if kind_match else "")
        if kind not in PROGRAM_TYPES:
            _emit(diagnostics, "error", MESSAGE_HEADER_TYPE, RULE_HEADER,
                  number, kind_column, max(1, len(kind)))
        else:
            after = rest[len(kind_match.group(0)):].strip()
            if after and not after.startswith("/"):
                _emit(diagnostics, "error", MESSAGE_HEADER_TYPE_TAIL, RULE_HEADER,
                      number, kind_column + len(kind_match.group(0)), 1)

    # FILE 是「用当前文件名替换程序名」的写法；否则要和文件名对得上。
    if name.upper() == "FILE":
        if filename:
            effective = os.path.splitext(os.path.basename(filename))[0]
            if not PROGRAM_NAME_CHARS.fullmatch(effective):
                _emit(diagnostics, "error", MESSAGE_FILE_SUBSTITUTION, RULE_FILENAME,
                      number, name_column, len(name))
            elif effective.startswith("*"):
                _emit(diagnostics, "unknown", MESSAGE_FILE_STAR, RULE_FILENAME,
                      number, name_column, len(name))
    elif filename:
        stem = os.path.splitext(os.path.basename(filename))[0]
        if stem.upper() != name.upper():
            _emit(diagnostics, "error", MESSAGE_FILENAME_MATCH, RULE_FILENAME,
                  number, name_column, len(name))

    # 程序头那一行后面还塞了段名：整篇的边界就没法确认了。
    if re.search(r"\s/[A-Za-z]+(?=\s|$)", header[name_match.end():]):
        _emit(diagnostics, "warning", MESSAGE_SAME_LINE, RULE_DISPATCH,
              number, name_column + len(name), 1)

    # 段清单：六个以外的一律报；而且整篇必须有 /ATTR。
    for at_line, section, _, _ in markers[1:]:
        if section not in SECTIONS:
            _emit(diagnostics, "error", MESSAGE_SECTION_UNKNOWN, RULE_DISPATCH,
                  at_line, 0, max(1, len(section)))
    if not any(section == "/ATTR" for _, section, _, _ in markers[1:]):
        _emit(diagnostics, "error", MESSAGE_REQUIRED_ATTR, RULE_REQUIRED_ATTR,
              number, 0, len("/PROG"))
    return diagnostics, True


# ---------------------------------------------------------------- /POS 花括号
def check_positions(content):
    """原文 ``_check_positions``（行 129）：``/POS`` 段里每个位置定义要成对的花括号。

    原文是按「把 ``{`` 到 ``}`` 之间的 token 攒成一条位置定义、段尾还有没闭合的就
    ``flush`` 报一条」写的（``position_definition`` 由 ``_StatementParser`` 处理）；
    这里只核括号本身，**不看位置定义里的字段**（那是位置层的事，还没搬）。
    """
    diagnostics = []
    depth = 0
    opened = None
    in_positions = False
    for number, text in physical_lines(content):
        match = SECTION_RE.match(text)
        if match:
            if depth and opened is not None:
                _emit(diagnostics, "error", MESSAGE_POSITION_END, RULE_POSITION_END,
                      opened[0], opened[1], 1)
            depth = 0
            opened = None
            in_positions = match.group(1) == "/POS"
            continue
        if not in_positions:
            continue
        for index, char in enumerate(text):
            if char == "{":
                if not depth:
                    opened = (number, index)
                depth += 1
            elif char == "}" and depth:
                depth -= 1
                if not depth:
                    opened = None
    if depth and opened is not None:
        _emit(diagnostics, "error", MESSAGE_POSITION_END, RULE_POSITION_END,
              opened[0], opened[1], 1)
    return diagnostics


# ---------------------------------------------------------------- 运动组掩码
def motion_group_mask_problems(content):
    """原文 ``validate`` 里那条 ``editor.motion_group_mask``。

    判据：``/MN`` 正文里出现以 ``A`` / ``C`` / ``J`` / ``L`` 开头的语句，而
    ATTR 的 ``DEFAULT_GROUP`` 一个组都没启用（全是 ``*``）。原文那句文案自己解释了
    为什么要这么严：``即使指令带 // 或点位编号未填写，也必须启用组掩码`` —— 所以只
    看首词，不看后面有没有参数。

    没有 ``/ATTR`` 段（读出空字典）时**不报**这一条：那种情况 ``/ATTR`` 缺失已经由
    ``check_program`` 报过，原文这里拿到的是 ``None`` 掩码，看不出它当时怎么处理 ——
    这是**推断**，记在模块说明里。
    """
    values = attributes.values_of(content)
    mask = values.get("DEFAULT_GROUP")
    if mask is None:
        return []
    # 原文就是 ``if not any(group_mask)``：ATTR 读出来的组槽位是个元组，星号那个槽
    # 是 ``None``、填了编号的槽是整数，所以 ``any`` 一下正好就是「有没有启用任何组」。
    slots = mask if isinstance(mask, (tuple, list)) else (mask,)
    if any(slots):
        return []
    in_mn = False
    for number, text in physical_lines(content):
        match = SECTION_RE.match(text)
        if match:
            in_mn = match.group(1) == "/MN"
            continue
        if not in_mn:
            continue
        head = _head_of(text)
        if head in MOTION_HEADS:
            column = len(text) - len(text.lstrip())
            return [Diagnostic(line=number, column=column, length=len(head),
                               level="error", message=MESSAGE_MOTION_MASK,
                               rule_id=RULE_MOTION_MASK, confidence="static")]
    return []


# ---------------------------------------------------------------- 总入口
def _statement_count(content):
    """``/MN`` 正文里非空、非注释的物理行数（原文数的是逻辑语句条数，见模块说明第 3 条）。"""
    count = 0
    in_mn = False
    for _, text in physical_lines(content):
        match = SECTION_RE.match(text)
        if match:
            in_mn = match.group(1) == "/MN"
            continue
        if not in_mn:
            continue
        stripped = text.strip()
        if stripped and not stripped.startswith(COMMENT_MARKERS):
            count += 1
    return count


def validate_file(content, filename=None):
    """原文 ``validate``（行 337）的入口：返回 ``ValidationResult``。

    原文签名是 ``validate(content, *, input_mode=0, filename=None, pr_capacity=None)``
    （code 对象上 ``argcount=1``、``kwonly=3``：只有 ``content`` 能按位置给）；
    后两个参数在这一层不落地：字节码里 ``input_mode`` 第 340 行交给
    ``logical_statements(content, input_mode)``，``pr_capacity`` 第 377 行当关键字
    交给 ``_StatementParser(statement, diagnostics, group_mask=…, pr_capacity=…)``，
    这两支都还没搬，所以这里只收 ``filename``（门口与缺口见 ``asbnpackage``）。
    返回前的排序也是原文的：
    ``(line, column, level, rule_id)`` —— 注意 ``level`` 是英文词按字母比，
    所以同一位置上 ``error`` 在前、``warning`` 在后。
    """
    diagnostics = []
    program_diagnostics, _full_program = check_program(content, filename)
    diagnostics.extend(program_diagnostics)
    masked = mask_mn_comments(content)
    diagnostics.extend(check_positions(masked))
    diagnostics.extend(motion_group_mask_problems(masked))
    for number, section, _, _ in section_markers(content):
        if section not in SECTIONS:
            _emit(diagnostics, "unknown", section + MESSAGE_UNIMPLEMENTED,
                  RULE_UNIMPLEMENTED, number, 0, len(section),
                  confidence="not_implemented")
    diagnostics.sort(key=lambda item: (item.line, item.column, item.level,
                                       item.rule_id))
    return ValidationResult(diagnostics=diagnostics,
                            statement_count=_statement_count(masked))


def problems(content, filename=None):
    """给 ``代码问题`` 面板的版本：等级换成中文词，列号换成 1 起。

    校验那一趟从 ``asbnpackage.validate`` 这扇门进去 —— 原文包的门口就是
    ``from .validation import validate``，别处都从包根拿。``asbnpackage`` 顶层
    import 本模块，所以这里这一次反向 import 放在函数里，免得绕成环。
    """
    import asbnpackage

    out = []
    for item in asbnpackage.validate(content, filename=filename).diagnostics:
        out.append(PanelProblem(panel_level(item.level),
                                item.line, item.column + 1, item.length,
                                item.message, item.rule_id))
    return out
