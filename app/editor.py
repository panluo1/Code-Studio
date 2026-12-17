"""The code editor: line numbers, TP colouring, completion, search and problems.

Built from what the original's editor does (app/ui/code_editor.py and
app/ui/editor_parts/*): line-number gutter, current-line highlight, Ctrl+wheel zoom,
Ctrl+/ comments, Ctrl+Alt+L formatting, a find/replace bar, an instruction completion
popup, wave underlines on problems, and block matching for IF/ENDFOR style pairs.
"""

import os
import re
from collections import deque

from PyQt5.QtCore import (QAbstractListModel, QDateTime, QEvent, QModelIndex, QPoint, QPointF, QRect,
                          QSize, Qt, QTextBoundaryFinder, QTimer, pyqtSignal)
from PyQt5.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetrics, QImage,
                         QKeySequence, QLinearGradient, QMouseEvent, QPainter, QPen,
                         QPixmap, QRegion, QSyntaxHighlighter, QTextCharFormat,
                         QTextCursor,
                         QTextFormat)
from PyQt5.QtWidgets import (QAction, QApplication, QCompleter, QListView, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
                             QPushButton,
                             QSizePolicy, QSplitter, QStackedWidget, QStyle,
                             QStyleOptionTab, QStyleOptionTabBarBase, QStylePainter,
                             QStyledItemDelegate, QTabBar, QTextEdit, QToolButton,
                             QToolTip, QVBoxLayout, QWidget)

import alarmcomments
import asbnmodels
import applog
import apppaths
import completion_items
import editornavigation
import editormanager
import editortabsmixin
import formatter
import lsfile
import macros
import monitortoken
import navigation
import pagebar
import progdiff
import programdocument
import snippet_parser
import tablifecycle
import theme
from syntax_data import CATALOGUE, COMPLETION_RULES, PATTERNS
from validator import (SyntaxValidator, validate, validation_dict, level_code, LEVEL_ERROR,
                       LEVEL_INFO, LEVEL_WARNING)

COMMENT_MARKERS = ("!", "--", "//")

# 补全模型有两种（原文 initCompleter 第 191 行的 current_model_type）：
# 'base' 是语法库 + 宏那份，'prog' 是 CALL / RUN 后面的程序名那份。
MODEL_TYPE_BASE = "base"
# 原版 CompletionPopupView 底部那行提示与它的高度（常量池里 FOOTER_HEIGHT = 24）
COMPLETION_FOOTER_TEXT = "按下Tab、Enter键进行补全，按↑↓进行滚动切换。"
COMPLETION_FOOTER_HEIGHT = 24
MODEL_TYPE_PROGRAM = "prog"
# 行首那段 LS 行号（显示用的 "%4d:  …"，lsfile 里剥过，这里再容一次错）
LINE_NUMBER_PREFIX = re.compile(r"^\s*\d+\s*:\s*")

# 当前行闪烁的两颗数字都来自原程序常量池（# 复刻新增）：
# edit_action_mixin.py:293 的 _startLineFlash 里 QTimer.start(200)，
# :311 的 _doFlashStep 里判到 6 就停（各一次亮、暗交替）
FLASH_INTERVAL_MS = 200
FLASH_STEPS = 6

# 编辑器右键菜单（原程序 app/ui/editor_parts/mixins/edit_action_mixin.py 的
# showContextMenu，第 145 行）。菜单文字照原文常量池，快捷键也是原文每个
# QAction 上带的；监控项那三项的前半句在 monitortoken.py 里，后半句是 token 本身。
CONTEXT_UNDO = "撤销"
CONTEXT_REDO = "恢复"
CONTEXT_CUT = "剪切"
CONTEXT_COPY = "复制"
CONTEXT_PASTE = "粘贴"
CONTEXT_COMMENT = "多行注释"
CONTEXT_UNCOMMENT = "取消多行注释"
CONTEXT_FORMAT = "格式化代码"
CONTEXT_SELECT_ALL = "全选"
CONTEXT_SHORTCUTS = {
    CONTEXT_UNDO: "Ctrl+Z",
    CONTEXT_REDO: "Ctrl+Y",
    CONTEXT_CUT: "Ctrl+X",
    CONTEXT_COPY: "Ctrl+C",
    CONTEXT_PASTE: "Ctrl+V",
    CONTEXT_COMMENT: "Ctrl+/",
    CONTEXT_FORMAT: "Ctrl+Alt+L",
    CONTEXT_SELECT_ALL: "Ctrl+A",
}

# 「转至定义」子菜单（原程序 edit_action_mixin.py:145 里那四条，文字照常量池）。
# 标 F12；后三条走的是编辑区拆栏（editorWorkspace 的 hasSplit / 另一面板），
# 复刻只有一个编辑面板，所以按原文同一道门 canOpenDefinitionInSplit/
# canOpenDefinitionInOtherPane 的结果把它们置灰，而不是删掉。
CONTEXT_GOTO_MENU = "转至定义"
CONTEXT_GOTO_CURRENT = "转至定义"
CONTEXT_GOTO_SPLIT_RIGHT = "拆分到右侧并打开定义"
CONTEXT_GOTO_SPLIT_BOTTOM = "拆分到下方并打开定义"
CONTEXT_GOTO_OTHER_PANE = "在另一面板打开定义"
CONTEXT_GOTO_SHORTCUT = "F12"
CONTEXT_GOTO_ITEMS = ((CONTEXT_GOTO_CURRENT, "current"),
                      (CONTEXT_GOTO_SPLIT_RIGHT, "split_right"),
                      (CONTEXT_GOTO_SPLIT_BOTTOM, "split_bottom"),
                      (CONTEXT_GOTO_OTHER_PANE, "other_pane"))
# 标签页右键菜单里的拆分那几条（原程序 editor_manager_context_menu_mixin.py 的
# showTabContextMenu，文字照它的常量池）。第 55 轮补上：编辑区现在真能拆成两块。
TAB_MENU_SPLIT_RIGHT = "向右拆分"
TAB_MENU_SPLIT_BOTTOM = "向下拆分"
TAB_MENU_SPLIT_VIEW_RIGHT = "拆分当前程序到右侧"
TAB_MENU_SPLIT_VIEW_BOTTOM = "拆分当前程序到下方"
TAB_MENU_MOVE_TO_OTHER = "移动到另一面板"
# 第 58 轮：标签右键菜单的另一半（原文 showTabContextMenu 里同一张菜单的前后两段）。
# 四条关闭动作排在最上面，用的是 qfluentwidgets 的 FluentIcon.CLOSE / REMOVE / SAVE / CANCEL；
# 下面三条走主窗的页工具栏按钮，原文用 AppIcon.UP / SAVE / SYNC。
TAB_MENU_CLOSE = "关闭"
TAB_MENU_CLOSE_OTHER = "关闭其他"
TAB_MENU_CLOSE_UPLOADED = "关闭已上传/保存"
TAB_MENU_CLOSE_ALL = "全部关闭"
TAB_MENU_FIND_CALLERS = "查找调用位置"
TAB_MENU_UPLOAD_CURRENT = "上传当前程序"
TAB_MENU_SAVE_CURRENT = "保存当前程序"
TAB_MENU_REFRESH_CURRENT = "重新获取当前程序"
# 远程 / 本地的分界：group 以这串开头就是机器人上下来的（跟 mainwindow.remote_document
# 同一条规矩，第 148 轮页工具栏要知道手里这一页是哪种）
REMOTE_GROUP_PREFIX = "机器人："
# 第 65 轮补上第四条页工具栏按钮：原文 editor_page.py 第 22 行的「比较程序版本」按钮，
# 点下去发 compareFileRequested，主窗接住后开比较窗口。
TAB_MENU_COMPARE = "比较程序版本"
# 菜单上写「关闭已上传/保存」，派发时原文用的却是顿号那版（onTabContextAction:180），
# 两个串都得留着，不然点了没反应。
TAB_MENU_CLOSE_UPLOADED_DISPATCH = "关闭已上传、保存"
# 没有可关的干净标签时那句 InfoBar（tabs_mixin.py:_closeUploadedOrSavedTabs 第 243 行）
NO_CLEAN_TABS_TITLE = "无需关闭"
NO_CLEAN_TABS_TEXT = "当前没有可关闭的已上传/保存标签。"
# 关掉有改动、没保存的标签前的确认框（tabs_mixin.py:closeTab 第 697 行）
CLOSE_CONFIRM_TITLE = "确认关闭"
CLOSE_CONFIRM_TEXT = "文件 {name} 有未保存的修改。\n\n关闭标签将丢失这些修改。\n是否继续？"
CLOSE_CONFIRM_OK = "强行关闭"
CLOSE_CONFIRM_CANCEL = "取消"
# 原文 InfoBar 的默认停留时间（毫秒）
NOTICE_MS = 1500
# 一块面板空了要回收（原文 _handleManagerTabsChanged 里的判断）
SPLIT_EMPTY_HINT = "另一块面板没有标签了，分屏自动收回"
# 原文 openDefinitionInMode 里那句「跳不了」的 InfoBar（navigation_mixin.py:114）
NAV_NO_TARGET_TITLE = "无法跳转"
NAV_NO_TARGET_TEXT = "当前位置没有可跳转的定义"
# 两条落地提示（navigation_mixin.py:343 navigateToLabel）
NAV_LABEL_OK_TITLE = "跳转成功"
NAV_LABEL_OK_TEXT = "已跳转到标签 LBL["
NAV_LABEL_MISS_TITLE = "未找到标签"
NAV_LABEL_MISS_TEXT = "当前程序中未定义 LBL["
# 点位那条（navigation_mixin.py:299 navigateToPosition）
NAV_POSITION_MISS_TITLE = "未找到点位"
NAV_POSITION_MISS_TEXT = "当前程序的 /POS 中未定义 P["
# 「后退/前进到上一个位置」——原文 editor_page.py 第 355 / 363 行那两个按钮：
# 图标 LEFT_ARROW / RIGHT_ARROW，无障碍名「后退 (Alt+Left)」「前进 (Alt+Right)」，
# 气泡只写「后退」「前进」。复刻没有每页的小工具条，这对按钮就摆在标签栏右端，
# 有历史才露出来（原文只在两个都点不动时藏掉那条分隔线，按钮本身常显 —— 这一点
# 是复刻的折中，见 mechanics.json 里 estimated 那一行）。
NAV_BACK_TEXT = "←"
NAV_FORWARD_TEXT = "→"
NAV_BACK_TOOLTIP = "后退 (Alt+Left)"
NAV_FORWARD_TOOLTIP = "前进 (Alt+Right)"

FONT_MIN_PX, FONT_MAX_PX = 12, 24          # config.py Config: FontSize 12..24
# 原文那支界面库里，标签的宽度是钉住的：tab_view.py 第 349 行 self._tabMaxWidth = 240、
# 第 350 行 self._tabMinWidth = 64；insertTab（第 463 行）不滚动时（第 346 行
# self._isScrollable = False）用最小宽 setMinimumWidth、上限一律 setMaximumWidth。
TAB_MIN_WIDTH, TAB_MAX_WIDTH = 64, 240
# 托盘与标签的竖向那三条（第 135 轮，照 tab_view.py 第 344–410 行）：
# 第 369 行 self.setFixedHeight(46) 才是托盘高；第 390 行 itemLayout 留 (5, 5, 5, 5)，
# 每个 TabItem 又 setFixedHeight(36)（第 94 行），所以 46 = 5 + 36 + 5 —— 标签不铺满托盘。
# 第 400 行 hBoxLayout.addSpacing(3) 是标签行与「加号按钮」之间那 3 像素
# （原程序自己 configure_tab_bar 里 setAddButtonVisible(False)，加号不露，这 3 像素照留）。
TAB_TRAY_HEIGHT = 46
TAB_ITEM_HEIGHT = 36
TAB_ITEM_MARGIN = 5
TAB_ADD_SPACING = 3
# 第 136 轮：第 390 行那 5 像素是整行 itemLayout 的留白（左右各一份），
# 第 397 行 self.itemLayout.setSpacing(0) 才是「格与格之间 0 像素」——
# 两个标签的画色因此挨在一起，中间不夹托盘色；只有整行两头空 5 像素。
# 复刻的 QTabBar 没有 itemLayout，就把这 5 像素挂到两头那两格上（:first / :last），
# 中间的格子左右都留 0，格与格的间隙正好是 0 而不是以前的 2。
TAB_ITEM_SPACING = 0
# 标签里能放字的那块：QSS 的 `padding: 0px 14px`（见 EditorArea._tab_rule_style）＋ 2 像素顶线。
# 原文不靠样式表，自己算：tab_view.py 第 302 行无图标时 QRectF(10, 0, width - dw, …)，
# 第 305 行有图标时从左 33 起，dw 是给关闭按钮留的 47 / 20（没按钮）和 70 / 45。
TAB_TEXT_PAD_X, TAB_TEXT_PAD_TOP = 14, 2
# 原文第 313 行：字宽 tw 过框宽 rw 时换成线性渐变笔 —— 第 315 行从框左画到「框左 + tw」，
# 第 317 行 (rw - 10) / tw 处仍是字色、第 318 行 rw / tw 处已经全透明，也就是最后 10 像素淡出。
TAB_FADE_PX = 10
# 原程序 config.py 里 BackgroundFit 的五个可选值（OptionsValidator），顺序与存档一致
BG_FITS = ("cover", "contain", "stretch", "center", "tile")
# 「增强代码可读性」遮罩的浓度：原文没有可读的常量，复刻自己取的 160（0–255）
BG_OVERLAY_ALPHA = 160
# 第 142 轮：标签条装不下时，滚轮一格把它横向挪多少像素。
# 照原文那条链算：`smooth_scroll.py` 第 81 行 fps 60、第 82 行 duration 400、
# 第 84 行 stepRatio 1.5；第 157 行 stepsTotal = 60 * 400 / 1000 = 24 步，
# 第 160 行 delta = delta * stepRatio —— 一格滚轮 120 变成 180 像素的横向位移。
# （第 161–162 行还有一层加速：`accreationRatio = min(0.5 秒内收到的格数 / 15, 1)`，
# 连着滚时位移会一路涨到 360；复刻只走基础那一档 180，见下面的 wheelEvent。）
# 竖向滚轮在 `scroll_area.py` 第 84–89 行被交给这条链，横向滚轮第 85–86 行直接不理。
TAB_WHEEL_STEP = 180
# 第 145 轮：上面那句「原文把那 180 像素分摊在 24 帧里」不再只是备查 —— 现在照抄。
# 第 146 轮改口：这八个数是**照抄**了，但**标签条不用它** —— 原文的标签条压根不接这套
# （`tab_view.py` 没有 `wheelEvent`，原文 181 个模块里只有 code_editor / message_view 提到
# `Wheel`），滚轮在标签条上走的是 Qt 原生「一格换一格标签」（`_pix146c.json`）。这套数留着
# 给平滑滚动区（原文 welcome_page / agent_panel / syntax_rule_dialog 用的 SmoothScrollArea）。
# 数都在 `smooth_scroll.py`（site-packages 里那份原版源码，不是字节码）：
# 第 81 / 82 / 84 / 85 行 fps 60 / duration 400 / stepRatio 1.5 / acceleration 1；
# 第 157 行 stepsTotal = 60 * 400 / 1000 = 24 帧，第 168 行 `start(int(1000 / 60))` = 16 ms 一跳；
# 第 150 行 accerationRatio = min(0.5 秒内收到的格数 / 15, 1)，第 160 行先 `delta * 1.5`，
# 第 161–162 行 `delta += delta * acceleration * accerationRatio` —— 连着滚满 15 格，
# 一格能到 180 * 2 = 360 像素（头一格就已经带 1 / 15 那点加速 = 192）；
# 第 188–197 行是 LINEAR 那一档怎么分：m = 24 / 2，x = |24 - 还没走的帧 - m|，
# 每帧挪 `2 * delta / 24 * (m - x) / m`，24 帧加起来正好是 delta（头一帧和末一帧的位移最小）。
# 第 56–62 行挑引擎：宽 × 像素比过阈值、且开着动态引擎才走自适应那支，标签条 1017 宽，走定步这支。
TAB_WHEEL_FPS = 60
TAB_WHEEL_DURATION_MS = 400
TAB_WHEEL_STEPS = 24          # TAB_WHEEL_FPS * TAB_WHEEL_DURATION_MS // 1000
TAB_WHEEL_INTERVAL_MS = 16    # int(1000 / TAB_WHEEL_FPS)，原文第 168 行
TAB_WHEEL_ACCEL = 1
TAB_WHEEL_ACCEL_WINDOW_MS = 500
TAB_WHEEL_ACCEL_NOTCHES = 15
TAB_WHEEL_MAX_STEP = 360      # 180 * (1 + 1)，加速比拉满时的一格


def clamp_font_px(px):
    """Keep the editor font inside the original's 12–24 px range."""
    try:
        px = int(px)
    except (TypeError, ValueError):
        px = 14
    return max(FONT_MIN_PX, min(FONT_MAX_PX, px))


class TabFadeOverlay(QWidget):
    """长名最后 10 像素的淡出层 —— 标签栏的**兄弟**控件，压在标签栏那块上。

    为什么非得多一个控件（第 134 轮量出来的）：

    * 在 ``EditorTabBar.paintEvent`` 里 ``super()`` 之后再开一支 ``QPainter(self)`` 画上去，
      画笔 ``isActive()`` 是 ``True``、也不报错，但整窗口 ``grab()`` 里一个像素都不落
      （单独 ``grab()`` 标签栏那一张倒是落，所以第 133 轮没发现）。
    * 挂在标签栏身上的子控件也一样不落。
    * 同一个红块挂在**标签栏的父控件**里、压在标签栏上面，整窗口 ``grab()`` 里
      100 个像素全落（``_chk134t.py``）。

    所以淡出这一层就走兄弟层：跟标签栏同一个父控件、``raise_()`` 到它上面，
    只在那几块 10 像素上按 alpha 叠一层「透明 → 标签底色」的横向渐变，别处不画。
    ``WA_TransparentForMouseEvents`` 保证点标签还是点到标签栏上。
    """

    def __init__(self, host):
        parent = host.parentWidget()
        super(TabFadeOverlay, self).__init__(parent if parent is not None else host)
        self._host = host
        self._strips = ()
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAutoFillBackground(False)
        self.setFocusPolicy(Qt.NoFocus)
        self.hide()

    def strips(self):
        """现在要淡的那几块：[((x, y, w, h), 底色名), …]，给探针与门禁读。"""
        return [((rect.x(), rect.y(), rect.width(), rect.height()), colour.name())
                for rect, colour in self._strips]

    def set_strips(self, strips):
        """换一批淡出块；没变就什么都不做（免得来回重画）。"""
        strips = tuple(strips)
        if strips != self._strips:
            self._strips = strips
            self.update()
        if not strips or not self._host.isVisible():
            if self.isVisible():
                self.hide()
            return
        geometry = QRect(self._host.geometry())
        if self.geometry() != geometry:
            self.setGeometry(geometry)
        if not self.isVisible():
            self.show()
            self.raise_()

    def paintEvent(self, event):
        if not self._strips:
            return
        painter = QPainter(self)
        for rect, colour in self._strips:
            clear = QColor(colour)
            clear.setAlpha(0)
            right = rect.x() + rect.width()
            # 最左一列几乎不盖（原文那里还是字色），最右一列完全盖成底色
            # （原文那里已经全透明）。
            gradient = QLinearGradient(rect.x() - 0.5, 0.0, right - 0.5, 0.0)
            gradient.setColorAt(0.0, clear)
            gradient.setColorAt(1.0, colour)
            painter.fillRect(rect, QBrush(gradient))
        painter.end()


class EditorTabBar(QTabBar):
    """普通 QTabBar，但把标签宽度卡在原文的 64–240（第 131 轮）。

    原文每个标签是 tab_view.py 的 ``TabItem``，宽度不归它自己：``TabBar.insertTab``
    第 464 行不滚动时 ``setMinimumWidth(self.tabMinimumWidth())``（64，第 350 行），
    第 465 行一律 ``setMaximumWidth(self.tabMaximumWidth())``（240，第 349 行）。
    Qt 里那两条设的是「整个控件宽」，所以这里也卡整个标签宽。

    为什么不用样式表的 ``min-width`` / ``max-width``：样式表量的是内容盒，标签还带
    ``padding: 0px 14px`` 与 2 像素顶线，写 64 / 240 量出来是 94 / 270（第 131 轮实测），
    得倒着减 30 才对得上；再加上 Qt 默认的等分（见下），这样卡不住。

    另一处坑：标签一被压短、填不满整条栏时，Qt 默认会把它们等分撑满整条标签栏
    （实测 300 / 300 / 300），所以调用方必须 ``setExpanding(False)``（本文件第 2938 行）。

    第 132 轮补一条：64 是**下限**，不是定值。带上面的 14 像素留白与顶线，单字符标题在
    真窗口里量出 67（文字宽 + 留白本来就要这么多），仍算卡住；长名从 756 收到 240。
    另外照原文第 463 行那一支：标签栏一旦改成一滚动（``isScrollable()`` 为真），
    下限就直接是 240，等于每个标签都固定 240 —— 复刻照抄，不自行简化。
    """

    # 原文第 346 行 self._isScrollable = False：默认不滚动。复刻把这一个开关也照抄，
    # 于是下面第 463 行那一支（滚动时下限直接是 240）可以原样写出来，不用去猜 Qt 的 API
    # （QTabBar 并没有公开 isScrollable()，第 132 轮试过一次，AttributeError）。
    _isScrollable = False

    def __init__(self, parent=None):
        super(EditorTabBar, self).__init__(parent)
        # 原文第 369 行 self.setFixedHeight(46)：托盘是钉死的 46 高，不是让布局自己算
        # （第 135 轮补上；样式表里 36 的标签 + 上下各 5 的 margin 本来就正好 46，
        # 钉住之后换字体、换字号都不会把托盘撑高或压扁）。
        self.setFixedHeight(TAB_TRAY_HEIGHT)
        # 原文自己画标签文字（tab_view.py 第 298 行 _drawText）：字宽过框时第 313 行换成线性
        # 渐变笔，最后 10 像素淡出到透明，第 325 行 drawText 硬裁在框里 —— **没有省略号**。
        # Qt 默认是 ElideRight（右边打「…」），所以先关掉省略号；渐隐在 paintEvent 里补
        # （第 134 轮，见下面的 _fade_overflowing）。
        self.setElideMode(Qt.ElideNone)
        # 标签底色（常态 / 悬停 / 选中）由 EditorArea._tab_rule_style 顺手递过来：
        # 淡出要淡到「这个标签自己的底色」，只靠控件自己的 palette 猜不到。
        self._tab_colours = {}
        # 淡出那一层（标签栏的兄弟控件，第 134 轮）；_fading 防止同步时再进来。
        self._fade_overlay = None
        self._fading = False
        # 第 142 轮：标签条往左挪了多少像素（0 表示没挪，一切照旧）。
        self._strip_offset = 0
        # 第 145 轮：一步滚轮摊在 24 帧里走完（算式见 TAB_WHEEL_* 上方）。
        # `_wheel_stamps` 记最近 0.5 秒收到的几格（算加速比），`_wheel_steps` 是还没走完的队列，
        # `_wheel_exact` 记小数位置 —— 好让 24 帧加起来正好落在整像素上。
        self._wheel_stamps = deque()
        self._wheel_steps = deque()
        self._wheel_exact = 0.0
        self._wheel_timer = QTimer(self)
        self._wheel_timer.timeout.connect(self._wheel_tick)
        self.currentChanged.connect(self._on_current_changed)

    def _on_current_changed(self, _index):
        """换标签要把淡出层重新摆一次（选中的那块底色不一样）。"""
        self._sync_fade()

    def refresh_fade(self):
        """信号被挡住时，由调用方手动重摆一次淡出层（第 139 轮关标签走这条）。

        关标签那一段要先把 `currentChanged` 挡住、挑好格子再按原文的数目喊一声，
        挡住的这段时间里 Qt 不会替我们调 `_on_current_changed`，所以那几支「一声不响」
        的分支得自己补一次。
        """
        self._sync_fade()

    def select_index(self, index):
        """换到第 `index` 格；目标就是当前格时**一个动作都不做**（第 140 轮）。

        照原文 `tab_view.py` 第 521–530 行：那一支 `setCurrentIndex` 头一句是
        `if index == self._currentIndex: return`（第 523–524 行）—— 比的是它自己那个
        `_currentIndex`（第 538–539 行的 `currentIndex()` 就回它），跟 Qt 标签栏自己认的 index
        半点关系都没有。所以「目标 == 当前」时：不重画、不换页、不喊
        `currentChanged`（原文这一支本来也不喊，见第 139 轮）。

        回 True 表示真动了，回 False 表示早退。Qt 的 `setCurrentIndex` 自己也是这个
        脾气，两边最好别指望谁的宽容；复刻这边一律走这一支，读代码的人一眼看到
        「目标就是当前格 = 什么都不做」。
        """
        if index == self.currentIndex():
            return False
        self.setCurrentIndex(index)
        return True

    def _sync_fade(self):
        """摆一次淡出层（防重入：摆的过程里可能还会触发一次重画）。"""
        if self._fading:
            return
        self._fading = True
        try:
            self._clamp_offset()
            self._fade_overflowing()
        finally:
            self._fading = False

    def isScrollable(self):
        return self._isScrollable

    # ---- 第 142 轮：装不下之后，滚轮把标签条横着挪 ----
    def max_strip_offset(self):
        """装不下时最多能往左挪多少像素；装得下就是 0。"""
        right = 0
        for index in range(self.count()):
            rect = self.tabRect(index)
            right = max(right, rect.x() + rect.width())
        return max(0, right - self.width())

    def strip_offset(self):
        """标签条现在往左挪了多少像素（第 142 轮，0 就是没挪）。"""
        return self._strip_offset

    def set_strip_offset(self, offset):
        """把标签条挪到 offset 像素处，夹在 0 … max_strip_offset() 之间。

        回 True 表示真动了。挪回 0 时立刻让 Qt 自己重画，所以「挪出去再挪回来」
        跟没挪过是同一个像素。
        """
        limit = self.max_strip_offset()
        offset = max(0, min(int(offset), limit))
        self._wheel_exact = float(offset)
        return self._apply_strip_offset(offset)

    def _apply_strip_offset(self, offset):
        """真把 offset 写进去重画（第 145 轮从 set_strip_offset 里分出来给动画用）。"""
        if offset == self._strip_offset:
            return False
        self._strip_offset = offset
        self._sync_fade()
        self.update()
        return True

    def _clamp_offset(self):
        """格子数或栏宽变了以后，把 offset 收回 0 … max_strip_offset()。"""
        limit = self.max_strip_offset()
        if getattr(self, "_strip_offset", 0) > limit:
            self._strip_offset = limit
            self._wheel_exact = float(limit)
            self.update()

    def wheelEvent(self, event):
        """滚轮交回 Qt：**一格换一格标签**，标签条自己不横向挪（第 146 轮改回原文这样）。

        第 142 轮这里把滚轮吃掉、自己把条子往左挪；第 145 轮又把那 180 像素摊成 24 帧。
        第 146 轮回到原文核了一遍，两处都不成立：

        * 原文的标签条就是 qfluentwidgets 的 `TabBar`（`tab_view.py` 通篇没有 `wheelEvent`，
          也没有 `Wheel`）。原文 181 个模块里提到 `Wheel` 的只有 `code_editor`（7 处）与
          `message_view`（1 处），标签条上一个字都没有，也没有谁给它装事件过滤器
          （`_study/tmp60/_tab146b.py`、`_tab146c.py`）；「用滚动按钮」那面旗全库 0 处
          —— 那一步由 `TabBar.setScrollable` 转交给基类。
        * 于是原文收到滚轮走的就是 Qt 自己的 QTabBar：**一格滚轮换一格标签**，角度 120 /
          240 / 360 都只换一格（+120 退一格、−120 进一格，到头就停），格子的横向位置
          一个像素都不动、也没有任何动画（`_study/tmp60/_pix146c.json`）。

        所以这里什么也不拦，直接 `super().wheelEvent(event)`。下面那 24 帧的算式
        （`_wheel_notch / _wheel_push / _wheel_sub_delta / _wheel_tick`）留着不动 ——
        它属于 `smooth_scroll.py` 那套平滑滚动区（原文的 welcome_page / agent_panel /
        syntax_rule_dialog 用它），标签条不用它。
        """
        super(EditorTabBar, self).wheelEvent(event)

    # ---- 第 145 轮：一格滚轮不再一次到位，摊成 24 帧 ---- #
    def _wheel_notch(self, delta):
        """一格滚轮折成多少像素（照 `smooth_scroll.py` 第 144–165 行那一支）。"""
        now = QDateTime.currentMSecsSinceEpoch()
        self._wheel_stamps.append(now)
        while (self._wheel_stamps
               and now - self._wheel_stamps[0] > TAB_WHEEL_ACCEL_WINDOW_MS):
            self._wheel_stamps.popleft()
        ratio = min(len(self._wheel_stamps) / float(TAB_WHEEL_ACCEL_NOTCHES), 1.0)
        step = delta / 120.0 * TAB_WHEEL_STEP
        if TAB_WHEEL_ACCEL > 0:
            step += step * TAB_WHEEL_ACCEL * ratio
        return step

    def _wheel_push(self, step):
        """把这一步塞进队列，每 16 ms 走一帧（原文第 157–168 行）。"""
        self._wheel_steps.append([step, TAB_WHEEL_STEPS])
        self._wheel_timer.start(TAB_WHEEL_INTERVAL_MS)

    def _wheel_sub_delta(self, delta, steps_left):
        """LINEAR 那一档的分配：两头小、中间大，24 帧加起来正好是 delta（第 188–197 行）。"""
        middle = TAB_WHEEL_STEPS / 2.0
        x = abs(TAB_WHEEL_STEPS - steps_left - middle)
        return 2 * delta / TAB_WHEEL_STEPS * (middle - x) / middle

    def _wheel_tick(self):
        """定时器每跳一次：算出这一帧该挪多少，队列空了就停（原文第 169–183 行）。"""
        if not self._wheel_steps:
            self._wheel_timer.stop()
            return
        total = 0.0
        for item in self._wheel_steps:
            total += self._wheel_sub_delta(item[0], item[1])
            item[1] -= 1
        while self._wheel_steps and self._wheel_steps[0][1] <= 0:
            self._wheel_steps.popleft()
        limit = float(self.max_strip_offset())
        self._wheel_exact = max(0.0, min(self._wheel_exact + total, limit))
        self._apply_strip_offset(int(round(self._wheel_exact)))
        if not self._wheel_steps:
            self._wheel_timer.stop()

    def _shifted(self, event):
        """把鼠标位置换算回「没挪过」的坐标，好让 Qt 照旧找格子（第 142 轮）。"""
        if not self._strip_offset:
            return event
        position = event.pos()
        return QMouseEvent(event.type(),
                           QPointF(position.x() + self._strip_offset, position.y()),
                           QPointF(event.globalPos()), event.button(),
                           event.buttons(), event.modifiers())

    def mousePressEvent(self, event):
        super(EditorTabBar, self).mousePressEvent(self._shifted(event))

    def mouseReleaseEvent(self, event):
        super(EditorTabBar, self).mouseReleaseEvent(self._shifted(event))

    def mouseDoubleClickEvent(self, event):
        super(EditorTabBar, self).mouseDoubleClickEvent(self._shifted(event))

    def tabAt(self, position):
        """点在某处算哪一格：挪过之后先把位置加回去（第 142 轮）。"""
        if self._strip_offset:
            position = QPoint(position.x() + self._strip_offset, position.y())
        return super(EditorTabBar, self).tabAt(position)

    def _paint_strip(self):
        """把整条标签往左挪 ``_strip_offset`` 像素画一遍（第 142 轮）。

        只在挪过之后走这一支 —— offset 为 0 时仍然让 Qt 自己画（`super().paintEvent`），
        一个像素都不改，所以前面几轮钉住的像素数继续成立。

        画法跟 Qt 的 `QTabBar::paintEvent` 一样：先一道底（`PE_FrameTabBarBase`），
        再一格一格 `CE_TabBarTab`，只多了一步「每格的 rect 往左挪 offset」。
        """
        painter = QStylePainter(self)
        # 复刻的标签栏自己不上底色（样式表只写 QTabBar::tab），底色由托盘给；
        # 挪过之后右边会空出一条，就用同一个托盘色先铺满。
        tray = QColor(self._tab_colours.get("tray") or "")
        if not tray.isValid() or tray.alpha() == 0:
            tray = self.palette().color(self.backgroundRole())
        painter.fillRect(self.rect(), tray)
        base = QStyleOptionTabBarBase()
        base.initFrom(self)
        base.rect = self.rect()
        base.shape = self.shape()
        base.documentMode = self.documentMode()
        painter.drawPrimitive(QStyle.PE_FrameTabBarBase, base)
        for index in range(self.count()):
            rect = self.tabRect(index).translated(-self._strip_offset, 0)
            if rect.right() < 0 or rect.left() >= self.width():
                continue
            option = QStyleOptionTab()
            self.initStyleOption(option, index)
            option.rect = rect
            painter.drawControl(QStyle.CE_TabBarTab, option)

    def tray_metrics(self):
        """托盘、标签与留白那几个钉死的数（第 135 轮起，第 136 轮加 item_gap）。

        来源是 tab_view.py 第 369 / 94 / 390 / 397 / 400 / 350 / 349 行，见文件头上的常量。
        """
        return {"tray_height": TAB_TRAY_HEIGHT, "item_height": TAB_ITEM_HEIGHT,
                "item_margin": TAB_ITEM_MARGIN, "item_gap": TAB_ITEM_SPACING,
                "add_spacing": TAB_ADD_SPACING,
                "min_width": TAB_MIN_WIDTH, "max_width": TAB_MAX_WIDTH}

    # 原文 `_initLayout` 第 398–404 行里横排从左到右那四样（第 137 轮）：
    # addLayout(itemLayout)、addSpacing(3)、addLayout(widgetLayout)（里面是**左对齐**的
    # 加号按钮）、addStretch(1)。原文程序自己 `configure_tab_bar` 里
    # `setAddButtonVisible(False)`，加号不露，所以那 3 像素前后都没有东西可隔 ——
    # 它落在栏自己的底色上（复刻的栏底色本来就一路铺到右端），画与不画差 0 个像素。
    # 第 137 轮真窗口量过：真要把它画成间隔，栏会短 3 像素、右端那一竖条露出窗口底色，
    # 那不是原文的样子；所以复刻只把这 3 像素当数记下来（TAB_ADD_SPACING），不画。
    ADD_LAYOUT_ORDER = ("item_layout", "spacing", "add_button", "stretch")

    def add_layout_order(self):
        """原文 hBoxLayout 里从左到右那四样（第 137 轮，照 tab_view.py 第 398–404 行）。"""
        return list(self.ADD_LAYOUT_ORDER)

    def edge_margin(self, index):
        """这一格在栏的两头时，样式表在它外侧多占几像素（第 136 轮）。

        原文那 5 像素是 itemLayout 的留白，落在标签**外面**；复刻只能写成样式表的
        margin，会从标签里扣。所以量宽度时把它补回去，让「看得见的那块」仍然卡在
        64…240，跟原文 TabItem 的 setMinimumWidth / setMaximumWidth 一致。
        只有一个标签时它既 :first 又 :last，左右两头各 5，补 10。
        """
        count = self.count()
        if count <= 0:
            return 0
        if count == 1:
            return TAB_ITEM_MARGIN * 2
        return TAB_ITEM_MARGIN if index in (0, count - 1) else 0

    # -- 长名淡出（第 134 轮，照原文 _drawText） -----------------------------
    def set_tab_colours(self, normal=None, hover=None, selected=None, tray=None):
        """收下三种状态下的标签底色（QSS 里那三个 ``background``）与托盘底色。

        常态标签的 ``background`` 在原文那张表里是 ``transparent``（露出托盘的底），
        所以淡出要淡到**托盘**那个色，不然渐变会把字色淡成透明、等于没淡。
        """
        self._tab_colours = {"normal": normal, "hover": hover, "selected": selected,
                             "tray": tray}
        self.update()

    def _label_rect(self, index):
        """标签里能放字的那块：扣掉 QSS 的 14 像素左右留白与 2 像素顶线。"""
        rect = self.tabRect(index)
        return QRect(rect.x() + TAB_TEXT_PAD_X, rect.y() + TAB_TEXT_PAD_TOP,
                     max(0, rect.width() - TAB_TEXT_PAD_X * 2),
                     max(0, rect.height() - TAB_TEXT_PAD_TOP))

    def _text_band(self, index, label):
        """字占的那一条横带（样式表把字垂直居中）。

        只盖这条带：标签顶上是 6 像素圆角和 2 像素顶线，盖到就会把圆角抹方。
        """
        height = min(self.fontMetrics().height(), label.height())
        top = label.y() + max(0, (label.height() - height) // 2)
        return QRect(label.x(), top, label.width(), height)

    def _tab_background(self, index):
        """这个标签此刻的底色：选中的用选中色，鼠标压着的用悬停色，其余常态色。

        常态那格是 ``transparent``（标签自己没有底，露出托盘的底），这时用托盘色；
        三个都没有（还没套样式表）就退回控件自己的 palette。
        """
        colours = self._tab_colours or {}
        if index == self.currentIndex():
            chosen = colours.get("selected") or colours.get("normal")
        elif (self.underMouse()
              and self.tabAt(self.mapFromGlobal(QCursor.pos())) == index):
            chosen = colours.get("hover") or colours.get("normal")
        else:
            chosen = colours.get("normal")
        colour = QColor(chosen) if chosen else QColor()
        if colour.isValid() and colour.alpha() > 0:
            return colour
        tray = colours.get("tray")
        tray_colour = QColor(tray) if tray else QColor()
        if tray_colour.isValid() and tray_colour.alpha() > 0:
            return tray_colour
        return QColor(self.palette().color(self.backgroundRole()))

    def _fade_strips(self):
        """「字比框宽」的标签各自要淡的那一块：[(QRect, QColor), …]。

        原文第 313 行只在 ``tw > rw`` 时换笔，所以没超框的标签一块都不给 ——
        这就是「只有被截断的长标签那 10 像素变了」的来源。
        """
        strips = []
        if TAB_FADE_PX <= 0 or self.count() == 0:
            return strips
        metrics = self.fontMetrics()
        for index in range(self.count()):
            label = self._label_rect(index)
            if label.width() <= TAB_FADE_PX:
                continue
            if metrics.width(self.tabText(index)) <= label.width():
                continue                      # 原文第 313 行：tw > rw 才换笔
            right = label.x() + label.width()
            band = self._text_band(index, label)
            strips.append((QRect(right - TAB_FADE_PX, band.y(),
                                 TAB_FADE_PX, band.height()),
                           self._tab_background(index)))
        if getattr(self, "_strip_offset", 0) > 0:
            # 第 142 轮：滚轮把条子往左挪过之后，淡出块也跟着挪（它是标签栏的兄弟控件，
            # 按标签栏自己的坐标系摆，不跟着挪就会落在错的标签上）。
            strips = [(rect.translated(-self._strip_offset, 0), colour)
                      for rect, colour in strips]
        return strips

    def fade_overlay(self):
        """淡出那一层（没有就造一个，造不出来返回 None）。"""
        return self._ensure_fade_overlay()

    def _ensure_fade_overlay(self):
        if self._fade_overlay is None:
            if self.parentWidget() is None:
                return None
            self._fade_overlay = TabFadeOverlay(self)
        return self._fade_overlay

    def _fade_overflowing(self):
        """给「字比框宽」的标签在最后 10 像素上做淡出，其余标签一个像素都不碰。

        原文第 313–321 行是给**笔**换渐变：同一支笔从框左画到「框左 + 字宽」，
        ``(rw - 10) / tw`` 之前全不透明、到 ``rw / tw`` 变全透明，所以看得见的
        变化只有最后 10 像素。复刻的标签文字是样式表画的（QSS 的 ``color`` 直接
        给笔，代码拿不到），所以退一步：在同一段 10 像素上叠一层「透明 → 标签底色」
        的横向渐变。纯色底上，把字色按同样的曲线淡到底色，跟用渐变笔画字得到的
        像素是一样的；而这 10 像素以外的字，一个像素都不动（第 134 轮实测）。

        叠的这一层是 ``TabFadeOverlay``（标签栏的兄弟控件）：在标签栏自己身上画
        落不到整窗口的抓图上，原因见那个类的说明。
        """
        overlay = self._ensure_fade_overlay()
        if overlay is None:
            return
        overlay.set_strips(self._fade_strips())

    def paintEvent(self, event):
        """先让样式表把标签画完，再给过长的标签收尾（原文 :325 drawText 后收笔）。

        第 142 轮加一支：滚轮把条子横向挪过（`_strip_offset > 0`）时改由
        `_paint_strip` 画；没挪过仍然走 `super()`，一个像素都不改。
        """
        if getattr(self, "_strip_offset", 0) > 0:
            self._paint_strip()
        else:
            super(EditorTabBar, self).paintEvent(event)
        if not self._fading:
            self._sync_fade()

    def resizeEvent(self, event):
        super(EditorTabBar, self).resizeEvent(event)
        if not self._fading:
            self._sync_fade()

    def showEvent(self, event):
        super(EditorTabBar, self).showEvent(event)
        if not self._fading:
            self._sync_fade()

    def hideEvent(self, event):
        super(EditorTabBar, self).hideEvent(event)
        overlay = self._fade_overlay
        if overlay is not None:
            overlay.set_strips(())

    def setTabText(self, index, text):
        super(EditorTabBar, self).setTabText(index, text)
        if not self._fading:
            self._sync_fade()

    def tabSizeHint(self, index):
        size = super(EditorTabBar, self).tabSizeHint(index)
        # 原文第 463 行：w = tabMaximumWidth() if isScrollable() else tabMinimumWidth()
        floor = TAB_MAX_WIDTH if self.isScrollable() else TAB_MIN_WIDTH
        # 第 136 轮：卡片两头那格还带样式表的外留白（见 edge_margin），它落在标签外面，
        # 不能占掉 64 / 240 —— 卡完之后按它补回去，看得见的那块才对得上原文。
        size.setWidth(max(floor, min(size.width(), TAB_MAX_WIDTH)) + self.edge_margin(index))
        return size


# --------------------------------------------------------------------------- gutter
class LineNumberArea(QWidget):
    # 对应原文那条窄栏 app/ui/editor_parts/line_number_area.py：那个模块里的
    # LineNumberArea 只有 sizeHint 和一次回调，行号本身由编辑器画（见下面的
    # paint_line_numbers）。复刻沿用这个分工。
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_line_numbers(event)


# ------------------------------------------------------------------------ highlighter
class TpHighlighter(object):
    """Colour a block of text the way config/fanuc_highlight.json describes.

    对应原文 app/ui/highlighter.py:11 的 FanucHighlighter（initRules / updateTheme /
    highlightBlock / rehighlight_all）：颜色一样来自 config/fanuc_highlight.json，
    这里的分组名（comment / directive / attribute / string / number / keyword /
    position / register / sysvar / function）就是那份 JSON 的键。
    """

    def __init__(self, theme_dark=True, dim_comments=False):
        self.set_theme(theme_dark, dim_comments)

    def set_theme(self, dark, dim_comments=False):
        colors = theme.syntax_palette(dark)
        self.dim_comments = dim_comments

        def fmt(name, bold=False, underline=False):
            item = QTextCharFormat()
            color = colors.get(name, "#ffffff")
            if dim_comments and name == "comment" and dark:
                color = "#4b5147"
            if dim_comments and name == "comment" and not dark:
                color = "#9aa89a"
            item.setForeground(QBrush(QColor(color)))
            if bold:
                item.setFontWeight(QFont.Bold)
            if underline:
                item.setFontUnderline(True)
            return item

        self.comment = fmt("comment")
        self.directive = fmt("directive", bold=True)
        self.attribute = fmt("attribute")
        self.string = fmt("string")
        self.number = fmt("number")
        self.keyword = fmt("keyword", bold=True)
        self.position = fmt("position")
        self.register = fmt("register")
        self.sysvar = fmt("sysvar")
        self.function = fmt("function", bold=True)

    def highlight(self, text):
        """Return [(start, length, format)] for one line (offsets into the line)."""
        spans = []
        if not text:
            return spans

        for match in PATTERNS["number"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.number))
        for match in PATTERNS["register"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.register))
        for match in PATTERNS["position"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.position))
        for match in PATTERNS["flow"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.keyword))
        for match in PATTERNS["sysvar"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.sysvar))
        for match in PATTERNS["string"].finditer(text):
            spans.append((match.start(), match.end() - match.start(), self.string))

        stripped = text.lstrip()
        offset = len(text) - len(stripped)
        directive = PATTERNS["directive"].match(stripped)
        if directive:
            # 只给 `/PROG`、`/ATTR` 这几个字上色。原来这里是整行染色，会把同一行里
            # 的数字、寄存器、位置全盖成指令色（span 是按顺序 setFormat 的，后写的赢）。
            spans.append((offset + directive.start(),
                          directive.end() - directive.start(), self.directive))
        if PATTERNS["attribute"].match(stripped):
            # 只给属性名上色。原版的 OWNER 是青色、后面 `= MNEDITOR;` 是白的；
            # 这里原来整行染色，整行都会跟着变青。
            attribute = PATTERNS["attribute"].match(stripped)
            name = attribute.group(1) if attribute.groups() else attribute.group(0)
            start = attribute.start(1) if attribute.groups() else 0
            spans.append((offset + start, len(name), self.attribute))

        # CALL / RUN program name is shown like a function name
        call = re.search(r"\b(CALL|RUN)\s+([A-Za-z_][\w]*)", text, re.IGNORECASE)
        if call:
            spans.append((call.start(2), len(call.group(2)), self.function))

        comment = PATTERNS["comment"].search(text)
        if comment:
            spans.append((comment.start(), len(text) - comment.start(), self.comment))
        return spans


class FanucSyntaxHighlighter(QSyntaxHighlighter):
    """把 TpHighlighter 的规则挂到 QPlainTextEdit 的 document 上。

    第 198 轮：复刻原来只有一个 TpHighlighter 规则类，**没有任何地方调用它的
    `highlight()`**——文件画出来是纯白一片，跟原版差得远。QSyntaxHighlighter 会在
    每次重绘时对每个 block 调 `highlightBlock`，这里把规则算出来的 span 直接
    `setFormat`，高亮才真的落到画面上。
    """

    def __init__(self, document, rules):
        super(FanucSyntaxHighlighter, self).__init__(document)
        self.rules = rules

    def set_rules(self, rules):
        self.rules = rules
        self.rehighlight()

    def highlightBlock(self, text):
        if not self.rules:
            return
        for start, length, fmt in self.rules.highlight(text):
            if length > 0 and start >= 0:
                self.setFormat(start, length, fmt)


# ------------------------------------------------------------------------ find bar
# 对应原文 app/ui/components/find_replace_bar.py 的 FindReplaceBar（查找框、替换框、
# 上一个 / 下一个 / 替换 / 全部替换 / 区分大小写 / 关闭、命中计数），
# 查找与替换的规则在 app/ui/editor_parts/mixins/search_mixin.py:11 的 SearchMixin
# （findNext / findPrev / _find / replace / replaceAll）。差别：原文还有
# highlightAllMatches（把全部命中一起点亮），复刻只跳转不高亮，见 COVERAGE.md「部分」。
class FindBar(QFrame):
    closed = pyqtSignal()
    search_next = pyqtSignal(str, bool, bool)      # text, forward, case
    search_highlight = pyqtSignal(str, bool)       # text, case（原文 textChanged）
    replace_one = pyqtSignal(str, str, bool, bool)
    replace_all = pyqtSignal(str, str, bool, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("FindBar")
        self.setFrameShape(QFrame.NoFrame)
        find_row = QHBoxLayout()
        find_row.setContentsMargins(8, 4, 8, 2)
        find_row.setSpacing(6)
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("查找")
        self.find_edit.setMinimumWidth(200)
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("替换为")
        self.replace_edit.setMinimumWidth(200)
        self.btn_prev = QPushButton("上一个")
        self.btn_next = QPushButton("下一个")
        self.btn_replace = QPushButton("替换")
        self.btn_replace_all = QPushButton("全部替换")
        self.btn_case = QPushButton("Aa")
        self.btn_case.setCheckable(True)
        self.btn_case.setToolTip("区分大小写")
        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("IconButton")
        self.count_label = QLabel("0/0")
        self.count_label.setObjectName("Dim")
        # 复刻新增（第 67 轮）：查找串/替换串写错时的提示位，平时藏着不占地方
        self.hint_label = QLabel("")
        self.hint_label.setObjectName("Warn")
        self.hint_label.setVisible(False)
        for widget in (self.find_edit, self.btn_prev, self.btn_next, self.count_label,
                       self.btn_case, self.hint_label):
            find_row.addWidget(widget)
        find_row.addStretch(1)
        find_row.addWidget(self.btn_close)

        replace_row = QHBoxLayout()
        replace_row.setContentsMargins(8, 0, 8, 4)
        replace_row.setSpacing(6)
        replace_row.addWidget(self.btn_replace)
        replace_row.addWidget(self.btn_replace_all)
        replace_row.addWidget(self.replace_edit)
        replace_row.addStretch(1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addLayout(find_row)
        outer.addLayout(replace_row)

        self.btn_next.clicked.connect(self._next)
        self.btn_prev.clicked.connect(self._prev)
        self.btn_close.clicked.connect(self._hide)
        self.btn_case.toggled.connect(lambda _: self._next())
        self.find_edit.returnPressed.connect(self._next)
        self.replace_edit.returnPressed.connect(self._replace)
        self.btn_replace.clicked.connect(self._replace)
        self.btn_replace_all.clicked.connect(self._replace_all)
        self.find_edit.textChanged.connect(lambda _: self.search_highlight.emit(
            self.find_edit.text(), self.btn_case.isChecked()))

    def _next(self):
        self.search_next.emit(self.find_edit.text(), True, self.btn_case.isChecked())

    def _prev(self):
        self.search_next.emit(self.find_edit.text(), False, self.btn_case.isChecked())

    def _replace(self):
        self.replace_one.emit(self.find_edit.text(), self.replace_edit.text(),
                              False, self.btn_case.isChecked())

    def _replace_all(self):
        self.replace_all.emit(self.find_edit.text(), self.replace_edit.text(),
                              True, self.btn_case.isChecked())

    def _hide(self):
        self.setVisible(False)
        self.closed.emit()

    def setPatternError(self, message):
        """查找串有问题时在条子上说一句（原程序 FindReplaceBar.setPatternError）。

        复刻把查找串和替换串的报错放在同一个小标签上，两处共用一条位置。
        """
        self.hint_label.setText(message or "")
        self.hint_label.setVisible(bool(message))

    def setReplacementError(self, message):
        """替换串有问题时在条子上说一句（原程序 FindReplaceBar.setReplacementError）。"""
        self.hint_label.setText(message or "")
        self.hint_label.setVisible(bool(message))

    def open_with(self, text):
        self.setPatternError("")
        if text:
            self.find_edit.setText(text)
        self.setVisible(True)
        self.find_edit.setFocus()
        self.find_edit.selectAll()


# --------------------------------------------------------------------- code editor
def _display_indent(text):
    """给 /MN 段里的正文行补上 LS 显示本来就有的两个空格底座。

    `lsfile.to_display`（第 62 行）本来就把每条命令写成「两个空格 + 命令」；原文
    `core/formatter.py` 的 `format()` 只算层级（第 0 层不加），两件事要叠起来才和原文
    显示一致。所以格式化完再补这一层，`/MN`、`/POS`、`/END` 与空行不补。
    """
    out = []
    inside = False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped == "/MN":
            inside = True
            out.append(line)
            continue
        if inside and stripped in ("/POS", "/END"):
            inside = False
            out.append(line)
            continue
        if inside and stripped:
            out.append("  " + line)
            continue
        out.append(line)
    return "\n".join(out)


class CodeEditor(QPlainTextEdit):
    problems_changed = pyqtSignal(list)
    cursor_moved = pyqtSignal(int, int)
    modified_changed = pyqtSignal()
    # 原文 syntax_mixin.py 自己发两个信号：文本一变先发 syntaxValidationPending，
    # 校验完再发 syntaxDiagnosticsChanged，载荷是 {'summary': …, 'diagnostics': …}。
    syntaxValidationPending = pyqtSignal()
    syntaxDiagnosticsChanged = pyqtSignal(object)
    # 复刻新增：右键菜单里「在监控面板中打开 X」和两条「查找引用」往外交给主窗
    open_monitor_token_requested = pyqtSignal(str)
    reference_requested = pyqtSignal(str, str)       # label, "file" / "all"
    # 复刻新增：转至定义——一条给主窗去开程序，一条去弹原文那种 InfoBar
    program_navigation_requested = pyqtSignal(str, str)
    navigation_message = pyqtSignal(str, str)
    # 复刻新增：Alt+Left / Alt+Right 交给编辑区去走导航历史（原文 code_editor.py:697）
    navigation_history_requested = pyqtSignal(str)
    nav_target = None        # 当前高亮的跳转目标，None 表示没有

    def __init__(self, dark=True, font_px=16, show_numbers=True, parent=None):
        super().__init__(parent)
        self.dark = dark
        self.font_px = font_px
        self.show_numbers = show_numbers
        # 背景图片：原程序 Editor/BackgroundImage、BackgroundOpacity、
        # BackgroundFit、BackgroundOverlay 四张卡各管一项（# 复刻新增的绘制）
        self.background_image = None
        self.background_opacity = 20
        self.background_fit = "cover"
        self.background_overlay = False
        # 行修改标记（原程序 Editor/ChangeMarkers）：和上次打开/保存的内容不同的行
        self.dim_comments = False
        self.change_markers = True
        self.baseline = ()
        # 第 66 轮：底稿的原文、这次打开时的那一份，以及算出来的四态
        self.baseline_text = ""
        self.session_origin = None
        self.change_states = {}
        self.changed_lines = frozenset()
        self.deleted_lines = frozenset()
        self.folded = False
        # 复刻新增：跳转时被 ensure_block_visible 展开过的段，不再自动折回去
        self.unfolded = set()
        # 复刻新增：行闪烁的四个状态（原程序 edit_action_mixin.py 的
        # flash_selections / _flash_timer / _flash_count / _flash_cursor / _flash_severity）
        self.flash_selections = []
        self._flash_timer = None
        self._flash_count = 0
        self._flash_cursor = None
        self._flash_severity = "normal"
        self.highlighter_rules = TpHighlighter(dark)
        # 第 198 轮：规则要挂到 document 上才会被调用（见 FanucSyntaxHighlighter）
        self.syntax_highlighter = FanucSyntaxHighlighter(self.document(),
                                                         self.highlighter_rules)
        self.problems = []
        # 第 68 轮：块配对（原文 block_match_mixin.py:9 initBlockMatch 建的三张表 + 属性）
        self.block_match_selections = []
        # 第 67 轮：查找（原文 search_mixin.py 的三个属性，外加条子本身）
        self.findBar = None                 # 原文 initSearch 里 new 出来，复刻由编辑区挂上
        self.find_selections = []           # 全部命中项的底色
        self._find_progress = 0             # 连着按「下一个」的进度，光标一动就清
        self._selecting_find_match = False  # 正在替用户选命中，别当成手动移光标
        self.replace_message = ""           # 「全部替换」要说给用户的那句话（原文的 InfoBar）
        # 缩进参考线（原文 indent_guide_mixin.py 的 initIndentGuide，第 69 轮重写）
        self.initIndentGuide()
        # 语法校验（原文 syntax_mixin.py 的 initSyntax，第 70 轮）：校验器、防抖计时器、
        # 三个状态表和 textChanged 的接线都在它里面建
        self.initSyntax()
        # 第 92 轮：行尾自动注释与用户报警提示（原文 auto_comment_mixin.py 的
        # initAutoComment / user_alarm_mixin.py 的 initUserAlarmHints）
        self.initAutoComment()
        self.initUserAlarmHints()

        self.setFrameShape(QFrame.NoFrame)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setTabStopDistance(QFontMetrics(theme.editor_font(font_px)).width(" ") * 4)
        self.line_number_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_gutter_width)
        self.updateRequest.connect(self._update_gutter)
        # 块配对（原文 block_match_mixin.py:11 在 initBlockMatch 里连 cursorPositionChanged）。
        # 它的连接在这里、比 _on_cursor 早，所以光标一动先算配对再重画底色。
        self.initBlockMatch()
        self.cursorPositionChanged.connect(self._on_cursor)
        self.textChanged.connect(self._on_text_changed)
        self.apply_style()
        self._update_gutter_width()

        self.completer = None
        self._build_completer()
        # 第 90 轮：snippet 占位符的三项状态（原文 completion_mixin.py:191
        # initCompleter 末尾建的 snippet_mode / snippet_placeholders /
        # current_snippet_index）。占位符列表里装的是已经选好范围的 QTextCursor，
        # 插入补全时才填 —— 原文 nextSnippetPlaceholder 只调 setTextCursor 就是证据。
        self.snippet_mode = False
        self.snippet_placeholders = []
        self.current_snippet_index = -1

        # 右键菜单（原程序 edit_action_mixin.py 用 CustomContextMenu 自己弹）
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        # 转至定义：光标所在位置的跳转目标（原程序 navigation_mixin.py）
        self.nav_target = None
        self.viewport().setMouseTracking(True)
        # 导航历史：编辑区会挂一个回调上来，跳成功时把「从哪来的」记一笔
        self.navigation_note = None

    # -- appearance -------------------------------------------------------
    def apply_style(self):
        colors = theme.palette(self.dark)
        # 有背景图时底色改由 paintEvent 自己铺，样式表让开，否则图会被底色盖住
        base = "transparent" if self.background_image is not None else colors["editor_bg"]
        font = theme.editor_font(self.font_px)
        self.setFont(font)
        self.setTabStopDistance(QFontMetrics(font).width(" ") * 4)
        # 字号写进这条样式：全窗 QWidget { font-size: 9pt } 会盖掉 setFont，
        # 不写的话编辑区会落到界面的 9 磅字上，笔画变粗、行距变紧。
        self.setStyleSheet(
            "QPlainTextEdit { background-color: %s; color: %s; border: none;"
            " selection-background-color: %s; padding: 4px 0px;"
            " font-family: Consolas; font-size: %dpx; font-weight: 400; }"
            % (base, colors["editor_text"], colors["editor_selection"],
               self.font_px))
        self.setFont(font)
        self.document().setDefaultFont(font)
        self.highlighter_rules.set_theme(self.dark)
        self._rehighlight()
        # 第 203 轮：主题变了，补全弹窗的底色/字色也要跟着变。原来
        # _apply_completer_style 只在建补全器时调一次，切主题后弹窗还留着旧配色
        # （深色编辑器里弹出一个浅色选择框就是这么来的）。
        if getattr(self, "completer", None) is not None:
            self._apply_completer_style()
        self.line_number_area.update()
        self._update_gutter_width()
        self._refresh_extra_selections()
        self.viewport().update()

    def set_font_px(self, px):
        self.font_px = clamp_font_px(px)          # config.py: FontSize 12..24
        self.apply_style()

    def set_dim_comments(self, dim):
        self.dim_comments = bool(dim)
        self.highlighter_rules.set_theme(self.dark, dim)
        self._rehighlight()
        self.viewport().update()

    def _rehighlight(self):
        """颜色变了要让整篇按新配色重算一遍（第 198 轮：高亮真挂上以后才有意义）。"""
        highlighter = getattr(self, "syntax_highlighter", None)
        if highlighter is not None:
            highlighter.rehighlight()

    def set_show_numbers(self, show):
        self.show_numbers = show
        self._update_gutter_width()
        self.line_number_area.setVisible(show)

    def _fold_regions(self):
        """把能折叠的几段按原文 fold_regions 的形状列出来（# 复刻新增）。

        原程序 folding_mixin.py 里每段是 {'start': 行号, 'end': 行号}：第 52 轮读到的
        ensureBlockVisible（第 195 行）就是拿 start/end 判断「这一行在不在段里」，
        再把 'collapsed' 置 False。复刻只有两段：/MN 之前的头部，和 /POS 这一行。
        """
        regions = {}
        start = None
        for index, block in enumerate(self._all_blocks()):
            line = block.text()
            marker = ""
            for token in ("/PROG", "/ATTR", "/APPL", "/MN", "/POS", "/END"):
                if token in line:
                    marker = token
                    break
            if marker == "/PROG":
                start = index
            elif marker == "/MN" and start is not None:
                regions["header"] = {"start": start, "end": index - 1}
                start = None
            elif marker == "/POS":
                regions["pos"] = {"start": index, "end": index}
        return regions

    def set_fold_header(self, on):
        """打开时折叠非代码段（# 复刻新增的近似实现）。

        原程序 collapse 的是 ATTR、APPL、POS 这些非代码段；QPlainTextEdit 没有真正的
        折叠，这里把 /MN 之前的头部和 /POS 这一行藏起来，开关关掉就全部放回来。
        跳转时被 ensure_block_visible 展开过的那段不再折回去（原文是把那段标成
        没折叠，要重新折一次才收）。
        """
        self.folded = bool(on)
        hidden = set()
        for name, region in self._fold_regions().items():
            if name in self.unfolded:
                continue
            for index in range(region["start"], region["end"] + 1):
                hidden.add(index)
        for index, block in enumerate(self._all_blocks()):
            block.setVisible(not (self.folded and index in hidden))
            self.document().markContentsDirty(block.position(), block.length())
        self._update_gutter_width()
        self.viewport().update()
        self.line_number_area.update()

    def ensure_block_visible(self, block_number):
        """把挡住这一行的折叠段展开（原程序 folding_mixin.py:195）。

        原文常量池是 None / False / 'collapsed' / 'start' / 'end' / 'marker' / True，
        名字表是 fold_regions / values / fold_collapsed_markers / discard /
        refreshCodeFolding；所以它做的是：找到包含这一行、且还折叠着的段，
        把那段的 collapsed 置 False、把折叠标记 discard 掉，最后刷新一次折叠显示。
        复刻没有折叠标记那种小控件，只保留「把这一段放出来」这一件事。
        """
        changed = False
        for name, region in self._fold_regions().items():
            if not self.folded or name in self.unfolded:
                continue
            if region["start"] <= block_number <= region["end"]:
                self.unfolded.add(name)
                changed = True
        if changed:
            self.set_fold_header(self.folded)     # 原文 refreshCodeFolding
        return changed

    # -- 当前行闪烁（# 复刻新增）-------------------------------------------
    # 原文是四层：flashCurrentLine:278 → _startLineFlash:293 → _doFlashStep:311
    # → _getFlashColor:338。秒数和步数都取自原文常量池，不是猜的。

    def flash_current_line(self, severity="normal"):
        """闪烁当前行（edit_action_mixin.py:278，原文只有取光标再转下去两行）。"""
        self._start_line_flash(self.textCursor(), severity)

    def flash_line(self, line_num, severity="normal"):
        """闪烁指定行（edit_action_mixin.py:282，行号从 0 数）。"""
        if not isinstance(line_num, int):
            return
        block = self.document().findBlockByNumber(line_num)
        if not block.isValid():
            return
        self._start_line_flash(QTextCursor(block), severity)

    def _start_line_flash(self, cursor, severity="normal"):
        """edit_action_mixin.py:293 —— 清空旧状态、记下光标、200 ms 一跳。"""
        self.flash_selections = []
        self._flash_count = 0
        self._flash_cursor = QTextCursor(cursor)
        self._flash_cursor.clearSelection()
        self._flash_severity = severity
        if self._flash_timer is not None:
            try:
                self._flash_timer.stop()
                self._flash_timer.timeout.disconnect()
            except TypeError:           # 原文也是这样吞掉「压根没连过」的错
                pass
        self._flash_timer = QTimer(self)
        self._flash_timer.timeout.connect(self._do_flash_step)
        self._flash_timer.start(FLASH_INTERVAL_MS)

    def _do_flash_step(self):
        """edit_action_mixin.py:311 —— 亮一步、暗一步，第 6 步收干净。"""
        if self._flash_count >= FLASH_STEPS:
            self._flash_timer.stop()
            self.clear_flash_highlights()
            return
        is_on = self._flash_count % 2 == 0
        self.flash_selections = []
        if is_on and self._flash_cursor is not None and not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            selection.cursor = QTextCursor(self._flash_cursor)
            selection.format.setBackground(self._get_flash_color(self._flash_severity))
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            self.flash_selections.append(selection)
        self._refresh_extra_selections()        # 原文这里调 highlightCurrentLine()
        self._flash_count += 1

    def clear_flash_highlights(self):
        """把闪烁留下的整行底色撤掉（原文 clearFlashHighlights）。"""
        self.flash_selections = []
        self._flash_cursor = None
        self._refresh_extra_selections()

    def _get_flash_color(self, severity="normal"):
        """edit_action_mixin.py:338 —— 错误/普通 × 深色/浅色，四个 QColor。

        原文常量池是 [None, 'error', 255, 0, 65, 40, 215, 60, 100]，名字表只有
        isDarkTheme 与 QColor，四次构造都是三参数：QColor(0, 0, 65)、QColor(0, 0, 40)、
        QColor(215, 0, 60)、QColor(215, 0, 100)，顺序是「错误分支的深色、浅色，
        再普通分支的深色、浅色」。这两组值照原文写死，没有另配色。
        """
        if severity == "error":
            return QColor(0, 0, 65) if self.dark else QColor(0, 0, 40)
        return QColor(215, 0, 60) if self.dark else QColor(215, 0, 100)

    # -- changed lines (# 复刻新增) ----------------------------------------

    def set_change_markers(self, on):
        """开关「显示行修改标记」（原程序 Editor/ChangeMarkers）。"""
        self.change_markers = bool(on)
        self._recount_changed()
        self.line_number_area.update()

    def set_line_change_states(self, states):
        """直接塞一份状态进来（原程序 LineNumberMixin.setLineChangeStates 的同一件事）。"""
        self.change_states = dict(states or {})
        self.changed_lines = frozenset(self.change_states)
        self.deleted_lines = frozenset(
            index for index, state in self.change_states.items()
            if state.endswith("_deleted"))
        self.line_number_area.update()

    @staticmethod
    def line_change_marker_colour(state, dark):
        """四种状态各自的颜色（原程序 _lineChangeMarkerColor 的四个色值，第 66 轮读出）。"""
        if state in (progdiff.STATE_MODIFIED, progdiff.STATE_MODIFIED_DELETED):
            return "#FFD24A" if dark else "#D99A00"
        if state in (progdiff.STATE_UPLOADED, progdiff.STATE_UPLOADED_DELETED):
            return "#3FB950" if dark else "#2E8B57"
        return ""

    def set_baseline(self):
        """把现在的内容记成底稿；之后和它对不上的行就算改动过。

        原程序比的是「机器人上的那一份」，复刻比的是「上次打开或保存的那一份」，
        所以标记的含意是「和磁盘上的不同」，其余手感一致。
        """
        self.baseline = tuple(block.text() for block in self._all_blocks())
        # 第 66 轮：底稿原文留给 progdiff.compute_line_change_states，跟它一起记下
        # 「这次打开时的那一份」——按原程序的分工，和底稿不同的算待上传，和打开时
        # 不同但和底稿一致的算已经传上去。
        self.baseline_text = self.toPlainText()
        self.session_origin = self.baseline_text
        self._recount_changed()
        self.line_number_area.update()

    def mark_uploaded(self):
        """上传成功：底稿改成现在这份，这次打开时的原文不动。

        和底稿不同的行是黄（还没传），和打开时不同但已经和底稿一致的行是绿
        （传上去了）。只推进底稿，黄条才会留成绿条。
        """
        self.baseline = tuple(block.text() for block in self._all_blocks())
        self.baseline_text = self.toPlainText()
        self._recount_changed()
        self.line_number_area.update()

    def _all_blocks(self):
        block = self.document().begin()
        while block.isValid():
            yield block
            block = block.next()

    def _recount_changed(self):
        """重算行修改标记的四个状态（第 66 轮改成走 progdiff 那套）。"""
        if not self.change_markers:
            self.change_states = {}
            self.changed_lines = frozenset()
            self.deleted_lines = frozenset()
            return
        states = progdiff.compute_line_change_states(
            self.session_origin, self.baseline_text or None, self.toPlainText())
        self.change_states = states
        self.changed_lines = frozenset(states)
        self.deleted_lines = frozenset(
            index for index, state in states.items() if state.endswith("_deleted"))

    # -- background picture (# 复刻新增) -----------------------------------
    def set_background(self, path="", opacity=None, fit=None, overlay=None):
        """换编辑器背景（原程序 BackgroundImage / Opacity / Fit / Overlay 四张卡）。

        路径为空或读不出来就不画图；换过之后要重刷样式，因为有没有图会改变底色怎么铺。
        """
        if opacity is not None:
            try:
                self.background_opacity = max(0, min(100, int(opacity)))
            except (TypeError, ValueError):
                self.background_opacity = 20
        if fit is not None:
            self.background_fit = fit if fit in BG_FITS else "cover"
        if overlay is not None:
            self.background_overlay = bool(overlay)
        image = None
        if path and os.path.isfile(path):
            image = QImage(path)
            if image.isNull():
                image = None
        self.background_image = image
        self.apply_style()

    def _paint_background(self, painter):
        """把背景图铺在文字底下，再按需压一层主题遮罩。

        对应原文背景混入类 app/ui/editor_parts/mixins/background_mixin.py:12 的
        BackgroundMixin（_loadBackgroundSourcePixmap / _scaledBackgroundPixmap /
        _drawBackgroundPixmap / _paintEditorBackground，会跟着换图、换拉伸方式、
        换主题重画）：拉伸方式 cover / contain / stretch / center / tile 与不透明度、
        遮罩开关都来自设置项。
        """
        colors = theme.palette(self.dark)
        area = self.viewport().rect()
        painter.fillRect(area, QColor(colors["editor_bg"]))
        image = self.background_image
        if image is None:
            return
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.setOpacity(max(0, min(100, int(self.background_opacity))) / 100.0)
        fit = self.background_fit
        if fit == "stretch":
            painter.drawImage(area, image)
        elif fit == "center":
            painter.drawImage(area.center().x() - image.width() // 2,
                              area.center().y() - image.height() // 2, image)
        elif fit == "tile":
            painter.drawTiledPixmap(area, QPixmap.fromImage(image))
        else:
            keep = (Qt.KeepAspectRatioByExpanding if fit == "cover"
                    else Qt.KeepAspectRatio)
            scaled = image.scaled(area.size(), keep, Qt.SmoothTransformation)
            if fit == "cover":
                # 放大到铺满后，多出来的部分从中间裁掉
                left = max(0, (scaled.width() - area.width()) // 2)
                top = max(0, (scaled.height() - area.height()) // 2)
                painter.drawImage(area, scaled,
                                  QRect(left, top, area.width(), area.height()))
            else:
                painter.drawImage(area.center().x() - scaled.width() // 2,
                                  area.center().y() - scaled.height() // 2, scaled)
        painter.setOpacity(1.0)
        if self.background_overlay:
            veil = QColor(colors["editor_bg"])
            veil.setAlpha(BG_OVERLAY_ALPHA)
            painter.fillRect(area, veil)

    def line_number_area_width(self):
        if not self.show_numbers:
            return 0
        digits = max(3, len(str(max(1, self.blockCount()))))
        return 14 + QFontMetrics(theme.editor_font(self.font_px)).width("9" * digits)

    def _update_gutter_width(self):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_gutter(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(),
                                         rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_gutter_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        box = self.contentsRect()
        self.line_number_area.setGeometry(
            QRect(box.left(), box.top(), self.line_number_area_width(), box.height()))

    def paint_line_numbers(self, event):
        # 行号、改动行短竖条、问题竖条都画在这条窄栏里——对应原文行号混入类
        # app/ui/editor_parts/mixins/line_number_mixin.py:7 的 LineNumberMixin
        # （lineNumberAreaWidth / updateLineNumberAreaWidth / updateLineNumberArea /
        # setLineChangeStates / lineNumberAreaPaintEvent）。按行状态分两种足迹色：
        # 还没上传是黄，上传成功是绿（_lineChangeMarkerColor）。
        colors = theme.palette(self.dark)
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor(colors["editor_bg"]))
        painter.setFont(theme.editor_font(self.font_px))
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())
        current = self.textCursor().blockNumber()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(QColor(colors["gutter_active"] if number == current
                                      else colors["gutter"]))
                painter.drawText(0, top, self.line_number_area.width() - 8,
                                 self.fontMetrics().height(), Qt.AlignRight, str(number + 1))
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            number += 1
        # problems shown as marks in the gutter
        for problem in self.problems:
            if problem.line - 1 < self.blockCount() and problem.line - 1 == current:
                continue
        # 改动过的行：靠最左边一条短竖条（# 复刻新增，原程序 Editor/ChangeMarkers）
        # 第 66 轮：状态改成 progdiff 算出来的四种——黄色是和底稿不同（还没传上去）、
        # 绿色是和打开时不同但和底稿一致（已经传上去了）。四个色值照原文
        # LineNumberMixin._lineChangeMarkerColor 的常量：#FFD24A / #D99A00、
        # #3FB950 / #2E8B57；被删掉的位置画一条窄线（原文的删法窄多少没在常量里）。
        if self.change_states:
            marks = (
                (progdiff.STATE_MODIFIED, 3),
                (progdiff.STATE_UPLOADED, 3),
                (progdiff.STATE_MODIFIED_DELETED, 1),
                (progdiff.STATE_UPLOADED_DELETED, 1),
            )
            painter.setPen(Qt.NoPen)
            for state, width in marks:
                indexes = [index for index, value in self.change_states.items()
                           if value == state]
                if not indexes:
                    continue
                painter.setBrush(QColor(self.line_change_marker_colour(state, self.dark)))
                for index in indexes:
                    block = self.document().findBlockByNumber(index)
                    if not block.isValid() or not block.isVisible():
                        continue
                    y = int(self.blockBoundingGeometry(block)
                            .translated(self.contentOffset()).top())
                    if y < event.rect().top() - 20 or y > event.rect().bottom():
                        continue
                    painter.drawRect(0, y + 3, width, self.fontMetrics().height() - 6)
            painter.setBrush(Qt.NoBrush)
        painter.setPen(QColor(colors["error"]))
        for problem in self.problems:
            block = self.document().findBlockByNumber(problem.line - 1)
            if not block.isValid():
                continue
            y = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
            if y < event.rect().top() - 20 or y > event.rect().bottom():
                continue
            color = (colors["error"]
                     if problem.level == asbnmodels.PANEL_ERROR
                     else colors["warn"])
            painter.fillRect(3, y + 3, 3, self.fontMetrics().height() - 6, QColor(color))

    # -- indent guides ----------------------------------------------------
    # 对应原文 app/ui/editor_parts/mixins/indent_guide_mixin.py（第 69 轮照 .pyc 重写）：
    # 原文那个混入类一共 11 个代码对象——模块、类体、再加上九个方法，读的时候零警告。
    # 九个方法 initIndentGuide / resetSectionLines / _scan_sections / _calculateIndentLevel /
    # _calculateActiveLevel / _calculateActiveRange / updateActiveIndentGuide /
    # paintIndentGuides / _draw_continuous_line 在这里同名同参数各有一份。
    # 四个类属性的值是从类体常量池里读出来的整数：QColor(64, 64, 64) 与 QColor(220, 220, 220)
    # 两档线色、INDENT_OFFSET_X = 4、INDENT_PEN_WIDTH = 2；_draw_continuous_line 那句
    # x 拿 contentOffset().x() + 层数 × indent_width × 字宽 + INDENT_OFFSET_X 算出来，
    # 也是常量池和名字表串出来的。原文按 qfluentwidgets 的 isDarkTheme() 挑深浅两色，
    # 复刻用自己那个 dark 标记，效果一样。
    INDENT_GUIDE_COLOR_DARK = QColor(64, 64, 64)
    INDENT_GUIDE_COLOR_LIGHT = QColor(220, 220, 220)
    INDENT_OFFSET_X = 4
    INDENT_PEN_WIDTH = 2

    def initIndentGuide(self):
        """开头初始化一次：一层缩进算两个空格，先记一个「上次活动层级」的哨兵值。"""
        self.indent_width = 2
        self.show_indent_guides = True
        self._last_active_level = -1

    def resetSectionLines(self):
        """重置 /MN、/POS 的行号缓存（正文一变就调，位置得重新扫）。"""
        self._mn_line = -1
        self._pos_line = float("inf")

    def _scan_sections(self):
        """扫 /MN 和 /POS 各在第几行（0 起算）；参考线只在这两行之间画。"""
        self._mn_line = -1
        self._pos_line = float("inf")
        block = self.document().firstBlock()
        while block.isValid():
            text = block.text().strip()
            if text == "/MN":
                self._mn_line = block.blockNumber()
            if text == "/POS":
                self._pos_line = block.blockNumber()
            block = block.next()

    def _calculateIndentLevel(self, text):
        """算这一行的缩进层级：开头的空格算一个、制表符算四个，再除以一层宽度。"""
        indent_spaces = 0
        for char in text:
            if char == " ":
                indent_spaces += 1
            elif char == "\t":
                indent_spaces += 4
            else:
                break
        return indent_spaces // self.indent_width

    def _calculateActiveLevel(self):
        """算光标那一行的层级；ELSE / END… 这种块边界行算到它外层那一块上。"""
        cursor = self.textCursor()
        active_block = cursor.block()
        active_text = active_block.text()
        current_level = self._calculateIndentLevel(active_text)
        stripped = active_text.strip().upper()
        if not stripped:
            return current_level
        first_word = stripped.split()[0] if stripped.split() else ""
        is_block_keyword = first_word in ("ELSE", "ENDIF", "FOR", "ENDFOR",
                                         "SELECT", "ENDSELECT", "WHILE", "ENDWHILE")
        if not is_block_keyword:
            return current_level
        if first_word == "IF" and "THEN" not in stripped:
            return current_level
        if current_level <= 0:
            return 0
        return current_level - 1

    def _calculateActiveRange(self):
        """算出光标所在块的首尾行号 (行号区间)；找不到就 None。"""
        cursor = self.textCursor()
        start_block = cursor.block()
        current_line = start_block.blockNumber()
        target_level = self._calculateActiveLevel()
        if target_level <= 0:
            return None
        parent_level = target_level - 1
        doc = self.document()
        block_count = doc.blockCount()
        range_top = current_line
        range_bottom = current_line
        # 往上找块头：第一个比这一行浅一层、行首是 IF / FOR / SELECT / WHILE / ELSE 的行
        block = start_block
        while block.isValid():
            text = block.text()
            stripped = text.strip().upper()
            level = self._calculateIndentLevel(text)
            first_word = stripped.split()[0] if stripped.split() else ""
            if level == parent_level and first_word in ("IF", "FOR", "SELECT", "WHILE", "ELSE"):
                # 单行 IF（没有 THEN）不是块头，跟原文校验器的规矩一致，继续往上找
                if first_word != "IF" or "THEN" in stripped:
                    range_top = block.blockNumber()
                    break
            if block.blockNumber() == 0:
                return None
            block = block.previous()
        if range_top == current_line:
            return None
        # 往下找块尾：同层、行首是 ELSE / END… 的那一行
        range_bottom = block_count - 1
        block = start_block.next()
        while block.isValid():
            text = block.text()
            stripped = text.strip().upper()
            level = self._calculateIndentLevel(text)
            first_word = stripped.split()[0] if stripped.split() else ""
            if level == parent_level and first_word in ("ELSE", "ENDIF", "ENDFOR",
                                                        "ENDSELECT", "ENDWHILE"):
                range_bottom = block.blockNumber()
                break
            block = block.next()
        return (range_top, range_bottom)

    def updateActiveIndentGuide(self):
        """ 检查激活层级是否改变，若改变则刷新视口 """
        if not self.show_indent_guides:
            return
        active_level = self._calculateActiveLevel()
        active_range = self._calculateActiveRange()
        if not hasattr(self, "_last_active_level"):
            self._last_active_level = -1
        if not hasattr(self, "_last_active_range"):
            self._last_active_range = None
        if active_level != self._last_active_level or active_range != self._last_active_range:
            self._last_active_level = active_level
            self._last_active_range = active_range
        self.viewport().update()

    def _draw_continuous_line(self, painter, level, start_y, end_y, char_width, base_pen):
        """ 辅助绘制函数 """
        if level < 1:
            return
        x = int(self.contentOffset().x() + level * self.indent_width * char_width)
        x += self.INDENT_OFFSET_X
        painter.setPen(base_pen)
        painter.drawLine(x, int(start_y), x, int(end_y))

    def paintIndentGuides(self, event):
        """ 在 paintEvent 中调用此方法绘制参考线 """
        if not self.show_indent_guides:
            return
        if not hasattr(self, "_mn_line") or self._mn_line < 0:
            self._scan_sections()
        mn_line = float(self._mn_line)
        pos_line = float(self._pos_line)

        painter = QPainter(self.viewport())
        # 光标那一行先挖掉，省得参考线压住插入点
        if self.hasFocus():
            cursor_rect = self.cursorRect()
            current_clip = painter.clipRegion()
            if current_clip.isEmpty():
                painter.setClipRegion(QRegion(self.viewport().rect()))
            else:
                painter.setClipRegion(current_clip.subtracted(QRegion(cursor_rect)))

        font_metrics = self.fontMetrics()
        char_width = font_metrics.width(" ")
        line_height = font_metrics.height()
        active_level = self._calculateActiveLevel()
        active_range = self._calculateActiveRange()
        if self.dark:
            base_color = self.INDENT_GUIDE_COLOR_DARK
        else:
            base_color = self.INDENT_GUIDE_COLOR_LIGHT
        active_color = QColor(base_color)
        base_pen = QPen(base_color)
        base_pen.setWidth(self.INDENT_PEN_WIDTH)
        base_pen.setCosmetic(True)
        active_pen = QPen(active_color)
        active_pen.setWidth(self.INDENT_PEN_WIDTH * 2)      # 光标那一块粗一档
        active_pen.setCosmetic(True)
        viewport_bottom = self.viewport().height()
        r_top = -1
        r_bottom = -1
        if active_range:
            r_top, r_bottom = active_range
        open_lines = {}
        block = self.firstVisibleBlock()
        prev_indent_level = 0
        prev_block = None
        while block.isValid():
            block_geometry = self.blockBoundingGeometry(block).translated(self.contentOffset())
            block_top = int(block_geometry.top())
            height = int(block_geometry.height())
            if height <= 0:
                height = line_height
            block_bottom = block_top + height
            if block_top > viewport_bottom + 180:
                break
            current_line_num = block.blockNumber()
            in_section = mn_line < current_line_num < pos_line
            text = block.text()
            is_empty_line = not text.strip()
            current_level = self._calculateIndentLevel(text)
            if not in_section or not block.isVisible():
                prev_block = block
                block = block.next()
                continue
            # 空行不打断参考线：往下找第一个非空行，看它缩进到第几层
            if is_empty_line:
                next_non_empty_level = current_level
                runner = block.next()
                search_count = 0
                found = False
                while runner.isValid() and search_count < 100:
                    if runner.text().strip():
                        next_non_empty_level = self._calculateIndentLevel(runner.text())
                        found = True
                        break
                    runner = runner.next()
                    search_count += 1
                if found:
                    target_level = min(prev_indent_level, next_non_empty_level)
                else:
                    target_level = prev_indent_level
            else:
                target_level = current_level
            # 先把开着的、比这一行更深的线收在这一行上方
            closed_levels = [lvl for lvl in open_lines if lvl > target_level]
            for lvl in closed_levels:
                start_y = open_lines.pop(lvl)
                end_y = block_top
                if end_y > start_y:
                    pen = base_pen
                    is_active = r_top < current_line_num <= r_bottom and lvl > active_level
                    if is_active:
                        pen = active_pen
                    self._draw_continuous_line(painter, lvl, start_y, end_y, char_width, pen)
            # 再把这一行开着的那几层往下续一行
            for lvl in range(1, target_level + 1):
                start_y = open_lines.get(lvl, block_top)
                end_y = block_bottom
                pen = base_pen
                is_active = r_top <= current_line_num <= r_bottom and lvl > active_level
                if is_active:
                    pen = active_pen
                self._draw_continuous_line(painter, lvl, start_y, end_y, char_width, pen)
                open_lines[lvl] = end_y
            prev_indent_level = target_level
            prev_block = block
            block = block.next()
        # 视口还没到文件末尾时，还开着的线画到可见区下沿
        for lvl in open_lines:
            self._draw_continuous_line(painter, lvl, open_lines[lvl], viewport_bottom,
                                       char_width, base_pen)
        painter.end()

    # -- highlight --------------------------------------------------------
    def paintEvent(self, event):
        if self.background_image is not None:
            painter = QPainter(self.viewport())
            self._paint_background(painter)      # # 复刻新增：背景图铺在文字底下
            painter.end()
        # 缩进参考线画在文字底下（对应原文 indent_guide_mixin.py，它自己开一支笔）
        self.paintIndentGuides(event)
        super().paintEvent(event)
        # 第 92 轮：用户报警提示画在文字上面（原文 user_alarm_mixin.py 的
        # paintUserAlarmHints，靠 viewport 的 paintEvent 里往前插一段）
        self.paint_alarm_hints()
        # 当前行和配对都是 extra selection，交给 _refresh_extra_selections 画

    def highlightCurrentLine(self):
        # 原文 code_editor.py 里这个入口就是重画所有底色；复刻这一整段叫
        # _refresh_extra_selections，配对高亮（block_match_mixin.py）按原名调它。
        self._refresh_extra_selections()

    def _refresh_extra_selections(self):
        colors = theme.palette(self.dark)
        selections = []
        # current line
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(colors["editor_current_line"]))
        selection.format.setProperty(QTextFormat.FullWidthSelection, True)
        cursor = self.textCursor()
        cursor.clearSelection()
        selection.cursor = cursor
        selection.cursor.clearSelection()
        selections.append(selection)

        # 查找命中的底色（原程序 search_mixin.py:286 的 find_selections）。插在当前行之后
        # 是有依据的：原文 highlightCurrentLine 里 selections 的顺序从常量池读出来是
        # 当前行 → find_selections → 选中同词 → 上传错误 → 闪烁 → 语法 → 转至定义 → 配对。
        selections.extend(self.find_selections)

        # 配对高亮：原程序 block_match_mixin.py:182 的 _highlight_block 已经把
        # 首尾两块的 ExtraSelection 造好放在 block_match_selections 里（跟查找命中同一个套路）。
        selections.extend(self.block_match_selections)

        # problem underlines
        # 第 70 轮：这几条波浪线改由 validateCode 按原文造好放进 syntax_selections
        # （颜色也是原文的字面值），这里只按顺序接上。
        selections.extend(self.syntax_selections)
        # 转至定义的可跳位置：下划线 + 前景色（原程序 setNavigationHighlight:248）
        if self.nav_target is not None:
            start = int(self.nav_target.get("start", 0))
            end = int(self.nav_target.get("end", 0))
            if 0 <= start <= end <= self.document().characterCount():
                nav_fmt = QTextCharFormat()
                nav_fmt.setFontUnderline(True)
                nav_fmt.setUnderlineColor(QColor(
                    navigation.NAV_UNDERLINE_DARK if self.dark
                    else navigation.NAV_UNDERLINE_LIGHT))
                if self.dark:
                    nav_fmt.setForeground(QColor(navigation.NAV_TEXT_DARK))
                nav_cursor = QTextCursor(self.document())
                nav_cursor.setPosition(start)
                nav_cursor.setPosition(end, QTextCursor.KeepAnchor)
                extra = QTextEdit.ExtraSelection()
                extra.format = nav_fmt
                extra.cursor = nav_cursor
                selections.append(extra)
        # 跳转时闪一下的那条整行底色（原程序 flash_selections，最后画、压在最上面）
        selections.extend(self.flash_selections)
        self.setExtraSelections(selections)

    def _on_cursor(self):
        cursor = self.textCursor()
        self.cursor_moved.emit(cursor.blockNumber() + 1, cursor.blockNumber()
                               - self.firstVisibleBlock().blockNumber() + 1)
        # 配对高亮由 initBlockMatch 连上的 matchCurrentBlock 自己算（跟原文一样挂在
        # cursorPositionChanged 上），这里只要把底色重画一遍。
        self._refresh_extra_selections()
        self.updateActiveIndentGuide()          # # 复刻新增（第 63 轮）：缩进参考线的活动块
        self.line_number_area.update()

    # -- 块配对（原程序 app/ui/editor_parts/mixins/block_match_mixin.py:6） ----------
    # 全文照原文：同名方法、同名属性、同三张表；表里的值是从 .pyc 常量池读出来的。
    def initBlockMatch(self):
        # 原文第 10 行：本混入类只加一个属性；第 15~31 行建三张表。
        # block_pairs 的值是 (中间分支词表, 结尾词)：IF 有 ELSE / ELSEIF 两个分支词，
        # FOR 和 SELECT 空表；block_pairs_rev 是结尾词反查开头词；
        # block_pairs_mid 只有 ELSE 一条，指回它的 (开头词, 结尾词)。
        self.block_match_selections = []
        self.cursorPositionChanged.connect(self.matchCurrentBlock)
        self.block_pairs = {
            'IF': (['ELSE', 'ELSEIF'], 'ENDIF'),
            'FOR': ([], 'ENDFOR'),
            'SELECT': ([], 'ENDSELECT'),
        }
        self.block_pairs_rev = {
            'ENDIF': 'IF',
            'ENDFOR': 'FOR',
            'ENDSELECT': 'SELECT',
        }
        self.block_pairs_mid = {
            'ELSE': ('IF', 'ENDIF'),
        }

    def matchCurrentBlock(self):
        """ 匹配当前光标下的关键字块 """
        self.block_match_selections = []
        self.highlightCurrentLine()
        cursor = self.textCursor()
        block = cursor.block()
        text = block.text().strip()
        if not text:
            return
        first_word = self._first_block_word(text)
        if not first_word:
            return
        # 没有 THEN 的 IF（多半是一行式 IF …,JMP LBL[n]）不构成块，别点亮任何东西
        if first_word == 'IF' and not self._is_if_block_start(block):
            return
        target_start = None
        target_end = None
        if first_word in self.block_pairs:
            target_start = block
            mids, end_key = self.block_pairs[first_word]
            target_end = self._find_matching_end(block, first_word, end_key)
        elif first_word in self.block_pairs_rev:
            start_key = self.block_pairs_rev[first_word]
            target_end = block
            target_start = self._find_matching_start(block, start_key, first_word)
        elif first_word in self.block_pairs_mid:
            start_key, end_key = self.block_pairs_mid[first_word]
            target_start = self._find_matching_start(block, start_key, first_word)
            if target_start is not None:
                target_end = self._find_matching_end(block, start_key, end_key)
        if target_start is not None and target_end is not None:
            self._highlight_block(target_start, target_end)
        self.highlightCurrentLine()

    def _find_matching_end(self, start_block, start_key, end_key):
        """ 向下查找匹配的结束块 """
        block = start_block.next()
        nest_level = 0
        while block.isValid():
            first_word = self._first_block_word(block.text())
            if not first_word:
                block = block.next()
                continue
            if first_word == start_key:
                # 只有真会开块的 IF 才加一层（一行式 IF 不算）
                if not (start_key == 'IF' and not self._is_if_block_start(block)):
                    nest_level += 1
                block = block.next()
                continue
            if first_word == end_key:
                if nest_level == 0:
                    return block
                nest_level -= 1
            block = block.next()
        return None

    def _find_matching_start(self, end_block, start_key, end_key):
        """ 向上查找匹配的开始块 """
        block = end_block.previous()
        nest_level = 0
        while block.isValid():
            first_word = self._first_block_word(block.text())
            if not first_word:
                block = block.previous()
                continue
            if first_word == end_key:
                nest_level += 1
                block = block.previous()
                continue
            if first_word == start_key:
                if start_key == 'IF' and not self._is_if_block_start(block):
                    block = block.previous()
                    continue
                if nest_level == 0:
                    return block
                nest_level -= 1
            block = block.previous()
        return None

    def _command_text(self, text):
        """去掉 LS 行号或冒号续行标记，返回实际指令文本。"""
        stripped = text.strip()
        numbered_match = re.match(r'^\d+\s*[:：]\s*(.*)$', stripped)
        if numbered_match:
            return numbered_match.group(1)
        continuation_match = re.match(r'^[:：]\s*(.*)$', stripped)
        if continuation_match:
            return continuation_match.group(1)
        return stripped

    def _first_block_word(self, text):
        command_text = self._command_text(text)
        match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*)', command_text)
        return match.group(1).upper() if match else ''

    def _is_continuation_block(self, block):
        # 续行就是行首一个半角或全角冒号（ls_parser.py 里也是这么认的）
        return block.isValid() and bool(re.match(r'^\s*[:：]\s*', block.text()))

    def _contains_then(self, text):
        return bool(re.search(r'\bTHEN\b', text, re.IGNORECASE))

    def _is_if_block_start(self, block):
        """判断 IF 是否开启块结构，支持 THEN 出现在后续冒号续行。"""
        if self._contains_then(self._command_text(block.text())):
            return True
        runner = block.next()
        while runner.isValid() and self._is_continuation_block(runner):
            if self._contains_then(self._command_text(runner.text())):
                return True
            runner = runner.next()
        return False

    def _highlight_block(self, start_block, end_block):
        """ 高亮起始和结束块 """
        # 原文第 185~190 行两种主题各算两个色：淡的（20 / 10）和深的（100 / 200）。
        # 从字节码看，后面两个选择块用的是同一个 fmt，也就是只有淡的那个落到了格式上，
        # 深的那个原文算了没用——复刻照抄，别以为是漏写。
        if self.dark:
            color = QColor(255, 255, 255, 20)
            border_color = QColor(255, 255, 255, 100)
        else:
            color = QColor(0, 0, 0, 10)
            border_color = QColor(0, 0, 0, 200)
        fmt = QTextCharFormat()
        fmt.setBackground(color)
        sel_start = QTextEdit.ExtraSelection()
        sel_start.cursor = QTextCursor(start_block)
        sel_start.cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        sel_start.format = fmt
        self.block_match_selections.append(sel_start)
        sel_end = QTextEdit.ExtraSelection()
        sel_end.cursor = QTextCursor(end_block)
        sel_end.cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        sel_end.format = fmt
        self.block_match_selections.append(sel_end)

    def _on_text_changed(self):
        # 语法那边由 initSyntax 连的 onSyntaxTextChanged 先跑（它比这一条早连上）
        self.resetSectionLines()         # 正文变了，/MN、/POS 的位置要重扫
        self._recount_changed()          # # 复刻新增：行修改标记跟着内容走
        self.line_number_area.update()
        # 第 92 轮：行尾自动注释（原文 initAutoComment 里 textChanged → _handleAutoComment）
        self._handle_auto_comment()
        # 第 92 轮：用户报警提示的位置表跟着正文走
        self._alarm_hint_revision = None
        self.modified_changed.emit()

    # -- 行尾自动注释（原文 auto_comment_mixin.py）--------------------------
    def initAutoComment(self):
        """原文 initAutoComment 第 12 行：只建三个状态，不改文档。"""
        if not hasattr(self, "register_comments"):
            self.register_comments = alarmcomments.RegisterComments()
        self._auto_commenting = False             # 正在替用户填注释，别自己再进来
        self._suppress_auto_comment_once = False  # 下一次文本变化先按住不填

    def prepare_auto_comment_for_key(self, key, has_selection=False):
        """原文 prepareAutoCommentForKeyEvent 第 19 行（810 字节）。

        退格 / 删除时先看一眼：正删的是行尾注释还是 ``R[1]`` 里的数字，
        是的话把「自动回填」按住一次，免得用户删一个字符它又长回来。
        """
        if key not in (Qt.Key_Backspace, Qt.Key_Delete):
            return False
        if not alarmcomments.is_auto_comment_enabled():
            return False
        cursor = self.textCursor()
        line = cursor.block().text()
        column = cursor.positionInBlock()
        suppress = alarmcomments.should_suppress(line, column, key == Qt.Key_Backspace,
                                                 has_selection or cursor.hasSelection())
        self._suppress_auto_comment_once = suppress
        return suppress

    def _handle_auto_comment(self):
        """原文 _handleAutoComment 第 76 行（216 字节）：两层开关 + 一次转发。"""
        if not alarmcomments.is_auto_comment_enabled():
            return
        if getattr(self, "_auto_commenting", False):
            return
        if getattr(self, "_suppress_auto_comment_once", False):
            self._suppress_auto_comment_once = False
            return
        self._process_auto_comment()

    def _process_auto_comment(self):
        """原文 _processAutoComment 第 95 行（2118 字节）：算出这一行该长什么样再动手。

        真正改文字的只有三件事：补一条注释、换掉旧注释、把残留的注释收回去；
        光标最后落在行尾（原文 setPosition 用的是这一行的长度）。
        """
        cursor = self.textCursor()
        block = cursor.block()
        line = block.text()
        column = cursor.positionInBlock()
        result = alarmcomments.auto_comment_for(line, column, self.register_comments)
        if result["action"] == "none":
            return
        self._auto_commenting = True
        try:
            edit = QTextCursor(block)
            edit.movePosition(QTextCursor.StartOfBlock)
            edit.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            edit.insertText(result["line"])
            keep = QTextCursor(block)
            keep.setPosition(block.position() + min(int(result["column"]), len(block.text())))
            self.setTextCursor(keep)
        finally:
            self._auto_commenting = False

    def set_register_comments(self, type_name, rows):
        """监控面板拉回数据后调这里换注释（原文 CompletionManager.update_register_map）。

        第 92 轮复刻新增的入口：没人调它时缓存是空的，自动注释就一条也不会写。
        """
        written = self.register_comments.update(type_name, rows)
        if written:
            self.refresh_alarm_hints()
        return written

    # -- 用户报警提示（原文 user_alarm_mixin.py）----------------------------
    def initUserAlarmHints(self):
        """原文 initUserAlarmHints 第 20 行：两张表 + 一条重画信号。"""
        self._alarm_hint_revision = None
        self._alarm_hint_indices = {}
        # 这一页是不是从设备上打开的（原文 _canShowUserAlarmHints 看的就是这两个）
        if not hasattr(self, "file_type"):
            self.file_type = ""
        if not hasattr(self, "remote_route_key"):
            self.remote_route_key = ""

    def refresh_alarm_hints(self):
        """原文 refreshUserAlarmHints 第 25 行：只是让视口重画一遍。"""
        self.viewport().update()

    def set_source_kind(self, file_type, route_key=""):
        """第 92 轮：告诉这一页「内容是从哪来的」（原文 _canShowUserAlarmHints 要的两个值）。

        ``file_type`` 用 programdocument 里那两个：``REMOTE``（从机器人上打开的）
        或 ``LOCAL``；``route_key`` 是设备身份，本地文件传空串。
        用户在本地文件上看不到报警名字，所以本地文件不画行尾提示。
        """
        self.file_type = str(file_type or "")
        self.remote_route_key = str(route_key or "") if self.file_type == "REMOTE" else ""
        self.refresh_alarm_hints()
        return self._can_show_alarm_hints()

    def _can_show_alarm_hints(self):
        """原文 _canShowUserAlarmHints 第 28 行（322 字节）。

        原文这个名字表是 ``parent``、``hasattr``、``getattr``、``window``、
        ``parse_remote_route``、``device_route_identity``，常量 ``'file_type'``、``True``、
        ``'current_device'``、``'route_key'``、``'REMOTE'``、``0``：报警名字只有机器人上才有，
        所以要先确认这一页 ``file_type == 'REMOTE'``，再把 route key 解析成
        ``(设备身份, 文件名)``，最后拿 ``route[0]`` 去跟当前设备的身份比。
        复刻的编辑器不直接握着设备对象，没有可比的设备时就退一步只看 route 能不能解析
        —— 这一处比原文松，标 estimated。
        """
        if str(getattr(self, "file_type", "")).upper() != "REMOTE":
            return False
        route = apppaths.parse_remote_route(getattr(self, "remote_route_key", ""))
        if not route:
            return False
        device = getattr(self, "current_device", None)
        if device is None:
            return True
        return apppaths.device_route_identity(device) == route[0]

    def _update_alarm_hint_indices(self):
        """原文 _updateUserAlarmIndices 第 40 行：按文档修订号缓存一遍扫描结果。"""
        document = self.document()
        revision = document.revision()
        if revision == self._alarm_hint_revision:
            return self._alarm_hint_indices
        self._alarm_hint_indices = alarmcomments.alarm_index_by_block(
            document.toPlainText())
        self._alarm_hint_revision = revision
        return self._alarm_hint_indices

    def alarm_hint_for_block(self, block_number):
        """原文 userAlarmHintForBlock 第 65 行：这一行行尾该写什么。"""
        if not self._can_show_alarm_hints():
            return ""
        indices = self._update_alarm_hint_indices()
        return alarmcomments.alarm_hint_for(block_number, indices, self.register_comments)

    def paint_alarm_hints(self):
        """原文 paintUserAlarmHints 第 82 行（2396 字节）：在行尾画一小块灰底提示。

        只扫看得见的那几行；字体按原文用「编辑器字号乘 0.8」（常量池里那个 ``0.8``），
        底色/字色按深浅主题取，太长就右端省略号。
        """
        if not self.register_comments:
            return
        if not self._can_show_alarm_hints():
            return
        indices = self._update_alarm_hint_indices()
        if not indices:
            return
        painter = QPainter(self.viewport())
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            scale = max(1, int(round(self.fontInfo().pixelSize()
                                     * alarmcomments.ALARM_HINT_FONT_SCALE)))
            font = theme.mono_font(scale)
            metrics = QFontMetrics(font)
            painter.setFont(font)
            palette = alarmcomments.ALARM_HINT_COLORS["dark" if self.dark else "light"]
            block = self.firstVisibleBlock()
            top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
            bottom = top + self.blockBoundingRect(block).height()
            while block.isValid() and top <= self.viewport().height():
                if block.isVisible() and bottom >= 0:
                    text = alarmcomments.alarm_hint_for(block.blockNumber(), indices,
                                                        self.register_comments)
                    if text:
                        self._paint_one_alarm_hint(painter, block, top, text,
                                                   metrics, palette)
                block = block.next()
                top = bottom
                bottom = top + self.blockBoundingRect(block).height()
        finally:
            painter.end()

    def _paint_one_alarm_hint(self, painter, block, top, text, metrics, palette):
        """一块提示的具体尺寸与画法（原文 _userAlarmHintRect + paintUserAlarmHints 的后半）。"""
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.EndOfBlock)
        end_rect = self.cursorRect(cursor)
        left = end_rect.right() + metrics.horizontalAdvance(
            alarmcomments.ALARM_HINT_PAD)
        geometry = alarmcomments.hint_rect(left, top, end_rect.height(),
                                           self.viewport().width())
        if geometry["width"] <= 0 or geometry["height"] <= 0:
            return
        rect = QRect(geometry["x"], int(geometry["y"]) + 1, geometry["width"],
                     max(1, geometry["height"] - 2))
        radius = alarmcomments.ALARM_HINT_RADIUS
        padding = alarmcomments.ALARM_HINT_PADDING
        painter.save()
        painter.setClipRect(self.viewport().rect().intersected(rect),
                            Qt.IntersectClip)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(palette["bg"]))
        painter.drawRoundedRect(rect, radius, radius)
        inner = rect.adjusted(padding, 0, -padding, 0)
        shown = metrics.elidedText(text, Qt.ElideRight, max(0, inner.width()))
        painter.setPen(QPen(QColor(palette["text"])))
        painter.drawText(inner, Qt.AlignVCenter | Qt.AlignLeft, shown)
        painter.restore()

    # -- completion -------------------------------------------------------
    def _build_completer(self):
        # 原文 CompletionManager.get_all_items（app/core/completion.py:297）=
        # ITEMS + MACROS：语法库条目在前、宏条目在后，一起进补全下拉框。
        # 一条只画两段字：左边 label、右边灰色 desc（completer_delegate.py:12）。
        self._completion_replace_prefix_len = 0
        self._completion_model = _CompletionModel(parent=self)
        self.refresh_completion()
        # # 复刻新增：原文 initCompleter（第 191 行）建了两个模型 —— base_model 与
        # prog_model，current_model_type 的初值是 'base'。CALL / RUN 后面换成
        # 程序名那一份（showCompleterPopup 的常量池里写着「CALL 模式：仅使用程序名」）。
        self._program_rows = []
        self._program_model = _CompletionModel(self._program_rows, self)
        self.current_model_type = MODEL_TYPE_BASE
        self.completer = _EditorCompleter(self._completion_model, self)
        self.completer.setWidget(self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setCompletionRole(Qt.DisplayRole)
        self.completer.setMaxVisibleItems(10)
        popup = _CompletionPopup()
        self.completer.setPopup(popup)
        self._completer_delegate = CompleterDelegate(popup)
        popup.setItemDelegate(self._completer_delegate)
        self._completion_footer = popup.footer
        self.completer.activated[QModelIndex].connect(self._insert_completion)
        self._apply_completer_style()

    def refresh_completion(self):
        """Reload syntax, call contexts and macros without replacing the popup."""
        if self.completer:
            self.completer.popup().hide()
        self._call_keywords = (tuple(row["label"] for row in COMPLETION_RULES
                                     if row.get("type") == "call")
                               if COMPLETION_RULES else navigation.CALL_KEYWORDS)
        rows = completion_items.all_rows(CATALOGUE, self._macro_items())
        self._completion = rows
        self._completion_model.reset_rows(rows)

    # -- CALL / RUN 后面的程序名（原程序 completion_mixin.py:319）----------
    def set_program_rows(self, rows):
        """# 复刻新增：整份换掉程序名那一列。

        原文 updateProgramList 先把 prog_model 清空（clear）再一条条塞进去，所以这里
        也是整份替换，不做增量。
        """
        self._program_rows = list(rows or [])
        self._program_model.reset_rows(self._program_rows)

    def completion_context(self):
        """# 复刻新增：原文 showCompleterPopup 开头那三样东西。

        原文（completion_mixin.py:387）先取本行文本和光标在这一行的位置，再交给
        completion_context(text_before, CompletionManager.get_call_keywords())，
        拿到 (原始前缀, model_prefix, is_call_context)；这边逐字用同一套判据，
        关键词表用 navigation.CALL_KEYWORDS（= 语法表里 type 为 call 的四条指令）。
        """
        cursor = self.textCursor()
        block = cursor.block()
        if not block.isValid():
            return "", "", False
        before = block.text()[:cursor.positionInBlock()]
        return navigation.completion_context(before, self._call_keywords)

    def call_program_context(self):
        """# 复刻新增：光标是不是落在 CALL / MONITOR / RUN 后面那个程序名的位置。

        第 45 轮这里是「本行第一个词在不在 CALL_KEYWORDS 里」的近似做法，第 46 轮
        换成原文那条正则（锚在光标前文字的末尾，指令与名字之间必须有空白）。
        """
        return self.completion_context()[2]

    def _apply_completer_style(self):
        self.completer.popup().apply_theme(self.dark)

    def _show_completions(self):
        raw, prefix, is_call = self.completion_context()
        self._completion_replace_prefix_len = len(raw)
        kind = MODEL_TYPE_PROGRAM if is_call else MODEL_TYPE_BASE
        model = self._program_model if is_call else self._completion_model
        if kind != self.current_model_type:
            self.current_model_type = kind
            self.completer.setModel(model)
            # QCompleter reinstalls its default delegate when the model changes.
            self.completer.popup().setItemDelegate(self._completer_delegate)
        model.rank(prefix)
        self.completer.setCompletionPrefix(prefix)
        count = self.completer.completionCount()
        popup = self.completer.popup()
        if not count:
            popup.hide()
            return
        popup.show_matches(self, raw, count)
        self.completer.select_row(0)

    # -- 转至定义（原程序 navigation_mixin.py + navigation_context.py）------
    def navigation_target_at(self, cursor=None):
        """光标（或给定 QTextCursor）位置上的跳转目标，没有则 None。

        对应原文 _detectNavigationTargetImpl（navigation_mixin.py:50）：把当前
        这一行的文字、行内位置、行在全文里的起点交给纯文本解析，另外再交七样
        东西 —— 原文的键元组就是这七个，名字与顺序照它：comment_markers、
        call_keywords、macro_items、section_markers、valid_keywords、
        control_flow_keywords、resolve_program_name。
        """
        cursor = cursor if cursor is not None else self.textCursor()
        block = cursor.block()
        if not block.isValid():
            return None
        return navigation.detect_navigation_target(
            block.text(), cursor.positionInBlock(), block.position(),
            comment_markers=navigation.COMMENT_MARKERS,
            call_keywords=navigation.CALL_KEYWORDS,
            macro_items=self._macro_items(),
            section_markers=navigation.SECTION_MARKERS,
            # 复刻新增：原文这一项来自 CompletionManager.get_valid_keywords()，
            # 复刻的语法库没有「有效词表」这个概念，于是交空表（解析那边当默认用）
            valid_keywords=(),
            control_flow_keywords=navigation.CONTROL_FLOW_KEYWORDS,
            resolve_program_name=macros.get_macro_program_name)

    def _macro_items(self):
        """原文由 CompletionManager.MACROS 提供宏条目（label / prog_name）。

        宏表由机器人给的宏列表填：原文 sync_controller.py 第 28 行
        ProgramInfoFetcher 取完程序列表顺手取宏表，mainwindow_sync.py:126
        onMacrosFetched → CompletionManager.set_macros。复刻同步时也走这一步
        （mainwindow.refresh_macro_table → apply_macros → macros.set_macros），
        表空的时候（没连过设备）行首宏名那条路就不出结果。
        """
        return macros.macro_items()

    def set_nav_target(self, target):
        """点亮/熄灭可跳位置的下划线（原程序 setNavigationHighlight:248）。"""
        if target == self.nav_target:
            return
        self.nav_target = target
        self.viewport().setCursor(Qt.PointingHandCursor if target else Qt.IBeamCursor)
        self._refresh_extra_selections()

    def capture_navigation_state(self):
        """当前的光标与滚动位置（原文 captureNavigationLocation:97 的字段来源）。"""
        cursor = self.textCursor()
        return navigation.NavigationLocation(
            cursor_position=cursor.position(), cursor_anchor=cursor.anchor(),
            vertical_scroll=self.verticalScrollBar().value(),
            horizontal_scroll=self.horizontalScrollBar().value())

    def _record_navigation(self, source):
        """跳成功后记一笔（原文 recordNavigation:172 的 prepare_source + push_target）。"""
        note = getattr(self, "navigation_note", None)
        if source is not None and callable(note):
            note(self, source)

    def open_definition_in_mode(self, mode="current"):
        """按指定模式打开定义（navigation_mixin.py:114 openDefinitionInMode）。"""
        # 原文是 cursor = self.textCursor() 再把这个 cursor 交给探测函数
        target = self.navigation_target_at(self.textCursor())
        if target is None:
            self.navigation_message.emit(NAV_NO_TARGET_TITLE, NAV_NO_TARGET_TEXT)
            return False
        if mode not in ("current", "split_right", "split_bottom", "other_pane"):
            mode = "current"
        if mode != "current":
            # 原文这三条是「去另一块面板打开」：navigateToProgram 把模式转手给
            # _getDefinitionTargetManager(main_window, editor_page, open_mode)，那儿
            # 用 hasSplit()/getOtherManager() 找另一块，没有就 ensureSplit() 建出来。
            # 第 55 轮起编辑区真能拆成两块了：这里把目标交给面板（open_in_other_pane
            # 由 EditorArea 在 open_document 时挂上），由它按模式挑面板、必要时先拆。
            opener = getattr(self, "open_in_other_pane", None)
            if opener is not None and opener(target, mode):
                return True
            return False
        kind = target.get("type")
        name = target.get("name")
        # 原文 openDefinitionInMode 的常量池里只有 'type' / 'label' / 'name' /
        # 'position' 四个键 —— 三个分支都只取 target['name']（标签、点位传编号，
        # 程序传程序名），没有 'index' 这个键。第 51 轮把复刻那句
        # target.get("index") or ... 换成了照原文只认 name。
        if name is None:
            return False
        if kind == "label":
            return self.navigate_to_label(name)
        if kind == "position":
            return self.navigate_to_position(name)
        if kind == "program":
            # 原文 openDefinitionInMode 把模式原样透传：navigateToProgram(name, open_mode=mode)
            self.program_navigation_requested.emit(str(name), mode)
            return True
        return False

    def jump_to_definition(self):
        """F12 和上下文菜单共用的跳转入口（navigation_mixin.py:110）。"""
        return self.open_definition_in_mode("current")

    def navigate_to_label(self, index):
        """跳转到标签定义（navigation_mixin.py:343，跳过 JMP 那一行）。

        那个「跳过」照原文是「行里出现 JMP 就不算」：原文名字表里只有 upper
        与 'JMP' 这个常量，没有 strip、也没有 startswith，所以带缩进的 JMP 行
        同样跳得过。第 51 轮把复刻原先的 startswith 改成这个包含判断。
        """
        source = self.capture_navigation_state()
        pattern = navigation.label_line_pattern(index)
        block = self.document().begin()
        while block.isValid():
            text = block.text()
            if navigation.NAV_LABEL_SKIP in text.upper():
                block = block.next()
                continue
            match = pattern.search(text)
            if match is not None:
                # 原文落在命中的那个字上，再选到行尾（setPosition + EndOfBlock）
                self._goto_block(block, match.start())
                self._record_navigation(source)
                self.navigation_message.emit(NAV_LABEL_OK_TITLE,
                                             NAV_LABEL_OK_TEXT + str(index) + "]")
                return True
            block = block.next()
        self.navigation_message.emit(NAV_LABEL_MISS_TITLE,
                                     NAV_LABEL_MISS_TEXT + str(index) + "]")
        return False

    def navigate_to_position(self, index):
        """在当前编辑内容的 /POS 段中定位点位定义（navigation_mixin.py:299）。"""
        source = self.capture_navigation_state()
        start = navigation.section_start(self.toPlainText(), "/POS")
        if start is not None:
            pattern = navigation.position_line_pattern(index)
            block = self.document().findBlockByNumber(start)
            while block.isValid():
                match = pattern.search(block.text())
                if match is not None:
                    self._goto_block(block, match.start())
                    self._record_navigation(source)
                    return True
                block = block.next()
        self.navigation_message.emit(NAV_POSITION_MISS_TITLE,
                                     NAV_POSITION_MISS_TEXT + str(index) + "]")
        return False

    def _goto_block(self, block, offset=0):
        """把光标放到这一行第 offset 个字，并选到行尾（原文那两个函数的落点）。

        原文的名字表里是 setPosition(position + 命中处) 加
        movePosition(EndOfBlock, KeepAnchor)，所以落到定义处时那一行剩下的字
        是选中的；# 复刻新增：offset 这个参数就是「行内第几个字」。
        """
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + max(0, int(offset)))
        cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        self.setTextCursor(cursor)
        # 原文跳完还要两步（navigation_mixin 末尾 getattr 试调的那两个）：
        # 先把挡住这一行的折叠段展开，再让这一行闪几下。
        self.ensure_block_visible(block.blockNumber())
        self.centerCursor()
        self.setFocus()
        self.flash_current_line()
        self.set_nav_target(None)

    def mouseMoveEvent(self, event):
        # 原程序 handleMouseMoveNavigation:86 —— 按住 Ctrl 悬停才认
        if event.modifiers() & Qt.ControlModifier:
            self.set_nav_target(self.navigation_target_at(
                self.cursorForPosition(event.pos())))
        else:
            self.set_nav_target(None)
        self.handleSyntaxMouseMove(event)
        super().mouseMoveEvent(event)

    # -- dropped paths ------------------------------------------------------
    # 对应原文 app/ui/main_window_parts/dropped_paths.py 的 eventFilter（第 64 轮）：
    # 编辑器是文本框，Qt 默认把拖进来的 file:// 地址当文字插进正文，原文专门拦下这一下，
    # 改交给主窗口的拖拽流程。复刻这里不用装过滤器，编辑器自己把事件递过去。
    def _droppedFilePaths(self, event):
        paths = []
        mime = event.mimeData() if hasattr(event, "mimeData") else None
        if mime is None or not mime.hasUrls():
            return paths
        for url in mime.urls():
            if url.isLocalFile() and url.toLocalFile():
                paths.append(url.toLocalFile())
        return paths

    def dragEnterEvent(self, event):
        if self._droppedFilePaths(event):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        paths = self._droppedFilePaths(event)
        if not paths:
            super().dropEvent(event)
            return
        event.acceptProposedAction()
        window = self.window()
        handler = getattr(window, "handleDroppedPaths", None)
        if callable(handler):
            handler(paths)

    # -- syntax diagnostics ------------------------------------------------
    # 原文 app/ui/editor_parts/mixins/syntax_mixin.py（第 70 轮照它重写）。那个混入类里
    # 就是下面这六个方法，名字、入参、先后次序都照抄：initSyntax 建校验器和防抖计时器，
    # onSyntaxTextChanged 文本一变先把旧结果清掉并喊一声「要校验了」，runSyntaxValidation
    # 到窗口上问一句这是本地文件还是机器人上的，validateCode 真跑校验并把波浪线造出来，
    # diagnosticCursor 把原文按码点算的列号换成 Qt 按 UTF-16 算的位置，最后
    # handleSyntaxMouseMove 让鼠标停在线上时用气泡把话说清楚。
    #
    # 与原文的三处差（都是这台电脑上问不到的东西，写在这里免得下次又去猜）：
    # 1 原文 validateCode 还会往校验选项里塞 filename 与 pr_capacity（PR 容量），那份容量
    #   是从监控面板的路由（parse_remote_route / device_route_identity）问来的；复刻没有
    #   连着机器人，只给 file_type 与 current_device，规则本身不受影响。
    # 2 原文把算好的 start_col / qt_end_col 挂回每条诊断上，气泡再拿这两个数比对；复刻的
    #   诊断对象（validator.Problem）本来就带 start_col（0 基列号），没有 qt_end_col，
    #   气泡照着 start_col + length 自己算一遍，显示结果一样。
    # 3 原文那句警告走 app.core.logger 的 warning；复刻用这边的 applog，等级仍是 WARNING。
    # 4 原文的等级是整数（SyntaxError.LEVEL_ERROR=2 / LEVEL_WARNING=1 / LEVEL_INFO=0），
    #   复刻的 validator 一直用「错误 / 警告 / 提示」三个词，所以这里按词判色、校验器那边
    #   的 validation_summary 再把词译回原文的 error / warning / unknown。
    SYNTAX_DEBOUNCE_MS = 500        # 原文 setInterval(500)：改字之后静半秒才校验
    SYNTAX_ERROR_COLOR = "#FF0000"  # 原文 LEVEL_ERROR 的波浪线色
    SYNTAX_INFO_COLOR = "#FFA500"   # 原文 LEVEL_INFO 的波浪线色

    def initSyntax(self):
        """ 初始化语法校验相关属性 """
        # 原文这一项来自 CompletionManager.get_valid_keywords()；复刻的语法库没有
        # 「有效词表」这个概念，照 navigation_target_at 那边的做法交空表（类里仍收下）
        self.validator = SyntaxValidator(())
        self.validator_timer = QTimer(self)
        self.validator_timer.setSingleShot(True)
        self.validator_timer.setInterval(self.SYNTAX_DEBOUNCE_MS)
        self.validator_timer.timeout.connect(self.runSyntaxValidation)
        self.textChanged.connect(self.onSyntaxTextChanged)
        self.syntax_selections = []
        self.current_errors = []
        self.current_diagnostics = []
        self.syntax_content = None
        # syntaxDiagnosticsChanged 只有这一处消费者：把载荷拆开、重画波浪线、交给
        # 「代码问题」面板（problems_changed 是复刻这边面板一直听的那条）
        self.syntaxDiagnosticsChanged.connect(self._on_syntax_diagnostics)

    def onSyntaxTextChanged(self):
        """ 文本变化，重置校验状态并重新计时 """
        self.syntax_content = None
        self.current_errors = []
        self.current_diagnostics = []
        self.syntax_selections = []
        self.syntaxValidationPending.emit()
        self.validator_timer.start()

    def runSyntaxValidation(self):
        """ 执行语法校验并更新高亮 """
        options = {"file_type": "LOCAL"}
        try:
            page = self.parent()
            editor_page = page if page is not None else self
            window = editor_page.window() if hasattr(editor_page, "window") else None
            is_remote = getattr(editor_page, "file_type", None) == "REMOTE"
            if is_remote:
                options["file_type"] = "REMOTE"
            device = getattr(window, "current_device", None) if window is not None else None
            if device is not None:
                options["current_device"] = device
        except Exception as error:              # noqa: BLE001 - 原文这里也整段兜住
            applog.write("获取设备选项进行语法校验时出错: " + str(error), "WARNING")
            options = {"file_type": "LOCAL"}
        self.validateCode(options)

    def validateCode(self, current_device_options=None):
        """ 执行语法校验 (带选项) """
        current_device_options = current_device_options or {}
        content = self.toPlainText()
        self.validator_timer.stop()
        self.syntax_content = content
        errors = list(self.validator.validate(content, **current_device_options))
        self.current_errors = [error for error in errors
                               if error.level == asbnmodels.PANEL_ERROR]
        self.current_diagnostics = errors
        # 波浪线：一条 diagnostic 一条 ExtraSelection，颜色按等级分（错误红、其余橙）
        selections = []
        doc = self.document()
        for error in errors:
            block = doc.findBlockByNumber(
                (getattr(error, "line_num", None) or getattr(error, "line", 1) or 1) - 1)
            if not block.isValid():
                continue
            cursor = self.diagnosticCursor(error)
            if cursor.block().blockNumber() != block.blockNumber():
                continue
            char_fmt = QTextCharFormat()
            char_fmt.setFontUnderline(True)
            char_fmt.setUnderlineStyle(QTextCharFormat.WaveUnderline)
            # 原文比的是整数等级（LEVEL_ERROR 红、LEVEL_INFO 橙）；复刻的等级是中文词，
            # 先经 validator.level_code 换成同一个整数再比。
            code = level_code(error.level)
            char_fmt.setUnderlineColor(QColor(self.SYNTAX_ERROR_COLOR
                                             if code >= LEVEL_ERROR
                                             else self.SYNTAX_INFO_COLOR))
            item = QTextEdit.ExtraSelection()
            item.cursor = cursor
            item.format = char_fmt
            selections.append(item)
        self.syntax_selections = selections
        self.highlightCurrentLine()
        self.syntaxDiagnosticsChanged.emit({
            # 原文这一句是 self.validator.validation_summary(...)：小结归校验器算
            "summary": self.validator.validation_summary(errors),
            # 原文 app/core/asbn/models.py 的 ValidationResult.to_dict() 那一份（六键、
            # 坐标声明 zero_based_unicode、counts 三个键一直都在），面板拿来计数。
            "result": validation_dict(errors),
            "diagnostics": list(errors),
        })

    def _on_syntax_diagnostics(self, payload):
        """syntaxDiagnosticsChanged 的载荷落到面板与行号栏上。"""
        self.problems = list(payload.get("diagnostics") or ())
        # 原文 ValidationResult.to_dict() 那一份，跟着 problems 一起往下传
        self.last_result_dict = payload.get("result") or {}
        self.problems_changed.emit(self.problems)
        self._refresh_extra_selections()
        self.line_number_area.update()

    def diagnosticCursor(self, diagnostic):
        """Unicode 原文位置在展示时转为 Qt UTF-16，并吸附到完整字形边界。"""
        block = self.document().findBlockByNumber(
            (getattr(diagnostic, "line_num", None) or getattr(diagnostic, "line", 1) or 1) - 1)
        if not block.isValid():
            return QTextCursor()
        cursor = QTextCursor(block)          # 空游标 setPosition 不生效，得从这一块起头
        text = block.text()
        # 原文按码点记列号，Qt 按 UTF-16 单元记位置：一个有 emoji 的行两边差一截，
        # 所以先按 utf-16-le 编一遍取字节数除二（surrogatepass 让孤立代理也编得动）
        column = int(getattr(diagnostic, "start_col", 0) or 0)
        if not column:
            column = max(0, int(getattr(diagnostic, "col", 1) or 1) - 1)
        column = min(max(0, column), len(text))
        end = getattr(diagnostic, "length", None)
        if end is None:
            end = 1
        end = min(max(column + max(1, int(end)), column + 1), len(text))
        start_utf16 = len(text[:column].encode("utf-16-le", "surrogatepass")) // 2
        end_utf16 = len(text[:end].encode("utf-16-le", "surrogatepass")) // 2
        finder = QTextBoundaryFinder(QTextBoundaryFinder.Grapheme, text)
        finder.setPosition(start_utf16)
        if not finder.isAtBoundary():
            start_utf16 = finder.toPreviousBoundary()
        finder.setPosition(end_utf16)
        if not finder.isAtBoundary():
            end_utf16 = finder.toNextBoundary()
        cursor.setPosition(block.position() + start_utf16)
        cursor.setPosition(block.position() + max(end_utf16, start_utf16 + 1),
                           QTextCursor.KeepAnchor)
        return cursor

    def handleSyntaxMouseMove(self, event):
        """ 鼠标悬停在错误上显示提示 """
        cursor = self.cursorForPosition(event.pos())
        line = cursor.blockNumber() + 1
        column = cursor.positionInBlock()
        messages = []
        for diagnostic in self.current_diagnostics:
            if (getattr(diagnostic, "line_num", None) or getattr(diagnostic, "line", 0)) != line:
                continue
            start = int(getattr(diagnostic, "start_col", 0) or 0)
            if not start:
                start = max(0, int(getattr(diagnostic, "col", 1) or 1) - 1)
            end = start + max(1, int(getattr(diagnostic, "length", 1) or 1))
            if start <= column < end:
                messages.append(diagnostic.message)
        if messages:
            QToolTip.showText(event.globalPos(), "\n".join(messages), self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event):
        # 第 90 轮：点在所有占位符之外就不再处在跳占位符的状态（原文
        # code_editor.py 的 mousePressEvent:609，名字表里有 cursorForPosition /
        # position / min / max，就是拿落点跟占位符范围比）
        if self.snippet_mode and self.snippet_placeholders:
            position = self.cursorForPosition(event.pos()).position()
            starts = [item.selectionStart() for item in self.snippet_placeholders]
            ends = [item.selectionEnd() for item in self.snippet_placeholders]
            if position < min(starts) or position > max(ends):
                self.leave_snippet_mode()
        # 原程序 handleMousePressNavigation:287 —— Ctrl+左键跳过去
        if event.button() == Qt.LeftButton and event.modifiers() & Qt.ControlModifier:
            cursor = self.cursorForPosition(event.pos())
            if self.navigation_target_at(cursor) is not None:
                self.setTextCursor(cursor)
                self.open_definition_in_mode("current")
                return
        super().mousePressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Control:      # handleKeyReleaseNavigation:410
            self.set_nav_target(None)
        super().keyReleaseEvent(event)

    def _text_under_cursor(self):
        # 原文 textUnderCursor（completion_mixin.py:382）只把这一行的文本和光标位置交给
        # 不依赖 Qt 的 text_under_cursor 去切词；第 46 轮之前这边用的是 Qt 的
        # WordUnderCursor，切法不同（Qt 会把 PR[1] 拆开），现按原文改成同一个切法。
        cursor = self.textCursor()
        block = cursor.block()
        if not block.isValid():
            return ""
        return navigation.text_under_cursor(block.text(), cursor.positionInBlock())

    # -- 右键菜单（原程序 edit_action_mixin.py:145 showContextMenu）-----------
    def monitor_token_at_cursor(self):
        """光标底下的那个监控项写法（DIN[3] 之类），没有就 None。"""
        cursor = self.textCursor()
        line = cursor.block().text()
        return monitortoken.find_monitor_token_at(line, cursor.positionInBlock())

    def build_context_menu(self, point=None):
        """按原文的顺序拼出右键菜单并返回它，自己弹不弹由调用方决定。

        原文把菜单分段：先是有监控项时才出现的三项（在监控面板中打开 /
        在当前文件中查找引用 / 在全部程序中查找引用，后半句是 token 本身），
        有导航目标时再有一个「转至定义」子菜单（转至定义 / 拆分到右侧并打开定义 /
        拆分到下方并打开定义 / 在另一面板打开定义，标 F12），最后才是编辑动作。
        后三条走的是编辑区拆栏，复刻只有一个面板，于是按原文同一道门
        （canOpenDefinitionInSplit / canOpenDefinitionInOtherPane）把它们置灰。
        """
        menu = QMenu(self)
        token = self.monitor_token_at_cursor()
        if token is not None:
            open_action = menu.addAction(monitortoken.OPEN_IN_MONITOR + token.label)
            open_action.triggered.connect(
                lambda _checked=False: self.open_monitor_token_requested.emit(token.label))
            in_file = menu.addAction(monitortoken.REFERENCE_IN_FILE + token.label)
            in_file.triggered.connect(
                lambda _checked=False: self.reference_requested.emit(token.label, "file"))
            everywhere = menu.addAction(monitortoken.REFERENCE_IN_ALL + token.label)
            everywhere.triggered.connect(
                lambda _checked=False: self.reference_requested.emit(token.label, "all"))
            menu.addSeparator()

        if self.navigation_target_at() is not None:
            goto_menu = menu.addMenu(CONTEXT_GOTO_MENU)
            for text, mode in CONTEXT_GOTO_ITEMS:
                action = goto_menu.addAction(text)
                if mode == "current":
                    action.setShortcut(QKeySequence(CONTEXT_GOTO_SHORTCUT))
                    action.setEnabled(True)
                else:
                    # 原文这两支要先有拆栏 / 另一块面板才亮。第 55 轮起编辑区真能拆，
                    # 所以它们一直可点：走的时候按模式先 ensure_split 再挪过去。
                    action.setEnabled(True)
                action.triggered.connect(
                    lambda _checked=False, how=mode: self.open_definition_in_mode(how))

        undo = self._context_action(menu, CONTEXT_UNDO, self.document().isUndoAvailable())
        undo.triggered.connect(lambda _checked=False: self.undo())
        redo = self._context_action(menu, CONTEXT_REDO, self.document().isRedoAvailable())
        redo.triggered.connect(lambda _checked=False: self.redo())
        menu.addSeparator()

        has_selection = self.textCursor().hasSelection()
        cut = self._context_action(menu, CONTEXT_CUT, has_selection)
        cut.triggered.connect(lambda _checked=False: self.cut())
        copy = self._context_action(menu, CONTEXT_COPY, has_selection)
        copy.triggered.connect(lambda _checked=False: self.copy())
        paste = self._context_action(menu, CONTEXT_PASTE, self.canPaste())
        paste.triggered.connect(lambda _checked=False: self.paste())
        menu.addSeparator()

        comment = self._context_action(menu, CONTEXT_COMMENT, True)
        comment.triggered.connect(lambda _checked=False: self.toggle_comment(True))
        uncomment = self._context_action(menu, CONTEXT_UNCOMMENT, True)
        uncomment.triggered.connect(lambda _checked=False: self.toggle_comment(False))
        format_action = self._context_action(menu, CONTEXT_FORMAT, True)
        format_action.triggered.connect(lambda _checked=False: self.format_program())
        menu.addSeparator()

        select_all = self._context_action(menu, CONTEXT_SELECT_ALL, True)
        select_all.triggered.connect(lambda _checked=False: self.selectAll())
        return menu

    def _context_action(self, menu, text, enabled):
        """加一条带原文快捷键的菜单项（快捷键只显示，真正的按键走编辑器自己的处理）。"""
        action = menu.addAction(text)
        shortcut = CONTEXT_SHORTCUTS.get(text)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setEnabled(bool(enabled))
        return action

    def _show_context_menu(self, point):
        menu = self.build_context_menu(point)
        menu.exec_(self.viewport().mapToGlobal(point))

    def _insert_completion(self, index):
        # A label can represent several templates. Use the selected row, including
        # its exact insert text and offset, even when a program shares its name.
        row = index.data(Qt.UserRole)
        if not row or self.completer.widget() is not self:
            return
        insert = row.get("insert", row["label"])
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor,
                            self._completion_replace_prefix_len)
        text, placeholders = snippet_parser.expand_snippet(insert)
        start = cursor.selectionStart()
        cursor.insertText(text)
        self.snippet_placeholders = self._snippet_cursors(start, placeholders)
        self.current_snippet_index = -1
        if self.snippet_placeholders:
            self.snippet_mode = True
            self.next_snippet_placeholder()
            return
        self.snippet_mode = False
        try:
            back = int(row.get("offset", 0))
        except (TypeError, ValueError, OverflowError):
            back = 0
        if back > 0:
            cursor.movePosition(QTextCursor.Left, QTextCursor.MoveAnchor, back)
        self.setTextCursor(cursor)

    def _snippet_cursors(self, start, placeholders):
        """把展开时的相对位置换成整篇文档里的选区（原文在 insertCompletion 里做）。

        start 是补全文本插进文档的起点，占位符的 start/length 都相对它算。
        """
        cursors = []
        for placeholder in snippet_parser.order_placeholders(placeholders):
            first = start + placeholder["start"]
            cursor = QTextCursor(self.document())
            cursor.setPosition(first)
            cursor.setPosition(first + placeholder["length"],
                               QTextCursor.KeepAnchor)
            cursors.append(cursor)
        return cursors

    def next_snippet_placeholder(self):
        """Tab：跳到下一个占位符；越过最后一个就退出（原文 :534）。"""
        if not self.snippet_mode or not self.snippet_placeholders:
            return
        self.current_snippet_index += 1
        if self.current_snippet_index >= len(self.snippet_placeholders):
            self.snippet_mode = False
            self.snippet_placeholders = []
            self.current_snippet_index = -1
            return
        self.setTextCursor(self.snippet_placeholders[self.current_snippet_index])

    def prev_snippet_placeholder(self):
        """Shift+Tab：回上一个占位符，已经在第一个就留在原地（原文 :549）。"""
        if not self.snippet_mode or not self.snippet_placeholders:
            return
        if self.current_snippet_index > 0:
            self.current_snippet_index -= 1
        self.setTextCursor(self.snippet_placeholders[self.current_snippet_index])

    def leave_snippet_mode(self):
        """退出 snippet 模式，光标停在原处（原文用 Esc 或点别处退出）。"""
        self.snippet_mode = False
        self.snippet_placeholders = []
        self.current_snippet_index = -1

    def keyPressEvent(self, event):
        # 第 92 轮：退格 / 删除时先按住一次自动注释（原文 prepareAutoCommentForKeyEvent
        # 第 19 行，原文在 keyPressEvent 的开头调它）
        self.prepare_auto_comment_for_key(event.key())
        if self.completer and self.completer.handle_popup_key(event):
            return
        if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown,
                            Qt.Key_Return, Qt.Key_Enter):
            self.leave_snippet_mode()
        if self.snippet_mode:
            if event.key() == Qt.Key_Tab:
                self.next_snippet_placeholder()
                event.accept()
                return
            if event.key() == Qt.Key_Backtab:
                self.prev_snippet_placeholder()
                event.accept()
                return
            if event.key() == Qt.Key_Escape:
                self.leave_snippet_mode()
                event.accept()
                return
        control = event.modifiers() & Qt.ControlModifier
        if event.key() == Qt.Key_F12:          # 原文 F12 = jumpToDefinition:110
            self.jump_to_definition()
            return
        # 原文 keyPressEvent:697 —— Alt+Left / Alt+Right 走导航历史
        # （原文的 navigation_modifiers 是 Alt 或 Meta，Meta 给 macOS 的 Command 用）
        navigation_modifiers = Qt.AltModifier | Qt.MetaModifier
        if event.modifiers() & navigation_modifiers and event.key() == Qt.Key_Left:
            self.navigation_history_requested.emit("back")
            event.accept()
            return
        if event.modifiers() & navigation_modifiers and event.key() == Qt.Key_Right:
            self.navigation_history_requested.emit("forward")
            event.accept()
            return
        if control and event.key() in (Qt.Key_Up, Qt.Key_Down):
            step = 1 if event.key() == Qt.Key_Up else -1
            self.set_font_px(self.font_px + step)
            self.modified_changed.emit()
            return
        super().keyPressEvent(event)
        if not self.completer or control:
            return
        typed = event.text()
        if not typed and event.modifiers() & Qt.ShiftModifier:
            return
        if (not typed or event.modifiers() & (Qt.AltModifier | Qt.MetaModifier)
                or typed[-1] in "~@#$%^&*()+{}|\"<>?,./;'[]=" or not self._text_under_cursor()):
            self.completer.popup().hide()
            return
        self._show_completions()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.set_font_px(self.font_px + (1 if delta > 0 else -1))
                self.modified_changed.emit()
            return
        super().wheelEvent(event)

    # -- editing helpers --------------------------------------------------
    def toggle_comment(self, comment=True):
        cursor = self.textCursor()
        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        doc = self.document()
        first = doc.findBlock(start).blockNumber()
        last = doc.findBlock(end).blockNumber()
        self.beginEditBlock = True
        edit = self.textCursor()
        for number in range(first, last + 1):
            block = doc.findBlockByNumber(number)
            text = block.text()
            if not text.strip():
                continue
            edit.setPosition(block.position())
            edit.movePosition(QTextCursor.StartOfBlock, QTextCursor.KeepAnchor)
            if comment and not text.lstrip().startswith(COMMENT_MARKERS):
                edit.insertText("! ")
            elif not comment and text.lstrip().startswith(COMMENT_MARKERS):
                stripped = text.lstrip()
                index = len(text) - len(stripped)
                remove = 2 if stripped.startswith("! ") else 2
                edit.setPosition(block.position() + index)
                edit.movePosition(QTextCursor.Right, QTextCursor.KeepAnchor, remove)
                edit.removeSelectedText()

    def goto_line(self, line, column=0):
        block = self.document().findBlockByNumber(max(0, line - 1))
        if not block.isValid():
            return
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.Right, QTextCursor.MoveAnchor, column)
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()

    def format_program(self):
        text = self.toPlainText()
        saved = lsfile.to_save(text)
        shown = lsfile.to_display(saved)
        # 原文 core/formatter.py 的 FanucFormatter.format（第 73 行）：
        # 只在 /MN … /POS 之间加缩进，所以必须放在 to_display 之后 ——
        # to_display 会把每行重写成「两个空格 + 命令」，会把缩进抹掉。
        # format() 只算层级（第 0 层不加），显示那两个空格由 _display_indent 补回来。
        formatted = _display_indent(formatter.format_text(shown))
        if formatted != text:
            cursor = self.textCursor()
            position = cursor.position()
            # 原文 formatCode（editor_parts/mixins/edit_action_mixin.py 第 129 行）
            # 换完文字还把竖直滚动条搬回去，视线不跳
            scroll = self.verticalScrollBar().value()
            self.setPlainText(formatted)
            cursor = self.textCursor()
            cursor.setPosition(min(position, len(formatted)))
            self.setTextCursor(cursor)
            self.verticalScrollBar().setValue(scroll)

    def find(self, needle, forward=True, case=False, select=True):
        if not needle:
            return 0, 0
        haystack = self.toPlainText()
        flags = 0 if case else re.IGNORECASE
        matches = [m.start() for m in re.finditer(re.escape(needle), haystack, flags)]
        if not matches:
            return 0, 0
        cursor = self.textCursor()
        here = cursor.selectionStart()
        index = None
        if forward:
            for position in matches:
                if position > here - (0 if select else 1):
                    index = position
                    break
            if index is None:
                index = matches[0]
        else:
            for position in reversed(matches):
                if position < here:
                    index = position
                    break
            if index is None:
                index = matches[-1]
        if select:
            cursor.setPosition(index)
            cursor.setPosition(index + len(needle), QTextCursor.KeepAnchor)
            self.setTextCursor(cursor)
            self.centerCursor()
        return matches.index(index) + 1, len(matches)

    def replace_current(self, needle, replacement, case=False):
        cursor = self.textCursor()
        if cursor.hasSelection():
            if cursor.selectedText().lower() == needle.lower() or case:
                cursor.insertText(replacement)
        self.find(needle, True, case)

    def replace_every(self, needle, replacement, case=False):
        if not needle:
            return 0
        text = self.toPlainText()
        flags = 0 if case else re.IGNORECASE
        new_text, count = re.subn(re.escape(needle), replacement.replace("\\", "\\\\"),
                                  text, flags=flags)
        if count:
            position = self.textCursor().position()
            self.setPlainText(new_text)
            cursor = self.textCursor()
            cursor.setPosition(min(position, len(new_text)))
            self.setTextCursor(cursor)
        return count

    # -- 查找替换 ---------------------------------------------------------
    # 原文 app/ui/editor_parts/mixins/search_mixin.py:11 的 SearchMixin（21 个代码对象，
    # 从 .pyc 的代码对象表里逐个读出来的）。方法名、参数个数、报错文案都照原文；
    # 上面那三个 find / replace_current / replace_every 是早先的临时写法，留着给老
    # 调用方，新代码走下面这一套。
    def initSearch(self):
        """ 初始化查找替换（原文 search_mixin.py:14）。

        原文在这里 new 一个查找条再连六条信号；复刻的查找条是编辑区那一条共用的，
        所以这里只干和编辑器自己有关的活：清三个状态、把「光标一动就清进度」接上、
        关条子时清高亮。
        """
        self.find_selections = []
        self._find_progress = 0
        self._selecting_find_match = False
        if not getattr(self, "_find_progress_hooked", False):
            # 原文 14 行末尾先 hasattr 判一下，再连 cursorPositionChanged
            if hasattr(self, "cursorPositionChanged"):
                self.cursorPositionChanged.connect(self._resetFindProgress)
            self._find_progress_hooked = True
        if self.findBar is not None and hasattr(self.findBar, "closed"):
            # 六条信号里五条在编辑区那层接（共用一条条子），这条跟着编辑器走
            try:
                self.findBar.closed.disconnect(self.clearFindHighlights)
            except TypeError:
                pass
            self.findBar.closed.connect(self.clearFindHighlights)
        self._refresh_extra_selections()

    def _resetFindProgress(self):
        """ 用户手动移动光标后，允许从当前位置重新匹配（原文 34 行）。"""
        if self._selecting_find_match:
            return
        self._find_progress = 0

    def _setSearchError(self, message):
        """ 把查找串的问题显示在查找条上（原文 39 行）。"""
        bar = getattr(self, "findBar", None)
        if bar is not None and hasattr(bar, "setPatternError"):
            bar.setPatternError(message)

    def _setReplacementError(self, message):
        """ 把替换串的问题显示在查找条上（原文 44 行）。"""
        bar = getattr(self, "findBar", None)
        if bar is not None and hasattr(bar, "setReplacementError"):
            bar.setReplacementError(message)

    def _normalizeSearchText(self, text, strip=False):
        """ 统一换行（原文 103 行）：CRLF、单 CR、段分隔符 U+2029 全换成 \\n。"""
        if not isinstance(text, str):
            return ""
        text = (text.replace("\r\n", "\n").replace("\r", "\n")
                .replace("\u2029", "\n"))
        return text.strip() if strip else text

    def _buildSearchPattern(self, text, case_sensitive=False, regex_enabled=False):
        """ 把查找框里的字编成正则（原文 109 行），编不出来就返回 None 并报错。

        三条路，按原文常量池的顺序：整段正好是个监控项（DIN[3] 这种）就走
        monitortoken 的那条正则（序号后允许 :注释）；开了正则就原样 compile；
        否则按空白切段，段与段之间允许任意空白（原文的 (\\s+) / \\s+ 两步）。
        """
        text = self._normalizeSearchText(text, strip=True)
        if not text:
            self._setSearchError("")
            return None
        flags = re.MULTILINE | re.DOTALL | (0 if case_sensitive else re.IGNORECASE)
        token = monitortoken.parse_monitor_token(text)
        if token is not None and not regex_enabled:
            return monitortoken.build_monitor_token_search_pattern(token)
        if regex_enabled:
            try:
                return re.compile(text, flags)
            except re.error as exc:
                self._setSearchError("正则表达式无效：" + str(exc))
                return None
        pieces = []
        for piece in re.split(r"(\s+)", text):
            if not piece:
                continue
            if piece.isspace():
                pieces.append(r"\s+")
            else:
                pieces.append(re.escape(piece))
        try:
            return re.compile("".join(pieces), flags)
        except re.error as exc:
            self._setSearchError("正则表达式无效：" + str(exc))
            return None

    def _findNextMatch(self, pattern, content, *, start=0):
        """ 从 start 起的下一个命中，返回 (起, 止)，没有就 None（原文 149 行）。"""
        match = pattern.search(content, max(0, start))
        if match is None:
            return None
        return (match.start(), match.end())

    def _findPreviousMatch(self, pattern, content, *, end=None):
        """ end 之前的最后一个命中（原文 155 行）；end 不给就是整篇的最后一个。"""
        if end is None:
            end = len(content)
        found = None
        for match in pattern.finditer(content):
            if match.start() >= end:
                break
            found = (match.start(), match.end())
        return found

    def _selectMatch(self, start, end):
        """ 选中一处命中并滚到能看见（原文 168 行）。"""
        self._selecting_find_match = True
        try:
            cursor = self.textCursor()
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.KeepAnchor)
            self.setTextCursor(cursor)
            if hasattr(self, "ensurePositionVisible"):
                self.ensurePositionVisible(start)
            else:
                self.ensureCursorVisible()
        finally:
            self._selecting_find_match = False

    def _find(self, text, case_sensitive=False, regex_enabled=False, backward=False):
        """ 找一处并选中它（原文 57 行）。

        返回值照原文只可能是 0..3：0 没找到、1 找到了、2 向后绕回到开头、
        3 向前绕回到末尾。哪个数对应哪一种是从常量池里的 0/1/2/3 推的（estimated）。
        """
        pattern = self._buildSearchPattern(text, case_sensitive, regex_enabled)
        if pattern is None:
            return 0
        content = self.toPlainText()
        cursor = self.textCursor()
        if cursor.hasSelection():
            start, end = cursor.selectionStart(), cursor.selectionEnd()
        else:
            start = end = cursor.position()
        # 原文 _find_progress：连着查、光标又没选中东西时往后挪一格，免得原地打转
        step = 1 if (self._find_progress and not cursor.hasSelection()) else 0
        bounds = None
        code = 0
        if backward:
            bounds = self._findPreviousMatch(pattern, content, end=max(0, start - step))
            if bounds is not None:
                code = 1
            else:
                bounds = self._findPreviousMatch(pattern, content)
                code = 3 if bounds is not None else 0
        else:
            bounds = self._findNextMatch(pattern, content, start=end + step)
            if bounds is not None:
                code = 1
            else:
                bounds = self._findNextMatch(pattern, content, start=0)
                code = 2 if bounds is not None else 0
        if bounds is None:
            return 0
        self._selectMatch(bounds[0], bounds[1])
        self._find_progress += 1
        return code

    def findNext(self, text, case_sensitive=False, regex_enabled=False):
        """ 查找下一个（原文 24 行）。"""
        return self._find(text, case_sensitive, regex_enabled, backward=False)

    def findPrev(self, text, case_sensitive=False, regex_enabled=False):
        """ 查找上一个（原文 29 行）。"""
        return self._find(text, case_sensitive, regex_enabled, backward=True)

    def _selectionMatch(self, text, case_sensitive=False, regex_enabled=False):
        """ 选中的这段正好是一个命中就返回那个 match，否则 None（原文 182 行）。

        注意选中区里的换行在 Qt 里是 U+2029，要先换回 \\n 才能和正则对上。
        """
        cursor = self.textCursor()
        if not cursor.hasSelection():
            return None
        pattern = self._buildSearchPattern(text, case_sensitive, regex_enabled)
        if pattern is None:
            return None
        return pattern.fullmatch(cursor.selectedText().replace("\u2029", "\n"))

    def _selectionMatchesSearch(self, text, case_sensitive=False, regex_enabled=False):
        """ 同上，只要真假（原文 194 行）。"""
        return bool(self._selectionMatch(text, case_sensitive, regex_enabled))

    def _expandReplacement(self, replacement, match=None, text=""):
        """ 展开替换串里的 \\1、\\g<name>（原文 197 行）。

        没开正则（match 为 None）时替换串就是个普通字串，原样返回。
        """
        if match is None:
            return replacement
        try:
            return match.expand(replacement)
        except (re.error, IndexError, ValueError) as exc:
            self._setReplacementError("替换表达式无效：" + str(exc))
            return None

    def replace(self, text, replacement, case_sensitive=False, regex_enabled=False):
        """ 替换当前选中并查找下一个（原文 211 行）。"""
        cursor = self.textCursor()
        match = self._selectionMatch(text, case_sensitive, regex_enabled)
        if match is not None:
            expanded = self._expandReplacement(replacement, match, text)
            if expanded is None:
                return 0
            cursor.insertText(expanded)
        return self.findNext(text, case_sensitive, regex_enabled)

    def replaceAll(self, text, replacement, case_sensitive=False, regex_enabled=False):
        """ 全部替换（原文 234 行），返回换掉几处。

        一次 beginEditBlock 包住所有改动，撤销是一步回去；从后往前换，前面的位置
        才不会因为长度变化而错位。原文在这儿弹一句 InfoBar，复刻把这句话放进
        self.replace_message，由编辑区走主窗的状态条说出去。
        """
        self.replace_message = ""
        pattern = self._buildSearchPattern(text, case_sensitive, regex_enabled)
        if pattern is None:
            return 0
        content = self.toPlainText()
        matches = list(pattern.finditer(content))
        self.highlightAllMatches(text, case_sensitive, regex_enabled)
        if not matches:
            self.replace_message = "本次共替换了 0 条，未找到匹配内容。"
            return 0
        expanded = []
        for match in matches:
            value = self._expandReplacement(replacement, match, text)
            if value is None:
                return 0
            expanded.append(value)
        cursor = self.textCursor()
        cursor.beginEditBlock()
        for match, value in reversed(list(zip(matches, expanded))):
            cursor.setPosition(match.start())
            cursor.setPosition(match.end(), QTextCursor.KeepAnchor)
            cursor.insertText(value)
        cursor.endEditBlock()
        self._find_progress = 0
        # 复刻新增：换完再刷一遍高亮（原文靠查找框的 textChanged 自己再走一次）
        self.highlightAllMatches(text, case_sensitive, regex_enabled)
        self.replace_message = "本次共替换了 %d 条。" % len(matches)
        return len(matches)

    def highlightAllMatches(self, text, case_sensitive=False, regex_enabled=False):
        """ 把全部命中一起点亮（原文 286 行）。

        原文是先清 find_selections、再刷一遍当前行（旧高亮就随这一刷没了），
        有新串就再补一层半透明底色。深色 80、浅色 100 的透明度是从常量池读到的；
        三个颜色通道只读得出 255 和 0，纯黄与纯红都合得上，取纯黄（红色在本程序里
        专门表示出错），这一处标 estimated。
        """
        self.find_selections = []
        self._refresh_extra_selections()        # 原文这一句叫 highlightCurrentLine()
        pattern = self._buildSearchPattern(text, case_sensitive, regex_enabled)
        if pattern is None:
            return
        fill = QColor(255, 255, 0, 80) if self.dark else QColor(255, 255, 0, 100)
        content = self.toPlainText()
        document = self.document()
        for match in pattern.finditer(content):
            if match.end() <= match.start():
                continue        # 复刻新增：正则写出了空匹配时别把整篇点亮
            selection = QTextEdit.ExtraSelection()
            selection.format.setBackground(fill)
            cursor = QTextCursor(document)
            cursor.setPosition(match.start())
            cursor.setPosition(match.end(), QTextCursor.KeepAnchor)
            selection.cursor = cursor
            self.find_selections.append(selection)
        self._refresh_extra_selections()

    def clearFindHighlights(self):
        """ 清除查找高亮（原文 315 行）。"""
        self.find_selections = []
        self._refresh_extra_selections()

    def match_count(self, text, case_sensitive=False, regex_enabled=False):
        """ # 复刻新增：给查找条的「第几个/共几个」用的，返回 (第几个, 共几个)。"""
        pattern = self._buildSearchPattern(text, case_sensitive, regex_enabled)
        if pattern is None:
            return 0, 0
        spans = [(m.start(), m.end()) for m in pattern.finditer(self.toPlainText())
                 if m.end() > m.start()]
        if not spans:
            return 0, 0
        here = self.textCursor().selectionStart()
        index = 1
        for number, (start, _end) in enumerate(spans, 1):
            if start <= here:
                index = number
        return index, len(spans)


def _text_width(font_metrics, text):
    """文字宽度；Qt 5.11 以后是 horizontalAdvance，老版本退回 width（原文同款判断）。"""
    if hasattr(font_metrics, "horizontalAdvance"):
        return font_metrics.horizontalAdvance(text)
    return font_metrics.width(text)


class _EditorCompleter(QCompleter):
    """Keep keyboard navigation and mouse activation on the same model index."""

    def handle_popup_key(self, event):
        popup = self.popup()
        if not popup.isVisible():
            return False
        key = event.key()
        index = popup.currentIndex()
        if key in (Qt.Key_Up, Qt.Key_Down):
            count = popup.model().rowCount()
            if count:
                step = 1 if key == Qt.Key_Down else -1
                row = (index.row() + step) % count if index.isValid() else (0 if step > 0 else count - 1)
                self.select_row(row)
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
            if index.isValid():
                self.activated[QModelIndex].emit(index)
            popup.hide()
        elif key in (Qt.Key_Escape, Qt.Key_Backtab):
            popup.hide()
        else:
            return False
        event.accept()
        return True

    def select_row(self, row):
        self.setCurrentRow(row)
        popup = self.popup()
        current = popup.model().index(row, 0)
        popup.setCurrentIndex(current)
        popup.scrollTo(current)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and self.handle_popup_key(event):
            return True
        return super().eventFilter(obj, event)


class _CompletionPopup(QListView):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setUniformItemSizes(True)
        self.setFont(QFont("Segoe UI", 10))
        self.footer = QLabel(COMPLETION_FOOTER_TEXT, self)
        self.footer.setObjectName("completionFooter")
        self.footer.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.footer.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setViewportMargins(0, 0, 0, COMPLETION_FOOTER_HEIGHT)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.footer.setGeometry(0, self.height() - COMPLETION_FOOTER_HEIGHT,
                                self.width(), COMPLETION_FOOTER_HEIGHT)
        self.footer.raise_()

    def apply_theme(self, dark):
        self.setProperty("is_dark_theme", bool(dark))
        bg, fg, hint, bar, hover = (
            ("#46484A", "#D4D4D4", "#AEB4BA", "#72777D", "#8A9096") if dark else
            ("#E0E0E0", "#000000", "#666666", "#A8A8A8", "#8F8F8F"))
        self.setStyleSheet(f"""
            QListView {{ background: {bg}; color: {fg}; border: none;
                         border-radius: 4px; outline: none; padding: 0; }}
            QLabel#completionFooter {{ background: {bg}; color: {hint};
                                      padding-left: 10px; font-size: 10px; }}
            QScrollBar:vertical {{ width: 8px; background: {bg}; margin: 0; border: none; }}
            QScrollBar::handle:vertical {{ background: {bar}; min-height: 24px;
                                           border-radius: 2px; margin: 2px; }}
            QScrollBar::handle:vertical:hover {{ background: {hover}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0; border: none; background: transparent; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: {bg}; }}
        """)

    def show_matches(self, editor, prefix, count):
        # Place the list under the first typed character, flipping above near the screen edge.
        rect = editor.cursorRect()
        top = editor.viewport().mapToGlobal(rect.topLeft())
        bottom = editor.viewport().mapToGlobal(rect.bottomLeft())
        screen = QApplication.screenAt(bottom) or editor.screen()
        area = screen.availableGeometry().adjusted(4, 4, -4, -4)
        option = self.viewOptions()
        model = self.model()
        delegate = self.itemDelegate()
        row_h = delegate.sizeHint(option, model.index(0, 0)).height()
        width = max(delegate.sizeHint(option, model.index(i, 0)).width() for i in range(count))
        if count > 10:
            width += self.verticalScrollBar().sizeHint().width()
        hint_width = _text_width(self.footer.fontMetrics(), self.footer.text()) + 16
        width = min(area.width(), max(width + 20, hint_width))
        height = min(count, 10) * row_h + COMPLETION_FOOTER_HEIGHT
        x = bottom.x() - _text_width(editor.fontMetrics(), prefix)
        x = max(area.left(), min(x, area.right() - width + 1))
        below = area.bottom() - bottom.y() - 1
        above = top.y() - area.top() - 2
        flip = below < height and above > below
        height = min(height, max(row_h + COMPLETION_FOOTER_HEIGHT, above if flip else below))
        y = top.y() - height - 2 if flip else bottom.y() + 2
        y = max(area.top(), min(y, area.bottom() - height + 1))
        self.setFixedSize(width, height)
        rect.setWidth(width)
        editor.completer.complete(rect)
        self.move(x, y)


class _CompletionModel(QAbstractListModel):
    """补全列表的模型：左边那段字走 DisplayRole，整条记录走 UserRole。

    原文 CompletionManager 的条目本身就是字典，弹出框取 DisplayRole 当左边、取
    UserRole 里的 'desc' 当右边（completer_delegate.py:12 的 paint）。
    """

    def __init__(self, rows=None, parent=None):
        super().__init__(parent)
        self.reset_rows(rows)

    def reset_rows(self, rows):
        self.beginResetModel()
        self._ordered = sorted(rows or (), key=completion_items.priority, reverse=True)
        self._labels = {item["label"].casefold() for item in self._ordered}
        self._rows = self._ordered
        self._exact = None
        self.endResetModel()

    def rank(self, prefix):
        # Stable order within a priority. Only exact matches need to move when typing.
        folded = prefix.casefold()
        exact = folded if folded and folded in self._labels else None
        if self._exact == exact:
            return
        self.beginResetModel()
        self._exact = exact
        self._rows = (sorted(self._ordered, key=lambda row: row["label"].casefold() != exact)
                      if exact else self._ordered)
        self.endResetModel()

    def rows(self):
        return list(self._rows)

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        row = self._rows[index.row()]
        if role in (Qt.DisplayRole, Qt.EditRole):
            return row["label"]
        if role == Qt.UserRole:
            return row
        if role == Qt.ToolTipRole:
            return row.get("desc") or row["label"]
        return None


class CompleterDelegate(QStyledItemDelegate):
    """原文 app/ui/editor_parts/completer_delegate.py:4 的 CompleterDelegate。

    左边 label、右边 desc（灰色、右对齐），哪段放不下就用省略号；选中行自己铺底色，
    深浅主题各一套颜色（常量照抄在 completion_items.COMPLETER_COLORS）。
    """

    def paint(self, painter, option, index):
        label = index.data(Qt.DisplayRole) or ""
        row = index.data(Qt.UserRole)
        desc = ""
        if isinstance(row, dict):
            desc = row.get("desc") or ""
        selected = bool(option.state & QStyle.State_Selected)
        dark = True
        widget = getattr(option, "widget", None)
        if widget is not None:
            flag = widget.property("is_dark_theme")
            if flag is not None:
                dark = bool(flag)
        palette = completion_items.colours(dark, selected)
        metrics = option.fontMetrics
        painter.save()
        rect = option.rect
        if palette["bg"]:
            painter.fillRect(rect, QColor(palette["bg"]))
        pad = completion_items.ROW_PADDING_H
        gap = completion_items.DESC_GAP
        inner = rect.adjusted(pad, 0, -pad, 0)
        room = max(0, inner.width())
        desc_text = ""
        desc_width = 0
        if desc:
            label_width = _text_width(metrics, label)
            desc_width = min(_text_width(metrics, desc) + 8,
                             max(0, room - min(label_width, room // 2) - gap))
            desc_text = metrics.elidedText(desc, Qt.ElideRight, desc_width)
        label_room = max(0, room - (desc_width + gap if desc else 0))
        label_text = metrics.elidedText(label, Qt.ElideRight, label_room)
        label_colour = QColor(palette["label"]) if palette["label"] \
            else option.palette.text().color()
        painter.setPen(label_colour)
        painter.drawText(QRect(inner.left(), inner.top(), label_room, inner.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, label_text)
        if desc_text:
            painter.setPen(QColor(palette["desc"]))
            painter.drawText(
                QRect(inner.right() - desc_width, inner.top(), desc_width,
                      inner.height()),
                Qt.AlignRight | Qt.AlignVCenter, desc_text)
        painter.restore()

    def sizeHint(self, option, index):
        label = index.data(Qt.DisplayRole) or ""
        row = index.data(Qt.UserRole)
        desc = ""
        if isinstance(row, dict):
            desc = row.get("desc") or ""
        metrics = option.fontMetrics
        height = completion_items.row_height(metrics.height())
        width = completion_items.row_width(_text_width(metrics, label),
                                           _text_width(metrics, desc))
        return QSize(width, height)


# ------------------------------------------------------------------- editor area
class EditorArea(editortabsmixin.EditorManagerTabsMixin,
                 editornavigation.EditorManagerNavigationMixin,
                 editormanager.EditorManagerMixin,
                 QWidget):
    active_changed = pyqtSignal()
    problems_changed = pyqtSignal(list)
    status_message = pyqtSignal(str)
    open_program_requested = pyqtSignal(str)
    # 第 84 轮：原文 EditorManager 类体上那个十个信号，名字逐字照抄（清单见
    # editormanager.EDITOR_MANAGER_SIGNALS）。原文它们挂在 EditorManager 这个
    # QWidget 上；PyQt 的信号只能挂在 QObject 子类，所以声明在这里。已有的那几个
    # 小写/复刻名信号照旧发，主窗连的是那几条，别动。
    saveFileRequested = pyqtSignal()
    refreshFileRequested = pyqtSignal()
    uploadFileRequested = pyqtSignal()
    compareFileRequested = pyqtSignal()
    programCallersRequested = pyqtSignal()
    splitRequested = pyqtSignal()
    splitViewRequested = pyqtSignal()
    moveToOtherPaneRequested = pyqtSignal()
    tabsChanged = pyqtSignal()
    # 第 79 轮：导航历史一变就喊一声（原文 EditorManagerNavigationMixin 里
    # 每次 clear / record / navigate 之后都 emit navigationHistoryChanged）
    navigationHistoryChanged = pyqtSignal()
    # 复刻新增：把当前标签页右键菜单的两件事转出去
    open_monitor_token_requested = pyqtSignal(str)
    reference_requested = pyqtSignal(str, str)
    # 复刻新增：转至定义——一条给主窗去开程序，一条去弹原文那种 InfoBar
    program_navigation_requested = pyqtSignal(str, str)
    navigation_message = pyqtSignal(str, str)
    # 复刻新增（第 58 轮）：标签右键菜单的另外三件事，转给主窗去做
    #   上传/保存/重新获取当前程序：原文是页工具栏那三个按钮，菜单只转发
    #   （_triggerPageToolbarAction，editor_manager_context_menu_mixin.py:258）
    #   查找调用位置：原文 emit programCallersRequested，这里带上 route_key
    notice_requested = pyqtSignal(str, str, int)     # 标题、正文、毫秒
    page_action_requested = pyqtSignal(str, str)     # 动作名、route_key
    program_callers_requested = pyqtSignal(str)      # route_key
    # 复刻新增（第 65 轮）：页工具栏第四条按钮「比较程序版本」→ 原文 mainwindow_file_action.py
    # 的 onCompareFileRequested 接住它，开比较窗口
    compare_file_requested = pyqtSignal(str)         # route_key
    # 第 150 轮：页工具栏最后两个按钮（原文 btnFormat / btnDiagnostics）
    #   format  —— 原文 btnFormat.clicked 直连该页的 editor.formatCode，复刻由
    #              format_current 在编辑区这边就地办（没有主窗什么事）
    #   diagnostics —— 原文是 toggleDiagnosticsPanel（开合问题面板），复刻的面板在
    #              窗口那边，所以这条信号转给主窗
    diagnostics_requested = pyqtSignal()
    # 主窗挂上来的回调：这个页动作现在能不能点（原文 _isPageToolbarActionEnabled）
    page_action_state = None

    def __init__(self, dark=True, font_px=16, show_numbers=True, parent=None):
        super().__init__(parent)
        self.dark = dark
        self.font_px = font_px
        self.show_numbers = show_numbers
        self.dim_comments = False
        # 背景图片四张卡的当前值，新建的标签页也照这套来（# 复刻新增）
        self.background_path = ""
        self.background_opacity = 20
        self.background_fit = "cover"
        self.background_overlay = False
        self.change_markers = True        # 原程序 Editor/ChangeMarkers，默认开
        self.auto_fold = False            # 原程序 Editor/AutoFoldNonCode，默认关
        self.documents = []
        # 第 92 轮：寄存器注释缓存是「窗口一份、所有标签页共用」的——原文挂在
        # CompletionManager 这个类上（类级 REGISTER_MAP），复刻放在 EditorArea 上。
        self.register_comments = alarmcomments.RegisterComments()

        self.tabs = EditorTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setMovable(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setElideMode(Qt.ElideRight)
        # 第 141 轮：原文的标签栏**没有**左右滚动按钮 —— 它是 tab_view.py 第 328 行的
        # SingleDirectionScrollArea，第 372–373 行把横竖两条滚动条都钉成
        # Qt.ScrollBarAlwaysOff，整份文件里也找不到 ScrollButton 这种名字（数过：0 处）。
        # 装不下时原文是「挤」：第 463 行不滚动就把每个标签的下限压到 64（第 350 行），
        # 一路挤到挤不下就溢出栏外；真滚起来（第 346 行那面旗）才把下限提到 240（第 349 行）。
        # Qt 的 QTabBar 默认会在这时露出两个 24×46 的箭头（第 141 轮实测：11 格起露，
        # 落在栏右端 970 / 993），那对东西原程序里没有，所以这里关掉 —— 关掉之后装不下
        # 就只剩「最后一格被裁掉」，跟原文一样没有按钮。
        self.tabs.setUsesScrollButtons(False)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        # 第 80 轮：原文把 tabBar.tabMoved 连到 onTabMoved（第 125 行），
        # 拖完把 route_key 跟着换位；复刻这里同样接上，文档列表与 stack 一起挪。
        self.tabs.tabMoved.connect(self.onTabMoved)
        self.tabs.tabCloseRequested.connect(
            lambda index: self.close_tab(index, confirm=True))
        # # 复刻新增：标签右键菜单（原文 editor_manager_context_menu_mixin.py:showTabContextMenu）
        self.tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self._show_tab_menu)
        # 第 84 轮：原文 EditorManager.__init__ 里那支「下一拍再刷样式」的定时器，
        # 以及对 TabBar 的几项设定（可拖动、可滚、手柄颜色、不要加号按钮）现在由
        # editormanager 这个模块管，跟原文同一份代码路径。
        self.init_editor_manager_style()
        editormanager.EditorManagerMixin.configure_tab_bar(self.tabs, dark)

        # 复刻新增：后退/前进到上一个位置（原文 NavigationHistory 每个面板一条，
        # 默认 100 条；按钮摆在标签栏右端，有历史才露出来）
        self.history = navigation.NavigationHistory()
        # 第 79 轮：原文这层是 EditorManagerNavigationMixin 的 _navigation_histories +
        # _navigation_history_active（一个面板按视图分几条链，默认停在第 0 条）；
        # 复刻一个面板一个视图，所以列表里就这一条。history 这个赋值同时把它填进去。
        self.navigationHistoryChanged.connect(self._refresh_history_buttons)
        self.btn_nav_back = self._build_history_button(NAV_BACK_TEXT, NAV_BACK_TOOLTIP)
        self.btn_nav_forward = self._build_history_button(NAV_FORWARD_TEXT,
                                                         NAV_FORWARD_TOOLTIP)
        self.btn_nav_back.clicked.connect(self.navigate_back)
        self.btn_nav_forward.clicked.connect(self.navigate_forward)
        self.tab_row = QHBoxLayout()
        self.tab_row.setContentsMargins(0, 0, 0, 0)
        self.tab_row.setSpacing(0)
        self.tab_row.addWidget(self.tabs, 1)
        # 第 148 轮：后退 / 前进搬进页工具栏（原文 editor_page.py:22 的 toolBar 里就有
        # 这一对，标签栏里没有），tab_row 从此只摆标签。

        self.stack = QStackedWidget()
        # 原文 EditorManagerTabsMixin.updateEditorsProgramList（第 642 行）把三份
        # 名单记在 cached_programs / cached_pc_programs / cached_macros 上，
        # mainwindow_sync.py:118 onPcProgramsFetched 会回头读 cached_programs 当
        # TP 名单，所以这三个名字照抄。
        self.cached_programs = []
        self.cached_pc_programs = []
        self.cached_macros = []
        self.welcome = self._build_welcome()
        self.stack.addWidget(self.welcome)

        self.find_bar = FindBar()
        self.find_bar.setVisible(False)
        self.find_bar.search_next.connect(self._find)
        self.find_bar.search_highlight.connect(self._highlight)
        self.find_bar.replace_one.connect(self._replace)
        self.find_bar.replace_all.connect(self._replace_all)

        # # 复刻新增：第 55 轮——一块面板里的东西先装进 primary_holder，外面那一层
        # 就是原文的 vLayout。只有一块的时候 holder 直接摆在 vLayout 里，画面跟以
        # 前逐像素一样；要拆的时候才把 holder 挪进 QSplitter（原文
        # editor_workspace.py 的 _buildSplitLayout 也是 vLayout.removeWidget 再
        # splitter.addWidget，手柄 1 像素、不许折叠，第二块最小宽 240）。
        self._init_split_state()
        self.primary_holder = QWidget(self)
        holder_layout = QVBoxLayout(self.primary_holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setSpacing(0)
        holder_layout.addLayout(self.tab_row)
        # 页工具栏（第 148 轮）：原文每个编辑页面顶上这一条，取值见 pagebar.py 与 §119
        self.page_bar = pagebar.PageToolBar(self)
        self.page_bar.set_action_names({
            "upload": TAB_MENU_UPLOAD_CURRENT, "save": TAB_MENU_SAVE_CURRENT,
            "sync": TAB_MENU_REFRESH_CURRENT, "compare": TAB_MENU_COMPARE})
        self.page_bar.attach_navigation(self.btn_nav_back, self.btn_nav_forward)
        self.page_bar.action_requested.connect(self.on_tab_context_action)
        # 第 149 轮：第五个按钮「语法」是个开关，单独一条信号（原文 btnSyntax）
        self.page_bar.syntax_requested.connect(self.toggle_syntax)
        # 第 150 轮：栏尾两个按钮
        self.page_bar.format_requested.connect(self.format_current)
        self.page_bar.diagnostics_requested.connect(self.diagnostics_requested.emit)
        self.page_bar.setVisible(False)
        holder_layout.addWidget(self.page_bar)
        self.tabs.currentChanged.connect(self._sync_page_bar)
        holder_layout.addWidget(self.find_bar)
        holder_layout.addWidget(self.stack, 1)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._layout.addWidget(self.primary_holder, 1)
        self._update_tab_visibility()

    def _build_history_button(self, text, tooltip):
        """标签栏右端那个小箭头按钮（原文 editor_page.py:355 的一对按钮）。"""
        button = QToolButton(self)
        button.setText(text)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setAutoRaise(True)
        button.setFocusPolicy(Qt.NoFocus)
        button.setCursor(Qt.PointingHandCursor)
        button.setVisible(False)
        return button

    def _refresh_history_buttons(self):
        """按钮常显、能不能点由历史决定（原文 editor_page.py:384 只管 setEnabled）。"""
        has_page = bool(self.documents)
        # 第 79 轮：能不能点由原文的 canNavigateBack / canNavigateForward 回答
        # （它们看的是当前激活的那条导航链）
        back = self.canNavigateBack()
        forward = self.canNavigateForward()
        self.btn_nav_back.setVisible(has_page)
        self.btn_nav_forward.setVisible(has_page)
        self.btn_nav_back.setEnabled(back)
        self.btn_nav_forward.setEnabled(forward)
        # 第 148 轮：这两个按钮已经搬进页工具栏，分隔线的显隐交给它（原文
        # setNavigationHistoryState 也是这么做的）
        bar = getattr(self, "page_bar", None)
        if bar is not None:
            bar.set_navigation_state(back, forward)

    def _route_key(self, document):
        """历史里认文件用哪个名字（原文 route_key 取 page.route_key）。"""
        if document is None:
            return ""
        return str(getattr(document, "path", "") or getattr(document, "name", "") or "")

    def _location_for(self, document, state):
        """把编辑器的位置状态补上文件名，拼成一条历史（原文第 97 行）。"""
        if document is None or state is None:
            return None
        return navigation.NavigationLocation(
            filename=str(getattr(document, "name", "") or ""),
            route_key=self._route_key(document), view_key="",
            cursor_position=state.cursor_position, cursor_anchor=state.cursor_anchor,
            vertical_scroll=state.vertical_scroll,
            horizontal_scroll=state.horizontal_scroll)

    def capture_navigation_location(self, editor=None):
        """当前面板位置的快照（原文 EditorManagerNavigationMixin:97）。

        第 79 轮起位置怎么读由 editornavigation.py 的 captureNavigationLocation 负责，
        这里只把「哪一页」换成编辑器（调用方手里一直是编辑器）。
        """
        return self.captureNavigationLocation(editor)

    def _note_navigation(self, editor, source):
        """跳转成功后记一笔：源位置进历史，目标位置成为当前项（原文第 172 行 recordNavigation）。"""
        index = self.stack.indexOf(editor)
        document = self.documents[index - 1] if 1 <= index <= len(self.documents) else None
        before = self._location_for(document, source)
        after = self._location_for(document, editor.capture_navigation_state())
        return self.recordNavigation(before, after)

    def navigate_back(self):
        """后退到当前编辑面板的上一个位置（原文 navigateBack，第 237 行）。"""
        return self.navigateBack()

    def navigate_forward(self):
        """前进到当前编辑面板的下一个位置（原文 navigateForward，第 258 行）。"""
        return self.navigateForward()

    def _step_history(self, direction):
        """旧入口，第 79 轮起转给原文那两个方法。"""
        if direction == "back":
            return self.navigateBack()
        return self.navigateForward()

    def _index_for_route_key(self, route_key):
        for index, document in enumerate(self.documents):
            if self._route_key(document) == route_key:
                return index
            if str(getattr(document, "name", "") or "") == route_key:
                return index
        return -1

    def _restore_navigation_location(self, location):
        """回到一条历史位置：切标签、摆光标、还滚动条（原文 _restoreNavigationLocation:201）。"""
        return self._restoreNavigationLocation(location)

    def _build_welcome(self):
        # 原程序的空状态页没有任何按钮（welcome_page.py），所以这里也不再挂信号；
        # 新建程序 / 打开文件夹 / 连接设备 都在资源管理器与工具栏上。
        from welcome import WelcomePage
        return WelcomePage(getattr(self, "dark", True))

    # -- documents --------------------------------------------------------
    def _sync_page_bar(self, *_args):
        """换标签就把页工具栏上的名字、能否点换过来（第 148 轮新增）。

        原程序每条页工具栏属于一个编辑页面，自己就知道自己的名字和 file_type；
        复刻这条是共用的，所以从当前文档身上把同样几样取过来。本地 / 远程的分法跟
        mainwindow.remote_document 同一条规矩：group 以「机器人：」开头的是远程。
        """
        bar = getattr(self, "page_bar", None)
        if bar is None:
            return
        documents = self.documents
        index = self.tabs.currentIndex()
        if not documents or index < 0 or index >= len(documents):
            bar.setVisible(False)
            bar.set_syntax_enabled(False)   # 第 149 轮：没有页面就没有语法视图可切
            return
        document = documents[index]
        route_key = self._route_key(document)
        name = str(getattr(document, "name", "") or "")
        local_file = not str(getattr(document, "group", "") or "").startswith(
            REMOTE_GROUP_PREFIX)
        enabled = {"compare": True}
        for kind, action in (("upload", TAB_MENU_UPLOAD_CURRENT),
                             ("save", TAB_MENU_SAVE_CURRENT),
                             ("sync", TAB_MENU_REFRESH_CURRENT)):
            enabled[kind] = self.page_action_enabled(action, route_key)
        bar.set_page(name, route_key, local_file,
                     readonly=bool(getattr(document, "readonly", False)),
                     enabled=enabled)
        # 第 149 轮：第五个按钮的状态跟着这一页的共享文档走
        program = getattr(document, "program_document", None)
        bar.set_syntax_state(bool(getattr(program, "is_ls_syntax_hidden", True)))
        bar.set_syntax_enabled(program is not None)
        bar.setVisible(True)
        # 第 150 轮：诊断按钮上的计数也跟着换页走（原文每条页工具栏都记得自己那页的数）
        self._update_diagnostics_button()

    # -- 语法视图（第 149 轮，原文 editor_page.py 的 toggleSyntax / _applySyntaxMode /
    # _applyEditorText 三件）-----------------------------------------------
    def _syntax_page(self):
        """当前这一页的（文档, 共享程序文档, 编辑器）三件套。"""
        documents = self.documents
        index = self.tabs.currentIndex()
        if not documents or index < 0 or index >= len(documents):
            return None, None, None
        document = documents[index]
        return (document, getattr(document, "program_document", None),
                self.stack.widget(index + 1))

    def _syntax_view_text(self, text, hidden):
        """一段显示文字换成另一种形式：藏语法去掉行号和分号，显示语法把它们加回去。"""
        if not text:
            return text
        return lsfile.to_display(text) if hidden else lsfile.to_save(text)

    def toggle_syntax(self):
        """页工具栏第五个按钮：LS 语法视图与纯文本视图切一刀。

        原文 EditorPage.toggleSyntax 先把编辑器里的字收回共享文档（updateFromView），
        再把 is_ls_syntax_hidden 翻过来；重填正文由 setSyntaxHidden 发出来的
        syntaxModeChanged → _applySyntaxMode 去做。
        """
        document, program, editor = self._syntax_page()
        if program is None or editor is None:
            return False
        if hasattr(program, "updateFromView"):
            program.updateFromView(editor.toPlainText(), self._route_key(document))
        program.setSyntaxHidden(
            not bool(getattr(program, "is_ls_syntax_hidden", True)))
        return True

    def _apply_syntax_mode(self, document):
        """原文 _applySyntaxMode：先把提示和图标换成新状态，再按新形式重填正文。"""
        program = getattr(document, "program_document", None)
        if program is None:
            return False
        hidden = bool(getattr(program, "is_ls_syntax_hidden", True))
        bar = getattr(self, "page_bar", None)
        current_document, _current_program, active = self._syntax_page()
        if bar is not None and current_document is document:
            bar.set_syntax_state(hidden)
        text = program.displayContent()
        editors = list(program.views() or [])
        if not editors and current_document is document and active is not None:
            editors = [active]
        for editor in editors:
            try:
                editor.is_ls_syntax_hidden = hidden   # 原文这个属性挂在页面（EditorPage）上
            except Exception:                         # noqa: BLE001
                pass
            self._fill_syntax_view(editor, program, text, hidden)
        return True

    def _fill_syntax_view(self, editor, program, text, hidden):
        """原文 _applyEditorText：换正文但不算改动，光标与滚动尽量留在原处。"""
        if editor is None or not hasattr(editor, "setPlainText"):
            return False
        if editor.toPlainText() == text:
            return False
        cursor = editor.textCursor()
        position, anchor = cursor.position(), cursor.anchor()
        vertical = editor.verticalScrollBar().value()
        horizontal = editor.horizontalScrollBar().value()
        # 底稿和会话起点记的也是「显示形式」，先跟着换，黄绿标记才不会全变
        for attr in ("baseline_text", "session_origin"):
            value = getattr(editor, attr, None)
            if isinstance(value, str) and value:
                setattr(editor, attr, self._syntax_view_text(value, hidden))
        baseline = getattr(editor, "baseline_text", None)
        if isinstance(baseline, str):
            editor.baseline = tuple(baseline.split("\n"))
        editor._suppress_auto_comment_once = True      # 换视图不是用户在敲字
        editor.setPlainText(text)
        length = editor.document().characterCount() - 1
        cursor = editor.textCursor()
        cursor.setPosition(max(0, min(anchor, length)))
        cursor.setPosition(max(0, min(position, length)), QTextCursor.KeepAnchor)
        editor.setTextCursor(cursor)
        editor.verticalScrollBar().setValue(vertical)
        editor.horizontalScrollBar().setValue(horizontal)
        editor.document().setModified(bool(getattr(program, "modified", False)))
        return True

    def _update_tab_visibility(self):
        self.tabs.setVisible(bool(self.documents))
        self._refresh_history_buttons()
        self._sync_page_bar()
        if not self.documents:
            self.stack.setCurrentWidget(self.welcome)

    # -- 分屏（# 复刻新增，第 55 轮）------------------------------------------
    # 原文 app/ui/components/editor/editor_workspace.py 把编辑区做成「一块 + 可拆出
    # 第二块」：primary_manager 是第一块，拆开时 _buildSplitLayout 把两块塞进同一个
    # QSplitter（横向 = 右侧，纵向 = 下方），secondary_manager 是第二块，split_mode
    # 记着 none / right / bottom。复刻的 EditorArea 一个人兼两个身份：主窗手里那块
    # 就是第一块，拆出来的第二块是另一个 EditorArea 实例——标签、导航历史、查找条
    # 各自一套，跟原文每块面板各有一个 EditorManager 是一个意思。
    def _init_split_state(self):
        self.primary_manager = self
        self.secondary_manager = None
        self.active_manager = self
        self.split_mode = navigation.SPLIT_MODE_NONE
        self.last_split_sizes = {}
        self._split_busy = False
        # 「上一次这个程序落在哪块面板」：route_key → 面板（原文第 56 轮那张表）
        self.preferred_open_targets = {}
        # 原文的 splitter 只在拆开时才有；这里也一样，没拆的时候是 None
        self.splitter = None

    def _make_splitter(self, direction):
        """造那个把手柄固定 1 像素、不许折叠的分隔条（原文 _buildSplitLayout）。"""
        splitter = QSplitter(Qt.Vertical if direction == navigation.SPLIT_MODE_BOTTOM
                             else Qt.Horizontal, self)
        splitter.setHandleWidth(navigation.SPLIT_HANDLE_WIDTH)
        splitter.setChildrenCollapsible(False)
        splitter.splitterMoved.connect(self._remember_split_sizes)
        return splitter

    def _panes(self):
        panes = [self]
        if self.secondary_manager is not None:
            panes.append(self.secondary_manager)
        return panes

    def _other_panes(self):
        return [pane for pane in self._panes() if pane is not self]

    def _fan_out(self, name, *args, **kwargs):
        """外观/设置类的东西也给拆出来的第二块设一遍（原文对每块面板都设）。"""
        for pane in self._other_panes():
            method = getattr(pane, name, None)
            if callable(method):
                method(*args, **kwargs)

    def has_split(self):
        """现在是不是两块（原文 hasSplit）。"""
        return self.secondary_manager is not None

    def get_managers(self):
        """全部面板，第一块在前（原文 getManagers）。"""
        return list(self._panes())

    def get_active_manager(self):
        if not self.has_split():
            return self.primary_manager
        if self.active_manager is self.secondary_manager:
            return self.secondary_manager
        return self.primary_manager

    def _set_active_manager(self, manager):
        self.active_manager = manager if manager in self._panes() else self.primary_manager
        # 第 84 轮：原文 setPaneActive —— 点了哪块面板，哪块的标签才画成「在用」的样子
        for pane in self._panes():
            setter = getattr(pane, "setPaneActive", None)
            if callable(setter):
                setter(pane is self.active_manager)
        self.active_changed.emit()

    def get_other_manager(self, manager=None):
        """另一侧那块；没拆就 None（原文 getOtherManager）。"""
        if not self.has_split():
            return None
        manager = manager if manager is not None else self.get_active_manager()
        return (self.secondary_manager if manager is self.primary_manager
                else self.primary_manager)

    # -- 「下次开在哪块面板」的记忆（# 复刻新增，第 56 轮）----------------------
    # 原文 editor_workspace.EditorWorkspace: _rememberPreferredOpenTarget 第 311 行记
    # route_key → manager；preferOpenInManager 让外面显式指定（navigation_mixin 的
    # open_target_file:503、mainwindow_file_action 的 _openExplorerFileInPreferredManager
    # :199）；打开文件前 _consumePreferredOpenTarget 取一次，取出来就 pop——所以只影响
    # 「下一次」，第二次打开就回到活动面板。
    def prefer_open_in_manager(self, route_key, manager=None):
        """把 route_key 的「下一次落在哪块面板」记成 manager（原文 preferOpenInManager）。"""
        return self._remember_preferred_open_target(route_key, manager)

    def _remember_preferred_open_target(self, route_key, manager=None):
        if not route_key:
            return False
        manager = manager if manager is not None else self.get_active_manager()
        if manager is None:
            return False
        self.preferred_open_targets[route_key] = manager
        return True

    def _consume_preferred_open_target(self, route_key):
        """取出并忘掉一条偏好（原文 _consumePreferredOpenTarget：pop，名字不分大小写）。"""
        if not route_key:
            return None
        manager = self.preferred_open_targets.pop(route_key, None)
        if manager is None and isinstance(route_key, str):
            key_fold = route_key.casefold()
            for key in list(self.preferred_open_targets.keys()):
                if isinstance(key, str) and key.casefold() == key_fold:
                    manager = self.preferred_open_targets.pop(key)
                    break
        return manager

    def preferred_pane_for(self, route_key):
        """这个文件下一次开在哪块面板：已经开着就跟它走，否则用记下的，再否则活动那块。

        原文 openFile 先 findManagerByRouteKey 找已经在的那块（跟着它走），没有再取
        偏好；两头都没有就落在活动面板。
        """
        opened = self.find_manager_by_route_key(route_key)
        if opened is not None:
            self._consume_preferred_open_target(route_key)
            return opened
        manager = self._consume_preferred_open_target(route_key)
        if manager is not None and manager in self._panes():
            return manager
        return self.get_active_manager()

    def forget_preferred_open_targets(self, manager):
        """某块面板没了，指向它的那几条记忆也一并丢掉（# 复刻新增，这条是推断）。"""
        dropped = 0
        for key in [route_key for route_key, target in self.preferred_open_targets.items()
                    if target is manager]:
            self.preferred_open_targets.pop(key, None)
            dropped += 1
        return dropped

    def tab_count(self):
        return len(self.documents)

    def has_route_key(self, route_key):
        return bool(route_key) and self._index_for_route_key(route_key) >= 0

    def find_manager_by_route_key(self, route_key):
        """这个文件在哪块面板上（原文 findManagerByRouteKey）。"""
        for pane in self._panes():
            if pane.has_route_key(route_key):
                return pane
        return None

    def ensure_split(self, direction="right"):
        """要两块了：没拆就拆出来，已经拆了就照旧（原文 ensureSplit）。"""
        if not self.has_split():
            self._build_split_layout(direction)
        return True

    def _build_split_layout(self, direction):
        """真建第二块（原文 _buildSplitLayout，第 510 行）。"""
        direction = navigation.normalise_split_direction(direction)
        secondary = EditorArea(self.dark, self.font_px, self.show_numbers)
        secondary.setMinimumWidth(navigation.SPLIT_SECONDARY_MIN_WIDTH)
        # 第二块对外的信号都并到工作区这一路，主窗照旧只连一块
        secondary.active_changed.connect(self.active_changed)
        secondary.active_changed.connect(self._handle_manager_tabs_changed)
        secondary.problems_changed.connect(self.problems_changed)
        secondary.status_message.connect(self.status_message)
        secondary.open_program_requested.connect(self.open_program_requested)
        secondary.open_monitor_token_requested.connect(self.open_monitor_token_requested)
        secondary.reference_requested.connect(self.reference_requested)
        secondary.program_navigation_requested.connect(self.program_navigation_requested)
        secondary.navigation_message.connect(self.navigation_message)
        # 外观、背景图、补全用的程序名都照第一块来
        secondary.set_dim_comments(self.dim_comments)
        secondary.set_show_numbers(self.show_numbers)
        secondary.set_change_markers(self.change_markers)
        secondary.set_auto_fold(self.auto_fold)
        secondary.set_background(self.background_path, self.background_opacity,
                                 self.background_fit, self.background_overlay)
        secondary.cached_programs = list(getattr(self, "cached_programs", []))
        secondary.cached_pc_programs = list(getattr(self, "cached_pc_programs", []))
        if getattr(self, "cached_macros", None) is not None:
            secondary.cached_macros = list(self.cached_macros)
        self.secondary_manager = secondary
        self.split_mode = direction
        # 原文：vLayout 里先摘掉第一块，再把两块放进 splitter，最后 splitter 进 vLayout
        splitter = self._make_splitter(direction)
        self.splitter = splitter
        self._layout.removeWidget(self.primary_holder)
        splitter.addWidget(self.primary_holder)
        splitter.addWidget(secondary)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        self._layout.addWidget(splitter, 1)
        self.primary_holder.show()
        secondary.show()
        # 尺寸得等这一轮布局跑完才准，原文也是 QTimer.singleShot(0, ...)
        QTimer.singleShot(0, self._apply_default_split_sizes)
        return secondary

    def _apply_default_split_sizes(self):
        """摆默认尺寸：记过的就用记过的，没记过就按 800 / 600 / 280 算一次。"""
        if not self.has_split() or self.splitter is None:
            return False
        remembered = self.last_split_sizes.get(self.split_mode)
        if remembered and len(remembered) == 2 and all(remembered):
            self.splitter.setSizes(list(remembered))
            return True
        sizes = navigation.split_default_sizes(self.split_mode, self.splitter.width(),
                                               self.splitter.height())
        self.splitter.setSizes(sizes)
        return True

    def _remember_split_sizes(self, *_args):
        """拖过手柄就记一笔，下次拆同一个方向照着摆（原文 _rememberSplitSizes）。"""
        if not self.has_split() or self.splitter is None:
            return False
        sizes = self.splitter.sizes()
        if len(sizes) == 2 and all(sizes):
            self.last_split_sizes[self.split_mode] = list(sizes)
            applog.write("[EditorArea] 记住拆分尺寸 %s: %s" % (self.split_mode, sizes),
                         "DEBUG")
            return True
        return False

    def remove_split(self, force=False):
        """收回分屏：第二块的标签全搬回第一块，然后把第二块删掉（原文 removeSplit）。"""
        if not self.has_split():
            return False
        if self._split_busy and not force:
            return False
        self._split_busy = True
        try:
            self._remember_split_sizes()
            secondary = self.secondary_manager
            self.secondary_manager = None
            self.split_mode = navigation.SPLIT_MODE_NONE
            self.active_manager = self.primary_manager
            self._move_all_pages(secondary, self)
            # 第二块没了，指向它的偏好也记不下去了（# 复刻新增，推断）
            self.forget_preferred_open_targets(secondary)
            # 原文 removeSplit：splitter 退出 vLayout、第二块销毁、第一块回到 vLayout。
            # QSplitter 自己没有 removeWidget，往 vLayout 里 addWidget 就会把它从
            # splitter 手里接过来（Qt 换父窗口时会自动从原来的布局里摘掉）。
            splitter = self.splitter
            self.splitter = None
            if splitter is not None:
                self._layout.removeWidget(splitter)
            if secondary is not None:
                secondary.setParent(None)
                secondary.deleteLater()
            self._layout.addWidget(self.primary_holder, 1)
            if splitter is not None:
                splitter.setParent(None)
                splitter.deleteLater()
            self._update_tab_visibility()
            self.active_changed.emit()
        finally:
            self._split_busy = False
        return True

    def _move_all_pages(self, source, target):
        moved = 0
        while source is not None and source.documents:
            document = source.documents[0]
            page = source.detach_page(self._route_key(document))
            if page is None:
                break
            if not target.attach_page(page, set_current=False):
                break
            moved += 1
        return moved

    def _handle_manager_tabs_changed(self):
        """标签结构变过：第二块空了就自动收回分屏（原文 _handleManagerTabsChanged）。

        收回要等这一轮事件处理完再做：这个函数常常是从第二块自己的
        `active_changed` 里被叫进来的，当场把第二块拆掉等于在自己身上动刀，
        会踩到已经删掉的控件（实测直接崩）。
        """
        if not self.has_split() or self._split_busy:
            return False
        secondary = self.secondary_manager
        if secondary is not None and secondary.tab_count() == 0:
            QTimer.singleShot(0, self._collapse_empty_split)
            return True
        return False

    def _collapse_empty_split(self):
        """推迟到事件循环里做的收回：再做一次检查，第二块还是空的才拆。"""
        if not self.has_split() or self._split_busy:
            return False
        secondary = self.secondary_manager
        if secondary is not None and secondary.tab_count() == 0:
            return self.remove_split()
        return False

    def _show_tab_menu(self, point):
        """标签右键菜单（原文 editor_manager_context_menu_mixin.py 的 showTabContextMenu，第 145 行）。

        第 58 轮补齐成原文那张菜单的 13 条，从上到下：
        关闭 / 关闭其他 / 关闭已上传-保存 / 全部关闭，
        向右拆分 / 向下拆分 / 移动到另一面板，
        拆分当前程序到右侧 / 下方，
        查找调用位置（只有 .ls 的程序才有这条），
        上传当前程序 / 保存当前程序 / 重新获取当前程序。
        点下去一律走 on_tab_context_action，跟原文同名方法对应。
        第 147 轮撤掉了第 65 轮从页工具栏挪进来的第 14 条「比较程序版本」：原文这个模块里
        没有它，13 条就是全部（见下面 addAction 之后的注释）。
        """
        index = self.tabs.tabAt(point)
        if index < 0 or index >= len(self.documents):
            return
        route_key = self._route_key(self.documents[index])
        if not route_key:
            return
        # 原文弹菜单前先 activateTabByIndex：右键哪个标签就先切到哪个
        # （第 140 轮：右键的正好是当前那格，原文 setCurrentIndex 早退，什么都不做）
        self.tabs.select_index(index)
        menu = QMenu(self)
        # 四条关闭动作：原文图标是 FluentIcon 的 CLOSE / REMOVE / SAVE / CANCEL，
        # 复刻没有图标资源，只留文字。
        for text in (TAB_MENU_CLOSE, TAB_MENU_CLOSE_OTHER,
                     TAB_MENU_CLOSE_UPLOADED, TAB_MENU_CLOSE_ALL):
            self._add_tab_action(menu, text, route_key)
        menu.addSeparator()
        for text in (TAB_MENU_SPLIT_RIGHT, TAB_MENU_SPLIT_BOTTOM):
            self._add_tab_action(menu, text, route_key).setEnabled(
                self.can_split_from_route_key(route_key))
        self._add_tab_action(menu, TAB_MENU_MOVE_TO_OTHER, route_key).setEnabled(
            self.can_move_to_other_pane(route_key))
        menu.addSeparator()
        for text in (TAB_MENU_SPLIT_VIEW_RIGHT, TAB_MENU_SPLIT_VIEW_BOTTOM):
            self._add_tab_action(menu, text, route_key).setEnabled(
                self.can_split_current_file_view(route_key))
        # 原文 _pageFromMenuKey → filename.lower().endswith('.ls') 且不是只读才给这条
        if str(getattr(self.documents[index], "name", "")).lower().endswith(".ls"):
            menu.addSeparator()
            self._add_tab_action(menu, TAB_MENU_FIND_CALLERS, route_key)
        menu.addSeparator()
        for text in (TAB_MENU_UPLOAD_CURRENT, TAB_MENU_SAVE_CURRENT,
                     TAB_MENU_REFRESH_CURRENT):
            self._add_tab_action(menu, text, route_key).setEnabled(
                self.page_action_enabled(text, route_key))
        # 第 147 轮：这里**不**加「比较程序版本」。原文 showTabContextMenu 所在的
        # editor_manager_context_menu_mixin.py 里「比较」二字一次都没出现（181 个 .pyc 逐个数过），
        # 它那 13 条就是全部；比较的入口是页工具栏第四个按钮 btnCompare（AppIcon.DIFF_COMPARE，
        # 提示文字「比较程序版本」，同一模块 editor_page.py 第 86 行），不在标签右键菜单里。
        menu.exec_(self.tabs.mapToGlobal(point))

    def _add_tab_action(self, menu, text, route_key):
        """一条菜单项：点下去带着自己的文字去找 on_tab_context_action。"""
        action = menu.addAction(text)
        action.triggered.connect(
            lambda _checked=False, name=text, key=route_key:
            self.on_tab_context_action(name, key))
        return action

    def page_action_enabled(self, action_name, route_key):
        """这三个动作能不能点（原文 _isPageToolbarActionEnabled）：照页工具栏的按钮来。

        第 148 轮起复刻有了真的页工具栏（pagebar.PageToolBar），但「能不能点」这条
        规矩仍然由主窗的 page_action_state 回调回答（它比编辑区多知道控制器状态）。
        """
        state = getattr(self, "page_action_state", None)
        if state is None:
            return False
        try:
            return bool(state(action_name, route_key))
        except Exception:
            return False

    def on_tab_context_action(self, action_name, target_route_key=None):
        """菜单点了之后都从这里分派（原文同名方法在第 225 行，分支名照它的常量池）。"""
        index = (self._index_for_route_key(target_route_key)
                 if target_route_key else self.tabs.currentIndex())
        if index is None or index < 0 or index >= len(self.documents):
            return
        route_key = target_route_key or self._route_key(self.documents[index])
        if action_name == TAB_MENU_CLOSE:
            self.close_tab(index, confirm=True)
        elif action_name == TAB_MENU_CLOSE_OTHER:
            self.close_other_tabs(index)
        elif action_name in (TAB_MENU_CLOSE_UPLOADED, TAB_MENU_CLOSE_UPLOADED_DISPATCH):
            self.close_uploaded_or_saved_tabs()
        elif action_name == TAB_MENU_CLOSE_ALL:
            self.close_all_tabs()
        elif action_name == TAB_MENU_SPLIT_RIGHT:
            self.splitRequested.emit()          # 第 84 轮：原文 splitRequested
            self.create_split(navigation.SPLIT_MODE_RIGHT, route_key)
        elif action_name == TAB_MENU_SPLIT_BOTTOM:
            self.splitRequested.emit()
            self.create_split(navigation.SPLIT_MODE_BOTTOM, route_key)
        elif action_name == TAB_MENU_SPLIT_VIEW_RIGHT:
            self.splitViewRequested.emit()      # 原文 splitViewRequested
            self.split_current_file_view(navigation.SPLIT_MODE_RIGHT, route_key)
        elif action_name == TAB_MENU_SPLIT_VIEW_BOTTOM:
            self.splitViewRequested.emit()
            self.split_current_file_view(navigation.SPLIT_MODE_BOTTOM, route_key)
        elif action_name == TAB_MENU_MOVE_TO_OTHER:
            self.moveToOtherPaneRequested.emit()   # 原文 moveToOtherPaneRequested
            self.move_tab_to_other_pane(route_key)
        elif action_name == TAB_MENU_FIND_CALLERS:
            self.programCallersRequested.emit()    # 原文 programCallersRequested
            self.program_callers_requested.emit(route_key)
        elif action_name in (TAB_MENU_UPLOAD_CURRENT, TAB_MENU_SAVE_CURRENT,
                             TAB_MENU_REFRESH_CURRENT):
            # 第 84 轮：原文这三个动作各有一个自己的信号（不带参数），照名字发一遍
            if action_name == TAB_MENU_UPLOAD_CURRENT:
                self.uploadFileRequested.emit()
            elif action_name == TAB_MENU_SAVE_CURRENT:
                self.saveFileRequested.emit()
            else:
                self.refreshFileRequested.emit()
            self.page_action_requested.emit(action_name, route_key)
        elif action_name == TAB_MENU_COMPARE:
            self.compareFileRequested.emit()      # 原文 compareFileRequested
            self.compare_file_requested.emit(route_key)
        else:
            # 原文走到 else 是 InfoBar「功能预留」：动作名 + 功能即将接入
            self.notice_requested.emit("功能预留", action_name + " 功能即将接入", NOTICE_MS)

    # ------------------------------------------------ 三条批量关闭（原文 tabs_mixin）
    def close_other_tabs(self, keep_index):
        """关掉除这一页以外的其他标签（原文 closeOtherTabs，第 233 行）。"""
        indexes = [index for index in range(self.tabs.count() - 1, -1, -1)
                   if index != keep_index]
        self._close_tabs_by_indexes(indexes)

    def close_all_tabs(self):
        """全部关掉（原文 closeAllTabs，第 238 行）。"""
        self._close_tabs_by_indexes(range(self.tabs.count() - 1, -1, -1))

    def close_uploaded_or_saved_tabs(self):
        """只关「没有改动」的标签（原文 closeUploadedOrSavedTabs，第 243 行）。

        原文还会跳过上传失败的标签，复刻没有那个状态，所以只看有没有改动；
        一个都没有时照原文提示「无需关闭 / 当前没有可关闭的已上传/保存标签。」。
        """
        indexes = []
        for index in range(self.tabs.count() - 1, -1, -1):
            if index >= len(self.documents):
                continue
            if self.documents[index].dirty:
                continue
            indexes.append(index)
        if not indexes:
            self.notice_requested.emit(NO_CLEAN_TABS_TITLE, NO_CLEAN_TABS_TEXT, NOTICE_MS)
            return
        self._close_tabs_by_indexes(indexes)

    def _close_tabs_by_indexes(self, indexes):
        """按序号从后往前关；碰上确认框里点了取消就停手（原文第 222 行）。"""
        for index in indexes:
            if index >= self.tabs.count():
                continue
            if self.close_tab(index, confirm=True) is False:
                break

    def can_split_from_route_key(self, route_key):
        """这个标签能不能拆到另一块（原文 canSplitFromRouteKey，第 436 行）。

        原文要三样都对：还没拆过、这块面板里找得到这个 route_key、并且这块面板
        **至少有两个标签**（原文那句是「面板标签数不足」，拆完不让另一块空着）。
        """
        if not route_key or self.has_split():
            return False
        source = self.find_manager_by_route_key(route_key)
        if source is None:
            return False
        return source.tab_count() >= 2

    def can_split_current_file_view(self, route_key):
        """同一个程序能不能再开一个视图（原文 canSplitCurrentFileView）。"""
        if not route_key or not self.has_split():
            return False
        other = self.get_other_manager()
        return other is not None and not other.has_route_key(route_key)

    def can_move_to_other_pane(self, route_key):
        """这个标签能不能挪到另一块（原文 canMoveToOtherPane）。"""
        if not route_key or not self.has_split():
            return False
        source = self.find_manager_by_route_key(route_key)
        return source is not None and self.get_other_manager(source) is not None

    def detach_page(self, route_key):
        """把一页从这块面板上摘下来：文档 + 光标/滚动位置一并带走。"""
        index = self._index_for_route_key(route_key)
        if index < 0:
            return None
        document = self.documents[index]
        editor = self.stack.widget(index + 1)
        state = None
        if isinstance(editor, CodeEditor):
            state = self._location_for(document, editor.capture_navigation_state())
            self.stack.removeWidget(editor)
            editor.deleteLater()
        self.documents.pop(index)
        self._remove_tab_at(index)
        self.history.drop_route_key(route_key)
        self._update_tab_visibility()
        self.active_changed.emit()
        return {"document": document, "state": state}

    def attach_page(self, page, set_current=True):
        """把摘下的一页装进这块面板（原文 attachPage 搬的是整个 EditorPage）。"""
        document = page.get("document") if isinstance(page, dict) else None
        if document is None:
            return False
        previous = self.tabs.currentIndex()
        opened = self.open_document(document)
        if opened is None:
            return False
        state = page.get("state")
        if state is not None:
            self._restore_navigation_location(state)
        if not set_current and previous >= 0:
            # 原文 set_current=False 时不抢当前页（目标就是当前格时它早退，什么都不动）
            self.tabs.select_index(previous)
        return True

    def move_tab_between_panes(self, route_key, target_manager, set_current=True):
        """把一个标签挪到指定面板（原文 moveTabBetweenManagers，第 595 行）。"""
        if target_manager is None or target_manager not in self._panes():
            return False
        source = self.find_manager_by_route_key(route_key)
        if source is None or source is target_manager:
            return False
        page = source.detach_page(route_key)
        if page is None:
            return False
        moved = target_manager.attach_page(page, set_current=set_current)
        if not moved:
            source.attach_page(page, set_current=False)   # 搬不过去就还回去
        return moved

    def move_tab_to_other_pane(self, route_key):
        """把标签挪到另一块（原文 moveTabToOtherPane）。"""
        if not self.can_move_to_other_pane(route_key):
            return False
        source = self.find_manager_by_route_key(route_key)
        return self.move_tab_between_panes(route_key, self.get_other_manager(source))

    def create_split(self, direction, route_key):
        """按方向拆开并把指定标签挪过去（原文 createSplit）。"""
        if not self.can_split_from_route_key(route_key):
            applog.write("[EditorArea] 当前标签不能拆到另一块: %s" % (route_key,), "WARNING")
            return False
        self._build_split_layout(direction)
        self._split_busy = True
        try:
            moved = self.move_tab_between_panes(route_key, self.secondary_manager,
                                                set_current=True)
        finally:
            self._split_busy = False
        if not moved:
            applog.write("[EditorArea] 拆分后没能把标签挪过去: %s" % (route_key,), "WARNING")
            self.remove_split(force=True)
            return False
        self._set_active_manager(self.secondary_manager)
        QTimer.singleShot(0, self._apply_default_split_sizes)
        return True

    def split_current_file_view(self, direction, route_key):
        """同一个程序开第二个视图（原文 splitCurrentFileView：内容与文件状态共享、
        滚动/光标独立）。复刻这里是同内容的新视图，两边编辑暂不同步。"""
        source = self.find_manager_by_route_key(route_key)
        if source is None:
            return False
        index = source._index_for_route_key(route_key)
        if index < 0:
            return False
        if not self.has_split():
            self.ensure_split(direction)
        target = self.get_other_manager(source)
        if target is None:
            return False
        document = source.documents[index]
        editor = source.stack.widget(index + 1)
        where = None
        if isinstance(editor, CodeEditor):
            cursor = editor.textCursor()
            where = (cursor.blockNumber(), cursor.positionInBlock())
        target.open_document(document)
        viewer = target.active_editor()
        if viewer is not None and where is not None:
            viewer.goto_line(where[0] + 1, where[1])
        self._set_active_manager(target)
        QTimer.singleShot(0, self._apply_default_split_sizes)
        return True

    def open_definition_in_other_pane(self, route_key, preferred_direction="right"):
        """在另一块面板里打开（原文 openDefinitionInOtherPane，第 576 行）。

        方向不认就返回 None；没拆就先按方向拆；然后挑出「不是当前这块」的那一块。
        """
        if str(preferred_direction) not in navigation.SPLIT_DIRECTIONS:
            return None
        current = self.find_manager_by_route_key(route_key) or self.get_active_manager()
        if not self.has_split():
            self.ensure_split(preferred_direction)
        target = self.get_other_manager(current)
        if target is None:
            return None
        self._set_active_manager(target)
        return target

    def pane_for_mode(self, open_mode):
        """这次要落在哪块面板（原文 _getDefinitionTargetManager:176 的复刻）。

        'current' 就是当前这块；其它三种都要「另一块」：没拆就先拆（other_pane 用
        默认的右侧，两个 split 支按自己的方向），拆完就是第二块。原文那几个名字
        （findManagerByRouteKey / getActiveManager / getOtherManager / hasSplit /
        ensureSplit / secondary_manager）在这两句里都用到了。
        """
        mode = navigation.normalise_open_mode(open_mode)
        if mode == navigation.NAV_OPEN_MODE_CURRENT:
            return self.get_active_manager()
        if not self.has_split():
            if mode == navigation.NAV_OPEN_MODE_OTHER:
                self.ensure_split(navigation.SPLIT_MODE_RIGHT)
            else:
                self.ensure_split(navigation.split_direction_for_mode(mode))
        target = self.secondary_manager
        if target is None:
            return None
        self._set_active_manager(target)
        return target

    def _open_target_in_other_pane(self, target, mode):
        """编辑器那句「去另一块打开」交到这里（原文 navigateToProgram 的拆栏那一支）。

        程序目标：把信号连同模式发出去，主窗挑面板打开（程序要从资源树/远程取内容）。
        标签和点位：当前文件在另一块里再开一个视图，然后在新视图里跳过去。
        """
        kind = target.get("type")
        name = target.get("name")
        if name is None:
            return False
        if kind == "program":
            pane = self.pane_for_mode(mode)
            if pane is None or pane is self:
                return False
            self.program_navigation_requested.emit(str(name), mode)
            return True
        document = self.active_document()
        pane = self.pane_for_mode(mode)
        if document is None or pane is None or pane is self:
            return False
        if not pane.open_document(document):
            return False
        editor = pane.active_editor()
        if editor is None:
            return False
        if kind == "label":
            return editor.navigate_to_label(name)
        if kind == "position":
            return editor.navigate_to_position(name)
        return False

    def open_document(self, document, reuse=True):
        for index, existing in enumerate(self.documents):
            if existing.path and document.path and existing.path == document.path:
                # 第 140 轮：已经开着又点一次——目标就是当前格，原文 setCurrentIndex
                # 第 522 行那句早退，所以这里也只「抬一下」不换页、不喊信号
                self.tabs.select_index(index)
                return existing
            if (not existing.path and not document.path
                    and existing.name == document.name):
                self.tabs.select_index(index)
                return existing
        self.documents.append(document)
        editor = CodeEditor(self.dark, self.font_px, self.show_numbers)
        # 第 92 轮：这一页是从设备上打开的还是本地文件——原文 _canShowUserAlarmHints
        # 就看 file_type 与远程 route key，报警名字只有机器人上才有。
        editor.file_type = getattr(document, "file_type", "") or ""
        editor.remote_route_key = (getattr(document, "route_key", "") or ""
                                   if editor.file_type == "REMOTE" else "")
        editor.register_comments = self.register_comments
        # 刚打开这一页时先按住一次自动注释：读文件不是「用户在敲字」，
        # 不该因为缓存里有备注就把文件改脏（这一步是复刻自己的判断，原文看不到）
        editor._suppress_auto_comment_once = True
        editor.setPlainText(document.text)
        editor.document().setModified(False)
        editor.set_change_markers(self.change_markers)
        editor.set_baseline()          # # 复刻新增：刚打开的内容就是底稿
        editor.set_fold_header(self.auto_fold)   # # 复刻新增：折叠非代码段
        editor.problems_changed.connect(self._on_problems)
        # 第 150 轮：诊断按钮上的计数跟着这一页每一次校验走（原文
        # EditorPage._updateDiagnosticsButton 挂在 validationFinished 上）
        editor.syntaxDiagnosticsChanged.connect(
            lambda payload, view=editor: self._on_editor_diagnostics(view, payload))
        editor.cursor_moved.connect(self._on_cursor_moved)
        editor.modified_changed.connect(self._on_modified)
        # 第 67 轮：查找条是编辑区共用的，挂给这一页再初始化查找状态
        # （原文 initSearch 里每页自己 new 一条 FindReplaceBar）
        editor.findBar = self.find_bar
        editor.initSearch()
        # 复刻新增：右键菜单的三件事交给主窗（信号直接转信号）
        editor.open_monitor_token_requested.connect(self.open_monitor_token_requested)
        editor.reference_requested.connect(self.reference_requested)
        # 复刻新增：转至定义的两条也转出去（程序交给主窗，提示交给状态条）
        editor.program_navigation_requested.connect(self.program_navigation_requested)
        editor.navigation_message.connect(self.navigation_message)
        # 复刻新增：导航历史——Alt+Left / Alt+Right 的请求，以及跳成功后记一笔
        editor.navigation_history_requested.connect(self._on_history_request)
        editor.navigation_note = self._note_navigation
        # 复刻新增：转至定义里「去另一块面板」那三支交给面板自己（第 55 轮）
        editor.open_in_other_pane = self._open_target_in_other_pane
        editor.set_dim_comments(self.dim_comments)
        # # 复刻新增：新开的这一页也立刻有 CALL / RUN 的程序名（原文每页都在
        # updateProgramList 的循环里拿到同一份）
        editor.set_program_rows(self.program_completion_rows())
        editor.set_background(self.background_path, self.background_opacity,
                              self.background_fit, self.background_overlay)
        editor.runSyntaxValidation()
        # 第 72 轮：每份程序文档再配一份原文的 ProgramDocument —— 会话起点 S、
        # 远端基线 B、上传状态与黄绿足迹都放它那儿，视图（editor）只负责显示。
        # 原文一份文档能挂多个视图，这里把刚建的这一页挂上去。
        if getattr(document, "program_document", None) is None:
            document.program_document = programdocument.ProgramDocument(
                document.name, document.name, lsfile.to_save(document.text),
                file_type=(programdocument.REMOTE_FILE_TYPE
                           if (getattr(document, "group", "") or "").startswith("机器人：")
                           else "LOCAL"),
                unique_id=None, is_system=False, parent=self)
        document.program_document.registerView(editor)
        # 原文 EditorPage 自己就带着 is_ls_syntax_hidden（保存那一路要读它）
        editor.is_ls_syntax_hidden = bool(document.program_document.is_ls_syntax_hidden)
        # 第 149 轮：语法视图一翻就把正文重填（原文 document_model.syntaxModeChanged
        # 接到页面自己的 _applySyntaxMode）
        if not getattr(document, "_syntax_mode_wired", False):
            document._syntax_mode_wired = True
            document.program_document.syntaxModeChanged.connect(
                lambda _hidden, doc=document: self._apply_syntax_mode(doc))
        self.stack.addWidget(editor)
        self.tabs.addTab(document.title)
        self.tabs.select_index(len(self.documents) - 1)
        self._update_tab_visibility()
        # 第 79 轮：新页立刻带上原文 EditorPage 自己那五个属性
        # （route_key / view_key / filename / file_type / editor），
        # editornavigation.py 的导航混入按原文那样读它们
        self._refreshPageKeys()
        # 第 80 轮：原文 openFile 末尾要 updateTabLabels（同名文件加 [目录] 前缀）
        self.updateTabLabels()
        self.tabsChanged.emit()          # 第 84 轮：原文新开一页就喊一声
        return document

    def _drop_route_cache(self, route_key):
        """关掉最后一个远程视图时清掉它的 LS/TP 缓存（原文 `tab_lifecycle.remote_cache_paths`）。

        原文把「要清的路径」算出来交给关闭流程；复刻这边真的删，但只在没有别的标签
        还占着同一个 route 时才删 —— 一个程序开两页时删掉缓存会把另一页的备份弄没。
        本地文件没有缓存，`remote_cache_paths` 直接回空表。
        """
        try:
            if not route_key or route_key in self.tab_route_keys:
                return 0
            paths = tablifecycle.remote_cache_paths(
                route_key, None, apppaths.device_cache_path)
        except Exception as error:
            applog.logger.warning("[TabClose] 算要清的缓存失败: %s", error)
            return 0
        removed = 0
        for path in paths:
            try:
                if path.exists():
                    path.unlink()
                    removed += 1
            except OSError as error:
                applog.logger.warning("[TabClose] 删缓存失败 %s: %s", path, error)
        if removed:
            applog.logger.info("[TabClose] 清掉 %d 个缓存文件: %s", removed, route_key)
        return removed

    # 原文 `TabBar.removeTab`（tab_view.py 第 487–506 行）关掉**当前**那格之后选谁：
    # 序号大于 0 就选前一格（第 496 行），只剩一格就一格都不选（第 499 行），
    # 当前是第 0 格又还有别的就选顶上来的那格（第 501–502 行，也就是后一格）。
    # 换标签栏形状时想复算这套，把这个值改成 `next`（Qt 的默认做法）就对了。
    CLOSE_SELECTION = "previous"

    def _remove_tab_at(self, index):
        """照原文第 487–506 行关掉一格标签：关掉之后停在哪一格，以及那一声 `currentChanged`。

        Qt 自己的 `removeTab` 是「关掉当前格就选顶上来的那格（后一格）」，跟原文第
        496 行那句 `setCurrentIndex(currentIndex() - 1)` 正好相反；关掉第 0 格、只剩
        一格这两种情形两边一样，所以只有「关掉当前的、又不是第 0 格」要自己补一步。

        第 139 轮补上信号那一半。原文那四支里只有两支喊 `currentChanged`，各一声：
        第 496–497 行（选前一格之后）、第 501–503 行（当前是第 0 格、选顶上来的那格之后，
        喊的是 0）；`_currentIndex -= 1`（第 493 行，关的是当前左边那格）与只剩一格
        （第 499 行 `_currentIndex = -1`）一声不响。而 Qt 的 `removeTab` 自己挑新格子时
        会喊一声（挑的还是后一格），听信号的页面就会先闪一下错的那一页，所以这里先把
        信号挡住、把格子挑好，再照原文的数目喊一声。
        """
        current = self.tabs.currentIndex()
        count = self.tabs.count()
        target = None
        if index == current and count > 1:
            if self.CLOSE_SELECTION == "previous":
                target = current - 1 if current > 0 else 0    # 原文第 496 / 501 行
            else:
                target = min(current, count - 2)              # Qt 默认那套：选后一格
        blocked = self.tabs.blockSignals(True)
        try:
            self.tabs.removeTab(index)
            if target is not None:
                self.tabs.setCurrentIndex(target)
        finally:
            self.tabs.blockSignals(blocked)
        if target is None:
            self.tabs.refresh_fade()        # 一声不响那一支：淡出层自己补摆一次
            return
        self.tabs.currentChanged.emit(target)     # 原文第 497 / 503 行那一句

    def close_tab(self, index, confirm=False):
        """关掉一个标签；confirm 为真时，有未保存的改动要先问一句（原文第 697 行）。"""
        if index < 0 or index >= len(self.documents):
            return False
        # 复刻新增：原文 closeTab 里有「确认关闭 / 文件 X 有未保存的修改。」那个框
        if confirm and self.documents[index].dirty:
            document = self.documents[index]
            box = QMessageBox(QMessageBox.Warning, CLOSE_CONFIRM_TITLE,
                              CLOSE_CONFIRM_TEXT.format(name=document.name),
                              parent=self.window())
            okay = box.addButton(CLOSE_CONFIRM_OK, QMessageBox.AcceptRole)
            box.addButton(CLOSE_CONFIRM_CANCEL, QMessageBox.RejectRole)
            box.exec_()
            if box.clickedButton() is not okay:
                return False
        route_key = self._route_key(self.documents[index])
        widget = self.stack.widget(index + 1)
        document = self.documents.pop(index)
        # 第 72 轮：这一页从文档的视图表里摘掉（原文 unregisterView）
        program = getattr(document, "program_document", None)
        if program is not None:
            program.unregisterView(widget)
        self.stack.removeWidget(widget)
        widget.deleteLater()
        self._remove_tab_at(index)
        # 第 91 轮：最后一个远程视图关掉时清它的 LS/TP 缓存（原文 tab_lifecycle.remote_cache_paths）
        self._drop_route_cache(route_key)
        # 复刻新增：这个文件的历史跟着走，免得后退到一个已经关掉的标签
        self.history.drop_route_key(route_key)
        self._update_tab_visibility()
        self.active_changed.emit()
        self.tabsChanged.emit()          # 第 84 轮：关掉一页也喊一声
        # 复刻新增：第二块空了就把分屏收回（原文 _handleManagerTabsChanged）
        self._handle_manager_tabs_changed()
        return True

    def active_editor(self):
        widget = self.stack.currentWidget()
        return widget if isinstance(widget, CodeEditor) else None

    def active_document(self):
        index = self.tabs.currentIndex()
        if self.stack.currentWidget() is self.welcome or index < 0:
            return None
        if index < len(self.documents):
            return self.documents[index]
        return None

    def jump_to_definition(self):
        """当前标签页上按 F12 / 点「转至定义」都走这里（原文同一入口:110）。"""
        editor = self.active_editor()
        return False if editor is None else editor.jump_to_definition()

    def open_definition_in_mode(self, mode="current"):
        editor = self.active_editor()
        if editor is None:
            return False
        return editor.open_definition_in_mode(mode)

    def _on_history_request(self, direction):
        """编辑器里按 Alt+Left / Alt+Right 时走这里（原文 code_editor.py:697）。"""
        if direction == "forward":
            return self.navigate_forward()
        return self.navigate_back()

    def can_navigate_back(self):
        return bool(self.history.can_go_back)

    def can_navigate_forward(self):
        return bool(self.history.can_go_forward)

    def _on_tab_changed(self, index):
        if index < 0:
            return
        self.stack.setCurrentIndex(index + 1)
        self.active_changed.emit()

    def open_program_definition(self, document):
        """转至定义打开另一个程序时也记一笔（原文 navigateToProgram:483 之后那一笔）。

        普通的双击开文件不走这里（那样每点一次都算一次导航）。
        """
        source = self.capture_navigation_location()
        self.open_document(document)
        after = self.capture_navigation_location()
        if source is not None and after is not None and after.identity != source.identity:
            self.history.prepare_source(source)
            self.history.push_target(after)
            self._refresh_history_buttons()
        return True

    def _on_modified(self):
        document = self.active_document()
        editor = self.active_editor()
        if document and editor:
            document.text = editor.toPlainText()
        self._refresh_titles()

    def _refresh_titles(self):
        for index, document in enumerate(self.documents):
            editor = self.stack.widget(index + 1)
            if editor:
                document.text = editor.toPlainText()
        # 第 80 轮：标签文字统一交给 updateTabLabels（原文 updateTabLabels 第 78 行），
        # 它负责「同名文件加 [所在目录] 前缀」，脏标记还是 document.title 里那个 ●
        self.updateTabLabels()

    def _on_problems(self, problems):
        # 原文 app/core/asbn/models.py 的 ValidationResult.to_dict() 那一份跟着一起转手，
        # 面板用它给「代码问题」右上角的计数写提示（条数照旧按 len(problems) 写）。
        source = self.sender()
        self.last_result_dict = getattr(source, "last_result_dict", None) or {}
        self.problems_changed.emit(problems)

    # -- 第 150 轮：栏尾那两个按钮 ---------------------------------------
    def format_current(self):
        """格式化按钮：原文 btnFormat.clicked 直连 editor.formatCode（第 115 行）。

        复刻的 format_program 就是那支 formatCode（算层级、补显示的两个空格、
        光标与滚动条原样搬回）。没有页时什么也不做。
        """
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            return False
        editor.format_program()
        return True

    def _on_editor_diagnostics(self, view, payload):
        """某一页校验完：记下它的结果，当前页就把计数写到诊断按钮上。"""
        result = (payload or {}).get("result") or {}
        view.last_result_dict = result
        if view is self.active_editor():
            self._update_diagnostics_button()

    def _update_diagnostics_button(self):
        """照原文 _updateDiagnosticsButton（editor_page.py 第 186 行）写按钮上的字。"""
        bar = getattr(self, "page_bar", None)
        if bar is None:
            return
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            if not self.documents:
                bar.set_diagnostics_summary(None)
            return
        bar.set_diagnostics_summary(getattr(editor, "last_result_dict", None) or None)

    def _on_cursor_moved(self, line, column):
        self.status_message.emit("__cursor__%d:%d" % (line, column))

    # -- search -----------------------------------------------------------
    def show_find(self):
        editor = self.active_editor()
        selected = ""
        if editor:
            selected = editor.textCursor().selectedText()
        self.find_bar.open_with(selected)

    def _find(self, needle, forward, case):
        """ 查找上一个/下一个：走原文 search_mixin 的 findNext / findPrev（第 67 轮）"""
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            return
        if forward:
            editor.findNext(needle, case)
        else:
            editor.findPrev(needle, case)
        editor.highlightAllMatches(needle, case)
        index, total = editor.match_count(needle, case)
        self.find_bar.count_label.setText("%d/%d" % (index, total))

    def _highlight(self, needle, case):
        """ 查找框内容一变就把全部命中点亮（原文 textChanged → highlightAllMatches）"""
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            return
        editor.highlightAllMatches(needle, case)
        index, total = editor.match_count(needle, case)
        self.find_bar.count_label.setText("%d/%d" % (index, total))

    def _replace(self, needle, replacement, _all, case):
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            return
        editor.replace(needle, replacement, case)
        editor.highlightAllMatches(needle, case)
        index, total = editor.match_count(needle, case)
        self.find_bar.count_label.setText("%d/%d" % (index, total))

    def _replace_all(self, needle, replacement, _all, case):
        editor = self.active_editor()
        if not isinstance(editor, CodeEditor):
            return
        count = editor.replaceAll(needle, replacement, case)
        index, total = editor.match_count(needle, case)
        self.find_bar.count_label.setText("%d/%d" % (index, total))
        message = editor.replace_message or "本次共替换了 %d 条。" % count
        self.status_message.emit("__toast__" + message)

    # -- appearance -------------------------------------------------------
    def apply_theme(self, dark):
        self.dark = dark
        bar = getattr(self, "page_bar", None)
        if bar is not None:
            bar.apply_theme(dark)
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.dark = dark
                editor.apply_style()
        if hasattr(self.welcome, "apply_theme"):
            self.welcome.apply_theme(dark)
        self._refresh_tab_style()
        self._fan_out("apply_theme", dark)        # # 复刻新增：第二块也跟着换主题

    def _refresh_tab_style(self):
        # 第 84 轮：托盘那一圈（底色 + 底边）和每个标签的配色都交给
        # editormanager（原文 editor_manager.py 的 _applyTabBarStyle / _buildTabStyle）。
        # 这里仍直接调一次，不等定时器：主题一切换就要看见效果，别晚一拍。
        self._applyTabBarStyle()

    def _tab_rule_style(self):
        """把原文「每个标签一份」的那套 QSS 摆到普通 QTabBar 上（第 128 轮）。

        原文的 TabBar 里每个标签是一个自定义控件，样式由 editor_manager.py 的
        ``_buildTabStyle``（第 155 行）逐个写：底色 / ``border-top: 2px solid 顶边色`` /
        ``border-radius: 6px`` / 字色 / 字重 600（选中）或 500 / 悬停底色
        （模板见 editormanager.TAB_WIDGET_STYLE）。托盘一圈是
        ``_applyTabBarStyle``（第 227 行）的 ``TabBar { background-color: #1F1F1F }``
        （深色）/ ``#F3F3F3``（浅色）。

        普通 QTabBar 只能整支写一份样式，所以这样对位：

        - 「选中 + 这块面板在用」那一档当 ``:selected``（原文 ``_pane_active`` 默认 True）；
          未选中那一档当常底；悬停底色另起一条 ``:hover``；
        - 顶边 2 px 常驻（未选中给透明）——原文 QSS 里 ``border-top`` 就在每个标签的
          QWidget 块里，不随选中增减，常驻才不会切标签时文字上下挪一像素。
        - 标签自己 36 高、上下各留 5 像素托盘（第 129 轮）：原文那支 TabBar 就是
          qfluentwidgets 的 ``TabBar``，它的 ``__initWidget``（tab_view.py 第 369 行）
          写 ``setFixedHeight(46)``，里面 ``itemLayout`` 留 ``(5, 5, 5, 5)``（第 390 行），
          每个 ``TabItem`` 又 ``setFixedHeight(36)``（第 94 行）。所以 46 = 5 + 36 + 5，
          标签不是铺满整条托盘的。
        - 标签的宽度原文钉在 64–240（第 131 轮）：同一个 ``TabBar`` 第 350 行
          ``self._tabMinWidth = 64``、第 349 行 ``self._tabMaxWidth = 240``，
          ``insertTab`` 第 464 / 465 行对每个标签 ``setMinimumWidth`` / ``setMaximumWidth``。
          那两条量的是整个控件宽，普通 QTabBar 没有「每个标签一份控件」，所以由
          ``EditorTabBar.tabSizeHint`` 卡总宽；写进样式表反而不对（样式表的
          ``min-width`` 量内容盒，配上 ``padding: 0px 14px`` 与 2 像素顶线，
          填 64 / 240 量出来是 94 / 270）。
        """
        import editormanager
        selected = editormanager.tab_palette(self.dark, True, self._pane_active)
        normal = editormanager.tab_palette(self.dark, False, self._pane_active)
        # 第 134 轮：长名最后 10 像素要淡出到「这个标签自己的底色」，把三种底色与托盘色
        # 顺手递过去（淡出在 EditorTabBar.paintEvent 里画，见那边 _fade_overflowing）。
        bar = getattr(self, "tabs", None)
        if bar is not None and hasattr(bar, "set_tab_colours"):
            bar.set_tab_colours(normal[0], normal[4], selected[0],
                                editormanager.bar_colors(self.dark)[0])
        # 竖向三条照原文第 369 / 390 / 94 行：标签自己 36 高（表里给 34 的内容高 + 2 像素顶线），
        # 上下各 5 像素 margin 留给托盘，合起来正好等于托盘的 46。
        # 第 136 轮补横向：原文第 390 行 itemLayout 左右也各留 5，但那是**整行**一份，
        # 不是每格一份；第 397 行 setSpacing(0) 让格与格挨着。所以这里格子左右都留 0
        # （格与格 0 像素），只把整行两头的 5 像素挂到第一格和最后一格上。
        item_inner = TAB_ITEM_HEIGHT - 2
        return ("QTabBar::tab { background: %s; color: %s; padding: 0px 14px;"
                " min-height: %dpx; max-height: %dpx;"
                " margin: %dpx %dpx %dpx %dpx; border-top: 2px solid transparent;"
                " border-top-left-radius: 6px; border-top-right-radius: 6px;"
                " font-weight: %s; }"
                "QTabBar::tab:hover { background: %s; color: %s; }"
                "QTabBar::tab:selected { background: %s; color: %s;"
                " border-top: 2px solid %s; font-weight: %s; }"
                "QTabBar::tab:first { margin-left: %dpx; }"
                "QTabBar::tab:last { margin-right: %dpx; }"
                % (normal[0], normal[3], item_inner, item_inner,
                   TAB_ITEM_MARGIN, TAB_ITEM_SPACING, TAB_ITEM_MARGIN, TAB_ITEM_SPACING,
                   editormanager.WEIGHT_NORMAL,
                   normal[4], normal[3],
                   selected[0], selected[3], selected[2],
                   editormanager.WEIGHT_SELECTED,
                   TAB_ITEM_MARGIN, TAB_ITEM_MARGIN))

    def set_font_px(self, px):
        self.font_px = clamp_font_px(px)          # config.py: FontSize 12..24
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_font_px(self.font_px)
        self._fan_out("set_font_px", px)          # # 复刻新增：第二块的字号

    def update_program_list(self, programs, pc_programs, macros_list=None):
        """原文 EditorManagerTabsMixin.updateEditorsProgramList（第 642 行）。

        原文文档串：「 更新所有编辑器的程序列表  programs: TP 程序列表
        pc_programs: KAREL 程序列表  macros: 宏指令列表」；它把三份缓存挂到 self
        上，再逐页叫 editor.updateProgramList(...) 让补全跟着换，最后 except 记一句
        常量池里的 '更新编辑器程序列表失败: '。

        复刻照它把三份缓存挂上，再把「CALL / RUN 后面的程序名」那一列重拼一遍
        （原文 updateProgramList 里 prog_model 那半，见 MECHANICS §23）；参数名不用
        macros，免得和模块同名。
        """
        try:
            self.cached_programs = list(programs or [])
            self.cached_pc_programs = list(pc_programs or [])
            if macros_list is not None:
                self.cached_macros = list(macros_list or [])
            self.refresh_completions()
        except Exception as error:  # 原文也是 try/except 记一句日志就完
            applog.write("更新编辑器程序列表失败: %s" % error, "ERROR")
            return False
        # # 复刻新增：第二块面板的 CALL / RUN 名单也跟着换
        self._fan_out("update_program_list", programs, pc_programs, macros_list)
        return True

    def program_completion_rows(self):
        """# 复刻新增：CALL / RUN 后面那一列（原文 prog_model，第 319 行）。

        TP 名单 + KAREL 名单 + 当前宏表，按 label 去重（str.casefold，先到先得），
        文案见 completion_items.program_rows。
        """
        return completion_items.program_rows(
            getattr(self, "cached_programs", []),
            getattr(self, "cached_pc_programs", []),
            macros.macro_items())

    def refresh_completions(self):
        """# 复刻新增：宏表换过后，每个打开的编辑器重排一次下拉框。

        原文 onMacrosFetched 收下宏表后调 updateEditorsProgramList，让所有编辑器
        跟着换（CompletionManager.MACROS 是共享的，条目得重新拼一次）。
        """
        program_rows = self.program_completion_rows()     # # 复刻新增：第 319 行那列
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.refresh_completion()
                editor.set_program_rows(program_rows)

    def set_change_markers(self, on):
        """开关「显示行修改标记」（# 复刻新增，原程序 Editor/ChangeMarkers）。"""
        self.change_markers = bool(on)
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_change_markers(self.change_markers)
        self._fan_out("set_change_markers", on)

    def set_auto_fold(self, on):
        """开关「打开时折叠非代码段」（# 复刻新增，原程序 Editor/AutoFoldNonCode）。"""
        self.auto_fold = bool(on)
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_fold_header(self.auto_fold)
        self._fan_out("set_auto_fold", on)

    def set_register_comments(self, type_name, rows):
        """第 92 轮：监控面板拉回寄存器/IO 备注后从这里灌进来。

        原文的调用点就是 ``CompletionManager.update_register_map(type_name, data_list)``；
        复刻把它挪到 EditorArea 上：一次更新、所有标签页共用一份，并让视口重画
        （行尾的报警提示可能跟着变）。返回这次写进去几条。
        """
        written = self.register_comments.update(type_name, rows)
        for editor in self.editors():
            editor.register_comments = self.register_comments
            editor.refresh_alarm_hints()
        return written

    def set_auto_comment_enabled(self, flag):
        """第 92 轮：自动注释的总开关（原文 set_auto_comment_enabled，第 26 行）。"""
        value = alarmcomments.set_auto_comment_enabled(flag)
        self.status_message.emit(u"自动注释已%s" % (u"打开" if value else u"关闭"))
        return value

    def auto_comment_enabled(self):
        return alarmcomments.is_auto_comment_enabled()

    def set_background(self, path=None, opacity=None, fit=None, overlay=None):
        """编辑器背景（# 复刻新增）：路径、透明度、填充方式、遮罩，四项都可单独改。"""
        if path is not None:
            self.background_path = path
        if opacity is not None:
            try:
                self.background_opacity = max(0, min(100, int(opacity)))
            except (TypeError, ValueError):
                self.background_opacity = 20
        if fit is not None:
            self.background_fit = fit if fit in BG_FITS else "cover"
        if overlay is not None:
            self.background_overlay = bool(overlay)
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_background(self.background_path, self.background_opacity,
                                      self.background_fit, self.background_overlay)
        self._fan_out("set_background", path, opacity, fit, overlay)

    def set_show_numbers(self, show):
        self.show_numbers = show
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_show_numbers(show)
        self._fan_out("set_show_numbers", show)

    def set_dim_comments(self, dim):
        self.dim_comments = dim
        for index in range(1, self.stack.count()):
            editor = self.stack.widget(index)
            if isinstance(editor, CodeEditor):
                editor.set_dim_comments(dim)
        self._fan_out("set_dim_comments", dim)
