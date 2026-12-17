# -*- coding: utf-8 -*-
"""ASBN 诊断兼容入口；实现按职责组织在 app.core.asbn 中。

（上面这一行是原文模块的文档串，一字不差；原文路径 ``app/core/asbn_kernel.py``，
转储 ``core/asbn_kernel.pyc`` 2,177 字节，只有 **1 个代码对象**（模块体，
316 字节字节码）——所以它自己不做任何计算，整个模块就是一张「谁从哪拿什么」的名单。）

原文这一层是给老调用方用的兼容入口：包内的东西按职责拆成了 ``asbn.lexer`` /
``asbn.models`` / ``asbn.parser`` / ``asbn.parser_base`` / ``asbn.rules`` /
``asbn.validation`` 六个模块，外面还想用「一个模块拿全」的老写法，就由这里转发。
模块体的 ``co_consts`` 里只有 6 组 ``from … import …`` 的名字元组，按出现顺序是：

===============  =====  ==========================================================
原文子模块        名字数  这一组里都是什么
===============  =====  ==========================================================
``asbn.lexer``   14     两个正则 + ``_token`` 等 7 个私有的待定标记 + 4 个扫描入口
``asbn.models``  5      ``Token`` / ``Diagnostic`` / ``Statement`` / ``ValidationResult`` / ``_integer``
``asbn.parser``  2      ``_StatementParser``、``_Stop``（这两条语句在 parser 与
                        parser_base 之间，模块帧分不清各属哪一个，见 §81）
``asbn.parser_base`` 0  这一条语句没带出新的名字元组
``asbn.rules``   37     34 张表名 + ``rule_data`` / ``token_data`` / ``compound_index``
``asbn.validation`` 7   ``_check_attributes`` … ``_check_program``、``_mask_mn_comments``、``validate``
===============  =====  ==========================================================

合计 **65 个名字**。

这一层是**挑过的**，不是照抄整个包：``asbn.validation`` 自己有 25 个模块级名字（28 个
代码对象），这里只转 7 个（``_check_duplicate_labels`` 就没进）；``asbn.rules`` 自己有
38 个，这里转 37 个（``ROOT`` 没进）——``asbn.lexer`` 那 14 个倒是它**全部**的模块级
名字（它一共 27 个代码对象）。

复刻这边已经有同名同物的 **38 个**，都在 ``PROVIDED`` 里；剩下 **27 个**在 ``PENDING``
里逐条写了缺什么，没有一个是拿近似函数顶上去的 —— 顶上去只会让调用方以为拿到了原文的
那个东西。``surface()`` 返回这份现状，``app/startup.py`` 的后台预载线程会走到它。

原文那句话说的是 ``app.core.asbn``；复刻的模块全在 ``app/`` 顶层，所以这里的转发
用的是顶层模块名（``asbnmodels`` / ``asbnrules`` / ``asbnvalidation``）。
"""

from asbnlexer import (PREFIX_PATTERN, TOKEN_PATTERN, _physical_lines, _token,
                       logical_statements)
from asbnmodels import (Diagnostic, Statement, Token, ValidationResult, _integer)
from asbnrules import (
    ADDITIONAL_CONTROL_HEADS, ADVANCED_STANDALONE, ARITHMETIC,
    CALIBRATION_EMPTY_HEADS, CALIBRATION_END_HEADS, CALIBRATION_START_HEADS,
    COMPARISONS, CONTOUR_HEADS, CONTROL_HEADS, DETECTION_HEADS, DIGITAL_OUTPUTS,
    FORCE_HEADS, FRAME_NUMBER_HEADS, FRAME_REFERENCE_HEADS, GROUP_NAMES,
    LVC_APC_HEADS, MULTIGROUP_HEADS, NUMERIC_OUTPUTS, PAINT_HEADS, PRESS_HEADS,
    PROGRAM_HANDLER_HEADS, READ_ONLY_INPUTS, REFERENCES, SEAM_HEADS, SENSOR_HEADS,
    SPECIAL_APPLICATION_HEADS, SPEED_LIMIT_HEADS, SUPPORTED_HEADS, TRACKING_HEADS,
    WATER_RESET_HEADS, WELD_CONTROL_HEADS, WELD_TRACKING_HEADS, ZONE_HEADS)

ORIGINAL_MODULE = "app/core/asbn_kernel.py"
ORIGINAL_BYTES = 2177
ORIGINAL_CODE_OBJECTS = 1
ORIGINAL_MODULE_BYTECODE = 316
ORIGINAL_DOCSTRING = "ASBN 诊断兼容入口；实现按职责组织在 app.core.asbn 中。"
ORIGINAL_NAME_COUNT = 65

LEXER_NAMES = (
    "TOKEN_PATTERN", "PREFIX_PATTERN", "_token", "_weld_single_token_pending",
    "_force_sensor_token_pending", "_orientation_direction_pending",
    "_motion_opt_token_pending", "_motion_ss_label_pending", "_se_label_pending",
    "_motion_ss_raw_pending", "_lex_line", "_merge_compounds", "_physical_lines",
    "logical_statements")

MODEL_NAMES = (
    "Token", "Diagnostic", "ValidationResult", "Statement", "_integer")

PARSER_NAMES = ("_StatementParser", "_Stop")

RULE_NAMES = (
    "ROOT", "ARITHMETIC", "COMPARISONS", "REFERENCES", "DIGITAL_OUTPUTS",
    "NUMERIC_OUTPUTS", "READ_ONLY_INPUTS", "ADVANCED_STANDALONE",
    "FRAME_NUMBER_HEADS", "FRAME_REFERENCE_HEADS", "GROUP_NAMES", "CONTROL_HEADS",
    "ADDITIONAL_CONTROL_HEADS", "SPEED_LIMIT_HEADS", "ZONE_HEADS", "MULTIGROUP_HEADS",
    "LVC_APC_HEADS", "CALIBRATION_START_HEADS", "CALIBRATION_END_HEADS",
    "CALIBRATION_EMPTY_HEADS", "DETECTION_HEADS", "TRACKING_HEADS", "PAINT_HEADS",
    "WELD_TRACKING_HEADS", "PROGRAM_HANDLER_HEADS", "SPECIAL_APPLICATION_HEADS",
    "WELD_CONTROL_HEADS", "CONTOUR_HEADS", "SEAM_HEADS", "FORCE_HEADS",
    "SENSOR_HEADS", "WATER_RESET_HEADS", "PRESS_HEADS", "SUPPORTED_HEADS",
    "rule_data", "token_data", "compound_index")

VALIDATION_NAMES = (
    "_check_attributes", "_check_applications", "_check_positions",
    "_check_editor_blocks", "_check_program", "_mask_mn_comments", "validate")

#: 原文那 6 条 ``from … import …``，按模块体常量池里的先后顺序。
#: ``asbn.parser_base`` 那一条在模块帧里看不到新名字，所以名字数写 0，与
#: ``asbn.parser`` 合起来正好是 `PARSER_NAMES` 那两个。
ORIGINAL_IMPORTS = (
    ("asbn.lexer", LEXER_NAMES),
    ("asbn.models", MODEL_NAMES),
    ("asbn.parser", PARSER_NAMES),
    ("asbn.parser_base", ()),
    ("asbn.rules", RULE_NAMES),
    ("asbn.validation", VALIDATION_NAMES),
)

#: 名字 → 为什么还拿不到（每一条都对着原文那边真实存在的东西说）。
PENDING = {
    "_weld_single_token_pending": "asbn/lexer.py 里带 _pending 的 7 个私有函数之一（本层自己的占位）；"
                                  "复刻照旧记在 asbnlexer.NOT_REPRODUCED 里",
    "_force_sensor_token_pending": "同上",
    "_orientation_direction_pending": "同上",
    "_motion_opt_token_pending": "同上",
    "_motion_ss_label_pending": "同上",
    "_se_label_pending": "同上",
    "_motion_ss_raw_pending": "同上",
    "_lex_line": "asbn/lexer.py 扫描一行的那一趟（6,372 字节字节码的长 if 链）；"
                 "复刻用 asbnlexer._scan 顶了半趟，所以不算拿到原文这个名字",
    "_merge_compounds": "asbn/lexer.py 合并复合 token 的那一步；算法在、索引表还空"
                        "（asbnrules.compound_index 仍是 PENDING）",
    "_StatementParser": "原文 asbn/parser.py 里的解析器类；复刻的解析器不叫这个名、结构也不同",
    "_Stop": "原文解析器用的停机标记；复刻没有对应的对象",
    "ROOT": "原文 asbn/rules.py 的资源目录 Path；复刻的对应物是 asbnrules.RESOURCE_DIR",
    "rule_data": "原文 asbn/rules.py 读 asbn-rules.json 的 lru_cache 入口；复刻走 asbnrules.resource_status",
    "token_data": "原文 asbn/rules.py 读 asbn-tokens.json 建 token 表；复刻还没有这一步",
    "compound_index": "原文 asbn/rules.py 从 token 表建复合 token 索引；复刻还没有",
    "_check_attributes": "原文单独检查 /ATTR 段，收 2 个参数；复刻没有同名函数，对应的是 check_program",
    "_check_applications": "原文单独检查 /APPL 段，收 2 个参数；复刻没有同名函数，对应的是 check_program",
    "_check_editor_blocks": "原文的编辑器块结构检查（IF/ELSE/ENDIF），收 2 个参数；复刻没有同名函数，也还没单独搬这一步",
    "_check_positions": "原文单独检查 /POS 段，收 3 个参数；复刻的 check_positions 只收 1 个",
    "_check_program": "原文的单程序检查入口，收 3 个参数；复刻的 check_program 收 2 个（content, filename）",
    "_mask_mn_comments": "原文收 2 个参数（正文 + token 流）；复刻的 mask_mn_comments 只收正文",
    "validate": "原文全量入口，1 个位置参数 + 3 个关键字专用参数；复刻的 validate_file 只有 (content, filename)",
}

#: 已经能按原名拿到的 43 个：lexer 那 5 个（第 109 轮搬到的两个正则 + `_token` +
#: `_physical_lines` + `logical_statements`）、models 那 5 个、rules 里除 ROOT /
#: rule_data / token_data / compound_index 之外的 33 个。
PROVIDED = tuple(sorted(
    list(MODEL_NAMES) + [name for name in RULE_NAMES if name not in PENDING]
    + [name for name in LEXER_NAMES if name not in PENDING]))

#: 复刻里名字不同、但就是同一件事的对应关系。**只作对照**：这里没有用同名转发把它们
#: 顶上去 —— 原文那几个的签名（位置参数/关键字专用参数）与复刻的不同，顶上去只会让
#: 调用方以为自己拿到了原文那个东西。
RENAMED = {
    "ROOT": "asbnrules.RESOURCE_DIR",
    "rule_data": "asbnrules.resource_status",
    "_check_attributes": "asbnvalidation.check_program（对应）",
    "_check_applications": "asbnvalidation.check_program（对应）",
    "_check_positions": "asbnvalidation.check_positions",
    "_check_editor_blocks": "（复刻没有对应实现，见 PENDING）",
    "_check_program": "asbnvalidation.check_program",
    "_mask_mn_comments": "asbnvalidation.mask_mn_comments",
    "validate": "asbnvalidation.validate_file",
}

__all__ = list(PROVIDED)


def pending_names():
    """还拿不到的那 22 个名字，按原文分组的先后顺序给。"""
    return tuple(name for names in (LEXER_NAMES, PARSER_NAMES, RULE_NAMES,
                                    VALIDATION_NAMES)
                 for name in names if name in PENDING)


def surface():
    """原文兼容入口的现状：一共几个名字、拿到了几个、每组几个。

    返回的字典只有数字与元组，「每组」的键就是原文那六个子模块的名字。
    """
    groups = {}
    for submodule, names in ORIGINAL_IMPORTS:
        ready = len([name for name in names if name not in PENDING])
        groups[submodule] = (ready, len(names))
    ready = len(PROVIDED)
    return {
        "module": ORIGINAL_MODULE,
        "original_code_objects": ORIGINAL_CODE_OBJECTS,
        "total": ORIGINAL_NAME_COUNT,
        "provided": ready,
        "pending": ORIGINAL_NAME_COUNT - ready,
        "groups": groups,
    }
