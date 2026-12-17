# -*- coding: utf-8 -*-
"""意见反馈弹窗（原程序 app/ui/feedback_dialog.py，模块文件偏移 0x1F0CCF）。

标题、副标题、三个字段、必填星号、邮箱正则与提示文字全部照原程序：

* 副标题「每一个建议都是我们成长的养分……你说，我在听!」，样式
  ``color: #666; margin-bottom: 10px;``
* 字段 姓名 / 联系方式 / 宝贵意见（多行），占位文字 请输入您的姓名 / 请输入您的邮箱 /
  请详细描述您的建议或遇到的问题...
* 必填星号是 ``<font color='#cf1010'>*</font>``，字段名宽 120 px
* 未填全 → 提示 / 请填写所有必填项 (*)（2000 ms）
* 邮箱不合格 → 请输入有效的邮箱地址
* 提交中按钮文字变成 提交中...
* 成功 → 提交反馈 / 提交成功 / 感谢您的宝贵意见！（2000 ms），失败 → 提交失败（3000 ms）

唯一的不同：原程序把反馈 POST 到开发者自己的 ``https://vbzm.cn/feedback``；复刻不上传
任何东西，把同一份 JSON（name / contact / feedback / source / version）写进程序目录
的 feedback 文件夹，并在窗口里明确写出来，提交成功后提示里也给出保存路径。
"""

import io
import json
import os
import re
import sys
import time, titletexts

from PyQt5.QtCore import QRegExp, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QPlainTextEdit, QPushButton, QVBoxLayout)

import config

TITLE = "意见反馈"
SUBTITLE = ("每一个建议都是我们成长的养分，我们也想听听用户对于软件使用中的建议或反馈，"
            "如果可以，请告诉我们你的心声，你说，我在听!")
SUBTITLE_STYLE = "color: #666; margin-bottom: 10px;"
NAME_LABEL = "姓名"
NAME_PLACEHOLDER = "请输入您的姓名"
CONTACT_LABEL = "联系方式"
CONTACT_PLACEHOLDER = "请输入您的邮箱"
BODY_LABEL = "宝贵意见"
BODY_PLACEHOLDER = "请详细描述您的建议或遇到的问题..."
SUBMIT_TEXT = "提交反馈"
SUBMIT_BUSY = "提交中..."
CANCEL_TEXT = "取消"
REQUIRED_MARK = "<font color='#cf1010'>*</font>"
LABEL_WIDTH = 120                            # _createInput 里 label 的固定宽
FORM_SPACING = 12                            # 表单项之间
MARGINS = (20, 12, 20, 15)                   # __init__ 的 setContentsMargins
DIALOG_WIDTH = 450                           # 弹窗宽度
EMAIL_RE = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
REQUIRED_TEXT = "请填写所有必填项 (*)"
REQUIRED_TIP = (titletexts.TITLE_INFO, REQUIRED_TEXT, "warning", 2000)
EMAIL_TEXT = "请输入有效的邮箱地址"
EMAIL_TIP = (titletexts.TITLE_INFO, EMAIL_TEXT, "warning", 2000)
SOURCE_TAG = "codestudio"
LOCAL_NOTE = ("本复刻不会把反馈上传到服务器：提交后会保存到程序目录的 feedback 文件夹，"
              "并在这里告诉你保存路径。")


def feedback_dir():
    folder = str(config.get("Feedback/SaveDir", "feedback") or "feedback")
    if not os.path.isabs(folder):
        base = os.path.dirname(os.path.abspath(
            sys.argv[0] if getattr(sys, "frozen", False) else __file__))
        folder = os.path.join(base, folder)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        pass
    return folder


class FeedbackWorker(QThread):
    """保存反馈的后台线程（原程序这里是提交反馈的网络线程）。"""

    finished_with_result = pyqtSignal(bool, str, str)

    def __init__(self, payload, parent=None):
        super().__init__(parent)
        self.payload = dict(payload)

    def run(self):
        folder = feedback_dir()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = os.path.join(folder, "feedback-%s.json" % stamp)
        temp = path + ".tmp"
        try:
            with io.open(temp, "w", encoding="utf-8") as handle:
                json.dump(self.payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(temp, path)
        except (IOError, OSError, ValueError) as error:
            self.finished_with_result.emit(False, "无法写入反馈文件：%s" % error, "")
            return
        self.finished_with_result.emit(True, "", path)


class FeedbackDialog(QDialog):
    """意见反馈弹窗。"""

    message_signal = pyqtSignal(str, str, str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(DIALOG_WIDTH)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.worker = None
        self.saved_path = ""
        self.required_missing = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(*MARGINS)
        outer.setSpacing(15)

        header = QHBoxLayout()
        title = QLabel(TITLE)
        title.setObjectName("DialogTitle")
        header.addWidget(title)
        header.addStretch(1)
        close = QPushButton("✕")
        close.setToolTip("关闭")
        close.setFixedSize(24, 24)
        close.setObjectName("DialogClose")
        close.clicked.connect(self.reject)
        header.addWidget(close)
        outer.addLayout(header)

        subtitle = QLabel(SUBTITLE)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(SUBTITLE_STYLE)
        outer.addWidget(subtitle)

        frame = QFrame()
        frame.setObjectName("DialogFrame")
        form = QVBoxLayout(frame)
        form.setContentsMargins(15, 15, 15, 15)
        form.setSpacing(FORM_SPACING)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(NAME_PLACEHOLDER)
        self.name_edit.setFixedHeight(33)
        form.addLayout(self._create_input(NAME_LABEL, self.name_edit))

        self.contact_edit = QLineEdit()
        self.contact_edit.setPlaceholderText(CONTACT_PLACEHOLDER)
        self.contact_edit.setFixedHeight(33)
        self.contact_edit.setValidator(QRegExpValidator(QRegExp(EMAIL_RE), self))
        form.addLayout(self._create_input(CONTACT_LABEL, self.contact_edit))

        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText(BODY_PLACEHOLDER)
        self.body_edit.setFixedHeight(110)
        form.addLayout(self._create_input(BODY_LABEL, self.body_edit))

        note = QLabel(LOCAL_NOTE)
        note.setWordWrap(True)
        note.setStyleSheet("color: #777; font-size: 12px;")
        form.addWidget(note)
        outer.addWidget(frame)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #cf1010;")
        outer.addWidget(self.error_label)

        footer = QHBoxLayout()
        footer.addStretch(1)
        self.cancel_button = QPushButton(CANCEL_TEXT)
        self.cancel_button.setObjectName("Ghost")
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.submit_button = QPushButton(SUBMIT_TEXT)
        self.submit_button.setObjectName("Primary")
        self.submit_button.setDefault(True)
        self.submit_button.clicked.connect(self._on_submit)
        footer.addWidget(self.submit_button)
        outer.addLayout(footer)

    # -- 布局辅助 -----------------------------------------------------
    def _create_input(self, label_text, widget):
        """创建 Label + Input 组合控件。"""
        row = QHBoxLayout()
        row.setSpacing(6)
        label = QLabel()
        label.setText("%s %s" % (label_text, REQUIRED_MARK))
        label.setFixedWidth(LABEL_WIDTH)
        label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(label)
        row.addWidget(widget, 1)
        return row

    # -- 提交内容 -----------------------------------------------------
    def payload(self):
        return {
            "name": self.name_edit.text().strip(),
            "contact": self.contact_edit.text().strip(),
            "feedback": self.body_edit.toPlainText().strip(),
            "source": SOURCE_TAG,
            "version": config.APP_VERSION,
        }

    # -- 提交处理 -----------------------------------------------------
    def _on_submit(self):
        data = self.payload()
        if not data["name"] or not data["contact"] or not data["feedback"]:
            self.required_missing = True
            self.error_label.setText(REQUIRED_TEXT)
            self.message_signal.emit(*REQUIRED_TIP)
            return
        if not re.match(EMAIL_RE, data["contact"]):
            self.required_missing = False
            self.error_label.setText(EMAIL_TEXT)
            self.message_signal.emit(*EMAIL_TIP)
            return
        self.error_label.setText("")
        self.submit_button.setEnabled(False)
        self.submit_button.setText(SUBMIT_BUSY)
        self.worker = FeedbackWorker(data, self)
        self.worker.finished_with_result.connect(self._on_finished)
        self.worker.start()

    # -- 提交完成回调 -------------------------------------------------
    def _on_finished(self, ok, message, path):
        self.submit_button.setEnabled(True)
        self.submit_button.setText(SUBMIT_TEXT)
        if ok:
            self.saved_path = path
            self.message_signal.emit("提交反馈", "提交成功",
                                     "感谢您的宝贵意见！\n\n已保存到：\n%s" % path, 2000)
            self.accept()
            return
        self.error_label.setText(message)
        self.message_signal.emit("提交失败", message, "error", 3000)

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait(3000)
        super().closeEvent(event)
