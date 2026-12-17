"""Talking to the controller's web server: reading its pages, reading and
writing one signal over its RPC endpoint.

The original keeps this in two modules (see MECHANICS.md §123):

    app/core/fanuc/fanuc_webserver_tool.py   module 9,147 bytes, 8 code objects
        __init__ line 24   the request headers it sends with every page
        read_support_type line 71      GET /KAREL/ComLinks, pulls the <h3> line
        check_connect_status line 104  GET /KAREL/ComLinks, 401 / 403 / 404
        str_encode line 120            a GB2312 percent-encoded query value
        _response_text line 131        works out which encoding a page is in
        check_result line 206          the RPC result "0x0" means it worked

    app/core/fanuc/io_operations.py          module 5,585 bytes, 9 code objects
        _repair_latin1_gbk_comment line 23   undo a double-encoded comment
        get_io_status line 43          GET /comet/rpc?func=IOVALRD&type=…&index=…
        set_io_value line 55           GET /comet/rpc?func=IOVALSET&…&value=…
        get_io_status_list line 71     read the summary page into rows
        get_support_io_type line 106   which signal names the page uses

Every literal below was read out of those two modules' code objects.  What is
marked INFERRED is the order of steps, which the compiled code states but the
constant pool alone does not spell out.

Nothing here is imported by the window, so the interface does not change.  And
nothing has been tried against a real controller: no robot is on this computer,
so the tests run against a small stand-in server instead (see
_study/tmp60/_verify152.py).
"""

import base64
import gzip
import json
import http.client
import re
import socket
import urllib.parse

# ---------------------------------------------------------------- the headers
# fanuc_webserver_tool.py:24.  The Connection value really is these nine
# letters — the original is missing the final "e" — so it is copied as it
# stands rather than tidied up.
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/86.0.4240.198 Safari/537.36")
REFERER = "http://192.168.0.99/karel/ComGet?sFc=33"
ACCEPT = ("text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
          "image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9")
ACCEPT_ENCODING = "gzip, deflate"
CONNECTION = "keep-aliv"

# The original writes these keys in mixed case: "user-agent" and
# "accept-encoding" lower, the rest capitalised.  urllib treats header names
# case-insensitively, so the spelling is kept only to stay readable.
HEADER_NAMES = ("Host", "Referer", "user-agent", "Accept", "Accept-Encoding",
                "accept-encoding", "Authorization", "Connection")

# io_operations.py:43 and :55 — the RPC endpoint wants these two words only.
RPC_HEADERS = {"FANUC": "RPC"}

# --------------------------------------------------------------- the addresses
IO_READ_PATH = "/comet/rpc?func=IOVALRD&type="
IO_WRITE_PATH = "/comet/rpc?func=IOVALSET&type="
SUMMARY_PAGE = "/MD/SUMMARY.DG"
SUPPORT_PAGE = "/KAREL/ComLinks"
SUPPORT_HEADING = re.compile(r"<h3>(.*)</h3>")

# ------------------------------------------------------------- what it answers
# The texts are the module's own constants.  Five of them sit in the file with
# their number in front, so those numbers are the ones used; the author's own
# docstring numbers the same five one higher, which is left as it is.
STATUS_TEXT = {
    200: "机器人连接成功",
    401: "用户名或密码错误",
    403: "HTTP请求被拒绝",
    500: "未知错误",
    501: "缺少COMSET.PC程序",
    502: "不支持读取",
    503: "不支持写入",
    504: "不支持删除",
    505: "IO读取失败",
    506: "IO赋值失败",
}
STATUS_WITH_NUMBER = ("502 不支持读取", "503 不支持写入", "504 不支持删除",
                      "505 IO读取失败", "506 IO赋值失败")
# A constant whose code is not stated anywhere in the module.
STATUS_NO_OPERATION = "无操作类型"
RESULT_OK = "0x0"
RESULT_FAILED = "IO操作失败，请检查IO状态，或者检查IO是否存在"

# ----------------------------------------------------------- reading the pages
BOM_UTF8 = b"\xef\xbb\xbf"
BOM_UTF16_LE = b"\xff\xfe"
BOM_UTF16_BE = b"\xfe\xff"
CHARSET = re.compile(r"charset=[\"']?([\w-]+)", re.IGNORECASE)
# "requests" fills these in when the page names no encoding, so a page that
# says one of them is not really saying anything.
SAYS_NOTHING = ("iso-8859-1", "iso_8859_1", "windows-1252", "cp1252",
                "latin1", "latin-1", "ascii")

# ------------------------------------------------------------ reading the rows
# io_operations.py:71 — two spaces before the comment, and the line must end.
IO_ROW = re.compile(r"\[ *(\d+)\] *(ON|OFF|\d+)  (.*?)\n")
# ... and the flag page puts several on one line, so it needs a different one.
FLAG_ROW = re.compile(r"FLG\[\s*(\d+)\]\s+(ON|OFF)(.*?)(?=FLG\[|\r?\n|$)")
# io_operations.py:106 — which signal names appear, e.g. DO / GO / FLG.
IO_NAME = re.compile(r"(\w{2,4})\[ *\d+\]")

# Its two languages for the same thing; the page says one or the other.
LANGUAGE_NAMES = ("数值寄存器(R)", "Numeric Registers")

CJK_START, CJK_END = "㐀", "䶿"          # the rarer block
HAN_START, HAN_END = "一", "鿿"          # the everyday one


def basic_auth(user, password):
    """The Authorization value the original builds (fanuc_webserver_tool.py:24)."""
    token = ("%s:%s" % (user, password)).encode("utf-8")
    return "Basic " + base64.b64encode(token).decode("ascii")


def headers_for(ip, user="", password="", port=None):
    """The headers sent with every page request."""
    host = str(ip) if port in (None, 80) else "%s:%s" % (ip, port)
    return {
        "Host": host,
        "Referer": REFERER,
        "user-agent": USER_AGENT,
        "Accept": ACCEPT,
        "Accept-Encoding": ACCEPT_ENCODING,
        "Authorization": basic_auth(user, password),
        "Connection": CONNECTION,
    }


def response_text(raw, declared=""):
    """Work out which encoding a page is in and read it (line 131).

    The order is INFERRED from the constants alone: a byte-order mark wins,
    then an encoding the page declares of its own, then the charset= line
    inside the page, then the two encodings a Chinese controller writes in,
    then a last try that never fails.
    """
    if isinstance(raw, str):
        return raw
    raw = raw or b""
    if raw.startswith(BOM_UTF8):
        return raw.decode("utf-8-sig", "replace")
    if raw.startswith(BOM_UTF16_LE) or raw.startswith(BOM_UTF16_BE):
        return raw.decode("utf-16", "replace")
    said = (declared or "").strip().lower().replace("-", "_")
    said = said.replace("_", "-") if said else ""
    if said and said not in SAYS_NOTHING:
        try:
            return raw.decode(said)
        except (UnicodeDecodeError, LookupError):
            pass
    found = CHARSET.search(raw[:2048].decode("latin-1", "replace"))
    if found:
        try:
            return raw.decode(found.group(1))
        except (UnicodeDecodeError, LookupError):
            pass
    for encoding in ("gb18030", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1", "replace")


def repair_comment(text):
    """Undo a comment that was written as GBK and read back as Latin-1 (line 23).

    The controller hands its page over as if it were Latin-1; a Chinese comment
    therefore arrives as a run of odd characters.  Re-encoding to Latin-1 and
    decoding as GB18030 gives the original back — but only when what comes out
    is Chinese, which is what the two ranges are for.  Anything else is left
    exactly as it arrived.
    """
    text = (text or "").strip()
    if not text:
        return text
    try:
        raw = text.encode("latin-1")
    except UnicodeEncodeError:
        return text
    try:
        fixed = raw.decode("gb18030")
    except UnicodeDecodeError:
        return text
    if any(CJK_START <= one <= CJK_END or HAN_START <= one <= HAN_END
           for one in fixed):
        return fixed
    return text


def parse_io_rows(text, io_type=""):
    """The rows of a summary page, in signal order (line 71).

    原文 get_io_status_list 把类型名接在正则前面（``DIN`` + ``\\[ *(\\d+)\\]…``），
    只切这一类信号。标志一行里有好几个，单独用 FLAG_ROW。
    """
    kind = str(io_type or "").strip()
    if kind.upper() == "FLG":
        pattern = FLAG_ROW
    elif kind:
        pattern = re.compile(re.escape(kind) + IO_ROW.pattern)
    else:
        pattern = IO_ROW
    rows = []
    for index, status, comment in pattern.findall(text or ""):
        rows.append({"index": int(index), "status": status,
                     "comment": repair_comment(comment)})
    rows.sort(key=lambda row: row["index"])
    return rows


def parse_io_names(text):
    """Which signal names the page uses, sorted and without repeats (line 106)."""
    return sorted(set(IO_NAME.findall(text or "")))


def check_result(result):
    """The RPC endpoint answers "0x0" when it worked (line 206)."""
    good = str(result).strip() == RESULT_OK
    if not good:
        print(RESULT_FAILED)
    return good


def status_text(code):
    """The sentence that goes with an HTTP status code."""
    return STATUS_TEXT.get(code, STATUS_TEXT[500])


def read_url(ip, io_type, index):
    """The address for reading one signal (line 43)."""
    return ("http://%s%s%s&index=%s"
            % (ip, IO_READ_PATH, urllib.parse.quote(str(io_type)), index))


def write_url(ip, io_type, index, value):
    """The address for setting one signal (line 55)."""
    return ("%s&value=%s"
            % (read_url(ip, io_type, index).replace(IO_READ_PATH, IO_WRITE_PATH),
               urllib.parse.quote(str(value))))


def str_encode(text):
    """A query value as the original writes it: GB2312, then percent-encoded."""
    try:
        return urllib.parse.quote(str(text).encode("gb2312"))
    except UnicodeEncodeError:
        print("编码转换失败")
        return ""


class WebServer(object):
    """One controller's web server: pages as text, RPC as JSON."""

    def __init__(self, ip, user="", password="", port=80, timeout=5):
        self.ip = ip
        self.user = user
        self.password = password
        self.port = port
        self.timeout = timeout

    def _fetch(self, path, headers):
        """One GET carrying exactly these headers, and the body as text.

        http.client rather than urllib: urllib writes its own
        "Connection: close" over the top of whatever it is given, and the
        original sends "keep-aliv", which only matches if it goes out as it
        stands.  A gzipped answer is unpacked here, which is what the
        "gzip, deflate" it asks for is for.
        """
        connection = http.client.HTTPConnection(self.ip, self.port or 80,
                                                timeout=self.timeout)
        try:
            connection.request("GET", path, headers=headers)
            answer = connection.getresponse()
            raw = answer.read()
            if (answer.getheader("Content-Encoding") or "").lower() == "gzip":
                raw = gzip.decompress(raw)
            return (answer.status,
                    response_text(raw, answer.getheader("Content-Type") or ""))
        finally:
            connection.close()

    def page(self, path):
        """A page: (status code, its text).  Status 0 means it never answered."""
        try:
            return self._fetch(path, headers_for(self.ip, self.user, self.password,
                                                 self.port))
        except (http.client.HTTPException, socket.timeout, OSError) as error:
            return 0, "Web Server 异常: %s" % (getattr(error, "reason", error),)

    def rpc(self, path):
        """One RPC answer as JSON, or a dict carrying why it did not work."""
        try:
            code, text = self._fetch(path, RPC_HEADERS)
        except (http.client.HTTPException, socket.timeout, OSError) as error:
            return {"error": "Web Server 异常: %s" % (getattr(error, "reason", error),)}
        try:
            answer = json.loads(text)
        except ValueError as error:
            return {"error": "返回值不是 JSON: %s" % (error,), "code": code}
        if isinstance(answer, dict) and code != 200:
            answer.setdefault("code", code)
        return answer

    def io_status(self, io_type, index):
        """One signal's state: {"status": "ON"|"OFF", "value": …}."""
        answer = self.rpc(IO_READ_PATH + urllib.parse.quote(str(io_type))
                          + "&index=" + str(index))
        if "status" not in answer:
            return answer
        return {"status": "ON" if answer.get("status") == 1 else "OFF",
                "value": answer.get("value")}

    def set_io(self, io_type, index, value):
        """Set one signal; True when the controller answered "0x0"."""
        answer = self.rpc(IO_WRITE_PATH + urllib.parse.quote(str(io_type))
                          + "&index=" + str(index)
                          + "&value=" + urllib.parse.quote(str(value)))
        if "status" not in answer:
            return False
        return check_result(answer.get("status"))

    def io_rows(self, io_type):
        """Every row of one summary page, or [] with the reason in a list."""
        code, text = self.page("%s?type=%s" % (SUMMARY_PAGE,
                                               urllib.parse.quote(str(io_type))))
        if code != 200:
            return []
        return parse_io_rows(text, io_type)

    def io_names(self):
        """Which signal names this controller's page uses."""
        code, text = self.page(SUPPORT_PAGE)
        if code != 200:
            return []
        return parse_io_names(text)

    def language(self):
        """Which of its two wordings the controller's page is in."""
        code, text = self.page(SUPPORT_PAGE)
        if code != 200:
            return ""
        found = SUPPORT_HEADING.search(text)
        if not found:
            return ""
        heading = found.group(1).strip()
        for name in LANGUAGE_NAMES:
            if name in heading or name in text:
                return name
        return heading


def _selfcheck():
    """Everything that can be checked without a controller."""
    failed = 0

    def check(label, got, want):
        nonlocal failed
        if got != want:
            failed += 1
        print("%-46s %s" % (label, "ok" if got == want else "FAILED %r != %r" % (got, want)))

    check("Connection 就是少一个 e", CONNECTION, "keep-aliv")
    check("Referer", REFERER, "http://192.168.0.99/karel/ComGet?sFc=33")
    check("Authorization", basic_auth("AA", "123"), "Basic QUE6MTIz")
    check("读一个信号", read_url("10.0.0.5", "DO", 3),
          "http://10.0.0.5/comet/rpc?func=IOVALRD&type=DO&index=3")
    check("写一个信号", write_url("10.0.0.5", "DO", 3, "ON"),
          "http://10.0.0.5/comet/rpc?func=IOVALSET&type=DO&index=3&value=ON")
    check("结果码", check_result("0x0"), True)
    check("结果码不对", check_result("0x1"), False)
    rows = parse_io_rows("DO[ 1] ON  夹具松开\nDO[ 2] OFF  \nDO[ 10] ON  备用\n")
    check("行数", len(rows), 3)
    check("按号码排", [row["index"] for row in rows], [1, 2, 10])
    check("状态", rows[0]["status"], "ON")
    check("注释", rows[0]["comment"], "夹具松开")
    flags = parse_io_rows("FLG[1] ON  一  FLG[2] OFF  二\n", "FLG")
    check("FLG 一行两个", [row["index"] for row in flags], [1, 2])
    # A one-letter name such as R[3] is not a match: the pattern wants 2 to 4.
    check("名字", parse_io_names("[DO] DO[1] GO[2] R[3]"), ["DO", "GO"])
    check("编码：GBK 当 Latin-1 读回来", repair_comment("¼Ð¾ßËÉ¿ª"), "夹具松开")
    check("编码：本来就是中文", repair_comment("夹具松开"), "夹具松开")
    check("状态句", status_text(403), "HTTP请求被拒绝")
    check("未知状态", status_text(418), "未知错误")
    check("GB2312 转义", str_encode("夹"), "%BC%D0")
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if _selfcheck() else 0)
