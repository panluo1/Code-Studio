# -*- coding: utf-8 -*-
"""自定义监控项（变量监控位里的「添加监控项」）。

全部取自原程序的三个模块，常量池逐条对过：

* ``app/core/monitor_variables.py``（PYZ 内偏移 710198，3616 字节）：
  ``VARIABLE_MONITOR_TYPE = "变量监控"``、``CUSTOM_MONITOR_TYPE = "自定义监控"``、
  缓存文件名 ``"monitor_variables.json"``、``MONITOR_ITEM_TYPES`` 的 13 组 (类型码, 名称)、
  以及 ``normalize_monitor_item`` / ``monitor_item_key`` / ``monitor_item_label`` /
  ``normalize_monitor_items`` / ``load_monitor_items`` / ``save_monitor_items``。
* ``app/ui/components/monitor_parts/monitor_variable_dialog.py``（1980069，3948 字节）：
  ``MonitorItemDialog`` 的标题（'编辑监控项' / '添加监控项'）、表单标签
  （'监控类型' / '序号' / '文件名' / '变量名' / '备注'）、占位文字
  （'请输入大于 0 的整数，例如：15' / '请输入文件名' / '请输入变量名，例如：$KAREL_ENB' / '选填'）、
  序号正则 ``[1-9][0-9]*``、文件名默认 ``*SYSTEM*``、PR 的提示
  'PR 目前支持查看序号和注释，暂不支持读取位置坐标。'、按钮 '添加' / '保存' / '取消'、
  对话框最小宽 440。
* ``app/ui/components/monitor_parts/monitor_variable_management.py``（1984017，4499 字节）：
  保存失败 '保存失败' / '无法保存自定义监控配置：…'、新增 '已新增' / '监控项已添加。'、
  更新 '已保存' / '监控项已更新。'、移除 '已移除' / '监控项已移除。'、
  编辑时已不存在 '无法编辑' / '该监控项已不存在。'、移除确认
  '移除监控项' / '确认从自定义监控中移除 X 吗？' / '移除' / '取消'，信息条 1500 ms。

落盘位置：``<设置目录>/monitor_variables.json``（复刻的设置目录见 config.config_dir）；
原程序同样把这份文件放在它的缓存目录里，文件名一模一样。
"""

import json
import os

from PyQt5.QtCore import QRegExp, Qt
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QVBoxLayout)

import config

# ---- 原程序 monitor_variables.py 的常量 ---------------------------------
VARIABLE_MONITOR_TYPE = "变量监控"
CUSTOM_MONITOR_TYPE = "自定义监控"
CACHE_NAME = "monitor_variables.json"

MONITOR_ITEM_TYPES = (
    ("R", "数值寄存器"),
    ("PR", "位置寄存器"),
    ("SR", "字符串寄存器"),
    ("DI", "数字输入信号"),
    ("DO", "数字输出信号"),
    ("GI", "组输入信号"),
    ("GO", "组输出信号"),
    ("UI", "外部专用输入信号"),
    ("UO", "外部专用输出信号"),
    ("F", "标志"),
    ("RI", "机器人输入信号"),
    ("RO", "机器人输出信号"),
    ("VAR", "变量"),
)
ITEM_TYPES = tuple(key for key, _label in MONITOR_ITEM_TYPES)
TYPE_LABELS = dict(MONITOR_ITEM_TYPES)
VARIABLE_ITEM_TYPE = "VAR"
DEFAULT_PROGRAM = "*SYSTEM*"

# ---- 原程序 monitor_variable_dialog.py 的常量 ---------------------------
TITLE_EDIT = "编辑监控项"
TITLE_ADD = "添加监控项"
LABEL_TYPE = "监控类型"
LABEL_INDEX = "序号"
LABEL_PROGRAM = "文件名"
LABEL_VARIABLE = "变量名"
LABEL_COMMENT = "备注"
PLACEHOLDER_INDEX = "请输入大于 0 的整数，例如：15"
PLACEHOLDER_PROGRAM = "请输入文件名"
PLACEHOLDER_VARIABLE = "请输入变量名，例如：$KAREL_ENB"
PLACEHOLDER_COMMENT = "选填"
INDEX_RE = "[1-9][0-9]*"
COMMENT_MAX = 64                            # 备注不会长过一行
TYPE_HINT = ""                              # 非位置寄存器时提示为空
PR_HINT = "PR 目前支持查看序号和注释，暂不支持读取位置坐标。"
SAVE_TEXT = "保存"
ADD_TEXT = "添加"
CANCEL_TEXT = "取消"
MIN_WIDTH = 440                             # widget.setMinimumWidth(440)
MARGINS = (10, 15)
INDEX_DEFAULT = "1"

# ---- 原程序 monitor_variable_management.py 的常量 -----------------------
INFO_SAVE_FAILED_TITLE = "保存失败"
INFO_SAVE_FAILED = "无法保存自定义监控配置：%s"
INFO_ADDED_TITLE = "已新增"
INFO_ADDED = "监控项已添加。"
INFO_SAVED_TITLE = "已保存"
INFO_SAVED = "监控项已更新。"
INFO_REMOVED_TITLE = "已移除"
INFO_REMOVED = "监控项已移除。"
INFO_EDIT_GONE_TITLE = "无法编辑"
INFO_EDIT_GONE = "该监控项已不存在。"
INFO_MS = 1500
REMOVE_TITLE = "移除监控项"
REMOVE_TEXT = "确认从自定义监控中移除 "
REMOVE_TEXT_TAIL = " 吗？"
REMOVE_OK = "移除"
REMOVE_CANCEL = "取消"


# ---------------------------------------------------------------- the data
def item_path(path=None):
    """Where the list lives: ``<settings folder>/monitor_variables.json``."""
    if path:
        return path
    return os.path.join(config.config_dir(), CACHE_NAME)


def normalize_monitor_item(definition):
    """The original's normalize_monitor_item (monitor_variables.py line 41)."""
    if not isinstance(definition, dict):
        definition = {}
    item_type = str(definition.get("type") or VARIABLE_ITEM_TYPE).strip().upper()
    if item_type not in TYPE_LABELS:
        item_type = VARIABLE_ITEM_TYPE
    if item_type == VARIABLE_ITEM_TYPE:
        return {
            "type": VARIABLE_ITEM_TYPE,
            "prog_name": str(definition.get("prog_name") or "").strip(),
            "var_name": str(definition.get("var_name") or "").strip(),
            "comment": str(definition.get("comment") or "").strip(),
        }
    text = str(definition.get("index", 1)).strip()
    try:
        index = int(text) if (text.isascii() and text.isdecimal()) else 1
    except ValueError:
        index = 1
    return {"type": item_type, "index": index,
            "comment": str(definition.get("comment") or "").strip()}


def variable_definition_key(definition):
    """Program and variable name, compared without case."""
    return (str(definition.get("prog_name") or "").strip().casefold(),
            str(definition.get("var_name") or "").strip().casefold())


def monitor_item_key(definition):
    """Two items are the same when their keys match (monitor_variables.py line 80)."""
    item = normalize_monitor_item(definition)
    if item["type"] == VARIABLE_ITEM_TYPE:
        return (VARIABLE_ITEM_TYPE,) + variable_definition_key(item)
    return (item["type"], item["index"])


def monitor_item_label(definition):
    """'R[3]' for a register, 'PROG · $VAR' for a variable (line 89)."""
    item = normalize_monitor_item(definition)
    if item["type"] == VARIABLE_ITEM_TYPE:
        return "%s · %s" % (item.get("prog_name", ""), item.get("var_name", ""))
    return "[%d]" % item.get("index", 1)


def monitor_item_id(definition):
    """A stable string for widget keys (line 98)."""
    item = normalize_monitor_item(definition)
    if item["type"] == VARIABLE_ITEM_TYPE:
        parts = (VARIABLE_ITEM_TYPE,) + variable_definition_key(item)
    else:
        parts = (item["type"], item["index"])
    return ":".join(str(part) for part in parts)


def normalize_monitor_items(definitions):
    """Drop duplicates, keep the order (line 107)."""
    items = []
    seen = set()
    for definition in definitions or []:
        item = normalize_monitor_item(definition)
        key = monitor_item_key(item)
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    return items


def load_monitor_items(path=None):
    """Read the list; a missing or broken file is an empty list."""
    target = item_path(path)
    try:
        with open(target, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    if isinstance(data, dict):
        data = data.get("items") or []
    return normalize_monitor_items(data if isinstance(data, list) else [])


def save_monitor_items(items, path=None):
    """Write the list atomically, one item per line."""
    target = item_path(path)
    folder = os.path.dirname(target)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    temporary = target + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(normalize_monitor_items(items), handle,
                  ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(temporary, target)
    return target


def describe_type(item_type):
    """'数值寄存器 (R)' — what the type combo shows."""
    return "%s (%s)" % (TYPE_LABELS.get(item_type, item_type), item_type)


# ---------------------------------------------------------------- the dialog
class MonitorItemDialog(QDialog):
    """MonitorItemDialog: one custom item, form switches with the type."""

    def __init__(self, definition=None, existing_definitions=None, parent=None):
        super(MonitorItemDialog, self).__init__(parent)
        self._definition = normalize_monitor_item(definition) if definition else None
        self._existing = list(existing_definitions or [])
        self.setWindowTitle(TITLE_EDIT if self._definition else TITLE_ADD)
        self.setMinimumWidth(MIN_WIDTH)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(MARGINS[0], MARGINS[1], MARGINS[0], MARGINS[1])
        outer.setSpacing(MARGINS[1])

        head = QHBoxLayout()
        title = QLabel(self.windowTitle())
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setToolTip("关闭")
        close.setFixedSize(24, 24)
        close.setObjectName("DialogClose")
        close.clicked.connect(self.reject)
        head.addWidget(close)
        outer.addLayout(head)

        frame = QFrame()
        frame.setObjectName("DialogBody")          # 主题里唯一有样式的对话框框体
        form = QVBoxLayout(frame)
        form.setContentsMargins(10, 12, 10, 12)
        form.setSpacing(8)
        outer.addWidget(frame)

        self.comboType = QComboBox()
        for item_type in ITEM_TYPES:
            self.comboType.addItem(describe_type(item_type), userData=item_type)

        self.indexLabel = QLabel(LABEL_INDEX + ":")
        self.indexEdit = QLineEdit()
        self.indexEdit.setPlaceholderText(PLACEHOLDER_INDEX)
        self.indexEdit.setValidator(QRegExpValidator(QRegExp("^%s$" % INDEX_RE)))
        self.programLabel = QLabel(LABEL_PROGRAM + ":")
        self.programEdit = QLineEdit(DEFAULT_PROGRAM)
        self.programEdit.setPlaceholderText(PLACEHOLDER_PROGRAM)
        self.programEdit.setClearButtonEnabled(True)
        self.variableLabel = QLabel(LABEL_VARIABLE + ":")
        self.variableEdit = QLineEdit()
        self.variableEdit.setPlaceholderText(PLACEHOLDER_VARIABLE)
        self.variableEdit.setClearButtonEnabled(True)
        self.commentLabel = QLabel(LABEL_COMMENT + ":")
        self.commentEdit = QLineEdit()
        self.commentEdit.setPlaceholderText(PLACEHOLDER_COMMENT)
        self.commentEdit.setMaxLength(COMMENT_MAX)
        self.commentEdit.setClearButtonEnabled(True)
        self.hintLabel = QLabel(TYPE_HINT)
        self.hintLabel.setObjectName("Dim")
        self.hintLabel.setWordWrap(True)

        rows = ((LABEL_TYPE, self.comboType),
                (LABEL_INDEX, self.indexEdit),
                (LABEL_PROGRAM, self.programEdit),
                (LABEL_VARIABLE, self.variableEdit),
                (LABEL_COMMENT, self.commentEdit))
        self._labels = {}
        for caption, widget in rows:
            row = QHBoxLayout()
            label = QLabel(caption + ":")
            label.setFixedWidth(64)
            row.addWidget(label)
            row.addWidget(widget, 1)
            form.addLayout(row)
            self._labels[widget] = label
        form.addWidget(self.hintLabel)

        self.hint = QLabel("")
        self.hint.setObjectName("Dim")
        self.hint.setStyleSheet("color: #ff7b72;")
        outer.addWidget(self.hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(CANCEL_TEXT)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.save_button = QPushButton(SAVE_TEXT if self._definition else ADD_TEXT)
        self.save_button.setObjectName("Primary")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._on_accept)
        buttons.addWidget(self.save_button)
        outer.addLayout(buttons)

        self.comboType.currentIndexChanged.connect(self._on_type_changed)
        self._fill_from(self._definition)
        self._on_type_changed()

    # -- form --------------------------------------------------------------
    def _fill_from(self, definition):
        if not definition:
            self.indexEdit.setText(INDEX_DEFAULT)
            return
        item_type = definition.get("type", VARIABLE_ITEM_TYPE)
        index = self.comboType.findData(item_type)
        if index >= 0:
            self.comboType.blockSignals(True)
            self.comboType.setCurrentIndex(index)
            self.comboType.blockSignals(False)
        if item_type == VARIABLE_ITEM_TYPE:
            self.programEdit.setText(definition.get("prog_name") or DEFAULT_PROGRAM)
            self.variableEdit.setText(definition.get("var_name") or "")
        else:
            self.indexEdit.setText(str(definition.get("index") or 1))
        self.commentEdit.setText(definition.get("comment") or "")

    def _on_type_changed(self, *_args):
        item_type = self.comboType.currentData()
        variable = item_type == VARIABLE_ITEM_TYPE
        for widget in (self.indexEdit,):
            widget.setVisible(not variable)
            self._labels[widget].setVisible(not variable)
        for widget in (self.programEdit, self.variableEdit):
            widget.setVisible(variable)
            self._labels[widget].setVisible(variable)
        self.hintLabel.setText(PR_HINT if item_type == "PR" else TYPE_HINT)
        self.hintLabel.setVisible(bool(self.hintLabel.text()))

    # -- result ------------------------------------------------------------
    def get_data(self):
        """MonitorItemDialog.get_data (source line 63)."""
        item_type = self.comboType.currentData()
        if item_type == VARIABLE_ITEM_TYPE:
            return normalize_monitor_item({
                "type": VARIABLE_ITEM_TYPE,
                "prog_name": self.programEdit.text().strip(),
                "var_name": self.variableEdit.text().strip(),
                "comment": self.commentEdit.text().strip(),
            })
        return normalize_monitor_item({
            "type": item_type,
            "index": self.indexEdit.text().strip(),
            "comment": self.commentEdit.text().strip(),
        })

    def _validate(self):
        """Empty fields and repeats are refused here, not after saving."""
        data = self.get_data()
        if data["type"] == VARIABLE_ITEM_TYPE:
            if not data.get("prog_name") or not data.get("var_name"):
                self.hint.setText("请填写文件名与变量名。")
                return False
            if not data["var_name"].startswith("$"):
                self.hint.setText("变量名通常以 $ 开头，例如：$KAREL_ENB。")
                return False
        key = monitor_item_key(data)
        current = monitor_item_key(self._definition) if self._definition else None
        for existing in self._existing:
            if monitor_item_key(existing) == key and key != current:
                self.hint.setText("这个监控项已经在列表里了。")
                return False
        self.hint.setText("")
        return True

    def _on_accept(self):
        if self._validate():
            self.accept()


class RemoveItemDialog(QDialog):
    """The original's MessageBox: 移除监控项 / 确认从自定义监控中移除 X 吗？"""

    def __init__(self, label, parent=None):
        super(RemoveItemDialog, self).__init__(parent)
        self.setWindowTitle(REMOVE_TITLE)
        self.setMinimumWidth(360)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(12)
        title = QLabel(REMOVE_TITLE)
        title.setObjectName("DialogTitle")
        outer.addWidget(title)
        question = QLabel(REMOVE_TEXT + label + REMOVE_TEXT_TAIL)
        question.setWordWrap(True)
        outer.addWidget(question)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(REMOVE_CANCEL)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        remove = QPushButton(REMOVE_OK)
        remove.setObjectName("Primary")
        remove.setDefault(True)
        remove.clicked.connect(self.accept)
        buttons.addWidget(remove)
        outer.addLayout(buttons)
