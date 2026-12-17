"""Reading the controller's own error log (ERRALL.LS) and turning its newest
error into the few lines a person can act on.

The original keeps this in one module (see MECHANICS.md §124):

    app/core/fanuc/errall_parser.py   module 19,900 bytes, 5 code objects,
                                      137 source lines
        ERROR_MEANINGS       line 9    the four codes it explains by itself
        _parse_error_code    line 16   "ASBN-022 Out of range" -> code, text, meaning
        parse_latest_error   line 29   the newest matching error in the whole log
        format_user_message  line 122  the lines shown to the person

This one is not guesswork.  The module's own compiled code is CPython 3.12
bytecode, and this computer already carries xdis with a 3.12 opcode table, so the
whole function body could be listed instruction by instruction (the route is
kept in app/_study/tmp60/_xdis153.py).  Every literal, every regular expression,
the source line numbers quoted above, the order of the steps and the shape of the
returned dict below come from that listing.

The log is a fixed-width table.  A record looks like this, and its later lines
carry the file, the position and the real reason:

    336" 01-FEB-26 18:09:56 " ASBN-002 Error occurred during load  " " WARN ...
    337" 01-FEB-26 18:09:56 " ASBN-008 file 'STYLE'               " " WARN ...
    338" 01-FEB-26 18:09:56 " ASBN-009 on line 26, column 10      " ASBN-098 ...

Two things the rebuild does differently, neither visible from the outside: the
original logs through app.core.logger and this module uses logging; and the
original opens with a doubled `import re` and an unused
`from datetime import datetime`, which are left out here.

Nothing in the window imports this module, so the interface does not change.
"""

import logging
import re

logger = logging.getLogger(__name__)


class ErrAllParser(object):
    """ 解析 Fanuc 机器人的 errall.ls 错误日志文件 """

    # :9  Four codes it can explain without asking anyone.  MEMO-015 and
    # MEMO-068 are one and the same sentence in the original: a program that is
    # already open cannot be uploaded again.
    ERROR_MEANINGS = {
        "ASBN-022": "索引或参数超出机器人允许的范围，请检查寄存器编号及参数取值。",
        "ASBN-092": "机器人无法识别该行指令。",
        "MEMO-015": "程序已被打开，请关闭后再次上传。",
        "MEMO-068": "程序已被打开，请关闭后再次上传。",
    }

    @classmethod
    def _parse_error_code(cls, reason_text):
        """Split "ASBN-022 Out of range" into its code, its text and the meaning.

        The text is handed back whole, code included — the original does the
        same, so a person sees which code the controller printed.
        """
        if not reason_text:                                        # :18
            return None, None, None                                # :19
        match = re.match(r"^([A-Z]{4}-\d{3})\s+(.+)$",
                         reason_text.strip())                      # :21
        if not match:                                              # :22
            return None, reason_text.strip(), None                 # :23
        code = match.group(1).upper()                              # :25
        meaning = cls.ERROR_MEANINGS.get(code)                     # :26
        return code, reason_text.strip(), meaning                  # :27

    @classmethod
    def parse_latest_error(cls, content: str, target_filename: str = None):
        """ 解析最新的错误信息

        The scan runs from the top of the log, which is where the newest record
        sits, and stops at the first record it can use.  A record is usable when
        it carries an "ASBN-009 on line N, column M" row (the file and position
        of a syntax fault) or else a code of its own that is not one of the two
        the controller prints for every load (ASBN-002, ASBN-008).

        The file belonging to a record is looked for in the ten lines above it,
        because the controller writes "ASBN-008 file '...'" as its own row.
        """
        if not content:                                            # :38
            logger.warning("ErrAllParser: 内容为空，无法解析")      # :39
            return None                                            # :40

        target_file_upper = None                                   # :42
        if target_filename:                                        # :43
            target_file_upper = (target_filename.upper()
                                 .replace(".LS", "")
                                 .replace(".TP", ""))              # :44

        lines = content.split("\n")                                # :46

        re_file = re.compile("ASBN-008 file '([^']+)'")            # :48
        re_line = re.compile(r"ASBN-009 on line (\d+), column (\d+)")  # :49

        for i, line in enumerate(lines):                           # :51
            match_line = re_line.search(line)                      # :54
            if match_line:                                         # :55
                line_num = int(match_line.group(1))                # :56
                col_num = int(match_line.group(2))                 # :57

                # The reason sits in the third quoted column; when that column
                # is empty the original falls back to a bare "Syntax Error".
                parts = line.split('"')                            # :59
                reason = "Syntax Error"                            # :60
                if len(parts) >= 4:                                # :61
                    candidate = parts[3].strip()                   # :62
                    if candidate:                                  # :63
                        reason = candidate                         # :64

                associated_file = None                             # :66
                for j in range(i - 1, max(-1, i - 10), -1):        # :67
                    match_file = re_file.search(lines[j])          # :68
                    if not match_file:                             # :69
                        continue                                   # :70
                    associated_file = match_file.group(1).upper()  # :71
                    break                                          # :72

                # Asked for one file, records of the others are stepped over.
                if target_filename and associated_file != target_file_upper:  # :73
                    continue                                       # :74

                code, normalized_reason, meaning = cls._parse_error_code(reason)  # :76
                result = {                                         # :77
                    "line": line_num,                              # :78
                    "column": col_num,                             # :79
                    "reason": normalized_reason,                   # :80
                    "code": code,                                  # :81
                    "meaning": meaning,                            # :82
                    "file": associated_file,                       # :83
                }                                                  # :84
                logger.info("解析到错误: %s", result)               # :85
                return result                                      # :86

            # No position row: an operational refusal such as "program is in
            # use", which has no line to jump to.
            match_other = re.search('([A-Z]{4}-\\d{3}\\s+.*?)(?=\\s*")',
                                    line)                          # :89
            if not match_other:                                    # :90
                continue
            reason = match_other.group(1).strip()                  # :91
            code, normalized_reason, meaning = cls._parse_error_code(reason)  # :92

            if not reason or code in {"ASBN-002", "ASBN-008"}:      # :94
                continue                                          # :95

            associated_file = None                                 # :98
            for j in range(i - 1, max(-1, i - 10), -1):            # :99
                match_file = re_file.search(lines[j])              # :100
                if not match_file:                                 # :101
                    continue
                associated_file = match_file.group(1).upper()      # :102
                break                                              # :103

            if target_filename and associated_file != target_file_upper:  # :105
                continue                                          # :106

            result = {                                             # :108
                "line": None,                                      # :109
                "column": None,                                    # :110
                "reason": normalized_reason,                        # :111
                "code": code,                                       # :112
                "meaning": meaning,                                 # :113
                "file": associated_file,                            # :114
            }                                                       # :115
            logger.info("解析到错误: %s", result)                    # :116
            return result                                          # :117

        logger.debug("未找到目标文件 %s 的相关错误", target_filename)  # :119
        return None                                                # :120

    @classmethod
    def format_user_message(cls, error_info, target_filename):
        """四行：文件、位置、原因、含义；缺什么就写一句现成的话。"""
        if not error_info:                                          # :125
            return "文件：%s\n未能解析到详细错误信息。" % target_filename  # :126

        line = error_info.get("line")                               # :128
        column = error_info.get("column")                           # :129
        reason = error_info.get("reason") or "未知错误"               # :130
        meaning = error_info.get("meaning")                         # :131

        lines = ["文件：%s" % target_filename]                        # :133
        if line is not None and column is not None:                  # :134
            lines.append("位置：第 %s 行，第 %s 列" % (line, column))   # :135
        elif line is not None:                                       # :136
            lines.append("位置：第 %s 行" % line)                     # :137
        else:                                                        # :138
            lines.append("位置：未知")                                # :139

        lines.append("原因：%s" % reason)                             # :141
        if meaning:                                                  # :142
            lines.append("含义：%s" % meaning)                        # :143
        else:                                                        # :144
            lines.append("含义：暂无")                                # :145

        return "\n".join(lines)                                      # :147


# A three-record log in the controller's own shape: the newest record first, the
# two load rows before every position row, then an operational refusal with no
# position at all.
SAMPLE = (
    'ERRALL.LS      Robot Name ROBOT 01-FEB-26 18:14:44  \n'
    '\n'
    '336" 01-FEB-26 18:09:56 " ASBN-002 Error occurred during load'
    '               " " WARN                          00000000"    "\n'
    '337" 01-FEB-26 18:09:56 " ASBN-008 file \'STYLE\''
    '                             " " WARN                          00000000"    "\n'
    '338" 01-FEB-26 18:09:56 " ASBN-009 on line 26, column 10'
    '                    " ASBN-098 Invalid encoding of line'
    '                 " WARN                          00000000"    "\n'
    '345" 01-FEB-26 18:03:12 " ASBN-002 Error occurred during load'
    '               " " WARN                          00000000"    "\n'
    '346" 01-FEB-26 18:03:12 " ASBN-008 file \'TEST\''
    '                              " " WARN                          00000000"    "\n'
    '347" 01-FEB-26 18:03:12 " ASBN-009 on line 39, column 14'
    '                    " ASBN-022 Out of range'
    '                             " WARN                          00000000"    "\n'
    '350" 01-FEB-26 17:20:01 " ASBN-008 file \'TEST\''
    '                              " " WARN                          00000000"    "\n'
    '351" 01-FEB-26 17:20:01 " MEMO-068 Program is in use'
    '                              " " INFO                          00000000"    "\n'
)

# The same two rows on their own: an operational refusal, which has no position
# row to jump to, so the parser has to take the record's own code.
SAMPLE_IN_USE = (
    '350" 01-FEB-26 17:20:01 " ASBN-008 file \'TEST\''
    '                              " " WARN                          00000000"    "\n'
    '351" 01-FEB-26 17:20:01 " MEMO-068 Program is in use'
    '                              " " INFO                          00000000"    "\n'
)


def _selfcheck():
    """Everything that can be checked without a controller."""
    failed = 0

    def check(label, got, want):
        nonlocal failed
        if got != want:
            failed += 1
        print("%-46s %s" % (label, "ok" if got == want else "FAILED %r != %r" % (got, want)))

    check("四个码", sorted(ErrAllParser.ERROR_MEANINGS), ["ASBN-022", "ASBN-092",
                                                          "MEMO-015", "MEMO-068"])
    check("三条含义（两条挂起共用一条）",
          len(set(ErrAllParser.ERROR_MEANINGS.values())), 3)
    check("两条挂起码的意思一样",
          ErrAllParser.ERROR_MEANINGS["MEMO-015"],
          ErrAllParser.ERROR_MEANINGS["MEMO-068"])

    check("拆一个码", ErrAllParser._parse_error_code("ASBN-022 Out of range"),
          ("ASBN-022", "ASBN-022 Out of range",
           "索引或参数超出机器人允许的范围，请检查寄存器编号及参数取值。"))
    check("拆一个不在这四个里的码",
          ErrAllParser._parse_error_code("ASBN-098 Invalid encoding of line"),
          ("ASBN-098", "ASBN-098 Invalid encoding of line", None))
    check("不是码的句子", ErrAllParser._parse_error_code("重置"),
          (None, "重置", None))
    check("空句子", ErrAllParser._parse_error_code(""), (None, None, None))
    check("只有空白的句子", ErrAllParser._parse_error_code("  "), (None, "", None))

    check("空内容", ErrAllParser.parse_latest_error(""), None)

    newest = ErrAllParser.parse_latest_error(SAMPLE)
    check("最新的那条：文件", newest["file"], "STYLE")
    check("最新的那条：行", newest["line"], 26)
    check("最新的那条：列", newest["column"], 10)
    check("最新的那条：原因带码", newest["reason"], "ASBN-098 Invalid encoding of line")
    check("最新的那条：没得解释", newest["meaning"], None)

    only = ErrAllParser.parse_latest_error(SAMPLE, "test.tp")
    check("点名要 TEST：位置", (only["line"], only["column"]), (39, 14))
    check("点名要 TEST：那条解释",
          only["meaning"], "索引或参数超出机器人允许的范围，请检查寄存器编号及参数取值。")

    in_use = ErrAllParser.parse_latest_error(SAMPLE_IN_USE, "TEST.ls")
    check("没有位置的那种只按码认", in_use["code"], "MEMO-068")
    check("没有位置的那种：行列都是空", (in_use["line"], in_use["column"]), (None, None))
    check("没有位置的那种：文件照样找得到", in_use["file"], "TEST")
    check("程序占用那句解释", in_use["meaning"], "程序已被打开，请关闭后再次上传。")
    check("没有位置的那种怎么写给人看",
          ErrAllParser.format_user_message(in_use, "TEST"),
          "文件：TEST\n位置：未知\n原因：MEMO-068 Program is in use\n"
          "含义：程序已被打开，请关闭后再次上传。")

    check("点名要没有的文件", ErrAllParser.parse_latest_error(SAMPLE, "NOPE"), None)

    check("四行都齐", ErrAllParser.format_user_message(only, "TEST"),
          "文件：TEST\n位置：第 39 行，第 14 列\n"
          "原因：ASBN-022 Out of range\n"
          "含义：索引或参数超出机器人允许的范围，请检查寄存器编号及参数取值。")
    check("没解析到", ErrAllParser.format_user_message(None, "TEST"),
          "文件：TEST\n未能解析到详细错误信息。")
    check("只有行没有列",
          ErrAllParser.format_user_message(
              {"line": 7, "column": None, "reason": "ASBN-092 机器人无法识别该行指令。",
               "meaning": "机器人无法识别该行指令。"}, "TEST"),
          "文件：TEST\n位置：第 7 行\n"
          "原因：ASBN-092 机器人无法识别该行指令。\n含义：机器人无法识别该行指令。")
    check("位置和含义都缺",
          ErrAllParser.format_user_message({"line": None, "column": None,
                                            "reason": None, "meaning": None}, "TEST"),
          "文件：TEST\n位置：未知\n原因：未知错误\n含义：暂无")
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if _selfcheck() else 0)
