# -*- coding: utf-8 -*-
"""「查找调用位置」的流程：原文 app/ui/main_window_parts/mainwindow_program_calls.py。

原文那一个模块只有一件事：把**程序右键菜单 / 结果区 / 编辑器导航**三块接起来。它的
`ProgramCallsMixin` 八个方法（第 96 轮从 .pyc 里读出来的，模块 14,850 字节 / 16 个代码对象）：

    _initProgramCalls               第 13 行   把两个计数先摆好，再连上写入/同步两个钩子
    findProgramCallers              第 20 行   主流程：先查设备、再查项目、再查忙不忙，然后开扫
    _refreshProgramCallers          第 85 行   面板上那个刷新按钮：拿上次的 route 再跑一遍
    _onProgramCallSyncStarted       第 90 行   同步开始时把结果区标成「快照已失效」
    _onProgramCallSyncFinished      第 98 行   同步结束：好了就「程序已重新同步」，没好就「同步未完成」
    _watchProgramCallWrite         第 106 行   一个会改机器人程序的活儿开工了 → 之后再查就过期了
    _invalidateLocalProgramCalls   第 128 行   本地那个项目被关掉了 → 结果也跟着作废
    _openProgramCallResult         第 133 行   双击一条结果：先核对现在这一页，再跳行

这里放的是这八个方法里**不碰窗口**的那部分：几组原话、四条「先别查」的门、以及扫一遍
时用的那个 worker 对象。窗口方法本身在 app/mainwindow.py 里，名字一个不改。

原文的 worker 是 app/core/workers/program_call_search_worker.py 里的
ProgramCallSearchWorker（QThread，边扫边发进度）。复刻不联网、手上没有机器人，所以
`CallScanWorker` 是**同一条信号的做法，但同步跑完**：函数名与信号名照抄，线程省掉。
"""

import os

from PyQt5.QtCore import QObject, pyqtSignal

import programcalls

# ---------------------------------------------------------------- 原文的几组原话
# findProgramCallers 里两个 InfoBar 的标题与正文（逐字）
TITLE_DEVICE_MISMATCH = u"设备不匹配"
TEXT_DEVICE_MISMATCH = u"请连接该程序所属的机器人后再查找。"
TITLE_NO_PROJECT = u"未找到本地项目"
TEXT_NO_PROJECT = u"请先打开该程序所属的本地项目文件夹。"
TITLE_WRITING = u"程序正在变更"
TEXT_WRITING = u"请等待上传、新建或其他程序变更完成后再查找。"
TITLE_SYNCING = u"正在同步"
TEXT_SYNCING = u"请等待机器人程序同步完成后再查找。"

# 结果区那三处「作废」的提示
TEXT_LOCAL_REMOVED = u"本地项目已移除，请重新打开项目后查找。"
TEXT_REMOTE_CHANGED = u"机器人程序已发生变更，请刷新调用位置。"
TEXT_SYNC_DONE = u"程序已重新同步，请刷新调用位置。"
TEXT_SYNC_FAILED = u"同步未完成，请刷新调用位置。"
TEXT_SYNC_PENDING = u"正在同步机器人程序，请稍候…"

# 双击结果但这一页已经不一样了
TITLE_OUTDATED = u"调用位置已变化"
TEXT_OUTDATED = u"当前编辑内容中无法确认对应调用，请检查当前修改或重新查找。"

# 两个画面里都出现的前缀（`当前机器人 · ` 用在 InfoBar 的 context 上，带名字的正文是
# `当前机器人：` + 换行 + `地址：`；本地那一支用 `本地项目 · `）
SCOPE_DEVICE = u"当前机器人 · "
SCOPE_DEVICE_DETAIL = u"当前机器人："
SCOPE_DEVICE_ADDRESS = u"\n地址："
SCOPE_PROJECT = u"本地项目 · "

KIND_DEVICE = u"device"
KIND_PROJECT = u"project"

INPUT_PROGRAM = programcalls.INPUT_PROGRAM
INPUT_LINE = programcalls.INPUT_LINE


def program_stem(name):
    """程序名去掉扩展名、转大写——扫的时候要拿它跟 CALL 后面的名字比。"""
    text = os.path.basename(str(name or "").strip())
    return os.path.splitext(text)[0].upper() if text else u""


def device_scope(device):
    """`当前机器人 · 名字` 与那两行明细（原文这一支就是两句话拼起来的）。"""
    name = str(getattr(device, "name", u"") or u"").strip()
    address = str(getattr(device, "ip", u"") or u"").strip()
    return {
        "scope": SCOPE_DEVICE + name,
        "scope_detail": SCOPE_DEVICE_DETAIL + name + SCOPE_DEVICE_ADDRESS + address,
    }


def project_scope(root):
    """`本地项目 · 文件夹名`，明细就是那个文件夹的完整路径。"""
    folder = str(root or u"").strip()
    shown = os.path.basename(folder.rstrip(u"\\/")) or folder
    return {
        "scope": SCOPE_PROJECT + shown,
        "scope_detail": folder,
    }


def device_route(device, name, path=u"", comment=u"", refresh=False):
    """一台机器人上的程序：够 findProgramCallers 判「是不是同一台」用。"""
    scope = device_scope(device)
    return {
        "kind": KIND_DEVICE,
        "device": _endpoint_key(device),
        "endpoint": _endpoint_key(device),
        "target": program_stem(name),
        "path": str(path or u""),
        "filename": os.path.basename(str(name or u"")),
        "comment": str(comment or u""),
        "uses_snapshot": True,
        "refresh": bool(refresh),
        "key": apppaths_remote_key(device, name),
        "scope": scope["scope"],
        "scope_detail": scope["scope_detail"],
    }


def project_route(root, name, path=u"", comment=u"", refresh=False):
    """本地文件夹里的程序：根目录留着，用来判「这个项目还在不在」。"""
    scope = project_scope(root)
    return {
        "kind": KIND_PROJECT,
        "device": u"",
        "endpoint": u"",
        "root": str(root or u""),
        "target": program_stem(name),
        "path": str(path or u""),
        "filename": os.path.basename(str(name or u"")),
        "comment": str(comment or u""),
        "uses_snapshot": False,
        "refresh": bool(refresh),
        "key": u"local:" + program_stem(name),
        "scope": scope["scope"],
        "scope_detail": scope["scope_detail"],
    }


def apppaths_remote_key(device, name):
    """远程路由键：设备指纹 + 程序名（复刻这边是 apppaths.remote_route_key 那一路）。"""
    import apppaths
    return apppaths.remote_route_key(u"", device, name)


def _endpoint_key(device):
    import apppaths
    return apppaths.device_endpoint_key(device) if device is not None else None


def blocker(route, current_device, writes, sync_active):
    """查询前先看三道门，返回 (标题, 正文, 明细) 或者 None（能查）。

    原文的次序是：设备 → 项目 → 忙。设备那一支只说 `设备不匹配`，正文是那句「请连接
    该程序所属的机器人后再查找。」，明细里再补名字与地址；项目那一支同理。
    """
    route = route or {}
    kind = route.get("kind")
    if kind == KIND_DEVICE:
        wanted = route.get("device")
        now = _endpoint_key(current_device)
        if not now or (wanted and wanted != now):
            return (TITLE_DEVICE_MISMATCH, TEXT_DEVICE_MISMATCH,
                    route.get("scope") or u"", route.get("scope_detail") or u"")
    elif kind == KIND_PROJECT:
        root = str(route.get("root") or u"")
        if not root or not os.path.isdir(root):
            return (TITLE_NO_PROJECT, TEXT_NO_PROJECT,
                    route.get("scope") or u"", route.get("scope_detail") or u"")
    if writes:
        return (TITLE_WRITING, TEXT_WRITING, route.get("scope") or u"",
                route.get("scope_detail") or u"")
    if sync_active:
        return (TITLE_SYNCING, TEXT_SYNCING, route.get("scope") or u"",
                route.get("scope_detail") or u"")
    return None


def same_endpoint(left, right):
    """两个设备指纹是不是同一台（原文处处先比这个再说话）。"""
    if left is None or right is None:
        return left == right
    return tuple(left) == tuple(right)


def result_signature(hit):
    """一条结果的「指纹」：行号 + 那一行正文，用来在跳之前核对这一页有没有变。"""
    if not isinstance(hit, dict):
        return None
    return (int(hit.get("line") or 0), str(hit.get("text") or u"").strip())


def confirm_result(result, content, target):
    """这一页现在还能不能确认那条调用？能就返回行号，不能就 None。

    原文的做法（mainwindow_program_calls.py:133）就是重新跑一遍 `find_direct_calls`，
    看结果里的 `line` 还在不在 `occurrences` 里；不在就弹 `调用位置已变化`。
    这条 `line` 是「编辑区里看得见的行号」，所以传进来的 `content` 必须是编辑区的正文。
    """
    if not isinstance(result, dict):
        return None
    line = int(result.get("line") or 0)
    if line <= 0:
        return None
    found = programcalls.find_direct_calls(content or u"",
                                           target or result.get("target"))
    _signature, occurrences = programcalls.normalize_result(found)
    return line if line in occurrences else None


class CallScanWorker(QObject):
    """扫一遍「谁调用了这个程序」，一条一条往外报。

    原文的 ProgramCallSearchWorker 是个 QThread，信号是 resultFound / progressChanged /
    finished，属性是 files / snapshot / cancelled / errors / stop()。这里同名同义，
    只是 start() 一次跑完、不另起线程——复刻不联网，扫的都是手上已有的正文。
    """

    resultFound = pyqtSignal(object)
    progressChanged = pyqtSignal(int, int, int)
    finished = pyqtSignal()

    mutates_remote_programs = False

    def __init__(self, target, sources, request=None, parent=None):
        super(CallScanWorker, self).__init__(parent)
        self.target = program_stem(target)
        self.sources = list(sources or [])
        self.request = dict(request or {})
        self.count = len(self.sources)
        self.files = {}
        self.errors = []
        self.cancelled = False
        self.snapshot = self.request.get("snapshot") or None
        self.remoteSnapshot = self.snapshot

    # 原文的 ProgramCallSearchWorker.stop()
    def stop(self):
        self.cancelled = True

    def start(self):
        found = 0
        for index, source in enumerate(self.sources, start=1):
            if self.cancelled:
                break
            name = str(source.get("name") or u"")
            text = source.get("text") or u""
            if not name:
                self.errors.append(u"未命名程序")
                self.progressChanged.emit(index, self.count, found)
                continue
            self.files[name] = text
            hits = programcalls.find_direct_calls(text, self.target)
            if hits:
                found += len(hits)
                self.resultFound.emit({
                    "target": self.target,
                    "filename": str(source.get("filename") or (name + u".LS")),
                    "path": str(source.get("path") or u""),
                    "root": str(source.get("root") or self.request.get("root") or u""),
                    "comment": str(source.get("comment") or u""),
                    "occurrences": [dict(hit) for hit in hits],
                    "line": hits[0]["line"],
                    "signature": result_signature(hits[0]),
                })
            self.progressChanged.emit(index, self.count, found)
        self.finished.emit()
        return found
