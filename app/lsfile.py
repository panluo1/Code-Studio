"""LS program files: display text <-> saved text, and the sample workspace.

Read from the original's app/core/ls_parser.py (LSParser.parse at source line 6,
LSParser.format at source line 61); the rules below are its rules, not guesses:

* only the lines between /MN and /POS (or /END) are touched;
* showing a file drops the ``%4d:  `` number, the trailing ``;`` and the two-space
  indent the original puts in front of every command, and turns a saved
  continuation line (``    :  X ;``) into ``  : X``;
* saving renumbers 1, 2, 3… as ``"%4d:  %s ;"``, writes a continuation line as
  ``"    :  %s ;"`` with the leading ':' dropped, accepts a full-width colon in an
  existing number, and leaves the ``;`` off a line whose next line is a continuation.
"""

import os
import re

import attributes

LINE_NO = re.compile(r"^\s*\d+:\s*(.*)$")        # LSParser.parse
CONTINUATION = re.compile(r"^\s*[:：]\s*(.*)$")  # _is_continuation_line: ^\s*[:：]\s*
SAVED_LINE = re.compile(r"^(\d+)[:：]\s*(.*)$")  # LSParser.format (either colon)
SECTIONS = {"PROG", "ATTR", "APPL", "MN", "POS", "END"}

# --- new-program rules, from the original ------------------------------------
# app/ui/components/new_file_dialog.py NewFileDialog.__init__ (source line 11)
# and app/core/constants.py DEFAULT_GROUP_MASK
DEFAULT_GROUP_MASK = "*,*,*,*,*"
PROGRAM_NAME_RE = r"[a-zA-Z_][a-zA-Z0-9_]*"     # nameEdit validator
GROUP_MASK_RE = r"[1*](,[1*])*"                 # groupMaskEdit validator
PROGRAM_EXTENSIONS = (".ls", ".tp")             # NewFileDialog._validate (line 84)
PROG_HEAD = "/PROG  "                           # FileController._createNewFile (line 443)


def _section_of(stripped):
    if not stripped.startswith("/"):
        return None
    tail = stripped[1:].strip()
    if not tail:
        return None
    head = re.split(r"[\s(]", tail)[0].upper()
    return head if head in SECTIONS else None


def to_display(raw):
    """Saved file text -> what the editor shows."""
    out = []
    section = None
    for line in raw.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        found = _section_of(stripped)
        if found:
            section = found
            out.append(line.rstrip())
            continue
        if section == "MN":
            match = LINE_NO.match(line)
            if match:
                body = match.group(1)
                if body.endswith(";"):
                    body = body[:-1]
                out.append(("  " + body).rstrip())
                continue
            match = CONTINUATION.match(line)
            if match:
                body = match.group(1)
                if body.endswith(";"):
                    body = body[:-1]
                out.append(("  : " + body.strip()).rstrip())
                continue
        out.append(line.rstrip())
    return "\n".join(out)


def to_save(display):
    """What the editor shows -> saved file text (line numbers and ';' put back)."""
    lines = display.replace("\r\n", "\n").split("\n")
    out = []
    section = None
    number = 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        found = _section_of(stripped)
        if found:
            section = found
            if found == "MN":
                number = 0
            out.append(line.rstrip())
            continue
        if section != "MN":
            out.append(line.rstrip())
            continue
        clean = stripped
        if clean.endswith(";"):
            clean = clean[:-1].strip()
        match = SAVED_LINE.match(clean)
        if match:
            clean = match.group(2)
        if clean.startswith(":") or clean.startswith("："):
            out.append("    :  " + clean[1:].strip() + " ;")
            continue
        next_line = lines[index + 1].strip() if index + 1 < len(lines) else ""
        number += 1
        if next_line.startswith((":", "：")):
            out.append("%4d:  %s" % (number, clean))
        else:
            out.append("%4d:  %s ;" % (number, clean))
    return "\n".join(out)


def program_name(text, fallback="PROG"):
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.upper().startswith("/PROG"):
            tail = stripped[5:].strip()
            if tail:
                return tail.split()[0].strip('"')
        if stripped.upper().startswith("FILE_NAME"):
            tail = stripped.split("=", 1)[-1].strip().strip(';').strip('"')
            if tail:
                return tail
    return fallback


def program_comment(text):
    """程序注释：先按 /ATTR 那套读（原文 attributes.py 的规矩），读不出来再退回逐行找。

    /ATTR 里的 COMMENT 是「首个双引号到它后面首个分号」，还限 16 个源字节、不收控制字符；
    注释里带等号或分号时，逐行找会切错，所以优先走 attributes。
    """
    values = attributes.values_of(text)
    if "COMMENT" in values:
        return values["COMMENT"]
    for line in text.split("\n"):
        if line.strip().upper().startswith("COMMENT"):
            return line.split("=", 1)[-1].strip().strip(";").strip('"')
    return ""


def program_attributes(text, conditional_program=False):
    """/ATTR 那一段读出来的字段值（读不到就是空字典）。"""
    return attributes.values_of(text, conditional_program)


def attribute_problems(text, conditional_program=False):
    """/ATTR 那一段能给人看的问题（错误 / 警告，行号是整篇里的行号）。"""
    return attributes.panel_problems(text, conditional_program)


def attribute_notes(text, conditional_program=False):
    """/ATTR 那一段的全部诊断，含「还得问控制器」的提示（写自检、看细节时用）。"""
    return attributes.problems(text, conditional_program)


def program_lines(text):
    """/MN body lines only (the part that runs on the robot)."""
    body, section = [], None
    for line in text.split("\n"):
        found = _section_of(line.strip())
        if found:
            section = found
            continue
        if section == "MN":
            body.append(line)
    return body


def stats(text):
    from syntax_data import HEADS

    body = program_lines(text)
    instructions = 0
    used = {}
    for line in body:
        stripped = line.strip()
        if not stripped or stripped.startswith(("!", "--", "//", ":")):
            continue
        head = re.split(r"[\s\[=,]", stripped)[0].upper()
        if head in HEADS:
            instructions += 1
            used[head] = used.get(head, 0) + 1
    return {"lines": len(body), "instructions": instructions, "used": used}


def new_program_text(name):
    """A new LS program, exactly as the original writes it.

    Read from app/core/controllers/file_controller.py FileController._createNewFile
    (source line 443) and AgentRemoteOperationsMixin._startAgentRemoteCreate
    (source line 64): the header is only /PROG + /ATTR with COMMENT, DEFAULT_GROUP
    and CONTROL_CODE — no OWNER/DATE/TCD block — then the /APPL section when the
    robot supplied one, then an empty /MN, /POS, /END.
    """
    return program_header(name)


def program_header(name, comment="", group_mask=DEFAULT_GROUP_MASK, app_data=""):
    """The original's new-program text, piece by piece (all literals are its own)."""
    text = (PROG_HEAD + name
            + "\n/ATTR\nCOMMENT\t\t = \"" + comment + "\""
            + ";\nDEFAULT_GROUP\t = " + group_mask
            + ";\nCONTROL_CODE\t = 00000000 00000000;\n")
    app_data = (app_data or "").strip()
    if app_data:
        text += app_data + "\n"
    return text + "/MN\n/POS\n/END\n"


DEMO_PROGRAMS = {
    "MAIN.ls": """/PROG  MAIN
/ATTR
OWNER       = MNEDITOR;
COMMENT     = "上料主程序";
PROG_SIZE   = 0;
CREATE      = DATE 26-02-11  TIME 09:12:03;
MODIFIED    = DATE 26-02-11  TIME 09:12:03;
FILE_NAME   = ;
VERSION     = 0;
LINE_COUNT  = 0;
MEMORY_SIZE = 0;
PROTECT     = READ_WRITE;
TCD:  STACK_SIZE = 0,  TASK_PRIORITY = 50,  TIME_SLICE = 0,
      BUSY_LAMP_OFF = 0,  ABORT_REQUEST = 0,  PAUSE_REQUEST = 0;
DEFAULT_GROUP = *,*,*,*,*;
CONTROL_CODE = 00000000 00000000;
/MN
   1:  ! 上料主程序 ;
   2:  ! 调用取件与放置子程序 ;
   3:  R[10]=0 ;
   4:  LBL[1] ;
   5:  CALL PICK ;
   6:  CALL PLACE ;
   7:  R[10]=R[10]+1 ;
   8:  IF R[10]<10,JMP LBL[1] ;
   9:  ! 循环结束，回到原点 ;
  10:  J P[10] 100% FINE ;
  11:  END ;
/POS
P[10]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 1200.000  mm,\tY = 0.000  mm,\tZ = 900.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
/END
""",
    "PICK.ls": """/PROG  PICK
/ATTR
OWNER       = MNEDITOR;
COMMENT     = "取件";
PROG_SIZE   = 0;
CREATE      = DATE 26-02-11  TIME 09:13:40;
MODIFIED    = DATE 26-02-11  TIME 09:13:40;
FILE_NAME   = ;
VERSION     = 0;
LINE_COUNT  = 0;
MEMORY_SIZE = 0;
PROTECT     = READ_WRITE;
TCD:  STACK_SIZE = 0,  TASK_PRIORITY = 50,  TIME_SLICE = 0,
      BUSY_LAMP_OFF = 0,  ABORT_REQUEST = 0,  PAUSE_REQUEST = 0;
DEFAULT_GROUP = *,*,*,*,*;
CONTROL_CODE = 00000000 00000000;
/MN
   1:  ! 移动到取件上方 ;
   2:  J P[1] 100% CNT100 ;
   3:  L P[2] 500mm/sec FINE ;
   4:  WAIT DI[1]=ON ;
   5:  ! 夹爪闭合 ;
   6:  DO[1]=ON ;
   7:  WAIT 0.30(sec) ;
   8:  L P[3] 200mm/sec FINE ;
   9:  END ;
/POS
P[1]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 900.000  mm,\tY = -300.000  mm,\tZ = 1100.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
P[2]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 900.000  mm,\tY = -300.000  mm,\tZ = 850.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
P[3]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 900.000  mm,\tY = -300.000  mm,\tZ = 1000.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
/END
""",
    "PLACE.ls": """/PROG  PLACE
/ATTR
OWNER       = MNEDITOR;
COMMENT     = "放置";
PROG_SIZE   = 0;
CREATE      = DATE 26-02-11  TIME 09:15:02;
MODIFIED    = DATE 26-02-11  TIME 09:15:02;
FILE_NAME   = ;
VERSION     = 0;
LINE_COUNT  = 0;
MEMORY_SIZE = 0;
PROTECT     = READ_WRITE;
TCD:  STACK_SIZE = 0,  TASK_PRIORITY = 50,  TIME_SLICE = 0,
      BUSY_LAMP_OFF = 0,  ABORT_REQUEST = 0,  PAUSE_REQUEST = 0;
DEFAULT_GROUP = *,*,*,*,*;
CONTROL_CODE = 00000000 00000000;
/MN
   1:  ! 移动到放置位 ;
   2:  J P[1] 100% CNT100 ;
   3:  L P[2] 400mm/sec FINE ;
   4:  DO[1]=OFF ;
   5:  WAIT DI[2]=OFF ;
   6:  L P[3] 400mm/sec CNT50 ;
   7:  TIMER[1]=START ;
   8:  FOR R[1]=1 TO 3 ;
   9:  DO[2]=ON ;
  10:  ENDFOR ;
  11:  END ;
/POS
P[1]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 400.000  mm,\tY = 350.000  mm,\tZ = 1150.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
P[2]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 400.000  mm,\tY = 350.000  mm,\tZ = 800.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
P[3]{
   GP1:
\tUF : 0, UT : 1,\t\tCONFIG : 'N U T, 0, 0, 0',
\tX = 400.000  mm,\tY = 350.000  mm,\tZ = 900.000  mm,
\tW = 180.000 deg,\tP = 0.000 deg,\tR = 0.000 deg
};
/END
""",
}


class Document:
    """One open program.

    对应原文 app/ui/components/editor/program_document.py 的 ProgramDocument（第 63 轮
    核过名字）：原文那个类管的东西多得多——displayContent / cleanContent 用 LSParser 互转、
    isModified 脏标记、remoteBaseline 与 canonical 哈希（用来判断「远端改过没有」）、
    registerView / unregisterView 一份文档挂多个视图、setSyntaxHidden 藏掉 /MN、/POS、
    lineChangeState 分黄（本地改过）绿（远端改过）两种足迹、uploadState。
    复刻这边只有 name / group / path / text（等于 displayContent）/ saved（等于 cleanContent
    的基准）三件：脏标记用 dirty，互转用本文件顶上的 to_display / to_save。
    差别：没有远端基线和哈希、没有一份文档多视图、没有黄绿两种足迹、没有上传状态，
    所以「远端改过」这种判断复刻做不了（见 COVERAGE.md「部分」）。
    """

    def __init__(self, name, text, group="Local: 示例程序", path=None):
        self.name = name
        self.group = group
        self.path = path
        self.text = to_display(text)
        self.saved = self.text
        # 复刻新增（第 65 轮）：会话起点版本 —— 打开时的样子，之后不再变。
        # 原文 ProgramDocument 拿它做「我的修改」的左栏（program_diff_dialog 里的
        # session_origin_raw / 会话起点版本），所以比较窗口要的是它，不是 saved。
        self.origin = self.text

    @property
    def dirty(self):
        return self.text != self.saved

    @property
    def title(self):
        return ("● " if self.dirty else "") + self.name

    def mark_saved(self):
        self.saved = self.text

    def save_to(self, path):
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(to_save(self.text))
        self.path = path
        self.name = os.path.basename(path)
        self.mark_saved()


def demo_documents():
    return [Document(name, text) for name, text in DEMO_PROGRAMS.items()]
