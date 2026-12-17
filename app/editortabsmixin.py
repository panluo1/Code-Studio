# -*- coding: utf-8 -*-
"""标签页这一层（原文 app/ui/components/editor/editor_manager_tabs_mixin.py 第 24 行）。

原文是一个混入类 EditorManagerTabsMixin：只管「标签页现在有哪些、谁排第几、
点关闭要问什么」，不负责编辑器本身怎么画。整块 41,496 字节、50 个方法，按代码对象
逐个照抄名字、入参个数、docstring 与关键常量；原文靠 QTabBar + QStackedWidget
两份平行结构，复刻这边两份结构就是 EditorArea 的 self.tabs / self.stack，外加
一份 self.documents（标签与文档一一对应）。

原文里 getCurrentPage / _getPageByViewKey / _getPageByRouteKey / _getTabIndexByRouteKey /
activateTabByIndex 这五个也写在这个文件里，但复刻在第 79 轮做「前进/后退」时已经把
它们写在 editornavigation.py（那一层离不了它们）。为了不出现两份会各自漂移的实现，
复刻只留 editornavigation.py 那一份，本文件直接用，不重复定义。

原文靠三处外部帮手，复刻对应关系：
  EditorPage / page.document_model  -> CodeEditor / document.program_document
  LSParser.parse / .format          -> lsfile.to_display / lsfile.to_save
  tab_lifecycle.*                   -> 见 closeTab / closeTabsByPrefix 里的注释
"""
import logging
import os

from PyQt5.QtWidgets import QMessageBox

import apppaths
import lsfile
import tablifecycle

logger = logging.getLogger(__name__)

FILE_TYPE_LOCAL = "LOCAL"
FILE_TYPE_REMOTE = "REMOTE"

# 原文 closeTab 里那两句话（常量池 #23 #29 #30 #32 #33 #34）
UPLOAD_LOST_TITLE = "严重警告"
UPLOAD_LOST_HEAD = "检测到文件 "
UPLOAD_LOST_BODY = (" 上次上传失败！\n\n机器人端该程序可能已丢失、损坏，或被Fanuc控制器删除。\n"
                    "本地缓存 (.cache) 中包含您的最近一次可用的成功备份，但关闭此标签页后缓存将被清理。\n路径为：")
UPLOAD_LOST_FORCE = "强行关闭"
UPLOAD_LOST_CANCEL = "取消"


def _program_name_from_filename(filename):
    """从远程 LS 文件名提取 CALL/RUN 补全使用的程序名（原文第 25 行）。

    文件名形如 "PNS0001  [Robot-1].LS"，取第一段、去扩展名、全大写。
    """
    base = os.path.basename(str(filename or "").strip())
    base = base.split("  [")[0]
    if base.lower().endswith(".ls"):
        base = base[:-3]
    return base.upper()


class EditorManagerTabsMixin(object):
    """原文 EditorManagerTabsMixin（第 24 行，342 字节）：

    宿主（EditorArea）要有 self.tabs（QTabBar）、self.stack（QStackedWidget，
    第 0 页是空状态页）、self.documents（与标签一一对应的文档列表）。
    """

    # ---------------------------------------------------------------- 补全的程序名
    def _completionProgramNameFromFilename(self, filename):
        """从远程 LS 文件名提取 CALL/RUN 补全使用的程序名。"""
        return _program_name_from_filename(filename)

    def addProgramToCompletion(self, filename):
        """把一个程序名加进 CALL/RUN 补全（原文第 38 行）。"""
        name = self._completionProgramNameFromFilename(filename)
        if not name:
            return False
        rows = list(getattr(self, "cached_programs", None) or [])
        lowered = {str(item).upper() for item in rows}
        if name in lowered:
            return False
        rows.append(name)
        rows.sort()
        self.cached_programs = rows
        self.updateTabCompletion()
        return True

    def removeProgramFromCompletion(self, filename):
        """把一个程序名从 CALL/RUN 补全里拿掉（原文第 50 行）。"""
        name = self._completionProgramNameFromFilename(filename)
        rows = list(getattr(self, "cached_programs", None) or [])
        kept = [item for item in rows if str(item).upper() != name]
        if len(kept) == len(rows):
            return False
        self.cached_programs = kept
        self.updateTabCompletion()
        return True

    def renameProgramInCompletion(self, old_filename, new_filename):
        """改名时补全里的程序名跟着换（原文第 61 行，478 字节）。"""
        old_name = self._completionProgramNameFromFilename(old_filename)
        new_name = self._completionProgramNameFromFilename(new_filename)
        rows = list(getattr(self, "cached_programs", None) or [])
        changed = False
        for index, item in enumerate(rows):
            if str(item).upper() == old_name:
                rows[index] = new_name
                changed = True
        if changed:
            rows = sorted({str(item) for item in rows if str(item)})
        self.cached_programs = rows
        self.updateTabCompletion()
        return changed

    def updateTabCompletion(self):
        """把程序名交给编辑器刷新补全（原文 updateProgramList 走的是编辑器那一侧）。"""
        for page in self._iterEditorPages():
            refresh = getattr(page, "set_program_rows", None)
            if callable(refresh):
                try:
                    refresh(self.program_completion_rows())
                except Exception:
                    logger.warning("刷新补全程序名失败", exc_info=True)
        return True

    # ------------------------------------------------------------------ 标签文字
    def updateTabLabels(self):
        """ 动态更新标签文本 (处理同名文件前缀 + 未保存状态) （原文第 78 行，786 字节）。

        原文按 filename 重名与否决定要不要加 "[所在目录] " 前缀，改过的再缀 " *"。
        复刻的脏标记是 Document.title 里的前缀（● ），所以这里只补重名那一半，
        免得同一件事写两遍。
        """
        documents = list(getattr(self, "documents", []) or [])
        counts = {}
        for document in documents:
            key = str(getattr(document, "name", "") or "")
            counts[key] = counts.get(key, 0) + 1
        for index, document in enumerate(documents):
            if index >= self.tabs.count():
                break
            name = str(getattr(document, "name", "") or "")
            label = str(getattr(document, "title", name) or name)
            if counts.get(name, 0) > 1:
                # 复刻的 title 是「标记 + 文件名」，先把标记切出来再接上目录前缀
                marker = label[:-len(name)] if name and label.endswith(name) else ""
                parent = os.path.basename(os.path.dirname(str(getattr(document, "path", "") or "")))
                if parent:
                    label = marker + "[" + parent + "] " + name
            if self.tabs.tabText(index) != label:
                self.tabs.setTabText(index, label)
        return True

    def onTabMoved(self, src_index, dst_index):
        """ 处理标签拖拽移动 （原文第 125 行，214 字节）。

        原文只是把 tab_route_keys 里那两项换位；复刻除了文档列表，还要把
        QStackedWidget 里对应的页一起挪，否则「点标签看错页」。
        """
        if src_index == dst_index:
            return False
        documents = self.documents
        last = len(documents) - 1
        if not (0 <= src_index <= last and 0 <= dst_index <= last):
            return False
        document = documents.pop(src_index)
        documents.insert(dst_index, document)
        page = self.stack.widget(src_index + 1)
        if page is not None:
            self.stack.removeWidget(page)
            self.stack.insertWidget(dst_index + 1, page)
        self._refreshPageKeys()
        self.updateTabLabels()
        self._notifyTabsChanged()
        return True

    # ---------------------------------------------------------------- 查找页面
    @property
    def tab_route_keys(self):
        """每个标签的 route_key（原文是一份跟标签平行的列表，复刻从文档列表推）。

        原文这份列表被 addTab / pop / 换位直接改；复刻的文档列表是唯一真源，
        这里现算，省得两份会走岔。
        """
        return [str(self._routeKeyFor(document)) for document in self.documents]

    def _getCurrentTabIndex(self):
        """获取当前标签索引（原文第 133 行）：先问标签栏，问不出来再看缓存字段。"""
        index = None
        try:
            index = self.tabs.currentIndex()
        except Exception:
            index = None
        if isinstance(index, int):
            return index
        return int(getattr(self, "current_tab_index", -1))

    def _iterEditorPages(self):
        """从空状态页之后逐页交出编辑器（原文第 146 行，182 字节）。"""
        for index in range(1, self.stack.count()):
            page = self.stack.widget(index)
            if page is not None and hasattr(page, "editor"):
                yield page

    def _getPageByTabIndex(self, index):
        """根据标签索引获取页面（原文第 167 行）。

        原文这里是 `_getPageByViewKey(self.tab_route_keys[index])`——因为它那边
        普通标签的 view_key 就等于 route_key。复刻的 view_key 恒为空串（§53.6），
        按 view_key 查必然落空，所以这里直接按标签索引去 stack 里取第 index+1 页。
        """
        if not isinstance(index, int) or not (0 <= index < len(self.tab_route_keys)):
            return None
        page = self.stack.widget(index + 1)
        if page is None or page is getattr(self, "welcome", None):
            return None
        return page

    def activateRouteKey(self, route_key):
        """Activate the tab for the given route key.（原文第 214 行）"""
        index = self._getTabIndexByRouteKey(route_key)
        if index < 0:
            return False
        return self.activateTabByIndex(index)

    # ------------------------------------------------------------ 批量关闭标签
    def _closeTabsByIndexes(self, indexes):
        """按索引批量关闭标签，遇到取消则停止（原文第 222 行，126 字节）。"""
        ordered = sorted(set(indexes or []), reverse=True)
        closed = 0
        for index in ordered:
            if self.closeTab(index, False):
                closed += 1
            else:
                break
        return closed

    def closeOtherTabs(self, keep_index):
        """关闭除指定标签外的其他标签（原文第 233 行）。

        第 91 轮：索引改用原文 `tab_lifecycle.descending_tab_indexes` 算 ——
        从尾到头、跳过要留的那个，正好是原文这一处的写法。
        """
        if not isinstance(keep_index, int) or not (0 <= keep_index < self.tabs.count()):
            return 0
        return self._closeTabsByIndexes(
            tablifecycle.descending_tab_indexes(self.tabs.count(), keep_index))

    def closeAllTabs(self):
        """关闭所有标签（原文第 238 行）。"""
        return self._closeTabsByIndexes(
            tablifecycle.descending_tab_indexes(self.tabs.count(), None))

    def closeUploadedOrSavedTabs(self):
        """关闭已上传或已保存的安全标签（原文第 243 行，416 字节）。

        只留下「改过但没上传过」的标签，等于替人做一次收纳。
        """
        return self._closeTabsByIndexes(list(self._uploaded_or_saved_indexes()))

    def _uploaded_or_saved_indexes(self):
        """哪些标签关掉也不会丢东西：没改过，或者已经上传过（有远程基线）。"""
        indexes = []
        for index, document in enumerate(self.documents):
            program = getattr(document, "program_document", None)
            if not bool(getattr(document, "dirty", False)):
                indexes.append(index)
                continue
            if program is not None and hasattr(program, "hasRemoteBaseline"):
                if program.hasRemoteBaseline():
                    indexes.append(index)
        return indexes

    def closeTabsByPrefix(self, prefix):
        """ 根据 route_key 前缀批量关闭标签 （原文第 274 行，258 字节）。"""
        if not prefix:
            return 0
        indexes = [index for index, key in enumerate(self.tab_route_keys)
                   if str(key).startswith(str(prefix))]
        return self._closeTabsByIndexes(indexes)

    # ------------------------------------------------------------ 视图与动作状态
    def updateViewState(self):
        """ 更新视图状态 (是否有标签页) （原文第 284 行，196 字节）。"""
        self._update_tab_visibility()
        return self.tabs.count() > 0

    def setSplitActionEnabledProvider(self, provider):
        """设置拆分动作可用性判断函数。（原文第 292 行）"""
        self.splitActionEnabledProvider = provider

    def setSplitViewActionEnabledProvider(self, provider):
        """设置当前程序双视图动作可用性判断函数。（原文第 296 行）"""
        self.splitViewActionEnabledProvider = provider

    def setMoveActionEnabledProvider(self, provider):
        """设置跨面板移动动作可用性判断函数。（原文第 300 行）"""
        self.moveActionEnabledProvider = provider

    def _canSplitRouteKey(self, route_key):
        """判断指定 route_key 是否允许拆分。（原文第 304 行，204 字节）"""
        provider = getattr(self, "splitActionEnabledProvider", None)
        if callable(provider):
            return bool(provider(route_key))
        return bool(self.can_split_from_route_key(route_key))

    def _canSplitViewRouteKey(self, route_key):
        """判断指定 route_key 是否允许创建同程序第二视图。（原文第 318 行）"""
        provider = getattr(self, "splitViewActionEnabledProvider", None)
        if callable(provider):
            return bool(provider(route_key))
        return bool(self.can_split_current_file_view(route_key))

    def _canMoveRouteKey(self, route_key):
        """判断指定 route_key 是否允许移动到另一面板。（原文第 332 行）"""
        provider = getattr(self, "moveActionEnabledProvider", None)
        if callable(provider):
            return bool(provider(route_key))
        return bool(self.can_move_to_other_pane(route_key))

    # ------------------------------------------------------------------ 简单查询
    def getTabCount(self):
        """获取当前面板标签数量。（原文第 346 行）"""
        return self.tabs.count()

    def hasRouteKey(self, route_key):
        """判断 route_key 是否在当前面板打开。（原文第 350 行）"""
        return self.has_route_key(route_key)

    def hasViewKey(self, view_key):
        """判断 view_key 是否在当前面板打开。（原文第 354 行）"""
        if not view_key:
            return False
        return self._getPageByViewKey(view_key) is not None

    def getCurrentViewKey(self):
        """获取当前标签 view_key。（原文第 358 行）"""
        page = self.getCurrentPage()
        if page is None:
            return ""
        return str(getattr(page, "view_key", "") or "")

    def getCurrentRouteKey(self):
        """获取当前标签 route_key。（原文第 365 行）"""
        page = self.getCurrentPage()
        if page is None:
            return ""
        return str(getattr(page, "route_key", "") or "")

    def getCurrentEditor(self):
        """获取当前活动标签中的编辑器实例。（原文第 374 行）"""
        page = self.getCurrentPage()
        if page is not None and hasattr(page, "editor"):
            return page.editor
        return None

    def _getTabIcon(self, file_type):
        """根据文件类型获取标签图标。（原文第 381 行）

        原文本地文件给 FOLDER、机器人文件给 ROBOT 图标；复刻的标签栏是纯文字，
        跟 reference 里那几张原图一致，所以这里不给图标（调用方拿到 None）。
        """
        return None

    # ------------------------------------------------------------ 页面信号与通知
    def _connectPageSignals(self, page):
        """为页面重建与当前 manager 的信号连接。（原文第 385 行，518 字节）"""
        if page is None:
            return False
        if getattr(page, "_tabs_mixin_connected", False):
            return False
        route_key = str(getattr(page, "route_key", "") or "")

        def forward(signal_name, emitter_name, arg_count):
            signal = getattr(page, signal_name, None)
            emitter = getattr(self, emitter_name, None)
            if signal is None or emitter is None:
                return
            try:
                signal.disconnect()
            except Exception:
                pass
            if arg_count == 2:
                signal.connect(lambda f, c: emitter.emit(route_key))
            else:
                signal.connect(lambda f: emitter.emit(route_key))

        forward("saveRequested", "saveFileRequested", 1)
        forward("refreshRequested", "refreshFileRequested", 1)
        forward("uploadRequested", "uploadFileRequested", 2)
        forward("compareRequested", "compareFileRequested", 1)
        document = page.document() if hasattr(page, "document") else None
        if document is not None and hasattr(document, "modificationChanged"):
            document.modificationChanged.connect(lambda _flag: self.updateTabLabels())
        page._tabs_mixin_connected = True
        return True

    def _notifyTabsChanged(self):
        """统一触发标签结构变更后的刷新。（原文第 399 行，120 字节）"""
        self.updateTabLabels()
        self.updateViewState()
        signal = getattr(self, "tabsChanged", None)
        if signal is not None:
            signal.emit()
        return True

    def attachPage(self, page, set_current=True):
        """将已有页面附加到当前面板。（原文第 405 行，538 字节）

        复刻里「新建一页」只有一条路（open_document 同时建文档、标签、页），
        所以 attachPage 走的是把已经存在的页挪进本面板那条（attach_page）。
        """
        if page is None:
            return -1
        attach = getattr(self, "attach_page", None)
        if callable(attach):
            attach(page, set_current=set_current)
        self._connectPageSignals(page)
        self._refreshPageKeys()
        index = self.stack.indexOf(page) - 1
        self._notifyTabsChanged()
        return index

    def detachPage(self, route_key):
        """从当前面板无损卸下页面，不做确认和缓存清理。（原文第 427 行，592 字节）"""
        detach = getattr(self, "detach_page", None)
        if not callable(detach):
            return None
        page = detach(route_key)
        self._notifyTabsChanged()
        return page

    # ------------------------------------------------------------------- 打开文件
    def openFile(self, filename, content, force_update=False, is_system=False,
                 file_type=FILE_TYPE_LOCAL, unique_id=None, device_label=None):
        """ \n        打开文件：如果已存在则切换，否则新建 \n        unique_id: 唯一标识符 (full_path 或 ip/filename)\n        （原文第 453 行，1274 字节）

        原文按 route_key 找已有标签、用 EditorPage 造新页；复刻的页就是 CodeEditor，
        新页由 open_document 一起建出来，这里只负责凑出那条 Document。
        """
        name = str(filename or "").strip()
        if not name:
            return -1
        route_key = str(unique_id or name)
        index = self._getTabIndexByRouteKey(route_key)
        if 0 <= index < len(self.documents):
            page = self.stack.widget(index + 1)
            if force_update and page is not None and hasattr(page, "setPlainText"):
                page.setPlainText(lsfile.to_display(content))
            self.activateTabByIndex(index)
            return index
        if file_type == FILE_TYPE_REMOTE:
            group = "机器人：" + (str(device_label or "").strip() or "机器人")
        else:
            group = "本地"
        document = lsfile.Document(name, lsfile.to_display(content), group=group,
                                   path=(str(unique_id) if unique_id else None))
        if is_system:
            # 原文给系统文件上只读（setReadOnly(True)），复刻跟着关掉写入
            document.read_only = True
        self.open_document(document)
        index = self._getTabIndexByRouteKey(self._route_key(document))
        if index < 0:
            index = len(self.documents) - 1
        self._notifyTabsChanged()
        return index

    def renameFile(self, old_route_key, new_route_key, new_filename, new_content=None):
        """ 重命名已打开的文件 （原文第 527 行，1108 字节）"""
        index = self._getTabIndexByRouteKey(old_route_key)
        if not (0 <= index < len(self.documents)):
            return False
        document = self.documents[index]
        document.name = str(new_filename or document.name)
        if new_route_key and getattr(document, "path", None):
            document.path = str(new_route_key)
        program = getattr(document, "program_document", None)
        if program is not None:
            program.rename(str(new_route_key or ""), document.name, new_content)
        if new_content is not None:
            page = self.stack.widget(index + 1)
            if page is not None and hasattr(page, "setPlainText"):
                page.setPlainText(lsfile.to_display(new_content))
        self._refreshPageKeys()
        self.updateTabLabels()
        self._notifyTabsChanged()
        return True

    # ------------------------------------------------------------ 内容与修改状态
    def getOpenedFiles(self):
        """ 获取所有已打开的文件路由键列表 （原文第 582 行）"""
        return [str(getattr(page, "route_key", "") or "") for page in self._iterEditorPages()]

    def getFileContent(self, route_key):
        """ 获取指定文件的当前编辑器内容 （原文第 589 行）"""
        for page in self._iterEditorPages():
            if str(getattr(page, "route_key", "") or "") == str(route_key):
                editor = getattr(page, "editor", page)
                if hasattr(editor, "toPlainText"):
                    return editor.toPlainText()
        return None

    def getFileContentForSave(self, route_key):
        """ 获取用于保存/上传的文件内容 （原文第 596 行，540 字节）

        原文先让共享文档 updateFromView，再按「语法行号是否隐藏」决定走
        saveContent 还是 LSParser.format(parse(...))；复刻对应 lsfile.to_save/to_display。
        """
        index = self._getTabIndexByRouteKey(route_key)
        if not (0 <= index < len(self.documents)):
            return None
        page = self.stack.widget(index + 1)
        if page is None or not hasattr(page, "toPlainText"):
            return None
        text = page.toPlainText()
        document = self.documents[index]
        program = getattr(document, "program_document", None)
        if program is not None:
            try:
                program.updateFromView(text, str(getattr(page, "view_key", "") or ""))
            except Exception:
                logger.warning("把编辑器内容写回共享文档失败", exc_info=True)
            if hasattr(program, "saveContent"):
                if getattr(page, "is_ls_syntax_hidden", False):
                    return lsfile.to_save(lsfile.to_display(text))
                return program.saveContent()
        return lsfile.to_save(text)

    def isFileModified(self, route_key):
        """ 检查指定文件是否已修改 （原文第 611 行）"""
        index = self._getTabIndexByRouteKey(route_key)
        if not (0 <= index < len(self.documents)):
            return False
        return bool(getattr(self.documents[index], "dirty", False))

    def resetFileModifiedState(self, route_key):
        """ 重置指定文件的修改状态 （原文第 618 行）"""
        index = self._getTabIndexByRouteKey(route_key)
        if not (0 <= index < len(self.documents)):
            return False
        document = self.documents[index]
        document.mark_saved()
        page = self.stack.widget(index + 1)
        if page is not None and hasattr(page, "document") and page.document() is not None:
            page.document().setModified(False)
        self.updateTabLabels()
        return True

    def markUploadSuccess(self, route_key, upload_content, editor_content_at_request):
        """以实际上传内容推进共享文档的远程基线。（原文第 625 行，152 字节）"""
        index = self._getTabIndexByRouteKey(route_key)
        if not (0 <= index < len(self.documents)):
            return False
        program = getattr(self.documents[index], "program_document", None)
        if program is None or not hasattr(program, "markUploadSuccess"):
            return False
        changed = program.markUploadSuccess(upload_content, editor_content_at_request)
        self.updateTabLabels()
        return bool(changed)

    def markLocalCopySaved(self, route_key):
        """本地副本存好之后清掉共享文档的脏标记（原文第 634 行，172 字节）。"""
        index = self._getTabIndexByRouteKey(route_key)
        if not (0 <= index < len(self.documents)):
            return False
        program = getattr(self.documents[index], "program_document", None)
        if program is None or not hasattr(program, "markLocalCopySaved"):
            return False
        program.markLocalCopySaved()
        self.updateTabLabels()
        return True

    # ------------------------------------------------------------------ 程序列表
    def updateEditorsProgramList(self, programs, pc_programs, macros):
        """ 更新所有编辑器的程序列表 \n            programs: TP 程序列表\n            pc_programs: KAREL 程序列表\n            macros: 宏指令列表\n        （原文第 642 行，472 字节）
        """
        self.cached_programs = list(programs or [])
        self.cached_pc_programs = list(pc_programs or [])
        self.cached_macros = list(macros or [])
        try:
            self.update_program_list(self.cached_programs, self.cached_pc_programs,
                                     self.cached_macros)
        except Exception:
            logger.error("更新编辑器程序列表失败: ", exc_info=True)
        return True

    def onTabChanged(self, index):
        """ 标签切换回调 （原文第 669 行，436 字节）"""
        if index < 0:
            return False
        return self._on_tab_changed(index)

    # -------------------------------------------------------------------- 关闭
    def _recoveryPathText(self, route_key):
        """上传失败警告里「路径为：」后面那两行（原文 `tab_lifecycle.recovery_path_texts`）。

        原文这一段只在远程视图上才有路径可算：本地文件没有缓存也没有历史备份，
        `recovery_path_texts` 会回 None，这里就补一句「（本地文件没有缓存备份）」，
        免得警告框最后一行停在冒号上。
        """
        try:
            parsed = tablifecycle.parse_remote_route(route_key)
            if parsed is None:
                return "（本地文件没有缓存备份）"
            texts = tablifecycle.recovery_path_texts(
                route_key, None, parsed[1],
                apppaths.device_cache_path, apppaths.device_history_dir)
        except Exception as error:                       # 路径算不出来也不能挡住关标签
            logger.warning("[TabClose] 算缓存/历史路径失败: %s", error)
            return ""
        if not texts:
            return ""
        logger.warning("[TabClose] 关闭前留档: cache=%s history=%s", texts[0], texts[1])
        return texts[0] + "\n" + texts[1]

    def closeTab(self, index, confirmed=False):
        """ 关闭标签 （原文第 697 行，2472 字节）

        原文这一段最长的分支是「上次上传失败了还想关」的严重警告框。
        复刻把普通路径（未保存确认 + 摘页 + 清缓存）留给 close_tab，
        这里补上原文那段只有在 upload_failed 时才会出现的警告。
        """
        count = self.tabs.count()
        if not isinstance(index, int) or not (0 <= index < count):
            logger.warning("[TabClose] 非法索引，取消关闭: index=%s, tab_count=%s", index, count)
            return False
        page = self._getPageByTabIndex(index) if index < len(self.tab_route_keys) else None
        if page is None:
            page = self.stack.widget(index + 1)
        program = None
        if 0 <= index < len(self.documents):
            program = getattr(self.documents[index], "program_document", None)
        failed = bool(getattr(program, "upload_failed", False)) if program is not None else False
        if failed and not confirmed:
            name = str(getattr(self.documents[index], "name", "") or "")
            route_key = str(getattr(page, "route_key", "") or "")
            detail = UPLOAD_LOST_HEAD + name + UPLOAD_LOST_BODY
            detail += self._recoveryPathText(route_key)
            box = QMessageBox(QMessageBox.Critical, UPLOAD_LOST_TITLE, detail,
                              parent=self.window() if hasattr(self, "window") else None)
            force = box.addButton(UPLOAD_LOST_FORCE, QMessageBox.DestructiveRole)
            box.addButton(UPLOAD_LOST_CANCEL, QMessageBox.RejectRole)
            box.exec_()
            if box.clickedButton() is not force:
                route_key = str(getattr(page, "route_key", "") or "")
                logger.warning("[TabClose] 用户取消危险标签关闭: route_key=%s", route_key)
                return False
            confirmed = True
        return self.close_tab(index, confirm=not confirmed)
