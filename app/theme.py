"""Colours, fonts and stylesheets for the shell.

Every value here comes from the original's own data files, written down in
MECHANICS.md: config/config.json (theme, accent, font stack, font size) and
app/ui/components/status_bar.py + app/ui/code_editor.py (surfaces and the editor).
"""

ACCENT = "#009faa"
ACCENT_HOVER = "#00b8c4"
ACCENT_PRESSED = "#008a94"

UI_FONTS = ["Segoe UI", "Microsoft YaHei", "PingFang SC"]
MONO_FONTS = ["Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New"]

# Editor + syntax colours, dark / light.  Source: app/ui/code_editor.py updateStyle
# and config/fanuc_highlight.json.
DARK = {
    "window": "#272727",
    # Every surface the original paints itself is the window colour: the panel in
    # monitor_panel.py and MainWindow's own stylesheet are both #272727, and the
    # only #202020 surfaces are the status bar (status_bar.py) and the assistant's
    # reply bubble (agent_message_bubble.py).  So trees, lists and panels take the
    # window colour here too instead of a darker grey of their own.
    "surface": "#272727",
    "status_bar": "#202020",
    "status_border": "#333333",
    "status_idle": "#888888",
    "splitter": "#6a6a6a",
    "splitter_hover": "#b0b0b0",
    # 缩进参考线（第 63 轮）：原文 indent_guide_mixin.py 的 INDENT_GUIDE_COLOR_DARK /
    # INDENT_GUIDE_COLOR_LIGHT 是 QColor 的整数，字节码里看不到数值，这两档按编辑器
    # 底色估出来（estimated）。
    "indent_guide": "#3a3a3a",
    "indent_guide_active": "#5a5a5a",
    # 提示气泡：原文 app/ui/components/tooltip_utils.py 的 ThemedToolTipFilter 给控件装
    # 提示过滤器，深色底 #2d2d2d + 边 #444444、浅色底 #f3f3f3 + 边 #e0e0e0；第 71 轮已把
    # 这个过滤器复刻进复刻版的 tooltiputils.py（圆角 4 px、300 ms 延迟），AI 助手面板里
    # 已用上。窗口其它地方仍是这条全局 QToolTip 样式表（同一个 #2d2d2d/#444444 两档色）。
    "tooltip_bg": "#2d2d2d",
    # monitor_panel.py updateStyle: the panel is the window colour with a top rule,
    # its title bar is #2d2d2d with a #333333 bottom rule.
    "monitor_bg": "#272727",
    "monitor_border": "#333333",
    "monitor_header_bg": "#2d2d2d",
    "monitor_header_border": "#333333",
    # diagnostics_panel.py updateStyle（源文件第 65 行）：代码问题面板自己不是窗口色，
    # 深色底 #2d2d2d + 1 px 边 #333333。
    "problem_bg": "#2d2d2d",
    "problem_border": "#333333",
    "slot_border": "#3d3d3d",
    "tooltip_border": "#444444",
    "surface_alt": "#2b2b2b",
    "surface_hi": "#323232",
    "border": "#333333",
    "border_soft": "#3d3d3d",
    "column_line": "#9a9a9a",
    "text": "#ffffff",
    "text_dim": "#a0a0a0",
    "text_faint": "#7a7a7a",
    "hover": "#2a2d2e",
    "selected": "#113A5C",
    "editor_bg": "#1A1B1D",
    "editor_text": "#ffffff",
    "editor_selection": "#264f78",
    "editor_current_line": "#212226",
    "gutter": "#5a5d61",
    "gutter_active": "#c7ccd1",
    "ok": "#3fb950",
    "warn": "#d29922",
    "error": "#ff7b72",
    "info": "#58a6ff",
    "bubble": "#2f3136",
    # agent_panel.py:88 updateStyle — the assistant panel's left border
    "agent_border": "#3a3a3a",
    "agent_form": "#292929",
    "agent_form_border": "#484848",
    "agent_accent": "#66c7ff",
}

LIGHT = {
    "window": "#f9f9f9",
    "surface": "#ffffff",
    "status_bar": "#f9f9f9",
    "status_border": "#e5e5e5",
    "status_idle": "#666666",
    "splitter": "#e0e0e0",
    "splitter_hover": "#c0c0c0",
    # 缩进参考线，浅色主题（数值同上是估值）：见 DARK 里的说明。
    "indent_guide": "#e4e4e4",
    "indent_guide_active": "#c8c8c8",
    "tooltip_bg": "#f3f3f3",
    # monitor_panel.py updateStyle, light: #f9f9f9 panel, #f3f3f3 title bar.
    "monitor_bg": "#f9f9f9",
    "monitor_border": "#e0e0e0",
    "monitor_header_bg": "#f3f3f3",
    "monitor_header_border": "#e0e0e0",
    # diagnostics_panel.py updateStyle，浅色：底 #f3f3f3 + 1 px 边 #e0e0e0。
    "problem_bg": "#f3f3f3",
    "problem_border": "#e0e0e0",
    "slot_border": "#dddddd",
    "tooltip_border": "#e0e0e0",
    "surface_alt": "#f3f3f3",
    "surface_hi": "#eaeaea",
    "border": "#e5e5e5",
    "border_soft": "#dddddd",
    "column_line": "#6e6e6e",
    "text": "#000000",
    "text_dim": "#5c5c5c",
    "text_faint": "#8a8a8a",
    "hover": "#e5f3ff",
    "selected": "#C5DFFC",
    "editor_bg": "#ffffff",
    "editor_text": "#000000",
    "editor_selection": "#add6ff",
    "editor_current_line": "#f4f8fd",
    "gutter": "#8a8a8a",
    "gutter_active": "#202020",
    "ok": "#2da44e",
    "warn": "#9a6700",
    "error": "#cf222e",
    "info": "#0969da",
    "bubble": "#ffffff",
    # agent_panel.py:88 updateStyle — the assistant panel's left border
    "agent_border": "#dedede",
    "agent_form": "#fafafa",
    "agent_form_border": "#dddddd",
    "agent_accent": "#0067b8",
}

# config/fanuc_highlight.json -> theme.light / theme.dark
SYNTAX_DARK = {
    "comment": "#6A9955",
    "directive": "#DCDCAA",
    "attribute": "#4EC9B0",
    "string": "#CE9178",
    "number": "#B5CEA8",
    "keyword": "#569CD6",
    "position": "#4FC1FF",
    "register": "#9CDCFE",
    "sysvar": "#D4D4D4",
    "function": "#DCDCAA",
}
SYNTAX_LIGHT = {
    "comment": "#008000",
    "directive": "#A0A000",
    "attribute": "#008000",
    "string": "#C000C0",
    "number": "#800000",
    "keyword": "#0000FF",
    "position": "#0000C0",
    "register": "#00A0A0",
    "sysvar": "#00A0A0",
    "function": "#800080",
}


def palette(dark):
    return DARK if dark else LIGHT


def syntax_palette(dark):
    return SYNTAX_DARK if dark else SYNTAX_LIGHT


def ui_font(size=9, bold=False):
    from PyQt5.QtGui import QFont, QFontDatabase

    families = QFontDatabase().families()
    for name in UI_FONTS:
        if name in families:
            font = QFont(name, size)
            break
    else:
        font = QFont()
        font.setPointSize(size)
    font.setBold(bold)
    return font


def mono_font(px=16, bold=False):
    from PyQt5.QtGui import QFont, QFontDatabase

    families = QFontDatabase().families()
    for name in MONO_FONTS:
        if name in families:
            font = QFont(name)
            break
    else:
        font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    font.setPixelSize(px)
    font.setBold(bold)
    font.setStyleHint(font.Monospace)
    return font


def editor_font(px=16):
    """原文 code_editor.applyConfig：QFont('Consolas')，再按配置的像素字号画。

    不走 mono_font 那条 StyleHint。整窗样式表里的 9pt 会盖掉 setFont，
    编辑器样式表必须自己写上这一套，字号才不会被界面字体抢走。
    """
    from PyQt5.QtGui import QFont

    font = QFont("Consolas")
    font.setPixelSize(int(px))
    return font


def stylesheet(dark):
    c = palette(dark)
    hover = c["hover"]
    return f"""
    * {{ outline: 0; }}
    QWidget {{ background: {c['window']}; color: {c['text']};
               font-family: "Segoe UI", "Microsoft YaHei"; font-size: 9pt; }}
    QToolTip {{ background: {c['tooltip_bg']}; color: {c['text']};
                border: 1px solid {c['tooltip_border']}; padding: 4px; }}

    QFrame#Toolbar {{ background: {c['window']}; }}
    QFrame#StatusBar {{ background: {c['status_bar']};
                        border-top: 1px solid {c['status_border']}; }}
    QSplitter::handle {{ background: {c['splitter']}; }}
    QSplitter::handle:hover {{ background: {c['splitter_hover']}; }}

    QLabel {{ background: transparent; }}
    QLabel#PanelHeader {{ font-size: 9pt; padding: 6px 8px; }}
    QLabel#Dim {{ color: {c['text_dim']}; }}
    QLabel#Faint {{ color: {c['text_faint']}; }}

    QPushButton {{ background: transparent; border: none; border-radius: 5px;
                   padding: 5px 10px; color: {c['text']}; }}
    QPushButton:hover {{ background: {hover}; }}
    QPushButton:pressed {{ background: {c['selected']}; }}
    QPushButton:disabled {{ color: {c['text_faint']}; background: transparent; }}

    QPushButton#Primary {{ background: {ACCENT}; color: white; border-radius: 6px;
                           padding: 6px 14px; font-weight: 600; }}
    QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
    QPushButton#Primary:pressed {{ background: {ACCENT_PRESSED}; }}

    QPushButton#MenuButton {{ background: transparent; border: none;
                              padding: 0px; border-radius: 5px; }}
    QPushButton#MenuButton:hover {{ background: {hover}; }}

    QPushButton#WindowButton {{ padding: 0px; border-radius: 0px; font-size: 12px; }}
    QPushButton#WindowButton:hover {{ background: {c['surface_hi']}; }}
    QPushButton#CloseButton {{ padding: 0px; border-radius: 0px; font-size: 12px; }}
    QPushButton#CloseButton:hover {{ background: #c42b1c; color: white; }}

    QPushButton#IconButton {{ padding: 2px; border-radius: 4px; }}
    QPushButton#IconButton:hover {{ background: {hover}; }}

    QPushButton#Ghost {{ border: 1px solid {c['border_soft']}; border-radius: 5px; }}
    QPushButton#Ghost:hover {{ background: {hover}; }}

    QPushButton#Danger {{ border: 1px solid {c['error']}; border-radius: 5px;
                          color: {c['error']}; padding: 5px 12px; }}
    QPushButton#Danger:hover {{ background: {c['error']}; color: white; }}

    QProgressBar {{ background: {c['surface_alt']}; border: none; border-radius: 3px;
                    height: 6px; text-align: center; color: {c['text_dim']}; }}
    QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

    QRadioButton {{ background: transparent; padding: 2px 6px; color: {c['text']}; }}

    QLineEdit, QSpinBox, QComboBox, QPlainTextEdit#Small {{ background: {c['surface_alt']};
        border: 1px solid {c['border_soft']}; border-radius: 5px; padding: 4px 6px;
        color: {c['text']}; selection-background-color: {c['editor_selection']}; }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 1px solid {ACCENT}; }}
    QComboBox::drop-down {{ border: none; width: 16px; }}
    QComboBox QAbstractItemView {{ background: {c['surface_alt']}; color: {c['text']};
        border: 1px solid {c['border_soft']}; selection-background-color: {c['selected']}; }}

    QTreeWidget, QTreeView, QListWidget, QTableWidget {{ background: {c['surface']};
        border: none; color: {c['text']}; alternate-background-color: {c['surface_alt']};
        gridline-color: {c['column_line']}; }}
    QTreeWidget::item, QTreeView::item {{ padding: 3px 2px; border-radius: 4px; }}
    QTreeWidget::item:hover, QTreeView::item:hover {{ background: {hover}; }}
    QTreeWidget::item:selected, QTreeView::item:selected {{
        background: {c['selected']}; color: {c['text']}; }}
    QHeaderView::section {{ background: {c['surface']}; color: {c['text_dim']};
        border: none; border-right: 2px solid {c['column_line']};
        border-bottom: 1px solid {c['column_line']}; padding: 4px 12px 4px 6px; }}
    QHeaderView::section:hover {{ background: {c['surface_hi']}; }}

    QTabWidget::pane {{ border: none; }}

    /* monitor_panel.py updateStyle — panel #272727 + top rule, title bar #2d2d2d,
       slot frames a 1px rounded box. */
    QFrame#MonitorPanel {{ background: {c['monitor_bg']};
                          border-top: 1px solid {c['monitor_border']}; }}
    QFrame#MonitorHead {{ background: {c['monitor_header_bg']};
                             border-bottom: 1px solid {c['monitor_header_border']}; }}
    QLabel#MonitorCaption {{ font-weight: 600; }}
    QFrame#MonitorSlot {{ border: 1px solid {c['slot_border']}; border-radius: 4px; }}
    QFrame#MonitorConfig {{ background: {c['tooltip_bg']};
                           border: 1px solid {c['tooltip_border']}; border-radius: 8px; }}
    /* diagnostics_panel.py updateStyle — the 代码问题 panel paints its own surface
       (#2d2d2d dark / #f3f3f3 light) inside a 1px rule, unlike the window colour. */
    QFrame#DiagnosticsPanel {{ background: {c['problem_bg']};
                              border: 1px solid {c['problem_border']}; }}
    /* 原文这块面板的标题直接摆在面板底上（没有单独一条底色），所以标题条不许自己上色，
       让上面那条 #2d2d2d 透出来。 */
    QFrame#DiagnosticsPanel QFrame {{ background: transparent; }}
    QLabel#MonitorConfigTitle {{ font-weight: 600; }}
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{ background: {c['surface']}; color: {c['text_dim']};
        padding: 7px 16px; margin-right: 2px; border-top-left-radius: 6px;
        border-top-right-radius: 6px; }}
    QTabBar::tab:selected {{ background: {c['editor_bg']}; color: {c['text']};
        border-top: 2px solid {ACCENT}; }}
    QTabBar::tab:hover {{ color: {c['text']}; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {c['border_soft']}; border-radius: 5px;
        min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {c['text_faint']}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: {c['border_soft']}; border-radius: 5px;
        min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QSplitter::handle {{ background: {c['border']}; }}
    QSplitter::handle:horizontal {{ width: 6px; }}
    QSplitter::handle:vertical {{ height: 6px; }}

    QMenu {{ background: {c['surface_alt']}; border: 1px solid {c['border_soft']};
             padding: 4px; border-radius: 6px; }}
    QMenu::item {{ padding: 6px 26px 6px 22px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {c['selected']}; }}
    QMenu::item:disabled {{ color: {c['text_faint']}; }}
    QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 8px; }}

    QDialog {{ background: {c['window']}; }}

    /* 第 34 轮：设置窗改成原文那种遮罩层之后，窗口本身必须是透明的（不透明就
       看不见背后那块压暗了），底色改由中间的面板 centerWidget 画（# 复刻新增）*/
    QDialog#MaskDialog {{ background: transparent; }}
    QFrame#centerWidget {{ background: {c['window']}; }}
    QFrame#DialogBody {{ background: {c['window']}; border: 1px solid {c['border']};
                         border-radius: 8px; }}
    /* 设置窗的标题：原文是库里的 SubtitleLabel('设置')，20 号字 + DemiBold，
       单位用 px 跟原文一致（# 复刻新增）*/
    QLabel#DialogTitle {{ font-size: 20px; }}
    /* 设置页的组名：原文 setFont(self.titleLabel, 20)，20 号字、不加粗
       （setting_card_group.py 的 SettingCardGroup.__init__）*/
    QLabel#GroupTitle {{ font-size: 20px; }}
    /* 右上的关闭按钮：原文是 TransparentToolButton(FIF.CLOSE)，固定 30×30、图标
       12×12（setting_dialog.py 第 9 行 setIconSize(QSize(12, 12))）。复刻这里画的是
       一个 ✕ 字形，12 px 字号相当于原文那个 12 px 的图标，和顶栏窗口按钮同一档（第 32 轮）*/
    QToolButton#DialogClose {{ border: none; border-radius: 4px; font-size: 12px;
        color: {c['text_dim']}; background: transparent; }}
    QToolButton#DialogClose:hover {{ background: {c['selected']};
        color: {c['text']}; }}
    QLabel#SectionTitle {{ font-size: 9pt; font-weight: 600; padding-top: 4px; }}
    /* 外观组的选项卡：复刻新增的样式名，照原程序 OptionsSettingCard 那一行做的 */
    QWidget#OptionCard {{ border-bottom: 1px solid {c['border_soft']}; }}
    QLabel#CardTitle {{ font-weight: 600; }}
    /* 背景图卡那行路径：原文给它 setObjectName('titleLabel')，走的是标题那一档字体，
       所以这里和 CardTitle 同一条规则（# 复刻新增） */
    QLabel#PathLabel {{ font-weight: 600; }}
    /* 选项卡右边那行「当前值」：原文 choiceLabel.setObjectName('titleLabel')，
       和卡片标题同一个 objectName（# 复刻新增），所以这里也照标题那一档来，
       不再是灰色说明色 */
    QLabel#Choice {{ font-weight: 600; }}
    QToolButton#CardArrow {{ border: none; background: transparent;
        color: {c['text_dim']}; padding: 0 4px; }}
    QToolButton#CardArrow:hover {{ color: {c['text']}; }}
    QLabel#Link {{ color: {ACCENT}; }}
    QListWidget#DeviceList {{ background: {c['surface_alt']};
        border: 1px solid {c['border_soft']}; border-radius: 6px; }}
    QCheckBox {{ background: transparent; }}
    QGroupBox {{ border: 1px solid {c['border']}; border-radius: 6px; margin-top: 14px;
                 padding-top: 8px; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px;
                        color: {c['text_dim']}; }}
    """
