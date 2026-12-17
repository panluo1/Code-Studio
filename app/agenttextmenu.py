# -*- coding: utf-8 -*-
"""Agent 面板里文本控件共用的中文右键菜单。

照原程序 `app/ui/components/agent_text_context_menu.py` 写（转储 5,480 字节、10 个代码对象，
模块壳第 1 行 128 字节）：一个混入类 `AgentTextContextMenuMixin`（原文第 8 行，34 字节）、
它上面的三个方法 `_build_agent_text_context_menu`（第 11 行，1,270 字节，里面还套着
`add_group` 第 25 行、`add_action` 第 29 行和一个 `<lambda>` 第 34 行）、
`_run_agent_text_action`（第 69 行，74 字节）、`contextMenuEvent`（第 74 行，164 字节），
以及两个成品控件 `AgentTextEdit`（第 82 行，输入框）和 `AgentTextBrowser`（第 86 行，对话正文）。

原文用的控件来自 qfluentwidgets：菜单 `RoundMenu`、菜单项 `Action`、图标 `FIF.CUT` /
`FIF.COPY` / `FIF.PASTE`，输入框是 `TextEdit`。这套复刻只装了 PyQt5，所以：

* 菜单换成 `QMenu` + `QAction`——外观由 `theme.py` 里 `QMenu` / `QMenu::item` /
  `QMenu::separator` 的样式表接管，深浅两套主题都跟着走；
* 菜单项不带图标（原文三个带图标、三个不带）；
* 输入框 `AgentTextEdit` 换成 `QPlainTextEdit`，正文 `AgentTextBrowser` 用 `QTextBrowser`。

菜单分三组，组之间一条分隔线：编辑（撤销 / 重做）、剪贴板（剪切 / 复制 / 粘贴）、选中（全选）。
原文里那些条件都是代码对象的名字列表露出来的——`hasSelection`、`isReadOnly`、`toPlainText`、
`canPaste`、`mimeData().hasText()`、`document().isUndoAvailable()` / `isRedoAvailable()`——
所以不能点的项是不出现，而不是变灰（`add_action` 里没有 `setEnabled`；这是**推断**，
原文也可能在别处统一设灰）。

诚实交代：这一轮同样没有反汇编（约束里不许用 `dis`），三个方法**语句级**的顺序是从字节数、
局部变量名（`add_group` / `add_action` / `restore_cursor`）、常量池里那六条中文与快捷键、
名字列表（`enumerate`、`addSeparator`、`addActions`、`exec_`、`globalPos`、`ignore`）
一起还原的；`_run_agent_text_action` 第三个参数原文用来做什么没读出来（见该方法的注释）。
"""

from PyQt5.QtWidgets import QAction, QMenu, QPlainTextEdit, QTextBrowser


# --------------------------------------------------------------------- 菜单文字
# 逐字来自原文方法 `_build_agent_text_context_menu` 的常量池。
AGENT_MENU_UNDO = "撤销"
AGENT_MENU_REDO = "重做"
AGENT_MENU_CUT = "剪切"
AGENT_MENU_COPY = "复制"
AGENT_MENU_PASTE = "粘贴"
AGENT_MENU_SELECT_ALL = "全选"

AGENT_MENU_UNDO_SHORTCUT = "Ctrl+Z"
AGENT_MENU_REDO_SHORTCUT = "Ctrl+Y"
AGENT_MENU_CUT_SHORTCUT = "Ctrl+X"
AGENT_MENU_COPY_SHORTCUT = "Ctrl+C"
AGENT_MENU_PASTE_SHORTCUT = "Ctrl+V"
AGENT_MENU_SELECT_ALL_SHORTCUT = "Ctrl+A"

# 菜单里从上到下的顺序（原文按组收集，再按组加进菜单）。
AGENT_MENU_ORDER = (AGENT_MENU_UNDO, AGENT_MENU_REDO, AGENT_MENU_CUT,
                    AGENT_MENU_COPY, AGENT_MENU_PASTE, AGENT_MENU_SELECT_ALL)

# 三组：编辑、剪贴板、选中。
AGENT_MENU_GROUP_COUNT = 3


class AgentTextContextMenuMixin(object):
    """为输入框和对话正文提供一致的中文文本编辑菜单。"""

    # 原文没有这个开关；复刻加它只为方便自检关掉「回填光标」这一手。
    restore_cursor_after_action = True

    # -- 菜单 ---------------------------------------------------------------
    def _build_agent_text_context_menu(self):
        """把菜单拼出来（原文第 11 行，1,270 字节，入参只有 self）。

        原文常量池里有一个 `parent` 字样，最可能是 `RoundMenu(parent=self)`——
        菜单的父窗口就是控件自己，所以这里也把菜单挂在控件上。
        """
        cursor = self.textCursor()                 # 记下来，动作做完再放回去
        has_selection = bool(cursor.hasSelection())
        has_text = bool(self.toPlainText())
        read_only = bool(self.isReadOnly())
        can_paste = self._agent_text_can_paste()
        document = self.document()
        can_undo = bool(document.isUndoAvailable())
        can_redo = bool(document.isRedoAvailable())

        menu = QMenu(self)
        groups = []

        def add_group(actions):
            # 原文第 25 行：空组不占位置，所以空菜单（比如只读又没有文字）不会留分隔线。
            if actions:
                groups.append(actions)

        def add_action(actions, text, shortcut, handler):
            # 原文第 29 行：造一个菜单项、挂快捷键提示、把触发接到统一的执行口上。
            action = QAction(text, menu)
            action.setShortcut(shortcut)
            # 让「Ctrl+Z」这种字样露在菜单里（原文的 Fluent Action 默认就会显示）。
            if hasattr(action, "setShortcutVisibleInContextMenu"):
                action.setShortcutVisibleInContextMenu(True)
            action.triggered.connect(
                lambda _checked=False, _handler=handler, _cursor=cursor,
                _position=cursor.position():
                self._run_agent_text_action(_handler, _cursor, _position))
            actions.append(action)

        editing = []                                # 第一组：撤销 / 重做
        if not read_only:
            if can_undo:
                add_action(editing, AGENT_MENU_UNDO, AGENT_MENU_UNDO_SHORTCUT,
                           self.undo)
            if can_redo:
                add_action(editing, AGENT_MENU_REDO, AGENT_MENU_REDO_SHORTCUT,
                           self.redo)
        add_group(editing)

        clipboard = []                              # 第二组：剪切 / 复制 / 粘贴
        if has_selection and not read_only:
            add_action(clipboard, AGENT_MENU_CUT, AGENT_MENU_CUT_SHORTCUT,
                       self.cut)
        if has_selection:
            add_action(clipboard, AGENT_MENU_COPY, AGENT_MENU_COPY_SHORTCUT,
                       self.copy)
        if can_paste and not read_only:
            add_action(clipboard, AGENT_MENU_PASTE, AGENT_MENU_PASTE_SHORTCUT,
                       self.paste)
        add_group(clipboard)

        selection = []                              # 第三组：全选
        if has_text or has_selection:
            add_action(selection, AGENT_MENU_SELECT_ALL,
                       AGENT_MENU_SELECT_ALL_SHORTCUT, self.selectAll)
        add_group(selection)

        for index, actions in enumerate(groups):
            if index:
                menu.addSeparator()
            menu.addActions(actions)
        return menu

    def _agent_text_can_paste(self):
        """剪贴板里有没有能贴进来的文本（原文在这里包了 AttributeError / RuntimeError）。"""
        try:
            from PyQt5.QtWidgets import QApplication
            clipboard = QApplication.clipboard()
            data = clipboard.mimeData()
            return bool(data is not None and data.hasText())
        except (AttributeError, RuntimeError):
            return False

    def _run_agent_text_action(self, handler, cursor=None, position=None):
        """先执行菜单项，再把光标放回原处（原文第 69 行）。

        原文第三个参数究竟用来做什么没读出来——`QTextCursor` 与 `setTextCursor` 是它点名的
        两个名字，所以复刻把它当作「动作做完把光标重建一次并放回 position」。**推断**。
        """
        if handler is None:
            return
        try:
            handler()
        finally:
            if (self.restore_cursor_after_action and cursor is not None):
                from PyQt5.QtGui import QTextCursor
                restored = QTextCursor(cursor)
                if position is not None:
                    restored.setPosition(position)
                self.setTextCursor(restored)

    # -- 事件 ---------------------------------------------------------------
    def contextMenuEvent(self, event):
        """右键：自己能出菜单就出，出不了就交回给系统（原文第 74 行）。"""
        menu = self._build_agent_text_context_menu()
        if not menu.actions():
            event.ignore()
            return
        menu.exec_(event.globalPos())
        event.accept()


class AgentTextEdit(AgentTextContextMenuMixin, QPlainTextEdit):
    """带中文右键菜单的 Agent 输入框。"""


class AgentTextBrowser(AgentTextContextMenuMixin, QTextBrowser):
    """带中文右键菜单的 Agent 对话正文。"""
