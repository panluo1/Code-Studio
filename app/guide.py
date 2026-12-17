"""工具 → TP转LS: the guide the original shows instead of a converter.

Read from `app/ui/components/toolbar.py` (module at file offset 0x24B731),
`Toolbar.showTpToLsGuide` at source line 488: the original opens a message box
titled `TP转LS` with a `前往` and a `取消` button, and `前往` opens the author's
web converter.

Two deliberate differences, both because this rebuild copies no brand names or
vendor links:

  * the sentences say "转换工具" instead of naming the author's site, and the
    author's contact address is gone;
  * `前往` would have nowhere to go, so the dialog has one `关闭` button.
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                             QVBoxLayout)

DIALOG_TITLE = "TP转LS"
GUIDE_TEXT = (
    "目前 TP 转 LS 的样本覆盖还不完整，转换功能仍在持续完善。直接内置到编辑器后，"
    "兼容性修复需要随软件一起发版，难以及时维护和升级。\n\n"
    "推荐先用你手边的转换工具（在线工具或脚本都行）把 TP 转成 LS，下载后把 LS 文件"
    "拖进编辑器，选择本地打开。\n\n"
    "如果转换失败，建议保留那份 TP 样本，方便以后补充适配。\n\n"
    "待样本覆盖更充分、转换功能稳定后，再考虑内置到编辑器。")
CLOSE_TEXT = "关闭"
DIALOG_WIDTH = 520


class TpToLsGuideDialog(QDialog):
    """`Toolbar.showTpToLsGuide` — one paragraph column, one button."""

    def __init__(self, parent=None):
        super(TpToLsGuideDialog, self).__init__(parent)
        self._drag_origin = None
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumWidth(DIALOG_WIDTH)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QFrame()
        body.setObjectName("DialogBody")
        outer.addWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel(DIALOG_TITLE)
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.closeButton = QPushButton("✕")
        self.closeButton.setObjectName("IconButton")
        self.closeButton.setToolTip(CLOSE_TEXT)
        self.closeButton.setFixedSize(26, 26)
        self.closeButton.clicked.connect(self.close)
        head.addWidget(self.closeButton)
        column.addLayout(head)

        text = QLabel(GUIDE_TEXT)
        text.setWordWrap(True)
        column.addWidget(text)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.closeFooterButton = QPushButton(CLOSE_TEXT)
        self.closeFooterButton.setObjectName("Primary")
        self.closeFooterButton.clicked.connect(self.accept)
        footer.addWidget(self.closeFooterButton)
        column.addLayout(footer)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPos() - self.frameGeometry().topLeft()
        super(TpToLsGuideDialog, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_origin)
        super(TpToLsGuideDialog, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_origin = None
        super(TpToLsGuideDialog, self).mouseReleaseEvent(event)
