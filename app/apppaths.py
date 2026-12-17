# -*- coding: utf-8 -*-
"""app_paths.py — 本机数据、缓存、历史备份、远程路由这几类路径都从这里出。

原文 ``app/core/app_paths.py``：12,851 字节，25 个代码对象（模块壳 ＋ 24 个函数），
只干一件事——把「东西放哪」收成一个入口，别的地方一律不再自己拼路径。原文自己在
``cache_root`` 的 docstring 里写了理由：设备缓存和历史备份**目前仍要留在工作目录下的**
``.cache`` 里，集中到这一个模块是为了将来搬到用户数据目录时只改一处。

复刻照这条走：``cache_root()`` 就是 ``<当前工作目录>/.cache``，只有
``get_app_data_dir()`` 回用户数据目录。

一处不照抄：原文的 ``APP_DATA_DIR_NAME`` 就是产品名（``get_app_data_dir`` 的 docstring
里也带着它）。复刻一直用自己的目录名 ``CodeStudio``（``config.py`` / ``device.py`` 当初
就是这么写的），不搬原文品牌，那句话也改成不含品牌的写法。

从原文常量池逐字读出来的路径细节：缓存根 ``.cache``、设备缓存 ``.cache/devices/<身份>``
（只有字符串入参时退回 ``.cache/<IP>`` 的老布局）、历史
``.cache/history/{devices,remote-conflict,syntax}``、更新器 ``.cache/updates/runtime``、
缓存元数据 ``device.json``（字段 ``device_id/name/ip/ftp_port/web_port``，``json.dumps``
用 ``ensure_ascii=False, indent=2``）、迁移备份名 ``<原名>.migrated.<%Y%m%d_%H%M%S>.bak``、
身份白名单 ``[A-Za-z0-9._-]+``、三句报错「设备身份包含不允许的路径字符。」等。
"""
import os
import json
import re
from datetime import datetime
from pathlib import Path

# 用户数据目录名。原文这里是产品名，复刻用自己的（见文件头「一处不照抄」）。
APP_DATA_DIR_NAME = "CodeStudio"
# 缓存目录名。原文为了兼容已经存在的缓存，这个点号开头的名字不能改。
LEGACY_CACHE_DIR_NAME = ".cache"
# 远程路由前缀。原文把它当 ``parse_remote_route`` 的默认参数值，复刻摆成常量再当默认值。
REMOTE_ROUTE_PREFIX = "remote://"

__all__ = [
    "APP_DATA_DIR_NAME",
    "LEGACY_CACHE_DIR_NAME",
    "archive_migrated_file",
    "cache_root",
    "device_cache_dir",
    "device_cache_path",
    "device_cache_path_for_identity",
    "device_identity",
    "device_route_identity",
    "device_endpoint_key",
    "remote_route_key",
    "parse_remote_route",
    "cache_metadata_path",
    "write_device_cache_metadata",
    "cache_metadata_matches",
    "device_history_dir",
    "device_history_dir_for_identity",
    "remote_conflict_history_dir",
    "syntax_history_dir",
    "app_state_path",
    "get_app_data_dir",
    "get_legacy_cache_path",
    "history_root",
    "update_runtime_dir",
]


# ── 两个根 ──────────────────────────────────────────────────────────────
def get_app_data_dir():
    """返回当前用户可写的本机数据目录（原文在这里点了自己的产品名）。"""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if os.name == "nt":
        base_dir = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    else:
        xdg_data_home = os.environ.get("XDG_DATA_HOME")
        base_dir = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base_dir / APP_DATA_DIR_NAME


def get_legacy_cache_path(filename):
    """返回迁移前位于程序工作目录下的持久数据路径。"""
    return cache_root() / filename


def cache_root():
    """返回工作目录下的兼容缓存根目录。

    设备缓存和历史备份目前仍需保持原有 ``.cache`` 布局；集中通过该
    函数构造路径，后续迁移到用户数据目录时只需调整一个入口。
    """
    return Path.cwd() / LEGACY_CACHE_DIR_NAME


# ── 设备身份 ────────────────────────────────────────────────────────────
def device_identity(device_or_ip):
    """返回设备缓存/路由使用的稳定身份。

    完整设备对象优先使用持久化 UUID；旧的字符串调用保留 IP 布局，
    以便读取历史缓存和兼容第三方调用。
    """
    if hasattr(device_or_ip, "id"):
        value = str(getattr(device_or_ip, "id", "") or "").strip()
        if value:
            return value
    return str(getattr(device_or_ip, "ip", device_or_ip) or "").strip()


def _is_safe_identity(value):
    """限制 route/cache 身份为单段安全标识，阻止路径穿越。"""
    return bool(value) and value not in (".", "..") and bool(re.fullmatch(r"[A-Za-z0-9._-]+", value))


def _safe_filename(value):
    """只取文件名本身；空名或带路径分隔符就报错。"""
    value = Path(str(value or "").strip()).name
    if not value or value in (".", "..") or "/" in value or "\\" in value:
        raise ValueError("缓存文件名包含不允许的路径字符。")
    return value


# ── 设备缓存 ────────────────────────────────────────────────────────────
def device_cache_dir(device_or_ip):
    """返回指定设备的程序缓存目录。"""
    identity = device_identity(device_or_ip)
    if not _is_safe_identity(identity):
        raise ValueError("设备身份包含不允许的路径字符。")
    if hasattr(device_or_ip, "id"):
        return cache_root() / "devices" / identity
    return cache_root() / identity


def device_cache_path(device_ip, filename):
    """返回指定设备的缓存目录或目录中的文件路径。"""
    path = device_cache_dir(device_ip)
    if filename:
        return path / _safe_filename(filename)
    return path


def device_cache_path_for_identity(identity, filename=None):
    """按远程 route 中的内部身份定位缓存；不会把 UUID 当作旧 IP 目录。"""
    value = str(identity or "").strip()
    if not _is_safe_identity(value):
        raise ValueError("设备身份包含不允许的路径字符。")
    path = cache_root() / "devices" / value
    if filename:
        path = path / _safe_filename(filename)
    return path


def cache_metadata_path(device_or_ip=None):
    """设备缓存目录里那份「缓存属于谁」的元数据文件。"""
    return device_cache_dir(device_or_ip) / "device.json"


def write_device_cache_metadata(device, filename=None):
    """写 ``device.json``，说明这份缓存属于哪台设备、哪个程序。

    缓存目录是复用的：换过设备（``device.json`` 对不上）时，先把里面旧设备的
    ``.LS`` / ``.TP`` 副本清掉，只留这一次刚写进去的那个。
    """
    path = cache_metadata_path(device)
    path.parent.mkdir(parents=True, exist_ok=True)
    keep_name = ""
    cached = cache_metadata_matches(device)
    if not cached:
        keep_name = str(filename or "").casefold()
        for item in path.parent.iterdir():
            if not item.is_file() or item.suffix.upper() not in (".LS", ".TP"):
                continue
            if keep_name and item.name.casefold() == keep_name:
                continue
            item.unlink()
    device_id = str(getattr(device, "id", "") or "") if hasattr(device, "id") else ""
    payload = {
        "device_id": device_id,
        "name": str(getattr(device, "name", "") or ""),
        "ip": str(getattr(device, "ip", "") or ""),
        "ftp_port": int(getattr(device, "port", 21) or 21),
        "web_port": int(getattr(device, "web_port", 80) or 80),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def cache_metadata_matches(device):
    """这份缓存还是不是同一台设备、同一个端点写的。"""
    path = cache_metadata_path(device)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:                                    # noqa: BLE001
        return False
    try:
        if hasattr(device, "id") and str(payload.get("device_id", "") or "") != str(getattr(device, "id", "") or ""):
            return False
        if str(payload.get("ip", "") or "") != str(getattr(device, "ip", "") or ""):
            return False
        if int(payload.get("ftp_port", -1) or -1) != int(getattr(device, "port", 21) or 21):
            return False
        if int(payload.get("web_port", -1) or -1) != int(getattr(device, "web_port", 80) or 80):
            return False
    except (TypeError, ValueError):
        return False
    return True


# ── 历史备份 ────────────────────────────────────────────────────────────
def history_root():
    """返回远程程序历史备份根目录。"""
    return cache_root() / "history"


def device_history_dir(device_or_ip, program_name=None):
    """返回设备历史目录，可选地追加程序名目录。"""
    identity = device_identity(device_or_ip)
    if not _is_safe_identity(identity):
        raise ValueError("设备身份包含不允许的路径字符。")
    path = Path(history_root())
    if hasattr(device_or_ip, "id"):
        path = path / "devices"
    path = path / identity
    if program_name:
        path = path / _safe_filename(program_name)
    return path


def device_history_dir_for_identity(identity, program_name=None):
    """按远程 route 中的内部身份定位历史目录。"""
    value = str(identity or "").strip()
    if not _is_safe_identity(value):
        raise ValueError("设备身份包含不允许的路径字符。")
    path = history_root() / "devices" / value
    if program_name:
        path = path / _safe_filename(program_name)
    return path


def remote_conflict_history_dir(device_or_ip):
    """返回远程冲突备份目录；有设备 ID 时按 ID 隔离，否则兼容旧 IP 布局。"""
    identity = device_identity(device_or_ip)
    if not _is_safe_identity(identity):
        raise ValueError("设备身份包含不允许的路径字符。")
    if hasattr(device_or_ip, "id"):
        return history_root() / "remote-conflict" / "devices" / identity
    return history_root() / "remote-conflict" / identity


def syntax_history_dir():
    """返回语法配置历史备份目录。"""
    return history_root() / "syntax"


# ── 应用状态与更新 ──────────────────────────────────────────────────────
def app_state_path():
    """返回应用状态文件路径。"""
    return get_legacy_cache_path("app_state.json")


def update_runtime_dir(app_dir=None):
    """返回更新器运行目录，保留安装目录下的兼容布局。"""
    base_dir = Path(app_dir) if app_dir else Path.cwd()
    return base_dir / LEGACY_CACHE_DIR_NAME / "updates" / "runtime"


def archive_migrated_file(path):
    """迁移成功后保留一份旧文件备份，避免静默删除用户数据。"""
    source = Path(path)
    if not source.exists():
        return None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = source.with_name(source.name.replace(".migrated.bak", "")
                              + ".migrated." + timestamp + ".bak")
    os.replace(str(source), str(target))
    return target


# ── 远程路由 ────────────────────────────────────────────────────────────
def device_route_identity(device_or_ip):
    """返回远程 route 使用的内部设备段。"""
    return device_identity(device_or_ip)


def device_endpoint_key(device_or_ip):
    """返回可用于异步请求归属校验的设备端点指纹。"""
    return (device_route_identity(device_or_ip),
            str(getattr(device_or_ip, "ip", "") or ""),
            int(getattr(device_or_ip, "port", 21) or 21),
            int(getattr(device_or_ip, "web_port", 80) or 80))


def remote_route_key(prefix_remote, device_or_identity, filename):
    """构造稳定的远程路由；设备 UUID 只用于内部，不直接展示。"""
    identity = device_route_identity(device_or_identity)
    name = Path(str(filename or "")).name
    return (prefix_remote or "") + identity + "/" + name


def parse_remote_route(route_key, prefix_remote=REMOTE_ROUTE_PREFIX):
    """把远程路由拆回（身份, 文件名）；不是远程路由就回 (None, None)。"""
    value = str(route_key or "")
    if not value.startswith(prefix_remote):
        return (None, None)
    tail = value[len(prefix_remote):].strip().replace("\\", "/")
    if "/" not in tail:
        return (None, None)
    identity, filename = tail.split("/", 1)
    if not _is_safe_identity(identity):
        return (None, None)
    return (identity, Path(filename).name)
