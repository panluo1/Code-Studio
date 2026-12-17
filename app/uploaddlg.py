"""The two dialogs the original shows around an upload.

Both were rebuilt from the original's own modules inside `LS Code.exe`:

    app/ui/upload_conflict_dialog.py       file offset 0x2A8493   3,107 bytes
    app/ui/batch_upload_dialog.py          file offset 0x1F7019  14,532 bytes

Their titles, sentences, button words, the three same-name policies, the four
table columns, the progress bar and every status word are the original's.
MECHANICS.md §13 lists them with the line numbers they were read from.
"""

import os

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QButtonGroup, QDialog, QFileDialog,
                             QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                             QProgressBar, QPushButton, QRadioButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout)

import transfer

# app/ui/upload_conflict_dialog.py — the three answers
DECISION_VIEW = "view"        # 查看差异
DECISION_FORCE = "force"      # 仍然覆盖
DECISION_CANCEL = "cancel"    # 取消上传


def _caption(text):
    label = QLabel(text)
    label.setObjectName("Dim")
    label.setWordWrap(True)
    return label


class UploadConflictDialog(QDialog):
    """`UploadConflictDialog` — 检测到程序冲突, 580 px wide."""

    WIDTH = 580

    def __init__(self, name, details="", parent=None):
        super(UploadConflictDialog, self).__init__(parent)
        self.name = name
        self.decision = DECISION_CANCEL
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumWidth(self.WIDTH)
        self._drag_origin = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QFrame()
        body.setObjectName("DialogBody")
        outer.addWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(16, 16, 16, 14)
        column.setSpacing(12)

        title = QLabel("检测到程序冲突")
        title.setObjectName("DialogTitle")
        column.addWidget(title)

        lead = QLabel("机器人端的 %s 在本次编辑期间已发生变化。" % name)
        lead.setWordWrap(True)
        column.addWidget(lead)
        column.addWidget(_caption(
            "继续上传会使用编辑器中的待上传版本覆盖机器人当前版本，"
            "可能丢失机器人端新增的内容。"))
        if details:
            column.addWidget(_caption("检测到的变化："))
            column.addWidget(_caption(details))

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.viewButton = QPushButton("查看差异")
        self.viewButton.setObjectName("Ghost")
        self.viewButton.clicked.connect(lambda: self._finish(DECISION_VIEW))
        footer.addWidget(self.viewButton)
        self.forceUploadButton = QPushButton("仍然覆盖")
        self.forceUploadButton.setObjectName("Danger")
        self.forceUploadButton.clicked.connect(lambda: self._finish(DECISION_FORCE))
        footer.addWidget(self.forceUploadButton)
        self.cancelActionButton = QPushButton("取消上传")
        self.cancelActionButton.setObjectName("Ghost")
        self.cancelActionButton.clicked.connect(lambda: self._finish(DECISION_CANCEL))
        footer.addWidget(self.cancelActionButton)
        column.addLayout(footer)

    def _finish(self, decision):
        self.decision = decision
        if decision == DECISION_FORCE:
            self.accept()
        else:
            self.reject()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPos() - self.frameGeometry().topLeft()
        super(UploadConflictDialog, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_origin)
        super(UploadConflictDialog, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_origin = None
        super(UploadConflictDialog, self).mouseReleaseEvent(event)


class BatchUploadDialog(QDialog):
    """`BatchUploadDialog` — 批量上传程序; 650 x 300, four columns, three policies."""

    WIDTH = 650
    HEIGHT = 300
    COLUMNS = ("文件名", "大小", "进度", "状态")
    NO_DEVICE = "错误：未连接到机器人设备！"

    uploadFinished = pyqtSignal()

    def __init__(self, device=None, parent=None):
        super(BatchUploadDialog, self).__init__(parent)
        self.device = device
        self.files = []
        self.worker = None
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setAcceptDrops(True)      # batch_upload_dialog.py:417 dragEnterEvent
        self._drag_origin = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QFrame()
        body.setObjectName("DialogBody")
        outer.addWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("批量上传程序")
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.closeButton = QPushButton("✕")
        self.closeButton.setObjectName("IconButton")
        self.closeButton.setToolTip("关闭")
        self.closeButton.setFixedSize(26, 26)
        self.closeButton.clicked.connect(self.close)
        head.addWidget(self.closeButton)
        column.addLayout(head)

        self.descLabel = QLabel("选择本地程序文件 (TP/LS/PC) 批量上传到机器人控制器。")
        self.descLabel.setObjectName("Dim")
        column.addWidget(self.descLabel)

        policy = QHBoxLayout()
        policy.setSpacing(8)
        policy.addWidget(QLabel("遇到同名文件："))
        self.policyGroup = QButtonGroup(self)
        self.rbSkip = QRadioButton("跳过上传")
        self.rbAsk = QRadioButton("弹窗确认")
        self.rbOverwrite = QRadioButton("直接覆盖")
        self.rbSkip.setChecked(True)
        for button in (self.rbSkip, self.rbAsk, self.rbOverwrite):
            self.policyGroup.addButton(button)
            policy.addWidget(button)
        policy.addStretch(1)
        column.addLayout(policy)

        pick = QHBoxLayout()
        pick.setSpacing(8)
        self.selectFileBtn = QPushButton("📁 选择文件")
        self.selectFileBtn.setObjectName("Ghost")
        self.selectFileBtn.clicked.connect(self.selectFiles)
        pick.addWidget(self.selectFileBtn)
        self.fileCountLabel = QLabel("未选择文件")
        self.fileCountLabel.setObjectName("Faint")
        pick.addWidget(self.fileCountLabel)
        pick.addStretch(1)
        column.addLayout(pick)

        self.fileTable = QTableWidget(0, len(self.COLUMNS))
        self.fileTable.setHorizontalHeaderLabels(list(self.COLUMNS))
        self.fileTable.verticalHeader().setVisible(False)
        self.fileTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.fileTable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.fileTable.setSelectionMode(QAbstractItemView.NoSelection)
        self.fileTable.setShowGrid(False)
        self.fileTable.horizontalHeader().setStretchLastSection(True)
        self.fileTable.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column_index in (1, 2, 3):
            self.fileTable.horizontalHeader().setSectionResizeMode(
                column_index, QHeaderView.Interactive)
        column.addWidget(self.fileTable, 1)

        self.progressBar = QProgressBar()
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(0)
        self.progressBar.setFixedHeight(6)
        self.progressBar.setTextVisible(False)
        self.progressBar.setVisible(False)
        column.addWidget(self.progressBar)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.yesButton = QPushButton("开始上传")
        self.yesButton.setObjectName("Primary")
        self.yesButton.setEnabled(False)
        self.yesButton.clicked.connect(self.onPrimaryClicked)
        footer.addWidget(self.yesButton)
        self.cancelButton = QPushButton("关闭")
        self.cancelButton.setObjectName("Ghost")
        self.cancelButton.clicked.connect(self.close)
        footer.addWidget(self.cancelButton)
        column.addLayout(footer)

    # -- files ------------------------------------------------------------
    def get_policy(self):
        if self.rbAsk.isChecked():
            return transfer.POLICY_ASK
        if self.rbOverwrite.isChecked():
            return transfer.POLICY_OVERWRITE
        return transfer.POLICY_SKIP

    policy = get_policy

    def dragEnterEvent(self, event):
        """Files can be dragged onto the dialog, as in the original."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super(BatchUploadDialog, self).dragEnterEvent(event)

    def dropEvent(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls()
                 if url.toLocalFile()]
        if paths:
            self.setFiles(paths)
            event.acceptProposedAction()
        else:
            super(BatchUploadDialog, self).dropEvent(event)

    def selectFiles(self):
        paths, _filter = QFileDialog.getOpenFileNames(
            self, "选择程序文件", "",
            "程序文件 (*.tp *.ls *.pc);;所有文件 (*.*)")
        self.setFiles(paths)

    def setFiles(self, paths):
        self.files = transfer.collect_program_files(paths or [])
        self.fileTable.setRowCount(len(self.files))
        for row, path in enumerate(self.files):
            name = os.path.basename(path)
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            self.fileTable.setItem(row, 0, QTableWidgetItem(name))
            self.fileTable.setItem(row, 1, QTableWidgetItem("%.1f KB" % (size / 1024.0)))
            self.fileTable.setItem(row, 2, QTableWidgetItem("-"))
            self.fileTable.setItem(row, 3, QTableWidgetItem(transfer.STATUS_WAITING))
        if self.files:
            self.fileCountLabel.setText("已选择 %d 个文件" % len(self.files))
        else:
            self.fileCountLabel.setText("未选择文件")
        self.yesButton.setEnabled(bool(self.files) and self.worker is None)

    def updateFileStatus(self, row, text):
        item = QTableWidgetItem(text)
        self.fileTable.setItem(row, 3, item)

    def updateFileProgress(self, row, percent):
        self.fileTable.setItem(row, 2, QTableWidgetItem("%d%%" % percent))

    def updateProgress(self, value):
        self.progressBar.setValue(int(value))

    # -- running ----------------------------------------------------------
    def onPrimaryClicked(self):
        if self.worker is not None:
            self.stopUpload()
            return
        self.startUpload()

    def startUpload(self):
        if self.device is None:
            self.descLabel.setText(self.NO_DEVICE)
            return
        if not self.files:
            return
        items = [{"name": os.path.basename(path), "path": path} for path in self.files]
        self.descLabel.setText("上传中...")
        self.selectFileBtn.setEnabled(False)
        for button in (self.rbSkip, self.rbAsk, self.rbOverwrite):
            button.setEnabled(False)
        self.cancelButton.setEnabled(False)
        self.yesButton.setText("停止")
        self.yesButton.setObjectName("Danger")
        self.yesButton.setEnabled(True)
        self.yesButton.style().unpolish(self.yesButton)
        self.yesButton.style().polish(self.yesButton)
        self.progressBar.setVisible(True)
        self.progressBar.setValue(0)
        for row in range(self.fileTable.rowCount()):
            self.updateFileStatus(row, transfer.STATUS_WAITING)
            self.fileTable.setItem(row, 2, QTableWidgetItem("-"))

        worker = transfer.BatchUploadWorker(self.device, items, self.get_policy(), self)
        worker.progress.connect(self.updateProgress)
        worker.file_status.connect(self.updateFileStatus)
        worker.file_progress.connect(self.updateFileProgress)
        worker.ask_overwrite.connect(self._askOverwrite)
        worker.done.connect(self._onFinished)
        self.worker = worker
        worker.start()

    def stopUpload(self):
        if self.worker is None:
            return
        self.descLabel.setText("正在停止上传，请稍候...")
        self.yesButton.setText("停止中...")
        self.yesButton.setEnabled(False)
        self.worker.stop()

    def _askOverwrite(self, row, name):
        answer = QMessageBox.question(
            self, "确认覆盖",
            "文件 '%s' 已存在于控制器中。\n是否覆盖？" % name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        self.worker.set_overwrite_decision(answer == QMessageBox.Yes)

    def _onFinished(self, success, failure, skipped, cancelled):
        worker = self.worker
        self.worker = None
        if worker is not None:
            worker.wait(1500)
        self.selectFileBtn.setEnabled(True)
        for button in (self.rbSkip, self.rbAsk, self.rbOverwrite):
            button.setEnabled(True)
        self.cancelButton.setEnabled(True)
        self.yesButton.setText("重新上传")
        self.yesButton.setObjectName("Primary")
        self.yesButton.style().unpolish(self.yesButton)
        self.yesButton.style().polish(self.yesButton)
        self.yesButton.setEnabled(bool(self.files))
        if cancelled:
            self.descLabel.setText("上传已停止。")
        elif failure:
            self.descLabel.setText("上传完成，但有 %d 个文件失败。" % failure)
        else:
            self.descLabel.setText("上传任务已完成。")
        if skipped:
            self.fileCountLabel.setText(
                "已选择 %d 个文件 · 跳过 %d · 成功 %d · 失败 %d"
                % (len(self.files), skipped, success, failure))
        self.progressBar.setValue(100 if not cancelled else self.progressBar.value())
        self.uploadFinished.emit()

    def closeEvent(self, event):
        if self.worker is not None:
            self.descLabel.setText("正在停止上传，请稍候...")
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None
        super(BatchUploadDialog, self).closeEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPos() - self.frameGeometry().topLeft()
        super(BatchUploadDialog, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_origin)
        super(BatchUploadDialog, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_origin = None
        super(BatchUploadDialog, self).mouseReleaseEvent(event)
