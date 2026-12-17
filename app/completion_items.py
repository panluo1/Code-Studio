# -*- coding: utf-8 -*-
"""补全下拉框的「行数据」：一行 = 左边 label + 右边灰色 desc（全部不依赖 Qt）。

原程序这一套在 `app/core/completion.py` 的 `CompletionManager` 里（模块在此前几轮
已 dump 出名字表与常量池）：`ITEMS` 是语法库条目，`MACROS` 是宏条目，两边的键元组
是 (`label`, `desc`, `insert`, `type`, ...)，宏条目多一个 `prog_name`。第 297 行的
`get_all_items` 名字表就是 (`ITEMS`, `load_syntax`, `MACROS`)——**把宏条目接在语法库
条目后面**返回给补全用。所以：

    all_rows()  =  语法库行  +  宏行          （宏行在后，与原文 get_all_items 同序）

下拉框怎么画在 `app/ui/editor_parts/completer_delegate.py`（第 4 行 CompleterDelegate，
paint 第 12 行、sizeHint 第 86 行）：DisplayRole 是左边那串 label，UserRole 里是条目
字典、右对齐画的 `desc`，放不下就 ElideRight；行高按字体高度加一点，宽度按两段文字
加一点。这个模块只算数据和数值，画的部分在 editor.py。
"""
import macros
import syntax_data

# 补全候选行的背景、指令和说明颜色。
COMPLETER_COLORS = {
    "dark": {
        "selected": {"bg": "#515457", "label": "#ffffff", "desc": "#cccccc"},
        "normal": {"bg": "#46484A", "label": "#ffffff", "desc": "#cccccc"},
    },
    "light": {
        "selected": {"bg": "#C0C0C0", "label": "#000000", "desc": "#666666"},
        "normal": {"bg": "#E0E0E0", "label": "#000000", "desc": "#808080"},
    },
}

ROW_PADDING_H = 8
DESC_GAP = 18
SYNTAX_TYPE = "syntax"


def catalogue_rows(catalogue):
    rules = syntax_data.COMPLETION_RULES if catalogue is syntax_data.CATALOGUE else ()
    rows = []
    for i, (head, _category, desc, insert) in enumerate(catalogue):
        rule = rules[i] if i < len(rules) else {}
        rows.append(dict(rule, label=head, desc=desc, insert=insert,
                         type=rule.get("type", SYNTAX_TYPE)))
    return rows


def priority(row):
    try:
        return max(0, int(row.get("priority", 0)))
    except (ValueError, TypeError, OverflowError):
        return 0


def macro_rows(macro_items):
    """宏行：label 是宏名（已大写），desc 是「宏 (程序名)」，insert 是宏名。

    宏表由 `macros.set_macros` 填（原文 CompletionManager.set_macros 第 155 行），
    desc 由 '宏 (' + 程序名 + ')' 拼成；没有程序名时只写「宏」。这条 desc 就是
    下拉框右边那行灰字（原文 completer_delegate.py:12 取的是条目里的 'desc'）。
    """
    rows = []
    for item in macro_items or ():
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "")
        if not label:
            continue
        prog_name = str(item.get("prog_name") or "")
        desc = str(item.get("desc") or "")
        if not desc:
            desc = (macros.MACRO_DESC_OPEN + prog_name + macros.MACRO_DESC_CLOSE) \
                if prog_name else macros.MACRO_DESC_ONLY
        rows.append({"label": label, "desc": desc,
                     "insert": str(item.get("insert") or label),
                     "type": str(item.get("type") or macros.MACRO_TYPE),
                     "prog_name": prog_name})
    return rows


def all_rows(catalogue, macro_items):
    """补全下拉框的全部行：语法库在前、宏在后（原文 get_all_items 第 297 行）。"""
    return catalogue_rows(catalogue) + macro_rows(macro_items)


# 原文 CompletionMixin.updateProgramList（app/ui/editor_parts/mixins/completion_mixin.py
# 第 319 行的代码对象）常量池里的三个字面量，逐字照抄：TP 子程序、KAREL 程序、宏条目
SUBPROGRAM_DESC = "子程序"
KAREL_DESC = "KAREL程序"
MACRO_LABEL_OPEN = "宏程序 ("
MACRO_LABEL_CLOSE = ")"
MACRO_LABEL_ONLY = "宏程序"
PROGRAM_TYPE = "program"


def entry_name(item):
    """一条程序名的名字：字符串直接用，字典取 name / label / prog_name，序列取第一项。

    认不出来返回空串（原文那些 isinstance(..., (tuple, list)) 的判断就是这个意思）。
    """
    if isinstance(item, dict):
        for key in ("name", "label", "prog_name"):
            value = item.get(key)
            if value:
                return str(value).strip()
        return ""
    if isinstance(item, (list, tuple)):
        return str(item[0]).strip() if item else ""
    return str(item or "").strip()


def program_rows(programs, pc_programs, macro_items):
    """CALL / RUN targets are program names, including the programs behind macros."""
    rows = []
    seen = set()

    def add(label, desc, insert_text):
        text_label = str(label or "").strip()
        key = text_label.casefold()
        if not text_label or key in seen:
            return
        seen.add(key)
        rows.append({"label": text_label, "desc": desc,
                     "insert": insert_text, "type": PROGRAM_TYPE})

    for program in programs or ():
        name = entry_name(program)
        add(name, SUBPROGRAM_DESC, name)
    for program in pc_programs or ():
        name = entry_name(program)
        add(name, KAREL_DESC, name)
    for item in macro_items or ():
        if isinstance(item, dict):
            name = str(item.get("label") or "").strip()
            program = str(item.get("prog_name") or "").strip()
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            name, program = str(item[0] or "").strip(), str(item[1] or "").strip()
        else:
            continue
        desc = MACRO_LABEL_OPEN + name + MACRO_LABEL_CLOSE if name else MACRO_LABEL_ONLY
        add(program, desc, program)
    return rows


def row_height(font_height):
    return int(font_height) + 10


def row_width(label_width, desc_width):
    return int(label_width) + int(desc_width) + 56


def colours(dark, selected):
    """某一行的三个颜色；浅色普通行返回空串表示不着色。"""
    return COMPLETER_COLORS["dark" if dark else "light"][
        "selected" if selected else "normal"]
