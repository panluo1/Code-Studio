# -*- coding: utf-8 -*-
"""寄存器注释：行尾自动补注释，以及程序行尾的「用户报警」提示。

照原程序两处混入重建（都只看得到函数名、常量池和名字表，看不到逐行字节码）：

1. ``app/ui/editor_parts/mixins/auto_comment_mixin.py``（六个代码对象）
   ``AutoCommentMixin``：``initAutoComment`` / ``prepareAutoCommentForKeyEvent`` /
   ``_handleAutoComment`` / ``_processAutoComment``。作用是把监控面板拉回来的寄存器
   备注接到编辑器上——用户敲 ``R[1]`` 收尾的 ``]`` 时，行尾自己长出一条
   ``:主料位``；把序号删掉时再把这条注释收回去。

2. ``app/ui/editor_parts/mixins/user_alarm_mixin.py``（九个代码对象）
   ``UserAlarmHintMixin``：程序里那种单独一行的 ``UALM[7]``（用户报警号）本身不带
   说明，原程序在**行尾**画一小块灰底提示，写报警 7 的中文名，但不改文档正文。

配套的数据在 ``app/core/completion.py`` 的 ``CompletionManager`` 里（这个模块的
``update_register_map`` 第 66 行、``get_comment`` 第 143 行、``REGISTER_MAP``、
``AUTO_COMMENT_ENABLED``、``set_auto_comment_enabled`` 第 26 行、
``is_auto_comment_enabled`` 第 36 行、``clear_register_map`` 第 58 行）。

这个文件里**没有一行是画界面的**：全是「一行字进去、结论出来」的纯计算，
所以可以脱离 Qt 单独测。画的部分在 editor.py。
"""
import re

# ------------------------------------------------------------------ 类型 → 前缀
# 原文 CompletionManager.update_register_map 的常量池里，那张「类型名 → 前缀」的表
# 是一条条照下来的（第 92 轮对着 constants.pyc / completion.pyc 的常量池核过）：
# 数值寄存器→R、位置寄存器→PR、字符串寄存器→SR、用户报警→UALM、DIN→DI、DOUT→DO、
# GIN→GI、GOUT→GO、AIN→AI、AOUT→AO，后面几个同名（RI、RO、SI、SO、UI、UO、
# UTOOL、UFRAME、PAYLOAD），**FLAG→F**（不是 FLG——原文 SUPPORTED_REGISTER_TYPES
# 里是 'F'，没有 'FLG'）。FLG 这个名字原文另有一处专门处理（那个四元组
# ('FLG', 'UTOOL', 'UFRAME', 'PAYLOAD')），细节没读出来，复刻按同义处理成 F。
# 键是监控面板报上来的类型名（monitoritems.MONITOR_ITEM_TYPES 那一套），
# 值是写程序时用的前缀。缓存键再拼成「前缀[序号]」，例如 R[1]、DI[3]、UALM[7]。
TYPE_PREFIX = {
    "数值寄存器": "R",
    "位置寄存器": "PR",
    "字符串寄存器": "SR",
    "用户报警": "UALM",
    "DIN": "DI",
    "DOUT": "DO",
    "GIN": "GI",
    "GOUT": "GO",
    "AIN": "AI",
    "AOUT": "AO",
    "RI": "RI",
    "RO": "RO",
    "SI": "SI",
    "SO": "SO",
    "UI": "UI",
    "UO": "UO",
    "FLAG": "F",
    "F": "F",
    "FLG": "F",
    "UTOOL": "UTOOL",
    "UFRAME": "UFRAME",
    "PAYLOAD": "PAYLOAD",
}

# 原文 _processAutoComment / prepareAutoCommentForKeyEvent 常量池里那串前缀，
# 逐字照抄：F R AI AO DI DO GI GO PR RI RO SI SO SR UI UO UTOOL UFRAME PAYLOAD。
# 只有这几种写法会触发自动注释；旁边的位置寄存器是 PR，跟 R 是两个东西。
SUPPORTED_REGISTER_TYPES = (
    "F", "R", "AI", "AO", "DI", "DO", "GI", "GO", "PR", "RI", "RO",
    "SI", "SO", "SR", "UI", "UO", "UTOOL", "UFRAME", "PAYLOAD",
)

# 原文两个混入里都用到的两条正则（常量池里就是这两串字）。
# 「[」后面到行尾，取结尾那串字母/数字 → 用户刚敲进去的类型。
# 原文是 `[` 加 `(\w+)$` 两串：先用 rfind 找左括号，再用 `(\w+)$` 取左边的类型。
# 复刻合成一条，开括号没写右括号（`R[1`）和已经收尾（`R[1]`）都认。
TYPE_TAIL = re.compile(r"(\w+)\[(\d*)\]?$")
# 用户报警那一行：可选的 LS 行号（`12: ` 或全角冒号）、可选的 `//`、UALM[数字]。
USER_ALARM_LINE = re.compile(
    r"\s*(?:[0-9]+\s*[:：]\s*)?(?://\s*)?UALM\s*\[\s*([0-9]+)\s*\]\s*;?\s*",
    re.IGNORECASE)
# 章节头：`/MN`、`/POS`、`/ATTR`，也认 `/MN ` 后面带空格的写法。
SECTION_LINE = re.compile(r"^\s*/([A-Z]+)(?:\s|$)", re.IGNORECASE)

# 自动注释的总开关（原文 CompletionManager.AUTO_COMMENT_ENABLED，默认开着）
AUTO_COMMENT_ENABLED = True

# 注释和程序正文之间那个分隔符（原文常量池里的 ':'，写出来就是 `R[1]:主料位`）
COMMENT_SEPARATOR = ":"

# 用户报警提示块的两个颜色对，四条颜色是原文 paintUserAlarmHints 常量池里的：
# #34383b / #edf0f3 / #a1a1a1 / #686868，最后还有一个省略号 '…'。
# 「哪个是底、哪个是字」按深浅配的 —— 深色主题深底浅字、浅色主题浅底深字，
# 这一层是推断（estimated），原文那几条 setBrush / setPen 的先后看不到。
ALARM_HINT_COLORS = {
    "dark": {"bg": "#34383b", "text": "#a1a1a1"},
    "light": {"bg": "#edf0f3", "text": "#686868"},
}
ALARM_HINT_ELLIPSIS = "…"
# 提示块跟正文之间留的空格数（原文 _userAlarmHintRect 常量池里的 '  '）
ALARM_HINT_PAD = "  "
# 提示块右边界离视口右边留的余量（原文 _userAlarmHintRect 常量池里的 8）
ALARM_HINT_RIGHT_INSET = 8
# 圆角（原文 paintUserAlarmHints 常量池里的 3）
ALARM_HINT_RADIUS = 3
# 文字与底块之间留的空（常量池里的 2，配 0.8 那个缩放一起用）
ALARM_HINT_PADDING = 2
# 提示块的字体是编辑器的几倍（原文用 getFont(round(pixelSize * 0.8))，常量池里那个 0.8）
ALARM_HINT_FONT_SCALE = 0.8


# ------------------------------------------------------------------ 注释缓存
class RegisterComments(object):
    """寄存器注释缓存：键是「前缀[序号]」，值是备注原文。

    对应原文 ``CompletionManager.REGISTER_MAP``——一个类级字典，监控面板每次拉回
    数据就整片更新，编辑器靠 ``get_comment`` 查。原文键统一 ``upper()``，这里也一样。
    """

    def __init__(self):
        self._map = {}
        # 一次更新换了多少条，给日志和断言看（原文 logger.info 打的是缓存总数）
        self.last_update = 0

    def __len__(self):
        return len(self._map)

    def clear(self):
        """清空缓存（原文 clear_register_map），返回清掉了几条。"""
        count = len(self._map)
        self._map = {}
        self.last_update = 0
        return count

    def key_for(self, type_name, number):
        """类型名 + 序号 → 缓存键；认不出的类型名字返回空串。"""
        prefix = prefix_for(type_name)
        if not prefix:
            return ""
        text = str(number).strip()
        if not text:
            return ""
        return "%s[%s]" % (prefix, text)

    def update(self, type_name, rows):
        """用监控面板这一次拉回来的数据，换掉这个类型名下面的全部注释。

        ``rows`` 是 ``[{'id': 1, 'comment': '主料位'}, ...]`` 这样的一串（原文
        update_register_map 的名字表里就取 ``id`` 与 ``comment`` 两个键）。
        先把这个类型名旧的那些键删掉再写新的 —— 原文是 ``REGISTER_MAP`` 里按
        前缀 ``pop`` 旧项，所以监控面板第二次拉回来时，删掉的备注不会留在编辑器里。
        """
        prefix = prefix_for(type_name)
        if not prefix:
            return 0
        self._drop_prefix(prefix)
        written = 0
        for row in rows or ():
            if isinstance(row, dict):
                number = row.get("id")
                comment = row.get("comment")
            elif isinstance(row, (list, tuple)) and len(row) >= 2:
                number, comment = row[0], row[1]
            else:
                continue
            if number is None:
                continue
            key = self.key_for(type_name, number)
            text = clean_comment(comment)
            if not key or not text:
                continue
            self._map[key.upper()] = text
            written += 1
        self.last_update = written
        return written

    def _drop_prefix(self, prefix):
        head = prefix.upper() + "["
        for key in [name for name in self._map if name.startswith(head)]:
            del self._map[key]

    def comment(self, key):
        """查一条注释；没有就是空串（原文 get_comment）。"""
        return self._map.get(str(key or "").upper(), "")

    def snapshot(self):
        """整份拷贝，给测试与排查用。"""
        return dict(self._map)


def prefix_for(type_name):
    """监控面板的类型名 → 程序里的前缀；认不出返回空串。"""
    return TYPE_PREFIX.get(str(type_name or "").strip().upper(), "")


def clean_comment(comment):
    """备注清理：一串里的空白折成一个空格、去掉首尾空白和换行。

    原文 REGISTER_MAP 的值直接就是机器人给的字符串，带不带换行都有可能；写进行尾
    之前必须压成一行，否则 ``R[1]:主料`` 后面会跟着一段换行把程序拆开。
    """
    return " ".join(str(comment or "").split())


def set_auto_comment_enabled(flag):
    """全局开关（原文 ``CompletionManager.set_auto_comment_enabled``，completion.py 第 26 行）。

    第 169 轮按原文补上两处：**值没变就早退**（原文 ``if AUTO_COMMENT_ENABLED == enabled:
    return``），值变了才打那行日志（``"CompletionManager: 自动注释已" + ("开启" / "关闭")``，
    等级 info）。原文这一句返回 None，复刻照样返回改后的值，给现成的调用方用。
    """
    global AUTO_COMMENT_ENABLED
    enabled = bool(flag)
    if AUTO_COMMENT_ENABLED == enabled:
        return AUTO_COMMENT_ENABLED
    AUTO_COMMENT_ENABLED = enabled
    import applog
    applog.logger.info(
        "CompletionManager: 自动注释已" + ("开启" if enabled else "关闭"))
    return AUTO_COMMENT_ENABLED


COMMENT_DISPLAY_TRUE = frozenset(("TRUE", "1"))    # 原文字面量 {'TRUE', '1'}
COMMENT_DISPLAY_FALSE = frozenset(("FALSE", "0"))  # 原文字面量 {'FALSE', '0'}


def parse_comment_display_value(value):
    """解析机器人变量 ``$MNDSP_CMNT``；认不出返回 None。

    原文 ``CompletionManager.parse_comment_display_value``（completion.py 第 41 行，158 字节），
    文档串是「解析机器人 $MNDSP_CMNT，无法识别时返回 None。」。反汇编读出的分支：
    字符串先 ``strip().upper()``，落在 ``{'TRUE', '1'}`` 里 → True，落在 ``{'FALSE', '0'}``
    里 → False，其余 → None；不是字符串的走 ``is True or == 1`` / ``is False or == 0``，
    最后 None。所以机器人回 ``"1"``、``"TRUE"``、``" true "``、``1``、``True`` 都算开。
    """
    if isinstance(value, str):
        normalized = value.strip().upper()
        if normalized in COMMENT_DISPLAY_TRUE:
            return True
        if normalized in COMMENT_DISPLAY_FALSE:
            return False
        return None
    if value is True or value == 1:
        return True
    if value is False or value == 0:
        return False
    return None


def is_auto_comment_enabled():
    return AUTO_COMMENT_ENABLED


# ------------------------------------------------------------------ 行尾自动注释
def parse_target(line, column):
    """看光标左边那一小段，判断用户正在写哪个寄存器的序号。

    返回 ``(前缀, 序号文字)``；认不出来返回 ``None``。规则照原文：
    从光标往前找最近的 ``[``，把 ``[`` 左边结尾那串字母当类型（大写），
    必须落在 SUPPORTED_REGISTER_TYPES 里；``[`` 右边到光标是序号。
    收没收右括号都认——用户可能还没打完。

    行尾已经挂着注释时先把注释切掉再看：光标停在 ``R[1]:主料位`` 末尾也要认出
    ``R[1]``，否则改号之后注释换不掉。``UALM[n]`` 不在这条链上——报警名由行尾那块
    灰底显示，不往正文里写。
    """
    text = str(line or "")
    head = text[:max(0, int(column))] if column is not None else text
    body, _existing, separator = split_comment(head)
    if separator:
        head = body
    match = TYPE_TAIL.search(head)
    if not match:
        return None
    prefix = match.group(1).upper()
    if prefix not in SUPPORTED_REGISTER_TYPES:
        return None
    return prefix, match.group(2)


def split_comment(line):
    """把一行拆成「正文」和「已有的行尾注释」。

    ``R[1]:主料位`` → ``('R[1]', '主料位')``；没有注释时后半段是空串。
    只在「冒号是行尾注释的分隔符」时才拆：冒号左边必须以 ``]``、``)``、``[`` 或数字
    收尾，这样 ``LBL[1]``、``IF R[1]=1,JMP LBL[2]`` 这类不会被误拆。收 ``[`` 是为了
    「数字被删掉、注释还挂着」（``R[:主料位``）这一支——那时冒号左边只剩一个左括号。
    返回 ``(正文, 注释, 分隔符)``，分隔符是 ``':'`` 或 ``''``。
    """
    text = str(line or "")
    index = -1
    for position, char in enumerate(text):
        if char != COMMENT_SEPARATOR:
            continue
        tail = text[:position].rstrip()
        if tail and (tail[-1].isdigit() or tail[-1] in "])["):
            index = position
            break
    if index < 0:
        return text, "", ""
    body = text[:index]
    return body, text[index + 1:], COMMENT_SEPARATOR


def auto_comment_for(line, column, comments):
    """算「这一行应该长什么样」，不碰界面。

    返回一个字典：

    * ``action``：``none`` 什么都不做／``inject`` 补一条注释／``update`` 换掉旧的
      （序号被改成另一个号）／``clean`` 序号没了，把残留注释收回。
    * ``line``：这一行改完之后的样子（``none`` 时原样返回）。
    * ``column``：改完之后光标该落在哪一列。
    * ``key``／``comment``：查到的缓存键与注释，方便日志和断言。

    这就是原文 ``_processAutoComment`` 的第 95 行那个代码对象（2118 字节，六个场景）
    的结论部分。原文按「纯数字」与「有注释」两个维度分了几支，这里合成一个函数，
    判断顺序尽量照原文的名字表：先 ``isdigit``，再查缓存，再 ``startswith`` 比注释。
    """
    text = str(line or "")
    target = parse_target(text, column)
    if target is None:
        return {"action": "none", "line": text, "column": column, "key": "",
                "comment": ""}
    prefix, digits = target
    body, existing, _separator = split_comment(text)
    if not digits.isdigit():
        # 序号还空着（刚打了 `R[` 或者数字被删掉了）——什么都不补；
        # 但如果此时行尾还挂着一段旧注释，就把它收回去（原文六支里的「清理」那支）
        bracket = text.rfind("[")
        colon = text.rfind(COMMENT_SEPARATOR)
        if bracket >= 0 and colon > bracket:
            new_line = text[:colon].rstrip()
            return {"action": "clean", "line": new_line,
                    "column": min(column, len(new_line)), "key": "", "comment": ""}
        return {"action": "none", "line": text, "column": column, "key": "",
                "comment": ""}
    key = "%s[%d]" % (prefix, int(digits))
    wanted = comments.comment(key) if comments is not None else ""
    if not wanted:
        # 场景：序号在，但机器人那边没有这条备注 —— 有残留就收掉
        if existing:
            return {"action": "clean", "line": body.rstrip(),
                    "column": len(body.rstrip()), "key": key, "comment": ""}
        return {"action": "none", "line": text, "column": column, "key": key,
                "comment": ""}
    if not existing:
        new_line = body.rstrip() + COMMENT_SEPARATOR + wanted
        return {"action": "inject", "line": new_line, "column": len(new_line),
                "key": key, "comment": wanted}
    if clean_comment(existing) != wanted:
        new_line = body.rstrip() + COMMENT_SEPARATOR + wanted
        return {"action": "update", "line": new_line, "column": len(new_line),
                "key": key, "comment": wanted}
    return {"action": "none", "line": text, "column": column, "key": key,
            "comment": wanted}


def should_suppress(text, column, backspace=True, has_selection=False):
    """这一次退格／删除该不该把自动注释按住不填。

    原文 prepareAutoCommentForKeyEvent 的说明是「在删除寄存器注释时，临时抑制一次
    自动回填，避免和用户删除操作打架」。两种情形：

    1. 用户正删的是行尾注释里的字（光标在冒号右边）——注释是程序自己写上去的，
       这时候不该马上又填回来；
    2. 用户正删 ``R[1]`` 里最后那个数字 —— 数字没了，注释该跟着走。
    """
    if has_selection:
        return False
    text = str(line_of(text, column, backspace))
    body, existing, _separator = split_comment(text)
    if not existing:
        return False
    # 情形 1：光标已经在冒号右边
    if column > len(body):
        return True
    return False


def line_of(text, column, backspace=True):
    """给测试用的小工具：从一整段文字里取出光标所在的那一行（不含换行）。"""
    lines = str(text or "").split("\n")
    index = 0
    offset = 0
    for position, line in enumerate(lines):
        if offset + len(line) >= column:
            index = position
            break
        offset += len(line) + 1
        index = position
    return lines[index] if lines else ""


# ------------------------------------------------------------------ 用户报警提示
def alarm_index_by_block(text):
    """扫一遍全文，记下「哪一行是用户报警行、第几号报警」。

    原文 ``_updateUserAlarmIndices``（第 40 行、686 字节）用文档修订号（revision）
    做缓存；名字表是 ``toPlainText``、``upper``、``splitlines``、``_USER_ALARM_SECTION``、
    ``match``、``lstrip``、``group``、``_USER_ALARM_LINE``、``fullmatch``、``len``、``int``，
    常量池里还有 ``'UALM'``、``'\\ufeff'``（BOM）、``'MN'``、``'0'``、``5``、``0``、``32767``：
    所以是「按行扫，遇到 ``/章节`` 记当前章节，只有 ``/MN`` 里的、整行正好是
    ``UALM[数字]`` 的才算」，号就从正则里那个数字来（``int``）。
    变量表里**没有计数器**，所以序号不是「第几个」而是程序里写的报警号。

    返回 ``{块序号: 报警号}``。块序号从 0 数，跟 QTextDocument 里的 blockNumber 一致。
    """
    result = {}
    section = ""
    for block, raw in enumerate(str(text or "").split("\n")):
        line = raw.replace("\ufeff", "")
        head = SECTION_LINE.match(line)
        if head:
            section = head.group(1).upper()
            continue
        if section != "MN":
            continue
        match = USER_ALARM_LINE.fullmatch(line.lstrip())
        if not match:
            continue
        try:
            number = int(match.group(1))
        except (TypeError, ValueError):
            continue
        result[block] = number
    return result


def alarm_hint_for(block, indices, comments):
    """某一行该画什么提示文字；没有就返回空串。

    原文 ``userAlarmHintForBlock``（第 65 行、288 字节）名字表是
    ``_canShowUserAlarmHints``／``_updateUserAlarmIndices``／``_user_alarm_indices``／
    ``get``／``blockNumber``／``CompletionManager``／``REGISTER_MAP``／
    ``join``／``split``——即「查序号 → 拼 UALM[n] 键 → 取备注 → 压成一行」。
    """
    if comments is None or block not in indices:
        return ""
    key = "UALM[%d]" % indices[block]
    text = comments.comment(key)
    if not text:
        return ""
    return clean_comment(text)


def hint_rect(left, top, block_height, viewport_width):
    """提示块的位置与大小：贴着行尾后面，从那里一直铺到视口右边留 8 像素。

    原文 ``_userAlarmHintRect``（第 75 行、388 字节）名字表是
    ``QTextCursor``／``movePosition``／``EndOfBlock``／``cursorRect``／``right``／
    ``fontMetrics``／``horizontalAdvance``／``QRect``／``top``／``max``／``viewport``／
    ``width``／``height``，常量池是 ``'  '``、``0``、``8``——所以是：光标挪到行尾，
    取那个光标的右边界当起点，再空出两个空格的宽度，右边量到视口宽减 8，高度取行高。
    这里只算几何，画在图上的事在 editor.py。
    """
    x = max(0, int(left))
    return {
        "x": x,
        "y": max(0, int(top)),
        "width": max(0, int(viewport_width) - x - ALARM_HINT_RIGHT_INSET),
        "height": max(0, int(block_height)),
    }
