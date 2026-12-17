"""The 加载弹窗 the original raises while a slow job runs (loading_dialog.py).

Read from the original's own module ``app/ui/components/loading_dialog.py``
(**12,356 字节** in the .pyc, 22 个代码对象) at module file offset found in
``PYZ.pyz.modules``; every number and every literal below comes from that
dump (常量池 + 名字表 + 行号), nothing was guessed except where it says 推断.

原文分三块：

* ``LoadingDialog``（第 14 行）——一个 ``MessageBoxBase`` 孩子：标题一行、
  正文一行（自动折行）、一条跑马灯进度条、右上角一个「关掉我」的小按钮，
  底下一排按钮整排藏掉（``buttonGroup.hide()``）。面板最小宽 420、
  整块定死 500×180，模态是 ``Qt.ApplicationModal``。
* ``LoadingManager``（第 101 行）——一个 ``QObject``：拿着唯一那个弹窗，
  开一个 180 ms 的单发定时器，到点还在就强制藏；再开一个「超时」定时器
  （默认 10 秒），到点没关就把提示语接到正文后面、并把关掉按钮露出来。
* 三个模块级函数 ``get_loading_manager`` / ``show_loading`` / ``hide_loading``
  ——全局单例的薄壳，调用方只需要 ``show_loading(...)`` / ``hide_loading()``。

每处都留了日志：``[加载弹窗] 显示请求，标题=… ，超时=… 秒，父窗口=…``、
``[加载弹窗] 显示弹窗，标题=… ，内容=…``、``[加载弹窗] 收到关闭请求，当前可见=…``、
``[加载弹窗] 关闭弹窗，关闭前可见=…``、``[加载弹窗] 已到超时时间，但弹窗仍然可见``、
``[加载弹窗] 延迟检查发现弹窗仍未关闭，执行强制隐藏``、``[加载弹窗] 延迟检查通过，
弹窗已正常关闭``——原文就是这些字样，复刻照抄，方便两边日志对着看。

和原文不一样的四处（都在下面代码里就地标了）：

1. 进度条。原文用 qfluentwidgets 的 ``IndeterminateProgressBar``，常量池里的
   ``('start',)`` 说明它建的时候带 ``start=False``（要等 ``showLoading`` 才跑起来）。
   复刻没装那套控件，自己写了一个 20 行的同名小类，``start()`` / ``stop()`` 的
   行为照原文，但视觉是普通 ``QProgressBar`` 的跑马灯。
2. 基类。原文是 ``MessageBoxBase``，复刻是 ``app/maskdialog.py`` 里照原文解的
   ``MaskDialogBase``（同一层遮罩 + 同一块面板），``viewLayout`` 的边距 24、
   行距 12 也来自那边。
3. 图标。原文关掉按钮是 ``TransparentToolButton(FIF.CLOSE)``，复刻是平铺的
   ``QToolButton``，文字用一个「乘号」代替图标（没找图标资源）。
4. ``done()``。原文先 ``self.widget.setGraphicsEffect(None)`` 再直接
   ``QDialog.done(self, code)``，等于故意跳过 ``MessageBoxBase`` 那 100 ms
   淡出——复刻照做，要不关弹窗会拖一阵。
5. 两个标签。原文标题是 ``SubtitleLabel``、正文是 ``BodyLabel``（qfluentwidgets
   的小标题/正文两种字），复刻都是 ``QLabel``，字号字重交给样式表；折行
   （``setWordWrap(True)``）照原文开着。

数字里有一个读不出来的：``__init__`` 的常量池有一个 ``16``，看不出跟着哪个调用
（``setFixedSize`` 只出现一次，已经被 500×180 用了）。复刻把它记成 ``EXTRA_16``
常量但没往任何控件上使，这里如实说明，不瞎凑。

本轮照旧没有反汇编：约束里不许用 ``dis``，上面这些行号、入参、字节数和名字/常量表
都是直接从 ``co_code`` 之外的结构（``co_names`` / ``co_consts`` / ``co_varnames`` /
``co_firstlineno`` / ``len(co_code)``）读出来的，所以「谁先谁后」的地方只能标推断。
"""

from PyQt5.QtCore import QObject, Qt, QTimer
from PyQt5.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                             QProgressBar, QToolButton, QVBoxLayout, QWidget)

import applog
import maskdialog

logger = applog.logger

# ---- 常量池里逐字搬过来的（loading_dialog.py） --------------------------------
DEFAULT_TITLE = "正在加载"                      # LoadingManager.show 的默认标题
DEFAULT_TEXT = "请稍候，任务正在处理中..."       # 默认正文
TIMEOUT_HINT = "等待超时，如需继续可点击右上角关闭按钮强制关闭。"
DEFAULT_MAX_TIMEOUT = 10                        # 秒；show_loading 的默认 max_timeout
HIDE_DELAY_MS = 180                             # QTimer.singleShot(180, ...)
PROGRESS_HEIGHT = 4                             # progressBar.setFixedHeight(4)
TITLE_MARGIN = 0                                # title_layout.setContentsMargins(0,0,0,0)
TITLE_SPACING = 8                               # title_layout.setSpacing(8)
TITLE_STRETCH = 1                               # title_layout.addStretch(1)
BODY_SPACING = 12                               # viewLayout.addSpacing(12)
PANEL_MIN_WIDTH = 420                           # widget.setMinimumWidth(420)
PANEL_WIDTH = 500                               # setFixedSize(500, 180)
PANEL_HEIGHT = 180
EXTRA_16 = 16                                   # 读不出来用途，见模块头最后一段
VIEW_MARGIN = 24                                # MessageBoxBase 的 viewLayout 边距
VIEW_SPACING = 12                               # MessageBoxBase 的 viewLayout 行距
ACCENT = "#009faa"                              # config.json 里的强调色（复刻新增）

CLOSE_GLYPH = "\u2715"                          # 复刻新增：原文是 FIF.CLOSE 图标

# 日志前缀（原文逐字）
LOG_SHOW_REQUEST = "[加载弹窗] 显示请求，标题="
LOG_SHOW_DIALOG = "[加载弹窗] 显示弹窗，标题="
LOG_HIDE_REQUEST = "[加载弹窗] 收到关闭请求，当前可见="
LOG_CLOSING = "[加载弹窗] 关闭弹窗，关闭前可见="
LOG_TIMEOUT = "[加载弹窗] 已到超时时间，但弹窗仍然可见"
LOG_FORCE_HIDE = "[加载弹窗] 延迟检查发现弹窗仍未关闭，执行强制隐藏"
LOG_FORCE_OK = "[加载弹窗] 延迟检查通过，弹窗已正常关闭"
LOG_DONE = "[加载弹窗] 执行 done，结果码="
LOG_HIDE_EVENT = "[加载弹窗] 已进入 hideEvent，当前可见="
LOG_CLOSE_EVENT = "[加载弹窗] 已进入 closeEvent，当前可见="
NO_PARENT = "无"


class IndeterminateProgressBar(QProgressBar):
    """原文 qfluentwidgets 的跑马灯（复刻用普通进度条代替，见模块头第 1 条）。"""

    def __init__(self, parent=None, start=True):
        super().__init__(parent)
        self.setTextVisible(False)
        self.setStyleSheet(
            "QProgressBar{border:none;background:transparent;}"
            "QProgressBar::chunk{background:%s;border-radius:2px;}" % ACCENT)
        self._running = False
        if start:
            self.start()

    def start(self):
        self._running = True
        self.setRange(0, 0)          # 0/0 = 不定长，Qt 自己画跑马灯
        self.setVisible(True)

    def stop(self):
        self._running = False
        self.setRange(0, 1)
        self.setValue(0)


class LoadingDialog(maskdialog.MaskDialogBase):
    """原文 app/ui/components/loading_dialog.py 第 15 行的 LoadingDialog。"""

    def __init__(self, parent=None, title=DEFAULT_TITLE, text=DEFAULT_TEXT):
        super().__init__(parent)

        self.titleLabel = QLabel(title, self.widget)
        self.textLabel = QLabel(text, self.widget)
        self.textLabel.setWordWrap(True)          # 常量池里有 True
        self.progressBar = IndeterminateProgressBar(self.widget, start=False)
        self.progressBar.setFixedHeight(PROGRESS_HEIGHT)

        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(TITLE_MARGIN, TITLE_MARGIN,
                                        TITLE_MARGIN, TITLE_MARGIN)
        title_layout.setSpacing(TITLE_SPACING)
        title_layout.addWidget(self.titleLabel)
        title_layout.addStretch(TITLE_STRETCH)

        self.closeButton = QToolButton(self.widget)
        self.closeButton.setText(CLOSE_GLYPH)
        self.closeButton.setAutoRaise(True)
        self.closeButton.clicked.connect(self.closeLoading)
        self.closeButton.hide()                   # 名字表里 connect 之后就是 hide
        title_layout.addWidget(self.closeButton)

        self.viewLayout = QVBoxLayout()
        self.viewLayout.setContentsMargins(VIEW_MARGIN, VIEW_MARGIN,
                                           VIEW_MARGIN, VIEW_MARGIN)
        self.viewLayout.setSpacing(VIEW_SPACING)
        self.viewLayout.addLayout(title_layout)
        self.viewLayout.addSpacing(BODY_SPACING)
        self.viewLayout.addWidget(self.textLabel)
        self.viewLayout.addWidget(self.progressBar)

        outer = QVBoxLayout(self.widget)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addLayout(self.viewLayout)

        # 原文 buttonGroup 是 MessageBoxBase 底下那排「确定/取消」，加载弹窗
        # 一个按钮都不要，整排藏掉（名字表里就有 buttonGroup + hide）。
        self.buttonGroup = QWidget(self.widget)
        outer.addWidget(self.buttonGroup)
        self.buttonGroup.hide()

        self.widget.setMinimumWidth(PANEL_MIN_WIDTH)
        self.setFixedSize(PANEL_WIDTH, PANEL_HEIGHT)
        self.setWindowModality(Qt.ApplicationModal)
        self.setForceCloseVisible(False)

    # -- 文案 ---------------------------------------------------------
    def setTitleText(self, title):
        # 原文用 `title or ""`（常量池里有 ''）：传 None 也不会把标签设成字面 "None"
        self.titleLabel.setText(title or "")

    def setContentText(self, text):
        self.textLabel.setText(text or "")

    def setForceCloseVisible(self, visible):
        """露不露出右上角那个关掉按钮（原文就是 setVisible(bool(visible))）。"""
        self.closeButton.setVisible(bool(visible))

    def resetState(self):
        """每次重新举起弹窗前先回到初始状态：关掉按钮先藏起来。"""
        self.setForceCloseVisible(False)

    # -- 举起 / 放下 ---------------------------------------------------
    def showLoading(self, title=None, text=None):
        self.setTitleText(title)
        self.setContentText(text)
        self.resetState()
        self.setWindowModality(Qt.ApplicationModal)
        self.progressBar.start()
        logger.info(LOG_SHOW_DIALOG, self.titleLabel.text(),
                    "，内容=", self.textLabel.text())
        self.show()
        self.raise_()
        self.activateWindow()
        QApplication.processEvents()

    def closeLoading(self):
        logger.info(LOG_CLOSING, self.isVisible())
        self.progressBar.stop()
        if self.isVisible():
            self.reject()
        else:
            self.hide()

    # -- 三个被盖掉的事件 ----------------------------------------------
    def done(self, code):
        # 原文故意绕开 MessageBoxBase 的 100 ms 淡出：先摘投影，再直接 QDialog.done
        logger.info(LOG_DONE, code, "，当前可见=", self.isVisible())
        # 复刻新增：基类 showEvent 那个淡入动画还挂着 opacity 效果，这里先把它停干净，
        # 免得弹窗随后被删、动画下一次跳帧时摸到已经没了的对象。
        if self._fade is not None:
            self._fade.stop()
            self._fade = None
        self.widget.setGraphicsEffect(None)
        QDialog.done(self, code)

    def hideEvent(self, event):
        logger.info(LOG_HIDE_EVENT, self.isVisible())
        super().hideEvent(event)

    def closeEvent(self, event):
        logger.info(LOG_CLOSE_EVENT, self.isVisible())
        self.progressBar.stop()
        super().closeEvent(event)


class LoadingManager(QObject):
    """原文第 101 行：管唯一那个弹窗、两个定时器和一段超时提示。"""

    def __init__(self):
        super().__init__()
        self._dialog = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._onTimeout)
        self._timeout_hint = TIMEOUT_HINT
        self._current_text = ""

    # -- 弹窗归谁 -----------------------------------------------------
    def _ensureDialog(self, parent=None):
        """拿那唯一一个弹窗：父窗口换了就换弹窗，旧的不留。"""
        current_parent = parent
        if current_parent is None and self._dialog is not None:
            current_parent = self._dialog.parentWidget()
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.closeLoading()
        if self._dialog is None or self._dialog.parentWidget() is not current_parent:
            if self._dialog is not None:
                self._dialog.deleteLater()
            self._dialog = LoadingDialog(current_parent)
        return self._dialog

    # -- 举 / 放 ------------------------------------------------------
    def show(self, parent=None, title=DEFAULT_TITLE, text=DEFAULT_TEXT,
             max_timeout=DEFAULT_MAX_TIMEOUT):
        dialog = self._ensureDialog(parent)
        self._current_text = text or ""
        # 原文的「父窗口=」记的是父窗口的类名，没有父窗口就写「无」
        parent_name = parent.__class__.__name__ if parent is not None else NO_PARENT
        logger.info(LOG_SHOW_REQUEST, title, "，超时=", max_timeout,
                    "秒，父窗口=", parent_name)
        dialog.showLoading(title=title, text=text)
        self._timer.stop()
        if max_timeout and max_timeout > 0:
            self._timer.start(int(float(max_timeout) * 1000))

    def hide(self):
        self._timer.stop()
        logger.info(LOG_HIDE_REQUEST,
                    self._dialog.isVisible() if self._dialog is not None else False)
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.closeLoading()
            # 原文：关上之后再等 180 ms 看一眼，还没藏就强制藏
            QTimer.singleShot(HIDE_DELAY_MS, self._forceHideIfNeeded)

    # -- 两个定时器到点 ------------------------------------------------
    def _forceHideIfNeeded(self):
        if self._dialog is None or not self._dialog.isVisible():
            logger.info(LOG_FORCE_OK)
            return
        logger.warning(LOG_FORCE_HIDE)
        self._dialog.setWindowModality(Qt.NonModal)
        self._dialog.hide()
        self._dialog.setVisible(False)

    def _onTimeout(self):
        if self._dialog is not None and self._dialog.isVisible():
            logger.warning(LOG_TIMEOUT)
            self._dialog.setForceCloseVisible(True)
            timeout_text = self._current_text + "\n\n" + self._timeout_hint
            self._dialog.setContentText(timeout_text)
            self._dialog.raise_()
            self._dialog.activateWindow()

    # -- 给外面看的两样 ------------------------------------------------
    @property
    def dialog(self):
        """自检用：看看现在手里有没有弹窗（原文没有这个属性）。"""
        return self._dialog

    @property
    def timeoutRunning(self):
        """自检用：超时定时器是不是在跑（原文没有这个属性）。"""
        return self._timer.isActive()


_loading_manager = None


def get_loading_manager():
    """全局单例（原文同名函数）。"""
    global _loading_manager
    if _loading_manager is None:
        _loading_manager = LoadingManager()
    return _loading_manager


def show_loading(parent=None, title=DEFAULT_TITLE, text=DEFAULT_TEXT,
                 max_timeout=DEFAULT_MAX_TIMEOUT):
    """举起加载弹窗（原文同名函数，调用方一般只写 title/text）。"""
    return get_loading_manager().show(parent=parent, title=title, text=text,
                                      max_timeout=max_timeout)


def hide_loading():
    """放下加载弹窗（原文同名函数）。"""
    get_loading_manager().hide()
