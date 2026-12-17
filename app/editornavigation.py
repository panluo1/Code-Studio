# -*- coding: utf-8 -*-
"""编辑器位置导航：后退 / 前进 / 跳到某文件的某一行 / 单独重校验一个文件。

对应原文 app/ui/components/editor/editor_manager_navigation_mixin.py
（13,414 字节；18 个代码对象 = 模块壳 1 + 类 1 + 14 个方法 + clearNavigationHistory
里的推导式 1 + _restoreNavigationLocation 里的 restore_scroll 闭包 1）。

摊开代码对象读出来的原文形状（本机是 3.11，原文是 3.12 的字节码，所以没用 dis，
是直接读 marshal 出来的 code object：名字、常量、局部变量、字节数、起始行）：

    validateFile               第 10 行   496 字节   2 入参   7 局部
    jumpToLine                 第 33 行   774 字节   4 入参  12 局部
    captureNavigationLocation  第 97 行   492 字节   2 入参   4 局部
    canNavigateBack            第 115 行   92 字节   1 入参   1 局部
    canNavigateForward         第 118 行   92 字节   1 入参   1 局部
    _findNavigationHistory     第 121 行  274 字节   2 入参   4 局部
    _activateNavigationHistory 第 136 行  106 字节   3 入参   3 局部
    syncNavigationLocation     第 150 行  112 字节   2 入参   3 局部
    clearNavigationHistory     第 156 行  298 字节   1 入参   6 局部
      └ <genexpr>              第 159 行   52 字节
    recordNavigation           第 172 行  360 字节   3 入参   4 局部
    _pageForNavigationLocation 第 190 行  148 字节   2 入参   3 局部
    _restoreNavigationLocation 第 201 行  724 字节   2 入参   9 局部
      └ restore_scroll         第 227 行  370 字节
    navigateBack               第 237 行  480 字节   1 入参   3 局部
    navigateForward            第 258 行  480 字节   1 入参   3 局部

原文的方法名、参数个数、每个函数里的字符串常量与属性名、局部变量名都是读出来的；
语句的具体先后与分支条件是按「常量 / 名字第一次出现的次序」排出来的，所以
文件里带「推断」的注释标的就是这一层。没有反汇编（_study 的规矩：不碰 3.12 字节码），
也没有运行原程序。

原文假定宿主（EditorManager）自己有这些成员，复刻的宿主是 editor.py 的 EditorArea，
两边的对应关系写在每个方法的注释里：

    原文 self.stackedWidget            复刻 self.stack（第 0 页是空状态页）
    原文 page.route_key / view_key /   复刻的「页」就是编辑器本体，没有 EditorPage
         filename / file_type / editor  那层包装，所以这四个属性由 _refreshPageKeys()
                                        在每次导航前照文档重新对一遍（见下）
    原文 navigation_history 属性       复刻 self.history（一条链）
    原文 _navigation_histories 列表    复刻也是一条链的列表（一个面板一套视图）
    原文 _getTabIndexByRouteKey        复刻 self._index_for_route_key
    原文 activateTabByIndex            复刻 self.tabs.setCurrentIndex
    原文 navigationHistoryChanged      复刻同名信号，接到 _refresh_history_buttons

原文按视图分链（同一面板里程序视图和别的视图各一条），复刻一个面板只有一个视图，
所以 _navigation_histories 里始终只有一条链 —— 这是两边的差，不是没实现。
"""

from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QTextCursor

import navigation


# 原文取自 page.file_type 的两个值（模块常量池里只有这两个文件名类型字面量）
FILE_TYPE_LOCAL = "LOCAL"
FILE_TYPE_REMOTE = "REMOTE"


class EditorManagerNavigationMixin(object):
    """原文 EditorManagerNavigationMixin：给编辑面板补上「回到来过的地方」的能力。

    宿主（EditorArea）要提供：self.stack（QStackedWidget，第 0 页是空状态页）、
    self.tabs（标签栏）、self.documents（与 stack 第 1..n 页对齐）、self.history
    （一条 NavigationHistory）、self._route_key(document)、
    self._index_for_route_key(route_key)、self.active_editor()、
    self._refresh_history_buttons()，以及 navigationHistoryChanged 信号。
    """

    # -- 复刻的桥：原文页自己带属性，复刻的页是编辑器本体，属性现对 -------------
    def _refreshPageKeys(self):
        """把每页的 route_key / view_key / filename / file_type / editor 对一遍。

        原文每一页（EditorPage）自己就带这五个属性，页面一建好就有；复刻的页就是
        CodeEditor，所以每次导航前照对应的文档重新写一遍（推错也不会串页）。
        """
        documents = getattr(self, "documents", None) or []
        stack = getattr(self, "stack", None)
        if stack is None:
            return
        for position, document in enumerate(documents):
            page = stack.widget(position + 1)
            if page is None:
                continue
            page.route_key = self._routeKeyFor(document)
            page.view_key = ""
            page.filename = str(getattr(document, "name", "") or "")
            page.file_type = self._fileTypeFor(document)
            page.editor = page          # 原文 page.editor 是页里的编辑器

    def _routeKeyFor(self, document):
        getter = getattr(self, "_route_key", None)
        if getter is not None:
            return str(getter(document) or "")
        return str(getattr(document, "path", "") or getattr(document, "name", "") or "")

    def _fileTypeFor(self, document):
        program_document = getattr(document, "program_document", None)
        value = getattr(program_document, "file_type", None)
        if value:
            return str(value)
        group = str(getattr(document, "group", "") or "")
        return FILE_TYPE_REMOTE if group.startswith("机器人：") else FILE_TYPE_LOCAL

    def getCurrentPage(self):
        """原文 getCurrentPage()：当前页；停在空状态页时给 None。"""
        stack = getattr(self, "stack", None)
        if stack is None:
            return None
        page = stack.currentWidget()
        if page is None or page is getattr(self, "welcome", None):
            return None
        return page

    def _getPageByRouteKey(self, route_key):
        """原文 _getPageByRouteKey(route_key)：按 route_key 找页。"""
        if not route_key:
            return None
        stack = getattr(self, "stack", None)
        if stack is None:
            return None
        for i in range(1, stack.count()):
            page = stack.widget(i)
            if getattr(page, "route_key", None) == route_key:
                return page
        return None

    def _getPageByViewKey(self, view_key):
        """原文 _getPageByViewKey(view_key)：按视图名找页（复刻的 view_key 都是空串）。"""
        stack = getattr(self, "stack", None)
        if stack is None:
            return None
        for i in range(1, stack.count()):
            page = stack.widget(i)
            if getattr(page, "view_key", None) == view_key and view_key:
                return page
        return None

    def _getTabIndexByRouteKey(self, route_key):
        """原文 _getTabIndexByRouteKey(route_key)；复刻实现在 _index_for_route_key。"""
        getter = getattr(self, "_index_for_route_key", None)
        if getter is not None:
            return getter(route_key)
        for position, document in enumerate(getattr(self, "documents", None) or []):
            if self._routeKeyFor(document) == route_key:
                return position
        return -1

    def activateTabByIndex(self, index):
        """原文 activateTabByIndex(index)：切到第 index 个标签。"""
        tabs = getattr(self, "tabs", None)
        if tabs is None or index < 0 or index >= tabs.count():
            return False
        tabs.setCurrentIndex(index)
        return True

    # -- 导航链 ----------------------------------------------------------
    @property
    def navigation_history(self):
        """原文 navigation_history：当前激活的那条链。"""
        histories = getattr(self, "_navigation_histories", None) or []
        active = getattr(self, "_navigation_history_active", None)
        if not histories:
            return None
        if active is None:
            return histories[0]
        if 0 <= active < len(histories):
            return histories[active]
        return None

    @property
    def history(self):
        """复刻的旧名字：别的模块一直用 self.history，等价于当前激活链。"""
        return self.navigation_history

    @history.setter
    def history(self, value):
        self._navigation_histories = [value]
        self._navigation_history_active = 0

    def canNavigateBack(self):
        """原文 canNavigateBack：当前链能后退吗（按钮的可用与否问它）。"""
        history = self.navigation_history
        return bool(self._navigation_history_active is not None and history is not None
                    and history.can_go_back)

    def canNavigateForward(self):
        """原文 canNavigateForward：当前链能前进吗。"""
        history = self.navigation_history
        return bool(self._navigation_history_active is not None and history is not None
                    and history.can_go_forward)

    def _findNavigationHistory(self, location):
        """查找包含指定视图的导航链，优先当前激活链。"""
        histories = getattr(self, "_navigation_histories", None) or []
        if self._navigation_history_active is not None:
            current = self.navigation_history
            if current is not None and location is not None and current.find_index(location) >= 0:
                return current
        for history in reversed(histories):
            if location is not None and history.find_index(location) >= 0:
                return history
        return None

    def _activateNavigationHistory(self, history, location):
        """切换当前导航链，并按当前页面定位历史索引。"""
        if history is None:
            return False
        if history is not self.navigation_history:
            histories = getattr(self, "_navigation_histories", None) or []
            if history not in histories:
                histories.append(history)
            self._navigation_histories = histories
            self._navigation_history_active = histories.index(history)
        if location is not None:
            history.select(location)
        return True

    def syncNavigationLocation(self, location=None):
        """根据当前页面切换导航链；无关联历史时仅停用按钮。"""
        location = location or self.captureNavigationLocation()
        history = self._findNavigationHistory(location)
        self._activateNavigationHistory(history, location)

    def clearNavigationHistory(self):
        """清空当前面板的全部导航历史。"""
        histories = getattr(self, "_navigation_histories", None) or []
        had_history = any(history.entries for history in histories)
        was_active = self._navigation_history_active is not None
        for history in histories:
            history.clear()
        base_history = navigation.NavigationHistory()
        self._navigation_histories = [base_history]
        self._navigation_history_active = 0
        if had_history or was_active:
            self.navigationHistoryChanged.emit()

    def recordNavigation(self, source_location, target_location):
        """记录一次已经成功完成的同面板导航。"""
        if source_location is None or target_location is None:
            return False
        history = self._findNavigationHistory(source_location)
        if history is None:
            limit = getattr(self.navigation_history, "limit", None)
            if not isinstance(limit, int):
                limit = navigation.NAV_HISTORY_LIMIT
            history = navigation.NavigationHistory(limit=limit)
            histories = getattr(self, "_navigation_histories", None) or []
            histories.append(history)
            self._navigation_histories = histories
        self._activateNavigationHistory(history, source_location)
        history.prepare_source(source_location)
        history.push_target(target_location)
        self.navigationHistoryChanged.emit()
        return True

    def _pageForNavigationLocation(self, location):
        """一条历史位置落在哪一页：先认 view_key，再认 route_key。"""
        page = self._getPageByViewKey(getattr(location, "view_key", None))
        if page is None:
            page = self._getPageByRouteKey(getattr(location, "route_key", None))
        return page

    def _restoreNavigationLocation(self, location):
        """恢复历史页面；历史目标已关闭时返回 False。"""
        self._refreshPageKeys()
        page = self._pageForNavigationLocation(location)
        if page is None:
            return False
        index = self._getTabIndexByRouteKey(getattr(location, "route_key", None))
        if index < 0:
            return False
        self.activateTabByIndex(index)
        editor = getattr(page, "editor", None)
        if editor is None:
            return False
        doc_length = max(0, editor.document().characterCount() - 1)
        position = min(max(0, int(getattr(location, "cursor_position", 0) or 0)), doc_length)
        anchor = min(max(0, int(getattr(location, "cursor_anchor", 0) or 0)), doc_length)
        cursor = editor.textCursor()
        cursor.setPosition(anchor, QTextCursor.MoveAnchor)
        cursor.setPosition(position, QTextCursor.KeepAnchor)
        editor.setTextCursor(cursor)
        editor.setFocus()

        def restore_scroll():
            vertical = editor.verticalScrollBar()
            horizontal = editor.horizontalScrollBar()
            vertical.setValue(min(max(vertical.minimum(),
                                      int(getattr(location, "vertical_scroll", 0) or 0)),
                                  vertical.maximum()))
            horizontal.setValue(min(max(horizontal.minimum(),
                                        int(getattr(location, "horizontal_scroll", 0) or 0)),
                                    horizontal.maximum()))

        QTimer.singleShot(0, restore_scroll)
        return True

    def navigateBack(self):
        """后退到当前面板的上一个编辑器位置。"""
        current = self.captureNavigationLocation()
        self.syncNavigationLocation(current)
        history = self.navigation_history
        if history is None:
            return False
        history.prepare_source(current)
        target = history.step_back()
        if target is None or not self._restoreNavigationLocation(target):
            history.step_forward()          # 目标页已经关掉：把索引退回去，这一步不算数
            self.navigationHistoryChanged.emit()
            return False
        self.navigationHistoryChanged.emit()
        return True

    def navigateForward(self):
        """前进到当前面板的下一个编辑器位置。"""
        current = self.captureNavigationLocation()
        self.syncNavigationLocation(current)
        history = self.navigation_history
        if history is None:
            return False
        history.prepare_source(current)
        target = history.step_forward()
        if target is None or not self._restoreNavigationLocation(target):
            history.step_back()
            self.navigationHistoryChanged.emit()
            return False
        self.navigationHistoryChanged.emit()
        return True

    # -- 位置快照 --------------------------------------------------------
    def captureNavigationLocation(self, page=None):
        """捕获当前面板中指定页面的光标和滚动位置。"""
        self._refreshPageKeys()
        if page is None:
            page = self.getCurrentPage()
        if page is None:
            return None
        editor = getattr(page, "editor", None)
        if editor is None:
            return None
        cursor = editor.textCursor()
        return navigation.NavigationLocation(
            route_key=str(getattr(page, "route_key", "") or ""),
            view_key=str(getattr(page, "view_key", "") or ""),
            filename=str(getattr(page, "filename", "") or ""),
            cursor_position=cursor.position(),
            cursor_anchor=cursor.anchor(),
            vertical_scroll=editor.verticalScrollBar().value(),
            horizontal_scroll=editor.horizontalScrollBar().value())

    # -- 跳到某文件的某一行 ----------------------------------------------
    def jumpToLine(self, filename, line_num, flash_severity=None):
        """ 跳转到指定文件的指定行 """
        self._refreshPageKeys()
        found_index = -1
        for i in range(1, self.stack.count()):
            page = self.stack.widget(i)
            key = getattr(page, "route_key", None)
            if key is None or key != filename:
                continue
            found_index = i
            break
        if found_index < 0:
            # 原文这里再问一次标签栏：route_key 对不上时按标签名认一次
            found_index = self._getTabIndexByRouteKey(filename) + 1
        if found_index <= 0:
            return False
        target_page = self.stack.widget(found_index)
        editor = getattr(target_page, "editor", None)
        if editor is None:
            return False
        self.activateTabByIndex(found_index - 1)
        doc = editor.document()
        if line_num < 0 or line_num >= doc.blockCount():
            return False
        # 原文这句是 editor.ensureBlockVisible(line_num)，作用是把这一行滚进视野；
        # 复刻的 CodeEditor 没有同名方法，靠下面的 centerCursor() 把这一行滚到正中达到同样效果。
        # 原文的 editor.flashCurrentLine(severity=...) 在复刻里叫 flash_current_line
        # （editor.py:575，闪的是当前光标那一行，正好是刚设上的这一行）。
        cursor = QTextCursor(doc.findBlockByNumber(line_num))
        editor.setTextCursor(cursor)
        editor.centerCursor()
        editor.setFocus()
        if flash_severity:
            editor.flash_current_line(severity=flash_severity)
        return True

    # -- 单个文件重校验 --------------------------------------------------
    def validateFile(self, route_key):
        """ 对指定文件进行语法校验 """
        self._refreshPageKeys()
        for i in range(1, self.stack.count()):
            p = self.stack.widget(i)
            if not hasattr(p, "route_key") or p.route_key != route_key:
                continue
            page = p
            current_device_options = {}
            if getattr(page, "file_type", None) == FILE_TYPE_REMOTE:
                # 只有机器人上的文件才需要设备选项（型号 / 语言版本那几项）
                main_window = self.window()
                device = getattr(main_window, "current_device", None)
                current_device_options = getattr(device, "options", None) or {}
                current_device_options = dict(current_device_options)
                current_device_options["file_type"] = FILE_TYPE_REMOTE
            editor = getattr(page, "editor", None)
            if hasattr(editor, "validateCode"):
                editor.validateCode(current_device_options)
            return
