# -*- coding: utf-8 -*-
"""The AI 助手 panel, rebuilt from the original's own agent panel code.

Every label, colour, limit and behaviour below was read out of the bundled
Python modules of LS Code v26.11.10 (see MECHANICS.md, section 11):

  app/ui/components/agent_panel.py                  file offset 0x204681
  app/ui/components/agent_message_bubble.py         file offset 0x1FEDC2
  app/ui/components/agent_message_widgets.py        file offset 0x201906
  app/ui/components/agent_panel_parts/message_view.py  file offset 0x20A834
  app/ui/components/agent_panel_parts/sessions.py   file offset 0x20DAC8 (第 82 轮，见 agentsessions.py)

The original talks to a model service; this rebuild has no model, so sending a
message gives the original's own "not configured" answer and the local reply.
"""
import io
import json
import os

from PyQt5.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout,
                             QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu,
                             QMessageBox, QPlainTextEdit, QPushButton,
                             QScrollArea, QSizePolicy, QSpinBox, QStackedWidget,
                             QVBoxLayout, QWidget)

import theme
from agentprocesswidget import AgentProcessWidget
from agenttextmenu import AgentTextEdit
from agentsessions import (AgentSessionComboBox, AgentSessionMixin,
                           NEW_TITLE, SessionState, SessionStore)
from tooltiputils import install_fluent_tooltip, install_fluent_tooltips

# agent_panel.py:395 _read_attachment
MAX_ATTACHMENT_BYTES = 2097152            # 2097152 -> "附件不能超过 2 MB"
ATTACHMENT_CLIP = 2500                    # agent_panel.py:395, :506
ATTACHMENT_ENCODINGS = ("utf-8-sig", "gb18030")
# agent_message_widgets.py:28 AgentActionButton.__init__
ACTION_BUTTON_SIZE = 34
# agent_message_widgets.py:42 _background
ACTION_IDLE = "#777777"
ACTION_BUSY = "#b94b4b"
ACTION_TEXT = "#f0f0f0"
# agent_panel_parts/message_view.py:207 _update_scroll_bottom_button
SCROLL_BUTTON_GAP = 48
# agent_message_bubble.py:279 setBubbleWidth
BUBBLE_MIN_WIDTH = 160

HELP_TEXT = (
    "1. 这个面板是重建版：按规则作答，不联网，不会调用任何模型服务。\n\n"
    "2. 先在对话里打开一个程序，然后在输入框描述你要什么，例如：检查当前程序的语法、"
    "看看用了哪些指令、哪条最常出现。\n\n"
    "3. 回答来自程序本身：行数、指令统计、语法检查结果，以及少数常见问题的固定建议。\n\n"
    "4. 面板里的“模型配置”页面只为还原原程序的界面而保留；API Key 不会写盘，也不会被使用。\n\n"
    "5. 这里不会改你的程序，也不会连接机器人；上传、下载、删除请用菜单里的对应命令。"
)

PERMISSION_TIP = (
    "请求审批：需要宿主审批的高风险操作逐次询问。"
    "完全访问：需要宿主审批的已启用高风险工具自动执行，不弹宿主审批；"
    "编辑修改仍显示可撤销提案，R5 默认禁用。"
)

# app/core/agent_settings.py (module at 0xA5D54): AgentSettings.normalized clamps
# retry_count to 0..10 and timeout_seconds to 5..600; AgentConfig.normalized keeps
# at most 8 providers; AgentSettingsStore.__init__ names the file agent_settings.json.
MIN_RETRY = 0
MAX_RETRY = 10
MIN_TIMEOUT = 5
MAX_TIMEOUT = 600
MAX_PROVIDERS = 8
SETTINGS_FILE = "agent_settings.json"


def _tool_button(text, tip=""):
    button = QPushButton(text)
    button.setObjectName("AgentTool")
    button.setCursor(Qt.PointingHandCursor)
    if tip:
        button.setToolTip(tip)
    return button


class ModelSettingsPage(QWidget):
    """The model configuration page, embedded in the panel as the original does:
    agent_model_settings_panel.py (module at 0x2022AE), AgentModelSettingsPanel
    __init__ line 75, save line 267, addProvider line 233, deleteProvider 246.

    The original's own hint text advertises its author's token service; that is
    replaced here with a neutral line.  Nothing is sent anywhere in the rebuild.
    """

    saved = pyqtSignal()

    def __init__(self, dark=True, parent=None):
        super().__init__(parent)
        self.dark = dark
        self.providers = [{"name": "默认渠道", "api_url": "", "model": "",
                           "api_key": "", "retry_count": 2, "timeout_seconds": 60}]
        colors = theme.palette(dark)

        title = QLabel("模型配置")
        title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        subtitle = QLabel("可保存多条渠道，并随时切换当前模型服务。")
        subtitle.setObjectName("AgentContext")

        self.btn_back = _tool_button("返回对话")
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.btn_back)

        self.combo = QComboBox()
        self.combo.setToolTip("选择当前使用的模型渠道")
        self.btn_add = _tool_button("新增渠道")
        self.btn_del = _tool_button("删除当前渠道")
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(QLabel("当前渠道"))
        row.addWidget(self.combo, 1)
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_del)

        self.name = QLineEdit(self.providers[0]["name"])
        self.name.setPlaceholderText("例如：公司网关、OpenAI、本地模型")
        self.url = QLineEdit()
        self.url.setPlaceholderText("Base URL")
        self.model = QLineEdit()
        self.model.setPlaceholderText("模型名称")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText("本地模型可留空")
        self.retry = QSpinBox()
        self.retry.setRange(MIN_RETRY, MAX_RETRY)
        self.timeout = QSpinBox()
        self.timeout.setRange(MIN_TIMEOUT, MAX_TIMEOUT)
        self.timeout.setSuffix(" 秒")

        form = QFormLayout()
        form.setContentsMargins(10, 8, 10, 8)
        form.setSpacing(6)
        form.addRow("渠道名称", self.name)
        form.addRow("Base URL", self.url)
        form.addRow("模型名称", self.model)
        form.addRow("API Key", self.key)
        form.addRow("错误重试次数", self.retry)
        form.addRow("请求超时时间", self.timeout)

        self.btn_save = QPushButton("保存配置")
        self.btn_save.setObjectName("Primary")
        self.hint = QLabel(
            "这一页只为还原原程序的界面：字段、取值范围和保存位置照原样，"
            "但重建版不会调用任何模型服务，API Key 也不会写盘。")
        self.hint.setWordWrap(True)
        self.hint.setObjectName("AgentContext")

        save_row = QHBoxLayout()
        save_row.addStretch(1)
        save_row.addWidget(self.btn_save)

        # updateStyle:298 — QFrame#agentModelForm { background-color: …;
        # border: 1px solid …; border-radius: 6px; } and the page itself is
        # transparent with no border.
        self.form_frame = QFrame()
        self.form_frame.setObjectName("agentModelForm")
        form_layout = QVBoxLayout(self.form_frame)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(6)
        form_layout.addLayout(form)
        form_layout.addLayout(save_row)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        layout.addLayout(head)
        layout.addWidget(subtitle)
        layout.addLayout(row)
        layout.addWidget(self.form_frame)
        layout.addWidget(self.hint)
        layout.addStretch(1)
        self.setObjectName("agentModelSettingsPanel")
        self.restyle()

        self.btn_add.clicked.connect(self.add_provider)
        self.btn_del.clicked.connect(self.delete_provider)
        self.btn_save.clicked.connect(self.save)
        self.combo.currentIndexChanged.connect(self._load_current)
        self._reload()

    # --------------------------------------------------------------- styling
    def restyle(self):
        """按当前主题重新上色（# 复刻新增，第 24 轮）。

        这一页的配色是构造时拼进样式表的（原程序 updateStyle:298），所以换主题
        之后要再拼一遍，否则整页还留着旧配色。
        """
        colors = theme.palette(self.dark)
        self.setStyleSheet(
            "QFrame#agentModelSettingsPanel { background: transparent;"
            " border: none; }"
            "QFrame#agentModelForm { background-color: %s;"
            " border: 1px solid %s; border-radius: 6px; }"
            "QToolTip { background-color: %s; color: %s;"
            " border: 1px solid %s; }"
            "QLabel { color: %s; }"
            "QPushButton#Primary { color: %s; background: transparent;"
            " border: none; padding: 4px 2px; }"
            % (colors["agent_form"], colors["agent_form_border"],
               colors["tooltip_bg"], colors["text"],
               colors["tooltip_border"], colors["text"],
               colors["agent_accent"]))

    def apply_theme(self, dark):
        """换主题后重新上色（# 复刻新增，第 24 轮）。"""
        self.dark = bool(dark)
        self.restyle()

    # ------------------------------------------------------------ providers
    def _reload(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        for provider in self.providers:
            self.combo.addItem(provider.get("name") or "未命名渠道")
        self.combo.setCurrentIndex(len(self.providers) - 1)
        self.combo.blockSignals(False)
        self._load_current()

    def _load_current(self):
        if not self.providers:
            return
        provider = self.providers[self.combo.currentIndex()]
        self.name.setText(provider.get("name") or "未命名渠道")
        self.url.setText(provider.get("api_url") or "")
        self.model.setText(provider.get("model") or "")
        self.key.setText(provider.get("api_key") or "")
        self.retry.setValue(int(provider.get("retry_count") or 0))
        self.timeout.setValue(int(provider.get("timeout_seconds") or MIN_TIMEOUT))

    def _store_current(self):
        provider = self.providers[self.combo.currentIndex()]
        provider.update({
            "name": self.name.text().strip(),
            "api_url": self.url.text().strip(),
            "model": self.model.text().strip(),
            "api_key": self.key.text(),
            "retry_count": self.retry.value(),
            "timeout_seconds": self.timeout.value(),
        })

    def add_provider(self):
        """addProvider:233 — '新渠道', '新渠道 ' + n."""
        if len(self.providers) >= MAX_PROVIDERS:
            return False
        self.providers.append({"name": "新渠道 %d" % len(self.providers),
                               "api_url": "", "model": "", "api_key": "",
                               "retry_count": 2, "timeout_seconds": 60})
        self._reload()
        return True

    def delete_provider(self):
        """deleteProvider:246 — 至少需要保留一个模型渠道。"""
        if len(self.providers) <= 1:
            return False, "无法删除", "至少需要保留一个模型渠道。"
        index = self.combo.currentIndex()
        name = self.providers[index].get("name") or "未命名渠道"
        del self.providers[index]
        self._reload()
        return True, "删除渠道", "确定删除渠道“%s”吗？" % name

    def validate(self):
        """save:267 — 配置不完整 / 请补全渠道“X”的名称、Base URL 和模型名称。"""
        self._store_current()
        provider = self.providers[self.combo.currentIndex()]
        name = provider.get("name") or "未命名渠道"
        if not provider.get("name") or not provider.get("api_url") \
                or not provider.get("model"):
            return False, "配置不完整", ("请补全渠道“%s”的名称、Base URL 和模型名称。"
                                        % name)
        return True, "", ""

    def save(self):
        ok, title, message = self.validate()
        if not ok:
            QMessageBox.warning(self, title, message)
            return False
        try:
            self.persist()
        except Exception:                      # save:267 — '保存失败'
            QMessageBox.warning(self, "保存失败", "模型配置未能写入本机。")
            return False
        self.saved.emit()
        return True

    def persist(self):
        """Writes %LOCALAPPDATA%\\CodeStudio\\agent_settings.json (agent_settings.py:184)."""
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "CodeStudio")
        if not os.path.isdir(folder):
            os.makedirs(folder)
        payload = {"permission_mode": "approval",
                   "providers": [dict((key, value) for key, value in provider.items()
                                      if key != "api_key")
                                 for provider in self.providers],
                   "active_provider": self.combo.currentIndex()}
        # The original keeps the key with Windows DPAPI (agent_settings.py:50);
        # the rebuild never uses it, so it is not written to disk at all.
        with io.open(os.path.join(folder, SETTINGS_FILE), "w",
                     encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, indent=2))


class Bubble(QFrame):
    """One message.  agent_message_bubble.py:91 __init__ / :321 updateStyle."""

    def __init__(self, mine, text, dark=True, parent=None):
        super().__init__(parent)
        self.mine = mine
        self.text = text
        self.dark = bool(dark)
        colors = theme.palette(dark)
        self.setObjectName("agentUserMessage" if mine else "agentAssistantMessage")
        self.setFrameShape(QFrame.NoFrame)
        self.setMinimumWidth(BUBBLE_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        who = QLabel("你" if mine else "AI")            # __init__: '你', 'AI'
        who.setObjectName("AgentWho")
        badge = QLabel("复制")                          # __init__: '复制'
        badge.setObjectName("AgentCopy")
        badge.setToolTip("复制消息")
        badge.setCursor(Qt.PointingHandCursor)
        badge.mousePressEvent = lambda _event: self._copy()

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)
        head.addWidget(who)
        head.addStretch(1)
        head.addWidget(badge)

        self.body = QLabel(text)
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.PlainText)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.setFont(QFont("Microsoft YaHei", 9))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 6, 9, 6)          # __init__: 9, 6
        layout.setSpacing(2)
        layout.addLayout(head)
        layout.addWidget(self.body)

        self.update_style()

    def update_style(self):
        """按当前主题重画这个气泡（# 复刻新增，第 24 轮；原文 updateStyle:321）。"""
        mine, dark = self.mine, self.dark
        colors = theme.palette(dark)
        if mine:
            background = "#0078d4" if dark else "#dddddd"
            back, fore = background, ("#ffffff" if dark else "#000000")
        else:
            background = "#202020" if dark else "#e8e8e8"
            back, fore = background, colors["text"]
        self.setStyleSheet(
            "QFrame#agentUserMessage { background-color: %s; border: none;"
            " border-radius: 6px; }"
            "QFrame#agentAssistantMessage { background-color: %s; border: none;"
            " border-radius: 6px; }"
            "QLabel { background: transparent; color: %s; border: none; }"
            "QLabel#AgentCopy { color: %s; }"
            % (("#0078d4" if dark else "#dddddd") if mine else background,
               "" if mine else background, fore,
               "#a9a9a9" if dark else "#666666"))

    def apply_theme(self, dark):
        """换主题后重新上色（# 复刻新增，第 24 轮）。"""
        self.dark = bool(dark)
        self.update_style()

    def _copy(self):
        QApplication.clipboard().setText(self.text)
        badge = self.findChild(QLabel, "AgentCopy")
        if badge is not None:
            badge.setText("已复制")                    # copyContent: '已复制'
            QTimer.singleShot(1200, lambda: badge.setText("复制"))  # :197 '复制'


class AgentPanel(AgentSessionMixin, QFrame):
    """The whole panel.  agent_panel.py:76 AgentPanel, built in _build_ui (:174).

    第 82 轮：会话目录、历史加载和会话切换那套流程从 ``agentsessions.py`` 里来
    （原程序 ``agent_panel_parts/sessions.py`` 的 AgentSessionMixin）；状态仍在这里，
    和原文一样。
    """

    send_requested = pyqtSignal(str)

    def __init__(self, dark=True, parent=None):
        super().__init__(parent)
        self.dark = dark
        # ---- 第 82 轮：会话状态（原文的字段名，见 agentsessions.py 模块说明）
        self.session_store = SessionStore()
        self.session_state = SessionState()
        first = self.session_store.create_conversation()
        self.session_state.sessions.append(first)
        self.session_state.active_session_id = first["session_id"]
        self._initial_transient_session_id = first["session_id"]
        self._catalog_loaded = False
        self._sessions_loaded = False
        self._session_loading = False
        self._shutting_down = False
        self._session_load_worker = None
        self._session_message_load_worker = None
        self._session_popup_pending = False
        self._pending_session_id = None
        self._pending_message_id = None
        self._rendering_session = False            # 复刻件：重画对话区时不再往会话里记一遍
        self.worker = None                         # 原文这三个方法最先读的就是它（推断）
        self.attachments = []                       # [(name, text)]
        self._process = None                        # 第 81 轮：当前请求的执行过程时间线
        self.setObjectName("AgentPanel")
        self.setMinimumWidth(240)                   # mainwindow_layout.py:209
        self.chat_page = QWidget()

        self.restyle()

        # ------------------------------------------------------------ header
        title = QLabel("AI 助手")
        title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        # 原程序这里是 'LS Code AI助手'；复刻件不放品牌名。
        # 原程序接的是真的模型服务，复刻件按规则作答，所以在这里如实标出来。
        self.offline_badge = QLabel("离线规则版")
        self.offline_badge.setObjectName("AgentBadge")
        self.offline_badge.setToolTip("按规则作答、不联网、不调用模型服务")
        self._style_badge()
        self.model_label = QLabel("AI 助手 - 未配置")   # :916 '未配置'
        self.model_label.setObjectName("AgentModel")

        self.btn_sessions = _tool_button("切换会话")     # :174 '切换会话'
        self.btn_new = _tool_button("新建会话")
        self.btn_delete = _tool_button("删除当前会话")
        self.btn_config = _tool_button("模型配置")
        self.btn_help = _tool_button("AI Agent 使用说明")
        self.btn_hide = _tool_button("隐藏面板")

        top = QHBoxLayout()
        top.setContentsMargins(10, 8, 10, 0)
        top.setSpacing(4)
        top.addWidget(title)
        top.addWidget(self.offline_badge)
        top.addWidget(self.model_label)
        top.addStretch(1)
        top.addWidget(self.btn_config)
        top.addWidget(self.btn_help)
        top.addWidget(self.btn_hide)

        second = QHBoxLayout()
        second.setContentsMargins(10, 0, 10, 0)
        second.setSpacing(4)
        second.addWidget(self.btn_sessions)
        second.addWidget(self.btn_new)
        second.addWidget(self.btn_delete)
        second.addStretch(1)

        # ------------------------------------------------- context + attach
        self.context_label = QLabel("未打开程序")        # :174 '未打开程序'
        self.context_label.setObjectName("AgentContext")
        self.btn_attach = _tool_button("添加 LS 或 TXT 附件")
        self.chips = QHBoxLayout()
        self.chips.setContentsMargins(10, 0, 10, 0)
        self.chips.setSpacing(4)

        context = QHBoxLayout()
        context.setContentsMargins(10, 0, 10, 0)
        context.setSpacing(4)
        context.addWidget(self.context_label)
        context.addStretch(1)
        context.addWidget(self.btn_attach)

        # ----------------------------------------------------------- history
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.messages_host = QWidget()
        self.message_layout = QVBoxLayout(self.messages_host)
        self.message_layout.setContentsMargins(10, 8, 10, 8)
        self.message_layout.setSpacing(8)
        self.message_layout.addStretch(1)
        self.scroll.setWidget(self.messages_host)

        self.btn_bottom = QPushButton("滚动到底部")
        self.btn_bottom.setObjectName("AgentTool")
        self.btn_bottom.hide()

        # ------------------------------------------------------------- input
        self.input = AgentTextEdit()          # agent_text_context_menu.py:82 输入框
        self.input.setObjectName("Small")
        self.input.setPlaceholderText("描述要执行的操作...")
        self.input.setFixedHeight(72)
        self.input.installEventFilter(self)

        self.permission = QComboBox()
        self.permission.addItem("请求审批", "approval")
        self.permission.addItem("完全访问", "full_access")
        self.permission.setToolTip(PERMISSION_TIP)

        self.btn_action = QPushButton("发送")            # :28 '发送'
        self.btn_action.setFixedSize(ACTION_BUTTON_SIZE, ACTION_BUTTON_SIZE)
        self.btn_action.setCursor(Qt.PointingHandCursor)
        self.btn_action.setStyleSheet(
            "QPushButton { background: %s; color: %s; border: none;"
            " border-radius: 6px; }" % (ACTION_IDLE, ACTION_TEXT))

        self.busy = QLabel("")
        self.busy.setObjectName("AgentContext")

        bottom = QHBoxLayout()
        bottom.setContentsMargins(10, 2, 10, 8)
        bottom.setSpacing(6)
        bottom.addWidget(self.permission)
        bottom.addStretch(1)
        bottom.addWidget(self.busy)
        bottom.addWidget(self.btn_action)

        layout = QVBoxLayout(self.chat_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(top)
        layout.addLayout(second)
        layout.addLayout(context)
        layout.addLayout(self.chips)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(self.btn_bottom, 0, Qt.AlignHCenter)
        layout.addWidget(self.input)
        layout.addLayout(bottom)

        self.settings_page = ModelSettingsPage(dark)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.chat_page)
        self.stack.addWidget(self.settings_page)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.stack)

        self.settings_page.btn_back.clicked.connect(
            lambda: self.stack.setCurrentWidget(self.chat_page))

        # ---- 第 82 轮：会话选择器（原文 sessionCombo；复刻件的可见入口是「切换会话」按钮，
        #      所以这个下拉框不进布局，只挂 popupAboutToShow 和会话列表，看不见但代行目录）
        self.sessionCombo = AgentSessionComboBox(self)
        self.sessionCombo.hide()
        self.sessionCombo.popupAboutToShow.connect(self._on_session_popup_about_to_show)
        self.sessionCombo.currentIndexChanged.connect(self._on_session_changed)
        # 原文这些控件名，复刻件对应的是这几个
        self.newSessionButton = self.btn_new
        self.deleteSessionButton = self.btn_delete
        self.promptEdit = self.input
        self.actionButton = self.btn_action
        self.statusLabel = None            # 原文另有一个状态字，复刻件的面板没有，就不设
        self.progressBar = None
        self._reload_session_combo()
        self._update_new_session_button_state()

        self.btn_hide.clicked.connect(lambda: self.setVisible(False))
        self.btn_new.clicked.connect(self.newConversation)
        self.btn_delete.clicked.connect(self._delete_session)
        self.btn_sessions.clicked.connect(self._show_sessions)
        self.btn_help.clicked.connect(self._show_help)
        self.btn_config.clicked.connect(self._show_config)
        self.btn_attach.clicked.connect(self._select_attachments)
        self.btn_action.clicked.connect(self._action)
        self.btn_bottom.clicked.connect(self._scroll_to_bottom)
        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scrolled)

        self._show_empty_session()

    # --------------------------------------------------------------- styling
    def restyle(self):
        """按当前主题重新上色（# 复刻新增，第 24 轮）。

        面板的分隔线、标题、工具按钮颜色和「离线规则版」角标都是构造时拼进样式表
        的；换主题之后要再拼一遍，否则会停在旧配色上。
        """
        colors = theme.palette(self.dark)
        self.setStyleSheet(
            "QFrame#AgentPanel { background-color: transparent;"
            " border-left: 1px solid %s; }"
            "QLabel#AgentModel { color: %s; }"
            "QLabel#AgentContext { color: %s; margin-left: 8px; border: none; }"
            "QPushButton#AgentTool { border: none; background: transparent; color: %s; }"
            "QPushButton#AgentTool:hover { color: %s; }"
            % (colors["agent_border"], colors["text_dim"],
               colors["text_faint"], colors["text_dim"], colors["text"]))
        if hasattr(self, "offline_badge"):
            self._style_badge()

    def _style_badge(self):
        """「离线规则版」那个小角标（# 复刻新增，第 24 轮：抽出来好重上色）。"""
        colors = theme.palette(self.dark)
        self.offline_badge.setStyleSheet(
            "QLabel#AgentBadge { border: 1px solid %s; border-radius: 8px;"
            " padding: 0px 6px; color: %s; }"
            % (colors["agent_border"], colors["text_dim"]))

    def apply_theme(self, dark):
        """换主题后重新上色：面板、角标、说过的消息、模型配置页（# 复刻新增，第 24 轮）。"""
        self.dark = bool(dark)
        self.restyle()
        for bubble in self.findChildren(Bubble):
            bubble.apply_theme(dark)
        # 第 81 轮：执行过程时间线也跟着换色（原文 AgentProcessWidget.updateStyle）。
        for process in self.findChildren(AgentProcessWidget):
            process.updateStyle(dark)
        page = getattr(self, "settings_page", None)
        if page is not None:
            page.apply_theme(dark)
        # 第 71 轮：原文 agent_panel.py updateStyle 在重上色后调 install_fluent_tooltips，
        # 让面板里的提示气泡跟着主题走（tooltiputils.py）。
        install_fluent_tooltips(self, dark=self.dark)

    # ------------------------------------------------------------- messages
    def _show_empty_session(self):
        self._add_bubble(
            False,
            "告诉我你想做什么：检查当前程序的语法、查某个寄存器的引用，或者改一段指令。"
            "本地复刻版不会连接模型服务。")

    def _add_bubble(self, mine, text):
        """只碰控件，不往会话里记（第 82 轮从 add_message 里拆出来的）。"""
        bubble = Bubble(bool(mine), text, self.dark, self.messages_host)
        # 第 71 轮：原文 message_view.py _append_message 每追加一条就给这条装提示过滤器。
        install_fluent_tooltips(bubble, dark=self.dark)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if mine:
            row.addStretch(1)
            row.addWidget(bubble, 3)
        else:
            row.addWidget(bubble, 3)
            row.addStretch(1)
        self.message_layout.insertLayout(self.message_layout.count() - 1, row)
        QTimer.singleShot(30, self._scroll_to_bottom)

    def _record_message(self, mine, text):
        """第 82 轮：把这条消息记进当前会话，换会话时才能重画出来。"""
        if self._rendering_session:
            return
        session = self.session_state.active_session
        if session is None:
            return
        self._message_seq = getattr(self, "_message_seq", 0) + 1
        message = {
            "message_id": "m%d" % self._message_seq,
            "role": "user" if mine else "assistant",
            "text": text,
        }
        session.setdefault("messages", []).append(message)
        session.setdefault("context_messages", []).append(message)
        session["updated_at"] = self._message_seq
        self._update_new_session_button_state()

    def add_message(self, mine, text):
        self._record_message(mine, text)
        self._add_bubble(mine, text)

    def _render_current_session(self, messages=None):
        """第 82 轮：按当前会话重画整个对话区（原文 sessions.py:263 之后调的就是它）。"""
        session = self.session_state.active_session
        if messages is None:
            messages = list(session.get("messages") or []) if session is not None else []
        self._rendering_session = True
        try:
            self._clear_messages()
            if not messages:
                self._show_empty_session()
            else:
                for message in messages:
                    self._add_bubble(message.get("role") == "user",
                                     message.get("text") or "")
        finally:
            self._rendering_session = False

    def _begin_incremental_initial_render(self, messages=None):
        """原文边读边画；复刻件一次画完（数据都在手上，没有分批的道理）。"""
        self._render_current_session(messages)

    # --------------------------------------------------------------- 执行过程
    def begin_process(self):
        """# 第 81 轮：回答前先插一条执行过程时间线（原文 message_view.py 的
        AgentProcessWidget），返回控件；调用方 handleEvent(...) 喂事件、finish() 收尾。"""
        process = AgentProcessWidget(self.messages_host)
        process.updateStyle(self.dark)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(process, 3)
        row.addStretch(1)
        self.message_layout.insertLayout(self.message_layout.count() - 1, row)
        self._process = process
        QTimer.singleShot(30, self._scroll_to_bottom)
        return process

    def end_process(self, process=None):
        """# 第 81 轮：过程结束，收成一行「思考过程」。"""
        target = process if process is not None else getattr(self, "_process", None)
        if target is not None:
            target.finish(preserve_live=True)
        self._process = None

    def clear(self):
        self._clear_messages()
        self._show_empty_session()

    def _clear_messages(self):
        """把对话区清空（第 82 轮：从 clear 里拆出来，重画会话也用它）。"""
        self._process = None
        while self.message_layout.count() > 1:
            item = self.message_layout.takeAt(0)
            if item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
        self.clear_attachments()

    def set_context(self, name):
        self.context_label.setText(name or "未打开程序")

    # ---------------------------------------------------------- attachments
    def _read_attachment(self, path):
        """agent_panel.py:395 _read_attachment."""
        try:
            size = os.path.getsize(path)
        except OSError:
            return None, "附件不可用"
        if size > MAX_ATTACHMENT_BYTES:
            return None, "附件不能超过 2 MB"
        raw = None
        for encoding in ATTACHMENT_ENCODINGS:
            try:
                import io

                raw = io.open(path, encoding=encoding).read()
                break
            except (UnicodeDecodeError, LookupError):
                continue
        if raw is None:
            return None, "附件不可用"
        return raw[:ATTACHMENT_CLIP], ""

    def _select_attachments(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择 LS/TXT 附件", "", "LS/TXT (*.LS *.TXT)")
        for path in paths:
            text, error = self._read_attachment(path)
            if error:
                QMessageBox.warning(self, "附件不可用", error)
                continue
            self.attachments.append((os.path.basename(path), text))
        self._refresh_chips()

    def _refresh_chips(self):
        """agent_panel.py:439: 1px solid #8a8a8a, radius 10, padding 1px 4px."""
        while self.chips.count():
            item = self.chips.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for index, (name, _text) in enumerate(self.attachments):
            chip = QPushButton("✕ " + name)
            chip.setToolTip("移除附件")
            chip.setStyleSheet(
                "QPushButton { border: 1px solid #8a8a8a; border-radius: 10px;"
                " padding: 1px 4px; background: transparent; }")
            chip.clicked.connect(lambda _on, i=index: self._remove_attachment(i))
            # 第 71 轮：原文这里对新建的小标签单独装一次提示过滤器
            # （agent_panel.py 调 install_fluent_tooltip）。
            install_fluent_tooltip(chip, dark=self.dark)
            self.chips.addWidget(chip)
        self.chips.addStretch(1)

    def _remove_attachment(self, index):
        if 0 <= index < len(self.attachments):
            del self.attachments[index]
        self._refresh_chips()

    def clear_attachments(self):
        self.attachments = []
        self._refresh_chips()

    # ----------------------------------------------------------- send/stop
    def _action(self):
        if self.btn_action.text() == "停止":            # :36 setBusy '停止'
            self.stop()
            return
        self._send()

    def _send(self):
        """agent_panel.py:506 sendMessage."""
        text = self.input.toPlainText().strip()
        if not text and not self.attachments:
            return
        self.input.setPlainText("")
        # 附件按原程序的方式跟在正文后面：'\n[/附件]' / '[附件: ' / ']'
        body = text
        if self.attachments:
            body += "\n\n附件：" + "、".join(name for name, _ in self.attachments)
        for name, content in self.attachments:
            body += "\n[附件: " + name + "]\n" + content + "\n[/附件]"
        self.add_message(True, body)
        self.clear_attachments()
        self._set_busy(True)
        if not self._configured():
            # agent_panel.py:506 sendMessage — no model channel yet
            self.add_message(
                False, "AI Agent 未配置\n请先填写 API 地址和模型名称。")
        self.send_requested.emit(text)
        self._set_busy(False)

    def _configured(self):
        for provider in self.settings_page.providers:
            if provider.get("api_url") and provider.get("model"):
                return True
        return False

    def _set_busy(self, busy):
        """agent_panel.py:831 _set_busy."""
        self.btn_action.setText("停止" if busy else "发送")
        self.btn_action.setToolTip("停止当前请求" if busy else "")
        self.btn_action.setStyleSheet(
            "QPushButton { background: %s; color: %s; border: none;"
            " border-radius: 6px; }"
            % (ACTION_BUSY if busy else ACTION_IDLE, ACTION_TEXT))
        self.busy.setText("思考中" if busy else "")

    def stop(self):
        """agent_panel.py:602 stopRequest -> :777 _on_cancelled."""
        self._set_busy(False)
        self.add_message(False, "已停止当前请求。")

    # ------------------------------------------------------------ scrolling
    def _on_scrolled(self, _value):
        bar = self.scroll.verticalScrollBar()
        far = (bar.maximum() - bar.value()) > SCROLL_BUTTON_GAP
        self.btn_bottom.setVisible(far)

    def _scroll_to_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.btn_bottom.hide()

    # ------------------------------------------------------------- sessions
    @property
    def sessions(self):
        """会话名（第 82 轮：以前是面板上的一个本地列表，现在跟着 session_state 走）。"""
        return [one.get("title") or NEW_TITLE for one in self.session_state.sessions]

    def _show_sessions(self):
        # 157 行：第一次展开先把目录读到后台去，读完自己会把这次展开补上。
        self._on_session_popup_about_to_show()
        self._show_session_menu()

    def _toggleComboMenu(self):
        """原文把下拉框的菜单重新拉起来；复刻件的可见入口是按钮，所以弹那个菜单。"""
        self._show_session_menu()

    def _show_session_menu(self):
        menu = QMenu(self)
        active = self.session_state.active_session_id
        for session in self.session_state.sessions:
            action = menu.addAction(session.get("title") or NEW_TITLE)
            action.setCheckable(True)
            action.setChecked(session["session_id"] == active)
            action.triggered.connect(
                lambda _checked=False, sid=session["session_id"]: self._switch_to_session(sid))
        menu.addSeparator()
        menu.addAction("新建会话", self.newConversation)
        menu.exec_(self.btn_sessions.mapToGlobal(self.btn_sessions.rect().bottomLeft()))

    def _switch_to_session(self, session_id):
        """把「切换会话」菜单里的选择喂给下拉框，走原文那条切换流程。"""
        index = self.sessionCombo.findData(session_id)
        if index >= 0:
            self.sessionCombo.setCurrentIndex(index)

    def _delete_session(self):
        self.deleteCurrentConversation()

    def _show_help(self):
        box = QMessageBox(self)
        box.setWindowTitle("AI Agent 使用说明")
        box.setText(HELP_TEXT)
        box.addButton("知道了", QMessageBox.AcceptRole)
        box.exec_()

    def _show_config(self):
        """模型配置 opens the embedded page, as the original does (:75)."""
        self.stack.setCurrentWidget(self.settings_page)

    # ---------------------------------------------------------------- events
    def eventFilter(self, obj, event):
        if obj is self.input and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) \
                    and not (event.modifiers() & Qt.ShiftModifier):
                self._send()
                return True
        return super().eventFilter(obj, event)


__all__ = ["AgentPanel", "Bubble", "ModelSettingsPage", "HELP_TEXT",
           "PERMISSION_TIP", "MAX_ATTACHMENT_BYTES", "ATTACHMENT_CLIP",
           "ACTION_BUTTON_SIZE", "SCROLL_BUTTON_GAP", "BUBBLE_MIN_WIDTH",
           "MIN_RETRY", "MAX_RETRY", "MIN_TIMEOUT", "MAX_TIMEOUT",
           "MAX_PROVIDERS", "SETTINGS_FILE"]
