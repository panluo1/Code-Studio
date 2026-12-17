# -*- coding: utf-8 -*-
"""程序名单：从控制器网页服务的 /MD/PRGSTATE.DG 文本里抓「名字 类型」两列。

原文（PyInstaller 里的 app/core/fanuc/program_operations.py 第 220 行
new_get_all_program，模块偏移见 MECHANICS §22）这么做：

    url = 'http://' + self.robot_ip + '/MD/PRGSTATE.DG'
    response = requests.get(url)                 # 不传 headers，也不传 timeout
    content = self._response_text(response)
    pattern = re.compile(r'^([A-Z0-9_]+)\\s+([A-Z]+)\\s*$', re.MULTILINE)
    for match in pattern.finditer(content):
        result.append({'name': match.group(1), 'type': match.group(2)})
    return result

常量池里那个键元组是 ('name', 'type')，没有别的字段：每个程序只带名字和类型。

取到之后由 app/core/controllers/sync_controller.py 第 37 行 ProgramInfoFetcher.run
挑出 KAREL 那部分——常量池里同时有 'type'、'PC'、'name'：

    all_progs = tool.new_get_all_program()
    pc_progs = [p['name'] for p in all_progs if p.get('type') == 'PC']
    self.pc_finished.emit(pc_progs)

所以「PC 程序」= 类型列写着 PC 的那些；TP（普通 LS/TP）名单不走这条，仍由同步
那条 FTP 路给（原文 ProgramInfoFetcher 只 emit pc_progs）。本模块只做纯文本到
名单的换算，不碰网络，方便离线自测。
"""

import re

# 原文：'/MD/PRGSTATE.DG'（跟在 'http://' + 机器人 IP 后面，不带 Web Port）。
PROGRAM_STATE_PATH = "/MD/PRGSTATE.DG"
# 原文正则逐字照抄：整行只能是一个大写字母/数字/下划线组成的名字，空白，再一个
# 大写字母组成的类型；行尾空白允许。MULTILINE 让它按行匹配。
PROGRAM_STATE_PATTERN = r"^([A-Z0-9_]+)\s+([A-Z]+)\s*$"
PROGRAM_STATE_FLAGS = re.MULTILINE
# ProgramInfoFetcher.run 里比的就是这个字面量。
PC_TYPE = "PC"


def parse_program_states(content):
    """Turn the PRGSTATE text into [{'name': …, 'type': …}], in file order.

    Only the two columns the original keeps; a line that doesn't match is
    skipped silently, exactly as pattern.finditer does there.
    """
    result = []
    for match in re.finditer(PROGRAM_STATE_PATTERN, content or "",
                             PROGRAM_STATE_FLAGS):
        result.append({"name": match.group(1), "type": match.group(2)})
    return result


def pc_program_names(rows):
    """The names whose type is 'PC' — the original's list comprehension."""
    return [row.get("name") for row in rows or []
            if (row or {}).get("type") == PC_TYPE]


def split_program_states(rows):
    """# 复刻新增 — (TP 名单, PC 名单) 两半，供资源树和编辑器各拿一份。

    原文只挑 PC（ProgramInfoFetcher 只 emit pc_progs），TP 那半由同步自己留着；
    复刻把同一份文本的两半一次分好，免得再取一遍。
    """
    tp_names = []
    pc_names = []
    for row in rows or []:
        row = row or {}
        name = row.get("name")
        if not name:
            continue
        if row.get("type") == PC_TYPE:
            pc_names.append(name)
        else:
            tp_names.append(name)
    return tp_names, pc_names
