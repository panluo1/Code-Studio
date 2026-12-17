"""编辑器补全 snippet 的解析工具。

搬自原程序 ``app/ui/editor_parts/snippet_parser.py``（2,852 字节、5 个代码对象、
<module> 在第 1 行、字节码 100 字节）。原文这一份只做两件事：把补全条目里的
``${1:默认值}`` / ``$0`` 换成文字并记下每个占位符落在哪，以及按 1、2……、0
的先后把占位符排好，交给编辑器一个一个跳过去。

原文逐字（`_study/tmp60/_dp90.py` 只摊开 marshal 的代码对象，没有反汇编）：

* 模块名字表 ``__doc__ __future__ annotations re typing Dict List Tuple compile
  _SNIPPET_TOKEN_RE expand_snippet order_placeholders`` —— 除了 re 与 typing
  什么都不用，所以它完全独立，不碰界面也不碰文件。
* <module> 常量池里有正则 ``(\\$\\{(\\d+):([^}]*)\\})|(\\$(\\d+))``：第 2 组是花括号
  写法的编号，第 3 组是它的默认值，第 5 组是 ``$`` 直接跟数字的写法。
* ``expand_snippet`` 在第 12 行、字节码 582 字节、入参 1 个、12 个局部变量
  ``snippet_text final_parts placeholders last_pos final_length match start end
  literal index content start_in_final``；名字表 ``_SNIPPET_TOKEN_RE finditer
  span append len group int join``；常量池除 docstring 还有 ``'$'``（先看整段
  有没有 ``$``，没有就整段返回）、``''``（``$`` 写法没有默认值，展开成空串）、
  0／1／2／3／5（五处取组与起点）以及 ``('id', 'start', 'length')``（每个占位
  符就记这三个键）。
* ``order_placeholders`` 在第 46 行、字节码 150 字节、入参 1 个、4 个局部变量
  ``placeholders ordered item zeros``；名字表只有 ``sorted append``；常量池是
  docstring 加 ``('key',)``、``'id'``、``0``；第 48 行挂着两个小对象 —— 一个
  ``<genexpr>``（常量池 ``'id'`` 与 ``0``，即 ``item["id"] == 0`` 那个筛子）和
  一个 ``<lambda>``（``item`` → ``item["id"]``，就是 sorted 的 key）。所以排序
  是「不是 0 的按编号升序，0 那几块（$0，最后光标位）append 到末尾」，而且是
  新列表，不动传进来的那张表。
* 入参注解是 ``snippet_text: str`` → ``Tuple[str, List[Dict[str, int]]]``，
  另一个是 ``List[Dict[str, int]]`` 进、``List[Dict[str, int]]`` 出。

补齐说明：这套工具本身看不出调用方，是读同目录的
``app/ui/editor_parts/mixins/completion_mixin.pyc`` 才知道接线方式的 ——
``insertCompletion``（第 484 行）拿到条目后先 ``expand_snippet``，再把每个
占位符换成整篇文档里的 ``QTextCursor`` 存进 ``snippet_placeholders``，
``nextSnippetPlaceholder``（第 534 行）／``prevSnippetPlaceholder``（第 549 行）
用 Tab / Shift+Tab 依次 ``setTextCursor``。复刻照这个接线，见
``app/editor.py`` 的 ``CodeEditor._insert_completion``。

一处只能到「等效」为止：``order_placeholders`` 原文里 ``<genexpr>`` 是筛 ``== 0``
还是 ``!= 0``、两个 for 谁先谁后，pyc 的常量池读得出来、语句顺序读不出来；
``sorted`` + ``append`` 两个名字和「0 排最后」这个结果能确定，具体几行写法是推的。
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

#: 原文 <module> 常量池里的那条正则，逐字照抄。第 2 组是花括号写法的编号，
#: 第 3 组是它的默认值，第 5 组是 $ 直接跟数字的写法。
SNIPPET_TOKEN_PATTERN = r"(\$\{(\d+):([^}]*)\})|(\$(\d+))"

_SNIPPET_TOKEN_RE = re.compile(SNIPPET_TOKEN_PATTERN)


def expand_snippet(snippet_text: str) -> Tuple[str, List[Dict[str, int]]]:
    """展开 ``${1:默认值}`` / ``$0``，返回文本及其占位符位置。

    位置以展开后的文本起点计，调用方可据此创建 ``QTextCursor``。普通美元符号
    或不完整 token 会原样保留，避免补全内容被意外吞掉。
    """
    if "$" not in snippet_text:
        return snippet_text, []
    final_parts: List[str] = []
    placeholders: List[Dict[str, int]] = []
    last_pos = 0
    final_length = 0
    for match in _SNIPPET_TOKEN_RE.finditer(snippet_text):
        start, end = match.span()
        literal = match.group(0)
        index = match.group(2)
        content = match.group(3) or ""
        final_parts.append(snippet_text[last_pos:start])
        final_length += start - last_pos
        start_in_final = final_length
        if index is None:
            index = match.group(5)
            content = ""
        placeholders.append({"id": int(index), "start": start_in_final,
                             "length": len(content)})
        final_parts.append(content)
        final_length += len(content)
        last_pos = end
    final_parts.append(snippet_text[last_pos:])
    return "".join(final_parts), placeholders


def order_placeholders(
        placeholders: List[Dict[str, int]]) -> List[Dict[str, int]]:
    """按 1、2...、0 的约定排列占位符，避免修改原列表。"""
    zeros = [item for item in placeholders if item["id"] == 0]
    ordered: List[Dict[str, int]] = []
    for item in sorted(placeholders, key=lambda item: item["id"]):
        if item["id"] != 0:
            ordered.append(item)
    for item in zeros:
        ordered.append(item)
    return ordered
