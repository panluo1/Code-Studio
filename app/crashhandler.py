# -*- coding: utf-8 -*-
"""崩溃兜底与诊断日志（原程序 app/core/crash_handler.py，第 170 轮整只搬过来）。

原程序的入口脚本不在打包的 918 个模块里（它和 PYZ 并列放在归档里），所以
「谁调用 install_error_interceptors」在字节码里查不到——181 个 app/ 模块没有一处
提到 crash_handler。复刻因此按最自然的位置挂在 main() 开头（见 main.py 的注释）。

照抄的 13 个名字与首行（app/core/crash_handler.pyc，17 个 code 对象）：

    _CRASH_LOG_FILE = None                    第 25 行前后
    _PREVIOUS_QT_MESSAGE_HANDLER = None
    QT_MESSAGE_NAMES = {0: "QtDebugMsg", 1: "QtWarningMsg", 2: "QtCriticalMsg",
                        3: "QtFatalMsg", 4: "QtInfoMsg"}
    _IGNORED_QT_WARNINGS = {"QPixmap::scaled: Pixmap is a null pixmap"}
    _open_crash_log_file()                    第 31 行
    _write_crash_report(title, exctype, value, tb, extra_lines)   第 45 行
    _safe_log(level, message, *args)          第 74 行
    _show_error_dialog(title, error_text, log_path, fatal)        第 82 行
    _qt_message_level_name(msg_type)          第 116 行
    _should_ignore_qt_message(msg_type, message)                  第 124 行
    _install_warning_hook()                   第 138 行 → warning_hook 第 141 行
    _install_qt_message_handler()             第 154 行 → qt_message_handler 第 158 行
    install_exception_hook()                  第 202 行 → exception_hook 第 212 行
                                              threading_exception_hook 第 223 行
                                              unraisable_hook 第 244 行
    install_runtime_message_handlers()        第 263 行
    install_error_interceptors()              第 269 行
    __all__ = [install_exception_hook, install_runtime_message_handlers,
               install_error_interceptors]

两处刻意与原文不同，都写在这儿：
  1. 崩溃文件名原文是 ``LS_Code_crash_%Y-%m-%d_%H-%M-%S.log``，复刻跟 applog.py
     一样把产品名换成中性的 ``app-crash_...``（原程序的日志文件名也是那么换的）。
  2. 原程序的 logger 是那个第三方库的句柄，有 critical 这一档；复刻 applog.py 的
     _Logger 原本只有 debug/info/warning/error/success/exception，这一轮补上
     critical，否则 _safe_log("critical", …) 会静悄悄什么都不记。
"""

from __future__ import annotations

import faulthandler
import os
import sys
import threading
import traceback
import warnings
from datetime import datetime

from PyQt5.QtCore import QT_VERSION_STR, QTimer, qInstallMessageHandler
from PyQt5.QtWidgets import QApplication

from applog import get_log_dir, logger

# 崩溃日志句柄：只在第一次写的时候打开，之后一直复用（关掉或为空就重开一个）。
_CRASH_LOG_FILE = None
# 装上自己的 Qt 消息处理器之前，Qt 原来那个处理器的句柄，尾部还要转交给它。
_PREVIOUS_QT_MESSAGE_HANDLER = None

# 原程序用 QtMsgType 的 5 个枚举值（0..4）做键，值是给人看的名字。
QT_MESSAGE_NAMES = {
    0: "QtDebugMsg",
    1: "QtWarningMsg",
    2: "QtCriticalMsg",
    3: "QtFatalMsg",
    4: "QtInfoMsg",
}

# Qt 5.15 + Windows 上那条固定的噪音警告，丢掉不记（否则每次缩图都会写一行）。
_IGNORED_QT_WARNINGS = {
    "QPixmap::scaled: Pixmap is a null pixmap",
}


def _open_crash_log_file():
    """打开（或复用）崩溃日志文件，返回那个文件对象。"""
    global _CRASH_LOG_FILE
    if _CRASH_LOG_FILE is not None and not _CRASH_LOG_FILE.closed:
        return _CRASH_LOG_FILE
    log_dir = get_log_dir()
    os.makedirs(log_dir, exist_ok=True)
    filename = "app-crash_%s.log" % datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = os.path.join(log_dir, filename)
    # buffering=1 是行缓冲：异常退出时最后几行也不会丢。
    _CRASH_LOG_FILE = open(path, "a", encoding="utf-8", buffering=1)
    return _CRASH_LOG_FILE


def _write_crash_report(title, exctype=None, value=None, tb=None, extra_lines=None):
    """同步写入崩溃详情，尽量保证异常退出前能留下记录。返回日志文件路径。"""
    crash_file = _open_crash_log_file()
    crash_file.write("=" * 80 + "\n")
    crash_file.write("%s | %s\n" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), title))
    if extra_lines:
        for line in extra_lines:
            crash_file.write("%s\n" % (line,))
    if exctype is not None:
        crash_file.write("Exception type: %s\n"
                         % (getattr(exctype, "__name__", exctype),))
        if value is not None:
            crash_file.write("Exception value: %s\n" % (value,))
        crash_file.write("\n")
        crash_file.write("".join(traceback.format_exception(exctype, value, tb)))
        crash_file.write("\n")
    crash_file.flush()
    try:
        os.fsync(crash_file.fileno())
    except Exception:                                     # noqa: BLE001
        pass
    return crash_file.name


def _safe_log(level, message, *args):
    """记一行日志，但日志本身出错也不许把程序带崩。"""
    try:
        getattr(logger, level)(message, *args)
    except Exception:                                     # noqa: BLE001
        pass


def _show_error_dialog(title, error_text, log_path, fatal):
    """弹一个「确定」的提示框，告诉人日志存哪儿了；fatal 时顺手把程序关掉。"""
    app = QApplication.instance()
    if app is None:
        return
    try:
        from qfluentwidgets import MessageBox

        parent = QApplication.activeWindow()
        dialog = MessageBox(
            title,
            "%s\n\n诊断日志已保存到:\n%s\n请将日志发送给开发者以便排查。"
            % (error_text, log_path),
            parent,
        )
        dialog.yesButton.setText("确定")
        dialog.cancelButton.hide()
        dialog.exec()
        if fatal:
            QTimer.singleShot(0, app.quit)
    except Exception:                                     # noqa: BLE001
        # qfluentwidgets 起不来时退回 Qt 自带的框，至少让人看到日志路径。
        try:
            from PyQt5.QtWidgets import QMessageBox

            QMessageBox.critical(None, title,
                                 "%s\n\n诊断日志: %s" % (error_text, log_path))
        except Exception:                                 # noqa: BLE001
            pass


def _qt_message_level_name(msg_type):
    """把 Qt 的消息类型数字翻成名字；认不出就给 QtMsg(数字)。"""
    try:
        return QT_MESSAGE_NAMES.get(int(msg_type), "QtMsg(%s)" % (int(msg_type),))
    except Exception:                                     # noqa: BLE001
        return "QtMsg"


def _should_ignore_qt_message(msg_type, message):
    """这条 Qt 消息要不要丢：只丢 Qt 5.15 + Windows 上那条已知噪音。"""
    try:
        is_warning = int(msg_type) == 1
    except (TypeError, ValueError):
        return False
    return (
        sys.platform == "win32"
        and QT_VERSION_STR.startswith("5.15.")
        and is_warning
        and message in _IGNORED_QT_WARNINGS
    )


def _install_warning_hook():
    """接管 Python 的 warnings，让它们进日志而不是散在各处。"""
    def warning_hook(message, category, filename, lineno, file=None, line=None):
        text = warnings.formatwarning(message, category, filename, lineno, line).strip()
        _safe_log("warning", "Python warning: {}", text)
        if file is not None:
            try:
                file.write(text + "\n")
            except Exception:                             # noqa: BLE001
                pass

    warnings.showwarning = warning_hook
    warnings.simplefilter("default")


def _install_qt_message_handler():
    """接管 Qt 的 qDebug/qWarning/qCritical 输出，严重的那几条写崩溃日志。"""
    def qt_message_handler(msg_type, context, message):
        if _should_ignore_qt_message(msg_type, message):
            return
        level_name = _qt_message_level_name(msg_type)
        extra_lines = [
            "Qt message type: %s" % (level_name,),
            "Qt message: %s" % (message,),
            "Qt file: %s" % (getattr(context, "file", ""),),
            "Qt line: %s" % (getattr(context, "line", ""),),
            "Qt function: %s" % (getattr(context, "function", ""),),
            "Qt category: %s" % (getattr(context, "category", ""),),
        ]
        if int(msg_type) >= 2:
            log_path = _write_crash_report("Qt message: %s" % (level_name,),
                                           extra_lines=extra_lines)
            _safe_log("critical", "Qt {} captured, crash log: {}", level_name, log_path)
            if int(msg_type) == 2:
                _show_error_dialog("检测到 Qt 严重错误",
                                   "Qt 报告了严重错误:\n%s" % (message,),
                                   log_path, fatal=False)
            elif int(msg_type) == 3:
                _safe_log("critical",
                          "Qt fatal message may terminate the process immediately")
        elif int(msg_type) == 1:
            _safe_log("warning", "Qt warning: {}", message)
        else:
            _safe_log("info", "Qt message [{}]: {}", level_name, message)
        # 原来那个处理器照旧叫一遍，Qt 自己的输出不受影响。
        if callable(_PREVIOUS_QT_MESSAGE_HANDLER):
            try:
                _PREVIOUS_QT_MESSAGE_HANDLER(msg_type, context, message)
            except Exception:                             # noqa: BLE001
                pass

    global _PREVIOUS_QT_MESSAGE_HANDLER
    _PREVIOUS_QT_MESSAGE_HANDLER = qInstallMessageHandler(qt_message_handler)


def install_exception_hook():
    """装三个钩子：主线程未捕获异常、threading 线程异常、__del__ 里的 unraisable。"""
    try:
        # 段错误这类直接崩的，由 faulthandler 把 C 栈写进同一个日志文件。
        faulthandler.enable(_open_crash_log_file(), all_threads=True)
    except Exception as error:                            # noqa: BLE001
        _write_crash_report("启用 faulthandler 失败",
                            extra_lines=["Error: %s" % (error,)])

    def exception_hook(exctype, value, tb):
        log_path = _write_crash_report("未捕获主线程异常", exctype, value, tb)
        _safe_log("critical", "Unhandled exception captured, crash log: {}", log_path)
        _show_error_dialog("程序发生严重错误",
                           "软件遇到了无法继续处理的错误:\n%s" % (value,),
                           log_path, fatal=True)
        sys.__excepthook__(exctype, value, tb)

    def threading_exception_hook(args):
        exc_type = args.exc_type
        exc_value = args.exc_value
        exc_tb = args.exc_traceback
        log_path = _write_crash_report(
            "未捕获 threading.Thread 异常",
            exc_type,
            exc_value,
            exc_tb,
            extra_lines=["Thread: %s" % (getattr(args.thread, "name", "unknown"),)],
        )
        _safe_log("critical",
                  "Unhandled threading.Thread exception captured, thread: {}, "
                  "crash log: {}",
                  getattr(args.thread, "name", "unknown"), log_path)
        _show_error_dialog("检测到后台线程异常",
                           "后台线程抛出了未捕获异常:\n%s" % (args.exc_value,),
                           log_path, fatal=False)

    def unraisable_hook(args):
        log_path = _write_crash_report(
            "未捕获 unraisable 异常",
            args.exc_type,
            args.exc_value,
            args.exc_traceback,
            extra_lines=["Object: %r" % (args.object,)],
        )
        _safe_log("critical", "Unraisable exception captured, crash log: {}", log_path)

    sys.excepthook = exception_hook
    if hasattr(threading, "excepthook"):
        threading.excepthook = threading_exception_hook
    if hasattr(sys, "unraisablehook"):
        sys.unraisablehook = unraisable_hook


def install_runtime_message_handlers():
    """把 Python warnings 与 Qt 的输出都接到日志上。"""
    _install_warning_hook()
    _install_qt_message_handler()


def install_error_interceptors():
    """入口那一句：异常钩子 + 输出钩子。原程序由入口脚本调用（见模块说明）。"""
    install_exception_hook()
    install_runtime_message_handlers()


__all__ = [
    "install_exception_hook",
    "install_runtime_message_handlers",
    "install_error_interceptors",
]
