# -*- coding: utf-8 -*-
"""读变量：原文 app/core/fanuc/robot_status_operations.py 的第 70 / 121 / 137 行。

原文那个混入类 ``RobotStatusOperationsMixin``（第 22 行）有 25 个方法，这一轮
只搬「变量监控」用得到的那三个：

    _decode_fanuc_rpc_string   静态方法（第 70 行），手写一遍 JSON 转义解码，
                               遇到不认识的转义就原样留下——FANUC 的 RPC 回文
                               里常有反斜杠不是转义的情形，json.loads 会翻脸
    _parse_readva_response     类方法（第 121 行），先当 JSON 解析，坏 JSON 再
                               退回两条正则捞 status / value
    get_var_value              第 137 行，GET /comet/rpc?func=VMIP_READVA，
                               状态 0x0 才算成；值是 '\\r\\n' 就当空串

剩下 22 个（读版本、关节/笛卡尔位置、TP 控制、锁定、亮度、时间、重启、
force_btn、set_var_value、get_pos_value、del_pos_value、send_cmd…）还没搬，
COVERAGE.md 那张表里这一行列在「部分」，最后一列写着差什么。

两条跟原文不一样的地方（都为了复刻这边能自己验）：

  1. 原文一次 GET 直接 ``requests.get(url, headers=self.headers, timeout=5)``；
     复刻交给宿主对象的 ``request(url, timeout)``——``Registers`` 里那条缝，
     自测能塞假传输层，不必连着真机。
  2. 原文两处 ``print`` 换成 ``_rpc_say``：宿主有 ``say()`` 就交给它（顺手记
     一份，自检好比对），没有就直接 print，行为与原文一致。

反斜杠一律用 ``BS = chr(92)`` 拼出来，不在源码里写转义串（这个仓库栽过）。
"""

import json
import random
import re
import time
from urllib.parse import quote, urlencode

BS = chr(92)                       # 反斜杠
RPC_OK = "0x0"
RPC_EMPTY = chr(13) + chr(10)      # 原文那个 '\r\n'
RPC_TIMEOUT = 5                    # 原文 requests.get(..., timeout=5)
RPC_FAILED = u"RPC连接失败, "

#: 原文拼网址那三段：'http://' + ip + '/comet/rpc?func=VMIP_READVA&prog_name=' …
RPC_URL = ("http://%s/comet/rpc?func=VMIP_READVA"
           "&prog_name=%s&var_name=%s")

#: 原文两条正则（常量池里就是这四段）
STATUS_RE = '"status"' + BS + 's*:' + BS + 's*"([^"]*)"'
VALUE_RE = ('"value"' + BS + 's*:' + BS + 's*"((?:' + BS + BS + '.|[^"'
            + BS + BS + '])*)"')

#: 原文那一串 if：认识的转义换成对应的字，不认识的走最后那条分支原样留下
SIMPLE_ESCAPES = {
    chr(92): chr(92),              # \\  →  \
    '"': '"',                      # \"  →  "
    '/': '/',                      # \/  →  /
    'b': chr(8),                   # \b  →  退格
    'f': chr(12),                  # \f  →  换页
    'n': chr(10),                  # \n  →  换行
    'r': chr(13),                  # \r  →  回车
    't': chr(9),                   # \t  →  制表
}

#: 原文那些 FVTOOL 网址的尾巴与成功标志（注意状态串前面有一个空格）
FVTOOL_PATH = "/KAREL/FVTOOL"
FVTOOL_OK = " 200"
SUMMARY_PATH = "/MD/SUMMARY.DG"
POSREG_PATH = "/MD/POSREG.VA"
HPAV_PATH = "/MD/FVTOOL.VA"
WRITEVA_URL = ("http://%s/comet/rpc?func=VMIP_WRITEVA&prog_name=%s"
               "&var_name=%s&value=%s")
BRIGHT_URL = ("http://%s:3080/COMET/rpc?func=SET_FORM&task_id=72&id=i1"
              "&value=100&_=1765194201531")

#: 原文 get_pos_value 的两条正则：前缀 + index + 后面这一长串
POS_XYZ_TAIL = ("].*" + BS + "n.*Group:.*Config: (.*)" + BS + "r" + BS + "n"
                + ".* X: (.*) Y: (.*) Z: (.*)" + BS + "r" + BS + "n"
                + ".* W: (.*) P: (.*) R: (.*)" + BS + "r")
POS_JOIN_TAIL = ("] =.*" + BS + "n.*=" + BS + "s+(.*?)" + BS + "s+deg.*="
                 + BS + "s+(.*?)" + BS + "s+deg.*=" + BS + "s+(.*?)" + BS
                 + "s+deg.*" + BS + "n.*=" + BS + "s+(.*?)" + BS + "s+deg.*="
                 + BS + "s+(.*?)" + BS + "s+deg.*=" + BS + "s+(.*?)" + BS
                 + "s+deg")

#: 这两个的正则都是「[1,<index>」开头
POS_HEAD = BS + "[1,"

#: 原文 get_hide_tp 那两条正则与「程序被隐藏」的提示
HPAV_RE = (BS + "[FVTOOL" + BS + "]HPAV_A(.*?)(?=" + BS + "[FVTOOL" + BS
           + "])")
HPAV_ITEM_RE = "'(.*?)'"
HPAV_MISSING = u"没有找到 [FVTOOL]HPAV_A 区块"
HIDDEN_SKIP = u"程序被隐藏，跳过"

#: 原文第 481 行拿主轴的六个值当校验码原料
MASTER_COUNT = "$DMR_GRP[1].$MASTER_COUN[%d]"
MASTER_PROG = "*SYSTEM*"
VERIF_MUL = 5201314

#: 示教器亮度只认这三个值（原文 492 行那句「只能是55, 70, 100」）
BRIGHT_VALUES = (55, 70, 100)
BRIGHT_BAD = u"示教器亮度值不正确，只能是55, 70, 100"

#: 重启按钮序列：原文第 264 行那六张表，键码照抄
RESTART_KEYS_NEW = {
    'hot': (147, 209, 212, 212, 212, 13, 208, 208, 13, 13),
    'cold': (147, 209, 212, 212, 212, 13, 208, 208, 13, 208, 13),
    'ctrl': (147, 209, 212, 212, 212, 13, 208, 208, 13, 208, 208, 13),
}
RESTART_KEYS_OLD = {
    'cold': (147, 212, 13, 212, 212, 212, 13, 208, 208, 13, 13),
    'ctrl': (147, 212, 13, 212, 212, 212, 13, 208, 208, 13, 208, 13),
}
RESTART_DEFAULT_NEW = (147, 209, 212, 212, 212, 13, 208, 208, 13, 208, 13)
RESTART_DEFAULT_OLD = (147, 212, 13, 212, 212, 212, 13, 208, 208, 13, 13)
RESTART_NEW_FROM = 9.4             # 原文分新旧两套键码的版本线
RESTART_SLEEP = 0.3
RESTART_SLEEP_FIRST = 0.1


class RobotStatusOperationsMixin(object):
    """原文第 22 行那个混入类，这里只放搬过来的三个方法。

    宿主只要提供四样：``robot_ip``、``request(url, timeout)``、
    ``_response_text(response)``、``say(text)``（最后一个可缺，缺了就用 print）。
    """

    # ------------------------------------------------------------ 解码
    @staticmethod
    def _decode_fanuc_rpc_string(value):
        """原文第 70 行：逐字扫，认识的转义换掉，不认识的连反斜杠一起留着。"""
        result = []
        i = 0
        size = len(value)
        while i < size:
            ch = value[i]
            if ch != BS or i + 1 >= size:
                result.append(ch)
                i += 1
                continue
            nxt = value[i + 1]
            simple = SIMPLE_ESCAPES.get(nxt)
            if simple is not None:
                result.append(simple)
                i += 2
                continue
            if nxt == 'u' and i + 5 < size:
                # \uXXXX：四位十六进制；不是十六进制就按「不认识的转义」留下
                hex_value = value[i + 2:i + 6]
                try:
                    result.append(chr(int(hex_value, 16)))
                    i += 6
                    continue
                except ValueError:
                    result.append(BS + nxt)
                    i += 2
                    continue
            result.append(BS + nxt)
            i += 2
        return ''.join(result)

    @classmethod
    def _parse_readva_response(cls, text):
        """原文第 121 行：JSON 走不通就退回两条正则。

        两条正则都捞不到 status 时，原文是裸 ``raise``——把 json 那个异常原样
        往上扔，让 get_var_value 的 except 去打印。
        """
        try:
            data = json.loads(text)
            rpc = data['FANUC']['RPC'][0]
            return (rpc.get('status'), rpc.get('value'))
        except Exception:
            status_match = re.search(STATUS_RE, text)
            value_match = re.search(VALUE_RE, text)
            if not status_match:
                raise
            if value_match:
                value = cls._decode_fanuc_rpc_string(value_match.group(1))
            else:
                value = ''
            return (status_match.group(1), value)

    # ------------------------------------------------------------ 读一个变量
    def _rpc_say(self, text):
        """原文这里是 print；宿主有 say() 就交给它。"""
        say = getattr(self, "say", None)
        if say is not None:
            return say(text)
        print(text)

    def get_var_value(self, prog_name, var_name):
        """原文第 137 行：读一个变量的值。

        成：状态 0x0 → 值（'\\r\\n' 当空串）；状态不是 0x0 → False；
        连不上或解析炸了 → 打两行（``RPC连接失败, <网址>`` 与异常原文）→ False。
        """
        try:
            url = RPC_URL % (self.robot_ip, prog_name, var_name)
            response = self.request(url, RPC_TIMEOUT)
            status, value = self._parse_readva_response(
                self._response_text(response))
            if status == RPC_OK:
                if value == RPC_EMPTY:
                    return ''
                return value
            return False
        except Exception as error:
            self._rpc_say(RPC_FAILED + url)
            self._rpc_say(str(error))
            return False


    # ---------------------------------------------------------- 小帮手
    def _rpc_get(self, url, params=None, timeout=RPC_TIMEOUT):
        """原文每支都写 ``requests.get(url, params=..., headers=...)``。

        复刻不联网、也不认识 requests，于是把参数字典按 requests 的老规矩
        编成 ``k=v&k=v``（空格变 +，中文变 %XX），再整条交给宿主的 request。
        两条与 requests 对齐的细节：值为 None 的键整个不写；值是列表时逐个写。
        """
        pairs = []
        for key, value in (params or {}).items():
            if value is None:
                continue
            if isinstance(value, (list, tuple)):
                for item in value:
                    if item is not None:
                        pairs.append((key, item))
            else:
                pairs.append((key, value))
        if pairs:
            joiner = "&" if "?" in url else "?"
            url = url + joiner + urlencode(pairs)
        return self.request(url, timeout)

    def _rpc_json(self, response):
        """原文的 ``data.json()``：把正文当 JSON 解析。"""
        return json.loads(self._response_text(response))

    # ------------------------------------------------- 版本与连接（原文 23 行起）
    def get_robot_version(self):
        """原文第 23 行：先问 ``$APPLICATION[2]`` 里的版本号，问不到改读页面。

        第一支拿不到版本时只打一句，接着试第二支；两支都炸才回 0.0。
        """
        try:
            version = self.get_var_value('*SYSTEM*', '$APPLICATION[2]')
            if version:
                version = re.findall('V(.{3})', version)[0]
                return float(version)
        except Exception:
            self._rpc_say(u'变量获取版本号失败')
        try:
            url = 'http://' + str(self.robot_ip) + SUMMARY_PATH
            response = self.request(url, RPC_TIMEOUT)
            version = re.findall('VERSION: V(.{3})',
                                 self._response_text(response))[0]
            return float(version)
        except Exception:
            self._rpc_say(u'机器人版本号获取失败')
            return 0.0

    def check_rpc_status(self):
        """原文第 179 行：先把版本号记下来，再看 ``$KAREL_ENB`` 开没开。"""
        try:
            self.robot_version = self.get_robot_version()
            if self.get_var_value('*SYSTEM*', '$KAREL_ENB'):
                return True
            return False
        except Exception as error:
            self._rpc_say(u'RPC连接失败')
            self._rpc_say(str(error))
            return False

    def set_var_value(self, prog_name, var_name, value):
        """原文第 45 行：写一个变量的值。

        中文先按 GBK 编成 %XX（示教器那边这么认），别的转成字符串；
        9.1 以前的机器人只认正文里那一段，之后看 JSON 的 status。
        """
        try:
            if isinstance(value, str) and re.search(
                    u'[' + chr(0x4E00) + u'-' + chr(0x9FA5) + u']', value):
                value = quote(value.encode('gbk'))
            else:
                value = str(value)
            url = WRITEVA_URL % (self.robot_ip, prog_name, var_name, value)
            response = self.request(url, RPC_TIMEOUT)
            text = self._response_text(response)
            self._rpc_say(text)
            if self.robot_version < 9.1:
                if '"RPC":]}}' in text:
                    return True
                return False
            status = self._rpc_json(response)['FANUC']['RPC'][0]['status']
            if status == RPC_OK:
                return True
            return False
        except Exception as error:
            self._rpc_say(str(error))
            return False

    # ----------------------------------------------------- 位置寄存器（原文 153 行起）
    def get_pos_value(self, index):
        """原文第 153 行：从 POSREG.VA 页面里抠出一个位置寄存器。

        先按笛卡尔那套（Config/X/Y/Z/W/P/R）找，找不到再按关节那套找；
        两套都没有就是 'Uninitialized'。
        """
        try:
            index = str(index)
            url = 'http://' + str(self.robot_ip) + POSREG_PATH
            data = self._response_text(self.request(url, RPC_TIMEOUT))
            re_data = re.findall(POS_HEAD + index + POS_XYZ_TAIL, data)
            if re_data:
                new_xyz_data = []
                for xyz in re_data[0]:
                    xyz = xyz.strip()
                    new_xyz_data.append(xyz)
                return ('xyz', new_xyz_data)
            re_data = re.findall(POS_HEAD + index + POS_JOIN_TAIL, data)
            if re_data:
                return ('join', re_data[0])
            return 'Uninitialized'
        except Exception as error:
            self._rpc_say(u'RPC连接失败')
            self._rpc_say(str(error))
            return False

    def del_pos_value(self, pr_index):
        """原文第 203 行：删掉一个位置寄存器。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'posreg', 'pr_type': 'del', 'pr_index': pr_index}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    def set_join_pos_value(self, pr_index, pr_value):
        """原文第 217 行：按关节角度写一个位置寄存器（六个值逗号连起来）。"""
        pr_value_str = ','.join(map(str, pr_value))
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'posreg', 'pr_type': 'join', 'pr_index': pr_index,
                  'pr_value': pr_value_str}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    def set_xyz_pos_value(self, pr_index, pr_config, pr_value):
        """原文第 233 行：按笛卡尔坐标写一个位置寄存器（组号写死 1）。"""
        pr_value_str = ','.join(map(str, pr_value))
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'posreg', 'pr_type': 'xyz', 'grp_num': '1',
                  'pr_index': pr_index, 'pr_config': pr_config,
                  'pr_value': pr_value_str}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    # ------------------------------------------------------- 面板按键（原文 251 行起）
    def force_btn(self, btn_key):
        """原文第 251 行：往示教器硬塞一个按键（重启就是这么按出来的）。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'force_btn', 'f_btn_key': btn_key}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    def restart_robot(self, restart_type=None):
        """原文第 264 行：按一串键码把机器人重启（hot / cold / ctrl）。

        9.4 以后换了一套键码；每按一下歇 0.3 秒，哪一下没成就不往下按了。
        """
        sleep_time = RESTART_SLEEP_FIRST
        if self.robot_version >= RESTART_NEW_FROM:
            sleep_time = RESTART_SLEEP
            if restart_type == 'hot':
                btn_key_list = RESTART_KEYS_NEW['hot']
            elif restart_type == 'cold':
                btn_key_list = RESTART_KEYS_NEW['cold']
            elif restart_type == 'ctrl':
                btn_key_list = RESTART_KEYS_NEW['ctrl']
            else:
                btn_key_list = RESTART_DEFAULT_NEW
        else:
            sleep_time = RESTART_SLEEP
            if restart_type == 'cold':
                btn_key_list = RESTART_KEYS_OLD['cold']
            elif restart_type == 'ctrl':
                btn_key_list = RESTART_KEYS_OLD['ctrl']
            else:
                btn_key_list = RESTART_DEFAULT_OLD
        for key in btn_key_list:
            if self.force_btn(key):
                time.sleep(sleep_time)
            else:
                break


    # ------------------------------------------------------ 版本兼容读变量（原文 290 行起）
    def get_var_value_kl(self, prog_name, var_name):
        """原文第 290 行：读变量，9.4 以后（大于 8.3）走新版通道。"""
        if self.robot_version > 8.3:
            return self.get_var_value(prog_name, var_name)
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'getvar', 'p_name': prog_name, 'v_name': var_name}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value'].strip()
        return ''

    def set_tp_panel(self, tp_ptype, tp_id1, tp_id2=None, tp_id3=None):
        """原文第 307 行：让示教器弹一个面板（没装 FVTOOL 就回 False）。"""
        if 'FVTOOL' not in self.get_all_karel_name():
            return False
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'tp_panel', 'tp_ptype': tp_ptype,
                  'tp_panel_id1': tp_id1, 'tp_panel_id2': tp_id2,
                  'tp_panel_id3': tp_id3}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return ''

    def send_cmd(self, cmd):
        """原文第 324 行：把一句 KAREL 命令丢给示教器。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'cm', 'cmd_str': cmd}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return ''

    # ------------------------------------------------------ 读当前位置（原文 336 / 345 行）
    def get_robot_join_pos(self):
        """原文第 336 行：六个关节角，各自四舍五入到小数点后三位。"""
        join_list = []
        for i in range(1, 7):
            var_name = '$SV_INFO[1].$AXIS_POS[' + str(i) + ']'
            join_data = float(self.get_var_value_kl('*system*', var_name))
            join_data = round(join_data, 3)
            join_list.append(join_data)
        return join_list

    def get_robot_xyz_pos(self):
        """原文第 345 行：笛卡尔位置，同样保留三位小数。"""
        xyz_list = []
        for i in range(1, 7):
            var_name = '$SV_INFO[1].$CART_POS[' + str(i) + ']'
            xyz_data = float(self.get_var_value_kl('*system*', var_name))
            xyz_data = round(xyz_data, 3)
            xyz_list.append(xyz_data)
        return xyz_list

    # ---------------------------------------------------------- 时间（原文 354 / 367 行）
    def get_robot_time(self):
        """原文第 354 行：读示教器上的时间。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'get_time'}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value'].strip()
        return ''

    def set_robot_time(self, doc_time):
        """原文第 367 行：把时间写进示教器。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'set_time', 'time_32_s': doc_time}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    # ---------------------------------------------------- 示教器控制（原文 385 行起）
    def get_tp_ctrl(self, tp_name):
        """原文第 385 行：看看某个程序在示教器上被锁没锁。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'get_tp_ctrl', 'tp_name': tp_name,
                  'tp_ch_k': self.generate_verif_code()}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value'].strip()
        return ''

    def get_hide_tp(self):
        """原文第 400 行：从 FVTOOL.VA 页面里读出被隐藏的程序名。

        原文这一支没带 headers、也没写超时；复刻统一走宿主 request（5 秒），
        这是有意的一处不同，其余照抄。
        """
        url = 'http://' + str(self.robot_ip) + HPAV_PATH
        response = self.request(url, RPC_TIMEOUT)
        html_content = self._response_text(response)
        pattern = HPAV_RE
        match = re.search(pattern, html_content, re.DOTALL)
        if match:
            section = match.group(1)
            results = re.findall(HPAV_ITEM_RE, section, re.DOTALL)
            empty_count = results.count('')
            return (results, len(results), empty_count)
        self._rpc_say(HPAV_MISSING)
        return False

    def set_tp_ctrl(self, tp_name, set_ctrl):
        """原文第 419 行：锁 / 解锁示教器上的一个程序。

        原本就隐藏着的程序不给锁（直接回 True）。原文字面就是这样：
        get_hide_tp 没找到区块时回 False，这里会 unpack 失败。
        """
        set_ctrl_level = '1' if set_ctrl is True else '0'
        hide_tp_list, list_len, empty_count = self.get_hide_tp()
        self._rpc_say(str(hide_tp_list) + ' ' + str(list_len) + ' '
                      + str(empty_count))
        if tp_name in hide_tp_list and set_ctrl_level == '1':
            self._rpc_say(HIDDEN_SKIP)
            return True
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'set_tp_ctrl', 'tp_name': tp_name,
                  'tp_ch_k': self.generate_verif_code(),
                  'tp_ctrl_s_s': set_ctrl_level}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            if data['FVTOOL']['RPC']['value'].strip() == '0':
                return True
            return None
        return False

    def get_tp_lock(self, tp_name):
        """原文第 448 行：问一下程序的锁状态（401 就是没权限，回 False）。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'get_tp_lock', 'tp_name': tp_name.upper(),
                  'tp_ch_k': self.generate_verif_code()}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value'].strip()
        if data['FVTOOL']['RPC']['status'] == ' 401':
            return False
        return ''

    def set_tp_look(self, tp_name, look_flag):
        """原文第 465 行：切换示教器上的查看级别（[3] 或 [0]）。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'set_tp_lock', 'tp_name': tp_name.upper(),
                  'tp_ch_k': self.generate_verif_code(),
                  'm_sys_lev_s': [3] if look_flag else [0]}
        response = self._rpc_get(url, params)
        data = self._rpc_json(response)
        self._rpc_say(str(data))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value'].strip()
        return ''

    def generate_verif_code(self):
        """原文第 481 行：拿六个主轴计数值算一个「我是谁」的校验码。

        随机挑一个乘以 5201314（原文写死的数），所以每次都不一样。
        """
        tp_master_list = []
        for i in range(1, 7):
            tp_master_list.append(int(self.get_var_value_kl(
                MASTER_PROG, MASTER_COUNT % i)))
        random_master = random.choice(tp_master_list)
        code = int(random_master * VERIF_MUL)
        return code

    def set_tp_bright(self, bright_value):
        """原文第 492 行：调示教器亮度，只认 55 / 70 / 100。

        原文这一支打到 :3080 的 COMET/rpc（网址里还带着两个写死的参数）；
        复刻把它交给宿主 request，端口由宿主决定，这是第二处有意不同。
        """
        if bright_value not in BRIGHT_VALUES:
            self._rpc_say(BRIGHT_BAD)
            return False
        url = BRIGHT_URL % self.robot_ip
        params = {'func': 'set_tp_bright', 'tp_bright_s': bright_value}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return True
        return False

    def check_fvtool_version(self):
        """原文第 191 行：问 FVTOOL 自己的版本号。"""
        url = 'http://' + str(self.robot_ip) + FVTOOL_PATH
        params = {'func': 'getver'}
        data = self._rpc_json(self._rpc_get(url, params))
        if data['FVTOOL']['RPC']['status'] == FVTOOL_OK:
            return data['FVTOOL']['RPC']['value']
        return False


class Answer(object):
    """一个网页应答（状态码 + 正文）。

    第 161 轮补的外壳：第 157 轮的版本在第 160 轮整份覆盖时丢了，
    这里只按当时探针（_study/tmp60/_j157.py）用到的接口把最小的一份放回来：
    ``Answer(200, 正文)``、``.status``、``.text``、``.json()``。
    """

    def __init__(self, status, text):
        self.status = status
        self.text = text

    def json(self):
        return json.loads(self.text)


class WebTransport(object):
    """第 163 轮：把「整条网址」翻成 ``WebServer.page(path)`` 的一层。

    原文的 FanucWebserverTool 一个对象既能发网页也能发 RPC，所以
    ``RobotStatusOperationsMixin`` 那 27 支里写的是整条网址
    （``http://ip:port/comet/rpc?...``）。复刻这边把两件事拆成了两个类：
    ``fanucweb.WebServer`` 只认 path。这层做的就是剥掉 ``http://ip[:port]``，
    把状态码和正文包回 :class:`Answer`；方法不是 GET 就明确报错，不假装成功。
    """

    def __init__(self, web):
        self.web = web

    def __call__(self, url, method=None, timeout=None):
        if method is not None and str(method).upper() != u'GET':
            raise ValueError(u'transport 只会发 GET，收到方法 %r' % (method,))
        path = str(url)
        cut = path.find(u'://')
        if cut >= 0:
            path = path[cut + 3:]
            slash = path.find(u'/')
            path = path[slash:] if slash >= 0 else u'/'
        code, text = self.web.page(path)
        return Answer(code, text)


class RobotStatus(RobotStatusOperationsMixin):
    """把 27 支方法装在一个能直接用的对象上（联网那层从外面注入）。

    原文没有这个类，它是复刻这边的手柄：给一个「网站对象」（有 ip / port）、
    一个 transport（收整条网址，回 Answer 或正文）、一个 log（收一句话），
    就能在不上机器人、不联网的前提下把每一支跑一遍。第 161 轮补回。
    """

    def __init__(self, web, transport=None, log=None):
        self.web = web
        self.robot_ip = str(getattr(web, u'ip', u'127.0.0.1'))
        self.port = getattr(web, u'port', 80)
        self.transport = transport
        self.log = log
        self.printed = []

    def request(self, url, timeout=None):
        if self.transport is None:
            raise IOError(u'没有可用的 transport')
        return self.transport(url, None, timeout)

    def _response_text(self, response):
        if isinstance(response, Answer):
            return response.text
        if isinstance(response, str):
            return response
        text = getattr(response, 'text', None)
        if text is None:
            raise ValueError(u'应答里没有正文')
        return text

    def say(self, text):
        text = str(text)
        self.printed.append(text)
        if callable(self.log):
            self.log(text)

    def get_all_karel_name(self):
        return []


# ------------------------------------------------------------------ 自检
class _FakeTool(RobotStatusOperationsMixin):
    """假宿主：request 直接回一段写死的正文，say 记进 printed。"""

    def __init__(self, text=None, boom=None):
        self.robot_ip = "10.0.0.9"
        self.text = text
        self.boom = boom
        self.printed = []
        self.calls = []

    def request(self, url, timeout=None):
        self.calls.append((url, timeout))
        if self.boom is not None:
            raise self.boom
        return self

    def _response_text(self, response):
        return self.text

    def say(self, text):
        self.printed.append(text)
        print(text)


def _selfcheck():
    failed = 0

    def check(label, got, want):
        nonlocal failed
        if got == want:
            print(u"  好  %s" % label)
        else:
            failed += 1
            print(u"  错  %s：得到 %r，应该是 %r" % (label, got, want))

    def ok(text):
        return _FakeTool(text=text)

    print(u"解码")
    check(u"普通字", RobotStatusOperationsMixin._decode_fanuc_rpc_string("abc"),
          "abc")
    check(u"空串", RobotStatusOperationsMixin._decode_fanuc_rpc_string(""), "")
    check(u"\\\\ 变一个反斜杠",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string("a" + BS + BS + "b"),
          "a" + BS + "b")
    check(u'\\" 变引号',
          RobotStatusOperationsMixin._decode_fanuc_rpc_string("a" + BS + '"b'),
          'a"b')
    check(u"\\n 变换行",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string("a" + BS + "nb"),
          "a" + chr(10) + "b")
    check(u"\\t 变制表",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(BS + "t"),
          chr(9))
    check(u"\\b / \\f",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(
              BS + "b" + BS + "f"), chr(8) + chr(12))
    check(u"\\u0041 变 A",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(BS + "u0041"), "A")
    check(u"\\u00e9 变 é",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(BS + "u00e9"),
          chr(0xE9))
    check(u"\\u 后面不是十六进制：原样留",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(BS + "uZZZZ"),
          BS + "uZZZZ")
    check(u"不认识的 \\q：原样留",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string("a" + BS + "q"),
          "a" + BS + "q")
    check(u"结尾单独一个反斜杠：原样留",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string("a" + BS),
          "a" + BS)
    check(u"\\u 太短（只剩两位）：原样留",
          RobotStatusOperationsMixin._decode_fanuc_rpc_string(BS + "u12"),
          BS + "u12")

    print(u"解析回文")
    check(u"标准 JSON",
          RobotStatusOperationsMixin._parse_readva_response(
              '{"FANUC":{"RPC":[{"status":"0x0","value":"42"}]}}'),
          ("0x0", "42"))
    check(u"坏 JSON 走正则（值里有 \\\\）",
          RobotStatusOperationsMixin._parse_readva_response(
              '{"FANUC":{"RPC":[{"status":"0x0","value":"a' + BS + BS
              + '"}]}'), ("0x0", "a" + BS))
    check(u"正则里没有 value 段：值当空串",
          RobotStatusOperationsMixin._parse_readva_response(
              '"status":"0x2"'), ("0x2", ""))

    print(u"读变量")
    tool = ok('{"FANUC":{"RPC":[{"status":"0x0","value":"7"}]}}')
    check(u"成功给值", tool.get_var_value("P1", "$R[1]"), "7")
    check(u"网址照原文拼",
          tool.calls[0][0],
          "http://10.0.0.9/comet/rpc?func=VMIP_READVA&prog_name=P1"
          "&var_name=$R[1]")
    check(u"超时 5 秒", tool.calls[0][1], 5)
    check(u"状态不是 0x0 给 False",
          ok('{"FANUC":{"RPC":[{"status":"0x2","value":"7"}]}}'
             ).get_var_value("P1", "V"), False)
    check(u"值是回车换行就当空串",
          ok('{"FANUC":{"RPC":[{"status":"0x0","value":"' + BS + 'r'
             + BS + 'n"}]}}').get_var_value("P1", "V"), "")
    boom = _FakeTool(boom=IOError(u"连不上"))
    check(u"连不上给 False", boom.get_var_value("P1", "V"), False)
    check(u"连不上打两行", boom.printed,
          [RPC_FAILED + "http://10.0.0.9/comet/rpc?func=VMIP_READVA"
           "&prog_name=P1&var_name=V", u"连不上"])
    bad = ok(u"什么都解析不出来")
    check(u"解析炸了也给 False", bad.get_var_value("P1", "V"), False)
    check(u"解析炸了打两行且第一行是那句", bad.printed[0].startswith(RPC_FAILED),
          True)

    print(u"自检%s（%d 处不对）" % (u"通过" if not failed else u"失败", failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(_selfcheck())
