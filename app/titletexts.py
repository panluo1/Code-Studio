# -*- coding: utf-8 -*-
"""窗口标题、Toast 抬头、消息框标题上的那两个字，只在这里写一次（第 122 轮）。

第 118～120 轮收的是「等级 → 中文」：那张表在 `asbnmodels.PANEL_LEVELS`，说的是
**等级的名字**（`error` / `warning` / `unknown` 各叫什么）。窗口和 Toast 的抬头是
另一回事：它只是给人看的一句话。比如必填项那条 Toast，抬头写着「提示」，可它的等级
其实是 `warning`。所以标题单独立一张表，不跟等级表混在一起 —— 混在一起的话，哪天把
某个等级的说法改了，标题会跟着莫名其妙地变。

以后要换说法，只改这一个文件；界面那八处都从这里取。
"""

#: 消息框和 Toast 的抬头（本轮八处标题里六处用它）
TITLE_INFO = "提示"

#: 出错时的窗口标题（`syntaxrules.LOAD_ERROR_TITLE` 用它）
TITLE_ERROR = "错误"

__all__ = ["TITLE_INFO", "TITLE_ERROR"]
