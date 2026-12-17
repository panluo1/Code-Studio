# -*- coding: utf-8 -*-
"""调用位置面板。<b>同一个原文模块的两半：</b>

原文 app/ui/components/program_call_panel.py 就是一块结果区（19,631 字节 / 18 个代码对象），
三个信号 `closeRequested` / `refreshRequested(object)` / `resultActivated(object)`：

    __init__           第 6 行   标题 + 停止/刷新/关闭三个小按钮，四行小字（程序名 / 注释 /
                                范围 / 快照），一条细进度条，一棵两列的树
    begin              第 13 行  接一次查询：清树、摆目标、连 worker 的三个信号
    current            第 125 行 （闭包）这次查询还在不在
    finished           第 555 行 收尾：`N 个程序 · M 处调用` / 已停止 / N 项读取失败 / 未找到
    _showSnapshot      第 203 行 快照那行小字：`程序快照：月-日 时:分:秒 · 刷新可更新`
    _progress          第 224 行 `正在检查 i / n 个程序 · 已找到 m 处调用`
    _addResult         第 251 行 一个程序一条顶层项，每个出现位置一条子项
    _activate          第 340 行 点/双击一条 → resultActivated
    _close             第 513 行 关闭 → closeRequested
    stop               第 518 行 停止：叫 worker 停，按钮与进度条收起
    invalidate         第 759 行 把结果区标成作废（树清空、状态改一句话）
    invalidateRemote   第 789 行 只有远程查询、且还是那份快照时才作废

**下面这个 `ProgramCallPanel` 就是它**，第 96 轮照原文重写，主窗现在用的就是它。

文件末尾那个 `ProgramCallersPanel` 是第 58 轮的小号弹窗（旧套件还在用，也按「绝不删既有
文件」留着），它对外的名字、`EMPTY_TEXT`、`set_busy` / `set_results` 一行没动。
"""

import os
import time

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel,
                             QListWidget, QListWidgetItem, QPushButton,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

from qfluentwidgets import (CaptionLabel, FluentIcon, ProgressBar,
                            StrongBodyLabel, TransparentToolButton, TreeWidget,
                            getFont, isDarkTheme, qconfig)

import icons
import programcalls

# ------------------------------------------------- 第 58 轮那个小弹窗还在用的几个词
PANEL_TITLE = "调用位置"
REFRESH_TEXT = "重新查找"
CLOSE_TEXT = "关闭"
EMPTY_TEXT = "没有找到调用这个程序的地方。"
BUSY_TEXT = "正在查找…"

# --------------------------------------------------------------- 原文里的那些话
HINT_TEXT = (u"查找明确的 CALL / RUN 调用。\n"
             u"不推断动态目标、宏调用或 PC 程序内部调用。\n"
             u"远程查询使用本次连接的程序快照，刷新可重新读取机器人正文。")
STOP_TOOLTIP = u"停止查找"
REFRESH_TOOLTIP = u"重新读取程序并查找调用位置"
REFRESH_ACCESSIBLE = u"重新查找调用位置"
CLOSE_TOOLTIP = u"关闭"
SNAPSHOT_HINT = (u"复用本次连接中已读取的程序内容。\n"
                 u"示教器或其他电脑修改程序后，请点击刷新重新读取。")

TEXT_NAME = u"程序名："
TEXT_COMMENT = u"注释："
TEXT_NO_COMMENT = u"无注释"
TEXT_QUERYING = u"正在查询快照…"
TEXT_LISTING = u"正在获取程序列表…"
TEXT_READING = u"正在读取机器人程序，完成后保留查询快照"
TEXT_SNAPSHOT = u"程序快照："
TEXT_REFRESHABLE = u" · 刷新可更新"
TEXT_STAMP = u"%m-%d %H:%M:%S"

TEXT_PROGRESS = u"正在检查 %d / %d 个程序 · 已找到 %d 处调用"
TEXT_PROGRAMS = u" 个程序 · "
TEXT_CALLS = u" 处调用"
TEXT_STOPPED = u"已停止"
TEXT_FAILED_ITEMS = u" 项读取失败"
TEXT_INCOMPLETE = u"查找未完成（%s），当前找到 %d 处调用"
TEXT_EMPTY = u"未找到直接调用位置"
TEXT_NO_FULL_SNAPSHOT = u"未保留完整快照，刷新将重新读取"

INVALID_REMOTE = u"程序快照已失效"
DEFAULT_INVALID = u"设备连接已变化，请重新查找。"


def _code_icon():
    """原文那一列的小图标是 AppIcon.CODE；复刻的 icons.py 里还没有它，退回 FIF.CODE。

    qfluentwidgets 的图标对象不是 QIcon，要 `.icon()` 转一下才能塞进 QTreeWidgetItem。
    """
    glyph = getattr(icons.AppIcon, "CODE", FluentIcon.CODE)
    return glyph.icon() if hasattr(glyph, "icon") else glyph


def _secondary_color():
    """次要文字的颜色（明暗主题各一档灰）。"""
    from PyQt5.QtGui import QColor
    return QColor(150, 150, 150) if isDarkTheme() else QColor(110, 110, 110)


class ProgramCallPanel(QWidget):
    """原文的 ProgramCallPanel：塞在左窗格里的结果区，不是弹窗。"""

    closeRequested = pyqtSignal()
    refreshRequested = pyqtSignal(object)
    resultActivated = pyqtSignal(object)

    # 能不能点「刷新」由主窗说了算：只有远程查询留着快照才许刷新。
    can_refresh = False

    def __init__(self, parent=None):
        super(ProgramCallPanel, self).__init__(parent)
        self.setObjectName(u"ProgramCallPanel")
        self.request = {}
        self.worker = None
        self.files = {}
        self.count = 0
        self.remoteSnapshot = None

        column = QVBoxLayout(self)
        column.setContentsMargins(10, 8, 10, 8)
        column.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(2)
        self.titleLabel = CaptionLabel(u"调用位置", self)
        self.titleLabel.setToolTip(HINT_TEXT)
        head.addWidget(self.titleLabel)
        head.addStretch(1)

        self.stopButton = TransparentToolButton(icons.AppIcon.STOP, self)
        self.stopButton.setAccessibleName(STOP_TOOLTIP)
        self.stopButton.clicked.connect(self.stop)
        self.refreshButton = TransparentToolButton(FluentIcon.SYNC, self)
        self.refreshButton.setToolTip(REFRESH_TOOLTIP)
        self.refreshButton.setAccessibleName(REFRESH_ACCESSIBLE)
        self.refreshButton.clicked.connect(
            lambda: self.refreshRequested.emit(dict(self.request)))
        self.closeButton = TransparentToolButton(FluentIcon.CLOSE, self)
        self.closeButton.setToolTip(CLOSE_TOOLTIP)
        self.closeButton.clicked.connect(self._close)
        for button in (self.stopButton, self.refreshButton, self.closeButton):
            button.setFixedSize(QSize(24, 24))
            button.setIconSize(QSize(14, 14))
            head.addWidget(button)
        column.addLayout(head)

        self.targetLabel = StrongBodyLabel(u"", self)
        self.targetLabel.setTextFormat(Qt.PlainText)
        self.targetLabel.setWordWrap(True)
        column.addWidget(self.targetLabel)

        self.commentLabel = CaptionLabel(u"", self)
        self.commentLabel.setTextFormat(Qt.PlainText)
        self.commentLabel.setWordWrap(True)
        column.addWidget(self.commentLabel)

        self.scopeLabel = CaptionLabel(u"", self)
        self.scopeLabel.setTextFormat(Qt.PlainText)
        self.scopeLabel.setWordWrap(True)
        column.addWidget(self.scopeLabel)

        self.snapshotLabel = CaptionLabel(u"", self)
        self.snapshotLabel.setTextFormat(Qt.PlainText)
        self.snapshotLabel.setWordWrap(True)
        self.snapshotLabel.setToolTip(SNAPSHOT_HINT)
        column.addWidget(self.snapshotLabel)

        self.statusLabel = CaptionLabel(u"", self)
        self.statusLabel.setTextFormat(Qt.PlainText)
        self.statusLabel.setWordWrap(True)
        self.statusLabel.setTextColor(_secondary_color(), _secondary_color())
        column.addWidget(self.statusLabel)

        self.progressBar = ProgressBar(self)
        self.progressBar.setFixedHeight(3)
        self.progressBar.setRange(0, 0)
        column.addWidget(self.progressBar)

        self.treeWidget = TreeWidget(self)
        self.treeWidget.setColumnCount(2)
        self.treeWidget.setHeaderHidden(True)
        self.treeWidget.header().setStretchLastSection(False)
        self.treeWidget.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.treeWidget.header().setSectionResizeMode(1, QHeaderView.Interactive)
        self.treeWidget.setColumnWidth(1, 64)
        self.treeWidget.setIndentation(12)
        self.treeWidget.setUniformRowHeights(True)
        self.treeWidget.setWordWrap(True)
        self.treeWidget.setTextElideMode(Qt.ElideRight)
        self.treeWidget.itemClicked.connect(self._activate)
        self.treeWidget.itemActivated.connect(self._activate)
        column.addWidget(self.treeWidget, 1)

        self.set_idle()
        qconfig.themeChangedFinished.connect(self._updateResultColors)

    # ------------------------------------------------------------------ 状态
    def set_idle(self):
        """还没查过的时候：只留关闭按钮，进度条与状态都空着。"""
        self.progressBar.hide()
        self.stopButton.hide()
        self.refreshButton.setEnabled(False)

    def requestRoute(self):
        """原文那个 `request` dict 的只读取用（刷新按钮靠它重跑同一次查询）。"""
        return dict(self.request)

    # -------------------------------------------------------------- begin()
    def begin(self, request, worker):
        """接一次新查询：清树、摆目标、连 worker 的三个信号。"""
        self.stop()
        self.request = dict(request or {})
        self.worker = worker
        self.files = {}
        self.count = 0
        self.treeWidget.clear()
        self.treeWidget.setEnabled(True)

        target = self.request.get("target") or u""
        self.targetLabel.setText(TEXT_NAME + str(target))
        self.targetLabel.setToolTip(str(self.request.get("path")
                                        or self.request.get("filename") or target))
        comment = str(self.request.get("comment") or u"").strip() or TEXT_NO_COMMENT
        self.commentLabel.setText(TEXT_COMMENT + comment)
        self.scopeLabel.setText(str(self.request.get("scope") or u""))
        self.scopeLabel.setToolTip(str(self.request.get("scope_detail") or u""))

        uses_snapshot = bool(self.request.get("uses_snapshot"))
        self.can_refresh = uses_snapshot
        self.snapshotLabel.setVisible(True)
        self._showSnapshot(self.request.get("snapshot") if uses_snapshot else None)
        self.statusLabel.setText(TEXT_QUERYING if uses_snapshot else TEXT_LISTING)
        self.stopButton.show()
        self.refreshButton.setEnabled(False)
        self.progressBar.setRange(0, 0)
        self.progressBar.show()

        def current():
            """这次查询还算不算数：面板没被下一次查询接手、设备也没换。"""
            return (self.worker is worker
                    and self.request.get("device") == request.get("device"))

        def finished():
            if not current():
                return
            self.progressBar.hide()
            self.stopButton.hide()
            self.refreshButton.setEnabled(bool(self.can_refresh))
            total = len(self.files)
            text = u"%d%s%d%s" % (total, TEXT_PROGRAMS, self.count, TEXT_CALLS)
            if worker.cancelled:
                text += u" · " + TEXT_STOPPED
            if worker.errors:
                text += u" · %d%s" % (len(worker.errors), TEXT_FAILED_ITEMS)
                text = TEXT_INCOMPLETE % (u"、".join(str(item) for item in worker.errors),
                                          self.count)
            elif not self.count:
                text = TEXT_EMPTY
            self.statusLabel.setText(text)
            snapshot = getattr(worker, "remoteSnapshot", None)
            self.remoteSnapshot = snapshot
            if uses_snapshot:
                self._showSnapshot(snapshot)
                if not snapshot:
                    self.snapshotLabel.setToolTip(TEXT_NO_FULL_SNAPSHOT)

        worker.resultFound.connect(self._addResult)
        worker.progressChanged.connect(self._progress)
        worker.finished.connect(finished)

    # --------------------------------------------------------------- 快照那行
    def _showSnapshot(self, snapshot):
        if not snapshot:
            self.snapshotLabel.setText(TEXT_READING)
            self.snapshotLabel.setToolTip(SNAPSHOT_HINT)
            return
        stamp = snapshot.get("captured_at") if isinstance(snapshot, dict) else None
        shown = u""
        if stamp:
            try:
                shown = time.strftime(TEXT_STAMP, time.localtime(float(stamp)))
            except (TypeError, ValueError):
                shown = str(stamp)
        self.snapshotLabel.setText(TEXT_SNAPSHOT + shown + TEXT_REFRESHABLE)
        self.snapshotLabel.setToolTip(SNAPSHOT_HINT)

    # --------------------------------------------------------------- 进度
    def _progress(self, done, total, found):
        self.progressBar.setRange(0, max(1, int(total or 0)))
        self.progressBar.setValue(int(done or 0))
        self.statusLabel.setText(TEXT_PROGRESS % (int(done or 0), int(total or 0),
                                                  int(found or 0)))

    # --------------------------------------------------------------- 结果
    def _addResult(self, hit):
        if not isinstance(hit, dict):
            return
        _signature, pairs = programcalls.normalize_result(hit.get("occurrences") or [])
        occurrences = [{"line": line, "text": text}
                       for line, text in sorted(pairs.items())]
        if not occurrences:
            text_only = hit.get("text") or []
            occurrences = [{"line": 0, "text": str(item)} for item in text_only]
        path = str(hit.get("path") or u"")
        root = str(hit.get("root") or u"")
        shown_path = path
        if path and root:
            try:
                shown_path = os.path.relpath(path, root)
            except ValueError:                                   # 跨盘符
                shown_path = path
        comment = str(hit.get("comment") or u"").strip() or TEXT_NO_COMMENT
        label = (TEXT_NAME + str(hit.get("filename") or u"") + u"\n"
                 + TEXT_COMMENT + comment + u"\n" + shown_path)

        item = QTreeWidgetItem(self.treeWidget)
        item.setFont(0, getFont(14))
        item.setForeground(0, _secondary_color())
        item.setIcon(0, _code_icon())
        item.setText(0, str(hit.get("filename") or u""))
        item.setToolTip(0, label)
        item.setText(1, u"%d%s" % (len(occurrences), TEXT_CALLS))
        item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
        item.setData(0, Qt.UserRole, {key: value for key, value in hit.items()
                                      if key != "occurrences"})
        for occurrence in occurrences:
            child = QTreeWidgetItem(item)
            child.setFont(0, getFont(12))
            # 原文这里就是 `str(...)`，左列是行号本身，右列直接给那一行的代码
            child.setText(0, str(occurrence.get("line") or 0))
            child.setForeground(0, _secondary_color())
            child.setText(1, str(occurrence.get("text") or u""))
            child.setForeground(1, _secondary_color())
            child.setData(0, Qt.UserRole, dict(occurrence))
        item.setExpanded(True)
        self.treeWidget.addTopLevelItem(item)
        self.count += len(occurrences)

    def _activate(self, item, column=0):
        """点一条（或双击）→ resultActivated：把这次的 route 和这一条的细节一起发出去。"""
        data = item.data(0, Qt.UserRole) if item is not None else None
        if not isinstance(data, dict):
            return
        payload = dict(self.request)
        payload.update(data)
        payload["request"] = dict(self.request)
        self.resultActivated.emit(payload)

    def _updateResultColors(self):
        for index in range(self.treeWidget.topLevelItemCount()):
            item = self.treeWidget.topLevelItem(index)
            item.setForeground(0, _secondary_color())
            for child_index in range(item.childCount()):
                item.child(child_index).setForeground(1, _secondary_color())

    # --------------------------------------------------------------- 交互
    def _close(self):
        self.closeRequested.emit()

    def stop(self):
        if self.worker is not None:
            self.worker.stop()
        self.stopButton.hide()
        self.progressBar.hide()

    # --------------------------------------------------------------- 作废
    def invalidate(self, message=DEFAULT_INVALID, can_refresh=False):
        self.stop()
        self.request = {}
        self.worker = None
        self.files = {}
        self.count = 0
        self.treeWidget.clear()
        self.treeWidget.setEnabled(False)
        self.statusLabel.setText(message)
        self.statusLabel.setToolTip(message)
        self.can_refresh = bool(can_refresh)
        self.refreshButton.setEnabled(bool(can_refresh))

    def invalidateRemote(self, message=INVALID_REMOTE, can_refresh=False):
        """只有远程查询（记了设备指纹）才有「快照作废」这回事。

        作废之后 route 还留着：那台设备没换，点「刷新」就能按同一次查询重跑。
        """
        wanted = self.request.get("device") if isinstance(self.request, dict) else None
        if not wanted:
            return False
        kept = dict(self.request)
        self.invalidate(message, can_refresh=can_refresh)
        self.request = kept
        return True


class ProgramCallersPanel(QDialog):
    """调用位置的结果窗（第 58 轮的小号版；原文 ProgramCallPanel 的三个信号同名）。"""

    close_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    result_activated = pyqtSignal(str, int)      # 程序名、行号

    def __init__(self, parent=None):
        super(ProgramCallersPanel, self).__init__(parent)
        self.setWindowTitle(PANEL_TITLE)
        self.setMinimumSize(520, 320)
        self.hits = []
        self.headline = QLabel("")
        self.headline.setWordWrap(True)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._activate)
        self.refresh_button = QPushButton(REFRESH_TEXT)
        self.refresh_button.clicked.connect(self.refresh_requested.emit)
        self.close_button = QPushButton(CLOSE_TEXT)
        self.close_button.clicked.connect(self._close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.headline)
        layout.addWidget(self.list, 1)
        layout.addLayout(buttons)

    # ------------------------------------------------------------- 内容
    def set_busy(self, target):
        self.headline.setText("%s：%s" % (BUSY_TEXT, target))
        self.list.clear()

    def set_results(self, target, hits, scope_text=""):
        """把结果铺进列表：一条一行「程序 · 第 N 行 · 语句」，并报扫描范围。"""
        self.hits = list(hits or [])
        if scope_text:
            self.headline.setText("%s 的调用位置：共 %d 处（%s）"
                                  % (target, len(self.hits), scope_text))
        else:
            self.headline.setText("%s 的调用位置：共 %d 处" % (target, len(self.hits)))
        self.list.clear()
        if not self.hits:
            item = QListWidgetItem(EMPTY_TEXT)
            item.setFlags(Qt.NoItemFlags)
            self.list.addItem(item)
            return
        for hit in self.hits:
            label = "%s　　第 %d 行　　%s" % (hit["program"], hit["line"], hit["text"])
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, (hit["program"], hit["line"]))
            self.list.addItem(item)
        self.list.setCurrentRow(0)

    # ------------------------------------------------------------- 交互
    def _activate(self, item):
        payload = item.data(Qt.UserRole) if item is not None else None
        if payload:
            self.result_activated.emit(payload[0], payload[1])

    def _close(self):
        self.close_requested.emit()
        self.hide()
