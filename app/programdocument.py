# -*- coding: utf-8 -*-
"""程序文档：一个程序的共享文件级状态（原文 ui/components/editor/program_document.py）。

原文一个程序只建一份 ProgramDocument，同一个文件开在多个编辑视图里（另一块面板、
对比窗口的一侧）都指向它；正文、修改标记、上传状态、黄绿足迹全放在这儿，视图只管显示。

术语按原文自己的叫法：S 是这次打开时的起点，B 是最近确认的机器人版本，U 是这一次
实际传上去的正文。方法名、信号名、属性名都跟原文一致；正文怎么切出来、怎么带行号
写回去交给 lsfile.to_display / lsfile.to_save（原文是 LSParser.parse 的 clean_content
与 LSParser.format），比谁都用 progdiff.canonicalize_ls 与
progdiff.compute_line_change_states。
"""
from datetime import datetime, timezone

from PyQt5.QtCore import QObject, pyqtSignal

import lsfile
from progdiff import (STATE_MODIFIED, STATE_MODIFIED_DELETED, STATE_UPLOADED,
                      STATE_UPLOADED_DELETED, canonicalize_ls,
                      compute_line_change_states)

REMOTE_FILE_TYPE = "REMOTE"

# 已确认（绿）与待确认（黄）四种状态：原文 _prepareConfirmedLineHints 的常量池里
# 就是这四个字符串，跟 progdiff 里那四个一样。
CONFIRMED_STATES = (STATE_UPLOADED, STATE_UPLOADED_DELETED)
PENDING_STATES = (STATE_MODIFIED, STATE_MODIFIED_DELETED)


def _clean_text(raw):
    """正文 -> 去行号、去行尾分号的干净内容（原文 LSParser.parse(...).clean_content）。"""
    return lsfile.to_display(raw)


def _format_text(clean):
    """干净内容 -> 带行号的正文（原文 LSParser.format）。"""
    return lsfile.to_save(clean)


class ProgramDocument(QObject):
    """Shared file-level state for one program across one or more editor views."""

    contentChanged = pyqtSignal(str)
    modifiedChanged = pyqtSignal(bool)
    uploadFailedChanged = pyqtSignal(bool)
    uploadErrorChanged = pyqtSignal(object)
    readOnlyChanged = pyqtSignal(bool)
    syntaxModeChanged = pyqtSignal(bool)
    metadataChanged = pyqtSignal()
    remoteBaselineChanged = pyqtSignal()
    lineChangeStatesChanged = pyqtSignal()

    def __init__(self, route_key, filename, content, file_type=REMOTE_FILE_TYPE,
                 unique_id=None, is_system=False, parent=None):
        """ 建一份文档（原文第 22 行）。

        同一条路由 route_key 只建一次，脏了以后所有视图看到的都是这一份。
        """
        super(ProgramDocument, self).__init__(parent)
        self.route_key = route_key
        self.filename = filename
        self.file_type = file_type or REMOTE_FILE_TYPE
        self.unique_id = unique_id
        self.is_system = bool(is_system)
        self.read_only = False
        self.upload_failed = False
        self.upload_error = None
        # 原文 ProgramDocument.__init__ 的 is_ls_syntax_hidden 参数（第 149 轮照原文
        # 起手那一态改成 True）：编辑器一打开看到的是纯文本，页面工具栏上那个「语法」
        # 按钮的提示写着「显示 LS 语法 (行号和分号)」，点一下才把行号和行尾分号显出来。
        self.is_ls_syntax_hidden = True
        self._views = []

        normalized_content = self._normalize(content)
        self.clean_content = _clean_text(normalized_content)
        self.original_clean_content = self.clean_content
        self.modified = False

        # S：这次打开时的起点；B：最近确认的机器人版本。刚打开时两者相同。
        self.session_origin_raw = self.clean_content
        self.session_origin_canonical = canonicalize_ls(self.session_origin_raw)
        self.session_origin_updated_at = datetime.now(timezone.utc)
        self.remote_baseline_raw = self.session_origin_raw
        self.remote_baseline_canonical = self.session_origin_canonical
        self.canonical_hash = self.session_origin_canonical.canonical_hash
        self.remote_baseline_hash = self.canonical_hash
        self.remote_baseline_updated_at = self.session_origin_updated_at
        self.line_change_states = {}

        # 黄（还没传）与绿（传上去了）两套足迹，空行 / 碰过的行 / 删掉的位置各一份；
        # 带 _baseline_ 前缀的那三份是「对着 B 就已经是绿的」那批（原文第 60-67 行）。
        self._pending_blank_line_hints = set()
        self._pending_touched_line_hints = set()
        self._pending_deleted_line_hints = set()
        self._confirmed_blank_line_hints = set()
        self._confirmed_touched_line_hints = set()
        self._confirmed_deleted_line_hints = set()
        self._baseline_confirmed_blank_line_hints = set()
        self._baseline_confirmed_touched_line_hints = set()
        self._baseline_confirmed_deleted_line_hints = set()

    # ------------------------------------------------------------------ 换行符
    @staticmethod
    def _normalize(content):
        """ 统一换行（原文第 68 行）：None 当空串，CRLF 与 CR 都变成 LF。"""
        if content is None:
            return ""
        return content.replace("\r\n", "\n").replace("\r", "\n")

    # ------------------------------------------------------------------ 视图
    def registerView(self, view):
        """ 一个编辑视图挂上来（原文第 72 行）；重复挂不会多算一次。"""
        if view is not None and view not in self._views:
            self._views.append(view)

    def unregisterView(self, view):
        """ 视图走了（原文第 76 行），最后一个走了文档也不自动销毁。"""
        if view is not None and view in self._views:
            self._views.remove(view)

    def viewCount(self):
        return len(self._views)

    def views(self):
        return list(self._views)

    # ------------------------------------------------------------------ 正文
    def displayContent(self):
        """ 编辑器里该显示的样子（原文第 86 行）。

        勾了「隐藏 LS 语法」就直接给干净内容，否则给带行号那份。
        """
        if self.is_ls_syntax_hidden:
            return self.clean_content
        return _format_text(self.clean_content)

    def saveContent(self):
        """ 存盘 / 上传用的正文（原文第 91 行）：带行号的写法。"""
        return _format_text(self.clean_content)

    def _cleanFromDisplayText(self, text):
        """ 编辑器里的文本 -> 干净内容（原文第 94 行）。"""
        normalized = self._normalize(text)
        if self.is_ls_syntax_hidden:
            return normalized
        return _clean_text(normalized)

    def updateFromView(self, text, source_view_key, change_line_hint=None,
                       change_column_hint=None, *, preserve_touched_hints=True):
        """ 某个视图改了正文（原文第 100 行）。

        跟现在这份一样就直接返回，什么都不发；不一样就挪足迹、重算修改标记与黄绿、
        再把要重画的那几个标记行号还给调用方。source_view_key 是哪个视图改的
        （原文只把它传下去，不参与判断）；preserve_touched_hints 是原文的关键字参数，
        置 False 就把「碰过的行」那套绿足迹清掉。
        """
        del source_view_key                        # 原文只往下传，不参与判断
        clean_content = self._cleanFromDisplayText(text)
        if clean_content == self.clean_content:
            return set()
        new_touched_hints = self._updatePendingLineHints(
            self.clean_content, clean_content, change_line_hint, change_column_hint)
        self.clean_content = clean_content
        self._setModified(clean_content != self.original_clean_content)
        self._recomputeLineChangeStates(change_line_hint, preserve_touched_hints)
        self.contentChanged.emit(self.displayContent())
        return new_touched_hints

    # ------------------------------------------------------------------ 足迹平移
    def _updatePendingLineHints(self, previous_content, current_content,
                                change_line_hint=None, change_column_hint=None):
        """ 随换行插入/删除平移实际空行和被拆分原行的位置（原文第 126 行）。

        这次改的是第几行（change_line_hint），它被删了几行（removed_count），
        三套足迹就要跟着挪；删完之后落在删除段里的位置一律收到 hint 上。
        """
        del change_column_hint                      # 原文只在拆分原行时读它
        previous_lines = self._normalize(previous_content).split("\n")
        current_lines = self._normalize(current_content).split("\n")
        removed_count = len(previous_lines) - len(current_lines)
        hint = int(change_line_hint or 0)
        new_touched_hints = set()

        if hint and hint <= len(current_lines):
            self._pending_touched_line_hints.add(hint)
            new_touched_hints.add(hint)
            if not current_lines[hint - 1].strip():
                self._pending_blank_line_hints.add(hint)

        if removed_count <= 0:
            return new_touched_hints

        def shift_after_deletion(indices):
            shifted = set()
            for index in sorted(indices):
                if index > hint + removed_count:
                    shifted.add(index - removed_count)
                elif index >= hint:
                    shifted.add(hint)
                else:
                    shifted.add(index)
            return shifted

        self._pending_blank_line_hints = shift_after_deletion(
            self._pending_blank_line_hints)
        self._pending_touched_line_hints = shift_after_deletion(
            self._pending_touched_line_hints)
        self._pending_deleted_line_hints = shift_after_deletion(
            self._pending_deleted_line_hints)
        self._confirmed_blank_line_hints = shift_after_deletion(
            self._confirmed_blank_line_hints)
        self._confirmed_touched_line_hints = shift_after_deletion(
            self._confirmed_touched_line_hints)
        self._confirmed_deleted_line_hints = shift_after_deletion(
            self._confirmed_deleted_line_hints)
        self._pending_deleted_line_hints.add(hint)
        new_touched_hints.add(hint)
        return new_touched_hints

    # ------------------------------------------------------------------ 换成新正文
    def replaceContent(self, content, source_view_key=None, mark_clean=False):
        """ 整份换掉（原文第 227 行）：下拉、重新获取、回退都用它。"""
        clean_content = self._cleanFromDisplayText(content)
        self.clean_content = clean_content
        if mark_clean:
            self.original_clean_content = clean_content
        self._setModified(clean_content != self.original_clean_content)
        self._recomputeLineChangeStates()
        self.contentChanged.emit(self.displayContent())

    def markCleanFromView(self, text):
        """ 视图这一份存成了本地文件（原文第 245 行）：改过的内容变成新起点。"""
        self.clean_content = self._cleanFromDisplayText(text)
        self.original_clean_content = self.clean_content
        self._setModified(False)
        if self.file_type == REMOTE_FILE_TYPE:
            self._prepareConfirmedLineHints(self.clean_content)
            self.remote_baseline_raw = self._normalize(text)
            self.remote_baseline_canonical = canonicalize_ls(self.clean_content)
            self.canonical_hash = self.remote_baseline_canonical.canonical_hash
            self.remote_baseline_hash = self.canonical_hash
        self._recomputeLineChangeStates()
        self.contentChanged.emit(self.displayContent())

    def markLocalCopySaved(self):
        """ 远程程序另存为本地文件时保持上传状态和修改标记不变（原文第 258 行）。

        原文这个函数体只有一句 ``return False``（4 字节），说明作者把这件事留了个
        空壳：另存为不动上传状态、也不动修改标记。复刻照做。
        """
        return False

    # ------------------------------------------------------------------ 基线
    def setRemoteBaseline(self, content, update_session=False):
        """ 设置最近确认版本；普通远程读取不会自动推进此基线（原文第 262 行）。

        B 的正文按原样留着（remote_baseline_raw，出错时要给用户看机器人那份），
        但拿来比对的规范化结果一律用「切干净以后」的正文，这样才算得出「没改」。
        """
        normalized = self._normalize(content)
        clean = _clean_text(normalized)
        canonical = canonicalize_ls(clean)
        self.remote_baseline_raw = normalized
        self.remote_baseline_canonical = canonical
        self.remote_baseline_hash = canonical.canonical_hash
        # canonical_hash 永远是「当前正文」的哈希，别拿 B 的顶上去，否则「跟 B 一样吗」
        # 这一问会骗人（上传中途又动了编辑器时就出错）。
        self.canonical_hash = canonicalize_ls(self.clean_content).canonical_hash
        self.remote_baseline_updated_at = datetime.now(timezone.utc)
        if update_session:
            self.session_origin_raw = clean
            self.session_origin_canonical = canonical
            self.session_origin_updated_at = self.remote_baseline_updated_at
        # 换了基线：已经翻绿的改为「基线之上的绿」，黄的全清（原文的三份 _baseline_confirmed_*）
        self._baseline_confirmed_blank_line_hints = set(self._confirmed_blank_line_hints)
        self._baseline_confirmed_touched_line_hints = set(
            self._confirmed_touched_line_hints)
        self._baseline_confirmed_deleted_line_hints = set(
            self._confirmed_deleted_line_hints)
        for hints in (self._pending_blank_line_hints,
                      self._pending_touched_line_hints,
                      self._pending_deleted_line_hints,
                      self._confirmed_blank_line_hints,
                      self._confirmed_touched_line_hints,
                      self._confirmed_deleted_line_hints):
            hints.clear()
        self._recomputeLineChangeStates()
        self.remoteBaselineChanged.emit()

    def acceptRemoteRefresh(self, content, source_view_key=None):
        """ 用户明确刷新并接受机器人版本，同时推进 S 和 B（原文第 289 行）。"""
        normalized = self._normalize(content)
        self.clean_content = _clean_text(normalized)
        self.original_clean_content = self.clean_content
        self._setModified(False)
        self.setRemoteBaseline(normalized, update_session=True)
        self.contentChanged.emit(self.displayContent())

    def markUploadSuccess(self, upload_content, editor_content_at_request=None):
        """ 上传成功后以实际 U 建立 B，但不推进会话起点 S（原文第 301 行）。

        editor_content_at_request 是按下上传那一刻编辑器里的文本：传完之后编辑器
        还是那一份就把修改标记清掉，中间又敲了新东西就留着。
        """
        normalized = self._normalize(upload_content)
        submitted_editor_content = self._normalize(editor_content_at_request)
        self._prepareConfirmedLineHints(
            self._cleanFromDisplayText(submitted_editor_content) or self.clean_content)
        # 原文拿「当前正文」跟「本地保存过的那份」比，不跟按下上传那一刻比
        self._setModified(self.clean_content != self.original_clean_content)
        self.setRemoteBaseline(normalized, update_session=False)
        self.setUploadFailed(False)

    def hasRemoteBaseline(self):
        """ 这份文档的 B 是不是真从机器人上读到过（原文第 318 行）。"""
        if self.file_type != REMOTE_FILE_TYPE:
            return False
        return bool(self.remote_baseline_canonical or self.remote_baseline_raw)

    def currentCanonical(self):
        """ 当前正文的规范化结果（原文第 325 行），比谁都用它，不再现算。"""
        return canonicalize_ls(self.clean_content)

    # ------------------------------------------------------------------ 黄绿足迹
    def _prepareConfirmedLineHints(self, confirmed_content):
        """ 上传或保存成功前，将仍有效的黄色足迹原位转换为绿色足迹（原文第 328 行）。

        已经算进去的（_baseline_confirmed_*）先并进来，再拿这次确认的正文跟 S 比一遍：
        还是黄的行原位翻绿，黄的空行翻成绿空行，删掉的位置各归各的那一套。
        """
        states = compute_line_change_states(
            self.session_origin_raw, confirmed_content or "", confirmed_content or "")
        confirmed_blank = set(self._confirmed_blank_line_hints)
        confirmed_touched = set(self._confirmed_touched_line_hints)
        confirmed_deleted = set(self._confirmed_deleted_line_hints)
        confirmed_blank |= self._baseline_confirmed_blank_line_hints
        confirmed_touched |= self._baseline_confirmed_touched_line_hints
        confirmed_deleted |= self._baseline_confirmed_deleted_line_hints
        # 「仍有效」= 这个行号在新正文里还在（原文把越界的那些直接丢掉）
        line_count = len(self._normalize(confirmed_content).split("\n"))
        for pending, target in (
                (self._pending_blank_line_hints, confirmed_blank),
                (self._pending_touched_line_hints, confirmed_touched),
                (self._pending_deleted_line_hints, confirmed_deleted)):
            for index in pending:
                if 1 <= index <= line_count:
                    target.add(index)
        for index, state in states.items():
            if state == STATE_UPLOADED:
                confirmed_blank.add(index)
                confirmed_touched.add(index)
            elif state == STATE_UPLOADED_DELETED:
                confirmed_deleted.add(index)
        # 翻成绿的那些不用再挂黄
        self._pending_blank_line_hints.difference_update(confirmed_blank)
        self._pending_touched_line_hints.difference_update(confirmed_touched)
        self._pending_deleted_line_hints.difference_update(confirmed_deleted)
        self._confirmed_blank_line_hints = confirmed_blank
        self._confirmed_touched_line_hints = confirmed_touched
        self._confirmed_deleted_line_hints = confirmed_deleted
        self._baseline_confirmed_blank_line_hints = set(
            index for index in confirmed_blank
            if index in self._baseline_confirmed_blank_line_hints)
        self._baseline_confirmed_touched_line_hints = set(
            index for index in confirmed_touched
            if index in self._baseline_confirmed_touched_line_hints)
        self._baseline_confirmed_deleted_line_hints = set(
            index for index in confirmed_deleted
            if index in self._baseline_confirmed_deleted_line_hints)

    def _recomputeLineChangeStates(self, change_line_hint=None,
                                   preserve_touched_hints=True):
        """ 重算行号旁的黄绿（原文第 408 行）：先跟 B 比，再拿绿的那几套盖一下。"""
        current = self.currentCanonical()
        self.canonical_hash = current.canonical_hash
        current_matches_baseline = self.canonical_hash == self.remote_baseline_hash
        states = compute_line_change_states(
            self.session_origin_raw,
            "" if current_matches_baseline else self.remote_baseline_raw,
            self.clean_content, change_line_hint)
        if not preserve_touched_hints:
            self._pending_touched_line_hints = set()
            self._confirmed_touched_line_hints = set()
        confirmed_blank = set(self._confirmed_blank_line_hints) | \
            self._baseline_confirmed_blank_line_hints
        confirmed_deleted = set(self._confirmed_deleted_line_hints) | \
            self._baseline_confirmed_deleted_line_hints
        for index in confirmed_blank:
            if index in states:
                states[index] = STATE_UPLOADED
        for index in confirmed_deleted:
            if index in states:
                states[index] = STATE_UPLOADED_DELETED
        for index in self._pending_blank_line_hints:
            if index in states:
                states[index] = STATE_MODIFIED
        for index in self._pending_deleted_line_hints:
            if index in states:
                states[index] = STATE_MODIFIED_DELETED
        if states == self.line_change_states:
            return
        self.line_change_states = states
        self.lineChangeStatesChanged.emit()

    # ------------------------------------------------------------------ 上传状态
    def setUploadFailed(self, failed):
        """ 这一次上传失败了没有（原文第 530 行）；没变就不发信号。"""
        failed = bool(failed)
        if failed == self.upload_failed:
            return
        self.upload_failed = failed
        self.uploadFailedChanged.emit(self.upload_failed)

    def setUploadError(self, error_info):
        """ 保存最近一次上传错误信息（原文第 538 行），清掉的时候也走这里。"""
        text = u"" if error_info is None else u"%s" % (error_info,)
        if text == self.upload_error:
            return
        self.upload_error = text
        self.uploadErrorChanged.emit(self.upload_error)

    def clearUploadError(self):
        """ 把上一次的失败原因清空（原文第 547 行）。"""
        if not self.upload_error:
            return
        self.upload_error = u""
        self.uploadErrorChanged.emit(self.upload_error)

    # ------------------------------------------------------------------ 只读 / 语法 / 改名
    def setReadOnly(self, read_only):
        """ 这份文档准不准改（原文第 555 行）；改了要发 readOnlyChanged 和 metadataChanged。"""
        read_only = bool(read_only)
        if read_only == self.read_only:
            return
        self.read_only = read_only
        self.readOnlyChanged.emit(self.read_only)
        self.metadataChanged.emit()

    def setSyntaxHidden(self, hidden, source_view_key=None):
        """ 隐藏 LS 语法（原文第 564 行）：显示形式变了，正文没变。"""
        del source_view_key
        hidden = bool(hidden)
        if hidden == self.is_ls_syntax_hidden:
            return
        self.is_ls_syntax_hidden = hidden
        self.syntaxModeChanged.emit(self.is_ls_syntax_hidden)
        self.contentChanged.emit(self.displayContent())

    def rename(self, new_route_key, new_filename, new_content=None):
        """ 改名 / 改路由（原文第 573 行），正文和修改标记都不动。

        原文按 文件类型 + 文件名 重新算一遍 unique_id（常量池里有 'REMOTE' / 'LOCAL'
        与 os.path.dirname/join），再发 metadataChanged；给了新正文就顺手换掉。
        unique_id 的具体拼法是推断（原文只留了这几个名字），这里用「类型/文件名」。
        """
        self.route_key = new_route_key
        self.filename = new_filename
        prefix = self.file_type if self.file_type == REMOTE_FILE_TYPE else "LOCAL"
        self.unique_id = "%s/%s" % (prefix, new_filename)
        self.metadataChanged.emit()
        if new_content is not None:
            self.replaceContent(new_content)

    def _setModified(self, modified):
        """ 改过的标记（原文第 589 行）。"""
        modified = bool(modified)
        if modified == self.modified:
            return
        self.modified = modified
        self.modifiedChanged.emit(self.modified)
