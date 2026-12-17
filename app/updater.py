# -*- coding: utf-8 -*-
"""更新检查、更新包校验与安装交接。

原程序把它分在两个模块里：``app.core.update_package``（主程序与独立更新器共用的
包校验，不依赖 Qt）和 ``app.core.updater``（网络检查、后台下载、交给 Updater.exe
安装的状态机）。这里的结构、状态名与提示文字都取自那两个模块（LS Code.exe 文件
偏移 0x1140AE / 0x10C205），只改了两件必须改的事：

* 原程序把更新接口地址写死成开发者自己的服务器；复刻没有那个服务器，所以地址
  是设置项 ``Update/FeedUrl``，为空时读程序目录的 ``updates/latest.json``。
* 原程序随包附带 ``Updater.exe``；复刻没有，找不到它就如实说明并把校验过的包
  留在磁盘上。

校验规则与原文一致：版本号 ``[vV]?\\d+(?:\\.\\d+)+``、下载地址只认 http/https、
摘要 ``[0-9a-f]{64}``、ZIP 内路径不许 ``\\`` ``..`` 「:」、包内必须有主程序与
``Updater.exe``。
"""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile, titletexts
from pathlib import PurePosixPath

from PyQt5.QtCore import QObject, QThread, pyqtSignal

import config
import updatepackage

APP_VERSION = config.APP_VERSION
MAIN_EXE = "Code Studio.exe"
UPDATER_NAME = "Updater.exe"
PENDING_UPDATE_NAME = "pending-update.json"


def user_agent():
    """HTTP 头只能是 latin-1，而版本号里有中文，所以这里只留 ASCII 部分。"""
    keep = "".join(ch for ch in str(APP_VERSION)
                   if ch.isascii() and (ch.isalnum() or ch in ".-_+"))
    return "Code-Studio/" + (keep or "0")

VERSION_RE = re.compile(r"[vV]?(\d+(?:\.\d+)+)")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
CHUNK = 262144
HASH_CHUNK = 1048576
RETRIES = 3
TIMEOUT = 5
MAX_ENTRY_BYTES = 61440 * 1024
MAX_TOTAL_BYTES = 40960 * 1024


def program_dir():
    return os.path.dirname(os.path.abspath(sys.argv[0] if getattr(
        sys, "frozen", False) else __file__))


def update_runtime_dir():
    folder = os.path.join(config.config_dir(), "updates")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        pass
    return folder


def pending_manifest_path():
    return os.path.join(update_runtime_dir(), PENDING_UPDATE_NAME)


def update_package_path(manifest):
    """包落在运行时更新目录里，名字由 app/updatepackage.py 拼（原文第 29 行）。"""
    try:
        return str(updatepackage.update_package_path(
            update_runtime_dir(), manifest))
    except ValueError:
        version = str(manifest.get("version") or "0")
        return os.path.join(update_runtime_dir(), "package-%s.zip" % version)


def local_feed_path():
    return os.path.join(program_dir(), "updates", "latest.json")


def check_versions(remote, local):
    """比较版本号：1 = 远程更新，-1 = 本地更新，0 = 相同。"""
    def parts(text):
        found = VERSION_RE.search(str(text or ""))
        if not found:
            return []
        return [int(piece) for piece in found.group(1).split(".")]

    left, right = parts(remote), parts(local)
    width = max(len(left), len(right))
    left += [0] * (width - len(left))
    right += [0] * (width - len(right))
    if left > right:
        return 1
    if left < right:
        return -1
    return 0


def validate_manifest(data):
    """返回 (清单或 None, 错误文字)。文字与原程序一致。

    四条判据原样交给 app/updatepackage.py（原文 app/core/update_package.py）里那
    一份；它只认 http / https，而复刻没有官网服务器，所以「本地磁盘路径」的清单再
    走一次 updatepackage.validate_local_manifest。多出来的 update_notes /
    force_update 是复刻自己的字段。
    """
    problem = ""
    for check in (updatepackage.validate_manifest,
                  updatepackage.validate_local_manifest):
        try:
            clean = check(data)
        except ValueError as error:
            problem = str(error)
            continue
        clean["update_notes"] = str(
            data.get("update_notes") or data.get("notes") or "")
        clean["force_update"] = bool(data.get("force_update"))
        return clean, ""
    return None, problem or "更新信息格式无效。"


def _sha256_of(path):
    return updatepackage.file_sha256(path)


def verify_update_package(path, expected, main_exe=MAIN_EXE, updater_name=UPDATER_NAME):
    """校验摘要、ZIP 完整性与安装结构，返回 (实际摘要, 错误文字)。

    真正的判据在 app/updatepackage.py 的 verify_update_package 里（原文第 48 行），
    它不合格就抛 ValueError；这里把异常翻成 (摘要, 错误文字) 的旧形状，调用方不用
    改。主程序名带不带顶层目录前缀，那边两种情况都接受。
    """
    if not os.path.isfile(path):
        return None, "更新包下载失败，已重试 %d 次：文件不存在" % RETRIES
    digest = None
    try:
        digest = updatepackage.verify_update_package(
            path, {"sha256": expected}, main_exe)
    except ValueError as error:
        return getattr(error, "digest", None), str(error)
    return digest, ""


def read_pending():
    path = pending_manifest_path()
    if not os.path.isfile(path):
        return None
    try:
        with io.open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (IOError, OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("version"):
        return None
    return data


def write_pending(manifest):
    folder = update_runtime_dir()
    path = pending_manifest_path()
    temp = path + ".tmp"
    with io.open(temp, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False)
    os.replace(temp, path)
    return path


def clear_pending():
    for path in (pending_manifest_path(),):
        try:
            os.remove(path)
        except OSError:
            pass


# ---------------------------------------------------------------- workers

class UpdateWorker(QThread):
    """异步执行更新检查的网络请求。"""

    # 原程序：UpdateWorker 只有检查；结果交给 UpdateManager 处理
    finished_with_result = pyqtSignal(bool, str)

    def __init__(self, source, headers=None, timeout=TIMEOUT, parent=None):
        super().__init__(parent)
        self.source = source
        self.headers = dict(headers or {})
        self.timeout = timeout
        self.payload = None

    def run(self):
        try:
            request = urllib.request.Request(self.source, headers=self.headers)
            with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                status = getattr(answer, "status", 200)
                body = answer.read()
            if status != 200:
                self.finished_with_result.emit(False, "更新接口返回 HTTP %s" % status)
                return
            self.payload = json.loads(body.decode("utf-8"))
        except ValueError as error:
            self.finished_with_result.emit(False, "解析版本信息失败: %s" % error)
            return
        except Exception as error:                  # 网络层什么都可能抛
            self.finished_with_result.emit(False, "网络错误: %s" % error)
            return
        self.finished_with_result.emit(True, "")


class UpdateDownloadWorker(QThread):
    """在后台下载或复核缓存包，完整校验后才提交待安装状态。"""

    progress = pyqtSignal(int)
    finished_with_result = pyqtSignal(bool, str, str, str)

    def __init__(self, manifest, verify_only=False, parent=None):
        super().__init__(parent)
        self.manifest = dict(manifest)
        self.verify_only = verify_only
        self._stop = False
        self.payload = None

    def stop(self):
        self._stop = True

    def _download(self, url, target):
        request = urllib.request.Request(url, headers={"User-Agent": user_agent()})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer, \
                io.open(target, "wb") as handle:
            expected = answer.headers.get("Content-Length")
            expected = int(expected) if expected and str(expected).isdigit() else 0
            done = 0
            while True:
                if self._stop:
                    raise RuntimeError("更新下载已停止。")
                block = answer.read(CHUNK)
                if not block:
                    break
                handle.write(block)
                done += len(block)
                if expected:
                    self.progress.emit(min(100, int(done * 100 / expected)))
        if expected and done < expected:
            raise RuntimeError("更新包下载不完整。")

    def run(self):
        manifest = self.manifest
        package = update_package_path(manifest)
        if self.verify_only and os.path.isfile(package):
            self.progress.emit(50)
        else:
            last = ""
            for attempt in range(RETRIES):
                if self._stop:
                    self.finished_with_result.emit(False, "更新下载已停止。", "", "")
                    return
                part = package + ".part"
                try:
                    self._download(manifest["download_url"], part)
                    os.replace(part, package)
                    last = ""
                    break
                except Exception as error:
                    last = str(error)
                    try:
                        os.remove(part)
                    except OSError:
                        pass
                    if attempt + 1 >= RETRIES:
                        self.finished_with_result.emit(
                            False, "更新包下载失败，已重试 %d 次：%s" % (RETRIES, last), "", "")
                        return
        self.progress.emit(100)
        digest, error = verify_update_package(package, manifest.get("sha256"))
        if error:
            self.finished_with_result.emit(False, error, "", "")
            return
        manifest = dict(manifest)
        manifest["sha256"] = digest
        manifest["package_path"] = package
        try:
            write_pending(manifest)
        except (IOError, OSError) as failure:
            self.finished_with_result.emit(
                False, "更新包处理失败：%s" % failure, "", "")
            return
        self.progress.emit(100)
        self.finished_with_result.emit(True, "", manifest["version"], package)


# ---------------------------------------------------------------- manager

class UpdateManager(QObject):
    """管理更新检查、后台下载和交给独立更新器安装的状态。"""

    available = pyqtSignal(dict)
    error = pyqtSignal(str, bool)
    state_changed = pyqtSignal(str, str)
    progress = pyqtSignal(int)
    message = pyqtSignal(str, str, str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "idle"
        self.progress_value = -1
        self.detail = ""
        self.pending = read_pending()
        self._checker = None
        self._downloader = None

    # -- helpers ------------------------------------------------------
    def _set_state(self, state, detail=""):
        self.state = state
        self.detail = detail
        self.state_changed.emit(state, detail)

    def _toast(self, title, content, kind="info", duration=3000):
        self.message.emit(title, content, kind, duration)

    def feed(self):
        """(地址, 错误)。地址为空时读程序目录的 updates/latest.json。"""
        url = config.feed_url()
        if url:
            return url, ""
        local = local_feed_path()
        if os.path.isfile(local):
            return "file:///" + local.replace("\\", "/"), ""
        return "", "未配置更新地址"

    # -- checking -----------------------------------------------------
    def check(self, manual=False, parent=None):
        if self.state in ("downloading", "verifying", "installing"):
            self._toast(titletexts.TITLE_INFO, "正在准备更新，请稍候…", "info", 3000)
            return False
        source, problem = self.feed()
        if not source:
            if manual:
                self._toast(
                    "未配置更新地址",
                    "本复刻没有内置更新服务器。\n\n"
                    "把一个更新接口地址填进「设置 → 网络与行为」的「更新接口地址」，"
                    "或者把 latest.json 放到程序目录的 updates 文件夹里，再检查更新。",
                    "warning", 8000)
            return False
        self._manual = bool(manual)
        headers = {"User-Agent": user_agent()}
        self._checker = UpdateWorker(source, headers=headers, parent=self)
        self._checker.finished_with_result.connect(self._on_checked)
        self._checker.start()
        return True

    def _on_checked(self, ok, message):
        manual = bool(getattr(self, "_manual", False))
        if not ok:
            self._set_state("idle", "")
            if manual:
                self._toast("检查更新失败", message, "error", 4000)
            self.error.emit(message, manual)
            return
        data = getattr(self._checker, "payload", None) or {}
        version = str(data.get("version") or "").strip()
        if not version:
            if manual:
                self._toast("检查更新失败", "更新接口缺少版本号。", "error", 4000)
            self.error.emit("更新接口缺少版本号。", manual)
            return
        manifest, problem = validate_manifest(data)
        if problem:
            if manual:
                self._toast("检查更新失败", problem, "error", 4000)
            self.error.emit(problem, manual)
            return
        if check_versions(manifest["version"], APP_VERSION) <= 0:
            self._set_state("idle", "")
            if manual:
                self._toast("已是最新版本",
                            "当前版本 %s 已是最新。" % APP_VERSION, "success", 2000)
            return
        self.pending = manifest
        self._set_state("available", "可下载新版本 %s" % manifest["version"])
        self.available.emit(manifest)

    # -- downloading --------------------------------------------------
    def download(self, manifest=None, parent=None):
        manifest = manifest or self.pending
        if not manifest:
            return False
        self.pending = manifest
        self._downloader = UpdateDownloadWorker(manifest, parent=self)
        self._downloader.progress.connect(self._on_progress)
        self._downloader.finished_with_result.connect(self._on_downloaded)
        self._set_state("downloading", "新版本 %s" % manifest["version"])
        self._downloader.start()
        return True

    def _on_progress(self, percent):
        self.progress_value = percent
        if self.state == "downloading" and percent >= 80:
            self._set_state("verifying", "正在校验新版本 %s" % (
                self.pending or {}).get("version", ""))
        self.progress.emit(percent)

    def _on_downloaded(self, ok, message, version, package):
        if not ok:
            self._set_state("error" if False else "idle", "")
            self._toast("下载更新失败", message, "error", 4000)
            self.error.emit(message, True)
            return
        self.pending = read_pending() or self.pending or {}
        self.pending["package_path"] = package
        self._set_state("ready", "新版本 %s 已准备就绪" % version)
        self.progress_value = 100

    # -- installing ---------------------------------------------------
    def updater_path(self):
        for candidate in (os.path.join(update_runtime_dir(), UPDATER_NAME),
                          os.path.join(program_dir(), UPDATER_NAME)):
            if os.path.isfile(candidate):
                return candidate
        return ""

    def install(self, parent=None):
        manifest = self.pending or read_pending()
        if not manifest:
            return False
        package = manifest.get("package_path") or update_package_path(manifest)
        if not os.path.isfile(package):
            self._toast("无法开始更新", "更新包不存在，请重新下载。", "error", 4000)
            return False
        updater = self.updater_path()
        if not updater:
            self._toast(
                "无法开始更新",
                "未找到 %s\n\n更新包已下载并通过校验：\n%s\n\n"
                "本复刻没有附带独立更新器，请用它替换程序目录里的文件完成更新。"
                % (UPDATER_NAME, package), "warning", 9000)
            return False
        self._set_state("installing", "正在启动更新器…")
        app_dir = program_dir()
        main_exe = os.path.join(app_dir, MAIN_EXE)
        args = [updater, "--mode", "update",
                "--main-pid", str(os.getpid()),
                "--app-dir", app_dir,
                "--main-exe", main_exe,
                "--current-version", APP_VERSION,
                "--package", package,
                "--manifest", pending_manifest_path()]
        try:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen(args, cwd=app_dir, creationflags=flags)
        except (OSError, ValueError) as error:
            self._set_state("ready", "")
            self._toast("无法开始更新", "启动更新程序失败：%s" % error, "error", 4000)
            return False
        self._set_state("updating", "正在启动更新器…")
        return True

    # -- shutdown -----------------------------------------------------
    def shutdown(self):
        """先取消后台任务，窗口等线程自然结束后再退出。"""
        for worker in (self._checker, self._downloader):
            if worker is not None and worker.isRunning():
                if hasattr(worker, "stop"):
                    worker.stop()
                worker.wait(4000)
