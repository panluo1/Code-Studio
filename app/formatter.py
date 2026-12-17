# -*- coding: utf-8 -*-
"""代码格式化（自动缩进） — rebuilt from the original's app/core/formatter.py.

原文模块 ``app/core/formatter.py``：6,611 字节、7 个代码对象（``<module>`` 加上
``FanucFormatter`` 的六个方法），转储在 ``_study/tmp60/_m89b.txt``。这一份是照它的
常量池、名字表、变量表重建的；**没有反汇编**（约束不许用 ``dis``），所以凡是顺序或
算式在表里看不出来的地方，下面都写明「推断」。

原文能读到的事实（observed）
----------------------------------
* 模块只 import 三样东西：``json``、``os``、``re``，外加 ``app.core.logger.logger``。
* 只有一个类 ``FanucFormatter``（第 6 行，类文档串 ``' Fanuc LS 代码格式化器 (动态读取规则) '``），
  六个代码对象：``__init__``（9 / 242 字节）、``reload_rules``（22 / 380）、
  ``load_syntax_rules``（36 / 382）、``parse_rules``（47 / 574）、``format``（73 / 1,222，
  25 个局部变量，最大的一个）；加上 ``<module>``（1 / 60）共 **7 个代码对象、2,916 字节
  字节码**。
* ``__init__`` 里 ``indent_str`` 的初值就是两个空格 ``'  '``（常量池 c2），后面跟着
  五个 ``set()`` 与一次 ``parse_rules()``：``block_start_keywords``、
  ``block_end_keywords``、``block_mid_keywords``、``logic_start_keywords``、
  ``logic_part_keywords``。
* 规则文件读的是 ``os.path.join(os.getcwd(), 'config', 'fanuc_syntax.json')``
  （常量池里 'config'、'fanuc_syntax.json'，名字表里 os/path/join/getcwd），
  以 ``r`` + ``encoding='utf-8'`` 打开、``json.load``；出错走
  ``logger.error('加载语法规则配置失败: ' + ...)``。
* ``parse_rules`` 只看每个条目里的 ``label`` 与 ``type`` 两栏，按 ``type`` 把
  ``label`` 丢进对应的那一个集合；五个 type 就是常量池里那五串
  ``block_start`` / ``block_end`` / ``block_mid`` / ``logic_start`` / ``logic_part``。
* ``format`` 的常量池逐字：``'\\n'``、``0``、``False``、``None``、``'/MN'``、``True``、
  ``1``、``('/POS', '/END')``、``''``、``'='``、
  ``'^ELSE\\s*(?:,|\\.\\.\\.)'``、``'SELECT CASE'``、``-1``、``'^ELSE\\b'``、
  ``','``、``'ELSE'``、``' '``、``'SELECT'``、``'IF'``、``'THEN'``。
  所以：只有 ``/MN`` 到 ``/POS`` 之间的行会被动；``/MN`` 带出 True、``/POS``/``/END``
  把它关掉；块尾按 ``block_end_keywords`` 减一层；块首按 ``block_start_keywords``
  加一层；``IF`` 只有当整行还有 ``THEN`` 时才算块首（和语法检查里那条规则一致）；
  ``=`` 开头与 ``ELSE,``／``ELSE ...`` 开头的是 SELECT 的分支行，要靠数逗号的位置
  对齐；缩进单位是 ``self.indent_str``（两个空格）。
* 名字表里**没有** ``block_mid_keywords``：``format`` 不查中间关键字表，中途行是靠
  上面那两个 ELSE 正则单独认的。
* 照 config/fanuc_syntax.json 分拣出来是：``block_start`` 只有 FOR、SELECT；
  ``block_end`` 是 ENDFOR、ENDIF、ENDSELECT、SELECT ELSE；``block_mid`` 是 ELSE、
  SELECT CASE；``logic_start`` 是 IF；``logic_part`` 是 THEN。所以 IF **不**在
  block_start 里 —— format 里那两个 ``'IF'``／``'THEN'`` 常量就是为它单独写的。

推断（inferred，看不出来、按功能补齐的）
----------------------------------------
* ``is_select_case`` 到底拿 ``'SELECT'``／``'SELECT CASE'`` 跟什么比：常量池两串都有，
  但 ``in``／比较都不占名字表，读不出比较对象。这一份按「第一词是 SELECT，或行里
  出现 SELECT CASE」认，效果是把 SELECT 那一行当成基准行，记下它逗号所在的列。
* 对齐的算式：分支行的逗号列要挪到基准行逗号列，差多少补多少空格
  （``max(0, 基准 - 本行)``，``max`` 与 ``-1`` 两个常量都在池子里）。
* ``^ELSE\\b``（不带逗号的那个 ELSE）当「中途行」处理：这一行退一层，后面的行回到原层。
  这样 ``IF`` 的 ``ELSE`` 与 SELECT 的 ``ELSE,`` 就不会互相打架。

复刻差异（这一层故意跟原文不一样的地方，只有一处）
--------------------------------------------------
原文用 ``os.getcwd()`` 找 ``config/fanuc_syntax.json``；复刻先按原文试当前目录，找不到
再退回本文件所在目录。原因：复刻是从别处启动 ``main.py`` 的，工作目录不一定是 ``app/``。
两者都没有就返回空字典（原文也一样：``format`` 的五个集合全是空，等于只做缩进层级 0）。

另外复刻加了一个 ``format_text()`` 入口，按规则文件的修改时间自动重载 —— 原文的
``reload_rules()`` 由界面显式调用，复刻没有那处调用点，就改成时间戳比对。
"""

from __future__ import annotations

import json
import logging
import os
import re

logger = logging.getLogger(__name__)

#: 原文 __init__ 里 indent_str 的初值（常量池 c2），缩进单位
INDENT = "  "

#: 原文 load_syntax_rules 里拼路径用的两段
RULE_FOLDER = "config"
RULE_FILE = "fanuc_syntax.json"

#: 原文 parse_rules 里那五串 type
RULE_TYPES = ("block_start", "block_end", "block_mid",
              "logic_start", "logic_part")

#: 原文 format 常量池里逐字的那两个正则
SELECT_ELSE_PATTERN = r"^ELSE\s*(?:,|\.\.\.)"
ELSE_PATTERN = r"^ELSE\b"

#: 原文 load_syntax_rules 的错误文案（逐字）
LOAD_ERROR_TEXT = "加载语法规则配置失败: "

#: 原文 reload_rules 的两句日志（逐字）
RELOAD_LOG = "重新加载格式化语法规则"
RELOAD_DOC = " 重新加载规则 "

#: 原文 format 的文档串（逐字，前后各一个空格）
FORMAT_DOC = " 格式化代码 "


class FanucFormatter(object):
    """原文 app/core/formatter.py 第 6 行的 FanucFormatter。"""

    def __init__(self):
        self.rules = self.load_syntax_rules()
        self.indent_str = INDENT
        self.block_start_keywords = set()
        self.block_end_keywords = set()
        self.block_mid_keywords = set()
        self.logic_start_keywords = set()
        self.logic_part_keywords = set()
        self.parse_rules()

    # ------------------------------------------------------------------ 规则
    def load_syntax_rules(self):
        """ 动态加载语法规则 """
        json_path = os.path.join(os.getcwd(), RULE_FOLDER, RULE_FILE)
        try:
            if not os.path.exists(json_path):
                # 复刻差异：工作目录不对时退回本文件所在目录
                json_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    RULE_FOLDER, RULE_FILE)
            if os.path.exists(json_path):
                with open(json_path, "r", encoding="utf-8") as handle:
                    return json.load(handle)
        except Exception as error:            # 原文这里就是裸 except Exception
            logger.error(LOAD_ERROR_TEXT + str(error))
        return {}

    def parse_rules(self):
        """把 label / type 分拣进五个集合。"""
        all_items = []
        for category, items in self.rules.items():
            if category in ("definitions", "categories"):
                continue
            if isinstance(items, list):
                all_items.extend(items)
        for item in all_items:
            if not isinstance(item, dict):
                continue
            label = item.get("label")
            type_ = item.get("type", "keyword")
            if not label:
                continue
            if type_ == "block_start":
                self.block_start_keywords.add(label)
            elif type_ == "block_end":
                self.block_end_keywords.add(label)
            elif type_ == "block_mid":
                self.block_mid_keywords.add(label)
            elif type_ == "logic_start":
                self.logic_start_keywords.add(label)
            elif type_ == "logic_part":
                self.logic_part_keywords.add(label)

    def reload_rules(self):
        """ 重新加载规则 """
        logger.info(RELOAD_LOG)
        self.rules = self.load_syntax_rules()
        self.block_start_keywords.clear()
        self.block_end_keywords.clear()
        self.block_mid_keywords.clear()
        self.logic_start_keywords.clear()
        self.logic_part_keywords.clear()
        self.parse_rules()

    # ---------------------------------------------------------------- 格式化
    def format(self, content):
        """ 格式化代码 """
        lines = (content or "").split("\n")
        formatted_lines = []
        indent_level = 0
        in_mn_section = False
        select_comma_offset = 0
        for line in lines:
            stripped = line.strip()
            if not in_mn_section:
                # /MN 之前（/PROG、/ATTR、/APPL）与 /POS 之后原样留着
                if stripped.startswith("/MN"):
                    in_mn_section = True
                    indent_level = 0
                    formatted_lines.append(stripped)
                else:
                    formatted_lines.append(line)
                continue
            if stripped.startswith(("/POS", "/END")):
                in_mn_section = False
                indent_level = 0
                select_comma_offset = 0
                formatted_lines.append(stripped)
                continue
            if not stripped:
                formatted_lines.append("")
                continue

            upper_line = stripped.upper()
            parts = upper_line.split()
            first_word = parts[0] if parts else ""

            is_select_branch = first_word.startswith("=")
            is_select_else = bool(re.match(SELECT_ELSE_PATTERN, upper_line))
            is_select_case = (first_word == "SELECT"
                              or "SELECT CASE" in upper_line)
            is_select_part = is_select_branch or is_select_else
            current_indent_offset = select_comma_offset if is_select_part else 0

            is_block_end = first_word in self.block_end_keywords
            is_mid = (not is_select_else
                      and bool(re.match(ELSE_PATTERN, upper_line)))
            if is_block_end or is_mid:
                effective_level = max(0, indent_level - 1)
            else:
                effective_level = indent_level

            base_indent = self.indent_str * effective_level
            final_line = base_indent + stripped

            branch_comma_idx = final_line.find(",")
            padding_len = 0
            if current_indent_offset > 0 and branch_comma_idx != -1:
                padding_len = max(0, current_indent_offset - branch_comma_idx)
            if padding_len:
                final_line = base_indent + (" " * padding_len) + stripped
            formatted_lines.append(final_line)

            if is_select_case:
                comma_idx = final_line.find(",")
                if comma_idx != -1:
                    select_comma_offset = comma_idx

            is_start = first_word in self.block_start_keywords
            # IF 不在 block_start_keywords 里（config 里它是 logic_start），
            # 所以 format 用常量池里的 'IF' / 'THEN' 单独认：
            # 整行还有 THEN 才算块首 —— 和语法检查里那条规则一致。
            if (not is_start and first_word == "IF" and "THEN" in upper_line):
                is_start = True
            if is_start:
                indent_level = effective_level + 1
            elif is_block_end:
                indent_level = effective_level
            # 中途行（ELSE / ELSEIF 之类）不动 indent_level：这一行退一层，后面回原层
        return "\n".join(formatted_lines)


_FORMATTER = None
_RULES_STAMP = None


def _rules_stamp():
    """规则文件的修改时间；读不到就给 None。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        RULE_FOLDER, RULE_FILE)
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def formatter():
    """进程内共用一只 FanucFormatter（规则只读一次）。"""
    global _FORMATTER, _RULES_STAMP
    if _FORMATTER is None:
        _FORMATTER = FanucFormatter()
        _RULES_STAMP = _rules_stamp()
    return _FORMATTER


def format_text(text):
    """复刻新增的入口：规则文件改过就先重载，再格式化。"""
    global _RULES_STAMP
    instance = formatter()
    stamp = _rules_stamp()
    if stamp is not None and stamp != _RULES_STAMP:
        _RULES_STAMP = stamp
        instance.reload_rules()
    return instance.format(text)
