# -*- coding: utf-8 -*-
"""远程文件打开请求的状态管理（原文 `app/ui/main_window_parts/remote_open.py`）。

原文自己的说明只有一句：「管理远程文件下载、加载提示和超时监视。」拆开看就是——
**点开机器人上的一份程序，先领一张条子，下载回来再凭条子结账，中间超时就记账。**

一张条子（request）上写着这几样东西：

* `id`      这一轮的编号，从 1 开始（`_remote_open_request_seq`）；
* `filename` 要打开哪个文件；
* `device_ip` 当时连着哪台设备（没连就是 `unknown`）；
* `worker`  真正在下载的那个工作线程对象（复刻这一侧常常是 `None`，见下面第 4 条）；
* `on_finished` 下完之后要不要再叫一声；
* `force_refresh` 是不是「不管缓存、重新拉」；
* `started_at` 用 `time.monotonic()` 记的开始时刻（只算间隔，不受改系统时间影响）；
* `watchdog` 一只 12 秒的单次定时器，到点还没结账就写一条警告。

条子都挂在 `self._remote_open_requests` 这张表里，**键是 `id(worker)`**（原文如此：表就是
按「哪个线程」来查的，`_getRemoteOpenRequestByWorker` 直接 `.get(id(worker))`）；此外还有
`self._active_remote_open_request`（眼下这一张）和 `self._remote_open_loading_filename`
（加载遮罩上写着哪个文件）。

原文明细（模块 10 个代码对象、0 条警告，行号取自 `co_firstlineno`）：

| 方法 | 原文行 | 干什么 |
| --- | --- | --- |
| `_nextRemoteOpenRequestId` | 13 | 编号自增，从 1 起 |
| `_getRemoteOpenRequestMap` | 18 | 懒建编号表 |
| `_describeDownloadWorker` | 25 | 把线程状态拼成一行字 |
| `_beginRemoteOpenRequest` | 47 | 领条子、挂看门狗、记一条「启动请求」 |
| `_getRemoteOpenRequestByWorker` | 87 | 由线程对象反查条子（`id(worker)` 做键） |
| `_finishRemoteOpenRequest` | 92 | 结账：停表、销号、记耗时、关遮罩 |
| `_onRemoteOpenRequestWatchdog` | 126 | 12 秒到了还没结账，写一条警告 |

原文写死的几句话（这一轮照抄）：`[远程打开] 新请求覆盖旧请求：旧请求ID=`、
`[远程打开] 启动请求：请求ID=`、`[远程打开] 结束请求：请求ID=`、
`[远程打开] 关闭加载弹窗：请求ID=`、`[远程打开] 超时监视器忽略过期请求：请求ID=`、
`[远程打开] 请求已超时但仍未完成：请求ID=`、`工作线程=无`、`工作线程ID=`、
`运行中=`、`运行中=未知`、`已结束=`、`已结束=未知`、`成功`、`失败`、`，错误=`、
`，文件=`、`，设备IP=`、`，耗时=`、`秒，`、`，旧文件=`、`，旧线程=`、`，新请求ID=`、
`，新文件=`、`，状态=`、`unknown`。

四处跟原文不一样的地方（都是因为复刻的目录结构和线程模型不同）：

1. 日志用例名那一侧是 `app.core.logger`，复刻用扁平的 `applog`（`from applog import logger`），
   格式串与等级（info / warning / debug）不变。
2. 关遮罩原文在函数里 `from app.ui.components.loading_dialog import hide_loading`，
   复刻对应 `import loadingdialog` + `loadingdialog.hide_loading()`，并且包在 try 里，
   这样没有界面的自检也能用这套登记簿。
3. 宿主不是 QObject 时 `QTimer(self)` 会抛 TypeError；自检里的桩对象就是这种，
   所以这里退一步建一只无父的定时器（原文主窗口永远是 QObject，走不到这条）。
4. 复刻的单文件下载还是同步的（`transfer.FtpDownloadWorker` 只管整批下到文件夹），
   所以 `worker` 常常传 `None`，`_describeDownloadWorker` 就照原文那句回 `工作线程=无`。
   条子、编号、12 秒看门狗、耗时、覆盖旧请求的警告一个都不少——这些正是这个模块的内容。

原文自己的一处毛病也照抄了：它挂看门狗写的是 `timeout.connect(lambda rid=None: …)`，
而 `QTimer.timeout` 不传参数，`rid` 永远是 `None` —— 于是「请求已超时但仍未完成」那句在
原文里其实写不出来（直接调 `_onRemoteOpenRequestWatchdog(编号)` 才会）。复刻原样保留：
`None` 一律当作「不是眼下这一张」，只记一条 debug。
"""

import time

from PyQt5.QtCore import QTimer

from applog import logger

#: 看门狗等多长（原文 `_beginRemoteOpenRequest` 里 `watchdog.start(12000)`，第 47 行）。
REMOTE_OPEN_TIMEOUT_MS = 12000


class RemoteOpenMixin(object):
    """管理远程文件下载、加载提示和超时监视。"""

    # -- 编号与编号表 ------------------------------------------------------
    def _nextRemoteOpenRequestId(self):
        """下一个编号；从 1 开始（原文第 13 行）。"""
        request_id = getattr(self, "_remote_open_request_seq", 0) + 1
        self._remote_open_request_seq = request_id
        return request_id

    def _getRemoteOpenRequestMap(self):
        """编号 → 条子。第一次用的时候建表（原文第 18 行）。"""
        request_map = getattr(self, "_remote_open_requests", None)
        if request_map is None:
            request_map = {}
            self._remote_open_requests = request_map
        return request_map

    # -- 一句话描述下载线程 ------------------------------------------------
    def _describeDownloadWorker(self, worker):
        """把工作线程的状态拼成一行字，塞进日志（原文第 25 行）。

        没有线程就写 `工作线程=无`；有就写它的 id，再探 `isRunning()` / `isFinished()`，
        探不出来（对象上没有、或者调用抛异常）就写 `运行中=未知` / `已结束=未知`。
        """
        parts = []
        if worker is None:
            parts.append("工作线程=无")
        else:
            parts.append("工作线程ID=%s" % id(worker))
            for probe, label, unknown in (("isRunning", "运行中=", "运行中=未知"),
                                          ("isFinished", "已结束=", "已结束=未知")):
                method = getattr(worker, probe, None)
                if not callable(method):
                    parts.append(unknown)
                    continue
                try:
                    parts.append("%s%s" % (label, bool(method())))
                except Exception:                     # noqa: BLE001
                    parts.append(unknown)
        return ", ".join(parts)

    # -- 领条子 ------------------------------------------------------------
    def _beginRemoteOpenRequest(self, filename, worker, on_finished=None,
                               *, force_refresh=False):
        """领一张条子：编号、设备 IP、12 秒看门狗，然后记一条日志（原文第 47 行）。"""
        request_id = self._nextRemoteOpenRequestId()

        device_ip = "unknown"
        current_device = getattr(self, "current_device", None)
        if current_device is not None:
            ip = getattr(current_device, "ip", None)
            if ip and not callable(ip):
                device_ip = str(ip)

        active_request = getattr(self, "_active_remote_open_request", None)
        if active_request:
            logger.warning(
                "[远程打开] 新请求覆盖旧请求：旧请求ID=%s，旧文件=%s，旧线程=%s，"
                "新请求ID=%s，新文件=%s",
                active_request.get("id"), active_request.get("filename"),
                self._describeDownloadWorker(active_request.get("worker")),
                request_id, filename)

        request = {
            "id": request_id,
            "filename": filename,
            "device_ip": device_ip,
            "worker": worker,
            "on_finished": on_finished,
            "force_refresh": bool(force_refresh),
            "started_at": time.monotonic(),
        }

        watchdog = self._makeRemoteOpenWatchdog(request_id)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(
            lambda rid=request_id: self._onRemoteOpenRequestWatchdog(rid))
        watchdog.start(REMOTE_OPEN_TIMEOUT_MS)
        request["watchdog"] = watchdog

        request_map = self._getRemoteOpenRequestMap()
        request_map[id(worker)] = request
        self._active_remote_open_request = request
        self._remote_open_loading_filename = filename
        logger.info("[远程打开] 启动请求：请求ID=%s，文件=%s，设备IP=%s，%s",
                    request_id, filename, device_ip,
                    self._describeDownloadWorker(worker))
        return request

    def _makeRemoteOpenWatchdog(self, request_id):
        """一只到点就叫人的定时器；宿主不是 QObject 时不能挂父（原文直接 `QTimer(self)`）。"""
        try:
            return QTimer(self)
        except TypeError:
            return QTimer()

    def _getRemoteOpenRequestByWorker(self, worker):
        """由工作线程对象反查条子（原文第 87 行）。

        表的键是 `id(worker)` —— 也就是「线程对象本身」，同一个线程一定查到同一张条子。
        原文如此，复刻照抄；所以 `worker` 传 `None` 时大家都落在 `id(None)` 那一个槽里
        （复刻的单文件下载是同步的，领条子到结账之间不会有第二张，撞不上）。
        """
        return self._getRemoteOpenRequestMap().get(id(worker))

    # -- 结账 --------------------------------------------------------------
    def _finishRemoteOpenRequest(self, request, status, hide_dialog=True, error_msg=""):
        """结账：停表、销号、记耗时；还是「眼下这一张」就关掉加载遮罩（原文第 92 行）。

        原文这里最后 `return 0`，复刻照做——调用方没人看这个返回值。
        """
        if not request:
            return 0
        watchdog = request.get("watchdog")
        if watchdog is not None:
            watchdog.stop()
            watchdog.deleteLater()
        worker = request.get("worker")
        request_map = self._getRemoteOpenRequestMap()
        request_map.pop(id(worker), None)

        started_at = request.get("started_at")
        elapsed = time.monotonic() - started_at if started_at else 0.0
        status_map = {True: "成功", False: "失败"}
        status_text = status_map.get(status, "失败")
        error_suffix = ("，错误=" + error_msg) if error_msg else ""
        logger.info(
            "[远程打开] 结束请求：请求ID=%s，文件=%s，状态=%s，耗时=%.2f秒，%s"
            + error_suffix,
            request.get("id"), request.get("filename"), status_text, elapsed,
            self._describeDownloadWorker(worker))

        active_request = getattr(self, "_active_remote_open_request", None)
        is_active = (active_request is not None
                     and active_request.get("id") == request.get("id"))
        if is_active:
            self._active_remote_open_request = None
            self._remote_open_loading_filename = ""
            if hide_dialog:
                logger.info("[远程打开] 关闭加载弹窗：请求ID=%s", request.get("id"))
                self._hideRemoteOpenLoading()
        return 0

    def _hideRemoteOpenLoading(self):
        """关掉加载遮罩（原文在这里 import `loading_dialog.hide_loading` 直接调）。"""
        try:
            import loadingdialog
            loadingdialog.hide_loading()
        except Exception as error:                     # noqa: BLE001
            logger.debug("[远程打开] 关加载遮罩失败: %s", error)

    # -- 看门狗 ------------------------------------------------------------
    def _onRemoteOpenRequestWatchdog(self, request_id):
        """12 秒到了：这张条子要是还没结账就写一条警告（原文第 126 行）。"""
        active_request = getattr(self, "_active_remote_open_request", None)
        if active_request is None or active_request.get("id") != request_id:
            logger.debug("[远程打开] 超时监视器忽略过期请求：请求ID=%s", request_id)
            return
        worker = active_request.get("worker")
        started_at = active_request.get("started_at")
        elapsed = time.monotonic() - started_at if started_at else 0.0
        logger.warning(
            "[远程打开] 请求已超时但仍未完成：请求ID=%s，文件=%s，设备IP=%s，"
            "耗时=%.2f秒，%s",
            request_id, active_request.get("filename"), active_request.get("device_ip"),
            elapsed, self._describeDownloadWorker(worker))
