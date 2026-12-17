"""The mask layer the original's dialog boxes sit on (qfluentwidgets' MaskDialogBase).

The original's 设置窗 is not a window of its own.  A MessageBoxBase-derived dialog
is shown through the library's ``MaskDialogBase``: a frameless, fully transparent
dialog is laid exactly over the main window, a child widget (``windowMask``) dims
everything behind it, and a fixed-size ``QFrame`` named ``centerWidget`` floats in
the middle on a drop shadow.  The dialog's own contents live inside that panel.

Read out of the bundled library bytecode
(``qfluentwidgets/components/dialog_box/mask_dialog_base.pyc``, instruction dump in
``_study/tmp34/_y223.txt``; MECHANICS.md §40):

    MaskDialogBase.__init__ (source line 13)
        self._isClosableOnMaskClicked = False
        self._isDraggable = False
        self._dragPos = QPoint()
        self._hBoxLayout = QHBoxLayout(self)
        self.windowMask = QWidget(self)
        self.widget = QFrame(self, objectName='centerWidget')
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(0, 0, parent.width(), parent.height())
        c = 0 if isDarkTheme() else 255
        self.windowMask.resize(self.size())
        self.windowMask.setStyleSheet(f'background:rgba({c}, {c}, {c}, 0.6)')
        self._hBoxLayout.addWidget(self.widget)
        self.setShadowEffect()
        self.window() / windowMask / widget  -> installEventFilter(self)

    setShadowEffect(blurRadius=60, offset=QPoint(0, 10), color=QColor(0, 0, 0, 100))
    setMaskColor(color)   -> windowMask.setStyleSheet('background: rgba(r, g, b, a)')
    showEvent          -> opacity 0 -> 1 in 200 ms, QEasingCurve.InSine
    done               -> panel opacity 1 -> 0 in 100 ms, then QDialog.done
    resizeEvent        -> windowMask.resize(self.size())
    eventFilter        -> parent resized: follow it; mask clicked: reject() when
                          allowed; panel dragged while _isDraggable

MessageBoxBase.__initWidget (source line 27) overrides two of those numbers:

    self.setShadowEffect(60, QPoint(0, 10), QColor(0, 0, 0, 50))
    self.setMaskColor(QColor(0, 0, 0, 76))

so the 设置窗 dims the window behind it by rgb(0, 0, 0) at alpha 76 (about 30%
black) instead of the library's 60% — the 76 below is that override, not a guess.

一处改动的说明（写进了 MECHANICS.md §40.5）：
1. 原文 ``setGeometry(0, 0, parent.width(), parent.height())`` 里那两个 0 是**父内**坐标：
   ``setWindowFlags(Qt.FramelessWindowHint)`` 把 flags 里的窗口类型位一起清成 0（实测
   flags=0x800、``isWindow()`` 为 False），这层遮罩于是只是父窗口的一个子控件。复刻照此
   按身份填坐标 —— 子控件填 (0,0)，真是顶层窗口时才取父窗口的全局坐标；面板就落在父窗口
   正中。早先一律按全局坐标填，坐标被当成父内坐标，整块多偏了一个父窗口位置，右侧和底部
   还会被父窗口裁掉。
2. 原文的面板可以按住拖动（``_isDraggable``），设置窗从来没打开过这个开关，
   这里也就没写拖动那一段。
"""

from PyQt5.QtCore import (QEasingCurve, QEvent, QPoint, QPropertyAnimation, Qt)
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QDialog, QFrame, QGraphicsDropShadowEffect,
                             QGraphicsOpacityEffect, QHBoxLayout, QWidget)

# mask_dialog_base.py / message_box_base.py 的常量池里这几个数（# 复刻新增）
MASK_ALPHA = 76          # MessageBoxBase.__initWidget -> QColor(0, 0, 0, 76)
SHADOW_BLUR = 60         # setShadowEffect(60, ...)
SHADOW_DY = 10           # 偏移 QPoint(0, 10)
SHADOW_ALPHA = 50        # 颜色 QColor(0, 0, 0, 50)
FADE_IN_MS = 200         # showEvent 里 opacity 0 -> 1
FADE_OUT_MS = 100        # done 里 opacity 1 -> 0
MASK_OBJECT_NAME = "MaskDialog"     # 复刻新增：theme.py 靠这个名字把背景设成透明
PANEL_OBJECT_NAME = "centerWidget"  # 原文 QFrame(self, objectName='centerWidget')


class MaskDialogBase(QDialog):
    # 复刻新增（第 34 轮）：原文 qfluentwidgets 的遮罩层，属性名照原文
    # （windowMask / widget / _hBoxLayout），方便和反汇编一行一行对。
    """A frameless transparent dialog that dims its parent and floats a panel."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._closableOnMaskClicked = False
        self._draggable = False
        self._closing = False
        self._fade = None
        self.setObjectName(MASK_OBJECT_NAME)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._hBoxLayout = QHBoxLayout(self)
        # 原文没设这一层的边距，用的是样式给的默认 9 —— 面板 800×600 放在比它大
        # 的窗口里怎么算都是正中间，所以这里写 0，位置更好算（复刻新增）
        self._hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self._hBoxLayout.setSpacing(0)

        self.windowMask = QWidget(self)
        self.widget = QFrame(self)
        self.widget.setObjectName(PANEL_OBJECT_NAME)

        self.setMaskColor(QColor(0, 0, 0, MASK_ALPHA))
        self.setShadowEffect(SHADOW_BLUR, QPoint(0, SHADOW_DY),
                            QColor(0, 0, 0, SHADOW_ALPHA))
        self._hBoxLayout.addWidget(self.widget, 1, Qt.AlignCenter)
        self.windowMask.installEventFilter(self)
        if parent is not None:
            parent.installEventFilter(self)
        self.followParent()

    # -- 外观 ---------------------------------------------------------
    def setMaskColor(self, color):
        """原文 setMaskColor：把遮罩层换成指定颜色。"""
        self.windowMask.setStyleSheet(
            "background: rgba(%d, %d, %d, %d)"
            % (color.red(), color.green(), color.blue(), color.alpha()))

    def setShadowEffect(self, blurRadius=SHADOW_BLUR,
                        offset=QPoint(0, SHADOW_DY),
                        color=QColor(0, 0, 0, SHADOW_ALPHA)):
        """原文 setShadowEffect：给面板挂一层投影（挂之前先摘旧的）。"""
        effect = QGraphicsDropShadowEffect(self.widget)
        effect.setBlurRadius(blurRadius)
        effect.setOffset(offset)
        effect.setColor(color)
        self.widget.setGraphicsEffect(None)
        self.widget.setGraphicsEffect(effect)

    # -- 摆设位置 -----------------------------------------------------
    def followParent(self):
        """铺满父窗口（原文在 __init__ 里设一次，父窗口缩小时由 eventFilter 再设）。

        坐标要按这个 dialog 当时的身份来填：``setWindowFlags(Qt.FramelessWindowHint)``
        会把 flags 里的窗口类型位一起清成 0（实测 flags=0x800、``isWindow()==False``），
        于是它变成父窗口的**子控件**，``setGeometry`` 收到的是父内坐标 —— 原文
        ``setGeometry(0, 0, parent.width(), parent.height())`` 正是这么用的，盖得严丝合缝。
        这里先前改成先取父窗口的全局坐标再 setGeometry，那会给子控件多算一遍父窗口位置
        （主窗口在屏幕 (580,324) 时面板整体右下偏 (580,324)，右边的按钮被窗口裁掉）。
        所以按身份分两路：子控件填父内 (0,0)，真是顶层窗口才填全局坐标。
        """
        host = self.parentWidget()
        if host is None:
            return
        if self.isWindow():
            origin = host.mapToGlobal(QPoint(0, 0))
            self.setGeometry(origin.x(), origin.y(), host.width(), host.height())
        else:
            self.setGeometry(0, 0, host.width(), host.height())
        self.windowMask.resize(self.size())

    def resizeEvent(self, event):
        self.windowMask.resize(self.size())
        super().resizeEvent(event)

    def showEvent(self, event):
        self.followParent()
        self.windowMask.resize(self.size())
        # 原文的淡入：整层从全透明到不透明，200 ms，InSine
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setStartValue(0)
        animation.setEndValue(1)
        animation.setDuration(FADE_IN_MS)
        animation.setEasingCurve(QEasingCurve.InSine)
        animation.finished.connect(lambda: self.setGraphicsEffect(None))
        self._fade = animation
        animation.start()
        super().showEvent(event)

    def done(self, code):
        """原文 done：面板淡出 100 ms 之后再真的结束对话框。

        （复刻新增：结束码当场就写上，动画只是画面，别让调用方等它。）
        """
        self.setResult(code)
        if self._closing:
            return
        self._closing = True
        self.widget.setGraphicsEffect(None)
        effect = QGraphicsOpacityEffect(self.widget)
        self.widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setStartValue(1)
        animation.setEndValue(0)
        animation.setDuration(FADE_OUT_MS)
        animation.finished.connect(lambda: self._onDone(code))
        self._fade = animation
        animation.start()

    def _onDone(self, code):
        self.setGraphicsEffect(None)
        QDialog.done(self, code)

    # -- 小开关（原文同名 API，设置窗都没用上）------------------------
    def isClosableOnMaskClicked(self):
        return self._closableOnMaskClicked

    def setClosableOnMaskClicked(self, closable):
        self._closableOnMaskClicked = bool(closable)

    def isDraggable(self):
        return self._draggable

    def setDraggable(self, draggable):
        self._draggable = bool(draggable)

    # -- 事件 ---------------------------------------------------------
    def eventFilter(self, obj, event):
        if obj is self.parentWidget():
            if event.type() == QEvent.Resize:
                self.followParent()
        elif obj is self.windowMask:
            # 原文：点在遮罩上（面板外面）抬手 —— 允许的话就当取消
            if (event.type() == QEvent.MouseButtonRelease
                    and event.button() == Qt.LeftButton
                    and self.isClosableOnMaskClicked()):
                self.reject()
        return super().eventFilter(obj, event)
