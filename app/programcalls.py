"""找「调用某个程序」的语句。

原程序里这件事由三块拼起来（第 58 轮从原文的 .pyc 里读出来的）：
    app/core/program_calls.py          find_direct_calls(content, target, input_mode)
    app/core/workers/program_call_search_worker.py
                                      ProgramCallSearchWorker，一边扫一边报进度
    app/ui/components/program_call_panel.py
                                      ProgramCallPanel，列出结果，双击跳过去
原文的 find_direct_calls 用的是自己的词法器（app/core/asbn/lexer.py），认得出
寄存器、注释、续行这些细节；复刻这边只用正则按行认 CALL / RUN，够看，但不是词法器。
这一层是「尽力而为」的实现：认得出 CALL X、RUN X、前后空格、大小写、行尾注释，
认不出跨续行拼起来的指令。
"""

import re

import fileutils

# 原文 program_calls.py 认的两种输入：整段程序，或者一条语句
INPUT_PROGRAM = "program"
INPUT_LINE = "line"

# 直接调用：CALL / RUN 后面跟程序名。名字规则与新建程序那个框一致（字母开头）
CALL_PATTERN = re.compile(r"^[\s\d:]*\b(?:CALL|RUN)\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
# 行内注释：分号后面、或者 ! 开头的整行
COMMENT_START = re.compile(r";")


def strip_line_comment(text):
    """去掉一行里的注释部分（; 之后都算注释）。"""
    cut = COMMENT_START.search(text or "")
    if cut:
        return text[:cut.start()]
    return text or ""


def normalize_result(result):
    """把 find_direct_calls 的返回统一成 (signature, {行号: 那行文字}) 两样。

    原文 `app/core/program_calls.py` 返回的是带 `signature` 与 `occurrences` 的字典；
    复刻这一层先写成按行排的列表，两边的调用方都用这一个函数过一道，谁都不用改。
    """
    signature = ""
    occurrences = {}
    if isinstance(result, dict):
        signature = str(result.get("signature") or "")
        raw = result.get("occurrences")
        if isinstance(raw, dict):
            for line, text in raw.items():
                occurrences[int(line)] = str(text or "")
            return signature, occurrences
        result = raw or []
    for item in result or []:
        if not isinstance(item, dict):
            continue
        occurrences[int(item.get("line") or 0)] = str(item.get("text") or "")
    return signature, occurrences


def program_name_of(text, fallback=""):
    """从程序头里取 /PROG 那行的程序名（原文 utils.extract_program_comment 的邻居）。"""
    for line in (text or "").splitlines():
        head = line.strip()
        if head.upper().startswith("/PROG"):
            name = head[5:].strip()
            return name or fallback
    return fallback


def extract_program_comment(text):
    """取 /ATTR 里 COMMENT 的正文（原文 utils.extract_program_comment）。

    第 97 轮起真的转给 `fileutils.FileUtils`——原文这个函数就住在 utils 里，
    复刻这边留一个同名的门，别处不用改。
    """
    return fileutils.FileUtils.extract_program_comment(text)


def call_target_of(line):
    """这一行直接调用的是哪个程序；不是调用语句就返回空串。"""
    match = CALL_PATTERN.match(strip_line_comment(line))
    return match.group(1).upper() if match else ""


def find_direct_calls(content, target, input_mode=INPUT_PROGRAM):
    """在 content 里找直接调用 target 的地方，返回 [{'line': 行号, 'text': 语句}]。

    行号从 1 起算，对着编辑器里看到的行（复刻编辑区显示的是去掉行号、去掉分号的文本）。
    """
    wanted = (target or "").strip().upper()
    if not wanted:
        return []
    if input_mode == INPUT_LINE:
        parts = (content or "").splitlines() or [""]
        lines = [parts[0].strip()]
    else:
        lines = (content or "").splitlines()
    found = []
    for number, line in enumerate(lines, start=1):
        if call_target_of(line) == wanted:
            found.append({"line": number, "text": strip_line_comment(line).strip()})
    return found


def scan_programs(programs, target):
    """扫一批程序，返回 [{'program', 'comment', 'line', 'text'}]（按程序、行号排序）。

    programs 是 [{'name': 名字, 'text': 内容}]；名字为空时退到 /PROG 那行。
    """
    hits = []
    for item in programs or []:
        name = (item.get("name") or program_name_of(item.get("text", ""), "PROG")).upper()
        comment = extract_program_comment(item.get("text", ""))
        for hit in find_direct_calls(item.get("text", ""), target):
            hits.append({"program": name, "comment": comment,
                         "line": hit["line"], "text": hit["text"]})
    hits.sort(key=lambda row: (row["program"], row["line"]))
    return hits
