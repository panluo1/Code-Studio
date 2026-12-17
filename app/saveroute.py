# -*- coding: utf-8 -*-
"""远程程序「保存」这条线的话术与落盘动作。

原文 `app/core/controllers/save_operations.py`（15 个代码对象）的 `requestSaveFile`（第 14 行）
分两条路：

* 本地文件（`PREFIX_LOCAL` 开头）：拿到编辑器里的内容，`open(path, 'w', encoding='utf-8',
  newline='')` 写回去，再重置「已修改」标记，弹 `保存成功 / 已保存到本地`；出错弹 `保存失败`。
* 机器人上的程序：`basename` 当 route_key，弹 `SaveFormatDialog`，按 `selected_format` 分三支
  —— `FORMAT_TP` 走 `_saveRemoteTpFile`、`FORMAT_ALL` 走 `_saveAllRemoteFiles`、
  其余（`FORMAT_LS`）走「编辑器里有内容就写文件，没打开就静默下载再导出」。

这个文件只放**字面**和**不碰界面的落盘动作**，问路径、弹提示都由 `mainwindow.py` 做，
这样自检套件不用连机器人也能跑。每句中文都能在上面的证据里对上。
"""
from __future__ import print_function

import io
import os

# —— 问路径时用的标题与过滤器（原文 requestSaveFile / _saveRemoteTpFile 里的字面）——
SAVE_TITLE = u"保存文件"
LS_FILTER = u"LS Program (*.ls);;All Files (*)"
TP_FILTER = u"TP Program (*.tp);;All Files (*)"
DIR_TITLE = u"选择保存位置"

# —— 落盘用的后缀（原文拼路径时用 '.ls' / '.tp'）——
LS_SUFFIX = u".ls"
TP_SUFFIX = u".tp"

# —— 提示条上的话（原文 InfoBar 的 title / content）——
NOT_OPEN_TITLE = u"无法保存"
NOT_OPEN_TEXT = u"文件 %s 未在编辑器中打开，无法执行保存操作。"
SAVED_TITLE = u"保存成功"
SAVED_TEXT = u"文件已保存至: %s"
FAIL_TITLE = u"保存失败"
BUSY_TITLE = u"正在保存"
BUSY_TEXT = u"正在从机器人下载 %s..."
TP_NEED_DEVICE_TITLE = u"无法保存 TP"
TP_NEED_DEVICE_TEXT = u"请先连接机器人后再保存 TP 程序。"
ALL_NEED_DEVICE_TITLE = u"无法保存全部"
ALL_NEED_DEVICE_TEXT = u"请先连接机器人后再同时保存 LS 和 TP 程序。"
LS_NEED_DEVICE_TITLE = u"无法保存 LS"
LS_NEED_DEVICE_TEXT = u"请先连接机器人。"
OVERWRITE_TITLE = u"确认覆盖"
OVERWRITE_PREFIX = u"目标目录中已存在 "
OVERWRITE_SUFFIX = u"，是否覆盖？"
OVERWRITE_OK = u"覆盖"
OVERWRITE_CANCEL = u"取消"
LS_SAVED_PREFIX = u"LS 已保存至 "
TP_START_FAILED = u"，但 TP 下载启动失败: "

# —— 原文几个函数的 docstring，照抄过来当说明（不是给用户看的）——
DOC_TP = u"选择目标路径后，从机器人下载同名 TP 二进制程序。"
DOC_ALL = u"将当前 LS 内容和机器人中的同名 TP 保存到同一目录。"
DOC_LS_DOWNLOAD = u"未打开的 LS 静默下载后导出，不创建编辑器标签或依赖缓存。"


def stem_of(name):
    """`X.LS` / `X.ls` / `X` 都变 `X`（原文用 `os.path.splitext` 取主名）。"""
    return os.path.splitext(os.path.basename(str(name)))[0]


def ls_target(directory, name):
    """同目录下的 `<主名>.ls`。"""
    return os.path.join(directory, stem_of(name) + LS_SUFFIX)


def tp_target(directory, name):
    """同目录下的 `<主名>.tp`。"""
    return os.path.join(directory, stem_of(name) + TP_SUFFIX)


def write_text(path, content):
    """按原文的写法落盘：utf-8、不转换换行（`newline=''`），写完不额外加东西。"""
    handle = io.open(path, "w", encoding="utf-8", newline="")
    try:
        handle.write(content)
    finally:
        handle.close()
    return path


def write_bytes(path, blob):
    """TP 是二进制，原样写出去。"""
    handle = io.open(path, "wb")
    try:
        handle.write(blob)
    finally:
        handle.close()
    return path


def existing(paths):
    """这些路径里已经存在的那些（原文用它决定要不要问「确认覆盖」）。"""
    return [path for path in paths if os.path.exists(path)]


def overwrite_text(paths):
    """`目标目录中已存在 a、b，是否覆盖？`"""
    return (OVERWRITE_PREFIX
            + u"、".join(os.path.basename(path) for path in paths)
            + OVERWRITE_SUFFIX)
