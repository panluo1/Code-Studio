"""Side panels: the file tree, the problems list, the monitor and the assistant."""

import os
import re
import time

import monitoritems
import asbnmodels
import monitorparts     # 原文 ui/components/monitor_parts/__init__.py：空包标记，0 个名字
import monitortoken

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIntValidator
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame,
                             QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
                             QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                             QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
                             QTableWidget, QTableWidgetItem, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

import fileutils
import lsfile
import navigation
import theme
from qfluentwidgets import FluentIcon as FIF, TreeItemDelegate, TreeWidget

MONITOR_TYPE_INFO = [        # app/core/monitor_variables.py, MONITOR_ITEM_TYPES
    ("数值寄存器", "数值寄存器"),
    ("位置寄存器", "位置寄存器"),
    ("字符串寄存器", "字符串寄存器"),
    ("DIN", "数字输入信号"),
    ("DOUT", "数字输出信号"),
    ("GIN", "组输入信号"),
    ("GOUT", "组输出信号"),
    ("UI", "外部专用输入信号"),
    ("UO", "外部专用输出信号"),
    ("FLG", "标志"),
    ("RI", "机器人输入信号"),
    ("RO", "机器人输出信号"),
    ("变量监控", "变量"),
]
MONITOR_TYPES = [item[0] for item in MONITOR_TYPE_INFO]
MONITOR_INTERVAL_MS = 1000   # monitor_controller.py: on_auto_changed default
MONITOR_PR_DEFAULT = 10      # monitor_controller.py: _update_pr_capacity
MONITOR_PR_RE = re.compile(r"(?:PR\[([0-9]+)\]|([0-9]+))")
MONITOR_FAST_MS, MONITOR_SLOW_MS = 500, 2000   # _update_status_ui thresholds
MONITOR_STATUS = {                              # _update_status_ui texts
    "running": "状态: 自动采集中",
    "readable": "状态: 可读取",
    "stopped": "状态: 自动采集已停止",
    "editing": "状态: 编辑中，自动采集暂停",
    "done": "状态: 成功",
    "failed": "状态: 失败",
}
MONITOR_DURATION_COLOURS = {"fast": "#008000", "mid": "#FFA500", "slow": "#FF0000"}


def pr_capacity(text):
    """PR capacity out of a robot reply, as _update_pr_capacity reads it."""
    match = MONITOR_PR_RE.search(text or "")
    if not match:
        return MONITOR_PR_DEFAULT
    value = match.group(1) or match.group(2)
    try:
        return int(value)
    except (TypeError, ValueError):
        return MONITOR_PR_DEFAULT


def duration_colour(ms):
    if ms < MONITOR_FAST_MS:
        return MONITOR_DURATION_COLOURS["fast"]
    if ms < MONITOR_SLOW_MS:
        return MONITOR_DURATION_COLOURS["mid"]
    return MONITOR_DURATION_COLOURS["slow"]


def _header_button(text, tooltip):
    button = QPushButton(text)
    button.setObjectName("IconButton")
    button.setToolTip(tooltip)
    button.setFixedSize(22, 22)
    return button


class PanelHeader(QFrame):
    """The little title bar every docked panel has."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setFixedHeight(30)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 6, 0)
        row.setSpacing(6)
        self.title = QLabel(title)
        self.title.setObjectName("PanelHeader")
        self.title.setStyleSheet("font-weight: 600;")
        row.addWidget(self.title)
        self.row = row
        row.addStretch(1)


# ------------------------------------------------------------------- explorer
# ------------------------------------------------------- 资源管理器右键菜单
# 第 59 轮：照原文 app/ui/components/file_explorer_context_menu.py 的
# FileExplorerContextMenuMixin.onShowContextMenu（第 14 行）抄下来的 14 条文字。
# 原文那份菜单只在这一处搭，没有别的入口（这个模块只有这一个方法，另带 4 个 lambda：
# 第 25 行 removeLocalDirectory、第 41 行 onShowInExplorer、第 45 与第 76 行两处
# programCallersRequested.emit）。
EXPLORER_MENU_REMOVE_ROOT = "移除项目"
EXPLORER_MENU_DISCONNECT = "断开连接"
EXPLORER_MENU_SHOW_IN_EXPLORER = "在资源管理器中显示"
EXPLORER_MENU_FIND_CALLERS = "查找调用位置"
EXPLORER_MENU_UPLOAD = "上传"
EXPLORER_MENU_SAVE = "保存"
EXPLORER_MENU_REFRESH = "刷新"
EXPLORER_MENU_HISTORY = "查看历史备份"
EXPLORER_MENU_NEW_FILE = "新建文件"
EXPLORER_MENU_COPY = "复制"
EXPLORER_MENU_PASTE = "粘贴"
EXPLORER_MENU_RENAME = "重命名"
EXPLORER_MENU_DELETE = "删除"
EXPLORER_MENU_PROPERTIES = "属性"
# 排列顺序（推断）：原文的字符串常量是按源码里第一次出现的次序排的，
# 上面这一串就是那个次序；第 45 行的「查找调用位置」在面板动作之前、
# 第 76 行的那个在面板动作之后，所以中间隔着 _addPaneActions 那一块。
EXPLORER_MENU_ORDER = (
    EXPLORER_MENU_REMOVE_ROOT, EXPLORER_MENU_DISCONNECT,
    EXPLORER_MENU_SHOW_IN_EXPLORER, EXPLORER_MENU_FIND_CALLERS,
    EXPLORER_MENU_UPLOAD, EXPLORER_MENU_SAVE, EXPLORER_MENU_REFRESH,
    EXPLORER_MENU_HISTORY, EXPLORER_MENU_NEW_FILE,
    EXPLORER_MENU_COPY, EXPLORER_MENU_PASTE, EXPLORER_MENU_RENAME,
    EXPLORER_MENU_DELETE, EXPLORER_MENU_PROPERTIES)
# 分隔线的位置（estimated）：原文 addSeparator 被调过至少一次（在 _addPaneActions 之前），
# 其余几条之间到底有没有线，字节码没解出来，复刻按「面板动作前一刀、复制组前一刀」摆。
EXPLORER_MENU_SEPARATORS = 2
EXPLORER_MENU_UNWIRED_TIP = "复刻暂未接上"      # 只给灰掉的那几条做提示

# ───────────────────────────────────────────────────── 第 60 轮
# 原文 app/ui/rename_dialog.py 那张「重命名程序」表单（模块里 12 个 code object）：
# 标题「重命名程序」，两个字段「原程序名:」「新程序名:」，占位「请输入新名称 (字母开头)」，
# 名字规则 [a-zA-Z_][a-zA-Z0-9_]*，两句报错「新名称不能与原名称相同」「文件名已存在」，
# 按钮「重命名」「取消」，进度标题「正在重命名…」。
# 原文那三步（步骤 1: 读取源程序并检查重名 / 步骤 2: 上传并校验新程序 /
# 步骤 3: 删除源程序）是把程序在机器人上改名（RenameWorker 走 FTP），
# 复刻没有设备，只改磁盘上的文件，所以只照拄字段、规则与报错这一半。
EXPLORER_RENAME_TITLE = "重命名程序"
EXPLORER_RENAME_OLD_LABEL = "原程序名:"
EXPLORER_RENAME_NEW_LABEL = "新程序名:"
EXPLORER_RENAME_PLACEHOLDER = "请输入新名称 (字母开头)"
EXPLORER_RENAME_OK = "重命名"
EXPLORER_RENAME_CANCEL = "取消"
EXPLORER_RENAME_BUSY = "正在重命名…"
EXPLORER_RENAME_SAME = "新名称不能与原名称相同"
EXPLORER_RENAME_EXISTS = "文件名已存在"
# 原文的规则只允许字母、数字、下划线；不合规矩时说什么，字节码没解出来，这句是 estimated。
EXPLORER_RENAME_BAD = "名称只能包含字母、数字和下划线，且以字母或下划线开头"
EXPLORER_RENAME_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*$")
# 原文 app/ui/rename_dialog.py 那张表单上写的三步（第 75 轮照抄，机器人在上改名时按步报）。
RENAME_STEP_TEXTS = (
    "步骤 1: 读取源程序并检查重名",
    "步骤 2: 上传并校验新程序",
    "步骤 3: 删除源程序",
)

# 原文 mainwindow_file_action.py 的 onHistoryBackupRequested（第 445 行）里那几句：
# 「暂无历史备份」「程序 」「 暂无上传历史。执行上传前会自动生成历史备份。」
# 「已找到 」「 的历史目录，但没有可用的备份版本。」「已打开历史备份目录: 」
# 「无法打开历史备份目录：」。原文的备份是每台设备一个 history 目录，复刻没有设备，
# 备份就放在自己的备份文件夹里——删除程序时把文件搬进去，所以下面几句说的是
# 本地备份，胡词仍是原文那几句的骨架。
EXPLORER_HISTORY_TITLE = "历史备份"
EXPLORER_HISTORY_EMPTY_TITLE = "暂无历史备份"
EXPLORER_HISTORY_EMPTY_TEXT = "程序 %s 还没有备份版本。\n删除程序时，文件会先放进备份文件夹。"
EXPLORER_HISTORY_NONE_VERSIONS = "已找到 %s 的备份目录，但没有可用的备份版本。"
EXPLORER_HISTORY_FOLDER = "备份目录：%s"
EXPLORER_HISTORY_OPEN = "打开备份目录"
EXPLORER_HISTORY_CLOSE = "关闭"
EXPLORER_HISTORY_OPEN_FAILED = "无法打开备份目录：%s"

# 删除这一条在复刻里是「搬进备份文件夹」，不是抹掉字节（本工程不写 os.remove）。
EXPLORER_DELETE_TITLE = "删除程序"
EXPLORER_DELETE_ASK = ("要把 %s 从这个文件夹里移走吗？\n"
                       "文件不会消失，会先放进备份文件夹，"
                       "随时能在「查看历史备份」里拿回来。")
EXPLORER_DELETE_OK = "删除"
EXPLORER_DELETE_CANCEL = "取消"
EXPLORER_DELETE_FAILED = "移不进备份文件夹：%s"

# 备份放在配置目录下面这一层（跟 config.json 同一个家），一台机器一份。
EXPLORER_BACKUP_FOLDER = "backups"


def explorer_backup_root():
    """复刻自己的备份文件夹：<config.json 所在目录>/backups（只往里放，从不删）。"""
    import config
    return os.path.join(config.config_dir(), EXPLORER_BACKUP_FOLDER)


def explorer_backup_folder(name):
    """某个程序自己的备份夹：<backups>/<程序名>/"""
    stem = os.path.splitext(os.path.basename(str(name or "")))[0] or "program"
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem)
    return os.path.join(explorer_backup_root(), safe)


def explorer_backup_versions(name):
    """备份夹里有哪些版本，新的在前：name / path / size / mtime / stamp。"""
    folder = explorer_backup_folder(name)
    rows = []
    if not os.path.isdir(folder):
        return rows
    try:
        entries = os.listdir(folder)
    except OSError:
        return rows
    for entry in entries:
        path = os.path.join(folder, entry)
        if not os.path.isfile(path):
            continue
        try:
            size = os.path.getsize(path)
            moment = os.path.getmtime(path)
        except OSError:
            continue
        rows.append({"name": entry, "path": path, "size": size, "mtime": moment,
                     "stamp": time.strftime("%Y-%m-%d %H:%M:%S",
                                            time.localtime(moment))})
    rows.sort(key=lambda row: row["mtime"], reverse=True)
    return rows


def explorer_rename_problem(old_name, new_name, folder):
    """新名字行不行：不合规则 / 跟原名一样 / 同目录重名。没问题给空串。"""
    new = str(new_name or "").strip()
    if not new or not EXPLORER_RENAME_RE.match(new):
        return EXPLORER_RENAME_BAD
    old_stem = os.path.splitext(os.path.basename(str(old_name or "")))[0]
    if new.casefold() == old_stem.casefold():
        return EXPLORER_RENAME_SAME
    suffix = os.path.splitext(str(old_name or ""))[1] or ".ls"
    wanted = (new + suffix).casefold()
    try:
        entries = os.listdir(folder) if folder else []
    except OSError:
        entries = []
    for entry in entries:
        if entry.casefold() == wanted:
            return EXPLORER_RENAME_EXISTS
    return u""


def explorer_move_to_backup(path):
    """把文件搬进它自己的备份夹（shutil.move，不是删），返回备份里的路径。"""
    import shutil
    folder = explorer_backup_folder(os.path.basename(path))
    if not os.path.isdir(folder):
        os.makedirs(folder)
    stem, suffix = os.path.splitext(os.path.basename(path))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = os.path.join(folder, "%s %s%s" % (stem, stamp, suffix))
    number = 1
    while os.path.exists(target):
        target = os.path.join(folder, "%s %s-%d%s" % (stem, stamp, number, suffix))
        number += 1
    shutil.move(path, target)
    return target


class RenameDialog(QDialog):
    """原文 rename_dialog.py 那张表单的本地版：字段、规则、两句报错都照原文。"""

    def __init__(self, old_name, folder, parent=None):
        super(RenameDialog, self).__init__(parent)
        self.folder = folder
        self.setWindowTitle(EXPLORER_RENAME_TITLE)
        self.setMinimumWidth(360)                  # estimated：原文那张框没写宽度
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)  # estimated
        layout.setSpacing(15)                      # 与新建程序框同一套
        self.old_value = QLabel(str(old_name))
        self.new_edit = QLineEdit()
        self.new_edit.setPlaceholderText(EXPLORER_RENAME_PLACEHOLDER)
        self.new_edit.setMinimumWidth(320)         # estimated
        self.problem = QLabel(u"")
        self.problem.setObjectName("Dim")
        self.problem.hide()
        self.ok_button = QPushButton(EXPLORER_RENAME_OK)
        self.cancel_button = QPushButton(EXPLORER_RENAME_CANCEL)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.ok_button)
        buttons.addWidget(self.cancel_button)
        layout.addWidget(QLabel(EXPLORER_RENAME_OLD_LABEL))
        layout.addWidget(self.old_value)
        layout.addWidget(QLabel(EXPLORER_RENAME_NEW_LABEL))
        layout.addWidget(self.new_edit)
        layout.addWidget(self.problem)
        layout.addLayout(buttons)
        self.ok_button.clicked.connect(self._try_accept)
        self.cancel_button.clicked.connect(self.reject)

    def new_name(self):
        return self.new_edit.text().strip()

    def _try_accept(self):
        problem = explorer_rename_problem(self.old_value.text(), self.new_name(),
                                          self.folder)
        if problem:
            self.problem.setText(problem)
            self.problem.show()
            return
        self.accept()


# 资源树字号。qfluentwidgets 的树默认画 13 像素，这边看着偏小。
EXPLORER_TREE_FONT_PX = 16


class ExplorerTreeDelegate(TreeItemDelegate):
    """选中样式仍走原文那套浅底和左边竖线，字号换成上面这个。"""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        font = option.font
        font.setPixelSize(EXPLORER_TREE_FONT_PX)
        option.font = font


def remote_tree_label(name):
    """原文 addFile 先把 FTP 文件名转成大写，树上显示的就是带 .LS 的那一个。"""
    leaf = str(name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not leaf:
        return ""
    upper = leaf.upper()
    if not upper.endswith(".LS"):
        upper = upper + ".LS"
    return upper


def remote_root_title(device):
    """原文 initRemoteTree：有名字是 ``Remote: 名字 (IP)``，没有名字就只写 IP。"""
    if device is None:
        return "机器人（未连接）"
    name = str(getattr(device, "name", "") or "").strip()
    ip = str(getattr(device, "ip", "") or "").strip()
    if name:
        return "Remote: %s (%s)" % (name, ip)
    return "Remote: %s" % ip


def shipped_system_rules():
    """系统文件名单。先按原文从当前目录的 config/system_rules.json 读，没有再读程序旁边那份。"""
    rules = fileutils.FileUtils.load_system_rules()
    if rules.get(fileutils.EXACT_FILENAMES) or rules.get(fileutils.FILENAME_KEYWORDS):
        return rules
    beside = os.path.join(os.path.dirname(os.path.abspath(fileutils.__file__)),
                          fileutils.RULES_DIR, fileutils.RULES_NAME)
    return fileutils.FileUtils.load_system_rules(beside)


def fluent_icon(member):
    """qfluentwidgets 的线框图标。原文根用 ROBOT，分组用 FOLDER，程序用 CODE，系统文件用 SETTING。"""
    icon = getattr(FIF, member, None)
    if icon is None or not hasattr(icon, "icon"):
        return None
    return icon.icon()


class ExplorerPanel(QFrame):
    program_activated = pyqtSignal(object)
    # 复刻新增：搜索面板里点中一条命中，先开程序再跳行（原文 search_panel.py 双击即跳）
    search_line_requested = pyqtSignal(int)
    open_folder_requested = pyqtSignal()
    # file_explorer.py's empty state has a 连接机器人 button next to 打开文件夹
    device_requested = pyqtSignal()
    new_program_requested = pyqtSignal()
    remote_program_requested = pyqtSignal(str)          # a program in the 机器人 tree
    # file_explorer.py:777 / :787 的两个面板动作信号（第 56 轮）。原文「在拆分面板中打开」
    # 发的也是 moveFileToOtherPaneRequested 那一条，所以这里也只开一条路。
    split_file_requested = pyqtSignal(str, str, str, str)   # 文件名, 类型, 完整路径, 方向
    move_file_to_other_pane_requested = pyqtSignal(str, str, str)
    # # 复刻新增（第 59 轮）：原文资源管理器菜单里那几条真动作落到主窗的地方。
    # 「查找调用位置」在原文里是 programCallersRequested.emit（第 45 行与第 76 行两处），
    # 与标签右键那条是同一个信号，所以主窗那边也走同一个查询。
    program_callers_requested = pyqtSignal(str, str)        # 文件名, 完整路径
    file_action_requested = pyqtSignal(str, str, str)       # 动作名, 文件名, 完整路径
    disconnect_requested = pyqtSignal()
    refresh_requested = pyqtSignal()
    local_root_removed = pyqtSignal()
    # # 复刻新增（第 60 轮）：重命名与删除。原文这两条要设备（RenameWorker 走 FTP），
    # 复刻没有设备，落在磁盘上的那一份上。
    rename_requested = pyqtSignal(str, str, str)    # 旧文件名, 旧完整路径, 新名字（不带扩展名）
    file_removed = pyqtSignal(str, str, str)        # 文件名, 旧路径, 备份里的新路径
    # 复刻新增（第 65 轮）：原文 mainwindow_file_action.py:421 onPropertiesRequested
    # 把文件属性交给 qfluentwidgets 的 InfoBar 弹一条，所以这里也只发信号。
    properties_requested = pyqtSignal(str, str)     # 文件名, 完整路径

    def __init__(self, documents_getter, parent=None):
        super().__init__(parent)
        self.documents_getter = documents_getter
        self._documents = {}
        self.device = None
        self.folder = None
        self.remote_names = []
        # file_explorer.py:414 updatePcPrograms 把控制器的 KAREL 名单放在自己的树节点里；
        # 复刻另存一份，重填那个节点就不用重搭整棵树。
        self.pc_programs = []
        self.file_comments = {}
        # 主窗塞进来的「这个 route_key 现在能不能拆 / 挪」查询（第 56 轮，
        # 原文 _paneActionsForItem 直接问 editorManager，复刻改由主窗回答）
        self.pane_state_getter = None
        # 原文 _clipboard_has_content() 记着的那一份（第 59 轮）：复制过的资源项
        self._clipboard = None
        # 第 60 轮：两个可替换的弹框（自测时换成假框，不弹真窗）
        self.rename_asker = None      # (旧名, 目录) -> 新名 或 None
        self.delete_confirmer = None  # (文件名) -> True/False
        self.setMinimumWidth(180)

        # file_explorer.py: the caption is '  资源管理器' — two leading spaces, the bar
        # itself fixed at 30 px, and the words styled 'color: #666; font-weight: bold;'.
        # That whole module carries no tool button and no setToolTip at all (0 of each),
        # so the title row here holds the caption and nothing else.
        header = PanelHeader("  资源管理器")
        header.title.setStyleSheet("color: #666; font-weight: bold;")
        self.header = header

        # file_explorer.py: a 'ProgressBar' sits right under the caption and starts
        # hidden; only a load turns it on.
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        # file_explorer.py: 'topButtonsWidget' — the two rows of words and buttons that
        # the empty state shows under the caption (see _build_top_buttons).
        self.top_buttons = self._build_top_buttons()
        self.top_buttons.setVisible(False)

        self.pages = QStackedWidget()
        # 原文 file_explorer 用的是 qfluentwidgets.TreeWidget：选中是一层很浅的圆角，
        # 行首一条主题色竖线，字超出列宽就收成省略号。全窗样式表的蓝色选中会盖掉它。
        self.tree = TreeWidget()
        self.tree.setObjectName("ExplorerTree")
        self.tree.setHeaderHidden(True)
        self.tree.setBorderVisible(False)
        self.tree.setTextElideMode(Qt.ElideRight)
        self.tree.header().setStretchLastSection(True)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.setAnimated(True)
        self.tree.setItemDelegate(ExplorerTreeDelegate(self.tree))
        tree_font = self.tree.font()
        tree_font.setPixelSize(EXPLORER_TREE_FONT_PX)
        self.tree.setFont(tree_font)
        self.tree.setStyleSheet(
            "QTreeWidget#ExplorerTree { background: transparent; border: none; }"
            "QTreeWidget#ExplorerTree::item:hover,"
            "QTreeWidget#ExplorerTree::item:selected { background: transparent; }")
        self.tree.itemDoubleClicked.connect(self._on_activated)
        self.tree.itemClicked.connect(self._on_activated)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)

        self.search_page = self._build_search()
        self.empty_page = self._build_empty()

        self.pages.addWidget(self.tree)
        self.pages.addWidget(self.search_page)
        self.pages.addWidget(self.empty_page)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addWidget(self.progress)
        layout.addWidget(self.top_buttons)
        layout.addWidget(self.pages, 1)

        self.reload()

    def _build_search(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("全局搜索（Enter 搜索）")
        self.search_edit.returnPressed.connect(self.run_search)
        self.search_result = QTreeWidget()
        self.search_result.setHeaderHidden(True)
        self.search_result.itemDoubleClicked.connect(self._on_search_result)
        close_row = QHBoxLayout()
        back = QPushButton("返回资源管理器")
        back.setObjectName("Ghost")
        back.clicked.connect(lambda: self.pages.setCurrentWidget(self.tree))
        close_row.addWidget(back)
        close_row.addStretch(1)
        layout.addWidget(self.search_edit)
        layout.addWidget(self.search_result, 1)
        layout.addLayout(close_row)
        return page

    def _build_empty(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addStretch(1)
        label = QLabel("你看我干嘛O.o，我两眼空空哇！\n\n请打开本地文件夹\n或连接机器人")
        # file_explorer.py: the big line is #606060, 14 px, bold; the small ones 13 px
        label.setStyleSheet("color: #606060; font-family: 'Segoe UI', "
                            "'Microsoft YaHei'; font-size: 14px; font-weight: bold;")
        label.setAlignment(Qt.AlignCenter)
        label.setObjectName("Dim")
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addStretch(2)
        return page

    def _build_top_buttons(self):
        """file_explorer.py's topButtonsWidget: two rows of words and buttons.

        The original builds it out of two horizontal layouts (the locals hLayout1 and
        hLayout2), top-aligned, and hides the whole widget while a program list is on
        screen.  Numbers it carries: margins 15 / 10, spacing 4, and the accent
        button fixed at 140 px wide; the lead-in line's own style adds margin-top 10px.
        """
        widget = QWidget()
        column = QVBoxLayout(widget)
        column.setContentsMargins(15, 10, 15, 10)
        column.setSpacing(4)
        column.setAlignment(Qt.AlignTop)

        self.hint_idle = QLabel("尚未连接机器人")
        self.hint_idle.setStyleSheet("color: #606060; font-family: 'Segoe UI', "
                                     "'Microsoft YaHei'; font-size: 13px;")
        self.btn_connect = QPushButton("连接机器人")
        self.btn_connect.setObjectName("Primary")
        self.btn_connect.setFixedWidth(140)
        self.btn_connect.clicked.connect(self.device_requested.emit)
        first = QHBoxLayout()
        first.addWidget(self.hint_idle)
        first.addWidget(self.btn_connect)
        first.addStretch(1)
        column.addLayout(first)

        self.hint_or = QLabel("或打开本地文件夹")
        self.hint_or.setStyleSheet("color: #606060; font-family: 'Segoe UI', "
                                   "'Microsoft YaHei'; font-size: 13px; margin-top: 10px;")
        self.btn_open_folder = QPushButton("打开文件夹")
        self.btn_open_folder.setObjectName("Ghost")
        self.btn_open_folder.clicked.connect(self.open_folder_requested.emit)
        second = QHBoxLayout()
        second.addWidget(self.hint_or)
        second.addWidget(self.btn_open_folder)
        second.addStretch(1)
        column.addLayout(second)
        return widget

    # -- content ----------------------------------------------------------
    def _snapshot_expanded(self):
        """记下当前哪些节点是展开的（按「标题链」认，树重建后按同样的链还原）。

        第 201 轮：打开一个程序后主窗口会 refresh_explorer()，这里 set_documents
        把整棵树 clear() 重来，展开状态全丢——表现就是「一选程序，列表自己折叠」。
        """
        snapshot = {}

        def walk(node, path):
            key = path + (node.text(0),)
            snapshot[key] = node.isExpanded()
            for index in range(node.childCount()):
                walk(node.child(index), key)

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index), ())
        return snapshot

    def _restore_expanded(self, snapshot):
        """按 _snapshot_expanded 记下的展开状态还原；没记录过的节点保留自己的默认值。"""
        if not snapshot:
            return

        def walk(node, path):
            key = path + (node.text(0),)
            if key in snapshot:
                node.setExpanded(snapshot[key])
            for index in range(node.childCount()):
                walk(node.child(index), key)

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index), ())

    def set_documents(self, documents, folder=None, folder_files=None):
        self._documents = {document.name: document for document in documents}
        self.folder = folder
        expanded = self._snapshot_expanded()
        self.tree.clear()
        # 第 199 轮：原来这里建了一棵「示例程序 → Programs → MAIN.ls / PICK.ls /
        # PLACE.ls + System」的假树，原文启动时树是空的，一个节点都没有。
        # （示例文档本身也不再打开，见 MainWindow.__init__。）

        if folder:
            local_root = QTreeWidgetItem(["本地：%s" % os.path.basename(folder.rstrip("\\/")) or folder])
            local_programs = QTreeWidgetItem(["Programs"])
            for path in folder_files or []:
                leaf = QTreeWidgetItem([os.path.basename(path)])
                leaf.setData(0, Qt.UserRole, ("path", path))
                leaf.setToolTip(0, path)
                local_programs.addChild(leaf)
            local_root.addChild(local_programs)
            local_root.setData(0, Qt.UserRole, ("local_root", folder))
            self.tree.addTopLevelItem(local_root)
            local_root.setExpanded(True)

        # 机器人 tree: filled from the controller over FTP once 设备连接 succeeded
        robot_node = self._robot_root()
        self.tree.addTopLevelItem(robot_node)
        self._sync_empty_page()
        if folder:
            local_root.setExpanded(True)
        self._restore_expanded(expanded)
        # 没有历史记录的新机器人根（刚连上 / 首次建树）：照原文展开根和 Programs。
        # 注意 setExpanded 必须在节点**已加入树**之后调，_robot_root 里那两句是失效的。
        if (robot_node.text(0),) not in expanded:
            robot_node.setExpanded(True)
            if robot_node.childCount():
                robot_node.child(0).setExpanded(True)
        if self.file_comments:
            self.updateFileComments(dict(self.file_comments))

    def is_empty(self):
        """True when there is nothing to list: no program, no folder, no robot.

        file_explorer.py swaps its tree for the empty page on exactly this state.
        """
        return not self._documents and self.folder is None and self.device is None

    def _sync_empty_page(self):
        # file_explorer.py toggles the caption rows along with the empty page: the top
        # buttons are only there while there is nothing to list.
        self.top_buttons.setVisible(self.is_empty())
        self.pages.setCurrentWidget(self.empty_page if self.is_empty() else self.tree)

    def set_device(self, device, names):
        """The controller this explorer shows, and the program names read from it."""
        self.device = device
        self.remote_names = list(names or [])
        self._sync_empty_page()

    def set_pc_programs(self, programs):
        """# 复刻新增 — file_explorer.py:414 updatePcPrograms，远程 PC Programs 只展示。

        原文那几行：root_remote_pc.takeChildren() 先清空，逐条 str(program).strip()
        后按 casefold 去重（seen.add(key)），addTreeItem 加 FIF.CODE 图标，
        末尾 sortChildren(Qt.AscendingOrder)，有内容才 setExpanded。复刻没有图标
        资源，省掉图标那一项；排序照原文按名字升序。返回留下来的条数。
        """
        seen = set()
        kept = []
        for program in programs or []:
            name = str(program or "").strip()
            key = name.casefold()
            if not key or key in seen:
                continue
            seen.add(key)
            kept.append(name)
        kept.sort(key=str.casefold)
        self.pc_programs = kept
        self._refill_pc_node()
        return len(kept)

    def _fill_pc_node(self, node):
        """# 复刻新增 — 往 PC Programs 里填：远程 KAREL 名单在前，本地已打开在后。

        原文那个节点只放远程 KAREL 程序（p.cached_programs 另在编辑器里）；复刻把
        本地已打开、有路径的程序也留在同一节点，保持连接前的观感不变。
        """
        faint = QColor(theme.palette(True)["text_faint"])
        code_icon = fluent_icon("CODE")
        for name in self.pc_programs:
            shown = str(name or "").strip().upper()
            leaf = QTreeWidgetItem([shown or name])
            if code_icon is not None:
                leaf.setIcon(0, code_icon)
            leaf.setData(0, Qt.UserRole, ("pc_program", name))
            leaf.setToolTip(0, "KAREL 程序 %s（远程，仅展示）" % name)
            node.addChild(leaf)
        for document in self._documents.values():
            if document.path:
                leaf = QTreeWidgetItem([document.name])
                leaf.setData(0, Qt.UserRole, ("path", document.path))
                node.addChild(leaf)
        if node.childCount():
            node.setForeground(0, self.tree.palette().text())
        else:
            node.setForeground(0, faint)
        node.setExpanded(bool(node.childCount()))

    def _robot_item(self):
        """# 复刻新增 — 树上那个「机器人：…」根，重填 PC 节点时用。"""
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            text = item.text(0)
            if text.startswith("Remote:") or text.startswith("机器人"):
                return item
        return None

    def _refill_pc_node(self):
        """# 复刻新增 — 只重填 PC Programs 节点，树的其它部分一动不动。"""
        robot = self._robot_item()
        if robot is None:
            return False
        for index in range(robot.childCount()):
            node = robot.child(index)
            if node.text(0) == "PC Programs":
                node.takeChildren()
                self._fill_pc_node(node)
                return True
        return False

    def _remote_programs_node(self):
        """# 复刻新增 — 机器人根下面那个 Programs 节点（原文 root_remote_prog）。"""
        robot = self._robot_item()
        if robot is None:
            return None
        for index in range(robot.childCount()):
            node = robot.child(index)
            if node.text(0) == "Programs":
                return node
        return None

    def updateFileComments(self, comments):
        """# 复刻新增 — file_explorer.py:442 updateFileComments，逐条照原文。

        原文那几行（xdis 反汇编第 442–456 行）：`if not self.root_remote_prog: return`；
        逐个 `child = self.root_remote_prog.child(i)`，`filename = child.data(0, Qt.UserRole)`，
        取不到就跳过；`if filename.upper() not in comments: continue`；
        `comment = comments[filename.upper()].strip()`，空的跳过；
        `child.setText(0, f"{filename}  [{comment}]")`，然后
        `child.setData(0, Qt.UserRole, comment)`；末尾 `logger.debug(f"已更新 {len(comments)} 条程序注释")`
        ——注意打的是**收到的条数**，不是真的贴上去的行数，这里照抄。

        一处故意不照抄：原文把 UserRole 覆写成注释本身，复刻这份 UserRole 里放的是
        ("remote", 名字) 这个标记，覆写掉双击就下不了程序，所以注释存进 Qt.UserRole + 3。
        返回真的贴上去的行数，日志由调用方按原文的条数打。
        """
        comments = comments or {}
        self.file_comments = {str(key).upper(): value for key, value in comments.items()}
        node = self._remote_programs_node()
        if node is None:
            return 0
        updated = 0
        for index in range(node.childCount()):
            child = node.child(index)
            data = child.data(0, Qt.UserRole)
            if not (isinstance(data, tuple) and data and data[0] == "remote"):
                continue
            filename = str(data[1] or "")
            if not filename or filename.upper() not in comments:
                continue
            comment = str(comments[filename.upper()] or "").strip()
            if not comment:
                continue
            child.setText(0, "%s  [%s]" % (filename, comment))
            child.setData(0, Qt.UserRole + 3, comment)
            updated += 1
        return updated

    def _robot_root(self):
        """The 机器人 root: Programs / System / PC Programs, filled when connected."""
        faint = QColor(theme.palette(True)["text_faint"])
        dim = QColor(theme.palette(True)["text_dim"])
        title = remote_root_title(self.device)
        robot = QTreeWidgetItem([title])
        robot.setData(0, Qt.UserRole, ("remote_root", ""))
        robot_icon = fluent_icon("ROBOT")
        if robot_icon is not None:
            robot.setIcon(0, robot_icon)
        if self.device is None:
            robot.setForeground(0, dim)

        folder_icon = fluent_icon("FOLDER")
        code_icon = fluent_icon("CODE")
        gear_icon = fluent_icon("SETTING")
        programs = QTreeWidgetItem(["Programs"])
        system = QTreeWidgetItem(["System"])
        if folder_icon is not None:
            programs.setIcon(0, folder_icon)
            system.setIcon(0, folder_icon)
        if self.device is None:
            programs.setForeground(0, faint)
            system.setForeground(0, faint)
        elif self.remote_names:
            labels = []
            seen = set()
            for name in self.remote_names:
                label = remote_tree_label(name)
                key = label.casefold()
                if not key or key in seen:
                    continue
                seen.add(key)
                labels.append(label)
            labels.sort()
            rules = shipped_system_rules()
            for label in labels:
                is_system = fileutils.FileUtils.is_system_file(
                    label, content=None, rules=rules)
                parent = system if is_system else programs
                leaf = QTreeWidgetItem([label])
                icon = gear_icon if is_system else code_icon
                if icon is not None:
                    leaf.setIcon(0, icon)
                leaf.setData(0, Qt.UserRole, ("remote", label))
                leaf.setToolTip(0, "%s:%d  %s（双击下载）"
                                % (self.device.ip, self.device.port, label))
                parent.addChild(leaf)
            programs.setExpanded(programs.childCount() > 0)
            system.setExpanded(False)
        else:
            empty = QTreeWidgetItem(["（机器人上没有程序）"])
            empty.setForeground(0, faint)
            programs.addChild(empty)
        robot.addChild(programs)
        robot.addChild(system)

        pc = QTreeWidgetItem(["PC Programs"])
        if folder_icon is not None:
            pc.setIcon(0, folder_icon)
        self._fill_pc_node(pc)
        robot.addChild(pc)
        robot.setExpanded(True)
        return robot

    def _on_activated(self, item, _column=0):
        data = item.data(0, Qt.UserRole)
        if isinstance(data, str) and data in self._documents:
            self.program_activated.emit(self._documents[data])
        elif isinstance(data, tuple) and data[0] == "remote":
            self.remote_program_requested.emit(data[1])
        elif isinstance(data, tuple) and data[0] == "path":
            path = data[1]
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
            except OSError as error:
                return
            document = lsfile.Document(os.path.basename(path), text,
                                       group="本地：%s" % os.path.dirname(path),
                                       path=path)
            self._documents[document.name] = document
            self.program_activated.emit(document)

    # -- 面板动作（# 复刻新增，第 56 轮）--------------------------------------
    def _pane_target(self, item):
        """资源项 → (文件名, 类型, 完整路径)；认不出给 None（原文 _routeKeyForExplorerFile 的入参）。"""
        data = item.data(0, Qt.UserRole)
        if isinstance(data, str) and data in self._documents:
            document = self._documents[data]
            name = str(getattr(document, "name", "") or data)
            path = str(getattr(document, "path", "") or "")
            return (name, "local", path or name)
        if isinstance(data, tuple) and data and data[0] == "remote":
            return (str(data[1]), "remote", str(data[1]))
        if isinstance(data, tuple) and data and data[0] == "path":
            path = str(data[1])
            return (os.path.basename(path), "local", path)
        return None

    def _pane_actions_for_item(self, item):
        """这一项现在能点哪几个面板动作（原文 _paneActionsForItem，第 568 行）。"""
        target = self._pane_target(item)
        if target is None:
            return []
        route_key = navigation.explorer_route_key(target[0], target[1], target[2])
        state = {}
        if callable(self.pane_state_getter):
            state = self.pane_state_getter(route_key) or {}
        actions = []
        for action in navigation.EXPLORER_PANE_ACTIONS:
            if navigation.pane_action_enabled(
                    action,
                    has_split=state.get("has_split", False),
                    other_pane=state.get("other_pane", False),
                    can_split=state.get("can_split", False),
                    can_move=state.get("can_move", False)):
                actions.append(action)
        return actions

    def open_path(self, path):
        """按完整路径打开本地文件（双击和面板动作都走这里）。"""
        path = str(path or "")
        if not path:
            return False
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            return False
        document = lsfile.Document(os.path.basename(path), text,
                                   group="本地：%s" % os.path.dirname(path),
                                   path=path)
        self._documents[document.name] = document
        self.program_activated.emit(document)
        return True

    def open_target(self, filename, file_type, full_path):
        """按 (文件名, 类型, 完整路径) 打开一个资源项（原文 onFileClicked 的入参）。"""
        # 已经开着的程序：直接交回那篇文档，别再从磁盘读一遍（照 _on_activated 那条路）
        if str(filename or "") in self._documents:
            self.program_activated.emit(self._documents[str(filename)])
            return True
        if str(file_type or "") == "remote":
            self.remote_program_requested.emit(str(filename or full_path))
            return True
        return self.open_path(full_path or filename)

    # ------------------------------------------ 右键菜单（第 59 轮按原文重排）
    def _item_info(self, item):
        """这一项是什么：名字、磁盘路径、对应的文档、哪种节点、有几个孩子。"""
        info = {"kind": "", "name": item.text(0), "path": "", "document": None,
                "children": item.childCount()}
        data = item.data(0, Qt.UserRole)
        if isinstance(data, str):
            document = self._documents.get(data)
            if document is not None:
                info["document"] = document
                info["name"] = str(getattr(document, "name", "") or data)
                info["path"] = str(getattr(document, "path", "") or "")
                info["kind"] = "local" if info["path"] else "demo"
            return info
        if isinstance(data, tuple) and data:
            if data[0] == "path":
                info["kind"] = "local"
                info["path"] = str(data[1] or "")
                info["name"] = os.path.basename(info["path"]) or info["name"]
            elif data[0] == "remote":
                info["kind"] = "remote"
                info["name"] = str(data[1] or info["name"])
            elif data[0] in ("local_root", "remote_root", "demo_root"):
                info["kind"] = data[0]
                info["path"] = str(data[1] or "")
        return info

    def _clipboard_has_content(self):
        """原文 _clipboard_has_content()：复制过东西，「粘贴」才亮。"""
        return self._clipboard is not None

    def build_context_menu(self, item):
        """原文 FileExplorerContextMenuMixin.onShowContextMenu（第 14 行）的 14 条。

        顺序照原文常量池第一次出现的次序；哪几条出不出现、哪几条灰着，也照原文
        的 if 分支与 setEnabled 走。「打开」原文没有——双击那一项才是打开。
        返回 (菜单, 面板动作那几项)，点不点由 _context_menu 那边 exec_。
        """
        info = self._item_info(item)
        kind = info["kind"]
        has_path = bool(info["path"]) and os.path.exists(info["path"])
        is_program = str(info["name"]).lower().endswith(".ls")
        menu = QMenu(self)
        entries = {}

        def add(text, handler=None, enabled=True, tip=""):
            entry = menu.addAction(text)
            entry.setEnabled(bool(enabled))
            if tip:
                entry.setToolTip(tip)
            if handler is not None:
                entry.triggered.connect(handler)
            entries[text] = entry
            return entry

        # 1) 本地根节点才有「移除项目」（原文第 25 行 removeLocalDirectory）
        if kind == "local_root":
            add(EXPLORER_MENU_REMOVE_ROOT, self._menu_remove_local_root)
        # 2) 机器人根节点才有「断开连接」（原文 AppIcon.UNLINK + disconnectDevice）
        if kind == "remote_root":
            add(EXPLORER_MENU_DISCONNECT, self.disconnect_requested.emit,
                self.device is not None,
                u"" if self.device is not None else u"还没连上机器人")
        # 3) 在资源管理器中显示（原文第 41 行 onShowInExplorer）
        if kind == "local" and has_path:
            add(EXPLORER_MENU_SHOW_IN_EXPLORER,
                lambda: self._menu_show_in_explorer(info))
        # 4) 查找调用位置（原文第 45 行那处 programCallersRequested.emit）
        if is_program:
            add(EXPLORER_MENU_FIND_CALLERS,
                lambda: self.program_callers_requested.emit(info["name"], info["path"]))
        # 5) 面板动作那四项（原文 _addPaneActions，前面一刀分隔线）
        pane_items = []
        available = set(self._pane_actions_for_item(item))
        menu.addSeparator()
        for pane_action in navigation.EXPLORER_PANE_ACTIONS:
            entry = menu.addAction(navigation.pane_action_label(pane_action))
            entry.setEnabled(pane_action in available)
            pane_items.append((pane_action, entry))
        # 6) 上传 / 保存 / 刷新 / 查看历史备份 / 新建文件
        add(EXPLORER_MENU_UPLOAD,
            lambda: self.file_action_requested.emit(
                EXPLORER_MENU_UPLOAD, info["name"], info["path"]),
            kind == "local" and has_path,
            u"" if (kind == "local" and has_path) else u"只有磁盘上的程序能上传")
        add(EXPLORER_MENU_SAVE,
            lambda: self.file_action_requested.emit(
                EXPLORER_MENU_SAVE, info["name"], info["path"]),
            info["document"] is not None or has_path,
            u"" if (info["document"] is not None or has_path) else u"没有可保存的程序")
        add(EXPLORER_MENU_REFRESH, self.refresh_requested.emit)
        local_file = self._local_file_path(info)
        add(EXPLORER_MENU_HISTORY, lambda: self._menu_history(info),
            bool(local_file),
            u"" if local_file else u"只有磁盘上的程序才有本地备份")
        is_folder = bool(info["children"]) or kind.endswith("_root")
        add(EXPLORER_MENU_NEW_FILE, self.new_program_requested.emit, is_folder,
            u"" if is_folder else u"只有文件夹里才建得了程序")
        # 7) 复制 / 粘贴 / 重命名 / 删除 / 属性（前面一刀分隔线，estimated）
        menu.addSeparator()
        add(EXPLORER_MENU_COPY, lambda: self._menu_copy(info),
            bool(info["name"]) and kind in ("local", "remote", "demo"))
        paste_folder = self._paste_folder(info)
        paste_ok = self._clipboard_has_content() and bool(paste_folder)
        if not paste_ok:
            paste_tip = (u"还没复制过东西" if not self._clipboard_has_content()
                         else u"这里粘不了本地文件")
        else:
            paste_tip = u""
        add(EXPLORER_MENU_PASTE, lambda: self._menu_paste(info), paste_ok, paste_tip)
        add(EXPLORER_MENU_RENAME, lambda: self._menu_rename(info), bool(local_file),
            u"" if local_file else u"只有磁盘上的程序才改得了名")
        add(EXPLORER_MENU_DELETE, lambda: self._menu_delete(info), bool(local_file),
            u"" if local_file else u"只有磁盘上的程序才移得进备份文件夹")
        add(EXPLORER_MENU_PROPERTIES, lambda: self._menu_properties(info))

        return menu, pane_items

    def _context_menu(self, position):
        """右键落到哪一项就拼哪一项的菜单，弹出来，再按点中的那条派发。"""
        item = self.tree.itemAt(position)
        if item is None:
            return
        menu, pane_items = self.build_context_menu(item)
        chosen = menu.exec_(self.tree.viewport().mapToGlobal(position))
        for pane_action, entry in pane_items:
            if chosen is not entry:
                continue
            target = self._pane_target(item)
            if target is None:
                return
            pane_filename, pane_type, pane_path = target
            pane_direction = navigation.pane_action_direction(pane_action)
            if pane_direction:
                self.split_file_requested.emit(pane_filename, pane_type, pane_path,
                                               pane_direction)
            else:
                self.move_file_to_other_pane_requested.emit(pane_filename, pane_type,
                                                            pane_path)
            return

    # ------------------------------------------- 菜单里那几条真动手的
    def _menu_remove_local_root(self):
        """移除项目：只把本地文件夹从树上摘下来，磁盘上的文件一个不动。"""
        for index in range(self.tree.topLevelItemCount()):
            candidate = self.tree.topLevelItem(index)
            data = candidate.data(0, Qt.UserRole)
            if isinstance(data, tuple) and data and data[0] == "local_root":
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(candidate))
                self.folder = None
                self._sync_empty_page()
                self.local_root_removed.emit()
                return True
        return False

    def _menu_show_in_explorer(self, info):
        """在资源管理器中显示：交给系统打开这一项所在的文件夹。"""
        path = info["path"]
        if not path:
            return False
        folder = path if os.path.isdir(path) else os.path.dirname(path)
        if not folder or not os.path.isdir(folder):
            return False
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))

    def _menu_copy(self, info):
        """复制：把这一项记在面板自己的剪贴板上（原文 _clipboard）。"""
        self._clipboard = {"kind": info["kind"], "name": info["name"],
                           "path": info["path"]}
        return True

    def _paste_folder(self, info):
        """粘贴要落到磁盘上的哪个文件夹：这一项是文件夹就用它，是文件就用它所在的文件夹。

        机器人那一层没有可写的文件夹，返回空串——菜单里「粘贴」就灰着。
        """
        path = info.get("path") or ""
        if path and os.path.isdir(path):
            return path
        if path:
            folder = os.path.dirname(path)
            if folder and os.path.isdir(folder):
                return folder
        if info.get("kind") == "local_root" and self.folder:
            return self.folder if os.path.isdir(self.folder) else u""
        return u""

    def _menu_paste(self, info):
        """粘贴：把复制过的本地程序复制到这一项所在的文件夹里。"""
        import shutil
        if self._clipboard is None:
            return False
        source = self._clipboard.get("path") or ""
        if not source or not os.path.isfile(source):
            return False
        target_folder = self._paste_folder(info)
        if not target_folder or not os.path.isdir(target_folder):
            return False
        name = os.path.basename(source)
        stem, suffix = os.path.splitext(name)
        target = os.path.join(target_folder, name)
        number = 1
        while os.path.exists(target):
            target = os.path.join(target_folder, u"%s - 副本%d%s" % (stem, number, suffix))
            number += 1
        try:
            shutil.copy2(source, target)
        except OSError:
            return False
        self.refresh_requested.emit()
        return True

    def _menu_properties(self, info):
        """属性：名字、属于哪一块、磁盘路径、大小。"""
        from PyQt5.QtWidgets import QMessageBox
        if info["path"]:
            # 文件在磁盘上：照原文交给主窗去弹信息条（大小与修改时间）。
            self.properties_requested.emit(info["name"], info["path"])
            return True
        kind_text = {"local": u"本地文件", "remote": u"机器人上的程序",
                     "demo": u"示例程序", "local_root": u"本地文件夹",
                     "remote_root": u"机器人", "demo_root": u"示例程序"}.get(
                         info["kind"], u"分组")
        lines = [u"名称：%s" % info["name"], u"类型：%s" % kind_text]
        if info["path"]:
            lines.append(u"路径：%s" % info["path"])
            if os.path.isfile(info["path"]):
                lines.append(u"大小：%d 字节" % os.path.getsize(info["path"]))
        box = QMessageBox(self)
        box.setWindowTitle(u"属性")
        box.setText(u"\n".join(lines))
        box.setStandardButtons(QMessageBox.Ok)
        box.exec_()
        return True

    # ────────────────────── 第 60 轮：重命名 / 历史备份 / 删除
    def _local_file_path(self, info):
        """这一项背后磁盘上的那份文件；没有就给空串（机器人上的程序、文件夹都没有）。"""
        path = info.get("path") or ""
        if path and os.path.isfile(path):
            return path
        document = info.get("document")
        path = getattr(document, "path", "") if document is not None else ""
        if path and os.path.isfile(path):
            return path
        return u""

    def _menu_rename(self, info):
        """重命名：先问新名字（原文那张「重命名程序」表单），再交给主窗改盘。"""
        path = self._local_file_path(info)
        if not path:
            return False
        old_name = os.path.basename(path)
        folder = os.path.dirname(path)
        asker = self.rename_asker
        if asker is not None:
            new_name = asker(old_name, folder)
        else:
            dialog = RenameDialog(old_name, folder, self)
            new_name = dialog.new_name() if dialog.exec_() == QDialog.Accepted else None
        if not new_name:
            return False
        if explorer_rename_problem(old_name, new_name, folder):
            return False
        self.rename_requested.emit(old_name, path, new_name)
        return True

    def history_lines(self, info):
        """「查看历史备份」要显示的那几行：这个程序备份夹里的版本，加一行备份目录。"""
        path = self._local_file_path(info) or info.get("name") or u""
        name = os.path.basename(path)
        folder = explorer_backup_folder(name)
        versions = explorer_backup_versions(name)
        lines = []
        if not versions:
            if os.path.isdir(folder):
                lines.append(EXPLORER_HISTORY_NONE_VERSIONS % name)
            else:
                lines.append(EXPLORER_HISTORY_EMPTY_TEXT % name)
        for row in versions:
            lines.append(u"%s   %s   %d 字节" % (row["stamp"], row["name"], row["size"]))
        lines.append(EXPLORER_HISTORY_FOLDER % folder)
        return lines

    def _menu_history(self, info):
        """查看历史备份：列出备份夹里的版本，带一个「打开备份目录」。"""
        from PyQt5.QtWidgets import QMessageBox
        lines = self.history_lines(info)
        name = os.path.basename(self._local_file_path(info) or info.get("name") or u"")
        box = QMessageBox(self)
        box.setWindowTitle(EXPLORER_HISTORY_TITLE)
        box.setText(lines[0] if lines else u"")
        if len(lines) > 1:
            box.setInformativeText(u"\n".join(lines[1:]))
        open_button = box.addButton(EXPLORER_HISTORY_OPEN, QMessageBox.ActionRole)
        box.addButton(EXPLORER_HISTORY_CLOSE, QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is open_button:
            folder = explorer_backup_folder(name)
            if not os.path.isdir(folder):
                return False
            from PyQt5.QtCore import QUrl
            from PyQt5.QtGui import QDesktopServices
            if QDesktopServices.openUrl(QUrl.fromLocalFile(folder)):
                return True
            QMessageBox.warning(self, EXPLORER_HISTORY_TITLE,
                                EXPLORER_HISTORY_OPEN_FAILED % folder)
            return False
        return True

    def _menu_delete(self, info):
        """删除：问一句，再把文件搬进备份夹（搬，不是抹掉）。"""
        from PyQt5.QtWidgets import QMessageBox
        path = self._local_file_path(info)
        if not path:
            return False
        name = os.path.basename(path)
        confirmer = self.delete_confirmer
        if confirmer is not None:
            agreed = bool(confirmer(name))
        else:
            box = QMessageBox(self)
            box.setWindowTitle(EXPLORER_DELETE_TITLE)
            box.setText(EXPLORER_DELETE_ASK % name)
            ok_button = box.addButton(EXPLORER_DELETE_OK, QMessageBox.AcceptRole)
            box.addButton(EXPLORER_DELETE_CANCEL, QMessageBox.RejectRole)
            box.exec_()
            agreed = box.clickedButton() is ok_button
        if not agreed:
            return False
        try:
            saved = explorer_move_to_backup(path)
        except OSError as error:
            QMessageBox.warning(self, EXPLORER_DELETE_TITLE,
                                EXPLORER_DELETE_FAILED % error)
            return False
        self.file_removed.emit(name, path, saved)
        return True

    def reload(self):
        self.pages.setCurrentWidget(self.tree)

    def show_search(self):
        self.pages.setCurrentWidget(self.search_page)
        self.search_edit.setFocus()

    def run_search(self):
        # 对应原文 app/ui/components/search_panel.py：左栏切到搜索页，输入即搜，
        # 结果按「文件名 (命中数)」分组，叶子是「行号: 那行原文」，选中就跳过去。
        needle = self.search_edit.text().strip()
        self.search_result.clear()
        if not needle:
            return
        for document in self.documents_getter():
            hits = QTreeWidgetItem(["%s (%d)" % (document.name, 0)])
            count = 0
            for number, line in enumerate(document.text.split("\n"), start=1):
                if needle.lower() in line.lower():
                    count += 1
                    leaf = QTreeWidgetItem(["%4d: %s" % (number, line.strip()[:80])])
                    leaf.setData(0, Qt.UserRole, (document.name, number))
                    hits.addChild(leaf)
            if count:
                hits.setText(0, "%s (%d)" % (document.name, count))
                self.search_result.addTopLevelItem(hits)
                hits.setExpanded(True)

    def _on_search_result(self, item, _column=0):
        data = item.data(0, Qt.UserRole)
        if isinstance(data, tuple):
            name, line = data
            document = self._documents.get(name)
            if document:
                self.program_activated.emit(document)
                # 复刻新增：第 62 轮接上跳行（原来这一行是 if False 的空转）
                self.search_line_requested.emit(line)


# ----------------------------------------------------------------- problems
class DiagnosticsPanel(QFrame):
    # 对应原文 app/ui/components/editor/diagnostics_panel.py：标题「代码问题」、
    # 右上角一个问题计数、三列表（级别 / 位置 / 说明）、双击一条跳到那一行。
    problem_activated = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        # 原文 diagnostics_panel.py 第 21 行 setObjectName("DiagnosticsPanel")：这名字是
        # updateStyle 那条样式表挂上去的地方（panel 自己上底色，不跟窗口色）。
        self.setObjectName("DiagnosticsPanel")
        self.setMinimumHeight(80)
        header = PanelHeader("代码问题")
        self.count_label = QLabel("0 个问题")
        self.count_label.setObjectName("Dim")
        self.last_result = {}          # 原文 ValidationResult.to_dict() 那一份，见 set_problems
        # 原文右上角两个按钮的提示是「切换布局（底部／右侧）」与「隐藏问题面板」；
        # 复刻这边只做了一个收起按钮，提示照原文第二个来（第 126 轮）。
        self.btn_clear = _header_button("✕", "隐藏问题面板")
        header.row.addWidget(self.count_label)
        header.row.addWidget(self.btn_clear)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["级别", "位置", "说明"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 60)
        self.table.setColumnWidth(1, 90)
        self.table.cellDoubleClicked.connect(self._on_activate)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addWidget(self.table, 1)
        self.btn_clear.clicked.connect(lambda: self.setVisible(False))

    def set_problems(self, problems, result=None):
        """``result`` 是原文 app/core/asbn/models.py 的 ValidationResult.to_dict()：
        六键那份。计数照旧按「几条」写在右上角（原文那栏也只写条数），三个等级的
        明细放进提示里，鼠标停上去才看得见。"""
        self.last_result = result or {}
        colors = theme.palette(True)
        self.table.setRowCount(len(problems))
        for row, problem in enumerate(problems):
            level = QTableWidgetItem(problem.level)
            color = {asbnmodels.PANEL_ERROR: "#ff7b72",
                     asbnmodels.PANEL_WARNING: "#d29922"}.get(problem.level, "#58a6ff")
            level.setForeground(QColor(color))
            self.table.setItem(row, 0, level)
            self.table.setItem(row, 1, QTableWidgetItem("第 %d 行" % problem.line))
            self.table.setItem(row, 2, QTableWidgetItem(problem.message))
        self.count_label.setText("%d 个问题" % len(problems))
        counts = self.last_result.get("counts") or {}
        if counts:
            self.count_label.setToolTip(
                "错误 %d / 警告 %d / 未定 %d；语句 %d 条；覆盖 %s"
                % (counts.get("error", 0), counts.get("warning", 0),
                   counts.get("unknown", 0), self.last_result.get("statement_count", 0),
                   self.last_result.get("coverage") or "-"))
        else:
            self.count_label.setToolTip("")

    def _on_activate(self, row, _column):
        item = self.table.item(row, 1)
        if not item:
            return
        try:
            line = int(item.text().replace("第", "").replace("行", "").strip())
        except ValueError:
            return
        self.problem_activated.emit(line)


# ------------------------------------------------------------------ monitor
# Rebuilt from the original's own monitor modules (file offsets in LS Code.exe):
#   app/ui/components/monitor_parts/monitor_panel.py        0x23AA81
#   app/ui/components/monitor_parts/monitor_slot_widget.py  0x23D20D
#   app/ui/components/monitor_parts/monitor_controller.py   0x235E23
#   app/ui/main_window_parts/mainwindow_layout.py           0x287C31
MONITOR_PANEL_TITLE = "监控面板"          # monitor_panel.py:46
MONITOR_STATUS_IDLE = "状态: --"          # monitor_panel.py:49
MONITOR_TITLE_BAR_HEIGHT = 32             # monitor_panel.py:52
MONITOR_TITLE_BUTTON = 28                 # monitor_panel.py:52 setFixedSize(28, 28)
MONITOR_TITLE_ICON = 14                   # monitor_panel.py:52 setIconSize(QSize(14, 14))
MONITOR_TOOLTIPS = {                      # monitor_panel.py:56
    "config": "监控配置",
    "sync": "手动更新数据",
    "layout": "切换布局 (底部/右侧)",
    "hide": "隐藏面板",
}
MONITOR_SLOT_INDEX_WIDTH = 128            # 序号要能放下 DOUT[20]，列边仍可拖宽
MONITOR_SLOT_COMMENT_WIDTH = 190          # monitor_slot_widget.py:174 setColumnWidth
MONITOR_SLOT_COLUMNS = {                  # monitor_slot_widget.py:174 labels
    "register": ["序号", "注释", "值"],
    "io": ["序号", "注释", "状态"],
    "variable": ["监控项", "注释／备注", "当前值"],
}
REGISTER_MONITOR_TYPES = ("数值寄存器", "位置寄存器", "字符串寄存器")
IO_MONITOR_TYPES = ("DIN", "DOUT", "GIN", "GOUT", "UI", "UO", "FLG", "RI", "RO")
CUSTOM_MONITOR_TYPE = "变量监控"
MONITOR_LABEL_PREFIX = {"数值寄存器": "R", "位置寄存器": "PR", "字符串寄存器": "SR"}
MONITOR_ADD_ITEM = "添加监控项"           # monitor_slot_widget.py:86
MONITOR_CONTEXT_EDIT = "编辑"             # monitor_slot_widget.py:390
MONITOR_CONTEXT_REMOVE = "移除监控项"
# 复刻新增：菜单文字和编辑器右键菜单共用一份，统一放在 monitortoken.py
MONITOR_CONTEXT_OPEN = monitortoken.OPEN_IN_MONITOR        # 在监控面板中打开 
MONITOR_CONTEXT_FILE_REF = monitortoken.REFERENCE_IN_FILE  # 在当前文件中查找引用 
MONITOR_CONTEXT_ALL_REF = monitortoken.REFERENCE_IN_ALL    # 在全部程序中查找引用 
MONITOR_SLOT_ROWS = 8      # 还没读到数据时先铺 8 行；读到之后按控制器返回的条数铺满
MONITOR_NO_VALUE = "--"                  # 还没读到值
MONITOR_CONFIG = {                        # the ⚙ flyout (monitor_panel.py:97)
    "title": "监控配置",
    "auto": "自动更新",
    "interval": "间隔 (ms)",
    "notice": "更改配置提醒",
    "spent": "采集耗时",
}
MONITOR_INTERVAL_MIN, MONITOR_INTERVAL_MAX = 500, 5000   # QIntValidator(500, 5000)
MONITOR_LAYOUTS = ("Bottom", "Right")


def monitor_kind(kind):
    """Which of the original's three slot shapes a type uses."""
    if kind == CUSTOM_MONITOR_TYPE:
        return "variable"
    if kind in REGISTER_MONITOR_TYPES:
        return "register"
    return "io"


def monitor_row_label(kind, index):
    """R[1] / PR[1] / SR[1] for registers, DIN[1] for signals (monitor_item_label)."""
    return "%s[%d]" % (MONITOR_LABEL_PREFIX.get(kind, kind), index)


MONITOR_IO_KINDS = ("DIN", "DOUT", "GIN", "GOUT", "UI", "UO", "FLG", "RI", "RO")
MONITOR_READ_FAILED = "读取失败"            # monitor_slot_widget.pyc 里就这一个词

# 表格类型 → fanuc_registers.write_comment 的键（原文 _edit_register / _edit_io 那两步）。
# UI / UO 在原文的写接口表里根本没有（WRITE_COMMENT 里只有 r/pr/sr/alarm/ri/ro/di/do/
# gi/go/ai/ao/f），所以这两类不列 —— 不假装能写。
MONITOR_WRITE_KIND = {
    "数值寄存器": "r", "位置寄存器": "pr", "字符串寄存器": "sr", "用户报警": "alarm",
    "DIN": "di", "DOUT": "do", "GIN": "gi", "GOUT": "go",
    "RI": "ri", "RO": "ro", "FLG": "f",
}


def monitor_records_from(kind, data):
    """采集结果 → [(标签, 注释, 值)]，顺序与控制器返回的一致。"""
    records = []
    for row in data or []:
        if isinstance(row, dict):
            label = "%s %s" % (row.get("type", ""),
                               monitoritems.monitor_item_label(row))
            value = (MONITOR_READ_FAILED if row.get("error")
                     else str(row.get("value", "")))
            records.append((label, str(row.get("comment", "") or ""), value))
            continue
        if not row:
            continue
        if kind in MONITOR_IO_KINDS:
            try:
                index = int(str(row[0]).strip())
            except (TypeError, ValueError):
                continue
            comment = str(row[2]).strip() if len(row) > 2 else ""
            value = str(row[1]).strip() if len(row) > 1 else ""
            records.append((monitor_row_label(kind, index), comment, value))
        else:
            label = str(row[0]).strip()
            value = str(row[1]).strip() if len(row) > 1 else ""
            comment = str(row[2]).strip() if len(row) > 2 else ""
            records.append((label, comment, value))
    return records


def monitor_values_from(kind, data):
    """采集线程回来的行 → {面板上的标签: 值}（原文 monitor_controller 的分派那一步）。

    三种回来法，各自照原文的形状：

    * 寄存器（数值/位置/字符串/用户报警）：(名字, 值, 注释…)，名字已经写成 R[1]；
    * 信号（DIN…RO）：(序号, ON/OFF, 注释)，标签用 monitor_row_label 拼，
      序号可能带空格，转成整数再拼；
    * 变量监控：字典，读失败那条 value 空、error True，值时写原文字样 读取失败。
    """
    values = {}
    for row in data or []:
        if isinstance(row, dict):
            label = "%s %s" % (row.get("type", ""),
                               monitoritems.monitor_item_label(row))
            values[label] = (MONITOR_READ_FAILED if row.get("error")
                             else str(row.get("value", "")))
            continue
        if not row:
            continue
        if kind in MONITOR_IO_KINDS:
            try:
                index = int(str(row[0]).strip())
            except (TypeError, ValueError):
                continue
            values[monitor_row_label(kind, index)] = str(row[1]).strip()
        else:
            values[str(row[0]).strip()] = str(row[1]).strip() if len(row) > 1 else ""
    return values


class MonitorSlot(QFrame):
    """左右通用的监控位，可在寄存器和信号类型之间任意切换。

    That sentence is the original's own class docstring (monitor_slot_widget.py:57).
    """

    item_edited = pyqtSignal(str, str, int, str, int)  # slot id, type, row, text, column
    add_requested = pyqtSignal(str)                   # 变量监控 only
    reference_requested = pyqtSignal(str, str)        # label, "file" or "all"
    edit_item_requested = pyqtSignal(str, int)        # 编辑自定义监控项: slot, row
    remove_item_requested = pyqtSignal(str, int)      # 移除自定义监控项: slot, row

    def __init__(self, slot_id, parent=None):
        super().__init__(parent)
        self.setObjectName("MonitorSlot")
        self.slot_id = slot_id
        self._displayed = None
        self._scroll = {}
        self._filling = False
        self.custom_items = []                    # 自定义监控项（已落盘的）
        self.values = {}                          # 上一次采集读到的 {标签: 值}
        self.records = []                         # [(标签, 注释, 值)]，读到多少铺多少
        self.row_count = MONITOR_SLOT_ROWS        # 复刻新增：右键打开某项时按序号拉大

        self.type_box = QComboBox()                   # monitor_slot_widget.py:86 comboType
        for index, (shown, description) in enumerate(MONITOR_TYPE_INFO):
            self.type_box.addItem(shown, shown)
            self.type_box.setItemData(index, description, Qt.ToolTipRole)
        self.type_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.type_box.currentIndexChanged.connect(self._on_type_changed)

        self.table = QTableWidget(0, 3)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setMinimumSectionSize(48)
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.itemChanged.connect(self._on_item_changed)

        self.footer = QWidget()
        footer_row = QHBoxLayout(self.footer)
        footer_row.setContentsMargins(0, 0, 0, 0)
        footer_row.setSpacing(0)
        self.btn_add = QPushButton("＋ " + MONITOR_ADD_ITEM)   # FIF.ADD in the original
        self.btn_add.setObjectName("Ghost")
        self.btn_add.setFixedHeight(24)
        self.btn_add.setToolTip(MONITOR_ADD_ITEM)
        self.btn_add.clicked.connect(lambda: self.add_requested.emit(self.slot_id))
        footer_row.addWidget(self.btn_add)
        footer_row.addStretch(1)
        self.footer.setVisible(False)

        column = QVBoxLayout(self)
        column.setContentsMargins(5, 4, 5, 4)          # monitor_slot_widget.py:86
        column.setSpacing(5)
        column.addWidget(self.type_box)
        column.addWidget(self.table, 1)
        column.addWidget(self.footer)
        self.set_monitor_type(MONITOR_TYPES[0])

    # -- type switching ---------------------------------------------------
    @property
    def current_type(self):
        return self.type_box.currentData() or self.type_box.currentText()

    def set_monitor_type(self, kind):
        index = self.type_box.findData(kind)
        if index >= 0:
            self.type_box.blockSignals(True)
            self.type_box.setCurrentIndex(index)
            self.type_box.blockSignals(False)
        self._prepare_for_type(kind)

    def _on_type_changed(self, _index):
        self._prepare_for_type(self.current_type)

    def _prepare_for_type(self, kind):
        self._displayed = kind
        self.records = []
        self.values = {}
        self.row_count = MONITOR_SLOT_ROWS
        self.footer.setVisible(kind == CUSTOM_MONITOR_TYPE)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(MONITOR_SLOT_COLUMNS[monitor_kind(kind)])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, MONITOR_SLOT_INDEX_WIDTH)
        self.table.setColumnWidth(1, MONITOR_SLOT_COMMENT_WIDTH)
        self.refresh()

    # -- data -------------------------------------------------------------
    def _rows_for(self, kind, count=8):
        # 没连上时先铺占位行。读到控制器的数据后按返回条数铺满，注释和值都用读到的。
        if kind == CUSTOM_MONITOR_TYPE:
            return self._custom_rows()
        if self.records:
            rows = []
            for label, comment, value in self.records:
                shown = value if value != "" else MONITOR_NO_VALUE
                rows.append((label, comment, shown))
            return rows
        rows = []
        for index in range(1, count + 1):
            label = monitor_row_label(kind, index)
            if kind == "数值寄存器":
                rows.append((label, "", MONITOR_NO_VALUE))
            elif kind == "位置寄存器":
                rows.append((label, "X, Y, Z", MONITOR_NO_VALUE))
            elif kind == "字符串寄存器":
                rows.append((label, "", MONITOR_NO_VALUE))
            elif kind in ("DIN", "RI", "UI"):
                rows.append((label, "输入", MONITOR_NO_VALUE))
            elif kind in ("DOUT", "RO", "UO"):
                rows.append((label, "输出", MONITOR_NO_VALUE))
            elif kind in ("GIN", "GOUT"):
                rows.append((label, "组信号", MONITOR_NO_VALUE))
            elif kind == "FLG":
                rows.append((label, "标志", MONITOR_NO_VALUE))
            else:
                rows.append(("$VAR[%d]" % index, "变量", MONITOR_NO_VALUE))
        return self._with_values(rows)

    def _with_values(self, rows):
        """把上一次采集读到的值填进第三列；没读到的那几行还是 '--'。"""
        if not self.values:
            return rows
        return [(label, note, self.values.get(label, MONITOR_NO_VALUE))
                for label, note, value in rows]

    def set_values(self, values):
        """主窗口采到一批就推进来；只重画这个槽，不碰别的。"""
        self.values = dict(values or {})
        if self.current_type:
            self.refresh()

    def set_records(self, records):
        """用控制器返回的全部行重画。正在改某一格时先记住，等这一笔结束再铺。"""
        self.records = list(records or [])
        self.values = {label: value for label, _comment, value in self.records}
        if self.records:
            self.row_count = len(self.records)
        if self.table.state() == QAbstractItemView.EditingState:
            return
        if self.current_type:
            self.refresh()

    def note_edit(self, row, column, text):
        """写回发出去之前，先把这一格改成刚输入的内容，避免刷新又盖回去。"""
        if row < 0 or row >= len(self.records):
            return
        label, comment, value = self.records[row]
        if column == 2:
            value = text
        else:
            comment = text
        self.records[row] = (label, comment, value)
        self.values[label] = value

    def _custom_rows(self):
        """一个已配置项一行: 监控项 / 备注 / 当前值."""
        rows = []
        for item in self.custom_items:
            name = "%s %s" % (item["type"],
                              monitoritems.monitor_item_label(item))
            rows.append((name, item.get("comment", ""), MONITOR_NO_VALUE))
        return self._with_values(rows)

    def set_custom_items(self, items):
        """主窗口把落盘的监控项推给两个槽."""
        self.custom_items = list(items or [])
        if self._displayed == CUSTOM_MONITOR_TYPE:
            self.refresh()

    def refresh(self):
        kind = self.current_type
        if self._displayed != kind:
            self._prepare_for_type(kind)
            return
        if self.table.state() == QAbstractItemView.EditingState:
            return
        self._save_scroll()
        rows = self._rows_for(kind, self.row_count)
        self._filling = True
        self.table.setRowCount(len(rows))
        for row, (label, note, value) in enumerate(rows):
            index_item = QTableWidgetItem(label)
            index_item.setFlags(index_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 0, index_item)
            self.table.setItem(row, 1, QTableWidgetItem(note))
            value_item = QTableWidgetItem(value)
            if kind not in ("数值寄存器", "字符串寄存器"):
                value_item.setFlags(value_item.flags() & ~Qt.ItemIsEditable)
            value_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, value_item)
        self._filling = False
        self._restore_scroll()

    def _save_scroll(self):
        if self._displayed:
            self._scroll[self._displayed] = self.table.verticalScrollBar().value()

    def _restore_scroll(self):
        bar = self.table.verticalScrollBar()
        bar.setValue(min(self._scroll.get(self._displayed, 0), bar.maximum()))

    # -- 在监控面板中打开某一项 -------------------------------------------
    def select_token(self, kind, index):
        """切到 kind、把行数拉够、选中第 index 行并滚到它
        （原程序 monitor_panel.py _applyPendingMonitorSelection，第 432 行）。"""
        index = max(1, int(index))
        if self.current_type != kind:
            self.set_monitor_type(kind)
        if index > self.row_count:
            self.row_count = index
            self.refresh()
        row = index - 1
        if row >= self.table.rowCount():
            return False
        self.table.selectRow(row)
        item = self.table.item(row, 0)
        if item is not None:
            self.table.scrollToItem(item)
        return True

    # -- editing ----------------------------------------------------------
    def _on_item_changed(self, item):
        if self._filling or item is None or item.column() not in (1, 2):
            return
        if item.column() == 2 and self._displayed not in ("数值寄存器", "字符串寄存器"):
            return
        self.item_edited.emit(self.slot_id, self._displayed, item.row(),
                              item.text(), item.column())

    def _label_for_row(self, row):
        item = self.table.item(row, 0)
        return item.text().strip() if item else ""

    def _show_context_menu(self, point):
        item = self.table.itemAt(point)
        if item is None:
            return
        self.table.setCurrentCell(item.row(), item.column())
        label = self._label_for_row(item.row())
        menu = QMenu(self)
        edit = menu.addAction(MONITOR_CONTEXT_EDIT)
        if self._displayed == CUSTOM_MONITOR_TYPE:
            edit.triggered.connect(
                lambda: self.edit_item_requested.emit(self.slot_id, item.row()))
        else:
            edit.triggered.connect(
                lambda: self.table.editItem(self.table.item(item.row(), 1)))
        if self._displayed == CUSTOM_MONITOR_TYPE:
            remove = menu.addAction(MONITOR_CONTEXT_REMOVE)
            remove.triggered.connect(
                lambda: self.remove_item_requested.emit(self.slot_id, item.row()))
        menu.addSeparator()
        in_file = menu.addAction(MONITOR_CONTEXT_FILE_REF + label)
        in_file.triggered.connect(lambda: self.reference_requested.emit(label, "file"))
        everywhere = menu.addAction(MONITOR_CONTEXT_ALL_REF + label)
        everywhere.triggered.connect(lambda: self.reference_requested.emit(label, "all"))
        menu.exec_(self.table.viewport().mapToGlobal(point))


class MonitorPanel(QFrame):
    layout_switch_requested = pyqtSignal(str)     # "Bottom" / "Right"
    hide_requested = pyqtSignal()
    info_requested = pyqtSignal(str)
    reference_requested = pyqtSignal(str, str)
    add_requested = pyqtSignal(str)
    item_edited = pyqtSignal(str, str, int, str, int)  # slot, type, row, text, column
    edit_item_requested = pyqtSignal(str, int)         # slot, row
    remove_item_requested = pyqtSignal(str, int)       # slot, row
    edit_confirm_changed = pyqtSignal(bool)             # ⚙ 更改配置提醒

    def __init__(self, dark=True, layout="Bottom", parent=None):
        super().__init__(parent)
        self.setObjectName("MonitorPanel")
        self.dark = dark
        self.monitor_layout = layout if layout in MONITOR_LAYOUTS else "Bottom"
        self.spent_ms = 0
        self.device = None                        # 连着的机器人（没连就是 None）
        self.tool = None                          # 读寄存器用的 fanuc_registers.Registers
        self.workers = {}                         # 类型 → 还在跑的采集线程
        self.setMinimumHeight(120)                # mainwindow_layout.py:209

        bar = QFrame(self)
        bar.setObjectName("MonitorHead")
        bar.setFixedHeight(MONITOR_TITLE_BAR_HEIGHT)
        row = QHBoxLayout(bar)
        row.setContentsMargins(10, 0, 6, 0)
        row.setSpacing(5)
        caption = QLabel(MONITOR_PANEL_TITLE)
        caption.setObjectName("MonitorCaption")
        row.addWidget(caption)
        self.status = QLabel(MONITOR_STATUS_IDLE)
        self.status.setObjectName("Dim")
        self.status.setContentsMargins(10, 0, 0, 0)
        row.addWidget(self.status)
        row.addStretch(1)
        self.btn_config = self._title_button("⚙", MONITOR_TOOLTIPS["config"])
        self.btn_sync = self._title_button("⟳", MONITOR_TOOLTIPS["sync"])
        self.btn_layout = self._title_button("⇄", MONITOR_TOOLTIPS["layout"])
        self.btn_hide = self._title_button("✕", MONITOR_TOOLTIPS["hide"])
        for button in (self.btn_config, self.btn_sync, self.btn_layout, self.btn_hide):
            row.addWidget(button)

        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(6)
        self.slot_a = MonitorSlot("left")
        self.slot_b = MonitorSlot("right")
        self.slot_b.set_monitor_type("DIN")
        self.splitter.addWidget(self.slot_a)
        self.splitter.addWidget(self.slot_b)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(bar)
        column.addWidget(self.splitter, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(MONITOR_INTERVAL_MS)
        self.timer.timeout.connect(self.refresh)
        self.timer.timeout.connect(self.collect)   # 到点就去机器人读一次
        self.auto_box = QCheckBox()
        self.auto_box.setChecked(True)
        self.auto_box.toggled.connect(self._apply_auto)
        self.interval_edit = QLineEdit(str(MONITOR_INTERVAL_MS))
        self.interval_edit.setValidator(
            QIntValidator(MONITOR_INTERVAL_MIN, MONITOR_INTERVAL_MAX, self))
        self.interval_edit.setFixedWidth(80)
        self.interval_edit.editingFinished.connect(self._apply_interval)
        self.spent_label = QLabel("")
        # 原程序把这一项存在 config.json 的 Monitor/EditConfirm（默认 false）。
        self.edit_confirm = False
        self.config_popup = self._build_config_popup()
        self.config_popup.setVisible(False)

        self.btn_config.clicked.connect(self._toggle_config)
        self.btn_sync.clicked.connect(self.refresh)
        self.btn_layout.clicked.connect(self.toggle_layout)
        self.btn_hide.clicked.connect(self.hide_requested.emit)
        for slot in (self.slot_a, self.slot_b):
            slot.reference_requested.connect(self.reference_requested.emit)
            slot.add_requested.connect(self.add_requested.emit)
            slot.item_edited.connect(self.item_edited.emit)
            slot.edit_item_requested.connect(self.edit_item_requested.emit)
            slot.remove_item_requested.connect(self.remove_item_requested.emit)
        self.set_docked(self.monitor_layout)

    def set_custom_items(self, items):
        """自定义监控项：原程序两个槽共用一个列表，改动一起刷新."""
        self.custom_items = list(items or [])
        for slot in (self.slot_a, self.slot_b):
            slot.set_custom_items(self.custom_items)

    def set_edit_confirm(self, checked):
        """⚙ 的「更改配置提醒」：原程序 Monitor/EditConfirm（config.json）。"""
        self.edit_confirm = bool(checked)
        box = getattr(self, "notice_box", None)
        if box is None or box.isChecked() == self.edit_confirm:
            return self.edit_confirm
        box.blockSignals(True)
        box.setChecked(self.edit_confirm)
        box.blockSignals(False)
        return self.edit_confirm

    def _on_edit_confirm_changed(self, checked):
        self.edit_confirm = bool(checked)
        self.edit_confirm_changed.emit(self.edit_confirm)

    # -- title bar --------------------------------------------------------
    def _title_button(self, glyph, tooltip):
        button = QPushButton(glyph, self)
        button.setObjectName("IconButton")
        button.setToolTip(tooltip)
        button.setFixedSize(MONITOR_TITLE_BUTTON, MONITOR_TITLE_BUTTON)
        font = button.font()
        font.setPixelSize(MONITOR_TITLE_ICON)
        button.setFont(font)
        button.setCursor(Qt.PointingHandCursor)
        return button

    # -- docking ----------------------------------------------------------
    def set_docked(self, layout):
        self.monitor_layout = layout if layout in MONITOR_LAYOUTS else "Bottom"
        self.splitter.setOrientation(
            Qt.Horizontal if self.monitor_layout == "Bottom" else Qt.Vertical)
        return self.monitor_layout

    def toggle_layout(self):
        """The ⇄ button: 底部 ↔ 右侧, as monitor_panel.py _toggleLayout does it."""
        target = "Right" if self.monitor_layout == "Bottom" else "Bottom"
        self.set_docked(target)
        self.layout_switch_requested.emit(target)
        return target

    # -- ⚙ flyout ---------------------------------------------------------
    def _build_config_popup(self):
        popup = QFrame(self)
        popup.setObjectName("MonitorConfig")
        column = QVBoxLayout(popup)
        column.setContentsMargins(12, 10, 12, 10)
        column.setSpacing(8)
        title = QLabel(MONITOR_CONFIG["title"])
        title.setObjectName("MonitorConfigTitle")
        column.addWidget(title)
        auto_row = QHBoxLayout()
        auto_row.setSpacing(6)
        auto_row.addWidget(QLabel(MONITOR_CONFIG["auto"]))
        auto_row.addWidget(self.auto_box)
        auto_row.addStretch(1)
        column.addLayout(auto_row)
        interval_row = QHBoxLayout()
        interval_row.setSpacing(6)
        interval_row.addWidget(QLabel(MONITOR_CONFIG["interval"]))
        interval_row.addWidget(self.interval_edit)
        interval_row.addStretch(1)
        column.addLayout(interval_row)
        notice_row = QHBoxLayout()
        notice_row.setSpacing(6)
        notice_row.addWidget(QLabel(MONITOR_CONFIG["notice"]))
        self.notice_box = QCheckBox()
        self.notice_box.setChecked(bool(self.edit_confirm))
        self.notice_box.toggled.connect(self._on_edit_confirm_changed)
        notice_row.addWidget(self.notice_box)
        notice_row.addStretch(1)
        column.addLayout(notice_row)
        self.spent_label.setObjectName("Dim")
        column.addWidget(self.spent_label)
        popup.adjustSize()
        return popup

    def _toggle_config(self):
        visible = not self.config_popup.isVisible()
        if visible:
            self._sync_spent_label()
            self.config_popup.adjustSize()
            anchor = self.btn_config.mapTo(self, self.btn_config.rect().topLeft())
            left = max(6, min(anchor.x() - 120,
                              self.width() - self.config_popup.width() - 6))
            top = anchor.y() - self.config_popup.height() - 4
            self.config_popup.move(left, max(4, top))
        self.config_popup.setVisible(visible)
        return visible

    def _sync_spent_label(self):
        text = "%s %d ms" % (MONITOR_CONFIG["spent"], self.spent_ms)
        self.spent_label.setText(text)
        self.spent_label.setStyleSheet("color: %s;" % duration_colour(self.spent_ms))

    # -- polling ----------------------------------------------------------
    def interval_value(self):
        try:
            value = int(self.interval_edit.text().strip() or MONITOR_INTERVAL_MS)
        except (TypeError, ValueError):
            value = MONITOR_INTERVAL_MS
        return max(MONITOR_INTERVAL_MIN, min(MONITOR_INTERVAL_MAX, value))

    def _apply_interval(self):
        self.timer.setInterval(self.interval_value())
        self.interval_edit.setText(str(self.interval_value()))

    def _apply_auto(self, checked):
        self.timer.setInterval(self.interval_value())
        if checked:
            self.status.setText(MONITOR_STATUS["running"])
            self.status.setStyleSheet("color: #3fb950;")
            self.timer.start()
            self.refresh()
        else:
            self.timer.stop()
            self.status.setText(MONITOR_STATUS["stopped"])
            self.status.setStyleSheet("")

    # -- 从编辑器右键菜单打开某一项（原程序 monitor_panel.py:410 / 421）-----
    def slot_for_token(self, token):
        """哪个监控位正显示这个类型；两个都不是就返回 None（_slot_for_token）。"""
        for slot in (self.slot_a, self.slot_b):
            if slot.current_type == token.monitor_type:
                return slot
        return None

    def select_token(self, token):
        """有槽已经显示这个类型就用它，否则把右槽切过去，然后定位到那一行。

        原文 prepareMonitorTokenSelection 是先记下待选项、再由
        _applyPendingMonitorSelection 真正切换；这里一次做完，效果一样。
        """
        slot = self.slot_for_token(token)
        if slot is None:
            slot = self.slot_b
        if not slot.select_token(token.monitor_type, token.index):
            return False
        self.refresh()
        return True

    def activate(self):
        """Called when the panel is shown: the original starts polling here."""
        if self.auto_box.isChecked():
            self.status.setText(MONITOR_STATUS["running"])
            self.status.setStyleSheet("color: #3fb950;")
            self.timer.setInterval(self.interval_value())
            self.timer.start()
        self.refresh()

    def deactivate(self):
        self.timer.stop()

    def refresh(self):
        """只重画两个槽。

        采集用时现在由采集线程读回来时报（apply_data），所以 refresh 不再把「画一遍
        两个槽用了几毫秒」写进状态条 —— 原文那个数是**读机器人**的用时。
        """
        self.slot_a.refresh()
        self.slot_b.refresh()

    # -- 采集（原文 monitor_worker.py + 控制器的定时轮询）-------------------
    def set_device(self, device, tool=None):
        """mainwindow 连上 / 断开机器人时通知一声；没设备就不去读。

        第 164 轮：连上时会把连接流程造好的那个网页工具（device.WebTool，
        原文的 FanucWebserverTool）一起传进来——面板就用它读，不再自己造一个
        网页对象；没传（断开、或别处调用）就照老样子在 _build_tool 里现造。
        """
        self.device = device
        self.tool = tool if device is not None else None   # 换了设备，上一个工具作废
        for slot in (self.slot_a, self.slot_b):
            slot.set_values({})
        if device is None:
            self.spent_ms = 0
            self.status.setText(MONITOR_STATUS_IDLE)
            self.status.setStyleSheet("")
            self._sync_spent_label()

    def _build_tool(self):
        """按当前设备造一个读入口（原文 MonitorWorker 里自己 new 那个工具）。

        读寄存器、读 IO 汇总页用的都是 HTTP 基本认证，凭的是设备里存的
        「HTTP 认证(Karel权限)」那对账号（device_dialog 里的 karel_user / karel_password）。
        第 164 轮起，连接流程交过来的那个工具就放在 self.tool 里，这里直接用它。
        """
        if self.device is None:
            return None
        if self.tool is None:
            import fanuc_registers
            import fanucweb
            web = fanucweb.WebServer(
                getattr(self.device, "ip", "") or "",
                getattr(self.device, "karel_user", "") or "",
                getattr(self.device, "karel_password", "") or "",
                getattr(self.device, "web_port", 80) or 80)
            self.tool = fanuc_registers.Registers(web)
        return self.tool

    def collect(self):
        """定时器每到一次：每个监控位起一个采集线程（同一类型不叠着跑）。

        线程各跑各的，回来才走 apply_data / apply_error，所以网络慢的时候界面不僵。
        """
        import monitorworker
        tool = self._build_tool()
        if tool is None or not self.auto_box.isChecked():
            return False
        started = False
        for slot in (self.slot_a, self.slot_b):
            kind = slot.current_type
            if not kind or kind in self.workers:
                continue
            definitions = (slot.custom_items
                           if kind == CUSTOM_MONITOR_TYPE else None)
            worker = monitorworker.MonitorWorker(tool, kind, definitions)
            worker.data_fetched.connect(self.apply_data)
            worker.error_occurred.connect(
                lambda message, kind=kind: self.apply_error(kind, message))
            worker.finished.connect(
                lambda kind=kind: self.workers.pop(kind, None))
            self.workers[kind] = worker
            worker.start()
            started = True
        return started

    def apply_data(self, kind, data, duration):
        """MonitorWorker.data_fetched：值填进显示这个类型的槽，用时写状态条。"""
        records = monitor_records_from(kind, data)
        for slot in (self.slot_a, self.slot_b):
            if slot.current_type == kind:
                slot.set_records(records)
        self.spent_ms = int(duration or 0)
        self.status.setText("%s  %d ms" % (MONITOR_STATUS["done"], self.spent_ms))
        self.status.setStyleSheet("color: %s;" % duration_colour(self.spent_ms))
        self._sync_spent_label()

    def apply_error(self, kind, message):
        """MonitorWorker.error_occurred：错话照原文摆在状态条上，值保持 '--'。"""
        self.spent_ms = 0
        self.status.setText("%s  %s" % (MONITOR_STATUS["failed"], message))
        self.status.setStyleSheet(
            "color: %s;" % MONITOR_DURATION_COLOURS["slow"])
        self._sync_spent_label()


# ------------------------------------------------------------------ assistant

# The AI 助手 panel lives in its own module; it was rebuilt from the
# original's app/ui/components/agent_panel.py (LS Code.exe 0x204681).
from agentpanel import AgentPanel  # noqa: E402,F401
