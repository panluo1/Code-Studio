"""Instruction catalogue plus the token patterns used for colouring and checking.

Patterns are the original's own (config/fanuc_highlight.json).  The catalogue holds
the instruction set the editor completes and the checker recognises; the Chinese
category names are the ones the original shows in its syntax panel
(app/ui/syntax_rule_data.py).
"""

import re

# config/fanuc_highlight.json -> patterns
PATTERNS = {
    "comment": re.compile(r"!.*|--.*|//.*"),
    "directive": re.compile(r"^/(PROG|ATTR|APPL|MN|POS|END)\b(.*)$"),
    "attribute": re.compile(
        r"^(OWNER|COMMENT|PROG_SIZE|CREATE|MODIFIED|FILE_NAME|VERSION|LINE_COUNT|"
        r"MEMORY_SIZE|PROTECT|TCD|STACK_SIZE|TASK_PRIORITY|TIME_SLICE|BUSY_LAMP_OFF|"
        r"ABORT_REQUEST|PAUSE_REQUEST|DEFAULT_GROUP|CONTROL_CODE)\s*=.*;"
    ),
    "string": re.compile(r"\".*\"|'.*'"),
    "number": re.compile(r"-?\b\d+(\.\d*)?([eE][+-]?\d+)?"),
    "position": re.compile(r"\bP\[[^\]]*\]|\bGP\d+:|\b(UF|UT|CONFIG|X|Y|Z|W|P|R)\b|\b[JE]\d+"),
    "sysvar": re.compile(r"\$[a-zA-Z0-9_]*"),
    "register": re.compile(
        r"\b(R|PR|SR|F|M|DI|DO|RI|RO|GI|GO|AI|AO|SI|SO|UI|UO|FLG|TIMER|UFRAME|UTOOL|"
        r"PAYLOAD|UALM|LBL)\s*(\[[^\]]*\])?"
    ),
    "flow": re.compile(r"\b(IF|THEN|ELSE|ENDIF|SELECT|OTHERWISE|ENDSELECT|FOR|TO|DOWNTO|"
                       r"STEP|ENDFOR|WHILE|ENDWHILE|WAIT|CALL|RUN|JMP|LBL|PAUSE|ABORT|"
                       r"END|RETURN|UALM|MESSAGE)\b"),
}

CATEGORIES = ["动作指令", "程序逻辑", "IO 信号", "寄存器与数据", "修饰符", "辅助与注释", "其他指令"]

# head, category, Chinese description, insert text
CATALOGUE = [
    # 动作指令
    ("J", "动作指令", "关节运动", "J P[1] 100% FINE"),
    ("L", "动作指令", "直线运动", "L P[1] 1000mm/sec CNT100"),
    ("C", "动作指令", "圆弧运动", "C P[1]\n  P[2] 500mm/sec CNT50"),
    ("A", "动作指令", "关节圆弧运动", "A P[1] 500mm/sec FINE"),
    ("JPR", "动作指令", "关节运动（位置寄存器）", "J PR[1] 100% FINE"),
    ("CPR", "动作指令", "圆弧运动（位置寄存器）", "C PR[1]\n  PR[2] 500mm/sec CNT50"),
    ("ORIENT", "动作指令", "姿态调整", "ORIENT W=0.000 P=0.000 R=0.000"),
    ("MOVE", "动作指令", "运动指令", "MOVE"),
    ("SKIP", "动作指令", "条件停止运动", "SKIP CONDITION DI[1]=ON"),
    # 程序逻辑
    ("IF", "程序逻辑", "条件判断", "IF R[1]=1, JMP LBL[1]"),
    ("THEN", "程序逻辑", "条件开始", "THEN"),
    ("ELSE", "程序逻辑", "否则分支", "ELSE"),
    ("ENDIF", "程序逻辑", "条件结束", "ENDIF"),
    ("SELECT", "程序逻辑", "多重分支", "SELECT R[1]=1,JMP LBL[1]\n  =2,JMP LBL[2]\n  ELSE,JMP LBL[9]"),
    ("ENDSELECT", "程序逻辑", "多重分支结束", "ENDSELECT"),
    ("OTHERWISE", "程序逻辑", "其它情况", "OTHERWISE"),
    ("FOR", "程序逻辑", "循环", "FOR R[1]=1 TO 10"),
    ("ENDFOR", "程序逻辑", "循环结束", "ENDFOR"),
    ("WAIT", "程序逻辑", "等待条件", "WAIT DI[1]=ON"),
    ("CALL", "程序逻辑", "调用程序", "CALL PROG1"),
    ("RUN", "程序逻辑", "运行程序", "RUN PROG1"),
    ("LBL", "程序逻辑", "标签", "LBL[1]"),
    ("JMP", "程序逻辑", "跳转", "JMP LBL[1]"),
    ("PAUSE", "程序逻辑", "暂停", "PAUSE"),
    ("ABORT", "程序逻辑", "中止", "ABORT"),
    ("END", "程序逻辑", "程序结束", "END"),
    ("RETURN", "程序逻辑", "返回", "RETURN"),
    ("UALM", "程序逻辑", "用户报警", 'UALM[1]'),
    ("MESSAGE", "程序逻辑", "提示信息", 'MESSAGE "..."'),
    # IO 信号
    ("DO", "IO 信号", "数字输出", "DO[]=ON"),
    ("RO", "IO 信号", "机器人数字输出", "RO[]=ON"),
    ("AO", "IO 信号", "模拟输出", "AO[]=0"),
    ("GO", "IO 信号", "组输出", "GO[]=0"),
    ("SO", "IO 信号", "串行输出", "SO[]=ON"),
    ("WO", "IO 信号", "焊接输出", "WO[]=ON"),
    ("UO", "IO 信号", "用户输出", "UO[]=ON"),
    ("RDO", "IO 信号", "机器人数字输出（RDO）", "RDO[]=ON"),
    ("SDO", "IO 信号", "安全数字输出", "SDO[]=ON"),
    ("WDO", "IO 信号", "焊接数字输出", "WDO[]=ON"),
    ("DI", "IO 信号", "数字输入", "DI[]"),
    ("RI", "IO 信号", "机器人数字输入", "RI[]"),
    ("GI", "IO 信号", "组输入", "GI[]"),
    ("AI", "IO 信号", "模拟输入", "AI[]"),
    ("SI", "IO 信号", "串行输入", "SI[]"),
    ("UI", "IO 信号", "用户输入", "UI[]"),
    ("PULSE", "IO 信号", "脉冲输出", "PULSE DO[]=ON, 0.5sec"),
    # 寄存器与数据
    ("R", "寄存器与数据", "数值寄存器", "R[]"),
    ("PR", "寄存器与数据", "位置寄存器", "PR[]"),
    ("SR", "寄存器与数据", "字符串寄存器", "SR[]"),
    ("F", "寄存器与数据", "标志位", "F[]"),
    ("M", "寄存器与数据", "标志位（M）", "M[]"),
    ("TIMER", "寄存器与数据", "计时器", "TIMER[]=RESET"),
    ("UFRAME", "寄存器与数据", "用户坐标系", "UFRAME_NUM=0"),
    ("UTOOL", "寄存器与数据", "工具坐标系", "UTOOL_NUM=1"),
    ("PAYLOAD", "寄存器与数据", "负载", "PAYLOAD[]"),
    ("FLG", "寄存器与数据", "标志", "FLG[]"),
    ("PR_CALL", "寄存器与数据", "位置寄存器调用", "PR[]=P[]"),
    # 修饰符
    ("FINE", "修饰符", "精确定位", "FINE"),
    ("CNT", "修饰符", "连续过渡", "CNT100"),
    ("ACC", "修饰符", "加速度", "ACC 80"),
    ("ON", "修饰符", "接通", "ON"),
    ("OFF", "修饰符", "断开", "OFF"),
    ("AND", "修饰符", "逻辑与", "AND"),
    ("OR", "修饰符", "逻辑或", "OR"),
    ("NOT", "修饰符", "逻辑非", "NOT"),
    ("Wjnt", "修饰符", "手腕关节运动", "Wjnt"),
    ("INC", "修饰符", "增量修饰", "INC"),
    # 辅助与注释
    ("!", "辅助与注释", "注释（!）", "! 说明"),
    ("--", "辅助与注释", "注释（--）", "-- 说明"),
    ("//", "辅助与注释", "注释（//）", "// 说明"),
    ("/*", "辅助与注释", "块注释开始", "/*"),
    # 其他指令
    ("WEAVE", "其他指令", "摆焊", "WEAVE SINE"),   # estimated: welding set, not read item by item
    ("SPOT", "其他指令", "点焊", "SPOT[1]"),
    ("ARC", "其他指令", "电弧焊", "ARC START[1]"),
    ("WELD", "其他指令", "焊接", "WELD"),
    ("TOOL_OFFSET", "其他指令", "工具偏移", "TOOL_OFFSET"),
    ("MESSAGE_NUM", "其他指令", "提示编号", "MESSAGE[1]"),
]

# Instructions the checker accepts but that take no place in the completion list order.
EXTRA_HEADS = {
    "AF", "AD", "AM", "AP", "AMR", "AC", "SC", "SF", "SOFF", "SU", "ALM", "SELECT",
    "UFRAME_NUM", "UTOOL_NUM", "DOFF", "DOFFS", "E", "GP", "MONITOR", "OVER", "SPC",
    "RDO", "MUL", "DIV", "MOD", "RESET", "STOP", "HOLD", "SLEEP", "PARALLEL",
    "FINE", "CNT", "ACC", "WJNT", "INC", "STYLE", "POS", "PL", "PPL", "ROT",
}

def label_head(label):
    """一条指令在语句里的「首词」：校验器就是拿这个词去查已知指令。

    第 203 轮：`Search Start`、`Weave End`、`Touch Offset PR`、`MONITOR END`、
    `TC_ONLINE(...)` 这些 label 里带空格或括号，光把整串放进 HEADS，语句首词
    （SEARCH / WEAVE / TOUCH / MONITOR / TC_ONLINE）就查不到，校验器于是报
    「语法库未收录的指令」。
    """
    text = str(label or "").strip().upper()
    for separator in (" ", "\t", "(", "[", "="):
        index = text.find(separator)
        if index > 0:
            text = text[:index]
    return text


def heads_from(catalogue):
    """完整 label + 每条的首词，一起当作已知指令。"""
    heads = set()
    for item in catalogue:
        label = str(item[0] or "")
        if not label.strip():
            continue
        heads.add(label.upper())
        head = label_head(label)
        if head:
            heads.add(head)
    return heads | EXTRA_HEADS


HEADS = heads_from(CATALOGUE)
# Keep each rule's metadata alongside the legacy four-column catalogue.
# Multiple templates can share a label (IF, COL, Rec, ...).
COMPLETION_RULES = []
HEADS_DISPLAY = {item[0].upper(): item[2] for item in CATALOGUE}
for _item in CATALOGUE:
    HEADS_DISPLAY.setdefault(label_head(_item[0]), _item[2])


def _syntax_file_candidates(path=None):
    """config/fanuc_syntax.json 的可能位置，按优先级排。

    第 203 轮补充：打包成 exe 以后 ``__file__`` 在 ``_internal/`` 里，
    原来那条 ``dirname(__file__)/config`` 就指到 ``_internal/config``——那儿没有这个
    文件，于是 reload_from_file 静默返回 0，补全表退回手写那份（WAIT 只剩一条）。
    现在按「显式路径 → 当前目录 → 源码旁边 → exe 旁边」挨个找。
    """
    import os
    import sys

    names = []
    if path:
        names.append(path)
    names.append(os.path.join(os.getcwd(), "config", "fanuc_syntax.json"))
    names.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "config", "fanuc_syntax.json"))
    if getattr(sys, "frozen", False):
        names.append(os.path.join(os.path.dirname(sys.executable),
                                  "config", "fanuc_syntax.json"))
    return names


def reload_from_file(path=None):
    """复刻新增：语法规则编辑器存盘后，把 CATALOGUE 原地换掉（热重载）。

    原程序保存后重新读一遍 config/fanuc_syntax.json，新的规则马上能补全；
    这里做同一件事。列表是原地改的（CATALOGUE[:] = ...），因为 editor.py 是
    `from syntax_data import CATALOGUE` 拿的同一个列表对象，换对象它就看不到。
    文件不在或读不懂就保持原样，返回 0。
    """
    import os

    import syntaxruledata

    global HEADS, HEADS_DISPLAY, CATEGORIES
    target = None
    for candidate in _syntax_file_candidates(path):
        if candidate and os.path.exists(candidate):
            target = candidate
            break
    if target is None:
        return 0
    # 读文件这一段从第 107 轮起走原文自己那层（app/syntaxruledata.py）：
    # UTF-8、根节点必须是对象，否则抛 ValueError —— 下面照旧接住当「读不懂」。
    try:
        data = syntaxruledata.load_syntax_data(target)
    except (IOError, OSError, ValueError):
        return 0
    pairs = data.get("categories")
    if not isinstance(pairs, dict) or not pairs:
        return 0
    forward, _backward = syntaxruledata.category_maps(data)

    rows = []
    rules = []
    names = []
    for display, key in forward.items():
        names.append(str(display))
        items = data.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            head = str(item.get("label", "")).strip()
            if not head:
                continue
            rows.append((head, str(display), str(item.get("desc", "")),
                         str(item.get("insert", head))))
            rules.append(item)
    if not rows:
        return 0
    CATALOGUE[:] = rows
    COMPLETION_RULES[:] = rules
    CATEGORIES = names
    # 第 203 轮：HEADS / HEADS_DISPLAY 必须**原地**更新。validator.py 里是
    # `from syntax_data import HEADS`，拿到的是同一个对象；这里要是重新赋值，
    # 它那边永远停在手写表时代的那份，于是 json 里才有的指令（SEARCH / WEAVE /
    # TOUCH / TC_ONLINE…）会被报成「语法库未收录的指令」。
    HEADS.clear()
    HEADS.update(heads_from(CATALOGUE))
    HEADS_DISPLAY.clear()
    for item in CATALOGUE:
        HEADS_DISPLAY[item[0].upper()] = item[2]
        HEADS_DISPLAY.setdefault(label_head(item[0]), item[2])
    return len(rows)

# block openers -> their closer, in the order the checker reports them
BLOCK_PAIRS = {"IF": "ENDIF", "FOR": "ENDFOR", "SELECT": "ENDSELECT", "WHILE": "ENDWHILE"}
CLOSERS = {v: k for k, v in BLOCK_PAIRS.items()}

SECTION_MARKERS = {"PROG", "ATTR", "APPL", "MN", "POS", "END"}
REGISTER_NAMES = ("R", "PR", "SR", "F", "M", "DI", "DO", "RI", "RO", "GI", "GO", "AI",
                  "AO", "SI", "SO", "UI", "UO", "FLG", "TIMER", "UFRAME", "UTOOL",
                  "PAYLOAD", "UALM", "LBL", "ALM")


# 第 203 轮：启动时就把 config/fanuc_syntax.json 读进来。
# 原版的指令表就是这个文件（125 条：motion 24 / logic 61 / io 15 / registers 6 /
# modifiers 8 / comments 3 / others 8），而 `reload_from_file()` 之前只在「语法规则
# 编辑器存盘」后才被调用，正常启动一直用下面那张手写表——于是补全里混进了
# MOVE / MESSAGE / MESSAGE_NUM 这些原版压根没有的条目。
try:
    reload_from_file()
except Exception:                                      # noqa: BLE001
    pass
