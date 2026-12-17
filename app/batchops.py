# -*- coding: utf-8 -*-
"""「下载全部（LS / TP）」「备份所有文件到本地」这三条动作怎么跑一趟。

对应原文 ``app/core/controllers/batch_operations.py``（6,438 字节、10 个代码对象：
模块壳 + 混入类 + 6 个方法 + 2 个 lambda），混入类叫 ``BatchOperationsMixin``，
挂在 ``FileController`` 上。原文自己的说明写得清楚：这些混入「只组织现有 Worker/Dialog
流程，不持有独立状态」。

六个方法的名字、行号与体积都是从代码对象里读出来的（不许用 dis，本机 3.11 解不了
3.12 的字节码，所以走 ``_study/tmp60/_dp75.py`` 摊开常量池这条路）：

    downloadAllPrograms        第 20 行   44 字节   docstring「 下载所有 LS 程序 」
    downloadAllTPPrograms      第 24 行   44 字节   docstring「 下载所有 TP 程序 」
    backupAllFiles             第 28 行   42 字节   docstring「 备份所有文件（不过滤扩展名） 」
    _startBatchDownload        第 32 行  1248 字节   12 个局部变量
    _onBatchDownloadProgress   第 79 行   104 字节
    _onBatchDownloadFinished   第 83 行   426 字节

前三个只是转发：``_startBatchDownload(device, ".ls", "ls")`` / ``(".tp", "tp")`` /
``(None, "backup")``——备份那一支的扩展名传 None，也就是不过滤。原文把扩展名交给
``FtpBatchDownloadWorker`` 去筛，复刻的下载工人（``transfer.DownloadWorker``）收的是
现成的文件名，所以筛这一步落在 ``_program_names`` 里，筛法一样（后缀不分大小写，
不过滤就全给）。

``_startBatchDownload`` 的常量池按顺序是这些（逐字照抄）：

    labels      = {"tp": "TP 程序", "ls": "LS 程序", "backup": "所有文件"}
    type_str    = {"tp": "TP", "ls": "LS", "backup": "备份"}
    标题        「确认下载 」 + label
    正文        「即将把」 + label + 「下载到本地，是否继续？\\n\\n当前设备：」
                + device.name + 「 (」 + device.ip + 「)」
    选目录      「选择 」 + label + 「 保存位置」
    子目录名    type_str + 「_」 + 时间戳（「%Y%m%d_%H%M%S」），再把「:」换成「-」
    开工前      「准备下载...」；工人登记名「batchDownloadWorker」
    起不来      「启动下载失败」 ＋ str(e)
    没连设备    「未连接」/「请先连接机器人。」

``_onBatchDownloadProgress`` 的正文是「下载中 (」+ 当前 +「/」+ 总数 +「) 」+ 文件名，
再加一个 True——原文把这段文字交给 ``topBar.setDownloadButtonState`` 显示，顺手把
那条动作按钮置成不可点。``_onBatchDownloadFinished`` 的常量池里四条消息是：

    取消        「操作已取消」
    出错        「下载过程中发生错误: 」 + 错误 + 「\\n已成功下载 」 + n + 「 个文件。」
                （同时 logger.error「批量下载中断: 」 + 错误 + 「, 成功: 」 + n）
    成功标题    「下载完成」
    成功正文    「批量下载完成，共 」 + n + 「 个文件」 ＋「已成功下载 」 + n
                + 「 个文件至:\\n」 + 目录
    消息条停留  出错 5000 毫秒、其余 4000 毫秒；动作按钮恢复可点

跟原文讲清楚的四处差别（§51.5 里也写了）：

* 原文是 ``FileController`` 的混入，方法里写 ``self.main_window``；复刻里这个混入直接由
  主窗口继承（跟 ``droppedpaths.DroppedPathsMixin`` 一个路子），所以窗口从
  ``_window()`` 拿：有 ``main_window`` 就用它，没有就用自己。
* 原文用 qfluentwidgets 的 ``MessageBox`` 遮罩面板确认、用 ``InfoBar`` 报结果；复刻主窗
  没有那两个控件，确认走 ``QMessageBox.question``，结果（含「未连接」那句警告）走主窗口
  自己的信息条（``MainWindow.info_bar``，见 ``NoticBar``）。信息条不分
  错误/成功颜色，只有一条色。
* 原文 ``self._start_worker(w, "batchDownloadWorker")`` 是 ``FileController`` 的帮手，
  复刻没有那层，直接 ``w.start()``。
* 原文的 ``topBar`` 在复刻里叫 ``self.toolbar``（``TopBar``），这一轮给它补了同名的
  ``setDownloadButtonState(kind, downloading, text=None)``。
* 原文这个函数的名字表里还有 ``os.startfile``，说明某一步会去打开一个文件夹；但字节码
  解不开顺序，这一轮定不了它开的是新目录还是保存位置，所以复刻不自动开文件夹。

原文 ``_startBatchDownload`` 里「机器人上没有可下载的程序」这一步是推断的：常量池里
没有这句，只有 ``labels``/``type_str`` 这些东西，所以复刻自己补了一句并标 estimated。
"""
import datetime
import os

from PyQt5.QtWidgets import QFileDialog, QMessageBox

import applog
import device as devicemod
import transfer

# 原文 batch_operations.py 的三个标签字典（BUILD_CONST_KEY_MAP，键元组
# ('tp', 'ls', 'backup') 在常量池里只出现一次，两个字典共用）。
LABELS = {"tp": "TP 程序", "ls": "LS 程序", "backup": "所有文件"}
TYPE_STR = {"tp": "TP", "ls": "LS", "backup": "备份"}

# 时间戳与子目录拼接用的三段字串（原文常量池 #19 / #20 / #21 / #22）。
FOLDER_STAMP_FORMAT = "%Y%m%d_%H%M%S"
FOLDER_JOIN = "_"
FOLDER_BAD_CHAR = ":"
FOLDER_GOOD_CHAR = "-"

# 那句「正在准备」与工人登记名、起不来时的标题（原文常量池 #24 / #25 / #26）。
READY_TEXT = "准备下载..."
WORKER_NAME = "batchDownloadWorker"
START_FAILED = "启动下载失败"

# 没连设备时的那两句（原文常量池 #1 / #2）。
NOT_CONNECTED_TITLE = "未连接"
NOT_CONNECTED_TEXT = "请先连接机器人。"

# 确认框那几段（#11 … #15）与选目录那两段（#16 / #17）。
CONFIRM_TITLE = "确认下载 "
CONFIRM_PREFIX = "即将把"
CONFIRM_SUFFIX = "下载到本地，是否继续？\n\n当前设备："
CONFIRM_DEVICE = " ("
CONFIRM_DEVICE_END = ")"
PICK_TITLE_PREFIX = "选择 "
PICK_TITLE_SUFFIX = " 保存位置"

# 进度与结果那几段（#1 … #16 里的字串）。
PROGRESS_PREFIX = "下载中 ("
PROGRESS_SLASH = "/"
PROGRESS_SUFFIX = ") "
CANCELLED = "操作已取消"
INTERRUPTED_LOG = "批量下载中断: "
INTERRUPTED_LOG_TAIL = ", 成功: "
INTERRUPTED_TITLE = "下载中断"
INTERRUPTED_TEXT = "下载过程中发生错误: "
INTERRUPTED_TEXT_TAIL = "\n已成功下载 "
ARTICLES = " 个文件。"
DONE_TITLE = "下载完成"
DONE_TEXT = "批量下载完成，共 "
DONE_TEXT_COUNT = " 个文件"
DONE_FOLDER = "已成功下载 "
DONE_FOLDER_TAIL = " 个文件至:\n"
ERROR_MS = 5000
INFO_MS = 4000

# 扩展名（原文传给工人的那三段，逐字）。
EXT_LS = ".ls"
EXT_TP = ".tp"


def _window(mixin):
    """原文写 ``self.main_window``；复刻里混入由主窗继承，所以退一步用自己。"""
    return getattr(mixin, "main_window", mixin)


def _info(window, title, text, ms=INFO_MS):
    """主窗口的信息条；离屏自检时窗口上可能没有，那就退成一句 toast。"""
    bar = getattr(window, "info_bar", None)
    if callable(bar):
        return bar(title, text, ms)
    toast = getattr(window, "toast", None)
    if callable(toast):
        toast("%s：%s" % (title, text), ms)
    return None


def _log_error(text):
    write = getattr(applog, "write", None)
    if callable(write):
        write(text, "ERROR")


def _set_button(window, kind, downloading, text=None):
    """原文的 ``self.main_window.topBar.setDownloadButtonState(...)``。"""
    bar = getattr(window, "toolbar", None)
    if bar is None:
        bar = getattr(window, "topBar", None)
    setter = getattr(bar, "setDownloadButtonState", None)
    if callable(setter):
        setter(kind, downloading, text)


def _program_names(device, extensions):
    """从机器人上取文件名；extensions 为空就全给（备份那一支）。"""
    try:
        names = devicemod.list_remote_entries(device)
    except Exception as error:                          # noqa: BLE001
        _log_error("读取机器人文件列表失败: %s" % error)
        return []
    if not extensions:
        return list(names)
    wanted = extensions.lower()
    return [name for name in names if name.lower().endswith(wanted)]


class BatchOperationsMixin(object):
    """BatchOperationsMixin"""

    # 原文字串：' 下载所有 LS 程序 '
    def downloadAllPrograms(self, device):
        """ 下载所有 LS 程序 """
        return self._startBatchDownload(device, EXT_LS, "ls")

    # 原文字串：' 下载所有 TP 程序 '
    def downloadAllTPPrograms(self, device):
        """ 下载所有 TP 程序 """
        return self._startBatchDownload(device, EXT_TP, "tp")

    # 原文字串：' 备份所有文件（不过滤扩展名） '
    def backupAllFiles(self, device):
        """ 备份所有文件（不过滤扩展名） """
        return self._startBatchDownload(device, None, "backup")

    def _startBatchDownload(self, device, extensions, kind):
        """确认 → 选保存位置 → 建带时间戳的子目录 → 交给下载工人。"""
        window = _window(self)
        if device is None:
            _info(window, NOT_CONNECTED_TITLE, NOT_CONNECTED_TEXT, INFO_MS)
            return
        label = LABELS.get(kind)
        type_str = TYPE_STR.get(kind)
        answer = QMessageBox.question(
            window, CONFIRM_TITLE + str(label),
            CONFIRM_PREFIX + str(label) + CONFIRM_SUFFIX
            + str(device.name) + CONFIRM_DEVICE + str(device.ip) + CONFIRM_DEVICE_END,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if answer != QMessageBox.Yes:
            return
        save_root = QFileDialog.getExistingDirectory(
            window, PICK_TITLE_PREFIX + str(label) + PICK_TITLE_SUFFIX)
        if not save_root:
            return
        timestamp = datetime.datetime.now().strftime(FOLDER_STAMP_FORMAT)
        folder_name = (str(type_str) + FOLDER_JOIN + timestamp).replace(
            FOLDER_BAD_CHAR, FOLDER_GOOD_CHAR)
        target_dir = os.path.join(save_root, folder_name)
        try:
            if not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)
        except OSError as error:
            QMessageBox.warning(window, START_FAILED, str(error))
            return
        names = _program_names(device, extensions)
        if not names:
            # 推断的一句：原文常量池里没有这句文案，复刻自己补的（§51.5）。
            QMessageBox.information(window, str(label), "机器人上没有可下载的文件。")
            return
        worker = transfer.DownloadWorker(device, names, target_dir,
                                         extensions or "", window)
        worker.progress.connect(
            lambda c, t, f: self._onBatchDownloadProgress(kind, c, t, f))
        worker.finished_ok.connect(
            lambda ok, bad, path: self._onBatchDownloadFinished(
                kind, path, "" if not bad else "有 %d 个文件下载失败" % bad, ok))
        worker.failed_message.connect(
            lambda message: self._onBatchDownloadFinished(kind, target_dir, message, 0))
        _set_button(window, kind, True, READY_TEXT)
        try:
            self._batch_download_worker = worker
            worker.start()
        except Exception as error:                      # noqa: BLE001
            _set_button(window, kind, False)
            _info(window, START_FAILED, str(error), ERROR_MS)
            return
        return None

    def _onBatchDownloadProgress(self, kind, current, total, filename):
        """原文字串：'下载中 (' + 当前 + '/' + 总数 + ') ' + 文件名。"""
        text = (PROGRESS_PREFIX + str(current) + PROGRESS_SLASH + str(total)
                + PROGRESS_SUFFIX + str(filename))
        _set_button(_window(self), kind, True, text)

    def _onBatchDownloadFinished(self, kind, target_dir, error_msg, success_count):
        """把动作按钮放回去，再按三种结果报一条。"""
        window = _window(self)
        _set_button(window, kind, False)
        if error_msg == CANCELLED:
            _info(window, INTERRUPTED_TITLE, CANCELLED, INFO_MS)
            return
        if error_msg:
            _log_error(INTERRUPTED_LOG + str(error_msg) + INTERRUPTED_LOG_TAIL
                       + str(success_count))
            _info(window, INTERRUPTED_TITLE,
                  INTERRUPTED_TEXT + str(error_msg) + INTERRUPTED_TEXT_TAIL
                  + str(success_count) + ARTICLES, ERROR_MS)
            return
        _info(window, DONE_TITLE,
              DONE_TEXT + str(success_count) + DONE_TEXT_COUNT + "\n"
              + DONE_FOLDER + str(success_count) + DONE_FOLDER_TAIL
              + str(target_dir), INFO_MS)
