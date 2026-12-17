"""编辑器 Ctrl+点击 跳定义时，从一行纯文本里认出「跳转目标」的规则。

原文 app/ui/editor_parts/navigation_context.py（模块文档：编辑器 Ctrl+Click 导航
目标的纯文本解析规则）。它只做纯文本解析、不碰 Qt，五个函数与原文同名同序：

    find_comment_index             第 9 行   返回代码行里第一个注释标记的位置，没有则 -1
    build_macro_pattern            第 19 行  为宏名构造边界匹配规则
    detect_call_navigation_target  第 27 行  解析 CALL/RUN name 形式的程序调用目标
    detect_macro_navigation_target 第 60 行  解析行首宏名形式的程序导航目标
    detect_navigation_target       第 97 行  程序调用、宏调用、标签和编号点位的统一入口

原文的入参是 (block_text, pos_in_block, block_position, …)，返回 dict 或 None；
dict 的键按原文常量池里那两个键元组来：位置、程序这两种是 name / display_name /
type / start / end 五个键，标签只有 name / type / start / end 四个（第 49 轮从常量池
里的 BUILD_CONST_KEY_MAP 键元组读出来的，见下）。

跳过去的三个落点（原文 navigation_mixin.py）：
    navigateToLabel    第 343 行  正则 LBL\\[ + (:.*\\]|\\])，跳过 JMP 行
    navigateToPosition 第 299 行  只在 /POS 段里找 P[n]
    navigateToProgram  第 483 行  交给主窗去开文件

文件末尾那一节与解析无关，是「找不到时说什么」：navigateToProgram 的提示文案与
停留时间、以及 _isRemotePcProgramTarget（第 220 行）那种「这是不是远程 PC/KAREL
程序」的判断，都按原文常量池逐字照抄。
"""

import os
import re, titletexts
from dataclasses import dataclass

# 原文来自 app/core/constants.py，值与编辑器的注释标记一致（editor.py 同源）
COMMENT_MARKERS = ("!", "--", "//")
# 段标记：原文 constants.SECTION_MARKERS；复刻这边与 syntax_data 的 directive 规则一致
SECTION_MARKERS = ("/PROG", "/ATTR", "/APPL", "/MN", "/POS", "/END")
# 原文从 config/fanuc_syntax.json 里 type 为 call 的条目取关键词（completion.py
# load_syntax 第 204 行把它们收进 CALL_KEYWORDS，get_call_keywords 第 310 行再交出来）。
# 第 46 轮把那份表翻出来数了一遍：整份 fanuc_syntax.json 里 type 是 call 的只有
# 四条 —— CALL / MONITOR / MONITOR END / RUN（desc 依次是 调用子程序 / 监控启动 /
# 监控结束 / 并行运行）。原文把它们塞进 set 再归还，所以顺序不固定；复刻按「长的
# 排前面」固定下来，免得 MONITOR END 被当成 MONITOR + 名字「END」。
CALL_KEYWORDS = ("MONITOR END", "MONITOR", "CALL", "RUN")
# 原文 constants.CONTROL_FLOW_KEYWORDS 的一员；这里只用到 JMP（见 NAV_LABEL_SKIP）
CONTROL_FLOW_KEYWORDS = ("IF", "THEN", "ELSE", "ENDIF", "SELECT", "OTHERWISE",
                         "ENDSELECT", "FOR", "TO", "DOWNTO", "STEP", "ENDFOR",
                         "WHILE", "ENDWHILE", "WAIT", "CALL", "RUN", "JMP",
                         "LBL", "PAUSE", "ABORT", "END", "RETURN", "MESSAGE")
# navigateToLabel 里那个「跳过跳转语句本身」的词
NAV_LABEL_SKIP = "JMP"

# 原文 setNavigationHighlight（navigation_mixin.py:248）里的三个颜色字面量，
# 逐字读出（第 38 轮 formats_bytecode_show: "#007ACC" / "#4EC9B0" / "#0000FF"）。
# 三个字符串具体怎么分配给「暗色下划线 / 亮色下划线 / 文字色」，指令没解码，
# 按通常的暗亮配对用（estimated 仅此一点）。
NAV_UNDERLINE_DARK = "#007ACC"
NAV_UNDERLINE_LIGHT = "#0000FF"
NAV_TEXT_DARK = "#4EC9B0"

# 原文 detect_navigation_target 里的两个正则片段，逐字照抄。第 48 轮按常量池的原文核过：
# 这条遮罩串是「两段拼起来」的 —— 第一段一直写到 MESSAGE 那一支、末尾就带一个 `|`；
# 第二段是 `'(?:'` + 各注释标记（第 114 行那个 genexpr 逐个 re.escape，用 `'|'` 连）
# + `')[^\r\n]*|'`，末尾那条竖线长在第二段的常量里，不是复刻自己加的。双引号前**没有**
# 反斜杠（第 41 轮那版多写了一个，正则等价但不是原字，已改）。原文还有一个空串常量，
# 读作「没有注释标记就什么都不接」的空 else（推断），所以那种情况下只留第一段。
_STRING_MASK = (r'"[^"\r\n]*(?:"|$)|'
                r"'[^'\r\n]*(?:'|$)|"
                r"\bMESSAGE\s*\[[^\r\n]*|")
# 第二段的两头，逐字照抄（'(?:' 与 ')[^\r\n]*|' 是原文里的两个常量，末尾这条竖线
# 就长在第二个常量里）
# 复刻新增：原文把三段直接拼在一个表达式里，这里拆成两个常量好读
_STRING_MASK_MARKER_HEAD = r"(?:"
_STRING_MASK_MARKER_TAIL = r")[^\r\n]*|"


# 复刻新增：原文把这条交替式直接写在 detect_navigation_target 里，这里拆出来单放，
# 好让注释标记表换一套也能拼（原文那个 genexpr 逐个 re.escape，见常量池）。
def build_comment_mask_pattern(comment_markers=COMMENT_MARKERS):
    """拼原文那条遮罩正则：字符串 / MESSAGE[…] / 「注释标记之后到行尾」（第 48 轮）。

    原文把它编成**一条**交替式（第 97 行那个函数的 comment_pattern），这样一次 sub
    就把字符串、MESSAGE 方括号和注释都遮成等长空白。常量池里这三段是：
    第一段（末尾自带 `|`）、`'(?:'`、`')[^\r\n]*|'`，外加一个空串 `''` —— 那个空串是
    「注释标记表为空就什么都不接」的空 else 分支（推断，但只有这种读法讲得通）。所以
    没标记时只留第一段，它本身也以 `|` 收尾，等于末尾挂一支空支：匹配空串、又替换成
    空串，长度不变，什么也不改（`_mask_quoted_and_sections` 是按 span 长度铺空格的）。
    """
    markers = [re.escape(str(marker)) for marker in (comment_markers or ())
               if str(marker)]
    if not markers:
        return _STRING_MASK
    return (_STRING_MASK + _STRING_MASK_MARKER_HEAD + "|".join(markers)
            + _STRING_MASK_MARKER_TAIL)


_STRING_MASK_RE = re.compile(build_comment_mask_pattern(), re.IGNORECASE)
_MASK_PATTERNS = {}


# 复刻新增：按注释标记表缓存编译好的遮罩正则（原文只编一次、写死在函数里）
def _mask_pattern(comment_markers):
    """按注释标记取（并缓存）那条遮罩正则。"""
    key = tuple(comment_markers or ())
    compiled = _MASK_PATTERNS.get(key)
    if compiled is None:
        compiled = re.compile(build_comment_mask_pattern(key), re.IGNORECASE)
        _MASK_PATTERNS[key] = compiled
    return compiled

# 第 41 轮解出来的：位置正则是一整条交替式，第二支「任何方括号」也算候选，
# 名前组 index 只有第一支（P[n]）才有。字母大小写不敏感（原文带 re.IGNORECASE）。
# 第 50 轮把这一整条串跟原文常量池逐字对过（第 97 行那个函数里）：
#   (?<![\w$])P\s*\[\s*(?P<index>[0-9]+)\s*(?::[^\]\r\n]*)?\]|\[[^\]\r\n]*\]
# 连开头那个 (?<![\w$]) 后顾都是原文字面，不是复刻加的「保险」（第 49 轮的注释写错了，
# 已改）：`P` 前面紧贴字母/数字/下划线/美元符的不算点位。
_POSITION_RE = re.compile(
    r"(?<![\w$])P\s*\[\s*(?P<index>[0-9]+)\s*(?::[^\]\r\n]*)?\]"
    r"|\[[^\]\r\n]*\]", re.IGNORECASE)
# LBL 是原文的常量 'LBL'（连同 'LBL[' 与 -4，都是第 97 行那个函数里的）。
# 第 49 轮把这两个串各自的落点定下来了：'LBL[' 用来认「方括号紧贴在它后面」
# （-4 就是这个串的长度，把返回的 start 挪回 'L' 上，让整段 LBL[n] 都算命中）；
# 'LBL' 用来认中间带空格的写法（`LBL [3]`）。
_LBL_WORD = "LBL"
_LBL_BRACKET = "LBL["
# 行首宏名之前要去掉的 LS 行号和续行的冒号（原文 detect_macro_navigation_target 里
# 那个 re.sub 的样式串，逐字照抄；第 50 轮把串单独提出来，因为原文就是用
# re.sub(前缀串, '', 正文) 去掉的，不是拿编译好的规则去 .sub）
_LINE_PREFIX_SRC = r"^\s*(?:\d+\s*:\s*)?:?\s*"
_LINE_PREFIX_RE = re.compile(_LINE_PREFIX_SRC)

NAVIGATION_TYPES = ("program", "label", "position")


def find_comment_index(line, comment_markers=COMMENT_MARKERS):
    """返回代码行里第一个注释标记的位置，没有则 -1（原文第 9 行）。"""
    best = -1
    for marker in comment_markers or ():
        index = str(line).find(str(marker))
        if index >= 0 and (best < 0 or index < best):
            best = index
    return best


def build_macro_pattern(macro_name):
    """为宏名构造边界匹配规则，带标点的宏名不强制单词边界（原文第 19 行）。

    第 48 轮按常量池的先后次序校正过：四个串出场的顺序是 ``^\\w``、``\\w$``、
    ``(?<!\\w)``、``(?!\\w)`` —— 也就是「两头都是字就两头一起加边界，否则一个都不
    加」（同一个 if 里 and 起来），而不是第 41 轮读成的「两头各管各」。两种写法在这
    处用法里结果一样（宏名总在行首比对，前面那个 lookbehind 永远成立），改过来只是
    为了跟原文一致。
    """
    name = str(macro_name)
    pattern = re.escape(name)
    if re.match(r"^\w", name) and re.search(r"\w$", name):
        pattern = r"(?<!\w)" + pattern + r"(?!\w)"
    return re.compile(pattern, re.IGNORECASE)


def detect_call_navigation_target(block_text, pos_in_block, block_position,
                                  call_keywords=CALL_KEYWORDS,
                                  resolve_program_name=None):
    """解析 ``CALL/RUN name`` 形式的程序调用目标（原文第 27 行）。

    第 50 轮按原文常量池与名字表校正了写法（行为不变）：
      * 关键词先 ``tuple(str(词) for 词 in call_keywords)`` —— 原文第 35 行那个生成式里
        只有 ``str`` 一个名字；再用 ``map(re.escape, …)`` 接进 ``"|".join``
        （原文名字表里 ``tuple`` / ``map`` / ``escape`` / ``join`` 都在）。
      * 不给解析函数时，原文挂一个 ``lambda name: None`` 兜底（第 43 行那个 lambda，
        形参就叫 ``name``、常量只有 None），不是 ``callable()`` 判一下；照抄成 ``resolver``。
      * 命中的是名字那一组：``match.span(1)`` —— 常量里有 1 与 -1，去引号就是 ``[1:-1]``。
      * 局部变量名照原文次序：raw_name（去引号前）、target_name（解析结果）。
    """
    keywords = tuple(str(word) for word in (call_keywords or ()) if str(word))
    if not keywords:
        return None
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, keywords))
                         + r")\s+('[^']+'|[a-zA-Z0-9_]+)", re.IGNORECASE)
    resolver = resolve_program_name or (lambda name: None)
    for match in pattern.finditer(str(block_text)):
        start, end = match.span(1)
        if not (start <= pos_in_block <= end):
            continue
        raw_name = match.group(1)
        if raw_name.startswith("'") and raw_name.endswith("'"):
            raw_name = raw_name[1:-1]
        target_name = resolver(raw_name)
        return {"type": "program",
                "name": raw_name,
                "display_name": target_name or raw_name,
                "start": block_position + start,
                "end": block_position + end}
    return None


def detect_macro_navigation_target(block_text, pos_in_block, block_position,
                                   macro_items=()):
    """解析行首宏名形式的程序导航目标（原文第 60 行）。

    第 50 轮按原文名字表把写法对齐（行为不变）：
      * 候选按宏名长度从长到短排 —— 原文第 69 行那个 lambda 里正好是 ``len`` / ``str`` /
        ``get``，配常量里 ``('key', 'reverse')`` 那个键元组，即 ``reverse=True``。
      * 行首那段「行号 + 续行冒号」用 ``re.sub(前缀串, '', 正文)`` 去掉：原文名字表里
        有 ``re`` 与 ``sub``，常量里就是那条 ``^\s*(?:\d+\s*:\s*)?:?\s*``。
      * 局部变量名照原文：items / macro_item / macro_name / resolved_name / prefix。
    原文这个函数的名字表里没有 ``len``（那个 len 只在排序 lambda 里），所以它没做
    「去掉前缀后把偏移加回去」这一手；复刻的 ``indent`` 补偿标成「复刻新增」，
    为的是续行（``  : CALL X``）上高亮位置也对（推断，见 MECHANICS §28）。
    """
    items = [item for item in (macro_items or ())
             if isinstance(item, dict) and item.get("label")]
    if not items:
        return None
    items = sorted(items, key=lambda item: len(str(item.get("label"))), reverse=True)
    text = str(block_text)
    prefix = _LINE_PREFIX_SRC
    body = re.sub(prefix, "", text)
    indent = len(text) - len(body)              # 复刻新增：前缀长度（推断，见 §28）
    for macro_item in items:
        macro_name = str(macro_item.get("label"))
        resolved_name = str(macro_item.get("prog_name") or "").strip() or macro_name
        pattern = build_macro_pattern(macro_name)
        for match in pattern.finditer(body):
            start, end = match.span()
            if start > 0:                       # 宏名在行首（去掉行号之后）
                continue
            if not (start <= pos_in_block - indent <= end):
                continue
            return {"type": "program",
                    "name": resolved_name,
                    "display_name": macro_name,
                    "start": block_position + start + indent,   # 复刻新增：+ indent
                    "end": block_position + end + indent}   # 复刻新增：+ indent
    return None


def _mask_quoted_and_sections(text, section_markers, comment_markers=COMMENT_MARKERS):
    """把字符串、MESSAGE[…]、注释和整行段标记遮成等长空白（原文那条 comment_pattern）。"""
    masked = _mask_pattern(comment_markers).sub(
        lambda match: " " * len(match.group(0)), text)
    head = masked.lstrip().upper()
    for marker in section_markers or ():
        if head.startswith(str(marker).upper()):
            return " " * len(masked)
    return masked


def normalise_index(digits):
    """把编号去掉前导零：``P[007]`` 与 ``007`` 都是第 7 个点（原文 ``.lstrip("0")``）。

    原文的常量池里就是 ``'0'`` 加 ``lstrip``，两者都在第 97 行那个函数里；
    全零的数字（``P[0]``）去掉零会变成空串，复刻退回 ``"0"``（这一点是推断）。
    """
    value = str(digits).strip().lstrip("0")
    return value or "0"


def detect_navigation_target(block_text, pos_in_block, block_position,
                             comment_markers=COMMENT_MARKERS,
                             call_keywords=CALL_KEYWORDS,
                             macro_items=(),
                             section_markers=SECTION_MARKERS,
                             valid_keywords=(),
                             control_flow_keywords=CONTROL_FLOW_KEYWORDS,
                             resolve_program_name=None):
    """解析程序调用、宏调用、标签和固定编号点位的统一入口（原文第 97 行）。

    顺序照原文的解码结果：光标落在注释里直接没有目标；把字符串、注释、段标记遮掉之后，
    一条正则从左到右扫方括号——``P[n]`` 是点位，紧跟在 ``LBL[`` 后面的
    ``[n]`` 是标签，其它粘在单词后面的方括号（``DOUT[3]``）不算；都没命中才轮到
    ``CALL/RUN`` 与行首宏名（两者都算 program）。
    valid_keywords / control_flow_keywords 在原文里另有用途（判断这一行的指令认不认），
    复刻只用到 CONTROL_FLOW_KEYWORDS 里 JMP 那一条（跳过跳转语句本身，见
    NAV_LABEL_SKIP），其余照收不使用，签名保持一致。
    """
    text = str(block_text)
    if pos_in_block < 0 or pos_in_block > len(text):
        return None
    comment = find_comment_index(text, comment_markers)
    if comment >= 0 and pos_in_block >= comment:
        return None
    masked = _mask_quoted_and_sections(text, section_markers, comment_markers)

    for match in _POSITION_RE.finditer(masked):
        # 原文名字表里是 start / end 两个方法（match.start() / match.end()），不是 span
        start, end = match.start(), match.end()
        index = match.group("index")
        if index is None:
            inner = masked[start + 1:end - 1].strip()
            if not inner.isdigit():
                continue
            # 第二支「任何方括号」先看前面是不是 LBL：原文的 'LBL[' 与 -4 就落在这里。
            before = masked[:start]
            tail = before.rstrip()
            parts = tail.upper().split()
            word = parts[-1] if parts else ""
            if masked[max(0, start - 3):start + 1].upper() == _LBL_BRACKET:
                # 从那个 '[' 往回取四个字符正好是 'LBL[' —— 原文常量里的 -4 就是
                # 这么用的（'LBL[' 四个字符），标签 token 也从这里起算。
                label_start = start - 3
            elif word == _LBL_WORD:               # `LBL [3]` 这种中间带空格的写法
                label_start = len(tail) - len(_LBL_WORD)
            else:
                label_start = -1
            if label_start >= 0:
                if not (label_start <= pos_in_block <= end):
                    continue
                # 原文这个分支的字典只有四个键：BUILD_CONST_KEY_MAP 的键元组是
                # ('name', 'type', 'start', 'end') —— 没有 display_name、也没有 index。
                return {"name": normalise_index(inner),
                        "type": "label",
                        "start": block_position + label_start,
                        "end": block_position + end}
            # 方括号粘在字母/下划线/$ 后面的是数组下标（DOUT[3]），不当点位。
            # 原文这一处对一个字符调了 isalnum（co_names 里有）。
            if before and (before[-1].isalnum() or before[-1] in "_$"):
                continue
            if not (start <= pos_in_block <= end):
                continue
            return {"name": normalise_index(inner),
                    "display_name": "P[" + normalise_index(inner) + "]",
                    "type": "position",
                    "start": block_position + start,
                    "end": block_position + end}
        if not (start <= pos_in_block <= end):
            continue
        position = normalise_index(index)
        # 五个键，顺序照原文那个键元组：(name, display_name, type, start, end)
        return {"name": position,
                "display_name": "P[" + position + "]",
                "type": "position",
                "start": block_position + start,
                "end": block_position + end}

    target = detect_call_navigation_target(text, pos_in_block, block_position,
                                           call_keywords, resolve_program_name)
    if target is not None:
        return target
    return detect_macro_navigation_target(text, pos_in_block, block_position,
                                          macro_items)


def section_marker(text, markers=None):
    """这一行是不是段标记行；是就返回命中的那个标记，不是返回 None。

    原文 _sectionMarkerForLine（folding_mixin.py 第 87 行，2 个参数）只有三步：
    strip(' ')、upper()、按 SECTION_MARKERS 逐个 startswith，命中就返回那个标记
    （常量池里那一个 ' ' 就是 strip 的参数）。navigateToPosition 与
    _detectNavigationTargetImpl 都调它，复刻这边由 section_start 与编辑器共用。
    # 复刻新增
    """
    table = SECTION_MARKERS if markers is None else markers
    normalized = str(text).strip(" ").upper()
    for marker in table:
        if normalized.startswith(str(marker).upper()):
            return marker
    return None


def section_start(text, marker="/POS"):
    """「/POS」那一段从第几行开始（还没有这一行就返回 None）。

    navigateToPosition 只在 /POS 段里找点位（原文第 299 行的同一条件）。
    """
    wanted = str(marker).upper()
    for number, line in enumerate(str(text).split("\n")):
        found = section_marker(line)
        if found is not None and str(found).upper() == wanted:
            return number
    return None


def position_line_pattern(index):
    """navigateToPosition 用的那条正则（原文第 299 行，两段常量照抄）。

    原文常量池只有 '^\s*P\s*\[\s*0*' 与 '\s*(?::[^\]]*)?\]\s*(?:\{|$)' 两段，
    中间的编号是 str() → lstrip('0') → re.escape() 接进去的（名字表里正好有
    str / lstrip / escape 三个名，还有那个 '0'），编译时带 re.IGNORECASE。
    # 复刻新增：lstrip('0') 与 re.escape 这两步是第 51 轮照原文补的
    """
    digits = str(index).lstrip("0")
    return re.compile(r"^\s*P\s*\[\s*0*" + re.escape(digits)
                      + r"\s*(?::[^\]]*)?\]\s*(?:\{|$)", re.IGNORECASE)


def label_line_pattern(index):
    """navigateToLabel 用的那条正则（原文第 343 行）。

    原文只拼两段常量：'LBL\[' 与 '(:.*\]|\])'，中间夹一个 str(编号)，编译时带
    re.IGNORECASE。名字表里既没有 re.escape 也没有 lstrip，所以原文这里不转义、
    也不去前导零 —— 于是 'LBL[05]'（编号已去零，对不上）与 'LBL [5]'（中间有空格）
    在原文里都找不到。第 51 轮之前复刻自己加的 ^\s* / \s* / 0* 已按原文删掉。
    # 复刻新增
    """
    return re.compile(r"LBL\[" + str(index) + r"(:.*\]|\])", re.IGNORECASE)




# --------------------------------------------------------------------- 导航历史
# 原文 app/ui/components/editor/navigation_history.py（模块文档：编辑器位置导航历史。
# 两个类：NavigationLocation 第 8 行「一个编辑器视图的位置快照。」、
# NavigationHistory 第 26 行「单个编辑器面板的后退/前进历史。」）。
# 它同样不碰 Qt：光标位置、锚点、两个滚动条的值都由界面那边读好传进来。
NAV_HISTORY_LIMIT = 100          # 原文 __init__ 的默认 limit=100（常量池 (100)）
NAV_HISTORY_MIN_LIMIT = 2        # __init__ 里 max(2, int(limit))
NAV_LOCATION_FIELDS = ("filename", "route_key", "view_key", "cursor_position",
                       "cursor_anchor", "vertical_scroll", "horizontal_scroll")


@dataclass(frozen=True)
class NavigationLocation(object):
    """一个编辑器视图的位置快照（原文第 8 行，字段顺序照原文注解表）。

    route_key 是「哪个文件」、view_key 是「同一个文件里的哪个视图」（拆栏时
    两边看同一个文件也要分开记）；identity 把两者合起来当身份用。
    三个字段的默认值是复刻这边取的（原文只读到注解、没读到默认值），
    见 mechanics.json 里 estimated 那几行。
    """

    filename: str = ""
    route_key: str = ""
    view_key: str = ""
    cursor_position: int = 0
    cursor_anchor: int = -1
    vertical_scroll: int = 0
    horizontal_scroll: int = 0

    @property
    def identity(self):
        """文件身份和具体视图身份（原文第 20 行那句同样的意思）。"""
        return (self.route_key, self.view_key)


class NavigationHistory(object):
    """单个编辑器面板的后退/前进历史（原文第 26 行）。

    原文用 _entries（已走过的位置，从旧到新）加 _index（现在站在哪一项）。
    后退就是把 _index 往前挪一格，前进往后挪一格；新记一笔时先把 _index
    之后那些「曾经的前进方向」砍掉（_truncate_forward），再压到末尾。
    """

    def __init__(self, limit=NAV_HISTORY_LIMIT):
        self.limit = max(NAV_HISTORY_MIN_LIMIT, int(limit))
        self._entries = []       # 原文 __init__ 第 29 行
        self._index = -1

    @property
    def entries(self):
        return tuple(self._entries)

    @property
    def current(self):
        """现在站着的那一项，没有则 None（原文第 38 行）。"""
        if 0 <= self._index < len(self._entries):
            return self._entries[self._index]
        return None

    def find_index(self, location):
        """查找位置所属的历史项，优先精确匹配光标状态（原文第 44 行）。"""
        if location is None:
            return -1
        for index in range(len(self._entries)):
            entry = self._entries[index]
            if entry.identity != location.identity:
                continue
            if (entry.cursor_position == location.cursor_position
                    and entry.cursor_anchor == location.cursor_anchor):
                return index
        for index in range(len(self._entries)):
            if self._entries[index].identity == location.identity:
                return index
        return -1

    def select(self, location):
        """将当前索引定位到指定位置，找不到时返回 False（原文第 59 行）。"""
        index = self.find_index(location)
        if index < 0:
            return False
        self._index = index
        return True

    @property
    def can_go_back(self):
        return self._index > 0

    @property
    def can_go_forward(self):
        return 0 <= self._index < len(self._entries) - 1

    def clear(self):
        self._entries.clear()
        self._index = -1

    def _trim(self):
        """超出上限时从最旧的一头丢，并把索引跟着挪（原文第 80 行）。"""
        overflow = len(self._entries) - self.limit
        if overflow <= 0:
            return
        del self._entries[:overflow]
        self._index = max(0, self._index - overflow)

    def _truncate_forward(self):
        """记新的一笔前，砍掉索引之后的那些（原文第 88 行）。"""
        if self._index < 0:
            return
        del self._entries[self._index + 1:]

    def prepare_source(self, location):
        """同步导航发起前的当前位置，不重复制造同一文件的历史项（原文第 92 行）。"""
        if location is None:
            return
        current = self.current
        if current is None:
            self._entries.append(location)
            self._index = len(self._entries) - 1
            return
        if current.identity != location.identity:
            self._truncate_forward()
            self._entries.append(location)
            self._index = len(self._entries) - 1
            self._trim()
            return
        # 同一个文件：只把这一项的落点改成新的，不多记一笔
        self._entries[self._index] = location

    def push_target(self, location):
        """提交一次成功到达的目标位置（原文第 112 行）。"""
        if location is None:
            return
        self._truncate_forward()
        self._entries.append(location)
        self._index = len(self._entries) - 1
        self._trim()

    def step_back(self):
        """往旧的一头挪一格并返回它，到头了返回 None（原文第 126 行）。"""
        if not self.can_go_back:
            return None
        self._index -= 1
        return self.current

    def step_forward(self):
        """往新的一头挪一格并返回它，到头了返回 None（原文第 132 行）。"""
        if not self.can_go_forward:
            return None
        self._index += 1
        return self.current

    # # 复刻新增：原文靠 clearNavigationHistory 整条清空，这里多一个只丢某个文件的
    def drop_route_key(self, route_key):
        """标签页关掉后把它那几笔历史拿掉，索引跟着收进剩下的范围。"""
        keep = [entry for entry in self._entries if entry.route_key != route_key]
        if len(keep) == len(self._entries):
            return False
        self._entries[:] = keep
        if not self._entries:
            self._index = -1
        elif self._index >= len(self._entries):
            self._index = len(self._entries) - 1
        return True


def clamp_position(value, length):
    """把历史里的光标位置夹进文档长度（原文 _restoreNavigationLocation:201）。"""
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = 0
    return max(0, min(value, max(0, int(length))))


# # 复刻新增：下面两个函数出自原文另一个模块 app/ui/editor_parts/completion_context.py
# （模块里只有三样东西：_TOKEN_SEPARATOR_RE、text_under_cursor、completion_context，
# 文档串「代码编辑器补全上下文解析，不依赖 Qt。」）。它的正则、常量与返回值都逐字照抄。
# 这条式子找「最后一个分隔符」，分隔符之后剩下的就是正在敲的那个词；下划线、点号、
# 短横线、冒号不算分隔符，所以 PR[1].X、D1.5、R_
# 这类写法会整段留在词里。原文头一条正反两半的方括号写法略有出入（后半多排除了
# 一个 '['），照抄不改 —— 改了就与原文的光标行为不同。
_TOKEN_SEPARATOR_RE = re.compile(
    r"[\s\(\)\[\]\{\}=,;+\*/](?=[^[\s\(\)\[\]\{\}=,;+\*/]*$)")


def text_under_cursor(block_text, position):
    """光标左边正在敲的那个词（原文 text_under_cursor，第 12 行）。

    原文文档串：「提取一行文本中光标左侧的补全 token。下划线、点号、短横线和冒号
    会保留在 token 内，保持 FANUC 扩展指令的兼容性。」
    """
    left_text = str(block_text)[:max(0, int(position))]
    if not left_text:
        return ""
    match = _TOKEN_SEPARATOR_RE.search(left_text)
    if match is None:
        return left_text
    return left_text[match.end():]


def completion_context(text_before, call_keywords=CALL_KEYWORDS):
    """光标前这段文字是不是落在 CALL / 之类指令后面，返回三样东西（原文第 24 行）。

    原文文档串：「解析 CALL/RUN 上下文，返回 ``(原始前缀, 模型前缀, 是否调用上下文)``。」
    · 原始前缀：光标左边那个词原样，带引号就留着引号；
    · 模型前缀：把开头的单引号去掉，拿去过滤补全项（原文的 model_prefix）；
    · 是否调用上下文：原文的 is_call_context，弹框据此换用程序名那张模型。

    判据逐字照抄：整条式子钉在末尾（$），所以只要分隔符/括号一出现就不再算 CALL 后面；
    指令与名字之间必须有空白，名字只能是字母数字下划线，或者一段单引号里的字。
    """
    before = str(text_before)
    prefix = text_under_cursor(before, len(before))
    keywords = [str(word) for word in (call_keywords or ()) if str(word)]
    if not keywords:
        return prefix, prefix, False
    # 长的关键词排前面，免得 MONITOR END 先被 MONITOR 吃掉（原文放进 set，无固定顺序）
    pattern = re.compile(
        r"(?i)\b(?:" + "|".join(re.escape(word) for word in keywords)
        + r")\s+('[^']*|[a-zA-Z0-9_]*)$")
    match = pattern.search(before)
    if match is None:
        return prefix, prefix, False
    raw_prefix = match.group(1)
    model_prefix = raw_prefix[1:] if raw_prefix.startswith("'") else raw_prefix
    return raw_prefix, model_prefix, True


# ------------------------------------------- 转至定义：打开哪一份、找不到时说什么
# 以下全部出自原文 app/ui/editor_parts/mixins/navigation_mixin.py 的两个函数：
#   navigateToProgram            第 483 行  提示文案与停留时间
#   _isRemotePcProgramTarget     第 220 行  「这是不是远程 PC/KAREL 程序」
# 文案是常量池里逐字读出来的（_study/tmp47/_z2400.txt），一个标点都没改。
NAV_TITLE_INFO = titletexts.TITLE_INFO
NAV_TITLE_JUMPED = "跳转成功"
NAV_TITLE_CANNOT = "无法跳转"
NAV_TITLE_MISSING = "程序不存在"
NAV_TITLE_ERROR = "导航错误"
NAV_CURRENT_SUFFIX = " 是当前程序，无需再次打开。"    # 前面接 '程序 ' + 名字
NAV_OPENED_PREFIX = "已打开程序: "
NAV_LOCAL_MISS_PREFIX = "在本地目录未找到程序: "
NAV_NO_MAIN_WINDOW = "导航失败: 未找到主窗口"
NAV_NOT_CONNECTED = "导航失败: 未连接设备"
NAV_PC_TARGET = "PC/KAREL程序不可转至定义，该程序无法打开。"
NAV_REMOTE_MISS_PREFIX = "未找到远程程序: "
NAV_REMOTE_MISS_HINT = " (请确认文件已同步)"
NAV_ERROR_PREFIX = "导航错误: "
# 停留时间也是常量池里的四个数字。前三个紧跟在各自那句文案后面，配得比较实在；
# 「程序不存在」那条后面没有跟着数字，复刻沿用 2000（estimated）。
NAV_MS_CURRENT = 2000
NAV_MS_JUMPED = 1500
NAV_MS_PC = 2500
NAV_MS_ERROR = 3000
NAV_MS_MISSING = 2000
# 原文把资源树子项的显示文字按这个切开再比名字（常量池里的 '  ['）：
# PC Programs 节点里的条目显示成「某某.LS  [PC]」这种带后缀的样子。
REMOTE_PC_DISPLAY_SPLIT = "  ["
# 转至定义那个 open_mode（原文 navigateToProgram 的第三个形参）第 54 轮才核全：
# navigateToProgram 自己确实只是把它转手（它的常量池里一个模式字面量都没有），可是
# 内层 open_target_file 会调 _getDefinitionTargetManager(self, main_window, editor_page,
# open_mode)（navigation_mixin.py 第 176 行）去挑目标面板，那儿的常量池里正好是这六个
# 字面量：'current' / 'other_pane' / 'split_right' / 'right' / 'split_bottom' / 'bottom'
# —— 也就是四支模式，后两支各带一个短别名。所以模式是用来选面板的，不是「三支开关」，
# 也不是没用。另外 'current' 还被比了第二次：open_target_file 把 `open_mode == 'current'`
# 当 set_current 交给 EditorWorkspace.moveTabBetweenManagers（第 595 行第三个位置参数
# 就叫 set_current；onFileClicked 的形参里没有它，所以它不归打开那一步）。
NAV_OPEN_MODE_CURRENT = "current"
NAV_OPEN_MODE_OTHER = "other_pane"
NAV_OPEN_MODES = ("current", "split_right", "split_bottom", "other_pane")
# 原文那六个字面量里的两个短别名（在常量池里就紧跟在 split_right / split_bottom 后面）：
NAV_OPEN_MODE_ALIASES = {"right": "split_right", "bottom": "split_bottom"}
# 远程那一支的成功提示不是当场弹的：QTimer.singleShot(200, lambda: InfoBar.success(...))，
# 也就是「去机器人上把程序取回来」之后再过 200 毫秒才报「跳转成功」；本地那一支是当场弹。
# 两边文案与停留时间一样（跳转成功 / 已打开程序: X / 1500）。
NAV_MS_REMOTE_TOAST = 200


def normalise_open_mode(open_mode):
    """模式归一：两个短别名换成正式名，空值和认不出的都当 'current'。"""
    text = str(open_mode or "").strip()
    text = NAV_OPEN_MODE_ALIASES.get(text, text)
    return text if text in NAV_OPEN_MODES else NAV_OPEN_MODE_CURRENT


def open_mode_target_pane(open_mode):
    """模式 → 目标面板：'current' 就是当前这块，其余三支都是「另一块」。

    原文 _getDefinitionTargetManager 就是这条判断：'current' 直接 getActiveManager()，
    另外三支先去 hasSplit()/getOtherManager()，没有分屏就 ensureSplit() 建出来。
    """
    if normalise_open_mode(open_mode) == NAV_OPEN_MODE_CURRENT:
        return NAV_OPEN_MODE_CURRENT
    return "other"


# ── 拆分（第 55 轮，# 复刻新增）────────────────────────────────────────────
# 原文 app/ui/components/editor/editor_workspace.py 把编辑区做成「一块 + 可拆第二块」：
# 拆开是 QSplitter，方向只有右 / 下两种；_buildSplitLayout 常量池里那串短名字就是这对
# 方向（openDefinitionInOtherPane 里那句 `if preferred_direction not in ('right', 'bottom')`
# 用的也是它们）。没拆的时候 split_mode 是 removeSplit 里写的 'none'。
SPLIT_MODE_NONE = "none"
SPLIT_MODE_RIGHT = "right"
SPLIT_MODE_BOTTOM = "bottom"
SPLIT_DIRECTIONS = (SPLIT_MODE_RIGHT, SPLIT_MODE_BOTTOM)

# _buildSplitLayout 常量池里的三个数：第二块最小宽 240、手柄宽 1、方向元组的长度 2。
SPLIT_SECONDARY_MIN_WIDTH = 240
SPLIT_HANDLE_WIDTH = 6
# _applyDefaultSplitSizes 常量池：横向总宽至少 800、纵向总高至少 600、第二块默认 280。
# 「280 是第二块的大小」这一层是推出来的（原文只留下这三个数，看不出哪个配哪个），
# 所以 mechanics.json 里那条按规矩标了 estimated。
SPLIT_MIN_TOTAL_WIDTH = 800
SPLIT_MIN_TOTAL_HEIGHT = 600
SPLIT_SECONDARY_SIZE = 280


def split_direction_for_mode(open_mode):
    """模式 → 拆分方向：'split_right' / 'right' 是 right，'split_bottom' / 'bottom' 是 bottom。"""
    mode = normalise_open_mode(open_mode)
    if mode == "split_right":
        return SPLIT_MODE_RIGHT
    if mode == "split_bottom":
        return SPLIT_MODE_BOTTOM
    return None


def normalise_split_direction(direction):
    """方向归一：认不出的都当 right（原文 openDefinitionInOtherPane 的默认值也是 'right'）。"""
    text = str(direction or "").strip()
    return text if text in SPLIT_DIRECTIONS else SPLIT_MODE_RIGHT


def split_default_sizes(direction, total_width, total_height):
    """默认的 [第一块, 第二块] 尺寸（原文 _applyDefaultSplitSizes 的三个常量）。

    横向用宽度、纵向用高度；总量不到 800 / 600 时按那两条下限算，第二块固定 280，
    剩下的都给第一块，并且第一块不会小于 0。
    """
    if normalise_split_direction(direction) == SPLIT_MODE_BOTTOM:
        total = max(int(total_height or 0), SPLIT_MIN_TOTAL_HEIGHT)
    else:
        total = max(int(total_width or 0), SPLIT_MIN_TOTAL_WIDTH)
    second = min(SPLIT_SECONDARY_SIZE, total)
    return [max(total - second, 0), second]


# ── 记住「下次开在哪块面板」＋资源管理器的四项面板动作（第 56 轮，# 复刻新增）──
# 原文 editor_workspace.EditorWorkspace 里有一张 route_key → manager 的表：
# _rememberPreferredOpenTarget（第 311 行）记一笔，preferOpenInManager 让外面（转至
# 定义第 503 行、资源管理器第 199 行）显式指定，打开文件前用 _consumePreferredOpenTarget
# 取一次——取出来就删，所以只影响「下一次」，不是长期绑定。

# 资源管理器右键里那四项（file_explorer.py:612 _addPaneActions 的常量池）：
# 向右拆分 / 向下拆分 / 在拆分面板中打开 / 移动到另一面板。
# 前两项带方向，后两项没有方向（「在拆分面板中打开」在原文里也发的是
# moveFileToOtherPaneRequested 这个信号，所以复刻也合成一条路）。
EXPLORER_PANE_ACTION_SPLIT_RIGHT = "split_right"
EXPLORER_PANE_ACTION_SPLIT_DOWN = "split_down"
EXPLORER_PANE_ACTION_OPEN_IN_SPLIT = "open_in_split"
EXPLORER_PANE_ACTION_MOVE_OTHER = "move_other"
EXPLORER_PANE_ACTIONS = (EXPLORER_PANE_ACTION_SPLIT_RIGHT,
                         EXPLORER_PANE_ACTION_SPLIT_DOWN,
                         EXPLORER_PANE_ACTION_OPEN_IN_SPLIT,
                         EXPLORER_PANE_ACTION_MOVE_OTHER)
EXPLORER_PANE_LABELS = {
    EXPLORER_PANE_ACTION_SPLIT_RIGHT: "向右拆分",
    EXPLORER_PANE_ACTION_SPLIT_DOWN: "向下拆分",
    EXPLORER_PANE_ACTION_OPEN_IN_SPLIT: "在拆分面板中打开",
    EXPLORER_PANE_ACTION_MOVE_OTHER: "移动到另一面板",
}
# 哪两项带方向，各配哪个拆分方向
PANE_ACTION_DIRECTIONS = {
    EXPLORER_PANE_ACTION_SPLIT_RIGHT: SPLIT_MODE_RIGHT,
    EXPLORER_PANE_ACTION_SPLIT_DOWN: SPLIT_MODE_BOTTOM,
}

# 资源管理器这几项不满足条件时那几条 InfoBar（mainwindow_file_action.py 第 210 / 267 行
# 的常量池，一行标题一句正文）。
EXPLORER_SPLIT_BLOCKED_TITLE = "当前不可拆分"
EXPLORER_SPLIT_BLOCKED_BODY = "该程序当前不满足标签拆分条件。"
EXPLORER_SPLIT_ALREADY_TITLE = "当前已经处于拆分模式。"
EXPLORER_SPLIT_NO_PROGRAM_BODY = "请先打开一个程序后再从资源管理器发起拆分。"
EXPLORER_MOVE_BLOCKED_TITLE = "当前不可移动"
EXPLORER_MOVE_BLOCKED_BODY = "该程序当前不满足移动到另一面板条件。"
EXPLORER_MOVE_NEEDS_SPLIT_BODY = "请先创建另一编辑面板后再打开到另一面板。"
# 这几条 InfoBar 原文给的是 1800 毫秒
EXPLORER_PANE_INFO_MS = 1800


def normalise_pane_action(action):
    """动作键归一：认不出的给空串（四支之外的键一律不认）。"""
    text = str(action or "").strip()
    return text if text in EXPLORER_PANE_ACTIONS else ""


def pane_action_direction(action):
    """带方向的两项各自的拆分方向；其余两项给 None。"""
    return PANE_ACTION_DIRECTIONS.get(normalise_pane_action(action))


def pane_action_label(action):
    """动作键 → 菜单上那四个字里的一个；不认得的给空串。"""
    return EXPLORER_PANE_LABELS.get(normalise_pane_action(action), "")


def pane_action_enabled(action, has_split, other_pane, can_split, can_move):
    """这一项现在亮不亮（原文 _paneActionsForItem 第 568 行的判断）。

    原文这一段的常量池（按源码顺序）是：``'isFileOpenAnywhere'``、``'hasSplit'``、
    ``'split_right'``、``'split_down'``、``'canSplitFromRouteKey'``、
    ``'canMoveToOtherPane'``、``'move_other'``、``'getActiveManager'``、
    ``'getOtherManager'``、``'open_in_split'`` —— 两个拆分项问 canSplitFromRouteKey，
    ``move_other`` 问 canMoveToOtherPane，``open_in_split`` 问的是「有没有另一块」
    （getOtherManager(getActiveManager())），所以它比 move_other 松：程序没开着也能点。

    一条是推出来的（mechanics.json 里标了 estimated）：canSplitFromRouteKey 对「还没
    打开的程序」算不算能拆，字节码里看不出来——复刻按「没打开的程序也能拆出一块再开进
    去」处理，否则从资源管理器根本没法把一个没打开的程序放进第二块。
    """
    action = normalise_pane_action(action)
    if action in PANE_ACTION_DIRECTIONS:
        return bool(can_split)
    if action == EXPLORER_PANE_ACTION_OPEN_IN_SPLIT:
        return bool(has_split) and bool(other_pane)
    if action == EXPLORER_PANE_ACTION_MOVE_OTHER:
        # 原文这一项要 canMoveToOtherPane（有另一块、而且这个标签开着）；「还没拆」那条
        # 提示（请先创建另一编辑面板后再打开到另一面板。）是点下去之后处理函数弹的。
        return bool(can_move)
    return False


def explorer_route_key(filename, file_type, full_path):
    """资源项在偏好表里的键：就是编辑区那条 route_key。

    编辑区的 _route_key 取「文件的完整路径，没有路径就取名字」，所以本地文件给完整
    路径、远程程序给名字（原文 _routeKeyForExplorerFile 第 188 行按 TYPE_LOCAL /
    TYPE_REMOTE 两种拼法，拼出来的同样是这两样）。
    """
    if str(file_type or "") == "remote":
        return str(filename or full_path or "").strip()
    return str(full_path or filename or "").strip()


def program_stem(name):
    """程序名的「去掉后缀」那半：``A1.LS`` → ``A1``（原文用 os.path.splitext）。"""
    return os.path.splitext(str(name or "").strip())[0]


def remote_pc_display_name(display_text):
    """资源树子项的显示文字去掉「  [PC]」那种尾巴（原文那个 split 的用法）。"""
    return str(display_text or "").split(REMOTE_PC_DISPLAY_SPLIT)[0].strip()


def is_remote_pc_program_target(program_name, pc_program_names):
    """这个名字是不是远程 PC/KAREL 程序（原文第 220 行的判断）。

    原文把候选名字逐个比较：先 ``os.path.splitext`` 去掉后缀，再 ``casefold`` 忽略
    大小写，与目标程序名（同样处理后）相等就算命中。候选来自两处：资源树 PC Programs
    节点里的子项，以及编辑器缓存的 PC 程序名单。
    """
    key = program_stem(program_name).casefold()
    if not key:
        return False
    for stored in pc_program_names or ():
        stored_name = remote_pc_display_name(stored)
        if stored_name and program_stem(stored_name).casefold() == key:
            return True
    return False


def match_remote_program_name(program_name, remote_program_names):
    """在远程程序名单里找这个名字，返回名单里那条**原样**的文件名（没找到返回 None）。

    原文是在资源树的远程程序节点上逐个比：显示文字先按 '  [' 切掉后缀，再
    ``splitext`` + ``casefold`` 比；命中之后用它自己的文件名去开，所以后缀
    （.LS / .TP）是控制器上那个真实写法，不是现拼的。
    """
    key = program_stem(program_name).casefold()
    if not key:
        return None
    for stored in remote_program_names or ():
        stored_name = remote_pc_display_name(stored)
        if stored_name and program_stem(stored_name).casefold() == key:
            return stored_name
    return None
