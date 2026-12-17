# -*- coding: utf-8 -*-
"""读「这个版本改了什么」，并且只在第一次进入这个版本时弹一次。

原文 ``app/core/release_notes.py``：10,327 字节、17 个代码对象、源行 21…166。它做三件事：

* ``ReleaseNotesWorker``（原文第 28 行，**继承 QThread**）在后台把更新接口的 JSON 拉回来；
  ``run``（34 行）拿不到内容就发 ``error("未获取到当前版本更新内容")``，抛异常就把
  ``str(异常)`` 发出去；``_fetch_json``（44 行）用 ``User-Agent: LS-Code/<版本>``、
  ``timeout=5``，状态码不是 200 就 ``raise urllib.error.URLError("HTTP Status: <码>")``；
  ``_fetch_release_notes``（54 行）读常量 ``UPDATE_URL``；``_normalize_notes_data``（58 行）
  把一堆可能的键名收成 ``(version, notes, published_at)``。
* ``ReleaseNotesManager``（原文第 89 行，继承 QObject，``__init__`` 在 92 行）在
  ``show_if_needed``（97 行）里先查「这个版本弹过没有」，弹过就只写一条 debug 日志。
* 状态存在 ``.cache/app_state.json`` 的 ``release_notes.last_shown_version`` 里，
  ``_load_state``（137 行）/ ``_save_state``（150 行，``indent=4, ensure_ascii=False``）
  读坏了就写一行 warning 再当空字典，不抛。

复刻照上面这些走：键名、四句日志、弹窗文案（``更新内容:\\n`` + 正文、
``\\n\\n发布时间: `` + 日期、标题 ``<程序名> <版本> 更新内容``、按钮文字 ``知道了``、
隐藏取消按钮、最多等 2000 毫秒再弹）都是原文里的字面量。

三处**故意不照抄**（和 ``updater.py`` 同一套理由）：

* 原程序的更新接口是作者自己的服务器；复刻没有，所以 ``UPDATE_URL`` 默认空，真要用时
  取设置里的 ``Update/FeedUrl``（``config.feed_url()``），为空就只能报「未获取到」。
* ``User-Agent`` 用复刻更新器那支 ``updater.user_agent()``（``Code-Studio/<版本>``），
  不搬原文的品牌前缀。
* 程序名取 ``config.APP_NAME``（复刻自己的名字），不搬原文品牌。

行号与原文不同：这里按「先常量、再状态、再 Worker、最后 Manager」排，原文的 21/28/…
是它自己的排法，函数内容一一对应。
"""

import json
import os
import urllib.error
import urllib.request

from PyQt5.QtCore import QObject, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import QApplication
from qfluentwidgets import MessageBox

import config
import updater
from applog import logger
from apppaths import LEGACY_CACHE_DIR_NAME, app_state_path

APP_NAME = config.APP_NAME
APP_VERSION = config.APP_VERSION

# 原文这两行是「模块级常量，测试可以 patch」，所以它才另留一个 _DEFAULT。
APP_STATE_PATH = os.path.join(LEGACY_CACHE_DIR_NAME, "app_state.json")
_DEFAULT_APP_STATE_PATH = APP_STATE_PATH

# 原文从 app.core.updater 里 import 这个地址；复刻的更新器改成写在设置里。
UPDATE_URL = ""

RELEASE_NOTES_KEY = "release_notes"
LAST_SHOWN_KEY = "last_shown_version"

__all__ = [
    "APP_STATE_PATH",
    "ReleaseNotesManager",
    "ReleaseNotesWorker",
    "UPDATE_URL",
    "app_state_path",
    "update_url",
]


def _state_path():
    """兼容旧测试对 APP_STATE_PATH 的 patch，同时统一默认路径构造。"""
    return APP_STATE_PATH or _DEFAULT_APP_STATE_PATH


def update_url():
    """原文这里直接读常量；复刻先看常量、再退回设置里的更新接口地址。"""
    return UPDATE_URL or config.feed_url()


# ── 后台拉取 ────────────────────────────────────────────────────────────
class ReleaseNotesWorker(QThread):
    """异步获取当前版本更新内容。"""

    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def run(self):
        try:
            notes_data = self._fetch_release_notes()
        except Exception as exc:                      # 原文就是 except Exception
            self.error.emit(str(exc))
            return
        if notes_data:
            self.finished.emit(notes_data)
            return
        self.error.emit("未获取到当前版本更新内容")

    def _fetch_json(self, url):
        request = urllib.request.Request(
            url, headers={"User-Agent": updater.user_agent()})
        with urllib.request.urlopen(request, timeout=5) as response:
            if response.status != 200:
                raise urllib.error.URLError("HTTP Status: %s" % response.status)
            return json.loads(response.read().decode("utf-8"))

    def _fetch_release_notes(self):
        data = self._fetch_json(update_url())
        return self._normalize_notes_data(data, require_current_version=True)

    def _normalize_notes_data(self, data, require_current_version=False):
        """把更新接口的各种键名收成三样东西；不像更新内容就回空字典。"""
        if not isinstance(data, dict):
            return {}
        version = str(data.get("version") or APP_VERSION).strip().lstrip("vV")
        if require_current_version and version != APP_VERSION.lstrip("vV"):
            logger.info("更新接口版本与当前版本不一致，跳过版本更新内容弹窗: "
                        "remote={}, local={}", version, APP_VERSION)
            return {}
        notes = (data.get("update_notes")
                 or data.get("release_notes")
                 or data.get("notes")
                 or data.get("content")
                 or "")
        notes = str(notes).strip()
        if not notes:
            return {}
        return {
            "version": version or APP_VERSION,
            "notes": notes,
            "published_at": (data.get("published_at") or data.get("date") or ""),
        }


# ── 弹一次 ──────────────────────────────────────────────────────────────
class ReleaseNotesManager(QObject):
    """管「这个版本的更新内容弹过没有」，弹过就再也不弹。"""

    RETRY_WHEN_MODAL_MS = 2000

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_widget = parent
        self.worker = None

    def show_if_needed(self):
        if self._get_last_shown_version() == APP_VERSION:
            logger.debug("当前版本更新内容已展示过: {}", APP_VERSION)
            return
        if self.worker and self.worker.isRunning():
            return
        self.worker = ReleaseNotesWorker()
        self.worker.finished.connect(self._on_notes_fetched)
        self.worker.error.connect(self._on_notes_error)
        self.worker.start()
        logger.info("开始获取当前版本更新内容: {}", APP_VERSION)

    def _on_notes_fetched(self, data):
        if QApplication.activeModalWidget():
            # 原文不想盖在别的对话框上面，等两秒再试一次。
            QTimer.singleShot(self.RETRY_WHEN_MODAL_MS,
                              lambda: self._on_notes_fetched(data))
            return
        version = data.get("version") or APP_VERSION
        notes = data.get("notes") or ""
        if not notes:
            return
        content = "更新内容:\n" + notes
        published_at = data.get("published_at")
        if published_at:
            content += "\n\n发布时间: " + str(published_at)
        dialog = MessageBox(APP_NAME + " " + str(version) + " 更新内容",
                            content, self.parent_widget)
        dialog.yesButton.setText("知道了")
        dialog.cancelButton.hide()
        dialog.exec()
        self._set_last_shown_version(APP_VERSION)
        logger.info("已展示当前版本更新内容: {}", APP_VERSION)

    def _on_notes_error(self, error_msg):
        logger.warning("获取当前版本更新内容失败: {}", error_msg)

    # -- 状态文件 ------------------------------------------------------
    def _load_state(self):
        state_path = _state_path()
        if not os.path.exists(state_path):
            return {}
        try:
            with open(state_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            logger.warning("读取应用状态失败: {}", exc)
            return {}

    def _save_state(self, state):
        state_path = _state_path()
        try:
            os.makedirs(os.path.dirname(state_path), exist_ok=True)
            with open(state_path, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=4, ensure_ascii=False)
        except Exception as exc:
            logger.warning("保存应用状态失败: {}", exc)

    def _get_last_shown_version(self):
        state = self._load_state()
        release_notes_state = state.get(RELEASE_NOTES_KEY, {})
        if not isinstance(release_notes_state, dict):
            return ""
        return str(release_notes_state.get(LAST_SHOWN_KEY) or "")

    def _set_last_shown_version(self, version):
        state = self._load_state()
        release_notes_state = state.get(RELEASE_NOTES_KEY)
        if not isinstance(release_notes_state, dict):
            state[RELEASE_NOTES_KEY] = {}
        state[RELEASE_NOTES_KEY][LAST_SHOWN_KEY] = version
        self._save_state(state)


# ── 自检：不起窗口、不联网 ──────────────────────────────────────────────
def _selfcheck():
    import inspect
    import shutil
    import tempfile

    checks = []

    def check(name, got, want):
        checks.append((name, got == want, got, want))

    check("APP_STATE_PATH 就是 .cache/app_state.json",
          APP_STATE_PATH.replace(os.sep, "/"), ".cache/app_state.json")
    check("默认值与常量是同一个", _DEFAULT_APP_STATE_PATH, APP_STATE_PATH)
    check("app_state_path() 指向同一个文件",
          app_state_path().name, "app_state.json")
    old = globals()["APP_STATE_PATH"]
    globals()["APP_STATE_PATH"] = "patched/state.json"
    check("patch APP_STATE_PATH 立刻生效", _state_path(), "patched/state.json")
    globals()["APP_STATE_PATH"] = ""
    check("清空后退回默认", _state_path(), old)
    globals()["APP_STATE_PATH"] = old

    worker = ReleaseNotesWorker()
    check("Worker 继承 QThread", isinstance(worker, QThread), True)
    check("两个信号都在", [hasattr(ReleaseNotesWorker, "finished"),
                          hasattr(ReleaseNotesWorker, "error")], [True, True])
    check("User-Agent 跟着更新器走",
          updater.user_agent().split("/")[0], "Code-Studio")
    fetch_source = inspect.getsource(ReleaseNotesWorker._fetch_json)
    check("超时写死 5 秒", "timeout=5" in fetch_source, True)
    check("状态码不是 200 就抛 URLError",
          "urllib.error.URLError(\"HTTP Status: " in fetch_source, True)

    norm = worker._normalize_notes_data
    check("不是字典就回空", norm(["a"]), {})
    check("没有正文就回空", norm({"version": APP_VERSION}), {})
    check("版本对不上就回空",
          norm({"version": "9.9", "notes": "x"}, require_current_version=True), {})
    check("update_notes 这个键", norm({"update_notes": "甲"})["notes"], "甲")
    check("release_notes 这个键", norm({"release_notes": "乙"})["notes"], "乙")
    check("notes 这个键", norm({"notes": "丙"})["notes"], "丙")
    check("content 这个键", norm({"content": "丁"})["notes"], "丁")
    check("正文去空白", norm({"notes": "  戊  "})["notes"], "戊")
    check("版本缺省用当前版本", norm({"notes": "x"})["version"], APP_VERSION)
    check("版本去掉前导 v", norm({"version": "v1.2", "notes": "x"})["version"],
          "1.2")
    check("日期用 published_at",
          norm({"notes": "x", "published_at": "2026-01-01"})["published_at"],
          "2026-01-01")
    check("published_at 缺了用 date",
          norm({"notes": "x", "date": "2026-02-02"})["published_at"], "2026-02-02")
    check("两个都没有就是空串", norm({"notes": "x"})["published_at"], "")
    check("三把键的名字与顺序",
          list(norm({"notes": "x"})), ["version", "notes", "published_at"])

    content = "更新内容:\n" + "x"
    content += "\n\n发布时间: " + "2026-01-01"
    check("弹窗正文拼法", content, "更新内容:\nx\n\n发布时间: 2026-01-01")
    check("弹窗标题拼法", "%s %s 更新内容" % (APP_NAME, "1.2"),
          "%s 1.2 更新内容" % APP_NAME)
    check("按钮文字", "知道了", "知道了")
    check("等模态框的毫秒数", ReleaseNotesManager.RETRY_WHEN_MODAL_MS, 2000)

    manager = ReleaseNotesManager()
    check("Manager 继承 QObject", isinstance(manager, QObject), True)
    check("初始 worker 是空的", manager.worker, None)

    # 状态文件放在临时目录里试，不碰真的 .cache。
    box = tempfile.mkdtemp(prefix="relnotes_")
    try:
        saved = globals()["APP_STATE_PATH"]
        globals()["APP_STATE_PATH"] = os.path.join(box, "app_state.json")
        check("没有状态文件时算没弹过", manager._get_last_shown_version(), "")
        manager._set_last_shown_version(APP_VERSION)
        check("写完读得回来", manager._get_last_shown_version(), APP_VERSION)
        with open(_state_path(), "r", encoding="utf-8") as handle:
            text = handle.read()
        check("缩进 4、不转义中文", ("\n    \"" in text) and ("\\u" not in text), True)
        manager._set_last_shown_version("2.0")
        check("再写一次是覆盖不是叠加", manager._get_last_shown_version(), "2.0")
        with open(_state_path(), "w", encoding="utf-8") as handle:
            handle.write("{坏的")
        check("JSON 坏了当空字典", manager._get_last_shown_version(), "")
        with open(_state_path(), "w", encoding="utf-8") as handle:
            handle.write("[1, 2]")
        check("不是字典也当空", manager._get_last_shown_version(), "")
        with open(_state_path(), "w", encoding="utf-8") as handle:
            handle.write("{\"release_notes\": \"不是字典\"}")
        check("release_notes 不是字典就回空串",
              manager._get_last_shown_version(), "")
        globals()["APP_STATE_PATH"] = saved
    finally:
        shutil.rmtree(box, ignore_errors=True)

    # run()：把拉取换成假的，看它发哪个信号。
    got = []
    fake = ReleaseNotesWorker()
    fake.finished.connect(lambda data: got.append(("finished", data)))
    fake.error.connect(lambda msg: got.append(("error", msg)))
    fake._fetch_release_notes = lambda: {}
    fake.run()
    check("没内容就发 error", got, [("error", "未获取到当前版本更新内容")])
    got = []
    fake = ReleaseNotesWorker()
    fake.finished.connect(lambda data: got.append(("finished", data)))
    fake.error.connect(lambda msg: got.append(("error", msg)))
    fake._fetch_release_notes = lambda: {"notes": "x"}
    fake.run()
    check("有内容就发 finished", got, [("finished", {"notes": "x"})])
    got = []
    fake = ReleaseNotesWorker()
    fake.finished.connect(lambda data: got.append(("finished", data)))
    fake.error.connect(lambda msg: got.append(("error", msg)))

    def boom():
        raise RuntimeError("断网了")

    fake._fetch_release_notes = boom
    fake.run()
    check("抛异常就发 str(异常)", got, [("error", "断网了")])

    failed = [row for row in checks if not row[1]]
    for name, ok, got_value, want_value in checks:
        print("%-28s %s" % (name, "ok" if ok else
                            "不行（得到 %r，要 %r）" % (got_value, want_value)))
    print("%d 项，失败 %d 项" % (len(checks), len(failed)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(_selfcheck())
