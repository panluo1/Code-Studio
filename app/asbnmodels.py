# -*- coding: utf-8 -*-
"""ASBN 底座：诊断、token 和逻辑语句的四个数据类型。

对应原文 ``app/core/asbn/models.py``（转储 ``core\\asbn\\models.pyc`` 3,266 字节，
10 个代码对象：模块本体、``Token``、它的两个属性、``Diagnostic``、``ValidationResult``、
它的 ``to_dict``、``to_dict`` 里那个生成器、``Statement``、``_integer``）。
模块文档串是 ``诊断、token 和逻辑语句的数据结构。``，只从 ``dataclasses`` 取
``asdict`` 和 ``dataclass`` 两个名字，别的一句 import 都没有 —— 所以这一层是
整个 ``app/core/asbn`` 里唯一没有上游依赖的文件，十七个解析器全靠它。

四个类型（字段名、字段顺序、有没有默认值都是从 ``__annotations__`` 的键序与常量池
推出来的，不是按常识补的）：

* ``Token``（行 7）—— ``@dataclass(frozen=True)``，字段 ``text: str`` / ``line: int`` /
  ``column: int`` / ``length: int`` / ``kind: str`` / ``token_ids: tuple = ()``。
  ``frozen`` 的依据是模块常量池里那对 ``True`` 加 ``('frozen',)``，它排在
  ``'Token'`` 这个类名之前、别的三个类都没有。两个属性：``word`` 给大写的
  ``text``，``number_type_unknown`` 说这个数字 token 的「类型未知」。
* ``Diagnostic``（行 25）—— 七个字段全必填、没有默认值（类体常量池里一个 ``''``
  或 ``0`` 都没有）：``line`` / ``column`` / ``length`` / ``level`` / ``message`` /
  ``rule_id`` / ``confidence``。注意 ``level`` 存的是原文那三个**英文**词
  ``error`` / ``warning`` / ``unknown``，不是面板上那三个中文词。
* ``ValidationResult``（行 36）—— ``diagnostics: list`` 加 ``statement_count: int``，
  一个方法 ``to_dict``（行 41）。
* ``Statement``（行 52）—— 一条逻辑语句：``tokens`` / ``end`` / ``terminated`` /
  ``prefix``。
* ``_integer``（行 59）—— 把一串十进制数字换成整数，带上限。

``ValidationResult.to_dict`` 交出去的六个键，顺序照原文常量池里那个六元组：
``coverage`` = ``'partial'``、``runtime_verified`` = ``False``、
``coordinates`` = ``'zero_based_unicode'``、``statement_count``、
``counts``、``diagnostics``。``counts`` 的三个小键是原文另一个三元组
``('error', 'warning', 'unknown')``，**三个键一直都在**，某一级没有诊断时给 0；
``diagnostics`` 是每条 ``Diagnostic`` 过一遍 ``asdict`` 之后的字典列表。

``coordinates = 'zero_based_unicode'`` 这句是在说坐标怎么记：列号从 0 起、按 Unicode
码点算。这一句很要紧 —— Qt 的列号按 UTF-16 单元算，一行里有 emoji 时两边差一截，
复刻的编辑器（``app/editor.py`` 的 ``diagnosticCursor``）就是为这个做换算的。

诚实交代（重要）：

1. 原文这一层**没有反汇编字节码**（项目约束不许用 dis），所以下面三处是**推断**，
   写清推的是哪一句：
   * ``Token.word`` —— 只到「名字里有 ``text.upper``、常量池里没别的」这一步。
   * ``Token.number_type_unknown`` —— 知道它读 ``kind`` 和 ``token_ids``、跟
     ``'unverified_number'`` 比；「是不是还要 ``and not token_ids``」是推的。
   * ``_integer`` —— 常量池给死了三个数：``'0'``、``10``、``10000000000``，所以
     「去掉前导零、最长 10 位、超了给 10 的 10 次方」这个形状是推的；**上限那个数
     本身是原文的**。
   * ``Statement`` 的字段类型只认得 ``list`` / ``Token`` / ``bool`` 三个名字，所以
     ``end`` 标成 ``Token``、``prefix`` 只能按「原文那个名字没在类型名里出现、它前面
     只有一个 ``None`` 常量」写成 ``object`` 且默认 ``None``；字段名和它们的先后是
     原文的。
   * 模块常量池里那个孤零零的 ``0`` 看不出谁在用，不猜，复刻里没有对应物。
2. 原文其余三个类没有默认值这件事是**从「类体常量池里没有可当默认值的常量」推出来的**，
   不是看见了 ``field(...)`` 调用。
3. 这一层不判对错、不拼文案 —— 文案在各自的解析器里，这里只管容器。

复刻这边怎么用：``app/validator.py`` 的 ``Problem``（面板上那三个中文词）经
``diagnostic_from_problem`` 变成原文的 ``Diagnostic``，再经 ``result_from_problems``
变成 ``ValidationResult``；编辑器把 ``to_dict()`` 的结果一起挂到
``syntaxDiagnosticsChanged`` 的载荷里，``app/panels.py`` 的「代码问题」面板留着它
给计数用。中文词 ⇄ 英文词的翻译只有 ``LEVEL_TO_ORIGINAL`` 这一张表。
"""

from dataclasses import asdict, dataclass

__all__ = ["Token", "Diagnostic", "ValidationResult", "Statement", "_integer",
           "LEVELS", "LEVEL_TO_ORIGINAL", "INT_DIGITS", "INT_CAP",
           "diagnostic_from_problem", "result_from_problems",
           "PANEL_LEVELS", "PANEL_CONFIDENCE", "PANEL_ERROR", "PANEL_WARNING",
           "PANEL_INFO", "panel_level", "PanelProblem"]

# ------------------------------------------------------ 等级词：整个 app 只写这一次
#: 原文那三个英文词 ⇄ 面板上那三个中文词。第 117 轮起这张表只有一份；第 118 轮把
#: 「查表换词、查不到算提示」收成 ``panel_level`` 一个函数；第 119 轮把**三个中文词
#: 本身**也收成这一处 —— ``attributes.py`` 与 ``validator.py`` 里原来各抄一遍
#: ``"错误", "警告", "提示"``，现在都从这里取。
PANEL_LEVELS = {"error": "错误", "warning": "警告", "unknown": "提示"}

#: 三个中文词各起一个名字，给 ``attributes.ERROR`` / ``validator.ERROR`` 这类老写法取用。
PANEL_ERROR = PANEL_LEVELS["error"]
PANEL_WARNING = PANEL_LEVELS["warning"]
PANEL_INFO = PANEL_LEVELS["unknown"]

# 原文 ValidationResult.to_dict 里那个三元组，顺序也是原文的 —— 正好是上面那张表的键序。
LEVELS = tuple(PANEL_LEVELS)

# 原文 _integer 三个数字常量里的两个（第三个是 '0'，见函数本体）。
INT_DIGITS = 10
INT_CAP = 10000000000

# 复刻的校验器一路用三个中文词，原文这三个类型一路用英文词；这张表是上面那张表的反查。
# 另外复刻的 Problem.level 有时直接存原文那个整数（app/core/syntax_validator.py:8-10 的
# LEVEL_ERROR=2 / LEVEL_WARNING=1 / LEVEL_INFO=0，validator.py 里留着同名常量），所以整数
# 也认一份 —— 2 / 1 / 0 三个整数照抄原文，英文词从 ``LEVELS`` 取。
LEVEL_TO_ORIGINAL = dict((word, level) for level, word in PANEL_LEVELS.items())
LEVEL_FROM_CODE = dict(zip((2, 1, 0), LEVELS))


def level_word(level):
    """等级换成原文那三个英文词；认字的、认整数的、已经是英文的都收。"""
    if isinstance(level, bool):
        return "unknown"
    if isinstance(level, int):
        return LEVEL_FROM_CODE.get(level, "unknown")
    if level in LEVEL_TO_ORIGINAL:
        return LEVEL_TO_ORIGINAL[level]
    if level in LEVELS:
        return level
    return "unknown"


@dataclass(frozen=True)
class Token:
    """原文 app/core/asbn/models.py:7。一个词，外加它在源文里的位置。"""

    text: str
    line: int
    column: int            # 0 起的 Unicode 码点列号（见模块说明的 zero_based_unicode）
    length: int
    kind: str
    token_ids: tuple = ()  # 认得出这个词的指令编号；空 = 没归到任何一条已知指令

    @property
    def word(self):
        """原文 Token.word（行 16）：大写之后的样子，比较时用这个。"""
        return self.text.upper()

    @property
    def number_type_unknown(self):
        """原文 Token.number_type_unknown（行 20）：这个数字的类型还没定。

        ``kind`` 是 ``'unverified_number'`` 且没挂在任何一条指令上时才算 —— 后半个
        条件是推断（见模块说明）。
        """
        return self.kind == "unverified_number" and not self.token_ids


@dataclass
class Diagnostic:
    """原文 app/core/asbn/models.py:25。一条诊断，七个字段全必填。"""

    line: int
    column: int
    length: int
    level: str             # LEVELS 里那三个词
    message: str
    rule_id: str
    confidence: str


@dataclass
class ValidationResult:
    """原文 app/core/asbn/models.py:36。一次校验的全部结果。"""

    diagnostics: list
    statement_count: int

    def to_dict(self):
        """原文 ValidationResult.to_dict（行 41）：交出去的六个键，顺序照原文。"""
        return {
            "coverage": "partial",
            "runtime_verified": False,
            "coordinates": "zero_based_unicode",
            "statement_count": self.statement_count,
            "counts": {level: sum(1 for item in self.diagnostics if item.level == level)
                       for level in LEVELS},
            "diagnostics": [asdict(item) for item in self.diagnostics],
        }


@dataclass
class Statement:
    """原文 app/core/asbn/models.py:52。一条逻辑语句（物理换行不是终结符）。

    ``tokens`` / ``end`` / ``terminated`` 三栏的类型名在原文的名字表里查得到
    （``list`` / ``Token`` / ``bool``）；``prefix`` 那栏查不到 —— 它前面只有一个
    ``None`` 常量，看不出原文写的什么类型，所以这里写成 ``object`` 且默认 ``None``，
    见模块说明第 1 条第 4 点。
    """

    tokens: list
    end: Token
    terminated: bool
    prefix: object = None


def _integer(token):
    """原文 app/core/asbn/models.py:59：十进制数字 token 换成整数，带 10 位上限。

    常量池里的 ``'0'`` 说明「全是零」要被当成一个 ``0`` 挡一下（否则 ``lstrip`` 之后
    是空串）；``10`` 与 ``10000000000``（10 的 10 次方）是那条上限。
    """
    digits = token.text.lstrip("0") or "0"
    if len(digits) > INT_DIGITS:
        return INT_CAP
    return int(digits, INT_DIGITS)


# ---------------------------------------------------------------- 复刻这边的桥
def diagnostic_from_problem(problem):
    """把复刻的 ``validator.Problem`` 换成原文的 ``Diagnostic``。

    两边的坐标约定本来就一样（``Problem.start_col`` 是 0 起的 Unicode 码点列号），
    所以只换等级那个词、把没有的 ``confidence`` 按原文的意思标成 ``unknown``。
    """
    level = level_word(getattr(problem, "level", ""))
    return Diagnostic(line=int(getattr(problem, "line", 1) or 1),
                      column=max(0, int(getattr(problem, "start_col", 0) or 0)),
                      length=max(1, int(getattr(problem, "length", 1) or 1)),
                      level=level,
                      message=str(getattr(problem, "message", "") or ""),
                      rule_id=str(getattr(problem, "rule_id", "") or ""),
                      confidence="unknown" if level == "unknown" else "")


def result_from_problems(problems, statement_count=0, matched_count=None):
    """一批 ``Problem`` 换成一个 ``ValidationResult``。

    ``matched_count`` 给的是「认得出的语句有几条」；不给就按诊断条数算 —— 那只是
    个占位，别拿它当统计。
    """
    results = [diagnostic_from_problem(item) for item in (problems or ())]
    if statement_count:
        count = int(statement_count)
    elif matched_count is not None:
        count = int(matched_count)
    else:
        count = len(results)
    return ValidationResult(diagnostics=results, statement_count=count)


# ------------------------------------------------------------ 面板那一列的一条
#: 原文那三个英文词 ⇄ 面板上那三个中文词这张表本身在上面（``PANEL_LEVELS``，第 119 轮起
#: 三个中文词在 ``app/`` 里只写那一次）；``asbnvalidation`` 与 ``asbnapplications`` 取的
#: 都是同一个字典对象。

#: 面板这边的等级 ⇄ 原文 ``Diagnostic.confidence``。原文的 ``_emit`` 里只有一条规矩：
#: 静态能确定的错标 ``static``，其余标 ``needs_official``（见 ``asbnparserbase``）。
#: 键用 ``PANEL_ERROR`` 那三个名字，不再抄中文词。
PANEL_CONFIDENCE = {PANEL_ERROR: "static", PANEL_WARNING: "needs_official",
                    PANEL_INFO: "needs_official"}


def panel_level(level):
    """原文那一层的等级词换成面板上的等级；表里没有的一律算「提示」。

    第 118 轮起「表里没有怎么办」这条兜底只写在这里。原来六处各抄一遍
    ``PANEL_LEVELS.get(level, "提示")``，骨架层 ``asbnparser`` 还多留了一个同值的
    ``"not_implemented": "提示"`` 条目 —— 现在六处都调这一个函数，喂什么等级词出来的
    结果与改前逐条相同（不认识的词照样落「提示」）。
    """
    return PANEL_LEVELS.get(level, PANEL_LEVELS["unknown"])


class PanelProblem(Diagnostic):
    """「代码问题」面板那一列的一条 —— 就是 ``Diagnostic``，没有第二种形状。

    第 117 轮把原来两套并成一套：字段定义只有 ``Diagnostic`` 这一份（七个字段），
    ``PanelProblem`` 只加两件事，别的一概不加：

    * **构造顺序**按面板那边的好记次序 ``(等级, 行, 列, 长度, 话术, 规则号)``，
      位置传参的老写法一个字不用改；
    * **列号从 1 起**（原文的 ``Diagnostic.column`` 从 0 起，这是两边的老约定，
      合并时明确写在这里，不藏起来）。

    ``confidence`` 交给 ``PANEL_CONFIDENCE`` 按等级补上，所以面板这边造出来的每条
    也带原文那个字段，一路往上的 ``ValidationResult.to_dict`` 不会缺键。
    """

    __slots__ = ()

    def __init__(self, level, line, column, length=1, message="", rule_id="",
                 confidence=None):
        Diagnostic.__init__(
            self,
            line=line,
            column=column,
            length=length,
            level=level,
            message=message,
            rule_id=rule_id,
            confidence=(PANEL_CONFIDENCE.get(level, "needs_official")
                        if confidence is None else confidence),
        )

    def __repr__(self):
        return "PanelProblem(%s, %s, %r)" % (self.level, self.line, self.message)
