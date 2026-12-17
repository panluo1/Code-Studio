# -*- coding: utf-8 -*-
"""The 新建 LS 程序 dialog, rebuilt from the original's NewFileDialog.

Everything here comes from app/ui/components/new_file_dialog.py:
NewFileDialog.__init__ (source line 11), NewFileDialog._validate (line 84) and
NewFileDialog.get_data (line 107); the default group mask is
app/core/constants.py DEFAULT_GROUP_MASK.  The original uploads the file to the
robot afterwards — this rebuild only creates it on disk, so the dialog starts
and ends in the same place but never connects.
"""

from PyQt5.QtCore import QRegExp, Qt
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout)

import theme
from lsfile import (DEFAULT_GROUP_MASK, GROUP_MASK_RE, PROGRAM_EXTENSIONS,
                    PROGRAM_NAME_RE)

TITLE = "新建 LS 程序"                       # titleLabel
CLOSE_TIP = "关闭"                           # btnClose tooltip
NAME_PLACEHOLDER = "程序名 (字母开头，自动转大写)"
COMMENT_PLACEHOLDER = "注释 (可选)"
MASK_PLACEHOLDER = "例如：1,*,*,*,*"
LABELS = ("程序名:", "注释:", "组掩码:")
CREATE_TEXT = "创建"
CANCEL_TEXT = "取消"
EXISTS_TEXT = "文件名已存在"
MIN_WIDTH = 400                              # nameEdit.setMinimumWidth(400)
MARGINS = (10, 15)                           # setContentsMargins / setSpacing


class NewProgramDialog(QDialog):
    def __init__(self, existing_files=None, parent=None):
        super().__init__(parent)
        self.existing_lower = {name.lower() for name in (existing_files or [])}
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(MIN_WIDTH)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 15, 10, 15)
        outer.setSpacing(15)

        head = QHBoxLayout()
        title = QLabel(TITLE)
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setToolTip(CLOSE_TIP)
        close.setFixedSize(24, 24)
        close.setObjectName("DialogClose")
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        frame = QFrame()
        frame.setObjectName("DialogFrame")
        columns = QVBoxLayout(frame)
        columns.setContentsMargins(10, 15, 10, 15)
        columns.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(NAME_PLACEHOLDER)
        self.name_edit.setClearButtonEnabled(True)
        self.name_edit.setValidator(QRegExpValidator(QRegExp("^%s$" % PROGRAM_NAME_RE)))
        self.comment_edit = QLineEdit()
        self.comment_edit.setPlaceholderText(COMMENT_PLACEHOLDER)
        self.comment_edit.setClearButtonEnabled(True)
        self.mask_edit = QLineEdit(DEFAULT_GROUP_MASK)
        self.mask_edit.setPlaceholderText(MASK_PLACEHOLDER)
        self.mask_edit.setValidator(QRegExpValidator(QRegExp("^%s$" % GROUP_MASK_RE)))

        for label, widget in zip(LABELS,
                                 (self.name_edit, self.comment_edit, self.mask_edit)):
            row = QHBoxLayout()
            caption = QLabel(label)
            caption.setFixedWidth(64)
            row.addWidget(caption)
            row.addWidget(widget, 1)
            columns.addLayout(row)
        outer.addWidget(frame)

        self.hint = QLabel("")
        self.hint.setObjectName("Dim")
        self.hint.setStyleSheet("color: #ff7b72;")
        outer.addWidget(self.hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton(CANCEL_TEXT)
        self.cancel_button.clicked.connect(self.reject)
        self.create_button = QPushButton(CREATE_TEXT)
        self.create_button.setDefault(True)
        self.create_button.clicked.connect(self.accept)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.create_button)
        outer.addLayout(buttons)

        self.name_edit.textChanged.connect(self._validate)
        self._validate()

    # -- NewFileDialog._validate (source line 84) --------------------------
    def _validate(self):
        name = self.name_edit.text().strip()
        valid = bool(name) and bool(self.name_edit.hasAcceptableInput())
        problem = ""
        if name and valid:
            for suffix in PROGRAM_EXTENSIONS:
                if (name + suffix).lower() in self.existing_lower or \
                        name.lower() in self.existing_lower:
                    problem = EXISTS_TEXT
                    valid = False
                    break
        self.hint.setText(problem)
        self.create_button.setEnabled(valid)
        return valid

    # -- NewFileDialog.get_data (source line 107) --------------------------
    def get_data(self):
        return (self.name_edit.text().strip().upper(),     # name is upper-cased
                self.comment_edit.text().strip(),
                self.mask_edit.text().strip() or DEFAULT_GROUP_MASK)


def dialog_style():
    colors = theme.DARK
    return (
        "QDialog { background: %(window)s; }"
        "QLabel#DialogTitle { color: %(text)s; font-size: 16px; font-weight: 600; }"
        "QFrame#DialogFrame { background: %(surface)s; border: 1px solid %(border)s;"
        " border-radius: 4px; }"
        "QPushButton#DialogClose { background: transparent; border: none;"
        " color: %(text_dim)s; }"
        "QPushButton#DialogClose:hover { background: %(hover)s; border-radius: 3px; }"
        % {"window": colors["window"], "surface": colors["surface"],
           "text": colors["text"], "text_dim": colors["text_dim"],
           "border": colors["splitter"], "hover": colors["hover"]}
    )
