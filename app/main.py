"""Entry point.

    python main.py                     start the editor
    python main.py --screenshot shot.png   draw the window, save a picture, exit
    python main.py --screenshot shot.png --size 1799x1199   … at one of the
                                       sizes the reference pictures were taken at
                                       (see refshots.py)
    python main.py --console               also print the run log to this terminal
"""

import os
import sys

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication

import refshots
import theme

SCREENSHOT_FRAMES = 120


# 复刻新增：「重启并终端输出日志」（原程序 setting_interface.py:411）会开一个新终端，
# 在里面带 --console 再启动一次程序，于是日志一行行打在那个窗口里——
# 原程序是靠 PowerShell 跟读日志文件达到同样效果的，见 MECHANICS §24。
def console_requested(argv):
    return "--console" in argv


def parse_screenshot(argv):
    for index, item in enumerate(argv):
        if item == "--screenshot" and index + 1 < len(argv):
            return argv[index + 1]
    return None


def parse_size(argv):
    """--size 宽x高：按参考图那种尺寸开窗（见 refshots.py）；不写就是窗口自己那一张。"""
    for index, item in enumerate(argv):
        if item == "--size" and index + 1 < len(argv):
            return read_size(argv[index + 1])
    return None


def read_size(text):
    """把 `1799x1199` 读成 (1799, 1199)；也可以写参考图的名字（`ref4`、`picture-4.png`）。读不出、或者小到不像个窗口，就返回 None。"""
    named = refshots.size_by_name(text)
    if named is not None and named[0] >= 640 and named[1] >= 480:
        return named
    parts = text.lower().split("x")
    if len(parts) != 2:
        return None
    try:
        width, height = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if width < 640 or height < 480:
        return None
    return width, height


def check_on_start_enabled():
    """启动时要不要自己去读一次更新？默认不要：什么都不发、也不弹窗。"""
    try:
        import config as appconfig
        return bool(appconfig.get("Update/CheckOnStartup", False))
    except Exception:
        return False

def main():
    # 第 170 轮：崩溃兜底（原文 app/core/crash_handler.py，复刻 crashhandler.py）。
    # 原程序的调用点在入口脚本里，那份脚本没跟着 PYZ 一起拆出来（拆出的 181 个
    # 模块里没有一处 import crash_handler），所以这里按最自然的位置挂：一起手就装，
    # 之后 Qt 的严重消息、Python warnings、未捕获异常都会写进 logs/app-crash_*.log。
    import crashhandler
    crashhandler.install_error_interceptors()
    screenshot = parse_screenshot(sys.argv[1:])
    # 界面缩放 (Appearance/DpiScale)：Qt 只在建 QApplication 之前认这个变量，
    # 所以它和原程序一样，改完要重新打开程序才生效。
    try:
        import config as appconfig
        factor = appconfig.dpi_factor()
        if factor != 1.0 and not screenshot:
            os.environ["QT_SCALE_FACTOR"] = repr(factor)
    except Exception:
        pass
    if console_requested(sys.argv[1:]):
        import applog
        applog.CONSOLE = True

    app = QApplication(sys.argv)
    app.setApplicationName("Code Studio")
    app.setStyle("Fusion")
    app.setFont(theme.ui_font(9))

    from mainwindow import MainWindow

    window = MainWindow()
    size = parse_size(sys.argv[1:])
    if size:
        # 第 124 轮：参考图是 1799×1199 与 2560×1528 拍的，复查时按它们的尺寸开窗
        window.resize(size[0], size[1])
    if screenshot:
        # keep the picture independent of what the person is doing: never take focus,
        # and stay behind other windows while the frames are drawn
        window.setAttribute(Qt.WA_ShowWithoutActivating, True)
        window.setWindowFlag(Qt.WindowStaysOnBottomHint, True)
    window.show()

    if screenshot:
        path = os.path.abspath(screenshot)
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
        ticks = {"frames": 0}

        def tick():
            ticks["frames"] += 1
            window.update()
            app.processEvents()
            if ticks["frames"] < SCREENSHOT_FRAMES:
                return
            timer.stop()
            # 第 98 轮：主窗现在有启动步骤（app/startup.py），顶栏动作在就绪前是灰的。
            # 拍照拍的是「已就绪的窗口」，所以抓图前把闸放行（幂等，已就绪就什么都不做）。
            if getattr(window, "_startupReady", True) is False:
                window._finishStartup()
                app.processEvents()
            pixmap = window.grab()   # 第 98 轮：见上（抓图前把启动闸放行）
            if pixmap.save(path, "PNG"):
                print("screenshot saved: %s (%dx%d)" % (path, pixmap.width(),
                                                         pixmap.height()))
                code = 0
            else:
                print("screenshot failed: %s" % path)
                code = 1
            app.exit(code)

        timer = QTimer()
        timer.setInterval(16)
        timer.timeout.connect(tick)
        timer.start()
        return app.exec_()

    # 启动时不自己去读更新、也不弹任何窗：设置里的「启动时检查更新」默认是关的。
    # 想让它一启动就问一次，把它打开，或者在状态栏点那个 ⟳ 手动检查。
    if check_on_start_enabled():
        QTimer.singleShot(1500, lambda: window._runWhenStartupReady(
            lambda: window.updater.check(manual=False)))
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
