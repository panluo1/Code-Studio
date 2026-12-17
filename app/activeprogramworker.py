"""按需读取活动程序：机器人正在跑哪几个程序、示教器当前又是哪一个。

读自原程序 ``app/core/workers/active_program_worker.py``（.pyc 里 <module> 第 1 行，
模块级 1 个函数 + 1 个 lambda + 一个 QThread 子类，共 8 个 code 对象、120 行）。
原文自己的说明是：「按需读取活动程序，整个流程只使用读取接口。」

这一支不轮询、不缓存，就是「点一下问一次」：两条路各读一遍——
``get_prgstate_tp_tasks()`` 读 PRGSTATE 里的 TP 任务表（RUNNING / PAUSED / HELD），
``get_var_value("*SYSTEM*", …)`` 读示教器画面上的三个系统变量
（``$SHELL_WRK.$ROUT_NAME`` 与两个备用的 ``$UI_CURSCRN[n,1].$SP_ID`` / ``$UI_DEFPROG[n]``）。
两路结果按程序名合成一行，状态用「；」串起来；读失败只记一句提示，绝不让整次读取失败。

复刻与原文的对应关系（只有导入名换了，函数与常量逐字一致）：

* 原文第 5 行 ``from app.core.fanuc.fanuc_webserver_tool import FanucWebserverTool``；
  复刻里同一个类叫 ``device.WebTool``（见 device.py 第 483 行那段说明），这里按原文的
  名字绑一下，测试要换掉它时换的就是这个名字。
* 原文一次读到的 ``server`` 由 ``run`` 里自己建：``FanucWebserverTool("ip:port",
  karel_user, karel_password)``。复刻照抄，所以 ``ActiveProgramWorker`` 只要一个设备配置
  就能自己连。

原文的调用点（字节码里点名的地方）只有一处：
``ui/main_window_parts/mainwindow_quick_open.py`` 的
``QuickOpenMixin._queryQuickOpenActivePrograms``（第 136 行起线程，第 159 行的 ``finished``
把结果并进快速打开列表）。复刻同名方法在 mainwindow.py，第 172 轮接上了它。
"""
from __future__ import annotations

from PyQt5.QtCore import QThread, pyqtSignal

import device


#: 原文的 FanucWebserverTool；复刻同一个类在 device.py（第 483 行）。
FanucWebserverTool = device.WebTool

__all__ = [
    "ActiveProgramWorker",
    "read_active_programs",
]


def read_active_programs(server, cancelled=lambda: False):
    """问控制器「现在在跑什么」，返回（程序表, 出错说明）。（原文第 8 行）

    ``cancelled`` 是每读一步都会问一句的回调：真了就地收手，已经读到的照样返回。
    程序表每条形如 ``{"program": "MAIN", "status": "运行中 · 任务 1；示教器当前"}``。
    """
    if cancelled():
        return [], ""
    programs = {}
    errors = []

    def add(program, label):
        """一条程序记进表里：去空白、去引号、转大写、去后缀。（原文第 14 行）"""
        name = str(program or "").strip().strip('"').upper()
        if name.endswith((".LS", ".TP")):
            name = name.rsplit(".", 1)[0]
        # 控制器有时回 "-" 之类的占位，不算程序名。
        if not name or name.startswith("-"):
            return
        labels = programs.setdefault(name, [])
        if label not in labels:
            labels.append(label)

    try:
        tasks = server.get_prgstate_tp_tasks()
        for task in tasks:
            # 控制器只回英文代号，界面要中文；HELD 跟 PAUSED 一样显示「已暂停」。
            state = {"RUNNING": "运行中", "PAUSED": "已暂停",
                     "HELD": "已暂停"}.get(task.get("status"))
            if not state:
                continue
            add(task.get("current_program"),
                f"{state} · 任务 {task['task_no']}")
    except Exception:                                   # noqa: BLE001
        # 原文第 32 行：任务表读不到只记一句，示教器那条路还要接着走。
        errors.append("任务状态读取失败")

    def read(var_name, label):
        """读一个系统变量，读不到就记一句提示、返回 None。（原文第 34 行）"""
        if cancelled():
            return None
        try:
            value = server.get_var_value("*SYSTEM*", var_name)
        except Exception:                               # noqa: BLE001
            value = False
        # 原文两种都当失败：抛错记下的 False，和控制器回的 None。
        if value is False or value is None:
            errors.append(f"{label}读取失败")
            return None
        return str(value).strip()

    main = read("$SHELL_WRK.$ROUT_NAME", "示教器主画面")
    if main:
        add(main, "示教器当前")
    # 第 1、2 号画面才有备用程序：屏幕号是 64 的那一屏才去问 $UI_DEFPROG。
    for index, label in ((1, "示教器第二画面"), (2, "示教器第三画面")):
        if cancelled():
            break
        screen = read(f"$UI_CURSCRN[{index},1].$SP_ID", label)
        if screen != "64":
            continue
        program = read(f"$UI_DEFPROG[{index}]", label)
        if not program:
            continue
        add(program, label)
    return ([{"program": name, "status": "；".join(labels)}
             for name, labels in programs.items()],
            "；".join(errors))


class ActiveProgramWorker(QThread):
    """一次性的读取线程：连一次、读一遍、发一个信号就完。（原文第 61 行）"""

    #: 原文第 62 行 ``resultReady = pyqtSignal(list, str)``：程序表 + 出错说明。
    resultReady = pyqtSignal(list, str)

    def __init__(self, device):
        super().__init__()
        self.device = device

    def run(self):
        """原文第 68 行：先看有没有被打断，再连、再读，最后才发信号。"""
        if self.isInterruptionRequested():
            return
        try:
            # 原文第 71 行：host 是 "ip:port" 一整串，跟连接流程那处一样。
            server = FanucWebserverTool(f"{self.device.ip}:{self.device.web_port}",
                                        self.device.karel_user,
                                        self.device.karel_password)
            if self.isInterruptionRequested():
                return
            entries, error = read_active_programs(server,
                                                  self.isInterruptionRequested)
        except Exception:                               # noqa: BLE001
            # 原文第 76 行：连不上只回这一句，界面上照旧把列表清空。
            entries, error = [], "活动程序读取失败，请检查设备连接和 HTTP 访问权限"
        if not self.isInterruptionRequested():
            self.resultReady.emit(entries, error)
