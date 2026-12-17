# -*- coding: utf-8 -*-
"""寄存器与 I/O 的网页操作：原文 app/core/fanuc/register_operations.py。

原文是一个混入类 ``RegisterOperationsMixin``（第 22 行），44 个方法全挂在
``FanucWebserverTool`` 上，靠 ``self.robot_ip``、``self.headers``、
``self.support_type``、``self._response_text()``、``self.str_encode()`` 五样
东西跟控制器说话。这里把它重建成一个独立的 ``Registers`` 对象，接口名、
网址、正则、提示语一律照原文，只把「怎么发请求」抽成一条缝
（``transport(path, timeout)``），这样自测能塞一个假传输层，不必有真机。

原文分四类，规律很整齐，所以下面用「规格表 + 一行方法」写，免得四十段复制：

    read_*    GET /karel/ComGet?sFc=NN   拿网页 → 正则切行 → 返回列表
    write_*   GET /karel/ComSet?sComment=…&sIndx=…&sFc=NN   直接返回响应对象
    delete_*  先 read_*，再按 index 一个个 write_*；'all' 表示整片清
    get_*_comment_data  读 .VA 文件，切出「编号 → 注释」

四类各自的「不支持」返回值（原文就是这样，跟 fanucweb.STATUS_TEXT 的编号
不是一套，别混）：读 503、写 504、删 505；另有 read_user_alarm 读空返回
500、read_pr_data / read_user_alarm 不是 200 就把状态码当返回值。

数字是原文的：sFc 28/29/30/31/32/33/34/35/76 是读，1/2/3/14/15/4/5/6…19 是
写。全部从常量池逐条读过（_study/tmp60/_strings156.txt 与 _spec156.py）。

这里没有一个字被窗口 import，界面不变；也没有任何一次真机试过——自测跑的是
假传输层（文件末尾 ``__main__``）。
"""

import html
import http.client
import gzip
import re
import socket

from fanucweb import headers_for, response_text, str_encode

# 原文一个类里有四支混入（读寄存器、I/O、程序、机器人状态）；复刻按模块分开，
# 这里只接上「读变量」那三支（get_var_value 与它的两个帮手，见 fanuc_status.py）。
from fanuc_status import RobotStatusOperationsMixin

# ---------------------------------------------------------------- 三条正则
# 原文常量（带真换行，不是转义）：
#   三列：名字 / 值 / 注释      —— 数值、字符串寄存器、用户报警
TWO_ROW = (r'<tr>' '\n' r'.*"center">(.*?)</td>' '\n' r'.*' '\n' r'.*' '\n'
           r'.*value="(.*?)"' '\n' r'.*' '\n' r'.*' '\n' r'.*' '\n'
           r'.*value="(.*?)"')
#   两列：名字 / 值            —— 位置寄存器、标签
ONE_ROW = (r'<tr>' '\n' r'.*"center">(.*?)</td>' '\n' r'.*' '\n' r'.*' '\n'
           r'.*value="(.*?)"')
#   四列：名字 / 值 / 名字 / 值 —— 机器人、数字、组、模拟 I/O 两两成对
IO_ROW = (r'<tr>' '\n' r'.*">(.*?)</td>' '\n' r'.*' '\n' r'.*' '\n'
          r'  value="(.*)"' '\n' r'.*' '\n'
          r'.*">(.*?)</td>' '\n' r'.*' '\n' r'.*' '\n'
          r'  value="(.*)"' '\n' r'.*' '\n' r'</tr>')
# 删除时从名字里抠出编号，原文是 '\[(\d+)]'（右括号不进方括号）
INDEX_IN_NAME = r'\[(\d+)]'

# ---------------------------------------------------------------- 两个 .VA
FRAMEVAR_PATH = "/MD/FRAMEVAR.VA"
FRAME_TOOL = (r"Field:\s*SETUP_DATA\[1,1,(\d+)\]\.\$COMMENT\s+"
              r"Access:\s*RW:\s*STRING\[29\]\s*=\s*'(.*?)'")
FRAME_USER = (r"Field:\s*SETUP_DATA\[1,3,(\d+)\]\.\$COMMENT\s+"
              r"Access:\s*RW:\s*STRING\[29\]\s*=\s*'(.*?)'")
SYMOTN_PATH = "/MD/SYMOTN.VA"
PAYLOAD_ROW = (r"Field:\s*\$PLST_GRP1\[(\d+)\]\.\$COMMENT\s+"
               r"Access:\s*RO:\s*STRING\[17\]\s*=\s*'(.*?)'")

# --------------------------------------------------------------- 读的规格
# fc 是网址里的 sFc；timeout None 表示原文没写超时；check 表示原文先看
# status_code 是不是 200，不是就把状态码返回去。
READ = {
    "r": dict(cn="数值寄存器(R)", en="Numeric Registers", fc=28,
              pattern=TWO_ROW, timeout=None, check=False,
              unsupported="不支持读取R寄存器"),
    "pr": dict(cn="位置寄存器(PR)", en="Position Registers", fc=29,
               pattern=ONE_ROW, timeout=5, check=True,
               unsupported="不支持读取PR寄存器"),
    "sr": dict(cn="字符串寄存器(SR)", en="String Registers", fc=30,
               pattern=TWO_ROW, timeout=None, check=False,
               unsupported="不支持读取SR寄存器"),
    "alarm": dict(cn="用户报警", en="User Alarms", fc=31,
                  pattern=TWO_ROW, timeout=5, check=True,
                  unsupported="不支持读取用户报警"),
    "rio": dict(cn="机器人I/O", en="Robot I/O", fc=32,
                pattern=IO_ROW, timeout=None, check=False,
                unsupported="不支持读取机器人IO"),
    "dio": dict(cn="数字I/O", en="Digital I/O", fc=33,
                pattern=IO_ROW, timeout=None, check=False,
                unsupported="不支持读取数字IO"),
    "gio": dict(cn="组I/O", en="Group I/O", fc=34,
                pattern=IO_ROW, timeout=None, check=False,
                unsupported="不支持读取组IO"),
    "aio": dict(cn="模拟I/O", en="Analog I/O", fc=35,
                pattern=IO_ROW, timeout=None, check=False,
                unsupported="不支持读取模拟IO"),
    "flag": dict(cn="标签", en="Flag", fc=76,
                 pattern=ONE_ROW, timeout=None, check=False,
                 unsupported="不支持读取标志"),
}

# --------------------------------------------------------------- 写的规格
# 注释走 ComSet?sComment=…；值走 ComSet?sValue=…。timeout 5 只有三支有
# （数值寄存器注释、用户报警注释，原文就这两个多写了超时）。
WRITE_COMMENT = {
    "r": dict(cn="数值寄存器(R)", en="Numeric Registers", fc=1, timeout=5,
              unsupported="不支持写入数值寄存器注释"),
    "pr": dict(cn="位置寄存器(PR)", en="Position Registers", fc=3, timeout=None,
               unsupported="不支持写入位置寄存器注释"),
    "sr": dict(cn="字符串寄存器(SR)", en="String Registers", fc=14, timeout=None,
               unsupported="不支持写入字符串寄存器注释"),
    "alarm": dict(cn="用户报警", en="User Alarms", fc=4, timeout=5,
                  unsupported="不支持写入用户报警注释"),
    "ri": dict(cn="机器人I/O", en="Robot I/O", fc=6, timeout=None,
               unsupported="不支持写入RI注释"),
    "ro": dict(cn="机器人I/O", en="Robot I/O", fc=7, timeout=None,
               unsupported="不支持写入RO注释"),
    "di": dict(cn="数字I/O", en="Digital I/O", fc=8, timeout=None,
               unsupported="不支持写入DI注释"),
    "do": dict(cn="数字I/O", en="Digital I/O", fc=9, timeout=None,
               unsupported="不支持写入DO注释"),
    "gi": dict(cn="组I/O", en="Group I/O", fc=10, timeout=None,
               unsupported="不支持写入GI注释"),
    "go": dict(cn="组I/O", en="Group I/O", fc=11, timeout=None,
               unsupported="不支持写入GO注释"),
    "ai": dict(cn="模拟I/O", en="Analog I/O", fc=12, timeout=None,
               unsupported="不支持写入AI注释"),
    "ao": dict(cn="模拟I/O", en="Analog I/O", fc=13, timeout=None,
               unsupported="不支持写入AO注释"),
    "f": dict(cn="标签", en="Flag", fc=19, timeout=None,
              unsupported="不支持写入标签注释"),
}

# --------------------------------------------------------------- 删的规格
# check_col 是「这一行算不算有值」看哪一列，name_col 是名字列；have 是那一列
# 空的写法（原文对数值寄存器比 '0'，别的比 ''，用户报警严重度比 '6'）。
# 三句话：整片（all）、单个（one）、越界（fail），{i} 是编号。
DELETE = {
    "r_comment": dict(read="r", check_col=1, name_col=0, have="",
                      writer="write_r_comment", arg="",
                      all_msg="删除R注释{i}", one_msg="删除R注释{i}",
                      fail_msg="删除R寄存器{i}注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                      unsupported="不支持删除R注释"),
    "r_value": dict(read="r", check_col=2, name_col=0, have="0",
                    writer="write_r_value", arg=0,
                    all_msg="赋值R{i}为0", one_msg="赋值R{i}为0",
                    fail_msg="删除R寄存器{i}的值失败，原因为：" + "超出索引范围或者index形参不是int类型",
                    unsupported="不支持删除R值"),
    "pr_comment": dict(read="pr", check_col=1, name_col=0, have="",
                       writer="write_pr_comment", arg="",
                       all_msg="删除PR注释{i}", one_msg="删除PR注释{i}",
                       fail_msg="删除PR寄存器{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除PR注释"),
    "sr_comment": dict(read="sr", check_col=1, name_col=0, have="",
                       writer="write_sr_comment", arg="",
                       all_msg="删除SR注释{i}", one_msg="删除SR注释{i}",
                       fail_msg="删除SR寄存器{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除SR注释"),
    "sr_value": dict(read="sr", check_col=2, name_col=0, have="",
                     writer="write_sr_value", arg="",
                     all_msg="赋值SR{i}为空", one_msg="赋值SR{i}为空",
                     fail_msg="删除SR{i}寄存的值失败，原因为：" + "超出索引范围或者index形参不是int类型",
                     unsupported="不支持删除SR值"),
    "alarm": dict(read="alarm", check_col=1, name_col=0, have="",
                  writer="write_alarm_comment", arg="",
                  all_msg="删除用户报警{i}", one_msg="删除用户报警{i}",
                  fail_msg="删除用户报警{i}失败，原因为：" + "超出索引范围或者index形参不是int类型",
                  unsupported="不支持删除用户报警"),
    "alarm_severity": dict(read="alarm", check_col=2, name_col=0, have="6",
                           writer="write_alarm_value", arg=6,
                           all_msg="删除用户报警严重度{i}", one_msg="删除用户报警{i}严重度",
                           fail_msg="删除用户报警{i}严重度，原因为：" + "超出索引范围或者index形参不是int类型",
                           unsupported="不支持删除用户报警严重度"),
    "ro_comment": dict(read="rio", check_col=3, name_col=2, have="",
                       writer="write_ro_comment", arg="",
                       all_msg="删除RO注释{i}", one_msg="删除RO{i}注释",
                       fail_msg="删除RO{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除RO注释"),
    "ri_comment": dict(read="rio", check_col=1, name_col=0, have="",
                       writer="write_ri_comment", arg="",
                       all_msg="删除RI注释{i}", one_msg="删除RI{i}注释",
                       fail_msg="删除RI{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除RI注释"),
    "do_comment": dict(read="dio", check_col=3, name_col=2, have="",
                       writer="write_do_comment", arg="",
                       all_msg="删除DO注释{i}", one_msg="删除DO{i}注释",
                       fail_msg="删除DO{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除DO注释"),
    "di_comment": dict(read="dio", check_col=1, name_col=0, have="",
                       writer="write_di_comment", arg="",
                       all_msg="删除DI注释{i}", one_msg="删除DI{i}注释",
                       fail_msg="删除DI{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除DI注释"),
    "go_comment": dict(read="gio", check_col=3, name_col=2, have="",
                       writer="write_go_comment", arg="",
                       all_msg="删除GO注释{i}", one_msg="删除GO{i}注释",
                       fail_msg="删除GO{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除GO注释"),
    "gi_comment": dict(read="gio", check_col=1, name_col=0, have="",
                       writer="write_gi_comment", arg="",
                       all_msg="删除GI注释{i}", one_msg="删除GI{i}注释",
                       fail_msg="删除GI{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除GI注释"),
    "ao_comment": dict(read="aio", check_col=3, name_col=2, have="",
                       writer="write_ao_comment", arg="",
                       all_msg="删除AO注释{i}", one_msg="删除AO{i}注释",
                       fail_msg="删除AO{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除AO注释"),
    "ai_comment": dict(read="aio", check_col=1, name_col=0, have="",
                       writer="write_ai_comment", arg="",
                       all_msg="删除AI注释{i}", one_msg="删除AI{i}注释",
                       fail_msg="删除AI{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                       unsupported="不支持删除AI注释"),
    "label_comment": dict(read="flag", check_col=1, name_col=0, have="",
                          writer="write_f_comment", arg="",
                          all_msg="删除标签注释{i}", one_msg="删除标签{i}注释",
                          fail_msg="删除标签{i}的注释失败，原因为：" + "超出索引范围或者index形参不是int类型",
                          unsupported="不支持删除标签注释"),
}


READERS = {
    "r": "read_r_data", "pr": "read_pr_data", "sr": "read_sr_data",
    "alarm": "read_user_alarm", "rio": "read_rio", "dio": "read_dio",
    "gio": "read_gio", "aio": "read_aio", "flag": "read_flag",
}


class Response(object):
    """原文 ``requests`` 的响应，这里只留它用到的两样：状态码与正文。"""

    def __init__(self, status_code=200, content=b"", declared=""):
        self.status_code = status_code
        self.content = content if isinstance(content, bytes) else str(content).encode("utf-8")
        self.declared = declared

    @property
    def text(self):
        return response_text(self.content, self.declared)

    def __repr__(self):
        return "Response(%d, %d 字节)" % (self.status_code, len(self.content))


class Registers(RobotStatusOperationsMixin):
    """一台控制器的寄存器与 I/O。

    ``web`` 是任何带 ``ip`` / ``user`` / ``password`` / ``port`` 的东西
    （复刻的 ``fanucweb.WebServer`` 就是）。``transport`` 是
    ``(path, timeout) -> Response``；不给就走真 HTTP。
    """

    def __init__(self, web, support_type="", transport=None, log=None):
        self.web = web
        self.robot_ip = getattr(web, "ip", web)
        self.user = getattr(web, "user", "")
        self.password = getattr(web, "password", "")
        self.port = getattr(web, "port", 80)
        self.support_type = support_type or getattr(web, "support_type", "") or ""
        self.transport = transport or getattr(web, "transport", None) or self._get
        self.log = log
        self.printed = []          # 原文都往 stdout 打，自测时顺手记一份

    # ------------------------------------------------------------- 管道
    def _get(self, path, timeout=None):
        """一次 GET；返回 Response，四种连不上的情形抛原文那四类异常。"""
        connection = http.client.HTTPConnection(self.robot_ip, self.port or 80,
                                                timeout=timeout)
        try:
            connection.request("GET", path,
                               headers=headers_for(self.robot_ip, self.user,
                                                   self.password, self.port))
            answer = connection.getresponse()
            raw = answer.read()
            if (answer.getheader("Content-Encoding") or "").lower() == "gzip":
                raw = gzip.decompress(raw)
            return Response(answer.status, raw,
                            answer.getheader("Content-Type") or "")
        except socket.timeout:
            raise RegisterTimeout("请求超时：%s 秒内没有回应" % (timeout,))
        finally:
            connection.close()

    def request(self, url, timeout=None):
        """原文拼的是整条网址；传输层只认路径，这里把主机名剪掉。"""
        rest = url.split("://", 1)[-1]
        cut = rest.find("/")
        return self.transport(rest[cut:] if cut >= 0 else "/", timeout)

    def _response_text(self, response):
        """原文第 131 行那一支：正文按页面说的编码读出来。"""
        if isinstance(response, str):
            return response
        return response.text

    def str_encode(self, text):
        """原文第 120 行：GB2312，再百分号编码。"""
        return str_encode(text)

    def say(self, text):
        self.printed.append(text)
        print(text)

    def supported(self, cn, en):
        """原文一律写成「中文名在支持列表里，或英文名在」。"""
        return cn in (self.support_type or "") or en in (self.support_type or "")

    # ------------------------------------------------------------- 读
    def read(self, kind):
        spec = READ[kind]
        if not self.supported(spec["cn"], spec["en"]):
            self.say(spec["unsupported"])
            return 503
        url = "http://" + str(self.robot_ip) + "/karel/ComGet?sFc=%d" % spec["fc"]
        response = self.request(url, spec["timeout"])
        if spec["check"]:
            if response.status_code != 200:
                return response.status_code
        text = self._response_text(response)
        found = re.findall(spec["pattern"], text)
        # 这台控制器的 ComGet 先写注释框、再写数值框。原文字面把第二列当值，
        # 所以这里对调，界面上的「值」才是寄存器里的数。
        if kind in ("r", "sr") and "strComment" in text and isinstance(found, list):
            found = [(name, value, comment) for name, comment, value in found]
        return found

    def read_r_data(self):
        """数值寄存器：名字 / 值 / 注释。（原文第 23 行）"""
        return self.read("r")

    def read_pr_data(self):
        """位置寄存器：名字 / 值（超时 5 秒，非 200 返回状态码）。（第 34 行）"""
        return self.read("pr")

    def read_sr_data(self):
        """字符串寄存器：名字 / 值 / 注释。（第 48 行）"""
        return self.read("sr")

    def read_user_alarm(self):
        """用户报警：编号 / 文字 / 严重度；读空算失败 500。（第 59 行）"""
        result = self.read("alarm")
        if not result:
            self.say("读取用户报警失败：响应中未找到报警数据")
            return 500
        if not isinstance(result, list):
            return result
        return [(index, html.unescape(comment), severity)
                for index, comment, severity in result]

    # ------------------------------------------------- 监控面板用的两条桥
    def read_support_type(self):
        """原文 fanuc_webserver_tool.py:71：先问控制器支持哪些信号名。

        原文打开 /KAREL/ComLinks，用 ``<h3>(.*)</h3>`` 取出标题。标题里有
        「数值寄存器(R)」或 Numeric Registers 才回 200，并把标题列表放进
        support_type。连不上回 503，页在但没有这项回 502。
        没有 page() 的测试替身仍走 io_names()。
        """
        page = getattr(self.web, "page", None)
        if page is None:
            names = self.web.io_names() if hasattr(self.web, "io_names") else []
            if not names:
                return 503
            if not self.support_type:
                self.support_type = " ".join(names)
            return 200
        try:
            code, text = page("/KAREL/ComLinks")
        except Exception:
            return 503
        if code != 200:
            if code in (401, 403):
                return code
            return 503 if not code else 500
        headings = re.findall(r"<h3>(.*)</h3>", text or "")
        self.support_type = headings
        if "数值寄存器(R)" in headings or "Numeric Registers" in headings:
            return 200
        return 502

    def get_io_status_list(self, io_type):
        """原文 io_operations.py:71：/MD/SUMMARY.DG 汇总页里的 (序号, ON/OFF, 注释)。

        复刻把那一页拆成 fanucweb.parse_io_rows（正则那一层）+ WebServer.io_rows
        （取页那一层）。监控面板按元组读序号和状态，所以字典行在这里收成元组。
        """
        rows = self.web.io_rows(io_type)
        if rows and isinstance(rows[0], dict):
            return [(row["index"], row["status"], row["comment"]) for row in rows]
        return rows

    def read_rio(self):
        """机器人 I/O：两对名字 / 值。（第 77 行）"""
        return self.read("rio")

    def read_dio(self):
        """数字 I/O：两对名字 / 值。（第 89 行）"""
        return self.read("dio")

    def read_gio(self):
        """组 I/O：两对名字 / 值。（第 101 行）"""
        return self.read("gio")

    def read_aio(self):
        """模拟 I/O：两对名字 / 值。（第 113 行）"""
        return self.read("aio")

    def read_flag(self):
        """标签：名字 / 值。（第 125 行）"""
        return self.read("flag")

    # ------------------------------------------------------------- 写
    def write_comment(self, kind, index, comment):
        spec = WRITE_COMMENT[kind]
        if not self.supported(spec["cn"], spec["en"]):
            self.say(spec["unsupported"])
            return 504
        comment = self.str_encode(comment)
        url = ("http://" + str(self.robot_ip)
               + "/karel/ComSet?sComment=%s&sIndx=%s&sFc=%d"
               % (comment, index, spec["fc"]))
        return self.request(url, spec["timeout"])

    def write_r_comment(self, index, comment):
        """写数值寄存器注释（超时 5 秒）。（第 136 行）"""
        return self.write_comment("r", index, comment)

    def write_pr_comment(self, index, comment):
        """写位置寄存器注释。（第 169 行）"""
        return self.write_comment("pr", index, comment)

    def write_sr_comment(self, index, comment):
        """写字符串寄存器注释。（第 180 行）"""
        return self.write_comment("sr", index, comment)

    def write_alarm_comment(self, index, comment):
        """写用户报警注释（超时 5 秒）。（第 202 行）"""
        return self.write_comment("alarm", index, comment)

    def write_ro_comment(self, index, comment):
        """写 RO 注释。（第 222 行）"""
        return self.write_comment("ro", index, comment)

    def write_ri_comment(self, index, comment):
        """写 RI 注释。（第 233 行）"""
        return self.write_comment("ri", index, comment)

    def write_do_comment(self, index, comment):
        """写 DO 注释。（第 244 行）"""
        return self.write_comment("do", index, comment)

    def write_di_comment(self, index, comment):
        """写 DI 注释。（第 255 行）"""
        return self.write_comment("di", index, comment)

    def write_go_comment(self, index, comment):
        """写 GO 注释。（第 266 行）"""
        return self.write_comment("go", index, comment)

    def write_gi_comment(self, index, comment):
        """写 GI 注释。（第 277 行）"""
        return self.write_comment("gi", index, comment)

    def write_ao_comment(self, index, comment):
        """写 AO 注释。（第 288 行）"""
        return self.write_comment("ao", index, comment)

    def write_ai_comment(self, index, comment):
        """写 AI 注释。（第 299 行）"""
        return self.write_comment("ai", index, comment)

    def write_f_comment(self, index, comment):
        """写标签注释。（第 310 行）"""
        return self.write_comment("f", index, comment)

    def write_r_value(self, index, value):
        """写数值寄存器的值。（原文第 147 行）

        支持数值寄存器才往下走；先试着转成 int，转不了就原样留着。整数给
        sRealFlag=-1，浮点数给它整数部分的位数（12.5 → 2），别的类型直接
        返回 None 并说一句。
        """
        if not self.supported(READ["r"]["cn"], READ["r"]["en"]):
            self.say("不支持写入数值寄存器值")
            return 504
        try:
            value = int(value)
        except Exception:
            try:
                value = float(value)
            except Exception:
                value = value
        if isinstance(value, int):
            real_flag = -1
        elif isinstance(value, float):
            real_flag = len(str(value).split(".")[0])
        else:
            self.say("数值寄存器值必须是整数或者浮点数")
            return None
        url = ("http://" + str(self.robot_ip)
               + "/karel/ComSet?sValue=%s&sIndx=%s&sRealFlag=%s&sFc=2"
               % (value, index, real_flag))
        return self.request(url, None)

    def write_sr_value(self, index, value):
        """写字符串寄存器的值（值也按 GB2312 编码）。（第 191 行）"""
        if not self.supported(READ["sr"]["cn"], READ["sr"]["en"]):
            self.say("不支持写入字符串寄存器值")
            return 504
        value = self.str_encode(value)
        url = ("http://" + str(self.robot_ip)
               + "/karel/ComSet?sValue=%s&sIndx=%s&sFc=15" % (value, index))
        return self.request(url, None)

    def write_alarm_value(self, index, value):
        """写用户报警的严重度（值不编码）。（第 213 行）"""
        if not self.supported(READ["alarm"]["cn"], READ["alarm"]["en"]):
            self.say("不支持写入用户报警值")
            return 504
        url = ("http://" + str(self.robot_ip)
               + "/karel/ComSet?sValue=%s&sIndx=%s&sFc=5" % (value, index))
        return self.request(url, None)

    # ------------------------------------------------------------- 删
    def delete(self, kind, index):
        """原文十六支删除共用的那套走法（第 321 行起，一支一支照抄成这样）。

        顺序跟原文一样：先读一遍（不支持也照读），再看支持列表，再分
        ``'all'`` 与单个编号；越界或类型不对只打一句、返回 None。
        """
        spec = DELETE[kind]
        del_data = getattr(self, READERS[spec["read"]])()
        reader = READ[spec["read"]]
        if not self.supported(reader["cn"], reader["en"]):
            self.say(spec["unsupported"])
            return 505
        if index == "all":
            for one in del_data:
                if one[spec["check_col"]] != spec["have"]:
                    found = re.findall(INDEX_IN_NAME, one[spec["name_col"]])[0]
                    getattr(self, spec["writer"])(found, spec["arg"])
                    self.say(spec["all_msg"].format(i=found))
            return None
        if type(index) == int and 0 < index <= len(del_data):
            getattr(self, spec["writer"])(index, spec["arg"])
            self.say(spec["one_msg"].format(i=index))
            return None
        self.say(spec["fail_msg"].format(i=index))
        return None

    def delete_r_comment(self, index):
        """清数值寄存器注释。（第 321 行）"""
        return self.delete("r_comment", index)

    def delete_r_value(self, index):
        """把数值寄存器清成 0。（第 341 行）"""
        return self.delete("r_value", index)

    def delete_pr_comment(self, index):
        """清位置寄存器注释。（第 361 行）"""
        return self.delete("pr_comment", index)

    def delete_sr_comment(self, index):
        """清字符串寄存器注释。（第 381 行）"""
        return self.delete("sr_comment", index)

    def delete_sr_value(self, index):
        """把字符串寄存器清成空串。（第 401 行）"""
        return self.delete("sr_value", index)

    def delete_user_alarm(self, index):
        """清用户报警的注释。（第 421 行）"""
        return self.delete("alarm", index)

    def delete_user_alarm_severity(self, index):
        """把用户报警的严重度写成 6。（第 441 行）"""
        return self.delete("alarm_severity", index)

    def delete_ro_comment(self, index):
        """清 RO 注释。（第 461 行）"""
        return self.delete("ro_comment", index)

    def delete_ri_comment(self, index):
        """清 RI 注释。（第 481 行）"""
        return self.delete("ri_comment", index)

    def delete_do_comment(self, index):
        """清 DO 注释。（第 501 行）"""
        return self.delete("do_comment", index)

    def delete_di_comment(self, index):
        """清 DI 注释。（第 521 行）"""
        return self.delete("di_comment", index)

    def delete_go_comment(self, index):
        """清 GO 注释。（第 541 行）"""
        return self.delete("go_comment", index)

    def delete_gi_comment(self, index):
        """清 GI 注释。（第 561 行）"""
        return self.delete("gi_comment", index)

    def delete_ao_comment(self, index):
        """清 AO 注释。（第 581 行）"""
        return self.delete("ao_comment", index)

    def delete_ai_comment(self, index):
        """清 AI 注释。（第 601 行）"""
        return self.delete("ai_comment", index)

    def delete_label_comment(self, index):
        """清标签注释。（第 621 行）"""
        return self.delete("label_comment", index)

    # ------------------------------------------------------- 两个 .VA 文件
    def get_frames_comment_data(self):
        """工具坐标系与用户坐标系的注释：{'tool': {号: 注释}, 'user': {…}}。

        原文第 641 行：读 /MD/FRAMEVAR.VA（超时 5 秒），按 SETUP_DATA[1,1,n]
        和 SETUP_DATA[1,3,n] 两条各切一遍；空注释跳过；出任何错就把已经切
        到的结果原样返回（所以两个字典都可能只填了一半）。
        """
        url = "http://" + str(self.robot_ip) + FRAMEVAR_PATH
        result = {"tool": {}, "user": {}}
        try:
            data = self._response_text(self.request(url, 5))
            tool_pattern = re.compile(FRAME_TOOL, re.IGNORECASE)
            user_pattern = re.compile(FRAME_USER, re.IGNORECASE)
            for idx, comment in tool_pattern.findall(data):
                if not comment:
                    continue
                result["tool"][int(idx)] = comment
            for idx, comment in user_pattern.findall(data):
                if not comment:
                    continue
                result["user"][int(idx)] = comment
            return result
        except Exception:
            return result

    def get_payload_comment_data(self):
        """码垛（payload）的注释：{号: 注释}。（原文第 672 行）"""
        url = "http://" + str(self.robot_ip) + SYMOTN_PATH
        result = {}
        try:
            data = self._response_text(self.request(url, 5))
            pattern = re.compile(PAYLOAD_ROW, re.IGNORECASE)
            for idx, comment in pattern.findall(data):
                if not comment:
                    continue
                result[int(idx)] = comment
            return result
        except Exception:
            return result


class RegisterTimeout(Exception):
    """原文 requests.Timeout 那一路。"""


# ================================================================= 自测
# 跑：python -u -X utf8 fanuc_registers.py
# 最后一行的「N/N 项通过」是给门禁脚本抓的真数。

def _two(name, value, comment):
    return ('<tr>' '\n'
            '  <td class="center">%s</td>' '\n'
            '  <td>x</td>' '\n'
            '  <td>y</td>' '\n'
            '  <input type="text" value="%s"' '\n'
            '  <td>a</td>' '\n'
            '  <td>b</td>' '\n'
            '  <td>c</td>' '\n'
            '  <input type="text" value="%s"' '\n' % (name, value, comment))


def _one(name, value):
    return ('<tr>' '\n'
            '  <td class="center">%s</td>' '\n'
            '  <td>x</td>' '\n'
            '  <td>y</td>' '\n'
            '  <input type="text" value="%s">' '\n' % (name, value))


def _io(one_name, one_value, two_name, two_value):
    return ('<tr>' '\n'
            '  <td title="%s">%s</td>' '\n'
            '  <td>x</td>' '\n'
            '  <td>y</td>' '\n'
            '  value="%s"' '\n'
            '  <td>z</td>' '\n'
            '  <td title="%s">%s</td>' '\n'
            '  <td>p</td>' '\n'
            '  <td>q</td>' '\n'
            '  value="%s"' '\n'
            '  a' '\n'
            '</tr>' '\n' % (one_name, one_name, one_value,
                            two_name, two_name, two_value))


class FakeWeb(object):
    def __init__(self, support_type=""):
        self.ip = "192.168.1.10"
        self.user = "u"
        self.password = "p"
        self.port = 80
        self.support_type = support_type


class Fake(object):
    """假传输层：记下每次 (路径, 超时)，按路径发事先准备的应答。"""

    def __init__(self, answers=None, fail=False):
        self.answers = answers or {}
        self.fail = fail
        self.calls = []

    def __call__(self, path, timeout=None):
        self.calls.append((path, timeout))
        if self.fail:
            raise RuntimeError("网线拔了")
        for key, value in self.answers.items():
            if path.startswith(key):
                if isinstance(value, Response):
                    return value
                return Response(200, value.encode("utf-8"))
        return Response(200, b"")

    def last(self):
        return self.calls[-1]


SUPPORTED = FakeWeb(" | ".join([spec["cn"] + " " + spec["en"] for spec in READ.values()]))


def main():
    checks = []

    def ok(name, condition, detail=""):
        checks.append((name, bool(condition), detail))

    # ---------------------------------------------------------- 读数
    fake = Fake({"/karel/ComGet?sFc=28": _two("R[1]", "5", "注释一")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    rows = reg.read_r_data()
    ok("读 R 用 sFc=28", fake.last()[0] == "/karel/ComGet?sFc=28", fake.last())
    ok("读 R 不带超时", fake.last()[1] is None, fake.last())
    ok("读 R 切出 名字/值/注释",
       rows == [("R[1]", "5", "注释一")], rows)

    fake = Fake({"/karel/ComGet?sFc=29": _one("PR[1]", "1,2,3")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    rows = reg.read_pr_data()
    ok("读 PR 用 sFc=29 且超时 5 秒",
       fake.last() == ("/karel/ComGet?sFc=29", 5), fake.last())
    ok("读 PR 切出两列", rows == [("PR[1]", "1,2,3")], rows)

    fake = Fake({"/karel/ComGet?sFc=29": Response(404, b"")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读 PR 不是 200 就返回状态码", reg.read_pr_data() == 404)

    fake = Fake({"/karel/ComGet?sFc=30": _two("SR[1]", "abc", "字符串")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读 SR 切出三列且不带超时",
       reg.read_sr_data() == [("SR[1]", "abc", "字符串")]
       and fake.last()[1] is None, fake.last())

    fake = Fake({"/karel/ComGet?sFc=31": _two("1", "报警甲 &amp; 乙", "2")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    rows = reg.read_user_alarm()
    ok("读用户报警带超时 5 秒", fake.last() == ("/karel/ComGet?sFc=31", 5), fake.last())
    ok("读用户报警把 &amp; 还原成 &",
       rows == [("1", "报警甲 & 乙", "2")], rows)

    fake = Fake({"/karel/ComGet?sFc=31": ""})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读用户报警空的时候返回 500", reg.read_user_alarm() == 500)
    ok("读空时打那句 warning",
       reg.printed and reg.printed[-1] == "读取用户报警失败：响应中未找到报警数据",
       reg.printed)

    page = _io("RI[1]", "0", "RO[1]", "1")
    for kind, fc in (("rio", 32), ("dio", 33), ("gio", 34), ("aio", 35)):
        fake = Fake({"/karel/ComGet?sFc=%d" % fc: page})
        reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
        rows = getattr(reg, "read_" + kind)()
        ok("读 %s 用 sFc=%d 切出四列" % (kind, fc),
           fake.last()[0] == "/karel/ComGet?sFc=%d" % fc
           and rows == [("RI[1]", "0", "RO[1]", "1")], (fake.last(), rows))

    fake = Fake({"/karel/ComGet?sFc=76": _one("F[1]", "1")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读标签用 sFc=76", reg.read_flag() == [("F[1]", "1")], fake.calls)

    for kind, message in (("r", "不支持读取R寄存器"), ("pr", "不支持读取PR寄存器"),
                          ("sr", "不支持读取SR寄存器"), ("rio", "不支持读取机器人IO"),
                          ("dio", "不支持读取数字IO"), ("gio", "不支持读取组IO"),
                          ("aio", "不支持读取模拟IO"), ("flag", "不支持读取标志"),
                          ("alarm", "不支持读取用户报警")):
        fake = Fake()
        reg = Registers(FakeWeb("别的控制器"), "", fake)
        got = getattr(reg, READERS[kind])()
        ok("不支持时读 %s 返回 503 并说「%s」" % (kind, message),
           got == 503 and reg.printed == [message] and not fake.calls,
           (got, reg.printed, fake.calls))

    # ---------------------------------------------------------- 写数
    fake = Fake()
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    answer = reg.write_r_comment(3, "中文")
    ok("写 R 注释用 sFc=1 与超时 5 秒",
       fake.last() == ("/karel/ComSet?sComment=%D6%D0%CE%C4&sIndx=3&sFc=1", 5),
       fake.last())
    ok("写 R 注释把响应原样交回", isinstance(answer, Response), answer)

    for kind, fc, timeout in (("pr", 3, None), ("sr", 14, None),
                              ("alarm", 4, 5), ("ri", 6, None), ("ro", 7, None),
                              ("di", 8, None), ("do", 9, None), ("gi", 10, None),
                              ("go", 11, None), ("ai", 12, None), ("ao", 13, None),
                              ("f", 19, None)):
        fake = Fake()
        reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
        getattr(reg, "write_" + kind + "_comment")(2, "甲")
        path, got_timeout = fake.last()
        ok("写 %s 注释用 sFc=%d、超时 %s" % (kind, fc, timeout),
           path.endswith("&sFc=%d" % fc) and got_timeout == timeout, fake.last())

    fake = Fake()
    reg = Registers(FakeWeb("别的控制器"), "", fake)
    ok("不支持时写 R 注释返回 504 且不发请求",
       reg.write_r_comment(1, "x") == 504 and not fake.calls
       and reg.printed == ["不支持写入数值寄存器注释"], reg.printed)

    fake = Fake()
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.write_r_value(7, 5)
    ok("写 R 值 5 给 sRealFlag=-1",
       fake.last() == ("/karel/ComSet?sValue=5&sIndx=7&sRealFlag=-1&sFc=2", None),
       fake.last())
    reg.write_r_value(7, "8")
    ok("写 R 值 '8' 也转成整数 8 给 -1",
       fake.last()[0] == "/karel/ComSet?sValue=8&sIndx=7&sRealFlag=-1&sFc=2",
       fake.last())
    reg.write_r_value(7, 12.5)
    ok("写 R 值 12.5 先被 int() 吃掉成 12、仍然给 -1（原文如此，浮点分支只在 int() 失败时才走到）",
       fake.last()[0] == "/karel/ComSet?sValue=12&sIndx=7&sRealFlag=-1&sFc=2",
       fake.last())
    reg.write_r_value(7, float("nan"))
    ok("写 R 值 nan 走到浮点分支给 sRealFlag=3",
       fake.last()[0] == "/karel/ComSet?sValue=nan&sIndx=7&sRealFlag=3&sFc=2",
       fake.last())
    ok("写 R 值给别的类型返回 None 并说一句",
       reg.write_r_value(7, ["x"]) is None
       and reg.printed[-1] == "数值寄存器值必须是整数或者浮点数", reg.printed[-1])

    fake = Fake()
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.write_sr_value(4, "中文")
    ok("写 SR 值按 GB2312 编码、sFc=15、不带超时",
       fake.last() == ("/karel/ComSet?sValue=%D6%D0%CE%C4&sIndx=4&sFc=15", None),
       fake.last())
    reg.write_alarm_value(2, 6)
    ok("写用户报警严重度用 sFc=5 且值不编码",
       fake.last() == ("/karel/ComSet?sValue=6&sIndx=2&sFc=5", None), fake.last())

    # ---------------------------------------------------------- 删除
    page = _two("R[1]", "", "注释一") + _two("R[2]", "5", "注释二")
    fake = Fake({"/karel/ComGet?sFc=28": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_r_comment("all")
    wrote = [call[0] for call in fake.calls[1:]]
    ok("整片清 R 注释只碰「值不为空」的那行",
       wrote == ["/karel/ComSet?sComment=&sIndx=2&sFc=1"], wrote)
    ok("整片清 R 注释打的编号来自名字列",
       reg.printed == ["删除R注释2"], reg.printed)

    # 原文 delete_r_value 整片时看的是「注释列是不是 '0'」（第 346 行的
    # LOAD_CONST 2 与 '0'），不是值列——照抄，所以注释是 '0' 的那行会被跳过。
    page = _two("R[1]", "5", "0") + _two("R[2]", "5", "注释二")
    fake = Fake({"/karel/ComGet?sFc=28": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_r_value("all")
    wrote = [call[0] for call in fake.calls[1:]]
    ok("整片清 R 值时注释列是 '0' 的行跳过（原文如此）",
       wrote == ["/karel/ComSet?sValue=0&sIndx=2&sRealFlag=-1&sFc=2"], wrote)
    ok("整片清 R 值说「赋值R2为0」", reg.printed == ["赋值R2为0"], reg.printed)

    fake = Fake({"/karel/ComGet?sFc=28": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("单个清 R 注释返回 None", reg.delete_r_comment(2) is None)
    ok("单个清 R 注释发的就是那一个",
       fake.calls[-1][0] == "/karel/ComSet?sComment=&sIndx=2&sFc=1", fake.calls[-1])
    ok("单个清 R 注释说「删除R注释2」", reg.printed == ["删除R注释2"], reg.printed)
    reg.delete_r_comment(99)
    ok("越界只说一句、不写",
       reg.printed[-1].startswith("删除R寄存器99注释失败，原因为："), reg.printed[-1])
    reg.delete_r_comment("abc")
    ok("编号不是整数只说一句",
       reg.printed[-1].startswith("删除R寄存器abc注释失败"), reg.printed[-1])

    fake = Fake({"/karel/ComGet?sFc=28": page})
    reg = Registers(FakeWeb("别的控制器"), "", fake)
    ok("不支持时删 R 注释返回 505，读也被挡在门口",
       reg.delete_r_comment(1) == 505 and not fake.calls
       and reg.printed == ["不支持读取R寄存器", "不支持删除R注释"], reg.printed)

    page = _io("RI[1]", "0", "RO[1]", "1")
    fake = Fake({"/karel/ComGet?sFc=32": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_ro_comment("all")
    ok("整片清 RO 注释看第 4 列、名字取第 3 列",
       fake.calls[-1][0] == "/karel/ComSet?sComment=&sIndx=1&sFc=7"
       and reg.printed == ["删除RO注释1"], (fake.calls[-1], reg.printed))

    fake = Fake({"/karel/ComGet?sFc=31": _two("ALM[1]", "报警", "2")
                 + _two("ALM[2]", "报警乙", "6")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_user_alarm_severity("all")
    ok("整片清严重度只碰不是 6 的行、写成 6、说「删除用户报警严重度1」",
       [call[0] for call in fake.calls[1:]] == ["/karel/ComSet?sValue=6&sIndx=1&sFc=5"]
       and reg.printed == ["删除用户报警严重度1"], (fake.calls, reg.printed))
    reg.delete_user_alarm_severity(1)
    ok("单个清严重度说「删除用户报警1严重度」",
       reg.printed[-1] == "删除用户报警1严重度", reg.printed[-1])

    # 名字里没有 [编号] 时原文会直接 IndexError（findall(...)[0]），这里照抄。
    fake = Fake({"/karel/ComGet?sFc=31": _two("1", "报警", "2")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    crashed = None
    try:
        reg.delete_user_alarm_severity("all")
    except IndexError:
        crashed = True
    ok("报警名字里没有 [编号] 时整片清会 IndexError（原文如此）", crashed, None)

    fake = Fake({"/karel/ComGet?sFc=76": _one("F[1]", "1")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_label_comment(1)
    ok("清标签注释说「删除标签1注释」",
       reg.printed == ["删除标签1注释"]
       and fake.calls[-1][0] == "/karel/ComSet?sComment=&sIndx=1&sFc=19",
       (reg.printed, fake.calls[-1]))

    fake = Fake({"/karel/ComGet?sFc=30": _two("SR[1]", "abc", "注")})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    reg.delete_sr_value(1)
    ok("清 SR 值说「赋值SR1为空」并写空串",
       reg.printed == ["赋值SR1为空"]
       and fake.calls[-1][0] == "/karel/ComSet?sValue=&sIndx=1&sFc=15",
       (reg.printed, fake.calls[-1]))

    # ------------------------------------------------------ 两个 .VA
    page = (
        "Field: SETUP_DATA[1,1,1].$COMMENT   Access: RW:  STRING[29] = '一号刀'\n"
        "Field: SETUP_DATA[1,1,2].$COMMENT   Access: RW:  STRING[29] = ''\n"
        "Field: SETUP_DATA[1,3,4].$COMMENT   Access: RW:  STRING[29] = '用户坐标四'\n")
    fake = Fake({"/MD/FRAMEVAR.VA": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    got = reg.get_frames_comment_data()
    ok("读坐标系注释按 1,1 与 1,3 分开、空注释跳过",
       got == {"tool": {1: "一号刀"}, "user": {4: "用户坐标四"}}, got)
    ok("读坐标系注释带超时 5 秒", fake.last()[1] == 5, fake.last())

    fake = Fake(fail=True)
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读坐标系注释出错就还空的两个字典",
       reg.get_frames_comment_data() == {"tool": {}, "user": {}}, None)

    page = ("Field: $PLST_GRP1[3].$COMMENT  Access: RO:  STRING[17] = '码垛三'\n"
            "Field: $PLST_GRP1[4].$COMMENT  Access: RO:  STRING[17] = ''\n")
    fake = Fake({"/MD/SYMOTN.VA": page})
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读码垛注释只留非空的",
       reg.get_payload_comment_data() == {3: "码垛三"}, fake.calls)

    fake = Fake(fail=True)
    reg = Registers(SUPPORTED, SUPPORTED.support_type, fake)
    ok("读码垛注释出错就还空字典", reg.get_payload_comment_data() == {}, None)

    # ------------------------------------------------------- 数一数
    names = [one for one in dir(Registers) if not one.startswith("_")]
    ok("对外可用名字 50 个（9 读 + 15 写 + 16 删 + 2 个 .VA + 8 件家什）",
       len(names) == 50, (len(names), names))

    failed = [one for one in checks if not one[1]]
    for one in failed:
        print("失败：" + one[0] + "  实际 " + repr(one[2]))
    print("%d/%d 项通过" % (len(checks) - len(failed), len(checks)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
