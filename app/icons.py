# -*- coding: utf-8 -*-
"""图标名清单，以及原程序给图标拼路径的那条规则。

对应原文 ``app/resources/icon/icons.py``（1,273 字节、3 个代码对象）。那个文件很短，
读完常量塔（模块、类体、``path`` 三段）只有三件事：

1. 从 qfluentwidgets 借三个名字：``FluentIconBase``、``Theme``、``getIconColor``；
2. ``from app.resources.icon import icon_rc``——那是 865 KB 的自动生成资源模块，
   把 11 张 SVG 注册进 Qt 的资源系统，导入它纯粹为了副作用；
3. 定义 ``AppIcon``：类里 11 个成员，每个成员的值就是文件名主干；再加一个
   ``path(self, theme=Theme.AUTO)``，拼出 ``:/icon/<词>_<值>.svg``。

复刻这边**没有抄那 865 KB 的图**（那是自动生成的二进制资源，抄来也不是自己的东西），
所以这里保留的是「名字 + 路径规则 + 谁在用」这三样，画的部分仍旧用
``mainwindow.py`` 里自绘的 ``glyph_icon`` / ``settings_icon``。写进来的第三个数
``GLYPH_KINDS`` 记着哪几个名字已经接上了自绘形状（第 93 轮接上设置页那三张卡：
显示行号、显示行修改标记、重启）；没接上的等原文用到它的面板搬过来时一个个补。
"""
# ------------------------------------------------------------------ 路径规则
# 原文 path() 里的三个字面常量，顺序照常量塔：':/icon/'、'_'、'.svg'。
# 也就是说一个图标的位置是 :/icon/<暗或亮>_<文件名主干>.svg，例如
# :/icon/dark_diff_compare.svg、:/icon/light_stop.svg。
RESOURCE_PREFIX = ":/icon/"
RESOURCE_SUFFIX = ".svg"
RESOURCE_JOINER = "_"

# 原文 path() 的局部变量叫 theme_name，取值只有这两个词（都在常量塔里）。
DARK_WORD = "dark"
LIGHT_WORD = "light"

# 判暗色的办法：原文把 theme 交给 qfluentwidgets 的 getIconColor()，暗色时它回 'white'，
# 也就是「暗色要用白图标」。'white' 这个字面量在 path() 的常量塔里，所以这句是对的；
# 反过来亮色时它回什么，path() 里没有出现，是它自己内部的事，这里不猜。
DARK_ICON_COLOR = "white"

# 类本身的两句字面量（类名与 docstring）。
CLASS_NAME = "AppIcon"
CLASS_DOC = "应用自定义 Fluent 图标。"

# ------------------------------------------------------------------ 11 个成员
# 顺序照原文类体一行行往下（Enum 的迭代顺序就是定义顺序），成员名与值逐字照抄。
# 第三列「中文意思」是**照英文名推的，原文常量塔里没有中文串**，只是给下面几个
# 面板搬过来时好用；真接界面时以原文为准。
ICON_NAMES = (
    ("DIFF_COMPARE", "diff_compare", "程序对比"),
    ("UNLINK", "unlink", "取消两边的链接"),
    ("SPLIT_RIGHT", "split_right", "向右拆分"),
    ("SPLIT_DOWN", "split_down", "向下拆分"),
    ("REPLACE", "replace", "替换一个"),
    ("REPLACE_ALL", "replace_all", "全部替换"),
    ("CASE_SENSITIVE", "case_sensitive", "区分大小写"),
    ("LINE_NUMBERS", "line_numbers", "显示行号"),
    ("LINE_CHANGE_MARKERS", "line_change_markers", "变更标记"),
    ("RESTART", "restart", "重启"),
    ("STOP", "stop", "停止"),
)

# 成员名与值的两串，测试和菜单查起来方便。
MEMBER_NAMES = tuple(row[0] for row in ICON_NAMES)
MEMBER_VALUES = tuple(row[1] for row in ICON_NAMES)

# ------------------------------------------------------------------ 谁在用（推断）
# 原文里这些图标各自被哪个界面拿去用了。这是**推断**：靠图标名和 MECHANICS §32 里
# 设置页卡片记下的那几个（FIF.PALETTE / FIF.ZOOM_IN / FIF.FONT_SIZE /
# AppIcon.LINE_NUMBERS / AppIcon.RESTART）推的，没有逐个去读那些模块的常量池。
# 复刻里对应文件存在与否也一并注明，方便下一轮接着接。
HOME_IN_ORIGINAL = {
    "DIFF_COMPARE": ("程序版本比较窗口", "progdiffdialog.py", True),
    "UNLINK": ("标签页取消链接", "editortabsmixin.py", True),
    "SPLIT_RIGHT": ("向右拆分编辑器", "editortabsmixin.py", True),
    "SPLIT_DOWN": ("向下拆分编辑器", "editortabsmixin.py", True),
    "REPLACE": ("查找替换条：替换", "editor.py 的 FindBar", True),
    "REPLACE_ALL": ("查找替换条：全部替换", "editor.py 的 FindBar", True),
    "CASE_SENSITIVE": ("查找替换条：区分大小写", "editor.py 的 FindBar", True),
    "LINE_NUMBERS": ("设置页：显示行号卡片", "mainwindow.py 设置页", True),
    "LINE_CHANGE_MARKERS": ("设置页：变更标记卡片", "mainwindow.py 设置页", True),
    "RESTART": ("设置页：重启提示卡片", "mainwindow.py 设置页", True),
    "STOP": ("停止按钮", "agentprocesswidget.py 的停止", True),
}

# 复刻自己的自绘形状名。原文的 11 张 SVG 没抄，所以这里记的是「这个名字现在用哪个
# 形状画」——三个已经接上（设置页那三张卡，形状名见 mainwindow.settings_icon 的注释），
# 其余八个还没画，是**已知缺口**，不是已经做完。
GLYPH_KINDS = {
    "DIFF_COMPARE": None,
    "UNLINK": None,
    "SPLIT_RIGHT": None,
    "SPLIT_DOWN": None,
    "REPLACE": None,
    "REPLACE_ALL": None,
    "CASE_SENSITIVE": None,
    "LINE_NUMBERS": "numbers",
    "LINE_CHANGE_MARKERS": "markers",
    "RESTART": "restart",
    "STOP": None,
}


class AppIcon(object):
    """原文那个 Enum 的 11 个成员，这里只留名字与值。

    原文继承 ``FluentIconBase, Enum``，所以 ``AppIcon.STOP`` 本身是个枚举成员，
    ``.value`` 是 ``"stop"``，``.path()`` 才是文件位置。复刻不结 Qt，成员就是字符串，
    路径靠下面的 ``icon_path()`` 现拼——用起来一样：``AppIcon.STOP`` 拿到 ``"stop"``。
    """


for _member_name, _member_value, _member_note in ICON_NAMES:
    setattr(AppIcon, _member_name, _member_value)
del _member_name, _member_value, _member_note


# ------------------------------------------------------------------ 小函数
def is_member(name):
    """是不是原文那 11 个名字之一（成员名 ``DIFF_COMPARE`` 和值 ``diff_compare`` 都算）。"""
    if not isinstance(name, str):
        return False
    return name in MEMBER_NAMES or name in MEMBER_VALUES


def value_of(name):
    """成员名或值 → 值（``diff_compare``）。不认识就抛 KeyError，不悄悄返回原样。"""
    if name in MEMBER_NAMES:
        return MEMBER_VALUES[MEMBER_NAMES.index(name)]
    if name in MEMBER_VALUES:
        return name
    raise KeyError(name)


def member_of(name):
    """值或成员名 → 成员名（``DIFF_COMPARE``）。"""
    value = value_of(name)
    return MEMBER_NAMES[MEMBER_VALUES.index(value)]


def theme_word(is_dark):
    """暗色 / 亮色 → 原文 path() 里那个词。"""
    return DARK_WORD if is_dark else LIGHT_WORD


def icon_path(name, is_dark=True):
    """原文 ``AppIcon.path(theme)`` 拼出来的那个位置。

    ``icon_path("STOP")`` → ``:/icon/dark_stop.svg``；
    ``icon_path("stop", is_dark=False)`` → ``:/icon/light_stop.svg``。
    """
    return u"%s%s%s%s%s" % (RESOURCE_PREFIX, theme_word(is_dark),
                            RESOURCE_JOINER, value_of(name), RESOURCE_SUFFIX)


def glyph_kind(name):
    """这个名字在复刻里已经画过的形状名；还没画的回 None。"""
    return GLYPH_KINDS.get(member_of(name))


def card_icon_kind(kind):
    """原文传给卡片的是 ``AppIcon.LINE_NUMBERS`` 这种成员，换成自绘形状名。

    认不出来（复刻自己加的那几种形状，或者 None）就原样返回，调用方不用判断。
    """
    if not kind or not is_member(kind):
        return kind
    resolved = glyph_kind(kind)
    return kind if resolved is None else resolved


def unwired():
    """还没接上自绘形状的那些名字（按原文顺序），下一轮照着接。"""
    return tuple(member for member in MEMBER_NAMES if GLYPH_KINDS.get(member) is None)
