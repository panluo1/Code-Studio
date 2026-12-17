# -*- coding: utf-8 -*-
"""ATTR 属性段：/PROG 之后、/MN 之前那一串「属性声明」的读取与检查。

对应原文 ``app/core/asbn/attributes.py``（转储 ``core\\asbn\\attributes.pyc`` 9,867 字节）：
模块文档串 ``ATTR 属性字段。``，只有一个类 ``AttributesParser``，两个方法 ——
``attribute_integer(self, rule, maximum)`` 行 15（328 字节）、``attribute(self,
conditional_program)`` 行 25（3,620 字节，17 个局部变量）。基类是
``app/core/asbn/parser_base.py`` 里的 ``ParserBaseParser``（游标 ``peek`` / ``take``、
``expect`` 比对一个词、``reject`` / ``report`` / ``unknown`` / ``emit`` 报诊断、``finish``
收尾）；字段顺序、可选性、逗号与分号的规矩写在资源
``app/resources/asbn/asbn-rules.json`` 的 11 条 ``attr.*`` 规则里。

一条 ATTR 声明长这样（真实文件里的顺序，也是 ``attr.optional_field_order`` 那条规则
``constraints.fields`` 给的顺序）::

    /ATTR
    OWNER       = MNEDITOR;
    COMMENT     = "上料主程序";
    PROG_SIZE   = 0;
    CREATE      = DATE 26-02-11  TIME 09:12:03;
    MODIFIED    = DATE 26-02-11  TIME 09:12:03;
    FILE_NAME   = ;
    VERSION     = 0;
    LINE_COUNT  = 0;
    MEMORY_SIZE = 0;
    PROTECT     = READ_WRITE;
    TCD:  STACK_SIZE = 0,  TASK_PRIORITY = 50,  TIME_SLICE = 0,
          BUSY_LAMP_OFF = 0,  ABORT_REQUEST = 0,  PAUSE_REQUEST = 0;
    DEFAULT_GROUP = *,*,*,*,*;
    CONTROL_CODE = 00000000 00000000;
    /MN

读出来的规矩（都来自上面那两个来源，不是按常识补的）：

* **每一项都可省略**，但顺序固定、不能重复；写错了源程序不吭声，把那个 token 留在游标上，
  回到外层以后因为「下面该是 / 段标记了」才炸掉（``attr.optional_field_order`` 的 summary）。
* **物理换行不是终结符**：一条声明只认 ``;``。所以 ``TCD`` 那六个值可以折行写
  （``constraints.physical_newline_is_terminator`` 是 false）。
* 数值类属性（``PROG_SIZE`` / ``VERSION`` / ``LINE_COUNT`` / ``MEMORY_SIZE``）只要
  ``= 整数 ;``，**不收负号、浮点、表达式**；源函数不核「声明的长度和实际程序对不对得上」。
* ``OWNER`` 只吃一个 token，可以直接是空值（``OWNER= ;``）；``INTERNAL`` 另有一个状态位。
* ``COMMENT`` 是在原文里找首个双引号、再找它后面首个分号，**最多复制 16 个源字节**，
  复制出来的那段里不接受 ASCII 控制字符；源函数没有单独强制结束双引号。
* ``FILE_NAME`` 是原文读到分号，可以是空值、不要求引号，**最多复制 42 个源字节**。
* ``CREATE`` / ``MODIFIED`` 是 ``DATE 整-整-整 TIME 整:整:整``；**没有月日时分秒的范围检查**，
  年份小于 80 加 100，秒除 2（各分量按 16 位送进打包函数）。
* ``PROTECT`` 只认 ``READ_WRITE`` / ``READ``；``STORAGE`` 只认 ``FILE`` / ``SHADOW`` /
  ``CMOS`` / ``DRAM``，``SHADOW`` 后面可以再跟一个 ``ONDEMAND``。
* ``TCD`` 冒号后六个具名整数**必须按固定顺序**出现，逗号隔开，最后分号；六项各存两字节，
  源函数没在这里查任务优先级的取值范围。
* ``DEFAULT_GROUP`` 最多 8 个槽位，每格是整数或 ``*``；**整数写什么都算启用该组**
  （不是只认 1），``*`` 是不启用。COND 类型（program type 4）拒绝非零组掩码。
  第 8 项后面那个逗号被源循环吃掉、可以直接结束；不到 8 项时尾逗号没有这条路。
* ``CONTROL_CODE`` 等号后连吃两个 token（源函数没在这一支核整数类型），第一个载荷按
  8 位十进制数字的非零性拼成位掩码，最低位是「反向坐标系」。
* ``LOCAL_REGISTERS`` 必须是三个整数，上限依次 100 / 30 / 20，最后分号；只要有一个非零
  就去读 LORG 应用项。这些上限是静态的，不代表设备真装了那些功能。

诚实交代（重要）：

* 本轮**没有反汇编**（约束里不许用 ``dis``），方法体是从代码对象的字节数、局部变量名、
  常量池里那些**逐字的消息**和 asbn-rules.json 的约束一起还原出来的。上面每条规矩都能在
  规则文件里找到出处，但**语句级的先后顺序**（比如先查 ``*`` 还是先查整数）是推断的。
* 从转储能直接看到的一点：字段顺序和那些上限**不是写死的**，原文是现查规则资源
  （``attribute`` 的名字表里有 ``rule_data``，常量池里有 ``'constraints'`` / ``'fields'`` /
  ``'integer_fields'`` / ``'maximum_source_bytes'`` / ``'maximum_copied_source_bytes'`` /
  ``'maximum_slots'`` / ``'maximum_values'`` 这几个键名）；复刻这边把它们抄成了模块常量，
  数值一样，但**去掉了运行时要读一个 json 文件**这一步。
* ``attribute_integer`` 的名字表里有 ``number_type_unknown`` 和 ``recover``：说明「这个位置
  不收非整数」在原文里是可配置的（规则上挂了这个标记就只报警告），而且报完会用 ``recover``
  做错误恢复。复刻没有做那个可配置开关，一律按错误报——**这一条是简化，不是原文行为**。
* 源程序对「顺序不对 / 重复 / 不认得的字段名」**没有专门的提示文本**，它只把 token 留在
  游标上。复刻要让人看得懂，就自己拟了两句（见 ``MESSAGE_UNEXPECTED_FIELD`` 与
  ``MESSAGE_NAME_EXPECTED``）——这两句是复刻自撰的，不是原文的话，别当原文引用。
* ``CONTROL_CODE`` 的打包函数（原文 ``sub_4F41A767``）只读到「取 8 位十进制位、非零置位」，
  「哪一位对哪一位」没读出来；``DEFAULT_GROUP`` 的组号与位序同理。这两处按「从左到右
  依次是第 0、1、2…位」实现，标成推断。
* 日期时间只给「分量」，**没有给出打包后的整数**：原文打包函数（``sub_4F460A90``）只读到
  「每分量 16 位、秒除 2」，具体移位摆位没读出来，所以不编一个看起来很像的数糊上去。
"""

#: 三个中文等级词从 ``asbnmodels`` 取（第 119 轮起 ``app/`` 里只在那里写一次）。
from asbnmodels import PANEL_ERROR, PANEL_INFO, PANEL_WARNING  # noqa: E402

# --- 字段顺序 --------------------------------------------------------------
#: asbn-rules.json › attr.optional_field_order › constraints › fields（逐字，顺序即语法顺序）
ATTR_FIELD_ORDER = (
    "OWNER",
    "COMMENT",
    "PROG_SIZE",
    "CREATE",
    "MODIFIED",
    "FILE_NAME",
    "VERSION",
    "LINE_COUNT",
    "MEMORY_SIZE",
    "PROTECT",
    "STORAGE",
    "TCD",
    "DEFAULT_GROUP",
    "CONTROL_CODE",
    "LOCAL_REGISTERS",
)

# --- 11 条规则号（rules.py 的 rule_data() 就是按 id 取的）--------------------
RULE_ORDER = "attr.optional_field_order"
RULE_SCALAR = "attr.scalar_fields"
RULE_OWNER = "attr.owner_value"
RULE_COMMENT = "attr.comment_bytes"
RULE_FILE_NAME = "attr.file_name_raw"
RULE_DATE_TIME = "attr.date_time_encoding"
RULE_PROTECT_STORAGE = "attr.protect_storage_values"
RULE_TCD = "attr.tcd_sequence"
RULE_DEFAULT_GROUP = "attr.default_group_slots"
RULE_CONTROL_CODE = "attr.control_code_payload"
RULE_LOCAL_REGISTERS = "attr.local_register_limits"

ATTR_RULE_IDS = (
    RULE_ORDER,
    RULE_SCALAR,
    RULE_OWNER,
    RULE_COMMENT,
    RULE_FILE_NAME,
    RULE_DATE_TIME,
    RULE_PROTECT_STORAGE,
    RULE_TCD,
    RULE_DEFAULT_GROUP,
    RULE_CONTROL_CODE,
    RULE_LOCAL_REGISTERS,
)

# --- 数值上限与常量（attr.* 各条 constraints）-------------------------------
INTEGER_FIELDS = ("PROG_SIZE", "VERSION", "LINE_COUNT", "MEMORY_SIZE")   # attr.scalar_fields
COMMENT_MAX_SOURCE_BYTES = 16          # attr.comment_bytes › maximum_source_bytes
FILE_NAME_MAX_COPIED_BYTES = 42        # attr.file_name_raw › maximum_copied_source_bytes
OWNER_STORED_BYTES = 8                 # attr.owner_value › stored_bytes
INTEGER_MAX_SOURCE_DIGITS = 39         # attributes.py › attribute_integer 常量池里的 39
TCD_FIELDS = ("STACK_SIZE", "TASK_PRIORITY", "TIME_SLICE",
              "BUSY_LAMP_OFF", "ABORT_REQUEST", "PAUSE_REQUEST")   # attr.tcd_sequence
TCD_STORED_BYTES = 2                   # attr.tcd_sequence › stored_bytes_per_value
PROTECT_VALUES = ("READ_WRITE", "READ")            # attr.protect_storage_values
STORAGE_VALUES = ("FILE", "SHADOW", "CMOS", "DRAM")  # 同上
STORAGE_OPTIONAL_SUFFIX = "ONDEMAND"                # 只有 SHADOW 后面能跟这一个
DEFAULT_GROUP_MAX_SLOTS = 8            # attr.default_group_slots › maximum_slots
DEFAULT_GROUP_WILDCARD = "*"
CONTROL_CODE_PAYLOAD_TOKENS = 2        # attr.control_code_payload › payload_tokens_consumed
CONTROL_CODE_DECIMAL_POSITIONS = 8     # 同上 › decimal_positions_used
LOCAL_REGISTER_MAXIMUMS = (100, 30, 20)   # attr.local_register_limits › maximum_values
YEAR_PIVOT = 80                        # attr.date_time_encoding › year_pivot
YEAR_BELOW_PIVOT_ADD = 100             # 同上 › year_below_pivot_add
SECONDS_DIVISOR = 2                    # 同上 › seconds_divisor
COMPONENT_BITS = 16                    # 同上 › component_bits_before_pack
CONDITIONAL_PROGRAM_TYPE = 4           # attr.default_group_slots › cond_program_type
CONTROL_BYTE_REJECTED = tuple(range(0, 32))   # attr.comment_bytes › ascii_control_bytes_rejected

#: 原文那些 token 编号（asbn-tokens.json 里的号），留着对号用
ASBN_TOKENS = {
    "OWNER": 164, "COMMENT": 155, "CREATE": 156, "MODIFIED": 163, "FILE_NAME": 159,
    "PROTECT": 175, "STORAGE": 161, "TCD": 158, "DEFAULT_GROUP": 154,
    "CONTROL_CODE": 172, "LOCAL_REGISTERS": 2120, "VERSION": 166, "PROG_SIZE": 167,
    "LINE_COUNT": 162, "MEMORY_SIZE": 176,
    "STACK_SIZE": 170, "TASK_PRIORITY": 171, "TIME_SLICE": 174, "BUSY_LAMP_OFF": 153,
    "ABORT_REQUEST": 151, "PAUSE_REQUEST": 165,
    "DATE": 157, "TIME": 173, "integer": 105, "equals": 82, "terminator": 132,
    "comma": 89,
}

# --- 逐字消息（全部来自 attributes.pyc 的常量池 / parser_base.pyc 的 finish）---
MESSAGE_TCD_COLON = "TCD 后缺少冒号 :。"
MESSAGE_TCD_NEEDS = "TCD 此处需要 %s。"
MESSAGE_MISSING_EQUALS = "%s 后缺少等号 =。"
MESSAGE_TCD_COMMA = "TCD 属性之间缺少逗号。"
MESSAGE_NAME_MISSING_EQUALS = "属性名称后缺少等号 =。"
MESSAGE_MISSING_DATE = "日期属性缺少 DATE。"
MESSAGE_DATE_TIME_NEEDS = "日期或时间此处需要 %s。"
MESSAGE_OWNER_QUOTED = "带引号的 OWNER 写法仍需控制器确认。"
MESSAGE_TEXT_ACROSS_LINES = "该属性文本跨越物理行，其源切片仍需确认。"
MESSAGE_COMMENT_NO_QUOTE = "COMMENT 原文缺少起始双引号。"
MESSAGE_COMMENT_NO_CLOSING = "COMMENT 未找到结束双引号，源解析行为仍需确认。"
MESSAGE_COMMENT_ENCODING = "COMMENT 的源字节编码和截断位置仍需确认。"
MESSAGE_COMMENT_CONTROL = "COMMENT 编码部分不接受 ASCII 控制字符。"
MESSAGE_COMMENT_TOO_LONG = "COMMENT 超过 %d 个源字节，保存时会截断。"
MESSAGE_FILE_NAME_ENCODING = "FILE_NAME 的源字节编码仍需确认。"
MESSAGE_FILE_NAME_TOO_LONG = "FILE_NAME 原文超过 %d 个源字节，名称复制会截断。"
MESSAGE_NEEDS_ONE_OF = "%s 此处需要 %s。"
MESSAGE_COND_GROUP = "COND 程序的 DEFAULT_GROUP 不允许启用运动组；整数槽位都会启用对应组。"
MESSAGE_GROUP_COMMA = "DEFAULT_GROUP 的组槽位之间需要逗号。"
MESSAGE_GROUP_EIGHTH_COMMA = "DEFAULT_GROUP 第8项后的逗号由源循环消费，设备结果仍需确认。"
MESSAGE_LOCAL_COMMA = "LOCAL_REGISTERS 三项编号之间需要逗号。"
MESSAGE_CONTROL_CODE_UNCLEAR = "CONTROL_CODE 的两项编码值与控制器位标志仍需确认。"
MESSAGE_INTEGER_SOURCE = "属性整数的源数值编码仍需确认。"
MESSAGE_INTEGER_NEEDED = "此属性位置需要直接整数。"
MESSAGE_INTEGER_TOO_BIG = "此属性值不能超过 %d。"
#: parser_base.py › finish 行 182 的原话（缺分号）
MESSAGE_NO_TERMINATOR = "逻辑语句末尾缺少分号；编辑器文本请使用 editor 模式。"
#: parser_base.py › finish 行 182 的原话（收尾后还有东西）
MESSAGE_TRAILING = "已完成的语句后有多余内容。"
#: 复刻自撰（原文不报这两句，只把 token 留在游标上）
MESSAGE_UNEXPECTED_FIELD = "ATTR 字段顺序固定且不能重复：此处应为 %s，但发现了 %s。"
MESSAGE_NAME_EXPECTED = "ATTR 段此处需要一个属性名称。"

# --- 诊断等级：跟 代码问题 面板、跟 validator 那三个词一致 ---------------------
#: 第 119 轮起这三个词不在这里写，统一取 ``asbnmodels.PANEL_LEVELS`` 那张表
#: （``attributes.ERROR`` 与 ``validator.ERROR`` 与面板上那个词是同一个字符串）。
ERROR, WARN, INFO = PANEL_ERROR, PANEL_WARNING, PANEL_INFO
#: 原文 emit/reject/unknown 的 kind 各自对应哪个等级
KIND_LEVELS = {
    "stop": ERROR,        # reject(..., 'stop')：停下，这条声明不再往下读
    "static": ERROR,      # reject(..., 'static')：静态能确定的错
    "strict": ERROR,      # emit(..., 'strict')：严格模式下才算错
    "warning": WARN,      # report(..., 'warning')
    "confidence": INFO,   # unknown(..., 'confidence')：还得靠控制器说话
}


class Diagnostic(object):
    """一条 ATTR 诊断；字段名跟 ``models.Diagnostic`` 对齐（line / column / length）。"""

    __slots__ = ("kind", "level", "message", "rule_id", "line", "column", "length")

    def __init__(self, kind, message, rule_id, line, column, length=1):
        self.kind = kind
        self.level = KIND_LEVELS.get(kind, INFO)
        self.message = message
        self.rule_id = rule_id
        self.line = line
        self.column = column
        self.length = max(1, int(length or 1))

    def __repr__(self):
        return "Diagnostic(%s, %s, %r)" % (self.level, self.rule_id, self.message)


class Token(object):
    __slots__ = ("kind", "text", "line", "column", "start", "end")

    def __init__(self, kind, text, line, column, start, end):
        self.kind = kind
        self.text = text
        self.line = line
        self.column = column
        self.start = start
        self.end = end

    def __repr__(self):
        return "Token(%s, %r)" % (self.kind, self.text)


# ---------------------------------------------------------------- tokenizer --
_SYMBOLS = "=,;:-\"*"


def tokenize(source):
    """把 ATTR 那段切成 token。

    换行只当空白（``physical_newline_is_terminator`` 是 false），所以一条声明写几行都行。
    切出四种东西：``word``（字段名、``MNEDITOR`` 这种值、``DATE`` / ``TIME``）、
    ``integer``（只认十进制数字，负号是单独的符号，所以 ``-1`` 切不开成整数）、
    ``symbol``（``= , ; : " *`` 和不认得的东西）。
    """
    tokens = []
    index = 0
    line = 1
    line_start = 0
    size = len(source)
    while index < size:
        char = source[index]
        if char == "\r":
            index += 1
            continue
        if char == "\n":
            index += 1
            line += 1
            line_start = index
            continue
        if char in " \t":
            index += 1
            continue
        start = index
        if char.isdigit():
            while index < size and source[index].isdigit():
                index += 1
            kind = "integer"
        elif char.isalpha() or char in "_$":
            while index < size and (source[index].isalnum() or source[index] in "_$."):
                index += 1
            kind = "identifier"
        elif char in _SYMBOLS:
            index += 1
            kind = "symbol"
        else:
            index += 1
            kind = "symbol"
        tokens.append(Token(kind, source[start:index], line,
                            start - line_start + 1, start, index))
    return tokens


def section_bounds(text):
    """找出 /ATTR 那一段：返回 ``(正文起, 正文止, 第一条正文在整篇的第几行)``。

    原文只在 ``/MN`` 和 ``/POS``（或 ``/END``）之间做事是 ``ls_parser`` 的规矩；ATTR 这段
    是「``/ATTR`` 后面那一串，直到下一个斜杠开头的段标记」。找不到就返回 ``None``。
    """
    lines = text.replace("\r\n", "\n").split("\n")
    start = None
    for number, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped.startswith("/"):
            continue
        head = stripped[1:].split()[0].upper() if len(stripped) > 1 else ""
        if start is None:
            if head == "ATTR":
                start = number + 1
            continue
        return ("\n".join(lines[start:number]), start + 1)
    if start is None:
        return None
    return ("\n".join(lines[start:]), start + 1)


class AttributesParser(object):
    """原文 ``app/core/asbn/attributes.py`` 的 ``AttributesParser``（行 14）。

    原文挂在 ``ParserBaseParser`` 上、拿着一个已经切好的 token 流；复刻这边直接把
    ATTR 那段的原文喂进来，自己切（``tokenize``）——少一层游标，行为一样。
    """

    def __init__(self, source="", conditional_program=False, base_line=1):
        self.source = source or ""
        self.conditional_program = bool(conditional_program)
        self.base_line = int(base_line or 1)
        self.tokens = []
        self.index = 0
        self.values = {}
        self.diagnostics = []
        self.terminated = False

    # -- 游标 --------------------------------------------------------------
    def peek(self):
        if self.index >= len(self.tokens):
            return None
        return self.tokens[self.index]

    def take(self):
        token = self.peek()
        if token is not None:
            self.index += 1
        return token

    def at_end(self):
        return self.index >= len(self.tokens)

    def word(self):
        token = self.peek()
        return token.text.upper() if token is not None and token.kind == "identifier" else None

    # -- 报诊断（原文 emit / reject / report / unknown 那一套）---------------
    def emit(self, kind, message, rule_id, token=None, length=1):
        line = self.base_line + ((token.line - 1) if token is not None else 0)
        column = token.column if token is not None else 1
        self.diagnostics.append(Diagnostic(kind, message, rule_id, line, column, length))
        return self.diagnostics[-1]

    def reject(self, message, rule_id, token=None):
        return self.emit("stop", message, rule_id, token)

    def report(self, message, rule_id, token=None, kind="static"):
        return self.emit(kind, message, rule_id, token)

    def unknown(self, message, rule_id, token=None):
        return self.emit("confidence", message, rule_id, token)

    def expect(self, text, rule_id, message, token=None):
        """要求当前这个 token 就是 ``text``；不是就报一句并返回 ``None``。"""
        here = token if token is not None else self.peek()
        if here is not None and here.text == text:
            self.index += 1
            return here
        self.report(message, rule_id, here)
        return None

    def finish(self, rule_id):
        """收尾：还剩 token 就是缺分号；一路读到段尾也没见过分号，同样是缺分号。

        有一处跟原文不一样的细节：这一条声明里**已经报过错**的时候（``stop`` / ``static``
        那一类），这里只把游标跳到下一个分号做错误恢复，不再叠一句「缺分号」——原文的
        ``parser_base`` 本来就是干「游标、引用检查和错误恢复」这件事的，叠报会让人看不出
        到底哪个是真错。
        """
        if self.at_end():
            if not self.terminated and self.tokens:
                self.reject(MESSAGE_NO_TERMINATOR, rule_id,
                            self.tokens[-1] if self.tokens else None)
                return False
            self.terminated = True
            return True
        here = self.peek()
        if here is not None and here.text == ";":
            self.index += 1
            self.terminated = True
            return True
        last = self.diagnostics[-1] if self.diagnostics else None
        if (last is not None and last.kind in ("stop", "static")
                and last.line == self.base_line + here.line - 1):
            self._skip_statement()
            return False
        self.reject(MESSAGE_NO_TERMINATOR, rule_id, here)
        return False

    # -- 数字 --------------------------------------------------------------
    def attribute_integer(self, rule_id, maximum=None):
        """原文 ``attribute_integer(self, rule, maximum)``（行 15）。"""
        token = self.peek()
        if token is None:
            self.reject(MESSAGE_INTEGER_NEEDED, rule_id, None)
            return None
        if token.kind != "integer":
            self.reject(MESSAGE_INTEGER_NEEDED, rule_id, token)
            self.index += 1
            return None
        self.index += 1
        if len(token.text) > INTEGER_MAX_SOURCE_DIGITS:
            self.unknown(MESSAGE_INTEGER_SOURCE, rule_id, token)
        value = int(token.text)
        if maximum is not None and value > maximum:
            self.report(MESSAGE_INTEGER_TOO_BIG % maximum, rule_id, token, "strict")
        return value

    # -- 主循环 ------------------------------------------------------------
    def parse(self, conditional_program=None):
        """读一整段 ATTR；返回 ``self``（``values`` + ``diagnostics``）。"""
        if conditional_program is not None:
            self.conditional_program = bool(conditional_program)
        self.tokens = tokenize(self.source)
        self.index = 0
        next_allowed = 0                     # ATTR_FIELD_ORDER 里的下一个位置
        while not self.at_end():
            token = self.peek()
            if token.text == ";":            # 空语句：直接吃掉
                self.index += 1
                continue
            if token.kind != "identifier":
                self.report(MESSAGE_NAME_EXPECTED, RULE_ORDER, token)
                self.index += 1
                continue
            name = token.text.upper()
            if name not in ATTR_FIELD_ORDER:
                self.report(MESSAGE_UNEXPECTED_FIELD % (
                    ATTR_FIELD_ORDER[min(next_allowed, len(ATTR_FIELD_ORDER) - 1)], name),
                    RULE_ORDER, token)
                self.index += 1
                self._skip_statement()
                continue
            position = ATTR_FIELD_ORDER.index(name)
            if position < next_allowed:
                expected = ATTR_FIELD_ORDER[min(next_allowed, len(ATTR_FIELD_ORDER) - 1)]
                self.report(MESSAGE_UNEXPECTED_FIELD % (expected, name), RULE_ORDER, token)
                self.index += 1
                self._skip_statement()
                continue
            next_allowed = position + 1
            self.index += 1                  # 名字本身先吃掉（原文本支是 take 过的）
            before = len(self.diagnostics)
            getattr(self, "_field_" + name.lower())(token)
            self.values.setdefault(name, None)
            if len(self.diagnostics) > before and self.diagnostics[-1].kind == "stop":
                # 源程序停在这一支就不再往下读；复刻同样收工，别再叠一串错
                break
        return self

    def _skip_statement(self):
        """不认得的字段：跳到下一个分号，别把后面的都拖下水（原文 parser_base 里叫 recover）。"""
        while not self.at_end():
            if self.take().text == ";":
                return

    # -- 各字段 ------------------------------------------------------------
    def _field_prog_size(self, token):
        self.values["PROG_SIZE"] = self._scalar(token.text.upper(), RULE_SCALAR)

    def _field_version(self, token):
        self.values["VERSION"] = self._scalar(token.text.upper(), RULE_SCALAR)

    def _field_line_count(self, token):
        self.values["LINE_COUNT"] = self._scalar(token.text.upper(), RULE_SCALAR)

    def _field_memory_size(self, token):
        self.values["MEMORY_SIZE"] = self._scalar(token.text.upper(), RULE_SCALAR)

    def _scalar(self, name, rule_id):
        """``NAME = 整数 ;`` 这一种（attr.scalar_fields）。"""
        self.expect("=", rule_id, MESSAGE_MISSING_EQUALS % name)
        value = self.attribute_integer(rule_id)
        self.finish(rule_id)
        return value

    def _field_owner(self, token):
        """attr.owner_value：等号后一个 token；空值可以；INTERNAL 另有一个状态位。"""
        self.expect("=", RULE_OWNER, MESSAGE_MISSING_EQUALS % token.text.upper())
        here = self.peek()
        if here is None:
            self.reject(MESSAGE_NAME_MISSING_EQUALS, RULE_OWNER)
            return
        if here.text == ";":
            self.values["OWNER"] = ""
            self.values["OWNER_INTERNAL"] = False
            self.index += 1
            self.terminated = True
            return
        if here.text == '"':
            # 带引号的写法原文认得、但结果要控制器确认，所以只是提示
            self.unknown(MESSAGE_OWNER_QUOTED, RULE_OWNER, here)
            self.index += 1
            quoted = self.take()
            text = quoted.text if quoted is not None else ""
            if self.peek() is not None and self.peek().text == '"':
                self.index += 1
        else:
            text = self.take().text
        self.values["OWNER"] = text
        self.values["OWNER_INTERNAL"] = text.upper() == "INTERNAL"
        self.finish(RULE_OWNER)

    def _field_comment(self, token):
        """attr.comment_bytes：首个双引号 → 之后首个分号，最多 16 个源字节。"""
        self.expect("=", RULE_COMMENT, MESSAGE_MISSING_EQUALS % "COMMENT")
        raw = self._raw_value(RULE_COMMENT)
        if raw is None:
            return
        if "\n" in raw:
            self.unknown(MESSAGE_TEXT_ACROSS_LINES, RULE_COMMENT, token)
        quote = raw.find('"')
        if quote < 0:
            self.report(MESSAGE_COMMENT_NO_QUOTE, RULE_COMMENT, token)
            self.values["COMMENT"] = ""
            return
        body = raw[quote + 1:]
        closing = body.rfind('"')
        if closing >= 0:
            body = body[:closing]
        else:
            self.unknown(MESSAGE_COMMENT_NO_CLOSING, RULE_COMMENT, token)
        if any(ord(char) in CONTROL_BYTE_REJECTED for char in body):
            self.report(MESSAGE_COMMENT_CONTROL, RULE_COMMENT, token)
        if not body.isascii():
            self.unknown(MESSAGE_COMMENT_ENCODING, RULE_COMMENT, token)
        length = len(body.encode("utf-8", "replace"))
        if length > COMMENT_MAX_SOURCE_BYTES:
            self.report(MESSAGE_COMMENT_TOO_LONG % COMMENT_MAX_SOURCE_BYTES, RULE_COMMENT,
                        token, "warning")
        self.values["COMMENT"] = body

    def _field_file_name(self, token):
        """attr.file_name_raw：原文读到分号，可以空，不要求引号，最多复制 42 个源字节。"""
        self.expect("=", RULE_FILE_NAME, MESSAGE_MISSING_EQUALS % "FILE_NAME")
        raw = self._raw_value(RULE_FILE_NAME)
        if raw is None:
            return
        if "\n" in raw:
            self.unknown(MESSAGE_TEXT_ACROSS_LINES, RULE_FILE_NAME, token)
        text = raw.strip(" \t")
        if not text.isascii():
            self.unknown(MESSAGE_FILE_NAME_ENCODING, RULE_FILE_NAME, token)
        length = len(text.encode("utf-8", "replace"))
        if length > FILE_NAME_MAX_COPIED_BYTES:
            self.report(MESSAGE_FILE_NAME_TOO_LONG % FILE_NAME_MAX_COPIED_BYTES,
                        RULE_FILE_NAME, token, "warning")
        self.values["FILE_NAME"] = text

    def _raw_value(self, rule_id):
        """把等号后面到下一个分号之间的原文整段取出来（引号、空格都算内容）。"""
        here = self.peek()
        if here is None:
            self.reject(MESSAGE_NO_TERMINATOR, rule_id)
            return None
        start = here.start
        for token in self.tokens[self.index:]:
            if token.text == ";":
                raw = self.source[start:token.start]
                while not self.at_end() and self.peek() is not token:
                    self.index += 1
                self.index += 1                 # 吃掉 ';'
                self.terminated = True
                return raw
        self.reject(MESSAGE_NO_TERMINATOR, rule_id, here)
        self.index = len(self.tokens)
        return None

    def _field_create(self, token):
        self.values["CREATE"] = self._date_time("CREATE", token)

    def _field_modified(self, token):
        self.values["MODIFIED"] = self._date_time("MODIFIED", token)

    def _date_time(self, name, token):
        """attr.date_time_encoding：``DATE 整-整-整 TIME 整:整:整 ;``。"""
        self.expect("=", RULE_DATE_TIME, MESSAGE_MISSING_EQUALS % name)
        if self.word() != "DATE":
            self.report(MESSAGE_MISSING_DATE, RULE_DATE_TIME, self.peek())
        else:
            self.index += 1
        date = []
        for position in range(3):                 # 年 / 月 / 日，前两项后面跟 '-'
            value = self.attribute_integer(RULE_DATE_TIME)
            if value is None:
                return None
            date.append(value)
            if position < 2:
                self.expect("-", RULE_DATE_TIME, MESSAGE_DATE_TIME_NEEDS % "-")
        if self.word() != "TIME":
            self.report(MESSAGE_DATE_TIME_NEEDS % "TIME", RULE_DATE_TIME, self.peek())
        else:
            self.index += 1
        clock = []
        for position in range(3):                 # 时 / 分 / 秒，前两项后面跟 ':'
            value = self.attribute_integer(RULE_DATE_TIME)
            if value is None:
                return None
            clock.append(value)
            if position < 2:
                self.expect(":", RULE_DATE_TIME, MESSAGE_DATE_TIME_NEEDS % ":")
        self.finish(RULE_DATE_TIME)
        components = (date[0], date[1], date[2], clock[0], clock[1], clock[2])
        return {
            "components": components,             # (年, 月, 日, 时, 分, 秒)
            "year": pivot_year(components[0]),
            "month": components[1], "day": components[2],
            "hour": components[3], "minute": components[4],
            "seconds_half": components[5] // SECONDS_DIVISOR,
            "bits": COMPONENT_BITS,
        }

    def _field_protect(self, token):
        """attr.protect_storage_values：PROTECT 只认 READ_WRITE / READ。"""
        self.expect("=", RULE_PROTECT_STORAGE, MESSAGE_MISSING_EQUALS % "PROTECT")
        here = self.peek()
        value = here.text.upper() if here is not None and here.kind == "identifier" else None
        if value not in PROTECT_VALUES:
            self.report(MESSAGE_NEEDS_ONE_OF % ("PROTECT", "/".join(PROTECT_VALUES)),
                        RULE_PROTECT_STORAGE, here)
        else:
            self.index += 1
        self.values["PROTECT"] = value
        self.finish(RULE_PROTECT_STORAGE)

    def _field_storage(self, token):
        """STORAGE 只认 FILE / SHADOW / CMOS / DRAM；SHADOW 后面可以再跟 ONDEMAND。"""
        self.expect("=", RULE_PROTECT_STORAGE, MESSAGE_MISSING_EQUALS % "STORAGE")
        here = self.peek()
        value = here.text.upper() if here is not None and here.kind == "identifier" else None
        self.values["STORAGE_ONDEMAND"] = False
        if value not in STORAGE_VALUES:
            self.report(MESSAGE_NEEDS_ONE_OF % ("STORAGE", "/".join(STORAGE_VALUES)),
                        RULE_PROTECT_STORAGE, here)
        else:
            self.index += 1
            if value == "SHADOW" and self.word() == STORAGE_OPTIONAL_SUFFIX:
                self.index += 1
                self.values["STORAGE_ONDEMAND"] = True
        self.values["STORAGE"] = value
        self.finish(RULE_PROTECT_STORAGE)

    def _field_tcd(self, token):
        """attr.tcd_sequence：冒号后六个具名整数，逗号隔开，最后分号。"""
        self.expect(":", RULE_TCD, MESSAGE_TCD_COLON)
        collected = {}
        for position, name in enumerate(TCD_FIELDS):
            if self.word() != name:
                self.report(MESSAGE_TCD_NEEDS % name, RULE_TCD, self.peek())
                return
            self.index += 1
            self.expect("=", RULE_TCD, MESSAGE_MISSING_EQUALS % name)
            value = self.attribute_integer(RULE_TCD)
            if value is None:
                return
            collected[name] = value
            if position + 1 < len(TCD_FIELDS):
                self.expect(",", RULE_TCD, MESSAGE_TCD_COMMA)
        self.values["TCD"] = collected
        self.finish(RULE_TCD)

    def _field_default_group(self, token):
        """attr.default_group_slots：最多 8 格，每格整数或 ``*``。"""
        self.expect("=", RULE_DEFAULT_GROUP, MESSAGE_MISSING_EQUALS % "DEFAULT_GROUP")
        slots = []
        mask = 0
        for position in range(DEFAULT_GROUP_MAX_SLOTS):
            here = self.peek()
            if here is not None and here.text == DEFAULT_GROUP_WILDCARD:
                self.index += 1
                slots.append(None)
            else:
                value = self.attribute_integer(RULE_DEFAULT_GROUP)
                if value is None:
                    return
                slots.append(value)
                mask |= 1 << position          # 整数写什么都算启用这一组，哪怕写的是 0
            here = self.peek()
            if here is not None and here.text == ",":
                self.index += 1
                if position + 1 == DEFAULT_GROUP_MAX_SLOTS:
                    self.unknown(MESSAGE_GROUP_EIGHTH_COMMA, RULE_DEFAULT_GROUP, here)
                    break
                continue
            break
        self.values["DEFAULT_GROUP"] = tuple(slots)
        self.values["DEFAULT_GROUP_MASK"] = mask
        if self.conditional_program and mask:
            self.report(MESSAGE_COND_GROUP, RULE_DEFAULT_GROUP, token)
        self.finish(RULE_DEFAULT_GROUP)

    def _field_control_code(self, token):
        """attr.control_code_payload：等号后连吃两个 token，第一个载荷按 8 位十进制位拼掩码。"""
        self.expect("=", RULE_CONTROL_CODE, MESSAGE_MISSING_EQUALS % "CONTROL_CODE")
        payload = []
        for _index in range(CONTROL_CODE_PAYLOAD_TOKENS):
            here = self.peek()
            if here is None:
                self.reject(MESSAGE_INTEGER_NEEDED, RULE_CONTROL_CODE)
                return
            payload.append(self.take().text)
        self.values["CONTROL_CODE"] = tuple(payload)
        self.values["CONTROL_CODE_BITS"] = control_bits(payload[0] if payload else "")
        self.unknown(MESSAGE_CONTROL_CODE_UNCLEAR, RULE_CONTROL_CODE, token)
        self.finish(RULE_CONTROL_CODE)

    def _field_local_registers(self, token):
        """attr.local_register_limits：三个整数，上限 100 / 30 / 20。"""
        self.expect("=", RULE_LOCAL_REGISTERS, MESSAGE_MISSING_EQUALS % "LOCAL_REGISTERS")
        values = []
        for position, maximum in enumerate(LOCAL_REGISTER_MAXIMUMS):
            value = self.attribute_integer(RULE_LOCAL_REGISTERS, maximum)
            if value is None:
                return
            values.append(value)
            if position + 1 < len(LOCAL_REGISTER_MAXIMUMS):
                # 第 203 轮：控制器自己写的是 `LOCAL_REGISTERS = 0,0;`（两项），
                # 第三个编号可以不写。原来硬要求三项，读下来的程序一律报
                # 「LOCAL_REGISTERS 三项编号之间需要逗号」。
                following = self.peek()
                if following is None or getattr(following, "text", "") != ",":
                    break
                self.take()
        self.values["LOCAL_REGISTERS"] = tuple(values)
        self.values["LOCAL_REGISTERS_APPLIED"] = any(values)
        self.finish(RULE_LOCAL_REGISTERS)


# ---------------------------------------------------------------- 小工具 -----
def pivot_year(year):
    """年份小于 80 加 100（attr.date_time_encoding › year_pivot / year_below_pivot_add）。"""
    return year + YEAR_BELOW_PIVOT_ADD if year < YEAR_PIVOT else year


def control_bits(text, positions=CONTROL_CODE_DECIMAL_POSITIONS):
    """把一串十进制数字的「非零性」拼成位掩码；最低位是「反向坐标系」。

    原文那句话（``sub_4F41A767``）只读到「取 8 位十进制位、非零置位」；「哪一位对哪一位」
    没读出来，这里按「从左到右依次是第 0、1、2…位」摆——**这一句是推断**。
    """
    mask = 0
    digits = [char for char in str(text or "") if char.isdigit()][:positions]
    for position, char in enumerate(digits):
        if char != "0":
            mask |= 1 << position
    return mask


def reverse_coordinates(mask):
    """载荷最低位是「反向坐标系」那个开关（``first_payload_low_bit_enables_reverse_coordinates``）。"""
    return bool(int(mask or 0) & 1)


def program_is_conditional(text):
    """看 ``/PROG`` 那行里的程序类型是不是 ``COND``（原文 ``cond_program_type`` = 4）。

    只认 ``/PROG`` 开头的第一行，且 ``COND`` 必须是独立的一个词——程序名里带 COND 不算。
    """
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped.upper().startswith("/PROG"):
            continue
        return any(word.upper() == "COND" for word in stripped.split()[1:])
    return False


def parse(source, conditional_program=False):
    """读一段 ATTR 正文（不含 ``/ATTR`` 那行），返回 ``AttributesParser``。"""
    return AttributesParser(source, conditional_program).parse()


def parse_text(text, conditional_program=None):
    """给一整篇程序文本（编辑器里显示的那种），自己找 /ATTR 那一段。

    ``conditional_program`` 不给就从 ``/PROG`` 那行自己看是不是 COND。
    """
    bounds = section_bounds(text or "")
    if bounds is None:
        return None
    body, first_line = bounds
    if conditional_program is None:
        conditional_program = program_is_conditional(text)
    return AttributesParser(body, conditional_program, base_line=first_line).parse()


def problems(text, conditional_program=None):
    """只把诊断拿出来，方便 validator 拼到 代码问题 里。"""
    parsed = parse_text(text, conditional_program)
    return list(parsed.diagnostics) if parsed is not None else []


#: 进 代码问题 面板的等级。``confidence``（原文 ``unknown``）那一类不进：它是作者写解析器时
#: 留给自己的「这一处还得问控制器」的备注（规则文件里 status 就叫 static_confirmed_partial_scope），
#: 不该让每个程序都挂一条提示。
PANEL_LEVELS = (ERROR, WARN)


def panel_problems(text, conditional_program=None):
    """能给人看的那些（错误 / 警告），行号是整篇里的行号。"""
    return [item for item in problems(text, conditional_program)
            if item.level in PANEL_LEVELS]


def values_of(text, conditional_program=None):
    """只把读出来的字段值拿出来；没有 ATTR 段就返回空字典。"""
    parsed = parse_text(text, conditional_program)
    return dict(parsed.values) if parsed is not None else {}
