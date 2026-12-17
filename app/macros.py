# -*- coding: utf-8 -*-
"""宏指令表：宏名 → 它对应的程序名，跳定义时用来认行首宏名。

原文这一套住在 app/core/completion.py 的 CompletionManager 里，同一个类管着指令
补全和宏条目；复刻把两半放在两处但接了起来：本模块管宏表，completion_items.py
把语法库条目与宏条目接成一张补全表（原文 get_all_items 第 297 行 = ITEMS + MACROS），
editor.py 的下拉框照原文一张两列画（左 label、右灰色 desc）。字段与行号都照原文：

    MACROS        原文 set_macros 填的列表，每项 {label, desc, insert, type,
                  prog_name}（原文第 155 行 set_macros 的字典键元组，逐个照抄）
    set_macros    动态设置宏指令补全项（原文第 155 行）
    get_macro_names         当前已加载的宏名称列表（原文第 185 行）
    get_macro_program_name  宏名 → 程序名，认不出返回 None（原文第 190 行）

宏列表是机器人给的：原文 app/ui/main_window_parts/mainwindow_sync.py 第 126 行
onMacrosFetched（处理宏指令更新）收到列表后调用 set_macros；那份列表由
app/core/controllers/sync_controller.py 第 28 行 ProgramInfoFetcher 取来，数据本身是
app/core/fanuc/program_operations.py 第 236 行 get_all_macro_program 从控制器 Web
服务的 /MD/SYSMACRO.VA 变量文本里正则抓的。复刻照同一条路补齐（mainwindow.py
refresh_macro_table → apply_macros，见 MECHANICS §21），所以同步过之后下拉框里
就会出现「宏 (程序名)」这些行。
"""
MACRO_DESC_OPEN = "宏 ("        # 原文 set_macros 常量池 '宏 ('
MACRO_DESC_CLOSE = ")"          # 原文 set_macros 常量池 ')'
MACRO_DESC_ONLY = "宏"          # 原文 set_macros 常量池 '宏'（没有程序名时的 desc，推断）
MACRO_TYPE = "macro"            # 原文 set_macros 常量池 'macro'

MACROS = []              # 原文 CompletionManager.MACROS
MACRO_KEYWORDS = set()   # 原文 set_macros 里 KEYWORDS.add(宏名) 那一步


def set_macros(macro_list):
    """' 动态设置宏指令补全项 ' —— 原文第 155 行（类方法，cls 是第一参数）。

    每一项是 (宏名, 程序名) 这样的两元组/列表，长度不足 2 或不是元组/列表的跳过。
    宏名用 str.upper() 转大写；desc 写成「宏 (程序名)」，程序名为空时只写「宏」。
    insert 就是宏名。返回收下的条数（复刻新增的返回值，原文返回 None）。
    """
    global MACROS
    MACROS = []                                  # 原文先清空再一条条 append
    for macro_data in macro_list or ():
        if not isinstance(macro_data, (tuple, list)) or len(macro_data) < 2:
            continue
        macro_name = str(macro_data[0]).upper()
        prog_name = str(macro_data[1])
        insert_text = macro_name
        desc = (MACRO_DESC_OPEN + prog_name + MACRO_DESC_CLOSE) if prog_name \
            else MACRO_DESC_ONLY
        MACROS.append({"label": macro_name,
                       "desc": desc,
                       "insert": insert_text,
                       "type": MACRO_TYPE,
                       "prog_name": prog_name})
        MACRO_KEYWORDS.add(macro_name)           # 原文只 add，不清旧条目，照抄
    return len(MACROS)


def macro_items():
    """当前宏表的一份拷贝（原文各处直接读 CompletionManager.MACROS）。"""
    return list(MACROS)


def get_macro_names():
    """'获取当前已加载的宏名称列表。' —— 原文第 185 行，取每一项的 label。"""
    return [item.get("label") for item in MACROS if isinstance(item, dict)]


def get_macro_program_name(macro_name):
    """'根据宏名称获取对应的 PROG_NAME。' —— 原文第 190 行。

    两边都过 str().casefold() 再比，所以大小写不敏感；原文这里不 strip 空白，照抄。
    宏表空、名字为空或认不出，都返回 None。
    """
    target = str(macro_name or "").casefold()
    if not target:
        return None
    for item in MACROS:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "").casefold()
        if label == target:
            return item.get("prog_name")
    return None


def clear_macros():
    """把宏表清空（复刻新增：自测和设备切换用，原文换设备时整表重设）。"""
    global MACROS
    MACROS = []
    MACRO_KEYWORDS.clear()
