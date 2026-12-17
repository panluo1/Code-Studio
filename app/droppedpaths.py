# -*- coding: utf-8 -*-
"""从资源管理器往窗口里拖文件/文件夹时怎么办。

对应原文两处（第 64 轮用 ``_study/tmp60/_str64.py`` 把它们的字符串常量全倒出来读过）：

``app/ui/main_window_parts/dropped_paths.py`` —— 混入类 ``DroppedPathsMixin``，16 个
code object。方法名与顺序都照抄：
    _extractFilePaths / _dedupePaths / _isDirectoryEmpty /
    _buildDroppedPathsContext / _openBatchUploadWithFiles /
    _askDroppedPathsAction / _openDroppedPathsAsLocal / _handleDroppedPaths /
    dragEnterEvent / dropEvent / eventFilter

``app/ui/main_window_parts/dropped_paths_dialog.py`` —— ``DroppedPathsActionDialog``，
两个按钮「打开本地」「上传到机器人」，标题「处理拖拽内容」，「取消」，两句副标题
（「作为本地文件或本地项目打开」「打开批量上传程序」），两句提示（能打开 / 只能上传各一句），
两个取值方法 ``_chooseOpen`` / ``_chooseUpload`` 分别回 "open" 与 "upload"。17 条字符串全核过。

原文为什么要拦这一下：编辑器是文本框，Qt 默认会把拖进来的 ``file://`` 地址当文字
插进正文——原文那段自己的说明就是「拦截编辑器的文件拖拽，防止 file:// 路径写入编辑器」。

用户看得见的行为复刻做全了，所以覆盖表把 ``dropped_paths.py`` 记「已复刻」、
``dropped_paths_dialog.py`` 记「部分」。内部走法上的差别：
* 原文的编辑器靠主窗口装的 eventFilter 拦；复刻是编辑器自己把拖拽交给主窗口
  （``CodeEditor.dragEnterEvent`` / ``dropEvent`` 调 ``handleDroppedPaths``），
  ``eventFilter`` 也照原文留了一份，主窗口想装还是能装。
* 原文文件夹走 ``openLocalFolderPath``、文件走 ``editorManager.openFile``；复刻是
  ``MainWindow.open_folder(path)`` 与 ``EditorArea.open_document``。
* 原文批量上传结束后弹「同步建议」（立即同步 / 稍后）；复刻照做，但用的是 QMessageBox
  的两个自定义按钮，不是那种从顶上滑下来的消息条。
* 原文二选一窗是 MessageBoxBase 的遮罩面板（按钮带副标题、图标 16×16、最小高 42）；
  第 73 轮起复刻也是遮罩面板了（``maskdialog.MaskDialogBase`` ＋ 自己摆一份
  MessageBoxBase 的骨架），副标题仍是悬停提示，图标换成本机 Qt 自带的那两个
  （原文用的是 qfluentwidgets 的图标字体，复刻没有那个字体）。
"""
import os

from PyQt5.QtCore import QSize
from PyQt5.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox,
                             QPushButton, QStyle, QToolButton, QVBoxLayout,
                             QWidget)

import maskdialog
import transfer

OPEN_SUFFIXES = (".ls",)                 # 能直接打开看的：原文只认 .ls


def _toast(window, text, ms=2500):
    """主窗口的信息条；窗口上没有就什么都不做（离屏自检时会走到这里）。"""
    show = getattr(window, "toast", None)
    if callable(show):
        show(text, ms)


def _log(window, text):
    """日志：主窗口一般有 applog.write；没有就算了。"""
    write = getattr(window, "log", None)
    if callable(write):
        write(text, "WARN")
        return
    try:
        import applog
        applog.write(text, "WARN")
    except Exception:                                    # noqa: BLE001
        pass


def _describeDroppedPaths(counts):
    """「3 个文件、1 个文件夹」这句：按个数拼，没有的那种不提。"""
    counts = counts or {}
    parts = []
    files = int(counts.get("files", 0) or 0)
    folders = int(counts.get("folders", 0) or 0)
    if files:
        parts.append(u"%d 个文件" % files)
    if folders:
        parts.append(u"%d 个文件夹" % folders)
    return u"、".join(parts) if parts else u"0 个文件"


class _MessageBoxShell(maskdialog.MaskDialogBase):
    """原文 MessageBoxBase 的那点骨架（这一扇窗只用到这些）。

    第 73 轮照 message_box_base.py 读出来：面板（centerWidget）里一层竖排，边距 0、
    行距 0，装着两样——viewLayout（四边 24、行距 12）和底下的 buttonGroup
    （里面那排按钮同样四边 24、行距 12）。这扇窗进来第一件事就是把底下那排按钮
    全藏掉（hideYesButton / hideCancelButton / buttonGroup.hide 三下都点名），
    自己另摆一排。
    """

    def __init__(self, parent=None):
        super(_MessageBoxShell, self).__init__(parent)
        panel = QVBoxLayout(self.widget)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(0)

        column = QVBoxLayout()                      # 原文 self.viewLayout
        column.setContentsMargins(24, 24, 24, 24)
        column.setSpacing(12)
        self.viewLayout = column
        panel.addLayout(column, 1)

        self.buttonGroup = QWidget(self.widget)
        row = QHBoxLayout(self.buttonGroup)         # 原文 self.buttonLayout
        row.setContentsMargins(24, 24, 24, 24)
        row.setSpacing(12)
        row.addStretch(1)
        self.cancelButton = QPushButton(u"取消", self.buttonGroup)
        self.yesButton = QPushButton(u"确定", self.buttonGroup)
        row.addWidget(self.cancelButton)
        row.addWidget(self.yesButton)
        panel.addWidget(self.buttonGroup)

    def hideYesButton(self):
        """原文同名方法：把「是」收起来。"""
        self.yesButton.hide()

    def hideCancelButton(self):
        """原文同名方法：把「取消」收起来。"""
        self.cancelButton.hide()


class DroppedPathsActionDialog(_MessageBoxShell):
    """「处理拖拽内容」——打开本地，还是上传到机器人（原文 MessageBoxBase 的孩子）。

    原文 app/ui/main_window_parts/dropped_paths_dialog.py（第 73 轮按
    ``_study/tmp60/_dp73lines.txt`` 逐行读过）：类在第 11 行，只有 ``__init__`` 与两个
    取值方法。``__init__(self, target_desc, can_open=True, parent=None)`` 先把底下那排
    「是 / 取消」全藏掉，然后自己摆：一行小标题「处理拖拽内容」＋ 右侧关闭按钮
    （提示「取消」，点了就是 reject）、一段「检测到 <拖进来的东西>，请选择处理方式。」、
    一句提示，最后一排两个按钮「打开本地」「上传到机器人」——名字是按钮正文，两句副标题
    是悬停提示，图标 16×16、最小高 42。两个取值方法把 ``self.action`` 写成 "open" /
    "upload" 再 ``accept()``；面板最小宽 460。

    原文第 32 行还点了 ``self.contentLabel``（MessageBoxBase 自带的那个正文档）——
    复刻的遮罩层没有那个槽，正文标签直接进 viewLayout，看起来一样。
    """

    TITLE = u"处理拖拽内容"
    CANCEL = u"取消"
    OPEN_TEXT = u"打开本地"
    OPEN_SUB = u"作为本地文件或本地项目打开"
    UPLOAD_TEXT = u"上传到机器人"
    UPLOAD_SUB = u"打开批量上传程序"
    HINT_OPEN = u"打开会直接载入本地 LS 文件或项目；上传会进入批量上传流程。"
    HINT_NO_OPEN = (u"当前拖拽内容没有可打开的 LS 文件；"
                    u"可上传的 TP/LS/PC 程序仍可进入批量上传流程。")

    def __init__(self, target_desc, can_open=True, parent=None):
        super(DroppedPathsActionDialog, self).__init__(parent)
        self.action = None
        self.can_open = can_open
        # 原文头三下：底下那排「是 / 取消」不用，自己另外摆一排
        self.hideYesButton()
        self.hideCancelButton()
        self.buttonGroup.hide()

        # 一行小标题 + 一头弹性空白 + 关闭按钮（提示「取消」，点了就是 reject）
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(0)
        title_label = QLabel(self.TITLE)
        title_label.setObjectName("DialogTitle")
        title_layout.addWidget(title_label)
        title_layout.addStretch(1)
        close_button = QToolButton()
        close_button.setObjectName("DialogClose")
        close_button.setText(u"✕")
        close_button.setToolTip(self.CANCEL)
        close_button.setFixedSize(26, 26)
        close_button.clicked.connect(self.reject)
        title_layout.addWidget(close_button)

        # 正文：检测到 <拖进来的东西>，请选择处理方式。
        detail_text = u"检测到 %s，请选择处理方式。" % target_desc
        detail_label = QLabel(detail_text)
        detail_label.setObjectName("DialogBody")
        detail_label.setWordWrap(True)

        # 一句提示：能打开是一种说法，只能上传是另一种
        hint_text = self.HINT_OPEN if can_open else self.HINT_NO_OPEN
        hint_label = QLabel(hint_text)
        hint_label.setObjectName("DialogHint")
        hint_label.setWordWrap(True)
        self.hintLabel = hint_label

        self.viewLayout.addLayout(title_layout)
        self.viewLayout.addWidget(detail_label)
        self.viewLayout.addWidget(hint_label)

        # 一排两个按钮：副标题是悬停提示，图标 16×16，最小高 42
        action_layout = QHBoxLayout()
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(12)

        self.openButton = QPushButton(self.OPEN_TEXT)
        self.openButton.setObjectName("DialogAction")
        self.openButton.setIcon(self.style().standardIcon(QStyle.SP_DirIcon))
        self.openButton.setIconSize(QSize(16, 16))
        self.openButton.setMinimumHeight(42)
        self.openButton.setToolTip(self.OPEN_SUB)
        self.openButton.clicked.connect(self._chooseOpen)

        self.uploadButton = QPushButton(self.UPLOAD_TEXT)
        self.uploadButton.setObjectName("DialogAction")
        self.uploadButton.setIcon(self.style().standardIcon(QStyle.SP_ArrowUp))
        self.uploadButton.setIconSize(QSize(16, 16))
        self.uploadButton.setMinimumHeight(42)
        self.uploadButton.setToolTip(self.UPLOAD_SUB)
        self.uploadButton.clicked.connect(self._chooseUpload)

        action_layout.addWidget(self.openButton, 1)
        action_layout.addWidget(self.uploadButton, 1)
        self.viewLayout.addLayout(action_layout)
        self.viewLayout.addStretch(1)

        self.widget.setMinimumWidth(460)            # 原文 460

    def _chooseOpen(self):
        """原文同名方法：action 写 "open"，然后收窗。"""
        self.action = "open"
        self.accept()

    def _chooseUpload(self):
        """原文同名方法：action 写 "upload"，然后收窗。"""
        self.action = "upload"
        self.accept()

    def exec_(self):
        """原文问完再看 self.action；复刻这里顺手把 action 交回去。

        没有父窗口（离屏自检）就不弹窗，直接回 None。
        """
        if self.parentWidget() is None:
            return None
        QDialog.exec_(self)
        return self.action


class DroppedPathsMixin(object):
    """原文那个混入类。主窗口继承它，拖拽时按下面的顺序判断。"""

    # ---------------------------------------------------------------- 收集路径
    def _extractFilePaths(self, event):
        """事件里带的本地路径；网页链接之类的不算。"""
        paths = []
        getter = getattr(event, "mimeData", None)
        mime = getter() if callable(getter) else None
        if mime is None or not mime.hasUrls():
            return paths
        for url in mime.urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if path:
                    paths.append(path)
        return paths

    def _dedupePaths(self, paths):
        """同一个文件拖两次只算一次；Windows 上大小写不同也算同一个。"""
        seen = set()
        unique = []
        for path in paths:
            key = os.path.normcase(os.path.abspath(path))
            if key in seen:
                continue
            seen.add(key)
            unique.append(path)
        return unique

    def _isDirectoryEmpty(self, path):
        """空文件夹不能当项目打开，先问一句。读不了也算「用不了」。"""
        try:
            with os.scandir(path) as entries:
                return not any(entries)
        except Exception as error:                        # noqa: BLE001
            _toast(self, u"读取失败 · 无法读取文件夹: %s" % os.path.basename(path))
            _log(self, u"检查拖拽文件夹是否为空失败: %s, error: %s" % (path, error))
            return True

    def _buildDroppedPathsContext(self, paths):
        """把拖进来的东西分成三堆：能直接开的 LS、能当项目开的文件夹、能上传的程序。"""
        paths = self._dedupePaths(list(paths or []))
        open_files = []
        open_folders = []
        for path in paths:
            if os.path.isdir(path):
                if self._isDirectoryEmpty(path):
                    _toast(self, u"空文件夹 · %s 是空文件夹，无法打开或上传。"
                           % os.path.basename(path))
                    continue
                open_folders.append(path)
            elif os.path.isfile(path):
                if os.path.splitext(path)[1].lower() in OPEN_SUFFIXES:
                    open_files.append(path)
        upload_files = transfer.collect_program_files(paths) if paths else []
        can_open = bool(open_files or open_folders)
        if not can_open and not upload_files:
            _toast(self, u"未找到程序文件 · 拖拽内容中没有可打开的 LS 文件，"
                         u"也没有可上传的 TP/LS/PC 程序文件。")
        return {"paths": paths, "open_files": open_files,
                "open_project_folders": open_folders,
                "upload_files": upload_files, "can_open": can_open,
                "counts": {"files": sum(1 for p in paths
                                        if os.path.isfile(p)),
                           "folders": len(open_folders)}}

    # ---------------------------------------------------------------- 两条出路
    def _openBatchUploadWithFiles(self, context):
        """进批量上传：把程序文件先塞进那张表里，人还能再挑。"""
        files = list(context.get("upload_files") or [])
        if not files:
            _toast(self, u"未找到程序文件 · 拖拽内容中未找到可上传的 TP/LS/PC 程序文件。")
            return False
        device = getattr(self, "current_device", None)
        if device is None:
            _toast(self, u"未连接设备 · 请先连接机器人后再使用批量上传功能。")
            return False
        import uploaddlg                                    # 与菜单同一把窗
        dialog = uploaddlg.BatchUploadDialog(device, self)
        dialog.setFiles(files)
        done = {"ok": False}

        def _mark(*_args):
            done["ok"] = True
            after = getattr(self, "_after_batch_upload", None)
            if callable(after):
                after()

        signal = getattr(dialog, "uploadFinished", None)
        if signal is not None:
            signal.connect(_mark)
        try:
            import theme
            dialog.setStyleSheet(theme.stylesheet(bool(getattr(self, "dark", True))))
        except Exception:                                # noqa: BLE001
            pass
        dialog.exec_()
        if not done["ok"]:
            _toast(self, u"已取消上传 · 已关闭批量上传程序，未执行上传。")
            return False
        self._askSyncPrograms()
        return True

    def _askSyncPrograms(self):
        """原文那句「同步建议」：批量上传完，问一句要不要立刻拉一遍程序表。"""
        box = QMessageBox(self)
        box.setWindowTitle(u"同步建议")
        box.setText(u"批量上传已完成，建议立即执行一次全量同步，"
                    u"以获取机器人端的最新程序状态。")
        now = box.addButton(u"立即同步", QMessageBox.AcceptRole)
        box.addButton(u"稍后", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is now:
            run = getattr(self, "sync_programs", None)
            if callable(run):
                run()

    def _askDroppedPathsAction(self, context):
        """两条路都通的时候问一句；只有一条就自己走。"""
        if context["can_open"] and context["upload_files"]:
            dialog = DroppedPathsActionDialog(
                _describeDroppedPaths(context.get("counts", {})),
                context["can_open"], self)
            action = dialog.exec_()
            if action is None:
                _toast(self, u"已取消 · 已取消处理拖拽内容。")
            return action
        if context["can_open"]:
            return "open"
        if context["upload_files"]:
            return "upload"
        _toast(self, u"已取消 · 已取消处理拖拽内容。")
        return None

    def _openDroppedPathsAsLocal(self, context):
        """当本地项目 / 本地文件打开。文件夹走「打开本地文件夹」那条路。"""
        folders = list(context.get("open_project_folders") or [])
        files = list(context.get("open_files") or [])
        opened_files = 0
        opened_folders = 0
        failures = []
        open_folder = getattr(self, "open_folder", None)
        for folder in folders:
            try:
                if not callable(open_folder):
                    raise RuntimeError(u"没有打开文件夹的入口")
                open_folder(folder)
                opened_folders += 1
            except Exception as error:                   # noqa: BLE001
                failures.append(os.path.basename(folder))
                _log(self, u"拖拽打开本地文件失败: %s, error: %s" % (folder, error))
        for path in files:
            try:
                self._open_local_program(path)
                opened_files += 1
            except Exception as error:                   # noqa: BLE001
                failures.append(os.path.basename(path))
                _log(self, u"拖拽打开本地文件失败: %s, error: %s" % (path, error))
        if not opened_files and not opened_folders:
            _toast(self, u"未打开内容 · 拖拽内容中没有可打开的本地文件或有效项目。")
            return False
        parts = []
        if opened_files:
            parts.append(u"%d 个本地文件" % opened_files)
        if opened_folders:
            parts.append(u"%d 个本地项目" % opened_folders)
        _toast(self, u"打开成功 · 已打开 %s。" % u"、".join(parts))
        if failures:
            _toast(self, u"打开失败 · %s" % u"、".join(failures))
        return True

    def _open_local_program(self, path):
        """读一个本地程序文件，开成编辑器里的一页。"""
        import lsfile
        text = _read_text(path)
        document = lsfile.Document(os.path.basename(path), text,
                                   group=u"LOCAL: %s" % os.path.dirname(path),
                                   path=path)
        area = (getattr(self, "editor_area", None)
                or getattr(self, "editorArea", None))
        if area is None:
            raise RuntimeError(u"没有编辑器工作区")
        area.open_document(document)
        return document

    # ---------------------------------------------------------------- 入口
    def _handleDroppedPaths(self, paths):
        """拖拽的统一入口：先分堆，再决定开还是传。"""
        context = self._buildDroppedPathsContext(paths)
        if not context["can_open"] and not context["upload_files"]:
            return False
        action = self._askDroppedPathsAction(context)
        if action == "open":
            return self._openDroppedPathsAsLocal(context)
        if action == "upload":
            return self._openBatchUploadWithFiles(context)
        return False

    def handleDroppedPaths(self, paths):
        """编辑器那边叫这个名字（原文的 eventFilter 也认这一条）。"""
        return self._handleDroppedPaths(paths)

    # ---------------------------------------------------------------- Qt 事件
    def dragEnterEvent(self, event):
        if self._extractFilePaths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = self._extractFilePaths(event)
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self._handleDroppedPaths(paths)

    def eventFilter(self, watched, event):
        """原文装在编辑器上的那只过滤器：拦住 file:// 别让它变成正文。"""
        kind = event.type()
        if kind in (event.DragEnter, event.Drop):
            mime = event.mimeData()
            if mime is not None and mime.hasUrls():
                event.acceptProposedAction()
                if kind == event.Drop:
                    self._handleDroppedPaths(self._extractFilePaths(event))
                return True
        return False


def _read_text(path):
    """先按 UTF-8 读，不行再按 GB18030（原文那个自动认编码的读法）。"""
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


__all__ = ["DroppedPathsMixin", "DroppedPathsActionDialog", "OPEN_SUFFIXES"]
