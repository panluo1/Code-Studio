# -*- coding: utf-8 -*-
"""监控面板的两个工作线程 —— 照原程序 app/core/workers/ 重建。

原文在 `app/_study/py/PYZ.pyz.modules/app/core/workers/`：

    monitor_worker.pyc        4 个代码对象；MonitorWorker 第 7 行、__init__ 第 12 行、run 第 18 行
    monitor_write_worker.pyc  5 个代码对象；MonitorWriteWorker 第 8 行、run 第 43 行

两个都是 QThread 子线程（后台跑，不卡界面），跑完用 pyqtSignal 把结果送回界面线程。

MonitorWorker 的两张信号（原文第 9、10 行）：

    data_fetched = pyqtSignal(str, object, float)   # 类型 / 数据 / 耗时(毫秒)
    error_occurred = pyqtSignal(str)                # 一句错话

原文 run 的顺序（逐条从字节码读出来的）：

    start_time = time.time()
    try:
        if not self.tool.support_type:                    # 28 行
            status = self.tool.read_support_type()
            if status != 200:
                msg = '连接失败或不支持: {status}'
                logger.error('MonitorWorker {类型} {msg}')
                self.error_occurred.emit(msg)
                return
        data = []
        数值寄存器   → tool.read_r_data()                  # 38 行
        位置寄存器   → tool.read_pr_data()
        字符串寄存器 → tool.read_sr_data()
        用户报警     → tool.read_user_alarm()
        FRAME_COMMENT   → tool.get_frames_comment_data()
        PAYLOAD_COMMENT → tool.get_payload_comment_data()
        变量监控     → 每条 definition 单独 try：                # 50-67 行
                         value = tool.get_var_value(prog_name, var_name)
                       except Exception: value = False
                       data.append({**definition,
                                    'value': '' if value is False else value,
                                    'error': value is False})
        其余         → tool.get_io_status_list(类型)         # 72 行
        if isinstance(data, int):                          # 75 行
            msg = '读取失败, 代码: {data}'
            logger.warning('监控工作线程 {类型} {msg}')
            self.error_occurred.emit(msg)
            return
        duration = (time.time() - start_time) * 1000       # 80 行
        self.data_fetched.emit(self.register_type, data, duration)
    except Exception as e:                                 # 84 行
        logger.error('监控采集异常 ({类型}): {e}')
        self.error_occurred.emit('采集异常: {e}')

MonitorWriteWorker 的两张信号（第 11、12 行）:

    write_succeeded = pyqtSignal(dict, float)   # 同一个 payload / 耗时
    write_failed = pyqtSignal(dict, str)        # 同一个 payload / 错话

两张信号都带同一个 payload（哪个监控位、哪一行、值），界面因此知道是哪一次写回失败。
`_check_write_response(response)`（第 21 行的 staticmethod）把控制器的回话翻成人话：

    response is False                      → (False, '机器人拒绝了写入请求')
    response == 504                        → (False, '当前机器人不支持该写入操作')
    response is None                       → (False, '写入失败，返回结果为空')
    status_code 有值且不是 200              → (False, '写入失败，HTTP 状态码: {code}')
    回文里有 'ERROR:' 或 'Unable to run program'
                                           → (False, 第一行；回文为空时 '机器人返回错误')
    其余                                   → (True, '')

run 里写的顺序：没给 write_func 就 write_failed(payload, '未提供可用的写入函数')；
调 write_func(index, value) 拿回话；_check_write_response 说不成就
write_failed(payload, 那句话)；成了就 write_succeeded(payload, 耗时)；
抛异常就 logger.exception('监控写回线程执行失败') 加 write_failed(payload, str(e))。

与原文不同的两处（都不改线程本身的行为）：

1. 原文自己 new 一个 FanucWebserverTool；复刻的工具由外面传进来（mainwindow 拿当前
   设备造 fanuc_registers.Registers），所以 tool / write_func 是参数。
2. 原文用 app.core.logger.logger 记日志；复刻没有这个模块，所以只有**给人看的错话**
   照抄，logger.error / logger.warning 那几行换成了注释。

还没搬的一块：原文的 tool.get_var_value(prog_name, var_name)（读一个变量的当前值）
在 fanuc 那几层里还没复刻，所以「变量监控」这一类的每一行现在都按原文的失败路径走成
'读取失败'（error=True），不是编一个假值。

    python monitorworker.py         # 自带自检，不需要机器人也不需要界面
"""

from __future__ import print_function

import time

from PyQt5.QtCore import QThread, pyqtSignal

import monitoritems

VARIABLE_MONITOR_TYPE = monitoritems.VARIABLE_MONITOR_TYPE

# 原文按中文类型名分派（run 第 37-48 行）。这里把「类型 → 方法名」写成表，
# 顺序与原文的 if / elif 链一致。
REGISTER_READERS = (
    (u"数值寄存器", "read_r_data"),
    (u"位置寄存器", "read_pr_data"),
    (u"字符串寄存器", "read_sr_data"),
    (u"用户报警", "read_user_alarm"),
    ("FRAME_COMMENT", "get_frames_comment_data"),
    ("PAYLOAD_COMMENT", "get_payload_comment_data"),
)


class MonitorWorker(QThread):
    u""" 采集工作线程 （原文 monitor_worker.py:8 的类说明）。"""

    data_fetched = pyqtSignal(str, object, float)
    error_occurred = pyqtSignal(str)

    def __init__(self, tool=None, register_type=u"", variable_definitions=None,
                 parent=None):
        super(MonitorWorker, self).__init__(parent)
        self.tool = tool
        self.register_type = register_type
        self.variable_definitions = list(variable_definitions or [])

    def run(self):
        start_time = time.time()
        try:
            if not self.tool.support_type:
                status = self.tool.read_support_type()
                if status != 200:
                    msg = u"连接失败或不支持: %s" % status
                    # 原文 logger.error('MonitorWorker %s %s' % (register_type, msg))
                    self.error_occurred.emit(msg)
                    return
            data = []
            if self.register_type == VARIABLE_MONITOR_TYPE:
                data = self._read_variables()
            else:
                data = self._read_rows()
            if isinstance(data, int):
                msg = u"读取失败, 代码: %s" % data
                # 原文 logger.warning('监控工作线程 %s %s' % (register_type, msg))
                self.error_occurred.emit(msg)
                return
            duration = (time.time() - start_time) * 1000
            self.data_fetched.emit(self.register_type, data, duration)
        except Exception as e:
            # 原文 logger.error('监控采集异常 (%s): %s' % (register_type, e))
            self.error_occurred.emit(u"采集异常: %s" % e)

    def _read_variables(self):
        """变量监控：一条 definition 一个值（原文 50-67 行）。"""
        data = []
        for definition in self.variable_definitions:
            prog_name = definition.get("prog_name", "")
            var_name = definition.get("var_name", "")
            try:
                value = self.tool.get_var_value(prog_name, var_name)
            except Exception as error:
                # 原文 logger.warning('读取变量监控失败: {} {}，错误: {}' …)
                value = False
            row = dict(definition)
            row.update({"value": "" if value is False else value,
                        "error": value is False})
            data.append(row)
        return data

    def _read_rows(self):
        """按类型调工具上的读法（原文 37-48、72 行）。"""
        for kind, method in REGISTER_READERS:
            if self.register_type == kind:
                return getattr(self.tool, method)()
        return self.tool.get_io_status_list(self.register_type)


class MonitorWriteWorker(QThread):
    u"""监控面板写回工作线程。"""

    write_succeeded = pyqtSignal(dict, float)
    write_failed = pyqtSignal(dict, str)

    def __init__(self, write_func=None, payload=None, index=0, value="",
                 parent=None):
        super(MonitorWriteWorker, self).__init__(parent)
        self.write_func = write_func
        self.payload = dict(payload or {})
        self.index = index
        self.value = value

    @staticmethod
    def _check_write_response(response):
        """控制器的回话 → (成功?, 给人看的那句话)。原文第 21-41 行。"""
        if response is False:
            return (False, u"机器人拒绝了写入请求")
        if response == 504:
            return (False, u"当前机器人不支持该写入操作")
        if response is None:
            return (False, u"写入失败，返回结果为空")
        status_code = getattr(response, "status_code", None)
        if status_code and status_code != 200:
            return (False, u"写入失败，HTTP 状态码: %s" % status_code)
        response_text = getattr(response, "text", "") or ""
        if "ERROR:" in response_text or "Unable to run program" in response_text:
            first_line = (response_text.strip().splitlines()[0]
                          if response_text.strip() else u"机器人返回错误")
            return (False, first_line)
        return (True, "")

    def run(self):
        start_time = time.time()
        try:
            if not self.write_func:
                self.write_failed.emit(self.payload, u"未提供可用的写入函数")
                return
            response = self.write_func(self.index, self.value)
            success, error_message = self._check_write_response(response)
            if not success:
                self.write_failed.emit(self.payload, error_message)
                return
            duration = (time.time() - start_time) * 1000
            self.write_succeeded.emit(self.payload, duration)
        except Exception as exc:
            # 原文 logger.exception('监控写回线程执行失败')
            self.write_failed.emit(self.payload, str(exc))


# ------------------------------------------------------------------ 自检
class _FakeResponse(object):
    def __init__(self, status_code=200, text=""):
        self.status_code = status_code
        self.text = text


class _FakeTool(object):
    """替身工具：只回放固定的数据，好在没有机器人时也把线程跑一遍。"""

    def __init__(self, support_type="DIN DOUT", data=None, status=None,
                 variable_failure=False):
        self.support_type = support_type
        self.data = data if data is not None else []
        self.status = status
        self.variable_failure = variable_failure
        self.called = []

    def read_support_type(self):
        self.called.append("read_support_type")
        return self.status if self.status is not None else 200

    def read_r_data(self):
        self.called.append("read_r_data")
        return self.data

    def read_pr_data(self):
        self.called.append("read_pr_data")
        return self.data

    def read_sr_data(self):
        self.called.append("read_sr_data")
        return self.data

    def read_user_alarm(self):
        self.called.append("read_user_alarm")
        return self.data

    def get_frames_comment_data(self):
        self.called.append("get_frames_comment_data")
        return self.data

    def get_payload_comment_data(self):
        self.called.append("get_payload_comment_data")
        return self.data

    def get_io_status_list(self, kind):
        self.called.append("get_io_status_list:%s" % kind)
        return self.data

    def get_var_value(self, prog_name, var_name):
        self.called.append("get_var_value:%s:%s" % (prog_name, var_name))
        if self.variable_failure:
            raise RuntimeError("变量不存在")
        return 7


def _selfcheck():
    """线程本身不联网也能验的部分：分派、出错文字、信号内容、写回判定。"""
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    failed = 0

    def check(label, got, want):
        if got == want:
            print(u"  好  %s" % label)
            return 0
        print(u"  错  %s：得到 %r，应该是 %r" % (label, got, want))
        return 1

    def collect(worker):
        """把两张信号收成两个列表，再同步跑一次 run()。"""
        seen = {"data": [], "error": []}
        worker.data_fetched.connect(
            lambda kind, data, duration: seen["data"].append((kind, data, duration)))
        worker.error_occurred.connect(lambda msg: seen["error"].append(msg))
        worker.run()
        return seen

    print(u"MonitorWorker")

    # 1) 数值寄存器：分派到 read_r_data，数据与类型原样发出，耗时为毫秒浮点。
    tool = _FakeTool(data=[("R[1]", "5", u"计数")])
    seen = collect(MonitorWorker(tool, u"数值寄存器"))
    failed += check(u"数值寄存器调 read_r_data", tool.called, ["read_r_data"])
    failed += check(u"数据原样发出",
                    seen["data"][0][:2], (u"数值寄存器", [("R[1]", "5", u"计数")]))
    failed += check(u"耗时是毫秒浮点", isinstance(seen["data"][0][2], float), True)
    failed += check(u"没有错话", seen["error"], [])

    # 2) 支持列表已有就不再问一次（原文 28 行的 if）。
    tool = _FakeTool(data=[])
    collect(MonitorWorker(tool, u"位置寄存器"))
    failed += check(u"support_type 有值时不重读", "read_support_type" in tool.called, False)
    tool = _FakeTool(support_type="", data=[])
    collect(MonitorWorker(tool, u"位置寄存器"))
    failed += check(u"support_type 空时先读", tool.called[0], "read_support_type")

    # 3) 支持列表读不到：'连接失败或不支持: 503'，而且不再往下读。
    tool = _FakeTool(support_type="", data=[], status=503)
    seen = collect(MonitorWorker(tool, u"数值寄存器"))
    failed += check(u"不支持时发错话",
                    seen["error"], [u"连接失败或不支持: 503"])
    failed += check(u"不支持时不读数据", tool.called, ["read_support_type"])

    # 4) 读失败返回状态码：'读取失败, 代码: 500'。
    tool = _FakeTool(data=500)
    seen = collect(MonitorWorker(tool, u"字符串寄存器"))
    failed += check(u"状态码当成失败", seen["error"], [u"读取失败, 代码: 500"])
    failed += check(u"失败时不发数据", seen["data"], [])

    # 5) 抛异常：'采集异常: ' + 那句异常文字。
    class _Broken(_FakeTool):
        def read_r_data(self):
            raise RuntimeError("断线了")
    seen = collect(MonitorWorker(_Broken(), u"数值寄存器"))
    failed += check(u"异常包成'采集异常: '", seen["error"], [u"采集异常: 断线了"])

    # 6) I/O 类型走汇总页那一支，类型名原样传下去。
    tool = _FakeTool(data=[("1", "ON", u"夹爪")])
    seen = collect(MonitorWorker(tool, "DIN"))
    failed += check(u"DIN 走 get_io_status_list", tool.called,
                    ["get_io_status_list:DIN"])

    # 7) 变量监控：成功一条 7，失败一条 error=True、value=''。
    tool = _FakeTool()
    seen = collect(MonitorWorker(
        tool, VARIABLE_MONITOR_TYPE,
        [{"prog_name": "P1", "var_name": "V1"}]))
    failed += check(u"变量值", seen["data"][0][1],
                    [{"prog_name": "P1", "var_name": "V1",
                      "value": 7, "error": False}])
    tool = _FakeTool(variable_failure=True)
    seen = collect(MonitorWorker(
        tool, VARIABLE_MONITOR_TYPE,
        [{"prog_name": "P1", "var_name": "V1"}]))
    failed += check(u"变量读失败是 error 行", seen["data"][0][1],
                    [{"prog_name": "P1", "var_name": "V1",
                      "value": "", "error": True}])
    failed += check(u"变量读失败不发错话", seen["error"], [])

    print(u"MonitorWriteWorker")

    # 8) 回话判定表，逐条对着原文。
    rows = [
        (False, (False, u"机器人拒绝了写入请求")),
        (504, (False, u"当前机器人不支持该写入操作")),
        (None, (False, u"写入失败，返回结果为空")),
        (_FakeResponse(500, ""), (False, u"写入失败，HTTP 状态码: 500")),
        (_FakeResponse(200, "ERROR: bad index"), (False, "ERROR: bad index")),
        (_FakeResponse(200, "Unable to run program"), (False, "Unable to run program")),
        (_FakeResponse(200, ""), (True, "")),
        (_FakeResponse(200, "OK"), (True, "")),
    ]
    for response, want in rows:
        failed += check(u"_check_write_response(%r)" % (response,),
                        MonitorWriteWorker._check_write_response(response), want)

    # 9) 没给写函数：write_failed 带 payload 与那句话。
    seen = {"ok": [], "fail": []}
    worker = MonitorWriteWorker(None, {"slot": "left"})
    worker.write_succeeded.connect(lambda p, d: seen["ok"].append((p, d)))
    worker.write_failed.connect(lambda p, m: seen["fail"].append((p, m)))
    worker.run()
    failed += check(u"没写函数就报错", seen["fail"],
                    [({"slot": "left"}, u"未提供可用的写入函数")])

    # 10) 写成功：payload 原样回来，耗时是毫秒浮点。
    calls = []

    def _write(index, value):
        calls.append((index, value))
        return _FakeResponse(200, "OK")

    seen = {"ok": [], "fail": []}
    worker = MonitorWriteWorker(_write, {"slot": "right"}, 3, "ON")
    worker.write_succeeded.connect(lambda p, d: seen["ok"].append((p, d)))
    worker.write_failed.connect(lambda p, m: seen["fail"].append((p, m)))
    worker.run()
    failed += check(u"写的下标与值", calls, [(3, "ON")])
    failed += check(u"成功带 payload", seen["ok"][0][0], {"slot": "right"})
    failed += check(u"成功不带错话", seen["fail"], [])

    # 11) 写函数抛异常：write_failed 带异常文字。
    def _boom(index, value):
        raise RuntimeError("没有这个信号")

    seen = {"ok": [], "fail": []}
    worker = MonitorWriteWorker(_boom, {"slot": "left"}, 1, "OFF")
    worker.write_succeeded.connect(lambda p, d: seen["ok"].append((p, d)))
    worker.write_failed.connect(lambda p, m: seen["fail"].append((p, m)))
    worker.run()
    failed += check(u"异常也走 write_failed", seen["fail"],
                    [({"slot": "left"}, "没有这个信号")])

    print(u"自检%s（%d 处不对）" % (u"通过" if not failed else u"失败", failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(_selfcheck())
