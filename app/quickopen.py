# -*- coding: utf-8 -*-
"""程序快速打开（Ctrl+P）：原文两个模块合起来的那一件。

原文把它拆成两半：

| 模块 | 字节 | 代码对象 | 干什么 |
| --- | --- | --- | --- |
| `app/ui/components/quick_open.py` | 23,834 | 29 | 盒子长相 ＋ 筛选 ＋ 选中；`ProgramEntry`、`filter_programs`、`ProgramDelegate`、`QuickOpenDialog` |
| `app/ui/main_window_parts/mainwindow_quick_open.py` | 13,670 | 13 | 程序从哪来、选完打开谁、最近打开记在哪；`QuickOpenMixin` |

原文 `quick_open.py` 的头一句是「程序快速打开：只负责筛选和选择，文件读取沿用主窗口的
打开流程。」；`mainwindow_quick_open.py` 的是「快速打开与既有资源树、编辑器和设备读取
流程的衔接。」——两个模块一个管盒子、一个管衔接，复刻放一个文件里。

**这是一个合成件，说明写在这里**：`ProgramEntry` / `filter_programs` /
`ProgramDelegate` / `QuickOpenDialog` 与盒子上那些字来自前一半（`quick_open.pyc`
24 个常量池里的字面逐条对照过）；`collect_entries` / `remember_recent` /
`active_entries` / `recent_key_of` 与另外六个常量字符串，是复刻把后一半
`QuickOpenMixin` 的 `_quickOpenEntries` / `_rememberQuickOpenProgram` /
`_queryQuickOpenActivePrograms` 里的逻辑摘出来做的普通函数——摘的时候换了形态（原文
吃的是资源管理器树上的控件项与编辑器页对象），所以这三个函数**不是原文的函数名**，
是复刻自己的。

**关于数字**：这一轮不许反汇编（`dis` 在约束里），所以下面每个数字都确实来自那两个
常量池，但「这个数字落在哪一次调用上」是按常量池顺序与它旁边的名字表（`setSpacing`、
`adjusted`、`boundaryRectFor` 之类）推的，属于推断（inferred）；字面字符串则是照着
常量池逐条抄的（observed）。

原文 `QuickOpenDialog.__init__` 的常量池（按出现顺序）：
``None``、``quickOpenDialog``、``False``、``''``、``35``、``0``、``8``、``1``、``16``、
``12``、``程序快速打开``、``Ctrl+P``、``4``、``搜索程序名或注释…``、``搜索程序名或注释``、
``True``、``最近打开 · 全部程序``、``查看活动程序``、``返回全部程序``、
``仅显示用户 LS 程序，已隐藏 System 和 PC 程序``、``程序列表``、
``↑ ↓ 选择    Enter 打开    Esc 关闭``、``153``、``255``、``178``。

原文 `ProgramDelegate.paint` 的常量池：``14``、``8``、``-14``、``-8``、``2``、``18``、
``28``、``0``、``0.65``、`` · ``、``已打开``、``''``、``12``、``16``、``5``、``-26``、
``26``。

原文 `_refresh` 的常量池：``'\\n'``、``0``、``活动程序``、``搜索结果``、
``最近打开 · 全部程序``、``  ·  ``、`` 项``、``''``、``没有匹配的程序``、
``未发现活动程序``、``连接机器人并同步程序，或打开本地项目文件夹``。

原文 `showAtTop` 的常量池：``680``、``280``、``32``、``510``、``220``、``100``、``2``、
``58``；`eventFilter` 的：``True``、``-1``、``1``、``6``、``0``。

原文 `QuickOpenMixin` 的常量池：``设备已变化``、
``请重新打开快速打开列表，选择当前设备的程序。``、
``设备已断开，请重新连接后打开快速打开列表``、``上次读取正在结束，请稍后点击刷新``、
``设备已变化，请重新打开快速打开列表``、``程序列表中未找到 ``、``、``、
``，请同步后重试``、``当前活动程序均为 System 或 PC 程序，已隐藏``、
``正在读取机器人任务和示教器当前程序…``、``读取机器人运行、暂停及示教器当前程序``、
``请先连接机器人``、``刷新活动程序``、``读取中…``、``已打开``、``.ls``、
``设备：``、``（``、``）``、``本地：``、``Local: ``、`` · ``、``is_system``、``50``、
``route_key``、``filename``。
"""
from __future__ import unicode_literals

import os
from dataclasses import dataclass

from PyQt5.QtCore import QEvent, QPoint, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter
from PyQt5.QtWidgets import (QDialog, QGraphicsDropShadowEffect, QHBoxLayout,
                             QListWidgetItem, QStyleOptionViewItem, QVBoxLayout)
from qfluentwidgets import (BodyLabel, CaptionLabel, FluentIcon as FIF,
                            FlyoutViewBase, LineEdit, ListItemDelegate, ListWidget,
                            StrongBodyLabel, TransparentPushButton, getFont,
                            isDarkTheme, themeColor)

# --------------------------------------------------------------- 盒子上的字（原文常量池）
TITLE = "程序快速打开"
SHORTCUT = "Ctrl+P"
PLACEHOLDER = "搜索程序名或注释…"
SEARCH_ACCESSIBLE = "搜索程序名或注释"
BUTTON_ACTIVE = "查看活动程序"
BUTTON_REFRESH = "刷新活动程序"
BUTTON_LOADING = "读取中…"
BUTTON_BACK = "返回全部程序"
SCOPE_ACTIVE = "活动程序"
SCOPE_RESULTS = "搜索结果"
SCOPE_ALL = "最近打开 · 全部程序"
COUNT_JOIN = "  ·  "
COUNT_SUFFIX = " 项"
LIST_ACCESSIBLE = "程序列表"
HINT = "↑ ↓ 选择    Enter 打开    Esc 关闭"
MESSAGE_SYSTEM = "仅显示用户 LS 程序，已隐藏 System 和 PC 程序"
EMPTY_ALL = "没有匹配的程序"
EMPTY_ACTIVE = "未发现活动程序"
EMPTY_HINT = "连接机器人并同步程序，或打开本地项目文件夹"
OBJECT_NAME = "quickOpenDialog"

# ------------------------------------------------- 原文 mainwindow_quick_open.py 的话术
DEVICE_CHANGED_TITLE = "设备已变化"
DEVICE_CHANGED_TEXT = "请重新打开快速打开列表，选择当前设备的程序。"
DEVICE_GONE = "设备已断开，请重新连接后打开快速打开列表"
BUSY_QUERY = "上次读取正在结束，请稍后点击刷新"
STALE_LIST = "设备已变化，请重新打开快速打开列表"
MISSING_PREFIX = "程序列表中未找到 "
MISSING_JOIN = "、"
MISSING_SUFFIX = "，请同步后重试"
HIDDEN_SYSTEM = "当前活动程序均为 System 或 PC 程序，已隐藏"
LOADING_TEXT = "正在读取机器人任务和示教器当前程序…"
TOOLTIP_ACTIVE = "读取机器人运行、暂停及示教器当前程序"
TOOLTIP_NEED_DEVICE = "请先连接机器人"
LOCAL_LABEL = "本地："
DEVICE_LABEL = "设备："
BRACKET_LEFT = "（"
BRACKET_RIGHT = "）"
SHORT_SUFFIX = ".ls"
RECENT_KEY = "quickOpenRecent"          # 原文 cfg.get('quickOpenRecent', []) 里那一串
RECENT_LIMIT = 50                       # 原文 recent[:50]

# --------------------------------------------------------------- 行与盒子的数字（见上头说明）
ROW_WIDTH = 300                         # ProgramDelegate.sizeHint -> QSize(300, 64)
ROW_HEIGHT = 64
ROW_PAD_X = 14                          # paint: rect.adjusted(14, 8, -14, -8)
ROW_PAD_Y = 8
ROW_ICON = 18                           # 行首那个 CODE 图标 18×18
ROW_ICON_TOP = 2                        # 图标比行顶低 2 px
ROW_TEXT_LEFT = 28                      # 程序名从行左起 28 px
ROW_TITLE_SIZE = 12                     # getFont(12, QFont.DemiBold)
ROW_TITLE_HEIGHT = 16
ROW_BADGE_SIZE = 12
ROW_BADGE_GAP = 5
ROW_BADGE_RESERVE = 26                  # 小标最多占这么宽（-26）
ROW_DETAIL_TOP = 26                     # 副行从行顶 26 px 起
SECONDARY_ALPHA = 0.65                  # 副行透明度
DETAIL_JOIN = " · "                     # 注释与来源之间那个点
BADGE_OPENED = "已打开"

DIALOG_WIDTH = 680                      # showAtTop: 宽 680、高 280
DIALOG_HEIGHT = 280
DIALOG_EDGE_GAP = 32                    # 左右至少留 32 px（× 2）
DIALOG_MIN_WIDTH = 510
DIALOG_MIN_HEIGHT = 220
DIALOG_BOTTOM_RESERVE = 100             # 高度上限：窗口高减去这 100 px
DIALOG_TOP_GAP = 58                     # 距窗口顶端 58 px
SHADOW_BLUR = 35                        # shadow.setBlurRadius(35)
SHADOW_OFFSET_Y = 8                     # shadow.setOffset(0, 8)
SHADOW_ALPHA = 80                       # _applyTheme: QColor(0, 0, 0, 80)
SHADOW_THEME_OFFSET_Y = 30              # _applyTheme: setOffset(0, 30)
OUTER_SPACING = 1
PANEL_SPACING = 16
HEAD_SPACING = 4
ROW_SPACING = 12
PAGE_STEP = 6                           # PageUp / PageDown 一次 6 行
HINT_COLOR_LIGHT = (153, 153, 153)      # QColor(153, 153, 153)
HINT_COLOR_DARK = (255, 255, 255, 178)  # QColor(255, 255, 255, 178)

TYPE_LOCAL = "LOCAL"
TYPE_REMOTE = "REMOTE"
SYSTEM_NAMES = ("SYSTEM", "PC")


@dataclass
class ProgramEntry:
    """一行程序。

    字段名与次序照原文 data class 的默认值表：``filename``、``file_type``、``full_path``、
    ``route_key``、``source``、``comment``、``opened``、``status``、``device_key``；
    池子里 ``''`` 与 ``False`` 各只出现一次，所以除 ``filename`` 外都算有默认值。
    """

    filename: str
    file_type: str = ""
    full_path: str = ""
    route_key: str = ""
    source: str = ""
    comment: str = ""
    opened: bool = False
    status: str = ""
    device_key: str = ""


def program_name(filename):
    """文件名去掉目录与后缀，就是拿来做匹配的「程序名」（原文用 os.path.splitext）。"""
    return os.path.splitext(os.path.basename(str(filename or "")))[0]


def entry_key(entry):
    """最近打开表里认一行的键：原文认 route_key，没有就退回文件名。"""
    return str(entry.route_key or entry.filename or "").casefold()


def recent_key_of(item):
    """最近打开表里的一条：原文存字典（route_key / filename），也可能是一条字符串。"""
    if isinstance(item, dict):
        return str(item.get("route_key") or item.get("filename") or "").casefold()
    return str(item or "").casefold()


def is_system_program(filename):
    """.ls 结尾的才算用户程序；System / PC 那两类不算。"""
    name = str(filename or "")
    return (not name.lower().endswith(SHORT_SUFFIX)
            or program_name(name).upper() in SYSTEM_NAMES)


def collect_entries(local_files=(), remote_names=(), open_names=(), device_name="",
                    device_ip="", device_key="", local_label=""):
    """把三处程序凑成一张表：本地文件、机器人程序名单、编辑器里已打开的。

    ``local_files`` 每条是 ``(文件名, 绝对路径)`` 或一个绝对路径；``remote_names`` 是控制器
    回的程序名；``open_names`` 是已经打开的那些（大小写不敏感）。来源那两句照原文：
    本地的写 ``本地：<文件夹>``，机器人的写 ``设备：<名字>（<IP>）``。

    原文这一头还多三样，复刻这里没有：``excluded_routes``（本地与设备同一份只留设备
    那条）、``is_file_openable_for_pane_actions``（判这一页能不能开）、以及从已打开的
    正文里用 ``extract_program_comment`` 摘注释——所以复刻的 ``comment`` 一律是空的。
    """
    opened = {str(name or "").casefold() for name in (open_names or ())}
    label = local_label or LOCAL_LABEL
    entries = []
    seen = set()
    for item in local_files or ():
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            filename, path = str(item[0]), str(item[1])
        else:
            path = str(item or "")
            filename = os.path.basename(path)
        if not filename:
            continue
        token = ("local", filename.casefold())
        if token in seen:
            continue
        seen.add(token)
        entries.append(ProgramEntry(
            filename=filename, file_type=TYPE_LOCAL, full_path=path, route_key=path,
            source=label + os.path.dirname(path),
            opened=filename.casefold() in opened))
    device_source = DEVICE_LABEL + str(device_name or "")
    if device_ip:
        device_source += BRACKET_LEFT + str(device_ip) + BRACKET_RIGHT
    for name in remote_names or ():
        filename = str(name or "")
        if not filename:
            continue
        token = ("remote", filename.casefold())
        if token in seen:
            continue
        seen.add(token)
        entries.append(ProgramEntry(
            filename=filename, file_type=TYPE_REMOTE, route_key=filename.casefold(),
            source=device_source, opened=filename.casefold() in opened,
            device_key=str(device_key or "")))
    return entries


def remember_recent(recent, entry, limit=RECENT_LIMIT):
    """把这次打开的挪到最前，最多留 ``limit`` 条（原文 recent[:50]）。

    记的是字典，两个键照原文：``route_key``、``filename``。
    """
    key = entry_key(entry)
    record = {"route_key": entry.route_key or entry.filename,
              "filename": entry.filename}
    kept = [item for item in (recent or []) if recent_key_of(item) != key]
    kept.insert(0, record)
    return kept[:limit]


def filter_programs(entries, query, recent):
    """名称优先于注释；同一匹配等级内按最近访问排序（原文 docstring 原话）。

    等级：名称前缀 0、名称含 1、注释含 2、来源或文件名含 3；空查询全都算命中（0），
    这样刚打开时就是「最近打开」那页。``recent`` 里排得越前，同级里越靠前。
    """
    needle = str(query or "").strip().casefold()
    order = {}
    for index, item in enumerate(recent or ()):
        key = recent_key_of(item)
        if key and key not in order:
            order[key] = index
    unknown = len(order) + 1        # 不在最近打开里的排在它们后面
    ranked = []
    for entry in entries or ():
        name = program_name(entry.filename).casefold()
        score = -1
        if not needle:
            score = 0
        elif name.startswith(needle):
            score = 0
        elif needle in name:
            score = 1
        elif needle in str(entry.comment or "").casefold():
            score = 2
        elif needle in (str(entry.source or "") + entry.filename).casefold():
            score = 3
        if score < 0:
            continue
        ranked.append((score, order.get(entry_key(entry), unknown), entry))
    ranked.sort(key=lambda item: item[:-1])
    return [item[-1] for item in ranked]


def active_entries(entries):
    """「活动程序」那一页：只留 .ls，System / PC 剔掉；剔空时那句话也照原文给。"""
    kept = [entry for entry in entries or () if not is_system_program(entry.filename)]
    if not kept:
        return [], HIDDEN_SYSTEM
    return kept, ""


class ProgramDelegate(ListItemDelegate):
    """固定两行，长注释和路径省略显示，完整内容放在提示中（原文 docstring 原话）。

    上行是程序名（12 px DemiBold，太长从中间省略）加右边主题色小标（状态、已打开），
    下行是「注释 · 来源」（12 px，透明度 0.65，太长从右边省略）。
    """

    def sizeHint(self, option, index):                  # noqa: N802 - Qt 的驼峰
        return QSize(ROW_WIDTH, ROW_HEIGHT)

    def initStyleOption(self, option, index):           # noqa: N802
        super(ProgramDelegate, self).initStyleOption(option, index)
        option.text = ""                                # 文字自己画，压掉基类那一行

    def paint(self, painter, option, index):
        entry = index.data(Qt.UserRole)
        style_option = QStyleOptionViewItem(option)
        super(ProgramDelegate, self).paint(painter, style_option, index)
        if not isinstance(entry, ProgramEntry):
            return
        painter.save()
        rect = option.rect
        painter.setClipRect(rect.adjusted(ROW_PAD_X, ROW_PAD_Y,
                                          -ROW_PAD_X, -ROW_PAD_Y))
        painter.setRenderHint(QPainter.Antialiasing, True)

        icon_rect = QRectF(rect.left() + ROW_PAD_X, rect.top() + ROW_PAD_Y + ROW_ICON_TOP,
                           ROW_ICON, ROW_ICON)
        FIF.CODE.render(painter, icon_rect)

        text_color = QColor(255, 255, 255) if isDarkTheme() else QColor(0, 0, 0)
        badges = []
        if entry.status:
            badges.append(entry.status)
        if entry.opened:
            badges.append(BADGE_OPENED)

        painter.setFont(getFont(ROW_TITLE_SIZE, QFont.DemiBold))
        metrics = painter.fontMetrics()
        badge_width = 0
        for text in badges:
            badge_width += metrics.horizontalAdvance(text) + ROW_BADGE_GAP
        title_left = rect.left() + ROW_TEXT_LEFT
        title_width = rect.width() - ROW_TEXT_LEFT - ROW_PAD_X - min(
            badge_width, ROW_BADGE_RESERVE)
        title = metrics.elidedText(entry.filename, Qt.ElideMiddle,
                                   max(ROW_ICON, int(title_width)))
        painter.setPen(text_color)
        painter.drawText(QRectF(title_left, rect.top() + ROW_PAD_Y,
                                max(1.0, float(title_width)), ROW_TITLE_HEIGHT),
                         Qt.AlignLeft | Qt.AlignVCenter, title)

        if badges:
            painter.setFont(getFont(ROW_BADGE_SIZE))
            badge_metrics = painter.fontMetrics()
            painter.setPen(themeColor())
            right = rect.right() - ROW_PAD_X
            for text in reversed(badges):
                width = badge_metrics.horizontalAdvance(text)
                painter.drawText(QRectF(right - width, rect.top() + ROW_PAD_Y,
                                        width, ROW_TITLE_HEIGHT),
                                 Qt.AlignRight | Qt.AlignVCenter, text)
                right -= width + ROW_BADGE_GAP

        detail = DETAIL_JOIN.join(part for part in (entry.comment, entry.source) if part)
        if detail:
            secondary = QColor(text_color)
            secondary.setAlphaF(SECONDARY_ALPHA)
            painter.setPen(secondary)
            painter.setFont(getFont(ROW_BADGE_SIZE))
            detail_metrics = painter.fontMetrics()
            detail_width = rect.width() - 2 * ROW_PAD_X
            detail_text = detail_metrics.elidedText(detail, Qt.ElideRight,
                                                    max(1, int(detail_width)))
            painter.drawText(QRectF(rect.left() + ROW_PAD_X, rect.top() + ROW_DETAIL_TOP,
                                    detail_width, ROW_TITLE_HEIGHT),
                             Qt.AlignLeft | Qt.AlignVCenter, detail_text)
        painter.restore()


class QuickOpenDialog(QDialog):
    """Ctrl+P 那口盒子：输入即筛，↑↓ 选，回车开。

    原文是 `Qt.Popup` 的浮层（不是模态对话框），复刻照旧：点外面自己收起来，收起来时
    发 ``dismissed``。三个信号与原文同名：``programSelected``、``activeProgramsRequested``、
    ``dismissed``。
    """

    programSelected = pyqtSignal(object)
    activeProgramsRequested = pyqtSignal()
    dismissed = pyqtSignal()

    def __init__(self, parent=None):
        super(QuickOpenDialog, self).__init__(
            parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName(OBJECT_NAME)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.entries = []
        self.recent = []
        self.active_mode = False
        self._active_entries = []
        self._active_message = ""

        # 外边距留给阴影：量一下阴影要占多大，四面留出来（原文就是这么算的）
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(SHADOW_BLUR)
        shadow.setOffset(0, SHADOW_OFFSET_Y)
        self.setGraphicsEffect(shadow)
        self.shadow = shadow
        box = shadow.boundingRectFor(QRectF(0, 0, 0, 0))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(abs(int(box.left())), abs(int(box.top())),
                                 abs(int(box.right())), abs(int(box.bottom())))
        outer.setSpacing(OUTER_SPACING)
        self.surface = FlyoutViewBase(self)
        outer.addWidget(self.surface)

        panel = QVBoxLayout(self.surface)
        panel.setSpacing(PANEL_SPACING)

        heading = QHBoxLayout()
        heading.setSpacing(HEAD_SPACING)
        self.titleLabel = StrongBodyLabel(TITLE, self.surface)
        heading.addWidget(self.titleLabel)
        heading.addStretch(1)
        self.shortcutLabel = CaptionLabel(SHORTCUT, self.surface)
        heading.addWidget(self.shortcutLabel)
        panel.addLayout(heading)

        row = QHBoxLayout()
        row.setSpacing(ROW_SPACING)
        self.searchEdit = LineEdit(self.surface)
        self.searchEdit.setPlaceholderText(PLACEHOLDER)
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setAccessibleName(SEARCH_ACCESSIBLE)
        row.addWidget(self.searchEdit, 1)
        self.activeButton = TransparentPushButton(FIF.VIEW, BUTTON_ACTIVE, self.surface)
        self.activeButton.setToolTip(TOOLTIP_ACTIVE)
        row.addWidget(self.activeButton)
        self.backButton = TransparentPushButton(FIF.RETURN, BUTTON_BACK, self.surface)
        self.backButton.hide()
        row.addWidget(self.backButton)
        panel.addLayout(row)

        self.scopeLabel = CaptionLabel(SCOPE_ALL, self.surface)
        panel.addWidget(self.scopeLabel)

        self.resultList = ListWidget(self.surface)
        self.resultList.setAccessibleName(LIST_ACCESSIBLE)
        self.resultList.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.resultList.setVerticalScrollMode(ListWidget.ScrollPerPixel)
        self.resultList.setItemDelegate(ProgramDelegate(self.resultList))
        panel.addWidget(self.resultList, 1)

        self.messageLabel = BodyLabel(MESSAGE_SYSTEM, self.surface)
        self.messageLabel.setWordWrap(True)
        panel.addWidget(self.messageLabel)

        self.hintLabel = CaptionLabel(HINT, self.surface)
        panel.addWidget(self.hintLabel)

        self.searchEdit.textChanged.connect(self._refresh)
        self.searchEdit.installEventFilter(self)
        self.resultList.installEventFilter(self)
        self.resultList.itemClicked.connect(self._choose)
        self.activeButton.clicked.connect(self.activeProgramsRequested.emit)
        self.backButton.clicked.connect(self._showAll)
        self._setHintColor(self.messageLabel)
        self._setHintColor(self.hintLabel)
        self._applyTheme()

    # ------------------------------------------------------------------ 主题
    @staticmethod
    def _setHintColor(label):
        """qfluentwidgets 新版 setTextColor(浅色, 深色)；旧版只有一个参数。"""
        try:
            label.setTextColor(QColor(*HINT_COLOR_LIGHT), QColor(*HINT_COLOR_DARK))
        except TypeError:
            label.setTextColor(QColor(*HINT_COLOR_LIGHT))

    def _applyTheme(self):
        """原文 _applyTheme 第 191 行：阴影 80 的透明黑、往下 30，再让两处重画。"""
        self.shadow.setColor(QColor(0, 0, 0, SHADOW_ALPHA))
        self.shadow.setOffset(0, SHADOW_THEME_OFFSET_Y)
        self.surface.update()
        self.resultList.viewport().update()

    # -------------------------------------------------------------- 装数据
    def prepare(self, entries, recent, connected=True):
        """原文 prepare 第 196 行：开之前调一次——一表程序、一表最近打开、有没有设备。"""
        self.entries = list(entries or [])
        self.recent = list(recent or [])
        self.active_mode = False
        self._active_entries = []
        self._active_message = ""
        self.backButton.hide()
        self.activeButton.setEnabled(bool(connected))
        self.activeButton.setText(BUTTON_ACTIVE)
        self.activeButton.setToolTip(TOOLTIP_ACTIVE if connected else TOOLTIP_NEED_DEVICE)
        self.searchEdit.clear()
        self._refresh()

    def setActiveLoading(self):
        """原文 setActiveLoading 第 220 行：点了「查看活动程序」，先写「正在读…」。"""
        self.active_mode = True
        self._active_entries = []
        self._active_message = LOADING_TEXT
        self.searchEdit.clear()
        self.backButton.show()
        self.activeButton.setEnabled(False)
        self.activeButton.setText(BUTTON_LOADING)
        self._refresh()

    def setActivePrograms(self, entries, message=""):
        """原文 setActivePrograms 第 230 行：读回来了，按钮换回「刷新活动程序」。"""
        self.active_mode = True
        self._active_entries = list(entries or [])
        self._active_message = str(message or "")
        self.backButton.show()
        self.activeButton.setEnabled(True)
        self.activeButton.setText(BUTTON_REFRESH)
        self._refresh()

    def _showAll(self):
        """原文 _showAll 第 237 行：「返回全部程序」，回到最近打开那页。"""
        self.active_mode = False
        self._active_entries = []
        self._active_message = ""
        self.backButton.hide()
        self.activeButton.setEnabled(True)
        self.activeButton.setText(BUTTON_ACTIVE)
        self.searchEdit.clear()
        self._refresh()
        self.searchEdit.setFocus(Qt.ShortcutFocusReason)
        return self.entries

    # -------------------------------------------------------------- 刷新
    def _refresh(self):
        """原文 _refresh 第 244 行：按搜索框筛一遍，重排行、改小标题、换提示语。"""
        source = self._active_entries if self.active_mode else self.entries
        matches = filter_programs(source, self.searchEdit.text(), self.recent)
        self.resultList.clear()
        for entry in matches:
            item = QListWidgetItem(entry.filename)
            item.setData(Qt.UserRole, entry)
            detail = "\n".join(part for part in (entry.comment, entry.source,
                                                 entry.status) if part)
            item.setToolTip(detail)
            item.setData(Qt.AccessibleTextRole,
                         (entry.filename + "\n" + detail).strip())
            self.resultList.addItem(item)
        if matches:
            self.resultList.setCurrentRow(0)

        query = self.searchEdit.text().strip()
        if self.active_mode:
            scope = SCOPE_ACTIVE
        elif query:
            scope = SCOPE_RESULTS
        else:
            scope = SCOPE_ALL
        self.scopeLabel.setText("%s%s%d%s" % (scope, COUNT_JOIN, len(matches),
                                              COUNT_SUFFIX))

        if self.active_mode:
            message = self._active_message
            if not matches and not message:
                message = EMPTY_ACTIVE
        elif matches:
            message = ""
        elif source:
            message = EMPTY_ALL
        else:
            message = EMPTY_HINT
        self.messageLabel.setText(message)
        self.messageLabel.setVisible(bool(message))
        return matches

    refresh = _refresh        # 复刻里有的地方按 Qt 习惯叫 refresh

    # -------------------------------------------------------------- 选与关
    def _choose(self, item=None):
        """原文 _choose 第 266 行：先收盒子，再把选中的那一行发出去。"""
        item = item or self.resultList.currentItem()
        if item is None:
            return None
        entry = item.data(Qt.UserRole)
        self.accept()
        self.programSelected.emit(entry)
        return entry

    choose = _choose

    def currentEntry(self):
        item = self.resultList.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def eventFilter(self, watched, event):               # noqa: N802
        """原文 eventFilter 第 279 行：回车开、↑↓ 一行、PageUp/PageDown 六行。"""
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                if self._choose() is not None:
                    return True
            elif key in (Qt.Key_Down, Qt.Key_Up, Qt.Key_PageDown, Qt.Key_PageUp):
                count = self.resultList.count()
                if count:
                    step = PAGE_STEP if key in (Qt.Key_PageDown, Qt.Key_PageUp) else 1
                    if key in (Qt.Key_Up, Qt.Key_PageUp):
                        step = -step
                    row = min(max(0, self.resultList.currentRow() + step), count - 1)
                    self.resultList.setCurrentRow(row)
                    self.resultList.scrollToItem(self.resultList.currentItem())
                    return True
        return super(QuickOpenDialog, self).eventFilter(watched, event)

    def hideEvent(self, event):                          # noqa: N802
        self.dismissed.emit()
        super(QuickOpenDialog, self).hideEvent(event)

    # -------------------------------------------------------------- 摆位
    def showAtTop(self):
        """原文 showAtTop 第 209 行：贴主窗口顶端居中，680×280，边上至少 32 px。"""
        parent = self.parentWidget()
        width, height = DIALOG_WIDTH, DIALOG_HEIGHT
        left, top = DIALOG_EDGE_GAP, DIALOG_TOP_GAP
        if parent is not None:
            width = min(DIALOG_WIDTH, max(DIALOG_MIN_WIDTH,
                                          parent.width() - 2 * DIALOG_EDGE_GAP))
            height = min(DIALOG_HEIGHT, max(DIALOG_MIN_HEIGHT,
                                            parent.height() - DIALOG_BOTTOM_RESERVE))
            origin = parent.mapToGlobal(parent.rect().topLeft())
            left = origin.x() + max(DIALOG_EDGE_GAP, (parent.width() - width) // 2)
            top = origin.y() + DIALOG_TOP_GAP
        self.resize(width, height)
        self.move(QPoint(left, top))
        self.show()
        self.searchEdit.setFocus(Qt.ShortcutFocusReason)
        self.searchEdit.selectAll()
        return self
