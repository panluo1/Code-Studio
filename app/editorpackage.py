# -*- coding: utf-8 -*-
"""编辑器包的「门面」：原文那三个对外名字，在复刻里指向哪。

对应原文 ``app/ui/components/editor/__init__.py``（406 字节、1 个代码对象）。那个文件
整份就是这个样子（名字与 ``__all__`` 三行是从它常量塔与名字表读出来的）：

    from .editor_manager import EditorManager
    from .editor_page import EditorPage
    from .editor_workspace import EditorWorkspace

    __all__ = ["EditorManager", "EditorPage", "EditorWorkspace"]

复刻是平铺的（没有子包），而且**不一定是三个类对三个类**：

* ``EditorManager`` → ``editor.EditorArea``。原文的 EditorManager 是个 QWidget，装着
  标签栏、几块面板和换皮三件事；复刻把能搬的部分拆给了 ``editortabsmixin`` /
  ``editormanager`` / ``editornavigation`` 三个 mixin，宿主统一是 ``EditorArea``。
* ``EditorPage`` → 没有单独的页类。原文每一页是一个 EditorPage，自己带着路由键、
  视图键等五个属性；复刻的「页」就是 EditorArea 里的一块面板配一个 ``CodeEditor``，
  那五个属性直接挂在面板上（见 ``editornavigation`` 的说明）。
* ``EditorWorkspace`` → 也是 ``EditorArea``。原文 ``editor_workspace.py`` 里那几支
  （比如 ``_rememberPreferredOpenTarget``）在复刻里并进了 EditorArea。

所以这个文件不搬类，只搬**导入面**：别处的代码想按原文那句
``from app.ui.components.editor import EditorManager`` 拿东西时，从
``editorpackage.EditorManager`` 拿到的就是复刻里真正干活的那个类。
用 PEP 562 的按需导入，免得 ``editor`` ↔ ``mainwindow`` 之间绕成循环。
"""
__all__ = ["EditorManager", "EditorPage", "EditorWorkspace"]

# 原文名 → (复刻里的类名, 在哪个模块, 说明)
PACKAGE_MAP = {
    "EditorManager": (
        "EditorArea", "editor",
        u"原文的 QWidget 宿主；标签、面板激活、换皮分别由三个 mixin 提供"),
    "EditorPage": (
        "EditorArea", "editor",
        u"没有独立的页类：一页 = 一块面板 + 一个 CodeEditor"),
    "EditorWorkspace": (
        "EditorArea", "editor",
        u"原文 editor_workspace.py 里那几支并进了 EditorArea"),
}


def __getattr__(name):
    if name not in PACKAGE_MAP:
        raise AttributeError("module %r has no attribute %r"
                             % (__name__, name))
    attr, module_name, _note = PACKAGE_MAP[name]
    import importlib

    module = importlib.import_module(module_name)
    return getattr(module, attr)


def __dir__():
    return sorted(list(globals().keys()) + list(PACKAGE_MAP.keys()))


def resolve(name):
    """原文名 → 复刻里那个类本身（``resolve("EditorManager")``）。"""
    return __getattr__(name)


def same_as_original_order():
    """``__all__`` 的顺序，原文就是这三个名字这个次序。"""
    return tuple(__all__)
