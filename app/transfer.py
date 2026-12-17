"""Uploading to and downloading from the controller in batches, off the UI thread.

Every string here is the original's own wording, read out of these modules of
`LS Code.exe` (see MECHANICS.md §13):

    app/ui/batch_upload_dialog.py        file offset 0x1F7019   14,532 bytes
    app/ui/main_window_parts/batch_upload.py  file offset 0x27ADDA  8,880 bytes
    app/core/controllers/save_operations.py    (upload pre-check + history backup)
    app/core/controllers/file_action / sync_controller
    app/core/workers/rename_worker.py     6,200 bytes  (renaming on the robot)
    app/core/app_paths.py                 12,851 bytes (where cache/history live)

The FTP work itself is `device.py`'s own login; nothing here invents a result.
A file that fails is counted as failed and named, never silently dropped.
"""

import ftplib
import io
import os
import re
import threading

from PyQt5.QtCore import QThread, pyqtSignal

import applog
import apppaths
import device as devicemod
import progdiff

# app/ui/batch_upload_dialog.py — the three answers to "same name on the robot"
POLICY_SKIP = "skip"          # 跳过上传
POLICY_ASK = "ask"            # 弹窗确认
POLICY_OVERWRITE = "overwrite"  # 直接覆盖

STATUS_WAITING = "等待中"
STATUS_UPLOADING = "正在上传..."
STATUS_SUCCESS = "Success"          # the original stores these keys, then paints 成功
STATUS_FAILED = "Failed"
STATUS_SKIPPED = "Skipped"
STATUS_CANCELLED = "Cancelled"
STATUS_ASK = "Waiting"
STATUS_REFUSED = "用户取消覆盖"

SUCCESS_TEXT = "成功"
FAILED_TEXT = "失败"
SKIPPED_TEXT = "已跳过(同名)"
STOPPED_TEXT = "已停止"

HISTORY_KEPT = 50      # save_operations._backupToHistory keeps 50 copies
MAX_BATCH_FILES = 300  # FileUtils.collect_program_files caps the queue


class BatchUploadCancelled(Exception):
    """Raised inside the data callback to leave one file quickly."""


def collect_program_files(paths):
    """Folders become their program files; the original's own extensions."""
    found = []
    seen = set()

    def add(path):
        key = os.path.normcase(os.path.abspath(path))
        if key in seen:
            return
        seen.add(key)
        found.append(path)

    for path in paths:
        if os.path.isdir(path):
            for root, _dirs, names in os.walk(path):
                for name in sorted(names):
                    if name.lower().endswith((".tp", ".ls", ".pc")):
                        add(os.path.join(root, name))
                        if len(found) >= MAX_BATCH_FILES:
                            return found
        elif os.path.isfile(path) and path.lower().endswith((".tp", ".ls", ".pc")):
            add(path)
        if len(found) >= MAX_BATCH_FILES:
            break
    return found


def folder_stamp():
    """save_operations._downloadAllTpFiles — one folder per run, to the second."""
    import datetime
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S").replace(":", "-")


class BatchUploadWorker(QThread):
    """`app.ui.batch_upload_dialog.BatchUploadWorker` in the original."""

    progress = pyqtSignal(int)              # 0..100 over the whole queue
    file_progress = pyqtSignal(int, int)    # row, percent
    file_status = pyqtSignal(int, str)      # row, status text
    ask_overwrite = pyqtSignal(int, str)    # row, remote name
    done = pyqtSignal(int, int, int, bool)  # success, failure, skipped, cancelled

    def __init__(self, config, items, policy=POLICY_SKIP, parent=None):
        super(BatchUploadWorker, self).__init__(parent)
        self.config = config
        self.items = list(items)
        self.policy = policy or POLICY_SKIP
        self.success = 0
        self.failure = 0
        self.skipped = 0
        self.cancelled = False
        self._stop_event = threading.Event()
        self._decision = threading.Event()
        self._allow_overwrite = False
        self._ftp = None

    # -- the dialog's answer to 文件 '…' 已存在于控制器中。是否覆盖？ ----
    def set_overwrite_decision(self, allow):
        self._allow_overwrite = bool(allow)
        self._decision.set()

    def _is_running(self):
        return not self._stop_event.is_set()

    def stop(self):
        """停止时关闭连接，尽快打断阻塞的 FTP 操作（原来是这么做）"""
        self.cancelled = True
        self._stop_event.set()
        self._decision.set()
        ftp = self._ftp
        if ftp is not None:
            try:
                ftp.close()
            except Exception:                        # noqa: BLE001
                pass

    def _payload(self, item):
        if "text" in item:
            return item["text"].encode("utf-8")
        with open(item["path"], "rb") as handle:
            return handle.read()

    def run(self):
        items = self.items
        if not items:
            self.done.emit(0, 0, 0, self.cancelled)
            return
        try:
            ftp = devicemod.open_ftp(self.config)
            self._ftp = ftp
        except Exception as error:                   # noqa: BLE001
            for row in range(len(items)):
                self.file_status.emit(row, STATUS_FAILED)
            self.failure = len(items)
            self.done.emit(self.success, self.failure, self.skipped, self.cancelled)
            self._last_error = devicemod.decode_ftp_error(error)
            return
        try:
            try:
                existing = set(str(name).upper() for name in ftp.nlst())
            except ftplib.all_errors:
                existing = set()
            for row, item in enumerate(items):
                if not self._is_running():
                    for rest in range(row, len(items)):
                        self.file_status.emit(rest, STOPPED_TEXT)
                    self.skipped += len(items) - row
                    break
                name = str(item.get("name") or os.path.basename(item.get("path", "?")))
                if name.upper() in existing and self.policy == POLICY_SKIP:
                    self.file_status.emit(row, SKIPPED_TEXT)
                    self.skipped += 1
                    self.progress.emit(int((row + 1) * 100 / len(items)))
                    continue
                if name.upper() in existing and self.policy == POLICY_ASK:
                    self.file_status.emit(row, STATUS_ASK)
                    self._decision.clear()
                    self.ask_overwrite.emit(row, name)
                    self._decision.wait(120)
                    if not self._allow_overwrite:
                        self.file_status.emit(row, STATUS_REFUSED)
                        self.skipped += 1
                        self.progress.emit(int((row + 1) * 100 / len(items)))
                        continue
                self.file_status.emit(row, STATUS_UPLOADING)
                try:
                    payload = self._payload(item)
                    ftp.storbinary("STOR " + name, _ProgressReader(payload, row, self))
                    self.file_status.emit(row, STATUS_SUCCESS)
                    self.success += 1
                except BatchUploadCancelled:
                    self.file_status.emit(row, STOPPED_TEXT)
                    self.cancelled = True
                    self._stop_event.set()
                except Exception:                    # noqa: BLE001
                    self.file_status.emit(row, STATUS_FAILED)
                    self.failure += 1
                self.file_progress.emit(row, 100)
                self.progress.emit(int((row + 1) * 100 / len(items)))
        finally:
            try:
                ftp.quit()
            except Exception:                        # noqa: BLE001
                try:
                    ftp.close()
                except Exception:                    # noqa: BLE001
                    pass
            self._ftp = None
        self.done.emit(self.success, self.failure, self.skipped, self.cancelled)


class _ProgressReader(object):
    """A file-like wrapper that reports bytes and can abandon a file mid-way."""

    def __init__(self, payload, row, worker):
        self._payload = payload
        self._row = row
        self._worker = worker
        self._position = 0

    def read(self, size=-1):
        if not self._worker._is_running():
            raise BatchUploadCancelled()
        if size is None or size < 0:
            chunk = self._payload[self._position:]
        else:
            chunk = self._payload[self._position:self._position + size]
        self._position += len(chunk)
        total = len(self._payload) or 1
        self._worker.file_progress.emit(
            self._row, int(min(100, self._position * 100 / total)))
        return chunk


class DownloadWorker(QThread):
    """`FtpDownloadWorker` — n programs into one folder, one file at a time."""

    progress = pyqtSignal(int, int, str)   # done, total, current name
    finished_ok = pyqtSignal(int, int, str)  # downloaded, failed, folder
    failed_message = pyqtSignal(str)

    def __init__(self, config, names, folder, suffix=".LS", parent=None):
        super(DownloadWorker, self).__init__(parent)
        self.config = config
        self.names = list(names)
        self.folder = folder
        self.suffix = suffix
        self.stopped = False

    def stop(self):
        self.stopped = True

    def run(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as error:
            self.failed_message.emit("无法创建文件夹：%s" % error)
            return
        done = failed = 0
        total = len(self.names)
        for index, name in enumerate(self.names, 1):
            if self.stopped:
                break
            self.progress.emit(index, total, name)
            try:
                text = devicemod.read_program_text(self.config, name)
            except Exception:                        # noqa: BLE001
                failed += 1
                continue
            leaf = name
            stem, extension = os.path.splitext(name)
            if not self.suffix:
                leaf = name                        # 备份 keeps every name unchanged
            elif extension.lower() in (".ls", ".tp", ".pc"):
                leaf = stem + self.suffix
            else:
                leaf = name + self.suffix
            try:
                with open(os.path.join(self.folder, leaf), "w",
                          encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
                done += 1
            except OSError:
                failed += 1
        self.finished_ok.emit(done, failed, self.folder)


# ────────────────────────────────────────────────── 第 75 轮：机器人上改名
# 原文 `app/core/workers/rename_worker.py`（6,200 字节，19 个代码对象）：类在源代码
# 第 10 行、run 在第 22 行（2,374 字节），docstring 是「读取远程源程序，检查目标、
# 上传并读回确认后删除源程序。」，类属性 mutates_remote_programs = True，两个信号
# progressStep(int, str) 与 resultReady(bool, str)。
#
# 下面这些字串和正则是从它的常量池里逐字读出来的，复刻照抄：
#   文件名 = 程序名 + '.ls'；'开始重命名操作: ' 和 ' -> '；
#   三个进度状态 'running' / 'success' / 'failed'；
#   '机器人上已存在同名程序 ' + '，已停止重命名。'（动手前的查重）
#   '机器人上已出现同名程序 '（上传前再看一眼，别人抢先建了同名程序）
#   '/PROG' 行正则 '^/PROG\s+[\w-]+' 配 MULTILINE，换成 '/PROG  ' + 新名的大写；
#   '源程序缺少有效的 /PROG 声明。'；'STOR '；
#   '新程序读回内容与上传内容不一致。'；'源程序在重命名期间发生变化，已停止删除源程序。'；
#   '重命名已完成，但更新缓存失败: '；'重命名成功: '；'重命名操作失败: '；
#   '\n新程序 ' + ' 已保留，源程序尚未删除，请检查机器人列表。'
#
# 步骤顺序照抄：读源程序 → 查重 → 改 /PROG 行 → 看第二眼 → 上传 → 读回来比对 →
# 再读一次源程序确认没被人改 → 删源程序 → 更新本地缓存 → 报成功。
# 两处差别（MECHANICS.md §49.5）：原文上传前会先过一道文本清洗（那一层还没复刻），
# 复刻直接把改好的全文编码发走；原文 run 里没有关连接的代码，复刻补了一个 finally。
# 第 76 轮：缓存目录不再自己拼，改由 apppaths.device_cache_dir 给出（原文
# app/core/app_paths.py），第 75 轮那条「缓存目录名是推的」估计随之作废（§50.5）。
RENAME_EXT = ".ls"
RENAME_PROG_PATTERN = r"^/PROG\s+[\w-]+"
RENAME_PROG_PREFIX = "/PROG  "
RENAME_START = "开始重命名操作: "
RENAME_ARROW = " -> "
RENAME_STATE_RUNNING = "running"
RENAME_STATE_SUCCESS = "success"
RENAME_STATE_FAILED = "failed"
RENAME_EXISTS = "机器人上已存在同名程序 "
RENAME_EXISTS_AGAIN = "机器人上已出现同名程序 "
RENAME_STOPPED = "，已停止重命名。"
RENAME_NO_PROG = "源程序缺少有效的 /PROG 声明。"
RENAME_STOR = "STOR "
RENAME_READBACK = "新程序读回内容与上传内容不一致。"
RENAME_SOURCE_CHANGED = "源程序在重命名期间发生变化，已停止删除源程序。"
RENAME_CACHE_FAILED = "重命名已完成，但更新缓存失败: "
RENAME_DONE = "重命名成功: "
RENAME_KEPT = "\n新程序 "
RENAME_KEPT_TAIL = " 已保留，源程序尚未删除，请检查机器人列表。"
RENAME_FAILED = "重命名操作失败: "


def _rename_read_text(ftp, name):
    """RETR one program as text: utf-8 first, then the controller's own GBK."""
    buffer = io.BytesIO()
    ftp.retrbinary("RETR " + name, buffer.write)
    raw = buffer.getvalue()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _rename_program_names(ftp):
    """Upper-cased stems the controller lists right now, so 名字.ls compares equal."""
    names = set()
    for line in ftp.nlst():
        leaf = line.replace("\\", "/").rsplit("/", 1)[-1]
        stem = os.path.splitext(leaf)[0]
        if stem:
            names.add(stem.upper())
    return names


def _rename_encode(text):
    """The controller reads GBK; anything it can't hold goes out latin-1 instead."""
    try:
        return text.encode("gbk")
    except UnicodeEncodeError:
        return text.encode("latin-1", "replace")


def _rename_cache_dir(config):
    """The local copy of this robot's programs; where it lives is app_paths.py's job."""
    return str(apppaths.device_cache_dir(config))


class RenameWorker(QThread):
    """`RenameWorker` — 读取远程源程序，检查目标、上传并读回确认后删除源程序。

    原文在机器人上改名就是这个线程；复刻里由主窗在「资源管理器改名」时用。
    """

    mutates_remote_programs = True

    progressStep = pyqtSignal(int, str)     # step, running/success/failed
    resultReady = pyqtSignal(bool, str)     # ok, message

    def __init__(self, device, old_name, new_name, parent=None):
        super(RenameWorker, self).__init__(parent)
        self.device = device
        self.old_name = old_name
        self.new_name = new_name

    def run(self):
        old_filename = self.old_name + RENAME_EXT
        new_filename = self.new_name + RENAME_EXT
        target_uploaded = False
        step = 1
        ftp = None
        try:
            applog.write(RENAME_START + self.old_name + RENAME_ARROW + self.new_name,
                         "DEBUG")
            self.progressStep.emit(step, RENAME_STATE_RUNNING)
            ftp = devicemod.open_ftp(self.device)
            if self.new_name.upper() in _rename_program_names(ftp):
                raise FileExistsError(RENAME_EXISTS + self.new_name + RENAME_STOPPED)
            content = _rename_read_text(ftp, old_filename)
            new_content, count = re.subn(RENAME_PROG_PATTERN,
                                         RENAME_PROG_PREFIX + self.new_name.upper(),
                                         content, flags=re.MULTILINE)
            if not count:
                raise ValueError(RENAME_NO_PROG)
            self.progressStep.emit(step, RENAME_STATE_SUCCESS)
            if self.new_name.upper() in _rename_program_names(ftp):
                raise FileExistsError(RENAME_EXISTS_AGAIN + self.new_name
                                      + RENAME_STOPPED)
            data = _rename_encode(new_content)
            ftp.storbinary(RENAME_STOR + new_filename, io.BytesIO(data))
            target_uploaded = True
            readback = progdiff.canonicalize_ls(_rename_read_text(ftp, new_filename))
            confirmed = (readback.canonical_hash
                         == progdiff.canonicalize_ls(new_content).canonical_hash)
            if not confirmed:
                raise RuntimeError(RENAME_READBACK)
            step = 2
            self.progressStep.emit(step, RENAME_STATE_SUCCESS)
            latest_source = _rename_read_text(ftp, old_filename)
            if (progdiff.canonicalize_ls(latest_source).canonical_hash
                    != progdiff.canonicalize_ls(content).canonical_hash):
                raise RuntimeError(RENAME_SOURCE_CHANGED)
            ftp.delete(old_filename)
            try:
                cache_dir = _rename_cache_dir(self.device)
                os.makedirs(cache_dir, exist_ok=True)
                with open(os.path.join(cache_dir, new_filename), "w",
                          encoding="utf-8", newline="") as handle:
                    handle.write(new_content)
                apppaths.write_device_cache_metadata(self.device, new_filename)
                old_cache_path = os.path.join(cache_dir, old_filename)
                if os.path.exists(old_cache_path):
                    os.remove(old_cache_path)
            except Exception as error:                   # noqa: BLE001
                applog.write(RENAME_CACHE_FAILED + str(error), "WARN")
            message = RENAME_DONE + self.old_name + RENAME_ARROW + self.new_name
            applog.write(message)
            self.resultReady.emit(True, message)
        except Exception as error:                       # noqa: BLE001
            message = devicemod.decode_ftp_error(error)
            if target_uploaded:
                message += RENAME_KEPT + new_filename + RENAME_KEPT_TAIL
            self.progressStep.emit(step, RENAME_STATE_FAILED)
            applog.write(RENAME_FAILED + message, "ERROR")
            self.resultReady.emit(False, message)
        finally:
            if ftp is not None:
                try:
                    ftp.quit()
                except Exception:                        # noqa: BLE001
                    try:
                        ftp.close()
                    except Exception:                    # noqa: BLE001
                        pass
