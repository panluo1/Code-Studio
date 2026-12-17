"""Startup: show the shell first, prepare the rest in small steps.

原文 app/ui/main_window_parts/mainwindow_startup.py 开头那句就是这件事：
「直接显示主界面，延后准备非首帧资源并记录启动耗时。」（这句和下面所有 u"" 文案
都照 14 个代码对象的 co_consts 抄的，见 evidence
ev_94ed3d4208df1349347e65387dda70e04d0ec45713f5f7ef4ec29c2d58b054ac 与
ev_e45e0a656fd0607e8abac371a759eb662769381b3e7d272fa2dd863a95654a95）

原文的窗口不是一个 __init__ 把东西全建完就完事，而是：

1. 先把标题栏/顶栏立起来（所以 ``self.topBar`` 在 ``_initStartup`` 里已经能用了）；
2. ``_initStartup(actionOpenFolder)`` 记下开工时刻、把顶栏里那些还亮着的 QAction
   连同底部栏的设置/更新/反馈三个按钮一起灰掉（``打开本地文件夹`` 那条不灰，
   启动期间照样能浏览本地文件），然后排好一串「步骤」和两个定时器；
3. 首帧真的画出来（``_onStartupPaint``）才开始走步骤：先让「主界面」这一步过掉，
   然后把语法资源丢到后台线程里预载，界面线程这边一步一步过——语法预加载、
   建文件与同步控制器、等语法资源、查编辑器依赖——每一步都记一条
   「启动阶段：…，耗时 … ms」，同时一个心跳定时器量「界面最长多久没转」，
   用来发现哪一步把界面卡住了；走完再记一条「初始化收尾」；
4. 收尾就 ``_finishStartup``：闸放行、控件恢复、打一行总账
   「启动耗时：首帧 … ms，界面就绪 … ms，最长界面心跳间隔 … ms」；
   还没就绪时有人要跑东西，就先进 ``_startupActions`` 队列，就绪后一次性跑。
   中途任何一步抛异常：记一条「启动初始化失败」、把控件恢复、状态栏写
   「编辑环境加载失败，请查看日志后重新启动。」、定时器停掉。

复刻的取舍（都写在这里，免得以后当成 bug 改回去）：

* 原文第 3 步里「建主界面」是启动步骤之一（``_initUISteps`` 被 ``_initStartup`` 调用）。
  复刻的 ``MainWindow.__init__`` 为了截图和自检是一条直路建完的，所以这一步在复刻里
  只是个记账的步骤（``_startupUISteps`` 里那一条「主界面」），界面不会真的分两次建。
  原文「主界面」这个字面量落在 ``_initStartup`` 那个代码对象里，复刻放在
  ``_startupUISteps`` 里给出，记进 ``startupTimings["phases"]`` 的位置一样。
* 原文灰的是 ``self.topBar.findChildren(QAction)`` 加上 ``bottomBar`` 的三个按钮。复刻的
  顶栏菜单是 QToolButton＋QMenu（第 71 轮照 components/toolbar.py 重做的），菜单项挂在
  QMenu 上、不是顶栏的子对象，所以 ``_startupControlCandidates`` 改成把四个菜单的动作
  和「设备连接」按钮一起收进来——灰掉的东西和原文一样：启动期间点不动，就绪后恢复。
* 原文后台线程预载的是 ``asbn_kernel`` 和 ``CompletionManager``。第 108 轮把 ``asbn_kernel``
  搬进来了（``app/asbnkernel.py``，同名同物的 43 个名字），第 109 轮又把 ``asbn/lexer.py``
  那一层搬成 ``app/asbnlexer.py``（14 个名字里 5 个能按原名拿到），第 113 轮再补上
  ``app/asbnwelding.py``，第 114 轮把 ``asbn/parser_base.py`` 搬成 ``app/asbnparserbase.py``；CompletionManager 那一摊还分散在 completion_items／macros／
  syntaxrules 里，所以线程里读的是 ``asbnkernel``、``asbnlexer``、``asbnprogramcalls``、
  ``asbnapplications``、``asbndata``、``asbnwelding``、``asbnparserbase``、``syntaxrules``
  与 ``completion_items``——效果同样是「把语法库和补全表先读进内存，别等第一次敲键盘才读」。
* 原文失败时写的是它自己的 ``statusLabel``；复刻的状态栏叫 ``self.status``，这里用
  ``_startupShowFailure`` 兜一下，两个都试，也没有就退回 ``statusBar().showMessage``。
* 定时器间隔原文是常量，字节码里读不出数值（``QTimer.setInterval`` 的实参是常量池里的
  数字，没进 co_consts 的可读字符串），这里取心跳 100 ms、步骤间隔 0 ms、
  等语法资源最多 200 ms，三条都在 mechanics.json 里标成 estimated。
"""

import threading
import time

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QAction

from applog import logger


# ---- 文案（原文 co_consts，逐字） -------------------------------------------
STEP_SHELL = u"主界面"
STEP_RESOURCE = u"语法预加载"
STEP_RESOURCE_WAIT = u"等待语法资源"
STEP_CONTROLLERS = u"文件与同步控制器"
STEP_EDITOR = u"编辑器依赖"
STEP_FINISH = u"初始化收尾"
THREAD_RESOURCE = u"启动语法预加载"
LOG_PHASE = u"启动阶段：{}，耗时 {:.1f} ms"
LOG_TIMINGS = u"启动耗时：首帧 {:.1f} ms，界面就绪 {:.1f} ms，最长界面心跳间隔 {:.1f} ms"
LOG_FAILED = u"启动初始化失败"
TEXT_FAILED = u"编辑环境加载失败，请查看日志后重新启动。"

# ---- 数值（读不出来，estimated） -------------------------------------------
HEARTBEAT_MS = 100          # 心跳定时器多久量一次界面有没有卡住
STEP_DELAY_MS = 0           # 两步之间隔多久（0 = 尽快）
RESOURCE_WAIT_SECONDS = 0.2  # 等语法预载线程最多这么久，超了也往下走


class StartupMixin(object):
    """照原文 mainwindow_startup.py 的 StartupMixin 摆的一份（不是 QObject，只是混入）。"""

    # -- 建 (原文 __init__ 里调 _initStartup(actionOpenFolder)) -------------
    def _initStartup(self, actionOpenFolder=None):
        self._startupReady = False
        self._startupClosed = False
        self._startupStartedAt = time.perf_counter()
        self._startupFirstFrame = None
        self._startupLastHeartbeat = self._startupStartedAt
        self._startupActions = []
        self._startupResourceError = None
        self._startupResourceThread = None
        self._startupConnectRequested = False
        self.startupTimings = {
            "first_frame_ms": None,
            "ready_ms": None,
            "max_ui_gap_ms": 0.0,
            "phases": [],
        }
        self._startupSteps = self._iterStartupSteps()
        self._startupTimer = QTimer(self)
        self._startupTimer.setSingleShot(True)
        self._startupTimer.timeout.connect(self._advanceStartup)
        self._startupHeartbeat = QTimer(self)
        self._startupHeartbeat.setInterval(HEARTBEAT_MS)
        self._startupHeartbeat.timeout.connect(self._recordStartupHeartbeat)
        # 顶栏里现在还亮着的动作 + 几个可见按钮：启动期间灰着，就绪后恢复。
        self._startupControls = [control for control in self._startupControlCandidates()
                                 if control is not actionOpenFolder and control.isEnabled()]
        for control in self._startupControls:
            control.setEnabled(False)

    def _startupControlCandidates(self):
        """要灰掉的控件。原文是 ``self.topBar.findChildren(QAction)``，主窗会再加菜单动作。"""
        try:
            return list(self.toolbar.findChildren(QAction))
        except AttributeError:
            return []

    # -- 首帧 --------------------------------------------------------------
    def _onStartupPaint(self, event=None):
        """首帧画出来了：记首帧时刻，开心跳，开始走步骤。"""
        if self._startupReady or self._startupClosed:
            return False
        if self._startupFirstFrame is None:
            self._startupFirstFrame = time.perf_counter()
            self.startupTimings["first_frame_ms"] = (
                self._startupFirstFrame - self._startupStartedAt) * 1000.0
            self._startupLastHeartbeat = self._startupFirstFrame
            self._startupHeartbeat.start()
            self._startupTimer.start(STEP_DELAY_MS)
            return True
        return False

    def _recordStartupHeartbeat(self):
        now = time.perf_counter()
        gap = (now - self._startupLastHeartbeat) * 1000.0
        self._startupLastHeartbeat = now
        if gap > self.startupTimings["max_ui_gap_ms"]:
            self.startupTimings["max_ui_gap_ms"] = gap
        return gap

    # -- 后台预载 ----------------------------------------------------------
    def _preloadStartupResources(self):
        """把语法库、补全表和 ASBN 兼容入口先读进内存（原文也是丢到线程里做的）。

        原文线程里读的是 ``asbn_kernel`` 与 ``CompletionManager``；第 108 轮搬了
        ``asbnkernel``，第 109 轮又把 ``asbn/lexer.py`` 的 5 个名字搬成 ``asbnlexer``，
        第 110 轮把 ``asbn/program_calls.py`` 搬成 ``asbnprogramcalls``，第 111 轮又把
        ``asbn/applications.py`` 搬成 ``asbnapplications``，第 112 轮再把
        ``asbn/data.py`` 搬成 ``asbndata``，第 113 轮把 ``asbn/welding.py`` 搬成
        ``asbnwelding``，第 114 轮把 ``asbn/parser_base.py`` 搬成 ``asbnparserbase``；
        CompletionManager 那一摊还分散在 completion_items／macros／syntaxrules 里，
        所以这里读这九样（见模块开头第三条取舍）。
        """
        try:
            import asbnkernel                     # noqa: F401  ASBN 兼容入口
            import asbnlexer                      # noqa: F401  ASBN 词法层
            import asbnprogramcalls               # noqa: F401  ASBN 程序调用层
            import asbnapplications               # noqa: F401  ASBN 应用参数层
            import asbndata                       # noqa: F401  ASBN 数据编码层
            import asbnwelding                    # noqa: F401  ASBN 焊接/涂胶层
            import asbnparserbase                 # noqa: F401  ASBN 引用检查层
            import syntaxrules                     # noqa: F401  语法库
            import completion_items                # noqa: F401  补全表
        except Exception as error:                 # noqa: BLE001
            self._startupResourceError = error
            return False
        return True

    # -- 步骤表 ------------------------------------------------------------
    def _iterStartupSteps(self):
        """原文这四步的顺序就在它的 co_consts 里：语法预加载 → 文件与同步控制器 →
        等待语法资源 → 编辑器依赖。预载线程在这一步一建就启动，后面几步正好和它并行。"""
        self._startupResourceThread = threading.Thread(
            target=self._preloadStartupResources, name=THREAD_RESOURCE, daemon=True)
        self._startupResourceThread.start()
        for label, step in self._startupUISteps():
            yield (label, step)
        yield (STEP_RESOURCE, _startupNoop)
        yield (STEP_CONTROLLERS, self._startupInitializeControllers)
        yield (STEP_RESOURCE_WAIT, self._waitStartupResourceThread)
        yield (STEP_EDITOR, self._checkStartupEditorDeps)

    def _waitStartupResourceThread(self):
        """等语法预载线程，最多 RESOURCE_WAIT_SECONDS 秒——超了也往下走，不卡界面。"""
        thread = self._startupResourceThread
        if thread is not None and thread.is_alive():
            thread.join(RESOURCE_WAIT_SECONDS)
        if self._startupResourceError is not None:
            raise self._startupResourceError
        return True

    def _startupInitializeControllers(self):
        """建文件与同步控制器。复刻的控制器早在 __init__ 里建好了，这里只留钩子。"""
        hook = getattr(self, "initialize_startup_controllers", None)
        if callable(hook):
            return hook()
        return True

    def _checkStartupEditorDeps(self):
        """编辑器那一层真的要能 import 才往下走（原文这一步就是查依赖）。"""
        import editor                              # noqa: F401
        import panels                              # noqa: F401
        return hasattr(panels, "DiagnosticsPanel") and hasattr(editor, "CodeEditor")

    def _startupUISteps(self):
        """原文这里是 ``self._startupUISteps``（由 ``_initUISteps`` 填好的一串）。"""
        return [(STEP_SHELL, _startupNoop)]

    # -- 走一步 ------------------------------------------------------------
    def _advanceStartup(self):
        if self._startupReady or self._startupClosed:
            return False
        started = time.perf_counter()
        try:
            label, step = next(self._startupSteps)
        except StopIteration:
            # 步骤走完不等于就绪：原文还要记一条「初始化收尾」再收尾。
            self._recordStartupPhase(STEP_FINISH, started)
            self._finishStartup()
            return True
        except Exception:                          # noqa: BLE001
            logger.exception(LOG_FAILED)
            self._startupFailStartup()
            return False
        try:
            step()
        except Exception:                          # noqa: BLE001
            logger.exception(LOG_FAILED)
            self._startupFailStartup()
            return False
        self._recordStartupPhase(label, started)
        self._startupTimer.start(STEP_DELAY_MS)
        return True

    def _recordStartupPhase(self, label, started):
        """复刻新增：把「记一条阶段耗时」收成一处（原文这段在两个分支里各写一遍）。"""
        spent = (time.perf_counter() - started) * 1000.0
        self.startupTimings["phases"].append((label, spent))
        logger.info(LOG_PHASE, label, spent)
        return spent

    def _startupFailStartup(self):
        """一步炸了：控件恢复、状态栏写字、定时器停掉，闸不再放行。"""
        if self._startupHeartbeat is not None:
            self._startupHeartbeat.stop()
        if self._startupTimer is not None:
            self._startupTimer.stop()
        for control in getattr(self, "_startupControls", []):
            control.setEnabled(True)
        self._startupShowFailure(TEXT_FAILED)
        return False

    def _startupShowFailure(self, text):
        """原文写的是它的 statusLabel；复刻状态栏上那个标签叫 ``status.device``。"""
        status = getattr(self, "status", None)
        for name in ("device", "device_label"):
            label = getattr(status, name, None) if status is not None else None
            if label is not None and hasattr(label, "setText"):
                label.setText(text)
                return True
        try:
            self.statusBar().showMessage(text)
            return True
        except Exception:                          # noqa: BLE001
            return False

    # -- 收尾 --------------------------------------------------------------
    def _finishStartup(self):
        if getattr(self, "_startupReady", False):
            return False
        self._startupReady = True
        if getattr(self, "_startupTimer", None) is not None:
            self._startupTimer.stop()
        if getattr(self, "_startupHeartbeat", None) is not None:
            self._startupHeartbeat.stop()
        for control in getattr(self, "_startupControls", []):
            control.setEnabled(True)
        now = time.perf_counter()
        self.startupTimings["ready_ms"] = (now - self._startupStartedAt) * 1000.0
        first = self.startupTimings.get("first_frame_ms")
        if isinstance(first, (int, float)):
            logger.info(LOG_TIMINGS, first, self.startupTimings["ready_ms"],
                        self.startupTimings["max_ui_gap_ms"])
        QTimer.singleShot(0, self._runStartupActions)
        return True

    # -- 排到就绪之后再跑 --------------------------------------------------
    def _runWhenStartupReady(self, callback, *args):
        """就绪了就现在跑，没就绪就排进队列；窗口已经关了就不跑。"""
        if getattr(self, "_startupClosed", False):
            return False
        if getattr(self, "_startupReady", False):
            callback(*args)
            return True
        self._startupActions.append((callback, args))
        return False

    def _runStartupActions(self):
        if getattr(self, "_startupClosed", False):
            return 0
        pending = list(self._startupActions)
        del self._startupActions[:]
        for callback, args in pending:
            callback(*args)
        return len(pending)

    def _requestStartupConnection(self, callback=None):
        """整次启动只受理一次「启动后连设备」，重复按不叠加。"""
        if self._startupConnectRequested:
            return False
        self._startupConnectRequested = True
        return self._runWhenStartupReady(callback or self._startupConnectDefault)

    def _startupConnectDefault(self):
        """没给回调时默认动作：开设备连接表单（原文接的是它自己的连接入口）。"""
        hook = getattr(self, "show_device_dialog", None)
        if callable(hook):
            hook()
            return True
        return False


def _startupNoop():
    """占位步骤（原文「主界面」那一步在复刻里界面早建好了）。"""
    return True
