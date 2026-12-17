# -*- coding: utf-8 -*-
"""语法规则编辑器 — rebuilt from the original's app/ui/syntax_rule_dialog.py.

Where every value comes from (module file offsets inside the original's PYZ):

  app/ui/syntax_rule_data.py   off 0x246D38 (2,387,256)
      DEFAULT_CATEGORY_MAP, FRIENDLY_RULE_NAMES, PRIORITY_RULE_KEYS,
      load_syntax_data, category_maps, ordered_definition_keys,
      available_rule_items, friendly_rule_name, update_rule_fields
  app/ui/syntax_rule_dialog.py off 0x2479F9 (2,390,521)
      SyntaxRulesDialog: _initUI, _initLeftPanel, _initRightPanel,
      refreshList, addItem, deleteItem, copyItem, onSaveClicked

The rule data itself is the original's own config/fanuc_syntax.json (22,060
bytes: 7 categories, 125 rules, 5 definitions).  The rebuild keeps it beside
the program at the same relative path, so saving here writes exactly the file
the original would write.

The original paints its results into an InfoBar widget and animates the right
pane with a smooth scroll area; the rebuild uses a plain message line under the
list (see 21.4).
"""

import copy
import io
import json
import os, titletexts

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSpinBox, QSplitter, QTextEdit,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import theme

# --------------------------------------------------------------------------
# real values, straight out of the two modules above
# --------------------------------------------------------------------------
RULE_FILE = os.path.join("config", "fanuc_syntax.json")

# 数据层（原文 app/ui/syntax_rule_data.py）从第 107 轮起单独一个模块：
# 3 张常量表与 6 个纯函数都在 app/syntaxruledata.py 里，这里只把名字转出去，
# 早先的调用方（syntaxrules.category_maps 之类）照旧能用。
import syntaxruledata
from syntaxruledata import (
    DEFAULT_CATEGORY_MAP,
    FRIENDLY_RULE_NAMES,
    PRIORITY_RULE_KEYS,
    available_rule_items,
    category_maps,
    friendly_rule_name,
    ordered_definition_keys,
    update_rule_fields,
)

TITLE = "语法规则编辑器"                      # 原有标题
SIZE = (900, 600)                             # resize(900, 600)
LIST_WIDTH = 250                              # tree.setFixedWidth(250)
SEARCH_PLACEHOLDER = "搜索..."
RULE_SEARCH_PLACEHOLDER = "搜索规则..."
FIELD_LABELS = (
    "所属分类 (Category) *",
    "标签 (Label) *",
    "描述 (Description)",
    "插入代码 (Insert Code) *",
    "类型 (Type)",
    "参数规则 (Arg Rule)",
    "订购选项 (Option)",
    "补全优先级 (Priority)",
    "光标偏移 (Offset)",
    "配对标签 (Pair)",
)
PLACEHOLDERS = {
    "label": "例如: IF",
    "desc": "例如: 条件判断",
    "insert": "例如: IF (${1:...}) THEN\n  $0\n  ENDIF",
    "option": "选项编号，例如: J643",
    "pair": "例如: ENDIF",
    "priority": "0 表示不设置优先级，1-10 越大越靠前",
}
HINTS = (
    "提示: 使用 ${1:default} 定义占位符，$0 为最终光标位置",
    "提示: 该指令如果是订购选项特有指令，可以输入对应选项编号，\n"
    "为后续没有该选项的机器人做纠错功能。",
    "提示: 排序规则为“完整匹配 > 优先级 > 原始顺序”。\n"
    "完整匹配永远优先；Priority 可填 1-10，数值越大越靠前；0 表示不设置。",
)
TYPE_ITEMS = (
    "",
    "logic (逻辑)",
    "logic_start (逻辑开始 - 如 IF)",
    "logic_part (逻辑部分 - 如 THEN)",
    "block_start (块开始 - 如 FOR)",
    "block_mid (块中间 - 如 ELSE)",
    "block_end (块结束 - 如 ENDIF)",
    "command (普通指令)",
    "jump (跳转 - 如 JMP)",
    "label (标签定义 - 如 LBL)",
    "call (调用 - 如 CALL)",
    "snippet (代码片段)",
    "keyword (关键词)",
)
ADD_TEXT = "添加"
DELETE_TEXT = "删除"
COPY_TEXT = "复制"
EXPAND_TEXT = "全部展开"
COLLAPSE_TEXT = "全部折叠"
SAVE_TEXT = "保存"
CANCEL_TEXT = "取消"
CLOSE_TIP = "关闭"

INSERT_HEIGHT = 100                           # insertEdit.setFixedHeight(100)
PRIORITY_RANGE = (0, 10)
PRIORITY_DEFAULT = 0
OFFSET_RANGE = (-100, 100)                     # 常量池里的 -100
INSERT_INDENT = 4                              # json.dump(..., indent=4)

NEW_ITEM = {                                   # addItem 的常量池
    "category": "logic",
    "label": "这是一个命令示意",
    "desc": "关于各参数配置，请参考现有的指令",
    "insert": "TEST ${1:参数1}=${2:参数2}",
}
COPY_SUFFIX = "_Copy"

DELETE_TITLE = "确认删除"
DELETE_TEXT_TEMPLATE = "确定要删除指令 '%s' 吗？此操作不可撤销。"
LOAD_ERROR_TITLE = titletexts.TITLE_ERROR
LOAD_ERROR_TEMPLATE = "加载配置文件失败: %s"
SAVE_ERROR_TEMPLATE = "保存语法配置失败: %s"
SAVE_OK_TITLE = "保存成功"
SAVE_OK_BODY = "语法规则已热重载完成"
SAVE_BUSY_TITLE = "正在保存"
SAVE_BUSY_BODY = "正在保存配置并执行热重载..."
MISSING_CATEGORY = "缺少分类"
ARG_RULE_SEP = "|"                             # loadForm 按 "|" 拆 arg_rule


# --------------------------------------------------------------------------
# data helpers (app/ui/syntax_rule_data.py)
# --------------------------------------------------------------------------
def rule_file_path(root=None):
    """config/fanuc_syntax.json, looked up beside the program."""
    base = root or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, RULE_FILE)


def load_syntax_data(path=None):
    """Read the rule file; anything that isn't an object is an error.

    真正的读法搬进了 app/syntaxruledata.py（原文第 34 行那个函数）：入参是必填的，
    用 `Path(path).open("r", encoding="utf-8")` 读，根节点不是对象就抛
    `ValueError("语法配置根节点必须是对象")`。这里只补一个「不给路径就用自己目录下
    那份」的默认值 —— 原文对话框里传的是固定的相对路径，复刻可能从别处启动。
    """
    return syntaxruledata.load_syntax_data(path or rule_file_path())


def save_syntax_data(data, path=None):
    """Write the rule file the way the original writes it.

    The shipped config/fanuc_syntax.json is exactly json.dump(indent=4,
    ensure_ascii=False) with CRLF line endings (22,060 bytes, 778 of them
    \r\n): dumping this shape back reproduces it to within a byte, so the
    file stays the one the original itself would write.
    """
    target = path or rule_file_path()
    folder = os.path.dirname(target)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with io.open(target, "w", encoding="utf-8", newline="\r\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=INSERT_INDENT)


def category_maps(data):
    """(显示名 -> 键名, 键名 -> 显示名)；文件里没有 categories 就退回内置那 7 对。

    第 107 轮起实体在 app/syntaxruledata.py（原文第 43 行），这里只留个同名转发，
    免得早先按 `syntaxrules.category_maps` 写的调用方要改。
    """
    return syntaxruledata.category_maps(data)


def ordered_definition_keys(definitions):
    """先排那 4 种常用参数规则，其余按键名排。实体在 app/syntaxruledata.py。"""
    return syntaxruledata.ordered_definition_keys(definitions)


def friendly_rule_name(key):
    return syntaxruledata.friendly_rule_name(key)


def available_rule_items(definitions):
    """[(key, 显示名)] for the 参数规则 checkboxes."""
    return syntaxruledata.available_rule_items(definitions)


def update_rule_fields(data, *, label, description, insert, type_text, option,
                       priority, offset, pair):
    """写一条规则的字段；空的可选字段删掉，不留在文件里。

    跟原文一样是**关键字专用、没有默认值**（原文 `kwonly_arg_count = 8`），
    所以调用方必须逐个写名字。实体在 app/syntaxruledata.py（第 68 行）。
    """
    return syntaxruledata.update_rule_fields(
        data,
        label=label,
        description=description,
        insert=insert,
        type_text=type_text,
        option=option,
        priority=priority,
        offset=offset,
        pair=pair,
    )


def seed_from_catalogue():
    """Build the same shape from the rebuild's own catalogue.

    Only used when config/fanuc_syntax.json is missing, so the editor still
    opens on a copy of the program that never shipped that file.
    """
    import syntax_data

    names = {
        "动作指令": ("动作指令 (Motion)", "motion"),
        "程序逻辑": ("程序逻辑 (Logic)", "logic"),
        "IO 信号": ("IO 信号 (IO Signals)", "io"),
        "寄存器与数据": ("寄存器与数据 (Registers)", "registers"),
        "修饰符": ("修饰符 (Modifiers)", "modifiers"),
        "辅助与注释": ("辅助与注释 (Aux & Comments)", "comments"),
        "其他指令": ("其他指令 (Others)", "others"),
    }
    data = {"categories": {}, "definitions": {}}
    for chinese, (display, key) in names.items():
        data["categories"][display] = key
        data[key] = []
    for head, chinese, label, insert in syntax_data.CATALOGUE:
        key = "others"
        for short, _pair in names.items():
            if str(chinese).startswith(short):
                key = names[short][1]
                break
        data[key].append({"label": head, "desc": label, "insert": insert})
    data["definitions"] = {
        "int": r"-?\d+",
        "indirect": r"\[[^\]]+\]",
        "pr_idx": r"PR\s*\[\s*\d+\s*\]",
        "label_def": r"LBL\s*\[\s*\d+\s*\]",
        "int_comment": r"!.*",
    }
    return data


# --------------------------------------------------------------------------
# the dialog
# --------------------------------------------------------------------------
class SyntaxRulesDialog(QDialog):
    """Left: the rule tree.  Right: the form for the selected rule."""

    rules_saved = pyqtSignal(dict)                  # 复刻新增：热重载用
    message = pyqtSignal(str)                       # 复刻新增：InfoBar 替代

    def __init__(self, dark=True, path=None, parent=None):
        super().__init__(parent)
        self.dark = bool(dark)
        self.path = path or rule_file_path()
        self.current = None                          # (category key, index)
        self.data = {}
        self.forward = {}
        self.backward = {}
        self._loading = False
        self._refreshing = False

        self.setWindowTitle(TITLE)
        self.resize(*SIZE)
        self.setMinimumSize(720, 480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        try:
            self.data = load_syntax_data(self.path)
        except (IOError, OSError, ValueError):
            self.data = seed_from_catalogue()
        self.forward, self.backward = category_maps(self.data)

        self._build_ui()
        self.refresh_list()

    # -- layout -----------------------------------------------------------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel(TITLE)
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        outer.addLayout(head)

        body = QSplitter(Qt.Horizontal)
        body.setChildrenCollapsible(False)
        body.setHandleWidth(6)
        left = self._build_left_panel()
        left.setMinimumWidth(180)
        body.addWidget(left)
        body.addWidget(self._build_right_panel())
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)
        outer.addWidget(body, 1)

        footer = QHBoxLayout()
        self.message_label = QLabel("")
        self.message_label.setObjectName("Dim")
        footer.addWidget(self.message_label, 1)
        self.save_button = QPushButton(SAVE_TEXT)
        self.save_button.setObjectName("Primary")
        self.save_button.clicked.connect(self.save)
        footer.addWidget(self.save_button)
        self.cancel_button = QPushButton(CANCEL_TEXT)
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        outer.addLayout(footer)

    def _build_left_panel(self):
        panel = QFrame()
        panel.setObjectName("DialogBody")
        column = QVBoxLayout(panel)
        column.setContentsMargins(8, 8, 8, 8)
        column.setSpacing(6)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(SEARCH_PLACEHOLDER)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.refresh_list)
        column.addWidget(self.search_edit)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self._on_selection_changed)
        column.addWidget(self.tree, 1)

        first = QHBoxLayout()
        first.setSpacing(4)
        self.add_button = QPushButton(ADD_TEXT)
        self.add_button.clicked.connect(self.add_item)
        self.delete_button = QPushButton(DELETE_TEXT)
        self.delete_button.clicked.connect(self.delete_item)
        self.copy_button = QPushButton(COPY_TEXT)
        self.copy_button.clicked.connect(self.copy_item)
        for button in (self.add_button, self.delete_button, self.copy_button):
            first.addWidget(button)
        column.addLayout(first)

        second = QHBoxLayout()
        second.setSpacing(4)
        self.expand_button = QPushButton(EXPAND_TEXT)
        self.expand_button.clicked.connect(self.tree.expandAll)
        self.collapse_button = QPushButton(COLLAPSE_TEXT)
        self.collapse_button.clicked.connect(self.tree.collapseAll)
        second.addWidget(self.expand_button)
        second.addWidget(self.collapse_button)
        column.addLayout(second)
        return panel

    def _build_right_panel(self):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setObjectName("rightWidget")
        grid = QGridLayout(inner)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.category_combo = QComboBox()
        for label in self.forward:
            self.category_combo.addItem(label, self.forward[label])
        self.category_combo.currentIndexChanged.connect(self.save_form)

        self.label_edit = QLineEdit()
        self.label_edit.setPlaceholderText(PLACEHOLDERS["label"])
        self.label_edit.textChanged.connect(self.save_form)

        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText(PLACEHOLDERS["desc"])
        self.desc_edit.textChanged.connect(self.save_form)

        self.insert_edit = QTextEdit()
        self.insert_edit.setPlaceholderText(PLACEHOLDERS["insert"])
        self.insert_edit.setFixedHeight(INSERT_HEIGHT)
        self.insert_edit.textChanged.connect(self.save_form)

        self.type_combo = QComboBox()
        for item in TYPE_ITEMS:
            self.type_combo.addItem(item, item)
        self.type_combo.currentIndexChanged.connect(self.save_form)

        self.option_edit = QLineEdit()
        self.option_edit.setPlaceholderText(PLACEHOLDERS["option"])
        self.option_edit.textChanged.connect(self.save_form)

        self.priority_spin = QSpinBox()
        self.priority_spin.setRange(*PRIORITY_RANGE)
        self.priority_spin.setValue(PRIORITY_DEFAULT)
        self.priority_spin.setToolTip(PLACEHOLDERS["priority"])
        self.priority_spin.valueChanged.connect(self.save_form)

        self.offset_spin = QSpinBox()
        self.offset_spin.setRange(*OFFSET_RANGE)
        self.offset_spin.valueChanged.connect(self.save_form)

        self.pair_edit = QLineEdit()
        self.pair_edit.setPlaceholderText(PLACEHOLDERS["pair"])
        self.pair_edit.textChanged.connect(self.save_form)

        rows = (
            (0, FIELD_LABELS[0], self.category_combo),
            (1, FIELD_LABELS[1], self.label_edit),
            (2, FIELD_LABELS[2], self.desc_edit),
            (3, FIELD_LABELS[3], self.insert_edit),
            (4, FIELD_LABELS[4], self.type_combo),
            (6, FIELD_LABELS[6], self.option_edit),
            (7, FIELD_LABELS[7], self.priority_spin),
            (8, FIELD_LABELS[8], self.offset_spin),
            (9, FIELD_LABELS[9], self.pair_edit),
        )
        for row, text, widget in rows:
            label = QLabel(text)
            grid.addWidget(label, row, 0)
            grid.addWidget(widget, row, 1)

        # 参数规则：可选的勾选框，键就是 definitions 里的名字
        self.arg_checks = []
        arg_box = QFrame()
        arg_box.setObjectName("DialogBody")
        arg_row = QHBoxLayout(arg_box)
        arg_row.setContentsMargins(6, 4, 6, 4)
        arg_row.setSpacing(10)
        for key, shown in available_rule_items(self.data.get("definitions")):
            box = QCheckBox(shown)
            box.setProperty("rule_key", key)
            box.toggled.connect(self.save_form)
            self.arg_checks.append(box)
            arg_row.addWidget(box)
        arg_row.addStretch(1)
        grid.addWidget(QLabel(FIELD_LABELS[5]), 5, 0)
        grid.addWidget(arg_box, 5, 1)

        for index, hint in enumerate(HINTS):
            note = QLabel(hint)
            note.setObjectName("Dim")
            note.setWordWrap(True)
            grid.addWidget(note, 10 + index, 0, 1, 2)

        grid.setRowStretch(13, 1)
        area.setWidget(inner)
        return area

    # -- list -------------------------------------------------------------
    def _on_selection_changed(self):
        """Remember which rule the tree is on, then fill the form with it."""
        if self._refreshing:
            return
        picked = self.tree.currentItem()
        data = picked.data(0, Qt.UserRole) if picked is not None else None
        if data and data[1] >= 0:
            self.current = (data[0], data[1])
            self.load_form()

    def refresh_list(self, *_args):
        """Rebuild the tree; a search shows every rule whose text matches."""
        word = self.search_edit.text().strip().lower() if hasattr(self, "search_edit") else ""
        keep = self.current
        self._refreshing = True
        self.tree.blockSignals(True)
        self.tree.clear()
        for display, key in self.forward.items():
            items = self.data.get(key) or []
            children = []
            if not isinstance(items, list):
                items = []
            for index, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                label = str(item.get("label", ""))
                desc = str(item.get("desc", ""))
                if word and word not in label.lower() and word not in desc.lower():
                    continue
                child = QTreeWidgetItem([("%s    %s" % (label, desc)).strip()])
                child.setData(0, Qt.UserRole, (key, index))
                child.setToolTip(0, str(item.get("insert", "")))
                children.append(child)
            if word and not children:
                continue
            top = QTreeWidgetItem([display])
            top.setData(0, Qt.UserRole, (key, -1))
            for child in children:
                top.addChild(child)
            self.tree.addTopLevelItem(top)
        self.tree.blockSignals(False)
        self._refreshing = False
        if keep:
            self.select_current()
        if word:
            self.tree.expandAll()

    def current_rule(self):
        """The (dict, key, index) the form is editing, or (None, None, None)."""
        if not self.current:
            return None, None, None
        key, index = self.current
        items = self.data.get(key) or []
        if not isinstance(items, list) or index < 0 or index >= len(items):
            return None, None, None
        return items[index], key, index

    # -- form -------------------------------------------------------------
    def load_form(self):
        item, key, index = self.current_rule()
        if item is None:
            self._clear_form()
            return
        self._loading = True
        try:
            position = self.category_combo.findData(key)
            self.category_combo.setCurrentIndex(max(0, position))
            self.label_edit.setText(str(item.get("label", "")))
            self.desc_edit.setText(str(item.get("desc", "")))
            self.insert_edit.setPlainText(str(item.get("insert", "")))
            kind = str(item.get("type", ""))
            index_of = self.type_combo.findData(kind) if kind else 0
            for row in range(self.type_combo.count()):
                if self.type_combo.itemData(row).split(" ")[0] == kind:
                    index_of = row
                    break
            self.type_combo.setCurrentIndex(max(0, index_of))
            self.option_edit.setText(str(item.get("option", "")))
            self.priority_spin.setValue(int(item.get("priority", PRIORITY_DEFAULT) or 0))
            self.offset_spin.setValue(int(item.get("offset", 0) or 0))
            self.pair_edit.setText(str(item.get("pair", "")))
            wanted = str(item.get("arg_rule", ""))
            for box in self.arg_checks:
                box.setChecked(box.property("rule_key") in wanted)
        finally:
            self._loading = False

    def _clear_form(self):
        self._loading = True
        try:
            self.label_edit.clear()
            self.desc_edit.clear()
            self.insert_edit.clear()
            self.type_combo.setCurrentIndex(0)
            self.option_edit.clear()
            self.priority_spin.setValue(PRIORITY_DEFAULT)
            self.offset_spin.setValue(0)
            self.pair_edit.clear()
            for box in self.arg_checks:
                box.setChecked(False)
        finally:
            self._loading = False

    def save_form(self, *_args):
        """Every edit lands in the data straight away (the original does this)."""
        if self._loading:
            return
        item, key, index = self.current_rule()
        if item is None:
            return
        label = self.label_edit.text().strip()
        if not label:
            return                                  # 标签是必填，空着就不存
        arg_rule = ARG_RULE_SEP.join(box.property("rule_key") for box in self.arg_checks
                                    if box.isChecked())
        update_rule_fields(
            item,
            label=label,
            description=self.desc_edit.text().strip(),
            insert=self.insert_edit.toPlainText(),
            type_text=self.type_combo.currentData() or "",
            option=self.option_edit.text(),
            priority=self.priority_spin.value(),
            offset=self.offset_spin.value(),
            pair=self.pair_edit.text(),
        )
        if arg_rule:
            item["arg_rule"] = arg_rule
        else:
            item.pop("arg_rule", None)
        wanted = self.category_combo.currentData()
        if wanted and wanted != key and isinstance(self.data.get(wanted), list):
            self.data[key].pop(index)
            self.data[wanted].append(item)
            self.current = (wanted, len(self.data[wanted]) - 1)
            self.refresh_list()
            self.load_form()
            return
        self._refresh_row(key, index)

    # -- buttons ----------------------------------------------------------
    def _selected_category(self):
        item, key, _index = self.current_rule()
        if key:
            return key
        picked = self.tree.currentItem()
        if picked is not None:
            data = picked.data(0, Qt.UserRole)
            if data:
                return data[0]
        return NEW_ITEM["category"]

    def add_item(self):
        key = self._selected_category()
        bucket = self.data.get(key)
        if not isinstance(bucket, list):
            bucket = []
            self.data[key] = bucket
        bucket.append({
            "label": NEW_ITEM["label"],
            "desc": NEW_ITEM["desc"],
            "insert": NEW_ITEM["insert"],
        })
        self.current = (key, len(bucket) - 1)
        self.refresh_list()
        self.select_current()
        self.load_form()

    def delete_item(self):
        item, key, index = self.current_rule()
        if item is None:
            return False
        answer = self._ask_delete(str(item.get("label", "")))
        if not answer:
            return False
        self.data[key].pop(index)
        self.current = None
        self.refresh_list()
        self._clear_form()
        return True

    def copy_item(self):
        item, key, index = self.current_rule()
        if item is None:
            return False
        bucket = self.data.get(key) or []
        clone = copy.deepcopy(item)
        clone["label"] = "%s%s" % (clone.get("label", ""), COPY_SUFFIX)
        bucket.insert(index + 1, clone)
        self.current = (key, index + 1)
        self.refresh_list()
        self.select_current()
        self.load_form()
        return True

    def _refresh_row(self, key, index):
        """Rename just this row, so typing doesn't rebuild the whole tree."""
        item, _key, _index = self.current_rule()
        if item is None:
            return
        text = ("%s    %s" % (item.get("label", ""), item.get("desc", ""))).strip()
        self._refreshing = True
        try:
            for row in range(self.tree.topLevelItemCount()):
                top = self.tree.topLevelItem(row)
                for child_row in range(top.childCount()):
                    child = top.child(child_row)
                    if child.data(0, Qt.UserRole) == (key, index):
                        child.setText(0, text)
                        return
        finally:
            self._refreshing = False

    def select_current(self):
        """Put the tree's selection back on self.current after a refresh."""
        if not self.current:
            return
        key, index = self.current
        self._refreshing = True
        try:
            for row in range(self.tree.topLevelItemCount()):
                top = self.tree.topLevelItem(row)
                if top.data(0, Qt.UserRole) != (key, -1):
                    continue
                top.setExpanded(True)
                for child_row in range(top.childCount()):
                    child = top.child(child_row)
                    if child.data(0, Qt.UserRole) == (key, index):
                        self.tree.setCurrentItem(child)
                        return
        finally:
            self._refreshing = False

    def _ask_delete(self, label):
        """复刻新增：原程序用 MessageBoxBase 问一句，这里用模态确认框代替。"""
        from PyQt5.QtWidgets import QMessageBox
        answer = QMessageBox.question(
            self, DELETE_TITLE, DELETE_TEXT_TEMPLATE % label,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return answer == QMessageBox.Yes

    # -- save -------------------------------------------------------------
    def save(self):
        """Write config/fanuc_syntax.json, then let the window hot-reload it."""
        self.message.emit("%s · %s" % (SAVE_BUSY_TITLE, SAVE_BUSY_BODY))
        try:
            save_syntax_data(self.data, self.path)
        except (IOError, OSError, TypeError, ValueError) as error:
            self.message_label.setText("%s · %s" % (SAVE_BUSY_TITLE,
                                                    SAVE_ERROR_TEMPLATE % error))
            self.message.emit(SAVE_ERROR_TEMPLATE % error)
            return False
        self.message_label.setText("%s · %s" % (SAVE_OK_TITLE, SAVE_OK_BODY))
        self.message.emit("%s · %s" % (SAVE_OK_TITLE, SAVE_OK_BODY))
        self.rules_saved.emit(self.data)
        return True

    def rule_count(self):
        return sum(len(self.data.get(key) or []) for key in self.backward)
