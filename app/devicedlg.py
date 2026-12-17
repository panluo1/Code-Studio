"""The 设备连接 dialog, rebuilt from the original's app/ui/device_dialog.py.

Every label, placeholder, button, message and default below was read out of the
original's bundled bytecode (app\\ui\\device_dialog.py, file offset 0x2512F6 in
LS Code.exe).  MECHANICS.md §12 lists them with their line numbers.

What the dialog really does: it saves the robots you add, and pressing 连接 runs
an actual FTP login + write test and an HTTP request to the controller's web
server on a background thread (app/device.py).  A failure is shown as a failure.
"""

import json

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem,
                             QMessageBox, QPushButton, QScrollArea, QSpinBox,
                             QVBoxLayout, QWidget)

import device as devicemod
import maskdialog

# device_dialog.py:1 — the dialog's own title and the buttons' words
TITLE = "设备连接管理"
COPY_PREFIX = "_Copy"
CLIPBOARD_EMPTY = "剪贴板为空，请先复制"

# device_dialog.py:259 — the defaults addDeviceFromScan fills in
SCAN_DEVICE_NAME = "由扫描端口功能自动创建的设备"
SCAN_DEVICE_IP = "127.0.0.1"
SCAN_DEVICE_WEB_PORT = 80
SCAN_DEVICE_FTP_PORT = 21
# device_dialog.py:302 — showScanDeviceAddedTip, 4000 ms in the original
SCAN_ADDED_TITLE = "设备添加成功"
SCAN_ADDED_TEXT = "请点击连接按钮进行设备连接。"
SCAN_ADDED_TIP_MS = 4000

# 复刻新增，第 25 轮：原文 device_dialog.py:523 起的 _DETACHED_CONNECT_WORKERS。
# 关窗或点「取消连接」时后台连接线程可能还在跑，先把它从窗口上摘下来存进这个列表，
# 等它自己结束再清掉。不然窗口先被销毁、线程还在跑，Qt 遇到这种情况会直接中止程序：
# QThread: Destroyed while thread is still running。
_DETACHED_CONNECT_WORKERS = []


class DeviceConnectWorker(QThread):
    """device_connect_worker.py:176 — 设备连接后台线程，避免网络请求阻塞 UI。"""

    statusChanged = pyqtSignal(str)
    resultReady = pyqtSignal(dict)

    def __init__(self, config, allow_force_unlock=False, parent=None):
        super(DeviceConnectWorker, self).__init__(parent)
        self.device = config
        self.allow_force_unlock = bool(allow_force_unlock)
        self._cancelled = False

    def request_cancel(self):
        self._cancelled = True

    def is_cancelled(self):
        return self._cancelled

    def run(self):
        result = devicemod.connect_device(
            self.device,
            report=self.statusChanged.emit,
            should_cancel=self.is_cancelled,
            allow_force_unlock=self.allow_force_unlock)
        self.resultReady.emit(result)


def _section(text):
    label = QLabel(text)
    label.setObjectName("SectionTitle")
    return label


def _caption(text):
    label = QLabel(text)
    label.setObjectName("Faint")
    label.setWordWrap(True)
    return label


def _password():
    field = QLineEdit()
    field.setEchoMode(QLineEdit.Password)
    return field


class DeviceDialog(maskdialog.MaskDialogBase):
    """原文的 MessageBoxBase 孩子：一层盖住主窗口的遮罩 + 中间一块面板。

    第 35 轮（照原文 app/ui/device_dialog.py 的指令流）：这扇窗和设置窗是同一套外壳——
    基类 MessageBoxBase → MaskDialogBase，也就是「铺满主窗口的遮罩 + 里面一块面板」。
    面板尺寸是 __init__ 末尾的 self.widget.setMinimumWidth(800) /
    setMinimumHeight(600)，是**最小**尺寸、不是定死；遮罩色和投影本类一个都不覆盖，
    吃 MessageBoxBase 的默认值（黑 76；投影 60 / (0, 10) / 50）。
    """

    deviceConnected = pyqtSignal(object)

    def __init__(self, device_manager, parent=None, connected=None):
        super(DeviceDialog, self).__init__(parent)
        self.deviceManager = device_manager
        # device_dialog.py:__init__ 末尾那两行，量的是面板 self.widget，不是窗口
        self.widget.setMinimumWidth(800)
        self.widget.setMinimumHeight(600)

        self.connectWorker = None
        self.currentDevice = None
        self.connectedDevice = connected
        self.programNames = []
        self.robotVersion = ""
        self.ftpStatusOk = False

        # 原文 MessageBoxBase.__initLayout 摆的骨架：面板自己的 vBoxLayout 边距 0、
        # 行距 0，里面一上一下装两样——viewLayout（四边 24、行距 12）和底下的
        # buttonGroup（buttonLayout 也是四边 24、行距 12）。所以内容到按钮之间是
        # 24 + 24 两段留白，不是一行 spacing。
        panel = QVBoxLayout(self.widget)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(0)

        column = QVBoxLayout()
        column.setContentsMargins(24, 24, 24, 24)   # 原文 viewLayout
        column.setSpacing(12)
        self.viewLayout = column
        panel.addLayout(column, 1)

        # -- title row ----------------------------------------------------
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)         # 原文这一行没设边距
        title = QLabel(TITLE)
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.closeButton = QPushButton("✕")
        self.closeButton.setObjectName("IconButton")
        self.closeButton.setToolTip("关闭")
        self.closeButton.setFixedSize(26, 26)
        self.closeButton.clicked.connect(self.reject)
        head.addWidget(self.closeButton)
        column.addLayout(head)

        # -- 左栏列表 | 右栏表单 -------------------------------------------
        # 原文：contentFrame = QFrame(self) 装两栏，contentLayout 边距 (0, 10, 0, 0)、
        # 间距 20；左栏是一个 QWidget（leftWidget），两栏按 1 : 2 分宽，没有写死 200 px。
        self.contentFrame = QFrame(self.widget)
        body_row = QHBoxLayout(self.contentFrame)
        body_row.setContentsMargins(0, 10, 0, 0)    # device_dialog.py:__init__
        body_row.setSpacing(20)
        self.leftWidget = QWidget(self.contentFrame)
        left = QVBoxLayout(self.leftWidget)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(6)
        self.listWidget = QListWidget()
        self.listWidget.setObjectName("DeviceList")
        # 第 25 轮：原文的列表既没有这句提示，也没有双击改名这个功能，
        # 这句是复刻自己加的，删掉，免得让人白双击一场。
        self.listWidget.currentRowChanged.connect(self.onItemClicked)
        left.addWidget(self.listWidget, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        self.addButton = self._list_button("＋", " 添加新设备 ", self.addDevice)
        self.deleteButton = self._list_button("－", "删除选中设备", self.deleteDevice)
        self.copyButton = self._list_button("⧉", "复制设备", self.copyDevice)
        self.pasteButton = self._list_button("📋", "粘贴设备", self.pasteDevice)
        for button in (self.addButton, self.deleteButton,
                       self.copyButton, self.pasteButton):
            buttons.addWidget(button)
        buttons.addStretch(1)
        left.addLayout(buttons)
        body_row.addWidget(self.leftWidget, 1)      # 原文 addWidget(leftWidget, 1)

        self.scroll = QScrollArea(self.contentFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        # 第 25 轮：原文 device_dialog.py 给右栏这个滚动区写的是 ScrollBarAlwaysOff，
        # 表单从不横向滚动。
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; }"
                                  "QScrollArea > QWidget > QWidget"
                                  " { background: transparent; }")
        form = QWidget()
        self.formLayout = QVBoxLayout(form)
        self.formLayout.setContentsMargins(5, 0, 15, 0)    # 原文 rightLayout
        self.formLayout.setSpacing(10)
        self._build_form()
        self.formLayout.addStretch(1)
        self.scroll.setWidget(form)
        body_row.addWidget(self.scroll, 2)          # 原文 addWidget(rightScrollArea, 2)
        column.addWidget(self.contentFrame)         # 原文 viewLayout.addWidget(contentFrame)

        # -- 底部按钮（原文 buttonGroup → buttonLayout）-----------------------
        self.buttonGroup = QFrame(self.widget)
        self.buttonGroup.setObjectName("buttonGroup")
        footer = QHBoxLayout(self.buttonGroup)
        footer.setContentsMargins(24, 24, 24, 24)   # 原文 buttonLayout
        footer.setSpacing(12)
        self.buttonLayout = footer
        self.hint = QLabel("")
        self.hint.setObjectName("Faint")
        footer.addWidget(self.hint)
        footer.addStretch(1)
        self.yesButton = QPushButton("连接")
        self.yesButton.setObjectName("Primary")
        self.yesButton.setMinimumWidth(88)
        self.yesButton.clicked.connect(self.onConnectClicked)
        footer.addWidget(self.yesButton)
        self.cancelButton = QPushButton("关闭")
        self.cancelButton.setObjectName("Ghost")
        self.cancelButton.setMinimumWidth(80)
        self.cancelButton.clicked.connect(self.onCancelButtonClicked)
        footer.addWidget(self.cancelButton)
        panel.addWidget(self.buttonGroup, 0, Qt.AlignBottom)    # 原文 AlignBottom

        self.refreshList()
        current = self.deviceManager.get_current_device()
        if current is not None:
            row = [d.id for d in self.deviceManager.get_all_devices()].index(current.id)
            self.listWidget.setCurrentRow(row)

    # -- small helpers ----------------------------------------------------
    def _list_button(self, glyph, tooltip, slot):
        button = QPushButton(glyph)
        button.setObjectName("IconButton")
        button.setToolTip(tooltip)
        button.setFixedSize(28, 28)
        button.clicked.connect(slot)
        return button

    def _build_form(self):
        self.formLayout.addWidget(_section("基本信息"))

        self.nameEdit = QLineEdit()
        self.nameEdit.setPlaceholderText("机器人名称 (如: Robot-1)")
        self.nameEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.nameEdit)

        self.ipEdit = QLineEdit()
        self.ipEdit.setPlaceholderText("IP 地址 (如: 192.168.1.10)")
        self.ipEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.ipEdit)

        ports = QHBoxLayout()
        ports.setSpacing(8)
        ports.addWidget(QLabel("Web Port: "))
        self.webPortSpin = QSpinBox()
        self.webPortSpin.setRange(1, 65535)          # device_dialog.py:__init__
        self.webPortSpin.setValue(devicemod.DEFAULT_WEB_PORT)
        ports.addWidget(self.webPortSpin)
        ports.addSpacing(18)
        ports.addWidget(QLabel("Ftp Port: "))
        self.portSpin = QSpinBox()
        self.portSpin.setRange(1, 65535)
        self.portSpin.setValue(devicemod.DEFAULT_FTP_PORT)
        ports.addWidget(self.portSpin)
        ports.addStretch(1)
        self.formLayout.addLayout(ports)

        self.formLayout.addWidget(_caption(
            "端口信息，实机默认80/21\n仿真设备前往RG中Robot Controller属性中查看"))

        link_row = QHBoxLayout()
        link_row.setSpacing(2)
        link_row.addWidget(QLabel("端口不会填写？点击跳转："))
        self.scanLink = QLabel("仿真环境端口扫描")
        self.scanLink.setObjectName("Link")
        self.scanLink.setCursor(Qt.PointingHandCursor)
        self.scanLink.mousePressEvent = self._on_scan_link
        link_row.addWidget(self.scanLink)
        link_row.addStretch(1)
        self.formLayout.addLayout(link_row)

        self.formLayout.addWidget(_section("FTP 认证(示教器账密)"))
        self.userEdit = QLineEdit()
        self.userEdit.setPlaceholderText("示教器用户名")
        self.userEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.userEdit)
        self.passwordEdit = _password()
        self.passwordEdit.setPlaceholderText("示教器密码")
        self.passwordEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.passwordEdit)

        self.formLayout.addWidget(_section("HTTP 认证(Karel权限)"))
        self.karelUserEdit = QLineEdit()
        self.karelUserEdit.setPlaceholderText("Karel 用户名")
        self.karelUserEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.karelUserEdit)
        self.karelPasswordEdit = _password()
        self.karelPasswordEdit.setPlaceholderText("Karel 密码")
        self.karelPasswordEdit.setMinimumHeight(30)
        self.formLayout.addWidget(self.karelPasswordEdit)

        self.forceUnlockSwitch = QCheckBox("强制解锁")
        self.formLayout.addWidget(self.forceUnlockSwitch)

        self.formLayout.addWidget(_caption(
            "HTTP认证在设置-主机通讯-HTTP认证-资源(KAREL)\n"
            "如果你不清楚该如何填写，请将强制解锁打开"))

    # -- the "仿真环境端口扫描" link ---------------------------------------
    scanAddedDevice = False

    def _on_scan_link(self, event):              # device_dialog.py:282
        """device_dialog.py:282 — '关闭当前设备管理表单并打开仿真端口扫描表单。'

        One form at a time, as in the original: the device form steps aside,
        the scanner runs, and the form comes back with the new device in it.
        """
        self.scanAddedDevice = False
        was_visible = self.isVisible()
        self.hide()
        try:
            self.openPortScannerDialog().exec_()
        finally:
            if was_visible:
                self.show()
                self.raise_()
                self.activateWindow()
            if self.scanAddedDevice:
                self.scanAddedDevice = False
                self.showScanDeviceAddedTip()

    def openPortScannerDialog(self):             # device_dialog.py:282
        """The real scanner (app/portscanner.py), not a "not implemented" box."""
        import portscanner
        # 第 36 轮：扫描窗也是遮罩层的孩子（原文 MessageBoxBase），要铺在主窗口上。
        # 设备窗这会儿已经 hide 了自己，所以遮罩给它的父窗口（主窗口）。
        host = self.parentWidget()
        dialog = portscanner.PortScannerDialog(host)
        dialog.deviceCreateRequested.connect(self.addDeviceFromScan)
        return dialog

    def addDeviceFromScan(self, name, ip, web_port, port):   # device_dialog.py:259
        """device_dialog.py:259 — ' 根据端口扫描结果添加新设备 '"""
        device = devicemod.DeviceConfig(
            name=(name or "").strip() or SCAN_DEVICE_NAME,
            ip=(ip or "").strip() or SCAN_DEVICE_IP,
            web_port=int(web_port or SCAN_DEVICE_WEB_PORT),
            port=int(port or SCAN_DEVICE_FTP_PORT))
        self.deviceManager.add_device(device)
        self.refreshList()
        self.listWidget.setCurrentRow(self.listWidget.count() - 1)
        self.onItemClicked(self.listWidget.currentRow())
        self.scanAddedDevice = True
        return device

    def showScanDeviceAddedTip(self, duration=SCAN_ADDED_TIP_MS, parent=None):
        """device_dialog.py:302 — '提示用户扫描设备已添加，下一步需要点击连接。'"""
        self._notify(SCAN_ADDED_TITLE, SCAN_ADDED_TEXT)

    # -- 拖窗口 -----------------------------------------------------------
    # 第 35 轮：原来这里是「按住顶上 56 px 拖整个窗口」，现在整层铺满主窗口，拖它没有意义；
    # 原文 device_dialog.py 里也没有任何拖动代码，所以整段删掉。遮罩基类留了
    # setDraggable(True) 的开关（拖面板），这扇窗跟设置窗一样不打开。

    # -- the list ---------------------------------------------------------
    def refreshList(self):
        self.listWidget.blockSignals(True)
        self.listWidget.clear()
        for device in self.deviceManager.get_all_devices():
            item = QListWidgetItem(device.name)
            item.setData(Qt.UserRole, device.id)
            self.listWidget.addItem(item)
        self.listWidget.blockSignals(False)
        if self.listWidget.count():
            self.listWidget.setCurrentRow(0)
            self.onItemClicked(0)
        else:
            self.clearForm()

    def onItemClicked(self, row):
        if not 0 <= row < self.listWidget.count():
            return
        device_id = self.listWidget.item(row).data(Qt.UserRole)
        device = self.deviceManager.get_device(device_id)
        if device is None:
            return
        self.currentDevice = device
        self._loading = True
        self.nameEdit.setText(device.name)
        self.ipEdit.setText(device.ip)
        self.webPortSpin.setValue(device.web_port)
        self.portSpin.setValue(device.port)
        self.userEdit.setText(device.user)
        self.passwordEdit.setText(device.password)
        self.karelUserEdit.setText(device.karel_user)
        self.karelPasswordEdit.setText(device.karel_password)
        self.forceUnlockSwitch.setChecked(device.force_unlock)
        self._loading = False

    def clearForm(self):
        self.currentDevice = None
        self._loading = True
        for field in (self.nameEdit, self.ipEdit, self.userEdit,
                      self.passwordEdit, self.karelUserEdit,
                      self.karelPasswordEdit):
            field.clear()
        self.webPortSpin.setValue(devicemod.DEFAULT_WEB_PORT)
        self.portSpin.setValue(devicemod.DEFAULT_FTP_PORT)
        self.forceUnlockSwitch.setChecked(False)
        self._loading = False

    def saveCurrentData(self):
        device = self.currentDevice
        if device is None:
            return
        device.name = self.nameEdit.text().strip() or devicemod.DEFAULT_DEVICE_NAME
        device.ip = self.ipEdit.text().strip()
        device.web_port = self.webPortSpin.value()
        device.port = self.portSpin.value()
        device.user = self.userEdit.text()
        device.password = self.passwordEdit.text()
        device.karel_user = self.karelUserEdit.text()
        device.karel_password = self.karelPasswordEdit.text()
        device.force_unlock = self.forceUnlockSwitch.isChecked()
        self.deviceManager.update_device(device)
        row = self.listWidget.currentRow()
        if 0 <= row < self.listWidget.count():
            self.listWidget.item(row).setText(device.name)

    # device_dialog.py:249 addDevice
    def addDevice(self):
        device = devicemod.DeviceConfig(name=devicemod.DEFAULT_DEVICE_NAME,
                                        ip=devicemod.DEFAULT_IP,
                                        web_port=devicemod.DEFAULT_WEB_PORT,
                                        port=devicemod.DEFAULT_FTP_PORT)
        self.deviceManager.add_device(device)
        self.refreshList()
        self.listWidget.setCurrentRow(self.listWidget.count() - 1)
        self.onItemClicked(self.listWidget.currentRow())

    def deleteDevice(self):
        device = self.currentDevice
        if device is None:
            return
        answer = QMessageBox.question(
            self, "确认删除",
            "确定要删除设备 \"%s\" 吗？此操作无法撤销。" % device.name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self.deviceManager.remove_device(device.id)
        self.currentDevice = None
        self.refreshList()

    def copyDevice(self):
        device = self.currentDevice
        if device is None:
            return
        payload = device.to_dict()
        payload.pop("id", None)
        QGuiApplication.clipboard().setText(COPY_PREFIX + json.dumps(payload))
        self._notify("已复制", "设备配置已复制到剪贴板")

    def pasteDevice(self):
        text = QGuiApplication.clipboard().text()
        if not text or not text.startswith(COPY_PREFIX):
            self._notify("无内容", CLIPBOARD_EMPTY, warning=True)
            return
        try:
            payload = json.loads(text[len(COPY_PREFIX):])
        except ValueError:
            self._notify("无内容", CLIPBOARD_EMPTY, warning=True)
            return
        payload.pop("id", None)
        device = devicemod.DeviceConfig.from_dict(payload)
        self.deviceManager.add_device(device)
        self.refreshList()
        self.listWidget.setCurrentRow(self.listWidget.count() - 1)
        self.onItemClicked(self.listWidget.currentRow())
        self._notify("已粘贴", "新设备已添加")

    def _notify(self, title, text, warning=False):
        box = QMessageBox(QMessageBox.Warning if warning else QMessageBox.Information,
                          title, text, QMessageBox.Ok, self)
        box.show()

    # -- connecting -------------------------------------------------------
    def setConnectingState(self, connecting):
        self.yesButton.setEnabled(not connecting)
        if connecting:
            self.yesButton.setText("连接中...")
            self.cancelButton.setText("取消连接")
        else:
            self.yesButton.setText("连接")
            self.cancelButton.setText("关闭")
        for widget in (self.listWidget, self.nameEdit, self.ipEdit,
                       self.webPortSpin, self.portSpin, self.userEdit,
                       self.passwordEdit, self.karelUserEdit,
                       self.karelPasswordEdit, self.forceUnlockSwitch,
                       self.addButton, self.deleteButton, self.copyButton,
                       self.pasteButton, self.scroll):
            widget.setEnabled(not connecting)

    def updateConnectStatus(self, status):           # device_dialog.py:450
        if self.connectWorker is not None and self.connectWorker.isRunning():
            self.yesButton.setText(status)

    def onConnectClicked(self):
        if self.connectWorker is not None and self.connectWorker.isRunning():
            return
        self.saveCurrentData()
        device = self.currentDevice
        if device is None:
            self.addDevice()
            device = self.currentDevice
        ip = (self.ipEdit.text() or "").strip()
        if not devicemod.is_valid_ipv4_address(ip):
            QMessageBox.warning(
                self, "IP 格式错误",
                "请输入合法 IPv4 地址，例如 192.168.1.10。\n当前输入: %s" % ip)
            return
        device.ip = ip
        self.hint.setText("")
        self.setConnectingState(True)
        self.connectWorker = DeviceConnectWorker(device, device.force_unlock, self)
        self.connectWorker.statusChanged.connect(self.updateConnectStatus)
        self.connectWorker.resultReady.connect(self.onConnectFinished)
        self.connectWorker.finished.connect(self.cleanupConnectWorker)
        self.connectWorker.start()

    def cancelConnect(self):                         # device_dialog.py:513
        worker = self.connectWorker
        if worker is not None and worker.isRunning():
            worker.request_cancel()
            self.detachConnectWorker()
            self.setConnectingState(False)

    def detachConnectWorker(self):                   # device_dialog.py:523
        """把还在跑的连接线程从窗口上摘下来。

        原文的线程没有父对象，靠模块里那个列表拿着它；复刻原来把线程的父对象
        设成了本窗口，所以摘下来时还要断开父子关系，否则窗口一销毁它还是会被
        一起销毁。
        """
        worker = self.connectWorker
        if worker is None:
            return
        for signal in (worker.statusChanged, worker.resultReady):
            try:
                signal.disconnect()
            except TypeError:                        # 这个信号本来就没接
                pass

        def cleanup():
            if worker in _DETACHED_CONNECT_WORKERS:
                _DETACHED_CONNECT_WORKERS.remove(worker)
            worker.deleteLater()

        worker.finished.connect(cleanup)
        _DETACHED_CONNECT_WORKERS.append(worker)
        worker.setParent(None)
        self.connectWorker = None

    def cleanupConnectWorker(self):
        self.setConnectingState(False)
        self.hint.setText("")

    def onCancelButtonClicked(self):
        """device_dialog.py:501：连接中点「取消连接」——先取消，再告诉人，然后关窗。"""
        if self.connectWorker is not None and self.connectWorker.isRunning():
            self.cancelConnect()
            self._notify("已取消连接",
                         "后台请求会在超时后自动结束，窗口可以继续操作。",
                         warning=True)
            self.reject()
            return
        self.reject()

    def reject(self):                                # 复刻新增，第 25 轮
        """右上角的 ✕ 和 Esc 走的都是这里。

        原文的线程不属于窗口，关掉窗口它还能自己跑完；复刻的线程是窗口的
        孩子，所以关窗之前先把它摘下来，否则窗口一消失就会带着还在跑的线程
        一起被销毁。
        """
        if self.connectWorker is not None and self.connectWorker.isRunning():
            self.cancelConnect()
        super(DeviceDialog, self).reject()

    def closeEvent(self, event):                     # device_dialog.py:556
        if self.connectWorker is not None and self.connectWorker.isRunning():
            self.cancelConnect()
        super(DeviceDialog, self).closeEvent(event)

    def onConnectFinished(self, result):             # device_dialog.py:453
        status = result.get("status", "error")
        if status == "cancelled":
            self.cleanupConnectWorker()
            return
        if status == "error":
            self.cleanupConnectWorker()
            QMessageBox.warning(self, "连接失败",
                                result.get("message")
                                or "设备连接失败，请检查配置后重试。")
            return
        if status == "warning":
            self.cleanupConnectWorker()
            answer = QMessageBox.question(
                self, result.get("title", "连接提示"),
                "连接检测未通过，是否继续？\n\n" + result.get("message", ""),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        self.saveCurrentData()
        device = self.currentDevice
        if device is not None:
            self.deviceManager.set_current_device(device.id)
        self.connectedDevice = device
        self.programNames = result.get("program_names", [])
        self.ftpStatusOk = bool(result.get("ftp_status_ok"))
        self.robotVersion = result.get("robot_version", "") or ""
        self.cleanupConnectWorker()
        self.deviceConnected.emit({"device": device,
                                   "names": list(self.programNames),
                                   "ftp_status_ok": self.ftpStatusOk,
                                   "robot_version": self.robotVersion,
                                   # round 164: hand the shared web tool out too
                                   "tool": result.get("tool")})

        self.accept()
