# -*- coding: utf-8 -*-
"""语法规则编辑器使用的数据处理辅助函数 —— 原文 `app/ui/syntax_rule_data.py`（第 107 轮搬）。

原文那个模块自己就把用途写在第一行：这些函数不依赖 Qt，便于在界面外测试规则文件的
兼容行为。所以整份文件里没有界面、没有网络、没有线程 —— 只有 3 张常量表 + 6 个纯函数：

  DEFAULT_CATEGORY_MAP   7 个分类：界面上显示的名字 -> 配置里用的键名（方向与 json 一致）
  FRIENDLY_RULE_NAMES    5 种参数规则：键 -> 勾选框旁边写的字
  PRIORITY_RULE_KEYS     勾选框里先排哪几种（**4 个键，不含 int_comment**）
  load_syntax_data       读那份 UTF-8 JSON
  category_maps          「显示名 <-> 键名」两张对照表
  ordered_definition_keys 参数规则的排列顺序
  friendly_rule_name     一个键显示成什么字
  available_rule_items   转成勾选框能用的 (键, 字) 列表
  update_rule_fields     用表单值更新一条规则，空的可选字段删掉

每个函数的原文起始行记在 `ORIGINAL_LINES` 里。

**哪些是观察、哪些是推测**：模块说明、六条函数说明、三张表的每一对值、入参顺序与
类型标注、`ValueError` 的那句中文、函数里调用了哪些名字（`Path` / `open` / `json` /
`load` / `isinstance` / `get` / `items` / `sorted` / `enumerate` / `pop` / `split` /
`upper`）、以及每条规则写到哪个字段名（`label` / `desc` / `insert` / `type` /
`option` / `priority` / `offset` / `pair`），都是从 `.pyc` 的常量池与名字表里直接看到、
可以逐条对上的。**语句的先后顺序、以及 `sorted` 那个兜底值**看不到（本机没有 3.12 的
反汇编器），这两处在下面就近标了「推测」。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

#: 原文模块在包里的位置（读它的路径：`_study/py/PYZ.pyz.modules/app/ui/`）。
ORIGINAL_MODULE = "app/ui/syntax_rule_data.py"
#: 原文这个 `.pyc` 的模块文件偏移（`_w318.py` 那一轮量出来的）。
ORIGINAL_OFFSET = "0x246D38"
#: 原文 9 个代码对象：模块本身 + 6 个函数 + `<genexpr>` + `<lambda>`。
ORIGINAL_CODE_OBJECTS = 9
#: 模块本身的字节码大小；`<genexpr>`（第 55 行 50 字节）与 `<lambda>`（第 55 行 44 字节）
#: 都生在 `ordered_definition_keys` 里 —— 一个是 `str(key)` 的生成式，一个是排序用的 lambda。
ORIGINAL_MODULE_SIZE = 184
#: 每个函数在原文里的起始行与字节码大小（`formats_bytecode_show` 读出来的）。
ORIGINAL_LINES = {
    "load_syntax_data": 34,
    "category_maps": 43,
    "ordered_definition_keys": 52,
    "friendly_rule_name": 58,
    "available_rule_items": 63,
    "update_rule_fields": 68,
}
ORIGINAL_SIZES = {
    "load_syntax_data": 200,
    "category_maps": 290,
    "ordered_definition_keys": 132,
    "friendly_rule_name": 46,
    "available_rule_items": 84,
    "update_rule_fields": 422,
}

#: 文件里没有 `categories` 时退回这 7 对，**方向与文件里一致：显示名 -> 键名**
#: （原文常量池里先摆 7 个键名 `motion`… 再摆 7 个显示名，正是 `{显示名: 键名}` 的
#: 字典字面量：Python 先压值、再压键元组）。
DEFAULT_CATEGORY_MAP = {
    "动作指令 (Motion)": "motion",
    "程序逻辑 (Logic)": "logic",
    "IO 信号 (IO Signals)": "io",
    "寄存器与数据 (Registers)": "registers",
    "修饰符 (Modifiers)": "modifiers",
    "辅助与注释 (Aux & Comments)": "comments",
    "其他指令 (Others)": "others",
}

#: 5 种参数规则在界面上怎么写。
FRIENDLY_RULE_NAMES = {
    "int": "整数 (int)",
    "indirect": "间接地址 (indirect)",
    "pr_idx": "PR索引 (pr_idx)",
    "label_def": "标签定义 (label_def)",
    "int_comment": "注释信息 (int_comment)",
}

#: 勾选框里先排这 4 种，其余按键名排。原文常量池里就是这个 4 元组 ——
#: `int_comment` 虽然有显示名，**不在**优先表里（§80 记了这次改正）。
PRIORITY_RULE_KEYS = ("int", "indirect", "pr_idx", "label_def")

__all__ = [
    "ORIGINAL_MODULE",
    "ORIGINAL_OFFSET",
    "ORIGINAL_CODE_OBJECTS",
    "ORIGINAL_MODULE_SIZE",
    "ORIGINAL_LINES",
    "ORIGINAL_SIZES",
    "DEFAULT_CATEGORY_MAP",
    "FRIENDLY_RULE_NAMES",
    "PRIORITY_RULE_KEYS",
    "load_syntax_data",
    "category_maps",
    "ordered_definition_keys",
    "friendly_rule_name",
    "available_rule_items",
    "update_rule_fields",
]


def load_syntax_data(path: str | Path) -> dict[str, Any]:
    """从 UTF-8 JSON 文件加载语法数据。

    原文的入参是必填的（对话框里传的就是 `config/fanuc_syntax.json` 这条相对路径）；
    根节点不是对象就抛 `ValueError`，文字照抄原文 `语法配置根节点必须是对象`。
    """
    with Path(path).open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("语法配置根节点必须是对象")
    return data


def category_maps(
    data: Mapping[str, Any],
) -> tuple[dict[str, str], dict[str, str]]:
    """返回显示名到键名及其反向映射，兼容旧配置中缺少 categories 的情况。

    文件里 `categories` 写的就是「显示名 -> 键名」，内置那 7 对同一个方向；
    两张表都是 `str` 到 `str`，值不是字符串的也照样转成字符串。
    """
    pairs = data.get("categories")
    if not isinstance(pairs, Mapping):
        pairs = DEFAULT_CATEGORY_MAP
    forward: dict[str, str] = {}
    backward: dict[str, str] = {}
    for name, key in pairs.items():
        forward[str(name)] = str(key)
        backward[str(key)] = str(name)
    return forward, backward


def ordered_definition_keys(definitions: Mapping[str, Any]) -> list[str]:
    """按常用规则优先、其余按键名排序。"""
    order = {key: index for index, key in enumerate(PRIORITY_RULE_KEYS)}
    # 兜底值推测：原文那个 lambda 只调了 `.get` 一个名字，取不到它给的默认值，
    # 这里用「优先表长度」——效果就是不在表里的键排在那 4 个之后，再按键名排。
    return sorted(
        (str(key) for key in definitions),
        key=lambda key: (order.get(key, len(order)), key),
    )


def friendly_rule_name(key: str) -> str:
    """获取参数规则的用户可读名称。"""
    return FRIENDLY_RULE_NAMES.get(key, key)


def available_rule_items(
    definitions: Mapping[str, Any],
) -> list[tuple[str, str]]:
    """将 definitions 转成复选框使用的 ``(key, display_name)`` 列表。"""
    return [
        (key, friendly_rule_name(key))
        for key in ordered_definition_keys(definitions)
    ]


def update_rule_fields(
    data: dict[str, Any],
    *,
    label: str,
    description: str,
    insert: str,
    type_text: str,
    option: str,
    priority: int,
    offset: int,
    pair: str,
) -> dict[str, Any]:
    """用表单值更新单条规则，并移除空的可选字段。

    函数原地更新并返回 ``data``，保留未知字段，避免编辑器丢失未来扩展字段。

    原文这 8 个入参**全是关键字专用、没有默认值**（`kwonly_arg_count = 8`），
    调的时候必须写名字；`type` 与 `option` 那两个框显示的是「代码值 (说明)」，
    只取第一个空格前面那段，`option` 再转大写。语句顺序属推测，字段与取值不是。
    """
    data["label"] = label
    data["desc"] = description
    data["insert"] = insert

    kind = _split_head(type_text)
    if kind:
        data["type"] = kind
    else:
        data.pop("type", None)

    code = _split_head(option).upper()
    if code:
        data["option"] = code
    else:
        data.pop("option", None)

    if priority:
        data["priority"] = priority
    else:
        data.pop("priority", None)

    if offset:
        data["offset"] = offset
    else:
        data.pop("offset", None)

    if pair:
        data["pair"] = pair
    else:
        data.pop("pair", None)
    return data


def _split_head(text: str) -> str:
    """「代码值 (说明)」只留第一个空格前面那段；空串照样是空串。

    复刻自己起的小帮手：原文这两处就是就地写 `....split(" ")[0]`，没有单独的函数；
    抽出来只因为 `type` 与 `option` 两处写的是同一句。
    """
    return (text or "").split(" ")[0]
