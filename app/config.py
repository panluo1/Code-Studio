# -*- coding: utf-8 -*-
"""Settings store.

The original keeps its settings in ``config/config.json`` beside the program and
registers them with qfluentwidgets' ``qconfig`` (app/core/config.py).  The keys,
their defaults and their value spellings all come from that file, so a config
file written by the rebuild reads the same way:

    Appearance/ThemeMode      Dark | Light | Auto
    Appearance/DpiScale       Auto | 1 | 1.25 | 1.5
    Editor/FontSize           14 (12..24)
    Editor/LineNumbers        true / false
    Editor/AutoFoldNonCode    false
    Editor/ChangeMarkers      true
    Editor/BackgroundImage    ''
    Editor/BackgroundOpacity  20 (0..100)
    Editor/BackgroundFit      cover | contain | stretch | center | tile
    Editor/BackgroundOverlay  true
    Network/AutoSync          true
    Network/FtpTimeout        5 (1..6000)
    Layout/MonitorPanel       Right | Bottom (the shipped file says Bottom)
    Monitor/EditConfirm       false (the shipped file says false; the code's own
                              default is true, but the shipped file overrides it)
    Log/AutoRecord            false (the shipped file says false; the code's own
                              default is true)
    Feedback/SaveDir          feedback
    Update/FeedUrl            ''   (the rebuild ships no update server of its own)
    Update/CheckOnStartup     false (nothing is fetched, and nothing pops up, until you ask)

The copy is stored in ``%LOCALAPPDATA%\\CodeStudio\\config.json``, the same folder
the AI panel already uses for agent_settings.json.
"""

import copy
import io
import json
import os

APP_NAME = "Code Studio"
APP_VERSION = "0.1（重建版）"
# app/core/constants.py: APP_SLOGAN —— 空状态页大标题下面那一行
APP_SLOGAN = "为Fanuc机器人量身打造的智能本地IDE"

FIT_VALUES = ["cover", "contain", "stretch", "center", "tile"]
FIT_LABELS = {
    "cover": "填充",
    "contain": "适应",
    "stretch": "拉伸",
    "center": "居中",
    "tile": "平铺",
}

# setting_interface.py 的两张卡：主题 ('浅色', '深色', '跟随系统')、
# 界面缩放 ('100%', '125%', '150%', '自动') —— 顺序照原程序，自动放最后。
THEME_VALUES = ["Light", "Dark", "Auto"]
THEME_LABELS = {"Light": "浅色", "Dark": "深色", "Auto": "跟随系统"}

SCALE_VALUES = ["1", "1.25", "1.5", "Auto"]
SCALE_LABELS = {"1": "100%", "1.25": "125%", "1.5": "150%", "Auto": "自动"}

DEFAULTS = {
    "Log": {"AutoRecord": False},
    "Network": {"AutoSync": True, "FtpTimeout": 5},
    "Appearance": {"DpiScale": "Auto", "ThemeMode": "Dark"},
    "Editor": {
        "AutoFoldNonCode": False,
        "FontSize": 16,
        "LineNumbers": True,
        "ChangeMarkers": True,
        "BackgroundImage": "",
        "BackgroundOpacity": 20,
        "BackgroundFit": "cover",
        "BackgroundOverlay": True,
    },
    "Monitor": {"EditConfirm": False},
    "Layout": {"MonitorPanel": "Bottom"},
    "Feedback": {"SaveDir": "feedback"},
    "Update": {"FeedUrl": "", "CheckOnStartup": False},
}


def config_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    folder = os.path.join(base, APP_NAME.replace(" ", ""))
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
    except OSError:
        pass
    return folder


def config_path():
    return os.path.join(config_dir(), "config.json")


def feed_url():
    """Where the update feed lives.

    The original hard-codes its own server; the rebuild ships no server of its
    own, so the address is a setting.  When it is empty the updater reads
    ``updates/latest.json`` beside the program instead, which keeps the whole
    update path testable without touching the network.
    """
    return str(get("Update/FeedUrl") or "").strip()


class Config(object):
    """A nested dict with dotted get/set, saved as JSON."""

    def __init__(self, path=None):
        self.path = path or config_path()
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    # -- disk ---------------------------------------------------------
    def load(self):
        try:
            if os.path.isfile(self.path):
                with io.open(self.path, "r", encoding="utf-8") as handle:
                    stored = json.load(handle)
            else:
                stored = {}
        except (IOError, OSError, ValueError):
            stored = {}
        if isinstance(stored, dict):
            self._merge(self.data, stored)

    @staticmethod
    def _merge(base, stored):
        for key, value in stored.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Config._merge(base[key], value)
            else:
                base[key] = value

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with io.open(tmp, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, ensure_ascii=False, indent=4)
                handle.write("\n")
            os.replace(tmp, self.path)
            return True
        except (IOError, OSError, ValueError):
            return False

    # -- values -------------------------------------------------------
    def value(self, dotted, fallback=None):
        node = self.data
        for part in dotted.split("/"):
            if not isinstance(node, dict) or part not in node:
                return fallback
            node = node[part]
        return node

    def assign(self, dotted, value):
        parts = dotted.split("/")
        node = self.data
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict):
                node[part] = {}
            node = node[part]
        node[parts[-1]] = value

    def reset(self):
        self.data = copy.deepcopy(DEFAULTS)


_SHARED = None


def shared():
    global _SHARED
    if _SHARED is None:
        _SHARED = Config()
    return _SHARED


def get(dotted, fallback=None):
    return shared().value(dotted, fallback)


def put(dotted, value):
    shared().assign(dotted, value)


def save():
    return shared().save()


def theme_mode():
    mode = str(get("Appearance/ThemeMode", "Dark"))
    return mode if mode in THEME_VALUES else "Dark"


def dpi_scale():
    value = str(get("Appearance/DpiScale", "Auto"))
    return value if value in SCALE_VALUES else "Auto"


def dpi_factor():
    """The multiplier the platform would pick: 1 for Auto (Qt decides)."""
    value = dpi_scale()
    if value == "Auto":
        return 1.0
    try:
        return float(value)
    except ValueError:
        return 1.0
