"""仿真环境端口扫描 — the dialog, and the scanner behind it.

Rebuilt from the original program's own modules (inside its own .exe):

    app/ui/port_scanner_dialog.py              module at 0x299602    5,455 bytes
    app/core/workers/port_scanner_worker.py    module at 0x1222EC   12,982 bytes
    app/core/workers/port_scan_utils.py        module at 0x11FA2C   10,432 bytes

How the original finds a simulator: it never guesses a port. It asks Windows for
every listening TCP port (`GetExtendedTcpTable`, and `netstat -ano -p tcp` when
that call is unavailable), then probes each one twice — once as a web server that
should serve `flexuif.xml`/`dataid.csv` under `/MD/`, once as an FTP server that
should serve the same file — and pairs the two hits when the SHA-256 of the file
they returned is the same. Only if nothing is listening does it fall back to the
fixed port list. A port with no partner is logged and left out of the table.

MECHANICS.md §16 lists every word and pixel below with the line it came from.
"""

import hashlib
import io
import logging
import re
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView,
                             QLabel, QProgressBar, QPushButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

import maskdialog

logger = logging.getLogger(__name__)

# --- port_scanner_dialog.py: the words and the pixels ----------------------
DIALOG_TITLE = "仿真环境端口扫描"
IDLE_TEXT = "准备就绪，点击开始扫描..."
# 原程序写的是 “请在 RobotGuide 中查看”；复刻不抄产品名，只说“仿真软件”。
NOTE_TEXT = ("说明：\n   如果没有识别到设备，请在仿真软件中查看：\n"
             "   路径：侧边栏目录树 -> 机器人控制器 -> 右键属性 -> 订单/设置信息 -> 滚动到底部")
STATUS_STYLE = "font-size: 14px; color: #666;"
NOTE_STYLE = "color: #666; font-size: 12px; margin-top: 10px;"
START_TEXT = "开始扫描"
STOP_TEXT = "停止"
STOPPING_TEXT = "正在停止端口扫描..."
STOPPED_TEXT = "扫描已停止"
AGAIN_TEXT = "重新扫描"
CLOSE_TEXT = "关闭"
STARTED_TEXT = "开始端口扫描..."
SCANNING_TEXT = "扫描中..."
INIT_TEXT = "正在初始化扫描任务..."
PROGRESS_TEXT = "正在扫描端口 %d/%d，已匹配 %d 个设备..."
FINISHED_PORTS = "端口扫描完成，发现 %d 个端口，匹配 %d 个设备"
# port_scanner_dialog.py:scan_finished —— 状态栏那句（原文只有这一种写法）
FINISHED_STATUS = "扫描完成，发现 %d 个端口，匹配 %d 个设备"
DIALOG_WIDTH = 760
DIALOG_HEIGHT = 460
COLUMNS = ("名称", "IP", "Web 端口", "FTP 端口", "状态", "添加到设备")
COLUMN_WIDTHS = {2: 100, 3: 100, 5: 128}
ROW_HEIGHT = 48
TABLE_MIN_WIDTH = 680
TABLE_MIN_HEIGHT = 220
ADD_TEXT = "添加"
ADD_BUTTON_WIDTH = 82
ADD_BUTTON_HEIGHT = 32
DEFAULT_DEVICE_NAME = "由扫描端口功能自动创建的设备"
DEFAULT_IP = "127.0.0.1"
MATCH_OK = "匹配成功"
# 复刻新增：原程序扫描表不解释「为什么没配成设备」，这里补一句，用的是实测数
# （worker.answered 里就是真正答应的端点，不是枚举到的端口）。
NO_PAIR_WEB = "Web %s:%d"
NO_PAIR_FTP = "FTP %s:%d"
NO_PAIR_TEXT = "有端口应答，但没能配对成设备：一个设备需要 Web 和 FTP 读到同一个身份文件。"
ANSWERED_PREFIX = "应答的端口："
NO_ANSWER_TEXT = "没有端口应答：一个端口都没答话，所以扫不出设备。"
ANSWER_NONE = "无"
NO_PAIR_FTP_FAIL = "FTP %s:%d 端口在监听，但没答话（连接被拒、登录失败或读不到身份文件）。"

# --- port_scan_utils.py: what gets probed --------------------------------
SCAN_HOST = "127.0.0.1"
LOCAL_ANY_HOST = "0.0.0.0"
WEB_PORTS = (80,) + tuple(range(9000, 9125))     # 80 与 range(9000, 9125)
FTP_PORTS = (21,)
# 主路径只探这两个（原版实测行为，理由见 build_scan_tasks 的说明）；
# 上面两份更宽的名单只给 fallback（枚举不到本机监听端口时的 127.0.0.1 兜底）用。
SCAN_WEB_PORTS = (80,)
SCAN_FTP_PORTS = (21,)
IDENTITY_FILE_CANDIDATES = ("flexuif.xml", "dataid.csv")
DEVICE_NAME_FILE_CANDIDATES = ("conslog.dg", "constail.dg", "SYNOSAVE.VA")
SCAN_TIMEOUT_MAX_SECONDS = 10
SCAN_CONNECT_TIMEOUT_SECONDS = 0.5
SCAN_PREFLIGHT_MILLISECONDS = 1000
# 原文 app/core/config.py 的 Network/FtpTimeout 默认 5 秒；扫描超时不是直接取那个
# 10 秒上限，而是 min(FTP 超时, 10)——见下面的 get_scan_timeout。
DEFAULT_FTP_TIMEOUT = 5
# An identity file is hashed whole; this is only a guard against a runaway answer.
IDENTITY_READ_LIMIT = 16 * 1024 * 1024


def build_scan_tasks(endpoints):
    """port_scanner_worker.scan_web_ports / scan_ftp_ports: one task per port.

    这不是「把监听端口都试一遍」——原版实测只探 **Web 80 与 FTP 21** 两个端口：
    在 `127.0.0.2` 上同时开着 `9099/9101/9102/9103` 的仿真器面前点「重新扫描」，
    抓包记录（`app/_orig_sniff_scan.py`）里原版对整个 127.0.0.2 只发起过
    `80` 与 `21` 两条连接，界面报的也是「发现 2 个端口、匹配 1 个设备」，
    约 3 秒扫完。复刻原来按 `port in WEB_PORTS` 把 9000-9124 也算进来，于是多探
    4 个「TCP 握手能成、HTTP 永不作答」的端口，每个还要试 3 个身份文件，
    一轮就从 3 秒变成半分钟。9000-9124 那批只出现在 fallback 名单里
    （`build_fallback_scan_endpoints`），主路径不碰。

    一条端口只问它答得上来的那个问题：80 当 Web，21 当 FTP。把每个监听端口都
    当 FTP 试也不是无害的——控制器的 FTP 会留半开会话，试几次之后就不再接受新连接。
    """
    tasks = []
    for endpoint in endpoints:
        port = endpoint.get("port")
        if port in SCAN_WEB_PORTS:
            tasks.append(("Web", endpoint))
        if port in SCAN_FTP_PORTS:
            tasks.append(("FTP", endpoint))
    return tasks
WORKER_COUNT = 16
HTML_PROBE_BYTES = 64
LISTEN_PATTERN = re.compile(r"^\s*TCP\s+(.+):(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$",
                            re.IGNORECASE | re.MULTILINE)
QUOTED_PATTERN = re.compile(r"'([^']*)'")
LOG_PATH_PATTERNS = (
    ("VirtualRobotPath", r"VirtualRobotPath\s*=\s*'?(?P<path>[^\r\n']+)"),
    ("Updated $MC_PATH", r"Updated\s+\$MC_PATH\s*=\s*'?(?P<path>[^\r\n']+)"),
)


# --- small helpers, all of them the original's ---------------------------
def decode_text(raw):
    """port_scan_utils.decode_synosave_content — GBK first, then UTF-8."""
    for codec in ("gbk", "utf-8"):
        try:
            return raw.decode(codec)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "ignore")


def repair_latin1_gbk_text(text):
    """port_scan_utils.repair_latin1_gbk_text — FTP text that arrived as latin-1."""
    try:
        return text.encode("latin-1").decode("gbk")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def extract_mc_path(text):
    """port_scan_utils.extract_synosave_mc_path — `$MC_PATH = '…'`."""
    text = text or ""
    marker = "$MC_PATH"
    if marker not in text:
        return ""
    tail = text.split(marker, 1)[1]
    match = QUOTED_PATTERN.search(tail)
    if match:
        return normalize_mc_path(match.group(1))
    return ""


def normalize_mc_path(value):
    """port_scan_utils.normalize_mc_path — a comparable form of the path."""
    text = (value or "").strip().strip("\"'").replace("/", "\\")
    text = re.sub(r"\s+", " ", text)
    return "".join(char if ord(char) < 128 else "?" for char in text)


def extract_device_path_from_log_content(text):
    """port_scan_utils.extract_device_path_from_log_content — RobotGuide logs."""
    for _label, pattern in LOG_PATH_PATTERNS:
        match = re.search(pattern, text or "")
        if match:
            return match.group("path").strip().strip("\"'")
    return ""


def extract_device_name_from_mc_path(mc_path, default=DEFAULT_DEVICE_NAME):
    """port_scan_utils.extract_device_name_from_mc_path — workstation and robot name.

    The const pool of that function is `''`, `'"'`, `'/'`, `'\\'`, `3`, `-1`, `'mc'`,
    `-3`, `' - '`, `-2`, `2`, default: the path is split on both slashes, a trailing
    `mc` folder is dropped, and the last two folders become `workstation - robot`.
    推定: the exact index used for the two folders (the pool only proves a length
    check and a three-deep / two-deep pair of indices).
    """
    text = (mc_path or "").strip().strip("\"'")
    if not text:
        return default
    parts = [part for part in re.split(r"[\\/]+", text) if part]
    if parts and parts[-1].lower() == "mc":
        parts = parts[:-1]
    if len(parts) >= 2:
        return " - ".join(parts[-2:])
    if parts:
        return parts[-1]
    return default


def build_file_match_identity(name, raw):
    """port_scan_utils.build_file_match_identity — hash the bytes, parse nothing."""
    return {"method": "file_sha256", "file": name,
            "sha256": hashlib.sha256(raw or b"").hexdigest(),
            "bytes": len(raw or b"")}


def build_mc_path_match_identity(value):
    return {"method": "mc_path", "value": value or ""}


def build_match_key(identity):
    """port_scan_utils.build_match_key — `file_sha256:<file>:<hash>` / `mc_path:<…>`."""
    identity = identity or {}
    if identity.get("method") == "file_sha256":
        return "file_sha256:%s:%s" % (identity.get("file", ""),
                                      identity.get("sha256", ""))
    if identity.get("method") == "mc_path":
        return "mc_path:%s" % (identity.get("value", ""),)
    return ""


def is_probably_html_error_page(raw):
    """port_scan_utils.is_probably_html_error_page — first 64 bytes only."""
    head = (raw or b"")[:HTML_PROBE_BYTES].lower()
    return b"<html" in head or b"<!doctype html" in head


def is_success_response(status):
    return 200 <= int(status or 0) < 300


def is_loopback_or_any_host(host):
    return host in (None, "", "[]", "::", "::1", LOCAL_ANY_HOST) \
        or str(host).startswith("127.")


def normalize_listen_host_for_connect(host):
    if host in (None, "", "[]", "::"):
        return LOCAL_ANY_HOST
    if host == "::1":
        return SCAN_HOST
    return host


def split_endpoint(text):
    """`0.0.0.0:21`, `[::1]:21` and `127.0.0.1:21` all give (host, port)."""
    host, _, port = (text or "").rpartition(":")
    try:
        return host.strip("[]"), int(port)
    except ValueError:
        return host.strip("[]"), 0


def endpoint_sort_key(endpoint):
    """port_scan_utils.endpoint_sort_key — 127.0.0.x first, then 127.*, then the rest."""
    host = normalize_listen_host_for_connect(endpoint.get("ip"))
    if host.startswith("127.0.0."):
        rank = 0
    elif host.startswith("127."):
        rank = 1
    else:
        rank = 2
    return (rank, endpoint.get("port") or 0, endpoint.get("pid") or 0)


def build_scan_endpoint(listen_ip, port, pid=0):
    return {"listen_ip": listen_ip, "ip": normalize_listen_host_for_connect(listen_ip),
            "port": int(port), "pid": int(pid)}


def dedupe_scan_endpoints(rows):
    seen, unique = set(), []
    for row in rows:
        key = (row.get("ip"), row.get("port"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def parse_netstat(text):
    """port_scan_utils.enumerate_listening_endpoints_netstat's regex, in order."""
    rows = []
    for match in LISTEN_PATTERN.finditer(text or ""):
        host, port = split_endpoint(match.group(1) + ":" + match.group(2))
        if not port or not is_loopback_or_any_host(host):
            continue
        rows.append(build_scan_endpoint(host, port, int(match.group(3))))
    return dedupe_scan_endpoints(rows)


def enumerate_listening_endpoints_netstat():
    """`netstat -ano -p tcp`, decoded as utf-8 with errors ignored."""
    try:
        raw = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], timeout=5,
                                      stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_netstat(raw.decode("utf-8", "ignore"))


def enumerate_listening_endpoints_api():
    """`GetExtendedTcpTable` through ctypes — the original's first choice.

    Only the state-4 (LISTEN) rows are kept; anything missing means "unavailable",
    and the caller falls back to netstat.
    """
    if not sys.platform.startswith("win"):
        return []
    try:
        import ctypes
        from ctypes import wintypes
        iphlpapi = ctypes.WinDLL("iphlpapi.dll")
        size = wintypes.DWORD(0)
        # AF_INET = 2, TCP_TABLE_OWNER_PID_LISTENER = 3, NO_ERROR = 0
        code = iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, 2, 3, 0)
        if code not in (0, 122):
            return []
        buffer = ctypes.create_string_buffer(size.value)
        code = iphlpapi.GetExtendedTcpTable(buffer, ctypes.byref(size), False, 2, 3, 0)
        if code != 0:
            return []
        count = ctypes.cast(buffer, ctypes.POINTER(wintypes.DWORD)).contents.value
        rows = []
        base = ctypes.addressof(buffer) + ctypes.sizeof(wintypes.DWORD)
        for index in range(int(count)):
            entry = (ctypes.c_ubyte * 24).from_address(base + index * 24)
            local = int.from_bytes(bytes(entry[4:8]), "little")
            host = "%d.%d.%d.%d" % (local & 0xFF, (local >> 8) & 0xFF,
                                    (local >> 16) & 0xFF, (local >> 24) & 0xFF)
            port = socket.ntohs(int.from_bytes(bytes(entry[8:10]), "little"))
            pid = int.from_bytes(bytes(entry[20:24]), "little")
            if port and is_loopback_or_any_host(host):
                rows.append(build_scan_endpoint(host, port, pid))
        return dedupe_scan_endpoints(rows)
    except Exception:                                  # noqa: BLE001
        return []


def enumerate_local_listening_endpoints():
    """port_scan_utils.enumerate_local_listening_endpoints — API first, netstat next."""
    rows = enumerate_listening_endpoints_api()
    if rows:
        return rows
    return enumerate_listening_endpoints_netstat()


def get_ftp_timeout():
    """port_scan_utils.get_ftp_timeout — 设置里的 FTP 超时，最小 1 秒。

    原文：``max(1, int(cfg.get(cfg.ftpTimeout)))``，也就是「设置 → 网络 → FTP 超时」。
    """
    try:
        import config as appconfig
        seconds = int(appconfig.get("Network/FtpTimeout", DEFAULT_FTP_TIMEOUT)
                      or DEFAULT_FTP_TIMEOUT)
    except Exception:                                  # noqa: BLE001
        seconds = DEFAULT_FTP_TIMEOUT
    return max(1, seconds)


def get_scan_timeout():
    """port_scan_utils.get_scan_timeout — 原文 ``min(get_ftp_timeout(), 10)``。

    这里原来直接拿 SCAN_TIMEOUT_MAX_SECONDS(10) 当超时，比原文慢一倍：本机 127.0.0.2
    上开着几个「TCP 连得上、HTTP 一直不说话」的仿真端口，探测一个要连发 3 个身份文件，
    每个都吃满超时——10 秒 × 3 逐个端口走，一轮扫描被拖到 50 秒以上；原文按设置里的
    FTP 超时（默认 5 秒）走，同样的端口只需一半时间，把设置调小还会更快。
    """
    return min(get_ftp_timeout(), SCAN_TIMEOUT_MAX_SECONDS)


def build_fallback_scan_endpoints():
    """`build_fallback_scan_endpoints` — the old 127.0.0.1 port list."""
    ports = tuple(WEB_PORTS) + tuple(FTP_PORTS)
    return [build_scan_endpoint(SCAN_HOST, port) for port in ports]


def preflight_tcp_connect(host, port, timeout=SCAN_CONNECT_TIMEOUT_SECONDS):
    """port_scan_utils.preflight_tcp_connect — no RST, no real scan."""
    try:
        with socket.create_connection((normalize_listen_host_for_connect(host),
                                       port), timeout):
            return True
    except (OSError, ValueError):
        return False


# 本机/局域网扫描必须直连。系统里若配了 HTTP 代理（这台机器上是 127.0.0.1:7890），
# urllib 默认会把 urlopen 的请求交给代理，探测 127.0.0.2 这类仿真端口时每个请求都要
# 等满超时，一整轮扫描从十几秒变成几十秒；代理连不到时还会被记成「端口没答话」。
# 原文用 requests 走的是同一个系统代理设置，但端口扫描本来就不该经过代理，这里显式绕开。
_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(host, port, path, timeout):
    """GET a file and keep the bytes as they are.

    The whole body is read, not the first 64 KiB: the pairing below compares the
    SHA-256 of the file the web server returned with the SHA-256 of the same file
    over FTP, and a controller's flexuif.xml is often far larger than 64 KiB
    (measured on a real controller: 371,851 bytes). Reading only a prefix hashes
    two different byte strings, so the two halves never pair and the scan reports
    ports but no device — the exact failure a live run on a running simulator
    showed. IDENTITY_READ_LIMIT only stops a runaway response.
    """
    url = "http://%s:%d%s" % (host, port, path)
    request = urllib.request.Request(url, headers={"User-Agent": "port-scan"})
    try:
        handle = _DIRECT_OPENER.open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return getattr(error, "code", 0), b""
    except Exception:                                  # noqa: BLE001
        return 0, b""
    try:
        return getattr(handle, "status", 200), handle.read(IDENTITY_READ_LIMIT)
    except Exception:                                  # noqa: BLE001
        return 0, b""
    finally:
        handle.close()


def _web_result(host, port, identity, detail, mc_path=""):
    return {"ip": host, "port": port, "type": "Web", "status": "Success",
            "detail": detail, "mc_path": mc_path, "match_identity": identity,
            "match_key": build_match_key(identity), "web_score": 0}


def probe_web(host, port, timeout=None):
    """`_probe_web_endpoint` — a hit is a file under /MD/, not just any answer.

    原文 `_scan_web_endpoint` 先做一次 ``preflight_tcp_connect``（1 秒）再发请求；
    端口关着就当场放弃，不去等三个身份文件各自的超时。
    """
    if timeout is None:
        timeout = get_scan_timeout()
    if not preflight_tcp_connect(host, port, SCAN_PREFLIGHT_MILLISECONDS / 1000.0):
        return None
    for name in IDENTITY_FILE_CANDIDATES:
        status, body = http_get(host, port, "/MD/" + name, timeout)
        if not is_success_response(status) or not body:
            continue
        if is_probably_html_error_page(body):
            continue
        identity = build_file_match_identity(name, body)
        return _web_result(host, port, identity, name)
    status, body = http_get(host, port, "/MD/SYNOSAVE.VA", timeout)
    if is_success_response(status) and body:
        mc_path = extract_mc_path(decode_text(body))
        if mc_path:
            identity = build_mc_path_match_identity(mc_path)
            return _web_result(host, port, identity, "SYNOSAVE.VA $MC_PATH", mc_path)
    return None


def probe_ftp(host, port, timeout=None):
    """`_probe_ftp_endpoint` — the same files over FTP, name read in the session."""
    if timeout is None:
        timeout = get_ftp_timeout()
    try:
        import ftplib
        handle = ftplib.FTP()
        handle.encoding = "latin-1"
        handle.connect(host, port, timeout)
    except Exception:                                  # noqa: BLE001
        return None
    try:
        try:
            handle.login("anonymous", "anonymous")
        except Exception:                              # noqa: BLE001
            try:
                handle.login()
            except Exception:                          # noqa: BLE001
                return None
        for name in IDENTITY_FILE_CANDIDATES:
            buffer = io.BytesIO()
            try:
                handle.retrbinary("RETR " + name, buffer.write)
            except Exception:                          # noqa: BLE001
                continue
            body = buffer.getvalue()
            if not body:
                continue
            identity = build_file_match_identity(name, body)
            result = _web_result(host, port, identity, name)
            result["type"] = "FTP"
            result.pop("web_score", None)
            return result
        for name in DEVICE_NAME_FILE_CANDIDATES:
            buffer = io.BytesIO()
            try:
                handle.retrbinary("RETR " + name, buffer.write)
            except Exception:                          # noqa: BLE001
                continue
            text = repair_latin1_gbk_text(decode_text(buffer.getvalue()))
            mc_path = extract_mc_path(text)
            if mc_path:
                identity = build_mc_path_match_identity(mc_path)
                result = _web_result(host, port, identity,
                                     "SYNOSAVE.VA $MC_PATH", mc_path)
                result["type"] = "FTP"
                result.pop("web_score", None)
                return result
        return None
    finally:
        try:
            handle.quit()
        except Exception:                              # noqa: BLE001
            try:
                handle.close()
            except Exception:                      # noqa: BLE001
                pass


def result_match_sort_key(result):
    """`_result_match_sort_key` — a web hit with more content wins over a bare one."""
    return (0 if (result or {}).get("type") == "Web" else 1,
            -int((result or {}).get("web_score") or 0),
            (result or {}).get("port") or 0)


def pair_results(web_results, ftp_results):
    """`match_devices` — pair by match key; an unpaired port stays out of the table."""
    devices, seen = [], set()
    for web in sorted(web_results, key=result_match_sort_key):
        key = web.get("match_key")
        if not key or key in seen:
            continue
        twin = next((item for item in ftp_results
                     if item.get("match_key") == key), None)
        if twin is None:
            continue
        seen.add(key)
        devices.append(build_device_result(web, twin))
    return devices


def resolve_result_name(result):
    """`_resolve_result_name` — device_name from the files, else from the MC path."""
    result = result or {}
    name = (result.get("device_name") or "").strip()
    if name:
        return name
    return extract_device_name_from_mc_path(result.get("mc_path", ""))


def build_device_result(web, ftp):
    """`_build_device_result` — the dict the dialog turns into one table row."""
    web = web or {}
    ftp = ftp or {}
    source = web or ftp
    return {"type": "Device",
            "name": resolve_result_name(source),
            "ip": source.get("ip") or DEFAULT_IP,
            "web_port": web.get("port") or 0,
            "port": ftp.get("port") or 0,
            "status": MATCH_OK,
            "mc_path": source.get("mc_path", ""),
            "match_key": source.get("match_key", ""),
            "match_identity": source.get("match_identity"),
            "detail": source.get("detail", ""),
            "device_path": source.get("device_path", ""),
            "device_name_source": source.get("device_name_source", "")}


class PortScannerWorker(QThread):
    """`PortScannerWorker` — enumerate, probe both ways, pair.

    The original names its result signal `finished`, which would hide QThread's
    own; here it is `scan_finished`, and `stop()` clears the same flag.
    """

    progress = pyqtSignal(int)
    scan_progress = pyqtSignal(int, int, int)
    result_found = pyqtSignal(dict)
    scan_finished = pyqtSignal(list)

    def __init__(self, parent=None):
        super(PortScannerWorker, self).__init__(parent)
        self.results = []
        self.answered = []
        self.ftp_unanswered = []
        self.scanned_ports = 0
        self.is_running = True

    def stop(self):
        self.is_running = False

    def run(self):
        logger.info("开始扫描本地 Fanuc 端口 (Web/FTP)")
        endpoints = enumerate_local_listening_endpoints() if self.is_running else []
        if endpoints:
            logger.info("枚举到 %d 个本机候选监听端口", len(endpoints))
        else:
            logger.info("未枚举到本机候选监听端口，回退到旧版 127.0.0.1 扫描")
            endpoints = build_fallback_scan_endpoints()
        endpoints = sorted(dedupe_scan_endpoints(endpoints),
                           key=endpoint_sort_key)
        self.scanned_ports = len(endpoints)
        tasks = build_scan_tasks(endpoints)
        web_results, ftp_results = [], []
        web_tasks = [(kind, row) for kind, row in tasks if kind == "Web"]
        ftp_tasks = [(kind, row) for kind, row in tasks if kind == "FTP"]
        total = max(len(web_tasks) + len(ftp_tasks), 1)
        done = 0
        # 原文 _scan_endpoints_concurrently 分开取：Web 用 get_scan_timeout()，
        # FTP 用 get_ftp_timeout()（前者是后者的 10 秒封顶版）。
        web_timeout = get_scan_timeout()
        ftp_timeout = get_ftp_timeout()
        with ThreadPoolExecutor(max_workers=WORKER_COUNT) as pool:
            futures = []
            for kind, endpoint in web_tasks:
                if not self.is_running:
                    break
                futures.append((kind, pool.submit(
                    probe_web, endpoint["ip"], endpoint["port"], web_timeout)))
            for kind, future in futures:
                try:
                    found = future.result()
                except Exception:                      # noqa: BLE001
                    found = None
                done += 1
                self.progress.emit(int(done * 100 / total))
                self.scan_progress.emit(done, total, len(self.results))
                if found:
                    web_results.append(found)
        # one FTP session at a time: the controller accepts only a few at once
        for kind, endpoint in ftp_tasks:
            if not self.is_running:
                break
            try:
                found = probe_ftp(endpoint["ip"], endpoint["port"], ftp_timeout)
            except Exception:                          # noqa: BLE001
                found = None
            if not found:
                # 复刻新增：端口在监听却没答话，是「扫不出设备」最常见的原因
                self.ftp_unanswered.append((endpoint["ip"], endpoint["port"]))
            done += 1
            self.progress.emit(int(done * 100 / total))
            self.scan_progress.emit(done, total, len(self.results))
            if found:
                ftp_results.append(found)
        self.answered = ([(u"Web", item.get("ip"), item.get("port"))
                          for item in web_results]
                         + [(u"FTP", item.get("ip"), item.get("port"))
                            for item in ftp_results])
        for device in pair_results(web_results, ftp_results):
            logger.info("匹配到仿真设备: IP=%s, Web=%s, FTP=%s",
                        device.get("ip"), device.get("web_port"), device.get("port"))
            self.results.append(device)
            self.result_found.emit(device)
        logger.info("端口扫描完成，发现 %d 个端口，匹配 %d 个设备",
                    len(self.answered), len(self.results))
        self.scan_finished.emit(list(self.results))


class PortScannerDialog(maskdialog.MaskDialogBase):
    """原文 app/ui/port_scanner_dialog.py:16 —— 第三个 MessageBoxBase 孩子。

    第 36 轮（照原文 __init__ 第 19 行的指令流）：它和设置窗、设备连接窗是同一套外壳——
    MessageBoxBase → MaskDialogBase，也就是「铺满主窗口的遮罩 + 里面一块面板」。压暗值
    （黑 76）和投影（60 / 下移 10 / 50）本类一个都不覆盖，全吃基类默认。
    面板尺寸是 __init__ 末尾的 self.widget.setMinimumWidth(760) /
    setMinimumHeight(460)，是**最小**尺寸、不是定死；原来把窗口 setFixedSize 是错的。

    按钮也不在标题行：原文没有右上角 ✕，底部两个按钮由 MessageBoxBase 的
    buttonGroup（四边 24、行距 12、贴底）装着，正文 viewLayout 也是四边 24、行距 12。
    """

    deviceCreateRequested = pyqtSignal(str, str, int, int)

    def __init__(self, parent=None, scanner=None):
        super(PortScannerDialog, self).__init__(parent)
        self.scanner_class = scanner or PortScannerWorker

        # MessageBoxBase.__initLayout 摆的骨架：面板自己的 vBoxLayout 边距 0、行距 0，
        # 里面一上一下装 viewLayout 和贴底的 buttonGroup。
        panel = QVBoxLayout(self.widget)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(0)
        column = QVBoxLayout()
        column.setContentsMargins(24, 24, 24, 24)   # 原文 viewLayout
        column.setSpacing(12)
        self.viewLayout = column
        panel.addLayout(column, 1)

        # 原文往 viewLayout 里按这个次序塞五样：标题、状态、进度条、表、说明
        self.titleLabel = QLabel(DIALOG_TITLE)
        self.titleLabel.setObjectName("DialogTitle")
        column.addWidget(self.titleLabel)

        self.statusLabel = QLabel(IDLE_TEXT)
        self.statusLabel.setStyleSheet(STATUS_STYLE)
        column.addWidget(self.statusLabel)

        # 复刻新增：扫描结束却一个设备都没配上时，这里列出真正应答过的端口
        # （原文这里什么都没有，只改状态栏那句话）
        self.detailLabel = QLabel("")
        self.detailLabel.setWordWrap(True)
        self.detailLabel.setStyleSheet(NOTE_STYLE)
        self.detailLabel.hide()
        column.addWidget(self.detailLabel)

        self.progressBar = QProgressBar()
        self.progressBar.setRange(0, 0)             # 原文 setRange(0, 0)：先当「不确定进度」
        self.progressBar.setTextVisible(False)
        self.progressBar.setFixedHeight(6)          # 复刻新增：细条，原文用库里的进度条
        self.progressBar.hide()
        column.addWidget(self.progressBar)

        self.deviceTable = self._create_device_table()
        column.addWidget(self.deviceTable)

        self.noteLabel = QLabel(NOTE_TEXT)
        self.noteLabel.setWordWrap(True)
        self.noteLabel.setStyleSheet(NOTE_STYLE)
        column.addWidget(self.noteLabel)

        # 底部按钮（原文 buttonGroup → buttonLayout，四边 24、行距 12、贴底）
        self.buttonGroup = QFrame(self.widget)
        self.buttonGroup.setObjectName("buttonGroup")
        footer = QHBoxLayout(self.buttonGroup)
        footer.setContentsMargins(24, 24, 24, 24)
        footer.setSpacing(12)
        self.buttonLayout = footer
        footer.addStretch(1)
        self.yesButton = QPushButton(START_TEXT)
        self.yesButton.setObjectName("Primary")
        footer.addWidget(self.yesButton)
        self.cancelButton = QPushButton(CLOSE_TEXT)
        self.cancelButton.setObjectName("Ghost")
        footer.addWidget(self.cancelButton)
        panel.addWidget(self.buttonGroup, 0, Qt.AlignBottom)

        # 原文：先断掉基类原来接的槽（连着就抛 TypeError），再换成 start_scan / stop_scan
        for button in (self.yesButton, self.cancelButton):
            try:
                button.clicked.disconnect()
            except TypeError:
                pass
        self.yesButton.clicked.connect(self.start_scan)
        self.cancelButton.clicked.connect(self.stop_scan)

        self.worker = None
        self.matched_device_count = 0
        # 原文 __init__ 最后两行，量的是面板 self.widget，不是窗口
        self.widget.setMinimumWidth(DIALOG_WIDTH)
        self.widget.setMinimumHeight(DIALOG_HEIGHT)

    def _create_device_table(self):
        """port_scanner_dialog.py:74 —— 六列，2/3/5 列定宽 100/100/128，行高 48。"""
        table = QTableWidget(0, len(COLUMNS))
        table.setHorizontalHeaderLabels(list(COLUMNS))
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setShowGrid(False)
        table.setMinimumWidth(TABLE_MIN_WIDTH)
        table.setMinimumHeight(TABLE_MIN_HEIGHT)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        for index, width in sorted(COLUMN_WIDTHS.items()):
            header.setSectionResizeMode(index, QHeaderView.Interactive)
            table.setColumnWidth(index, width)
        return table

    # -- running ----------------------------------------------------------
    def start_scan(self):
        """port_scanner_dialog.py:91 —— 主按钮不换角色，变灰写「扫描中...」；副按钮变「停止」。"""
        if self.worker is not None and self.worker.isRunning():
            return
        logger.info(STARTED_TEXT)
        self.deviceTable.setRowCount(0)
        self.matched_device_count = 0
        self.progressBar.show()
        self.yesButton.setEnabled(False)
        self.yesButton.setText(SCANNING_TEXT)
        self.cancelButton.setText(STOP_TEXT)
        self.statusLabel.setText(INIT_TEXT)
        self.detailLabel.setText("")        # 复刻新增：detailLabel 是复刻加的
        self.detailLabel.hide()
        self.worker = self.scanner_class()
        self.worker.progress.connect(self.update_status)
        self.worker.scan_progress.connect(self.update_scan_progress)
        self.worker.result_found.connect(self.add_result)
        self.worker.scan_finished.connect(self.scan_finished)
        self.worker.start()

    def stop_scan(self):
        """port_scanner_dialog.py:111 —— 还在扫就先停、等它退，然后 reject()。

        也就是说「停止」和「关闭」是同一个动作：关窗顺带停扫，什么时候点都能关。
        """
        if self.worker is not None and self.worker.isRunning():
            logger.info(STOPPING_TEXT)
            self.worker.stop()
            self.worker.wait(3000)      # 原文无参 wait()；这里给个上限，免得卡死
            self.statusLabel.setText(STOPPED_TEXT)
            self.progressBar.hide()
            self.yesButton.setEnabled(True)
            self.yesButton.setText(AGAIN_TEXT)
            self.cancelButton.setText(CLOSE_TEXT)
        self.reject()

    def update_status(self, text):
        """原文这里只改状态栏那句话（它的 worker 用 progress 发字符串）。

        复刻新增：复刻的 worker 用 progress 发 0..100 的百分比，数字就送进度条，
        这样进度条的忙等状态（原文起手 setRange(0, 0)）也有地方结束。
        """
        if isinstance(text, (int, float)):
            if self.progressBar.maximum() <= 0:
                self.progressBar.setRange(0, 100)
            self.progressBar.setValue(int(text))
            return
        self.statusLabel.setText(str(text))

    def update_scan_progress(self, done, total, matched):
        self.progressBar.setRange(0, max(int(total), 1))
        self.progressBar.setValue(int(done))
        self.matched_device_count = int(matched)
        self.statusLabel.setText(PROGRESS_TEXT % (int(done), int(total),
                                                  int(matched)))

    def add_result(self, result):
        if (result or {}).get("type") == "Device":
            self.add_device_result(result)

    def add_device_result(self, result):
        row = self.deviceTable.rowCount()
        self.deviceTable.insertRow(row)
        self.matched_device_count += 1
        result = result or {}
        values = (result.get("name") or DEFAULT_DEVICE_NAME,
                  result.get("ip") or DEFAULT_IP,
                  result.get("web_port") or "",
                  result.get("port") or "",
                  result.get("status") or "")
        for index, value in enumerate(values):
            item = QTableWidgetItem(str(value))
            if index >= 1:
                item.setTextAlignment(Qt.AlignCenter)
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.deviceTable.setItem(row, index, item)
        holder = QWidget()
        cell = QHBoxLayout(holder)
        cell.setContentsMargins(0, 0, 0, 0)
        cell.setSpacing(0)
        add = QPushButton(ADD_TEXT)
        add.setObjectName("Primary")
        add.setFixedSize(ADD_BUTTON_WIDTH, ADD_BUTTON_HEIGHT)
        add.clicked.connect(lambda: self.request_create_device(result))
        cell.addStretch(1)
        cell.addWidget(add)
        self.deviceTable.setCellWidget(row, len(COLUMNS) - 1, holder)

    def request_create_device(self, result):
        result = result or {}
        name = result.get("name") or DEFAULT_DEVICE_NAME
        ip = result.get("ip") or DEFAULT_IP
        self.deviceCreateRequested.emit(name, ip, int(result.get("web_port") or 0),
                                        int(result.get("port") or 0))
        self.accept()

    def describe_answered(self, answered):
        """The endpoints that really answered, one short line each (rebuild addition)."""
        if not answered:
            return ANSWER_NONE
        parts = []
        for kind, ip, port in answered:
            if kind == u"FTP":
                parts.append(NO_PAIR_FTP % (ip, int(port or 0)))
            else:
                parts.append(NO_PAIR_WEB % (ip, int(port or 0)))
        return u"、".join(parts)

    def scan_finished(self, results):
        """port_scanner_dialog.py:183 —— 数端口、数设备、写状态栏，主按钮回到「重新扫描」。"""
        results = [row for row in (results or []) if row]
        devices = len([row for row in results if row.get("type") == "Device"])
        # 复刻的 worker 只把配成设备的行发出来，端口数直接取它记下的「应答过的端点」
        answered = list(getattr(self.worker, "answered", []) or [])
        ports = len(answered)
        logger.info(FINISHED_PORTS % (ports, devices))
        self.progressBar.hide()
        self.statusLabel.setText(FINISHED_STATUS % (ports, devices))
        self.yesButton.setEnabled(True)
        self.yesButton.setText(AGAIN_TEXT)
        self.cancelButton.setText(CLOSE_TEXT)
        if devices:
            self.detailLabel.setText("")
            self.detailLabel.hide()
        else:
            # 复刻新增：扫不到设备时把原因摆出来——哪几个端口答应了，FTP 有没有答话
            if answered:
                text = NO_PAIR_TEXT + "\n" + ANSWERED_PREFIX + self.describe_answered(answered)
            else:
                text = NO_ANSWER_TEXT
            for ip, port in list(getattr(self.worker, "ftp_unanswered", []) or []):
                text += "\n" + (NO_PAIR_FTP_FAIL % (ip, int(port or 0)))
            self.detailLabel.setText(text)
            self.detailLabel.show()
        self.worker = None

    def closeEvent(self, event):
        """原文 closeEvent（第 193 行）：线程还在跑就先停掉再关。"""
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None
        super(PortScannerDialog, self).closeEvent(event)
