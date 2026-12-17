# -*- coding: utf-8 -*-
"""The empty-editor page: the original's WelcomePage, rebuilt.

Everything here is read from app/ui/components/welcome_page.py (module at file
offset 0x1F2624 in the program, 7,627 bytes; 19,191 bytes once decompressed):

* ``__init__`` (source line 12) holds the header fonts, the ten colours and -
 in order - every sentence the page shows.
* ``FeatureCard.__init__`` (line 39) gives the card numbers: minimum height 148,
 spacing 10, margins 20, icon 32, dark title #d4d4d4 / light #666666.
* ``_updateResponsiveLayout`` (line 68) is the only sizing rule on the page:
 the column of content is ``max(320, min(width - 40, 820))`` wide and the two
 card grids switch to a single column below 680 px.
* ``addGuideStep`` (line 88) - step badge 24 px, spacing 15, bold "Segoe UI" 10.
* ``addShortcutItem`` (line 108) - key badge 190x26, "Consolas" 8, radius 4,
 dark #3e3e3e / #d4d4d4 / #555, light #f0f0f0 / #333 / #ccc.
* ``addFeatureItem`` (line 128) - the "• " bullet and the bold title.

The page is purely informational: the original puts no button on it, so this
rebuild puts none either (new programs, folders and the device dialog are all
one click away in the toolbar and the explorer).

Three things are the rebuild's own, each marked 复刻新增 below: the small
character badge that stands in for the four-colour icon set, the wording of one
capability line that named a third-party product, and the scrollbar styling.
"""

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import config
import theme

# -- header (welcome_page.py __init__) ------------------------------------
TITLE_FAMILY = "Segoe UI"
TITLE_PX = 32
SLOGAN_PX = 14
SLOGAN_COLORS = ("#cccccc", "#555555")
GUIDE_TOP_GAP = 24

# -- the column that holds everything (_updateResponsiveLayout) ----------
CONTAINER_MIN = 320
CONTAINER_MAX = 820
CONTAINER_MARGIN = 40
COLUMN_BREAK = 680

# -- FeatureCard --------------------------------------------------------
CARD_MIN_HEIGHT = 148
CARD_SPACING = 10
CARD_MARGINS = 20
CARD_ICON = 32
CARD_TITLE_COLORS = ("#d4d4d4", "#666666")

# -- addGuideStep -------------------------------------------------------
STEP_BADGE = 24
STEP_SPACING = 15
STEP_FAMILY = "Segoe UI"
STEP_PX = 10
STEP_BADGE_COLORS = ("#333333", "#e0e0e0")
STEP_TEXT_COLORS = ("#ffffff", "#333333")

# -- addShortcutItem ----------------------------------------------------
SHORTCUT_WIDTH = 190
SHORTCUT_HEIGHT = 26
SHORTCUT_FAMILY = "Consolas"
SHORTCUT_PX = 8
SHORTCUT_BADGE_BG = ("#3e3e3e", "#f0f0f0")
SHORTCUT_BADGE_TEXT = ("#d4d4d4", "#333333")
SHORTCUT_BADGE_BORDER = ("#555555", "#cccccc")

# -- addFeatureItem -----------------------------------------------------
BULLET = u"• "
FOOTER_COLORS = ("#666666", "#999999")

# -- the text itself, in the order the page adds it ---------------------
# 原程序标题是 APP_NAME、副标题是 APP_SLOGAN（app/core/constants.py）。
SLOGAN = config.APP_SLOGAN

# (图标, 标题, 说明) —— 原版用 FluentIcon 的 EDIT/SYNC/VIEW/HISTORY/SEARCH/LAYOUT
# 线框图标；复刻没有那个图标库，用 QPainter 按同样造型画（见 FeatureBadge，
# 第 199 轮：原来是一个写汉字的方块，「编/同/监/比/导/视」，跟原版差得太远）。
FEATURES = (
    ("edit", u"智能编辑", u"语法高亮、智能补全、实时纠错、自动缩进与一键格式化。"),
    ("sync", u"安全同步", u"FTP 直连机器人，上传前检测远程冲突，并自动保留历史版本。"),
    ("view", u"实时监控", u"统一监控寄存器、I/O 与程序变量，支持查看注释和修改当前值。"),
    ("history", u"版本比较", u"查看我的修改、机器人变化与上传影响，配合行修改标记定位差异。"),
    ("search", u"高效导航", u"支持正则查找、全局搜索、转至定义，并可与监控面板联动。"),
    ("layout", u"灵活视图", u"标签页可向右或向下拆分，也可用双视图同步查看同一程序。"),
)

GUIDE_TITLE = u"快速开始流程："
GUIDE_STEPS = (
    (u"连接设备", u"点击工具栏“连接”按钮选择设备，连接时会自动检查 FTP 写入权限"),
    (u"打开程序", u"同步远程程序列表后按需打开，也可以打开本地文件夹或直接拖入文件"),
    (u"编辑验证", u"使用补全、纠错、查找、监控或分屏完成编辑，必要时比较程序版本"),
    (u"保存上传", u"Ctrl+S 保存；机器人版本已变化时会先提示查看差异，避免意外覆盖"),
)

CAPABILITY_TITLE = u"更多实用能力："
CAPABILITIES = (
    (u"开放语法", u"通过“帮助 > 语法编辑器”维护补全、纠错与高亮规则"),
    (u"历史备份", u"上传前自动留档，也可备份机器人全部文件并查看程序历史版本"),
    (u"批量处理", u"支持批量上传、保存 LS 或 TP，以及拖拽文件和文件夹快速操作"),
    # 原文此处写了第三方产品的名字，复刻换成中性的说法（# 复刻新增）。
    (u"设备辅助", u"支持 IP 校验、端口扫描及设备快速添加"),
    (u"个性设置", u"支持深色模式、编辑器背景图片、字体缩放和调试日志导出"),
    # 原文如此（「更搞笑」是原程序里的写法，复刻照抄）。
    (u"高效编辑", u"不仅支持连接机器人，也支持打开本地文件夹，更搞笑的完成代码编辑"),
)

SHORTCUT_TITLE = u"常用快捷键："
SHORTCUTS = (
    (u"Ctrl + S", u"保存文件；远程程序执行上传和冲突检查"),
    (u"Ctrl + F", u"在当前文件中查找并替换"),
    (u"Ctrl + Shift + F", u"在全部程序中搜索"),
    (u"Ctrl + /", u"切换选中内容的注释状态"),
    (u"Ctrl + Alt + L", u"格式化当前代码"),
    (u"F12 / Ctrl + 左键", u"转至程序或标签定义"),
    (u"Ctrl + 滚轮 / ↑↓", u"调整编辑器字体大小"),
)

FOOTER = u"让编程回归专注，让效率触手可及 | 专注 FANUC LS 程序编辑与调试"


def _pick(pair, dark):
    return pair[0] if dark else pair[1]


class FeatureBadge(QWidget):
    """卡片左上角那枚线框图标（原版 FluentIcon 的六个造型）。

    第 199 轮：原来是一个写着汉字（编/同/监/比/导/视）的方块，跟原版完全不是一个东西。
    这里用 QPainter 在 32×32 的坐标系里画：铅笔 / 循环箭头 / 眼睛 / 时钟 / 放大镜 / 田字格。
    """

    def __init__(self, kind, dark=True, parent=None):
        super(FeatureBadge, self).__init__(parent)
        self.kind = kind
        self.dark = bool(dark)
        self.setFixedSize(CARD_ICON, CARD_ICON)

    def apply_theme(self, dark):
        self.dark = bool(dark)
        self.update()

    # -- 六个造型（都在 32×32 的坐标里）----------------------------------
    def _draw_edit(self, painter):
        painter.drawLine(QPointF(7, 25), QPointF(9, 19))
        path = QPainterPath(QPointF(9, 19))
        path.lineTo(20, 8)
        path.lineTo(24, 12)
        path.lineTo(13, 23)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(18, 10), QPointF(22, 14))

    def _draw_sync(self, painter):
        painter.drawArc(QRectF(6, 6, 20, 20), 35 * 16, 250 * 16)
        painter.drawArc(QRectF(6, 6, 20, 20), 215 * 16, 250 * 16)
        painter.drawLine(QPointF(24, 5), QPointF(26, 10))
        painter.drawLine(QPointF(26, 10), QPointF(21, 11))
        painter.drawLine(QPointF(8, 27), QPointF(6, 22))
        painter.drawLine(QPointF(6, 22), QPointF(11, 21))

    def _draw_view(self, painter):
        path = QPainterPath(QPointF(4, 16))
        path.quadTo(QPointF(16, 4), QPointF(28, 16))
        path.quadTo(QPointF(16, 28), QPointF(4, 16))
        painter.drawPath(path)
        painter.drawEllipse(QPointF(16, 16), 4, 4)

    def _draw_history(self, painter):
        painter.drawEllipse(QPointF(16, 17), 9, 9)
        painter.drawLine(QPointF(16, 17), QPointF(16, 11))
        painter.drawLine(QPointF(16, 17), QPointF(20, 19))
        painter.drawLine(QPointF(11, 5), QPointF(15, 7))
        painter.drawLine(QPointF(21, 5), QPointF(17, 7))

    def _draw_search(self, painter):
        painter.drawEllipse(QPointF(14, 14), 7, 7)
        painter.drawLine(QPointF(19.5, 19.5), QPointF(26, 26))

    def _draw_layout(self, painter):
        painter.drawRoundedRect(QRectF(6, 8, 20, 16), 2, 2)
        painter.drawLine(QPointF(16, 8), QPointF(16, 24))
        painter.drawLine(QPointF(6, 16), QPointF(26, 16))

    def paintEvent(self, event):
        colors = theme.palette(self.dark)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(colors["border"]))
        painter.drawRoundedRect(QRectF(0, 0, self.width() - 1, self.height() - 1), 6, 6)

        pen = QPen(QColor(colors["text_dim"]))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        size = float(min(self.width(), self.height()))
        painter.translate((self.width() - size) / 2.0, (self.height() - size) / 2.0)
        painter.scale(size / 32.0, size / 32.0)
        draw = getattr(self, "_draw_" + str(self.kind), None) or self._draw_edit
        draw(painter)
        painter.end()


class FeatureCard(QFrame):
    """FeatureCard (line 39): a card with a badge, a bold title and a caption."""

    def __init__(self, glyph, title, text, dark=True, parent=None):
        super().__init__(parent)
        self.dark = bool(dark)
        self.setMinimumHeight(CARD_MIN_HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._glyph = glyph
        self._title = title
        self._text = text

        layout = QVBoxLayout(self)
        layout.setContentsMargins(CARD_MARGINS, CARD_MARGINS,
                                  CARD_MARGINS, CARD_MARGINS)
        layout.setSpacing(CARD_SPACING)

        self.badge = FeatureBadge(glyph, self.dark, self)
        layout.addWidget(self.badge)

        self.title_label = QLabel(title, self)
        self.text_label = QLabel(text, self)
        self.text_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.text_label, 1)
        self.apply_theme(self.dark)

    def apply_theme(self, dark):
        self.dark = bool(dark)
        colors = theme.palette(dark)
        # # 复刻新增：CardWidget 的卡片底色来自 qfluentwidgets 库本身（模块常量里没有），
        # 这里取比窗口稍亮一档的 surface_alt，边框用主题的 border。
        self.setStyleSheet(
            "FeatureCard { background: %s; border: 1px solid %s;"
            " border-radius: 6px; }"
            % (colors["surface_alt"], colors["border"]))
        self.badge.apply_theme(dark)
        self.title_label.setStyleSheet(
            "color: %s; font-weight: 600; font-size: 14px;"
            % _pick(CARD_TITLE_COLORS, dark))
        self.text_label.setStyleSheet(
            "color: %s; font-size: 12px;" % colors["text_dim"])


class HelpBody(QWidget):
    """The whole page, without a scroll area around it."""

    def __init__(self, dark=True, parent=None):
        super().__init__(parent)
        self.dark = bool(dark)
        self.cards = []
        self.detail_items = []
        self.step_badges = []
        self.key_badges = []
        self._columns = 0
        self._build()
        self.apply_theme(self.dark)

    # -- construction ---------------------------------------------------
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.center = QWidget(self)
        outer.addWidget(self.center, 0, Qt.AlignHCenter)
        outer.addStretch(1)

        column = QVBoxLayout(self.center)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(GUIDE_TOP_GAP)

        # header: APP_NAME in 32 px, APP_SLOGAN in 14 px
        header = QVBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)
        self.title_label = QLabel(config.APP_NAME, self.center)
        self.slogan_label = QLabel(SLOGAN, self.center)
        header.addWidget(self.title_label)
        header.addWidget(self.slogan_label)
        column.addLayout(header)

        self.feature_grid = QGridLayout()
        self.feature_grid.setContentsMargins(0, 0, 0, 0)
        self.feature_grid.setHorizontalSpacing(CARD_SPACING)
        self.feature_grid.setVerticalSpacing(CARD_SPACING)
        column.addLayout(self.feature_grid)
        for glyph, title, text in FEATURES:
            self.cards.append(FeatureCard(glyph, title, text, self.dark, self.center))

        # guide steps
        self.guide_title = QLabel(GUIDE_TITLE, self.center)
        column.addWidget(self.guide_title)
        self.guide_box = QVBoxLayout()
        self.guide_box.setContentsMargins(0, 0, 0, 0)
        self.guide_box.setSpacing(STEP_SPACING)
        column.addLayout(self.guide_box)
        self.steps = []
        for number, (title, text) in enumerate(GUIDE_STEPS, 1):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(STEP_SPACING)
            badge = QLabel(str(number), self.center)
            badge.setFixedSize(STEP_BADGE, STEP_BADGE)
            badge.setAlignment(Qt.AlignCenter)
            self.step_badges.append(badge)
            body = QVBoxLayout()
            body.setContentsMargins(0, 0, 0, 0)
            body.setSpacing(2)
            head = QLabel(title, self.center)
            tail = QLabel(text, self.center)
            tail.setWordWrap(True)
            body.addWidget(head)
            body.addWidget(tail)
            row.addWidget(badge, 0, Qt.AlignTop)
            row.addLayout(body, 1)
            self.guide_box.addLayout(row)
            self.steps.append((head, tail))

        # more capabilities
        self.capability_title = QLabel(CAPABILITY_TITLE, self.center)
        column.addWidget(self.capability_title)
        self.detail_grid = QGridLayout()
        self.detail_grid.setContentsMargins(0, 0, 0, 0)
        self.detail_grid.setHorizontalSpacing(CARD_SPACING)
        self.detail_grid.setVerticalSpacing(CARD_SPACING)
        column.addLayout(self.detail_grid)
        for title, text in CAPABILITIES:
            self.detail_items.append(self._detail_widget(title, text))

        # shortcuts
        self.shortcut_title = QLabel(SHORTCUT_TITLE, self.center)
        column.addWidget(self.shortcut_title)
        self.shortcut_box = QVBoxLayout()
        self.shortcut_box.setContentsMargins(0, 0, 0, 0)
        self.shortcut_box.setSpacing(STEP_SPACING)
        column.addLayout(self.shortcut_box)
        self.shortcuts = []
        for keys, text in SHORTCUTS:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(STEP_SPACING)
            badge = QLabel(keys, self.center)
            badge.setFixedSize(SHORTCUT_WIDTH, SHORTCUT_HEIGHT)
            badge.setAlignment(Qt.AlignCenter)
            self.key_badges.append(badge)
            tail = QLabel(text, self.center)
            tail.setWordWrap(True)
            row.addWidget(badge, 0, Qt.AlignTop)
            row.addWidget(tail, 1)
            self.shortcut_box.addLayout(row)
            self.shortcuts.append(tail)

        self.footer_label = QLabel(FOOTER, self.center)
        self.footer_label.setWordWrap(True)
        column.addWidget(self.footer_label)

    def _detail_widget(self, title, text):
        widget = QWidget(self.center)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        head = QLabel(BULLET + title, widget)
        tail = QLabel(text, widget)
        tail.setWordWrap(True)
        layout.addWidget(head)
        layout.addWidget(tail)
        widget.head_label = head
        widget.tail_label = tail
        return widget

    # -- layout ---------------------------------------------------------
    def reflow(self, width):
        """_updateResponsiveLayout (line 68): one or two columns, 320..820 wide."""
        if width <= 0:
            return
        column = max(CONTAINER_MIN, min(width - CONTAINER_MARGIN, CONTAINER_MAX))
        if self.center.width() != column:
            self.center.setFixedWidth(column)
        columns = 1 if width < COLUMN_BREAK else 2
        if columns == self._columns:
            return
        self._columns = columns
        self._fill(self.feature_grid, self.cards, columns)
        self._fill(self.detail_grid, self.detail_items, columns)

    @staticmethod
    def _fill(grid, widgets, columns):
        while grid.count():
            grid.takeAt(0)
        for index, widget in enumerate(widgets):
            grid.addWidget(widget, index // columns, index % columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow(self.width())

    # -- theme ----------------------------------------------------------
    def apply_theme(self, dark):
        self.dark = bool(dark)
        colors = theme.palette(dark)
        for card in self.cards:
            card.apply_theme(dark)
        self.title_label.setStyleSheet(
            "color: %s; font-family: '%s'; font-size: %dpx; font-weight: 600;"
            % (colors["text"], TITLE_FAMILY, TITLE_PX))
        self.slogan_label.setStyleSheet(
            "color: %s; font-size: %dpx;"
            % (_pick(SLOGAN_COLORS, dark), SLOGAN_PX))
        for label in (self.guide_title, self.capability_title, self.shortcut_title):
            label.setStyleSheet(
                "color: %s; font-weight: 600; font-size: 14px;" % colors["text"])
        for badge in self.step_badges:
            badge.setStyleSheet(
                "background: %s; border-radius: %dpx; color: %s;"
                " font-family: '%s'; font-size: %dpx; font-weight: 600;"
                % (_pick(STEP_BADGE_COLORS, dark), STEP_BADGE // 2,
                   _pick(STEP_TEXT_COLORS, dark), STEP_FAMILY, STEP_PX))
        for head, tail in self.steps:
            head.setStyleSheet("color: %s; font-weight: 600;" % colors["text"])
            tail.setStyleSheet("color: %s; font-size: 12px;" % colors["text_dim"])
        for widget in self.detail_items:
            widget.head_label.setStyleSheet(
                "color: %s; font-weight: 600;" % colors["text"])
            widget.tail_label.setStyleSheet(
                "color: %s; font-size: 12px;" % colors["text_dim"])
        for badge in self.key_badges:
            badge.setStyleSheet(
                "background: %s; border: 1px solid %s; border-radius: 4px;"
                " color: %s; font-family: '%s'; font-size: %dpx;"
                % (_pick(SHORTCUT_BADGE_BG, dark), _pick(SHORTCUT_BADGE_BORDER, dark),
                   _pick(SHORTCUT_BADGE_TEXT, dark), SHORTCUT_FAMILY, SHORTCUT_PX))
        for tail in self.shortcuts:
            tail.setStyleSheet("color: %s; font-size: 12px;" % colors["text_dim"])
        self.footer_label.setStyleSheet(
            "color: %s; font-size: 12px;" % _pick(FOOTER_COLORS, dark))


class WelcomePage(QWidget):
    """What the editor shows before a program is open (a scrollable HelpBody)."""

    def __init__(self, dark=True, parent=None):
        super().__init__(parent)
        self.dark = bool(dark)
        self.body = HelpBody(self.dark, self)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.body)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.scroll)
        self.apply_theme(self.dark)

    def apply_theme(self, dark):
        self.dark = bool(dark)
        colors = theme.palette(dark)
        # 复刻新增：滚动区的底色要跟上主题，否则深色下会露出 Qt 默认的浅灰。
        self.setStyleSheet(
            "QScrollArea { background: %(bg)s; border: none; }"
            "QScrollArea > QWidget > QWidget { background: %(bg)s; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 0; }"
            "QScrollBar::handle:vertical { background: %(bar)s; border-radius: 3px;"
            " min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical"
            " { height: 0; }"
            % {"bg": colors["window"], "bar": colors["splitter"]})
        self.body.apply_theme(dark)
