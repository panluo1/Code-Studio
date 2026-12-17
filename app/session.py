# -*- coding: utf-8 -*-
"""
恢复上次工作 / 清除上次工作记录.

Everything here comes from the original's own two modules:

    app/core/workspace_memory.py                 file offset 0x127280 (2,897 bytes)
        WorkspaceMemoryStore.__init__   line   13   'workspace_memory.json'
        WorkspaceMemoryStore._read      line   16   '读取上次工作记录失败：'
        WorkspaceMemoryStore._write     line   26   '保存上次工作记录失败：'
        WorkspaceMemoryStore.load       line   40   panes / tabs / route / syntax_hidden / current
        WorkspaceMemoryStore.save       line   62   (only when there is at least one tab)
        WorkspaceMemoryStore.remove     line   69
        module docstring: '按设备保存上次工作状态，不保存程序正文或设备凭据。'

    app/ui/main_window_parts/mainwindow_workspace_memory.py   file offset 0x29564F
        WorkspaceMemoryMixin._showWorkspaceMemoryNotice   line  77
        WorkspaceMemoryMixin._saveWorkspaceMemory         line 114
        WorkspaceMemoryMixin.clearWorkspaceMemory         line 162
        WorkspaceMemoryMixin.restoreWorkspaceMemory       line 185
        WorkspaceMemoryMixin._finishWorkspaceMemoryRestore line 359

    app/ui/components/editor/workspace_utils.py   file offset 0x22DF87 (1,493 bytes)
        resolve_existing_route_key  line  11
        dedupe_route_keys           line  28
        next_view_key               line  50   '#view:'

The store keeps one record per device connection address (``IP:port``), never the
program text and never the username or password.  This module holds no Qt import so
the rules can be tested without a window.
"""

import datetime
import io
import json
import os

import device as devicemod

# -- file -------------------------------------------------------------------
STORE_FILE = "workspace_memory.json"
PANES = 2                     # 原文 load 里 1 <= len(panes) <= 2
MAX_TABS = 20                 # 每块面板最多记这么多个 tab
VIEW_KEY_PREFIX = "#view:"
SPLIT_RIGHT = "right"         # 原文 split 的两种取值（"right" / "bottom"）
SPLIT_BOTTOM = "bottom"
SPLIT_MODES = (SPLIT_RIGHT, SPLIT_BOTTOM)

# -- 恢复上次工作 notice (mainwindow_workspace_memory.py:77) -----------------
NOTICE_TITLE = "恢复上次工作"
NOTICE_TEXT = "可恢复上次打开的程序和查看位置。"
NOTICE_SAVED_AT = "保存时间："
NOTICE_UNKNOWN_TIME = "未知"
NOTICE_ACTION = "恢复"
NOTICE_MS = 10000

# -- restore messages (mainwindow_workspace_memory.py:185) ------------------
NEED_SYNC_TITLE = "暂时无法恢复"
NEED_SYNC_TEXT = "请先连接设备并成功同步程序。"
NO_RECORD_TITLE = "暂无记录"
NO_RECORD_TEXT = "这台设备还没有可恢复的上次工作记录。"
ENDPOINT_TITLE = "连接地址已变化"
ENDPOINT_TEXT = "上次记录来自不同的设备连接地址，暂不恢复。"
GONE_TITLE = "无法恢复"
GONE_TEXT = "记录中的程序已不存在或无法访问，未改变当前工作区。"
PROGRESS_TITLE = "正在恢复上次工作"
PROGRESS_TEXT = "正在读取 %d 个程序…"
PROGRESS_STOP = "停止恢复"
PARTIAL_TITLE = "上次工作已部分恢复"
PARTIAL_TEXT = "已恢复 %d 个程序；已跳过：%s"
DONE_TITLE = "已恢复上次工作"
DONE_TEXT = "已恢复 %d 个程序及查看位置。"
PROGRESS_MS = -1              # 原文这条 InfoBar 不自动消失（-1），要手动点「停止恢复」
PARTIAL_MS = 6000
DONE_MS = 2500

# -- clear messages (mainwindow_workspace_memory.py:162) --------------------
CLEAR_IDLE_TITLE = "未连接"
CLEAR_IDLE_TEXT = "请先连接要清除记录的设备。"
CLEAR_CONFIRM_TITLE = "清除上次工作记录"
CLEAR_CONFIRM_TEXT = ("清除当前设备的上次工作记录？程序文件不受影响。\n"
                     "清除后，本次使用不再保存这台设备的工作记录。")
CLEAR_MOVED_TITLE = "设备已变化"
CLEAR_MOVED_TEXT = "请重新选择要清除记录的设备。"
CLEAR_DONE_TITLE = "已清除"
CLEAR_DONE_TEXT = "当前设备的上次工作记录已清除。"
CLEAR_FAIL_TITLE = "清除失败"
CLEAR_FAIL_TEXT = "无法写入上次工作记录，请检查数据目录权限。"


def store_path(root=None):
    """The store lives beside the rest of the app's settings."""
    folder = root or devicemod.settings_folder()
    return os.path.join(folder, STORE_FILE)


def endpoint_key(config):
    """One device connection address: ``IP:port`` (never the name or a password)."""
    if config is None:
        return ""
    ip = str(getattr(config, "ip", "") or "").strip()
    port = getattr(config, "web_port", "") or getattr(config, "port", "") or ""
    return "%s:%s" % (ip, port)


def saved_at_now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def saved_at_text(record):
    stamp = ""
    if isinstance(record, dict):
        stamp = str(record.get("saved_at") or "").strip()
    return stamp or NOTICE_UNKNOWN_TIME


class WorkspaceMemoryStore(object):
    """按设备保存上次工作状态，不保存程序正文或设备凭据。"""

    def __init__(self, path=None):
        self.path = path or store_path()
        self.last_error = ""

    # -- disk ------------------------------------------------------------
    def _read(self):
        try:
            with io.open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (IOError, OSError):
            return {}
        except ValueError:
            self.last_error = "读取上次工作记录失败：文件内容不是有效的 JSON"
            return {}
        if not isinstance(data, dict):
            return {}
        return data

    def _write(self, data):
        try:
            folder = os.path.dirname(self.path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            temporary = self.path + ".tmp"
            with io.open(temporary, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(data, ensure_ascii=False, indent=2))
            os.replace(temporary, self.path)
        except (IOError, OSError) as error:
            self.last_error = "保存上次工作记录失败：%s" % error
            return False
        return True

    # -- records ---------------------------------------------------------
    def load(self, endpoint):
        """The cleaned record for one device, or None."""
        record = self._read().get(str(endpoint or ""))
        if not isinstance(record, dict):
            return None
        return normalise_record(record)

    def save(self, endpoint, record):
        if not endpoint:
            return False
        clean = normalise_record(record)
        if not record_tabs(clean):
            return False
        data = self._read()
        data[str(endpoint)] = clean
        return self._write(data)

    def remove(self, endpoint):
        data = self._read()
        if str(endpoint or "") not in data:
            return True
        data.pop(str(endpoint), None)
        return self._write(data)

    def endpoints(self):
        return sorted(self._read())


def normalise_record(record):
    """Keep only values of the right shape; drop anything else (mainwindow line 40).

    原文的形状：``panes`` 是 1~2 块面板的列表，每块 ``{tabs: [...], current: 索引}``，
    另有 ``active_pane``（当前面板）、``split``（分屏方向）、``sizes``（两块的比例）。
    第 46 轮那版记录是平铺的 ``tabs`` / ``current``，这里照样读得回来（当成一块面板）。
    """
    record = record if isinstance(record, dict) else {}
    panes = []
    raw_panes = record.get("panes")
    if isinstance(raw_panes, list):
        for entry in raw_panes[:PANES]:
            if not isinstance(entry, dict):
                continue
            tabs = _clean_tabs(entry.get("tabs"))
            if not tabs:
                continue
            current = _number(entry.get("current"))
            panes.append({"tabs": tabs,
                          "current": current if current < len(tabs) else 0})
    if not panes:
        tabs = _clean_tabs(record.get("tabs"))
        if tabs:
            current = _number(record.get("current"))
            panes.append({"tabs": tabs,
                          "current": current if current < len(tabs) else 0})
    active = _number(record.get("active_pane"))
    if active >= len(panes):
        active = 0
    split = str(record.get("split") or "")
    if split not in SPLIT_MODES:
        split = ""
    sizes = [value for value in (record.get("sizes") or [])
             if isinstance(value, int) and not isinstance(value, bool)]
    if not sizes:
        legacy = record.get("split")          # 第 46 轮那版把比例放在 split 里
        if isinstance(legacy, list):
            sizes = [value for value in legacy
                     if isinstance(value, int) and not isinstance(value, bool)]
    return {
        "endpoint": str(record.get("endpoint") or ""),
        "saved_at": str(record.get("saved_at") or ""),
        "split": split,
        "sizes": sizes,
        "active_pane": active,
        "panes": panes,
    }

def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    number = int(value)
    return number if number > 0 else 0


# -- 一块面板里能留哪些 tab（workspace_memory.py:40 的那段过滤）--------------
def _clean_tabs(items):
    """一块面板里的 tab：route 必须是字符串，四个位置必须是整数。"""
    tabs = []
    if not isinstance(items, list):
        return tabs
    for item in items:
        if not isinstance(item, dict):
            continue
        route = item.get("route")
        if not isinstance(route, str) or not route.strip():
            continue
        tabs.append({
            "route": route,
            "cursor": _number(item.get("cursor")),
            "anchor": _number(item.get("anchor")),
            "vertical": _number(item.get("vertical")),
            "horizontal": _number(item.get("horizontal")),
            "syntax_hidden": bool(item.get("syntax_hidden")),
        })
        if len(tabs) >= MAX_TABS:
            break
    return tabs


def record_tabs(record):
    """记录里所有 tab（不分面板）：提示条数条数、判断有没有东西可恢复都用它。"""
    tabs = []
    for pane in normalise_record(record)["panes"]:
        tabs.extend(pane["tabs"])
    return tabs


def record_tab_count(record):
    return len(record_tabs(record))


# -- what one tab remembers (mainwindow_workspace_memory.py:114) ------------
def capture_tab(name, editor, syntax_hidden=False):
    """Read one open program's caret and scroll position."""
    if editor is None:
        return None
    cursor = editor.textCursor()
    return {
        "route": name,
        "cursor": cursor.position(),
        "anchor": cursor.anchor(),
        "vertical": editor.verticalScrollBar().value(),
        "horizontal": editor.horizontalScrollBar().value(),
        "syntax_hidden": bool(syntax_hidden),
    }


def apply_tab(record, editor):
    """Put the caret and the scroll position back.  Returns the syntax_hidden flag."""
    if editor is None or not isinstance(record, dict):
        return False
    from PyQt5.QtGui import QTextCursor

    cursor = editor.textCursor()
    anchor = _number(record.get("anchor"))
    position = _number(record.get("cursor"))
    cursor.setPosition(anchor, QTextCursor.MoveAnchor)
    cursor.setPosition(position, QTextCursor.KeepAnchor)
    editor.setTextCursor(cursor)
    editor.verticalScrollBar().setValue(_number(record.get("vertical")))
    editor.horizontalScrollBar().setValue(_number(record.get("horizontal")))
    return bool(record.get("syntax_hidden"))


def build_record(endpoint, panes, active_pane=0, split="", sizes=None, now=None):
    """_saveWorkspaceMemory（第 114 行）拼出来的那条记录。

    ``panes`` 是每块面板的 ``{tabs, current}``；``split`` 是分屏方向（"right"/"bottom"，
    没分屏就是空串），``sizes`` 是两块的比例。
    """
    record = {
        "endpoint": str(endpoint or ""),
        "saved_at": now or saved_at_now(),
        "split": str(split or ""),
        "sizes": list(sizes or []),
        "active_pane": active_pane,
        "panes": list(panes or []),
    }
    return normalise_record(record)

# -- matching the names the robot has now (workspace_utils.py:11) ----------
def resolve_existing_route_key(route, known):
    """Exact name first, then a case-insensitive match; None when it is gone."""
    if not route:
        return None
    if route in known:
        return route
    lowered = route.lower()
    for name in known:
        if name.lower() == lowered:
            return name
    return None


def dedupe_route_keys(routes):
    seen = set()
    kept = []
    for route in routes:
        key = route.lower()
        if key in seen:
            continue
        seen.add(key)
        kept.append(route)
    return kept


def next_view_key(routes, start=2):
    """A key for a second view of a program that is already open: '#view:2'."""
    used = set(str(route) for route in routes)
    number = max(2, int(start))
    while (VIEW_KEY_PREFIX + str(number)) in used:
        number += 1
    return VIEW_KEY_PREFIX + str(number)


def restore_plan(record, available, is_file=None):
    """Which remembered programs still exist, and which are gone.

    Returns ``(wanted, skipped)``.  ``wanted`` 里的每条都带 ``pane``（第几块面板）和
    ``route``（对上的那个名字）。本地文件（完整路径）只看磁盘上还在不在；机器人上的
    程序看这次同步下来的名字（先按大小写一致，再忽略大小写）。
    """
    names = [str(name) for name in (available or [])]
    exists = is_file if is_file is not None else os.path.isfile
    wanted = []
    skipped = []
    seen = set()
    for pane_index, pane in enumerate(normalise_record(record)["panes"]):
        for item in pane["tabs"]:
            route = item["route"]
            if os.path.isabs(route):
                match = route if exists(route) else None
            else:
                match = resolve_existing_route_key(route, names)
            if match is None:
                skipped.append(route)
                continue
            key = match.lower()
            if key in seen:
                continue
            seen.add(key)
            copy = dict(item)
            copy["route"] = match
            copy["pane"] = pane_index
            wanted.append(copy)
    return wanted, skipped

