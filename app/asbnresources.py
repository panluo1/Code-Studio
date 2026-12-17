# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/rules.py`` 顶部那层「从 json 读资源」的代码（第 106 轮搬）。

原文那个文件里其实装着两件事：

1. 33 个指令头分类表 —— 直接写死在模块里的常量（第 105 轮已搬进
   ``app/asbnrules.py``，一条没改）；
2. 三个带 ``lru_cache`` 的读取函数，从 ``resources/asbn`` 下两个 json 取数据。

这一轮搬第 2 件。原文的常量池按出现顺序是这些（``_study/tmp60/_consts106.txt``）：

    ``'resources'``、``'asbn'``，中间夹着常量 ``2`` —— 也就是说

        ROOT = Path(__file__).resolve().parents[2] / "resources" / "asbn"

    原文模块在 ``app/core/asbn/rules.py``，往上数三层（``parents[2]``）正好是
    ``app/``。复刻的模块平铺在 ``app/`` 根下，所以这里写 ``parents[0]`` ——
    两条写法指向的是**同一个** ``app/resources/asbn`` 文件夹。

    常量池最后是 ``1`` 和 ``('maxsize',)``：三个函数都挂 ``@lru_cache(maxsize=1)``。

原文这三个函数**都没有** try/except：文件不在，``read_text`` 直接把错抛出去。
复刻照抄这一点，只在 ``status()`` 里额外给了个体检用的帮手（原文没有这个函数）。

读到的数据长什么样，只从常量与名字能看出这么多（``rules`` / ``id`` /
``token_tables`` / ``entries`` / ``text_ascii`` / ``token_id`` /
``compound_tokens`` / ``left_id`` / ``right_id`` / ``result_id``）；语句顺序是照着
名字的先后推的，属推测，下面各函数里都标了。
"""

from __future__ import absolute_import

import json

from functools import lru_cache
from pathlib import Path

__all__ = [
    "ROOT",
    "RESOURCE_DIR",
    "RULES_FILE",
    "TOKENS_FILE",
    "ORIGINAL_MODULE",
    "ORIGINAL_PARENTS_INDEX",
    "CACHE_SIZE",
    "ORIGINAL_LINES",
    "rule_data",
    "token_data",
    "compound_index",
    "status",
]

#: 原文那层资源在哪：``<app>/resources/asbn``（见上面文档里的层数说明）。
RESOURCE_DIR = "resources/asbn"

#: 原文常量池里的两个文件名。
RULES_FILE = "asbn-rules.json"
TOKENS_FILE = "asbn-tokens.json"

#: 原文模块名与它算路径的方式（照抄原文，不改）。
ORIGINAL_MODULE = "app/core/asbn/rules.py"
ORIGINAL_PARENTS_INDEX = 2

#: 原文三个装饰器用的缓存大小（常量池里的 ``1``）。
CACHE_SIZE = 1

#: 三个函数在原文里的起始行（``formats_bytecode_show`` 读出来的）。
ORIGINAL_LINES = {"rule_data": 60, "token_data": 65, "compound_index": 76}

ROOT = Path(__file__).resolve().parents[0] / "resources" / "asbn"


@lru_cache(maxsize=CACHE_SIZE)
def rule_data():
    """``asbn-rules.json`` 里 ``rules`` 那一段，按每条自己的 ``id`` 建索引。

    照原文的一个表达式写：读文件 → ``json.loads`` → 取 ``["rules"]`` →
    用每条 ``["id"]`` 当键。文件不在就抛 ``FileNotFoundError``，与原文一致。
    """
    return {row["id"]: row for row in
            json.loads((ROOT / RULES_FILE).read_text(encoding="utf-8"))["rules"]}


@lru_cache(maxsize=CACHE_SIZE)
def token_data():
    """``asbn-tokens.json`` 里的词法表：词面（大写）→ token 号，外加持号表。

    ``token_tables["entries"]`` 每条给 ``text_ascii`` 和 ``token_id``；同一个词面
    可能挂好几个号，所以先 ``setdefault(..., set())`` 再 ``add``，最后转成排好序的
    ``tuple``。返回值是 ``(词面表, token_tables["compound_tokens"])`` 两件——
    后半截的形状是照着 ``compound_index`` 的用法推的（推测）。
    """
    tables = json.loads((ROOT / TOKENS_FILE).read_text(encoding="utf-8"))["token_tables"]
    index = {}
    for entry in tables["entries"]:
        index.setdefault(entry["text_ascii"].upper(), set()).add(entry["token_id"])
    tokens = {text: tuple(sorted(ids)) for text, ids in index.items()}
    return tokens, tables["compound_tokens"]


@lru_cache(maxsize=CACHE_SIZE)
def compound_index():
    """组合词表：``(left_id, right_id)`` → 可能的 ``result_id`` 集合。

    名字只有 ``token_data`` 和 ``setdefault``/``set``/``add`` 四个，说明它就是遍历
    ``token_data()`` 后半截里的 ``compound_tokens``，三个字段分别是
    ``left_id``、``right_id``、``result_id``。语句顺序属推测。
    """
    index = {}
    for entry in token_data()[1]:
        index.setdefault((entry["left_id"], entry["right_id"]), set()).add(
            entry["result_id"])
    return index


def status():
    """这层要用的两个 json 在不在（复刻自加的体检帮手，原文没有）。

    原文发货包里其实**没有**这两个文件：整个 exe 里搜不到
    ``asbn-rules.json`` / ``asbn-tokens.json`` / ``resources/asbn`` 的字样，
    exe 旁边的目录也只有 ``config/``。所以真跑起来，上面三个函数第一次被调用时
    会抛 ``FileNotFoundError``。
    """
    return {
        "root": str(ROOT),
        "resource_dir": RESOURCE_DIR,
        "rules_file": RULES_FILE,
        "rules_present": (ROOT / RULES_FILE).is_file(),
        "tokens_file": TOKENS_FILE,
        "tokens_present": (ROOT / TOKENS_FILE).is_file(),
    }
