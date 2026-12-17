"""The window shell: title bar, toolbar, menus, panels and the status bar.

Every label and menu item here was read from the original's own UI modules
(app/ui/main_window.py, main_window_parts/mainwindow_layout.py, components/toolbar.py,
components/status_bar.py, components/file_explorer.py and the dialogs).

The three 文件 menu downloads are not written here: they forward to the mixin in
app/batchops.py, which follows app/core/controllers/batch_operations.py.
"""

import os
import re
import time, titletexts

from PyQt5.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import (QColor, QDesktopServices, QFont, QIcon, QIntValidator,
                         QKeySequence, QPainter, QPalette, QPen, QPixmap,
                         QPolygon)
from PyQt5.QtWidgets import (QAction, QApplication, QButtonGroup, QCheckBox, QComboBox,
                             QDialog,
                             QFileDialog, QFormLayout, QFrame,
                             QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMainWindow, QMenu,
                             QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea,
                             QShortcut, QSizeGrip, QSlider,
                             QSpinBox, QSplitter, QStackedWidget, QStyle,
                             QTableWidget, QTableWidgetItem, QToolButton,
                             QVBoxLayout, QWidget)

import agentremote
import alarmcomments    # 第 169 轮：$MNDSP_CMNT 的解析与「自动注释」开关都在它里面
import applog
import asbnmodels
import batchops
import bgcache
import config
import device as devicemod
import devicedlg
import feedback
import helpdialogs
import icons            # 复刻新增（第 93 轮）：原文 resources/icon/icons.py 的图标名清单
import lsfile
import loadingdialog    # 复刻新增（第 87 轮）：原文 ui/components/loading_dialog.py
import macros
import navigation
import programs
import maskdialog
import monitoritems
import monitortoken
import panels
import restart
import session
import syntaxrules
import theme
import transfer
import callpanel
import programcalls
import fileutils         # 第 97 轮：原文 app/core/utils.py 里那一摞小工具
import progdiff          # 上传是否同一份：跟原版一样走规范化比较
import progdiffdialog    # 复刻新增（第 65 轮）：程序版本比较窗口
import updater
import releasenotes      # 第 154 轮：原文 app/core/release_notes.py 的「本版更新内容」
import uploaddlg
import droppedpaths    # 复刻新增（第 64 轮）：拖拽文件/文件夹的处理
import saveformat      # 复刻新增（第 94 轮）：原文 ui/save_format_dialog.py 的保存格式对话框
import saveroute       # 复刻新增（第 94 轮）：原文 save_operations.py 的保存话术与落盘
import quickopen       # 复刻新增（第 95 轮）：原文 ui/components/quick_open.py 与
                       # main_window_parts/mainwindow_quick_open.py 的程序快速打开
import apppaths        # 复刻新增（第 95 轮）：快速打开认「是不是同一台设备」用它的键
import callsearch      # 复刻新增（第 96 轮）：原文 mainwindow_program_calls.py 的查询门与扫描
import startup         # 复刻新增（第 98 轮）：原文 main_window_parts/mainwindow_startup.py
                       # 的启动步骤表、就绪闸和启动耗时
import remoteopen      # 复刻新增（第 99 轮）：原文 main_window_parts/remote_open.py
                       # 的远程打开条子、12 秒看门狗与耗时记录

APP_NAME = "Code Studio"
APP_VERSION = config.APP_VERSION


def resolve_dark(mode=None):
    """Dark / Light / Auto -> whether the dark palette is used.

    ``Auto`` (the original's 跟随系统) asks the desktop for its window colour and
    picks the dark palette when that colour is dark, the same way the original's
    theme switch decides.
    """
    mode = mode or config.theme_mode()
    if mode == "Light":
        return False
    if mode == "Dark":
        return True
    window = QApplication.palette().color(QPalette.Window)
    return window.lightness() < 128



def make_app_icon(size=22):
    """A small mark of our own: rounded accent tile with three white dots."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QColor(theme.ACCENT))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(0, 0, size - 1, size - 1, 6, 6)
    painter.setBrush(QColor("#ffffff"))
    radius = max(1.5, size * 0.09)
    for index, fx in enumerate((0.30, 0.50, 0.70)):
        painter.drawEllipse(QPoint(int(size * fx), int(size * (0.34 if index != 1 else 0.30))),
                            int(radius), int(radius))
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(int(size * 0.26), int(size * 0.55), int(size * 0.48),
                            int(size * 0.12), 2, 2)
    painter.end()
    return QIcon(pixmap)


def glyph_icon(kind, color="#9a9a9a", size=16):
    """Small line drawings for the top bar (the original uses Fluent icons).

    Only shapes are drawn here — nothing is copied from the original's icon
    font: a folder for 文件, a pencil for 编辑, four tiles for 工具, a question
    mark for 帮助 and two links for 设备连接.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    edge = size - 1
    if kind == "folder":
        painter.drawRoundedRect(1, int(size * 0.30), edge - 2, int(size * 0.52), 2, 2)
        painter.drawLine(int(size * 0.16), int(size * 0.26), int(size * 0.44),
                         int(size * 0.26))
    elif kind == "edit":
        painter.drawLine(int(size * 0.22), int(size * 0.78), int(size * 0.74),
                         int(size * 0.26))
        painter.drawLine(int(size * 0.66), int(size * 0.18), int(size * 0.82),
                         int(size * 0.34))
        painter.drawLine(int(size * 0.22), int(size * 0.78), int(size * 0.34),
                         int(size * 0.74))
        painter.drawLine(int(size * 0.22), int(size * 0.78), int(size * 0.26),
                         int(size * 0.66))
    elif kind == "app":
        for x, y in ((1, 1), (int(size * 0.55), 1),
                     (1, int(size * 0.55)), (int(size * 0.55), int(size * 0.55))):
            painter.drawRoundedRect(x, y, int(size * 0.38), int(size * 0.38), 2, 2)
    elif kind == "help":
        painter.drawEllipse(1, 1, edge - 1, edge - 1)
        painter.drawArc(int(size * 0.34), int(size * 0.28), int(size * 0.32),
                        int(size * 0.32), 40 * 16, 300 * 16)
        painter.setBrush(QColor(color))
        painter.drawEllipse(int(size * 0.46), int(size * 0.68), 2, 2)
    elif kind == "link":
        painter.drawRoundedRect(1, int(size * 0.30), int(size * 0.52),
                                int(size * 0.40), 4, 4)
        painter.drawRoundedRect(int(size * 0.44), int(size * 0.30), int(size * 0.52),
                                int(size * 0.40), 4, 4)
    painter.end()
    return QIcon(pixmap)


def settings_icon(kind, color="#9a9a9a", size=16):
    """设置页每张卡左边那个 16×16 的小图标（# 复刻新增）。

    原程序的卡是 qfluentwidgets 的 SettingCard，__init__ 第一个参数就是图标，
    setting_interface.py 里每张卡都传了（FIF.PALETTE / FIF.ZOOM_IN /
    FIF.FONT_SIZE / AppIcon.LINE_NUMBERS / AppIcon.RESTART 等，见 MECHANICS
    §32 的对照表）。图标图形本身在库的图标字体里，这里按意思自己画线条形状，
    不复制那个字体。
    """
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
    if kind == "palette":                       # 外观：应用主题
        painter.drawRoundedRect(1, 1, edge - 1, edge - 1, 4, 4)
        painter.setBrush(QColor(color))
        for x, y in ((4, 5), (8, 5), (6, 9)):
            painter.drawEllipse(x, y, 2, 2)
    elif kind == "zoom":                        # 外观：界面缩放
        painter.drawEllipse(1, 1, 10, 10)
        painter.drawLine(11, 11, 14, 14)
        painter.drawLine(3, 6, 9, 6)
        painter.drawLine(6, 3, 6, 9)
    elif kind == "fontsize":                    # 编辑器：字体大小
        painter.drawLine(3, 13, 7, 2)
        painter.drawLine(12, 13, 8, 2)
        painter.drawLine(5, 9, 10, 9)
    elif kind == "numbers":                     # 编辑器：显示行号
        painter.drawLine(1, 4, 2, 4)
        painter.drawLine(1, 11, 2, 11)
        painter.drawLine(5, 4, 14, 4)
        painter.drawLine(5, 8, 14, 8)
        painter.drawLine(5, 12, 14, 12)
    elif kind == "markers":                     # 编辑器：显示行修改标记
        painter.drawLine(2, 1, 2, 14)
        painter.setBrush(QColor(color))
        painter.drawRect(4, 3, 3, 3)
        painter.drawRect(4, 10, 3, 3)
        painter.drawLine(9, 5, 14, 5)
        painter.drawLine(9, 12, 14, 12)
    elif kind == "fold":                        # 编辑器：打开时折叠非代码段
        painter.drawLine(3, 5, 7, 9)
        painter.drawLine(11, 5, 7, 9)
        painter.drawLine(3, 12, 11, 12)
    elif kind == "photo":                       # 编辑器：背景图片
        painter.drawRoundedRect(1, 2, edge - 1, edge - 3, 2, 2)
        painter.drawEllipse(9, 4, 3, 3)
        painter.drawLine(2, 12, 6, 7)
        painter.drawLine(6, 7, 9, 12)
    elif kind == "opacity":                     # 编辑器：背景透明度
        painter.drawRoundedRect(1, 2, edge - 1, edge - 3, 2, 2)
        wash = QColor(color)
        wash.setAlpha(70)
        painter.setBrush(wash)
        painter.setPen(Qt.NoPen)
        painter.drawRect(2, 3, 6, 9)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(1, 2, edge - 1, edge - 3, 2, 2)
    elif kind == "fit":                         # 编辑器：背景填充方式
        painter.drawRect(1, 2, edge - 1, edge - 3)
        painter.drawRect(4, 5, 8, 6)
    elif kind == "brush":                       # 编辑器：增强代码可读性
        painter.drawLine(6, 10, 13, 3)
        painter.setBrush(QColor(color))
        painter.drawPolygon(QPolygon([QPoint(2, 14), QPoint(5, 11), QPoint(2, 10)]))
    elif kind == "sync":                        # 网络与行为：自动同步
        painter.drawArc(2, 2, 11, 11, 40 * 16, 140 * 16)
        painter.drawArc(2, 2, 11, 11, 220 * 16, 140 * 16)
        painter.drawLine(10, 1, 12, 4)
        painter.drawLine(5, 11, 3, 14)
    elif kind == "stopwatch":                   # 网络与行为：FTP 操作超时
        painter.drawEllipse(2, 3, 11, 11)
        painter.drawLine(6, 1, 9, 1)
        painter.drawLine(7, 8, 7, 5)
        painter.drawLine(7, 8, 10, 10)
    elif kind == "document":                    # 日志：自动记录日志
        painter.drawPolyline(QPolygon([QPoint(3, 1), QPoint(9, 1), QPoint(12, 4),
                                      QPoint(12, 14), QPoint(3, 14), QPoint(3, 1)]))
        painter.drawLine(9, 1, 9, 4)
        painter.drawLine(9, 4, 12, 4)
        painter.drawLine(5, 8, 10, 8)
        painter.drawLine(5, 11, 10, 11)
    elif kind == "download":                    # 日志：导出调试日志
        painter.drawLine(7, 1, 7, 9)
        painter.drawLine(4, 6, 7, 9)
        painter.drawLine(10, 6, 7, 9)
        painter.drawLine(2, 12, 13, 12)
    elif kind == "restart":                     # 日志：重启并终端输出日志
        painter.drawArc(1, 1, 13, 13, 60 * 16, 260 * 16)
        painter.drawLine(11, 1, 13, 3)
        painter.drawLine(13, 1, 13, 3)
    elif kind == "comment":                     # 复刻新增的那张：淡化显示注释
        painter.drawRoundedRect(1, 2, edge - 1, 9, 3, 3)
        painter.drawLine(4, 11, 4, 14)
        painter.drawLine(4, 14, 7, 11)
    painter.end()
    return QIcon(pixmap)


# --------------------------------------------------------------------- top bar
class TopBar(QFrame):
    """The window's one and only 50 px top bar.

    The original has no separate title row: toolbar.py:44 makes a single bar of
    fixed height 50 holding the logo, 设备连接, the four menus and the three
    window buttons, and mainwindow_layout.py's _initUISteps reserves the top
    50 px for it (setContentsMargins(0, 50, 0, 0)).
    """

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.setObjectName("Toolbar")                 # toolbar.py:21
        self.window_ref = window
        self._drag_offset = None
        self.setFixedHeight(50)                       # toolbar.py:44

        row = QHBoxLayout(self)
        row.setContentsMargins(15, 0, 0, 0)           # toolbar.py:44
        row.setSpacing(0)

        # _initLogo (toolbar.py:67): the mark is 32 px, then 20 px of air.
        # The original's mark is its own logo, so ours is drawn here instead.
        logo = QLabel()
        logo.setObjectName("TopLogo")
        logo.setPixmap(make_app_icon(32).pixmap(32, 32))
        logo.setFixedSize(32, 32)
        row.addWidget(logo)
        row.addSpacing(20)

        self.connect_button = QPushButton("设备连接")
        self.connect_button.setObjectName("Primary")
        self.connect_button.setIcon(glyph_icon("link", "#ffffff"))
        self.connect_button.setIconSize(QSize(16, 16))   # toolbar.py:89
        self.connect_button.setFixedWidth(130)        # toolbar.py:89
        row.addWidget(self.connect_button)

        self.menu_buttons = {}
        for name, mark in (("文件", "folder"), ("编辑", "edit"),
                           ("工具", "app"), ("帮助", "help")):
            button = QPushButton(name)
            button.setObjectName("MenuButton")
            button.setIcon(glyph_icon(mark, "#9a9a9a"))
            button.setIconSize(QSize(16, 16))
            button.setFixedWidth(100)                 # toolbar.py:177 etc.
            row.addWidget(button)
            self.menu_buttons[name] = button

        row.addStretch(1)

        # toolbar.py:89 — the update button only appears when one is available.
        self.update_button = QPushButton("下载更新")
        self.update_button.setObjectName("Ghost")
        self.update_button.setVisible(False)
        row.addWidget(self.update_button)

        # toolbar.py:477 setDownloadButtonState 认的三条动作（_initFileMenu 建的）：
        # 下载全部到本地（TP）/（LS）、备份所有文件到本地。菜单建好之后由
        # MainWindow._build_menus 挂上来，这里先占位，免得方法里 get 不到。
        self.actionDownloadAllTP = None
        self.actionDownloadAll = None
        self.actionBackupAll = None

        row.addWidget(self._window_button("—", "最小化", "WindowButton",
                                          window.showMinimized))
        row.addWidget(self._window_button("☐", "最大化", "WindowButton",
                                          self._toggle_maximise))
        row.addWidget(self._window_button("✕", "关闭", "CloseButton",
                                          window.close))

    def setDownloadButtonState(self, kind, downloading, text=None):
        """更新下载/备份动作状态。kind: 'ls' | 'tp' | 'backup'"""
        mapping = {"tp": self.actionDownloadAllTP, "ls": self.actionDownloadAll,
                   "backup": self.actionBackupAll}
        default_text = {"tp": "下载全部到本地（TP）", "ls": "下载全部到本地（LS）",
                        "backup": "备份所有文件到本地"}
        action = mapping.get(kind)
        if action is None:
            return
        action.setEnabled(not downloading)
        action.setText(text if (downloading and text) else default_text.get(kind))

    def _window_button(self, text, tooltip, name, slot):
        button = QPushButton(text)
        button.setObjectName(name)
        button.setToolTip(tooltip)
        button.setFixedSize(40, 40)                   # toolbar.py:339
        button.clicked.connect(slot)
        return button

    def _toggle_maximise(self):
        if self.window_ref.isMaximized():
            self.window_ref.showNormal()
        else:
            self.window_ref.showMaximized()

    # the window is frameless, so the bar's empty space is its drag handle
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # title_bar.py:13 — the original hands the drag to Windows itself
            # (startSystemMove); the offset below is the fallback.
            handle = self.window_ref.windowHandle()
            if handle is not None and handle.startSystemMove():
                self._drag_offset = None
            else:
                self._drag_offset = (event.globalPos()
                                     - self.window_ref.frameGeometry().topLeft())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton \
                and not self.window_ref.isMaximized():
            self.window_ref.move(event.globalPos() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self._toggle_maximise()
        super().mouseDoubleClickEvent(event)


# ------------------------------------------------------------------ status bar
def _format_robot_version(version):
    """原文 StatusBar._formatRobotVersion：能转成正数就用最短写法，否则原文，空的写「未知」。"""
    try:
        number = float(version)
    except (TypeError, ValueError):
        text = "" if version is None else str(version).strip()
        return text or "未知"
    if number > 0:
        return format(number, "g")
    return "未知"


class StatusBar(QFrame):
    def __init__(self, dark=True, parent=None):
        super().__init__(parent)
        self.dark = dark
        self.setObjectName("StatusBar")
        self.setFixedHeight(32)                       # status_bar.py:10
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 6, 0)
        row.setSpacing(10)
        self.device = QLabel("● 未连接设备")
        # status_bar.py:17 paints #888 (dark) / #666 (light) first, then
        # _updateDeviceStatusStyle (line 93) repaints #999999 / #666666.
        self.device.setStyleSheet("color: %s;" % theme.palette(dark)["status_idle"])
        self.ftp = QLabel("FTP：--")
        self.ftp.setObjectName("Dim")
        self.cursor = QLabel("行 1，列 1")
        self.cursor.setObjectName("Dim")
        self.app = QLabel("%s  %s" % (APP_NAME, APP_VERSION))
        self.app.setObjectName("Dim")
        self.settings_button = QPushButton("⚙")
        self.settings_button.setObjectName("IconButton")
        self.settings_button.setToolTip("设置")
        self.settings_button.setFixedSize(22, 22)
        self.update_button = QPushButton("⟳")
        self.update_button.setObjectName("IconButton")
        self.update_button.setToolTip("检查更新")
        self.update_button.setFixedSize(22, 22)
        self.feedback_button = QPushButton("✉")
        self.feedback_button.setObjectName("IconButton")
        self.feedback_button.setToolTip("问题反馈")
        self.feedback_button.setFixedSize(22, 22)
        for widget in (self.device, self.ftp, self.cursor):
            row.addWidget(widget)
        row.addStretch(1)
        row.addWidget(self.app)
        row.addWidget(self.settings_button)
        row.addWidget(self.update_button)
        row.addWidget(self.feedback_button)
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        row.addWidget(grip, 0, Qt.AlignBottom | Qt.AlignRight)

    def set_connected(self, name, ip="", version="", ftp_ok=True):
        """原文 StatusBar.setDeviceStatus：已连接：名称 - IP - 版本，FTP 单独上色。"""
        ok = "#3fb950" if self.dark else "#2da44e"
        idle = "#999999" if self.dark else "#666666"
        bad = "#ff7b72" if self.dark else "#cf222e"
        self._link = (name or "", ip or "", version, bool(ftp_ok))
        if name:
            version_text = _format_robot_version(version)
            text = "● 已连接：%s - %s - %s" % (name, ip, version_text)
            self.device.setText(text)
            self.device.setToolTip(text)
            self.device.setStyleSheet("color: %s; font-weight: 600;" % ok)
            self.ftp.setText("FTP")
            self.ftp.setStyleSheet("color: %s; font-weight: 600;" % (ok if ftp_ok else bad))
            self.ftp.setToolTip("FTP 写入权限测试通过" if ftp_ok else "FTP 写入权限测试未通过")
        else:
            self.device.setText("● 未连接设备")
            self.device.setToolTip("")
            self.device.setStyleSheet("color: %s;" % idle)
            self.ftp.setText("FTP")
            self.ftp.setStyleSheet("color: %s;" % idle)
            self.ftp.setToolTip("")

    def apply_theme(self, dark):
        """换主题后按新配色重画设备状态（# 复刻新增，第 24 轮）。

        原程序每次换主题是整个窗口重建的，所以状态栏颜色总跟着主题走；复刻这边
        状态栏一直在，得自己重画一遍。只换颜色、不动文字，免得把「连接失败」
        这类信息按成「未连接设备」。
        """
        self.dark = bool(dark)
        name, ip, version, ftp_ok = getattr(self, "_link", ("", "", "", True))
        if name:
            self.set_connected(name, ip, version, ftp_ok)
        else:
            self.set_connected("")


# ------------------------------------------------------------------------- dialogs
# 原程序 setting_interface.py 的常量池（initLogGroup / onAutoRecordLogChanged /
# exportDebugLogs 三处），逐字照抄：
LOG_ON_LINE = "已开启自动记录日志"
LOG_OFF_LINE = "用户关闭了自动记录日志"
LOG_ON_BAR = ("日志已开启", "新的运行日志会继续写入日志文件。", 2500)
LOG_OFF_BAR = ("日志已关闭", "后续运行日志将不再写入日志文件。", 2500)
EXPORT_DONE_TITLE = "导出成功"
EXPORT_DONE_PREFIX = "日志已导出至: "
EXPORT_FAIL_TITLE = "导出失败"
EXPORT_FAIL_FMT = "导出日志失败: {}"
# 导出成功 / 失败的提示停留毫秒（原文 setting_interface.py:376 常量 3000）
EXPORT_BAR_MS = 3000
# 数值输入框里填了不是整数的东西（原文 _onEditingFinished 第 54 行的 logger.debug）
INVALID_FMT = "设置输入无效: {}, 错误: {}"
# 背景图片选择框的过滤串（原文 setting_interface.py:108 chooseImage 的第三个参数）
BG_IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp *.heic *.heif);;All Files (*)"
# 选图失败那条信息条的标题与停留时间（原文 chooseImage 的 InfoBar.error）
BG_FAIL_TITLE = "背景图片设置失败"
BG_FAIL_FMT = "设置编辑器背景图片失败: {}"
BG_FAIL_MS = 3500
# 换缩放后那条信息条的标题、正文与停留时间（原文 showRestartTooltip，第 553 行）
SCALE_BAR = ("需要重启", "缩放设置将在重启软件后生效", 3000)
# 重启失败的提示停留毫秒（原文 setting_interface.py:411 常量 3000）
RESTART_FAIL_MS = 3000
SETTINGS_W = 800          # setting_dialog.py 常量池
SETTINGS_H = 600
SETTINGS_MIN_H = 400


class SwitchButton(QWidget):
    """一个小开关，手绘的（# 复刻新增）。

    原程序的开关卡用界面库自带的 SwitchButton（40×22 的槽 + 白色圆点）；这里用纯
    Qt 画一个样子和手感一致的，省得为了一个控件再引一份依赖。
    """

    toggled = pyqtSignal(bool)

    TRACK_W = 40
    TRACK_H = 22
    KNOB = 16

    def __init__(self, checked=False, dark=True, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self.dark = dark
        self.setFixedSize(self.TRACK_W, self.TRACK_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        checked = bool(checked)
        if checked == self._checked:
            return
        self._checked = checked
        self.update()
        self.toggled.emit(checked)

    def setDark(self, dark):
        self.dark = bool(dark)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.setChecked(not self._checked)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.setChecked(not self._checked)
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        radius = self.TRACK_H / 2.0
        if self._checked:
            painter.setBrush(QColor(theme.ACCENT))
        else:
            painter.setBrush(QColor("#4a4a4a" if self.dark else "#c9c9c9"))
        painter.drawRoundedRect(QRectF(0, 0, self.TRACK_W, self.TRACK_H), radius, radius)
        knob_x = self.TRACK_W - self.KNOB - 3 if self._checked else 3
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(knob_x, 3, self.KNOB, self.KNOB))
        painter.end()


class IntField(QLineEdit):
    """只收整数的输入框（# 复刻新增）。

    原程序「FTP 操作超时」那张卡是 LineEditSettingCard，卡里那根 lineEdit 挂了
    QIntValidator(1, 6000)（setting_interface.py:296），而且**只在 editingFinished
    时提交**：它的 `_onTextEdited`（第 51 行）是个空函数，真正干活的是
    `_onEditingFinished`（第 54 行）——`int(text)`，不合法就记一条 debug 再把旧值
    放回输入框，合法就把值写进配置并 save。复刻照这条走：打字期间不提交，回车或
    离开输入框才算数。接口仍和 QSpinBox 同名（value / setValue / valueChanged），
    设置页其余代码不用改。
    """

    valueChanged = pyqtSignal(int)

    def __init__(self, low=1, high=6000, value=None, parent=None):
        super().__init__(parent)
        self.low = int(low)
        self.high = int(high)
        self.setValidator(QIntValidator(self.low, self.high, self))
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._current = self._clamp(self.low if value is None else int(value))
        self.setText(str(self._current))
        # 原文连的是 editingFinished；textEdited 对应的槽是空函数
        self.editingFinished.connect(self._finished)

    def _clamp(self, number):
        return max(self.low, min(self.high, int(number)))

    def value(self):
        """现在框里的值；框里不是整数就用上一次提交的那个。"""
        try:
            return self._clamp(int(self.text().strip()))
        except ValueError:
            return self._current

    def setValue(self, number):
        self._current = self._clamp(number)
        self.setText(str(self._current))

    def _finished(self):
        """回车或离开输入框（原程序 _onEditingFinished，第 54 行）。"""
        text = self.text().strip()
        try:
            number = int(text)
        except ValueError:
            # 原文：logger.debug('设置输入无效: {}, 错误: {}')，再把旧值写回去
            applog.write(INVALID_FMT.format(text, "不是整数"), "DEBUG")
            self.setText(str(self._current))
            return
        number = self._clamp(number)
        if str(number) != text:
            self.setText(str(number))
        if number == self._current:
            return
        self._current = number
        self.valueChanged.emit(number)



class _CardColumn(QVBoxLayout):
    """一组卡往下排（# 复刻新增）。

    原程序这层是 qfluentwidgets 的 ExpandLayout：卡一张接一张往下摞，间距没
    自己设过（原文只调了 addWidget），所以用的是 Qt 样式的默认间距 —— 这里
    也不调 setSpacing，跟它一样。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)

    def addRow(self, *args):
        """一行内容：一个控件，或者「标签 + 控件」。"""
        if len(args) == 1:
            self.addWidget(args[0])
            return
        text, widget = args
        row = QWidget()
        # 这种「标签 + 控件」的一行只用在复刻自己加的两组里，不算原程序那种
        # 70 px 的卡，所以给了另一个名字，免得跟 OptionCard 混在一起数（# 复刻新增）
        row.setObjectName("OptionRow")
        line = QHBoxLayout(row)
        line.setContentsMargins(16, 0, 16, 0)
        line.setSpacing(16)
        if text:
            label = QLabel(text)
            label.setObjectName("CardTitle")
            line.addWidget(label)
        line.addWidget(widget, 1)
        self.addWidget(row)


class SettingsDialog(maskdialog.MaskDialogBase):
    """设置窗（原程序 app/ui/settings/setting_interface.py）。

    六组，标题和先后顺序照原程序：原文四组「外观」「编辑器」「网络与行为」
    「日志」在前（按 initAppearanceGroup 第 193 行 → initEditorGroup 第 218 行 →
    initNetworkGroup 第 296 行 → initLogGroup 第 320 行的顺序建），复刻自己加的
    「界面布局」「更新」两组排在后面。每张卡的标题、说明、控件类型、默认值与可选
    值都是原文抄来的。

    第 22 轮按原文把这一页的外观数字核了一遍：分组是没有外框的 SettingCardGroup
    （20 号组名 + 12 px 空隙 + 一列卡，边距和间距都是 0），每张卡固定高 70、
    横向边距 (16, 0, 16, 0)，滚动层 objectName 是 scrollWidget、边距 0、
    横向滚动条常关，标题「设置」20 号 DemiBold、右上角关闭按钮 30×30。
    依据见 MECHANICS.md §28。

    第 32 轮把外壳再对了一遍（依据见 MECHANICS.md §38）：原文这一页最外层
    本身就是滚动区，对象名是 settingInterface（里面装内容的那层才叫 scrollWidget）；
    滚动层那条样式原文写的是 background-color，不是简写；关闭按钮的图标是 12×12。
    原文只有「外观」「编辑器」「网络与行为」「日志」四组（SettingInterface.__init__
    第 167 行只调这四个 init…Group），没有「关于」组，也没有「快捷键」组。

    第 33 轮把 setting_dialog 的 __init__ 整个反汇编读了（§39），外壳的边距/尺寸
    以反汇编为准：viewLayout 四边都是 20、行距 15；titleLayout 四边 0、行距 10；
    内容框 setFixedSize(800, 600)；最小高 400 落在设置页（settingInterface）身上，
    不在窗口上 —— 所以第 32 轮说的「(20, 15, 20, 15) + 行距 12 + 标题行下边距 10」
    三处都不对，已按反汇编改掉。

    与原程序的差别（都写进了 CHANGELOG.md 与 MECHANICS.md）：原程序的卡是
    fluent 库的 SettingCard，这里是自画的 OptionCard（同样 70 px 高，但没有
    左边那个 16×16 的小图标，卡与卡之间画的是一条浅分隔线而不是圆角底色块）；
    「淡化显示注释」是复刻自己的开关，原程序没有。

    第 34 轮修掉的是最后一处结构差异：原文的设置窗不是独立窗口，而是盖在主窗口
    上的一层遮罩（qfluentwidgets 的 MaskDialogBase，见 maskdialog.py）。现在复刻
    也是：整层铺满主窗口、背后压暗 rgb(0,0,0,76)、中间一块 800×600 的面板
    （对象名 centerWidget）带投影，面板里面才是 20 边距、15 行距、标题行 0/10。
    原文每层都有淡入淡出（200 ms / 100 ms），这里照做。
    """

    def __init__(self, window, parent=None):
        # 第 34 轮：原文的设置窗是盖在主窗口上的一层遮罩（qfluentwidgets 的
        # MaskDialogBase，见 maskdialog.py 与 MECHANICS.md §40）—— 背后压暗、
        # 面板 800×600 居中、面板带投影。所以父窗口必须给它，遮罩才铺得对。
        super().__init__(parent or window)
        self.setWindowTitle("设置")
        # 原程序 SettingDialog.__init__ 的反汇编（第 33 轮，见 MECHANICS.md §39）：
        #     self.widget.setFixedSize(800, 600)
        #     self.settingInterface.setMinimumHeight(400)
        # self.widget 就是遮罩层里那块居中面板（对象名 centerWidget），所以 800×600
        # 是面板的尺寸，不是窗口的 —— 窗口现在铺满主窗口。
        self.widget.setFixedSize(SETTINGS_W, SETTINGS_H)
        self.window_ref = window

        body = QWidget()
        # 原文 SettingInterface.__init__（第 167 行）：滚动区里这一层是 ExpandLayout，
        # 边框、边距、间距一次都没调过 —— 所以卡是贴着设置页左右边的，
        # 组与组之间用 Qt 样式的默认间距，这个对象名原文也给了：scrollWidget。
        body.setObjectName("scrollWidget")
        groups = QVBoxLayout(body)
        groups.setContentsMargins(0, 0, 0, 0)

        # ---- 外观 ----------------------------------------------------
        # 原程序 initAppearanceGroup（setting_interface.py:193）就两张卡，都是
        # OptionsSettingCard：左边标题加说明，右边是当前选中的文字和一个展开箭头，
        # 点开才看到一列单选（浅色/深色/跟随系统、100%/125%/150%/自动）。
        look = self._group(groups, "外观")
        mode = getattr(window, "theme_mode", config.theme_mode())
        if mode not in config.THEME_VALUES:
            mode = "Dark"
        self.theme_group, self.theme_choice = self._options_card(
            look, "应用主题", "调整应用的外观颜色", config.THEME_VALUES,
            [config.THEME_LABELS[name] for name in config.THEME_VALUES], mode,
            icon="palette")
        self.scale_group, self.scale_choice = self._options_card(
            look, "界面缩放", "调整界面元素的大小", config.SCALE_VALUES,
            [config.SCALE_LABELS[name] for name in config.SCALE_VALUES],
            config.dpi_scale(), icon="zoom")

        # ---- 编辑器 --------------------------------------------------
        # 原程序 initEditorGroup（setting_interface.py 第 218 行）是八张卡，顺序固定：
        # 字体大小（滑杆）、显示行号、显示行修改标记、打开时折叠非代码段（开关）、
        # 背景图片（路径 + 选择/清除）、背景透明度（滑杆）、背景填充方式（下拉）、
        # 增强代码可读性（开关）。标题与说明一字不改。
        editor = self._group(groups, "编辑器")
        self.size_box = self._range_card(
            editor, "字体大小", "调整代码显示的字号", 12, 24, window.font_px,
            icon="fontsize")
        self.numbers_box = self._switch_card(
            editor, "显示行号", "在编辑器左侧显示行号", window.show_numbers,
            icon=icons.AppIcon.LINE_NUMBERS)
        self.markers_box = self._switch_card(
            editor, "显示行修改标记", "在编辑器左侧显示未上传和已上传的行变化",
            bool(config.get("Editor/ChangeMarkers", True)),
            icon=icons.AppIcon.LINE_CHANGE_MARKERS)
        self.fold_box = self._switch_card(
            editor, "打开时折叠非代码段",
            "打开新程序时自动折叠 ATTR、APPL、POS 等非代码段",
            bool(config.get("Editor/AutoFoldNonCode", False)), icon="fold")
        self.image_label, self.image_browse, self.image_clear = self._path_card(
            editor, "背景图片", "", config.get("Editor/BackgroundImage", ""),
            icon="photo")
        self.opacity_box = self._range_card(
            editor, "背景透明度", "调整背景图片显示强度", 0, 100,
            int(config.get("Editor/BackgroundOpacity", 20) or 0), icon="opacity")
        self.fit_box = self._combo_card(
            editor, "背景填充方式", "设置背景图片在编辑区中的显示方式",
            ("cover", "contain", "stretch", "center", "tile"),
            ("填充", "适应", "拉伸", "居中", "平铺"),
            config.get("Editor/BackgroundFit", "cover"), icon="fit")
        self.overlay_box = self._switch_card(
            editor, "增强代码可读性", "叠加主题遮罩，降低背景对代码文字的干扰",
            bool(config.get("Editor/BackgroundOverlay", True)), icon="brush")
        # 这一张是复刻自己的：原程序没有「淡化显示注释」，我们做得到就留着
        self.comments_box = self._switch_card(
            editor, "淡化显示注释",
            "注释用更暗的颜色显示，读代码时更醒目（复刻新增的开关）",
            window.dim_comments, icon="comment")
        # 原程序 BackgroundImageSettingCard：按钮就「选择」和「清除」两个字
        self.image_browse.clicked.connect(self._choose_background)
        self.image_clear.clicked.connect(self._clear_background)
        self._show_background_path(config.get("Editor/BackgroundImage", ""))

        # ---- 网络与行为 ----------------------------------------------
        # 原程序 initNetworkGroup（setting_interface.py:296）就两张卡：
        # 自动同步是开关，FTP 操作超时是输入框 + QIntValidator(1, 6000)。
        network = self._group(groups, "网络与行为")
        self.sync_box = self._switch_card(
            network, "自动同步", "连接机器人成功后自动同步程序",
            bool(config.get("Network/AutoSync", True)), icon="sync")
        self.ftp_box = self._int_card(
            network, "FTP 操作超时", "所有 FTP 操作的超时时间（秒）",
            1, 6000, int(config.get("Network/FtpTimeout", 5) or 5),
            icon="stopwatch")

        # ---- 日志 ----------------------------------------------------
        # 原程序 initLogGroup（setting_interface.py:320）是三张卡：
        # 自动记录日志（开关）、导出调试日志（按钮「导出」）、
        # 重启并终端输出日志（按钮「重启」）。
        log_group = self._group(groups, "日志")
        self.log_box = self._switch_card(
            log_group, "自动记录日志", "开启后自动写入日志文件，可在运行中动态生效",
            bool(config.get("Log/AutoRecord", False)), icon="document")
        self.export_button = QPushButton("导出")
        self.export_button.clicked.connect(self._export_logs)
        self._action_card(log_group, "导出调试日志",
                          "将当前日志目录打包为 zip，便于排查问题",
                          self.export_button, icon="download")
        self.restart_button = QPushButton("重启")
        self.restart_button.clicked.connect(self._restart_with_console)
        self._action_card(log_group, "重启并终端输出日志",
                          "重启软件，并在新的终端窗口中输出实时日志",
                          self.restart_button, icon=icons.AppIcon.RESTART)

        # ---- 界面布局（# 复刻新增：原程序设置页没有这一组，放在原文四组后面）----
        layout_group = self._group(groups, "界面布局")
        self.dock_box = QComboBox()
        self.dock_box.addItems(["底部", "右侧"])
        self.dock_box.setCurrentIndex(0 if window.monitor_bottom else 1)
        layout_group.addRow("监控面板位置", self.dock_box)
        layout_group.addRow("", self._hint("打开程序时监控面板停靠的位置（复刻新增）"))

        # ---- 更新（# 复刻新增：原程序设置页没有这一组，放在最后）------------------------
        update_group = self._group(groups, "更新")
        self.start_check_box = QCheckBox("启动时检查更新")
        self.start_check_box.setChecked(bool(config.get("Update/CheckOnStartup", False)))
        self.start_check_box.setToolTip("关闭时程序启动后不会自己去读更新，也不会弹窗")
        update_group.addRow("", self.start_check_box)
        update_group.addRow("", self._hint(
            "关闭时程序放着自己跑也不会弹出任何窗口；要检查就点状态栏的 ⟳（复刻新增）"))
        self.feed_edit = QLineEdit()
        self.feed_edit.setPlaceholderText("例如 example.com/latest.json")
        self.feed_edit.setText(config.feed_url())
        update_group.addRow("更新接口地址", self.feed_edit)
        update_group.addRow("", self._hint(
            "留空则读程序目录的 updates\\latest.json；本复刻不内置更新服务器（复刻新增）"))

        scroll = QScrollArea()
        # 原文 SettingInterface.__init__（第 167 行）里这一层滚动区自己是
        # setObjectName('settingInterface')，里头装内容的那一层是 'scrollWidget'
        # （常量池 'settingInterface'、'scrollWidget' 两个字符串）。复刻没有中间
        # 那一层界面类，滚动区自己就叫 settingInterface（第 32 轮对齐）。
        scroll.setObjectName("settingInterface")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        # 原文那条样式一字不改照抄（常量池里是一个三行字符串，缩进也在里面）：
        # QScrollArea 无边框、背景透明，#scrollWidget 背景透明。注意原文写的是
        # background-color，不是简写 background（第 32 轮按常量池改回来）。
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { border: none; background-color: transparent; }"
            " QWidget#scrollWidget { background-color: transparent; }")
        scroll.setMinimumHeight(SETTINGS_MIN_H)   # 原文 settingInterface.setMinimumHeight(400)
        scroll.setWidget(body)

        # 原程序这层壳（setting_dialog.py）是：标题「设置」在左、关闭按钮在右，
        # 而 MessageBoxBase 自带的那排按钮被 buttonGroup.hide() 整行隐藏 ——
        # 所以原程序没有「确定/取消」，卡片一改就存，只靠右上角 ✕ 关窗。
        # 这一层的边距和间距原文是自己设的（第 33 轮读反汇编）：
        #     self.viewLayout.setContentsMargins(20, 20, 20, 20)
        #     self.viewLayout.setSpacing(15)
        # 库里的 MessageBoxBase 先设过 setSpacing(12)，这里又被改成 15 —— 生效的是
        # 四边 20、行距 15（第 32 轮把 20/15 当成「左右 20、上下 15」了，此处作废）。
        # 第 34 轮：这一层是面板（原文 MessageBoxBase 的 viewLayout，挂在
        # 自带的 widget 上）——所以布局的宿主是 self.widget，不是这个窗口。
        outer = QVBoxLayout(self.widget)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(15)
        # 标题行照原文：四边都不留白，靠行内间距 10 把标题、弹簧和关闭按钮分开
        #     self.titleLayout.setContentsMargins(0, 0, 0, 0)
        #     self.titleLayout.setSpacing(10)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(10)
        title = QLabel("设置")
        title.setObjectName("DialogTitle")
        # 原文用的是 SubtitleLabel('设置')：库里 SubtitleLabel.getFont 是 20 号字 +
        # DemiBold。字号写在 theme.py 的 QLabel#DialogTitle 规则里（20 px），字重
        # 得留在这儿 —— 样式表里写了字重就会盖掉 setFont 设的字重
        title_font = title.font()
        title_font.setWeight(QFont.DemiBold)
        title.setFont(title_font)
        head.addWidget(title)
        head.addStretch(1)
        close_button = QToolButton()
        close_button.setObjectName("DialogClose")
        close_button.setText(u"\u2715")
        close_button.setFixedSize(30, 30)
        close_button.setToolTip("关闭")
        close_button.clicked.connect(self.reject)
        head.addWidget(close_button)
        outer.addLayout(head)
        outer.addWidget(scroll, 1)
        # 原文把内容框定成 800×600 之后窗口就不可缩放了，所以第 23 轮加的那条
        # 「按内容量最小宽度」的补丁现在只在一种情况下还有用：万一以后加了更宽的卡，
        # 内容撑过 800 时就不该再定死，改成往上放宽到内容宽度（第 33 轮）。
        narrowest = body.minimumSizeHint().width()
        narrowest += (outer.contentsMargins().left()
                      + outer.contentsMargins().right()
                      + scroll.verticalScrollBar().sizeHint().width())
        if narrowest > SETTINGS_W:
            # 第 34 轮：定尺寸的是面板，所以放宽也放宽在面板上
            self.widget.setMinimumWidth(narrowest)
        # 每张卡一改就生效（原程序靠 SwitchSettingCard 之类的信号直接写配置）
        for signal in self._live_signals():
            signal.connect(self._apply_live)

    # -- 小工具 -------------------------------------------------------
    def _group(self, parent_layout, title):
        """一组卡（照原程序 qfluentwidgets 的 SettingCardGroup.__init__，第 15 行）。

        原文这一组只有三样东西：一行 20 号字的标题、标题下 12 px 空隙、再往下
        一列卡；没有外框、没有内边距（vBoxLayout 的边距和间距都是 0），所以卡
        是贴着设置页左右边的。返回的 _CardColumn 既能放做好的卡（addRow(卡)），
        也能放一行「标签 + 控件」（addRow(文字, 控件)）。
        """
        block = QWidget()
        block.setObjectName("SettingCardGroup")
        column = QVBoxLayout(block)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        heading = QLabel(title)
        heading.setObjectName("GroupTitle")
        # 原文 setFont(self.titleLabel, 20)：20 号字，没另外加粗。字号和字重都写在
        # theme.py 的 QLabel#GroupTitle 规则里（设置样式表会盖掉 setFont，写在
        # 一处才看得见真值）
        column.addWidget(heading)
        column.addSpacing(12)      # 原文 vBoxLayout.addSpacing(12)
        cards = _CardColumn()
        column.addLayout(cards, 1)
        parent_layout.addWidget(block)
        return cards

    def _hint(self, text):
        label = QLabel(text)
        label.setObjectName("Dim")
        label.setWordWrap(True)
        return label

    def _options_card(self, form, title, description, values, labels, current,
                      icon=None):
        """一张选项卡（原程序 OptionsSettingCard，setting_interface.py:193）。

        收起时是一行：左边标题和说明，右边当前选中的文字加一个展开箭头；
        点箭头才摊开一列单选。返回 (按钮组, 右边那个显示当前值的标签)。
        """
        card = QWidget()
        card.setObjectName("OptionCard")
        column = QVBoxLayout(card)
        column.setContentsMargins(0, 8, 0, 8)
        column.setSpacing(6)

        head = QHBoxLayout()
        # 原文 SettingCard 的行内边距是 (16, 0, 16, 0)：图标从 16 开始，
        # 展开后那一列单选的左边距 48 = 16 + 16（图标）+ 16（间距），对得上
        head.setContentsMargins(16, 0, 16, 0)
        head.setSpacing(0)
        stamp = self._card_icon(icon)
        if stamp is not None:
            head.addWidget(stamp)
            head.addSpacing(16)
        words = QVBoxLayout()
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(2)
        name_label = QLabel(title)
        name_label.setObjectName("CardTitle")
        words.addWidget(name_label)
        words.addWidget(self._hint(description))
        head.addLayout(words, 1)
        choice = QLabel("")
        # 原文 OptionsSettingCard.__init__（库里 options_setting_card.py 第 18 行）：
        # choiceLabel.setObjectName('titleLabel') —— 右边这行「当前值」和卡片标题
        # 用同一个 objectName，也就是走标题那一档样式，不是灰色说明文字。
        # 复刻没有 fluent 库，改由样式表里 #Choice 那条对齐标题。
        choice.setObjectName("Choice")
        # 原文 HeaderSettingCard.addWidget（库里 expand_setting_card.py 第 129 行）：
        # 值标签后面先 addSpacing(19)，再放展开箭头，箭头后面 addSpacing(8)；
        # 值标签前面不留固定空隙，靠左边文字的 stretch 把它顶到右边。
        head.addWidget(choice)

        arrow = QToolButton()
        arrow.setObjectName("CardArrow")
        arrow.setCheckable(True)
        arrow.setText(u"\u25be")
        arrow.setToolTip("展开")
        head.addSpacing(19)
        head.addWidget(arrow)
        head.addSpacing(8)

        body = QWidget()
        body.setVisible(False)
        choices = QVBoxLayout(body)
        # 原文 OptionsSettingCard 的 viewLayout：边距 (48, 18, 0, 18)、间距 19
        choices.setContentsMargins(48, 18, 0, 18)
        choices.setSpacing(19)
        group = QButtonGroup(card)
        for value, label in zip(values, labels):
            button = QRadioButton(label)
            button.setProperty("configValue", value)
            group.addButton(button)
            choices.addWidget(button)

        column.addLayout(head)
        column.addWidget(body)
        # 收起时就是原文 SettingCard 的一行 70 px；展开时卡自己长高
        # （原文 ExpandSettingCard 靠 spaceWidget 的高度撑开，只有普通卡才死高 70）
        card.setFixedHeight(70)

        def paint(checked_button):
            if checked_button is not None:
                choice.setText(checked_button.text())
                choice.adjustSize()

        def toggle(opened):
            body.setVisible(opened)
            if opened:
                card.setMaximumHeight(16777215)      # QWIDGETSIZE_MAX：不再限制高度
                card.setMinimumHeight(70)
            else:
                card.setFixedHeight(70)
            card.adjustSize()
            arrow.setText(u"\u25b4" if opened else u"\u25be")
            arrow.setToolTip("收起" if opened else "展开")

        def pick(value):
            for button in group.buttons():
                checked = button.property("configValue") == value
                button.setChecked(checked)
                if checked:
                    paint(button)

        arrow.toggled.connect(toggle)
        group.buttonToggled.connect(lambda button, on: on and paint(button))
        pick(current)
        form.addRow(card)
        return group, choice

    # -- 原程序 qfluentwidgets 那几种卡片的复刻（# 复刻新增）----------------
    def _card_icon(self, kind):
        """卡左边那个 16×16 的小图标；没给种类就返回 None（# 复刻新增）。

        第 93 轮起两种传法都收：原文那种 ``icons.AppIcon.LINE_NUMBERS``
        （经 ``icons.card_icon_kind`` 换成自绘形状名），以及复刻自己加的形状名
        （``"fontsize"``、``"photo"`` 这些，原文那边是 FIF 里的图标，另算一套）。
        """
        if not kind:
            return None
        stamp = QLabel()
        stamp.setObjectName("CardIcon")
        stamp.setFixedSize(16, 16)
        colours = theme.palette(bool(self.window_ref.dark))
        stamp.setPixmap(settings_icon(icons.card_icon_kind(kind),
                                      colours.get("text", "#9a9a9a"))
                        .pixmap(16, 16))
        return stamp

    def _card(self, form, title, description, icon=None):
        """一张卡的骨架：左边图标和标题说明，右边留给控件。返回右侧的布局。"""
        card = QWidget()
        card.setObjectName("OptionCard")
        row = QHBoxLayout(card)
        # 原文 SettingCard.__init__：setFixedHeight(70)、边距 (16, 0, 16, 0)、
        # 图标与文字之间留 16 px、标题与说明之间 2 px，整体垂直居中
        row.setContentsMargins(16, 0, 16, 0)
        row.setSpacing(16)
        # 原文每张卡左边都有一个 16×16 的图标（SettingCard 的 iconWidget）。
        # 16（边距）+ 16（图标）+ 16（间距）= 48，正好和选项卡里那列单选的
        # 左边缘对齐，原文也是这个数。
        stamp = self._card_icon(icon)
        if stamp is not None:
            row.addWidget(stamp)
        words = QVBoxLayout()
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(2)
        heading = QLabel(title)
        heading.setObjectName("CardTitle")
        words.addWidget(heading)
        if description:
            words.addWidget(self._hint(description))
        row.addLayout(words, 1)
        holder = QWidget()
        # 复刻新增：把标题标签挂在右边那个容器上，背景图卡要照原文
        # `setFont(self.card.titleLabel.font())` 取它的字号（setting_interface.py:84）
        holder.heading = heading
        right = QHBoxLayout(holder)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        row.addWidget(holder, 0)
        card.setFixedHeight(70)
        form.addRow(card)
        return right

    def _switch_card(self, form, title, description, checked, icon=None):
        """开关卡（原程序 SwitchSettingCard）：右边一个开关。"""
        right = self._card(form, title, description, icon)
        switch = SwitchButton(checked, self.window_ref.dark)
        right.addWidget(switch, 0, Qt.AlignRight)
        # 原文 SwitchSettingCard.__init__（库里第 123 行）和动作卡一样：
        # addWidget(switchButton, 0, Qt.AlignRight) 之后 addSpacing(16)，
        # 所以开关右边也是 16 + 卡片自己的 16。
        right.addSpacing(16)
        return switch

    def _action_card(self, form, title, description, button, icon=None):
        """动作卡（原程序 ActionSettingCard）：右边一个按钮。"""
        right = self._card(form, title, description, icon)
        right.addWidget(button)
        # 原文 ActionSettingCard.__init__（第 72 行）的常量池有 0 和 16：
        # hBoxLayout.addWidget(actionButton, 0, Qt.AlignRight) 之后还 addSpacing(16)，
        # 所以按钮右边比卡片自己的 16 px 边距再多留 16 px。
        right.addSpacing(16)
        return button

    def _int_card(self, form, title, description, low, high, value, icon=None):
        """数字输入卡（原程序 LineEditSettingCard + 卡里的 QIntValidator）。"""
        right = self._card(form, title, description, icon)
        field = IntField(low, high, value)
        # 原文 LineEditSettingCard.__init__ 第 36 行：输入框 setFixedWidth(120)、
        # 右边 addSpacing(16)
        field.setFixedWidth(120)
        right.addWidget(field)
        right.addSpacing(16)
        return field

    def _range_card(self, form, title, description, low, high, value, icon=None):
        """滑杆卡（原程序 RangeSettingCard）：右边滑杆加一个数值。"""
        right = self._card(form, title, description, icon)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(low, high)
        # 原文 RangeSettingCard.__init__（库里 setting_card.py 第 183 行）：
        # setMinimumWidth(268)、setSingleStep(1)、setRange(...)，没有定宽，
        # 也没有设 pageStep
        slider.setMinimumWidth(268)
        slider.setSingleStep(1)
        number = QLabel(str(value))
        # 原文 valueLabel.setObjectName('valueLabel')，宽度由 setNum + adjustSize 自己量
        number.setObjectName("valueLabel")
        number.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        def show(current):
            number.setText(str(current))
            number.adjustSize()

        slider.valueChanged.connect(show)
        slider.setValue(int(value))
        show(int(value))
        # 原文：addStretch(1) 把内容顶到右边，滑杆与数字之间 6 px，末尾再留 16 px
        right.addStretch(1)
        right.addWidget(slider, 0, Qt.AlignRight)
        right.addSpacing(6)
        right.addWidget(number, 0, Qt.AlignRight)
        right.addSpacing(16)
        return slider

    def _combo_card(self, form, title, description, values, labels, current,
                    icon=None):
        """下拉卡（原程序 ComboBoxSettingCard）：右边一个下拉框。"""
        right = self._card(form, title, description, icon)
        box = QComboBox()
        box.setMinimumWidth(120)
        for value, label in zip(values, labels):
            box.addItem(label, value)
        index = box.findData(current)
        box.setCurrentIndex(index if index >= 0 else 0)
        right.addWidget(box, 0, Qt.AlignRight)
        # 原文 ComboBoxSettingCard.__init__（库里第 189 行）同样是
        # addWidget(comboBox, 0, Qt.AlignRight) + addSpacing(16)
        right.addSpacing(16)
        return box

    def _path_card(self, form, title, description, path, icon=None):
        """文件卡（原程序 BackgroundImageSettingCard）：显示路径并给「选择」。"""
        right = self._card(form, title, description, icon)
        path_label = QLabel(path or "未设置")
        # 原文（第 84 行起）：setObjectName('titleLabel') 再
        # setFont(self.card.titleLabel.font()) —— 这行路径字用的是**卡片标题的字体**，
        # 不是说明文字那种淡色小字。
        heading = getattr(right.parentWidget(), "heading", None)
        path_label.setObjectName("PathLabel")
        if heading is not None:
            path_label.setFont(heading.font())
        # 原文：pathLabel.setFixedWidth(180)、右对齐、可选中文字、悬停看全路径
        path_label.setFixedWidth(180)
        path_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path_label.setWordWrap(False)
        path_label.setToolTip(path or "")
        # 原文按钮就「选择」和「清除」两个字
        browse = QPushButton("选择")
        clear = QPushButton("清除")
        right.addWidget(path_label)
        right.addWidget(browse)
        right.addWidget(clear)
        return path_label, browse, clear

    def _show_background_path(self, path):
        """原程序 setValue 的写法：显示文件名，悬停看完整路径，文件没了加「（不存在）」。"""
        # 原文 setValue（第 150 行）用的是 os.path.exists，不是 isfile
        if path and os.path.exists(path):
            text = os.path.basename(path)
        elif path:
            text = os.path.basename(path) + "（不存在）"
        else:
            text = "未设置"
        self.image_label.setText(text)
        self.image_label.setToolTip(path or "")
        self.image_clear.setEnabled(bool(path))

    def _choose_background(self):
        """选一张背景图（原程序 BackgroundImageSettingCard.chooseImage，第 108 行）。

        原文不是把选中的路径直接记下来：先 `cache_background_image` 复制一份进缓存
        目录、记副本，再把上一份缓存删掉；任何一步出错只弹一条 3500 ms 的
        「背景图片设置失败 / 设置编辑器背景图片失败: …」，不写坏配置。
        """
        current = config.get("Editor/BackgroundImage", "") or ""
        start = os.path.dirname(current) if current else ""
        path, _filter = QFileDialog.getOpenFileName(
            self, "选择编辑器背景图片", start,
            "Images (*.png *.jpg *.jpeg *.bmp *.webp *.heic *.heif);;All Files (*)")
        if not path:
            return
        try:
            cached = bgcache.cache_background_image(os.path.abspath(path))
            self._set_background_path(cached)
            bgcache.remove_cached_background(current)
        except Exception as error:                     # 原文同样兜 Exception
            applog.write(BG_FAIL_FMT.format(error), "ERROR")
            self.window_ref.info_bar(BG_FAIL_TITLE, BG_FAIL_FMT.format(error), BG_FAIL_MS)

    def _clear_background(self):
        """清除背景图（原程序 clearImage，第 138 行）：先记旧路径，置空后再删那份缓存。

        删的是缓存副本；配置里若还是使用者自己挑的路径（没复制过的），
        `remove_cached_background` 会拒绝动它。
        """
        old = config.get("Editor/BackgroundImage", "") or ""
        self._set_background_path("")
        bgcache.remove_cached_background(old)

    def _set_background_path(self, path):
        path = path or ""
        config.put("Editor/BackgroundImage", path)
        config.save()
        self._show_background_path(path)
        self._apply_live()

    @staticmethod
    def _choice_value(group, fallback):
        """按钮组里被选中的那个的值（原程序 qconfig.get(configItem)）。"""
        button = group.checkedButton()
        value = button.property("configValue") if button is not None else None
        return fallback if value is None else value

    def _export_logs(self):
        """导出调试日志（原程序 setting_interface.py:376 exportDebugLogs）。

        原程序先看有没有日志文件，没有就弹「提示 / 当前没有可导出的日志文件。」；
        有就问一句存到哪（默认 tp_edit_logs_<时间>.zip，过滤 Zip Files），
        写完给一条「导出成功 / 日志已导出至: …」，再把所在文件夹打开。
        """
        if not applog.has_log_files():
            box = QMessageBox(self)
            box.setWindowTitle(titletexts.TITLE_INFO)
            box.setText("当前没有可导出的日志文件。")
            box.addButton("确定", QMessageBox.AcceptRole)
            box.exec_()
            return
        default = applog.default_export_name()
        target, _filter = QFileDialog.getSaveFileName(
            self, "导出调试日志", default, "Zip Files (*.zip)")
        if not target:
            return
        path, error = applog.export_zip(target)
        if error:
            applog.write(EXPORT_FAIL_FMT.format(error), "ERROR")
            self.window_ref.info_bar(EXPORT_FAIL_TITLE,
                                     EXPORT_FAIL_FMT.format(error), EXPORT_BAR_MS)
            return
        applog.write(EXPORT_DONE_PREFIX + path)
        # 原文的名称顺序是 logger.info → QDesktopServices.openUrl → InfoBar.success，
        # 复刻照这个先后：先把导出所在的文件夹打开，再弹那条成功提示（# 复刻新增）
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))
        self.window_ref.info_bar(EXPORT_DONE_TITLE, EXPORT_DONE_PREFIX + path, EXPORT_BAR_MS)

    def _restart_with_console(self):
        """重启并终端输出日志（原程序 setting_interface.py:411）。"""
        box = QMessageBox(self)
        box.setWindowTitle(restart.TITLE)
        box.setText(restart.CONTENT)
        yes = box.addButton(restart.YES, QMessageBox.AcceptRole)
        box.addButton(restart.CANCEL, QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is not yes:
            return
        applog.write(restart.LOG_LINE)
        _text, error = restart.launch()
        if error:
            applog.write(restart.FAILED_FMT.format(error), "ERROR")
            self.window_ref.info_bar(restart.FAILED_TITLE,
                                     restart.FAILED_FMT.format(error), RESTART_FAIL_MS)
            return
        QApplication.instance().quit()

    # -- 应用 ---------------------------------------------------------
    def _live_signals(self):
        """所有「一改就该生效」的信号（原程序每张卡自己连信号，这里一次收齐）。"""
        return (self.theme_group.buttonToggled, self.scale_group.buttonToggled,
                self.size_box.valueChanged, self.numbers_box.toggled,
                self.markers_box.toggled, self.fold_box.toggled,
                self.opacity_box.valueChanged, self.fit_box.currentIndexChanged,
                self.overlay_box.toggled, self.comments_box.toggled,
                self.dock_box.currentIndexChanged,
                self.feed_edit.textEdited, self.log_box.toggled,
                self.sync_box.toggled, self.ftp_box.valueChanged,
                self.start_check_box.stateChanged)

    def _apply_live(self, *_ignored):
        self._apply(close=False)

    def _apply(self, close=True):
        mode = self._choice_value(self.theme_group, "Dark")
        scale = self._choice_value(self.scale_group, "Auto")
        previous_scale = config.dpi_scale()
        self.window_ref.apply_settings(
            dark=resolve_dark(mode),
            font_px=self.size_box.value(),
            show_numbers=self.numbers_box.isChecked(),
            dim_comments=self.comments_box.isChecked(),
            change_markers=self.markers_box.isChecked(),
            auto_fold=self.fold_box.isChecked(),
            background_path=config.get("Editor/BackgroundImage", ""),
            background_opacity=self.opacity_box.value(),
            background_fit=self.fit_box.currentData() or "cover",
            background_overlay=self.overlay_box.isChecked(),
            monitor_bottom=self.dock_box.currentIndex() == 0,
            theme_mode=mode,
            dpi_scale=scale,
            feed_url=self.feed_edit.text().strip(),
            auto_log=self.log_box.isChecked(),
            auto_sync=self.sync_box.isChecked(),
            ftp_timeout=self.ftp_box.value(),
            check_on_start=self.start_check_box.isChecked(),
            notify=close,
        )
        if scale != previous_scale:
            # 原文 showRestartTooltip（setting_interface.py:553）：InfoBar.warning 右上，
            # 标题「需要重启」、正文「缩放设置将在重启软件后生效」、3000 ms
            self.window_ref.info_bar(*SCALE_BAR)
        if close:
            self.accept()


def _reload_syntax_rules(window, _data=None):
    """复刻新增：刚存下的语法规则立刻热重载进编辑器（原程序保存后同一步）。"""
    count = syntax_data.reload_from_file(syntaxrules.rule_file_path())
    for manager in window.document_managers():
        manager.refresh_completions()
    window.toast("%s · %s（%d 条规则）"
                 % (syntaxrules.SAVE_OK_TITLE, syntaxrules.SAVE_OK_BODY, count), 1500)
    return count


def open_syntax_rules(window):
    """工具 → 语法规则编辑器：真编辑器，存盘后热重载。"""
    dialog = syntaxrules.SyntaxRulesDialog(dark=getattr(window, "dark", True),
                                          parent=window)
    dialog.rules_saved.connect(lambda data: _reload_syntax_rules(window, data))
    dialog.exec_()


class NoticeBar(QFrame):
    """The floating notice the original shows (mainwindow_workspace_memory.py:77).

    It carries one action button (恢复 / 停止恢复) and fades away on its own.
    """

    def __init__(self, window, title, text, action_text=None, callback=None,
                 ms=session.NOTICE_MS, kind=None):
        super().__init__(window.centralWidget())
        self.setObjectName("NoticeBar")
        self.window_ref = window
        self.callback = callback
        self.kind = kind
        # 原文的 InfoBar 分 success / warning / error / info 四种（前面带对勾、感叹号…）。
        # 复刻只把标题改成对应的颜色：绿 #3fb950 和红 #ff7b72 是状态栏那两个值，
        # 蓝 #66c7ff 是 AI 面板的强调色；琥珀 #d29922 是复刻自选（原文没读到色值）。
        title_color = {"success": "#3fb950", "warning": "#d29922",
                       "error": "#ff7b72", "info": "#66c7ff"}.get(kind, "#ffffff")
        self.setStyleSheet(
            "QFrame#NoticeBar { background: #2d2d2d; border: 1px solid #444444;"
            " border-radius: 6px; }"
            "QFrame#NoticeBar QLabel { color: #e6e6e6; }"
            "QFrame#NoticeBar QLabel#NoticeTitle { color: %s; font-weight: 600; }" % title_color +
            "QFrame#NoticeBar QPushButton { background: transparent; color: #66c7ff;"
            " border: 1px solid #66c7ff; border-radius: 4px; padding: 3px 12px; }"
            "QFrame#NoticeBar QPushButton:hover { background: #333333; }")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 10, 8)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("NoticeTitle")
        layout.addWidget(heading)
        body = QLabel(text)
        body.setWordWrap(False)
        layout.addWidget(body)
        self.button = None
        if action_text:
            self.button = QPushButton(action_text)
            self.button.setCursor(Qt.PointingHandCursor)
            self.button.clicked.connect(self._fire)
            layout.addWidget(self.button)
        close = QPushButton("✕")
        close.setToolTip("关闭")
        close.setFixedSize(20, 20)
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.close_bar)
        layout.addWidget(close)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.close_bar)
        if int(ms) > 0:                      # 原文 -1 = 不自动消失（恢复进度那条）
            self.timer.start(int(ms))
        self.adjustSize()
        self._place()

    def _place(self):
        parent = self.parentWidget()
        if parent is None:
            return
        x = max(8, int((parent.width() - self.width()) / 2))
        self.move(x, 60)

    def showEvent(self, event):
        super().showEvent(event)
        self._place()

    def _fire(self):
        callback = self.callback
        self.close_bar()
        if callback is not None:
            callback()

    def close_bar(self):
        if self.timer.isActive():
            self.timer.stop()
        self.hide()


# ------------------------------------------------------------------- main window
# 复刻新增（第 64 轮）：拖拽那套原在原文的 main_window_parts/dropped_paths.py 里，
# 是个混入类，主窗口继承它 —— 这里同样按 MRO 把它排在 QMainWindow 后面。
class MainWindow(QMainWindow, droppedpaths.DroppedPathsMixin,
                 batchops.BatchOperationsMixin,
                 agentremote.AgentRemoteOperationsMixin,
                 startup.StartupMixin,
                 remoteopen.RemoteOpenMixin):
    # 复刻新增（第 99 轮）：最后一支是原文 main_window_parts/remote_open.py 的
    # RemoteOpenMixin —— 远程打开的条子、12 秒看门狗和耗时记录。
    # 复刻新增（第 98 轮）：倒数第二支是原文 mainwindow_startup.py 的 StartupMixin
    # （第一个 __init__ 里调 _initStartup(actionOpenFolder) 的那个）。
    # 复刻新增（第 83 轮）：原文 FileController 的基类元组第 15 项就是
    # AgentRemoteOperationsMixin（第 14 项 BatchOperationsMixin、第 16 项
    # ActiveProgramMixin），给 AI 助手用「远程建程序 / 远程复制」。
    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme_mode = config.theme_mode()          # Appearance/ThemeMode
        self.dark = resolve_dark(self.theme_mode)
        self.font_px = int(config.get("Editor/FontSize", 16) or 16)
        self.show_numbers = bool(config.get("Editor/LineNumbers", True))
        self.dim_comments = False
        # 行修改标记默认开、自动折叠默认关（原程序 config.py 里两个 ConfigItem 的默认值）
        self.change_markers = bool(config.get("Editor/ChangeMarkers", True))
        self.auto_fold = bool(config.get("Editor/AutoFoldNonCode", False))
        self.monitor_bottom = str(config.get("Layout/MonitorPanel", "Bottom")) != "Right"
        self.auto_log = bool(config.get("Log/AutoRecord", False))
        # mainwindow_layout.py:209 remembers how tall the monitor panel was.
        self.last_monitor_height = 260
        self._diagnostics_by_monitor = False
        self.folder = None
        self.folder_files = []
        self.device_manager = devicemod.DeviceManager()
        self.current_device = None
        self.remote_names = []
        # 恢复上次工作 (session.py): one record per device connection address.
        self.session_store = session.WorkspaceMemoryStore()
        self._workspace_prompted = set()
        self._workspace_cleared = set()
        self._workspace_notice = None
        self._workspace_restore_cancelled = False

        self.setWindowTitle("%s - 机器人程序智能 IDE" % APP_NAME)
        self.setWindowIcon(make_app_icon(64))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.resize(1400, 880)
        self.setMinimumSize(1000, 640)
        # 复刻新增（第 64 轮）：原文 DroppedPathsMixin 靠主窗口收拖拽，窗口本身必须先答应收。
        self.setAcceptDrops(True)

        self.toolbar = TopBar(self)

        self.editor_area = __import__("editor").EditorArea(self.dark, self.font_px,
                                                           self.show_numbers)
        # 编辑器组其余几项（# 复刻新增）：行修改标记、淡化注释、背景四张卡
        self.editor_area.set_dim_comments(self.dim_comments)
        self.editor_area.set_change_markers(self.change_markers)
        self.editor_area.set_auto_fold(self.auto_fold)
        self.editor_area.set_background(
            config.get("Editor/BackgroundImage", "") or "",
            config.get("Editor/BackgroundOpacity", 20),
            config.get("Editor/BackgroundFit", "cover"),
            config.get("Editor/BackgroundOverlay", True))
        self.explorer = panels.ExplorerPanel(lambda: self.editor_area.documents)
        self.diagnostics = panels.DiagnosticsPanel()
        self.monitor = panels.MonitorPanel(
            self.dark, layout=("Bottom" if self.monitor_bottom else "Right"))
        # 第 24 轮：原来这里没把当前主题传给面板，浅色主题下它就是深色的。
        self.agent = panels.AgentPanel(self.dark)
        self.agent.setVisible(False)
        self.status = StatusBar(self.dark)
        # 更新：检查 / 后台下载 / 交给独立更新器（updater.py，原来是 app.core.updater）
        self.updater = updater.UpdateManager(self)
        self.updater.available.connect(self._on_update_available)
        self.updater.error.connect(self._on_update_error)
        self.updater.state_changed.connect(self._on_update_state)
        self.updater.message.connect(self._notify_update)
        self.updater.progress.connect(self._on_update_progress)
        self.applog_file = applog.start()
        # 第 154 轮：原程序在 main_window 里建 ReleaseNotesManager（release_notes.py）。
        # 一处不照抄：复刻没有内置更新接口，没配置地址时就不去请求，免得每次启动
        # 都在日志里留一条「获取失败」。
        self.release_notes = releasenotes.ReleaseNotesManager(self)
        if releasenotes.update_url():
            QTimer.singleShot(0, self.release_notes.show_if_needed)

        centre = QSplitter(Qt.Vertical)
        centre.setChildrenCollapsible(False)
        centre.setHandleWidth(6)
        centre.addWidget(self.editor_area)
        centre.addWidget(self.diagnostics)
        centre.setSizes([600, 200])

        self.right_splitter = QSplitter(Qt.Vertical)
        self.right_splitter.setChildrenCollapsible(False)
        self.right_splitter.setHandleWidth(6)
        self.right_splitter.addWidget(self.agent)

        main = QSplitter(Qt.Horizontal)
        main.setChildrenCollapsible(False)
        main.setHandleWidth(6)
        self.explorer.setMinimumWidth(200)            # 资源管理器: 200..400
        self.explorer.setMaximumWidth(400)
        self.editor_area.setMinimumWidth(400)          # 编辑器工作区: min 400
        # 第 96 轮：左侧这一栏原文是可切换的窗格（资源管理器 / 调用位置结果区），
        # 宽度约束挂在窗格上，里面放的是同尺寸的资源管理器——两种状态都是同一个 200..400。
        self.leftPane = QStackedWidget()
        self.leftPane.setMinimumWidth(200)
        self.leftPane.setMaximumWidth(400)
        self.leftPane.addWidget(self.explorer)
        self.leftPane.setCurrentWidget(self.explorer)
        main.addWidget(self.leftPane)
        main.addWidget(centre)
        main.addWidget(self.right_splitter)
        main.setSizes([260, 900, 250])
        self.main_splitter = main
        self.centre_splitter = centre

        self.outer_splitter = QSplitter(Qt.Vertical)
        self.outer_splitter.setChildrenCollapsible(False)
        self.outer_splitter.setHandleWidth(6)
        self.outer_splitter.addWidget(main)
        self.outer_splitter.addWidget(self.monitor)
        # 原程序启动时监控面板是建好但藏起来的 (mainwindow_layout.py:209)，点了「监控」才出现
        self.monitor.setVisible(False)
        self.outer_splitter.setSizes([700, 260])       # 记住的默认 260 高

        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.toolbar)
        column.addWidget(self.outer_splitter, 1)
        column.addWidget(self.status)
        self.setCentralWidget(body)

        self._build_menus()
        self._wire()
        self.apply_theme(self.dark)

        # 第 199 轮：原文启动后就是一张欢迎页（「你看我干嘛O.o，我两眼空空哇！」），
        # 不会替你打开任何程序。复刻原来在这里塞了三个示例程序（MAIN.ls / PICK.ls /
        # PLACE.ls），左边还多出一棵「示例程序」树——原文没有这些东西，一律去掉。
        self.refresh_explorer()

        # 第 98 轮：原文主窗 __init__ 的最后一步就是 _initStartup(actionOpenFolder)
        # —— 记开工时刻、灰掉顶栏那些动作、排好启动步骤，等首帧画出再走。
        self._initStartup(self.toolbar.actionOpenFolder)

    # -- startup ----------------------------------------------------------
    def paintEvent(self, event):
        """原文在主窗的 paintEvent 里叫 _onStartupPaint：首帧就是启动的起跑线。"""
        self._onStartupPaint()
        super().paintEvent(event)

    def _startupControlCandidates(self):
        """启动期间要灰的东西：四个菜单里的动作＋设备连接按钮。

        原文是 ``self.topBar.findChildren(QAction)``（它那几个菜单的动作确实是顶栏的
        子对象）；复刻的顶栏是 QToolButton＋QMenu，动作挂在 QMenu 上，所以照菜单收。
        """
        controls = list(super()._startupControlCandidates())
        for button in getattr(self.toolbar, "menu_buttons", {}).values():
            menu = button.menu()
            if menu is not None:
                controls.extend(menu.actions())
        button = getattr(self.toolbar, "connect_button", None)
        if button is not None:
            controls.append(button)
        return controls

    # -- menus ------------------------------------------------------------
    def _build_menus(self):
        file_menu = QMenu(self)
        # Every 文件 entry now really talks to the controller over FTP
        # (mainwindow_file_action.py / batch_upload.py in the original).
        sync = file_menu.addAction("同步程序")
        sync.triggered.connect(self.sync_programs)
        upload_all = file_menu.addAction("上传全部（已修改）")
        upload_all.triggered.connect(self.upload_all_modified)
        download_ls = file_menu.addAction("下载全部到本地（LS）")
        download_ls.triggered.connect(self.download_all_ls)
        download_tp = file_menu.addAction("下载全部到本地（TP）")
        download_tp.triggered.connect(self.download_all_tp)
        backup = file_menu.addAction("备份所有文件到本地")
        backup.triggered.connect(self.backup_all_programs)
        # toolbar.py:477 setDownloadButtonState 靠这三条动作改名/置灰。
        self.toolbar.actionDownloadAll = download_ls
        self.toolbar.actionDownloadAllTP = download_tp
        self.toolbar.actionBackupAll = backup
        batch = file_menu.addAction("批量上传文件到机器人")
        batch.triggered.connect(self.batch_upload)
        file_menu.addSeparator()
        open_folder = file_menu.addAction("打开本地文件夹")
        open_folder.triggered.connect(self.open_folder)
        # 第 98 轮：原文 _initStartup(actionOpenFolder) 要拿这条动作，且启动期间
        # 唯独不灰它（顶栏工具栏里叫 actionOpenFolder，见 toolbar.py）。
        self.toolbar.actionOpenFolder = open_folder
        # toolbar.py:177 _initFileMenu ends here: the original's 文件 menu has
        # no 新建程序 / 保存 entry. 新建程序 lives on the explorer panel and the
        # welcome page, and Ctrl+S is bound below.
        self.toolbar.menu_buttons["文件"].setMenu(file_menu)
        QShortcut(QKeySequence.Save, self, self.save_active)

        edit_menu = QMenu(self)
        for label, key in (("撤销", QKeySequence.Undo), ("恢复", QKeySequence.Redo),
                           ("剪切", QKeySequence.Cut), ("复制", QKeySequence.Copy),
                           ("粘贴", QKeySequence.Paste)):
            action = edit_menu.addAction(label)
            action.setShortcut(key)
            action.triggered.connect(self._forward_shortcut)
        edit_menu.addSeparator()
        find = edit_menu.addAction("查找和替换")
        find.setShortcuts([QKeySequence.Find, QKeySequence("Ctrl+H")])  # toolbar.py:220
        find.triggered.connect(self.editor_area.show_find)
        search = edit_menu.addAction("全局搜索")
        search.setShortcut("Ctrl+Shift+F")
        search.triggered.connect(self.explorer.show_search)
        edit_menu.addSeparator()
        comment = edit_menu.addAction("多行注释")
        comment.setShortcut("Ctrl+/")
        comment.triggered.connect(lambda: self._comment(True))
        uncomment = edit_menu.addAction("取消多行注释")
        uncomment.triggered.connect(lambda: self._comment(False))
        show_comments = edit_menu.addAction("切换注释显示")
        show_comments.triggered.connect(self.toggleRemoteCommentDisplay)
        self.toolbar.menu_buttons["编辑"].setMenu(edit_menu)

        tools_menu = QMenu(self)
        quick = tools_menu.addAction("快速打开程序")
        quick.setShortcut("Ctrl+P")
        quick.triggered.connect(self.showQuickOpen)
        restore = tools_menu.addAction("恢复上次工作")
        restore.triggered.connect(self.restore_workspace_memory)
        clear = tools_menu.addAction("清除上次工作记录")
        clear.triggered.connect(self.clear_workspace_memory)
        tools_menu.addSeparator()
        monitor = tools_menu.addAction("监控")
        monitor.triggered.connect(self.toggle_monitor)
        agent = tools_menu.addAction("AI助手")
        agent.triggered.connect(self.toggle_agent)
        tools_menu.addSeparator()
        convert = tools_menu.addAction("TP转LS")
        convert.triggered.connect(self.show_tp_to_ls_guide)
        self.toolbar.menu_buttons["工具"].setMenu(tools_menu)

        help_menu = QMenu(self)
        sim_port = help_menu.addAction("获取仿真环境端口")
        sim_port.triggered.connect(self.show_port_scanner)
        rules = help_menu.addAction("语法规则编辑器")
        rules.triggered.connect(lambda: open_syntax_rules(self))
        tutorial = help_menu.addAction("使用教程")
        tutorial.triggered.connect(self.show_help)
        help_menu.addSeparator()
        about = help_menu.addAction("关于")
        about.triggered.connect(self.show_about)
        self.toolbar.menu_buttons["帮助"].setMenu(help_menu)

        format_action = QAction(self)
        format_action.setShortcut("Ctrl+Alt+L")
        format_action.triggered.connect(self.format_program)
        self.addAction(format_action)

    # -- upload / download ------------------------------------------------
    def remote_document(self, document):
        """True when the editor's tab came from the controller, not a local file."""
        group = getattr(document, "group", "") or ""
        return group.startswith("机器人：")

    def remote_name(self, document):
        """The .LS name on the controller for this tab (same file name)."""
        base = os.path.splitext(document.name)[0]
        return base + ".LS"

    def _device_or_ask(self):
        if self.current_device is not None:
            return self.current_device
        self.toast("还没有连接设备，先连接机器人")
        self.connect_device()
        return None

    def _canonical_program(self, text):
        """原版 compare_programs 用的规范化正文。

        行号、分号和 CREATE / LINE_COUNT 这类动态属性不算差别；
        /MN 里的空行要留下来，删掉空行必须算改过。
        """
        return progdiff.canonicalize_ls(lsfile.to_display(text or ""))

    def _same_program(self, robot_text, my_text):
        """True when the controller copy and the editor copy are the same program."""
        return (self._canonical_program(robot_text).canonical_hash
                == self._canonical_program(my_text).canonical_hash)

    def _remote_matches_baseline(self, document, robot_text):
        """机器人上这份还是打开时确认过的那一版（别人没改过）。"""
        program = getattr(document, "program_document", None)
        baseline = getattr(program, "remote_baseline_canonical", None) if program else None
        if baseline is None:
            return False
        return self._canonical_program(robot_text).canonical_hash == baseline.canonical_hash

    def _diff_summary(self, robot_text, my_text):
        """A short, honest count of what differs (no line-by-line diff window)."""
        left = lsfile.to_display(robot_text).splitlines()
        right = my_text.splitlines()
        changed = 0
        for index in range(max(len(left), len(right))):
            a = left[index].strip() if index < len(left) else None
            b = right[index].strip() if index < len(right) else None
            if a != b:
                changed += 1
        return "行数：机器人端 %d 行 → 编辑器 %d 行；其中 %d 行不同。" % (
            len(left), len(right), changed)

    def show_remote_version(self, name, text):
        """查看差异: open what the robot holds now beside what is being uploaded."""
        document = lsfile.Document("%s（机器人端）" % name, text,
                                   group="机器人：%s" % (
                                       self.current_device.name
                                       if self.current_device else ""))
        self.open_document(document)
        self.toast("已打开机器人端当前的 %s，可以对照比较" % name)

    def upload_document(self, document, ask=True):
        """save_operations.requestUploadFile, start to finish, over real FTP."""
        device = self._device_or_ask()
        if device is None:
            return False
        remote_name = self.remote_name(document)
        text = lsfile.to_save(document.text)
        try:
            robot_text = devicemod.read_program_text(device, remote_name)
        except Exception:                                # noqa: BLE001
            robot_text = None                            # 机器人上还没有这个程序

        if robot_text is not None and self._same_program(robot_text, document.text):
            self.toast("程序已是最新版本")
            if ask:
                QMessageBox.information(self, "程序已是最新版本",
                                        "%s 无需重复上传。" % document.name)
            document.mark_saved()
            # 第 72 轮：机器人上那份就是这次要传的，顺手把 B 对齐（原文 setRemoteBaseline）
            program = getattr(document, "program_document", None)
            if program is not None:
                program.setRemoteBaseline(text)
            return False

        # 机器人上的内容已经和打开时不一样，先问冲突。自己改的、机器人还是那一版，
        # 原版仍会弹「确认上传」，不会直接盖上去。
        asked_conflict = False
        if (robot_text is not None and robot_text.strip()
                and not self._remote_matches_baseline(document, robot_text)):
            dialog = uploaddlg.UploadConflictDialog(
                document.name, self._diff_summary(robot_text, document.text), self)
            dialog.setStyleSheet(theme.stylesheet(self.dark))
            if dialog.exec_() != QDialog.Accepted:
                if dialog.decision == uploaddlg.DECISION_VIEW:
                    self.show_remote_version(document.name, robot_text)
                return False
            asked_conflict = True
        # 原版 _startUploadAfterConfirmation：真要覆盖已有程序时弹「确认上传」。
        # 机器人上没有这个程序时不问，没有东西可覆盖。
        if robot_text and robot_text.strip() and not asked_conflict:
            from qfluentwidgets import MessageBox
            confirm = MessageBox(
                "确认上传",
                "警告：本次操作会覆盖控制柜中当前的程序！\n是否继续？",
                self)
            if not confirm.exec():
                return False

        if robot_text:
            kept = devicemod.backup_to_history(
                device, os.path.splitext(document.name)[0], robot_text,
                transfer.HISTORY_KEPT)
            if not kept:
                # upload_operations.py: 无法写入上传历史备份，未执行覆盖。
                QMessageBox.critical(self, "上传失败",
                                     "无法写入上传历史备份，未执行覆盖。")
                return False
        self.toast("正在上传 %s 到机器人..." % remote_name)
        try:
            devicemod.upload_program_text(device, remote_name, text)
        except Exception as error:                       # noqa: BLE001
            detail = str(error)
            if not detail.startswith("上传失败"):
                detail = "上传失败：" + detail
            QMessageBox.critical(self, "上传错误", detail)
            return False
        document.mark_saved()
        # 第 72 轮：以「实际传上去的那份正文」建立 B（原文 markUploadSuccess，
        # 不推进会话起点 S）。行号旁的黄条改成绿条，不把标记清掉。
        program = getattr(document, "program_document", None)
        if program is not None:
            program.markUploadSuccess(text, lsfile.to_save(document.text))
        self._mark_uploaded_editors(document)
        # 第 203 轮补充：上传成功后要重新取一次远端程序名。原来只 refresh_explorer()，
        # 而树里的 Programs 用的是连接时那份 remote_names——新传上去的程序不会出现，
        # 看起来就像「提示成功、列表里却没有」。
        try:
            self.remote_names = devicemod.fetch_program_names(device)
            self.explorer.set_device(device, self.remote_names)
        except Exception:                                # noqa: BLE001
            pass
        self.editor_area._refresh_titles()
        self.refresh_explorer()
        self.toast("%s 已成功上传到机器人" % remote_name)
        return True

    def upload_all_modified(self):
        """上传全部（已修改）: only the tabs whose text differs from what was saved."""
        device = self._device_or_ask()
        if device is None:
            return
        pending = [document for document in self.editor_area.documents
                   if (self.remote_document(document) and document.dirty)
                   or (not self.remote_document(document) and document.dirty
                       and document.path)]
        if not pending:
            QMessageBox.information(self, "批量上传", "没有已修改的程序需要上传。")
            return
        names = "、".join(document.name for document in pending[:8])
        if len(pending) > 8:
            names += " 等 %d 个" % len(pending)
        answer = QMessageBox.question(
            self, "批量上传确认",
            "即将上传 %d 个已修改的程序：\n%s\n\n"
            "警告：本次操作会覆盖控制柜中当前的程序！\n是否继续？"
            % (len(pending), names),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self._upload_many(pending)

    def _upload_many(self, documents):
        """Pre-check every file for a robot-side change, then upload with progress."""
        device = self.current_device
        items, conflicts = [], []
        for document in documents:
            remote_name = self.remote_name(document)
            try:
                robot_text = devicemod.read_program_text(device, remote_name)
            except Exception:                            # noqa: BLE001
                robot_text = None
            if (robot_text and robot_text.strip()
                    and not self._same_program(robot_text, document.text)
                    and not self._remote_matches_baseline(document, robot_text)):
                conflicts.append(document.name)
                continue
            if robot_text:
                devicemod.backup_to_history(
                    device, os.path.splitext(document.name)[0], robot_text,
                    transfer.HISTORY_KEPT)
            items.append({"name": remote_name, "text": lsfile.to_save(document.text),
                          "document": document})
        if conflicts:
            QMessageBox.warning(
                self, "发现上传冲突",
                "以下程序无法安全上传，本批次未执行任何覆盖：\n\n%s\n\n"
                "请打开这些程序单独上传，并选择“仍然覆盖”或“取消上传”。"
                % "、".join(conflicts[:10]))
            if not items:
                return
        if not items:
            return
        worker = transfer.BatchUploadWorker(device, items, transfer.POLICY_OVERWRITE, self)
        # 第 96 轮：原文 ProgramCallsMixin._initProgramCalls 挂在文件控制器上——
        # 「有程序正在改」这个计数从这里来，改完结果区自动过期。
        self._watchProgramCallWrite(worker)
        worker.progress.connect(
            lambda percent: self.toast("正在上传 %d/%d ... %d%%"
                                       % (int(percent * len(items) / 100), len(items),
                                          percent), 900))
        worker.done.connect(lambda ok, failed, skipped, cancelled: self._upload_many_done(
            ok, failed, cancelled, items))
        self._upload_worker = worker
        worker.start()

    def _mark_uploaded_editors(self, document):
        """这个程序传成功了：各编辑器里对应的黄条改成绿条。"""
        for manager in self.document_managers():
            documents = getattr(manager, "documents", []) or []
            stack = getattr(manager, "stack", None)
            if stack is None:
                continue
            for index, doc in enumerate(documents):
                if doc is not document:
                    continue
                editor = stack.widget(index + 1)
                marker = getattr(editor, "mark_uploaded", None)
                if callable(marker):
                    marker()

    def _upload_many_done(self, ok, failed, cancelled, items):
        for item in items:
            if item.get("document") is not None:
                item["document"].mark_saved()
                self._mark_uploaded_editors(item["document"])
        self.editor_area._refresh_titles()
        self.refresh_explorer()
        if cancelled:
            QMessageBox.information(self, "批量上传", "上传已停止。")
            return
        if failed:
            QMessageBox.information(
                self, "批量上传完成",
                "共上传 %d 个文件，成功 %d 个，失败 %d 个。" % (len(items), ok, failed))
        else:
            self.toast("批量上传完成，成功 %d 个文件" % ok)

    def download_all_tp(self):
        """下载全部到本地（TP）: batch_operations.py:24 downloadAllTPPrograms."""
        device = self._device_or_ask()
        if device is None:
            return
        self.downloadAllTPPrograms(device)

    def backup_all_programs(self):
        """备份所有文件到本地: batch_operations.py:28 backupAllFiles（不过滤扩展名）."""
        device = self._device_or_ask()
        if device is None:
            return
        self.backupAllFiles(device)

    def open_history_folder(self):
        """打开当前远程程序的历史备份目录 (mainwindow_file_action.py)."""
        if self.current_device is None:
            QMessageBox.information(self, "历史备份", "请先连接机器人后再查看程序历史备份。")
            return
        folder = devicemod.history_folder(self.current_device)
        if not os.path.isdir(folder) or not os.listdir(folder):
            QMessageBox.information(
                self, "暂无历史备份",
                "暂无上传历史。执行上传前会自动生成历史备份。")
            return
        try:
            os.startfile(folder)                          # noqa: S606  (Windows)
        except (OSError, AttributeError) as error:
            QMessageBox.warning(self, "历史备份", "无法打开历史备份目录：%s" % error)
            return
        self.toast("已打开历史备份目录: %s" % folder)

    def batch_upload(self):
        """批量上传文件到机器人: the original's own picker dialog."""
        device = self._device_or_ask()
        if device is None:
            return
        dialog = uploaddlg.BatchUploadDialog(device, self)
        dialog.setStyleSheet(theme.stylesheet(self.dark))
        dialog.uploadFinished.connect(self._after_batch_upload)
        dialog.exec_()

    def _after_batch_upload(self):
        """After 批量上传 the controller's names may have changed."""
        device = self.current_device
        if device is None:
            return
        try:
            names = devicemod.fetch_program_names(device)
        except Exception:                                # noqa: BLE001
            return
        self.remote_names = names
        self.explorer.set_device(device, names)
        self.refresh_explorer()

    # -- wiring -----------------------------------------------------------
    def _wire(self):
        self.toolbar.connect_button.clicked.connect(self.connect_device)
        self.explorer.program_activated.connect(self.open_document)
        # 复刻新增（第 62 轮）：搜索面板点一条命中，先开程序再跳到那一行。
        self.explorer.search_line_requested.connect(self.goto_line_later)
        # 资源管理器的四项面板动作（file_explorer.py:612 / :777 / :787，第 56 轮）
        self.explorer.split_file_requested.connect(self.split_explorer_file)
        self.explorer.move_file_to_other_pane_requested.connect(
            self.move_explorer_file_to_other_pane)
        self.explorer.pane_state_getter = self.explorer_pane_state
        self.explorer.open_folder_requested.connect(self.open_folder)
        # the empty state's 连接机器人 button opens the same dialog as the toolbar's
        self.explorer.device_requested.connect(self.connect_device)
        self.explorer.new_program_requested.connect(self.new_program)
        # 资源管理器右键菜单里另外五件事（第 59 轮，原文 onShowContextMenu 的 14 条）
        self.explorer.program_callers_requested.connect(self.find_program_callers_for)
        self.explorer.file_action_requested.connect(self.explorer_file_action)
        self.explorer.disconnect_requested.connect(self.disconnect_device)
        self.explorer.refresh_requested.connect(self.refresh_tree)
        self.explorer.local_root_removed.connect(self.remove_local_root)
        # 第 60 轮：重命名与删除。原文这两条转给 fileController 走设备，
        # 复刻落在磁盘上的那一份：改名就地改，删除是搬进备份文件夹。
        self.explorer.rename_requested.connect(self.explorer_rename)
        self.explorer.file_removed.connect(self.explorer_file_removed)
        self.editor_area.problems_changed.connect(self._on_problems_changed)
        self.editor_area.status_message.connect(self._on_status_token)
        # 编辑器右键菜单的两件事（原程序 mainwindow_layout.py openMonitorToken:809）
        self.editor_area.open_monitor_token_requested.connect(self.open_monitor_token)
        self.editor_area.reference_requested.connect(self.find_monitor_reference)
        # 转至定义：程序交给主窗开文件，提示照原文那几句 InfoBar（navigation_mixin.py）
        self.editor_area.program_navigation_requested.connect(self.navigate_to_program)
        self.editor_area.navigation_message.connect(self.show_navigation_message)
        # 标签右键菜单的另外三件事（第 58 轮，原文 showTabContextMenu 的后半段）：
        # 提示交给 InfoBar，三个页动作转给下面的 trigger_page_action，调用位置开结果窗
        self.editor_area.notice_requested.connect(self.info_bar)
        self.editor_area.page_action_requested.connect(self.trigger_page_action)
        self.editor_area.program_callers_requested.connect(self.find_program_callers)
        # 复刻新增（第 65 轮）：页工具栏「比较程序版本」→ 原文 mainwindow_file_action.py
        # 的 onCompareFileRequested，开比较窗口
        self.editor_area.compare_file_requested.connect(self.compare_file)
        # 第 150 轮：页工具栏的诊断按钮——原文 EditorPage.toggleDiagnosticsPanel
        # 开合自己那一块「代码问题」，复刻这块面板在窗口上，所以由主窗来开合
        self.editor_area.diagnostics_requested.connect(self.toggle_diagnostics_panel)
        # 复刻新增（第 65 轮）：资源管理器右键「显示文件属性」→ 原文 onShowFileProperties，
        # 走主窗的信息条（复刻没有单独的小弹窗，信息条就是原文那种一条文字的提示）
        self.explorer.properties_requested.connect(self.show_file_properties)
        self.editor_area.page_action_state = self.page_action_state
        self.diagnostics.problem_activated.connect(self.goto_line)
        self.monitor.layout_switch_requested.connect(self.toggle_monitor_dock)
        self.monitor.hide_requested.connect(self.hide_monitor)
        self.monitor.info_requested.connect(self.toast)
        self.monitor.add_requested.connect(self.add_monitor_item)
        self.monitor.reference_requested.connect(self.find_monitor_reference)
        self.monitor.edit_item_requested.connect(self.edit_monitor_item)
        self.monitor.remove_item_requested.connect(self.remove_monitor_item)
        self.monitor.item_edited.connect(self.monitor_item_edited)
        self.monitor.edit_confirm_changed.connect(self.monitor_edit_confirm_changed)
        self.monitor.set_edit_confirm(bool(config.get("Monitor/EditConfirm", False)))
        self.monitor_items = monitoritems.load_monitor_items()
        for slot in (self.monitor.slot_a, self.monitor.slot_b):
            slot.set_custom_items(self.monitor_items)
        self.agent.send_requested.connect(self.answer)
        self.status.settings_button.clicked.connect(self.show_settings)
        self.status.update_button.clicked.connect(self.check_updates)
        self.status.feedback_button.clicked.connect(self.show_feedback)
        self.toolbar.update_button.clicked.connect(self.download_update)
        self.explorer.remote_program_requested.connect(self.open_remote_program)
        # mainwindow_device.py: the device label's menu carries 断开连接
        self.status.device.setContextMenuPolicy(Qt.CustomContextMenu)
        self.status.device.customContextMenuRequested.connect(self.show_device_menu)
        # 第 96 轮：原文 ProgramCallsMixin._initProgramCalls 在这里摆好两样东西——
        # 「有几处程序变更在进行」和「正在同步吗」，查找调用位置每次都先看它们。
        self._initProgramCalls()

    def show_device_menu(self, point):
        if self.current_device is None:
            return
        menu = QMenu(self)
        title = menu.addAction("● 已连接：%s - %s" % (
            self.current_device.name, self.current_device.ip))
        title.setEnabled(False)
        menu.addSeparator()
        sync = menu.addAction("同步程序")
        sync.triggered.connect(self.sync_programs)
        batch = menu.addAction("批量上传文件到机器人")
        batch.triggered.connect(self.batch_upload)
        history = menu.addAction("打开当前远程程序的历史备份目录")
        history.triggered.connect(self.open_history_folder)
        off = menu.addAction("断开连接")
        off.triggered.connect(self.disconnect_device)
        menu.exec_(self.status.device.mapToGlobal(point))

    def _on_problems_changed(self, problems):
        """「代码问题」面板收数：条数照旧，另外把原文 ValidationResult.to_dict() 那一份
        交过去（三个等级的明细它写进提示里）。这一份是 app/asbnmodels.py 折的。"""
        self.diagnostics.set_problems(
            problems, getattr(self.editor_area, "last_result_dict", None))

    def _on_status_token(self, text):
        if text.startswith("__cursor__"):
            line, _, column = text[len("__cursor__"):].partition(":")
            self.status.cursor.setText("行 %s，列 %s" % (line, column))
        elif text.startswith("__toast__"):
            self.toast(text[len("__toast__"):])

    # -- documents --------------------------------------------------------
    def open_document(self, document, navigation=False, open_mode=None):
        # 复刻新增：转至定义打开程序时带上历史，普通打开（资源管理器点文件）不记
        # 第 55 轮：还带上「落在哪块面板」——别的模式先按模式挑面板（必要时拆一块）。
        # 第 56 轮：没指定模式时先问「上一次这个程序记在哪块面板」（原文 openFile 里那次
        # _consumePreferredOpenTarget，取出来就忘），没有就落在活动面板。
        target = self.editor_area
        route_key = self.editor_area._route_key(document)
        if open_mode is not None:
            pane = self.editor_area.pane_for_mode(open_mode)
            if pane is not None:
                target = pane
                # 原文 open_target_file:503 打开前顺手记一笔「这个文件爱开在哪块」
                self.editor_area.prefer_open_in_manager(route_key, pane)
        else:
            target = self.editor_area.preferred_pane_for(route_key)

        if navigation:
            target.open_program_definition(document)
        else:
            target.open_document(document)
        self.refresh_explorer()
        self.diagnostics.setVisible(True)

    def new_program(self):
        """新建程序: the original's NewFileDialog, then its own program text."""
        import newfile

        existing = set()
        for document in self.editor_area.documents:
            existing.add(document.name)
            base = os.path.splitext(document.name)[0]
            existing.add(base)
        if self.folder_files:
            existing.update(os.path.basename(path) for path in self.folder_files)

        dialog = newfile.NewProgramDialog(existing, self)
        dialog.setStyleSheet(newfile.dialog_style())
        if dialog.exec_() != QDialog.Accepted:
            return
        name, comment, mask = dialog.get_data()
        if not name:
            return
        document = lsfile.Document(name + ".ls",
                                   lsfile.program_header(name, comment, mask))
        self.open_document(document)
        self.toast("已创建 %s" % document.name)

    # -- 资源管理器的面板动作（# 复刻新增，第 56 轮）----------------------------
    def explorer_pane_state(self, route_key):
        """资源管理器问「这个文件现在能用哪几个面板动作」（原文 _paneActionsForItem）。

        can_move 用编辑区自己的 can_move_to_other_pane（= 有另一块、而且这个标签开着，
        和原文 canMoveToOtherPane:427 一样）；can_split 另说一句：原文
        canSplitFromRouteKey:436 要求这块面板至少两个标签，可「还没打开的程序」根本不在
        任何面板上，复刻按「没拆就能拆」处理（estimated），拆完再把文件开进第二块。
        """
        area = self.editor_area
        source = area.find_manager_by_route_key(route_key)
        other = area.get_other_manager()
        is_open = source is not None
        return {
            "is_open": is_open,
            "has_split": area.has_split(),
            "other_pane": other is not None,
            # 没打开的程序也能拆：拆开再把文件开进第二块（原文 ensureSplit 那条路）
            "can_split": (not area.has_split()) and ((not is_open)
                                                     or area.can_split_from_route_key(route_key)),
            "can_move": area.can_move_to_other_pane(route_key),
        }

    def _open_explorer_file_in_preferred_manager(self, filename, file_type, full_path,
                                                 target_manager=None):
        """记下「这个文件下一次落在哪块面板」，再照资源树双击那条路打开（原文 :199）。"""
        route_key = navigation.explorer_route_key(filename, file_type, full_path)
        if target_manager is not None:
            self.editor_area.prefer_open_in_manager(route_key, target_manager)
        return self.explorer.open_target(filename, file_type, full_path)

    def split_explorer_file(self, filename, file_type, full_path, direction):
        """资源管理器的「向右拆分 / 向下拆分」（原文 onExplorerSplitFileRequested:210）。"""
        area = self.editor_area
        route_key = navigation.explorer_route_key(filename, file_type, full_path)
        state = self.explorer_pane_state(route_key)
        # 原文这一段的两条 InfoBar：先看「没打开的程序 + 已经拆过了」，再看能不能拆
        if not state["is_open"] and state["has_split"]:
            self.toast("%s · %s" % (navigation.EXPLORER_SPLIT_ALREADY_TITLE,
                                    navigation.EXPLORER_SPLIT_NO_PROGRAM_BODY),
                       navigation.EXPLORER_PANE_INFO_MS)
            return False
        if not state["can_split"]:
            self.toast("%s · %s" % (navigation.EXPLORER_SPLIT_BLOCKED_TITLE,
                                    navigation.EXPLORER_SPLIT_BLOCKED_BODY),
                       navigation.EXPLORER_PANE_INFO_MS)
            return False
        direction = navigation.normalise_split_direction(direction)
        created = False
        if state["is_open"]:
            created = area.create_split(direction, route_key)
        if not created:
            # 程序还没开、没法把标签挪过去：先拆出一块空的（原文 ensureSplit 那条路）
            area.ensure_split(direction)
        # create_split 会把活动面板切到第二块，所以「另一块」要直接取第二块（原文这里就是
        # getattr(editorManager, 'secondary_manager')），不能问 get_other_manager()
        target = area.secondary_manager
        if target is None:
            self.toast("%s · %s" % (navigation.EXPLORER_SPLIT_ALREADY_TITLE,
                                    navigation.EXPLORER_SPLIT_NO_PROGRAM_BODY),
                       navigation.EXPLORER_PANE_INFO_MS)
            return False
        return self._open_explorer_file_in_preferred_manager(filename, file_type, full_path,
                                                             target)

    def move_explorer_file_to_other_pane(self, filename, file_type, full_path):
        """「在拆分面板中打开」和「移动到另一面板」都走这里（原文 onExplorerMoveFileToOtherPaneRequested:267）。

        原文这两项发的是同一条信号（file_explorer.py 的 onMoveFileToOtherPane:787 与
        onOpenFileInSplitPane:797 都 emit moveFileToOtherPaneRequested），所以处理函数只有
        一个：已经开着就把标签挪过去，没开着就在那一块里打开。
        """
        area = self.editor_area
        route_key = navigation.explorer_route_key(filename, file_type, full_path)
        state = self.explorer_pane_state(route_key)
        source = area.find_manager_by_route_key(route_key)
        target = area.get_other_manager(source if source is not None
                                        else area.get_active_manager())
        if target is None:
            self.toast("%s · %s" % (navigation.EXPLORER_MOVE_BLOCKED_TITLE,
                                    navigation.EXPLORER_MOVE_NEEDS_SPLIT_BODY),
                       navigation.EXPLORER_PANE_INFO_MS)
            return False
        if state["is_open"] and not state["can_move"]:
            self.toast("%s · %s" % (navigation.EXPLORER_MOVE_BLOCKED_TITLE,
                                    navigation.EXPLORER_MOVE_BLOCKED_BODY),
                       navigation.EXPLORER_PANE_INFO_MS)
            return False
        if source is not None and not target.has_route_key(route_key):
            area.move_tab_between_panes(route_key, target)
        return self._open_explorer_file_in_preferred_manager(filename, file_type, full_path,
                                                             target)

    def open_folder(self, folder=None):
        # 复刻新增（第 64 轮）：拖进来的文件夹走这里，所以多认一个路径参数；
        # 从菜单来时 folder 是 None，仍旧弹选择框（原文是 openLocalFolderPath）。
        if not folder:
            folder = QFileDialog.getExistingDirectory(self, "打开本地文件夹")
        if not folder:
            return
        files = self.scan_folder(folder)
        self.folder = folder
        self.folder_files = files
        self.refresh_explorer()
        self.toast("已加载 %d 个文件" % len(files))

    def scan_folder(self, folder):
        """# 复刻新增（第 59 轮）— 扫本地文件夹里的 .ls/.tp/.txt，最多 300 个。

        第 97 轮补了一道：`fileutils.FileUtils.is_system_file` 说不算项目文件的就跳过。
        判据来自 `config/system_rules.json`（原文 app/core/utils.py 的规矩：规则只读一次，
        文件名和正文由调用方递进去，它自己不碰文件）。这个 json 没有的时候它一律返回
        `False`，所以默认什么都不隐藏。
        """
        rules = fileutils.FileUtils.load_system_rules()
        wants_content = bool(rules.get(fileutils.CONTAINS_STRING)
                             or rules.get(fileutils.NOT_CONTAINS_STRING))
        files = []
        for root, _dirs, names in os.walk(folder):
            for name in names:
                if name.lower().endswith((".ls", ".tp", ".txt")):
                    full = os.path.join(root, name)
                    content = None
                    if wants_content:
                        try:
                            content = fileutils.FileUtils.read_file_with_auto_encoding(full)
                        except Exception:
                            content = None
                    if fileutils.FileUtils.is_system_file(name, content, rules):
                        continue
                    files.append(full)
                    if len(files) >= 300:
                        break
            if len(files) >= 300:
                break
        return files

    def refresh_explorer(self):
        self.explorer.set_documents(self.editor_area.documents, self.folder,
                                    self.folder_files)
        # CALL/RUN should follow the FTP list even if fetching KAREL programs fails.
        if self.editor_area.cached_programs != self.remote_names:
            self.editor_area.update_program_list(
                self.remote_names, self.editor_area.cached_pc_programs)

    # ------------------------------------------- 资源管理器右键落下来的动作（第 59 轮）
    def refresh_tree(self):
        """右键「刷新」：磁盘上重扫一遍本地文件夹，再把树重画。"""
        if self.folder:
            self.folder_files = self.scan_folder(self.folder)
        self.refresh_explorer()
        return True

    def remove_local_root(self):
        """右键「移除项目」：只是不再把这个文件夹挂在树上，磁盘上的文件不动。"""
        closed = self.folder
        self.folder = None
        self.folder_files = []
        self.refresh_explorer()
        # 第 96 轮：那个项目一关，调用位置结果区里指着它的一条也就作废了
        self._invalidateLocalProgramCalls(closed)
        return True

    def explorer_program_document(self, name, path=""):
        """# 复刻新增（第 59 轮）— 这一项对应的文档：开着的优先，其次从磁盘读进来。"""
        for document in self.editor_area.documents:
            if path and getattr(document, "path", "") == path:
                return document
        for document in self.editor_area.documents:
            if getattr(document, "name", "") == name:
                return document
        if path and os.path.isfile(path):
            self.explorer.open_path(path)
            for document in self.editor_area.documents:
                if getattr(document, "path", "") == path:
                    return document
                if getattr(document, "name", "") == name:
                    return document
        return None

    def explorer_file_action(self, action, name, path=""):
        """右键「上传」「保存」：先确保这一项开着，再走原来那条上传/保存流程。"""
        document = self.explorer_program_document(name, path)
        if document is None:
            self.toast("找不到 %s" % name)
            return False
        self.editor_area.open_document(document)
        if action == panels.EXPLORER_MENU_UPLOAD:
            return self.upload_document(document)
        if action == panels.EXPLORER_MENU_SAVE:
            self.save_active()
            return True
        return False

    # ------------------------------------ 重命名 / 删除（第 60 轮）
    # 原文 `file_explorer.py` 只发信号（onRename 第 692 行 → renameRequested，
    # onDelete 第 812 行 → deleteRequested），主窗 `mainwindow_file_action.py`
    # 再转给 fileController.requestRenameFile / requestDeleteFile，开那张三步的进度框。
    # 复刻没有设备，这两条就落在磁盘上的那一份：
    # 改名就地改（os.rename），删除是搬进备份文件夹（panels 那边搬的）。
    def explorer_rename(self, old_name, path, new_stem):
        """右键「重命名」：磁盘上的文件名改了，开着的标签也跟着改。"""
        folder = os.path.dirname(path)
        suffix = os.path.splitext(old_name)[1] or ".ls"
        new_name = "%s%s" % (new_stem, suffix)
        target = os.path.join(folder, new_name)
        if os.path.normcase(target) == os.path.normcase(path):
            return False
        if os.path.exists(target):
            self.toast(panels.EXPLORER_RENAME_EXISTS)
            return False
        try:
            os.rename(path, target)
        except OSError as error:
            QMessageBox.warning(self, panels.EXPLORER_RENAME_TITLE, str(error))
            return False
        for manager in self.document_managers():
            for document in manager.documents:
                current = getattr(document, "path", "") or ""
                if os.path.normcase(current) != os.path.normcase(path):
                    continue
                document.path = target
                # title 是只读属性（name 加上未保存的圆点），改 name 就够了
                document.name = new_name
        self.editor_area._refresh_titles()
        self.refresh_tree()
        self.toast("已重命名为 %s" % new_name)
        # 第 75 轮：磁盘上改完了，机器人上那一份也照原文的 RenameWorker 改一次。
        self._rename_on_robot(os.path.splitext(old_name)[0], new_stem)
        return True

    def _rename_on_robot(self, old_stem, new_stem):
        """机器人上那份也跟着改（原文 `app/core/workers/rename_worker.py` 的 RenameWorker）。

        只有连着设备、而且刚同步回来的列表里真有这个程序时才动它，否则只改磁盘。
        """
        device = self.current_device
        if device is None:
            return
        names = [name.upper() for name in (getattr(self, "remote_names", None) or [])]
        if old_stem.upper() not in names:
            return
        worker = transfer.RenameWorker(device, old_stem, new_stem, self)
        self._watchProgramCallWrite(worker)          # 第 96 轮：改名也会让结果区过期
        worker.progressStep.connect(self._rename_step)
        worker.resultReady.connect(self._rename_result)
        self._rename_worker = worker
        worker.start()

    def _rename_step(self, step, state):
        """一步开始时报步骤名；成功/失败由结果那边统一说。"""
        if state != transfer.RENAME_STATE_RUNNING:
            return
        if 1 <= step <= len(panels.RENAME_STEP_TEXTS):
            self.toast(panels.RENAME_STEP_TEXTS[step - 1])

    def _rename_result(self, ok, message):
        """原文 resultReady(bool, message)：失败把原因原样摆出来，成功再同步一次列表。"""
        self._rename_worker = None
        if not ok:
            QMessageBox.warning(self, panels.EXPLORER_RENAME_TITLE, message)
            return
        self.toast(message)
        if self.current_device is None:
            return
        try:
            names = devicemod.fetch_program_names(self.current_device)
        except Exception:                                # noqa: BLE001
            return
        self.remote_names = names
        self.explorer.set_device(self.current_device, names)
        self.refresh_explorer()

    def explorer_file_removed(self, name, path, backup_path):
        """右键「删除」：文件已经搬进备份夹了，这里关掉标签、重画树。"""
        for manager in self.document_managers():
            index = None
            for position, document in enumerate(manager.documents):
                current = getattr(document, "path", "") or ""
                if os.path.normcase(current) == os.path.normcase(path):
                    index = position
                    break
            if index is not None:
                manager.close_tab(index, confirm=False)
        self.refresh_tree()
        self.toast("%s 已移入备份文件夹：%s"
                   % (name, os.path.basename(backup_path)))
        return True

    def document_managers(self):
        """所有页管理器（拆分面板下不止一个）；拿不到就退回主区那一个。"""
        getter = getattr(self.editor_area, "get_managers", None)
        if callable(getter):
            managers = list(getter())
            if managers:
                return managers
        return [self.editor_area]

    def save_active(self):
        document = self.editor_area.active_document()
        editor = self.editor_area.active_editor()
        if not document or not editor:
            return
        document.text = editor.toPlainText()
        if self.remote_document(document):
            # 第 202 轮：按 Ctrl+S 直接上传。原来这里先弹「保存格式（LS/TP/全部）」再往下走，
            # 走完又多问一句「确认上传」，按一次保存要点两道框——而原文 requestSaveFile
            # 甚至只写本地文件（open(...,'w') + 「已保存到本地」），压根不上传。
            # 现在：机器人上没有这个程序 → 直接传；有且内容不同 → 走冲突对话框。
            self.upload_document(document)
            return
        path = document.path
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "保存程序", document.name,
                                                  "LS 程序 (*.ls);;所有文件 (*)")
            if not path:
                return
        try:
            document.save_to(path)
        except OSError as error:
            QMessageBox.warning(self, "保存失败", str(error))
            return
        self.editor_area._refresh_titles()
        self.refresh_explorer()
        editor.set_baseline()        # # 复刻新增：存过就是新底稿，行修改标记归零
        # 第 72 轮：文档这一侧的修改标记与足迹也跟着落地（原文 markCleanFromView）
        program = getattr(document, "program_document", None)
        if program is not None:
            program.markCleanFromView(document.text)
            program.markLocalCopySaved()
        self.toast("已保存 %s" % os.path.basename(path))

    # --------------------------------------------- 保存格式：LS / TP / 全部（第 94 轮）
    # 原文 app/core/controllers/save_operations.py 的 requestSaveFile（第 14 行）：
    # 机器人上的程序按「保存」，先用 os.path.basename(route_key) 弹
    # app/ui/save_format_dialog.py 的 SaveFormatDialog，再按 selected_format 分三支。
    # 下面几个方法就是那三支，话术全部取自 saveroute（原文字面）。

    def save_remote_document(self, document):
        """机器人上的程序：先问保存格式，再按 LS / TP / 全部走。"""
        dialog = saveformat.SaveFormatDialog(self.remote_name(document), self)
        if not dialog.exec_():
            return False
        choice = dialog.selected_format
        if choice == saveformat.FORMAT_TP:
            return self.save_remote_tp(document)
        if choice == saveformat.FORMAT_ALL:
            return self.save_remote_all(document)
        return self.save_remote_ls(document)

    def _save_directory(self, document):
        """默认落在哪儿：这个标签的本地文件所在目录，没有就用当前目录。"""
        path = getattr(document, "path", "") or ""
        folder = os.path.dirname(path)
        return folder or os.getcwd()

    def _save_content(self, document):
        """编辑器里那份正文；空串当「没打开」（原文 _getRemoteContentForSave 的判据）。"""
        return (getattr(document, "text", "") or "") or None

    def save_remote_ls(self, document, content=None):
        """存 LS：编辑器里有正文就写盘，没打开就让机器人把它送回来再写。"""
        content = self._save_content(document) if content is None else content
        if content is None:
            return self.download_remote_ls(document)
        name = self.remote_name(document)
        target = saveroute.ls_target(self._save_directory(document), name)
        path, _ = QFileDialog.getSaveFileName(self, saveroute.SAVE_TITLE, target,
                                              saveroute.LS_FILTER)
        if not path:
            return False
        try:
            saveroute.write_text(path, content)
        except OSError as error:
            QMessageBox.warning(self, saveroute.FAIL_TITLE, str(error))
            return False
        self.toast(saveroute.SAVED_TEXT % path)
        return True

    def download_remote_ls(self, document):
        """没在编辑器里打开的那份：从机器人读回来再导出（原文 _downloadRemoteLsForSave）。"""
        device = self.current_device
        if device is None:
            QMessageBox.warning(self, saveroute.LS_NEED_DEVICE_TITLE,
                                saveroute.LS_NEED_DEVICE_TEXT)
            return False
        name = self.remote_name(document)
        target = saveroute.ls_target(self._save_directory(document), name)
        path, _ = QFileDialog.getSaveFileName(self, saveroute.SAVE_TITLE, target,
                                              saveroute.LS_FILTER)
        if not path:
            return False
        try:
            saveroute.write_text(path, devicemod.read_program_text(device, name))
        except Exception as error:                       # noqa: BLE001
            QMessageBox.warning(self, saveroute.FAIL_TITLE, str(error))
            return False
        self.toast(saveroute.SAVED_TEXT % path)
        return True

    def save_remote_tp(self, document, directory=None, show_success=True):
        """从机器人下载同名 TP 二进制程序（原文 _saveRemoteTpFile 第 250 行）。"""
        device = self.current_device
        if device is None:
            QMessageBox.warning(self, saveroute.TP_NEED_DEVICE_TITLE,
                                saveroute.TP_NEED_DEVICE_TEXT)
            return False
        name = self.remote_name(document)
        tp_name = saveroute.stem_of(name).upper() + saveroute.TP_SUFFIX.upper()
        if directory is None:
            target = saveroute.tp_target(self._save_directory(document), name)
            path, _ = QFileDialog.getSaveFileName(self, saveroute.SAVE_TITLE, target,
                                                  saveroute.TP_FILTER)
            if not path:
                return False
        else:
            path = saveroute.tp_target(directory, name)
        self.toast(saveroute.BUSY_TEXT % tp_name)
        try:
            saveroute.write_bytes(path, devicemod.read_program_bytes(device, tp_name))
        except Exception as error:                       # noqa: BLE001
            QMessageBox.warning(self, saveroute.FAIL_TITLE, str(error))
            return False
        if show_success:
            self.toast(saveroute.SAVED_TEXT % path)
        return True

    def save_remote_all(self, document):
        """LS 与同名 TP 存到同一个目录（原文 _saveAllRemoteFiles 第 125 行）。"""
        device = self.current_device
        if device is None:
            QMessageBox.warning(self, saveroute.ALL_NEED_DEVICE_TITLE,
                                saveroute.ALL_NEED_DEVICE_TEXT)
            return False
        content = self._save_content(document)
        if content is None:
            QMessageBox.warning(self, saveroute.NOT_OPEN_TITLE,
                                saveroute.NOT_OPEN_TEXT % self.remote_name(document))
            return False
        directory = QFileDialog.getExistingDirectory(self, saveroute.DIR_TITLE,
                                                     self._save_directory(document))
        if not directory:
            return False
        name = self.remote_name(document)
        paths = [saveroute.ls_target(directory, name), saveroute.tp_target(directory, name)]
        present = saveroute.existing(paths)
        if present:
            box = QMessageBox(self)
            box.setWindowTitle(saveroute.OVERWRITE_TITLE)
            box.setText(saveroute.overwrite_text(present))
            ok = box.addButton(saveroute.OVERWRITE_OK, QMessageBox.AcceptRole)
            box.addButton(saveroute.OVERWRITE_CANCEL, QMessageBox.RejectRole)
            box.exec_()
            if box.clickedButton() is not ok:
                return False
        try:
            saveroute.write_text(paths[0], content)
        except OSError as error:
            QMessageBox.warning(self, saveroute.FAIL_TITLE, str(error))
            return False
        if not self.save_remote_tp(document, directory=directory, show_success=False):
            self.toast(saveroute.LS_SAVED_PREFIX + paths[0] + saveroute.TP_START_FAILED
                       + saveroute.FAIL_TITLE)
            return False
        self.toast(u"%s%s、%s%s" % (saveroute.LS_SAVED_PREFIX, paths[0],
                                    u"TP 已保存至 ", paths[1]))
        return True

    # ------------------------------------------------------- 标签右键的三个页动作
    # 复刻新增（第 58 轮）：原文这三个动作本来是程序页上的按钮（btnUpload / btnSave /
    # btnSync），标签右键菜单只做转发（editor_manager_context_menu_mixin.py:258 的
    # _triggerPageToolbarAction）。复刻没有页工具栏，所以由这里替按钮回答两件事：
    # 现在能不能点（page_action_state）、点了干什么（trigger_page_action）。
    PAGE_ACTION_UPLOAD = "上传当前程序"
    PAGE_ACTION_SAVE = "保存当前程序"
    PAGE_ACTION_REFRESH = "重新获取当前程序"
    PAGE_ACTION_BLOCKED_TITLE = "当前不可用"
    PAGE_ACTION_BLOCKED_TEXT = {
        PAGE_ACTION_UPLOAD: "当前程序不可上传。",
        PAGE_ACTION_SAVE: "当前程序不可保存。",
        PAGE_ACTION_REFRESH: "当前程序不可重新获取。",
    }

    def document_page(self, route_key):
        """route_key → (面板, 序号, 文档)，找不到给 None（原文的 _getPageByViewKey）。"""
        manager = self.editor_area.find_manager_by_route_key(route_key)
        if manager is None:
            return None
        index = manager._index_for_route_key(route_key)
        if index is None or index < 0 or index >= len(manager.documents):
            return None
        return manager, index, manager.documents[index]

    def page_action_state(self, action_name, route_key):
        """那一项亮不亮：照原文 _isPageToolbarActionEnabled，按钮禁用菜单就灰。"""
        found = self.document_page(route_key)
        if found is None:
            return False
        remote = self.remote_document(found[2])
        if action_name == self.PAGE_ACTION_SAVE:
            return (not remote) or self.current_device is not None
        return bool(remote and self.current_device is not None)

    def trigger_page_action(self, action_name, route_key):
        """菜单里点了上传 / 保存 / 重新获取当前程序。"""
        found = self.document_page(route_key)
        if found is None or not self.page_action_state(action_name, route_key):
            self.info_bar(self.PAGE_ACTION_BLOCKED_TITLE,
                          "%s不可用：%s" % (action_name,
                                            self.PAGE_ACTION_BLOCKED_TEXT.get(action_name, "")),
                          1500)
            return False
        manager, index, document = found
        if action_name == self.PAGE_ACTION_UPLOAD:
            return bool(self.upload_document(document))
        if action_name == self.PAGE_ACTION_SAVE:
            # 原文保存的是这一页；复刻的保存走「当前页」，先切过去再存
            self.editor_area._set_active_manager(manager)
            manager.tabs.setCurrentIndex(index)
            self.save_active()
            return True
        return self.refresh_current_program(manager, index, document)

    def refresh_current_program(self, manager, index, document):
        """重新获取当前程序：照原文的 btnSync，从控制柜再整份读一遍换掉这一页。"""
        if self.current_device is None:
            return False
        name = self.remote_name(document)
        if document.dirty:
            answer = QMessageBox.question(
                self, "重新获取",
                "重新获取会丢掉这一页没保存的修改。\n是否继续？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return False
        try:
            text = devicemod.read_program_text(self.current_device, name)
        except Exception as error:                        # noqa: BLE001
            QMessageBox.warning(self, "重新获取失败",
                                "无法重新获取 %s\n%s" % (name, error))
            return False
        document.text = lsfile.to_display(text)
        document.mark_saved()
        editor = manager.stack.widget(index + 1)
        if editor is not None:
            editor.blockSignals(True)
            editor.setPlainText(document.text)
            editor.blockSignals(False)
            editor.set_baseline()
            editor.runSyntaxValidation()
        manager._refresh_titles()
        self.toast("已重新获取 %s" % name)
        return True

    # ------------------------------------------------ 注释显示（第 169 轮）
    # 原文 mainwindow_sync.pyc 里那条链，逐段照抄，只把「开线程跑」改成「就地跑」：
    #   编辑菜单「切换注释显示」（toolbar.py:261）→ onToolbarEditAction("toggle_comment_display")
    #   （mainwindow_layout.py:728）→ toggleRemoteCommentDisplay（:373，38 字节，只有一句）
    #   → setRemoteCommentDisplayEnabled（:377，1450 字节）
    #   → CommentDisplaySetWorker.run（:20，行 26–57）读 $MNDSP_CMNT / 取反 / 写回
    #   → _onCommentDisplaySetFinished（:513）→ 把打开的远程 LS 逐个重下
    #     （_collectOpenedRemoteLsFiles :442、_getVisibleRemoteLsRouteKeys :483、
    #      _processNextCommentRefresh :558、_onCommentRefreshDownloaded :589）
    #   → _finishCommentRefresh（:619）报结果，失败行写成「- 名字: 原因」。
    COMMENT_DISPLAY_OWNER = "*SYSTEM*"
    COMMENT_DISPLAY_VARIABLE = "$MNDSP_CMNT"
    COMMENT_DISPLAY_UNSAVED_TITLE = "无法切换注释显示"
    COMMENT_DISPLAY_CONFIRM_TITLE = "确认切换注释显示"
    COMMENT_DISPLAY_FAILED_TITLE = "注释显示切换失败"
    COMMENT_DISPLAY_LOG_PREFIX = "切换注释显示失败: "
    COMMENT_DISPLAY_REFRESH_FAIL_PREFIX = "刷新注释显示下载失败: "
    COMMENT_DISPLAY_PAGE_MISSING = "未找到已打开的编辑器页面: "
    COMMENT_DISPLAY_PROCESS_FAIL_PREFIX = "刷新注释显示处理失败: "
    # 原文这些字段都是第一次用到才 getattr(self, …, 默认值)，复刻照样给类属性当默认
    _comment_display_worker = None
    _comment_refresh_worker = None
    _comment_refresh_device = None
    _comment_refresh_enabled = False
    _comment_refresh_total = 0
    _comment_refresh_queue = ()
    _comment_refresh_results = ()
    _pending_comment_refresh_files = ()
    _agent_comment_display_callback = None

    def toggleRemoteCommentDisplay(self):
        """原文 mainwindow_sync.pyc:373（38 字节）：整段只有 `return self.…()` 一句。"""
        return self.setRemoteCommentDisplayEnabled()

    def _comment_worker_running(self, attr):
        """原文 :385 / :389 那两条守卫：那个线程还在跑就不许再开一次。"""
        worker = getattr(self, attr, None)
        running = getattr(worker, "isRunning", None)
        return bool(worker) and callable(running) and bool(running())

    def _comment_display_box(self, title, text, yes_text, cancel_text=None):
        """原文这里用 qfluentwidgets 的 MessageBox 改两个按钮文字（:407 / :419）。

        复刻用 QMessageBox 摆同一套字：确认框是「继续 / 取消」，未保存那条只有
        「知道了」。点 yes 返回 True。
        """
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        yes = box.addButton(yes_text, QMessageBox.AcceptRole)
        if cancel_text:
            box.addButton(cancel_text, QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        box.exec_()
        return box.clickedButton() is yes

    def setRemoteCommentDisplayEnabled(self, enabled=None, confirmed=False, callback=None):
        """原文 :377（1450 字节）：先写机器人变量 $MNDSP_CMNT，再把打开的远程 LS 全重下一遍。

        ``enabled`` 给 None 表示「反过来」——原文把 None 交给 CommentDisplaySetWorker，
        它先读一遍现值再取反（:31–44）；``confirmed=True`` 跳过确认框；``callback``
        收 _finishCommentRefresh 那份结果字典（AI 助手那条路就是这么等的）。
        返回 False 表示根本没开始（没连设备 / 有任务在跑 / 有未保存的页面 / 点了取消），
        True 表示变量已经写下去、后面的刷新也跑完了。
        """
        if getattr(self, "current_device", None) is None:
            self.info_bar("未连接", "请先连接机器人。", 2500, kind="warning")
            return False
        if self._comment_worker_running("_comment_display_worker"):
            self.info_bar("请稍候", "正在切换注释显示，请等待当前操作完成。", 2500, kind="warning")
            return False
        if self._comment_worker_running("_comment_refresh_worker"):
            self.info_bar("请稍候", "正在刷新注释显示，请等待当前操作完成。", 2500, kind="warning")
            return False
        remote_ls_files = self._collectOpenedRemoteLsFiles()
        unsaved_files = [item["filename"] for item in remote_ls_files
                         if self.editor_area.isFileModified(item["route_key"])]
        if unsaved_files:
            file_list = "\n".join("- " + name for name in unsaved_files[:5])
            if len(unsaved_files) > 5:
                file_list += "\n... 以及其他 %d 个文件" % (len(unsaved_files) - 5)
            self._comment_display_box(
                self.COMMENT_DISPLAY_UNSAVED_TITLE,
                "当前有未保存的远程程序，切换注释显示会重新下载程序并覆盖编辑器内容。\n"
                "请先保存或放弃这些修改后再切换。\n\n" + file_list,
                "知道了")
            return False
        if not confirmed:
            if not self._comment_display_box(
                    self.COMMENT_DISPLAY_CONFIRM_TITLE,
                    "切换注释显示会重新下载当前已打开的 %d 个远程 LS 程序。\n\n"
                    "是否继续？" % len(remote_ls_files),
                    "继续", "取消"):
                return False
        self._comment_refresh_device = self.current_device
        self._pending_comment_refresh_files = list(remote_ls_files)
        self._comment_refresh_results = []
        self._agent_comment_display_callback = callback if callable(callback) else None
        self.info_bar("正在切换注释显示", "正在写入机器人变量 $MNDSP_CMNT...", 1000, kind="info")
        written, error_msg = self._write_comment_display_variable(enabled)
        self._onCommentDisplaySetFinished(bool(written), written, error_msg)
        return True

    def _comment_display_tool(self):
        """原文 CommentDisplaySetWorker.run（:20，26–27）自己造一个 FanucWebserverTool。

        :26 的实参是 host_str / device.karel_user / device.karel_password；复刻第 164 轮
        起连接流程会把这个对象留在 self.web_tool 上（device.py:470 class WebTool 就是它），
        有就直接用，没有才照原文再造一个。
        """
        tool = getattr(self, "web_tool", None)
        if tool is not None:
            return tool
        device = getattr(self, "current_device", None)
        if device is None:
            raise RuntimeError("未连接")
        host_str = "%s:%d" % (device.ip, device.web_port)
        return devicemod.WebTool(host_str, device.karel_user, device.karel_password)

    def _write_comment_display_variable(self, target_enabled=None):
        """原文 CommentDisplaySetWorker.run（:20，行 26–57）逐条照抄。

        返回 ``(要写的值, 错误文字)``：错误文字为空表示写成功。原文三种失败各有一句
        「读取 $MNDSP_CMNT 失败」/「无法识别 $MNDSP_CMNT 状态: …」(用 repr)/
        「写入 $MNDSP_CMNT 失败」，异常路径记「切换注释显示失败: 」再把 str(e) 交出去。
        """
        target = target_enabled
        error_msg = ""
        try:
            robot_server = self._comment_display_tool()
            if target is None:                                      # :31
                current_value = robot_server.get_var_value(
                    self.COMMENT_DISPLAY_OWNER, self.COMMENT_DISPLAY_VARIABLE)   # :32
                if current_value is False:                          # :33
                    error_msg = "读取 $MNDSP_CMNT 失败"             # :34
                    return target, error_msg
                current_enabled = alarmcomments.parse_comment_display_value(
                    current_value)                                  # :38
                if current_enabled is None:                         # :39
                    error_msg = "无法识别 $MNDSP_CMNT 状态: %r" % (current_value,)  # :40
                    return target, error_msg
                target = not current_enabled                        # :44
            ok = robot_server.set_var_value(self.COMMENT_DISPLAY_OWNER,
                                            self.COMMENT_DISPLAY_VARIABLE,
                                            1 if target else 0)     # :46–49
            if not ok:                                              # :51
                error_msg = "写入 $MNDSP_CMNT 失败"                  # :52
        except Exception as error:                                  # noqa: BLE001  :53
            applog.write(self.COMMENT_DISPLAY_LOG_PREFIX + str(error), "ERROR")
            error_msg = str(error)                                  # :55
        return target, error_msg

    def _onCommentDisplaySetFinished(self, ok, enabled, error_msg=""):
        """原文 :513：变量写完了 → 记日志、改自动注释开关、开始刷新打开的远程 LS。"""
        if error_msg:                                               # :516
            applog.write(self.COMMENT_DISPLAY_LOG_PREFIX + error_msg, "ERROR")
            self.info_bar(self.COMMENT_DISPLAY_FAILED_TITLE, error_msg, 3000, kind="error")
            callback = self._take_comment_display_callback()         # :527–530
            if callable(callback):
                callback({"ok": False, "enabled": enabled, "error": error_msg,
                          "refreshed_files": []})
            return
        alarmcomments.set_auto_comment_enabled(enabled)             # :533
        applog.write("注释显示变量已切换: enabled=%s" % enabled)      # :534
        files = list(getattr(self, "_pending_comment_refresh_files", ()) or [])   # :535
        if not files:                                               # :536
            self.info_bar("注释显示已" + ("开启" if enabled else "关闭"),
                          "当前没有已打开的远程 LS 程序需要刷新。", 2500, kind="success")
            callback = self._take_comment_display_callback()         # :546–549
            if callable(callback):
                callback({"ok": True, "enabled": enabled, "error": "",
                          "refreshed_files": []})
            return
        self._comment_refresh_enabled = enabled                     # :552
        self._comment_refresh_total = len(files)                    # :553
        self._comment_refresh_results = []                          # :555
        self._comment_refresh_queue = list(files)                   # :556–557
        self._pending_comment_refresh_files = []                    # :556
        self._run_comment_refresh()                                 # :556 _defer(...)

    def _take_comment_display_callback(self):
        callback = getattr(self, "_agent_comment_display_callback", None)
        self._agent_comment_display_callback = None
        return callback

    def _getVisibleRemoteLsRouteKeys(self):
        """原文 :483（548 字节）：每块面板「当前那一页」的远程 LS route_key，当前面板排头。"""
        workspace = getattr(self, "editor_area", None)
        if workspace is None or not hasattr(workspace, "get_managers"):
            return []
        prefix = apppaths.REMOTE_ROUTE_PREFIX
        visible = []
        active_manager = None
        getter = getattr(workspace, "get_active_manager", None)
        if callable(getter):
            active_manager = getter()
        managers = list(workspace.get_managers())                   # :493
        if active_manager in managers:                              # :494–496
            managers.remove(active_manager)
            managers.insert(0, active_manager)
        for manager in managers:                                    # :498
            get_current_route = getattr(manager, "_current_route_key", None)
            if not callable(get_current_route):
                continue
            route_key = get_current_route()
            if not isinstance(route_key, str):                      # :505
                continue
            if not route_key.startswith(prefix):                    # :506
                continue
            if not route_key.lower().endswith(".ls"):               # :507
                continue
            visible.append(route_key)                               # :509
        return visible

    def _collectOpenedRemoteLsFiles(self):
        """' 收集当前设备下已经打开的远程 LS 标签。' —— 原文 :442（850 字节）。

        返回一串 dict，键就是原文那份：route_key / filename / unique_id / is_visible /
        visible_rank；同一台设备、同一个文件名只留第一次，最后按「先可见、再 visible_rank」
        排序。原文用 device_route_identity() 拼「设备身份/文件名」，复刻的
        apppaths.device_route_identity 是同一个函数。
        """
        device = getattr(self, "current_device", None)               # :444
        device_identity = None
        if device is not None:                                       # :445
            device_identity = apppaths.device_route_identity(device)
        prefix = apppaths.REMOTE_ROUTE_PREFIX
        visible_route_keys = self._getVisibleRemoteLsRouteKeys()     # :447
        visible_rank = {key: index for index, key in enumerate(visible_route_keys)}  # :448
        files = []                                                   # :449
        seen = set()                                                 # :450
        for route_key in self.editor_area.getOpenedFiles():          # :452
            if not isinstance(route_key, str):                       # :453
                continue
            if not route_key.startswith(prefix):                     # :455
                continue
            if not route_key.lower().endswith(".ls"):
                continue
            unique_id = route_key.replace(prefix, "")                # :458
            parts = unique_id.split("/")                             # :459
            if len(parts) >= 2 and device_identity and parts[0] != device_identity:  # :460
                continue
            if parts:                                                # :463
                filename = parts[-1]
            else:
                filename = os.path.basename(unique_id)
            if not filename:                                         # :464
                continue
            normalized_key = route_key.casefold()                    # :467
            if normalized_key in seen:                               # :468
                continue
            seen.add(normalized_key)                                 # :470
            files.append({                                           # :472–477
                "route_key": route_key,
                "filename": filename,
                "unique_id": ("%s/%s" % (device_identity, filename)
                              if device_identity else unique_id),
                "is_visible": route_key in visible_rank,
                "visible_rank": visible_rank.get(route_key, 9999),
            })
        files.sort(key=lambda item: (0 if item.get("is_visible") else 1,
                                     item.get("visible_rank", 9999)))     # :480
        return files

    def _run_comment_refresh(self):
        """原文 :556 用 fileController._defer 把 _processNextCommentRefresh 排进界面线程。

        复刻是同步的：一条条跑，队列空了 _processNextCommentRefresh 自己会调
        _finishCommentRefresh() 收尾。
        """
        while self._processNextCommentRefresh():
            pass

    def _processNextCommentRefresh(self):
        """原文 :558（582 字节）：取一个文件，下载它，然后交给 _onCommentRefreshDownloaded。

        原文固定返回 None（下载完再 _defer 下一个）；复刻同步，返回 True 表示这次真处理了
        一个文件、False 表示队列已空（并且已经收尾）。
        """
        queue = list(getattr(self, "_comment_refresh_queue", ()) or [])   # :560–562
        if not queue:                                                # :563–565
            self._finishCommentRefresh()
            return False
        item = queue.pop(0)                                          # :567
        filename = item["filename"]                                  # :568
        current = getattr(self, "_comment_refresh_total", 0) - len(queue)     # :569
        total = getattr(self, "_comment_refresh_total", current)     # :570
        self._comment_refresh_queue = queue
        if item.get("is_visible"):                                   # :572
            self.info_bar("正在刷新注释显示",                          # :574–580
                          "正在重新下载当前可见程序 %s (%d/%d)..." % (filename, current, total),
                          1000, kind="info")
        device = getattr(self, "_comment_refresh_device", None) or self.current_device   # :583
        content, error_msg = "", ""
        try:
            content = devicemod.read_program_text(device, filename)   # :584 FtpDownloadWorker
        except Exception as error:                                   # noqa: BLE001
            error_msg = str(error)
        self._onCommentRefreshDownloaded(item["route_key"], filename, content,
                                         error_msg, item["unique_id"])     # :585
        return True

    def _onCommentRefreshDownloaded(self, route_key, filename, content, error_msg,
                                    unique_id=""):
        """原文 :589（998 字节）：失败记一行；成功就写进设备缓存、换掉那一页的正文。

        原文换正文走 page.updateContent(…) + page.resetModifiedState()，复刻对应
        document.text / mark_saved + editor.setPlainText + set_baseline +
        runSyntaxValidation（和 refresh_current_program 同一套）。
        """
        if error_msg:                                                # :590–592
            applog.write(self.COMMENT_DISPLAY_REFRESH_FAIL_PREFIX + filename
                         + ", error=" + str(error_msg), "ERROR")
            self._comment_refresh_results.append((filename, False, error_msg))
            return
        try:
            device = getattr(self, "_comment_refresh_device", None) or self.current_device  # :596–599
            cache_dir = apppaths.device_cache_dir(device)
            if not cache_dir.exists():
                cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = apppaths.device_cache_path(device, filename)
            with open(str(cache_file), "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
            apppaths.write_device_cache_metadata(device, filename)
            found = self.document_page(route_key)                     # :609–610
            if found is None:
                raise RuntimeError(self.COMMENT_DISPLAY_PAGE_MISSING + route_key)
            manager, index, document = found
            document.text = lsfile.to_display(content)                # :611 updateContent
            document.mark_saved()                                     # :611 resetModifiedState
            editor = manager.stack.widget(index + 1)
            if editor is not None:
                editor.blockSignals(True)
                editor.setPlainText(document.text)
                editor.blockSignals(False)
                editor.set_baseline()
                editor.runSyntaxValidation()
            manager._refresh_titles()
            self._comment_refresh_results.append((filename, True, ""))    # :613
        except Exception as error:                                    # noqa: BLE001  :614–615
            applog.write(self.COMMENT_DISPLAY_PROCESS_FAIL_PREFIX + str(error), "ERROR")
            self._comment_refresh_results.append((filename, False, str(error)))

    def _finishCommentRefresh(self, callback=None):
        """原文 :619（922 字节）：收摊，报一句 InfoBar，把结果字典交给 callback。

        成功：「注释显示已开启/关闭」+「已刷新 N 个已打开程序。」，3000 ms；
        有失败：「…，部分刷新失败」+ 前 5 行「- 名字: 原因」+「... 以及其他 N 个文件」，
        5000 ms。字典键：ok / enabled / refreshed_files / failed_files / error。
        """
        enabled = getattr(self, "_comment_refresh_enabled", False)      # :620–622
        results = list(getattr(self, "_comment_refresh_results", ()) or [])   # :623
        success_count = sum(1 for _name, ok, _message in results if ok)       # :624
        failed = [(name, message) for name, ok, message in results if not ok]  # :625
        self._pending_comment_refresh_files = []                        # :626
        self._comment_refresh_queue = []                                # :627
        self._comment_refresh_device = None                             # :629
        callback = callback if callable(callback) else self._take_comment_display_callback()
        result = {                                                      # :632
            "ok": not bool(failed),
            "enabled": enabled,
            "refreshed_files": [name for name, ok, _message in results if ok],
            "failed_files": [{"filename": name, "error": message}
                             for name, message in failed],
            "error": "部分程序刷新失败。" if failed else "",
        }
        if failed:                                                      # :640–656
            fail_lines = "\n".join("- " + name + ": " + message
                                   for name, message in failed[:5])
            if len(failed) > 5:
                fail_lines += "\n... 以及其他 %d 个文件" % (len(failed) - 5)
            self.info_bar("注释显示已" + ("开启" if enabled else "关闭") + "，部分刷新失败",
                          "已刷新 %d 个程序。\n%s" % (success_count, fail_lines),
                          5000, kind="warning")
        else:                                                           # :658–667
            self.info_bar("注释显示已" + ("开启" if enabled else "关闭"),
                          "已刷新 %d 个已打开程序。" % success_count,
                          3000, kind="success")
        if callable(callback):
            callback(result)
        return result

    # ------------------------------------------------- 比较程序版本（第 65 轮）
    # 原文 mainwindow_file_action.py 第 421 行 onPropertiesRequested 里的字面，逐个照抄
    FILE_PROPERTIES_TITLE_SUFFIX = " 属性"
    FILE_PROPERTIES_EMPTY_TITLE = titletexts.TITLE_INFO
    FILE_PROPERTIES_EMPTY_TEXT = "该文件暂无本地缓存信息"
    FILE_PROPERTIES_ERROR_PREFIX = "获取属性失败: "
    FILE_PROPERTIES_SIZE_PREFIX = "大小: "
    FILE_PROPERTIES_SIZE_SUFFIX = " bytes\n修改时间: "
    FILE_PROPERTIES_PATH_PREFIX = "\n路径: "
    FILE_PROPERTIES_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

    def compare_file(self, route_key):
        """只读比较窗口：原文 mainwindow_file_action.py 的 onCompareFileRequested。

        原文是把 document 连同机器人上的正文一起交给 ProgramDiffDialog；复刻没有设备就
        先给 None，窗口右栏自己写「无法读取机器人版本，请重新读取机器人」，
        连了设备时点「重新读取机器人」再补上（refresh_compare_remote）。
        """
        found = self.document_page(route_key)
        if found is None:
            return None
        document = found[2]
        if not str(document.name).lower().endswith(".ls"):
            return None
        remote = bool(self.remote_document(document))
        device_ip = ""
        remote_content = None
        if remote and self.current_device is not None:
            device_ip = getattr(self.current_device, "ip", "") or ""
            try:
                remote_content = devicemod.read_program_text(
                    self.current_device, self.remote_name(document))
            except Exception:                                # noqa: BLE001
                remote_content = None
        dialog = getattr(self, "program_diff_dialog", None)
        reusable = (dialog is not None
                    and getattr(dialog, "route_key", None) == route_key
                    and not getattr(dialog, "_disposed", True))
        if reusable:
            if remote_content is not None:
                dialog.setRemoteContent(remote_content)
            dialog.reactivate()
            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        if dialog is not None and not getattr(dialog, "_disposed", True):
            dialog.dispose()
            dialog.close()
        dialog = progdiffdialog.ProgramDiffDialog(
            document, remote_content=remote_content, upload_content=None,
            upload_content_provider=None, route_key=route_key, device_ip=device_ip,
            upload_context=None, parent=self, owner=self,
            file_type="REMOTE" if remote else "LOCAL")
        dialog.remoteRefreshRequested.connect(
            lambda: self.refresh_compare_remote(dialog))
        dialog.cancelUploadRequested.connect(lambda: self.toast("已取消上传"))
        dialog.forceUploadRequested.connect(
            lambda: self.force_upload_compare(dialog))
        self.program_diff_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def refresh_compare_remote(self, dialog):
        """比较窗口上的「重新读取机器人」（原文 remoteRefreshRequested）。"""
        if self.current_device is None:
            self.toast(progdiffdialog.TIP_REMOTE_UNREADABLE)
            return False
        try:
            text = devicemod.read_program_text(self.current_device,
                                               self.remote_name(dialog.document))
        except Exception:                                    # noqa: BLE001
            self.toast(progdiffdialog.TIP_REMOTE_UNREADABLE)
            return False
        dialog.setRemoteContent(text)
        return True

    def force_upload_compare(self, dialog):
        """比较窗口上的「仍然覆盖并上传」：原文强推待上传正文，复刻走已有的上传动作。"""
        if not self.upload_document(dialog.document):
            return False
        self.toast("已上传 %s" % dialog.document.name)
        return True

    def show_file_properties(self, name, path=""):
        """资源管理器右键「显示文件属性」：照原文 onPropertiesRequested 用一条信息条（不是弹窗）。

        原文标题是「文件名 + 属性」，正文三行：大小（字节数）/ 修改时间 / 路径；
        磁盘上找不到这一份就说「该文件暂无本地缓存信息」，stat 出错就说「获取属性失败: …」。
        """
        target = str(path or "")
        label = os.path.basename(str(name or target))
        if not target or not os.path.exists(target):
            self.info_bar(self.FILE_PROPERTIES_EMPTY_TITLE,
                          self.FILE_PROPERTIES_EMPTY_TEXT, 3000)
            return False
        try:
            stat = os.stat(target)
            size = int(stat.st_size)
            mtime = time.strftime(self.FILE_PROPERTIES_TIME_FORMAT,
                                  time.localtime(stat.st_mtime))
        except OSError as error:                             # 读不到就照实说读不到
            self.info_bar(self.FILE_PROPERTIES_EMPTY_TITLE,
                          self.FILE_PROPERTIES_ERROR_PREFIX + str(error), 3000)
            return False
        self.info_bar(label + self.FILE_PROPERTIES_TITLE_SUFFIX,
                      self.FILE_PROPERTIES_SIZE_PREFIX + "%d" % size
                      + self.FILE_PROPERTIES_SIZE_SUFFIX + mtime
                      + self.FILE_PROPERTIES_PATH_PREFIX + target, 3000)
        return True

    # ------------------------------------------------------- 查找调用位置（第 58 轮）
    CALLERS_PANEL_TITLE = "调用位置"

    def caller_sources(self, skip_document=None):
        """给「查找调用位置」准备要扫的程序：打开着的每一页 + 本地文件夹里的文件。

        原程序走 ProgramCallSearchWorker，一边扫一边报进度，还能扫机器人上的程序；
        复刻这里只扫手上已有的内容（不联网），所以面板上会写明扫了几个程序。
        """
        sources = []
        seen = set()
        for manager in self.editor_area.get_managers():
            for document in manager.documents:
                if document is skip_document:
                    continue
                stem = os.path.splitext(document.name)[0].upper()
                key = "open:" + stem
                if key in seen:
                    continue
                seen.add(key)
                sources.append({"name": stem, "text": document.text})
        for path in getattr(self, "folder_files", []) or []:
            stem = os.path.splitext(os.path.basename(path))[0].upper()
            key = "open:" + stem
            if key in seen:
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    raw = handle.read()
            except OSError:
                continue
            seen.add(key)
            sources.append({"name": stem, "text": lsfile.to_display(raw)})
        return sources

    def find_program_callers(self, route_key):
        """标签右键「查找调用位置」：谁 CALL / RUN 了这个程序。"""
        found = self.document_page(route_key)
        if found is None:
            return None
        document = found[2]
        target = os.path.splitext(document.name)[0].upper()
        return self.show_program_callers(target, document, route_key)

    def find_program_callers_for(self, name, path=""):
        """# 复刻新增（第 59 轮）— 资源管理器右键「查找调用位置」：那一页开没开都行。"""
        target = os.path.splitext(str(name or ""))[0].upper()
        if not target:
            return None
        document = self.explorer_program_document(name, path)
        self.callers_explorer_name = name
        self.callers_explorer_path = path or ""
        key = "local:" + target
        return self.show_program_callers(target, document, key)

    def show_program_callers(self, target, document, route_key):
        """两条「查找调用位置」共用的这一段：扫一遍，把结果丢到面板上。"""
        sources = self.caller_sources(skip_document=document)
        hits = programcalls.scan_programs(sources, target)
        scope = "扫了 %d 个程序" % len(sources)
        if self.current_device is None:
            scope += "，没连设备，机器人上的程序没查"
        panel = getattr(self, "callers_panel", None)
        if panel is None:
            panel = callpanel.ProgramCallersPanel(self)
            panel.close_requested.connect(panel.hide)
            panel.refresh_requested.connect(self.refresh_program_callers)
            panel.result_activated.connect(self.open_caller)
            self.callers_panel = panel
        self.callers_route_key = route_key
        panel.set_results(target, hits, scope)
        panel.show()
        panel.raise_()
        panel.activateWindow()
        return hits

    def refresh_program_callers(self):
        """面板上的「重新查找」：按上次那个程序再扫一遍。"""
        name = getattr(self, "callers_explorer_name", "")
        if name:
            return self.find_program_callers_for(
                name, getattr(self, "callers_explorer_path", ""))
        route_key = getattr(self, "callers_route_key", "")
        if route_key:
            return self.find_program_callers(route_key)
        return None

    def open_caller(self, program_name, line):
        """双击一条结果：打开调用的那个程序，跳到对应那一行。"""
        stem = os.path.splitext(program_name)[0].upper()
        for manager in self.editor_area.get_managers():
            for index, document in enumerate(manager.documents):
                if os.path.splitext(document.name)[0].upper() != stem:
                    continue
                self.editor_area._set_active_manager(manager)
                manager.tabs.setCurrentIndex(index)
                self.goto_line(int(line))
                return True
        for path in getattr(self, "folder_files", []) or []:
            if os.path.splitext(os.path.basename(path))[0].upper() != stem:
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    raw = handle.read()
            except OSError:
                continue
            document = lsfile.Document(os.path.basename(path), raw,
                                       group="Local: 本地文件", path=path)
            self.editor_area.open_document(document)
            self.goto_line(int(line))
            return True
        if self.current_device is not None:
            self.open_remote_program(program_name)
            self.goto_line(int(line))
            return True
        self.toast("找不到程序 %s" % program_name)
        return False

    def toggle_diagnostics_panel(self):
        """页工具栏的诊断按钮（第 150 轮）：开合「代码问题」面板。

        原文 EditorPage.toggleDiagnosticsPanel（editor_page.py 第 206 行）把提示里
        那句「点击打开问题面板」办成：面板藏着就露出来，露着就收起来。
        """
        panel = self.diagnostics
        panel.setVisible(not panel.isVisible())
        return panel.isVisible()

    def goto_line(self, line):
        editor = self.editor_area.active_editor()
        if not editor:
            return
        # 第 79 轮：原文「跳到某个文件的某一行」是 EditorManagerNavigationMixin.jumpToLine
        # （认 route_key、行号从 0 起算）。先走它，认不出这一页时再退回页自己的 goto_line。
        document = self.editor_area.active_document()
        route_key = self.editor_area._route_key(document) if document is not None else ""
        if route_key and self.editor_area.jumpToLine(route_key, int(line) - 1):
            return
        editor.goto_line(line)

    def goto_line_later(self, line):
        """# 复刻新增：搜索面板的结果——程序刚打开，等这一轮事件走完再跳行。"""
        QTimer.singleShot(0, lambda: self.goto_line(line))

    # --------------------------------------- 查找调用位置（第 96 轮，原文那条真路）
    # 原文 app/ui/main_window_parts/mainwindow_program_calls.py 的 ProgramCallsMixin，
    # 八个方法名字一个不改地摆在这里；上一节那个小弹窗（第 58 轮）留着不动，旧套件还在用。
    def _initProgramCalls(self):
        """原文第 13 行：先把两个计数摆好，再挂上「有程序在改」「正在同步」两个钩子。

        原文挂的是文件控制器与同步控制器那两个信号中心；复刻这两件事分别落在
        `_watchProgramCallWrite(worker)` 与 `_onProgramCallSyncStarted/_Finished` 上，
        由会改机器人程序的那些地方来叫（见文档 §70 的接线说明）。
        """
        self._programCallWrites = {}
        self._programCallSyncActive = False

    def program_call_route(self, name, path=""):
        """把「查哪个程序」折成一条 route：连着设备就是机器人那一支，否则本地项目那一支。

        原文档里的 route 是资源管理器/标签随手带过来的 dict，键就这几个：kind、device、
        endpoint、root、target、path、filename、comment、uses_snapshot、scope、scope_detail。
        """
        target = callsearch.program_stem(name)
        if not target:
            return None
        comment = ""
        for manager in self.editor_area.get_managers():
            found = None
            for document in manager.documents:
                if os.path.splitext(document.name)[0].upper() == target:
                    found = document
                    break
            if found is not None:
                comment = programcalls.extract_program_comment(
                    getattr(found, "text", "") or "")
                break
        if not comment:
            # 没开着这一页就退到磁盘上的文件：结果区顶上那行注释就是从这里来的
            candidate = path
            if not candidate:
                for item in getattr(self, "folder_files", []) or []:
                    if os.path.splitext(os.path.basename(item))[0].upper() == target:
                        candidate = item
                        break
            if candidate and os.path.isfile(candidate):
                try:
                    comment = programcalls.extract_program_comment(
                        fileutils.FileUtils.read_file_with_auto_encoding(candidate))
                except Exception:
                    comment = ""
        if self.current_device is not None:
            return callsearch.device_route(self.current_device, name, path, comment)
        return callsearch.project_route(getattr(self, "folder", "") or "", name,
                                        path, comment)

    def program_call_sources(self, route):
        """要扫哪些程序：打开着的每一页 + 本地文件夹里的文件（机器人那一支用本次的快照）。

        正文一律先过 `lsfile.to_display`，跟编辑区里看到的一模一样——结果区点一条就按这个
        行号跳，行号不对齐就会跳偏。名字取 /MN 那一段之外的原名（去掉扩展名、转大写）。
        """
        root = str((route or {}).get("root") or getattr(self, "folder", "") or "")
        sources = []
        seen = set()
        for manager in self.editor_area.get_managers():
            for document in manager.documents:
                stem = os.path.splitext(document.name)[0].upper()
                if not stem or stem in seen:
                    continue
                seen.add(stem)
                raw = getattr(document, "text", "") or ""
                sources.append({
                    "name": stem,
                    "filename": document.name,
                    "text": lsfile.to_display(raw),
                    "path": getattr(document, "path", "") or "",
                    "root": root,
                    "comment": programcalls.extract_program_comment(raw),
                })
        for path in fileutils.FileUtils.collect_program_files(
                getattr(self, "folder_files", []) or []):
            stem = os.path.splitext(os.path.basename(path))[0].upper()
            if not stem or stem in seen:
                continue
            try:
                raw = fileutils.FileUtils.read_file_with_auto_encoding(path)
            except Exception:
                continue
            seen.add(stem)
            sources.append({
                "name": stem,
                "filename": os.path.basename(path),
                "text": lsfile.to_display(raw),
                "path": path,
                "root": root,
                "comment": programcalls.extract_program_comment(raw),
            })
        return sources

    def findProgramCallers(self, route=None, refresh=False):
        """原文第 20 行：查「谁调用了这个程序」。route 不给就按当前这一页算。

        三道门照原文的次序：设备对不对 → 本地项目还在不在 → 有没有程序正在改或正在同步。
        任何一道过不去就只出一条提示，不动结果区。
        """
        if route is None:
            document = self.editor_area.active_document()
            if document is None:
                return None
            route = self.program_call_route(getattr(document, "name", ""),
                                            getattr(document, "path", "") or "")
        if not route:
            return None
        if refresh:
            route = dict(route)
            route["refresh"] = True
        blocked = callsearch.blocker(route, self.current_device,
                                     bool(self._programCallWrites),
                                     self._programCallSyncActive)
        if blocked is not None:
            title, text, scope, detail = blocked
            body = text if not (scope or detail) else text + "\n" + (scope or detail)
            self.info_bar(title, body)
            return None
        panel = getattr(self, "callSearchPanel", None)
        if panel is None:
            panel = callpanel.ProgramCallPanel(self.leftPane)
            panel.closeRequested.connect(
                lambda: self.leftPane.setCurrentWidget(self.explorer))
            panel.refreshRequested.connect(self._refreshProgramCallers)
            panel.resultActivated.connect(self._openProgramCallResult)
            self.callSearchPanel = panel
            self.leftPane.addWidget(panel)
        worker = callsearch.CallScanWorker(route.get("target"),
                                           self.program_call_sources(route), route)
        self.leftPane.setCurrentWidget(panel)
        panel.begin(route, worker)
        worker.start()
        return worker

    def _refreshProgramCallers(self, *ignored):
        """原文第 85 行：结果区那个刷新按钮，拿上次的 route 再跑一遍。"""
        panel = getattr(self, "callSearchPanel", None)
        if panel is None:
            return None
        route = dict(panel.request)
        route["refresh"] = True
        return self.findProgramCallers(route)

    def _onProgramCallSyncStarted(self):
        """原文第 90 行：开始同步机器人程序了——手上这份快照马上就旧了。"""
        self._programCallSyncActive = True
        panel = getattr(self, "callSearchPanel", None)
        if panel is not None:
            panel.invalidateRemote(callsearch.TEXT_SYNC_PENDING, can_refresh=False)

    def _onProgramCallSyncFinished(self, ok=True):
        """原文第 98 行：同步结束了——成没成都留一句话，让人自己点刷新。"""
        self._programCallSyncActive = False
        panel = getattr(self, "callSearchPanel", None)
        if panel is not None:
            panel.invalidateRemote(callsearch.TEXT_SYNC_DONE if ok
                                   else callsearch.TEXT_SYNC_FAILED,
                                   can_refresh=True)

    def _watchProgramCallWrite(self, worker):
        """原文第 106 行：一个会改机器人程序的活儿开工了，干完就让结果区过期。

        原文按「这台设备上还有几个活儿在跑」记数；同一个键第二次进来就叠一层，干完减一层。
        """
        if not getattr(worker, "mutates_remote_programs", False):
            return False
        key = apppaths.device_endpoint_key(self.current_device)
        self._programCallWrites[key] = self._programCallWrites.get(key, 0) + 1

        def invalidate():
            panel = getattr(self, "callSearchPanel", None)
            if panel is None:
                return
            if panel.request.get("device") != apppaths.device_endpoint_key(
                    self.current_device):
                return
            panel.invalidateRemote(callsearch.TEXT_REMOTE_CHANGED, can_refresh=True)

        def finished():
            self._programCallWrites.pop(key, None)

        worker.finished.connect(invalidate)
        worker.finished.connect(finished)
        return True

    def _invalidateLocalProgramCalls(self, root):
        """原文第 128 行：本地那个项目被关掉了，结果区里那一份也就没法再跳了。"""
        panel = getattr(self, "callSearchPanel", None)
        if panel is None:
            return False
        current = str(panel.request.get("root") or "")
        if not current or not root:
            return False
        if os.path.normcase(os.path.abspath(current)) != os.path.normcase(
                os.path.abspath(str(root))):
            return False
        panel.invalidate(callsearch.TEXT_LOCAL_REMOVED, can_refresh=False)
        return True

    def _openProgramCallResult(self, result):
        """原文第 133 行：双击一条结果——先把打开的正文对着结果核一遍，再跳那一行。"""
        if not isinstance(result, dict):
            return False
        target = str(result.get("target") or "")
        filename = str(result.get("filename") or result.get("program") or "")
        line = int(result.get("line") or 0)
        root = str(result.get("root") or (result.get("request") or {}).get("root") or "")
        if root and self.folder and os.path.normcase(os.path.abspath(root)) != \
                os.path.normcase(os.path.abspath(self.folder)):
            panel = getattr(self, "callSearchPanel", None)
            if panel is not None:
                panel.invalidate(callsearch.TEXT_LOCAL_REMOVED, can_refresh=False)
            return False
        if not self.open_caller(filename, line):
            return False
        if line <= 0:
            # 原文里顶层那一条只代表「这个程序里有一处」，没有具体行 → 打开就好
            return True
        editor = self.editor_area.active_editor()
        content = editor.toPlainText() if editor is not None else ""
        confirmed = callsearch.confirm_result(result, content, target)
        if not confirmed:
            self.info_bar(callsearch.TITLE_OUTDATED, callsearch.TEXT_OUTDATED)
            return False
        self.goto_line(confirmed)
        return True

    def _comment(self, comment):
        editor = self.editor_area.active_editor()
        if editor:
            editor.toggle_comment(comment)

    def format_program(self):
        editor = self.editor_area.active_editor()
        if editor:
            editor.format_program()
            self.toast("已格式化")

    def toggle_comments(self):
        self.dim_comments = not self.dim_comments
        self.editor_area.set_dim_comments(self.dim_comments)
        self.toast("注释已淡化显示" if self.dim_comments else "注释正常显示")

    def _forward_shortcut(self):
        editor = self.editor_area.active_editor()
        if editor:
            editor.setFocus()
            action = self.sender()
            if isinstance(action, QAction) and action.shortcut():
                QApplication.postEvent(
                    editor, __import__("PyQt5.QtGui", fromlist=["QKeyEvent"]).QKeyEvent(
                        __import__("PyQt5.QtCore", fromlist=["QEvent"]).QEvent.KeyPress,
                        action.shortcut()[0], Qt.ControlModifier))

    def showQuickOpen(self):
        """原文 mainwindow_quick_open.py 的 showQuickOpen（第 13 行）：开一次浮层。

        已经开着就只把焦点放回搜索框，不另开一个。原文在这里还有一道
        `_startupReady` 闸（启动没就绪就不开）—— 第 98 轮起复刻也有了这一步，
        闸在 app/startup.py 里。
        盒子不 exec —— 它是 `Qt.Popup` 浮层，所以要留在 `self._quickOpenDialog` 上。
        """
        if getattr(self, "_startupReady", True) is False:
            return None
        existing = getattr(self, "_quickOpenDialog", None)
        if existing is not None and existing.isVisible():
            existing.searchEdit.setFocus()
            existing.searchEdit.selectAll()
            return existing
        dialog = quickopen.QuickOpenDialog(self)
        dialog.programSelected.connect(self._openQuickOpenProgram)
        dialog.activeProgramsRequested.connect(self._queryQuickOpenActivePrograms)
        dialog.dismissed.connect(self._cancelQuickOpenQuery)
        self._quickOpenDialog = dialog
        recent = self._quickOpenRecent()
        dialog.prepare(self._quickOpenEntries(), recent,
                       connected=bool(self.current_device))
        dialog.showAtTop()
        return dialog

    def _quickOpenEntries(self):
        """原文 _quickOpenEntries（第 35 行）：把资源管理器树上的叶子凑成一张程序表。

        树上能开的两类叶子是 ``("path", 本地绝对路径)`` 与 ``("remote", 机器人程序名)``，
        都只认 ``.ls``。已打开的那些从编辑器页上取名字，不分大小写。

        原文这里还多几道，复刻没有：`excluded_routes`（本地与设备是同一份文件时只留设备
        那条）、`is_file_openable_for_pane_actions`、以及从已打开正文里用
        `extract_program_comment` 摘注释 —— 所以复刻的 ``comment`` 一律是空的。
        """
        items = self._quickOpenTreeLeaves()
        opened = set()
        for document in getattr(self.editor_area, "documents", []) or []:
            name = str(getattr(document, "name", "") or "")
            if name:
                opened.add(name)
        local_files = []
        remote_names = []
        for kind, value in items:
            text = str(value or "")
            if not text.lower().endswith(quickopen.SHORT_SUFFIX):
                continue
            if kind == "path":
                local_files.append((os.path.basename(text), text))
            elif kind == "remote":
                remote_names.append(text)
        device = getattr(self, "current_device", None)
        return quickopen.collect_entries(
            local_files=local_files, remote_names=remote_names, open_names=opened,
            device_name=getattr(device, "name", "") or "",
            device_ip=getattr(device, "ip", "") or "",
            device_key=apppaths.device_endpoint_key(device))

    def _quickOpenTreeLeaves(self):
        """树上能打开的两类叶子：``("path", 绝对路径)`` / ``("remote", 程序名)``。"""
        tree = getattr(getattr(self, "explorer", None), "tree", None)
        found = []
        if tree is None:
            return found
        stack = [tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            data = item.data(0, Qt.UserRole)
            if isinstance(data, tuple) and data:
                if data[0] in ("path", "remote") and len(data) > 1:
                    found.append((data[0], data[1]))
                    continue
            for index in range(item.childCount()):
                stack.append(item.child(index))
        return found

    def _quickOpenRecent(self):
        """最近打开那 50 条：原文存配置的 `quickOpenRecent`，只认列表。"""
        recent = config.get(quickopen.RECENT_KEY, [])
        return list(recent) if isinstance(recent, list) else []

    def _rememberQuickOpenProgram(self, entry):
        """原文 _rememberQuickOpenProgram（第 97 行）：这次打开的挪到最前，最多 50 条。

        原文不吃参数，是自己去问当前那一页要 route_key / 文件名；复刻由调用方把选中的
        那条传进来，等价。
        """
        record = quickopen.remember_recent(self._quickOpenRecent(), entry)
        config.put(quickopen.RECENT_KEY, record)
        return record

    def _cancelQuickOpenQuery(self):
        """原文 _cancelQuickOpenQuery（第 130 行）：盒子收起时把还在读的那个线程打断。

        原文先换一个令牌（``object()``，只比身份不问内容），这样旧线程回来的结果一眼就
        认不出自己；再打断线程，让它下次问 ``cancelled()`` 时就收手。
        """
        self._quickOpenQueryToken = object()
        worker = getattr(self, "_quickOpenWorker", None)
        if worker is not None:
            worker.requestInterruption()
        return False

    def _queryQuickOpenActivePrograms(self):
        """原文 _queryQuickOpenActivePrograms（第 136 行）：问机器人「现在跑的是哪几个」。

        第 172 轮起照原文起 ``ActiveProgramWorker``（app/activeprogramworker.py）：它自己去读
        PRGSTATE 的任务表和示教器当前程序，读回来在 ``finished`` 里并成列表。三条拦路话术
        （没设备 / 上一个还在结束 / 设备已变化）与那个令牌都照原文。

        ``finished`` 里有两处按复刻的树改写，不是原文写法（原文走树上 System / PC 两个根）：
        见那段注释。原文 ``copy`` / ``replace`` 是模块级导入，复刻放在这里，免得把
        mainwindow.py 上面那些钉住的行号往下推。
        """
        import copy
        from dataclasses import replace
        from activeprogramworker import ActiveProgramWorker

        dialog = getattr(self, "_quickOpenDialog", None)
        if dialog is None:
            return None
        device = getattr(self, "current_device", None)
        if device is None:
            dialog.setActiveLoading()
            dialog.setActivePrograms([], quickopen.DEVICE_GONE)
            dialog.activeButton.setEnabled(False)
            return None
        old_worker = getattr(self, "_quickOpenWorker", None)
        if old_worker is not None:
            if not old_worker.isInterruptionRequested():
                return None
            dialog.setActiveLoading()
            dialog.setActivePrograms([], quickopen.BUSY_QUERY)
            return None
        token = self._quickOpenQueryToken = object()
        endpoint = apppaths.device_endpoint_key(device)
        # 原文第 155 行 copy(device)：线程拿到的是那一刻的配置，后面连接变了不影响它。
        worker = ActiveProgramWorker(copy.copy(device))
        self._quickOpenWorker = worker
        dialog.setActiveLoading()

        def finished(programs, error):
            """原文第 159 行：令牌换了、盒子关了、设备换了，三种情况都不认这个结果。"""
            if token is not self._quickOpenQueryToken or not dialog.isVisible():
                return None
            if (self.current_device is None
                    or apppaths.device_endpoint_key(self.current_device) != endpoint):
                dialog.setActivePrograms([], quickopen.STALE_LIST)
                dialog.activeButton.setEnabled(False)
                return None
            remote = {}
            hidden = set()
            for entry in self._quickOpenEntries():
                if entry.device_key != endpoint:
                    continue
                # 原文第 169 行这里走的是树上 root_remote_sys / root_remote_pc 两个根，把「只在
                # System / PC 那两个节点下」的名字收进 hidden，免得它们被当成「程序列表里没有」。
                # 复刻的树不按这两个根分叉（见 _quickOpenTreeLeaves），所以改成按名字认：
                # 名字不像用户 LS 程序的那些算 hidden，不参与下面的匹配。**这一处是替身。**
                if quickopen.is_system_program(entry.filename):
                    hidden.add(quickopen.program_name(entry.filename).casefold())
                    continue
                remote[quickopen.program_name(entry.filename).casefold()] = entry
            results = []
            missing = []
            for program in programs:
                name = str(program.get("program") or "")
                entry = remote.get(name.casefold())
                if entry is None:
                    if name.casefold() not in hidden:
                        missing.append(name)
                    continue
                results.append(replace(entry, status=program.get("status") or ""))
            # 原文就是拿「；」把 worker 带回来的 error 和这句拼起来，所以 worker 那边没出错
            # 时这句前面会多一个「；」——照抄，不修饰。
            if missing:
                error = "；".join([error, quickopen.MISSING_PREFIX
                                  + quickopen.MISSING_JOIN.join(missing)
                                  + quickopen.MISSING_SUFFIX])
            elif not results and programs:
                error = "；".join([error, quickopen.HIDDEN_SYSTEM])
            dialog.setActivePrograms(results, error)
            return None

        def release():
            """线程真正结束后才放开引用（原文走 FileController._start_worker 那层）。

            原文第 191 行是 ``self.fileController._start_worker(worker, "_quickOpenWorker",
            self)``，那个帮手在 ``worker.finished`` 上挂了 cleanup（第 130 行）：从登记表里
            摘掉、把名下那个属性清回 None（前提是还指着自己）、再 ``deleteLater()``。复刻的
            窗口上没有 fileController 这一层，所以在就地做同样三件事。**这一处是替身。**
            """
            if getattr(self, "_quickOpenWorker", None) is worker:
                self._quickOpenWorker = None
            worker.deleteLater()

        worker.resultReady.connect(finished)
        worker.finished.connect(release)
        try:
            worker.start()
        except Exception:
            release()
            raise
        return None

    def _openQuickOpenProgram(self, entry):
        """原文 _openQuickOpenProgram（第 111 行）：设备换了就拦下，否则打开并记住。

        顺序照原文：先认设备（这行的 ``device_key`` 跟当前设备不是同一台就提示重新打开），
        再记最近打开，最后才真去开 —— 本地文件不存在只提示、不抛错。
        """
        if entry is None:
            return None
        device = getattr(self, "current_device", None)
        if entry.file_type == quickopen.TYPE_REMOTE and device is None:
            self.toast(quickopen.DEVICE_GONE)
            return None
        current_key = apppaths.device_endpoint_key(device) if device is not None else ""
        if entry.device_key and entry.device_key != current_key:
            self.toast(quickopen.DEVICE_CHANGED_TITLE + "，"
                       + quickopen.DEVICE_CHANGED_TEXT)
            return None
        self._rememberQuickOpenProgram(entry)
        if entry.file_type == quickopen.TYPE_REMOTE:
            return self.open_remote_program(entry.filename)
        path = entry.full_path
        if not path or not os.path.exists(path):
            self.toast(quickopen.MISSING_PREFIX + entry.filename
                       + quickopen.MISSING_SUFFIX)
            return None
        return self._open_local_program(path)

    def connect_device(self):
        dialog = devicedlg.DeviceDialog(self.device_manager, self,
                                        connected=self.current_device)
        dialog.deviceConnected.connect(self.on_device_connected)
        dialog.exec_()

    def on_device_connected(self, payload):
        """mainwindow_device.py — 已成功连接到机器人: <name>"""
        if isinstance(payload, dict):
            config = payload.get("device")
            names = payload.get("names", [])
            # 原程序 onDeviceConnected 读的就是这两个键
            ftp_ok = payload.get("ftp_status_ok", True)
            version = payload.get("robot_version", "")
            # round 164: the web tool the connect flow built, so the monitor
            # panel reads through the same connection instead of making one.
            tool = payload.get("tool")
        else:
            config, names, ftp_ok, version = payload, [], True, ""
            tool = None
        if config is None:
            return
        self._workspace_connection_changing()               # keep the old device's record
        self.current_device = config
        self.remote_names = list(names or [])
        macros.clear_macros()
        self.editor_area.update_program_list(self.remote_names, [], [])
        self.web_tool = tool                        # round 164: shared web tool
        if tool is not None and version in ("", None, 0, 0.0):
            try:
                version = tool.status.get_robot_version()
            except Exception:
                version = version or ""
        self.status.set_connected(config.name, config.ip, version, ftp_ok)
        # 监控面板从这台设备读值；连上时用连接那一个工具（原文 MonitorWorker
        # 拿的就是 worker 建好的 robot_server），没有就照旧自己造一个。
        self.monitor.set_device(config, tool=tool)
        # 原文 onDeviceConnected 只调 fileExplorer.initRemoteTree(ip, name) 建骨架
        # （Remote: <name> / Programs / System / PC Programs），程序名是后面那次
        # syncPrograms() 填进去的；复刻原来把连接时顺手取到的名单直接塞进树，
        # 少了这一次真正的同步。
        self.explorer.set_device(config, [])
        self.refresh_explorer()
        self.toast("已成功连接到机器人: %s" % config.name)
        if not self._auto_sync_on():
            self.toast("自动同步已关闭：用「文件 → 同步程序」读取程序列表")
        if not ftp_ok:
            self.toast("FTP 只读：只能读取程序，无法上传")
        if self._auto_sync_on():
            # 原文（mainwindow_device.pyc 偏移 1852-1894）：
            #     auto_sync_started = False
            #     if allow_auto_sync and auto_sync_enabled:
            #         auto_sync_started = bool(self.syncPrograms())
            # 设置里「自动同步」开着时，连上就真的跑一遍完整同步。
            self.sync_programs()
        self._workspace_sync_finished()

    def _auto_sync_on(self):
        """Network/AutoSync — setting_interface.py 「连接机器人成功后自动同步程序」."""
        return bool(config.get("Network/AutoSync", True))

    def _with_loading(self, title, text, work, max_timeout=loadingdialog.DEFAULT_MAX_TIMEOUT):
        """原文的用法：干活前 show_loading(...)，干完 hide_loading()，中间出错也放下。

        原文 show_loading / hide_loading 是模块级两个函数（loadingdialog 里同名），
        它管的那块模态遮罩会挡住主窗口，所以这里把 work() 关在 try/finally 里，
        免得某次 FTP 抛异常把整块界面留在「正在同步」上出不来。
        """
        loadingdialog.show_loading(parent=self, title=title, text=text,
                                   max_timeout=max_timeout)
        try:
            return work()
        finally:
            loadingdialog.hide_loading()

    def sync_programs(self):
        """文件→同步程序: read the controller's program names over FTP."""
        if self.current_device is None:
            self.toast("还没有连接设备，先连接机器人")
            self.connect_device()
            return
        # 第 96 轮：原文「同步」一开始就把结果区标成快照待更新，结束再报一句话
        # （mainwindow_program_calls.py:90 / :98 那两处钩子）。
        self._onProgramCallSyncStarted()
        try:
            # # 复刻新增（第 87 轮）：原文读程序表时会举 加载弹窗，读的是同步 FTP，
            # 慢的时候几秒没反应，靠这块遮罩告诉人在等。
            names = self._with_loading(
                "正在同步程序", "正在读取机器人上的程序列表...",
                lambda: devicemod.fetch_program_names(self.current_device))
        except Exception as error:                       # noqa: BLE001
            self._onProgramCallSyncFinished(False)
            QMessageBox.warning(self, "同步失败",
                                "无法读取机器人上的程序列表：\n%s" % error)
            return
        self.remote_names = names
        self.explorer.set_device(self.current_device, names)
        self.refresh_explorer()
        self.toast("已同步 %d 个程序名" % len(names))
        # # 复刻新增：原文 sync_controller.py:37 ProgramInfoFetcher 在同一个线程里
        # 取完程序列表顺手取宏指令表（第 126 行 onMacrosFetched 收下）。
        # 原文 ProgramInfoFetcher.run 的顺序是先 new_get_all_program（挑 PC 程序）、
        # 再 get_all_macro_program；复刻按同一顺序补上前面这一步。
        self.refresh_pc_programs()
        self.refresh_macro_table()
        self.refresh_program_comments()
        self._workspace_sync_finished()
        self._onProgramCallSyncFinished(True)

    # -- 程序名单（原文 sync_controller.py:259 _onPcProgramsFetched）--------
    def apply_pc_programs(self, rows):
        """' 处理 PC 程序更新 ' — 收下程序表，把 KAREL 那半放进 PC Programs。

        原文 onPcProgramsFetched 做两件事：fileExplorer.updatePcPrograms(pc_progs)
        重填远程 PC Programs 节点；再由 editorManager 的 cached_programs 取 TP 名单，
        一起交给 updateEditorsProgramList。常量池里那句 '成功获取 %d 个 PC 程序' 也照抄。
        返回挑出来的 PC 条数。
        """
        pc_names = programs.pc_program_names(rows)
        tp_names = list(self.remote_names)
        self.explorer.set_pc_programs(pc_names)
        self.editor_area.update_program_list(tp_names, pc_names)
        if pc_names:
            applog.write("成功获取 %d 个 PC 程序" % len(pc_names))
        return len(pc_names)

    def refresh_pc_programs(self):
        """取一次程序表（原文 ProgramInfoFetcher.run 里的 new_get_all_program）。

        地址 /MD/PRGSTATE.DG 和那条正则都在 programs 模块里；取不到只落一行 WARN
        '获取 PC 程序列表失败: '，不弹框——原文这条路也只记日志（弹框的是程序注释
        那条）。
        """
        if self.current_device is None:
            return 0
        try:
            # 第 165 轮：程序表也从那个连接对象上要（原文 ProgramInfoFetcher 拿到的
            # 就是连接流程造的 tool，地址由它自己的 robot_ip 拼），没工具才走老路。
            tool = getattr(self, "web_tool", None)
            if tool is not None:
                rows = tool.new_get_all_program()
            else:
                rows = devicemod.fetch_program_states(self.current_device)
        except Exception as error:                       # noqa: BLE001
            applog.write("获取 PC 程序列表失败: %s" % error, "WARN")
            return 0
        return self.apply_pc_programs(rows)
    # -- 宏指令表（原文 mainwindow_sync.py:126 onMacrosFetched）------------
    def apply_macros(self, macro_rows):
        """' 处理宏指令更新 ' — 收下宏表，让补全下拉框立刻能看见。

        原文这一手做两件事：CompletionManager.set_macros(macros) 换掉宏表，
        再 updateEditorsProgramList 让每个打开的编辑器重新排一次。复刻对应
        macros.set_macros + 编辑器区的 refresh_completions。返回收下的条数。
        """
        count = macros.set_macros(macro_rows)
        self.editor_area.update_program_list(
            self.remote_names, self.editor_area.cached_pc_programs, macro_rows)
        if count:
            applog.write("成功获取 %d 个宏指令" % count)
        return count

    def refresh_macro_table(self):
        """同步完程序名后顺手取宏表；失败只记日志，不弹框。

        原文 _onMacrosFetched 这条路上没有 InfoBar（对照程序注释那条有），
        宏列表取不到只写 logger.warning('获取宏指令列表失败: ')，
        所以复刻也只落一行 WARN 进日志。
        """
        if self.current_device is None:
            return 0
        try:
            # 第 165 轮：宏表同上，也从那个连接对象上要（原文 get_all_macro_program
            # 挂的就是这个 tool）。
            tool = getattr(self, "web_tool", None)
            if tool is not None:
                rows = tool.get_all_macro_program()
            else:
                rows = devicemod.fetch_macro_table(self.current_device)
        except Exception as error:                       # noqa: BLE001
            applog.write("获取宏指令列表失败: %s" % error, "WARN")
            return 0
        return self.apply_macros(rows)

    def refresh_program_comments(self):
        """第 168 轮：逐条照原文 CommentFetcher.run ＋ SyncController._onCommentsFetched。

        两只函数都反汇编核过了（`_study/tmp60/_d168.py`，xdis 读 3.12 字节码）：
        `CommentFetcher.run`（sync_controller.pyc 第 19 行）建 FanucWebserverTool 后调
        `get_program_comments()`，成功 `resultReady.emit(comments, "")`（第二个参数是空串），
        出异常先 `logger.warning("获取程序注释失败: " + 异常)`，再
        `resultReady.emit({}, str(e).strip() or "程序注释获取异常，请稍后重试。")`。
        `_onCommentsFetched`（第 271 行）签名是 `(self, comments, error_msg=None)`：
        不是 dict 就换成 `{}`；`self.program_comments_ready = True`；有 error_msg 就
        `logger.warning("程序列表已更新，但程序注释获取失败：" + error_msg)`，并
        `InfoBar.error(title="程序注释获取失败",
        content="程序列表已更新，但未能加载程序注释。\n" + error_msg + "\n可稍后点击“同步程序”重试。",
        orient=Qt.Horizontal, isClosable=True, position=InfoBarPosition.TOP, duration=8000,
        parent=self.main_window)`；没错误时有内容就 `logger.info("成功获取 N 条程序注释")`、
        没内容就 `logger.info("程序注释获取成功，当前没有程序注释")`；最后
        `self.commentsFetched.emit(comments)` … 那支信号接到
        `SyncMixin.onCommentsFetched`（mainwindow_sync.pyc 第 137 行，整个函数只有一句
        `self.fileExplorer.updateFileComments(comments)`）。
        复刻的同步是同步跑的、没有线程和信号，所以这里按同一顺序直接调过去。
        """
        if self.current_device is None:
            return 0
        tool = getattr(self, "web_tool", None)
        if tool is None:
            return 0
        error_msg = ""
        comments = {}
        try:
            comments = tool.program_comments()
        except Exception as error:                       # noqa: BLE001
            applog.write("获取程序注释失败: %s" % error, "WARN")
            error_msg = str(error).strip() or "程序注释获取异常，请稍后重试。"
        if not isinstance(comments, dict):
            comments = {}
        self.program_comments_ready = True
        if error_msg:
            applog.write("程序列表已更新，但程序注释获取失败：%s" % error_msg, "WARN")
            self.info_bar("程序注释获取失败",
                          "程序列表已更新，但未能加载程序注释。\n%s\n"
                          "可稍后点击“同步程序”重试。" % error_msg, 8000)
        elif comments:
            applog.write("成功获取 %d 条程序注释" % len(comments))
        else:
            applog.write("程序注释获取成功，当前没有程序注释")
        self.program_comments = comments
        explorer = getattr(self, "explorer", None)
        if explorer is not None:
            update = getattr(explorer, "updateFileComments", None)
            if callable(update):
                update(comments)
                if comments:
                    applog.write("已更新 %d 条程序注释" % len(comments), "DEBUG")
        return len(comments)

    def download_all_ls(self):
        """文件→下载全部到本地（LS）: batch_operations.py:20 downloadAllPrograms."""
        device = self._device_or_ask()
        if device is None:
            return
        self.downloadAllPrograms(device)

    def open_remote_program(self, name):
        """A double-click on a program in the 机器人 tree: fetch it over FTP.

        第 99 轮：原文这一步是「弹一句正在打开、挂加载遮罩、起 FtpDownloadWorker、领一张
        远程打开条子」，下载回来再由 onDownloadFinished 凭条子结账
        （mainwindow_file_action.py:106 → remote_open.py → mainwindow_sync.py:164）。
        复刻的单文件下载还是同步的（transfer.FtpDownloadWorker 只管整批下到文件夹），
        所以这里照样领条子、记 12 秒看门狗、算耗时、失败带错误话术结账，只把 worker 传
        None（日志里就是原文那句「工作线程=无」）。遮罩只关不开，因为同步下载期间界面上
        画不出东西——这是复刻这一侧的差别，账本本身一样。
        """
        if self.current_device is None:
            return
        request = self._beginRemoteOpenRequest(name, None)
        self.toast("正在打开远程文件：正在通过 FTP 加载 %s，请稍候..." % name, 10000)
        try:
            text = devicemod.read_program_text(self.current_device, name)
        except Exception as error:                       # noqa: BLE001
            self._finishRemoteOpenRequest(request, False, True, str(error))
            QMessageBox.warning(self, "下载失败",
                                "无法下载程序 %s\n%s" % (name, error))
            return
        self._finishRemoteOpenRequest(request, True, True)
        filename = name if name.lower().endswith((".ls", ".tp")) else name + ".ls"
        document = lsfile.Document(filename, text,
                                   group="机器人：%s" % self.current_device.name)
        self.open_document(document)
        self.toast("已下载 %s" % filename)

    def disconnect_device(self):
        """mainwindow_device.py — 已断开与 <name> 的连接，监控面板已自动关闭"""
        if self.current_device is None:
            return
        name = self.current_device.name
        self._workspace_connection_changing()               # remember what was open
        self.current_device = None
        self.remote_names = []
        macros.clear_macros()
        self.editor_area.update_program_list([], [], [])
        self.web_tool = None                        # round 164: 断开就不再留着
        self.status.set_connected("")
        self.monitor.set_device(None)                       # 断开后不再去读
        self.explorer.set_device(None, [])
        self.refresh_explorer()
        self.hide_monitor()
        self.toast("已断开与 %s 的连接，监控面板已自动关闭" % name)

    def toggle_monitor(self):
        """工具 → 监控: the original's toggleMonitorPanel (mainwindow_layout.py:552).

        打开前必须先连上机器人，否则只提示一句；关闭时记住面板高度。
        """
        if self.monitor.isVisible():
            self.hide_monitor()
            return
        if self.current_device is None:
            self.toast("未连接：请先连接机器人后再打开监控面板。", 2000)
            return
        self.show_monitor()

    def show_monitor(self):
        # 同位置的质量和监控面板由后打开的面板占用: the diagnostics panel gives way.
        self._diagnostics_by_monitor = self.diagnostics.isVisible()
        self.diagnostics.setVisible(False)
        self.agent.setVisible(False)
        self.monitor.set_docked("Bottom" if self.monitor_bottom else "Right")
        self.monitor.setVisible(True)
        self.monitor.activate()
        height = max(self.last_monitor_height, 240)      # mainwindow_layout.py:552
        if self.monitor_bottom:
            total = max(self.outer_splitter.height(), height + 100)
            self.outer_splitter.setSizes([max(100, total - height), height])
        else:
            self.main_splitter.setSizes([260, 780, 340])
            self.right_splitter.setSizes([400, height])

    def hide_monitor(self):
        """关闭监控面板: 记住高度并停掉采集 (mainwindow_layout.py hideMonitorPanel)."""
        self.last_monitor_height = max(self.monitor.height(), 100)
        self.monitor.deactivate()
        self.monitor.setVisible(False)
        if getattr(self, "_diagnostics_by_monitor", False):
            self.diagnostics.setVisible(True)
        self._diagnostics_by_monitor = False

    # -- 自定义监控项（变量监控位）--------------------------------------
    def _monitor_slot(self, slot_id):
        for slot in (self.monitor.slot_a, self.monitor.slot_b):
            if slot.slot_id == slot_id:
                return slot
        return None

    def _remember_monitor_items(self, items):
        """存盘并把新列表推给两个槽；写不进去就如实说。

        monitor_variable_management.py 存盘失败时信息条是
        「保存失败 / 无法保存自定义监控配置：…」。
        """
        try:
            monitoritems.save_monitor_items(items)
        except OSError as error:
            self.toast("%s · %s" % (monitoritems.INFO_SAVE_FAILED_TITLE,
                                   monitoritems.INFO_SAVE_FAILED % error), 3000)
            return False
        self.monitor_items = [_ for _ in items]
        for slot in (self.monitor.slot_a, self.monitor.slot_b):
            slot.set_custom_items(self.monitor_items)
        return True

    def add_monitor_item(self, slot_id):
        """「添加监控项」: 弹 MonitorItemDialog，存盘，1500 ms 信息条。"""
        dialog = monitoritems.MonitorItemDialog(
            existing_definitions=self.monitor_items, parent=self)
        if dialog.exec_() != QDialog.Accepted:
            return
        items = list(self.monitor_items) + [dialog.get_data()]
        if self._remember_monitor_items(items):
            self.toast("%s · %s" % (monitoritems.INFO_ADDED_TITLE,
                                   monitoritems.INFO_ADDED),
                       monitoritems.INFO_MS)

    def edit_monitor_item(self, slot_id, row):
        """右键「编辑」: 改一项再存盘（同一把 MonitorItemDialog）。"""
        items = list(self.monitor_items)
        if row < 0 or row >= len(items):
            self.toast("%s · %s" % (monitoritems.INFO_EDIT_GONE_TITLE,
                                   monitoritems.INFO_EDIT_GONE))
            return
        dialog = monitoritems.MonitorItemDialog(
            definition=items[row], existing_definitions=items, parent=self)
        if dialog.exec_() != QDialog.Accepted:
            return
        items[row] = dialog.get_data()
        if self._remember_monitor_items(items):
            self.toast("%s · %s" % (monitoritems.INFO_SAVED_TITLE,
                                   monitoritems.INFO_SAVED),
                       monitoritems.INFO_MS)

    def remove_monitor_item(self, slot_id, row):
        """右键「移除监控项」: 先确认（移除监控项 / 确认从自定义监控中移除 X 吗？）。"""
        items = list(self.monitor_items)
        if row < 0 or row >= len(items):
            self.toast("%s · %s" % (monitoritems.INFO_EDIT_GONE_TITLE,
                                   monitoritems.INFO_EDIT_GONE))
            return
        label = monitoritems.monitor_item_label(items[row])
        if monitoritems.RemoveItemDialog(label, self).exec_() != QDialog.Accepted:
            return
        del items[row]
        if self._remember_monitor_items(items):
            self.toast("%s · %s" % (monitoritems.INFO_REMOVED_TITLE,
                                   monitoritems.INFO_REMOVED),
                       monitoritems.INFO_MS)

    def monitor_edit_confirm_changed(self, checked):
        """⚙「更改配置提醒」：原程序写进 config.json 的 Monitor/EditConfirm。

        monitor_panel.py 的接线是 cfg.set('Monitor/EditConfirm', checked)，
        所以这里也落盘，重开程序还是上次的开关状态。
        """
        config.put("Monitor/EditConfirm", bool(checked))
        if not config.save():
            self.toast("保存失败 · 更改配置提醒没有写入本机。", 3000)

    def monitor_item_edited(self, slot_id, kind, row, text, column=1):
        """表格里改注释或数值：自定义项直接存盘；其他类型写回机器人。"""
        if kind == panels.CUSTOM_MONITOR_TYPE:
            items = list(self.monitor_items)
            if row < 0 or row >= len(items):
                return
            items[row] = dict(items[row], comment=text.strip())
            self._remember_monitor_items(items)
            return
        # 其它类型：原程序先看有没有连机器人，再看要不要提醒，然后才写回
        # （monitor_controller.py 的 _edit_register / _edit_io / _edit_variable）。
        field = "值" if column == 2 else "注释"
        slot = self._monitor_slot(slot_id)
        if self.current_device is None:
            self.toast("未连接 · 请先连接机器人后再编辑监控项目。")
            if slot is not None:
                slot.refresh()
            return
        if self.monitor.edit_confirm:
            answer = QMessageBox.question(
                self, "确认更改",
                "确认将 %s[%d] 的%s修改为“%s”吗？"
                % (kind, row + 1, field, text.strip()),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                if slot is not None:
                    slot.refresh()
                return
        if not self.start_monitor_write(slot, kind, row, text.strip(), column):
            if slot is not None:
                slot.refresh()
            return
        if slot is not None:
            slot.note_edit(row, column, text.strip())
            slot.refresh()

    def start_monitor_write(self, slot, kind, row, text, column=1):
        """把改好的注释或数值写回机器人（原文的 MonitorWriteWorker）。

        线程里只做一件事：调一次写接口，拿回话交 `_check_write_response` 判成败
        （见 monitorworker.py）。成功就弹一句已写回，失败把线程带回来的那句话原样摆出来
        —— 那几句话本身就是控制器的回话（'机器人拒绝了写入请求' 等）。
        """
        import monitorworker
        if self.current_device is None:
            self.toast("未连接 · 请先连接机器人后再编辑监控项目。")
            return False
        tool = self.monitor._build_tool()
        if tool is None:
            return False
        field = "值" if column == 2 else "注释"
        if column == 2 and kind == "数值寄存器":
            write = lambda index, value: tool.write_r_value(index, value)
        elif column == 2 and kind == "字符串寄存器":
            write = lambda index, value: tool.write_sr_value(index, value)
        else:
            write_kind = panels.MONITOR_WRITE_KIND.get(kind)
            if write_kind is None:
                self.toast("暂未写回 · %s 在原程序的写接口表里没有这一项。" % kind)
                return False
            write = lambda index, value: tool.write_comment(write_kind, index, value)
        payload = {"slot": getattr(slot, "slot_id", ""), "kind": kind,
                   "index": row + 1, "text": text, "field": field}
        worker = monitorworker.MonitorWriteWorker(
            write, payload, row + 1, text)
        writers = getattr(self, "_monitor_writers", None)
        if writers is None:
            writers = self._monitor_writers = []
        writers.append(worker)
        worker.write_succeeded.connect(
            lambda data, duration: self.toast(
                "已写回 · %s[%d] 的%s已经写进机器人。"
                % (data.get("kind", ""), data.get("index", 0),
                   data.get("field", "注释")), 3000))
        worker.write_failed.connect(
            lambda data, message: self.toast("写回失败 · %s" % message, 4000))

        def _forget():
            if worker in writers:
                writers.remove(worker)

        worker.finished.connect(_forget)
        worker.start()
        return True

    def open_monitor_token(self, label):
        """编辑器右键「在监控面板中打开 X」（mainwindow_layout.py openMonitorToken:809）。

        原文的顺序是：先看连没连机器人（没连就弹一句 2000 ms 的提示，标题「未连接」、
        正文「请先连接机器人后再打开监控面板。」），再记下待打开的那一项，然后请求
        面板把它显示出来。这里按同样的顺序做，认不出的文字直接不当回事。
        """
        token = monitortoken.parse_monitor_token(label)
        if token is None:
            return False
        if self.current_device is None:
            self.toast("未连接：请先连接机器人后再打开监控面板。", 2000)
            return False
        if not self.monitor.isVisible():
            self.show_monitor()
        if not self.monitor.select_token(token):
            self.toast("监控面板暂时显示不了 %s。" % token.label)
            return False
        return True

    def find_monitor_reference(self, label, scope):
        """监控项的「在当前文件中查找引用 / 在全部程序中查找引用。」"""
        if scope == "all":
            self.explorer.show_search()
            edit = getattr(self.explorer, "search_edit", None)
            if edit is not None:
                edit.setText(label)
                run = getattr(self.explorer, "run_search", None)
                if callable(run):
                    run()
            return
        if self.editor_area.active_document() is None:
            self.toast("请先打开程序。")
            return
        self.editor_area.find_bar.open_with(label)

    def navigate_to_program(self, name, open_mode=None):
        """转至定义：程序（navigation_mixin.py:483 navigateToProgram）。

        原文的签名是 ``navigateToProgram(self, program_name, open_mode)``——第三个
        参数是**模式**（转至定义子菜单那一项），不是「本地/远程」那种三支开关：
        它在本函数里一个模式字面量都没有，只往下转手，内层 open_target_file 才拿它跟
        'current' 比一次、换成一个 set_current 布尔值交给打开流程。真正在这里分岔的
        是「程序放在哪」：当前程序 → 本地（file_type 的 'LOCAL'）→ 远程。

        另外两条兜底也是原文的：找不到主窗（'导航失败: 未找到主窗口'）和整段
        try/except 的「导航错误: {e}」3000。
        """
        if self.editor_area is None:
            self.toast(navigation.NAV_NO_MAIN_WINDOW, navigation.NAV_MS_MISSING)
            return False
        # 复刻新增：空模式归一成 'current'（原文内层 open_mode or 'current'）
        open_mode = navigation.normalise_open_mode(open_mode)
        try:
            return self._navigate_to_program(str(name or "").strip(), open_mode)
        except Exception as error:                         # noqa: BLE001
            self.toast("%s · %s%s" % (navigation.NAV_TITLE_ERROR,
                                      navigation.NAV_ERROR_PREFIX, error),
                       navigation.NAV_MS_ERROR)
            return False

    def _navigate_to_program(self, name, open_mode="current"):
        """转至定义：程序（navigation_mixin.py:483 navigateToProgram）。

        原文的顺序（提示文案与停留时间都是常量池里读出来的，见 navigation.py 末尾）：
        1. 这个名字就是当前程序 → 「提示 / 程序 X 是当前程序，无需再次打开。」2000；
        2. 当前这份是本地文件（原文那个 'LOCAL' 比对）→ 只在本地目录里找，找到就打开
           并**当场**报「跳转成功 / 已打开程序: X」1500；找不到就「无法跳转 / 在本地目录
           未找到程序: X」自己停住，**不**再往机器人上找；
        3. 当前这份来自机器人 → 没连设备时是「导航失败: 未连接设备」；连着的就去远程
           程序名单里比一遍（原文走资源树远程程序节点的子项），命中的那条用它自己的
           文件名打开，成功提示**延时 200 毫秒**再弹（原文是
           QTimer.singleShot(200, lambda: InfoBar.success(...))）；
        4. 远程也没有 → 先看它是不是远程 PC/KAREL 程序（_isRemotePcProgramTarget），
           是就「PC/KAREL程序不可转至定义，该程序无法打开。」2500，不是才
           「程序不存在 / 未找到远程程序: X (请确认文件已同步)」。

        open_mode 在这一层只是**转手**（原文它一个模式字面量都没用），真正按它挑面板的是
        更里面那句 _getDefinitionTargetManager（见 navigation.open_mode_target_pane）。
        """
        name = str(name or "").strip()
        if not name:
            return False
        document = self.editor_area.active_document()
        current = navigation.program_stem(document.name) if document is not None else ""
        if current and current.casefold() == navigation.program_stem(name).casefold():
            self.toast("%s · 程序 %s%s" % (navigation.NAV_TITLE_INFO, name,
                                          navigation.NAV_CURRENT_SUFFIX),
                       navigation.NAV_MS_CURRENT)
            return False
        if document is None or not self.remote_document(document):
            return self._navigate_to_local_program(name, open_mode)
        if self.current_device is None:
            self.toast(navigation.NAV_NOT_CONNECTED, navigation.NAV_MS_MISSING)
            return False
        wanted = navigation.match_remote_program_name(name, self.remote_names)
        target = wanted or name
        try:
            text = devicemod.read_program_text(self.current_device, target)
        except Exception:                                  # noqa: BLE001
            text = None
        if text:
            filename = (target if target.lower().endswith((".ls", ".tp"))
                        else target + ".ls")
            program = lsfile.Document(filename, text,
                                      group="机器人：%s" % self.current_device.name)
            self.open_document(program, navigation=True, open_mode=open_mode)
            # 原文这一支的成功提示是延时的：QTimer.singleShot(200, lambda: InfoBar.success(
            # '跳转成功', '已打开程序: ' + matched_filename, 1500, TOP_RIGHT, main_window))。
            # 200 毫秒是给「程序刚从机器人上取回来、页还没落定」留的时间，本地那一支没有这段。
            QTimer.singleShot(navigation.NAV_MS_REMOTE_TOAST,
                              lambda: self.report_remote_open_done(filename))
            return True
        if navigation.is_remote_pc_program_target(
                name, self.navigation_pc_program_names()):
            self.toast("%s · %s" % (navigation.NAV_TITLE_CANNOT,
                                    navigation.NAV_PC_TARGET), navigation.NAV_MS_PC)
            return False
        self.toast("%s · %s%s%s" % (navigation.NAV_TITLE_MISSING,
                                    navigation.NAV_REMOTE_MISS_PREFIX, name,
                                    navigation.NAV_REMOTE_MISS_HINT),
                   navigation.NAV_MS_MISSING)
        return False

    def report_remote_open_done(self, name):
        """远程那一支延时到点之后报「跳转成功 · 已打开程序: X」1500（原文那个 lambda）。

        单独拆成一个方法，是为了让自测能直接调它、不必真的等 200 毫秒。
        """
        self.toast("%s · %s%s" % (navigation.NAV_TITLE_JUMPED,
                                  navigation.NAV_OPENED_PREFIX, name),
                   navigation.NAV_MS_JUMPED)

    def _navigate_to_local_program(self, name, open_mode="current"):
        """本地这一路：只在打开着的文件夹里按名字找 .ls / .tp（原文 is_local 分支）。"""
        wanted = navigation.program_stem(name).casefold()
        for path in self.folder_files:
            base = os.path.basename(path)
            if navigation.program_stem(base).casefold() != wanted:
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
            except OSError:
                continue
            program = lsfile.Document(base, text,
                                      group="本地：%s" % os.path.dirname(path),
                                      path=path)
            self.open_document(program, navigation=True, open_mode=open_mode)
            self.toast("%s · %s%s" % (navigation.NAV_TITLE_JUMPED,
                                      navigation.NAV_OPENED_PREFIX, base),
                       navigation.NAV_MS_JUMPED)
            return True
        self.toast("%s · %s%s" % (navigation.NAV_TITLE_CANNOT,
                                  navigation.NAV_LOCAL_MISS_PREFIX, name),
                   navigation.NAV_MS_MISSING)
        return False

    def navigation_pc_program_names(self):
        """远程 PC/KAREL 程序的名单：资源树 PC Programs 节点 + 编辑区缓存的那一份。

        原文第 220 行的判断看两处（树的子项、editorManager.cached_pc_programs），
        复刻正好也是这两处。
        """
        names = list(getattr(self.explorer, "pc_programs", ()) or ())
        names += list(getattr(self.editor_area, "cached_pc_programs", ()) or ())
        return names

    def show_navigation_message(self, title, text):
        """转至定义那几条 InfoBar（跳转成功 / 未找到标签 / 无法跳转…）。"""
        self.toast("%s · %s" % (title, text), 2000)

    def toggle_agent(self):
        visible = not self.agent.isVisible()
        self.agent.setVisible(visible)
        if visible:
            document = self.editor_area.active_document()
            self.agent.set_context(document.name if document else "")
            self.right_splitter.setSizes([800])
            self.main_splitter.setSizes([260, 840, 300])

    def toggle_monitor_dock(self, layout=None):
        """The panel's ⇄ button: 底部 ↔ 右侧 (monitor_panel.py _toggleLayout)."""
        bottom = layout != "Right"
        if bottom == self.monitor_bottom:
            return
        self.monitor_bottom = bottom
        self.monitor.set_docked("Bottom" if bottom else "Right")
        if bottom:
            if self.monitor.parent() is self.right_splitter:
                self.monitor.setParent(None)
                self.outer_splitter.addWidget(self.monitor)
            self.main_splitter.setSizes([260, 900, 250])
            self.outer_splitter.setSizes([640, max(self.last_monitor_height, 240)])
        else:
            if self.monitor.parent() is self.outer_splitter:
                self.monitor.setParent(None)
                self.right_splitter.addWidget(self.monitor)
            self.main_splitter.setSizes([260, 780, 340])
            self.right_splitter.setSizes([400, max(self.last_monitor_height, 240)])

    # -- assistant --------------------------------------------------------
    def answer(self, question):
        document = self.editor_area.active_document()
        editor = self.editor_area.active_editor()
        self.agent.set_context(document.name if document else "")
        if not document or not editor:
            self.agent.add_message(False, "现在没有打开的程序。先打开一个程序，我再帮你看看。")
            return
        # 第 81 轮：照原文的顺序先挂一条执行过程，边做边记，最后收成一行「思考过程」。
        process = self.agent.begin_process()
        process.handleEvent({"type": "reasoning_delta",
                             "content": "先读一遍当前程序，再跑一次结构检查。"})
        process.handleEvent({"type": "tool_start", "name": "program_read",
                             "tool_call_id": "read", "target": document.name,
                             "device": "本地", "arguments_summary": "/MN 至 /POS 段"})
        text = editor.toPlainText()
        info = lsfile.stats(text)
        from validator import validate

        problems = validate(text)
        errors = [item for item in problems
                  if item.level == asbnmodels.PANEL_ERROR]
        warns = [item for item in problems
                 if item.level == asbnmodels.PANEL_WARNING]
        process.handleEvent({"type": "tool_result", "tool_call_id": "read", "ok": True,
                             "result_summary": "%d 行 / %d 条指令"
                                               % (info["lines"], info["instructions"])})
        process.handleEvent({"type": "tool_start", "name": "program_validate",
                             "tool_call_id": "validate", "target": document.name,
                             "arguments_summary": "指令、代码块与跳转目标"})
        process.handleEvent({"type": "tool_result", "tool_call_id": "validate",
                             "ok": not errors,
                             "result_summary": "%d 个错误，%d 个警告"
                                               % (len(errors), len(warns))})
        process.handleEvent({"type": "stage", "label": "整理结果"})
        self.agent.end_process(process)
        top = sorted(info["used"].items(), key=lambda pair: -pair[1])[:4]
        top_text = "、".join("%s×%d" % (name, count) for name, count in top) or "暂无"
        reply = (
            "我看了《%s》：\n"
            "· /MN 里 %d 行，其中 %d 条指令\n"
            "· 最常用的指令：%s\n"
            "· 检查结果：%d 个错误，%d 个警告\n"
            % (document.name, info["lines"], info["instructions"], top_text,
               len(errors), len(warns))
        )
        if errors:
            first = errors[0]
            reply += "· 第一条错误在第 %d 行：%s\n" % (first.line, first.message)
        else:
            reply += "· 结构检查通过，没有发现未闭合的代码块或未定义的 LBL。\n"
        if any(word in question for word in ("慢", "速度", "优化")):
            reply += "· 想跑得更快：把 CNT 后面的数字调大，并确认 DO/WAIT 不阻塞节拍。"
        self.agent.add_message(False, reply)

    # -- settings / help --------------------------------------------------
    def show_settings(self):
        SettingsDialog(self, self).exec_()

    # -- 更新（原程序 app.core.updater + status_bar 的「检查更新」）----------
    def check_updates(self):
        """状态栏 ⟳：真的去读更新接口（设置里的地址，或 updates/latest.json）。"""
        applog.write("检查更新")
        self.updater.check(manual=True)

    def download_update(self):
        """顶栏「下载更新」：后台下载并校验更新包，再交给独立更新器。"""
        if self.updater.state == "ready":
            self._offer_install()
            return
        manifest = self.updater.pending
        if not manifest:
            self.toast("还没有可下载的新版本，先检查更新。", 3000)
            return
        self.updater.download(manifest)

    def _notify_update(self, title, content, kind, duration):
        self.toast("%s\n%s" % (title, content), duration)

    def _on_update_available(self, manifest):
        notes = manifest.get("update_notes") or "无更新说明"
        content = "发现新版本 %s\n\n更新内容：\n%s" % (manifest.get("version", ""), notes)
        if manifest.get("force_update"):
            content += "\n\n此版本需要更新，下载完成后请重启更新。"
        else:
            content += "\n\n下载期间可继续使用，安装时间由你决定。"
        box = QMessageBox(self)
        box.setWindowTitle("发现新版本")
        box.setText(content)
        download = box.addButton("下载更新", QMessageBox.AcceptRole)
        box.addButton("暂不下载", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is download:
            self.download_update()

    def _on_update_error(self, message, manual):
        applog.write("更新检查失败：%s" % message, "WARN")

    def _on_update_state(self, state, detail):
        applog.write("更新状态：%s %s" % (state, detail))
        button = self.toolbar.update_button
        button.setVisible(state in ("available", "downloading", "verifying", "ready"))
        busy = state in ("downloading", "verifying")
        button.setText("下载中…" if busy else "下载更新")
        button.setEnabled(state in ("available", "ready"))
        button.setToolTip("正在下载并校验更新包" if busy else "下载已发现的更新")
        if state == "ready":
            self._offer_install()

    def _on_update_progress(self, percent):
        self.toolbar.update_button.setToolTip("已下载 %d%%" % percent)

    def _offer_install(self):
        """原程序在启动更新器前先看有没有未保存的文件。"""
        manifest = self.updater.pending or {}
        dirty = [doc for doc in self.editor_area.documents
                 if getattr(doc, "dirty", False)]
        if dirty:
            names = "\n".join("- %s" % doc.name for doc in dirty[:12])
            box = QMessageBox(self)
            box.setWindowTitle("暂时无法更新")
            box.setText("当前有未保存文件：\n\n%s\n\n请保存或放弃修改后再更新。" % names)
            box.addButton("知道了", QMessageBox.AcceptRole)
            box.exec_()
            return
        box = QMessageBox(self)
        box.setWindowTitle("更新已准备就绪")
        box.setText("新版本 %s 已下载完成。\n\n更新将关闭并重新打开 %s，"
                    "请先保存当前工作。现在更新吗？"
                    % (manifest.get("version", ""), APP_NAME))
        restart = box.addButton("重启并更新", QMessageBox.AcceptRole)
        box.addButton("稍后更新", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is restart and self.updater.install():
            self.toast("正在启动更新器…", 3000)

    # -- 问题反馈（原程序 app/ui/feedback_dialog.py）----------------------
    def show_feedback(self):
        dialog = feedback.FeedbackDialog(self)
        dialog.message_signal.connect(self._notify_update)
        dialog.exec_()
        return dialog

    def apply_settings(self, dark=True, font_px=16, show_numbers=True,
                       dim_comments=False, change_markers=None, auto_fold=None,
                       background_path=None, background_opacity=None,
                       background_fit=None, background_overlay=None,
                       monitor_bottom=True,
                       theme_mode=None, dpi_scale=None, feed_url=None,
                       auto_log=None, auto_sync=None, ftp_timeout=None,
                       check_on_start=None, notify=True):
        changed_theme = dark != self.dark
        self.dark = dark
        self.font_px = font_px
        self.show_numbers = show_numbers
        self.dim_comments = dim_comments
        self.editor_area.set_font_px(font_px)
        self.editor_area.set_show_numbers(show_numbers)
        self.editor_area.set_dim_comments(dim_comments)
        if change_markers is not None:
            self.editor_area.set_change_markers(change_markers)
        if auto_fold is not None:
            self.editor_area.set_auto_fold(auto_fold)
        self.change_markers = (self.editor_area.change_markers
                               if change_markers is None else bool(change_markers))
        self.auto_fold = None if auto_fold is None else bool(auto_fold)
        # 背景四张卡（# 复刻新增的绘制）：任一给了就一起套到所有标签页
        if (background_path is not None or background_opacity is not None
                or background_fit is not None or background_overlay is not None):
            self.editor_area.set_background(
                background_path if background_path is not None else None,
                background_opacity, background_fit, background_overlay)
        if changed_theme:
            self.apply_theme(dark)
        if monitor_bottom != self.monitor_bottom:
            self.toggle_monitor_dock("Bottom" if monitor_bottom else "Right")
        self._store_settings(dark=dark, font_px=font_px, show_numbers=show_numbers,
                             change_markers=change_markers, auto_fold=auto_fold,
                             background_opacity=background_opacity,
                             background_fit=background_fit,
                             background_overlay=background_overlay,
                             monitor_bottom=monitor_bottom, theme_mode=theme_mode,
                             dpi_scale=dpi_scale, feed_url=feed_url, auto_log=auto_log,
                             auto_sync=auto_sync, ftp_timeout=ftp_timeout,
                             check_on_start=check_on_start)
        if notify:
            # 设置窗口现在是「改一项存一项」，那句提示只在整窗关闭时给
            self.toast("设置已应用")
        notice = getattr(self, "_log_notice", None)
        if notice is not None:
            self._log_notice = None
            title, content, ms = LOG_ON_BAR if notice else LOG_OFF_BAR
            self.info_bar(title, content, ms)

    def _store_settings(self, dark=True, font_px=16, show_numbers=True,
                        change_markers=None, auto_fold=None, background_opacity=None,
                        background_fit=None, background_overlay=None,
                        monitor_bottom=True, theme_mode=None, dpi_scale=None,
                        feed_url=None, auto_log=None, auto_sync=None, ftp_timeout=None,
                        check_on_start=None):
        """Write the settings to config.json (Appearance/Editor/Layout/Network/Log)."""
        if theme_mode:
            self.theme_mode = theme_mode
            config.put("Appearance/ThemeMode", theme_mode)
        else:
            config.put("Appearance/ThemeMode", "Dark" if dark else "Light")
        if dpi_scale:
            config.put("Appearance/DpiScale", dpi_scale)
        config.put("Editor/FontSize", int(font_px))
        config.put("Editor/LineNumbers", bool(show_numbers))
        if change_markers is not None:
            config.put("Editor/ChangeMarkers", bool(change_markers))
        if auto_fold is not None:
            config.put("Editor/AutoFoldNonCode", bool(auto_fold))
        if background_opacity is not None:
            config.put("Editor/BackgroundOpacity",
                       max(0, min(100, int(background_opacity))))
        if background_fit:
            config.put("Editor/BackgroundFit", str(background_fit))
        if background_overlay is not None:
            config.put("Editor/BackgroundOverlay", bool(background_overlay))
        config.put("Layout/MonitorPanel", "Bottom" if monitor_bottom else "Right")
        if feed_url is not None:
            config.put("Update/FeedUrl", str(feed_url))
        if auto_sync is not None:
            config.put("Network/AutoSync", bool(auto_sync))
        if ftp_timeout is not None:
            config.put("Network/FtpTimeout", max(1, min(6000, int(ftp_timeout))))
        if check_on_start is not None:
            config.put("Update/CheckOnStartup", bool(check_on_start))
        if auto_log is not None:
            wanted = bool(auto_log)
            changed = wanted != bool(config.get("Log/AutoRecord", False))
            config.put("Log/AutoRecord", wanted)
            applog.reload_setting()
            if changed:
                # 原程序 onAutoRecordLogChanged（setting_interface.py:354）
                applog.write(LOG_ON_LINE if wanted else LOG_OFF_LINE)
                self._log_notice = wanted
        self.auto_log = bool(config.get("Log/AutoRecord", False))
        config.save()
        return config.config_path()

    def apply_theme(self, dark):
        self.dark = dark
        # 第 95 轮：qfluentwidgets 自己那套（搜索框、列表、浮层底面）只认它自己的主题项。
        # 之前没人设过，于是整份 qfluentwidgets 控件都按浅色画，和窗口这份深色样式表
        # 打架——快速打开的盒子抓图出来是 248,248,248。这里用它的 setTheme 跟着翻
        # （1.11 里那是 qconfig.themeMode，直接写 qconfig.theme 会碰一鼻子灰，见
        # _study/tmp60/_th95b.txt）；save 默认 False，不往盘上写它的配置文件。
        # 顺序要紧：setTheme 会 updateStyleSheet，把整个应用的样式表换成它自己那份，
        # 所以必须排在下面 setStyleSheet 之前。
        try:
            from qfluentwidgets import Theme, setTheme
            setTheme(Theme.DARK if dark else Theme.LIGHT)
        except Exception:                                   # noqa: BLE001
            pass
        QApplication.instance().setStyleSheet(theme.stylesheet(dark))
        self.editor_area.apply_theme(dark)
        # 第 24 轮：状态栏原来在这里按「未连接/其他」两分上色，会漏掉已连接和失败两种；
        # 交给 StatusBar.apply_theme 按文字内容选色（retint 会调到它）。
        self.retint(dark)

    def retint(self, dark):
        """把还记着旧主题的控件一起换过来（# 复刻新增，第 24 轮）。

        原程序换主题时是整个窗口重建的，所以每个控件的配色都跟着新主题；
        复刻这边控件一直活着，只在创建时看过一次主题——换到浅色以后，设置窗里
        那些手绘开关、状态栏的设备颜色、AI 助手面板和模型配置页的表单还留在
        深色配色上。这里把它们挨个叫一遍：有 apply_theme 的按新主题重排，
        有 setDark 的改旗号重画，两样都没有的至少把 dark 记对并请求重绘。
        """
        for widget in self.findChildren(QWidget):
            if not hasattr(widget, "dark"):
                continue
            restyle = getattr(widget, "apply_theme", None)
            if callable(restyle) and widget is not self:
                restyle(dark)
                continue
            restyle = getattr(widget, "setDark", None)
            if callable(restyle):
                restyle(dark)
                continue
            widget.dark = bool(dark)
            widget.update()

    def show_tp_to_ls_guide(self):
        """工具 → TP转LS: the original's guide (no vendor link, see guide.py)."""
        import guide
        guide.TpToLsGuideDialog(self).exec_()

    def show_port_scanner(self):
        """帮助 → 获取仿真环境端口: scan this machine for a simulator."""
        import portscanner
        dialog = portscanner.PortScannerDialog(self)
        dialog.deviceCreateRequested.connect(self.add_scanned_device)
        dialog.exec_()

    def add_scanned_device(self, name, ip, web_port, port):
        """`PortScannerDialog.request_create_device` → a new device to connect to."""
        config = devicemod.DeviceConfig(name=name or "扫描到的设备", ip=ip,
                                        web_port=web_port or 80,
                                        port=port or 21)
        self.device_manager.add_device(config)
        self.toast("已添加设备 %s，可在设备连接中直接连接" % config.name)

    def show_help(self):
        """帮助 → 使用教程: the original only opens a web page (Toolbar.showHelp)."""
        dialog = helpdialogs.TutorialDialog(self, self.dark)
        dialog.exec_()

    def show_about(self):
        """帮助 → 关于: Toolbar.showAbout, without the author block."""
        dialog = helpdialogs.AboutDialog(self, self.dark)
        dialog.exec_()

    # -- 恢复上次工作 / 清除上次工作记录 ------------------------------------
    def _workspace_endpoint(self, config=None):
        return session.endpoint_key(config or self.current_device)

    def _workspace_tip(self, title, text, ms=session.NOTICE_MS):
        """The InfoBar the original raises for each restore answer."""
        self._dismiss_workspace_notice()
        bar = NoticeBar(self, title, text, ms=ms)
        self._workspace_notice = bar
        bar.show()

    def _dismiss_workspace_notice(self):
        if self._workspace_notice is not None:
            try:
                self._workspace_notice.close_bar()
            except RuntimeError:
                pass
            self._workspace_notice = None

    def save_workspace_memory(self):
        """_saveWorkspaceMemory (line 114): 每块面板记自己的 tab，从不记程序正文。"""
        endpoint = self._workspace_endpoint()
        if not endpoint or endpoint in self._workspace_cleared:
            return False
        area = self.editor_area
        managers = area.get_managers()
        active = area.get_active_manager()
        panes = []
        active_pane = 0
        for manager in managers:
            tabs = []
            for index, document in enumerate(manager.documents):
                route = area._route_key(document)     # 本地是完整路径，机器人上是程序名
                if not route or not route.lower().endswith(".ls"):
                    continue
                editor = manager.stack.widget(index + 1)
                # 第 149 轮：syntax_hidden 这个键存的是这一页的语法视图状态
                # （原文 captureView 读 document_model.is_ls_syntax_hidden）
                program = getattr(document, "program_document", None)
                item = session.capture_tab(
                    route, editor,
                    bool(getattr(program, "is_ls_syntax_hidden", True)))
                if item is not None:
                    tabs.append(item)
            if not tabs:
                continue
            current = 0
            showing = manager.active_document()
            if showing is not None:
                wanted = area._route_key(showing).lower()
                names = [item["route"].lower() for item in tabs]
                if wanted in names:
                    current = names.index(wanted)
            if manager is active:
                active_pane = len(panes)
            panes.append({"tabs": tabs, "current": current})
        if not panes:
            return False
        split = ""
        sizes = []
        if area.has_split():
            split = (area.split_mode if area.split_mode in session.SPLIT_MODES
                     else session.SPLIT_RIGHT)
            if area.splitter is not None:
                sizes = list(area.splitter.sizes())
        record = session.build_record(endpoint, panes, active_pane, split, sizes)
        return self.session_store.save(endpoint, record)

    def _workspace_connection_changing(self):
        """Line 41: keep the old device's record, drop its notice."""
        self.save_workspace_memory()
        self._dismiss_workspace_notice()
        self._workspace_prompted.discard(self._workspace_endpoint())

    def _workspace_sync_finished(self):
        """Line 77: after a sync, offer the record for this device once."""
        endpoint = self._workspace_endpoint()
        if not endpoint or self.current_device is None:
            return
        if endpoint in self._workspace_prompted or endpoint in self._workspace_cleared:
            return
        record = self.session_store.load(endpoint)
        if record is None or not session.record_tabs(record):
            return
        self._workspace_prompted.add(endpoint)
        self._dismiss_workspace_notice()
        text = "%s%s%s" % (session.NOTICE_TEXT, session.NOTICE_SAVED_AT,
                           session.saved_at_text(record))
        bar = NoticeBar(self, session.NOTICE_TITLE, text, session.NOTICE_ACTION,
                        self.restore_workspace_memory, session.NOTICE_MS)
        self._workspace_notice = bar
        bar.show()

    def _cancel_workspace_restore(self):
        self._workspace_restore_cancelled = True

    def restore_workspace_memory(self):
        """restoreWorkspaceMemory (line 185): 把上次的程序、面板和比例摆回来。"""
        self._dismiss_workspace_notice()
        if self.current_device is None or not self.remote_names:
            self._workspace_tip(session.NEED_SYNC_TITLE, session.NEED_SYNC_TEXT)
            return
        endpoint = self._workspace_endpoint()
        record = self.session_store.load(endpoint)
        if record is None or not session.record_tabs(record):
            self._workspace_tip(session.NO_RECORD_TITLE, session.NO_RECORD_TEXT)
            return
        if record["endpoint"] and record["endpoint"] != endpoint:
            self._workspace_tip(session.ENDPOINT_TITLE, session.ENDPOINT_TEXT)
            return
        wanted, skipped = session.restore_plan(record, self.remote_names)
        if not wanted:
            self._workspace_tip(session.GONE_TITLE, session.GONE_TEXT)
            return
        self._workspace_restore_cancelled = False
        bar = NoticeBar(self, session.PROGRESS_TITLE,
                        session.PROGRESS_TEXT % len(wanted),
                        session.PROGRESS_STOP, self._cancel_workspace_restore,
                        session.PROGRESS_MS)
        self._workspace_notice = bar
        bar.show()
        QApplication.processEvents()
        opened = 0
        for item in wanted:
            if self._workspace_restore_cancelled:
                break
            QApplication.processEvents()
            manager = self._workspace_manager_for(item.get("pane", 0), record)
            if manager is not None and self._restore_workspace_tab(item, manager):
                opened += 1
            else:
                skipped.append(str(item.get("route")))
        self._dismiss_workspace_notice()
        if not opened:
            self._workspace_tip(session.GONE_TITLE, session.GONE_TEXT)
            return
        self._finish_workspace_restore(record)
        if skipped:
            order = list(dict.fromkeys(skipped))
            self._workspace_tip(session.PARTIAL_TITLE,
                                session.PARTIAL_TEXT % (opened, "、".join(order)),
                                session.PARTIAL_MS)
        else:
            self._workspace_tip(session.DONE_TITLE, session.DONE_TEXT % opened,
                                session.DONE_MS)

    def _workspace_manager_for(self, pane_index, record):
        """这条记录该落在哪块面板：要第二块就先按记录的方向拆（_openWorkspaceMemoryTab 330）。

        # 复刻新增：先 ensure_split 拆出第二块，再把这条 route_key 用第 56 轮那张偏好表
        # 指定过去，open_document 打开时就会落在这块面板上。
        """
        area = self.editor_area
        try:
            pane_index = int(pane_index or 0)
        except (TypeError, ValueError):
            pane_index = 0
        pane_index = max(0, min(pane_index, session.PANES - 1))
        if pane_index > 0 and not area.has_split():
            mode = record.get("split") or session.SPLIT_RIGHT
            if mode not in session.SPLIT_MODES:
                mode = session.SPLIT_RIGHT
            area.ensure_split(mode)
        managers = area.get_managers()
        if not managers:
            return None
        return managers[min(pane_index, len(managers) - 1)]

    def _restore_workspace_tab(self, item, manager=None):
        """One remembered program: 先打开到指定面板，再把光标摆回去（第 330 行那条路）。"""
        route = str(item.get("route") or "")
        if not route:
            return False
        area = self.editor_area
        holder = area.find_manager_by_route_key(route)
        document = None
        if holder is not None:
            document = self._workspace_document_for(holder, route)
        if document is None:
            if os.path.isabs(route):
                try:
                    with open(route, "r", encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                except OSError:
                    return False
                document = lsfile.Document(os.path.basename(route), text,
                                           group="本地：%s" % os.path.dirname(route),
                                           path=route)
            else:
                if self.current_device is None:
                    return False
                try:
                    text = devicemod.read_program_text(self.current_device, route)
                except Exception:                        # noqa: BLE001
                    return False
                document = lsfile.Document(route, text,
                                           group="机器人：%s" % self.current_device.name)
            area.prefer_open_in_manager(route, manager)
            self.open_document(document)
        elif manager is not None and holder is not manager:
            area.prefer_open_in_manager(route, manager)
            area.open_document(document)
        pane = area.find_manager_by_route_key(route) or manager
        editor = self._workspace_editor_for(pane, route)
        if editor is None:
            return False
        if session.apply_tab(item, editor):
            self.dim_comments = True
            area.set_dim_comments(True)
        # 第 149 轮：这一页上次是「显示 LS 语法」还是纯文本，也照记录摆回去
        # （原文 _openWorkspaceMemoryTab 里一句 setSyntaxHidden(record.get("syntax_hidden"))）
        hidden = bool(item.get("syntax_hidden", True))
        target = self._workspace_document_for(pane, route)
        program = getattr(target, "program_document", None)
        if program is not None:
            program.setSyntaxHidden(hidden)
        return True

    def _workspace_document_for(self, manager, route):
        """这块面板上是不是已经开着这个文件。"""
        if manager is None:
            return None
        wanted = route.lower()
        for document in manager.documents:
            if self.editor_area._route_key(document).lower() == wanted:
                return document
        return None

    def _workspace_editor_for(self, manager, route):
        """那块面板里这个文件的编辑器（用来回填光标）。"""
        if manager is None:
            return None
        wanted = route.lower()
        for index, document in enumerate(manager.documents):
            if self.editor_area._route_key(document).lower() == wanted:
                return manager.stack.widget(index + 1)
        return None

    def _finish_workspace_restore(self, record):
        """_finishWorkspaceMemoryRestore (line 359): 比例、当前面板、每块选中的那个 tab。"""
        area = self.editor_area
        sizes = [value for value in (record.get("sizes") or [])
                 if isinstance(value, int) and not isinstance(value, bool)]
        if len(sizes) >= 2 and area.has_split() and area.splitter is not None:
            area.splitter.setSizes(sizes)
            # # 复刻新增：拆面板时排队了一次「摆默认尺寸」，这里把它也改成记录里的比例，
            # 免得下一轮事件把它盖回去
            area.last_split_sizes[area.split_mode] = list(sizes)
        managers = area.get_managers()
        if not managers:
            return
        try:
            pane_index = int(record.get("active_pane") or 0)
        except (TypeError, ValueError):
            pane_index = 0
        pane_index = max(0, min(pane_index, len(managers) - 1))
        if len(managers) > 1:
            area._set_active_manager(managers[pane_index])
        panes = record.get("panes") or []
        for index, manager in enumerate(managers):
            if index >= len(panes):
                break
            current = panes[index].get("current")
            if isinstance(current, int) and 0 <= current < manager.tabs.count():
                manager.tabs.setCurrentIndex(current)

    def clear_workspace_memory(self):
        """clearWorkspaceMemory (line 162)."""
        config = self.current_device
        endpoint = session.endpoint_key(config)
        if config is None or not endpoint:
            self._workspace_tip(session.CLEAR_IDLE_TITLE, session.CLEAR_IDLE_TEXT)
            return
        answer = QMessageBox.question(
            self, session.CLEAR_CONFIRM_TITLE, session.CLEAR_CONFIRM_TEXT,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        if session.endpoint_key(config) != self._workspace_endpoint():
            # the device changed while the question was up
            self._workspace_tip(session.CLEAR_MOVED_TITLE, session.CLEAR_MOVED_TEXT)
            return
        self._workspace_cleared.add(endpoint)
        self._workspace_prompted.add(endpoint)
        self._dismiss_workspace_notice()
        if self.session_store.remove(endpoint):
            self._workspace_tip(session.CLEAR_DONE_TITLE, session.CLEAR_DONE_TEXT)
        else:
            self._workspace_tip(session.CLEAR_FAIL_TITLE, session.CLEAR_FAIL_TEXT)

    def close_program_diff_dialog(self):
        """原文 _closeProgramDiffDialogs：主窗收摊时把比较窗口一起收掉。"""
        dialog = getattr(self, "program_diff_dialog", None)
        if dialog is None:
            return False
        self.program_diff_dialog = None
        try:
            dialog.dispose()
            dialog.close()
        except RuntimeError:                                 # 窗口已经被 Qt 收走了
            pass
        return True

    def closeEvent(self, event):
        applog.write("窗口关闭")
        self._startupClosed = True                 # 第 98 轮：启动没走完就关窗，别再往后走
        if getattr(self, "_startupTimer", None) is not None:
            self._startupTimer.stop()
        if getattr(self, "_startupHeartbeat", None) is not None:
            self._startupHeartbeat.stop()
        self.close_program_diff_dialog()
        self.updater.shutdown()
        applog.stop()
        self.save_workspace_memory()
        super().closeEvent(event)

    def info_bar(self, title, text, ms=2500, kind=None):
        """原程序的 InfoBar：一条带标题和正文、会自己消失的横条（摆法同 NoticeBar）。

        kind 只是原文那四种（success / warning / error / info）的替身，换成标题颜色。
        """
        bar = NoticeBar(self, title, text, ms=ms, kind=kind)
        self._info_bar = bar
        bar.show()
        return bar

    def toast(self, text, ms=2500):
        label = QLabel(text, self.centralWidget())
        label.setStyleSheet(
            "background: #2f3136; color: #ffffff; border-radius: 6px; padding: 8px 14px;")
        label.adjustSize()
        label.move(int((self.width() - label.width()) / 2),
                   self.height() - label.height() - 60)
        label.show()
        QTimer.singleShot(ms, label.deleteLater)
