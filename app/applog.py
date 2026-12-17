# -*- coding: utf-8 -*-
"""运行日志（原程序 app/core/logger.py，加 config 里的 Log/AutoRecord 与设置里的「日志」分组）。

原程序 app/core/logger.py 一共 11 个公开名字：logger / init_logger /
set_file_logging_enabled / set_console_logging_enabled / is_file_logging_enabled /
is_console_logging_enabled / get_log_dir / get_log_path_pattern / has_log_files /
export_logs / redact_log_text，底下是一个第三方日志库（loguru）搭的三只 sink
（终端、文件、以及「都不开」）。复刻不装那个库，用同一套公开名字在标准库上自己实现：
开关是 ENABLED / CONSOLE 两个全局，``logger`` 这个名字换成一个只把消息转给本模块
write() 的小对象（原程序那个 logger 就是这个库的句柄）。

原程序写进常数里的几个取值照抄：日志文件名形如 ``<产品名>_YYYY-MM-DD.log``（复刻把
产品名换成中性的 ``app-``，日期照旧 10 位 ``YYYY-MM-DD``）、单文件 10 MB 就换一个、留 7 天、旧的压成
zip、编码 utf-8、文件级别 INFO、终端级别 DEBUG —— 见下面的 LOG_* 几条。原程序那串
带颜色标记的格式串（``<green>{time}…``）复刻用不上（那是给那个库的渲染器看的），
本模块的 write() 自己拼「时间 [级别] 正文」。

导出照原程序 export_logs 的规矩：先看有没有可导出的文件，没有就
``raise FileNotFoundError('暂无可导出的日志文件')``；只收 .log / .txt / .zip 三种，
别的文件不进归档；进归档之前逐个过 _sanitize_log_bytes —— 普通文本按 utf-8 读、
redact_log_text 脱敏后再编码写回，zip 里的每个成员单独脱敏，目录项原样跳过。
脱敏要把 URL 查询串里的值和 password / token / authorization 这类键的值都换成 ***，
字段名与 URL 路径留着，排障时还看得懂。
"""

import io
import os
import re
import sys
import tempfile
import time
import zipfile
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import config

ENABLED = False
# 复刻新增：「重启并终端输出日志」会在新终端里带 --console 再启动一次自己，
# 这时日志除了写文件，也直接打到那个终端上（原程序由 PowerShell 跟读日志文件）。
CONSOLE = False

# 原程序 app/core/logger.py 常量池里那几条：文件名模板、10 MB 换一个、留 7 天、
# 压缩成 zip、编码 utf-8、文件 INFO / 终端 DEBUG。
LOG_FILE_NAME = "app-{time:YYYY-MM-DD}.log"
LOG_FORMAT = ("<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
              "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
              "<level>{message}</level>")
LOG_ROTATION = 10 * 1024 * 1024
LOG_RETENTION_DAYS = 7
LOG_COMPRESSION = "zip"
LOG_ENCODING = "utf-8"
LOG_FILE_LEVEL = "INFO"
LOG_CONSOLE_LEVEL = "DEBUG"
# write() 里用的上限就是 LOG_ROTATION，名字留着是给老调用方看的。
MAX_BYTES = LOG_ROTATION

# 复刻新增：原程序那段 PowerShell 会先设一个「强制写日志」的环境变量再启动程序
# （setting_interface.py:453 常量池里的 $env:…_FORCE_FILE_LOG = '1'），但原程序
# 整包 918 个模块里没有一处读它，所以那个窗口其实常常等不到文件。复刻把它真的
# 读起来：设了=1 就照样往文件里写，那个窗口才看得到日志。变量名换成中性的。
FORCE_LOG_ENV = "TP_EDIT_FORCE_FILE_LOG"

# 原程序 _SENSITIVE_VALUE_PATTERN / _AUTHORIZATION_PATTERN 两条正是这两行。
_SENSITIVE_VALUE_PATTERN = re.compile(
    r"(?i)\b(api[_ -]?key|password|passwd|token|secret)\b[\"']?\s*[:=]\s*[\"']?"
    r"[^\s,;&}\])\"']+")
_AUTHORIZATION_PATTERN = re.compile(
    r"(?i)\b(authorization)\b[\"']?\s*[:=]\s*[\"']?(?:(?:bearer|basic)\s+)?"
    r"[^\s,;}\])\"']+")


def program_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.argv[0]))
    return os.path.dirname(os.path.abspath(__file__))


def _resolve_log_dir():
    """Resolve the real log directory used at runtime.

    先试程序旁边的 logs；建不出来（只读目录之类）就退到系统的临时目录，
    免得日志功能把整个启动过程拖死。原程序同名函数里也有一条退路。
    """
    preferred_dir = os.path.join(program_dir(), "logs")
    try:
        os.makedirs(preferred_dir, exist_ok=True)
        if os.path.isdir(preferred_dir):
            return preferred_dir
    except Exception:                                     # noqa: BLE001
        pass
    fallback_dir = os.path.join(tempfile.gettempdir(), "tp_edit_logs")
    try:
        os.makedirs(fallback_dir, exist_ok=True)
    except Exception:                                     # noqa: BLE001
        pass
    return fallback_dir


def _build_log_path_pattern():
    """原程序同名函数：把日志目录和文件名模板接起来。"""
    return os.path.join(_resolve_log_dir(), LOG_FILE_NAME)


def _reconfigure_sinks(file_enabled, console_enabled):
    """按两个开关重新摆一遍 sink（原程序同名函数，复刻没有那个库）。

    原程序在这里 remove() 掉旧 sink 再 add() 新的（终端一只、文件一只，
    旋转 10 MB / 保留 7 天 / 压 zip）。复刻的「sink」就是 write() 里的两个 if：
    文件那只由 ENABLED 管、终端那只由 CONSOLE 管，所以这里只把两个开关落下去、
    把日志目录建出来，再把文件路径模板交回去给 init_logger 打印。
    """
    global ENABLED, CONSOLE
    ENABLED = bool(file_enabled)
    CONSOLE = bool(console_enabled)
    log_path_pattern = _build_log_path_pattern()
    return log_path_pattern


class _Logger(object):
    """原程序这里的 logger 是那个第三方库的句柄；复刻换成只写文件的小对象。

    只做三件事：把消息拼成本模块 write() 认的一行、带上级别、出错不外抛
    （日志本身不许把程序搞崩）。名字与级别跟那个库的常见用法对齐，
    这样原文里形如 ``logger.info(...)`` 的调用照抄过来就能跑。
    """

    @staticmethod
    def _emit(level, message, args):
        try:
            text = str(message)
            if args:
                text = text.format(*args)
            write(text, level)
        except Exception:                                 # noqa: BLE001
            pass

    def debug(self, message, *args, **kwargs):
        self._emit("DEBUG", message, args)

    def info(self, message, *args, **kwargs):
        self._emit("INFO", message, args)

    def warning(self, message, *args, **kwargs):
        self._emit("WARNING", message, args)

    def error(self, message, *args, **kwargs):
        self._emit("ERROR", message, args)

    # 第 170 轮：原文 logger 是 loguru 的句柄，有一档 critical；崩溃兜底
    # （crashhandler.py）正是按那个库的写法调 logger.critical(...)，少了这档
    # 会静默丢行，所以补上。
    def critical(self, message, *args, **kwargs):
        self._emit("CRITICAL", message, args)

    def exception(self, message, *args, **kwargs):
        self._emit("ERROR", message, args)

    def success(self, message, *args, **kwargs):
        self._emit("INFO", message, args)


logger = _Logger()


def init_logger(enable_file=True, enable_console=True):
    """Initialize loguru sinks for the application.（原文 docstring）

    两个入参的默认值都是 True（原程序同名函数也是 True / True）。摆完 sink 之后
    原程序会打一行「日志系统初始化完成，文件日志：…，终端日志：…，日志目录：…」，
    复刻这行走 logger.info，落到同一个文件里。
    """
    log_path_pattern = _reconfigure_sinks(bool(enable_file), bool(enable_console))
    if log_path_pattern:
        logger.info("日志系统初始化完成，文件日志：{}，终端日志：{}，日志目录：{}",
                    u"开启" if enable_file else u"关闭",
                    u"开启" if enable_console else u"关闭",
                    get_log_dir())
    return log_path_pattern


def set_file_logging_enabled(enabled):
    """Enable or disable file logging at runtime.（原文 docstring）"""
    enabled = bool(enabled)
    _reconfigure_sinks(enabled, CONSOLE)
    return enabled


def set_console_logging_enabled(enabled):
    """Enable or disable console logging at runtime.（原文 docstring）"""
    enabled = bool(enabled)
    _reconfigure_sinks(ENABLED, enabled)
    return enabled


def is_file_logging_enabled():
    """文件日志现在开没开（原程序同名函数读的是 _state 里那个开关）。"""
    return bool(ENABLED)


def is_console_logging_enabled():
    """终端日志现在开没开。"""
    return bool(CONSOLE)


def get_log_dir():
    """Get the actual log directory used by the application.（原文 docstring）"""
    return _resolve_log_dir()


def get_log_path_pattern():
    """Get the loguru file sink path pattern.（原文 docstring，复刻给它同样形状的路径）"""
    return _build_log_path_pattern()


def log_dir():
    folder = get_log_dir()
    return folder


def log_path(day=None):
    day = day or time.strftime("%Y-%m-%d")
    return os.path.join(log_dir(), "app-%s.log" % day)


def enabled():
    return bool(config.get("Log/AutoRecord", False))


def forced():
    """复刻新增：新终端里的那段脚本设了环境变量，就让日志照样落文件。"""
    return os.environ.get(FORCE_LOG_ENV, "") == "1"


def start():
    """Called once at startup; honours the Log/AutoRecord setting."""
    global ENABLED
    ENABLED = enabled() or forced()
    init_logger(ENABLED, CONSOLE)
    if ENABLED or CONSOLE:
        write("应用启动 %s %s" % (config.APP_NAME, config.APP_VERSION))
    return ENABLED


def stop():
    write("应用退出")


def reload_setting():
    global ENABLED
    ENABLED = enabled() or forced()
    _reconfigure_sinks(ENABLED, CONSOLE)
    return ENABLED


def offset_text():
    """本机时区相对 UTC 的差，形如 ``+08:00``（跟着系统时区走，含夏令时）。"""
    minutes = -time.timezone // 60
    if time.localtime().tm_isdst > 0 and time.daylight:
        minutes = -time.altzone // 60
    sign = "+" if minutes >= 0 else "-"
    minutes = abs(minutes)
    return "%s%02d:%02d" % (sign, minutes // 60, minutes % 60)


def stamp():
    """日志行开头的时间：本机时间 + 时区，例如 ``2026-11-25 14:04:44+08:00``。

    # 复刻新增：原程序只写 ``%Y-%m-%d %H:%M:%S``，不记时区，换台机器看就对不上；
    复刻在后面补 +08:00 这样的偏移，时间仍然取自本机时钟，只是把「哪个时区」
    一并写下来，所以跟电脑上看到的时刻永远一致。
    """
    return "%s%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), offset_text())


def write(text, level="INFO"):
    line = "%s [%s] %s\n" % (stamp(), level, text)
    if CONSOLE:
        try:
            sys.stdout.write(line)
            sys.stdout.flush()
        except (IOError, OSError, ValueError):
            pass
    if not ENABLED:
        return ""
    path = log_path()
    try:
        if os.path.isfile(path) and os.path.getsize(path) > MAX_BYTES:
            os.replace(path, path + ".1")
        with io.open(path, "a", encoding=LOG_ENCODING) as handle:
            handle.write(line)
    except (IOError, OSError):
        return ""
    return path


def _exportable(name):
    """可导出的三种后缀，和原程序 export_logs 那张表一样。"""
    return name.lower().endswith((".log", ".txt", ".zip"))


def has_log_files():
    """Whether the runtime log directory currently has exportable files.（原文 docstring）

    原程序是「目录里有没有普通文件」；复刻限定在可导出的 .log / .txt / .zip 三种上，
    跟 export_logs 的收件表对齐（旋转出来的 .log.1 不算）。
    """
    folder = log_dir()
    if not os.path.isdir(folder):
        return False
    try:
        names = os.listdir(folder)
    except OSError:
        return False
    return any(_exportable(name) and os.path.isfile(os.path.join(folder, name))
               for name in names)


def _redact_url_query(match):
    """把一条 URL 查询串里的每个值换成 ***，路径与参数名留着（原文同名函数）。

    只动 query：scheme、host、path 原样留着，排障时还看得出请求的是哪个接口。
    解析失败（不是合法 URL）就原样退回，绝不因为脱敏把日志行吃了。
    """
    value = match.group(0)
    try:
        parsed = urlsplit(value)
        if not parsed.query:
            return value
        query = [(key, "***") for key, _item in parse_qsl(parsed.query,
                                                         keep_blank_values=True)]
        redacted_query = urlencode(query, safe="*")
        return urlunsplit(parsed._replace(query=redacted_query))
    except Exception:                                     # noqa: BLE001
        return value


def redact_log_text(value):
    """移除日志中常见凭据和值，保留可用于排障的字段名和 URL 路径。（原文 docstring）"""
    text = str(value or "")
    text = re.sub(r"https?://[^\s\]\[<>'\"]+", _redact_url_query, text)
    text = _AUTHORIZATION_PATTERN.sub(lambda match: match.group(1) + "=***", text)
    text = _SENSITIVE_VALUE_PATTERN.sub(lambda match: match.group(1) + "=***", text)
    return text


def _sanitize_log_bytes(filename, content):
    """把一份日志内容脱敏后再交出去；zip 逐个成员处理（原文同名函数）。"""
    if not str(filename).lower().endswith(".zip"):
        return redact_log_text(content.decode(LOG_ENCODING,
                                              errors="replace")).encode(LOG_ENCODING)
    source = io.BytesIO(content)
    target = io.BytesIO()
    with zipfile.ZipFile(source, "r") as source_zip:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as target_zip:
            for info in source_zip.infolist():
                if info.is_dir():
                    target_zip.writestr(info, b"")
                    continue
                raw = source_zip.read(info.filename)
                clean = redact_log_text(raw.decode(LOG_ENCODING,
                                                   errors="replace"))
                target_zip.writestr(info, clean.encode(LOG_ENCODING))
    return target.getvalue()


def export_logs(save_path):
    """扫描、脱敏并导出日志，不把原始日志或未知二进制文件直接写入归档。（原文 docstring）

    返回写好的归档绝对路径；一份可导出的文件都没有就抛
    ``FileNotFoundError('暂无可导出的日志文件')``（原程序也这么做）。
    """
    if not has_log_files():
        raise FileNotFoundError("暂无可导出的日志文件")
    save_path = str(save_path)
    if not save_path.lower().endswith(".zip"):
        save_path = save_path + ".zip"
    archive_path = os.path.abspath(save_path)
    folder = os.path.dirname(archive_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    folder = log_dir()
    names = sorted(os.listdir(folder))
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            if not _exportable(name):
                continue
            if os.path.abspath(path) == archive_path:
                continue
            with io.open(path, "rb") as handle:
                raw = handle.read()
            archive.writestr(os.path.basename(path),
                             _sanitize_log_bytes(path, raw))
    return archive_path


def default_export_name():
    """导出对话框里的默认文件名：``tp_edit_logs_`` + ``%Y%m%d_%H%M%S`` + ``.zip``。"""
    return "tp_edit_logs_%s.zip" % time.strftime("%Y%m%d_%H%M%S")


def export_zip(target=None):
    """打包整个日志目录（原程序 setting_interface.py 的「导出调试日志」）。

    真正的活在 export_logs 里（原文那个名字）：只收 .log / .txt / .zip，
    进归档前逐条脱敏。这个函数只是把它的两种失败换成调用方认的
    ``("", "empty")`` / ``("", 出错原因)`` 两个返回值。
    文件名前缀 ``tp_edit_logs_`` 与时间格式 ``%Y%m%d_%H%M%S`` 照原程序。
    """
    if not has_log_files():
        return "", "empty"
    if not target:
        target = os.path.join(fine_folder(), default_export_name())
    try:
        return export_logs(target), ""
    except FileNotFoundError:
        return "", "empty"
    except (IOError, OSError, zipfile.BadZipFile) as error:
        return "", str(error)


def fine_folder():
    """Where the zip goes: the desktop when there is one, else the logs folder."""
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.isdir(desktop):
        return desktop
    return log_dir()
