# -*- coding: utf-8 -*-
"""编辑器标签关闭流程中的无界面辅助逻辑。

照原程序 `app/ui/components/editor/tab_lifecycle.py`（3,578 字节 / 7 个代码对象，
其中 2 个是 `recovery_path_texts` 里那个生成器表达式与排序用的 lambda）重建。
原文这一块**不碰 Qt、不碰界面**，四个函数全是纯逻辑，路径来源都用回调传进来 ——
所以它能在自检里直接跑，不需要窗口。

原文的四个函数（第一行行号 / `co_code` 字节数 / 入参个数 / 局部变量个数，都是用
`_study/tmp60/_dp90.py` 读 marshal 字段读出来的，没有反汇编）：

======================  ====  ====  ====  ====  ==========================
函数                    行    co_code  入参  局部  干什么
======================  ====  ====  ====  ====  ==========================
descending_tab_indexes   12     98      2     3   从尾到头的标签索引，跳过要留的那个
parse_remote_route       19     26      2     2   校验远程 route，拆成（身份, 文件名）
recovery_path_texts      24    514      5    14   上传失败提示里的缓存路径 + 最近历史备份
remote_cache_paths       55    256      3     7   关掉最后一个远程视图要清的 LS/TP 缓存
======================  ====  ====  ====  ====  ==========================

原文从 `app.core.app_paths` 一次导入了两个名字：`parse_remote_route` 与
`parse_device_remote_route`；真正被调用的是后者。复刻这边的 `apppaths` 只有一个
`parse_remote_route`（它扮演的就是原文 `parse_device_remote_route` 的角色），
所以这一层只多做一件事：原文注解写的是 `tuple[str, str] | None`，而
`apppaths.parse_remote_route` 不是远程时回 `(None, None)`，这里统一成 `None`。

写清楚哪几句是推的：

* `descending_tab_indexes` 的行为是确定的（从尾到头、跳过 keep_index）；常量池里的那个
  `0` 只能猜是 `tab_count <= 0` 的早退 —— 写不写结果一样，所以不影响行为。
* `recovery_path_texts` 的返回值形状是确定的（两段 `str`，或者 `None`）：原文这一段的
  常量池里**一条格式串都没有**，说明返回的就是路径本身，不是拼出来的句子。
  缓存那一段拿原始文件名（带扩展名），历史那一段拿去掉扩展名的程序名 —— 依据只有
  名字表里的 `splitext` 与常量池那个 `0`，所以这一处是**推断**：设备历史目录的布局是
  `<history>/<身份>/<程序名>/<时间戳>/<文件>`，与复刻 `apppaths.device_history_dir`
  的形状一致。
  再往下一层，「时间戳目录按名字倒序找，第一个存在的就是最近的」同样是**推断** ——
  `iterdir` / `is_dir` / `sorted` / `key, reverse` / `exists` 摆在一起只能读出这个意思；
  备份文件到底叫什么名字，常量池里没有字符串可对证，所以复刻按「先找与原文件同名的，
  再找去掉扩展名的同名文件」两试。
* `remote_cache_paths` 的 `lower` / `endswith` 与 `'.ls'` / `'.tp'` 两个常量摆在一起，
  说明原文拿路由里文件名的后缀当闸；复刻按同样的闸写，返回两条缓存路径。
"""
import os

from pathlib import Path

import apppaths

# 原文从 app.core.app_paths 只导入了 parse_device_remote_route 这一个名字，前缀常量
# 不在它的名字表里；复刻的 apppaths.parse_remote_route 必须拿到真前缀才能比，所以
# 这一层用模块常量兜底（见 parse_remote_route 的说明）。
REMOTE_ROUTE_PREFIX = apppaths.REMOTE_ROUTE_PREFIX


def descending_tab_indexes(tab_count, keep_index):
    """返回从尾到头的标签索引，便于关闭标签时避免索引位移。"""
    if tab_count <= 0:
        return []
    return [index for index in range(tab_count - 1, -1, -1) if index != keep_index]


def parse_remote_route(route_key, remote_prefix=None):
    """解析并校验远程设备身份 route。"""
    if remote_prefix is None:
        remote_prefix = REMOTE_ROUTE_PREFIX
    parsed = apppaths.parse_remote_route(route_key, remote_prefix)
    if not parsed or parsed[0] is None:
        return None
    return parsed


def recovery_path_texts(route_key, remote_prefix, filename, cache_path, history_dir):
    """计算上传失败提示中使用的缓存和最近历史备份路径。"""
    parsed = parse_remote_route(route_key, remote_prefix)
    if parsed is None:
        return None
    ip, _ = parsed
    cache_text = str(Path(os.path.abspath(str(cache_path(ip, filename)))))
    # 历史目录按「程序名」取，不带扩展名 —— 原文这一段的 splitext 与那个 0 只能这么读：
    # 设备历史目录的布局是 <history>/<身份>/<程序名>/<时间戳>/<文件>。
    history_base = Path(os.path.abspath(
        str(history_dir(ip, os.path.splitext(filename)[0]))))
    subdirs = []
    if history_base.is_dir():
        # 原文这里是一个生成器表达式（转储里第 42 行单有一个 <genexpr> 代码对象），
        # 排序的 key 是第 43 行那个 <lambda>。
        subdirs = sorted((item for item in history_base.iterdir() if item.is_dir()),
                         key=lambda item: item.name, reverse=True)
    history_text = str(history_base)
    for subdir in subdirs:
        candidate = (subdir / filename).absolute()
        if not candidate.exists():
            candidate = (subdir / os.path.splitext(filename)[0]).absolute()
        if candidate.exists():
            history_text = str(candidate)
            break
    return (cache_text, history_text)


def remote_cache_paths(route_key, remote_prefix, cache_path):
    """返回关闭最后一个远程 LS 视图时需要清理的 LS/TP 缓存路径。"""
    parsed = parse_remote_route(route_key, remote_prefix)
    if parsed is None:
        return []
    ip, filename = parsed
    if not filename.lower().endswith(".ls") and not filename.lower().endswith(".tp"):
        return []
    stem = os.path.splitext(filename)[0]
    return [Path(cache_path(ip, stem + ".ls")), Path(cache_path(ip, stem + ".tp"))]
