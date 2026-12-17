# -*- coding: utf-8 -*-
"""帮助菜单里的两个窗口：关于、使用教程。

两个都读自原程序的 app/ui/components/toolbar.py（文件偏移 0x1EE82A，
13,549 字节）：

* ``Toolbar.showAbout``（源代码第 521 行）—— 标题 ``关于``，正文是
  ``APP_NAME + "\\n\\nFanuc 机器人程序编辑与调试工具。\\n作者: …\\n站点: …\\nEmail: …"``，
  两个按钮 ``访问主页`` / ``关闭``；点 ``访问主页`` 打开作者站点。
* ``Toolbar.showHelp``（第 536 行）—— 只做一件事：用系统浏览器打开一个网址，
  本地没有任何内容。

所以这个复刻里：

* 「关于」按原样给标题、名字和那句说明，**作者名、站点、邮箱和「访问主页」按钮
  不抄**（那是作者的品牌与服务器），只剩一个 ``关闭``。见 ``# 复刻新增``。
* 「使用教程」在原程序里就是打开外部网页，复刻不可能给出同一个网页，于是把原程序
  自己写在欢迎页里的全部操作提示做成一个本地窗口（原文逐条见 welcome.py），
  并在下面加一行说明——这一行是 ``# 复刻新增``。
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton,
                             QVBoxLayout)

import config
import theme
import welcome

ABOUT_TITLE = u"关于"
# showAbout: '\n\nFanuc 机器人程序编辑与调试工具。\n作者: …' —— 作者三行不复刻
ABOUT_DESC = u"Fanuc 机器人程序编辑与调试工具。"
ABOUT_CLOSE = u"关闭"                     # cancelButton
ABOUT_YES = u"访问主页"                   # yesButton（作者站点，不复刻）
ABOUT_MIN_WIDTH = 380                     # # 复刻新增：原程序交给 MessageBox 定尺寸
ABOUT_MARGINS = (18, 16)

TUTORIAL_TITLE = u"使用教程"
TUTORIAL_SIZE = (880, 720)                # # 复刻新增：原程序没有窗口，它开浏览器
# # 复刻新增：说明为什么这里看到的不是原程序那个网页
TUTORIAL_NOTE = (u"原软件的「使用教程」会打开一个在线网页；本站不复刻外部链接，"
                 u"所以这里列出软件自带的全部操作提示。")


def help_style(dark=True):
    colors = theme.palette(dark)
    return (
        "QDialog { background: %(window)s; }"
        "QLabel#HelpTitle { color: %(text)s; font-size: 16px; font-weight: 600; }"
        "QLabel#AboutName { color: %(text)s; font-size: 22px; font-weight: 600; }"
        "QLabel#AboutDesc { color: %(text)s; font-size: 13px; }"
        "QLabel#AboutMeta { color: %(text_faint)s; font-size: 11px; }"
        "QLabel#HelpNote { color: %(text_faint)s; font-size: 11px; }"
        "QFrame#HelpFrame { background: %(surface)s; border: 1px solid %(border)s;"
        " border-radius: 4px; }"
        "QPushButton#DialogClose { background: transparent; border: none;"
        " color: %(text_dim)s; }"
        "QPushButton#DialogClose:hover { background: %(hover)s; border-radius: 3px; }"
        % {"window": colors["window"], "surface": colors["surface"],
           "text": colors["text"], "text_dim": colors["text_dim"],
           "text_faint": colors["text_faint"], "border": colors["splitter"],
           "hover": colors["hover"]})


class AboutDialog(QDialog):
    """Toolbar.showAbout (line 521), minus the author block and 访问主页."""

    def __init__(self, parent=None, dark=True):
        super().__init__(parent)
        self.dark = bool(dark)
        self.setWindowTitle(ABOUT_TITLE)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumWidth(ABOUT_MIN_WIDTH)
        self.setStyleSheet(help_style(self.dark))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(ABOUT_MARGINS[0], ABOUT_MARGINS[1],
                                 ABOUT_MARGINS[0], ABOUT_MARGINS[1])
        outer.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel(ABOUT_TITLE, self)
        title.setObjectName("HelpTitle")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton(u"✕", self)
        close.setToolTip(ABOUT_CLOSE)
        close.setObjectName("DialogClose")
        close.setFixedSize(24, 24)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        # 原程序正文第一行是 APP_NAME，紧接着空两行才是那句说明
        self.name_label = QLabel(config.APP_NAME, self)
        self.name_label.setObjectName("AboutName")
        self.desc_label = QLabel(ABOUT_DESC, self)
        self.desc_label.setObjectName("AboutDesc")
        self.desc_label.setWordWrap(True)
        outer.addWidget(self.name_label)
        outer.addWidget(self.desc_label)
        outer.addSpacing(6)
        # # 复刻新增：原程序这里写作者名/站点/邮箱，复刻写清这是重建版与本版版本号
        self.meta_label = QLabel(u"重建版 · %s" % config.APP_VERSION, self)
        self.meta_label.setObjectName("AboutMeta")
        outer.addWidget(self.meta_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.close_button = QPushButton(ABOUT_CLOSE, self)
        self.close_button.setDefault(True)
        self.close_button.clicked.connect(self.accept)
        buttons.addWidget(self.close_button)
        outer.addLayout(buttons)


class TutorialDialog(QDialog):
    """Toolbar.showHelp (line 536) can only open a web page, so this is local."""

    def __init__(self, parent=None, dark=True):
        super().__init__(parent)
        self.dark = bool(dark)
        self.setWindowTitle(TUTORIAL_TITLE)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.resize(*TUTORIAL_SIZE)
        self.setStyleSheet(help_style(self.dark))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QHBoxLayout()
        head.setContentsMargins(ABOUT_MARGINS[0], 12, 12, 8)
        head.setSpacing(8)
        title = QLabel(TUTORIAL_TITLE, self)
        title.setObjectName("HelpTitle")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton(u"✕", self)
        close.setToolTip(ABOUT_CLOSE)
        close.setObjectName("DialogClose")
        close.setFixedSize(24, 24)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        # 内容就是原程序欢迎页上那些字，逐条见 welcome.py
        self.page = welcome.WelcomePage(self.dark, self)
        outer.addWidget(self.page, 1)

        self.note = QLabel(TUTORIAL_NOTE, self)
        self.note.setObjectName("HelpNote")
        self.note.setWordWrap(True)
        self.note.setContentsMargins(ABOUT_MARGINS[0], 6, ABOUT_MARGINS[0], 10)
        outer.addWidget(self.note)
