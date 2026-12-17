# -*- coding: utf-8 -*-
"""程序与任务的网页操作：原文 app/core/fanuc/program_operations.py。

原文是一个混入类 ``ProgramOperationsMixin``（第 22 行），十个方法都挂在
``FanucWebserverTool`` 上，靠 ``self.robot_ip``、``self.headers``、
``self._response_text(response)`` 三样东西跟控制器说话。逐字搬过来的部分：

| 原文方法 | 源行 | 干什么 |
| --- | --- | --- |
| parse_prgstate_tp_tasks | 23 | 纯文本：从 PRGSTATE.DG 的 TASK STATES 里挑出 TP 任务 |
| get_prgstate_tp_tasks | 79 | GET /MD/PRGSTATE.DG，超时 5 秒，交给上面那支 |
| txchgprg | 85 | GET /COMET/rpc?func=TXCHGPRG&prog_name=…，结果 "0x0" 算成功 |
| set_prog_comment | 101 | 先写 FVTOOL 的 RPC_CHINESE，再 GET func=setprogcom |
| get_prog_comment | 115 | GET func=getprogcom，状态是 " 200" 才取 value |
| get_program_comments | 128 | 抓 INDEX_TP.HTM 的程序注释，重试 3 次、超时 15 秒 |
| get_all_program_name | 173 | 抓 INDEX_TP.HTM 的 TP 程序名（去掉 .TP） |
| get_all_karel_name | 191 | 抓 INDEX_VR.HTM 的 KAREL 程序名（去掉 .VR） |

原文这个模块里还有两支 ``new_get_all_program``（第 220 行）与
``get_all_macro_program``（第 236 行），复刻更早的轮次已经分别搬成
``programs.py`` 与 ``device.py`` 里的纯函数，这里不再重复。

三处跟原文不一样，都是复刻自己的地基不同，不是漏搬：

1. 原文用 ``requests``；复刻的传输层是 ``http.client``（见 ``fanucweb.WebServer``）。
   所以这里留了一个 ``transport`` 缝：默认走真 HTTP，自测时塞一个假传输层，
   不用控制器也能验重试、报错措辞和网址。原文四类异常（requests 的 Timeout /
   HTTPError / ConnectionError / RequestException）在这里换成同名的四个本地类，
   分流顺序与措辞逐字照抄。
2. 原文 ``set_prog_comment`` 头一步要写 KAREL 变量（``set_var_value('FVTOOL',
   'RPC_CHINESE', comment)``）。第 162 轮起这一步交给第 161 轮搬的那套真 RPC
   （``fanuc_status.set_var_value``，也就是 ``VMIP_WRITEVA``）：构造时给 ``tool=``
   就用它，值同时仍记在 ``self.variables`` 里备查；没给 tool 就只在本地记一笔。
3. ``get_all_karel_name`` 见到 FVTOOL 会调 ``check_fvtool_version()`` 查版本。第 162
   轮起接到 ``fanuc_status.check_fvtool_version``（GET ``/KAREL/FVTOOL?func=getver``，
   控制器答 ' 200' 才取 value）；它要是抛异常，这支照原文把 FVTOOL 从名单里剔掉。
   上面两条都还没对着真机器人跑过——复刻这边没有可连的控制器，这一点照实说。

自测：``python -u -X utf8 fanucprograms.py``（不联网，用假传输层）。
"""

import gzip
import html
import http.client
import json
import logging
import re
import socket
import time
import urllib.parse

from fanucweb import headers_for, response_text

logger = logging.getLogger(__name__)

SOURCE = "app/core/fanuc/program_operations.py"

# ------------------------------------------------------------------- the paths
# 原文都是 'http://' + self.robot_ip + 下面这串；端口不另加（走 80）。
PRGSTATE_PATH = "/MD/PRGSTATE.DG"
TXCHGPRG_PATH = "/COMET/rpc?func=TXCHGPRG&prog_name="
FVTOOL_PATH = "/KAREL/FVTOOL"
INDEX_TP_PATH = "/MD/INDEX_TP.HTM"
INDEX_VR_PATH = "/MD/INDEX_VR.HTM"

# ---------------------------------------------------------------- the numbers
# get_prgstate_tp_tasks / txchgprg 都写死 5 秒；get_program_comments 是
# ``timeout, max_attempts = 15, 3``，第 attempt 次失败后睡 attempt 秒（1、2）。
RPC_TIMEOUT = 5
COMMENT_TIMEOUT = 15
COMMENT_ATTEMPTS = 3

# ----------------------------------------------------------------- the statuses
# FVTOOL 的两支比的是带前导空格的 ' 200'；TXCHGPRG 比的是 '0x0'。照抄。
RPC_OK = " 200"
TXCHGPRG_OK = "0x0"

# ------------------------------------------------------------------ the regexes
# 程序名那两列：名字在第一个 <A> 里，第二列是链接，第三列是注释（可能包 <I>）。
LINK_ROW = r'<A HREF=".*?">(.*?)</A></TD><TD align=center>'
COMMENT_ROW = (r'<TD[^>]*><A HREF="[^"]*">([^<]+)</A></TD>\s*'
               r'<TD[^>]*><A HREF="[^"]*">([^<]+)</A></TD>\s*'
               r'<TD[^>]*>(?:<I>)?([^<]*?)(?:</I>)?</TD>')
# 整页里只要出现 .TP / .LS 或一张表，就算「页面正常只是没有注释」；
# 两样都没有才认成「内容不完整或格式无法识别」。
LOOKS_LIKE_PROGRAMS = r"\.(?:TP|LS)\b"
LOOKS_LIKE_TABLE = r"<TABLE\b[^>]*>.*?</TABLE\s*>"
# TASK STATES 取到 PROGRAM STATES 之前（或整页末尾）。
TASK_SECTION = r"(?ms)TASK STATES:\s*(.*?)(?:^PROGRAM STATES:|\Z)"
# 一个任务块：任务号、任务名，然后要么 "RUNNING @ 12 in MAIN of PROG"，
# 要么 "status = ..."；块尾停在下一条任务开头或文本末尾。原文是 VERBOSE
# 多行写法，空白都不算数。
TASK_BLOCK = r"""(?ms)
                ^\s*(?P<task_no>\d+)\s+
                (?P<task_name>\S+)\s+
                (?:
                    (?P<run_state>RUNNING|PAUSED)\s+@\s+
                    (?P<run_line>\d+)\s+in\s+
                    (?P<run_routine>\S+)\s+of\s+
                    (?P<run_program>\S+)
                  |
                    status\s*=\s*(?P<status>\S+)
                )
                .*?
                (?=
                    ^\s*\d+\s+\S+\s+(?:(?:RUNNING|PAUSED)\s+@|status\s*=)
                    |
                    \Z
                )
            """
# 块里的历史行：哪一行、跑哪个程序、什么类型。
TASK_HISTORY = (r"(?m)^Line:\s*(?P<line>\d+)\s+Program:\s*(?P<program>\S+)"
                r"\s+Type:\s*(?P<type>\S+)\s*$")

# ----------------------------------------------------------------- the wordings
INCOMPLETE_PAGE = "程序注释页面内容不完整或格式无法识别"
REASON_TIMEOUT = "请求超时（%d 秒）"
REASON_HTTP = "机器人网页返回 HTTP %d"
REASON_CONNECTION = "无法连接机器人网页服务或连接已中断"
REASON_REQUEST = "程序注释页面请求异常"
WARNING_ATTEMPT = "获取程序注释失败（第 %d/%d 次）：%s"
GAVE_UP = "已尝试 %d 次，%s。"
GOT_COMMENTS = "获取到 %d 条程序注释"
TXCHGPRG_DONE = "TXCHGPRG 调用完成: prog_name=%s, status=%s"
TXCHGPRG_FAILED = "TXCHGPRG 调用失败: prog_name=%s, error=%s"
EMPTY_NAME = "<空>"

# ------------------------------------------------------------- what to leave out
# TP 名单里这五个是控制器自己的工具程序，不给人看。
SKIP_TP = ("GETDATA.TP", "REQMENU.TP", "SENDDATA.TP", "SENDEVNT.TP",
           "SENDSYSV.TP")
# 名字里带它的是备份出来的，也不要。
HIDDEN_MARK = "BCKED"


# ---------------------------------------------------------------- the exceptions
class ProgramRequestError(Exception):
    """原文 requests.RequestException 那一格：请求本身出问题。"""


class ProgramTimeout(ProgramRequestError):
    """原文 requests.Timeout：超时。"""


class ProgramHTTPError(ProgramRequestError):
    """原文 requests.HTTPError：对方回了 4xx/5xx。"""

    def __init__(self, status):
        ProgramRequestError.__init__(self, REASON_HTTP % (status,))
        self.status = status


class ProgramConnectionError(ProgramRequestError):
    """原文 requests.ConnectionError：连不上或中途断了。"""


def fv_tool_path(**params):
    """``/KAREL/FVTOOL?func=…&prog_name=…``（requests 的 params 也是这样编）。"""
    return FVTOOL_PATH + "?" + urllib.parse.urlencode(params)


class Programs(object):
    """One controller's programs: names, comments, task states, TXCHGPRG.

    ``web`` is anything carrying ``ip``, ``user``, ``password`` and ``port``
    (the rebuild's ``fanucweb.WebServer`` does).  ``transport`` is
    ``(path, timeout) -> text``; left out, it is a real HTTP GET.
    """

    def __init__(self, web, transport=None, sleep=None, log=None, tool=None):
        self.web = web
        self.ip = getattr(web, "ip", web)
        self.user = getattr(web, "user", "")
        self.password = getattr(web, "password", "")
        self.port = getattr(web, "port", 80)
        self.transport = transport or getattr(web, "transport", None) or self._get
        self.sleep = sleep or time.sleep
        self.log = log or logger
        # set_prog_comment 头一步写的那两个 KAREL 变量，记在这儿留个底。
        self.variables = {}
        # 第 162 轮：写 KAREL 变量、查 FVTOOL 版本这两支交给真 RPC 那一套
        # （fanuc_status.RobotStatus）；没给就还按老办法，只在本地记一笔。
        self.tool = tool or getattr(web, "tool", None)

    # ------------------------------------------------------------- the plumbing
    def _get(self, path, timeout=None):
        """One GET, the page as text; the four reasons come back as exceptions."""
        connection = http.client.HTTPConnection(self.ip, self.port or 80,
                                                timeout=timeout)
        try:
            connection.request("GET", path,
                               headers=headers_for(self.ip, self.user,
                                                   self.password, self.port))
            answer = connection.getresponse()
            raw = answer.read()
            if (answer.getheader("Content-Encoding") or "").lower() == "gzip":
                raw = gzip.decompress(raw)
            if answer.status >= 400:
                raise ProgramHTTPError(answer.status)
            return response_text(raw, answer.getheader("Content-Type") or "")
        except socket.timeout:
            raise ProgramTimeout(REASON_TIMEOUT % (timeout,))
        except (OSError, http.client.HTTPException) as error:
            raise ProgramConnectionError(str(error))
        finally:
            connection.close()

    def text(self, path, timeout=None):
        """The page's text through whichever transport this object has."""
        return self.transport(path, timeout)

    # --------------------------------------------------------------- the hooks
    def set_var_value(self, owner, name, value):
        """原文写控制器的 KAREL 变量（例如 FVTOOL 的 RPC_CHINESE）。

        第 162 轮起有 ``tool`` 就交给它发真的 ``VMIP_WRITEVA``（第 161 轮搬的那支），
        没给 ``tool`` 就照老办法只在本地记一笔，不联网。值不论哪条路都留在
        ``self.variables`` 里，方便自测和界面回看。
        """
        self.variables[(owner, name)] = value
        if self.tool is not None:
            return self.tool.set_var_value(owner, name, value)
        return True

    def check_fvtool_version(self):
        """查 FVTOOL 的版本（原文 get_all_karel_name 里那一步）。

        有 ``tool`` 就走 ``fanuc_status.check_fvtool_version``（GET
        ``/KAREL/FVTOOL?func=getver``）；没有就返回 None，跟老行为一样。
        """
        if self.tool is not None:
            return self.tool.check_fvtool_version()
        return None

    # ----------------------------------------------------------- the task states
    def parse_prgstate_tp_tasks(self, content):
        """解析 PRGSTATE.DG 中 TASK STATES 里的 TP 任务状态。（原文第 23 行）"""
        plain = html.unescape(re.sub(r"<[^>]+>", "", content or ""))
        section = re.search(TASK_SECTION, plain)
        if not section:
            return []
        blocks = re.compile(TASK_BLOCK, re.VERBOSE)
        history = re.compile(TASK_HISTORY)
        tasks = []
        for block in blocks.finditer(section.group(1)):
            row = history.search(block.group(0))
            if not row:
                continue
            program_type = row.group("type").strip().upper()
            if program_type != "TP":
                continue
            status = (block.group("run_state") or block.group("status")
                      or "").strip().upper()
            tasks.append({
                "task_no": int(block.group("task_no")),
                "task_name": block.group("task_name").strip().upper(),
                "status": status,
                "line": int(row.group("line")),
                "program": row.group("program").strip().upper(),
                "current_program": (block.group("run_program")
                                    or "").strip().upper(),
                "type": program_type,
            })
        return tasks

    def get_prgstate_tp_tasks(self):
        """GET /MD/PRGSTATE.DG（超时 5 秒），再挑出 TP 任务。（原文第 79 行）"""
        return self.parse_prgstate_tp_tasks(self.text(PRGSTATE_PATH, RPC_TIMEOUT))

    # ------------------------------------------------------------- TXCHGPRG
    def txchgprg(self, prog_name=""):
        """让控制器切到某个程序；成功返回 True。（原文第 85 行）"""
        try:
            encoded = urllib.parse.quote(str(prog_name))
            data = json.loads(self.text(TXCHGPRG_PATH + encoded, RPC_TIMEOUT))
            status = data["FANUC"]["RPC"][0].get("status")
            self.log.info(TXCHGPRG_DONE % (prog_name or EMPTY_NAME, status))
            return status == TXCHGPRG_OK
        except Exception as error:
            self.log.warning(TXCHGPRG_FAILED % (prog_name or EMPTY_NAME, error))
            return False

    # ------------------------------------------------------------- comments RPC
    def set_prog_comment(self, prog_name, comment):
        """写一个程序的注释；控制器答 ' 200' 才算成。（原文第 101 行）"""
        self.set_var_value("FVTOOL", "RPC_CHINESE", comment)
        data = json.loads(self.text(fv_tool_path(func="setprogcom",
                                                prog_name=prog_name)))
        return data["FVTOOL"]["RPC"]["status"] == RPC_OK

    def get_prog_comment(self, prog_name):
        """读一个程序的注释；答不出 ' 200' 就回空串。（原文第 115 行）"""
        data = json.loads(self.text(fv_tool_path(func="getprogcom",
                                                prog_name=prog_name)))
        if data["FVTOOL"]["RPC"]["status"] == RPC_OK:
            return data["FVTOOL"]["RPC"]["value"]
        return ""

    # --------------------------------------------------------- the comments page
    def get_program_comments(self):
        """INDEX_TP.HTM 上每行的注释，键是「名字.LS」。（原文第 128 行）

        最多试 3 次，每次 15 秒；第 n 次失败后睡 n 秒。三次都不成就抛
        RuntimeError，正文是「已尝试 3 次，<原因>。」
        """
        for attempt in range(1, COMMENT_ATTEMPTS + 1):
            try:
                page = self.text(INDEX_TP_PATH, COMMENT_TIMEOUT)
                rows = re.findall(COMMENT_ROW, page, re.IGNORECASE)
                if not rows:
                    looks_fine = (re.search(LOOKS_LIKE_PROGRAMS, page,
                                            re.IGNORECASE)
                                  or re.search(LOOKS_LIKE_TABLE, page,
                                               re.IGNORECASE | re.DOTALL))
                    if not looks_fine:
                        raise ValueError(INCOMPLETE_PAGE)
                comments = {}
                for tp_name, ls_name, comment in rows:
                    comment = html.unescape(comment).replace("\xa0", " ").strip()
                    if not comment:
                        continue
                    if ls_name.upper().endswith(".LS"):
                        comments[ls_name.upper()] = comment
                    if not tp_name.upper().endswith(".TP"):
                        continue
                    base = tp_name.upper().replace(".TP", "")
                    if base in {key.replace(".LS", "") for key in comments}:
                        continue
                    comments[base + ".LS"] = comment
                self.log.info(GOT_COMMENTS % (len(comments),))
                return comments
            except (ProgramRequestError, ValueError) as error:
                if isinstance(error, ProgramTimeout):
                    reason = REASON_TIMEOUT % (COMMENT_TIMEOUT,)
                elif isinstance(error, ProgramHTTPError):
                    reason = REASON_HTTP % (error.status,)
                elif isinstance(error, ProgramConnectionError):
                    reason = REASON_CONNECTION
                elif isinstance(error, ProgramRequestError):
                    reason = REASON_REQUEST
                else:
                    reason = str(error)
                self.log.warning(WARNING_ATTEMPT % (attempt, COMMENT_ATTEMPTS,
                                                    reason))
                if attempt == COMMENT_ATTEMPTS:
                    raise RuntimeError(GAVE_UP % (COMMENT_ATTEMPTS, reason)) from error
                self.sleep(attempt)
        return None

    # ------------------------------------------------------------- the name lists
    def get_all_program_name(self):
        """INDEX_TP.HTM 上的 TP 程序名，去掉 .TP。（原文第 173 行）"""
        data = self.text(INDEX_TP_PATH)
        names = re.findall(LINK_ROW, data)
        kept = []
        for program in names:
            if program in SKIP_TP:
                continue
            if (HIDDEN_MARK in program or ".LS" in program
                    or ".DF" in program):
                continue
            kept.append(program.replace(".TP", ""))
        return kept

    def get_all_karel_name(self):
        """INDEX_VR.HTM 上的 KAREL 程序名，去掉 .VR。（原文第 191 行）

        名单里有 FVTOOL 就去查一次它的版本；那一步抛错就把 FVTOOL 剔掉。
        """
        data = self.text(INDEX_VR_PATH)
        names = re.findall(LINK_ROW, data)
        karel = []
        for program in names:
            if (HIDDEN_MARK in program or ".VA" in program
                    or ".DF" in program):
                continue
            karel.append(program.replace(".VR", ""))
        try:
            if "FVTOOL" in karel:
                self.check_fvtool_version()
        except Exception:
            return [name for name in karel if name != "FVTOOL"]
        return karel


# ------------------------------------------------------------------------- self
def _selfcheck():
    """Everything that can be checked without a controller."""

    def check(label, got, want):
        print("%-42s %s" % (label, "ok" if got == want
                            else "FAILED %r != %r" % (got, want)))
        return got == want

    class Owner(object):
        ip = "10.0.0.5"
        user = "U"
        password = "P"
        port = 80

    class Fake(object):
        """A transport that answers from a table and records the paths."""

        def __init__(self, pages, fail=None, boom=False):
            self.pages = pages
            self.fail = fail
            self.boom = boom
            self.asked = []

        def __call__(self, path, timeout=None):
            self.asked.append((path, timeout))
            if self.boom:
                raise ProgramConnectionError("boom")
            if self.fail:
                raise self.fail
            for start, page in self.pages:
                if path.startswith(start):
                    return page
            return ""

    class Quiet(object):
        def __init__(self):
            self.info_log = []
            self.warning_log = []

        def info(self, text):
            self.info_log.append(text)

        def warning(self, text):
            self.warning_log.append(text)

    ok = 0
    total = 0

    def one(label, got, want):
        nonlocal ok, total
        total += 1
        if check(label, got, want):
            ok += 1

    # the paths
    one("PRGSTATE 路径", PRGSTATE_PATH, "/MD/PRGSTATE.DG")
    one("TXCHGPRG 路径", TXCHGPRG_PATH,
        "/COMET/rpc?func=TXCHGPRG&prog_name=")
    one("FVTOOL 路径", FVTOOL_PATH, "/KAREL/FVTOOL")
    one("TP 名单路径", INDEX_TP_PATH, "/MD/INDEX_TP.HTM")
    one("KAREL 名单路径", INDEX_VR_PATH, "/MD/INDEX_VR.HTM")
    one("RPC 超时", RPC_TIMEOUT, 5)
    one("注释超时", COMMENT_TIMEOUT, 15)
    one("注释重试", COMMENT_ATTEMPTS, 3)
    one("RPC 状态带前导空格", RPC_OK, " 200")
    one("TXCHGPRG 成功码", TXCHGPRG_OK, "0x0")
    one("五个工具程序", len(SKIP_TP), 5)
    one("fv_tool_path", fv_tool_path(func="getprogcom", prog_name="P1.LS"),
        "/KAREL/FVTOOL?func=getprogcom&prog_name=P1.LS")

    # the TP name list
    tp_page = ('<A HREF="a">GETDATA.TP</A></TD><TD align=center>[1]'
               '<A HREF="b">MAIN.TP</A></TD><TD align=center>[2]'
               '<A HREF="c">BCKED_OLD.TP</A></TD><TD align=center>[3]'
               '<A HREF="d">WELD.LS</A></TD><TD align=center>[4]'
               '<A HREF="e">ARC.DF</A></TD><TD align=center>[5]'
               '<A HREF="f">HOME.TP</A></TD><TD align=center>[6]')
    fake = Fake([(INDEX_TP_PATH, tp_page)])
    programs = Programs(Owner, transport=fake)
    one("TP 名单只剩两支", programs.get_all_program_name(), ["MAIN", "HOME"])
    one("TP 名单没带超时", [t for _, t in fake.asked], [None])

    # the KAREL name list
    karel_page = ('<A HREF="a">FVTOOL.VR</A></TD><TD align=center>[1]'
                  '<A HREF="b">COMSET.PC</A></TD><TD align=center>[2]'
                  '<A HREF="c">BCKED_X.VR</A></TD><TD align=center>[3]'
                  '<A HREF="d">KAREL1.VA</A></TD><TD align=center>[4]'
                  '<A HREF="e">VISION.VR</A></TD><TD align=center>[5]')
    programs = Programs(Owner, transport=Fake([(INDEX_VR_PATH, karel_page)]))
    one("KAREL 名单", programs.get_all_karel_name(), ["FVTOOL", "COMSET.PC",
                                                     "VISION"])

    def angry():
        raise RuntimeError("查版本失败")

    programs = Programs(Owner, transport=Fake([(INDEX_VR_PATH, karel_page)]))
    programs.check_fvtool_version = angry
    one("查版本失败就剔掉 FVTOOL", programs.get_all_karel_name(),
        ["COMSET.PC", "VISION"])

    # the comments page
    comment_page = (
        '<TR><TD><A HREF="x">MAIN.TP</A></TD><TD><A HREF="y">MAIN.LS</A></TD>'
        '<TD>主程序</TD></TR>'
        '<TR><TD><A HREF="x">WELD.TP</A></TD><TD><A HREF="y">WELD.TP</A></TD>'
        '<TD><I>焊接&nbsp;二</I></TD></TR>'
        '<TR><TD><A HREF="x">HOME.TP</A></TD><TD><A HREF="y">OTHER.LS</A></TD>'
        '<TD>   </TD></TR>')
    quiet = Quiet()
    programs = Programs(Owner, transport=Fake([(INDEX_TP_PATH, comment_page)]),
                        log=quiet)
    comments = programs.get_program_comments()
    one("注释：总数", len(comments), 2)
    one("注释：LS 那行", comments.get("OTHER.LS"), None)
    one("注释：TP 落到 base+LS", comments.get("WELD.LS"), "焊接 二")
    one("注释：同一支 LS 只留一行", sorted(comments), ["MAIN.LS", "WELD.LS"])
    one("注释：日志", quiet.info_log, ["获取到 2 条程序注释"])

    # an empty page that really is empty → three tries, then RuntimeError
    quiet = Quiet()
    sleeps = []
    programs = Programs(Owner, transport=Fake([(INDEX_TP_PATH, "<html></html>")]),
                        sleep=sleeps.append, log=quiet)
    try:
        programs.get_program_comments()
        message = None
    except RuntimeError as error:
        message = str(error)
    one("空页面报错", message,
        "已尝试 3 次，程序注释页面内容不完整或格式无法识别。")
    one("睡 1 秒再 2 秒", sleeps, [1, 2])
    one("三次都记了警告", len(quiet.warning_log), 3)
    one("第一次的警告", quiet.warning_log[0],
        "获取程序注释失败（第 1/3 次）：程序注释页面内容不完整或格式无法识别")

    # a page with a table but no rows is fine: no comment at all
    programs = Programs(Owner, transport=Fake([(INDEX_TP_PATH,
                                                "<TABLE><TR></TR></TABLE>")]),
                        log=Quiet())
    one("有表没注释 → 空字典", programs.get_program_comments(), {})

    # the four reasons
    for label, error, want in (
            ("超时那一句", ProgramTimeout("x"), "请求超时（15 秒）"),
            ("HTTP 那一句", ProgramHTTPError(500), "机器人网页返回 HTTP 500"),
            ("连不上那一句", ProgramConnectionError("x"),
             "无法连接机器人网页服务或连接已中断"),
            ("其它请求那一句", ProgramRequestError("x"), "程序注释页面请求异常")):
        programs = Programs(Owner, transport=Fake([], fail=error),
                            sleep=lambda seconds: None, log=Quiet())
        try:
            programs.get_program_comments()
            got = None
        except RuntimeError as raised:
            got = str(raised)
        one(label, got, "已尝试 3 次，%s。" % (want,))

    # TXCHGPRG
    fake = Fake([("/COMET/rpc", '{"FANUC": {"RPC": [{"status": "0x0"}]}}')])
    quiet = Quiet()
    programs = Programs(Owner, transport=fake, log=quiet)
    one("TXCHGPRG 成功", programs.txchgprg("MAIN"), True)
    one("TXCHGPRG 带 5 秒超时", fake.asked, [("/COMET/rpc?func=TXCHGPRG"
                                              "&prog_name=MAIN", 5)])
    one("TXCHGPRG 名字转义", Programs(Owner,
                                   transport=Fake([("/COMET/rpc",
                                                    '{"FANUC": {"RPC": '
                                                    '[{"status": "0x1"}]}}')])
                                   ).txchgprg("A B"), False)
    quiet = Quiet()
    programs = Programs(Owner, transport=Fake([], fail=ProgramConnectionError("x")),
                        log=quiet)
    one("TXCHGPRG 失败回 False", programs.txchgprg(""), False)
    one("TXCHGPRG 失败留一句", quiet.warning_log[0].startswith(
        "TXCHGPRG 调用失败: prog_name=<空>, error="), True)

    # the FVTOOL comment RPC
    programs = Programs(Owner, transport=Fake(
        [("/KAREL/FVTOOL?func=",
          '{"FVTOOL": {"RPC": {"status": " 200", "value": "主程序"}}}')]))
    one("写注释成功", programs.set_prog_comment("MAIN.LS", "主程序"), True)
    one("写注释先落到变量", programs.variables[("FVTOOL", "RPC_CHINESE")], "主程序")
    one("读注释", programs.get_prog_comment("MAIN.LS"), "主程序")
    programs = Programs(Owner, transport=Fake(
        [("/KAREL/FVTOOL?func=", '{"FVTOOL": {"RPC": {"status": " 500"}}}')]))
    one("状态不是 ' 200' 就回空", programs.get_prog_comment("MAIN.LS"), "")

    # the task states
    page = """PRGSTATE.DG

TASK STATES:

  1 TP_MAIN RUNNING @ 12 in MAIN of MAIN Prog
Line:  12 Program: MAIN Type: TP
  2 KAREL status = PAUSED
Line:  3 Program: COMSET Type: PC

PROGRAM STATES:
"""
    tasks = Programs(Owner).parse_prgstate_tp_tasks(page)
    one("任务只挑 TP", len(tasks), 1)
    one("任务号", tasks[0]["task_no"], 1)
    one("任务名大写", tasks[0]["task_name"], "TP_MAIN")
    one("运行状态", tasks[0]["status"], "RUNNING")
    one("行号", tasks[0]["line"], 12)
    one("程序名", tasks[0]["program"], "MAIN")
    one("当前程序", tasks[0]["current_program"], "MAIN")
    one("字段顺序", list(tasks[0]),
        ["task_no", "task_name", "status", "line", "program",
         "current_program", "type"])
    one("没有 TASK STATES → 空", Programs(Owner).parse_prgstate_tp_tasks("x"), [])
    one("第二个块是 status= 也要认",
        Programs(Owner).parse_prgstate_tp_tasks(
            "TASK STATES:\n 7 TP_2 status = PAUSED\nLine: 4 Program: P2 Type: TP\n"
        )[0]["status"], "PAUSED")

    fake = Fake([(PRGSTATE_PATH, page)])
    programs = Programs(Owner, transport=fake)
    one("GET 任务状态走 5 秒", len(programs.get_prgstate_tp_tasks()), 1)
    one("任务状态那次请求", fake.asked, [(PRGSTATE_PATH, 5)])

    # -- 第 162 轮：这两支接上第 161 轮那套真 RPC（VMIP_WRITEVA / func=getver） --
    import fanuc_status

    class StatusFake(object):
        """fanuc_status 那套的传输层：收（整条网址, 方法, 超时），回 Answer。"""

        def __init__(self, pages, fail=None):
            self.pages = pages
            self.fail = fail
            self.asked = []

        def __call__(self, url, method=None, timeout=None):
            self.asked.append((url, method, timeout))
            if self.fail:
                raise self.fail
            for start, body in self.pages:
                if start in url:
                    return fanuc_status.Answer(200, body)
            return fanuc_status.Answer(200,
                                       '{"FANUC": {"RPC": [{"status": "0x0"}]}}')

    granted = '{"FVTOOL": {"RPC": {"status": " 200", "value": "V1.02"}}}'
    status = StatusFake([("func=getver", granted)])
    tool = fanuc_status.RobotStatus(Owner, transport=status)
    one("查 FVTOOL 版本走真 RPC", Programs(Owner, tool=tool).check_fvtool_version(),
        "V1.02")
    one("查版本那条网址", status.asked,
        [("http://10.0.0.5/KAREL/FVTOOL?func=getver", None, 5)])
    one("没给 tool 就不查（老行为）", Programs(Owner).check_fvtool_version(), None)

    spoken = "主程序"
    status = StatusFake([])
    tool = fanuc_status.RobotStatus(Owner, transport=status)
    tool.robot_version = 9.5
    programs = Programs(Owner, tool=tool)
    one("写 KAREL 变量走真 RPC",
        programs.set_var_value("FVTOOL", "RPC_CHINESE", spoken), True)
    one("写变量那条网址", status.asked[0][0],
        "http://10.0.0.5/comet/rpc?func=VMIP_WRITEVA&prog_name=FVTOOL"
        "&var_name=RPC_CHINESE&value=" + urllib.parse.quote(spoken.encode("gbk")))
    one("写变量那条超时", status.asked[0][2], 5)
    one("值也留在本地", programs.variables[("FVTOOL", "RPC_CHINESE")], spoken)

    web_like = type("WebLike", (object,),
                    {"ip": "10.0.0.5", "port": 80, "tool": tool})()
    one("tool 也能从 web 上取", Programs(web_like).tool is tool, True)

    status = StatusFake([], fail=ProgramConnectionError("down"))
    programs = Programs(Owner, transport=Fake([(INDEX_VR_PATH, karel_page)]),
                        tool=fanuc_status.RobotStatus(Owner, transport=status))
    one("真工具连不上就剔掉 FVTOOL", programs.get_all_karel_name(),
        ["COMSET.PC", "VISION"])

    print("%d/%d 项通过" % (ok, total))
    return 0 if ok == total else 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    raise SystemExit(_selfcheck())
