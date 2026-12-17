# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/__init__.py`` 的复刻：ASBN 这个包对外的门。

原文这个文件只有 266 字节（magic ``cb 0d 0d 0a`` = CPython 3.12），整个文件**只有
一个 code 对象**：模块体，20 字节。常量 4 个 ——

    ('独立 ASBN 局部规则内核；只读文本，不导入 Qt 或 FANUC DLL。', 1, ('validate',), None)

名字 3 个 —— ``('__doc__', 'validation', 'validate')``。换成源码就是三行：

    \"\"\"独立 ASBN 局部规则内核；只读文本，不导入 Qt 或 FANUC DLL。\"\"\"
    from .validation import validate

    __all__ = ("validate",)

也就是说这个文件自己不算法，它只是把 ``validation.validate`` 抬到包的门口：
原文别处写 ``from app.core.asbn import validate``，拿到的就是 ``validation`` 那一支。

复刻这边对应的那一支叫 ``asbnvalidation.validate_file``（原文 ``validate``，第 337 行），
面板换算层叫 ``asbnvalidation.problems``（原文没有这一支，是为「代码问题」面板加的）。
这一轮把包的门口补上，并让 ``problems`` 从这扇门进去 —— 面板每刷新一次，这扇门就走一次。

**门背后那个函数的真实签名与用法**（``core/asbn/validation.pyc`` 第 337 行，1,464 字节，
26 个常量、30 个名字；code 对象上写着 ``argcount=1``、``kwonly=3``、``posonly=0``）：:

    validate(content, *, input_mode=0, filename=None, pr_capacity=None)

也就是说 **只有 ``content`` 能按位置给**，后三个都是关键字专用 —— 原文写
``validate(text, 0)`` 是跑不起来的，照抄门口就得把那个 ``*`` 也抄上。

* ``input_mode`` 第 340 行交给 ``logical_statements(content, input_mode)``（返回
  ``(statements, sections)`` 两支）—— 真实读到的，不是摆设。
* ``pr_capacity`` 第 377 行当关键字交给 ``_StatementParser(statement, diagnostics,
  group_mask=..., pr_capacity=...)``（``KW_NAMES ('group_mask', 'pr_capacity')``）。
* 复刻这一层这两支（``logical_statements`` 与 ``_StatementParser``）都还没搬，所以门
  照样收这两个参数、但只转发 ``content`` 与 ``filename``；缺口逐条记在 ``NARROWED``。

原文 ``validate`` 的整个流程（行号都是原文的，来源是这一支的字节码）：

=====  ====  ==============================================  ==================
行     步    做什么                                          复刻
=====  ====  ==============================================  ==================
339    —     ``diagnostics = []``                            同上
340    —     ``logical_statements(content, input_mode)``      没搬（见 NARROWED）
341    —     ``_check_program(content, _mask_mn_comments(...),
             diagnostics, filename)``                        对上了（asbnvalidation）
342    —     ``line_count = len(_physical_lines(content))``    对上了
343-45 —     把落在末行之外的 statement / section 滤掉        没搬
346-49 —     ``section_info = {'/ATTR': …, '/POS': …, '/APPL': …}``  没搬（三段覆盖说明）
351    —     ``diagnostics.extend(<genexpr over sections>)``   没搬（同上）
355    —     ``position_context = _check_attributes(...)``     属性段只做了常见属性检查
356    —     ``_check_applications(content, diagnostics)``     应用段只做了常见参数检查
357    —     ``_check_positions(content, diagnostics, ctx)``   位置段对上了（check_positions）
358-59 —     位置上下文排好序、取下一段                          没搬（原文给位置检查用）
360-61 —     ``group_mask = None`` / ``generated_program = False``  前半对上了
362    —     ``for statement in statements:``                  没搬（复刻按行扫，不建语句表）
373-76 —     生成子程序里再碰运动指令 → ``program.generated_subprogram_end``
             （``warning`` / ``editor_policy``）               没搬（原文解析层属性）
377    —     ``parser = _StatementParser(...)``                没搬
378-80 —     ``parser.parse()``，再看这一趟有没有新诊断          没搬
387    —     按 ``(line, column, level, rule_id)`` 排序        对上了
=====  ====  ==============================================  ==================

这一轮把「门」这一层对上，不假装门背后全搬了。
"""

from __future__ import absolute_import

import asbnvalidation as _validation

ORIGINAL_MODULE = "app/core/asbn/__init__.py"
ORIGINAL_BYTES = 266
ORIGINAL_MAGIC = "cb 0d 0d 0a"
ORIGINAL_PYTHON = (3, 12, 0)
ORIGINAL_CODE_OBJECTS = 1
ORIGINAL_MODULE_LINE = 1
ORIGINAL_MODULE_BYTECODE = 20
ORIGINAL_DOCSTRING = "独立 ASBN 局部规则内核；只读文本，不导入 Qt 或 FANUC DLL。"
ORIGINAL_CONSTS = (ORIGINAL_DOCSTRING, 1, ("validate",), None)
ORIGINAL_CONST_COUNT = 4
ORIGINAL_NAMES = ("__doc__", "validation", "validate")
ORIGINAL_NAME_COUNT = 3
ORIGINAL_EXPORTS = ("validate",)
ORIGINAL_IMPORT = "from .validation import validate"

ORIGINAL_VALIDATE_LINE = 337
ORIGINAL_VALIDATE_BYTECODE = 1464
ORIGINAL_VALIDATE_CONSTS = 26
ORIGINAL_VALIDATE_STRINGS = 9
ORIGINAL_VALIDATE_DOCSTRING = "返回局部诊断与覆盖状态；零诊断不代表官方完整通过。"
ORIGINAL_VALIDATE_NAMES = (
    "logical_statements", "_check_program", "_mask_mn_comments", "len",
    "_physical_lines", "tokens", "prefix", "line", "extend", "_check_attributes",
    "_check_applications", "_check_positions", "iter", "sorted", "items", "next",
    "word", "append", "Diagnostic", "column", "length", "_StatementParser",
    "parse", "any", "closes_generated_program", "opens_generated_program",
    "_check_duplicate_labels", "_check_editor_blocks", "sort", "ValidationResult",
)
ORIGINAL_SIGNATURE = ("content", "input_mode", "filename", "pr_capacity")
ORIGINAL_ARGC = 1
ORIGINAL_KWONLY = 3
ORIGINAL_POSONLY = 0
ORIGINAL_DEFAULTS = (0, None, None)
ORIGINAL_KEYWORD_ONLY = ("input_mode", "filename", "pr_capacity")

ORIGINAL_SECTION_ORDER = ("/ATTR", "/POS", "/APPL")
ORIGINAL_SECTION_INFO = (
    ("/ATTR", "ATTR 已检查常见属性，配置、位标志和源编码仍需确认。",
     "attr.optional_field_order"),
    ("/POS", "POS 已检查常见位置格式，轴数、容量、配置编码和坐标转换仍需确认。",
     "position.definition_dispatch"),
    ("/APPL", "APPL 已检查常见应用参数，特殊数据块、设备选项和最终保存仍需确认。",
     "appl.dispatch_scope"),
)
ORIGINAL_MOTION_MASK_HEADS = ("A", "C", "J", "L")
ORIGINAL_GENERATED_HEADS = ("A", "C", "J", "L", "S")
ORIGINAL_AXIS_KINDS = ("JOINT", "LINEAR", "NONE")
ORIGINAL_MOTION_MASK_MESSAGE = (
    "程序包含运动指令，但 DEFAULT_GROUP 未启用任何运动组；"
    "即使指令带 // 或点位编号未填写，也必须启用组掩码。"
)
ORIGINAL_MOTION_MASK_RULE = "editor.motion_group_mask"
ORIGINAL_MOTION_MASK_LEVEL = "error"
ORIGINAL_MOTION_MASK_CONFIDENCE = "static"
ORIGINAL_GENERATED_MESSAGE = (
    "前面的点逻辑动作打开了生成子程序；在分隔关闭前，普通运动会触发原生状态检查。"
)
ORIGINAL_GENERATED_RULE = "program.generated_subprogram_end"
ORIGINAL_GENERATED_LEVEL = "warning"
ORIGINAL_GENERATED_CONFIDENCE = "editor_policy"
ORIGINAL_PARSER_KEYWORDS = ("group_mask", "pr_capacity")
ORIGINAL_SORT_KEY = ("line", "column", "level", "rule_id")
ORIGINAL_LINE_ORDER = (
    (339, "diagnostics = []"),
    (340, "logical_statements(content, input_mode)"),
    (341, "_check_program(content, _mask_mn_comments(content, statements), diagnostics, filename)"),
    (342, "line_count = len(_physical_lines(content))"),
    (343, "statements 落在末行之外的滤掉"),
    (345, "sections 落在末行之外的滤掉"),
    (346, "section_info = {'/ATTR': …, '/POS': …, '/APPL': …}"),
    (351, "diagnostics.extend(<genexpr over sections>)"),
    (355, "position_context = _check_attributes(content, diagnostics)"),
    (356, "_check_applications(content, diagnostics)"),
    (357, "_check_positions(content, diagnostics, position_context)"),
    (358, "contexts = iter(sorted(position_context.items()))"),
    (359, "next_context = next(contexts, None)"),
    (360, "group_mask = None"),
    (361, "generated_program = False"),
    (362, "for statement in statements:"),
    (373, "generated_program 与 {A,C,J,L,S} 相交"),
    (377, "_StatementParser(statement, diagnostics, group_mask=…, pr_capacity=…)"),
    (378, "before = len(diagnostics)"),
    (379, "parser.parse()"),
    (387, "diagnostics.sort(key=(line, column, level, rule_id))"),
)

PARAMETERS = (
    ("content", "LS 文本", "对上了：原样交给 asbnvalidation.validate_file"),
    ("input_mode", "第 340 行交给 logical_statements", "收下来，还不影响结果（没搬 logical_statements）"),
    ("filename", "第 341 行给 _check_program 校对程序名", "对上了：转发给 validate_file"),
    ("pr_capacity", "第 377 行当关键字给 _StatementParser", "收下来，还不影响结果（没搬 _StatementParser）"),
)

NARROWED = (
    ("logical_statements", "原文这一支把文本切成 (statements, sections) 两支，input_mode 就从这里进去；复刻按行扫，没有语句表"),
    ("43-45 行两处末行过滤", "原文只留 line < line_count 的 statement/section；复刻的 section_markers 不按末行滤"),
    ("section_info 三段覆盖说明", "原文给 /ATTR、/POS、/APPL 各回一条「已检查什么、仍需确认什么」的 unknown 诊断，复刻没有"),
    ("_check_duplicate_labels", "原文在名字表里点名这一支；复刻没有这条检查"),
    ("_check_editor_blocks", "原文在名字表里点名这一支；复刻的块检查在 syntax_validator 那一支"),
    ("program.generated_subprogram_end", "靠语句对象上的 opens_generated_program / closes_generated_program，复刻没搬解析层"),
    ("_StatementParser 那一趟", "原文每条语句都过一遍解析器、再看这一趟新增了什么诊断；复刻的 validate_file 不走解析器"),
    ("ValidationResult 的覆盖状态", "原文文档串说「返回局部诊断与覆盖状态」，复刻只回 diagnostics 与 statement_count"),
)

__all__ = ("validate",)


def validate(content, *, input_mode=0, filename=None, pr_capacity=None):
    """原文 ``validate`` 的门：返回 ``ValidationResult``。

    签名逐字照原文：只有 ``content`` 按位置给，后三个是关键字专用（原文 code 对象
    上 ``argcount=1``、``kwonly=3``）。门后面这一层只做转发：``input_mode`` 与
    ``pr_capacity`` 原文分别给 ``logical_statements`` 和 ``_StatementParser``，
    这两支复刻都还没搬，所以收下来但不改结果 —— 缺口见 ``NARROWED``，不在这里假装。
    """
    del input_mode, pr_capacity  # 原文用，复刻这两支还没搬（见 NARROWED）
    return _validation.validate_file(content, filename)


def surface():
    """这扇门对外长什么样：一屏看完，给人核。"""
    return {
        "module": ORIGINAL_MODULE,
        "docstring": ORIGINAL_DOCSTRING,
        "exports": ORIGINAL_EXPORTS,
        "consts": ORIGINAL_CONST_COUNT,
        "names": ORIGINAL_NAME_COUNT,
        "signature": ORIGINAL_SIGNATURE,
        "keyword_only": ORIGINAL_KEYWORD_ONLY,
        "forwarded": ("content", "filename"),
        "accepted_only": ("input_mode", "pr_capacity"),
        "narrowed": len(NARROWED),
    }


def package_problems():
    """``NARROWED`` 里还没搬的那几条，一条一句话，给文档与自检核。"""
    return ["%s：%s" % (name, why) for name, why in NARROWED]
