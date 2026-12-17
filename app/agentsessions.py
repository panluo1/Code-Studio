# -*- coding: utf-8 -*-
"""AI 助手面板的「会话目录 / 历史加载 / 会话切换」，照原程序 app/ui/components/agent_panel_parts/sessions.py 复刻。

原文 24,527 字节、38 个代码对象：模块 1 + 类体 4 + 方法 25 + 推导式与匿名函数 9。
原文模块说明一句话：「会话目录、历史加载和会话切换；状态和线程关闭入口仍属于
AgentPanel。」所以这里**不存状态**——`_catalog_loaded`、`_session_loading`、
`_session_load_worker` 这些字段都长在面板身上（复刻件写在 `AgentPanel.__init__` 里），
本模块只管流程和线程。

原文四个类（类名、行号、字节数）
  AgentSessionComboBox            行 18    58 字节   下拉框，用户一展开就发 popupAboutToShow
  AgentSessionLoadWorker          行 37    72 字节   QThread，在线程里读会话目录
  AgentSessionMessageLoadWorker   行 54    72 字节   QThread，在线程里读某个会话的消息
  AgentSessionMixin               行 72   132 字节   19 个方法，上面三样都挂在这里

原文字面量（都在下面的常量里，逐条标了行号）
  88 行  `_agent_popup_deferred`           下拉框上一个动态属性：已经排过后台读取就别再发信号
  112 行 加载会话                            `_set_session_loading` 的默认状态字
  132 行 `message_id` / `include_in_context` 消息上的两个键
  140 行 保存 AI Agent 会话失败: {}          存盘失败只写日志
  143 行 `key` / `reverse`                   会话列表按更新时间倒序
  180 行 后台读取 AI Agent 会话失败: {}      读目录失败只写日志
  205 行 切换 AI 会话，会话={}               切换成功的日志
  241 行 `incremental`                       激活会话时的关键字参数
  253 行 读取 AI Agent 会话内容失败: {}      读消息失败只写日志
  288 行 加载会话内容                        读某个会话消息时的状态字
  319 行 新建 AI 会话，会话={}               新建的日志
  336 行 删除会话 / 确定删除会话“ / ”吗？此操作无法撤销。   删除确认框
  336 行 删除 AI 会话，会话={}，当前会话={}   /  删除 AI 会话，会话={}，等待加载当前会话={}
  369 行 新会话                             清空之后会话改回这个名字

两处刻意不同（不影响看得见的样子）
1. 原文的存储实现在别的模块（会话目录 + 消息表）。复刻件里没有那套表，就用
   `SessionStore` 这个**同名接口的内存版**顶上：`load_catalog` / `ensure_messages_loaded`
   / `create_conversation` / `clear_messages` / `save`。它是复刻新增的，不是原文的值。
2. 原文的删除确认用 qfluentwidgets 的 `MessageBox`，复刻件换 `QMessageBox`
   （面板里本来就是它），标题和正文一字不改。

一处没解开：原文有三个方法（`newConversation` 336 行前、`deleteCurrentConversation`
336 行、`clearConversation` 369 行）在名字表里最先出现的都是 `worker`，随后才是
`_session_loading`。`worker` 不是这三个方法的局部变量（`co_varnames` 里没有它），
所以它只能是面板上的一个属性。按「正在答话就别动会话」这条常识，复刻件把它写成
`self.worker`，面板给它 `None`（复刻件没有后台答话线程）。这是**推断**。
"""
from __future__ import annotations

import logging

from PyQt5.QtCore import QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import QComboBox, QDialog, QMessageBox

logger = logging.getLogger(__name__)

#: 88 行：下拉框上的动态属性。面板已经排了一次「延后读取」时置 True，
#: 下拉框看到它就不再发 `popupAboutToShow`，免得同一份目录被读两遍。
POPUP_DEFERRED_PROPERTY = "_agent_popup_deferred"

#: 157 行：延后多久去读目录。原文是 0，也就是等这一轮事件处理完再读。
DEFER_MS = 0

#: 369 行：清空之后会话改回这个名字。
NEW_TITLE = "新会话"

#: 112 行的默认参数、205 / 288 行传进去的值：状态区那几个字。
STATUS_LOAD_CATALOG = "加载会话"
STATUS_SWITCH = "切换会话"
STATUS_LOAD_MESSAGES = "加载会话内容"

#: 336 行：删除确认框的标题和正文（正文中间夹会话名，所以拆成头尾两截）。
DELETE_TITLE = "删除会话"
DELETE_BODY_HEAD = "确定删除会话“"
DELETE_BODY_TAIL = "”吗？此操作无法撤销。"

#: 140 / 180 / 253 行：三句失败日志。
LOG_LOAD_CATALOG_FAILED = "后台读取 AI Agent 会话失败: {}"
LOG_SAVE_FAILED = "保存 AI Agent 会话失败: {}"
LOG_LOAD_MESSAGES_FAILED = "读取 AI Agent 会话内容失败: {}"

#: 205 / 319 / 336 行：三句正常日志。
LOG_SWITCH = "切换 AI 会话，会话={}"
LOG_NEW = "新建 AI 会话，会话={}"
LOG_DELETED_CURRENT = "删除 AI 会话，会话={}，当前会话={}"
LOG_DELETED_PENDING = "删除 AI 会话，会话={}，等待加载当前会话={}"

#: 132 行：消息上的两个键。
MESSAGE_ID_KEY = "message_id"
INCLUDE_IN_CONTEXT_KEY = "include_in_context"

#: 143 行：会话按更新时间倒序；键名就是原文的元组 `('key', 'reverse')`。
SESSION_SORT_KEY = "updated_at"

#: 70 行前后：原文用一个模块级 set 挂住还在跑的线程，别让 QThread 被回收。
DETACHED_WORKERS = set()


class SessionState:
    """面板身上那份进程内状态（复刻新增的容器，字段名取自原文的 `session_state`）。

    原文的 `session_state` 由面板模块创建，形状是：`sessions`（会话字典的列表）和
    `active_session_id`（当前会话的 id）。会话字典里的键都在下面的 `_new_record` 里。
    """

    def __init__(self):
        self.sessions = []
        self.active_session_id = None

    @property
    def active_session(self):
        """当前会话那本字典；找不到就是 None（原文 `active_session` 这个名字就是它）。"""
        for session in self.sessions:
            if session.get("session_id") == self.active_session_id:
                return session
        return None


class SessionStore:
    """会话目录与消息的存取（**复刻新增**：原文这份在别的模块，这里只做同名接口）。

    原文会话落在两张表里（目录一张、消息一张），读表要迁移旧数据，所以原文才把读取
    塞进线程。复刻件没有那套表，用内存里的列表顶上，接口名与原文一致：
    `load_catalog` / `ensure_messages_loaded` / `create_conversation` /
    `clear_messages` / `save`。
    """

    def __init__(self):
        self._catalog = []            # 已经落盘的会话（复刻件里没有盘，只有内存）
        self._active_session_id = None
        self._counter = 0
        self.save_count = 0

    # ------------------------------------------------------------ 读
    def load_catalog(self):
        """返回目录：`{'sessions': [...], 'active_session_id': ...}`（原文读表就是这句）。"""
        return {
            "sessions": [dict(one) for one in self._catalog],
            "active_session_id": self._active_session_id,
        }

    def ensure_messages_loaded(self, session):
        """把某个会话的消息补齐后原样返回（原文这一步会读消息表）。"""
        if session is None:
            return None
        session.setdefault("messages", [])
        session.setdefault("context_messages", list(session["messages"]))
        session["messages_loaded"] = True
        return session

    # ------------------------------------------------------------ 写
    def create_conversation(self, title=NEW_TITLE):
        """新开一个空会话，返回它的字典（原文这里会先落一行再回对象）。

        复刻件的目录就是「已知会话」的名单，所以新建即登记；`save()` 之后目录会被
        `session_state.sessions` 整体换掉，两者不会打架。
        """
        self._counter += 1
        session = {
            "session_id": "s%d" % self._counter,
            "title": title,
            "created_at": self._counter,
            "updated_at": self._counter,
            "messages": [],
            "context_messages": [],
            "history": [],
            "messages_loaded": True,
        }
        self._catalog.append(session)
        return session

    def clear_messages(self, session_id):
        """清掉某个会话的消息（原文清的是消息表里那几行）。

        `session_id` 也可以直接给会话那本字典：面板手上拿的是字典，省一次查找。
        """
        targets = self._catalog
        if isinstance(session_id, dict):
            targets = [session_id]
        for session in targets:
            if isinstance(session_id, dict) or session.get("session_id") == session_id:
                session["messages"] = []
                session["context_messages"] = []
                session["history"] = []

    def save(self, session_state, transient=None):
        """把进程内状态落一遍；`transient` 是「首次打开那个空占位会话」的 id，别存它。"""
        self.save_count += 1
        kept = []
        for session in session_state.sessions:
            if transient is not None and session.get("session_id") == transient:
                continue
            kept.append(dict(session))
        self._catalog = kept
        self._active_session_id = session_state.active_session_id


class AgentSessionComboBox(QComboBox):
    """会话选择器（原文 18 行，`ComboBox` 的子类，58 字节的类体里只有一个信号）。

    原文类说明：「在用户展开会话选择器时通知面板按需读取目录。」
    单击、空格、回车都算「要展开」，都会发 `popupAboutToShow`；但面板已经把读取排到
    下一轮事件里的时候（`_agent_popup_deferred` 为真）就不再发，否则一次点击会把
    目录读两遍。

    原文基类是 qfluentwidgets 的 `ComboBox`；复刻件没有 qfluentwidgets，换成
    `QComboBox`（外观差别见面板自己的样式表，行为一样）。
    """

    popupAboutToShow = pyqtSignal()

    def mouseReleaseEvent(self, event):
        """23 行：先照常处理点击，再决定要不要通知面板。"""
        super().mouseReleaseEvent(event)
        if not self.property(POPUP_DEFERRED_PROPERTY):
            self.popupAboutToShow.emit()

    def keyPressEvent(self, event):
        """29 行：空格、回车、小键盘回车等同一次点击。"""
        from PyQt5.QtCore import Qt

        key = event.key()
        if key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter) \
                and not self.property(POPUP_DEFERRED_PROPERTY):
            self.popupAboutToShow.emit()
        super().keyPressEvent(event)


class AgentSessionLoadWorker(QThread):
    """读会话目录的线程（原文 37 行）。

    原文类说明：「在线程中读取会话目录，避免 SQLite 或旧数据迁移阻塞界面。」
    """

    loaded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, session_store, parent=None):
        super().__init__(parent)
        self.session_store = session_store

    def run(self):
        """47 行：读目录，成功把整份目录发出去，失败只发一句人话。"""
        try:
            state = self.session_store.load_catalog()
        except Exception as error:          # noqa: BLE001  原文就是宽口径
            self.failed.emit(str(error))
            return
        self.loaded.emit(state)


class AgentSessionMessageLoadWorker(QThread):
    """读某个会话消息的线程（原文 54 行）。

    原文类说明：「在线程中读取指定会话的消息。」
    """

    loaded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, session_store, session, parent=None):
        super().__init__(parent)
        self.session_store = session_store
        self.session = session

    def run(self):
        """65 行：把这条会话的消息补齐，补齐后的会话对象本身发回去。"""
        try:
            state = self.session_store.ensure_messages_loaded(self.session)
        except Exception as error:          # noqa: BLE001
            self.failed.emit(str(error))
            return
        self.loaded.emit(state)


class AgentSessionMixin:
    """面板上的会话流程（原文 72 行，19 个方法）。

    原文这些方法直接写 `self.sessionCombo`、`self.newSessionButton` 之类的名字，因为
    面板和它是一起写的。复刻件的面板是另一个文件、控件名也不同（可见入口是「切换会话」
    按钮 + 菜单，下拉框放在幕后），所以取控件统一走 `_session_widget()`：取不到就当
    没有，流程照走。这条差异只影响「谁被禁用」，不影响状态机。
    """

    # ---------------------------------------------------------------- 取控件
    def _session_widget(self, name):
        """取面板上的同名控件；复刻件没有这个控件就返回 None（原文直接写属性）。"""
        return getattr(self, name, None)

    # ---------------------------------------------------------------- 目录
    def preloadSessions(self):
        """73 行：后台读取会话目录；此方法只由用户主动操作触发。"""
        if self._catalog_loaded or self._session_loading or self._shutting_down:
            return
        self._set_session_loading(True)
        worker = AgentSessionLoadWorker(self.session_store, self)
        self._session_load_worker = worker
        DETACHED_WORKERS.add(worker)
        worker.loaded.connect(self._on_sessions_loaded)
        worker.failed.connect(self._on_session_load_failed)
        worker.finished.connect(lambda target=worker: DETACHED_WORKERS.discard(target))
        worker.start()

    def _on_sessions_loaded(self, state):
        """88 行：目录到了——合并、记下已读、刷新下拉框、解除忙碌，再把延后的展开补上。"""
        self._session_load_worker = None
        if self._shutting_down:
            return
        self._merge_session_catalog(state)
        self._catalog_loaded = True
        self._sessions_loaded = True
        self._reload_session_combo()
        self._set_session_loading(False)
        if self._session_popup_pending:
            self._session_popup_pending = False
            combo = self._session_widget("sessionCombo")
            if combo is not None:
                combo.setProperty(POPUP_DEFERRED_PROPERTY, False)
                if not combo.isVisible():
                    QTimer.singleShot(DEFER_MS, self._toggleComboMenu)

    def _on_session_load_failed(self, message):
        """103 行：读目录失败——写日志、撤掉延后标记、解除忙碌，界面照旧能用。"""
        self._session_load_worker = None
        if self._shutting_down:
            return
        logger.error(LOG_LOAD_CATALOG_FAILED.format(message))
        self._session_popup_pending = False
        combo = self._session_widget("sessionCombo")
        if combo is not None:
            combo.setProperty(POPUP_DEFERRED_PROPERTY, False)
        self._set_session_loading(False)

    def _set_session_loading(self, loading, status=STATUS_LOAD_CATALOG):
        """112 行：进出「忙碌」——五个入口一起禁用，状态字写上，转圈条起停。"""
        self._session_loading = bool(loading)
        for name in ("promptEdit", "actionButton", "sessionCombo",
                     "newSessionButton", "deleteSessionButton"):
            widget = self._session_widget(name)
            if widget is not None:
                widget.setEnabled(not self._session_loading)
        bar = self._session_widget("progressBar")
        if self._session_loading:
            label = self._session_widget("statusLabel")
            if label is not None:
                label.setText(status)
            if bar is not None:
                bar.start()
                bar.show()
        else:
            worker = self._session_message_load_worker
            if worker is None and bar is not None:
                bar.stop()
            if bar is not None:
                bar.hide()
            update = getattr(self, "_update_configuration_status", None)
            if callable(update):
                update()
        self._update_new_session_button_state()

    # ---------------------------------------------------------------- 消息
    def _mark_pending_message_for_context(self):
        """132 行：把刚发出去的那条消息标成「进上下文」，重发时不会再漏掉它。"""
        session = self.session_state.active_session
        if session is None:
            return
        message = next((one for one in session.get("messages", [])
                        if one.get(MESSAGE_ID_KEY) == self._pending_message_id), None)
        if message is not None:
            message[INCLUDE_IN_CONTEXT_KEY] = True

    def _save_sessions(self):
        """140 行：落一遍盘。首次打开那个空占位会话要跳过，否则每开一次多一条空会话。"""
        if not self.session_state.sessions:
            return
        transient = next((session["session_id"] for session in self.session_state.sessions
                          if session["session_id"] == self._initial_transient_session_id
                          and not session.get("messages")), None)
        try:
            self.session_store.save(self.session_state, transient=transient)
        except Exception as error:          # noqa: BLE001
            logger.error(LOG_SAVE_FAILED.format(error))

    # ---------------------------------------------------------------- 展开
    def _on_session_popup_about_to_show(self):
        """157 行：用户要展开——目录没读过就先排一次后台读取，并把展开记成「待补」。"""
        if self._catalog_loaded or self._session_loading:
            return
        self._session_popup_pending = True
        combo = self._session_widget("sessionCombo")
        if combo is not None:
            combo.setProperty(POPUP_DEFERRED_PROPERTY, True)
        QTimer.singleShot(DEFER_MS, self.preloadSessions)

    def _merge_session_catalog(self, catalog_state):
        """163 行：把数据库目录合并到当前进程状态，避免覆盖首次打开时的新会话。"""
        state = self.session_state
        sessions = []
        active_id = None
        if isinstance(catalog_state, dict):
            sessions = list(catalog_state.get("sessions") or [])
            active_id = catalog_state.get("active_session_id")
        known = set(session["session_id"] for session in state.sessions)
        for session in sessions:
            session_id = session.get("session_id")
            if session_id in known:
                continue
            state.sessions.append({
                "session_id": session_id,
                "title": session.get("title") or NEW_TITLE,
                "created_at": session.get("created_at") or 0,
                "updated_at": session.get("updated_at") or 0,
                "messages": [],
                "context_messages": [],
                "history": [],
                "messages_loaded": False,
            })
            known.add(session_id)
        # 数据库里那条点过的会话，就是这次要停在的那条；它没被删掉才算数。
        if active_id is not None and any(session["session_id"] == active_id
                                         for session in state.sessions):
            state.active_session_id = state.active_session_id or active_id
        state.sessions.sort(key=lambda session: session.get(SESSION_SORT_KEY) or 0,
                            reverse=True)

    def _discard_initial_transient_session(self, target_session_id):
        """209 行：切换到历史会话时移除尚未发送消息的首次打开占位会话。"""
        transient = self._initial_transient_session_id
        if transient is None or transient == target_session_id:
            return False
        session = next((one for one in self.session_state.sessions
                        if one["session_id"] == transient), None)
        if session is None or session.get("messages"):
            return False
        self.session_state.sessions = [one for one in self.session_state.sessions
                                       if one["session_id"] != transient]
        if self.session_state.active_session_id == transient:
            self.session_state.active_session_id = None
        self._initial_transient_session_id = None
        return True

    def _reload_session_combo(self):
        """228 行：把会话列表刷进下拉框，选中当前那条；期间屏蔽信号，免得当成用户切换。"""
        combo = self._session_widget("sessionCombo")
        if combo is None:
            return
        combo.blockSignals(True)
        combo.clear()
        index = 0
        active_id = self.session_state.active_session_id
        for position, session in enumerate(self.session_state.sessions):
            combo.addItem(session.get("title") or NEW_TITLE,
                          userData=session["session_id"])
            if session["session_id"] == active_id:
                index = position
        combo.setCurrentIndex(index)
        combo.blockSignals(False)

    def _on_session_changed(self, index):
        """241 行：用户在下拉框里换了会话——已读过的直接切，没读过的先去读。"""
        if self.worker is not None or self._session_loading \
                or self._session_message_load_worker is not None:
            return
        combo = self._session_widget("sessionCombo")
        if combo is None or index < 0:
            return
        session_id = combo.itemData(index)
        if not session_id or session_id == self.session_state.active_session_id:
            return
        session = next((one for one in self.session_state.sessions
                        if one["session_id"] == session_id), None)
        if session is None:
            return
        if session.get("messages_loaded"):
            self._activate_session(session)
        else:
            self._start_session_message_load(session)

    def _activate_session(self, session, incremental=False):
        """263 行：真的把当前会话换成这一条，并重画对话区。"""
        self._discard_initial_transient_session(session["session_id"])
        self.session_state.active_session_id = session["session_id"]
        if not session.get("messages"):
            session["messages"] = list(session.get("context_messages")
                                       or session.get("history") or [])
        session["messages_loaded"] = True
        self._save_sessions()
        self._reload_session_combo()
        self._set_session_loading(False)
        if incremental:
            self._begin_incremental_initial_render(session.get("messages"))
        else:
            self._render_current_session()
        self._update_new_session_button_state()
        logger.info(LOG_SWITCH.format(session["session_id"]))

    def _start_session_message_load(self, session):
        """278 行：去线程里读这条会话的消息，读完再激活。"""
        if self._session_message_load_worker is not None:
            return
        self._pending_session_id = session["session_id"]
        self._set_session_loading(True, STATUS_LOAD_MESSAGES)
        worker = AgentSessionMessageLoadWorker(self.session_store, session, self)
        self._session_message_load_worker = worker
        DETACHED_WORKERS.add(worker)
        worker.loaded.connect(self._on_session_messages_loaded)
        worker.failed.connect(self._on_session_message_load_failed)
        worker.finished.connect(lambda target=worker: DETACHED_WORKERS.discard(target))
        worker.start()

    def _on_session_messages_loaded(self, session):
        """292 行：消息到了——确认还是那条待切的会话，然后接着激活。"""
        worker = self.sender()
        if worker is not self._session_message_load_worker:
            return
        self._session_message_load_worker = None
        if self._shutting_down:
            return
        if session is None or session["session_id"] != self._pending_session_id:
            return
        self._pending_session_id = None
        self._set_session_loading(False)
        self._reload_session_combo()
        self._activate_session(session, incremental=True)

    def _on_session_message_load_failed(self, message):
        """307 行：读消息失败——写日志、解除忙碌，停在原来那条会话上。"""
        worker = self.sender()
        if worker is not self._session_message_load_worker:
            return
        self._session_message_load_worker = None
        if self._shutting_down:
            return
        logger.error(LOG_LOAD_MESSAGES_FAILED.format(message))
        self._pending_session_id = None
        self._set_session_loading(False)
        self._reload_session_combo()

    # ---------------------------------------------------------------- 增删
    def newConversation(self):
        """319 行：新建会话。当前这条本来就是空白的话，什么都不做。"""
        if self.worker is not None or self._session_loading:
            return
        session = self.session_state.active_session
        if session is not None and not session.get("messages"):
            self._update_new_session_button_state()
            return
        session = self.session_store.create_conversation()
        self.session_state.sessions.insert(0, session)
        self.session_state.active_session_id = session["session_id"]
        self._save_sessions()
        self._reload_session_combo()
        self._render_current_session()
        self._update_new_session_button_state()
        logger.info(LOG_NEW.format(session["session_id"]))

    def deleteCurrentConversation(self, confirm=True):
        """336 行：删掉当前会话；删完落到下一条，没读过就顺便去读。"""
        if self.worker is not None or self._session_loading:
            return
        session = self.session_state.active_session
        if session is None:
            return
        if confirm:
            dialog = QMessageBox(self.window())
            dialog.setWindowTitle(DELETE_TITLE)
            dialog.setText(DELETE_BODY_HEAD + (session.get("title") or NEW_TITLE)
                           + DELETE_BODY_TAIL)
            dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            dialog.setDefaultButton(QMessageBox.No)
            if dialog.exec_() != QDialog.Accepted:
                return
        deleted_id = session["session_id"]
        self.session_state.sessions = [item for item in self.session_state.sessions
                                       if item["session_id"] != deleted_id]
        if not self.session_state.sessions:
            self.state_reset_after_delete()
        active_session = self.session_state.sessions[0]
        self.session_state.active_session_id = active_session["session_id"]
        self._save_sessions()
        self._reload_session_combo()
        if active_session.get("messages_loaded"):
            self._render_current_session()
            logger.info(LOG_DELETED_CURRENT.format(deleted_id, active_session["session_id"]))
        else:
            logger.info(LOG_DELETED_PENDING.format(deleted_id, active_session["session_id"]))
            self._start_session_message_load(active_session)
        self._update_new_session_button_state()

    def state_reset_after_delete(self):
        """336 行里「删到一条不剩」那一步：补一条空白会话（复刻件抽成单独方法）。"""
        self.session_state.sessions.append(self.session_store.create_conversation())

    def clearConversation(self):
        """369 行：清空当前会话的消息，名字改回「新会话」。"""
        if self.worker is not None or self._session_loading:
            return
        session = self.session_state.active_session
        if session is None:
            return
        self.session_store.clear_messages(session["session_id"])
        session["title"] = NEW_TITLE
        session["messages"] = []
        session["context_messages"] = []
        session["history"] = []
        self._save_sessions()
        self._reload_session_combo()
        self._render_current_session()
        self._update_new_session_button_state()

    def _update_new_session_button_state(self):
        """380 行：空白会话已经是可用的新会话，避免重复创建空会话。"""
        session = self.session_state.active_session
        enabled = bool(session is None or session.get("messages"))
        button = self._session_widget("newSessionButton")
        if button is not None:
            button.setEnabled(enabled)
        button = self._session_widget("deleteSessionButton")
        if button is not None:
            button.setEnabled(len(self.session_state.sessions) > 1)
