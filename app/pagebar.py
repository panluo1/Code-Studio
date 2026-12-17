# -*- coding: utf-8 -*-
"""编辑页面顶上那条工具栏（第 148 轮照原文补的）。

原程序里每个编辑页面自己带一条工具栏：app/ui/components/editor/editor_page.py 的
``EditorPage.__init__``（源代码第 22 行）先用一个 ``QFrame`` 造 ``toolBar``，
``setFixedHeight(40)``，再用 ``QHBoxLayout`` 从左到右摆：文件名标签、上传、保存、
刷新、比较、语法、一条分隔线、后退、前进、格式化、诊断。取值全部来自那个模块的
常量池（字节码里读出来的，见 MECHANICS §119 的对照表）：

* ``QHBoxLayout.setContentsMargins(8, 0, 0, 0)``、``setSpacing(5)``；
* 文件名 ``CaptionLabel``：先 ``setStyleSheet('font-weight: bold; color: #555;')``，
  ``setMinimumWidth(35)``，``setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)``，
  ``addWidget(..., 1)``，之后 ``addSpacing(4)``；
* 五个按钮是 ``TransparentToolButton``，图标 16×16（库里的 ``ToolButton.__init__``
  第 408 行 ``setIconSize(QSize(16, 16))``），图标分别是 FIF.UP / FIF.SAVE /
  FIF.SYNC / AppIcon.DIFF_COMPARE / FluentIcon.VIEW，提示文字依次
  上传当前程序 / 保存到本地（本地文件）或 保存 LS、TP 或全部（远程文件）/ 刷新 /
  比较程序版本 / 显示 LS 语法 (行号和分号)；
* 分隔线是 ``QFrame`` 的 ``VLine`` + ``Sunken``，``setObjectName('navigationSeparator')``、
  固定高 20，只在有历史可走时显出来；
* 后退 / 前进的提示是 后退 (Alt+Left) / 前进 (Alt+Right)，无障碍名是 后退 / 前进。

复刻第 148 轮做了前五段（文件名 + 上传 / 保存 / 刷新 / 比较 + 后退 / 前进）。第 149 轮
补上第五个按钮「语法」：它在「LS 语法（带回行号和行尾分号）」与纯文本之间切换视图，
提示文字和图标随状态换（藏起来时是「显示 LS 语法 (行号和分号)」+ 睁开的眼睛，显示
着时反过来）。第 150 轮补上最后两个：格式化（``btnFormat``，提示
格式化代码 (Ctrl+Alt+L)，点一下叫编辑器走一遍 ``formatCode``）与诊断（``btnDiagnostics``，
起手写着 检查中…，之后按一遍校验的计数写 错误 N  警告 N  未覆盖 N，窄了就缩成
错 N  警 N —— 取值与 660 那条分界见 MECHANICS §121）。

图标是两个库里那套图标字体的线条形状，这里按意思自己画，不复制那个字体。
"""

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton
from qfluentwidgets import TransparentPushButton

# 以下六个数字与两个样式串都在 editor_page.py 的常量池里（EditorPage.__init__）
PAGE_TOOLBAR_HEIGHT = 40
PAGE_TOOLBAR_LEFT_MARGIN = 8
PAGE_TOOLBAR_SPACING = 5
PAGE_FILENAME_MIN_WIDTH = 35
PAGE_FILENAME_STRETCH = 1
PAGE_FILENAME_GAP = 4
PAGE_SEPARATOR_HEIGHT = 20
PAGE_SEPARATOR_NAME = "navigationSeparator"

# updateToolBarStyle（源代码第 298 行）里的四串
PAGE_BAR_STYLE_DARK = "background-color: #2d2d2d; border-bottom: 1px solid #333333;"
PAGE_BAR_STYLE_LIGHT = "background-color: #f3f3f3; border-bottom: 1px solid #e0e0e0;"
PAGE_NAME_STYLE_DARK = "font-weight: bold; color: #d4d4d4;"
PAGE_NAME_STYLE_LIGHT = "font-weight: bold; color: #555;"

# 按钮上的提示文字（同一个常量池）
PAGE_TIP_UPLOAD = "上传当前程序"
PAGE_TIP_UPLOAD_LOCAL = "本地文件无法直接上传"
PAGE_TIP_SAVE = "保存到本地"
PAGE_TIP_SAVE_REMOTE = "保存 LS、TP 或全部"
PAGE_TIP_SYNC = "刷新"
PAGE_TIP_COMPARE = "比较程序版本"
# 第 149 轮：语法按钮的两条提示（原文 editor_page.py 的常量池里各一条，_applySyntaxMode
# 按 is_ls_syntax_hidden 挑一条 setToolTip）
PAGE_TIP_SYNTAX_SHOW = "显示 LS 语法 (行号和分号)"    # 现在藏起来了，点一下显示
PAGE_TIP_SYNTAX_HIDE = "隐藏 LS 语法 (行号和分号)"    # 现在显示着，点一下藏起来

# 第 150 轮：最后两个按钮。原文 __init__ 的常量池里依次是这四串与那条 660
PAGE_TIP_FORMAT = "格式化代码 (Ctrl+Alt+L)"
PAGE_DIAGNOSTICS_PENDING = "检查中…"
PAGE_TIP_DIAGNOSTICS = "当前代码检查状态，点击打开问题面板"
PAGE_DIAGNOSTICS_ACCESSIBLE = "查看当前代码的错误、警告与待确认事项"
# _updateDiagnosticsButton（源代码第 186 行）的常量池：满的与窄的两套字、三句状态、
# 结尾那一句两段的提示
PAGE_DIAGNOSTICS_FULL = "错误 %d  警告 %d  未覆盖 %d"
PAGE_DIAGNOSTICS_SHORT = "错 %d  警 %d"
PAGE_DIAGNOSTICS_NARROW = 660
PAGE_DIAG_STATUS_ERROR = "发现语法错误"
PAGE_DIAG_STATUS_PARTIAL = "已检查部分未发现语法错误"
PAGE_DIAG_STATUS_CLEAN = "未发现语法错误"
PAGE_DIAG_TIP_TAIL = "\n点击打开问题面板；检查范围可展开“检查说明”查看。"

# 图标颜色：深色底上用浅灰，浅色底上用深灰；不能点时再暗一档
ICON_COLOR_DARK = "#d4d4d4"
ICON_COLOR_LIGHT = "#555555"
ICON_COLOR_DISABLED = "#6f6f6f"

ICON_SIZE = 16
PAGE_BUTTON_SIZE = QSize(28, 28)

# 按钮次序（原文 __init__ 里 TransparentToolButton 出现的先后）
PAGE_ACTION_ORDER = ("upload", "save", "sync", "compare", "syntax")


def page_icon(kind, color=ICON_COLOR_DARK, size=ICON_SIZE):
    """画一个 16×16 的线条图标（只按意思画形状，不复制原程序的图标字体）。"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.3)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    edge = size - 1
    if kind == "upload":                       # 往上的箭头 + 一个托盘
        painter.drawLine(8, 13, 8, 5)
        painter.drawLine(5, 8, 8, 5)
        painter.drawLine(11, 8, 8, 5)
        painter.drawLine(3, 11, 3, 14)
        painter.drawLine(3, 14, 13, 14)
        painter.drawLine(13, 14, 13, 11)
    elif kind == "save":                       # 软盘：外框 + 上滑盖 + 下标签
        painter.drawRoundedRect(2, 2, edge - 2, edge - 2, 2, 2)
        painter.drawLine(5, 2, 5, 6)
        painter.drawLine(5, 6, 11, 6)
        painter.drawLine(11, 6, 11, 2)
        painter.drawRect(5, 9, 6, 4)
    elif kind == "sync":                       # 两个半圈箭头
        painter.drawArc(2, 2, 12, 12, 40 * 16, 250 * 16)
        painter.drawLine(11, 2, 13, 4)
        painter.drawLine(13, 4, 10, 5)
        painter.drawArc(2, 2, 12, 12, 220 * 16, 250 * 16)
        painter.drawLine(5, 14, 3, 12)
        painter.drawLine(3, 12, 6, 11)
    elif kind == "compare":                    # 左右两栏 + 中间双箭头
        painter.drawRect(2, 2, 5, 12)
        painter.drawRect(9, 2, 5, 12)
        painter.drawLine(8, 6, 8, 10)
    elif kind == "view":                       # 睁开的眼睛（显示 LS 语法）
        painter.drawEllipse(1, 4, edge - 1, 8)
        painter.drawEllipse(6, 6, 4, 4)
    elif kind == "hide":                       # 眼睛加一道斜杠（隐藏 LS 语法）
        painter.drawEllipse(1, 4, edge - 1, 8)
        painter.drawEllipse(6, 6, 4, 4)
        painter.drawLine(2, edge - 1, edge - 2, 2)
    elif kind == "align":                      # 四条长短不一的横线（原文那个对齐图标）
        painter.drawLine(2, 4, 14, 4)
        painter.drawLine(2, 7, 11, 7)
        painter.drawLine(2, 10, 14, 10)
        painter.drawLine(2, 13, 9, 13)
    painter.end()
    return QIcon(pixmap)


def page_button_icon(kind, dark=True):
    """一个按钮的图标：亮的那张和不能点时那张都放进去。"""
    icon = QIcon()
    icon.addPixmap(page_icon(kind, ICON_COLOR_DARK if dark else ICON_COLOR_LIGHT)
                   .pixmap(ICON_SIZE, ICON_SIZE), QIcon.Normal)
    icon.addPixmap(page_icon(kind, ICON_COLOR_DISABLED).pixmap(ICON_SIZE, ICON_SIZE),
                   QIcon.Disabled)
    return icon


# 动作名：跟 editor.py 里那三条 TAB_MENU_* 常量 + 比较那一条同一批文字
DEFAULT_ACTION_NAMES = {"upload": "上传当前程序", "save": "保存当前程序",
                        "sync": "重新获取当前程序", "compare": "比较程序版本"}


class PageToolBar(QFrame):
    """一条页工具栏。

    原程序里它属于某一个编辑页面；复刻的编辑区一个面板共用一条（标签切换时换名字），
    因为复刻的标签页只是 CodeEditor，没有「页面」这层壳 —— 这一点写在 §119 里。
    """

    # 动作名 + route_key，跟标签右键菜单走同一个派发（on_tab_context_action）
    action_requested = pyqtSignal(str, str)
    # 第 149 轮：第五个按钮「语法」不派发菜单文案，它是个开关，单独一条信号
    syntax_requested = pyqtSignal()
    # 第 150 轮：格式化与诊断各一条（原文 btnFormat 调 editor.formatCode，
    # btnDiagnostics 调 toggleDiagnosticsPanel，两样都在编辑区 / 主窗口那边办事）
    format_requested = pyqtSignal()
    diagnostics_requested = pyqtSignal()

    def __init__(self, parent=None):
        super(PageToolBar, self).__init__(parent)
        self.setObjectName("pageToolBar")
        self.setFixedHeight(PAGE_TOOLBAR_HEIGHT)
        self.route_key = ""
        self.local_file = False
        self.dark = True
        self.btnNavigateBack = None
        self.btnNavigateForward = None
        self.btnFormat = None
        self.btnDiagnostics = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(PAGE_TOOLBAR_LEFT_MARGIN, 0, 0, 0)
        layout.setSpacing(PAGE_TOOLBAR_SPACING)
        self._layout = layout
        self.action_names = dict(DEFAULT_ACTION_NAMES)

        self.lblFileName = QLabel("", self)
        self.lblFileName.setStyleSheet(PAGE_NAME_STYLE_LIGHT)
        self.lblFileName.setMinimumWidth(PAGE_FILENAME_MIN_WIDTH)
        self.lblFileName.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(self.lblFileName, PAGE_FILENAME_STRETCH)
        layout.addSpacing(PAGE_FILENAME_GAP)

        # 四个动作按钮：跟原文同序，图标 16×16，提示文字见上面的常量
        self.btnUpload = self._make_button("upload", PAGE_TIP_UPLOAD)
        self.btnSave = self._make_button("save", PAGE_TIP_SAVE)
        self.btnSync = self._make_button("sync", PAGE_TIP_SYNC)
        self.btnCompare = self._make_button("compare", PAGE_TIP_COMPARE)
        self.btnUpload.clicked.connect(
            lambda: self._emit_action("upload"))
        self.btnSave.clicked.connect(
            lambda: self._emit_action("save"))
        self.btnSync.clicked.connect(
            lambda: self._emit_action("sync"))
        self.btnCompare.clicked.connect(
            lambda: self._emit_action("compare"))

        # 第五个动作：语法（原文 btnSyntax，提示与图标随 is_ls_syntax_hidden 换；
        # 起始是「藏起来」那一态，跟原文 __init__ 里写死的那条提示一致）
        self.syntax_hidden = True
        self.btnSyntax = self._make_button("view", PAGE_TIP_SYNTAX_SHOW)
        self.btnSyntax.clicked.connect(self.syntax_requested.emit)

        # 分隔线：原文 navigationSeparator（VLine + Sunken，固定高 20）
        self.navigationSeparator = QFrame(self)
        self.navigationSeparator.setFrameShape(QFrame.VLine)
        self.navigationSeparator.setFrameShadow(QFrame.Sunken)
        self.navigationSeparator.setObjectName(PAGE_SEPARATOR_NAME)
        self.navigationSeparator.setFixedHeight(PAGE_SEPARATOR_HEIGHT)
        self.navigationSeparator.setVisible(False)
        layout.addWidget(self.navigationSeparator)

        # 第 150 轮：栏尾那两个（原文是 TransparentPushButton，不是工具按钮，所以
        # 上面四个 QToolButton 的计数照旧）。它们排在后退 / 前进后面，所以像那对
        # 箭头一样等编辑区调 attach_navigation 时才进布局。
        self.btnFormat = TransparentPushButton(page_button_icon("align", True), "", self)
        self.btnFormat.setObjectName("btnFormat")
        self.btnFormat.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.btnFormat.setFixedSize(PAGE_BUTTON_SIZE)
        self.btnFormat.setToolTip(PAGE_TIP_FORMAT)
        self.btnFormat.setFocusPolicy(Qt.NoFocus)
        self.btnFormat.clicked.connect(self.format_requested.emit)

        self.btnDiagnostics = TransparentPushButton(PAGE_DIAGNOSTICS_PENDING, self)
        self.btnDiagnostics.setObjectName("btnDiagnostics")
        self.btnDiagnostics.setFixedHeight(PAGE_BUTTON_SIZE.height())
        self.btnDiagnostics.setToolTip(PAGE_TIP_DIAGNOSTICS)
        self.btnDiagnostics.setAccessibleName(PAGE_DIAGNOSTICS_ACCESSIBLE)
        self.btnDiagnostics.setFocusPolicy(Qt.NoFocus)
        self.btnDiagnostics.clicked.connect(self.diagnostics_requested.emit)


        # 后面的箭头和按钮由编辑区塞进来（它们本来就是编辑区的成员）
        self._buttons = {"upload": self.btnUpload, "save": self.btnSave,
                         "sync": self.btnSync, "compare": self.btnCompare}
        self.apply_theme(True)

    # -- 造按钮 ---------------------------------------------------------
    def _make_button(self, kind, tooltip):
        button = QToolButton(self)
        button.setIcon(page_button_icon(kind, True))
        button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        button.setToolTip(tooltip)
        button.setFixedSize(PAGE_BUTTON_SIZE)
        button.setAutoRaise(True)
        button.setFocusPolicy(Qt.NoFocus)
        button.setCursor(Qt.PointingHandCursor)
        self._layout.addWidget(button)
        return button

    def attach_navigation(self, back, forward):
        """把编辑区那一对后退 / 前进的按钮挪进这条栏（原文它们就在这条栏里）。"""
        self.btnNavigateBack = back
        self.btnNavigateForward = forward
        self.btnNavigateBack.setObjectName("btnNavigateBack")
        self.btnNavigateForward.setObjectName("btnNavigateForward")
        self._layout.addWidget(back)
        self._layout.addWidget(forward)
        # 第 150 轮：格式化和诊断跟着箭头排在栏尾
        if self.btnFormat is not None:
            self._layout.addWidget(self.btnFormat)
        if self.btnDiagnostics is not None:
            self._layout.addWidget(self.btnDiagnostics)

    # -- 状态 -----------------------------------------------------------
    def set_action_names(self, names):
        """动作名由编辑区给（editor.py 里那几条 TAB_MENU_* 常量是唯一出处）。"""
        for kind, text in dict(names).items():
            if kind in self.action_names and text:
                self.action_names[kind] = text

    def _emit_action(self, kind):
        self.action_requested.emit(self.action_names[kind], self.route_key)

    def set_page(self, name, route_key, local_file=False, readonly=False,
                 enabled=None):
        """换一页：名字、route_key、能不能点。

        enabled 是 {动作名: 能不能点}，缺的当能点。
        """
        enabled = enabled or {}
        self.route_key = route_key or ""
        self.local_file = bool(local_file)
        text = name or ""
        self.lblFileName.setText(text)
        self.lblFileName.setToolTip(self.route_key or text)
        if readonly:
            self.lblFileName.setText(text + " (只读)")
        self.btnUpload.setToolTip(PAGE_TIP_UPLOAD_LOCAL if self.local_file
                                  else PAGE_TIP_UPLOAD)
        self.btnSave.setToolTip(PAGE_TIP_SAVE if self.local_file else PAGE_TIP_SAVE_REMOTE)
        for kind, button in self._buttons.items():
            button.setEnabled(bool(enabled.get(kind, True)))
        if self.btnFormat is not None:
            self.btnFormat.setEnabled(bool(enabled.get("format", True)))
        if self.btnDiagnostics is not None:
            self.btnDiagnostics.setEnabled(bool(enabled.get("diagnostics", True)))

    def set_navigation_state(self, back_enabled, forward_enabled):
        """原文 setNavigationHistoryState：有历史可走才显分隔线。"""
        self.navigationSeparator.setVisible(bool(back_enabled or forward_enabled))
        if self.btnNavigateBack is not None:
            self.btnNavigateBack.setEnabled(bool(back_enabled))
        if self.btnNavigateForward is not None:
            self.btnNavigateForward.setEnabled(bool(forward_enabled))

    def set_syntax_state(self, hidden):
        """换语法视图的状态（第 149 轮）。

        藏起来（纯文本）时提示「显示 LS 语法 (行号和分号)」+ 睁开的眼睛；显示着时
        提示「隐藏 LS 语法 (行号和分号)」+ 划一道的眼睛 —— 跟原文 _applySyntaxMode
        换的那两条提示、两个图标一个意思。
        """
        self.syntax_hidden = bool(hidden)
        button = getattr(self, "btnSyntax", None)
        if button is None:
            return
        button.setToolTip(PAGE_TIP_SYNTAX_SHOW if self.syntax_hidden
                          else PAGE_TIP_SYNTAX_HIDE)
        button.setIcon(page_button_icon("view" if self.syntax_hidden else "hide",
                                        self.dark))

    def set_syntax_enabled(self, flag):
        """没有哪一页的时候就别让它点（原文这个按钮只活在某一页上）。"""
        button = getattr(self, "btnSyntax", None)
        if button is not None:
            button.setEnabled(bool(flag))

    # -- 诊断按钮上的那串计数（第 150 轮）--------------------------------
    def set_diagnostics_summary(self, summary):
        """照 _updateDiagnosticsButton（原文第 186 行）改写按钮上的字与提示。

        summary 是原文那份 ValidationResult.to_dict()：``counts`` 里 ``error`` /
        ``warning`` 两个数，外加一个 ``uncovered_count``（有多少处写法没进语法库）。
        传 None 就是「还没结果」那一态：字回到 检查中…，提示回到那句默认的。
        """
        button = getattr(self, "btnDiagnostics", None)
        if button is None:
            return
        if not summary:
            button.setText(PAGE_DIAGNOSTICS_PENDING)
            button.setToolTip(PAGE_TIP_DIAGNOSTICS)
            return
        counts = summary.get("counts") or {}
        try:
            errors = int(counts.get("error") or 0)
            warnings = int(counts.get("warning") or 0)
            uncovered = int(summary.get("uncovered_count") or 0)
        except (TypeError, ValueError):
            errors = warnings = uncovered = 0
        if self.width() < PAGE_DIAGNOSTICS_NARROW:
            button.setText(PAGE_DIAGNOSTICS_SHORT % (errors, warnings))
        else:
            button.setText(PAGE_DIAGNOSTICS_FULL % (errors, warnings, uncovered))
        if errors:
            status = PAGE_DIAG_STATUS_ERROR
        elif uncovered:
            status = PAGE_DIAG_STATUS_PARTIAL
        else:
            status = PAGE_DIAG_STATUS_CLEAN
        button.setToolTip(status + "\n" + PAGE_DIAG_TIP_TAIL)

    # -- 主题 -----------------------------------------------------------
    def apply_theme(self, dark):
        self.dark = bool(dark)
        self.setStyleSheet(PAGE_BAR_STYLE_DARK if dark else PAGE_BAR_STYLE_LIGHT)
        self.lblFileName.setStyleSheet(PAGE_NAME_STYLE_DARK if dark
                                       else PAGE_NAME_STYLE_LIGHT)
        for kind, button in self._buttons.items():
            button.setIcon(page_button_icon(kind, dark))
        if self.btnFormat is not None:
            self.btnFormat.setIcon(page_button_icon("align", dark))
        self.set_syntax_state(getattr(self, "syntax_hidden", True))
        self.navigationSeparator.setStyleSheet(
            "color: #444444;" if dark else "color: #c0c0c0;")
