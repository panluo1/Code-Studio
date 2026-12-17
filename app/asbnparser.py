# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/parser.py`` 这一层：一条 MN 语句先交给谁。

原文这个模块（.pyc 20,417 字节，9 个代码对象）只有三件事：

* ``_StatementParser``（第 83 行）——把 15 个「各管一摊」的解析器类拼成一个类，
  只留三个方法：``mn_comment``（第 100 行）、``generated_program_end``（第 126 行）、
  ``parse``（第 141 行，116 个名字，整条分派链就在这个名字表里）。
* 分派：``parse`` 按「第一词属哪个 head 集合」把语句交给对应的方法，交完就返回；
  一个都没命中才落到通用赋值/收尾。哪一个集合交给哪个方法，见 ``DISPATCH``。
* 三条硬上限：``!`` 注释 32 源字节、``--`` 长注释 245 源字节、LBL 冒号注释 16 源字节；
  子程序分隔（``- - - ;``）要求至少 3 个独立减号、只看前 100 个 token。

复刻这边把「分派表」当纯数据摆出来（``DISPATCH`` / ``classify``），
把三条上限与那句「未实现规则」的提示接进「代码问题」面板（``problems``）。

名字与集合的对应关系第 105 轮补齐了：``rules.py`` 里 33 个分类表（26 个集合 + 7 个单词）
逐个搬进 ``asbnrules.py``，这一层只借它的总账（``RULES_WORDS`` / ``KNOWN_HEADS``）。
池子里另外那 10 个常量（``ROOT``、路径之类）不是分类表，不算在内。
"""

from __future__ import unicode_literals

import re

import asbnrules
from asbnmodels import PANEL_LEVELS, panel_level
from asbnvalidation import LINE_NO, PanelProblem, SECTION_RE, physical_lines

__all__ = [
    "ORIGINAL_MODULE", "ORIGINAL_BYTES", "CODE_OBJECTS", "PARSE_LINE",
    "MN_COMMENT_LINE", "GENERATED_END_LINE", "CLASS_LINE",
    "PARSER_MODULES", "PARSER_BASES", "DISPATCH", "DISPATCH_METHODS", "IMPORTED_HEADS",
    "UNIMPLEMENTED_HEADS", "SUPPORTED_HEADS", "HEAD_POOL", "HEAD_NAMES",
    "RULES_SET_COUNT", "RULES_WORDS", "RULES_SUPPORTED_HEADS", "KNOWN_HEADS",
    "RULES_RESOURCE_DIR", "RULES_RESOURCE_FILES", "RULES_RESOURCE_CACHE",
    "RULES_RESOURCE_IDS",
    "RULES", "LEVEL_WORDS", "COMMENT_BYTE_LIMIT", "LONG_COMMENT_BYTE_LIMIT",
    "LBL_COMMENT_BYTE_LIMIT", "GENERATED_MINUS_MIN", "GENERATED_TOKEN_LIMIT",
    "LBL_NUMBER_EXCLUSIVE_MAX", "PANEL_LEVELS", "Token", "mn_lines",
    "classify", "supported", "rules_owners", "problems",
]

#: 原文模块（``app/core/asbn/parser.py``）与它的三处行号，方便回查。
ORIGINAL_MODULE = "app/core/asbn/parser.py"
ORIGINAL_BYTES = 20417
CODE_OBJECTS = 9
CLASS_LINE = 83
MN_COMMENT_LINE = 100
GENERATED_END_LINE = 126
PARSE_LINE = 141

#: ``parse`` 里被调用的方法一共这么多（名字表逐个数出来的）。
DISPATCH_METHOD_COUNT = 67

# ---------------------------------------------------------------- 拼起来的 15 个类
#: 原文 ``from .xxx import XxxParser`` 的十五个模块与类（模块名字表的顺序）。
PARSER_MODULES = (
    ("applications", "ApplicationsParser"),
    ("attributes", "AttributesParser"),
    ("controls", "ControlsParser"),
    ("data", "DataParser"),
    ("equipment", "EquipmentParser"),
    ("expressions", "ExpressionsParser"),
    ("io", "IoParser"),
    ("motion", "MotionParser"),
    ("motion_options", "MotionOptionsParser"),
    ("parameters", "ParametersParser"),
    ("parser_base", "ParserBaseParser"),
    ("positions", "PositionsParser"),
    ("program_calls", "ProgramCallsParser"),
    ("vision_tracking", "VisionTrackingParser"),
    ("welding", "WeldingParser"),
)

#: ``class _StatementParser(…)`` 的基类顺序（和上面的 import 顺序一致）。
PARSER_BASES = ("ApplicationsParser", "AttributesParser", "ControlsParser", "DataParser",
                "EquipmentParser", "ExpressionsParser", "IoParser", "MotionParser",
                "MotionOptionsParser", "ParametersParser", "ParserBaseParser",
                "PositionsParser", "ProgramCallsParser", "VisionTrackingParser",
                "WeldingParser")

# ---------------------------------------------------------------- 分派表
#: 「哪个 head 集合 → 交给哪个方法」。左边是 ``rules`` 里的集合名（原文先
#: ``LOAD_GLOBAL`` 这个集合，紧接着就调右边的那个方法），右边是方法名。
#:
#: 没有 head 集合、只认一个词头的几条写成 ``None``：``weave_statement``（WEAVE）、
#: ``spot_statement``（SPOT）、``auxiliary_program_statement``、``motion``、
#: ``timer``…… 原文那几处用的是词面量而不是集合。
DISPATCH = (
    ("FRAME_REFERENCE_HEADS", "frame_data_assignment"),
    ("CALIBRATION_START_HEADS", "calibration_statement"),
    ("CALIBRATION_END_HEADS", "calibration_statement"),
    ("CALIBRATION_EMPTY_HEADS", "calibration_statement"),
    ("DETECTION_HEADS", "calibration_statement"),
    ("TRACKING_HEADS", "tracking_statement"),
    ("PAINT_HEADS", "paint_statement"),
    ("WELD_TRACKING_HEADS", "weld_tracking_statement"),
    ("PROGRAM_HANDLER_HEADS", "program_handler_statement"),
    ("SPECIAL_APPLICATION_HEADS", "special_application_statement"),
    ("WELD_CONTROL_HEADS", "weld_control_statement"),
    ("CONTOUR_HEADS", "contour_statement"),
    ("SEAM_HEADS", "seam_statement"),
    (None, "weave_statement"),
    ("FORCE_HEADS", "force_statement"),
    ("SENSOR_HEADS", "sensor_statement"),
    (None, "spot_statement"),
    ("PRESS_HEADS", "press"),
    ("WATER_RESET_HEADS", "take"),
    ("LVC_APC_HEADS", "lvc_apc_statement"),
    (None, "auxiliary_program_statement"),
    ("ADDITIONAL_CONTROL_HEADS", "additional_control_statement"),
    (None, "offset_condition_statement"),
    (None, "vision_offset_condition_statement"),
    ("SPEED_LIMIT_HEADS", "speed_limit_statement"),
    ("ZONE_HEADS", "zone_statement"),
    ("MULTIGROUP_HEADS", "multigroup_motion"),
    ("READ_ONLY_INPUTS", "read_only_input_assignment"),
    ("DIGITAL_OUTPUTS", "timer"),
    ("NUMERIC_OUTPUTS", "timer"),
    (None, "motion"),
    ("ADVANCED_STANDALONE", "advanced_standalone"),
    ("FRAME_NUMBER_HEADS", "frame_number"),
    ("CONTROL_HEADS", "control_statement"),
)

#: ``parse`` 里按出现顺序调用的方法（原文的名字表，共 67 个）。分派是先来先走：
#: 前面命中的方法处理掉这条语句，后面的不再看。
DISPATCH_METHODS = (
    "mn_comment", "generated_program_end", "system_assignment", "placeholder_assignment",
    "remaining_mn_statement", "message_statement", "payload_statement", "override_statement",
    "frame_data_assignment", "collision_statement", "macro_numbered", "user_alarm", "call",
    "flag_assignment", "pl_assignment", "palletizing_statement",
    "diagnostic_record_statement", "calibration_statement", "ps_statement",
    "special_motion_statement", "when_statement", "receive_statement", "rsr_statement",
    "pnio_statement", "ibgn_statement", "ib_statement", "vision_statement",
    "pcvis_statement", "vis_statement", "tracking_statement", "paint_statement",
    "weld_tracking_statement", "program_handler_statement",
    "special_application_statement", "weld_control_statement", "contour_statement",
    "seam_statement", "weave_statement", "force_statement", "sensor_statement",
    "spot_statement", "press", "gun", "lvc_apc_statement", "auxiliary_program_statement",
    "additional_control_statement", "offset_condition_statement",
    "vision_offset_condition_statement", "speed_limit_statement", "zone_statement",
    "multigroup_motion", "typed_data_assignment", "read_only_input_assignment",
    "assignment", "timer", "advanced_standalone", "frame_number", "control_statement",
    "run_statement", "skip_condition", "if_statement", "for_statement", "select_else",
    "wait", "select", "action", "reference",
)

# ---------------------------------------------------------------- 指令头集合
#: ``rules.py`` 常量池里那 43 个值（集合 41 个 + 单独的词头 2 个另算）。
#: 顺序就是池里的顺序；名字与它们的对应没有硬配（见模块说明）。
HEAD_POOL_SIZE = 43

#: ``rules.py`` 里按顺序赋值的 33 个集合名（``ROOT`` 用的是路径片段，不在池里）。
HEAD_NAMES = (
    "ARITHMETIC", "COMPARISONS", "REFERENCES", "DIGITAL_OUTPUTS", "NUMERIC_OUTPUTS",
    "READ_ONLY_INPUTS", "ADVANCED_STANDALONE", "FRAME_NUMBER_HEADS",
    "FRAME_REFERENCE_HEADS", "GROUP_NAMES", "CONTROL_HEADS", "ADDITIONAL_CONTROL_HEADS",
    "SPEED_LIMIT_HEADS", "ZONE_HEADS", "MULTIGROUP_HEADS", "LVC_APC_HEADS",
    "CALIBRATION_START_HEADS", "CALIBRATION_END_HEADS", "CALIBRATION_EMPTY_HEADS",
    "DETECTION_HEADS", "TRACKING_HEADS", "PAINT_HEADS", "WELD_TRACKING_HEADS",
    "PROGRAM_HANDLER_HEADS", "SPECIAL_APPLICATION_HEADS", "WELD_CONTROL_HEADS",
    "CONTOUR_HEADS", "SEAM_HEADS", "FORCE_HEADS", "SENSOR_HEADS", "WATER_RESET_HEADS",
    "PRESS_HEADS", "SUPPORTED_HEADS",
)

#: ``rules.py`` 里那 33 个集合名，``parser.py`` 只 import 了其中的 29 个（剩下的
#: ``ARITHMETIC``、``COMPARISONS``、``REFERENCES``、``GROUP_NAMES`` 是别的模块用的）。
#: 这 29 个名字逐条来自 ``parser.py`` 第 1 行的名字表（第 30 到第 58 项）。
IMPORTED_HEADS = (
    "ADDITIONAL_CONTROL_HEADS", "ADVANCED_STANDALONE", "CALIBRATION_EMPTY_HEADS",
    "CALIBRATION_END_HEADS", "CALIBRATION_START_HEADS", "CONTOUR_HEADS", "CONTROL_HEADS",
    "DETECTION_HEADS", "DIGITAL_OUTPUTS", "FORCE_HEADS", "FRAME_NUMBER_HEADS",
    "FRAME_REFERENCE_HEADS", "LVC_APC_HEADS", "MULTIGROUP_HEADS", "NUMERIC_OUTPUTS",
    "PAINT_HEADS", "PRESS_HEADS", "PROGRAM_HANDLER_HEADS", "READ_ONLY_INPUTS",
    "SEAM_HEADS", "SENSOR_HEADS", "SPECIAL_APPLICATION_HEADS", "SPEED_LIMIT_HEADS",
    "SUPPORTED_HEADS", "TRACKING_HEADS", "WATER_RESET_HEADS", "WELD_CONTROL_HEADS",
    "WELD_TRACKING_HEADS", "ZONE_HEADS",
)

#: 池里最大的那个集合（41 个词头）：整套 MN 指令的总表的一半。
SUPPORTED_POOL = frozenset((
    "IB", "PL", "PS", "SD", "SE", "...", "COL", "RCV", "RSR", "RUN", "SEL", "VIS",
    "FIND", "IBGN", "NONE", "PNIO", "TOOL", "WHEN", "JOINT", "PCVIS", "LINEAR",
    "MACRO_", "SAMPLE", "VISION", "MESSAGE", "MONITOR", "PAYLOAD", "PR_CALL",
    "AUTOZONE", "DIAG_END", "DIAG_REC", "OVERRIDE", "WAITCONV", "TC_ONLINE",
    "DIAG_START", "PALLETIZING", "DIAG_REC_SEC", "SKIP CONDITION", "OFFSET CONDITION",
    "VOFFSET CONDITION", "TOOL_OFFSET CONDITION",
))

#: 池里那个 24 个词的集合：通用语句与三张运动指令的头。
KEYWORD_POOL = frozenset((
    "=", "A", "C", "CALL", "ELSE", "ENDFOR", "ENDIF", "FOR", "GUN", "IF", "J", "JMP",
    "L", "LBL", "OTHERWISE", "PR", "PRESS_MOTN", "R", "S", "SELECT", "SR", "TIMER",
    "UALM", "WAIT",
))

#: ``SUPPORTED_HEADS`` 是上面两个集合的并（65 个词头）。这一条是**推出来的**：
#: 两个集合都在池里、模块只 import 了一个 ``SUPPORTED_HEADS`` 名字，且不并的话
#: ``J``/``L``/``C`` 这些运动指令会被当成「未收录」——与原文后面的运动分派矛盾。
#: 第 105 轮从 ``rules.py`` 读到了真家伙：那边 ``SUPPORTED_HEADS`` 只有 41 个词，
#: 所以这个并集是复刻自己的判据，不是原文那个名字的内容（见 ``asbnrules``）。
SUPPORTED_HEADS = SUPPORTED_POOL | KEYWORD_POOL

# ---------------------------------------------------------------- 原文的分类表（第 105 轮）
#: ``rules.py`` 那 33 个分类表，逐条搬在 ``asbnrules`` 里；这边只借它的三个总账。
RULES_SET_COUNT = len(asbnrules.SET_NAMES)
RULES_WORDS = asbnrules.ALL_WORDS
RULES_SUPPORTED_HEADS = asbnrules.SUPPORTED_HEADS

# ---------------------------------------------------------------- 资源层（第 106 轮）
#: 原文这个 ``rules.py`` 除了 33 张表，顶上还有一层「从 json 读资源」的代码：
#: ``ROOT = Path(__file__).resolve().parents[2] / "resources" / "asbn"``，两个文件名
#: ``asbn-rules.json`` / ``asbn-tokens.json``，三个函数都挂 ``@lru_cache(maxsize=1)``。
#: 这一层搬在 ``app/asbnresources.py``，这边只报它的现状。
RULES_RESOURCE_DIR = asbnrules.RESOURCE_DIR
RULES_RESOURCE_FILES = (asbnrules.RULES_FILE, asbnrules.TOKENS_FILE)
RULES_RESOURCE_CACHE = asbnrules.RESOURCE_CACHE_SIZE

#: 原文发货的 exe 里**没有**那两个 json（整份 exe 搜不到它们的名字，exe 旁边也只有
#: ``config/``），所以这里是空集合；原文的 ``rule_data()`` 缺文件时是直接抛错，
#: 复刻这条「没有就当空」的退路只为不炸，见 ``asbnrules.resource_ids``。
RULES_RESOURCE_IDS = asbnrules.resource_ids()

#: 「原文这一层认得这个词头」的合并口径：池里的 65 个，加上 33 个分类表里出现过的词。
#: 后者原先是缺的 —— 光靠池子，``RDI``/``WDO``/``UFRAME`` 这些会被当成不认识的指令。
KNOWN_HEADS = SUPPORTED_HEADS | RULES_WORDS

#: 原文明确只说「尚未实现规则」的八个词头：``...`` 加这七个。
#: 逐条来自 ``parse`` 里那两句相邻的常量（``'...'`` 与这七词组成的集合）。
UNIMPLEMENTED_HEADS = frozenset(("...", "AUTOZONE", "SAMPLE", "SD", "SE", "SEL", "TOOL",
                                 "WAITCONV"))

# ---------------------------------------------------------------- 规则号与话术
#: 原文这一层用到的 14 个规则号（全文件就这 14 个带点的名字）。
RULE_SLASH_PREFIX = "mn.slash_prefix"
RULE_SINGLE_COMMENT = "comment.single_line_source"
RULE_LONG_COMMENT = "comment.double_minus_source"
RULE_GENERATED_END = "program.generated_subprogram_end"
RULE_UNIMPLEMENTED = "kernel.unimplemented_statement"
RULE_LBL_LITERAL = "label.definition_literal"
RULE_LBL_COMMENT_LIMIT = "label.comment_byte_limit"
RULE_LBL_ASCII = "label.ascii_comment"
RULE_SPOT_WATER = "spot.reset_water"
RULE_VISION_MODES = "vision.mn_modes"
RULE_FOR = "for.statement_structure"
RULE_IF = "if.block_statement"
RULE_JUMP = "jump.target_structure"
RULE_OTHERWISE = "select.otherwise"

RULES = (RULE_SLASH_PREFIX, RULE_SINGLE_COMMENT, RULE_LONG_COMMENT, RULE_GENERATED_END,
         RULE_UNIMPLEMENTED, RULE_LBL_LITERAL, RULE_LBL_COMMENT_LIMIT, RULE_LBL_ASCII,
         RULE_SPOT_WATER, RULE_VISION_MODES, RULE_FOR, RULE_IF, RULE_JUMP, RULE_OTHERWISE)

#: 原文写问题等级只用这三个词（``emit`` 的等级参数）；复刻面板上换三个中文词。
LEVEL_WORDS = ("warning", "unknown", "not_implemented")
#: 第 118 轮起这张表只有 ``asbnmodels`` 那一份；这一层原来多留的
#: ``"not_implemented"`` 那一格的词与兜底同值（即 ``PANEL_INFO``），删掉后 `panel_level` 给的一样。

#: 原文这一层吐出来的话，一句不改（23 条，含拼接用的两截）。
M_SPLIT_ROLES = "组合各职责的解析器并分派语句。"
M_LONG_NEEDS_SEMICOLON = "LS 长注释需要末尾分号，不能一直读取到文件结束。"
M_LONG_SPANS_LINES = "该长注释跨物理行，原文连接和保存字节数仍需确认。"
M_COMMENT_NEEDS_NEWLINE = "注释原文读取依赖物理换行，片段末尾的完整源缓冲仍需确认。"
M_COMMENT_ENCODING = "注释的源字节编码及多字节截断边界仍需确认。"
M_COMMENT_CONTROL = "注释含非标准控制字符，原生读取边界仍需确认。"
M_COMMENT_OVER = "注释超过 "
M_COMMENT_OVER_TAIL = " 个源字节，ASBN 保存时会截断。"
M_END_ONLY_MINUS = "子程序分隔在前 100 个 token 内只接受独立减号。"
M_END_MINUS_COUNT = "子程序分隔至少需要 3 个独立减号 token。"
M_END_CLOSES = "该分隔会关闭生成子程序，实际句柄和完整程序上下文仍需确认。"
M_END_LIMIT = "原生分隔只读取前 100 个 token，之后的边界仍需确认。"
M_SLASH_PREFIX = "// 是构建前置标记，后面的指令仍会被解析；运行效果需设备确认。"
M_UNIMPLEMENTED = "该指令或动态宏尚未实现规则，不能判为语法错误。"
M_RESET_WATER = "RESET WATER 需要点焊应用模式2且设备数量大于0。"
M_FIND = "独立 FIND 的前置解析和后续行处理尚未完整覆盖。"
M_BLOCK_CONTEXT = "该块语句的上下文匹配尚待下游验证。"
M_LBL_SPECIAL = "LBL 定义的特殊形式尚未恢复。"
M_LBL_ENCODING = "LBL 注释的源编码或分号边界仍需确认。"
M_LBL_OVER = "LBL 注释不能超过 "
M_LBL_OVER_TAIL = " 个源字节。"
M_LBL_CONTROL = "LBL 注释不接受 ASCII 控制字符。"
M_OTHERWISE = "OTHERWISE 的单行/块上下文尚未完整恢复。"

#: 三条硬上限与两个计数，都是原文资源里写明的数字。
COMMENT_BYTE_LIMIT = 32        # ``!`` 注释：最多 32 源字节
LONG_COMMENT_BYTE_LIMIT = 245  # ``--`` 长注释：最多 245 源字节
LBL_COMMENT_BYTE_LIMIT = 16    # LBL 冒号注释：最多 16 源字节
GENERATED_MINUS_MIN = 3        # ``- - - ;`` 至少三个减号
GENERATED_TOKEN_LIMIT = 100    # 子程序分隔只看前 100 个 token
LBL_NUMBER_EXCLUSIVE_MAX = 32768  # LBL 编号必须小于它
CONTINUATION_RECORD_BYTES = 2  # ``--`` 多物理行时每行记 2 字节
MINIMUM_ASCII_BYTE = 32        # LBL 注释逐字节要求不小于 0x20


# ---------------------------------------------------------------- 小零件
class Token(object):
    """一行里的一个词（带着它在本行的列号，0 起）。"""

    __slots__ = ("text", "column")

    def __init__(self, text, column):
        self.text = text
        self.column = column

    def __repr__(self):
        return "Token(%r, %d)" % (self.text, self.column)


#: 认词：单引号串、双引号串、一串非空白非分号、单独的分号。
WORD_RE = re.compile(r"'(?:[^']*)'|\"(?:[^\"]*)\"|[^\s;]+|;")

#: ``LBL[3:注释]`` 这种带冒号注释的标签定义（原文还认 ``*`` 与 ``...`` 两种特殊形式）。
LBL_COMMENT_RE = re.compile(r"^LBL\s*\[\s*(?:\d+|\*|\.\.\.)\s*(?::([^\]]*))?\]", re.I)

#: ``!`` 与 ``//`` 之外，注释正文里允许出现的空白（原文逐字节过滤 ``>=0x20``）。
ALLOWED_WHITESPACE = " \t\r\n\v\f"


def mn_lines(content):
    """``(行号, 去掉 LS 行号后的正文)``，只出 ``/MN`` 到 ``/END``（或下一个段）之间的行。

    ``/MN`` 段里才是语句，``/POS`` 段是位置定义、``/ATTR`` 是属性，都不该按语句查。
    """
    in_mn = False
    for number, text in physical_lines(content):
        body = text
        match = LINE_NO.match(body)
        if match:
            body = match.group(1)
        marker = SECTION_RE.match(body)
        if marker:
            in_mn = marker.group(1) == "/MN"
            continue
        if in_mn:
            yield number, body


def words_of(text):
    """一行切成 ``Token`` 列表（分号自己算一个词）。"""
    return [Token(match.group(0), match.start()) for match in WORD_RE.finditer(text or "")]


def _is_ascii(text):
    try:
        text.encode("ascii")
    except (UnicodeError, AttributeError):
        return False
    return True


def _head_of(word):
    """一个词的头：去掉 ``[``/``(``/``{``/``:`` 之后的部分，大写。

    ``LBL[3:abc]`` 这种连着写的一整段，头就是 ``LBL``。
    """
    text = str(word or "").strip()
    for index, character in enumerate(text):
        if character in "[({:":
            return text[:index].upper()
    return text.upper()


def _problem(level, line, column, length, message, rule):
    """原文 ``emit`` 的等价物：面板要的形状（等级中文、列号 1 起）。"""
    return PanelProblem(panel_level(level), int(line), int(column) + 1,
                        max(1, int(length or 1)), message, rule)


class _Checker(object):
    """按行判原文这一层的几条硬规矩，攒下问题（同一位置同一句只报一次）。"""

    def __init__(self):
        self.output = []
        self._said = set()

    def report(self, level, message, rule, line, column, length=1):
        key = (rule, line, column, message)
        if key in self._said:
            return
        self._said.add(key)
        self.output.append(_problem(level, line, column, length, message, rule))

    # -- 每一行 ----------------------------------------------------------
    def line(self, number, body):
        stripped = body.strip()
        if not stripped:
            return
        shift = len(body) - len(body.lstrip())
        if stripped.startswith("//"):
            # 前置标记：后面的指令照样解析，只是效果要设备确认。
            self.report("unknown", M_SLASH_PREFIX, RULE_SLASH_PREFIX, number, shift, 2)
        if stripped.startswith("--"):
            self.long_comment(number, stripped, shift)
            return
        tokens = words_of(stripped)
        if not tokens:
            return
        head = _head_of(tokens[0].text)
        if tokens[0].text == "-":
            self.generated_end(number, tokens, shift)
        elif head == "LBL":
            self.label_comment(number, stripped, shift)
        if head in UNIMPLEMENTED_HEADS:
            self.report("unknown", M_UNIMPLEMENTED, RULE_UNIMPLEMENTED, number,
                        shift + tokens[0].column, len(tokens[0].text))

    # -- `--` 长注释 -----------------------------------------------------
    def long_comment(self, number, stripped, shift):
        """``--`` 一直读到本物理行的分号；没分号就不算结束，超过 245 源字节要截断。"""
        rest = stripped[2:]
        body = rest.rstrip()
        # 第 203 轮补充：`--ch:` / `--en:` 是多语言注释的标记，写到行尾就成立，
        # 不要求分号。原来不分青红皂白按 `--` 长注释处理，光敲一个 `--ch:`
        # 就报「LS 长注释需要末尾分号，不能一直读取到文件结束。」——原版不报。
        if rest[:3].lower() in ("ch:", "en:"):
            payload = rest[3:].rstrip()
            if len(payload) > LONG_COMMENT_BYTE_LIMIT:
                self.report("warning",
                            M_COMMENT_OVER + str(LONG_COMMENT_BYTE_LIMIT) + M_COMMENT_OVER_TAIL,
                            RULE_LONG_COMMENT, number, shift + 2, 2)
            return
        if not body.endswith(";"):
            self.report("error", M_LONG_NEEDS_SEMICOLON, RULE_LONG_COMMENT, number,
                        shift, 2)
            return
        payload = body[:-1].rstrip()
        if not _is_ascii(payload):
            self.report("unknown", M_COMMENT_ENCODING, RULE_LONG_COMMENT, number,
                        shift, 2)
            return
        if any(character not in ALLOWED_WHITESPACE and ord(character) < MINIMUM_ASCII_BYTE
               for character in payload):
            self.report("unknown", M_COMMENT_CONTROL, RULE_LONG_COMMENT, number, shift, 2)
            return
        if len(payload) > LONG_COMMENT_BYTE_LIMIT:
            self.report("warning",
                        M_COMMENT_OVER + str(LONG_COMMENT_BYTE_LIMIT) + M_COMMENT_OVER_TAIL,
                        RULE_LONG_COMMENT, number, shift, 2)

    # -- `- - - ;` 子程序分隔 --------------------------------------------
    def generated_end(self, number, tokens, shift):
        """至少三个独立减号；前 100 个 token 内不许有别的东西。"""
        window = tokens[:GENERATED_TOKEN_LIMIT]
        others = [token for token in window if token.text not in ("-", ";")]
        if others:
            self.report("error", M_END_ONLY_MINUS, RULE_GENERATED_END, number,
                        shift + others[0].column, len(others[0].text))
            return
        count = sum(1 for token in window if token.text == "-")
        if count < GENERATED_MINUS_MIN:
            self.report("error", M_END_MINUS_COUNT, RULE_GENERATED_END, number,
                        shift + tokens[0].column, 1)
            return
        if len(tokens) > GENERATED_TOKEN_LIMIT and not any(token.text == ";"
                                                          for token in window):
            self.report("unknown", M_END_LIMIT, RULE_GENERATED_END, number,
                        shift + tokens[0].column, 1)

    # -- `LBL[3:注释]` ---------------------------------------------------
    def label_comment(self, number, stripped, shift):
        """冒号后的注释按源字节数，最多 16 个；空格与引号也算长度。"""
        match = LBL_COMMENT_RE.match(stripped)
        if not match or match.group(1) is None:
            return
        comment = match.group(1)
        start = shift + match.start(1)
        if not _is_ascii(comment):
            self.report("unknown", M_LBL_ENCODING, RULE_LBL_ASCII, number, start,
                        len(comment))
            return
        if len(comment) > LBL_COMMENT_BYTE_LIMIT:
            self.report("error",
                        M_LBL_OVER + str(LBL_COMMENT_BYTE_LIMIT) + M_LBL_OVER_TAIL,
                        RULE_LBL_COMMENT_LIMIT, number, start, len(comment))
            return
        if any(ord(character) < MINIMUM_ASCII_BYTE for character in comment):
            self.report("error", M_LBL_CONTROL, RULE_LBL_ASCII, number, start,
                        len(comment))


def problems(content, filename=None):
    """原文这一层能定下来的问题（列表里每项都是一条 ``PanelProblem``）。

    ``filename`` 原文这一层用不到（子程序名走 ``program_calls``），留着只为了和
    其它 asbn 层的 ``problems`` 同形。

    只报**有确定判据**的几条：``//`` 前置、``--`` 长注释、``- - -`` 子程序分隔、
    LBL 冒号注释、八个「未实现规则」的词头。原文另有五句要看上下文才敢说
    （RESET WATER 的应用模式、独立 FIND 的后续行、块语句的上下文、LBL 特殊形式、
    OTHERWISE 的单行/块），本轮不接，免得把对的程序报成错的。
    """
    checker = _Checker()
    for number, body in mn_lines(content):
        checker.line(number, body)
    return checker.output


# ---------------------------------------------------------------- 查询用的小函数
def supported(head):
    """这个词头原文认不认（池里的 65 个，或 33 个分类表里出现过的词）。"""
    return str(head or "").strip().upper() in KNOWN_HEADS


def classify(head):
    """这个词头归哪一层：``UNIMPLEMENTED_HEADS`` / ``KEYWORD_POOL`` / ``SUPPORTED_POOL`` /
    ``RULES_SETS``（落在 ``rules.py`` 某个分类表里）。

    先查池子里那两个集合，再问 ``asbnrules``。查不到返回 ``None``。
    """
    word = _head_of(head)
    if word in UNIMPLEMENTED_HEADS:
        return "UNIMPLEMENTED_HEADS"
    if word in KEYWORD_POOL:
        return "KEYWORD_POOL"
    if word in SUPPORTED_POOL:
        return "SUPPORTED_POOL"
    if asbnrules.owners(word):
        return "RULES_SETS"
    return None


def rules_owners(head):
    """原文 ``rules.py`` 里这个词头落在哪些分类（按原文字面顺序，可能不止一个）。"""
    return asbnrules.owners(_head_of(head))

