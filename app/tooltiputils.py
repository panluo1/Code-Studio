# -*- coding: utf-8 -*-
"""提示气泡：原文 app/ui/components/tooltip_utils.py（第 71 轮补上）。

Qt 原生的 QToolTip 不跟应用主题走，深色主题下会跳出一块浅灰气泡。原文的做法是
给控件装一个 qfluentwidgets 的 ToolTipFilter 子类，在气泡弹出前按当前主题重刷颜色：

    深色主题：底 #2d2d2d、字 #f2f2f2、边 #444444
    浅色主题：底 #f3f3f3、字 #202020、边 #e0e0e0
    两档都是圆角 4 px、边框 1 px，默认停留 300 ms 才弹出。

原文的四个公开名字这里一一对应：ThemedToolTipFilter、_resolve_dark_theme、
install_fluent_tooltip、install_fluent_tooltips。
"""
from PyQt5.QtWidgets import QWidget
from qfluentwidgets import ToolTipFilter, isDarkTheme

import fileutils


class ThemedToolTipFilter(ToolTipFilter):
    """使用应用指定主题的 Fluent Tooltip。"""

    def __init__(self, parent, showDelay=300, dark=None):
        self._dark = fileutils.is_theme_dark() if dark is None else bool(dark)
        super(ThemedToolTipFilter, self).__init__(parent, showDelay=showDelay)

    def _createToolTip(self):
        tooltip = super(ThemedToolTipFilter, self)._createToolTip()
        self._applyTheme(tooltip)
        return tooltip

    def showToolTip(self):
        if self._tooltip is not None:
            self._applyTheme(self._tooltip)
        super(ThemedToolTipFilter, self).showToolTip()

    def setDarkTheme(self, dark=None):
        self._dark = fileutils.is_theme_dark() if dark is None else bool(dark)
        if self._tooltip is not None:
            self._applyTheme(self._tooltip)

    def _applyTheme(self, tooltip):
        background = "#2d2d2d" if self._dark else "#f3f3f3"
        text = "#f2f2f2" if self._dark else "#202020"
        border = "#444444" if self._dark else "#e0e0e0"

        tooltip.container.setStyleSheet(
            f"background-color: {background}; border: 1px solid {border}; border-radius: 4px;")

        tooltip.label.setStyleSheet(
            f"background: transparent; color: {text}; border: none;")


def _resolve_dark_theme(widget, dark=None):
    """这块控件该用深色还是浅色气泡：显式给了就听显式的，否则沿父链找标记。"""
    if dark is not None:
        return bool(dark)
    current = widget
    inherited = "_fluent_tooltip_dark"
    while isinstance(current, QWidget):
        marked = getattr(current, inherited, None)
        if marked is not None:
            return bool(marked)
        current = current.parentWidget()
    return fileutils.is_theme_dark()


def install_fluent_tooltip(widget, delay=300, dark=None):
    """让控件使用 Fluent 主题 Tooltip，避免 Qt 原生提示颜色不一致。"""
    if not isinstance(widget, QWidget) or not widget.toolTip():
        return
    dark = _resolve_dark_theme(widget, dark)
    tooltip_filter = getattr(widget, "_fluent_tooltip_filter", None)
    if tooltip_filter is None:
        tooltip_filter = ThemedToolTipFilter(widget, showDelay=delay, dark=dark)
        widget.installEventFilter(tooltip_filter)

    setattr(widget, "_fluent_tooltip_filter", tooltip_filter)
    if delay is not None:
        tooltip_filter.setToolTipDelay(delay)
    if hasattr(tooltip_filter, "setDarkTheme"):
        tooltip_filter.setDarkTheme(dark)


def install_fluent_tooltips(root, delay=300, dark=None):
    """为根控件及其当前所有后代安装 Fluent Tooltip。"""
    if not isinstance(root, QWidget):
        return
    root._fluent_tooltip_dark = bool(dark) if dark is not None else None

    for widget in root.findChildren(QWidget):
        install_fluent_tooltip(widget, delay=delay, dark=dark)
    install_fluent_tooltip(root, delay=delay, dark=dark)
