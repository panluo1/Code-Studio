# -*- coding: utf-8 -*-
"""保存格式选择对话框（照原文 `app/ui/save_format_dialog.py` 逐个字面搬过来）。

原文那一个模块 **4,214 字节 / 6 个代码对象**（CPython 3.12 的 .pyc，magic `cb 0d 0d 0a`）：

| 代码对象 | 源代码行 | 干什么 |
| --- | --- | --- |
| `<module>` | 1 | 借 `PyQt5.QtCore.Qt` 与 qfluentwidgets 的 `BodyLabel` / `CaptionLabel` / `MessageBoxBase` / `PushButton` / `SubtitleLabel` |
| `SaveFormatDialog` | 5 | 类体：docstring「选择远程程序保存格式。」＋ `FORMAT_LS` / `FORMAT_TP` / `FORMAT_ALL` 三个值 |
| `__init__` | 12 | 入参 3 个（`self` / `filename` / `parent`），局部 4 个（多一个 `button`） |
| `_chooseLs` / `_chooseTp` / `_chooseAll` | 50 / 54 / 58 | 各 70 字节：写 `selected_format` 再 `accept()` |

这里没有反汇编（约束不许用 `dis`）：上面这些行号、入参名、局部变量名与常量塔，
都是从代码对象的头与表里读出来的（`_study/tmp60/_dp94.py`，输出 `_study/tmp60/_dp94.txt`）。

原文这个框的做法很直白：借 `MessageBoxBase` 那层遮罩，把 `yesButton` / `cancelButton`
都藏起来，自己在底下那行（固定高 81 px 的 `buttonGroup`）排四个按钮，
最小宽 560，默认按钮是「保存 LS」并拿焦点；选完写 `selected_format` 再 `accept()`，
「取消」走 `reject()`，`selected_format` 一直是 `None`。
"""
from __future__ import print_function

from PyQt5.QtCore import Qt
from qfluentwidgets import (BodyLabel, CaptionLabel, MessageBoxBase, PushButton,
                            SubtitleLabel)

# 原文常量塔里的原话，摆在模块这一层方便自检与复用
TITLE = u"选择保存格式"
DESCRIPTION_PREFIX = u"请选择 "
DESCRIPTION_SUFFIX = u" 的保存格式。"
DETAIL = u"LS 保存当前编辑内容；TP 从机器人下载同名二进制程序；保存全部会将两种文件保存到同一目录。"
BUTTON_LS = u"保存 LS"
BUTTON_TP = u"保存 TP"
BUTTON_ALL = u"保存全部"
BUTTON_CANCEL = u"取消"
MIN_WIDTH = 560

FORMAT_LS = u"ls"
FORMAT_TP = u"tp"
FORMAT_ALL = u"all"
FORMATS = (FORMAT_LS, FORMAT_TP, FORMAT_ALL)


def describe(filename):
    """正文那一句：`'请选择 ' + 文件名 + ' 的保存格式。'`（原文两个常量加一个入参）。"""
    return DESCRIPTION_PREFIX + str(filename) + DESCRIPTION_SUFFIX


class SaveFormatDialog(MessageBoxBase):
    """选择远程程序保存格式。"""

    FORMAT_LS = FORMAT_LS
    FORMAT_TP = FORMAT_TP
    FORMAT_ALL = FORMAT_ALL

    def __init__(self, filename, parent=None):
        super(SaveFormatDialog, self).__init__(parent)
        self.selected_format = None

        self.titleLabel = SubtitleLabel(TITLE, self)
        self.descriptionLabel = BodyLabel(describe(filename), self)
        self.descriptionLabel.setWordWrap(True)
        self.detailLabel = CaptionLabel(DETAIL, self)
        self.detailLabel.setWordWrap(True)

        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.descriptionLabel)
        self.viewLayout.addWidget(self.detailLabel)

        # 原文把 MessageBoxBase 自带的那两个按钮藏掉，自己排一行四个
        self.yesButton.hide()
        self.cancelButton.hide()

        self.lsButton = PushButton(BUTTON_LS, self.buttonGroup)
        self.tpButton = PushButton(BUTTON_TP, self.buttonGroup)
        self.allButton = PushButton(BUTTON_ALL, self.buttonGroup)
        self.cancelChoiceButton = PushButton(BUTTON_CANCEL, self.buttonGroup)
        for button in (self.lsButton, self.tpButton, self.allButton,
                       self.cancelChoiceButton):
            button.setAutoDefault(False)
        self.lsButton.setDefault(True)

        for button in (self.lsButton, self.tpButton, self.allButton,
                       self.cancelChoiceButton):
            self.buttonLayout.addWidget(button, 1, Qt.AlignVCenter)

        self.lsButton.clicked.connect(self._chooseLs)
        self.tpButton.clicked.connect(self._chooseTp)
        self.allButton.clicked.connect(self._chooseAll)
        self.cancelChoiceButton.clicked.connect(self.reject)

        self.widget.setMinimumWidth(MIN_WIDTH)
        self.lsButton.setFocus()

    def _chooseLs(self):
        self.selected_format = self.FORMAT_LS
        self.accept()

    def _chooseTp(self):
        self.selected_format = self.FORMAT_TP
        self.accept()

    def _chooseAll(self):
        self.selected_format = self.FORMAT_ALL
        self.accept()
