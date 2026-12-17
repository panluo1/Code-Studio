# -*- coding: utf-8 -*-
"""「AI 直接建程序 / 复制程序」怎么跑一趟（远程建程序与远程复制）。

对应原文 ``app/core/controllers/agent_remote_operations.py``：11,261 字节、19 个代码对象
（模块壳 + ``_legacy_symbol`` + 混入类 + 4 个方法 + 8 个闭包 + 4 个 lambda），模块在
PYZ 里的文件偏移 0xEBDD4。混入类叫 ``AgentRemoteOperationsMixin``，挂在
``FileController`` 上——``FileController`` 的基类元组第 15 项就是它（第 14 项
``BatchOperationsMixin``、第 16 项 ``ActiveProgramMixin``）。

原文自己的模块说明（逐字）::

    FileController 的领域操作混入。

    这些 mixin 只组织现有 Worker/Dialog 流程，不持有独立状态；状态仍由
    ``FileController`` 管理，以保持旧调用方和 Qt 信号兼容。

它只干两件活，都是给 AI 助手用的：

* ``createRemoteFileForAgent(name, comment, group_mask, completion_callback)``
  （代码对象第 26 行、入参 7）：在机器人上**新建**一个空程序。先用
  ``AppDataFetcher`` 从机器人上已有的 .ls 程序里抠一段 ``/APPL`` 软体信息当参考，
  再查重名、写历史备份、上传、回读比对、更新本地设备缓存。
* ``copyRemoteFileForAgent(source, target, completion_callback)``
  （第 76 行、入参 5）：把机器人上的 ``source`` **另存为** ``target``，内容照抄，
  只把 ``/PROG`` 后面跟着的那个名字换成目标名。

方法、闭包与 lambda 的行号（都是代码对象里的，照登）::

    createRemoteFileForAgent        第 26 行  入参 7
    .checked                        第 38 行  入参 3 / 局部 4
    .app_fetched                    第 51 行  入参 2
    .<lambda>                       第 57、60 行
    _startAgentRemoteCreate         第 64 行  入参 8
    copyRemoteFileForAgent          第 76 行  入参 5
    .source_read                    第 87 行  入参 3
    ..target_checked                第 95 行  入参 3
    ..<lambda>                      第 114、117 行
    _uploadAgentNewRemoteContent    第 121 行 入参 6 / 局部 7
    .uploaded                       第 139 行  入参 3 / 局部 4
    ..readback                      第 146 行  入参 3 / 局部 8
    ..<lambda>                      第 173、176 行

每一步跑完都回调 ``completion_callback(result)``，``result`` 是一个 dict：

* 成功 ``{'ok': True, 'source'/'name'/'filename': …, 'warnings': [...]}``——
  ``warnings`` 里放「成功但有话要说」的话（缓存没写进去之类）。
* 失败 ``{'ok': False, …同上有哪些键…, 'error': 文字}``；重名那种还会带
  ``'suggest': True``（原文用 ``setdefault``，意思是「建议换个名字」）。

## 原文的提示文字（逐字，全部照抄）

=============================  ====================================================
当前没有连接设备。              没有设备配置时
已有远程创建或复制任务正在执行。  ``_agent_remote_worker`` 还不是 None（有活没结束）
机器人上已存在同名程序。         新建时名字撞了（带 ``suggest: True``）
重名检查失败：                   列程序名单那一步抛异常，后面接异常文字
获取参考 /APPL 失败：            抠软体信息失败，只记警告，不带 /APPL 继续建
机器人上已存在目标程序。       复制时目标名撞了
目标不能与源程序同名。           source 与 target 指同一个文件（带 ``suggest``）
源程序缺少有效的 /PROG 声明。     源内容里没有 ``/PROG 名字`` 这一行
目标程序正在机器人上使用。       ``checkActiveProgram`` 说它正被用着
无法写入创建历史备份。           备份那一步没写出文件
创建成功，但读回失败：           上传成功了，回读报错
回读内容与写入内容不一致。       回读成功但跟写下去的内容不一样（记警告，仍算成功）
缓存更新失败：                   本地设备缓存没写进去（记警告，仍算成功）
=============================  ====================================================

``AppDataFetcher``（原文 ``app/core/workers/ftp_worker.py`` 第 452 行那个类，
``pyqtSignal`` 里声明了两个字符串）自己的文字也照抄：``机器人中没有找到 .ls 程序文件，
无法提取软体信息，请在示教器上新建程序后再试。``、``跳过系统文件: ``、``在 `` …
`` 中找到软体信息``；它最多试 5 个 .ls 程序，正则 ``(/APPL[\\s\\S]*?)(?=\\n/MN|\\n/POS|\\n/END)``
只取第一段。

## 三条与原文不一样的地方（故意的）

1. 原文每一步都在 Worker 线程里跑，靠 ``pyqtSignal`` 回到主线程，再用 ``_defer``
   （内部是 ``QTimer.singleShot(0, …)`` 那一路）把回调排到事件循环下一轮。复刻不需要
   跨线程，四步在调用线程里顺序执行：顺序、判断、提示文字都一致，但结果同步返回。
   「有活没结束」这个占用标记照原文保留（``_agent_remote_worker``）。
2. ``checkActiveProgram`` 在原文来自 ``ActiveProgramMixin``（另一个模块，还没搬），
   这里留白并说明。这是**已知差异 #1**（见 ``app/agentremote.py`` 里那个方法）。
3. ``prepareUploadContentText`` 在原文是保存/上传那一族共用的整理函数（不在本轮搬的
   5 个 mixin 里，也不在 ``upload_text`` 里），原文的调用带 ``log_prefix='Agent'``。
   复刻只照它在这里**必须**做的事：刚被剥掉名字的 ``/PROG`` 行把目标名补回去。

原文那个 ``_legacy_symbol`` 是给跨版本取符号用的（找不到就回 None，好让老版本照跑），
复刻直接按名字调用，所以没有搬它。
"""

import os
import re

import applog
import apppaths
import device as devicemod
import lsfile

# ---------------------------------------------------------------------------
# 原文的提示文字（逐字）
# ---------------------------------------------------------------------------
#: 以下到 CACHE_FAILED 之间，除 SAME_NAME 与 READBACK_DIFFERS 两句外，都逐字来自原文转储
#: （_study/analysis2/agentremote.txt）。那两句原文里没有，是复刻补的：原文遇到 source 与
#: target 撞成同一个文件时没有单独判断，它读目标自己也照样读得到，于是走 TARGET_TAKEN；
#: 回读不一致那一支原文里只露出一个空串，没有自己的说明。
NO_DEVICE = "当前没有连接设备。"
TASK_BUSY = "已有远程创建或复制任务正在执行。"
NAME_TAKEN = "机器人上已存在同名程序。"
NAME_CHECK_FAILED = "重名检查失败："
APPL_FAILED = "获取参考 /APPL 失败："
TARGET_TAKEN = "机器人上已存在目标程序。"
SAME_NAME = "目标不能与源程序同名。"
NO_PROG_HEADER = "源程序缺少有效的 /PROG 声明。"
PROGRAM_IN_USE = "目标程序正在机器人上使用。"
BACKUP_FAILED = "无法写入创建历史备份。"
READBACK_FAILED = "创建成功，但读回失败："
READBACK_DIFFERS = "回读内容与写入内容不一致。"
CACHE_FAILED = "缓存更新失败："

# AppDataFetcher 的文字（逐字）
NO_LS_PROGRAM = "机器人中没有找到 .ls 程序文件，无法提取软体信息，请在示教器上新建程序后再试。"
SKIP_SYSTEM_FILE = "跳过系统文件: "
APPL_FOUND_HEAD = "在 "
APPL_FOUND_TAIL = " 中找到软体信息"

#: ``AppDataFetcher.fetch_program_names`` 里那句正则，逐字（只取第一段 /APPL 段）
APPL_RE = re.compile(r"(/APPL[\s\S]*?)(?=\n/MN|\n/POS|\n/END)")
#: 最多试几个 .ls 程序（原文 ``range(5)``）
APPL_MAX_TRIES = 5

#: 原文建程序那一步用的正则：``(/PROG\s+)[^\r\n]+`` → ``\g<1>``，只换第一处
PROG_NAME_RE = re.compile(r"^(/PROG\s+)[^\r\n]+", re.IGNORECASE | re.MULTILINE)
#: ``/PROG`` 后面那段空白（把目标名补回去用）
PROG_SLOT_RE = re.compile(r"^(/PROG[ \t]*)", re.IGNORECASE | re.MULTILINE)


def program_filename(name):
    """``'MAIN'`` 与 ``'MAIN.ls'`` 都变成 ``'MAIN.ls'``（大小写照用户给的留着）。"""
    text = str(name or "").strip()
    if text.lower().endswith(".ls"):
        return text
    return text + ".ls"


def program_stem(name):
    """``'MAIN.ls'`` → ``'MAIN'``；没有扩展名就原样回来。"""
    text = str(name or "").strip()
    if text.lower().endswith(".ls"):
        return text[:-3]
    return text


def is_system_program_file(filename):
    """机器人上的系统程序（名字以 ``*`` 或 ``$`` 开头）不算「用户程序」。"""
    leaf = str(filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    return leaf.startswith("*") or leaf.startswith("$")


def is_remote_missing_error(text):
    """这个 FTP 错误只是「文件不存在」吗。

    原文 ``_isRemoteMissingError`` 的判据（都在它的常量池里，只有这一段形状是推的）：
    文字里出现 ``not found`` / ``no such`` / ``does not exist`` / ``不存在`` /
    ``找不到`` / ``未找到`` 就算；另外 ``550`` 通常也意味着没有这个文件，但要再看到
    ``file`` 或 ``文件`` 才算，免得把「550 权限不足」当成文件不存在。
    """
    lowered = str(text or "").lower()
    for word in ("not found", "no such", "does not exist", "不存在", "找不到", "未找到"):
        if word in lowered:
            return True
    if "550" in lowered:
        return "file" in lowered or "文件" in lowered
    return False


def strip_prog_name(content):
    """把 ``/PROG`` 后面那截名字剥掉，只留前面的空白。回 ``(文本, 换了几处)``。"""
    return PROG_NAME_RE.subn(r"\g<1>", content or "", count=1)


def prepareUploadContentText(content, filename, log_prefix="Agent"):
    """把 ``/PROG`` 后面空着的名字补成要被写入的程序名。

    原文这是保存/上传共用的整理函数（``prepareUploadContentText(text, filename,
    log_prefix=...)``，调用处带着 ``log_prefix='Agent'``）；复刻没有搬那一族，
    只照它在这里**必须**做的事——把刚被 ``strip_prog_name`` 剥空的位置填回目标名。
    见模块说明的第 3 条。
    """
    name = program_stem(filename)
    return PROG_SLOT_RE.sub(lambda match: match.group(1) + name, content or "", count=1)


def merge_agent_warnings(result, warnings):
    """成功但带毛病的收尾：把 ``error`` 挪进 ``warnings``（原文 readback 那步的结尾）。"""
    merged = dict(result or {})
    notes = list(warnings or [])
    problem = merged.get("error")
    if merged.get("ok") and problem:
        notes.append(problem)
    merged["warnings"] = notes
    return merged


class AgentRemoteOperationsMixin(object):
    """``FileController`` 的那一族方法；自己不存状态，状态在宿主身上。

    底下四个 ``_agent*`` 是真正碰机器人/本地文件的地方，自检时换成假的就不联网：

    * ``_agentReadProgram(device, filename)`` → ``(文本, 错误文字)``
    * ``_agentWriteProgram(device, filename, content)`` → ``错误文字``（成功是 ``''``）
    * ``_agentProgramStems(device)`` → ``(大写程序名列表, 错误文字)``
    * ``_agentProgramFiles(device)`` → ``.ls 文件名列表``
    * ``_agentCacheWriter(device, filename, text)`` → ``错误文字``
    """

    #: 原文用「worker 是不是 None」表示有没有活没结束
    _agent_remote_worker = None

    # -- 碰机器人的四个基本动作 ------------------------------------------------
    def _agentReadProgram(self, device, filename):
        """读一个远程程序，回 ``(内容, 错误文字)``。"""
        try:
            return devicemod.read_program_text(device, filename), ""
        except Exception as error:                      # noqa: BLE001 - 原文也是兜住整段
            return "", devicemod.decode_ftp_error(error)

    def _agentWriteProgram(self, device, filename, content):
        """把一个程序写到机器人上，回错误文字（成功是 ``''``）。"""
        try:
            devicemod.upload_program_text(device, filename, content)
        except Exception as error:                      # noqa: BLE001
            return devicemod.decode_ftp_error(error)
        return ""

    def _agentProgramStems(self, device):
        """机器人上的程序名（大写、去掉扩展名），回 ``(列表, 错误文字)``。"""
        try:
            return list(devicemod.fetch_program_names(device) or []), ""
        except Exception as error:                      # noqa: BLE001
            return [], devicemod.decode_ftp_error(error)

    def _agentProgramFiles(self, device):
        """机器人根目录下的 ``.ls`` 文件名（带扩展名，去重后按名字排）。"""
        try:
            names = devicemod.list_remote_entries(device)
        except Exception as error:                      # noqa: BLE001
            self._agentLog("error", "列出机器人文件失败：" + devicemod.decode_ftp_error(error))
            return []
        found = []
        for name in names or []:
            leaf = str(name).replace("\\", "/").rsplit("/", 1)[-1]
            if leaf.lower().endswith(".ls"):
                found.append(leaf)
        return sorted(set(found))

    def _agentCacheWriter(self, device, filename, text):
        """把回读到的内容写进本地设备缓存（原文 ``uploaded`` 那步）。

        落点就是复刻本来有的 ``apppaths.device_cache_dir`` / ``device_cache_path`` /
        ``write_device_cache_metadata``，跟单独下载一个程序时写同一处。
        """
        who = getattr(device, "ip", device)
        try:
            os.makedirs(apppaths.device_cache_dir(who), exist_ok=True)
            path = apppaths.device_cache_path(who, filename)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            apppaths.write_device_cache_metadata(device, filename=filename)
        except Exception as error:                      # noqa: BLE001
            return str(error)
        return ""

    # -- 宿主那边的小工具 ------------------------------------------------------
    def _agentDevice(self):
        """宿主手上的当前设备（``self.device`` 或 ``self.current_device()``）。"""
        device = getattr(self, "device", None)
        if device is None:
            getter = getattr(self, "current_device", None)
            if callable(getter):
                device = getter()
        return device

    def _agentLog(self, level, text):
        """原文用 ``logger.debug/info/warning/error``，复刻写进自己的日志。"""
        try:
            applog.write(text, str(level or "info").upper())
        except Exception:                               # noqa: BLE001 - 记日志失败不该打断流程
            pass

    def _agentFinish(self, result, completion_callback, source=None, name=None):
        """收尾：放开占用标记，然后把结果交回给调用方。"""
        final = dict(result or {})
        if source is not None:
            final.setdefault("source", source)
        if name is not None:
            final.setdefault("name", name)
        self._agent_remote_worker = None
        if callable(completion_callback):
            try:
                completion_callback(final)
            except Exception as error:                  # noqa: BLE001
                self._agentLog("error", "回调出错：" + str(error))
        return final

    # -- 软体信息（原文 AppDataFetcher） --------------------------------------
    def fetchAgentAppData(self, device):
        """从机器人上已有的 .ls 程序里抠一段 ``/APPL`` 软体信息，回 ``(文本, 错误文字)``。

        只读前 5 个用户程序，取第一段 ``/APPL``；系统程序（``*``/``$`` 开头）跳过。
        找不到就当「没有参考」——``('', '')``，建出来的程序不带 /APPL。
        """
        files = self._agentProgramFiles(device)
        if not files:
            return "", NO_LS_PROGRAM
        checked = 0
        for filename in files:
            if is_system_program_file(filename):
                self._agentLog("debug", SKIP_SYSTEM_FILE + filename)
                continue
            if checked >= APPL_MAX_TRIES:
                break
            checked += 1
            text, error = self._agentReadProgram(device, filename)
            if error:
                continue
            match = APPL_RE.search(text)
            if match:
                self._agentLog("info", APPL_FOUND_HEAD + filename + APPL_FOUND_TAIL)
                return match.group(1), ""
        return "", ""

    # -- 占用检查（原文 ActiveProgramMixin，还没搬） ---------------------------
    def checkActiveProgram(self, device, filename, **kwargs):
        """目标程序是不是正在机器人上用着。

        原文这个判断在 ``ActiveProgramMixin``（``app/core/controllers/active_program.py``，
        有 ``checkActiveProgram``，还没搬）：它要同时看 ``/MD/PRGSTATE.DG``、
        ``$SHELL_WRK.$ROUT_NAME`` 和 ``$UI_CURSCRN`` 三个来源。复刻先留白——没有机器人
        可问时也问不出真话——一律回 ``False``（当作没被占用），等那个模块搬过来再换上。
        这是模块说明里写的已知差异 #1。
        """
        return False

    # -- 新建 -----------------------------------------------------------------
    def createRemoteFileForAgent(self, name, comment="", group_mask="", completion_callback=None,
                                 device=None):
        """在机器人上新建一个空程序（原文 ``createRemoteFileForAgent``）。"""
        device = device or self._agentDevice()
        program = str(name or "").strip()
        if device is None:
            return self._agentFinish({"ok": False, "source": program, "error": NO_DEVICE},
                                     completion_callback)
        if self._agent_remote_worker is not None:
            return self._agentFinish({"ok": False, "source": program, "error": TASK_BUSY},
                                     completion_callback)
        self._agent_remote_worker = program
        # .checked：先查重名
        existing, error = self._agentProgramStems(device)
        if error:
            return self._agentFinish({"ok": False, "source": program,
                                      "error": NAME_CHECK_FAILED + error}, completion_callback)
        if program.upper() in {str(item).upper() for item in existing}:
            return self._agentFinish({"ok": False, "source": program, "error": NAME_TAKEN,
                                      "suggest": True}, completion_callback)
        # .app_fetched：再抠一段参考 /APPL（失败只记警告，照建）
        application, appl_error = self.fetchAgentAppData(device)
        if appl_error:
            self._agentLog("warning", APPL_FAILED + appl_error)
            application = ""
        return self._startAgentRemoteCreate(device, program, comment, group_mask, application,
                                           completion_callback)

    def _startAgentRemoteCreate(self, device, name, comment, group_mask, application,
                               completion_callback):
        """拼出新程序的全文、写下去、再回读比对（原文 ``_startAgentRemoteCreate``）。"""
        content = lsfile.program_header(name, comment, str(group_mask or "").strip(),
                                        str(application or "").strip())
        filename = program_filename(name)
        error = self._agentWriteProgram(device, filename, content)
        if error:
            return self._agentFinish({"ok": False, "source": name, "error": error},
                                     completion_callback)
        return self._uploadAgentNewRemoteContent(device, filename, content, completion_callback,
                                                source=name)

    # -- 复制 -----------------------------------------------------------------
    def copyRemoteFileForAgent(self, source, target, completion_callback=None, device=None):
        """把机器人上的 ``source`` 另存为 ``target``（原文 ``copyRemoteFileForAgent``）。"""
        device = device or self._agentDevice()
        if device is None:
            return self._agentFinish({"ok": False, "source": source, "error": NO_DEVICE},
                                     completion_callback)
        if self._agent_remote_worker is not None:
            return self._agentFinish({"ok": False, "source": source, "error": TASK_BUSY},
                                     completion_callback)
        source_name = program_filename(source)
        target_name = program_stem(target) + ".ls"
        self._agent_remote_worker = source_name
        if target_name == source_name:
            return self._agentFinish({"ok": False, "source": source_name, "error": SAME_NAME,
                                      "suggest": True}, completion_callback)
        # .source_read：把源程序下载下来
        content, error = self._agentReadProgram(device, source_name)
        if error:
            return self._agentFinish({"ok": False, "source": source_name, "error": error},
                                     completion_callback)
        # ..target_checked：查目标名撞不撞、目标在不在用、备份旧内容、拼新内容
        existing, _error = self._agentProgramStems(device)
        if program_stem(target_name).upper() in {str(item).upper() for item in existing}:
            return self._agentFinish({"ok": False, "source": source_name, "error": TARGET_TAKEN},
                                     completion_callback)
        if self.checkActiveProgram(device, target_name):
            return self._agentFinish({"ok": False, "source": source_name,
                                      "error": PROGRAM_IN_USE}, completion_callback)
        if devicemod.backup_to_history(device, target_name, content) is None:
            return self._agentFinish({"ok": False, "source": source_name,
                                      "error": BACKUP_FAILED}, completion_callback)
        stripped, count = strip_prog_name(content)
        if not count:
            return self._agentFinish({"ok": False, "source": source_name,
                                      "error": NO_PROG_HEADER}, completion_callback)
        prepared = prepareUploadContentText(stripped, target_name, log_prefix="Agent")
        return self._uploadAgentNewRemoteContent(device, target_name, prepared, completion_callback,
                                                source=source_name)

    # -- 上传 → 回读 → 本地缓存 ----------------------------------------------
    def _uploadAgentNewRemoteContent(self, device, filename, content, completion_callback,
                                     source=None):
        """写下去、回读比对、把回读到的内容写进本地缓存（原文 ``_uploadAgentNewRemoteContent``）。"""
        error = self._agentWriteProgram(device, filename, content)
        if error:
            return self._agentFinish({"ok": False, "filename": filename, "error": error},
                                     completion_callback, source=source)
        return self._verifyAgentRemoteWrite(device, filename, content, completion_callback,
                                           source=source)

    def _verifyAgentRemoteWrite(self, device, filename, expected, completion_callback, source=None,
                                warnings=None):
        """回读刚写下去的程序，跟要写的内容逐字比（原文 ``uploaded`` / ``readback``）。"""
        text, error = self._agentReadProgram(device, filename)
        if error:
            return self._agentFinish({"ok": False, "filename": filename,
                                      "error": READBACK_FAILED + error},
                                     completion_callback, source=source)
        if text.replace("\r\n", "\n") != (expected or "").replace("\r\n", "\n"):
            note = READBACK_FAILED + READBACK_DIFFERS
            self._agentLog("warning", note)
            return self._agentFinish(merge_agent_warnings(
                {"ok": True, "filename": filename, "error": note}, warnings),
                completion_callback, source=source)
        problem = self._agentCacheWriter(device, filename, text)
        if problem:
            self._agentLog("warning", CACHE_FAILED + problem)
            return self._agentFinish(merge_agent_warnings(
                {"ok": True, "filename": filename, "error": CACHE_FAILED + problem}, warnings),
                completion_callback, source=source)
        return self._agentFinish(merge_agent_warnings({"ok": True, "filename": filename},
                                                      warnings),
                                 completion_callback, source=source)
