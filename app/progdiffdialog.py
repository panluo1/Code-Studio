# -*- coding: utf-8 -*-
"""程序版本比较窗口（只读）。

对应原文 ``app/ui/program_diff_dialog.py``：第 65 轮把它的第一个类 `ProgramDiffDialog`
（原文第 44 行起，到第 557 行 closeEvent）的方法表、入参、文案、颜色和样式整份读了下来，
这里照它重建。比较算法和 HTML 在 progdiff.py（对应原文 program_comparison 与
program_diff_rendering）。

照抄下来的（原文常量池里就是这些字）：

* 窗口标题 ``比较程序版本 - `` + 文件名；objectName ``programDiffDialog``；
  最小 900×560，打开时 1100×700；
* 顶部 ``程序`` + 文件名（副标题）、``比较模式`` 标签 + 下拉框，三项 我的修改 / 机器人变化 /
  上传影响；上传影响在没有待上传内容时灰掉不可选；
* 只有机器人上的程序才出现 ``重新读取机器人`` 按钮；切到机器人那两种模式而手上还没有远端正文时，
  窗口自己发 ``remoteRefreshRequested`` 请外面去读（原文 _on_mode_changed）；
* 两栏 QSplitter（objectName ``diffSplitter``，把手 1 px），上面各一条加粗标题：
  我的修改 → 会话起点版本 / 编辑器当前版本；机器人变化 → 最近确认版本 / 机器人当前版本；
  上传影响 → 机器人当前版本 / 待上传版本；机器人那份后面接 ``（读取于 HH:MM:SS）``；
* 底部一行：一句汇总（CaptionLabel）、``上一个差异`` / ``下一个差异``、``关闭``；
  上传影响模式下多两个按钮 ``取消上传`` / ``仍然覆盖并上传``（objectName ``forceUploadButton``），
  后者分别发 cancelUploadRequested / forceUploadRequested；
* 读不到远端正文时右栏写 ``无法读取机器人版本，请重新读取机器人``，导航按钮灰掉；
* 两个文本框同步滚动，跳差异按左边文本框的行号走；
* 字体 Consolas、字号取设置里的编辑器字号（像素），改了设置立刻重排；
* 颜色与样式（QDialog#programDiffDialog …）逐条照原文 _apply_theme，深色 / 浅色两套：
  底 #272727 / #f9f9f9，字 #f3f3f3 / #1f1f1f，控件 #3d3d3d / #dedede，边 #575757 / #b8b8b8，
  输入框 #1A1B1D / #ffffff，上传确认字色 #ff99a4 / #b42318 与 hover 底色
  rgba(255, 99, 110, 0.12) / rgba(180, 35, 24, 0.08)，把手 rgba(255,255,255,0.14) /
  rgba(0,0,0,0.10)，强调色 #009faa / #008b95 / #007780。

一处诚实的差别：原文用的是 qfluentwidgets 的 FluentTitleBar、SubtitleLabel、PushButton 这类控件，
复刻没有那套控件，改用普通的 QDialog + QLabel + QPushButton，只把文字、尺寸和颜色对齐；
原文那三种模式的远端正文都来自设备，复刻这边没有设备，只能由调用方把远端正文递进来。
"""

from datetime import datetime

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QTextCursor
from PyQt5.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                             QSplitter, QTextEdit, QVBoxLayout, QWidget)

import config
from progdiff import compare_programs, make_snapshot, render_diff

WINDOW_TITLE_PREFIX = "比较程序版本 - "
DIALOG_OBJECT_NAME = "programDiffDialog"

LABEL_PROGRAM = "程序"
LABEL_MODE = "比较模式"

MODE_MINE = "mine"
MODE_REMOTE = "remote"
MODE_IMPACT = "impact"
MODE_LABELS = ((MODE_MINE, "我的修改"), (MODE_REMOTE, "机器人变化"), (MODE_IMPACT, "上传影响"))

TITLE_SESSION_ORIGIN = "会话起点版本"
TITLE_EDITOR_CURRENT = "编辑器当前版本"
TITLE_LAST_CONFIRMED = "最近确认版本"
TITLE_REMOTE_CURRENT = "机器人当前版本"
TITLE_REMOTE_READING_PREFIX = "机器人当前版本（读取于 "
TIME_FORMAT = "%H:%M:%S"
TITLE_REMOTE_READING_SUFFIX = "）"
TITLE_PENDING_UPLOAD = "待上传版本"

BUTTON_REFRESH_REMOTE = "重新读取机器人"
BUTTON_PREV_CHANGE = "上一个差异"
BUTTON_NEXT_CHANGE = "下一个差异"
BUTTON_CANCEL_UPLOAD = "取消上传"
BUTTON_FORCE_UPLOAD = "仍然覆盖并上传"
BUTTON_CLOSE = "关闭"
FORCE_UPLOAD_OBJECT_NAME = "forceUploadButton"
SPLITTER_OBJECT_NAME = "diffSplitter"

TIP_REMOTE_UNREADABLE = "无法读取机器人版本，请重新读取机器人"

DEFAULT_EDITOR_FONT_SIZE = 16
EDITOR_FONT_FAMILY = "Consolas"

# 窗口尺寸（原文 __init__ 的常量）
MIN_WIDTH = 900
MIN_HEIGHT = 560
OPEN_WIDTH = 1100
OPEN_HEIGHT = 700

# 布局数字（原文 _build_ui 的常量池）
MARGIN = 24
SPACING = 20
HEADER_SPACING = 12
NAV_SPACING = 14
MODE_COMBO_PADDING = 58
SPLITTER_HANDLE_WIDTH = 6

EDITOR_STYLE = (
    "\n                QTextEdit {\n                    color: %(text)s;\n"
    "                    background-color: %(background)s;\n"
    "                    border: 1px solid %(border)s;\n"
    "                    border-radius: 5px;\n                }\n                ")

COMBO_STYLE = (
    "\n                    QComboBox {\n                        color: %(text)s;\n"
    "                        background-color: %(control_background)s;\n"
    "                        border: 1px solid %(control_border)s;\n"
    "                        border-radius: 5px;\n"
    "                        padding: 5px 31px 5px 12px;\n                    }\n"
    "                    QComboBox:hover {\n"
    "                        background-color: %(control_hover)s;\n                    }\n"
    "                    ")

# 原文那两个上传按钮是 PrimaryPushButton，走强调色 #009faa / #008b95 / #007780
PRIMARY_BUTTON_STYLE = (
    "\n                    QPushButton {\n"
    "                        color: white;\n"
    "                        background-color: #009faa;\n"
    "                        border: 1px solid #009faa;\n"
    "                        border-radius: 5px;\n"
    "                        padding: 5px 12px;\n                    }\n"
    "                    QPushButton:hover {\n"
    "                        background-color: #008b95;\n                    }\n"
    "                    QPushButton:pressed {\n"
    "                        background-color: #007780;\n                    }\n"
    "                    ")

BUTTON_STYLE = (
    "\n                QPushButton {\n                    color: %(text)s;\n"
    "                    border-radius: 5px;\n                    padding: 5px 12px;\n"
    "                }\n                QPushButton:hover {\n"
    "                    background-color: %(control_hover)s;\n                }\n"
    "                ")


class ProgramDiffDialog(QDialog):
    """把两个版本并排摆出来的只读比较窗口。"""

    # 窗口自己不做设备的事，三件事都发信号请外面（原文同名信号）
    remoteRefreshRequested = pyqtSignal()
    cancelUploadRequested = pyqtSignal()
    forceUploadRequested = pyqtSignal()

    def __init__(self, document, remote_content=None, upload_content=None,
                 upload_content_provider=None, route_key="", device_ip="",
                 upload_context=None, parent=None, owner=None, file_type=""):
        super(ProgramDiffDialog, self).__init__(parent or owner)
        self.document = document
        self.owner = owner
        self.route_key = route_key
        self.device_ip = device_ip
        self.file_type = str(
            file_type or getattr(document, "file_type", "") or "").upper()
        self.remote_content = remote_content
        self.remote_captured_at = datetime.now() if remote_content is not None else None
        self.upload_content = upload_content
        self.upload_content_provider = upload_content_provider
        self.upload_context = upload_context
        self.current_mode = MODE_MINE
        self.last_result = None
        self._diff_line_positions = ()
        self._disposed = False
        self._document_connected = False
        self._theme_connected = False
        self._font_connected = False
        self._syncing_scroll = False

        filename = getattr(document, "filename", None) or getattr(document, "name", "")
        self.filename = filename
        self.setWindowTitle(WINDOW_TITLE_PREFIX + str(filename or document))
        self.setObjectName(DIALOG_OBJECT_NAME)
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
        self.resize(OPEN_WIDTH, OPEN_HEIGHT)
        # 待上传内容挡着的时候先拦住主窗（推断：原文在这里按 upload_context 有无切模态）
        self.setWindowModality(Qt.ApplicationModal if upload_context else Qt.NonModal)
        self._build_ui()

        self._build_ui_tail()
        self._connect_document()
        self._apply_editor_font()
        self._apply_theme()
        self.refresh_view()

    # -- 建界面 -------------------------------------------------------
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        layout.setSpacing(SPACING)

        header = QHBoxLayout()
        header.setSpacing(HEADER_SPACING)
        self.programTitle = QLabel(LABEL_PROGRAM + " " + str(self.filename or ""))
        title_font = self.programTitle.font()
        title_font.setPointSize(max(11, title_font.pointSize() + 3))
        self.programTitle.setFont(title_font)
        header.addWidget(self.programTitle)
        header.addStretch(1)
        self.modeLabel = QLabel(LABEL_MODE)
        self.modeCombo = QComboBox()
        self.modeCombo.setObjectName("modeCombo")
        for mode, label in MODE_LABELS:
            self.modeCombo.addItem(label, mode)
        longest = max(self.modeCombo.fontMetrics().horizontalAdvance(label)
                      for _mode, label in MODE_LABELS)
        self.modeCombo.setMinimumWidth(longest + MODE_COMBO_PADDING)
        impact_index = self.modeCombo.findData(MODE_IMPACT)
        if impact_index >= 0 and not self.upload_context:
            # QComboBox 没有 setItemEnabled，得从它的 model 上把那一项关掉
            item = self.modeCombo.model().item(impact_index)
            if item is not None:
                item.setEnabled(False)
        self.modeCombo.setCurrentIndex(self.modeCombo.findData(self.current_mode))
        self.modeCombo.currentIndexChanged.connect(self._on_mode_changed)
        header.addWidget(self.modeLabel)
        header.addWidget(self.modeCombo)
        self.refreshButton = QPushButton(BUTTON_REFRESH_REMOTE)
        self.refreshButton.setObjectName("refreshButton")
        self.refreshButton.clicked.connect(self._on_refresh_clicked)
        # 原文只在机器人上的程序才给这个按钮（file_type == "REMOTE"）
        self.refreshButton.setVisible(self.file_type == "REMOTE")
        header.addWidget(self.refreshButton)
        layout.addLayout(header)

        self.diffSplitter = QSplitter(Qt.Horizontal)
        self.diffSplitter.setObjectName(SPLITTER_OBJECT_NAME)
        self.diffSplitter.setHandleWidth(SPLITTER_HANDLE_WIDTH)
        self.diffSplitter.setChildrenCollapsible(False)

        self.leftPane = QWidget()
        left_layout = QVBoxLayout(self.leftPane)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)
        self.leftTitle = QLabel(TITLE_SESSION_ORIGIN)
        left_font = self.leftTitle.font()
        left_font.setBold(True)
        self.leftTitle.setFont(left_font)
        self.leftEditor = QTextEdit()
        self.leftEditor.setObjectName("leftEditor")
        self.leftEditor.setReadOnly(True)
        self.leftEditor.setLineWrapMode(QTextEdit.NoWrap)
        self.leftEditor.verticalScrollBar().valueChanged.connect(
            self._on_left_scrolled)
        left_layout.addWidget(self.leftTitle)
        left_layout.addWidget(self.leftEditor, 1)

        self.rightPane = QWidget()
        right_layout = QVBoxLayout(self.rightPane)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)
        self.rightTitle = QLabel(TITLE_EDITOR_CURRENT)
        right_font = self.rightTitle.font()
        right_font.setBold(True)
        self.rightTitle.setFont(right_font)
        self.rightEditor = QTextEdit()
        self.rightEditor.setObjectName("rightEditor")
        self.rightEditor.setReadOnly(True)
        self.rightEditor.setLineWrapMode(QTextEdit.NoWrap)
        self.rightEditor.verticalScrollBar().valueChanged.connect(
            self._on_right_scrolled)
        right_layout.addWidget(self.rightTitle)
        right_layout.addWidget(self.rightEditor, 1)

        self.diffSplitter.addWidget(self.leftPane)
        self.diffSplitter.addWidget(self.rightPane)
        self.diffSplitter.setStretchFactor(0, 1)
        self.diffSplitter.setStretchFactor(1, 1)
        self.diffSplitter.setSizes([OPEN_WIDTH // 2, OPEN_WIDTH // 2])
        layout.addWidget(self.diffSplitter, 1)

        nav = QHBoxLayout()
        nav.setSpacing(NAV_SPACING)
        self.summaryLabel = QLabel("")
        summary_font = self.summaryLabel.font()
        summary_font.setPointSize(max(7, summary_font.pointSize() - 1))
        self.summaryLabel.setFont(summary_font)
        self.previousButton = QPushButton(BUTTON_PREV_CHANGE)
        self.previousButton.setObjectName("previousButton")
        self.previousButton.clicked.connect(self._navigate_previous)
        self.nextButton = QPushButton(BUTTON_NEXT_CHANGE)
        self.nextButton.setObjectName("nextButton")
        self.nextButton.clicked.connect(self._navigate_next)
        self.closeButton = QPushButton(BUTTON_CLOSE)
        self.closeButton.setObjectName("closeButton")
        self.closeButton.clicked.connect(self.reject)
        nav.addWidget(self.summaryLabel)
        nav.addStretch(1)
        nav.addWidget(self.previousButton)
        nav.addWidget(self.nextButton)
        nav.addWidget(self.closeButton)
        layout.addLayout(nav)

        self._nav_layout = nav

    def _build_ui_tail(self):
        """上传影响模式才有的两个按钮（原文在 upload_context 有值时追加到导航行）。"""
        self.cancelButton = QPushButton(BUTTON_CANCEL_UPLOAD)
        self.cancelButton.setObjectName("cancelButton")
        self.cancelButton.clicked.connect(self._cancel_upload)
        self.forceButton = QPushButton(BUTTON_FORCE_UPLOAD)
        self.forceButton.setObjectName(FORCE_UPLOAD_OBJECT_NAME)
        self.forceButton.setAutoDefault(False)
        self.forceButton.setDefault(False)
        self.forceButton.clicked.connect(self._force_upload)
        visible = bool(self.upload_context)
        self.cancelButton.setVisible(visible)
        self.forceButton.setVisible(visible)
        # 摆在「关闭」前面
        index = self._nav_layout.indexOf(self.closeButton)
        self._nav_layout.insertWidget(index, self.cancelButton)
        self._nav_layout.insertWidget(index + 1, self.forceButton)

    # -- 跟着文档 / 主题 / 字号走 ------------------------------------
    def _connect_document(self):
        changed = getattr(self.document, "contentChanged", None)
        if changed is not None and hasattr(changed, "connect"):
            changed.connect(self._on_document_content_changed)
            self._document_connected = True
        connect_theme = getattr(getattr(config, "theme_changed", None), "connect", None)
        if connect_theme is not None:
            config.theme_changed.connect(self._on_theme_changed)
            self._theme_connected = True
        connect_font = getattr(getattr(config, "font_changed", None), "connect", None)
        if connect_font is not None:
            config.font_changed.connect(self._on_editor_font_changed)
            self._font_connected = True

    def _on_document_content_changed(self, _source_view_key=None, _content=None):
        if self._disposed:
            return
        self.refresh_view()

    def _on_theme_changed(self, *_args):
        self._apply_theme()

    def _on_editor_font_changed(self, *_args):
        self._apply_editor_font()
        self.refresh_view()

    def _is_dark_theme(self):
        try:
            mode = str(config.get("Appearance/ThemeMode", "Dark") or "Dark").lower()
        except Exception:            # 配置读不出来就按深色，和出厂设置一样
            return True
        return mode != "light"

    def _apply_editor_font(self):
        """两栏都用 Consolas，字号取设置里的编辑器字号（原文按像素设）。"""
        try:
            size = int(config.get("Editor/FontSize", DEFAULT_EDITOR_FONT_SIZE))
        except (TypeError, ValueError):
            size = DEFAULT_EDITOR_FONT_SIZE
        font = QFont(EDITOR_FONT_FAMILY)
        font.setPixelSize(max(8, min(64, size)))
        for editor in (self.leftEditor, self.rightEditor):
            editor.setFont(font)
        default_font = getattr(self.document, "setDefaultFont", None)
        if callable(default_font):
            default_font(font)
        self._editor_font_size = font.pixelSize()

    def _apply_theme(self):
        """颜色一条一条照原文 _apply_theme（深色 / 浅色两套值都在常量池里）。"""
        dark = self._is_dark_theme()
        background = "#272727" if dark else "#f9f9f9"
        text = "#f3f3f3" if dark else "#1f1f1f"
        control_background = "#3d3d3d" if dark else "#dedede"
        control_border = "#575757" if dark else "#b8b8b8"
        control_hover = ("rgba(255, 255, 255, 0.08)" if dark
                         else "rgba(0, 0, 0, 0.04)")
        editor_background = "#1A1B1D" if dark else "#ffffff"
        handle = ("rgba(255, 255, 255, 0.14)" if dark else "rgba(0, 0, 0, 0.10)")
        handle_hover = ("rgba(255, 255, 255, 0.7)" if dark
                        else "rgba(255, 255, 255, 0.13)")
        danger = "#ff99a4" if dark else "#b42318"
        danger_hover = ("rgba(255, 99, 110, 0.12)" if dark
                        else "rgba(180, 35, 24, 0.08)")
        self._dark = dark

        base_style = (
            "\n            QDialog#programDiffDialog {\n"
            "                background-color: " + background + ";\n"
            "                color: " + text + ";\n            }\n"
            "            QDialog#programDiffDialog QLabel {\n"
            "                color: " + text + ";\n            }\n"
            "            QDialog#programDiffDialog QComboBox,\n"
            "            QDialog#programDiffDialog QPushButton {\n"
            "                color: " + text + ";\n            }\n"
            "            QDialog#programDiffDialog QTextEdit {\n"
            "                color: " + text + ";\n"
            "                background-color: " + editor_background + ";\n            }\n"
            "            QSplitter#diffSplitter::handle {\n"
            "                background-color: " + handle + ";\n"
            "                width: 6px;\n"
            "                margin: 28px 0 0 0;\n            }\n"
            "            QSplitter#diffSplitter::handle:hover {\n"
            "                background-color: " + handle_hover + ";\n            }\n"
            "            QPushButton#forceUploadButton {\n"
            "                color: " + danger + ";\n"
            "                font-weight: 600;\n            }\n"
            "            QPushButton#forceUploadButton:hover {\n"
            "                background-color: " + danger_hover + ";\n            }\n"
            "            ")
        self.setStyleSheet(base_style)

        values = {
            "text": text, "background": editor_background,
            "border": control_border, "control_background": control_background,
            "control_border": control_border, "control_hover": control_hover,
        }
        for editor in (self.leftEditor, self.rightEditor):
            editor.setStyleSheet(self._fluent_editor_styles(editor, dark))
        for control in (self.modeCombo, self.previousButton, self.nextButton,
                        self.closeButton, self.refreshButton, self.cancelButton,
                        self.forceButton):
            control.setStyleSheet(self._fluent_control_styles(control, dark) % values)

    def _fluent_editor_styles(self, _editor=None, _dark=None):
        """两个文本框的样式：底色、字色、1 px 边框、圆角 5。"""
        dark = getattr(self, "_dark", True) if _dark is None else _dark
        return EDITOR_STYLE % {
            "text": "#f3f3f3" if dark else "#1f1f1f",
            "background": "#1A1B1D" if dark else "#ffffff",
            "border": "#575757" if dark else "#b8b8b8",
        }

    def _fluent_control_styles(self, _control=None, _dark=None):
        """下拉框跟随主题；两个上传按钮走强调色；其余普通按钮只补圆角和内边距。"""
        primary = [getattr(self, name, None) for name in ("cancelButton", "forceButton")]
        if _control is not None and any(_control is item for item in primary):
            return PRIMARY_BUTTON_STYLE.replace("%", "%%")
        if type(_control).__name__ == "QComboBox":
            return COMBO_STYLE
        return BUTTON_STYLE

    # -- 版本 / 渲染 --------------------------------------------------
    def _remote_title(self):
        if self.remote_captured_at is None:
            return TITLE_REMOTE_CURRENT
        return (TITLE_REMOTE_READING_PREFIX
                + self.remote_captured_at.strftime(TIME_FORMAT)
                + TITLE_REMOTE_READING_SUFFIX)

    def _snapshots_for_mode(self):
        """当前模式要摆出来的两栏：(左标题, 左文本, 右标题, 右文本)。"""
        current = getattr(self.document, "clean_content", None)
        if current is None:
            current = getattr(self.document, "text", "")
        if current is None:
            current = getattr(self.document, "saved", "")
        if self.current_mode == MODE_MINE:
            origin = getattr(self.document, "session_origin_raw", None)
            if origin is None:
                origin = getattr(self.document, "origin", "")
            return TITLE_SESSION_ORIGIN, origin, TITLE_EDITOR_CURRENT, current
        if self.current_mode == MODE_REMOTE:
            baseline = getattr(self.document, "remote_baseline_raw", None)
            if baseline is None:
                baseline = getattr(self.document, "saved", "")
            return (TITLE_LAST_CONFIRMED, baseline, self._remote_title(),
                    self.remote_content)
        pending = self.upload_content
        provider = self.upload_content_provider
        if callable(provider):
            pending = provider()
        return (TITLE_REMOTE_CURRENT, self.remote_content, TITLE_PENDING_UPLOAD, pending)

    def _build_result(self, left, right):
        return compare_programs(
            make_snapshot("left", self.route_key, left or "", self.device_ip),
            make_snapshot("right", self.route_key, right or "", self.device_ip))

    def refresh_view(self):
        """按当前模式重算两栏（原文 refresh_view）。"""
        if self._disposed:
            return
        left_title, left, right_title, right = self._snapshots_for_mode()
        self.leftTitle.setText(left_title)
        self.rightTitle.setText(right_title)
        if not left or not right:
            self._diff_line_positions = ()
            self.last_result = None
            self.leftEditor.setPlainText("")
            self.rightEditor.setPlainText(TIP_REMOTE_UNREADABLE)
            self.summaryLabel.setText("")
            self.previousButton.setEnabled(False)
            self.nextButton.setEnabled(False)
            return
        self.last_result = self._build_result(left, right)
        left_program = make_snapshot("left", self.route_key, left, self.device_ip).canonical
        right_program = make_snapshot("right", self.route_key, right,
                                      self.device_ip).canonical
        left_html, right_html, positions = self._render_diff(
            left_program, right_program, self._is_dark_theme(),
            getattr(self, "_editor_font_size", DEFAULT_EDITOR_FONT_SIZE))
        self.leftEditor.setHtml(left_html)
        self.rightEditor.setHtml(right_html)
        self._diff_line_positions = positions
        self.summaryLabel.setText(self.last_result.summary)
        has_diff = not self.last_result.equal
        self.previousButton.setEnabled(has_diff)
        self.nextButton.setEnabled(has_diff)

    def _char_highlight(self, left_text, right_text, colour):
        from progdiff import char_highlight
        return char_highlight(left_text, right_text, colour)

    def _numbered_html(self, display_line, source_line, content, background, number_color):
        from progdiff import numbered_html
        return numbered_html(display_line, source_line, content, background, number_color)

    def _render_diff(self, left_program, right_program, dark, font_size):
        return render_diff(left_program, right_program, dark=dark, font_size=font_size)

    # -- 两个文本框同步滚、跳差异 ------------------------------------
    def _on_left_scrolled(self, value):
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        try:
            self.rightEditor.verticalScrollBar().setValue(value)
        finally:
            self._syncing_scroll = False

    def _on_right_scrolled(self, value):
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        try:
            self.leftEditor.verticalScrollBar().setValue(value)
        finally:
            self._syncing_scroll = False

    def _navigate_previous(self):
        self._navigate(-1)

    def _navigate_next(self):
        self._navigate(1)

    def _navigate(self, direction):
        """上下一个差异：按左栏当前行号找，绕回去，再把两栏滚到同一处。"""
        if not self._diff_line_positions:
            return
        editor = self.leftEditor
        cursor = editor.textCursor()
        current = cursor.blockNumber()
        targets = self._diff_line_positions
        if direction > 0:
            candidates = [line for line in targets if line > current]
            target = candidates[0] if candidates else targets[0]
        else:
            candidates = [line for line in targets if line < current]
            target = candidates[-1] if candidates else targets[-1]
        cursor.movePosition(QTextCursor.Start)
        for _step in range(0, target):
            cursor.movePosition(QTextCursor.Down, QTextCursor.MoveAnchor)
        editor.setTextCursor(cursor)
        value = editor.verticalScrollBar().value()
        self.rightEditor.verticalScrollBar().setValue(value)

    # -- 三个按钮 -----------------------------------------------------
    def _on_mode_changed(self, _index):
        self.current_mode = self.modeCombo.currentData()
        self.refresh_view()
        # 切到要机器人正文的模式、手上又没有，就请外面去读（原文这里发信号）
        if self.current_mode != MODE_MINE and self.remote_content is None:
            self.remoteRefreshRequested.emit()

    def _on_refresh_clicked(self):
        self.remoteRefreshRequested.emit()

    def _cancel_upload(self):
        self.cancelUploadRequested.emit()
        self.reject()

    def _force_upload(self):
        self.forceUploadRequested.emit()
        self.accept()

    # -- 远端内容进来 -------------------------------------------------
    def setRemoteContent(self, content):
        if self._disposed:
            return
        self.remote_content = content
        self.remote_captured_at = datetime.now()
        self.refresh_view()

    def setUploadContent(self, content):
        if self._disposed:
            return
        self.upload_content = content
        self.refresh_view()

    # -- 生命周期 -----------------------------------------------------
    def dispose(self):
        """窗口结束时先断开长生命周期信号，免得文档还在调已经没了的控件。"""
        self._disposed = True
        if self._document_connected:
            changed = getattr(self.document, "contentChanged", None)
            try:
                if changed is not None:
                    changed.disconnect(self._on_document_content_changed)
            except (TypeError, RuntimeError):
                pass
            self._document_connected = False
        if self._theme_connected:
            try:
                config.theme_changed.disconnect(self._on_theme_changed)
            except (TypeError, RuntimeError):
                pass
            self._theme_connected = False
        if self._font_connected:
            try:
                config.font_changed.disconnect(self._on_editor_font_changed)
            except (TypeError, RuntimeError):
                pass
            self._font_connected = False

    def reactivate(self):
        """远端还没读完时关掉又点开，这个窗口可以接着用。"""
        self._disposed = False
        if not self._document_connected:
            self._connect_document()
        self._apply_editor_font()
        self._apply_theme()
        self.refresh_view()

    def done(self, result):
        self.dispose()
        super(ProgramDiffDialog, self).done(result)

    def closeEvent(self, event):
        self.dispose()
        super(ProgramDiffDialog, self).closeEvent(event)


__all__ = [
    "BUTTON_CANCEL_UPLOAD", "BUTTON_CLOSE", "BUTTON_FORCE_UPLOAD", "BUTTON_NEXT_CHANGE",
    "BUTTON_PREV_CHANGE", "BUTTON_REFRESH_REMOTE", "DIALOG_OBJECT_NAME", "LABEL_MODE",
    "LABEL_PROGRAM", "MODE_IMPACT", "MODE_LABELS", "MODE_MINE", "MODE_REMOTE",
    "ProgramDiffDialog", "SPLITTER_OBJECT_NAME", "TIP_REMOTE_UNREADABLE",
    "TITLE_EDITOR_CURRENT", "TITLE_LAST_CONFIRMED", "TITLE_PENDING_UPLOAD",
    "TITLE_REMOTE_CURRENT", "TITLE_REMOTE_READING_PREFIX", "TITLE_REMOTE_READING_SUFFIX",
    "TITLE_SESSION_ORIGIN", "WINDOW_TITLE_PREFIX",
]
