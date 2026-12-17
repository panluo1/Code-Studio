"""原文 `app/core/utils.py` 里那一摞小工具（第 97 轮搬进来的）。

原文这个模块一共 11 个代码对象，干的事分三类：

* 两个纯函数 `normalize_line_endings`（统一换行符为 `\\n`）与 `is_theme_dark`
  （问一个主题值是不是深色，`AUTO` 才去问窗口库）。
* 一个 `FileUtils` 类，六个静态方法：
  - `extract_program_comment`：从 /ATTR 段里抠 `COMMENT = "…"` 的正文；
  - `collect_program_files`：给一堆文件/文件夹，递归收机器人程序文件
    （`.ls` / `.pc` / `.tp`），按真实路径去重、按小写路径排好；
  - `read_file_with_auto_encoding`：依次用 `utf-8` → `gbk` → `latin-1` 读，
    三种都不成才报错；
  - `has_likely_gbk_mojibake`：认「GBK 中文被当成西文读坏了」的那种乱码；
  - `is_system_file`：按 `config/system_rules.json` 的规则判一个文件算不算系统文件。
* `FileUtils._LS_TEXT_PATTERNS`：三条正则（`MULTILINE` + `IGNORECASE`），分别认
  注释整行、`COMMENT = "…"`、方括号里的名字，乱码检测会用到它们。

复刻这边一比一照抄，只做三处**说明性**的取舍，都写在这里备查：

1. `read_file_with_auto_encoding` 三种编码都不成时的最后一句，原文是抛一个 `Exception`，
   消息由 `"Failed to decode file "` ＋ 路径 ＋ `" with tried encodings: "` ＋ 编码表拼出来
   （这三个字符串都在原文的常量池里，而且那个函数的名字表里没有 `str`，所以原文用的是
   f-string）。复刻照同样的拼法抛，不吞掉错误。
2. `is_system_file` 原文带三个参数，名字表里既没有 `basename` 也没有 `open` —— 说明它
   **不自己开文件**：规则从 `config/system_rules.json` 读（`join` / `getcwd` / `exists` /
   `json.load` 都在名字表里），文件名和正文由调用方递进来，`/PROG` 与 `/ATTR` 就是拿来
   比对正文的。复刻的签名是 `is_system_file(filename, content=None, rules=None)`，比原文
   多认一种「传整条路径也行」（内部取 `basename`），少一样都不做。那份 json 没有随包抽出来，
   所以**内置默认规则读不到**：没有规则文件时一律返回 `False`，什么都不隐藏。
3. `is_theme_dark` 原文**不带参数**（名字表里没有取当前主题的那一步，所以它从哪儿读当前
   主题解不出来）；复刻多给一个可选参数 `theme`，只为让别处能问「某个主题算不算深色」，
   不给参数时行为与原文一致（读 `config.theme_mode()`，`AUTO` 再去问窗口库）。
"""

import json
import os
import re

from applog import logger

try:  # 复刻是扁平包，两种 import 路径都兜一下
    import config as _config
except Exception:  # pragma: no cover - 真出不来就退到窗口库判断
    _config = None

DARK = "Dark"
LIGHT = "Light"
AUTO = "Auto"

# 系统文件规则文件的固定位置（原文：当前工作目录下的 config/system_rules.json）
RULES_DIR = "config"
RULES_NAME = "system_rules.json"

# 规则文件的四个键，次序照原文常量池
EXACT_FILENAMES = "ExactFilenames"
FILENAME_KEYWORDS = "FilenameKeywords"
CONTAINS_STRING = "ContainsString"
NOT_CONTAINS_STRING = "NotContainsString"

# 机器人程序文件的扩展名（原文常量池里的三个）
PROGRAM_EXTENSIONS = (".ls", ".pc", ".tp")

# 依次尝试的编码，次序照原文
READ_ENCODINGS = ("utf-8", "gbk", "latin-1")

# 加载规则失败时的告警（原文话术）
RULES_LOAD_FAILED = "加载系统文件过滤规则失败: "
# 三种编码都读不成时抛的那句话（原文的三个字符串片段）
DECODE_FAILED = "Failed to decode file "
DECODE_TRIED = " with tried encodings: "
# 读文件那个方法的说明（原文就是带首尾空格的这一句）
READ_DOC = " 自动尝试多种编码读取文件 "


def normalize_line_endings(text):
    """统一换行符为 \\n。"""
    return (text or "").replace("\r\n", "\n").replace("\r", "\n")


def is_theme_dark(theme=None):
    """判断指定主题是否为深色模式 (支持 DARK/AUTO/LIGHT)。

    `theme` 给 `DARK` / `LIGHT` / `AUTO`（大小写不限，也认带 `.value` 的枚举）；
    不给就按复刻自己的设置问（`config.theme_mode()`）。只有 `AUTO` 才去问窗口库。
    """
    if theme is None and _config is not None:
        try:
            theme = _config.theme_mode()
        except Exception:
            theme = None
    value = getattr(theme, "value", theme)
    value = str(value or "").strip().upper()
    if value == DARK.upper():
        return True
    if value == AUTO.upper():
        try:
            from qfluentwidgets import isDarkTheme
            return bool(isDarkTheme())
        except Exception:
            return False
    return False


class FileUtils(object):
    """原文 `FileUtils`：全是静态方法，不持有状态。"""

    # 三条通用正则（原文 `_LS_TEXT_PATTERNS`，都是 MULTILINE + IGNORECASE）
    _LS_TEXT_PATTERNS = [
        re.compile(r"^\s*(?:\d+\s*:\s*)?!\s*(.*?)\s*;?\s*$", re.MULTILINE | re.IGNORECASE),
        re.compile(r'\bCOMMENT\s*=\s*"([^"]*)"', re.MULTILINE | re.IGNORECASE),
        re.compile(r"\b[A-Z_][A-Z0-9_]*\s*\[\s*\d+\s*:\s*([^\]\r\n]*)\]",
                   re.MULTILINE | re.IGNORECASE),
    ]

    @staticmethod
    def extract_program_comment(content):
        """从 LS 程序的 /ATTR 段中提取程序注释。"""
        match = re.search(r'COMMENT\s*=\s*"([^"]*)"', content or "")
        if match:
            return match.group(1).strip()
        return ""

    @staticmethod
    def collect_program_files(paths, extensions=None):
        """从文件/文件夹路径中递归收集机器人程序文件。

        认 `.ls` / `.pc` / `.tp`；隐藏文件与隐藏目录（点开头）跳过；同一个文件只收一次
        （按 `normcase(abspath)` 去重）；结果按小写路径排（原文就是 `sorted(…, key=str.lower)`）。

        原文这个函数收两个参数，第二个参数是什么解法里解不出来（这一层只导出名字，不导出
        字节码）；复刻这一格放「允许的扩展名」，不给就用那三个后缀。
        """
        allowed = tuple(str(item).lower() for item in (extensions or PROGRAM_EXTENSIONS))
        found = []
        seen = set()

        def add_file(path):
            stem, ext = os.path.splitext(path)
            if not stem or ext.lower() not in allowed:
                return
            full = os.path.abspath(path)
            key = os.path.normcase(full)
            if key in seen:
                return
            seen.add(key)
            found.append(full)

        for item in paths or []:
            item = str(item or "")
            if not item:
                continue
            if os.path.isfile(item):
                add_file(item)
            elif os.path.isdir(item):
                for root, dirs, names in os.walk(item):
                    dirs[:] = [name for name in dirs if not name.startswith(".")]
                    for name in names:
                        if name.startswith("."):
                            continue
                        add_file(os.path.join(root, name))
        return sorted(found, key=str.lower)

    @staticmethod
    def read_file_with_auto_encoding(path):
        """ 自动尝试多种编码读取文件 """
        tried = []
        for encoding in READ_ENCODINGS:
            tried.append(encoding)
            try:
                with open(path, "r", encoding=encoding) as handle:
                    return handle.read()
            except UnicodeDecodeError:
                continue
            except Exception:
                break
        raise Exception(DECODE_FAILED + str(path) + DECODE_TRIED + str(tried))

    @staticmethod
    def has_likely_gbk_mojibake(text):
        """检测 LS 注释或名称中被西文编码误读的 GBK 中文。

        做法照原文：先按三条正则把注释、`COMMENT = "…"`、方括号里的名字抠出来，
        再加一条「连续两个以上非 ASCII 字符」的兜底；每个片段按 `cp1252`（不行退
        `latin-1`）编回字节、再按 `gbk` 解一次，解出来的字落在常用汉字两个区间里就算一处。
        """
        if not text:
            return False
        patterns = list(FileUtils._LS_TEXT_PATTERNS)
        patterns.append(re.compile(r"[^\x00-\x7f]{2,}", re.MULTILINE))
        hits = 0
        for pattern in patterns:
            for token in pattern.findall(text):
                if isinstance(token, tuple):
                    token = token[0] if token else ""
                if not token:
                    continue
                raw = None
                for codec in ("cp1252", "latin-1"):
                    try:
                        raw = token.encode(codec)
                        break
                    except UnicodeEncodeError:
                        continue
                if not raw:
                    continue
                try:
                    fixed = raw.decode("gbk")
                except UnicodeDecodeError:
                    continue
                hits += sum(1 for char in fixed
                            if "\u3400" <= char <= "\u4dbf" or "\u4e00" <= char <= "\u9fff")
        return hits > 0

    @staticmethod
    def rules_path():
        """规则文件的绝对路径（原文：当前工作目录下的 config/system_rules.json）。"""
        return os.path.join(os.getcwd(), RULES_DIR, RULES_NAME)

    @staticmethod
    def load_system_rules(path=None):
        """读系统文件过滤规则；文件不在或读不动都返回空规则（四个键都在）。"""
        empty = {EXACT_FILENAMES: [], FILENAME_KEYWORDS: [],
                 CONTAINS_STRING: [], NOT_CONTAINS_STRING: []}
        target = path or FileUtils.rules_path()
        if not os.path.exists(target):
            return empty
        try:
            with open(target, "r", encoding="utf-8") as handle:
                data = json.load(handle) or {}
        except Exception as exc:
            logger.warning(RULES_LOAD_FAILED + str(exc))
            return empty
        rules = {}
        for key, default in empty.items():
            value = data.get(key)
            rules[key] = list(value) if isinstance(value, (list, tuple)) else list(default)
        return rules

    @staticmethod
    def is_system_file(filename, content=None, rules=None):
        """ 判断是否为系统文件 """

        rules = rules if isinstance(rules, dict) else FileUtils.load_system_rules()
        name = os.path.basename(str(filename or ""))
        if not name:
            return False
        lower = name.lower()
        for item in rules.get(EXACT_FILENAMES) or []:
            if str(item).lower() == lower:
                return True
        for item in rules.get(FILENAME_KEYWORDS) or []:
            if str(item).lower() in lower:
                return True
        contains = rules.get(CONTAINS_STRING) or []
        missing = rules.get(NOT_CONTAINS_STRING) or []
        if content is None:
            return False
        if any(str(item) in content for item in contains):
            return True
        if any(str(item) not in content for item in missing):
            return True
        return False
