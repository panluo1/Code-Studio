# -*- coding: utf-8 -*-
"""原文 ``app/core/asbn/parser_base.py`` 的复刻：公共游标、引用检查和错误恢复。

原文的形状（现读转储 ``parser_base.pyc`` 得到的，一条条对得上；文件 34,988 字节，
头 16 字节之后是 marshal，magic ``cb 0d 0d 0a`` = CPython 3.12）：

* 模块体 122 字节，模块级 19 个名字，常量池 117 条字串（去重后 86 条）；
* ``_Stop`` 在第 21 行，类体 20 字节，身上只有 ``__init__(self, recoverable)``，18 字节；
* ``ParserBaseParser`` 在第 25 行，类体 162 字节，挂 17 个方法、字节码合计 17,196 字节，
  连 ``_Stop.__init__`` 的 18 字节一共 17,214 字节，另有 5 个推导式合计 362 字节
  （第 217 / 219 / 426 / 428 / 464 行）；
* 最大的一个方法是 ``scan_references``（第 201 行，11,668 字节，62 个局部变量），
  一个人占了全文三分之二；其余 16 个方法加起来 5,528 字节；
* 含中文的字串 24 条 = 1 条模块文档串 + 4 条方法文档串 + 19 条话术，逐条照抄在 ``MESSAGES``；
* 带点号的规则号 11 条，落在 6 个前缀上（``reference`` 5 条，``expression`` 2 条，
  ``assignment`` / ``condition`` / ``motion`` / ``position`` 各 1 条），见 ``RULE_IDS``。

三档交代清楚：

1. **观察到的**：方法名、首行、字节码长度、参数个数、局部变量表（``VARNAMES`` 逐条照抄）、
   常量池字串、推导式所在行号 —— 这些是读 marshal 直接看到的。
2. **推出来的**（``DERIVED`` 里每条都写理由）：每个方法体里那几行判据，是从局部变量名
   加常量池字串反推的。静态读 ``.pyc`` 拿到的是结构不是指令，所以「哪一行先判什么」
   有一半是要猜的 —— 这一档全部标了「推断」。
3. **没搬 / 窄了的**（``NOT_REPRODUCED`` / ``NARROWED``）：原文的 ``rule_data`` 整张规则
   数据表还没落地；``Statement`` 上的 ``opens_generated_program`` /
   ``closes_generated_program`` 两个字段复刻里没有；``_Stop.recoverable`` 这两个方向
   原文没直说怎么用，复刻定了一套并写明了。

和前面几轮的说法对一下：``asbnapplications._Parser`` 是第 108 轮给 ``applications``
层临时搭的游标，它自己的注释里就写着「原文那层是 ``parser_base``（还没搬）」。这一轮
把原文那层搬成独立模块，**但先不动 ``_Parser`` / ``DataParser`` / ``WeldingParser``
的身子** —— 那三支各有自己的自检套件，换底座要单独一轮，写进 ``NOT_REPRODUCED`` 的
``wiring`` 那一条。所以这一层现在能单独跑、能被 ``import``、能被 ``problems()`` 调，
但还不在解析流水线上。

第 115 轮接上了三支，第 116 轮又把 ``asbnparameters`` / ``asbnpositions`` /
``asbnprogramcalls`` 三支里各那支 ``_Parser`` 也接到同一份游标上（六条都记在 ``WIRED``
里）：三支各删掉自己写的 ``more`` / ``peek`` / ``take`` / ``word``，只留本模块自己的
``at_symbol`` / ``skip_group`` / ``report`` 这些活儿。为了让 ``peek(1)`` / ``peek(2)``
照旧能往后看，``Cursor.peek`` 与这里重写的 ``peek`` 都加了 ``ahead`` 参数，``ahead=0``
的行为与第 115 轮一字不差。**这三支同样是复刻侧的桥**：原文 ``parameters.py`` /
``positions.py`` / ``programcalls.py`` 里没有 ``from .parser_base import …``，它们各自
的 token 走位是写在自己类里的。
"""

from __future__ import absolute_import

import contextlib
from contextlib import contextmanager

import asbnmodels as models
import asbnrules as rules
from asbnmodels import Diagnostic, Token, _integer

__all__ = [
    "ParserBaseParser", "Cursor", "_Stop", "MESSAGES", "RULE_IDS", "METHOD_SIZES",
    "VARNAMES", "PROVIDED", "RENAMED", "NOT_REPRODUCED", "NARROWED", "DERIVED",
    "EXTRA_METHODS", "CURSOR_METHODS", "WIRED", "wired_consumers",
    "ORIGINAL_MODULE", "ORIGINAL_BYTES", "ORIGINAL_CODE_OBJECTS",
    "ORIGINAL_METHODS", "ORIGINAL_METHOD_BYTECODE", "ORIGINAL_NAMES",
    "ORIGINAL_DOCSTRING", "ORIGINAL_MESSAGES", "ORIGINAL_RULE_IDS",
    "statement_of", "problems", "statement_problems", "pending_names", "surface",
]

# ---------------------------------------------------------------- 原文的数
ORIGINAL_MODULE = "app/core/asbn/parser_base.py"
ORIGINAL_BYTES = 34988
ORIGINAL_CODE_OBJECTS = 26
ORIGINAL_MODULE_BYTECODE = 122
ORIGINAL_MODULE_NAME_COUNT = 19
ORIGINAL_STRINGS = 117
ORIGINAL_STRINGS_UNIQUE = 86
ORIGINAL_CJK_STRINGS = 24
ORIGINAL_MESSAGES = 19
ORIGINAL_RULE_IDS = 11
ORIGINAL_RULE_PREFIXES = 6
ORIGINAL_DOCSTRING = "公共游标、引用检查和错误恢复。"
ORIGINAL_STOP = "_Stop"
ORIGINAL_STOP_LINE = 21
ORIGINAL_STOP_BYTECODE = 20
ORIGINAL_STOP_INIT_BYTECODE = 18
ORIGINAL_CLASS = "ParserBaseParser"
ORIGINAL_CLASS_LINE = 25
ORIGINAL_CLASS_BYTECODE = 162
ORIGINAL_METHODS = 17
ORIGINAL_METHOD_BYTECODE = 17196
ORIGINAL_METHOD_TOTAL = 17214
ORIGINAL_GENEXPRS = 5
ORIGINAL_GENEXPR_BYTECODE = 362
ORIGINAL_LARGEST_METHOD = "scan_references"
ORIGINAL_LARGEST_BYTECODE = 11668

#: 模块级 ``co_names``，19 条，顺序是原文的（``__doc__`` 打头）。
ORIGINAL_NAMES = (
    "__doc__", "contextlib", "contextmanager", "models", "Diagnostic", "Token",
    "_integer", "rules", "ADVANCED_STANDALONE", "COMPARISONS", "DIGITAL_OUTPUTS",
    "FRAME_NUMBER_HEADS", "MULTIGROUP_HEADS", "NUMERIC_OUTPUTS", "REFERENCES",
    "rule_data", "Exception", "_Stop", "ParserBaseParser",
)

# ---------------------------------------------------------------- 行文常量
#: 语句尾。原文字面量里没有分号 —— 这个记号原文是从 ``models`` 与规则表那边拿的；
#: 复刻这边 ``asbnapplications.STATEMENT_END`` 就是同一个值，这里照抄。
STATEMENT_END = ";"

#: SR 注释的源字节上限（原文常量池里的 ``16``）。
SR_COMMENT_BYTES = 16

#: 直接下标的上限（原文常量池里的 ``32767``）。
DIRECT_INDEX_MAX = 32767

#: 占位写法：原文常量池里那个孤零零的 ``'...'`` 就是这个用场。
PLACEHOLDERS = ("...", "*")

#: 间接引用头：``R[1]`` 与 ``AR[1]`` 这类，实际取值要连上设备才知道。
INDIRECT_HEADS = ("R", "AR")

OPENERS = ("[", "(", "{")
CLOSERS = ("]", ")", "}")
PAIRS = {"[": "]", "(": ")", "{": "}"}

#: 原文模块级 ``co_names`` 里有这 7 个分类名（``ADVANCED_STANDALONE``、``COMPARISONS``、
#: ``DIGITAL_OUTPUTS``、``FRAME_NUMBER_HEADS``、``MULTIGROUP_HEADS``、``NUMERIC_OUTPUTS``、
#: ``REFERENCES``），都是从 ``rules`` 上取下来的；复刻照原样摆一份，取不到就给空表。
ADVANCED_STANDALONE = getattr(rules, "ADVANCED_STANDALONE", ())
COMPARISONS = getattr(rules, "COMPARISONS", ())
DIGITAL_OUTPUTS = getattr(rules, "DIGITAL_OUTPUTS", ())
FRAME_NUMBER_HEADS = getattr(rules, "FRAME_NUMBER_HEADS", ())
MULTIGROUP_HEADS = getattr(rules, "MULTIGROUP_HEADS", ())
NUMERIC_OUTPUTS = getattr(rules, "NUMERIC_OUTPUTS", ())
REFERENCES = getattr(rules, "REFERENCES", ())

#: 算术运算符与数学指令：出现在引用前面 / 名字上时，算表达式里的操作数。
ARITHMETIC = getattr(rules, "ARITHMETIC", ())

#: 原文 ``_integer`` 之外这一层自己认的整数写法：只认十进制数字 token。
DIGITS = "0123456789"

# ---------------------------------------------------------------- 话术
#: 原文常量池里 19 条话术，逐条照抄（顺序按它们在池子里出现的先后）。
MESSAGES = (
    "已完成的语句后有多余内容。",
    "该语句的后续参数尚未恢复，暂不能完整检查。",
    "逻辑语句末尾缺少分号；编辑器文本请使用 editor 模式。",
    " 引用缺少右方括号 ]。",
    "引用下标不能为空。",
    "SR 注释的源字节编码与截断位置仍需确认。",
    "SR 注释超过 16 个源字节，ASBN 保存时会截断。",
    "PR 分量引用缺少下标。",
    "PR 运动组或扩展引用形式尚待确认。",
    "P 直接下标应为 1～32767 的整数。",
    "直接下标超过已确认的解析上限 32767。",
    "下标 0 的设备语义尚未确认。",
    "间接下标的实际取值和设备容量需要运行时确认。",
    "该下标占位或扩展形式尚待确认。",
    "引用下标应为整数或已确认的 R/AR 间接引用。",
    "此处需要 ",
    " 引用。",
    "引用名称后缺少左方括号 [。",
    "引用缺少右方括号 ]。",
)

#: 原文常量池里带点号的串一共 **13** 条，但其中两条是碎片，不是完整规则号：
#: ``'...'``（占位写法本身）和 ``'reference.'``（拼前缀用的半截）。剩下 11 条才是
#: 完整的「前缀.分支」规则号 —— 下面的 ``RULE_IDS`` 就是这 11 条。
ORIGINAL_DOTTED = 13
ORIGINAL_RULE_FRAGMENTS = ("...", "reference.")

#: 11 条带点号的规则号，以及各自在这一层落在哪一支上。
RULE_IDS = {
    "reference.brackets": "方括号本身不对：缺左括号 / 缺右括号 / 下标为空",
    "reference.common_direct_index": "普通寄存器上的直接下标",
    "reference.indirect_and_placeholder": "间接引用、占位写法和写不成下标的词",
    "reference.pr_component": "PR 这一支：缺下标、运动组或扩展形式",
    "reference.sr_comment_bytes": "SR 注释的源字节数与截断",
    "position.p_literal_index": "位置那一支的直接下标：范围、上限、0 的语义",
    "assignment.sr_reference": "赋值右边的 SR 注释",
    "condition.whole_reference": "比较符后面整段引用当条件一侧",
    "expression.numeric_operand_dispatch": "运算符后面的数值操作数是引用",
    "expression.math_register_arguments": "数学指令括号里的寄存器参数",
    "motion.advanced_scalar_parameter": "高级独立指令的标量参数",
}

#: 原文常量池里有 ``'unknown'`` 与 ``'not_implemented'`` 两个词：前者是默认规则号，
#: 后者是「这条还没实现」的置信标记。
DEFAULT_RULE_ID = "unknown"
DEFAULT_CONFIDENCE = "not_implemented"


class Cursor(object):
    """公共游标（第 115 轮从 ``ParserBaseParser`` 里提出来的一段，语义一个字没改）。

    原文这一层没有单独一个「游标类」：``__init__`` 的两张预扫表、``peek``、``take``、
    ``field_end``、``find_separator``、``reference_length``、``bracket_of`` 这七样
    只碰 ``tokens`` / ``index`` 两张预扫表，跟诊断、报错都不相干。第 115 轮把它们
    提到这一支，于是下面两支一起用同一份实现：

    * ``ParserBaseParser``（原文那 17 趟方法的家）；
    * 复刻侧三支解析器共用的 ``asbnapplications._Parser``
      （``asbndata.DataParser`` 与 ``asbnwelding.WeldingParser`` 都从它拿游标）；
    * 第 116 轮接上来的 ``asbnparameters._Parser`` / ``asbnpositions._Parser`` /
      ``asbnprogramcalls._Parser``（各删掉自己那四个，见 ``WIRED``）。

    差别只有一处：``peek`` 走到末尾时这一支给 ``None``，``ParserBaseParser``
    给原文那个「语句尾」token —— 后者重写这一支，见下面的 ``peek``。
    """

    def __init__(self, tokens=None):
        self.tokens = list(tokens or ())
        self.index = 0
        self.last = None
        self._prescan()

    def _prescan(self):
        """预扫：每一对 ``[`` ``]`` 的下标（按出现顺序），以及每个 token 站第几个。

        ``token_indices`` 用 ``id()`` 换下标：报错时要从一个 token 找回它自己
        站在第几个。原文 ``__init__`` 的局部变量 ``stack i token`` 就是这两张表。
        """
        self.closures = []
        stack = []
        for i, token in enumerate(self.tokens):
            if token.text == "[":
                stack.append(i)
            elif token.text == "]" and stack:
                self.closures.append((stack.pop(), i))
        self.token_indices = {id(token): i for i, token in enumerate(self.tokens)}

    # ------------------------------------------------------------ 游标
    def __len__(self):
        return len(self.tokens)

    def more(self):
        return self.index < len(self.tokens)

    def peek(self, ahead=0):
        """看第 ``index + ahead`` 个 token，不吃掉；越界给 ``None``。

        第 116 轮加 ``ahead``：``asbnparameters`` 与 ``asbnprogramcalls`` 原来自己那份
        ``peek`` 就带这个参数（「这个记号后面跟的是不是 ``[``」这类判断要往后看一两格），
        收上来时照它们原来的口径写，``ahead=0`` 与第 115 轮一模一样。
        """
        position = self.index + ahead
        if 0 <= position < len(self.tokens):
            return self.tokens[position]
        return None

    def take(self):
        """吃掉一格并把游标往前挪，顺手记下 ``last``。"""
        token = self.peek()
        if token is not None:
            self.index += 1
            self.last = token
        return token

    def text(self):
        """当前 token 的源文本；末尾给空串。"""
        token = self.peek()
        return "" if token is None else token.text

    def word(self):
        """当前 token 的大写词形；空着或不是名字就给空串。"""
        token = self.peek()
        if token is None:
            return ""
        if getattr(token, "kind", "") in ("keyword", "identifier", "identifier"):
            return token.text.upper()
        return ""

    def at(self, *texts):
        """当前位置是不是这几个记号之一。"""
        token = self.peek()
        return token is not None and token.text in texts

    def at_end(self):
        """到语句尾：没有 token 了，或者已经撞上分号。"""
        return not self.more() or self.at(STATEMENT_END)

    # ------------------------------------------------------------ 括号与边界
    def bracket_of(self, opening):
        """``opening`` 是名字的下标时，换成它后面那个 ``[`` 的下标。"""
        if 0 <= opening < len(self.tokens) and self.tokens[opening].text == "[":
            return opening
        return opening + 1

    def reference_length(self, opening):
        """一对 ``[`` ``]`` 之间连括号一共几个 token；配不上就回 ``0``。"""
        for start, end in self.closures:
            if start == opening:
                return end - start + 1
        return 0

    def field_end(self, start=0):
        """只在当前参数的分隔符处恢复，成对括号内的逗号不属于外层。

        常量池里只有 ``']'`` ``')'`` ``'}'`` 三个收括号加 ``1`` / ``-1``；局部变量是
        ``opening depth pairs index word``。读法：一边走一边数深度，深度回到 0 时碰到的
        逗号就是本参数的边界，走不到就回 ``-1``（那个 ``-1`` 就是它）。
        """
        opening = 0
        depth = 0
        pairs = PAIRS
        for index in range(start, len(self.tokens)):
            word = self.tokens[index].text
            if word in pairs:
                opening += 1
                depth += 1
            elif word in CLOSERS:
                if depth > 0:
                    opening -= 1
                    depth -= 1
            elif word == "," and depth == 0:
                return index
        return -1

    def find_separator(self, words=(",",)):
        """从游标处往右找第一个不在括号里的分隔符，找不到回 ``-1``。

        局部变量是 ``square round_depth i token``：方括号数与圆括号深度分开数，
        所以 ``R[1,2]`` 里那个逗号不算外层分隔符。
        """
        square = 0
        round_depth = 0
        for i in range(self.index, len(self.tokens)):
            token = self.tokens[i]
            word = getattr(token, "text", "") or ""
            if word == "[":
                square += 1
            elif word == "]":
                if square > 0:
                    square -= 1
            elif word == "(":
                round_depth += 1
            elif word == ")":
                if round_depth > 0:
                    round_depth -= 1
            elif square == 0 and round_depth == 0 and word in words:
                return i
        return -1


#: 第 115 轮接上这一份游标的三支解析器，第 116 轮又接上三支：(名字, 在哪个文件, 管哪一块)。
#: 原文这一层自己不实例化它们，接线是复刻这边的桥 —— 记在这里，便于一条条对。
WIRED = (
    ("asbnapplications._Parser", "asbnapplications.py", "面板那条链的游标"),
    ("asbndata.DataParser", "asbndata.py", "数据参数与代码行"),
    ("asbnwelding.WeldingParser", "asbnwelding.py", "焊接与跟踪参数"),
    ("asbnparameters._Parser", "asbnparameters.py", "公共编号与具名参数"),
    ("asbnpositions._Parser", "asbnpositions.py", "位置与坐标那一族指令"),
    ("asbnprogramcalls._Parser", "asbnprogramcalls.py", "程序调用与程序目标"),
)


def wired_consumers():
    """共用这一份游标的三支解析器名字。"""
    return tuple(name for name, _path, _note in WIRED)


class _Stop(Exception):
    """原文第 21 行的内部信号：某处读不下去，交回给 ``recover`` 去恢复。

    ``__init__``（第 22 行，18 字节）只有一个局部变量 ``recoverable``，
    所以这一支就是「记下这个参数能不能接着恢复」。
    """

    def __init__(self, recoverable=True):
        self.recoverable = recoverable


class ParserBaseParser(Cursor):
    """原文第 25 行那个基类：一支游标、一套报错、一套恢复，加整段引用检查。

    签名是从 ``co_varnames`` 上直接读到的：``__init__`` 收 3 个位置参数
    （``self statement diagnostics``），局部变量表后面还有 ``group_mask pr_capacity``，
    所以后两个是可选的关键字。第 115 轮把「两支预扫表 + peek/take + 边界三件」
    提到基类 ``Cursor`` 上，这里只留报错、恢复和整段引用检查。
    """

    def __init__(self, statement, diagnostics=None, group_mask=None,
                 pr_capacity=None):
        self.statement = statement
        Cursor.__init__(self, getattr(statement, "tokens", ()) or ())
        self.diagnostics = [] if diagnostics is None else diagnostics
        self.group_mask = group_mask
        self.pr_capacity = pr_capacity
        self.unknowns = []
        #: 已经报过的 (行, 列, 规则号)，同一个位置同一句话不重复堆。
        self.seen = set()
        #: (行, 列) → 这一列上最近那条 ``Diagnostic``，供 ``reject`` 复用。
        self.error_spans = {}
        #: 原文 ``Statement`` 上的两个字段，复刻的 ``Statement`` 里没有，见 NOT_REPRODUCED。
        self.opens_generated_program = bool(
            getattr(statement, "opens_generated_program", False))
        self.closes_generated_program = bool(
            getattr(statement, "closes_generated_program", False))

    # ------------------------------------------------------------ 游标
    def peek(self, ahead=0):
        """看下一个 token，不吃掉；到语句尾就给原文那个「语句尾」token。

        ``ahead`` 与 ``Cursor.peek`` 同义（第 116 轮加的）：只有 ``ahead=0`` 走到末尾时
        才给语句尾那个记号，往后看越界给 ``None``。
        """
        position = self.index + ahead
        if 0 <= position < len(self.tokens):
            return self.tokens[position]
        return self.statement.end if ahead == 0 else None

    def take(self):
        """吃掉一个 token 并把游标往前挪一格。"""
        token = self.peek()
        if self.index < len(self.tokens):
            self.index += 1
        return token

    # ------------------------------------------------------------ 报错
    def emit(self, level, message, rule_id=None, token=None, confidence="static"):
        """记一条 ``Diagnostic``（原文 988 字节，这一层第二小的一支报错工具）。

        原文常量池里 ``'static'`` / ``'needs_configuration'`` / ``'needs_official'``
        三个词是 ``confidence`` 的取值，``'error'`` 是等级词，``'reference.'`` 是
        引用那一族规则号的前缀，``'integer'`` 是下标那一类。这里的做法照着这些词：
        同一个位置（行、列）上同一条规则号只留一条，``seen`` 与 ``error_spans``
        两个容器就是干这个的。
        """
        if token is None:
            token = self.peek()
        line = int(getattr(token, "line", 0) or 0)
        column = int(getattr(token, "column", 0) or 0)
        length = max(1, int(getattr(token, "length", 1) or 1))
        span = (line, column, rule_id)
        previous_entry = self.error_spans.get((line, column))
        if span in self.seen:
            return previous_entry
        diagnostic = Diagnostic(line=line, column=column, length=length,
                                level=level, message=message,
                                rule_id=rule_id or DEFAULT_RULE_ID,
                                confidence=confidence)
        self.seen.add(span)
        self.error_spans[(line, column)] = diagnostic
        self.diagnostics.append(diagnostic)
        return diagnostic

    def report(self, message, rule_id, token=None):
        """参数结构已读完整时，只记录错误，继续检查后面的独立参数。"""
        if token is None:
            token = self.peek()
        self.emit("error", message, rule_id, token)
        if token is getattr(self.statement, "end", None) or not getattr(token, "text", ""):
            # 已经到语句尾了，没有可恢复的余地
            raise _Stop(False)
        previous = self.error_spans.get((int(getattr(token, "line", 0) or 0),
                                         int(getattr(token, "column", 0) or 0)))
        return previous

    def reject(self, message, rule_id, token=None):
        """记一条错误，然后把这一处标成「可以跳过」（原文 ``report`` 之后又抛一次）。"""
        self.report(message, rule_id, token)
        raise _Stop(True)

    def unknown(self, message, rule_id=None, token=None, stop=False):
        """「仍需确认」的旁注：进 ``diagnostics``（等级 ``unknown``），但不进面板的错误数。

        ``confidence`` 那个局部变量在原文里没当参数收，所以两个默认值写在身上：
        规则号 ``'unknown'``、置信 ``'not_implemented'``，都是常量池里有的词。
        """
        confidence = DEFAULT_CONFIDENCE
        if token is None:
            token = self.peek()
        diagnostic = self.emit("unknown", message, rule_id or DEFAULT_RULE_ID,
                               token, confidence)
        self.unknowns.append(message)
        if stop:
            raise _Stop(True)
        return diagnostic

    # ------------------------------------------------------------ 恢复
    def recover(self, until=None):
        """独立参数失败后跳到可靠边界；没有边界时仍结束当前语句。"""
        tokens = self.tokens
        start = self.index
        end = self.field_end(start)
        if end < 0:
            end = len(tokens)
        error = None
        while self.index < end:
            try:
                token = self.take()
            except _Stop as error:  # pragma: no cover - take 自己不会抛，留个兜底
                break
            if until is not None and token is not None and token.text == until:
                return True
        return self.index >= end and error is None

    def synchronize(self, start=0, words=()):
        """跳过当前损坏参数，到后面的已知字段或运动选项，确保游标前进。

        ``words`` 是「可以停下的词」；不给就用复刻 ``rules`` 那边的已知词头（
        ``REFERENCES`` / ``FRAME_NUMBER_HEADS`` / ``MULTIGROUP_HEADS`` /
        ``NUMERIC_OUTPUTS`` / ``ADVANCED_STANDALONE``）。走的时候照样数括号，
        括号里的词不算边界。
        """
        depth = 0
        pairs = PAIRS
        if self.index < start:
            self.index = start
        taken = 0
        while self.index < len(self.tokens):
            index = self.index
            token = self.tokens[index]
            word = (getattr(token, "text", "") or "").upper()
            if word in pairs:
                depth += 1
            elif word in CLOSERS:
                if depth > 0:
                    depth -= 1
            elif depth == 0 and taken and self._stops_at(word, words):
                return True
            self.index += 1
            taken += 1
        return False

    def _stops_at(self, word, words):
        """这个词算不算 ``synchronize`` 的边界（``words`` 给了就只认它）。"""
        if words:
            return word in words
        for table in ("REFERENCES", "FRAME_NUMBER_HEADS", "MULTIGROUP_HEADS",
                      "NUMERIC_OUTPUTS", "ADVANCED_STANDALONE"):
            holder = getattr(rules, table, ())
            if word in holder:
                return True
        return False

    # ------------------------------------------------------------ 要求
    def expect(self, word, rule_id=None, message=None):
        """要求当前位置是 ``word``；是就吃掉，不是就报一条再交给恢复。

        局部变量表里还有 ``opening closing openings``：``word`` 以 ``[`` 收尾时
        这一支会连一整对方括号一起吃掉（``PR[`` 这种写法），所以这里也照做。
        """
        token = self.peek()
        text = getattr(token, "text", "") or ""
        opening = None
        closing = None
        openings = 0
        if text == word:
            self.index += 1
            return token
        if word.endswith("[") and text == word[:-1]:
            opening = self.index
            self.index += 1
            openings = 1
            while self.index < len(self.tokens):
                inner = self.tokens[self.index].text
                if inner in OPENERS:
                    openings += 1
                elif inner in CLOSERS:
                    openings -= 1
                self.index += 1
                if openings == 0:
                    closing = self.index - 1
                    break
            if closing is not None:
                return self.tokens[opening]
        self.report(message or ("此处需要 " + str(word) + " 引用。"),
                    rule_id or DEFAULT_RULE_ID, token)
        return None

    # ------------------------------------------------------------ 收口
    def finish(self, rule_id=DEFAULT_RULE_ID):
        """一条语句读完后的收口：多出来的内容、没恢复干净、少了分号。

        局部变量里那个 ``strict`` 就是「严不严」：到语句尾还有 token 时它决定报哪一句。
        """
        strict = not self.opens_generated_program
        if self.index < len(self.tokens):
            if strict:
                self.report("已完成的语句后有多余内容。", rule_id)
            else:
                self.report("该语句的后续参数尚未恢复，暂不能完整检查。", rule_id)
        if not getattr(self.statement, "terminated", True):
            self.unknown("逻辑语句末尾缺少分号；编辑器文本请使用 editor 模式。",
                         rule_id)
        return not self.unknowns and not self.diagnostics

    # ------------------------------------------------------------ 引用
    def reference_annotation(self, tokens=None):
        """在 ``tokens`` 里找引用后面的标注（常量池里那个 ``'annotation'``）。

        扫的时候数括号（局部变量 ``depth i token``）：深度 0 上出现的标注词才算，
        括号里的是下标自己的事。
        """
        tokens = self.tokens if tokens is None else tokens
        depth = 0
        for i, token in enumerate(tokens):
            word = getattr(token, "text", "") or ""
            if word in OPENERS:
                depth += 1
            elif word in CLOSERS:
                if depth > 0:
                    depth -= 1
            elif depth == 0 and getattr(token, "kind", "") == "annotation":
                return word
        return None

    def reference(self, expected=None):
        """读一处引用：名字 + ``[`` 若干下标 ``]``，逐个下标过一遍规则。

        ``expected`` 是期望的引用头（如 ``'PR'``）；局部变量只有 ``token opening``，
        说明这一支只管「括号在哪、里面几段」。返回 ``(opening, parts)``，
        读不下去（``reject`` 抛了 ``_Stop``）就不返回。
        """
        token = self.peek()
        opening = self.index
        head = (getattr(token, "text", "") or "").upper()
        if expected is not None and head != str(expected).upper():
            self.report("此处需要 " + str(expected) + " 引用。",
                        "reference.common_direct_index", token)
            return None
        self.index += 1
        if self.peek().text != "[":
            self.reject("引用名称后缺少左方括号 [。", "reference.brackets", token)
        opening = self.index
        self.index += 1
        parts = []
        expect_part = True
        while True:
            inner = self.peek()
            text = getattr(inner, "text", "") or ""
            if text == "" or text == STATEMENT_END:
                # 语句都收尾了，方括号还开着
                self.reject("引用缺少右方括号 ]。", "reference.brackets", token)
            if text == "]":
                if expect_part:
                    if not parts and head == "PR":
                        # PR 这一支有自己那句话，不走通用的「下标为空」
                        self.unknown("PR 分量引用缺少下标。",
                                     "reference.pr_component", inner)
                    else:
                        self.reject("引用下标不能为空。", "reference.brackets", inner)
                self.index += 1
                break
            if text == ",":
                if expect_part:
                    self.reject("引用下标不能为空。", "reference.brackets", inner)
                self.index += 1
                expect_part = True
                continue
            parts.append(inner)
            if text in INDIRECT_HEADS and self.index + 1 < len(self.tokens) \
                    and self.tokens[self.index + 1].text == "[":
                # 嵌套引用 SR[R[1]]：让 reference 自己往里走一格
                self.reference(text)
            else:
                self.check_index(inner, head, len(parts))
                self.index += 1
            expect_part = False
        return opening, parts

    def check_index(self, token, head=None, position=1):
        """一个下标该报什么：直接整数、间接引用、占位写法、SR 注释长度。

        这些判据都是从 ``MESSAGES`` 那 19 句话反推的 —— 哪句话配哪个规则号是按
        常量池里的规则号词面推的，标推断。
        """
        text = (getattr(token, "text", "") or "").upper()
        if head == "SR":
            return self.sr_index(token)
        if head == "PR":
            if text in PLACEHOLDERS:
                self.unknown("PR 运动组或扩展引用形式尚待确认。",
                             "reference.pr_component", token)
                return None
        if text in PLACEHOLDERS:
            self.unknown("该下标占位或扩展形式尚待确认。",
                         "reference.indirect_and_placeholder", token)
            return None
        if text in INDIRECT_HEADS:
            self.unknown("间接下标的实际取值和设备容量需要运行时确认。",
                         "reference.indirect_and_placeholder", token,
                         )
            return None
        digits = text.lstrip("-")
        if digits and all(char in DIGITS for char in digits):
            if text.startswith("-"):
                # 负下标不是位置写法：原文常量池里那条 1～32767 就是挡这个
                self.emit("error", "P 直接下标应为 1～32767 的整数。",
                          "position.p_literal_index", token)
                return None
            value = _integer(Token(text=digits, line=token.line,
                                   column=token.column, length=token.length,
                                   kind="integer"))
            if head == "PR" and self.pr_capacity:
                if value > self.pr_capacity:
                    self.emit("warning", "直接下标超过已确认的解析上限 32767。",
                              "reference.pr_component", token)
                    return value
            if value > DIRECT_INDEX_MAX:
                self.emit("warning", "直接下标超过已确认的解析上限 32767。",
                          "position.p_literal_index", token)
            elif value == 0:
                self.unknown("下标 0 的设备语义尚未确认。",
                             "position.p_literal_index", token)
            return value
        self.emit("error", "引用下标应为整数或已确认的 R/AR 间接引用。",
                  "reference.indirect_and_placeholder", token)
        return None

    def sr_index(self, token):
        """SR 注释那一支：16 个源字节的上限，外加一条编码待确认。"""
        text = getattr(token, "text", "") or ""
        if text in PLACEHOLDERS or text.startswith('"'):
            self.unknown("SR 注释的源字节编码与截断位置仍需确认。",
                         "reference.sr_comment_bytes", token)
        if len(text.encode("utf-8")) > SR_COMMENT_BYTES:
            self.emit("warning", "SR 注释超过 16 个源字节，ASBN 保存时会截断。",
                      "reference.sr_comment_bytes", token)
        return None

    def scan_references(self):
        """整段引用检查（原文 11,668 字节都在这一支，62 个局部变量）。

        做法：沿 token 走一遍 ——
        * 碰到 ``=`` 记下「赋值从哪开始」（``assignment_start``）；
        * 碰到名字后面紧跟 ``[`` 的，交给 ``reference()`` 校验下标；
        * 上下文决定规则号：赋值右边是 ``assignment.sr_reference``，比较符后面是
          ``condition.whole_reference``，运算符后面是
          ``expression.numeric_operand_dispatch``，数学指令括号里是
          ``expression.math_register_arguments``，高级独立指令的标量参数是
          ``motion.advanced_scalar_parameter``，其余按 ``reference.common_direct_index``。

        原文那 62 个局部变量里的 ``speed_registers`` / ``orientation_arguments`` /
        ``pallet_arguments`` / ``semaphore_arguments`` / ``math_arguments`` /
        ``special_registers`` / ``scalar_heads`` 这些是各个指令族的专用名单，
        复刻这边走 ``rules`` 里的同名表，筛不出来就跳过 —— 见 NARROWED。
        """
        tokens = self.tokens
        reference_end = 0
        assignment_start = -1
        while self.index < len(tokens):
            token = tokens[self.index]
            text = getattr(token, "text", "") or ""
            if text == "=":
                assignment_start = self.index
                self.index += 1
                continue
            separator = self.find_separator((",", ";"))
            call_arguments = separator if separator > self.index else -1
            call_head = (getattr(tokens[self.index - 1], "text", "") or "").upper() \
                if self.index else ""
            if self.index + 1 < len(tokens) and tokens[self.index + 1].text == "[":
                head = text.upper()
                rule = self.context_rule(call_head, assignment_start)
                opening = self.index
                saved_cursor = self.index
                saved_index = len(self.diagnostics)
                self.reference()
                reference_end = self.index
                if self.index == saved_cursor:
                    # 一点没往前走：吃掉一个 token，保证不会原地打转
                    self.index += 1
                if head == "SR":
                    self.sr_comment(opening)
                elif len(self.diagnostics) == saved_index and opening >= 0:
                    self.check_register_reference(opening, head, rule)
                continue
            self.index += 1
        return reference_end

    def sr_comment(self, opening):
        """SR 那一处引用后面的注释：数源字节，超过 16 就提示保存时会被截断。

        局部变量在原文那张 62 项的表里没有单独的名字（``source`` / ``text`` /
        ``last`` 已经是共用的），这一支算推出来的：SR 写的是注释文本，16 与
        「编码待确认」两句话正好对得上。
        """
        start = self.bracket_of(opening)
        length = self.reference_length(start)
        if not length:
            return None
        tokens = self.tokens
        cursor = start + length
        while cursor < len(tokens) and tokens[cursor].text != "=":
            cursor += 1
        if cursor >= len(tokens):
            return None
        pieces = []
        last = tokens[cursor]
        for index in range(cursor + 1, len(tokens)):
            word = tokens[index].text
            if word == STATEMENT_END:
                break
            last = tokens[index]
            if word in ("'", '"'):
                continue
            pieces.append(word)
        source = " ".join(pieces)
        if not source:
            return None
        self.unknown("SR 注释的源字节编码与截断位置仍需确认。",
                     "assignment.sr_reference", tokens[cursor])
        if len(source.encode("utf-8")) > SR_COMMENT_BYTES:
            self.emit("warning", "SR 注释超过 16 个源字节，ASBN 保存时会截断。",
                      "reference.sr_comment_bytes", last)
        return source

    def context_rule(self, call_head, assignment_start):
        """这一处引用属于哪个上下文的规则号（推断：按前一个 token 与指令头分）。"""
        if assignment_start >= 0:
            return "assignment.sr_reference"
        if call_head in COMPARISONS:
            return "condition.whole_reference"
        if call_head in ARITHMETIC:
            return "expression.numeric_operand_dispatch"
        if call_head in getattr(rules, "ADVANCED_STANDALONE", ()):
            return "motion.advanced_scalar_parameter"
        return "reference.common_direct_index"

    def check_register_reference(self, opening, head, rule_id):
        """括号里干干净净的引用也过一遍：寄存器族要认、上限与 0 要报。"""
        start = self.bracket_of(opening)
        length = self.reference_length(start)
        if not length:
            return None
        inner = self.tokens[start + 1:start + length - 1]
        if not inner:
            return None
        owners = tuple(rules.owners(head))
        inner_text = " ".join(token.text for token in inner)
        if "MULTIGROUP_HEADS" in owners:
            # ``P[1,2]`` / ``INDEPENDENT GP``：复合下标本来就是这一族的写法
            return None
        if "ARITHMETIC" in owners:
            self.unknown("引用下标应为整数或已确认的 R/AR 间接引用。",
                         "expression.math_register_arguments", inner[0])
            return None
        if "REFERENCES" not in owners:
            # 不在引用分类里的名字当引用用：原文池里那两句拼起来就是这句
            self.unknown("此处需要 " + head + " 引用。",
                         "reference.indirect_and_placeholder", self.tokens[start])
            return None
        if "," in inner_text:
            self.unknown("PR 运动组或扩展引用形式尚待确认。",
                         "reference.pr_component", inner[0])
            return None
        if head == "SR":
            return None                       # 交给 sr_comment 数源字节
        for token in inner:
            text = token.text
            if text in PLACEHOLDERS:
                self.unknown("该下标占位或扩展形式尚待确认。",
                             "reference.indirect_and_placeholder", token)
            elif head in INDIRECT_HEADS and not text.isdigit():
                self.unknown("间接下标的实际取值和设备容量需要运行时确认。",
                             "reference.indirect_and_placeholder", token)
        return None


# ---------------------------------------------------------------- 认账
#: 拿到的：原文这一层的公开名字。
PROVIDED = ("__doc__", "contextlib", "contextmanager", "models", "Diagnostic",
            "Token", "_integer", "rules", "_Stop", "ParserBaseParser")

#: 改了名的：原文写的是相对导入的模块名，复刻这边是平铺的模块。
RENAMED = {
    "models": "asbnmodels",
    "contextlib": "contextlib（标准库，名字没动）",
    "contextmanager": "contextlib.contextmanager（这一层只 import 没用上，见 NARROWED）",
}

#: 没搬的：这一层原文要有、复刻里还没有的东西。
NOT_REPRODUCED = {
    "rule_data": "原文从 ``rules.rule_data`` 里取每条指令的 min / max / constraint，"
                 "复刻的 ``asbnrules`` 还没有这张表（只有词头与类别名），所以下标上限"
                 "在这一层写死成原文常量池里的 32767，`constraint` 那一支没落地",
    "Statement.opens_generated_program": "原文 ``Statement`` 上有这个字段"
                                         "（``__init__`` 的名字表里有），复刻的 "
                                         "``asbnmodels.Statement`` 只有 tokens / end / "
                                         "terminated / prefix 四个字段，这里用 getattr "
                                         "取，取不到就当 False",
    "Statement.closes_generated_program": "同上",
    "wiring": "第 115 轮把 asbnapplications / asbndata / asbnwelding 三支的游标接到这一层，"
              "第 116 轮又把 asbnparameters / asbnpositions / asbnprogramcalls 三支接上来"
              "（见 ``WIRED`` 六条），但两边报错的形状还不是同一个类型：``ParserBaseParser`` "
              "报 ``Diagnostic``，那六支报 ``PanelProblem``（面板那一列实测六个字段是 "
              "line / column / length / level / message / rule_id，没有 token_text）。"
              "把两套并成一套要改三支解析器给面板的那一列，还没动",
    "contextmanager": "原文 import 了 ``contextlib`` 与 ``contextmanager`` 但 17 个方法"
                      "里没有一个用到装饰器，复刻照样 import、照样不用",
}

#: 窄了的：搬了，但比原文少。
NARROWED = {
    "emit": "原文 988 字节，去重之外还有 ``'reference.'`` 前缀与 ``'integer'`` 两个词"
            "在做分派；复刻只保留「同一位置同一规则号只留一条」这个用途",
    "_Stop.recoverable": "原文两个方向（True / False）分别在什么情形下抛，静态读不出来；"
                         "复刻定成「到语句尾抛 False、还能接着跳就抛 True」，"
                         "两个方向都只被本模块的 recover / synchronize 用",
    "synchronize": "「已知字段或运动选项」那张名单原文在常量池里只有词头若干，"
                   "复刻改成走 ``rules`` 的五张表，筛不出来就算没到边界",
    "reference_annotation": "原文 182 字节，局部变量只有 ``tokens depth i token``；"
                            "标注怎么标（``:`` 后面还是括号里）读不出来，复刻只认 "
                            "``kind == 'annotation'`` 的 token",
    "check_index": "下标上限写死 32767（原文那个数在常量池里），``constraint`` 与 "
                   "``limit`` 两个局部变量在原文里从 ``rule_data`` 取，这一层没有",
    "scan_references": "原文 62 个局部变量，各指令族的专用名单（``speed_registers`` / "
                       "``orientation_arguments`` / ``pallet_arguments`` / "
                       "``semaphore_arguments`` / ``math_arguments`` / "
                       "``special_registers`` / ``scalar_heads``）复刻只落到 "
                       "``rules`` 里的同类表；筛不出来就按普通引用处理",
    "PR 容量": "``pr_capacity`` 原文是构造参数，复刻照收；不给就只报「超过 32767」"
              "那条通用上限，不猜 PR 的默认容量",
}

#: 推出来的：每条都写「凭什么这么推」。
DERIVED = {
    "peek / take": "局部变量只有 ``self``（take 多一个 ``token``），常量池里没有别的词，"
                   "所以就是「看一格 / 吃一格」这一对",
    "emit": "常量池里 ``'static'`` ``'needs_configuration'`` ``'needs_official'`` "
            "``'error'`` 这几个词、加上局部变量 ``diagnostic span previous_entry "
            "previous``，推出「造 Diagnostic + 按 (行, 列) 去重」",
    "report / reject": "两支的局部变量一模一样（``message rule_id token``），"
                       "``reject`` 的名字表里多一个 ``_Stop``，所以 reject = report + 抛",
    "field_end": "常量池只有三个收括号与 ``1`` / ``-1``，局部变量 ``opening depth "
                 "pairs index word``：深度归零时的逗号是边界，走不到回 -1",
    "recover": "局部变量 ``until tokens start end error``：跳到的位置用 ``field_end`` "
               "算，``until`` 给了就中途停",
    "synchronize": "局部变量 ``start words depth pairs index token``：从 ``start`` 起数"
                   "着括号往下走，碰到 ``words`` 里的词停，且至少吃掉一个 token",
    "expect": "局部变量 ``word rule_id message token opening closing openings``："
              "``word`` 以 ``[`` 收尾时连一整对方括号一起吃掉",
    "finish": "局部变量 ``rule_id strict``；三句话分别对应「多余内容」「没恢复干净」"
              "「少了分号」，前两句是 error、后一句是 unknown",
    "reference": "局部变量 ``expected token opening``：只管括号在哪、里面几段；"
                 "``PR`` 空括号那句「PR 分量引用缺少下标」落在这一支",
    "find_separator": "局部变量 ``words square round_depth i token``：方括号数与圆括号"
                      "深度分开数，深度 0 上的 ``words`` 才算分隔符",
    "reference_length": "局部变量 ``tokens opening``：拿预扫的 ``closures`` 一减就出长度",
    "statement_of / problems": "复刻这边的桥：把 token 串包成原文要的 Statement，"
                               "再走一遍 scan_references + finish",
}


#: 每个方法的首行与字节码字节数，照 ``co_firstlineno`` / ``len(co_code)`` 抄。
METHOD_SIZES = (
    ("__init__", 26, 540),
    ("peek", 47, 164),
    ("take", 50, 80),
    ("emit", 55, 988),
    ("reject", 86, 52),
    ("report", 90, 172),
    ("field_end", 98, 400),
    ("recover", 115, 500),
    ("synchronize", 140, 400),
    ("unknown", 156, 92),
    ("expect", 163, 678),
    ("finish", 182, 276),
    ("reference_annotation", 192, 182),
    ("scan_references", 201, 11668),
    ("reference", 475, 348),
    ("find_separator", 486, 328),
    ("reference_length", 497, 328),
)

#: 每个方法的 ``co_varnames``，逐条照抄（局部变量顺序也是原文的）。
VARNAMES = {
    "__init__": ("self", "statement", "diagnostics", "group_mask", "pr_capacity",
                 "stack", "i", "token"),
    "peek": ("self",),
    "take": ("self", "token"),
    "emit": ("self", "level", "message", "rule_id", "token", "confidence",
             "diagnostic", "span", "previous_entry", "previous"),
    "reject": ("self", "message", "rule_id", "token"),
    "report": ("self", "message", "rule_id", "token"),
    "field_end": ("self", "start", "opening", "depth", "pairs", "index", "identifier"),
    "recover": ("self", "until", "tokens", "start", "end", "error"),
    "synchronize": ("self", "start", "words", "depth", "pairs", "index", "token"),
    "unknown": ("self", "message", "rule_id", "token", "stop", "confidence"),
    "expect": ("self", "identifier", "rule_id", "message", "token", "opening",
               "closing", "openings"),
    "finish": ("self", "rule_id", "strict"),
    "reference_annotation": ("self", "tokens", "depth", "i", "token"),
    "scan_references": (
        "self", "reference_end", "assignment_start", "separator", "call_arguments",
        "call_head", "opening", "depth", "i", "speed_registers",
        "orientation_arguments", "motion_word_references", "token", "cursor",
        "source", "motion_head", "position_index", "middle_start",
        "special_registers", "scalar_heads", "close", "head", "names", "j",
        "pallet_arguments", "after", "dedicated_end", "semaphore_arguments",
        "math_arguments", "functions", "saved_cursor", "saved_index", "rule",
        "component", "annotation", "text", "inner", "parts", "start", "item",
        "part", "value", "constraint", "limit", "last", "invalid_index", "error",
    ),
    "reference": ("self", "expected", "token", "opening"),
    "find_separator": ("self", "words", "square", "round_depth", "i", "token"),
    "reference_length": ("self", "tokens", "opening"),
    "_Stop.__init__": ("self", "recoverable"),
}

#: 5 个推导式在哪几行、各多少字节。
GENEXPR_LINES = (217, 219, 426, 428, 464)
GENEXPR_BYTES = (68, 92, 34, 82, 86)

#: 复刻自己拆出来的帮手：原文这些都挤在 ``scan_references`` 那 11,668 字节里，
#: 拆开只为读得动，判据表（``VARNAMES`` / ``METHOD_SIZES``）里没有它们。
EXTRA_METHODS = ("_stops_at", "check_index", "sr_index", "sr_comment",
                 "context_rule", "check_register_reference", "bracket_of")

#: 第 115 轮提到 ``Cursor`` 上的那几样：原先是 ``ParserBaseParser`` 自己的方法或帮手，
#: 现在基类与三支解析器共用一份（``_prescan`` 是复刻把 ``__init__`` 里的预扫拆出来的名字）。
CURSOR_METHODS = ("__init__", "_prescan", "__len__", "more", "peek", "take", "text",
                  "identifier", "at", "at_end", "bracket_of", "reference_length",
                  "field_end", "find_separator")


# ---------------------------------------------------------------- 复刻这边的桥
def statement_of(tokens):
    """把一串 token 包成原文要的 ``Statement``（``end`` 放在最后一个 token 之后）。"""
    tokens = list(tokens or ())
    if tokens:
        last = tokens[-1]
        end = Token(text="", line=last.line,
                    column=last.column + max(0, last.length), length=0,
                    kind="end")
    else:
        end = Token(text="", line=1, column=0, length=0, kind="end")
    terminated = bool(tokens) and tokens[-1].text == STATEMENT_END
    return models.Statement(tokens=tokens, end=end, terminated=terminated)


def problems(tokens):
    """跑一遍这一层，把 ``Diagnostic`` 清单交出去。"""
    tokens = list(tokens or ())
    if not tokens:
        # 空语句没有可查的东西：不报「缺分号」那种噪声
        return []
    parser = ParserBaseParser(statement_of(tokens))
    with contextlib.suppress(_Stop):
        parser.scan_references()
        parser.finish()
    return list(parser.diagnostics)


def statement_problems(tokens):
    """和别的层同一个口径：只交话术，不含坐标。"""
    return [diagnostic.message for diagnostic in problems(tokens)]


def pending_names():
    """这一层还没认领的名字。"""
    return tuple(sorted(NOT_REPRODUCED))


def surface():
    """一眼看清这一层摆了什么。"""
    return {
        "module": ORIGINAL_MODULE,
        "bytes": ORIGINAL_BYTES,
        "code_objects": ORIGINAL_CODE_OBJECTS,
        "methods": ORIGINAL_METHODS,
        "method_bytecode": ORIGINAL_METHOD_BYTECODE,
        "genexprs": ORIGINAL_GENEXPRS,
        "genexpr_bytecode": ORIGINAL_GENEXPR_BYTECODE,
        "strings": ORIGINAL_STRINGS,
        "strings_unique": ORIGINAL_STRINGS_UNIQUE,
        "messages": len(MESSAGES),
        "cjk_strings": ORIGINAL_CJK_STRINGS,
        "rule_ids": len(RULE_IDS),
        "rule_prefixes": len({key.split(".")[0] for key in RULE_IDS}),
        "names": len(ORIGINAL_NAMES),
        "provided": len(PROVIDED),
        "renamed": len(RENAMED),
        "not_reproduced": len(NOT_REPRODUCED),
        "narrowed": len(NARROWED),
        "derived": len(DERIVED),
        "extra_methods": len(EXTRA_METHODS),
        "cursor_methods": len(CURSOR_METHODS),
        "wired": len(WIRED),
        "limits": {
            "SR_COMMENT_BYTES": SR_COMMENT_BYTES,
            "DIRECT_INDEX_MAX": DIRECT_INDEX_MAX,
        },
    }
