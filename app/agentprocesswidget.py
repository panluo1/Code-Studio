# -*- coding: utf-8 -*-
"""AI 助手的「执行过程」时间线，重建自原文 app/ui/components/agent_process_widget.py。

原文模块在 PYZ 里 42,277 字节，行 1 的 docstring 是「推理、工具调用和过程时间线组件。」，
里面三个类：

  AgentReasoningSectionWidget  行 36   一段思考文字（Markdown、只读、宽度定死、高度跟着内容）
  AgentToolCallWidget          行 109  一次工具调用的紧凑摘要，详情默认收起
  AgentProcessWidget           行 205 整条时间线：标题「思考中 / 思考过程」+ 秒数 + 展开按钮

下面的每个字串、每个颜色、每个数值都取自原文代码对象的常量池（_study/tmp60/_dp81b.txt）。
原文用 PyQt5 + qfluentwidgets（BodyLabel / CaptionLabel / TransparentToolButton / FluentIcon）；
本复刻只装了 PyQt5，所以那四个控件换成 QLabel / 扁平 QToolButton，
上标箭头的图标换成 QToolButton 自带的方向箭头（toggleExpanded 原文也是用 Qt.DownArrow /
Qt.RightArrow 转箭头，只有 setExpanded 里用 FIF.CARE_UP_SOLID / CARE_DOWN_SOLID 设图标）。
原文的 AgentTextBrowser 来自另一个模块（一个带右键菜单的文本浏览器），这里用 QTextBrowser，
所以思考文字没有「复制」右键菜单 —— 差别就这一处，其余照抄。
"""

import math
import re
import time
from uuid import uuid4

from PyQt5.QtCore import QElapsedTimer, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QTextOption
from PyQt5.QtWidgets import (QFrame, QHBoxLayout, QLabel, QSizePolicy,
                             QTextBrowser, QToolButton, QVBoxLayout, QWidget)

from tooltiputils import install_fluent_tooltip


# ---------------------------------------------------------------------------
# AgentReasoningSectionWidget (行 36)
#   '思考时间线中的一段文本，宽度固定并随 Markdown 内容调整高度。'
# ---------------------------------------------------------------------------
class AgentReasoningSectionWidget(QTextBrowser):
    """行 36：一段思考文字。宽度由时间线给定，高度按文档算出来，不出现滚动条。"""

    layoutChanged = pyqtSignal()

    def __init__(self, parent=None):
        super(AgentReasoningSectionWidget, self).__init__(parent)
        self.setObjectName("agentReasoningSection")          # :41
        self.setReadOnly(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setOpenLinks(True)
        self.setOpenExternalLinks(False)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.document().setDocumentMargin(4)                 # :41 常量 4
        self._content = ""
        # 高度不是马上算：用 0 ms 的单次定时器并到下一轮事件循环，避免每来一个字就重排。
        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.setInterval(0)                    # :41 常量 0
        self._height_timer.timeout.connect(self._update_height)
        # 文档自己的大小一变也跟着算（字体、图片加载完都走这条）。
        self.document().documentLayout().documentSizeChanged.connect(self._schedule_height)

    def setContent(self, content):
        """行 60：换文字；Markdown 交给 QTextBrowser.setMarkdown。"""
        self._content = str(content)
        self.setMarkdown(self._content)
        self._apply_font()
        self._schedule_height()

    def content(self):
        """行 69：当前文字。"""
        return self._content

    def _apply_font(self):
        """行 72：字体跟控件一致，并且按「词边界 + 任意位置」折行。"""
        font = QFont(self.font())
        self.setFont(font)
        self.document().setDefaultFont(font)
        option = self.document().defaultTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.document().setDefaultTextOption(option)

    def _schedule_height(self, _size=None):
        """行 80：documentSizeChanged 会带一个 QSizeF 参数，忽略掉。"""
        if not self._height_timer.isActive():
            self._height_timer.start()

    def updateContentWidth(self, width):
        """行 84：宽度下限 120；和现在的文本宽度差不到 0.5 px 就不重排。"""
        width = max(120, int(width))
        if not math.isclose(self.document().textWidth(), width, abs_tol=0.5):
            self.document().setTextWidth(width)
            self._update_height()

    def _update_height(self):
        """行 90：高度下限 24 px，向上取整，然后通知父级重排。"""
        target_height = max(24, int(math.ceil(self.document().size().height())))
        self.setFixedHeight(target_height)
        self.updateGeometry()
        self.layoutChanged.emit()

    def updateStyle(self, dark=False):
        """行 98：正文 #aaaaaa / #666666，代码块底 #252525 / #eeeeee。"""
        dark = bool(dark)
        muted = "#aaaaaa" if dark else "#666666"
        code_background = "#252525" if dark else "#eeeeee"
        self.setStyleSheet("color: " + muted + "; background: transparent; border: none;")
        self.document().setDefaultStyleSheet(
            "body { color: " + muted + "; } p { margin: 3px 0; } code { background-color: "
            + code_background + "; padding: 1px 3px; }")
        self._apply_font()


# ---------------------------------------------------------------------------
# AgentToolCallWidget (行 109)
#   '单次工具调用的紧凑摘要，详情默认收起。'
# ---------------------------------------------------------------------------
class AgentToolCallWidget(QFrame):
    """行 109：一行标题 + 可展开的四行详情（目标 / 设备 / 参数 / 结果）。"""

    expandedChanged = pyqtSignal(bool)

    # :109 常量池里 11 个工具名对应 11 句中文，顺序就是这张表。
    _DISPLAY_NAMES = {
        "program_read": "读取当前程序",
        "program_validate": "检查程序语法",
        "syntax_rules_read": "检查语法规则",
        "search_cached_programs": "查找项目样本",
        "editor_apply_patch": "生成修改方案",
        "editor_apply_line_edits": "生成批量修改方案",
        "program_list": "读取程序目录",
        "program_list_open": "检查已打开程序",
        "ui_open_program": "打开程序",
        "device_connect": "连接设备",
        "program_sync": "同步程序",
    }

    def __init__(self, parent=None):
        super(AgentToolCallWidget, self).__init__(parent)
        self.setObjectName("agentToolCallWidget")            # :128
        self._expanded = False
        self._section = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.header = QToolButton(self)
        self.header.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.header.setAutoRaise(True)
        self.header.setArrowType(Qt.RightArrow)
        self.header.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.header.setToolTip("展开工具调用详情")
        install_fluent_tooltip(self.header)
        self.header.clicked.connect(self.toggleExpanded)
        layout.addWidget(self.header)
        self.detailLabel = QLabel("", self)
        self.detailLabel.setWordWrap(True)
        self.detailLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detailLabel.hide()
        layout.addWidget(self.detailLabel)
        self.updateStyle(False)

    def updateSection(self, section):
        """行 154：把一条 tool / reconnect 分段画出来。"""
        self._section = section if isinstance(section, dict) else {}
        if self._section.get("type") == "reconnect":
            attempt = int(self._section.get("attempt") or 0)
            maximum = int(self._section.get("max_attempts") or 0)
            self.header.setText("正在重新连接 %d/%d" % (attempt, maximum))
            self.detailLabel.setText(
                "原因：" + str(self._section.get("error") or "未知错误"))
            return
        name = str(self._section.get("name") or "未知工具")
        display_name = self._DISPLAY_NAMES.get(name, name)
        state = {"running": "调用中", "success": "已完成"}.get(
            self._section.get("status"), "失败")
        elapsed = int(self._section.get("elapsed_ms") or 0)
        timing = (" · %d ms" % elapsed) if elapsed else ""
        self.header.setText("%s  %s%s" % (state, display_name, timing))
        target = str(self._section.get("target") or "当前目标")
        device = str(self._section.get("device") or "本地")
        arguments = str(self._section.get("arguments_summary") or "无")
        result = str(self._section.get("result_summary") or "等待返回")
        self.detailLabel.setText("目标：" + target + "\n设备：" + device
                                 + "\n参数：" + arguments + "\n结果：" + result)

    def toggleExpanded(self):
        """行 180：标题点一下开合，箭头跟着翻。"""
        self._expanded = not self._expanded
        self.detailLabel.setVisible(self._expanded)
        self.header.setArrowType(Qt.DownArrow if self._expanded else Qt.RightArrow)
        self.header.setToolTip("折叠工具调用详情" if self._expanded else "展开工具调用详情")
        self.updateGeometry()
        self.expandedChanged.emit(self._expanded)

    def updateStyle(self, dark=False):
        """行 188：外框 1 px、圆角 4，标题 #d8d8d8 / #444444，详情 #aaaaaa / #707070。"""
        dark = bool(dark)
        text = "#d8d8d8" if dark else "#444444"
        muted = "#aaaaaa" if dark else "#707070"
        border = "#3f3f3f" if dark else "#e2e2e2"
        tooltip_background = "#2d2d2d" if dark else "#f3f3f3"
        tooltip_text = "#f2f2f2" if dark else "#202020"
        tooltip_border = "#444444" if dark else "#e0e0e0"
        hover = "#353535" if dark else "#f2f2f2"
        self.setStyleSheet(
            "QFrame#agentToolCallWidget { border: 1px solid " + border
            + "; border-radius: 4px; } QToolButton { color: " + text
            + "; background: transparent; border: none; text-align: left; padding: 3px 5px; }"
              " QToolButton:hover { background: " + hover
            + "; } QToolTip { background-color: " + tooltip_background
            + "; color: " + tooltip_text + "; border: 1px solid " + tooltip_border + "; }")
        self.detailLabel.setStyleSheet(
            "color: " + muted + "; background: transparent; border: none; padding: 3px 8px 6px;")


# ---------------------------------------------------------------------------
# AgentProcessWidget (行 205)
#   '展示本次请求的实时模型过程和工具调用，结束后自动折叠。'
# ---------------------------------------------------------------------------
class AgentProcessWidget(QFrame):
    """行 205：一条请求的执行过程。生成中展开、结束后自动收起成一行。"""

    layoutChanged = pyqtSignal(bool)

    # :205 从已保存的对话正文里反解过程用的正则（原文自带的，DOTALL）。
    _SAVED_TOOL_PATTERN = re.compile(
        r"(?m)^(?P<label>正在调用|已完成|调用失败) `(?P<name>[^`\r\n]+)`"
        r"(?:，耗时 (?P<elapsed>\d+) ms)?\r?\n\r?\n(?P<detail>目标：.*?)(?=\r?\n\r?\n|\Z)",
        re.DOTALL)
    # :205 短过程原样留着；超过 180 字就只报「当前在做哪一步」。
    _MAX_REASONING_CHARS = 180

    def __init__(self, parent=None, content="", elapsed_ms=0, finished=False):
        super(AgentProcessWidget, self).__init__(parent)
        self.setObjectName("agentProcessWidget")             # :218
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        saved_content = str(content or "")
        self._sections = self._restore_saved_process(saved_content)
        self._live_content = ""
        self._answer_candidate_active = False
        self._accept_live_content = True
        self._elapsed_ms = max(0, int(elapsed_ms))
        self._running = not finished
        self._expanded = not finished                        # 结束的回复一开始就收起
        self._dark = False                                   # 原文每帧问 cfg.themeMode，这里存起来
        self._elapsed_timer = QElapsedTimer()
        # 秒数每秒刷一次；文字 80 ms 合并一次；高度 16 ms 合并一次（一帧）。
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._update_elapsed_label)
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(80)
        self._render_timer.timeout.connect(self._flush_render)
        self._timeline_height_timer = QTimer(self)
        self._timeline_height_timer.setSingleShot(True)
        self._timeline_height_timer.setInterval(16)
        self._timeline_height_timer.timeout.connect(self._update_timeline_heights)
        self._updating_timeline_heights = False
        self._section_widgets = {}
        self._tool_widgets = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 4, 0)
        header_layout.setSpacing(6)
        self.titleLabel = QLabel("思考中" if self._running else "思考过程", self)
        self.elapsedLabel = QLabel("0 秒", self)
        self.elapsedLabel.setStyleSheet("color: #aaaaaa;")   # updateStyle 会重上色
        header_layout.addWidget(self.titleLabel)
        header_layout.addWidget(self.elapsedLabel)
        header_layout.addStretch(1)
        self.expandButton = QToolButton(self)
        self.expandButton.setAutoRaise(True)
        self.expandButton.setArrowType(Qt.DownArrow if self._expanded else Qt.RightArrow)
        self.expandButton.setFixedSize(QSize(24, 24))
        self.expandButton.setIconSize(QSize(12, 12))
        self.expandButton.setToolTip("折叠思考过程" if self._expanded else "展开思考过程")
        self.expandButton.clicked.connect(self.toggleExpanded)
        header_layout.addWidget(self.expandButton)
        layout.addLayout(header_layout)
        self.timelineContainer = QWidget(self)
        self.timelineLayout = QVBoxLayout(self.timelineContainer)
        self.timelineLayout.setContentsMargins(0, 0, 0, 0)
        self.timelineLayout.setSpacing(3)
        layout.addWidget(self.timelineContainer)
        if not self._expanded:
            self.timelineContainer.hide()
        if self._running:
            self._elapsed_timer.start()
            self._tick_timer.start()
        self._render()
        self.setExpanded(self._expanded, user_initiated=False)
        self.updateStyle(False)

    # ---------------------------------------------------------------- 读回旧过程
    @classmethod
    def _restore_saved_process(cls, content):
        """行 285：把 markdownContent 写出来的正文再拆回分段。

        每两个工具段之间的文字是一段思考；工具段自己的四行详情用
        「目标： / ；设备： / ；参数： / ；结果：」切回字段。
        """
        sections = []
        cursor = 0
        for match in cls._SAVED_TOOL_PATTERN.finditer(content):
            preceding = content[cursor:match.start()].strip()
            if preceding:
                sections.append({"type": "analysis", "content": preceding})
            detail = match.group("detail").removeprefix("目标：")
            target, target_separator, remainder = detail.partition("；设备：")
            device, device_separator, remainder = remainder.partition("；参数：")
            arguments, result_separator, result = remainder.partition("；结果：")
            label = match.group("label")
            if label == "正在调用":
                status = "running"
            elif label == "已完成":
                status = "success"
            else:
                status = "failed"
            section = {"type": "tool", "name": match.group("name"), "status": status,
                       "target": target.strip(), "device": device.strip(),
                       "arguments_summary": arguments.strip(),
                       "result_summary": result.strip()}
            elapsed = match.group("elapsed")
            if elapsed is not None:
                section["elapsed_ms"] = int(elapsed)
            sections.append(section)
            cursor = match.end()
        return sections

    # ------------------------------------------------------------------ 收事件
    def appendContent(self, delta):
        """行 321：模型边想边吐字，先攒着，80 ms 后一起画。"""
        if not self._running or not self._accept_live_content:
            return
        self._live_content += str(delta)
        self._schedule_render()

    @classmethod
    def _compact_reasoning(cls, content):
        """行 327：'短过程原样保留，长篇内部推演只展示当前阶段。'"""
        value = re.sub(r"\s+", " ", str(content).strip())
        if len(value) <= cls._MAX_REASONING_CHARS:
            return value
        compact = value[-2000:]
        stages = (
            (("editor_apply", "old_text", "new_text", "修改方案", "批量加", "批量修改"),
             "正在准备修改方案，并检查修改范围。"),
            (("语法预检", "program_validate", "validate"), "正在验证修改结果。"),
            (("syntax_rules", "语法规则", "语法库"), "正在核对语法规则和现有写法。"),
            (("search_cached", "项目样本", "相似写法"), "正在查找项目中的参考写法。"),
            (("program_read", "读取当前程序", "当前程序内容"), "正在读取并确认当前程序。"),
            (("device_connect", "连接设备"), "正在检查设备连接。"),
            (("program_sync", "同步程序"), "正在刷新程序目录。"),
            (("总结", "整理结果", "最终回复"), "正在整理结果。"),
        )
        for keywords, status in stages:
            if any(keyword.casefold() in compact.casefold() for keyword in keywords):
                return status
        return "正在分析任务并规划下一步。"        # :327 兜底

    def commitContent(self, content):
        """行 354：把攒下的文字转成一段固定的思考分段。"""
        content = self._compact_reasoning(content)
        if not content:
            return
        self._live_content = ""
        self._sections.append({"type": "analysis", "content": content})
        self._answer_candidate_active = False
        self._schedule_render()

    def handleEvent(self, event):
        """行 362：执行过程的事件入口（原文由 agent_runtime 逐个喂进来）。"""
        if not isinstance(event, dict):
            event = {}
        event_type = str(event.get("type") or "")
        if event_type == "reasoning_delta":
            self.appendContent(event.get("content") or "")
            return
        if event_type == "answer_candidate_start":
            # 开始往外吐「答案候选」：现在这段思考到此为止，之后到 answer_start 之前的字不再算过程。
            self._answer_candidate_active = True
            self._accept_live_content = False
            return
        if event_type == "answer_start":
            self._answer_candidate_active = False
            self._accept_live_content = True
            return
        if event_type == "stage":
            label = str(event.get("label") or "处理中")
            detail = str(event.get("detail") or "")
            self.commitContent(label + "：" + detail if detail else label)
            return
        if event_type == "tool_start":
            # 动手之前先把攒着的思考落成一段，工具卡片排在它下面。
            self.commitContent(self._live_content)
            name = str(event.get("name") or "未知工具")
            section = {"type": "tool", "name": name, "status": "running",
                       "target": str(event.get("target") or "当前目标"),
                       "device": str(event.get("device") or "本地"),
                       "arguments_summary": str(event.get("arguments_summary") or ""),
                       "tool_call_id": event.get("tool_call_id"),
                       "started_at": time.monotonic()}
            self._sections.append(section)
            self._schedule_render()
            return
        if event_type in ("tool_result", "tool_detail"):
            tool_call_id = event.get("tool_call_id")
            section = None
            for candidates in reversed(self._sections):
                if candidates.get("tool_call_id") == tool_call_id:
                    section = candidates
                    break
            if not isinstance(section, dict):
                return
            if event_type == "tool_result":
                started_at = section.get("started_at")
                elapsed = int(event.get("elapsed_ms") or 0)
                if not elapsed and started_at:
                    elapsed = int((time.monotonic() - started_at) * 1000)
                section.update({"status": "success" if event.get("ok") else "failed",
                                "elapsed_ms": max(0, elapsed),
                                "result_summary": str(event.get("result_summary") or "")})
            else:
                for key, value in event.items():
                    if key in ("target", "device", "arguments_summary", "result_summary"):
                        section[key] = str(value)
            self._schedule_render()
            return
        if event_type == "reconnect":
            section = {"type": "reconnect",
                       "attempt": int(event.get("attempt") or 0),
                       "max_attempts": int(event.get("max_attempts") or 0),
                       "error": str(event.get("error") or "未知错误")}
            self._sections.append(section)
            self._schedule_render()
            return
        if event_type == "budget_exhausted":
            reason = str(event.get("reason") or "资源边界")
            rounds = int(event.get("tool_rounds") or 0)
            self.commitContent("已达到" + reason + "，已保留当前证据和待确认方案（工具轮次："
                               + str(rounds) + "）。")
            return

    # ---------------------------------------------------------------- 收尾/保存
    def finish(self, preserve_live=True):
        """行 455：请求结束。停表、留不留最后那段文字、把标题改成「思考过程」、收起。"""
        if not self._running:
            return
        self._running = False
        self._elapsed_ms = self._elapsed_ms + int(self._elapsed_timer.elapsed())
        self._elapsed_timer.invalidate()
        self._tick_timer.stop()
        self._render_timer.stop()
        if preserve_live and self._live_content.strip():
            self.commitContent(self._live_content)
        self._live_content = ""
        self._answer_candidate_active = False
        if not self._sections:
            self._sections.append({"type": "analysis", "content": "已完成响应生成。"})
        self.titleLabel.setText("思考过程")
        self._update_elapsed_label()
        self._render()
        self.setExpanded(False, user_initiated=False)

    def markdownContent(self):
        """行 489：把过程和已保存的对话正文写成同一份 Markdown（_restore_saved_process 的逆向）。"""
        parts = []
        for section in self._sections:
            if section.get("type") in ("analysis", "status"):
                parts.append(self._compact_reasoning(section.get("content") or ""))
                continue
            if section.get("type") == "tool":
                status = section.get("status")
                if status == "running":
                    prefix = "正在调用"
                elif status == "success":
                    prefix = "已完成"
                else:
                    prefix = "调用失败"
                elapsed = int(section.get("elapsed_ms") or 0)
                timing = ("，耗时 %d ms" % elapsed) if elapsed else ""
                detail = ("目标：" + str(section.get("target") or "当前目标")
                          + "；设备：" + str(section.get("device") or "本地")
                          + "；参数：" + str(section.get("arguments_summary") or "")
                          + "；结果：" + str(section.get("result_summary") or ""))
                parts.append(prefix + " `" + str(section.get("name") or "未知工具") + "`"
                             + timing + "\n\n" + detail)
                continue
            if section.get("type") == "reconnect":
                prefix = "正在重新连接 %d/%d" % (int(section.get("attempt") or 0),
                                                 int(section.get("max_attempts") or 0))
                parts.append(prefix + "\n\n原因："
                             + str(section.get("error") or "未知错误"))
        if self._live_content.strip():
            parts.append(self._compact_reasoning(self._live_content))
        return "\n\n".join(parts)

    # -------------------------------------------------------------------- 开合
    def setExpanded(self, expanded, user_initiated=False):
        """行 506：展开/收起时间线；标题箭头、提示语、父级重排都跟着走。"""
        expanded = bool(expanded)
        self._expanded = expanded
        self.timelineContainer.setVisible(expanded)
        if self.timelineLayout.count() == 0:
            self._timeline_height_timer.stop()
        self.expandButton.setArrowType(Qt.DownArrow if expanded else Qt.RightArrow)
        self.expandButton.setToolTip("折叠思考过程" if expanded else "展开思考过程")
        self._schedule_timeline_heights()
        self.updateGeometry()
        self.layoutChanged.emit(expanded)

    def toggleExpanded(self):
        """行 519：按钮点一下。"""
        self.setExpanded(not self._expanded, user_initiated=True)

    def reasoningText(self):
        """行 522：本次请求的所有思考文字（不含工具调用），给「复制思考过程」用。"""
        parts = []
        for section in self._sections:
            if section.get("type") in ("analysis", "status"):
                parts.append(self._compact_reasoning(section.get("content") or ""))
        if self._live_content.strip():
            parts.append(self._compact_reasoning(self._live_content))
        return "\n\n".join(parts)

    # -------------------------------------------------------------------- 秒数
    def _current_elapsed_ms(self):
        """行 532：已经结束就停在那里，还在跑就把这一段加上。"""
        if not self._running:
            return self._elapsed_ms
        return self._elapsed_ms + int(self._elapsed_timer.elapsed())

    def _update_elapsed_label(self):
        """行 535：'0 秒'。"""
        elapsed_seconds = int(self._current_elapsed_ms() / 1000)
        self.elapsedLabel.setText("%d 秒" % elapsed_seconds)

    # ---------------------------------------------------------------------- 画
    def _schedule_render(self):
        """行 539：80 ms 内只画一次。"""
        if not self._render_timer.isActive():
            self._render_timer.start()

    def _flush_render(self):
        """行 543。"""
        self._render()

    def _render(self):
        """行 546：正在攒的文字和还在跑的占位都当成额外一段。"""
        display_sections = list(self._sections)
        if self._live_content.strip():
            display_sections.append({"type": "analysis",
                                     "content": self._compact_reasoning(self._live_content),
                                     "_ui_key": "live-analysis"})
        if not display_sections and self._running:
            display_sections.append({"type": "status", "content": "正在生成...",
                                     "_ui_key": "live-placeholder"})
        self._sync_timeline(display_sections)
        self._schedule_timeline_heights()

    def _sync_timeline(self, sections):
        """行 563：分段对控件，多退少补；同一个分段一直用同一个控件。"""
        dark = self._dark
        active_keys = set()
        for index, section in enumerate(sections):
            key = str(section.setdefault("_ui_key", uuid4().hex))
            active_keys.add(key)
            widget = self._section_widgets.get(key)
            section_type = section.get("type")
            if section_type in ("tool", "reconnect"):
                if not isinstance(widget, AgentToolCallWidget):
                    widget = AgentToolCallWidget(self.timelineContainer)
                    widget.expandedChanged.connect(self._on_tool_expanded)
                    self._tool_widgets[key] = widget
            else:
                if not isinstance(widget, AgentReasoningSectionWidget):
                    widget = AgentReasoningSectionWidget(self.timelineContainer)
                    widget.setFont(QFont(self.titleLabel.font()))
                    widget.layoutChanged.connect(self._on_timeline_child_layout_changed)
            widget.updateStyle(dark)
            if section_type in ("tool", "reconnect"):
                widget.updateSection(section)
            else:
                widget.setContent(section.get("content") or "")
            self._section_widgets[key] = widget
            current = self.timelineLayout.itemAt(index)
            if current is None or current.widget() is not widget:
                self.timelineLayout.removeWidget(widget)
                self.timelineLayout.insertWidget(index, widget)
            widget.setVisible(bool(self._expanded))
        for key in list(self._section_widgets):
            if key in active_keys:
                continue
            widget = self._section_widgets.pop(key)
            self.timelineLayout.removeWidget(widget)
            widget.deleteLater()
            self._tool_widgets.pop(key, None)

    def _on_tool_expanded(self, _expanded):
        """行 600：里面某个工具调用展开了，整块要重排。"""
        self.updateGeometry()
        self.layoutChanged.emit(True)

    def _on_timeline_child_layout_changed(self):
        """行 604：某段思考自己变了高度，重新算时间线。"""
        if not self._updating_timeline_heights:
            self._schedule_timeline_heights()

    def _schedule_timeline_heights(self):
        """行 608：16 ms 内只算一次。"""
        if not self._timeline_height_timer.isActive():
            self._timeline_height_timer.start()

    def _update_timeline_heights(self):
        """行 612：把宽度分给每段思考（左右各留 8 px，最少 120）。"""
        if not self._expanded:
            return
        width = max(120, self.width() - 16)
        self._updating_timeline_heights = True
        for widget in self._section_widgets.values():
            if isinstance(widget, AgentReasoningSectionWidget):
                widget.updateContentWidth(width)
        self._updating_timeline_heights = False
        self.timelineContainer.updateGeometry()
        self.layoutChanged.emit(self._expanded)

    def resizeEvent(self, event):
        """行 627：窗口一变宽，思考文字跟着换行。"""
        super(AgentProcessWidget, self).resizeEvent(event)
        self._schedule_timeline_heights()

    def updateStyle(self, dark=False):
        """行 631：标题 #f2f2f2 / #202020，秒数 #aaaaaa / #666666，气泡跟着主题走。"""
        dark = bool(dark)
        self._dark = dark
        text = "#f2f2f2" if dark else "#202020"
        muted = "#aaaaaa" if dark else "#666666"
        tooltip_background = "#2d2d2d" if dark else "#f3f3f3"
        tooltip_text = text
        tooltip_border = "#444444" if dark else "#e0e0e0"
        self.setStyleSheet(
            "QFrame#agentProcessWidget { background: transparent; border: none; }"
            " QToolTip { background-color: " + tooltip_background
            + "; color: " + tooltip_text + "; border: 1px solid " + tooltip_border + "; }")
        self.titleLabel.setStyleSheet(
            "color: " + text + "; background: transparent; border: none;")
        self.elapsedLabel.setStyleSheet(
            "color: " + muted + "; background: transparent; border: none;")
        for widget in self._section_widgets.values():
            widget.updateStyle(dark)
        self._render()
