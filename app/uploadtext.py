"""FANUC LS 上传前的纯文本准备逻辑。

读自原程序 ``app/core/controllers/upload_text.py``（.pyc 里 <module> 第 1 行、
9 个函数、共 12 个 code 对象）。原文自己的说明是：
「该模块不依赖 Qt 或 Controller 状态，供单文件上传、批量上传和 Agent 预览共享。」

这个模块要解决的是「示教器不认什么」：CALL 里带参数声明名（``"参数"=99``）、
被括号拉成多行的 AND/OR 逻辑表达式、机器人自动塞进来的引用注释（``R[1:注释]``）、
SELECT ELSE 的 ``...`` 占位符——这些在控制器上构建会失败，所以上传前先洗一遍。

复刻与原文的对应关系（只换了导入名，函数与常量逐字一致）：

* 原文 ``from app.core.ls_parser import LSParser`` 并用 ``LSParser.format``，
  复刻的同一函数在 ``lsfile.to_save``（见 lsfile.py 顶部注释）。
* 原文 ``logger`` 来自 ``app.core.logger``，复刻是 ``applog.logger``。
* ``strip_automatic_inline_comments`` / ``normalize_select_else_placeholder``
  来自原文 ``app/core/program_comparison.py``，复刻在 progdiff.py（同名同义）。

原文的调用点（字节码里点名的地方）：
``core/controllers/file_controller.py`` 的 FileController、
``core/workers/ftp_worker.py`` 的 FtpPasteWorker.run、
``core/workers/rename_worker.py`` 的 RenameWorker.run、
``ui/batch_upload_dialog.py`` 的 BatchUploadWorker.run。
复刻里这些路径都汇到 ``device.upload_program_text``，所以挂在那里。
"""
from __future__ import annotations

import re

from applog import logger
from lsfile import to_save
from progdiff import (normalize_select_else_placeholder,
                      strip_automatic_inline_comments)

__all__ = [
    "collapse_fanuc_wrapped_logical_expressions",
    "encode_upload_content",
    "find_matching_paren",
    "format_upload_text",
    "prepare_upload_content_text",
    "sanitize_call_named_args",
    "sanitize_upload_content_text",
    "split_top_level_args",
    "strip_named_call_argument",
]


def format_upload_text(filename, content, log_prefix: str = "FileController") -> str:
    """上传前统一格式化 LS 文本。（原文第 15 行）"""
    if not (content and str(filename or "").lower().endswith(".ls")):
        return content
    try:
        return to_save(content)          # 原文 LSParser.format(content)
    except Exception as error:
        logger.warning(f"{log_prefix}: 上传前格式化内容失败: {error}")
        return content


def encode_upload_content(filename, content, log_prefix: str = "FileController") -> bytes:
    """生成上传字节，并在实际传输前记录最终 LS 全文。（原文第 27 行）"""
    try:
        encoding = "gbk"
        data = content.encode(encoding)
    except UnicodeEncodeError:
        encoding = "latin-1"
        data = content.encode(encoding, errors="replace")
    if str(filename).lower().endswith(".ls"):
        uploaded_text = data.decode(encoding).rstrip("\r\n")
        separator = "-" * 40
        logger.info(
            f"{log_prefix}: 上传前 LS 程序内容（{filename}）:\n"
            f"{separator}\n{uploaded_text}\n{separator}"
        )
    return data


def find_matching_paren(text, start_index):
    """查找指定左括号的匹配右括号，忽略字符串中的括号。（原文第 44 行）"""
    if start_index < 0 or start_index >= len(text) or text[start_index] != "(":
        return -1
    depth = 0
    quote_char = None
    index = start_index
    while index < len(text):
        char = text[index]
        if quote_char:
            if char == quote_char:
                quote_char = None
        elif char in ("'", '"'):
            quote_char = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def split_top_level_args(arg_text):
    """按顶层逗号切分 CALL 参数，忽略字符串及嵌套括号/方括号。（原文第 69 行）"""
    if not arg_text:
        return []
    args = []
    current = []
    paren_depth = 0
    bracket_depth = 0
    quote_char = None
    for char in arg_text:
        if quote_char:
            current.append(char)
            if char == quote_char:
                quote_char = None
            continue
        if char in ("'", '"'):
            quote_char = char
            current.append(char)
            continue
        if char == "(":
            paren_depth += 1
            current.append(char)
            continue
        if char == ")":
            if paren_depth > 0:
                paren_depth -= 1
            current.append(char)
            continue
        if char == "[":
            bracket_depth += 1
            current.append(char)
            continue
        if char == "]":
            if bracket_depth > 0:
                bracket_depth -= 1
            current.append(char)
            continue
        if char == "," and paren_depth == 0 and bracket_depth == 0:
            args.append("".join(current))
            current = []
            continue
        current.append(char)
    args.append("".join(current))
    return args


def strip_named_call_argument(arg_text):
    """去除 CALL 参数声明名，如 ``"参数"=99`` 变为 ``99``。（原文第 116 行）"""
    match = re.match(r'^(\s*)"[^"\r\n]*"\s*=\s*(.+?)\s*$', arg_text, flags=re.DOTALL)
    value = match.group(2).strip() if match else arg_text.strip()
    string_match = re.fullmatch(r'"([^"\r\n]*)"', value, flags=re.DOTALL)
    if string_match and "'" not in string_match.group(1):
        return f"'{string_match.group(1)}'"
    return value


def sanitize_call_named_args(code_segment, log_prefix: str = "FileController") -> str:
    """清洗 CALL 调用中的参数声明名。（原文第 126 行）"""
    call_pattern = re.compile(r"\bCALL\s+('[^'\r\n]+'|[A-Za-z0-9_]+)\s*\(", re.IGNORECASE)
    result = []
    cursor = 0
    changed = False
    while True:
        match = call_pattern.search(code_segment, cursor)
        if not match:
            result.append(code_segment[cursor:])
            break
        paren_start = code_segment.find("(", match.start(), match.end())
        if paren_start == -1:
            result.append(code_segment[cursor:])
            break
        paren_end = find_matching_paren(code_segment, paren_start)
        if paren_end == -1:
            result.append(code_segment[cursor:])
            break
        result.append(code_segment[cursor:paren_start + 1])
        args_text = code_segment[paren_start + 1:paren_end]
        split_args = split_top_level_args(args_text)
        if split_args:
            cleaned_args = []
            args_changed = False
            for arg in split_args:
                cleaned_arg = strip_named_call_argument(arg)
                if cleaned_arg != arg:
                    args_changed = True
                cleaned_args.append(cleaned_arg.strip())
            new_args_text = ",".join(cleaned_args) if args_changed else args_text
            changed = changed or args_changed
        else:
            new_args_text = args_text
        result.append(new_args_text)
        result.append(")")
        cursor = paren_end + 1
    if changed:
        logger.info(f"{log_prefix}: 检测到 CALL 参数声明，正在执行参数名清洗...")
    return "".join(result)


def collapse_fanuc_wrapped_logical_expressions(code_segment,
                                               log_prefix: str = "FileController") -> str:
    """合并 FANUC 括号逻辑表达式的冒号续行，避免上传构建失败。（原文第 173 行）"""
    if not code_segment:
        return code_segment
    numbered_line_pattern = re.compile(r"^(\s*)(\d+)\s*[:：]\s*(.*)$")
    continuation_line_pattern = re.compile(r"^\s*[:：]\s*(.*)$")
    logical_operator_pattern = re.compile(r"\b(?:AND|OR)\b", re.IGNORECASE)

    def clean_part(part):
        part = part.strip()
        if part.endswith(";"):
            return part[:-1].rstrip()
        return part

    def has_balanced_parentheses(text):
        depth = 0
        quote_char = None
        saw_open = False
        saw_close = False
        for char in text:
            if quote_char:
                if char == quote_char:
                    quote_char = None
                continue
            if char in ("'", '"'):
                quote_char = char
                continue
            if char == "(":
                depth += 1
                saw_open = True
                continue
            if char == ")":
                depth -= 1
                saw_close = True
                if depth < 0:
                    return False
                continue
        return saw_open and saw_close and depth == 0

    lines = code_segment.split("\n")
    result = []
    index = 0
    collapsed_count = 0
    while index < len(lines):
        line = lines[index]
        numbered_match = numbered_line_pattern.match(line)
        if numbered_match:
            parts = [numbered_match.group(3)]
            continuation_index = index + 1
            while continuation_index < len(lines):
                continuation_match = continuation_line_pattern.match(lines[continuation_index])
                if not continuation_match:
                    break
                parts.append(continuation_match.group(1))
                continuation_index += 1
            if len(parts) > 1:
                cleaned_parts = [clean_part(part) for part in parts]
                cleaned_parts = [part for part in cleaned_parts if part]
                joined_command = " ".join(cleaned_parts)
                if (cleaned_parts
                        and logical_operator_pattern.search(joined_command)
                        and has_balanced_parentheses(joined_command)):
                    indent = numbered_match.group(1)
                    line_no = numbered_match.group(2)
                    result.append(f"{indent}{line_no}:  {joined_command} ;")
                    collapsed_count += 1
                    index = continuation_index
                    continue
        result.append(line)
        index += 1
    cleaned_segment = "\n".join(result)
    if collapsed_count:
        logger.info(f"{log_prefix}: 检测到 {collapsed_count} 条逻辑表达式续行，已合并为单行。")
    return cleaned_segment


def sanitize_upload_content_text(content, log_prefix: str = "FileController") -> str:
    """清洗 LS 文件中 /MN 到 /POS 或 /END 之间的代码段。（原文第 248 行）"""
    if not content:
        return content
    mn_match = re.search(r"\n/MN", content)
    pos_match = re.search(r"\n/POS", content)
    end_match = re.search(r"\n/END", content)
    if not mn_match:
        return content
    start_index = mn_match.end()
    end_index = pos_match.start() if pos_match else (end_match.start() if end_match else len(content))
    code_segment = content[start_index:end_index]
    cleaned_segment = strip_automatic_inline_comments(code_segment)
    if cleaned_segment != code_segment:
        logger.info(f"{log_prefix}: 检测到代码段包含注释，正在执行全量清洗...")
    cleaned_segment = sanitize_call_named_args(cleaned_segment, log_prefix=log_prefix)
    cleaned_segment = collapse_fanuc_wrapped_logical_expressions(cleaned_segment,
                                                                log_prefix=log_prefix)
    cleaned_segment = normalize_select_else_placeholder(cleaned_segment)
    if cleaned_segment != code_segment:
        return content[:start_index] + cleaned_segment + content[end_index:]
    return content


def prepare_upload_content_text(filename, content, log_prefix: str = "FileController") -> str:
    """纯计算生成实际待上传文本，供上传流程和 Agent 预览共用。（原文第 274 行）"""
    prepared = format_upload_text(filename, content, log_prefix=log_prefix)
    if prepared:
        prepared = sanitize_upload_content_text(prepared, log_prefix=log_prefix)
        if not prepared.endswith("\n"):
            prepared += "\n"
    return prepared
