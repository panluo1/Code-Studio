"""Talking to a robot controller: FTP on port 21 and its web server on port 80.

Every name, port, message and order of steps here was read from the original's
own modules (see MECHANICS.md §12):

    app/ui/device_dialog.py                  file offset 0x2512F6
    app/ui/main_window_parts/mainwindow_device.py   file offset 0x28246B   (see below)
    app/core/device_manager.py               file offset 0xFC5E3
    app/core/ftp_utils.py                    file offset 0x106DBD
    app/core/workers/device_connect_worker.py  file offset 0x119CEF
    app/core/network_utils.py                file offset 0x10B35D

What is real here: an ordinary FTP login, a write-permission test (upload a
throw-away file, then delete it) and an HTTP request to the controller's web
server, all with `ftplib` and `urllib` from the standard library.  What is not:
nothing has been tried against a real controller, because that needs the
person's own machine and their OK.  A failure is reported as a failure, never
smoothed over.
"""

import datetime
import ftplib
import io
import time
import ipaddress
import json
import os
import re
import socket
import urllib.error
import urllib.request
import uuid

import programs
import uploadtext

# device_dialog.py:259 addDevice — a brand-new row starts as 127.0.0.1 / 80 / 21
DEFAULT_WEB_PORT = 80
DEFAULT_FTP_PORT = 21
DEFAULT_DEVICE_NAME = "New Robot"
DEFAULT_IP = "127.0.0.1"

# app/core/config.py: ftpTimeout default 5 s (shown in the rebuild's settings too)
TIMEOUT = 5


def _timeout(value=None):
    """The seconds to use: an explicit value wins, otherwise Network/FtpTimeout.

    setting_interface.py calls this 「FTP 操作超时 / 所有 FTP 操作的超时时间（秒）」
    with the range 1..6000, so the setting really is what every call uses.
    """
    if value is not None and value != TIMEOUT:
        return value
    try:
        import config as appconfig
        seconds = int(appconfig.get("Network/FtpTimeout", TIMEOUT) or TIMEOUT)
    except Exception:
        seconds = TIMEOUT
    return max(1, min(6000, seconds))

# device_manager.py — ids are checked against this before being trusted
ID_PATTERN = re.compile(r"[A-Za-z0-9._-]+")

# device_dialog.py:259 — the two passwords are stored beside the rest of the
# device, exactly as the original's json.dump does.
STORE_KEYS = ("id", "name", "ip", "web_port", "port", "user", "password",
              "karel_user", "karel_password", "force_unlock")


class FtpWritePermissionError(Exception):
    """The controller let us log in but refused to take a file (550)."""


def is_valid_ipv4_address(text):
    """device_dialog.py — 请输入合法 IPv4 地址，例如 192.168.1.10。"""
    try:
        ipaddress.IPv4Address(str(text).strip())
        return True
    except (ipaddress.AddressValueError, ValueError):
        return False


def decode_ftp_error(exc):
    """ftp_utils.py:125 decode_ftp_error — the controller answers in GBK."""
    if isinstance(exc, EOFError):
        return FTP_CLOSED_HINT
    raw = getattr(exc, "args", ("",))[0] if exc.args else ""
    if isinstance(raw, bytes):
        for encoding in ("utf-8", "gbk"):
            try:
                return raw.decode(encoding)
            except (UnicodeEncodeError, UnicodeDecodeError, LookupError):
                continue
        return raw.decode("latin-1")
    return repair_ftp_reply("" if raw is None else str(raw))


def repair_ftp_reply(text):
    """把 latin-1 逐字节解出来的 GBK 应答还原成中文。

    控制连接按 ``encoding="latin-1"`` 走以后，控制器回的 `550 文件不存在…` 会变成
    `550 þ×°ÖÃ»òÕß…` 这种乱码。这里按「一个中文字都没有」判断它是被 latin-1 摊平的
    GBK，再原样拼回字节重新解一次。
    """
    if not text or looks_like_cjk(text):
        return text
    try:
        return text.encode("latin-1").decode("gbk")
    except (UnicodeEncodeError, UnicodeDecodeError, LookupError):
        return text


def looks_like_cjk(text):
    return any("\u4e00" <= char <= "\u9fff" for char in text)


FTP_CLOSED_HINT = (
    "FTP 服务已接受连接但立即断开，未返回欢迎信息。"
    "请检查控制器/仿真器 FTP 服务状态，或重启 FTP 服务后重试。")


# --------------------------------------------------------------------- config
class DeviceConfig(object):
    """One saved robot: the fields device_dialog.py's form edits."""

    def __init__(self, name=DEFAULT_DEVICE_NAME, ip=DEFAULT_IP,
                 web_port=DEFAULT_WEB_PORT, port=DEFAULT_FTP_PORT,
                 user="", password="", karel_user="", karel_password="",
                 force_unlock=False, device_id=None):
        self.id = device_id or str(uuid.uuid4())
        self.name = name
        self.ip = ip
        self.web_port = int(web_port)
        self.port = int(port)
        self.user = user
        self.password = password
        self.karel_user = karel_user
        self.karel_password = karel_password
        self.force_unlock = bool(force_unlock)

    def __repr__(self):
        return "<DeviceConfig %s %s:%d ftp:%d>" % (
            self.name, self.ip, self.web_port, self.port)

    def to_dict(self):
        return {key: getattr(self, key) for key in STORE_KEYS}

    @classmethod
    def from_dict(cls, data):
        def number(key, fallback):
            try:
                return int(data.get(key, fallback))
            except (TypeError, ValueError):
                return fallback

        return cls(name=str(data.get("name", DEFAULT_DEVICE_NAME)),
                   ip=str(data.get("ip", DEFAULT_IP)),
                   web_port=number("web_port", DEFAULT_WEB_PORT),
                   port=number("port", DEFAULT_FTP_PORT),
                   user=str(data.get("user", "") or ""),
                   password=str(data.get("password", "") or ""),
                   karel_user=str(data.get("karel_user", "") or ""),
                   karel_password=str(data.get("karel_password", "") or ""),
                   force_unlock=bool(data.get("force_unlock", False)),
                   device_id=str(data.get("id") or uuid.uuid4()))


def settings_folder():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "CodeStudio")
    if not os.path.isdir(folder):
        try:
            os.makedirs(folder)
        except OSError:
            return os.path.expanduser("~")
    return folder


class DeviceManager(object):
    """device_manager.py — a JSON list of devices plus which one is current."""

    def __init__(self, path=None):
        self.path = path or os.path.join(settings_folder(), "devices.json")
        self.devices = []
        self.current_device_id = ""
        self.load_devices()

    # -- disk -------------------------------------------------------------
    def load_devices(self):
        if not os.path.exists(self.path):
            return 0
        try:
            with io.open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return 0
        rows = data.get("devices", []) if isinstance(data, dict) else data
        count = 0
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            device = DeviceConfig.from_dict(row)
            if not ID_PATTERN.fullmatch(device.id):
                device.id = str(uuid.uuid4())
            self.devices.append(device)
            count += 1
        if isinstance(data, dict):
            current = str(data.get("current_device_id") or "")
            if current and any(d.id == current for d in self.devices):
                self.current_device_id = current
        return count

    def save_devices(self):
        payload = {
            "version": 1,
            "devices": [device.to_dict() for device in self.devices],
            "current_device_id": self.current_device_id,
        }
        temp = self.path + ".tmp"
        with io.open(temp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=4)
        os.replace(temp, self.path)

    # -- the list ---------------------------------------------------------
    def get_all_devices(self):
        return list(self.devices)

    def count(self):
        return len(self.devices)

    def get_device(self, device_id):
        for device in self.devices:
            if device.id == device_id:
                return device
        return None

    def get_current_device(self):
        return self.get_device(self.current_device_id)

    def set_current_device(self, device_id):
        self.current_device_id = device_id or ""
        self.save_devices()

    def add_device(self, device):
        if not ID_PATTERN.fullmatch(device.id):
            device.id = str(uuid.uuid4())
        self.devices.append(device)
        self.save_devices()
        return device

    def update_device(self, device):
        for index, existing in enumerate(self.devices):
            if existing.id == device.id:
                self.devices[index] = device
                self.save_devices()
                return True
        return False

    def remove_device(self, device_id):
        before = len(self.devices)
        self.devices = [d for d in self.devices if d.id != device_id]
        if self.current_device_id == device_id:
            self.current_device_id = ""
        if len(self.devices) != before:
            self.save_devices()
            return True
        return False


# ------------------------------------------------------------------------ FTP
def open_ftp(config, timeout=TIMEOUT, encoding="utf-8"):
    """An ordinary FTP login; the controller's user/password are the teach pendant's.

    第 196 轮：控制连接的应答也不一定是 UTF-8。文件名不对时控制器回的是**中文（GBK）**
    的 550，ftplib 按 ``self.encoding`` 解整条响应，UTF-8 遇到 0xfe 这类字节会直接抛
    ``UnicodeDecodeError``，于是「文件名不对」被显示成「下载失败：'utf-8' codec can't
    decode byte 0xfe…」。只要按字节取文件的调用方（read_program_text /
    read_program_bytes）都传 ``encoding="latin-1"``：逐字节透传，永远不会因为应答里的
    中文而失败。
    """
    ftp = ftplib.FTP()
    ftp.encoding = encoding
    ftp.connect(config.ip, config.port, timeout=_timeout(timeout))
    if config.user:
        ftp.login(config.user, config.password or "")
    else:
        ftp.login()                       # anonymous, the same as the default form
    return ftp


def validate_ftp_write_access(ftp, folder="/"):
    """ftp_utils.py:49 — upload a throw-away LCxxxxxx.LS, then delete it.

    FANUC answers 550 when the FTP user may read but not write; the original
    turns that into a warning the person can accept, not a hard failure.
    """
    name = ""
    for _attempt in range(20):
        candidate = "LC%s" % uuid.uuid4().hex[:6].upper()
        try:
            if candidate not in set(str(item).replace("\\", "/").rsplit("/", 1)[-1]
                                    .rpartition(".")[0].upper()
                                    for item in ftp.nlst()):
                name = candidate
                break
        except ftplib.all_errors:
            name = candidate
            break
    if not name:
        raise RuntimeError("无法生成唯一的 FTP 写权限测试文件名")
    # /PROG 后面必须跟程序名，而且要和文件名一致：控制器的 FTP 会把文件当 ASCII 程序
    # load 一遍，`/PROG  ` 后面空着就是 550 Error occurred during load（实测：同一台
    # R-30iB 上，`/PROG  LCxxxxxx` 回 226 成功、`/PROG  ` 空名一律 550）。
    # 原文就是这么发，抓包见 app/_diag_ftp_proxy.py 的记录。
    body = ('/PROG  %s\r\n/ATTR\r\nCOMMENT\t= "FTP Check";\r\n'
            '/MN\r\n/POS\r\n/END\r\n') % name
    # 原文 STOR 用的是不带前导斜杠的名字（`STOR LC2A0C70.LS`），这里照做。
    target = (folder.rstrip("/") + "/" + name + ".LS").lstrip("/")
    try:
        ftp.storbinary("STOR " + target, io.BytesIO(body.encode("latin-1")))
    except ftplib.error_perm as error:
        text = decode_ftp_error(error)
        if "550" in text or "550" in str(error.args):
            raise FtpWritePermissionError(text) from error
        raise RuntimeError("FTP 登录成功，但写入权限校验失败：" + text)
    try:
        ftp.delete(target)
    except ftplib.error_perm as error:
        raise RuntimeError("FTP 写入权限校验已上传 %s，但清理失败：%s"
                           % (target, decode_ftp_error(error)))
    return True


def list_remote_entries(config, timeout=TIMEOUT):
    """Every raw name the controller's FTP root lists (extensions kept)."""
    # 第 203 轮补充：NLST 的应答也可能是 GBK（中文文件名 / 中文错误），按 utf-8 解会炸
    ftp = open_ftp(config, timeout, encoding="latin-1")
    try:
        try:
            return [str(name) for name in ftp.nlst()]
        except ftplib.error_perm as error:
            if not decode_ftp_error(error).startswith("550"):
                raise
            return []
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            ftp.close()


def history_folder(config, root=None):
    """Where a program's earlier robot-side versions are kept before an overwrite."""
    base = root or settings_folder()
    leaf = "%s_%d" % (config.ip, config.port)
    return os.path.join(base, "history", leaf)


def backup_to_history(config, name, text, keep=50, root=None):
    """Keep the robot's current copy before uploading over it; 50 newest kept."""
    folder = history_folder(config, root)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    leaf = "%s.%s.LS" % (name, stamp)
    path = os.path.join(folder, leaf)
    bump = 2
    while os.path.exists(path):        # two uploads in one second
        leaf = "%s.%s_%d.LS" % (name, stamp, bump)
        path = os.path.join(folder, leaf)
        bump += 1
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except OSError:
        return None
    try:
        kept = sorted(os.listdir(folder))
        for old in kept[:-keep] if len(kept) > keep else []:
            os.remove(os.path.join(folder, old))
    except OSError:
        pass
    return path


def fetch_program_names(config, timeout=TIMEOUT):
    """The controller's LS programs, upper-cased and without an extension.

    第 197 轮：原来把 FTP 根目录的**所有**文件名都当程序，`.TP`/`.VA`/`.VR`/`.DG`
    全混进树的 Programs 里（实测根目录 299 个文件 → 复刻列出 197 个）。原版没有这么
    干：它读的是 `/MD/INDEX_TP.HTM` 与 `/MD/PRGSTATE.DG`，只认程序文件；FTP 这边
    对应的就是带 `.LS` 后缀的那些（同一台控制器上 299 个文件里只有 78 个 `.LS`）。
    """
    ftp = open_ftp(config, timeout, encoding="latin-1")
    try:
        try:
            names = ftp.nlst()
        except ftplib.error_perm as error:
            text = decode_ftp_error(error)
            if not text.startswith("550"):
                raise
            names = []
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            ftp.close()
    found = set()
    for name in names:
        leaf = str(name).replace("\\", "/").rsplit("/", 1)[-1]
        stem, dot, extension = leaf.rpartition(".")
        if not dot or extension.upper() != "LS":
            continue                       # .TP / .VA / .VR / .DG 不是 LS 程序
        if stem:
            found.add(stem.upper())
    return sorted(found)


PROGRAM_SUFFIXES = (".LS", ".ls", ".TP", ".tp")


def program_name_candidates(name):
    """机器人树上的节点名没有扩展名（`-BCKED2-`），FTP 上的文件名带 `.LS`/`.TP`。

    所以下载前要按候选名挨个试：带扩展名的四种在前，原名垫底（调用方有时已经给了全名）。
    """
    leaf = str(name).replace("\\", "/").rsplit("/", 1)[-1]
    if "." in leaf:
        return [name]
    return [name + suffix for suffix in PROGRAM_SUFFIXES] + [name]


def read_program_text(config, name, timeout=TIMEOUT):
    """Download one program as text (utf-8 first, then the controller's GBK).

    第 196 轮：原来直接拿树上的节点名 RETR，控制器回 550（而且是 GBK 中文，被 utf-8
    解崩，报出来是「解码失败」）。现在按 program_name_candidates 逐个试，第一个能取回
    字节的就用。
    """
    raw = None
    last_error = None
    for candidate in program_name_candidates(name):
        try:
            raw = read_program_bytes(config, candidate, timeout)
            break
        except Exception as error:                       # noqa: BLE001
            last_error = error
    if raw is None:
        # 控制器对不存在的程序回一句被截断的 GBK 应答（实测尾部还多一个 0x9d），
        # 任何编码都拼不回完整中文，直接报「没找到 + 试过哪些名字」更有用。
        if isinstance(last_error, ftplib.error_perm):
            raise RuntimeError("控制器上没有找到程序 %s（已试过：%s）"
                               % (name, "、".join(program_name_candidates(name))))
        raise RuntimeError(decode_ftp_error(last_error) if last_error is not None
                           else ("无法从控制器读取程序 %s" % name))
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1")


def read_program_bytes(config, name, timeout=TIMEOUT):
    """Download one program exactly as the controller stores it (no decoding).

    The TP side of a save is a binary program file: the original hands the
    download to its own worker and writes the bytes out unchanged, so nothing
    is decoded to text on the way through.
    """
    buffer = io.BytesIO()
    ftp = open_ftp(config, timeout, encoding="latin-1")
    try:
        ftp.retrbinary("RETR " + name, buffer.write)
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            ftp.close()
    return buffer.getvalue()


def _program_stem(name):
    return os.path.splitext(os.path.basename(str(name or "")))[0].upper()


def _web_tool(config):
    port = getattr(config, "web_port", None) or 80
    return WebTool("%s:%s" % (config.ip, port),
                   getattr(config, "karel_user", "") or "",
                   getattr(config, "karel_password", "") or "")


def _pendant_state(config, stem):
    """示教器主画面选中的程序，以及任务表里占用这个名字的记录。"""
    tool = _web_tool(config)
    shell = tool.status.get_var_value("*SYSTEM*", "$SHELL_WRK.$ROUT_NAME")
    if shell is False or shell is None:
        shell = ""
    shell = str(shell).strip().upper()
    try:
        tasks = tool.prgstate_tp_tasks() or []
    except Exception:
        tasks = []
    mine = [task for task in tasks
            if stem in (str(task.get("program") or "").upper(),
                        str(task.get("current_program") or "").upper())]
    return tool, shell, mine


def _close_open_program(config, name):
    """原版上传前会看示教器有没有打开这个程序。

    没选中就直接上传。选中了但只是中止，先切到 ``-BCKEDT-`` 把画面关掉再上传，
    所以不会因为 MEMO-068 报「内容不完整」。正在执行或暂停则停下来，不覆盖。
    返回 (可以上传, 说明)。说明为 ``closed`` 表示刚刚关掉了主画面。
    """
    stem = _program_stem(name)
    if not stem:
        return True, ""
    try:
        tool, shell, mine = _pendant_state(config, stem)
    except Exception:
        return True, ""
    if shell != stem and not mine:
        return True, ""
    status = str((mine[0].get("status") if mine else "ABORTED") or "").upper()
    if status in ("RUNNING", "PAUSED", "HELD"):
        word = {"RUNNING": "执行", "PAUSED": "暂停", "HELD": "暂停"}.get(status, status)
        return False, ("程序 %s 正在示教器上%s，没有覆盖。请先停止该程序后再上传。"
                       % (stem, word))
    deadline = time.time() + 1.5
    while True:
        if not tool.programs.txchgprg("-BCKEDT-"):
            break
        try:
            again = tool.status.get_var_value("*SYSTEM*", "$SHELL_WRK.$ROUT_NAME")
        except Exception:
            again = ""
        if str(again or "").strip().upper() != stem:
            return True, "closed"
        if time.time() >= deadline:
            break
        time.sleep(0.25)
    return False, ("程序 %s 正在示教器上打开（MEMO-068 指定程序使用中），"
                   "自动关闭没有生效。请先退出该程序后再上传，这次没有覆盖。"
                   % stem)


def _listed_now(ftp, name):
    leaf = os.path.basename(str(name)).lower()
    stem = _program_stem(name).lower()
    try:
        listing = [str(item).replace("\\", "/").rsplit("/", 1)[-1].lower()
                   for item in ftp.nlst()]
    except ftplib.all_errors:
        return True
    if not listing:
        return True
    return leaf in listing or (stem + ".ls") in listing or (stem + ".tp") in listing


def _listing_has(ftp, name, wait=2.0):
    """控制器 load 完才把名字放进目录。写完立刻查会空，第一次上传就被误报失败。"""
    deadline = time.time() + wait
    while True:
        if _listed_now(ftp, name):
            return True
        if time.time() >= deadline:
            return False
        time.sleep(0.25)


def upload_program_text(config, name, text, timeout=TIMEOUT):
    """Send one program back to the controller, prepared the way the original does.

    The original's app/core/controllers/upload_text.py runs before every STOR
    (single upload, batch upload, rename, paste): format_upload_text renumbers the
    LS body through LSParser.format, sanitize_upload_content_text strips automatic
    inline comments, CALL parameter names, wrapped AND/OR continuation lines and
    the SELECT ELSE placeholder, then encode_upload_content turns the result into
    gbk bytes (latin-1 with 'replace' when a character has no gbk code) and logs
    the final program text.  Rebuilt in uploadtext.py with the same function names.
    """
    prepared = uploadtext.prepare_upload_content_text(name, text)
    body = uploadtext.encode_upload_content(name, prepared)
    # 原版上传前若示教器正打开这个程序（中止状态），会先切到 -BCKEDT- 再写。
    # 不先关的话，控制器回 226，随即因 MEMO-068 把文件丢掉。
    allowed, note = _close_open_program(config, name)
    if not allowed:
        raise RuntimeError(note)
    closed = note == "closed"
    # 第 203 轮补充：上传也一样要按字节走。STOR 成功后控制器回的是**中文（GBK）**
    # 应答，控制连接按 utf-8 解就会抛 `'utf-8' codec can't decode byte 0xfe`——
    # 文件其实已经传上去了，却被报成「上传失败」。
    ftp = open_ftp(config, timeout, encoding="latin-1")
    try:
        def _store():
            try:
                ftp.storbinary("STOR " + name, io.BytesIO(body))
                return ""
            except ftplib.error_perm as error:
                detail = decode_ftp_error(error)
                if "550" not in detail and "550" not in str(getattr(error, "args", "")):
                    raise
                # 刚建好或正打开的程序，第一次 STOR 常回 550「指定程序使用中」。
                # 关掉主画面后再传一次就能成，不必让用户自己点第二遍。
                if "使用中" in detail or "in use" in detail.lower():
                    return detail
                raise RuntimeError(
                    "控制器拒绝写入 %s（550）。请先在示教器上停止该程序后再上传。%s"
                    % (name, detail)) from error

        refused = _store()
        kept = (not refused) and _listing_has(ftp, name)
        if not kept:
            try:
                _web_tool(config).programs.txchgprg("-BCKEDT-")
            except Exception:
                pass
            time.sleep(0.6)
            closed = True
            refused = _store()
            kept = (not refused) and _listing_has(ftp, name)
        if not kept:
            raise RuntimeError(
                "控制器没有留下 %s。示教器报的是「指定程序使用中」"
                "（MEMO-068）。请在示教器上退出该程序后再上传。"
                % name)
        if closed:
            try:
                _web_tool(config).programs.txchgprg(_program_stem(name))
            except Exception:
                pass
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            ftp.close()


# ---------------------------------------------------------------------- HTTP
def check_web_server(config, timeout=TIMEOUT, basic_auth=False):
    """The controller's web server on Web Port; the original's four answers."""
    address = "http://%s:%d/" % (config.ip, config.web_port)
    request = urllib.request.Request(address)
    if basic_auth and config.karel_user:
        import base64
        token = ("%s:%s" % (config.karel_user, config.karel_password)).encode("utf-8")
        request.add_header("Authorization", "Basic " + base64.b64encode(token).decode("ascii"))
    try:
        with urllib.request.urlopen(request, timeout=_timeout(timeout)) as response:
            response.read(64)
        return True, ""
    except urllib.error.HTTPError as error:
        code = error.code
        if code == 401:
            return False, "Karel 用户名或密码错误 (401 Unauthorized)"
        if code == 403:
            return False, "HTTP 请求被拒绝 (403 Forbidden)"
        if code == 404:
            return False, ("Web server 无法访问 (404 Not Found)\n请检查 IP (%s)"
                           " 和 Web Port (%d) 是否正确"
                           % (config.ip, config.web_port))
        return False, ("Web server 响应异常: %d\n请检查网络连接或端口设置"
                       % code)
    except urllib.error.URLError as error:
        reason = getattr(error, "reason", error)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return False, "Web Server 连接超时"
        return False, "Web Server 连接拒绝\n%s" % reason
    except (socket.timeout, TimeoutError):
        return False, "Web Server 连接超时"
    except OSError as error:
        return False, "Web Server 异常: %s" % error


class WebTool(object):
    """第 163 轮：原文连接流程里那个 ``robot_server``。

    device_connect_worker.py 第 114 行是
    ``robot_server = web_tool_cls(host_str, karel_user, karel_password)``，
    host_str 是 ``"ip:port"`` 一整串；后面只用它三样：
    ``check_connect_status()``、``set_var_value(owner, name, value)`` 和
    ``robot_version``。原文的 FanucWebserverTool 一个类全包了，复刻这边网页和
    RPC 各在一个类里，这里合成一个：网页交给 ``fanucweb.WebServer``，
    RPC 与版本号交给 ``fanuc_status.RobotStatus``（27 支方法都在那个 mixin 上）。
    """

    def __init__(self, host, user="", password="", timeout=TIMEOUT):
        import fanuc_registers
        import fanuc_status
        import fanucweb
        self.host = host
        ip, _sep, port = host.partition(":")
        self.ip = ip or host
        try:
            self.port = int(port) if port else DEFAULT_WEB_PORT
        except ValueError:
            self.port = DEFAULT_WEB_PORT
        self.timeout = _timeout(timeout)
        self.web = fanucweb.WebServer(self.ip, user=user, password=password,
                                      port=self.port, timeout=self.timeout)
        self.status = fanuc_status.RobotStatus(
            self.web, transport=fanuc_status.WebTransport(self.web))
        # 第 164 轮：原文的 FanucWebserverTool 一个对象同时管网页、寄存器、状态，
        # 监控面板那边要的就是寄存器那半边（read_support_type / read_r_data …），
        # 所以这里把它也挂在同一个连接上，别让面板自己再造一个网页对象。
        self.registers = fanuc_registers.Registers(self.web)
        # fanucprograms.Programs(web=…) 会拿 getattr(web, "tool", None) 当自己的
        # tool（第 162 轮那条真 RPC 的钩子），这样它自动落到这个连接上。
        try:
            self.web.tool = self
        except Exception:                              # noqa: BLE001
            pass

    def __getattr__(self, name):
        """把「状态」与「寄存器」两边的方法按名字接上来。

        原文那个 tool 一个类包了全部操作，复刻拆成 ``status``（27 支状态/变量）
        与 ``registers``（读寄存器、读 IO 汇总）两块；谁按老名字调 ``read_r_data``
        或 ``get_var_value``，这里替他找到那一块。私名不代问，免得把初始化里的
        探测变成 AttributeError 之外的怪东西。
        """
        if name.startswith("_"):
            raise AttributeError(name)
        for part in ("status", "registers"):
            holder = self.__dict__.get(part)
            if holder is None:
                continue
            try:
                return getattr(holder, name)
            except AttributeError:
                continue
        raise AttributeError(name)

    @property
    def robot_version(self):
        """原文 ``getattr(robot_server, 'robot_version', 0.0)`` 读的就是这个。"""
        return getattr(self.status, "robot_version", 0.0)

    def check_connect_status(self):
        """原文的 check_connect_status()：取首页的状态码（0 表示没答上来）。"""
        code, _text = self.web.page("/")
        return code

    def set_var_value(self, owner, name, value):
        """原文的 set_var_value()：强制解锁要写 ``$HTTP_AUTH[2].$TYPE``。"""
        return self.status.set_var_value(owner, name, value)

    # 第 165 轮：程序操作也从这个连接对象上要。原文 program_operations.py 把
    # new_get_all_program / get_all_macro_program 都挂在这个 tool 上（自己拼
    # self.robot_ip 的网址），主窗口拿到的就是连接流程造的那一个，不再另铺一条路。
    # 取法仍是原文那种裸 GET（见 plain_text），所以这两个方法只是把「谁来取」
    # 收拢到同一个对象上，线上的请求一个字节没变。
    def new_get_all_program(self, timeout=None):
        """原文第 220 行 new_get_all_program：[{name, type}, …]。"""
        import programs
        return programs.parse_program_states(
            plain_text(self.ip, programs.PROGRAM_STATE_PATH,
                       self.timeout if timeout is None else timeout))

    def get_all_macro_program(self, timeout=None):
        """原文第 236 行 get_all_macro_program：[(宏名, 程序名), …]。"""
        return parse_macro_table(
            plain_text(self.ip, SYSMACRO_PATH,
                       self.timeout if timeout is None else timeout))

    @property
    def programs(self):
        """第 166 轮：这个连接上的程序操作对象，只造一个。

        ``fanucprograms.Programs`` 是原文 program_operations.py 那一套（改注释、
        TXCHGPRG、TP 任务表、注释表都在里面），它自己的 RPC 钩子会拿
        ``getattr(web, "tool", None)``，而 ``__init__`` 里已经把 ``web.tool`` 指回
        ``self``，所以它自动落在这条连接上，不会另开一个网页对象。
        连上之后谁要用就 ``web_tool.programs``，断开时随 ``web_tool`` 一起丢掉。
        """
        holder = self.__dict__.get("_programs")
        if holder is None:
            import fanucprograms
            holder = fanucprograms.Programs(web=self.web, tool=self)
            self.__dict__["_programs"] = holder
        return holder

    def program_comments(self):
        """原文第 128 行 get_program_comments：INDEX_TP.HTM 上那张注释表。"""
        return self.programs.get_program_comments()

    def prgstate_tp_tasks(self):
        """原文第 79 行 get_prgstate_tp_tasks：PRGSTATE 里的 TP 任务表。"""
        return self.programs.get_prgstate_tp_tasks()


def web_refusal(config, code):
    """原文第 135–145 行：状态码翻成标题与正文，一字不改。"""
    if code == 401:
        return "Web Server 连接拒绝", "Karel 用户名或密码错误 (401 Unauthorized)"
    if code == 403:
        return "Web Server 连接拒绝", "HTTP 请求被拒绝 (403 Forbidden)"
    if code == 404:
        return ("Web Server 无法访问",
                "Web server 无法访问 (404 Not Found)\n请检查 IP (%s)"
                " 和 Web Port (%d) 是否正确" % (config.ip, config.web_port))
    return ("Web Server 异常",
            "Web server 响应异常: %s\n请检查网络连接或端口设置" % (code,))


# ------------------------------------------------------------------ 宏指令表
# # 复刻新增：原文 app/core/fanuc/program_operations.py 第 236 行
# get_all_macro_program —— 用一次 GET 读控制器的变量文本 $MACROTABLE，再用两条
# 正则把「序号 → 宏名」和「序号 → 程序名」各收成一张表。常量池里的三个字面量
# 依次是 'http://'、'/MD/SYSMACRO.VA' 和 ''（没有程序名时的默认值）；
# 名字表里只有 robot_ip、没有 web_port，所以原文这条请求按 IP 直连 80 端口，
# 复刻照抄这一点（见 MECHANICS §21）。
SYSMACRO_PATH = "/MD/SYSMACRO.VA"
MACRO_NAME_PATTERN = r"\$MACROTABLE\[(\d+)\]\.\$MACRO_NAME.*?'(.*?)'"
MACRO_PROG_PATTERN = r"\$MACROTABLE\[(\d+)\]\.\$PROG_NAME.*?'(.*?)'"
# The controller answers in utf-8 sometimes and in its own GBK the rest of the
# time; same two tries as read_program_text.
WEB_ENCODINGS = ("utf-8-sig", "gb18030")


def parse_macro_table(content):
    """The two maps and then items() over them, as the original does.

    Returns a list of (宏名, 程序名) pairs; the program name is "" when that
    index has no \$PROG_NAME line. Pure text in, pairs out, so it can be
    tested without a controller.
    """
    macro_name_map = {}
    for index, name in re.findall(MACRO_NAME_PATTERN, content or ""):
        macro_name_map[index] = name.strip()
    prog_name_map = {}
    for index, name in re.findall(MACRO_PROG_PATTERN, content or ""):
        prog_name_map[index] = name.strip()
    result = []
    for index, macro_name in macro_name_map.items():
        result.append((macro_name, prog_name_map.get(index, "")))
    return result


def _read_text(address, timeout=TIMEOUT):
    """One bare GET, decoded to text (utf-8 first, then the controller's GBK)."""
    with urllib.request.urlopen(address, timeout=_timeout(timeout)) as response:
        raw = response.read()
    for encoding in WEB_ENCODINGS:
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1")


def plain_text(ip, path, timeout=TIMEOUT):
    """第 165 轮：原文 new_get_all_program / get_all_macro_program 那种取法。

    program_operations.py 第 220 / 236 行都是
    ``requests.get('http://' + self.robot_ip + path)``——只拼机器人 IP，**不带**
    Web Port、不带认证头，也不传 timeout（复刻按 MECHANICS §22 保留自己那个 5 秒守护）。
    所以这条路不能借 fanucweb.WebServer（那个会带端口与认证），只借调用它的对象。
    """
    return _read_text("http://%s%s" % (ip, path), timeout)


def web_text(config, path, timeout=TIMEOUT):
    """One GET to the controller's web server, decoded to text."""
    return plain_text(config.ip, path, timeout)


def fetch_macro_table(config, timeout=TIMEOUT):
    """Get the controller's macro table, already as (宏名, 程序名) pairs."""
    return parse_macro_table(web_text(config, SYSMACRO_PATH, timeout))


def fetch_program_states(config, timeout=TIMEOUT):
    """Get the controller's program table as [{'name', 'type'}], in file order.

    Same one GET over the same web server as the macro table; only the path and
    the pattern differ (both live in `programs`). The original passes no timeout
    at all here — its requests.get would wait forever — so the rebuild keeps its
    own 5 s guard instead; said plainly in MECHANICS §22.
    """
    return programs.parse_program_states(
        web_text(config, programs.PROGRAM_STATE_PATH, timeout))


# ----------------------------------------------------------------- connect flow
WRITE_PERMISSION_HINT = (
    "FTP 已成功连接，但写入权限测试未通过。\n\n控制器返回：%s\n\n"
    "请检查：\n"
    "1、是否启用了密码功能？菜单-设置-密码，若启用了请在软件中检查 FTP 密码是否已正确输入。\n"
    "2、若系统版本<=8.3的真机，请确认是否选购了 R796-Ascii Program Loader 选项。\n\n"
    "确定后将以当前状态继续连接。后续执行上传、新建、重命名或删除时，可能再次遇到相同问题。")


def connect_device(config, report=None, should_cancel=None,
                   allow_force_unlock=False, ftp_connection_factory=None,
                   write_access_validator=None, web_tool_cls=None):
    """device_connect_worker.py:29 — the original's two tests, its order and words.

    status is "success", "warning", "error" or "cancelled"; title/message come
    back ready for the dialog to show.  The three factories are the original's
    own parameters of the same names, so this can be run without a controller.
    """
    ftp_connection_factory = ftp_connection_factory or open_ftp
    write_access_validator = write_access_validator or validate_ftp_write_access
    web_tool_cls = web_tool_cls or WebTool

    def say(text):
        if report is not None:
            report(text)

    def cancelled():
        return bool(should_cancel is not None and should_cancel())

    def result(status, title, message, ftp_ok=False, names=None, version=None,
               tool=None):
        return {"status": status, "title": title, "message": message,
                "ftp_status_ok": ftp_ok,
                "robot_version": "" if version is None else version,
                "ip": config.ip, "program_names": names or [],
                # 第 164 轮：连上之后那个网页工具跟着结果交出去，主窗口把同一个
                # 对象交给监控面板（原文 worker 也是这样把 robot_server 留着用）。
                "tool": tool}

    def names():
        try:
            return fetch_program_names(config)
        except Exception:                              # noqa: BLE001
            return []

    # -- 1. FTP: log in, then prove we may write --------------------------
    say("正在测试 FTP 连接...")
    if cancelled():
        return result("cancelled", "连接失败", "")
    try:
        ftp = ftp_connection_factory(config)
        try:
            write_access_validator(ftp)
        finally:
            try:
                ftp.quit()
            except ftplib.all_errors:
                ftp.close()
    except FtpWritePermissionError as error:
        say("FTP 写入权限测试返回 550，等待用户确认是否继续: %s" % error)
        return result("warning", "FTP 写入权限测试未通过",
                      WRITE_PERMISSION_HINT % (str(error) or "550"), names=names())
    except RuntimeError as error:
        return result("error", "FTP 连接或写入权限失败",
                      "无法建立可写 FTP 连接 (IP: %s, Port: %d)\n错误信息: %s"
                      % (config.ip, config.port, error))
    except (socket.timeout, TimeoutError):
        return result("error", "FTP 连接或写入权限失败",
                      "无法建立可写 FTP 连接 (IP: %s, Port: %d)\n错误信息: 连接超时"
                      % (config.ip, config.port))
    except ftplib.all_errors as error:
        return result("error", "FTP 连接或写入权限失败",
                      "无法建立可写 FTP 连接 (IP: %s, Port: %d)\n错误信息: %s"
                      % (config.ip, config.port, decode_ftp_error(error) or error))
    except OSError as error:
        return result("error", "FTP 连接或写入权限失败",
                      "无法建立可写 FTP 连接 (IP: %s, Port: %d)\n错误信息: %s"
                      % (config.ip, config.port, error))
    say("FTP 连接与写入权限测试成功: %s:%d" % (config.ip, config.port))

    # -- 2. the web server -------------------------------------------------
    say("正在测试 Web Server 连接...")
    if cancelled():
        return result("cancelled", "连接失败", "", ftp_ok=True, names=names())
    host_str = "%s:%d" % (config.ip, config.web_port)
    try:
        robot_server = web_tool_cls(host_str, config.karel_user,
                                    config.karel_password)
        version = getattr(robot_server, "robot_version", 0.0)
        say("使用%s 实例化了FanucWebserverTool类" % host_str)
        code = robot_server.check_connect_status()
    except Exception as error:                          # noqa: BLE001
        say("Web Server 初始化失败: %s" % error)
        return result("error", "Web Server 连接异常",
                      "初始化 Web 工具失败 (IP: %s)\n错误信息: %s"
                      % (config.ip, error), ftp_ok=True)
    say("FanucWebserverTool连接响应: %s" % code)
    if cancelled():
        return result("cancelled", "连接失败", "", ftp_ok=True, names=names())
    if code == 200:
        say("设备连接流程完成: %s (%s)" % (config.name, config.ip))
        return result("success", "连接成功", "设备连接流程完成",
                      ftp_ok=True, names=names(), version=version,
                      tool=robot_server)

    title, message = web_refusal(config, code)
    if allow_force_unlock and config.force_unlock and code in (401, 403):
        say("正在尝试强制解锁 KAREL 权限...")
        try:
            if robot_server.set_var_value("*SYSTEM*", "$HTTP_AUTH[2].$TYPE", "3"):
                say("强制解锁KAREL权限成功")
                return result("success", "连接成功", "强制解锁KAREL权限成功",
                              ftp_ok=True, names=names(), version=version,
                              tool=robot_server)
            raise RuntimeError("设置变量失败")
        except Exception as error:                      # noqa: BLE001
            say("强制解锁KAREL权限失败: %s" % error)
            return result("error", "权限解锁失败",
                          "尝试强制解锁 KAREL 权限失败: %s\n请手动更改权限或检查配置"
                          % (error,), ftp_ok=True)

    say("Web server连接失败: %s - %s" % (code, message))
    return result("error", title, message, ftp_ok=True)


# ------------------------------------------------------------------ 自检
def _selfcheck():
    """第 163 轮：网址适配层与连接流程，全部用假对象，不联网。

        python -u -X utf8 device.py
    """
    import fanuc_status

    failed = []

    def check(label, got, want):
        if got == want:
            print(u"  好  %s" % label)
        else:
            print(u"  错  %s：%r（应该是 %r）" % (label, got, want))
            failed.append(label)

    class FakePage(object):
        def __init__(self, code=200, text=u"{}"):
            self.code, self.text, self.paths = code, text, []

        def page(self, path):
            self.paths.append(path)
            return self.code, self.text

    print(u"网址适配层")
    page = FakePage()
    transport = fanuc_status.WebTransport(page)
    answer = transport(u"http://10.0.0.9:8080/comet/rpc?func=VMIP_READVA")
    check(u"整条网址剥成 path", page.paths[0], u"/comet/rpc?func=VMIP_READVA")
    check(u"状态码原样包回来", answer.status, 200)
    try:
        transport(u"http://10.0.0.9/comet/rpc", u"POST")
    except ValueError as error:
        check(u"非 GET 明确报错", u"GET" in str(error), True)
    else:
        check(u"非 GET 明确报错", u"没报错", u"ValueError")
    page = FakePage()
    fanuc_status.WebTransport(page)(u"HTTP://10.0.0.9")
    check(u"没 path 就当根", page.paths[0], u"/")

    print(u"网页工具外壳")
    tool = WebTool(u"10.0.0.9:8080", u"karel", u"pw")
    check(u"host 拆成 ip", tool.ip, u"10.0.0.9")
    check(u"host 拆成端口", tool.port, 8080)
    check(u"没问过 RPC 时版本是 0.0", tool.robot_version, 0.0)

    class FakeServer(object):
        def __init__(self, code=200, version=9.4, unlock_ok=True, boom=None):
            self.code, self.robot_version = code, version
            self.unlock_ok, self.boom = unlock_ok, boom
            self.host, self.written = None, []

        def __call__(self, host, user, password):
            self.host = (host, user, password)
            if self.boom is not None:
                raise self.boom
            return self

        def check_connect_status(self):
            return self.code

        def set_var_value(self, owner, name, value):
            self.written.append((owner, name, value))
            return self.unlock_ok

    class FakeFtp(object):
        def quit(self):
            pass

    print(u"连接流程")
    original_names = globals()["fetch_program_names"]
    globals()["fetch_program_names"] = lambda config: [u"P1"]
    config = DeviceConfig(name=u"Robot-1", ip=u"10.0.0.9", web_port=8080,
                          karel_user=u"karel", karel_password=u"pw")
    spoken = []

    def run(server, unlock=False):
        del spoken[:]
        return connect_device(config, report=spoken.append,
                             allow_force_unlock=unlock,
                             ftp_connection_factory=lambda config: FakeFtp(),
                             write_access_validator=lambda ftp: None,
                             web_tool_cls=server)
    try:
        server = FakeServer()
        payload = run(server)
        check(u"200 算连上", payload["status"], u"success")
        check(u"标题是连接成功", payload["title"], u"连接成功")
        check(u"版本号跟着回来", payload["robot_version"], 9.4)
        check(u"host 是 ip:port 一整串", server.host[0], u"10.0.0.9:8080")
        check(u"Karel 账号传给了网页工具", server.host[1], u"karel")
        check(u"话都说了", spoken,
              [u"正在测试 FTP 连接...",
               u"FTP 连接与写入权限测试成功: 10.0.0.9:21",
               u"正在测试 Web Server 连接...",
               u"使用10.0.0.9:8080 实例化了FanucWebserverTool类",
               u"FanucWebserverTool连接响应: 200",
               u"设备连接流程完成: Robot-1 (10.0.0.9)"])
        # 第 164 轮：连上时那个工具要跟着结果交出去，主窗口才能把它给监控面板。
        check(u"连上时工具跟着结果走", payload["tool"] is server, True)
        check(u"没好上来的工具是 None", run(FakeServer(code=500))["tool"], None)

        print(u"一个连接对象三种用法")
        tool = WebTool(u"10.0.0.9:8080", u"karel", u"pw")
        check(u"寄存器那半边在同一台机器上", tool.registers.robot_ip, u"10.0.0.9")
        check(u"读寄存器按老名字能用", hasattr(tool, u"read_r_data"), True)
        check(u"读 IO 汇总按老名字能用", hasattr(tool, u"read_support_type"), True)
        check(u"状态那半边按老名字能用", hasattr(tool, u"get_var_value"), True)
        check(u"程序那边能从网页对象找到它",
              getattr(tool.web, u"tool", None) is tool, True)
        try:
            tool.nothing_like_this
        except AttributeError:
            check(u"没有的名字照旧报 AttributeError", True, True)
        else:
            check(u"没有的名字照旧报 AttributeError", u"没报错", u"AttributeError")

        print(u"程序操作也走这个工具")
        original_read = globals()["_read_text"]
        addresses = []

        def fake_read(address, timeout=TIMEOUT):
            addresses.append((address, timeout))
            return u""

        globals()["_read_text"] = fake_read
        try:
            plain_text(u"10.0.0.9", u"/MD/PRGSTATE.DG")
            check(u"只拼 IP 不带 Web Port", addresses[-1][0],
                  u"http://10.0.0.9/MD/PRGSTATE.DG")
            check(u"仍带 5 秒守护", addresses[-1][1], TIMEOUT)
        finally:
            globals()["_read_text"] = original_read

        original_plain = globals()["plain_text"]
        asked = []

        def fake_plain(ip, path, timeout=TIMEOUT):
            asked.append((ip, path))
            if path == u"/MD/PRGSTATE.DG":
                return u"PROG1  TP\nMAIN\tPC\n"
            return (u"$MACROTABLE[1].$MACRO_NAME='M1'\n"
                    u"$MACROTABLE[1].$PROG_NAME='PROG1'\n")

        globals()["plain_text"] = fake_plain
        try:
            rows = tool.new_get_all_program()
            check(u"程序表按原文路径要", asked[-1], (u"10.0.0.9", u"/MD/PRGSTATE.DG"))
            check(u"程序名与类型两列", rows,
                  [{u"name": u"PROG1", u"type": u"TP"},
                   {u"name": u"MAIN", u"type": u"PC"}])
            pairs = tool.get_all_macro_program()
            check(u"宏表也从这台机器要", asked[-1], (u"10.0.0.9", u"/MD/SYSMACRO.VA"))
            check(u"宏名与程序名成对", pairs, [(u"M1", u"PROG1")])
        finally:
            globals()["plain_text"] = original_plain
        check(u"401 正文", run(FakeServer(code=401))["message"],
              u"Karel 用户名或密码错误 (401 Unauthorized)")
        check(u"403 正文", run(FakeServer(code=403))["message"],
              u"HTTP 请求被拒绝 (403 Forbidden)")
        payload = run(FakeServer(code=404))
        check(u"404 标题", payload["title"], u"Web Server 无法访问")
        check(u"404 正文带 IP 与端口", payload["message"],
              u"Web server 无法访问 (404 Not Found)\n请检查 IP (10.0.0.9)"
              u" 和 Web Port (8080) 是否正确")
        payload = run(FakeServer(code=500))
        check(u"别的码算异常", payload["title"], u"Web Server 异常")
        check(u"异常正文不带 HTTP 三个字母", payload["message"],
              u"Web server 响应异常: 500\n请检查网络连接或端口设置")
        payload = run(FakeServer(boom=RuntimeError(u"连不上")))
        check(u"造不出工具时的正文", payload["message"],
              u"初始化 Web 工具失败 (IP: 10.0.0.9)\n错误信息: 连不上")

        print(u"强制解锁")
        config.force_unlock = True
        server = FakeServer(code=401)
        payload = run(server, unlock=True)
        check(u"解锁成功算连上", payload["status"], u"success")
        check(u"解锁成功的正文", payload["message"], u"强制解锁KAREL权限成功")
        check(u"写的是 $HTTP_AUTH[2].$TYPE = 3", server.written,
              [(u"*SYSTEM*", u"$HTTP_AUTH[2].$TYPE", u"3")])
        payload = run(FakeServer(code=403, unlock_ok=False), unlock=True)
        check(u"解锁失败标题", payload["title"], u"权限解锁失败")
        check(u"解锁失败正文", payload["message"],
              u"尝试强制解锁 KAREL 权限失败: 设置变量失败\n"
              u"请手动更改权限或检查配置")
        server = FakeServer(code=401)
        run(server, unlock=False)
        check(u"没允许解锁就不写变量", server.written, [])
        check(u"没允许解锁仍是错", payload["status"], u"error")
    finally:
        globals()["fetch_program_names"] = original_names

    print(u"自检%s（%d 处不对）"
          % (u"通过" if not failed else u"失败", len(failed)))
    return 0 if not failed else 1


if __name__ == u"__main__":
    raise SystemExit(_selfcheck())
