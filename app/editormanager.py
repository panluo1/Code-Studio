# -*- coding: utf-8 -*-
"""标签栏那层「壳」：一个 TabBar ＋ 一个 QStackedWidget，外加给标签换皮的那套颜色。

对应原文 ``app/ui/components/editor/editor_manager.py``：转储 10,696 字节、7 个代码对象
（模块壳 + ``_scheduleRefreshTabBarStyle`` 行 113 + ``_iterTabWidgets`` 行 120 +
``_buildTabStyle`` 行 155 + ``_applyTabBarStyle`` 行 227 + ``setPaneActive`` 行 251 +
``updateStyle`` 行 260），类名 ``EditorManager``，继承 ``EditorManagerTabsMixin``、
``EditorManagerContextMenuMixin``、``EditorManagerNavigationMixin`` 和 ``QWidget``。

复刻这边的分工（这一轮才理顺）：

* 壳本身（TabBar、QStackedWidget、欢迎页、关闭按钮、右键菜单、导航历史）复刻早就有了，
  在 ``editor.py`` 的 ``EditorArea`` 里，它同时还继承了 ``editortabsmixin`` 与
  ``editornavigation``，正好对上原文那三个 mixin。
* 这个模块补的是原文那份「换皮」的活：一个只在事件循环下一拍才跑的样式刷新、按
  「选没选中 / 这块面板是不是当前在用的」四种组合拼出来的标签样式、以及面板激活状态。
  ``EditorArea`` 现在继承这里的 ``EditorManagerMixin``，样式统一从这里出。

诚实交代（重要）：

* 原文 ``_buildTabStyle`` 的 28 个颜色常量（25 个十六进制 + ``transparent`` + 2 个 rgba）
  在转储里是**按出现顺序**给的，没有逐句对照过哪个颜色填哪个位置（本轮没有反汇编）。
  下表是把它们按「深/浅 × 选中/未选中 × 面板激活/未激活」摆出来的**推断**，色值本身逐字
  照抄。条目名见 ``DARK_TAB_PALETTE`` / ``LIGHT_TAB_PALETTE``。
* 拼样式那三段模板是**逐字**的，连缩进都对：置位顺序依次是 背景 → 顶边 → 悬停底 → 字 →
  字重 → 按钮字 → 按钮悬停底（见 ``TAB_WIDGET_STYLE`` 与 ``TAB_TEMPLATE_SLOTS``）。
  模板只给标签画 **QWidget / QWidget:hover / QLabel / QToolButton / QToolButton:hover**
  这几条规矩（``border-top: 2px solid``、``border-radius: 6px``），一个字都没提
  ``QTabBar::tab``——原文那支托盘是 qfluentwidgets 的 ``TabBar``，每个标签是自己画的子控件。
  复刻用的是普通 ``QTabBar``，它的标签是 ``::tab`` 这个伪元素、底下没有子控件，所以同一批
  色值改挂到 ``QTabBar::tab`` 上（见 ``EditorArea._tab_rule_style``）——**这是为了在 QTabBar
  上看得见而做的替换，不是原文写法**。
* 变量里还有一个 ``border``，可三段模板里没有它的位置（模板用的是 ``top_border``）；复刻把
  它留在调色板第二格，拼样式时不用——照实照抄，不硬塞。
* 条底那四句（深色 ``#1F1F1F`` 底 + ``#333333`` 边，浅色 ``#F3F3F3`` 底 + ``#E5E7EB`` 边）
  和 ``TabBar { background-color: …; border: none; }`` 这段模板是逐字对得上的。
* 原文 ``__init__`` 里的 ``120`` / ``150`` / ``200`` 三个数没有落到任何一处可核的调用上
  （常量池里还有一个 ``-1``，同样看不出用在哪）；复刻只用了 ``0`` 作为延时刷新的间隔
  （``QTimer.start(0)``），其余没搬，别当成漏了。

原程序的十个信号（``saveFileRequested``、``refreshFileRequested``、``uploadFileRequested``、
``compareFileRequested``、``programCallersRequested``、``splitRequested``、
``splitViewRequested``、``moveToOtherPaneRequested``、``tabsChanged``、
``navigationHistoryChanged``）在原文里挂在 ``EditorManager`` 这个 QWidget 上；PyQt 的信号
只能挂在 QObject 子类，所以它们仍声明在 ``EditorArea`` 里，名字逐字照抄，清单见
``EDITOR_MANAGER_SIGNALS``。
"""

import theme

try:                                             # PyQt5 才是复刻在用的那套
    from PyQt5.QtCore import Qt, QTimer
    from PyQt5.QtGui import QColor
    from PyQt5.QtWidgets import QWidget
except ImportError:                              # pragma: no cover - 没装 Qt 时仍能读常量
    Qt = None
    QTimer = None
    QColor = None
    QWidget = object


# ---------------------------------------------------------------------------
# 原文那份调色板（色值逐字，填哪个位置是推断）
# ---------------------------------------------------------------------------

#: 原文常量的两个 rgba，深色主题用白的、浅色用黑的，都是「按钮悬停底色」那一档
DARK_BUTTON_HOVER_BG = "rgba(255, 255, 255, 0.10)"
LIGHT_BUTTON_HOVER_BG = "rgba(0, 0, 0, 0.08)"

#: 深色：键是 (是否选中, 面板是否激活)，值依次是 底 / 边 / 顶边 / 字 / 悬停底 / 按钮悬停底
DARK_TAB_PALETTE = {
    (True, True): ("#39404B", "#586170", "#4CC2FF", "#FFFFFF", "#404754",
                   DARK_BUTTON_HOVER_BG),
    (True, False): ("#323843", "#464D59", "#2D3138", "#E2E8F0", "#404754",
                    DARK_BUTTON_HOVER_BG),
    (False, True): ("transparent", "transparent", "transparent", "#A8ADB7",
                    "#48515E", DARK_BUTTON_HOVER_BG),
    (False, False): ("transparent", "transparent", "transparent", "#7B8794",
                     "#252526", DARK_BUTTON_HOVER_BG),
}

#: 浅色：同上，只是色值换一套
LIGHT_TAB_PALETTE = {
    (True, True): ("#F8FAFD", "#D9DEE5", "#0078D4", "#111111", "#ECEDEF",
                   LIGHT_BUTTON_HOVER_BG),
    (True, False): ("#F3F5F8", "#D0D7DE", "#D0D7DE", "#20262E", "#F4F5F7",
                    LIGHT_BUTTON_HOVER_BG),
    (False, True): ("transparent", "transparent", "transparent", "#666666",
                    "#F7F8FA", LIGHT_BUTTON_HOVER_BG),
    (False, False): ("transparent", "transparent", "transparent", "#7B8794",
                     "#AAB2BD", LIGHT_BUTTON_HOVER_BG),
}

#: 托盘那一圈：深色 #1F1F1F 底 / #333333 边，浅色 #F3F3F3 底 / #E5E7EB 边（逐字）
BAR_COLORS = {
    True: ("#1F1F1F", "#333333"),
    False: ("#F3F3F3", "#E5E7EB"),
}

#: 单个标签的样式模板里七个摆位的顺序（逐字对原文常量池 #29–#38 的排法）
TAB_TEMPLATE_SLOTS = ("background", "top_border", "hover", "text", "weight", "text",
                      "hover_button_bg")

#: 单个标签的样式模板（原文 f-string 的骨架逐字；占位符顺序照原文那些常量排列）
TAB_WIDGET_STYLE = (
    "\n            QWidget {\n"
    "                background-color: %s;\n"
    "                border: none;\n"
    "                border-top: 2px solid %s;\n"
    "                border-radius: 6px;\n"
    "            }\n"
    "            QWidget:hover {\n"
    "                background-color: %s;\n"
    "            }\n"
    "            QLabel {\n"
    "                color: %s;\n"
    "                font-weight: %s;\n"
    "                background: transparent;\n"
    "                border: none;\n"
    "            }\n"
    "            QToolButton {\n"
    "                color: %s;\n"
    "                background: transparent;\n"
    "                border: none;\n"
    "                border-radius: 4px;\n"
    "            }\n"
    "            QToolButton:hover {\n"
    "                background-color: %s;\n"
    "            }\n"
    "        "
)

#: 托盘自己的样式模板（逐字）
TAB_BAR_STYLE = (
    "\n            TabBar {\n"
    "                background-color: %s;\n"
    "                border: none;\n"
    "            }\n"
    "        "
)

#: 选中的字重 600、没选中的 500（原文两个常量）
WEIGHT_SELECTED = "600"
WEIGHT_NORMAL = "500"

#: 原文类体上那十个信号，名字逐字（真正的 signal 对象声明在 EditorArea 里）
EDITOR_MANAGER_SIGNALS = (
    "saveFileRequested",
    "refreshFileRequested",
    "uploadFileRequested",
    "compareFileRequested",
    "programCallersRequested",
    "splitRequested",
    "splitViewRequested",
    "moveToOtherPaneRequested",
    "tabsChanged",
    "navigationHistoryChanged",
)

#: 延时刷新用的间隔（原文那支 QTimer 起的是 0，也就是让到事件循环下一拍）
STYLE_REFRESH_DELAY_MS = 0


def tab_palette(dark, selected, pane_active):
    """取一组 (底 / 边 / 顶边 / 字 / 悬停底 / 按钮悬停底)。

    转储没有把 28 个色值逐句对上位置，这张表是按「主题 × 选中 × 激活」摆的推断，
    色值本身逐字。见模块文档。
    """
    table = DARK_TAB_PALETTE if dark else LIGHT_TAB_PALETTE
    return table[(bool(selected), bool(pane_active))]


def bar_colors(dark):
    """托盘那一圈的 (底, 边)。"""
    return BAR_COLORS[bool(dark)]


def build_tab_style(dark, selected, pane_active):
    """原文 ``_buildTabStyle``（行 155）：拼一个标签的样式表。"""
    background, _border, top_border, text, hover, hover_button_bg = tab_palette(
        dark, selected, pane_active)
    weight = WEIGHT_SELECTED if selected else WEIGHT_NORMAL
    return TAB_WIDGET_STYLE % (background, top_border, hover, text, weight, text,
                               hover_button_bg)


def build_bar_style(dark, extra="", qt_plain_bar=True):
    """原文 ``_applyTabBarStyle`` 里那段托盘样式；``extra`` 是复刻自己接在后面的规矩。

    原文那支托盘是 ``qfluentwidgets`` 的 ``TabBar``，类名就叫 ``TabBar``，所以模板里
    写的是 ``TabBar { … }``。复刻这一支是普通 ``QTabBar``（Qt 按类名匹配），所以再补
    一份 ``QTabBar`` 的选择器；``qt_plain_bar=False`` 时只留原文那一份。
    """
    background, border = bar_colors(dark)
    text = TAB_BAR_STYLE % background
    if border:
        text += "TabBar { border-bottom: 1px solid %s; }" % border
    if qt_plain_bar:
        text += ("QTabBar { background-color: %s; border: none;"
                 " border-bottom: 1px solid %s; }" % (background, border))
    return text + (extra or "")


class EditorManagerMixin(object):
    """原文 ``EditorManager`` 里能搬的那几件事（换皮、面板激活、遍历子标签）。

    它假设宿主是个 QWidget，并且有 ``tabs``（QTabBar）与 ``tab_route_keys``
    （route_key → 页面）这两样东西——``EditorArea`` 两样都有。
    """

    #: 这块面板现在是不是「当前在用」的那块（原文 ``self._pane_active``，默认 True）
    _pane_active = True

    # -- 初始化 ---------------------------------------------------------
    def init_editor_manager_style(self):
        """原文 ``__init__`` 里造那支单次 QTimer 的那几行。

        原文起名的属性是 ``_tabBarStyleTimer``；复刻照这个名字，方便对照。
        """
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(self._applyTabBarStyle)
        self._tabBarStyleTimer = timer
        self._pane_active = True
        return timer

    # -- 延时刷新 -------------------------------------------------------
    def _scheduleRefreshTabBarStyle(self):
        """原文 ``_scheduleRefreshTabBarStyle``（行 113）：把刷新推到下一拍。

        原文注释就一句「延迟刷新 TabBar 样式」。它不做合并判断，定时器本来就是
        ``setSingleShot(True)``，重复 start 只是把那一拍往后挪。
        """
        timer = getattr(self, "_tabBarStyleTimer", None)
        if timer is not None:
            timer.start(STYLE_REFRESH_DELAY_MS)

    # -- 遍历子标签 -----------------------------------------------------
    def _iterTabWidgets(self):
        """原文 ``_iterTabWidgets``（行 120）：托盘底下那些自定义标签控件。

        原文一路 ``try/except`` 兜着：先看子控件有没有 ``routeKey()`` 方法，没有就退回
        ``property('routeKey')``，都拿不到就按对象本身认。同一把 route_key 只留第一个，
        免得同一个程序的几个控件被刷两遍。
        """
        tab_widgets = []
        seen = set()
        if Qt is None or self.tabs is None:
            return tab_widgets
        for child in self.tabs.findChildren(QWidget):
            route_key = None
            try:
                route_key_method = getattr(child, "routeKey", None)
                if callable(route_key_method):
                    route_key = route_key_method()
                else:
                    property_method = getattr(child, "property", None)
                    if callable(property_method):
                        route_key = property_method("routeKey")
            except Exception:
                route_key = None
            if route_key is not None:
                identity = ("route", route_key)
            else:
                identity = ("object", id(child))
            if identity in seen:
                continue
            seen.add(identity)
            tab_widgets.append(child)
        return tab_widgets

    # -- 拼样式 ---------------------------------------------------------
    def _buildTabStyle(self, selected, pane_active):
        """原文 ``_buildTabStyle``（行 155）：一个标签的样式表。"""
        return build_tab_style(self._editor_manager_is_dark(), selected, pane_active)

    def _editor_manager_is_dark(self):
        """原文这里问的是 ``isDarkTheme()``；复刻的主题状态挂在页面上，问它。"""
        dark = getattr(self, "dark", None)
        if dark is None:
            dark = getattr(theme, "DARK", True)
        return bool(dark)

    def _current_route_key(self):
        """原文 ``getCurrentViewKey()``（在 mixin 里）——现在这一页的 route_key。"""
        getter = getattr(self, "getCurrentViewKey", None)
        if callable(getter):
            return getter()
        getter = getattr(self, "current_route_key", None)
        if callable(getter):
            return getter()
        return None

    def _applyTabBarStyle(self):
        """原文 ``_applyTabBarStyle``（行 227）：托盘一圈＋每个标签各刷一遍。"""
        if self.tabs is None:
            return
        self.tabs.setStyleSheet(build_bar_style(self._editor_manager_is_dark(),
                                                self._tab_rule_style()))
        current_view_key = self._current_route_key()
        for widget in self._iterTabWidgets():
            route_key = None
            getter = getattr(widget, "routeKey", None)
            if callable(getter):
                try:
                    route_key = getter()
                except Exception:
                    route_key = None
            if route_key is None:
                setter = getattr(widget, "setAttribute", None)
                if callable(setter):
                    setter(Qt.WA_StyledBackground, True)
                continue
            setter = getattr(widget, "setAttribute", None)
            if callable(setter):
                setter(Qt.WA_StyledBackground, True)
            widget.setStyleSheet(self._buildTabStyle(route_key == current_view_key,
                                                    self._pane_active))

    def _tab_rule_style(self):
        """复刻自己那套 ``QTabBar::tab`` 规矩（原文跟着 mixin 走，转储里没有单独一段）。

        宿主想自己画标签就在自己身上覆盖这一个；默认空串。
        """
        return ""

    # -- 面板激活 -------------------------------------------------------
    def setPaneActive(self, is_active):
        """原文 ``setPaneActive``（行 251）：这块面板被点到了／被放掉了。"""
        self._pane_active = bool(is_active)
        self._scheduleRefreshTabBarStyle()

    # -- 换主题 ---------------------------------------------------------
    def updateStyle(self):
        """原文 ``updateStyle``（行 260）：主题变了，排一次刷新。"""
        self._scheduleRefreshTabBarStyle()

    # -- 小写别名（复刻自己的写法也能调） ------------------------------
    def schedule_refresh_tab_bar_style(self):
        self._scheduleRefreshTabBarStyle()

    def apply_tab_bar_style(self):
        self._applyTabBarStyle()

    def set_pane_active(self, is_active):
        self.setPaneActive(is_active)

    def update_style(self):
        self.updateStyle()

    # -- 原程序那支托盘手柄的颜色 --------------------------------------
    @staticmethod
    def tab_handle_colours():
        """原文那两处 ``hScrollBar().setHandleColor(QColor(...))`` 的数值。

        原文 ``EditorManager.__init__``（第 31 行起）的常量池一共 11 个，数字只有
        ``120`` / ``150`` / ``200`` 三个，外加一个元组 ``('light', 'dark')``；所以那两个
        ``QColor`` 只可能由这三个数拼出来。按亮度认：``120, 120, 150`` 偏暗归深色主题，
        ``200, 200, 200`` 亮、带 150 的透明度归浅色主题。

        这一处原先写的是 ``QColor(0, 0, 0, 120)``（当时常量池里只露出一句 ``0``，属于猜），
        第 144 轮把常量池整个读出来，改成上面两个真数。
        """
        return {u"dark": (120, 120, 150), u"light": (200, 200, 200, 150)}

    @staticmethod
    def configure_tab_bar(tab_bar, dark=True):
        """把原文 ``__init__`` 里对 TabBar 那几行设一遍（可拖动、可滚、手柄颜色…）。

        原文常量池里有 ``setMovable`` / ``setScrollable`` /
        ``setHorizontalScrollBarPolicy`` / ``ScrollBarAsNeeded`` / ``hScrollBar`` /
        ``setHandleColor`` / ``QColor`` / ``setAddButtonVisible`` /
        ``setCloseButtonDisplayMode`` / ``ALWAYS``；其中 ``setScrollable`` 传的是 True 还是
        False，那 2,032 字节是 CPython 3.12 的字节码、本机 3.11 反汇编不了（第 144 轮记进
        §115），所以这里仍然只调「有这个方法才调」的写法，不改标签宽度。
        """
        if tab_bar is None:
            return tab_bar
        tab_bar.setMovable(True)
        if hasattr(tab_bar, "setScrollable"):
            tab_bar.setScrollable(True)        # qfluentwidgets 的 TabBar 才有
        if hasattr(tab_bar, "setHorizontalScrollBarPolicy"):
            tab_bar.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        if hasattr(tab_bar, "hScrollBar") and QColor is not None:
            colours = EditorManager.tab_handle_colours()
            handle = colours[u"dark"] if dark else colours[u"light"]
            try:
                tab_bar.hScrollBar().setHandleColor(QColor(*handle))
            except Exception:
                pass
        if hasattr(tab_bar, "setAddButtonVisible"):
            tab_bar.setAddButtonVisible(False)
        return tab_bar
