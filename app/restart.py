# -*- coding: utf-8 -*-
"""「重启并终端输出日志」（原程序 app/ui/settings/setting_interface.py:411 起）。

原程序的做法分三步（第 411、442、453、474、480、484、542、549 行）：

1. 弹一句确认，问「软件将立即重启，并在新的终端窗口中输出日志，是否继续？」；
2. 拼一条命令行：``cmd.exe /c start "程序名 Logs" /D %TEMP% powershell.exe
   -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "<一段脚本>"``；
3. 那段 PowerShell 脚本先设一个「强制写日志」的环境变量，再启动程序本体，
   然后坐在原地跟读日志文件（先等它出现，再 ``Get-Content -Tail 200``，
   之后按偏移量把新写进去的部分一行行打出来），程序一退出这个窗口再停 3 秒。

这一轮（第 28 轮）把第 2、3 步照原文重写：以前复刻是「让新终端直接显示进程自己的
输出」，没有那段跟读脚本。原文的常量池读出来是上面这些字面量，所以下面拼出来的
字符串顺序、开关、引号规矩都与原文一致。

**换了名字的地方**（原程序属于别人，复刻不抄它的品牌）：

- 窗口标题、脚本里两句 ``Write-Host``、日志文件过滤串，都用复刻自己的名字；
- 「强制写日志」的环境变量改名成 ``applog.FORCE_LOG_ENV``（原文那个名字整包
  918 个模块里没有任何一处读它，复刻这一版是真读，见 applog.py）；
- 日志目录：原文算的是 ``os.path.join(当前工作目录, '.log')``（第 453 行常量池里
  那个 ``'.log'``），复刻的日志一直写在 ``applog.log_dir()``（程序目录下的
  ``logs``），这里就跟真实目录走，否则那个窗口永远等不到文件。
"""

import os
import sys

import applog
import config

# ---- 确认框（第 411 行常量池）------------------------------------------
TITLE = "重启软件"
CONTENT = "软件将立即重启，并在新的终端窗口中输出日志，是否继续？"
YES = "立即重启"
CANCEL = "取消"

# ---- 提示（同一处常量池）----------------------------------------------
LOG_LINE = "准备重启软件，并在新终端窗口中输出日志"
FAILED_TITLE = "重启失败"
FAILED_DETAIL = "启动新终端失败"
FAILED_FMT = "重启软件失败: {}"

# ---- 命令行（第 442 / 453 行常量池）------------------------------------
CONSOLE_FLAG = "--console"
# 原文第 442 行那个 frozenset：重启时先把这三个参数剔掉，再按需补一个 --console
STRIP_FLAGS = frozenset(("-c", CONSOLE_FLAG, "-debug"))
SHELL = "cmd.exe"
SHELL_SWITCH = "/c"
START = "start"
WORK_DIR_SWITCH = "/D"
POWERSHELL = "powershell.exe"
PS_FLAGS = ("-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command")

# 原程序的窗口标题是「自家名字 + Logs」，这里换成复刻自己的程序名
WINDOW_TITLE = "%s Logs" % config.APP_NAME

# 复刻新增：日志目录里要跟读哪些文件（原文是「程序名_*.log」，复刻的日志叫 app-YYYYMMDD.log）
LOG_FILTER = "app-*.log"

# 复刻新增：脚本里两句话原文带自家名字，这里换成中性说法
HELLO_LINE = "Starting debug session..."
WAITING_LINE = "Waiting for log file..."
SHOWING_PREFIX = "Showing: "
MISSING_PREFIX = "No log file found in "
BYE_LINE = "The program has exited. Log viewer will close shortly."

# 原文脚本里那几个数字：等文件最多 80 次、每次 250 毫秒、回看 200 行、
# 之后每 500 毫秒看一次、退出后再等 3 秒
WAIT_TRIES = 80
WAIT_STEP_MS = 250
TAIL_LINES = 200
POLL_MS = 500
BYE_SECONDS = 3

ENV_HEAD = ("$ErrorActionPreference = 'Continue'; $env:%s = '1'; $logDir = "
            % applog.FORCE_LOG_ENV)


def quote_windows_arg(value):
    """原文第 542 行：含空格、制表符或双引号才加引号，内部的双引号写成 \\" 。"""
    value = str(value)
    if any(char in " \t\"" for char in value):
        return "\"" + value.replace("\"", "\\\"") + "\""
    return value


def quote_powershell_string(value):
    """原文第 549 行：用单引号包住，内部的单引号写成两个。"""
    return "'" + str(value).replace("'", "''") + "'"


def runtime_working_dir():
    """原文第 474 行：打包后的程序取 exe 所在目录，否则就是当前目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.getcwd()


def terminal_working_dir():
    """原文第 480 行：终端在 %TEMP% 里开（没有就用当前目录）。"""
    return os.path.abspath(os.environ.get("TEMP") or os.getcwd())


def build_command(enable_console=False):
    """原文第 442 行 ``_buildRestartCommand``：返回 ``(程序, 参数)``。

    先把 -c / --console / -debug 剔掉（免得越重启参数越多），要的话补一个
    --console；没打包时把入口脚本的绝对路径放在最前面，打包后直接跑 exe。
    """
    arguments = []
    for arg in sys.argv[1:]:
        if arg not in STRIP_FLAGS:
            arguments.append(arg)
    if enable_console:
        arguments.append(CONSOLE_FLAG)
    program = sys.executable
    script_path = os.path.abspath(sys.argv[0])
    if not getattr(sys, "frozen", False):
        arguments = [script_path] + arguments
    return program, arguments


def build_powershell_log_command(program, arguments, working_dir, log_dir):
    """原文第 484 行 ``_buildPowerShellLogCommand``：那段跟读日志的脚本。"""
    quoted_program = quote_powershell_string(program)
    quoted_working_dir = quote_powershell_string(working_dir)
    quoted_log_dir = quote_powershell_string(log_dir)
    quoted_arguments = ", ".join(quote_powershell_string(arg) for arg in arguments)
    return (
        ENV_HEAD
        + quoted_log_dir
        + "; New-Item -ItemType Directory -Force -Path $logDir | Out-Null; Write-Host '"
        + HELLO_LINE
        + "'; $argList = @("
        + quoted_arguments
        + "); $app = Start-Process -FilePath "
        + quoted_program
        + " -ArgumentList $argList -WorkingDirectory "
        + quoted_working_dir
        + " -PassThru; Write-Host '"
        + WAITING_LINE
        + "'; $log = $null; for ($i = 0; $i -lt "
        + str(WAIT_TRIES)
        + "; $i++) { $log = Get-ChildItem -Path $logDir -Filter '"
        + LOG_FILTER
        + "' -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime"
        " -Descending | Select-Object -First 1; if ($log) { break };"
        " Start-Sleep -Milliseconds "
        + str(WAIT_STEP_MS)
        + "; }; if (-not $log) { Write-Host ('"
        + MISSING_PREFIX
        + "' + $logDir); while (-not $app.HasExited) { Start-Sleep -Milliseconds "
        + str(POLL_MS)
        + " }; exit }; Write-Host ('"
        + SHOWING_PREFIX
        + "' + $log.FullName); Get-Content -Path $log.FullName -Tail "
        + str(TAIL_LINES)
        + " -ErrorAction SilentlyContinue; $offset = (Get-Item -Path $log.FullName).Length;"
        " while (-not $app.HasExited) { Start-Sleep -Milliseconds "
        + str(POLL_MS)
        + "; $item = Get-Item -Path $log.FullName -ErrorAction SilentlyContinue;"
        " if (-not $item) { continue }; if ($item.Length -lt $offset) { $offset = 0 };"
        " if ($item.Length -gt $offset) { $stream = [System.IO.File]::Open($item.FullName,"
        " 'Open', 'Read', 'ReadWrite'); $reader = $null; try {"
        " [void]$stream.Seek($offset, 'Begin'); $reader ="
        " [System.IO.StreamReader]::new($stream, [System.Text.Encoding]::UTF8);"
        " $text = $reader.ReadToEnd(); if ($text) { Write-Host -NoNewline $text };"
        " $offset = $stream.Position } finally { if ($reader) { $reader.Dispose() };"
        " $stream.Dispose() } } }; Write-Host ''; Write-Host '"
        + BYE_LINE
        + "'; Start-Sleep -Seconds "
        + str(BYE_SECONDS)
    )


def build_terminal_command():
    """原文第 453 行 ``_buildRestartTerminalCommand``：返回 ``(程序, 参数)``。"""
    program, arguments = build_command(enable_console=True)
    working_dir = runtime_working_dir()
    folder = terminal_working_dir()
    log_dir = applog.log_dir()
    ps_command = build_powershell_log_command(program, arguments, working_dir, log_dir)
    return SHELL, ([SHELL_SWITCH, START, WINDOW_TITLE, WORK_DIR_SWITCH, folder, POWERSHELL]
                   + list(PS_FLAGS) + [ps_command])


def launch():
    """真的去开那个终端。成功返回 ``(指令文字, "")``，失败返回 ``("", 错误)``。"""
    from PyQt5.QtCore import QProcess

    program, arguments = build_terminal_command()
    text = "%s %s" % (program, " ".join(arguments))
    try:
        started = QProcess.startDetached(program, arguments, os.getcwd())
    except Exception as error:            # 原程序在起不来时抛 RuntimeError
        return "", str(error)
    if not started:
        return "", FAILED_DETAIL
    return text, ""
