# -*- coding: utf-8 -*-
"""LS 程序的规范化、比对和差异 HTML（纯文本，不碰界面）。

名字与常量来自原程序两个模块（第 65 轮读过它们的字节码常量池）：

* ``app/core/program_comparison.py`` —— 段正则、编号行正则、属性行正则、内联注释正则、
  动态属性键、五个数据类（CanonicalLine / CanonicalProgram / ProgramSnapshot /
  SectionDiff / ProgramDiffResult）、规范化与比对函数、汇总文字。
* ``app/ui/program_diff_rendering.py`` —— ``char_highlight`` / ``numbered_html`` /
  ``render_diff`` 三个函数和它们用的十来个颜色值。

照抄下来的（原文常量池里就是这些字）：

* 段头 ``^\\s*/(PROG|ATTR|APPL|MN|POS|END)\\b``（IGNORECASE），段名 PROG / ATTR / APPL /
  MN / POS / END，其余算「其他」；
* 属性行 ``^([A-Za-z_][A-Za-z0-9_]*)\\s*=\\s*(.*)$``，键转大写，值两边去空白，写成
  ``键 = 值``；``CREATE`` / ``MODIFIED`` / ``FILE_NAME`` / ``PROG_SIZE`` / ``LINE_COUNT`` /
  ``MEMORY_SIZE`` 这六个键是每次保存都会变的，规范化时整行丢掉；
* 编号行 ``^\\s*\\d+\\s*[:：]\\s*(.*)$``，续行 ``^\\s*[:：]\\s*(.*)$``，行尾的 ``;`` 去掉；
* 自动内联注释 ``类型[序号:注释]`` 收成 ``类型[序号]``，但字符串字面量、``MESSAGE[...]``
  和 ``!`` / ``--`` 开头的普通注释都原样保留；
* ``SELECT ELSE`` 的显示占位符 ``...,...`` 收成 ``,...``；
* 差异配色：改动 ``#5c2b29`` / ``#ffd6d6``，新增 ``#1f4d2e`` / ``#d9f7be``，行内高亮
  ``#665500`` / ``#fff1b8``（深色 / 浅色），行号色 ``#9aa0a6`` / ``#777777``，
  正文 ``#f3f3f3`` / ``#1f1f1f``，字体 Consolas。

三处诚实的差别（写在这里，不假装和原文一模一样）：

1. ``SUPPORTED_REGISTER_TYPES`` 在原文里来自 ``app/core/constants.py``，那个值在常量池里
   只剩一个名字（运行期才拼出来），读不到。复刻改用自己已有的寄存器 / IO 写法
   （monitortoken 里那两组），所以极少数只出现在原文表里、复刻表里没有的类型名，
   它的内联注释不会被收掉。
2. 原文还有 ``compute_line_change_states``（给编辑器行号旁的黄 / 绿标记算状态）和它用的
   ``_sequence_change_cost``、``_change_line_hints``、``_deleted_display_positions``、
   ``_changed_current_positions``、``_map_equal_source_indices`` 五个私有助手。第 65 轮没做，
   第 66 轮补上了，六个函数的**名字与用途**和原文一样（常量池里的 41 个代码对象对得出来），
   编辑器行号旁那根竖条现在就走它们。**推断的部分**（原文没有类型标注、也看不到指令）：
   四种状态的分派规则（``yellow`` / ``yellow_deleted`` 是「和底稿不同，还没传上去」，
   ``green`` / ``green_deleted`` 是「和这次打开时不同、但和底稿一致，也就是已经传上去的」），
   以及 ``change_line_hint`` 只当「缩小范围用的行号集合」处理。行为看得见：改一行变黄、
   在底稿里删掉几行的位置留一条浅黄细线、传上去之后再对一次变绿。
3. ``render_diff`` 的入参顺序是按常量池里出现的先后和名字推的（原文没有类型标注），
   输出形状照原文：左右各一段 ``<pre>``，外加一份「第几行是差异」的位置表。
"""

import difflib
import hashlib
import html
import re
from datetime import datetime

from monitortoken import IO_ALIASES, REGISTER_ALIASES, SUPPORTED_MONITOR_TYPES

SECTION_RE = re.compile(r"^\s*/(PROG|ATTR|APPL|MN|POS|END)\b", re.IGNORECASE)
ATTR_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
NUMBERED_MN_RE = re.compile(r"^\s*\d+\s*[:：]\s*(.*)$")
CONTINUATION_MN_RE = re.compile(r"^\s*[:：]\s*(.*)$")

# 原文 program_comparison.py 里 _DYNAMIC_ATTR_KEYS 的那六个键（常量池里的字符串）
DYNAMIC_ATTR_KEYS = frozenset((
    "CREATE", "MODIFIED", "FILE_NAME", "PROG_SIZE", "LINE_COUNT", "MEMORY_SIZE",
))

# 原文这份表来自 constants.SUPPORTED_REGISTER_TYPES，值读不到（见模块说明第 1 条）；
# 这里用复刻已有的寄存器 / IO 写法拼出同一个正则的交替分支。
REGISTER_TYPES = tuple(sorted(
    set(SUPPORTED_MONITOR_TYPES) | set(REGISTER_ALIASES) | set(IO_ALIASES),
    key=len, reverse=True))
REGISTER_TYPE_PATTERN = "|".join(re.escape(item) for item in REGISTER_TYPES)

AUTO_INLINE_COMMENT_RE = re.compile(
    r'(?P<literal>"[^"\r\n]*"|\'[^\'\r\n]*\'|\bMESSAGE\s*\[[^\r\n]*\]|(?:!|--)[^\r\n]*)'
    r'|(?P<prefix>\b(?:' + REGISTER_TYPE_PATTERN + r')\s*)\[(?!\s*(?:WID\s*=|GP))'
    r'\s*(?P<index>[^:\]]+?)\s*:.*?\]')

SELECT_ELSE_PLACEHOLDER_RE = re.compile(
    r"^([ \t]*(?:\d+[ \t]*[:：][ \t]*)?(?://[ \t]*)?ELSE)[ \t]*,?[ \t]*\.\.\."
    r"(?=[ \t]*(?:;[ \t]*)?\r?$)",
    re.MULTILINE | re.IGNORECASE)   # 原文 program_comparison.py:123 是
    # re.sub(…, flags=re.MULTILINE | re.IGNORECASE)（第 171 轮按字节码补上这两个标志：
    # 少了它们 ^ 和 $ 只认整个字符串的首尾，段中间的「ELSE ...」就改不到）

SECTION_NAMES = ("PROG", "ATTR", "APPL", "MN", "POS", "END")
OTHER_SECTION = "OTHER"
# 汇总文字里「其他」两个字照原文
SECTION_LABELS = {
    "PROG": "/PROG", "ATTR": "/ATTR", "APPL": "/APPL",
    "MN": "/MN", "POS": "/POS", "END": "/END", OTHER_SECTION: "其他",
}

SUMMARY_EQUAL = "未发现程序内容差异"
SUMMARY_CHANGED_PREFIX = "检测到 "
SUMMARY_CHANGED_SUFFIX = " 处变化："
SUMMARY_SEPARATOR = "、"

# 编辑器行号旁那根竖条的四种状态（原文 program_comparison.compute_line_change_states
# 的常量池里就是这四个字，第 66 轮读出来的）。
STATE_MODIFIED = "yellow"                 # 和底稿不同、还没传上去
STATE_MODIFIED_DELETED = "yellow_deleted"  # 底稿里这几行的位置被删掉了
STATE_UPLOADED = "green"                  # 和这次打开时不同、但和底稿一致（传上去了）
STATE_UPLOADED_DELETED = "green_deleted"   # 传上去的那些行又被删了
CHANGE_STATES = (STATE_MODIFIED, STATE_MODIFIED_DELETED,
                 STATE_UPLOADED, STATE_UPLOADED_DELETED)

# 原文 program_diff_rendering.py 的配色（深色 / 浅色成对出现）
CHAR_HIGHLIGHT_DARK = "#665500"
CHAR_HIGHLIGHT_LIGHT = "#fff1b8"
REPLACE_DARK = "#5c2b29"
REPLACE_LIGHT = "#ffd6d6"
INSERT_DARK = "#1f4d2e"
INSERT_LIGHT = "#d9f7be"
NUMBER_COLOR_DARK = "#9aa0a6"
NUMBER_COLOR_LIGHT = "#777777"
TEXT_COLOR_DARK = "#f3f3f3"
TEXT_COLOR_LIGHT = "#1f1f1f"
RENDER_FONT_FAMILY = "Consolas"
NUMBER_WIDTH = 5


class CanonicalLine(object):
    """一行规范化后的内容，连同它原来在第几行，方便把差异映射回原文行号。"""

    __slots__ = ("section", "canonical_text", "source_line_index", "source_block_number")

    def __init__(self, section, canonical_text, source_line_index, source_block_number=None):
        self.section = section
        self.canonical_text = canonical_text
        self.source_line_index = source_line_index
        self.source_block_number = source_block_number

    def __eq__(self, other):
        if not isinstance(other, CanonicalLine):
            return NotImplemented
        return (self.section, self.canonical_text, self.source_line_index,
                self.source_block_number) == (
                    other.section, other.canonical_text, other.source_line_index,
                    other.source_block_number)

    def __repr__(self):
        return "CanonicalLine(%r, %r, %r)" % (
            self.section, self.canonical_text, self.source_line_index)


class CanonicalProgram(object):
    """一份程序规范化后的样子：全文、逐行、按段切好的副本、指纹。"""

    def __init__(self, raw_content, canonical_text, canonical_hash, sections, lines,
                 section_lines):
        self.raw_content = raw_content
        self.canonical_text = canonical_text
        self.canonical_hash = canonical_hash
        self.sections = sections
        self.lines = lines
        self.section_lines = section_lines


class ProgramSnapshot(object):
    """一个版本的快照：从哪来、什么时候抓的、原文与规范化结果。"""

    def __init__(self, source, route_key, raw_content, canonical, captured_at,
                 device_ip=None):
        self.source = source
        self.route_key = route_key
        self.raw_content = raw_content
        self.canonical = canonical
        self.captured_at = captured_at
        self.device_ip = device_ip


class SectionDiff(object):
    """一段的差异：difflib 的 opcodes 和「几处变化」。"""

    def __init__(self, section, opcodes, change_count):
        self.section = section
        self.opcodes = opcodes
        self.change_count = change_count


class ProgramDiffResult(object):
    """整份程序的比对结果：是否一致、哪几段变了、一句话汇总。"""

    def __init__(self, equal, changed_sections, summary, section_diffs, left_snapshot,
                 right_snapshot, difference_count):
        self.equal = equal
        self.changed_sections = changed_sections
        self.summary = summary
        self.section_diffs = section_diffs
        self.left_snapshot = left_snapshot
        self.right_snapshot = right_snapshot
        self.difference_count = difference_count


def normalize_line_endings(text):
    """把 \\r\\n 和单独的 \\r 都换成 \\n（原文 normalize_line_endings）。"""
    if not text:
        return ""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_automatic_inline_comments(text):
    """删掉机器人自动显示的引用注释，保留普通程序注释和位置数据。

    形如 ``R[1:注释]`` 收成 ``R[1]``；字符串、``MESSAGE[...]``、``!`` / ``--`` 注释原样。
    """
    if not text:
        return text

    def replace(match):
        if match.group("literal") is not None:
            return match.group("literal")
        return match.group("prefix") + "[" + match.group("index") + "]"

    return AUTO_INLINE_COMMENT_RE.sub(replace, text)


def normalize_select_else_placeholder(text):
    """把 SELECT ELSE 的显示占位符统一成机器人能加载的写法（``...`` 前面补逗号）。"""
    if not text:
        return text
    return SELECT_ELSE_PLACEHOLDER_RE.sub(r"\1,...", text)


def _canonical_mn_line(line):
    """一段 MN 行：收内联注释、去编号、续行统一成「: 内容」、去掉行尾分号。"""
    text = strip_automatic_inline_comments(line).rstrip()
    text = normalize_select_else_placeholder(text)
    numbered = NUMBERED_MN_RE.match(text)
    if numbered:
        text = numbered.group(1)
    else:
        continuation = CONTINUATION_MN_RE.match(text)
        if continuation:
            text = ": " + continuation.group(1)
    text = text.rstrip()
    if text.endswith(";"):
        text = text[:-1].strip()
    return text


def _canonical_attr_line(line):
    """一行属性：键大写、值去空白；动态键返回 None（整行丢掉）。"""
    text = line.strip()
    match = ATTR_RE.match(text)
    if not match:
        return text
    key = match.group(1).upper()
    if key in DYNAMIC_ATTR_KEYS:
        return None
    return key + " = " + match.group(2).strip()


def canonicalize_ls(source):
    """把一份 LS 文本规范化成「只比语义」的全文，并保留每行在原文里的位置。"""
    text = normalize_line_endings(source or "")
    section = OTHER_SECTION
    lines = []
    for index, raw in enumerate(text.split("\n")):
        header = SECTION_RE.match(raw)
        if header:
            section = header.group(1).upper()
            lines.append(CanonicalLine(section, "/" + section, index))
            continue
        if section == "ATTR":
            canonical = _canonical_attr_line(raw)
            if canonical is None:
                continue
            lines.append(CanonicalLine(section, canonical, index))
            continue
        if section == "MN":
            block = None
            stripped = re.match(r"\s*(\d+)", raw)
            if stripped:
                block = int(stripped.group(1))
            lines.append(CanonicalLine(section, _canonical_mn_line(raw), index, block))
            continue
        lines.append(CanonicalLine(section, raw.rstrip(), index))

    canonical_text = "\n".join(line.canonical_text for line in lines)
    digest = hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()
    sections = {}
    section_lines = {}
    for name in SECTION_NAMES + (OTHER_SECTION,):
        picked = tuple(line for line in lines if line.section == name)
        section_lines[name] = picked
        sections[name] = "\n".join(line.canonical_text for line in picked)
    return CanonicalProgram(text, canonical_text, digest, sections, tuple(lines),
                            section_lines)


def make_snapshot(source, route_key, raw_content, device_ip=None, captured_at=None):
    """抓一个版本快照；规范化在这里做一次，后面比谁都用它。"""
    return ProgramSnapshot(
        source=source,
        route_key=route_key,
        raw_content=raw_content or "",
        canonical=canonicalize_ls(raw_content or ""),
        captured_at=captured_at or datetime.now(),
        device_ip=device_ip,
    )


def _as_canonical(value):
    if isinstance(value, CanonicalProgram):
        return value
    if isinstance(value, ProgramSnapshot):
        return value.canonical
    return canonicalize_ls(value or "")


def _section_diff(section, left_canonical, right_canonical):
    left_lines = left_canonical.section_lines.get(section, ())
    right_lines = right_canonical.section_lines.get(section, ())
    matcher = difflib.SequenceMatcher(
        None,
        [line.canonical_text for line in left_lines],
        [line.canonical_text for line in right_lines],
        False)
    opcodes = tuple(tuple(op) for op in matcher.get_opcodes())
    change_count = sum(1 for op in opcodes if op[0] != "equal")
    return SectionDiff(section, opcodes, change_count)


def compare_programs(left, right):
    """比较两份程序：逐段比语义，汇总一段话。"""
    left_canonical = _as_canonical(left)
    right_canonical = _as_canonical(right)
    section_diffs = {}
    changed = []
    for name in SECTION_NAMES + (OTHER_SECTION,):
        diff = _section_diff(name, left_canonical, right_canonical)
        section_diffs[name] = diff
        if diff.change_count:
            changed.append(name)
    difference_count = sum(diff.change_count for diff in section_diffs.values())
    if difference_count:
        summary = (SUMMARY_CHANGED_PREFIX + str(difference_count) + SUMMARY_CHANGED_SUFFIX
                   + SUMMARY_SEPARATOR.join(SECTION_LABELS[name] for name in changed))
    else:
        summary = SUMMARY_EQUAL
    return ProgramDiffResult(
        equal=difference_count == 0,
        changed_sections=frozenset(changed),
        summary=summary,
        section_diffs=section_diffs,
        left_snapshot=left if isinstance(left, ProgramSnapshot) else None,
        right_snapshot=right if isinstance(right, ProgramSnapshot) else None,
        difference_count=difference_count,
    )


# -- 编辑器行修改标记（第 66 轮补上，对应原文 program_comparison.py 下半个模块） ---

def _sequence_change_cost(left, right):
    """两串行粗算差多少：不同的段有几处就记几分，0 表示这一段不用细算。

    入参可以是 CanonicalLine 序列，也可以直接是字符串序列。
    """
    left_texts = [getattr(item, "canonical_text", item) for item in (left or ())]
    right_texts = [getattr(item, "canonical_text", item) for item in (right or ())]
    matcher = difflib.SequenceMatcher(None, left_texts, right_texts, False)
    return sum(1 for tag, _i1, _i2, _j1, _j2 in matcher.get_opcodes()
               if tag != "equal")


def _change_line_hints(change_line_hint):
    """把「大致改在哪几行」这个提示收成排序好的整数元组；给不给都行。

    原文这一个函数只认 int、tuple，别的都当没提示（常量池里就是 isinstance / int /
    tuple / sorted 这几个名字）。
    """
    if change_line_hint is None:
        return ()
    if isinstance(change_line_hint, bool):
        return ()
    if isinstance(change_line_hint, int):
        return (int(change_line_hint),)
    if isinstance(change_line_hint, (tuple, list, set, frozenset)):
        picked = []
        for item in change_line_hint:
            try:
                picked.append(int(item))
            except (TypeError, ValueError):
                continue
        return tuple(sorted(picked))
    return ()


def _deleted_display_positions(current, current_lines, insertion_index, deleted_count):
    """「这里删过几行」那根细线该画在当前文本的哪一行（返回行号集合，0 基）。"""
    if deleted_count is None or int(deleted_count) <= 0:
        return set()
    lines = tuple(current_lines or ())
    if not lines:
        lines = tuple(getattr(current, "lines", ()) or ())
    if not lines:
        return set()
    index = int(insertion_index or 0)
    if index < 0:
        index = 0
    if index >= len(lines):
        index = len(lines) - 1
    return {lines[index].source_line_index}


def _changed_current_positions(base, current, change_line_hint=None):
    """拿底稿和当前文本比，返回（当前文本里算改动的行号, 算删掉的位置）两个集合。

    段与段之间不互相串：/ATTR 里插一行不会让 /MN 整段变黄。给了提示就只看提示里
    点到的那几段，省得每次都整份算。
    """
    hints = _change_line_hints(change_line_hint)
    changed = set()
    deleted = set()
    for section in SECTION_NAMES + (OTHER_SECTION,):
        base_lines = tuple(base.section_lines.get(section, ()))
        current_lines = tuple(current.section_lines.get(section, ()))
        if not base_lines and not current_lines:
            continue
        if hints and not any(line.source_line_index in hints for line in base_lines):
            continue
        if not _sequence_change_cost(base_lines, current_lines):
            continue
        matcher = difflib.SequenceMatcher(
            None, [line.canonical_text for line in base_lines],
            [line.canonical_text for line in current_lines], False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            for line in current_lines[j1:j2]:
                changed.add(line.source_line_index)
            if tag in ("delete", "replace"):
                deleted.update(_deleted_display_positions(
                    current, current_lines, j1, i2 - i1))
    return changed, deleted


def _map_equal_source_indices(base, current, indices):
    """把底稿里的行号映射成当前文本里同一行的行号；对不上的直接丢掉。

    只走 SequenceMatcher 的 equal 段，所以中间插了几行、删了几行，原来那些行也不会
    整体错位（原文把这件事单独写成一个函数就是为了这个）。
    """
    wanted = set()
    for item in (indices or ()):
        try:
            wanted.add(int(item))
        except (TypeError, ValueError):
            continue
    if not wanted:
        return set()
    mapped = set()
    for section in SECTION_NAMES + (OTHER_SECTION,):
        base_lines = tuple(base.section_lines.get(section, ()))
        current_lines = tuple(current.section_lines.get(section, ()))
        if not base_lines or not current_lines:
            continue
        matcher = difflib.SequenceMatcher(
            None, [line.canonical_text for line in base_lines],
            [line.canonical_text for line in current_lines], False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag != "equal":
                continue
            for offset in range(i2 - i1):
                if base_lines[i1 + offset].source_line_index in wanted:
                    mapped.add(current_lines[j1 + offset].source_line_index)
    return mapped


def compute_line_change_states(session_origin=None, baseline=None, editor=None,
                               change_line_hint=None):
    """返回当前编辑器源行号(0 基)到普通或删除修改状态的映射。

    三个文本的分工：``baseline`` 是机器人上那一份（也就是上次传上去的内容），
    ``session_origin`` 是这次打开时的那一份，``editor`` 是眼下编辑器里的内容。
    和底稿不一样的行算「还没传」的黄；和这次打开时不一样、但和底稿一致的行算
    「已经传上去了」的绿；删掉的地方另外记一条 ``*_deleted``。
    """
    if editor is None:
        return {}
    hints = _change_line_hints(change_line_hint)
    current = canonicalize_ls(editor)
    base = canonicalize_ls(baseline) if baseline else None
    origin = canonicalize_ls(session_origin) if session_origin else None
    states = {}

    if base is None:
        same_as_base = set()
    elif base.canonical_hash == current.canonical_hash:
        # 和底稿一模一样：当前每一行都算「和底稿一致」
        same_as_base = set(line.source_line_index for line in current.lines)
    else:
        changed, deleted = _changed_current_positions(base, current, hints)
        for index in changed:
            states.setdefault(index, STATE_MODIFIED)
        for index in deleted:
            states.setdefault(index, STATE_MODIFIED_DELETED)
        same_as_base = _map_equal_source_indices(
            base, current, set(line.source_line_index for line in base.lines))

    if origin is not None and origin.canonical_hash != current.canonical_hash:
        changed, deleted = _changed_current_positions(origin, current, hints)
        for index in changed:
            states.setdefault(index, STATE_UPLOADED if index in same_as_base
                              else STATE_MODIFIED)
        for index in deleted:
            states.setdefault(index, STATE_UPLOADED_DELETED if index in same_as_base
                              else STATE_MODIFIED_DELETED)
    # 文本以换行结尾时，编辑器最后还多一格空行；那一格是上一行那个换行的尾巴，
    # 跟着上一行的状态走（原程序 `_lineChangeMarkerVerticalSpan` 的注意也是把相邻
    # 文本块的共享边界算进同一条标记）。这段是复刻新增。
    if states and editor.endswith(u"\n"):
        blocks = editor.split(u"\n")
        last = len(blocks) - 1
        if last > 0 and not blocks[last].strip() and last not in states \
                and (last - 1) in states:
            states[last] = states[last - 1]
    return states


def char_highlight(left_text, right_text, colour):
    """把两行里不相同的字符片段包上背景色，返回 (左, 右) 两段 HTML。"""
    matcher = difflib.SequenceMatcher(None, left_text or "", right_text or "", False)
    left_parts = []
    right_parts = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        left_part = (left_text or "")[i1:i2]
        right_part = (right_text or "")[j1:j2]
        if tag == "equal":
            left_parts.append(html.escape(left_part))
            right_parts.append(html.escape(right_part))
            continue
        if left_part:
            left_parts.append('<span style="background-color:%s">%s</span>'
                              % (colour, html.escape(left_part)))
        if right_part:
            right_parts.append('<span style="background-color:%s">%s</span>'
                               % (colour, html.escape(right_part)))
    return "".join(left_parts), "".join(right_parts)


def numbered_html(display_line, source_line, content, background, number_color):
    """一行：左边固定宽度的行号（原文宽 5，后面跟两个空格），可选背景色。

    行号和原文的对应关系写进 title，鼠标停在上面能看到真正在文件里的第几行。
    """
    if display_line is None:
        label = " " * NUMBER_WIDTH
        gutter = '<span style="color:%s">%s</span>  ' % (number_color, label)
    else:
        label = ("%" + str(NUMBER_WIDTH) + "d") % int(display_line)
        if source_line is None or int(source_line) == int(display_line):
            gutter = '<span style="color:%s">%s</span>  ' % (number_color, label)
        else:
            gutter = ('<span style="color:%s" title="源行 %d">%s</span>  '
                      % (number_color, int(source_line), label))
    if background:
        return gutter + ('<span style="background-color:%s">%s</span>'
                         % (background, content))
    return gutter + content


def render_diff(left, right, dark=True, font_size=14):
    """把两份程序渲染成左右两段 HTML，并给出「第几行是差异」的位置表。

    返回 ``(左 HTML, 右 HTML, 位置元组)``；位置是行下标，比较窗口拿它做上一个 / 下一个差异。
    """
    highlight = CHAR_HIGHLIGHT_DARK if dark else CHAR_HIGHLIGHT_LIGHT
    replace_color = REPLACE_DARK if dark else REPLACE_LIGHT
    insert_color = INSERT_DARK if dark else INSERT_LIGHT
    number_color = NUMBER_COLOR_DARK if dark else NUMBER_COLOR_LIGHT
    text_color = TEXT_COLOR_DARK if dark else TEXT_COLOR_LIGHT
    left_canonical = _as_canonical(left)
    right_canonical = _as_canonical(right)
    left_items = list(left_canonical.lines) or [CanonicalLine(OTHER_SECTION, "", 0)]
    right_items = list(right_canonical.lines) or [CanonicalLine(OTHER_SECTION, "", 0)]
    matcher = difflib.SequenceMatcher(
        None,
        [line.canonical_text for line in left_items],
        [line.canonical_text for line in right_items],
        False)
    left_rows = []
    right_rows = []
    positions = []
    display = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for left_line, right_line in zip(left_items[i1:i2], right_items[j1:j2]):
                display += 1
                left_rows.append(numbered_html(display,
                                               left_line.source_line_index + 1,
                                               html.escape(left_line.canonical_text),
                                               None, number_color))
                right_rows.append(numbered_html(display,
                                                right_line.source_line_index + 1,
                                                html.escape(right_line.canonical_text),
                                                None, number_color))
            continue
        positions.append(len(left_rows))
        for offset in range(max(i2 - i1, j2 - j1)):
            display += 1
            left_line = left_items[i1 + offset] if i1 + offset < i2 else None
            right_line = right_items[j1 + offset] if j1 + offset < j2 else None
            if tag == "replace" and left_line is not None and right_line is not None:
                left_text, right_text = char_highlight(
                    left_line.canonical_text, right_line.canonical_text, highlight)
            else:
                left_text = html.escape(left_line.canonical_text) if left_line else ""
                right_text = html.escape(right_line.canonical_text) if right_line else ""
            left_rows.append(numbered_html(
                display,
                None if left_line is None else left_line.source_line_index + 1,
                left_text,
                None if left_line is None else replace_color,
                number_color))
            right_rows.append(numbered_html(
                display,
                None if right_line is None else right_line.source_line_index + 1,
                right_text,
                insert_color if right_line is not None else None,
                number_color))
    head = ('<pre style="font-family: Consolas; font-size: %dpx; color: %s; '
            'white-space: pre;">' % (int(font_size), text_color))
    tail = "</pre>"
    return (head + "\n".join(left_rows) + tail,
            head + "\n".join(right_rows) + tail,
            tuple(positions))


__all__ = [
    "AUTO_INLINE_COMMENT_RE", "CanonicalLine", "CanonicalProgram", "CHANGE_STATES",
    "CONTINUATION_MN_RE", "DYNAMIC_ATTR_KEYS", "NUMBERED_MN_RE", "OTHER_SECTION",
    "ProgramDiffResult", "ProgramSnapshot", "SECTION_NAMES", "SECTION_RE", "SectionDiff",
    "ATTR_RE", "STATE_MODIFIED", "STATE_MODIFIED_DELETED", "STATE_UPLOADED",
    "STATE_UPLOADED_DELETED", "canonicalize_ls", "char_highlight", "compare_programs",
    "compute_line_change_states", "make_snapshot", "normalize_line_endings",
    "normalize_select_else_placeholder", "numbered_html", "render_diff",
    "strip_automatic_inline_comments",
]
