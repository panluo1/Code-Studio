# -*- coding: utf-8 -*-
# 原文 app/ui/components/monitor_parts/__init__.py —— 监控面板那一包的「包标记」。
#
# 第 181 轮照原文建的。原文这个文件里什么都没有：反汇编出来只有一个 <module> 代码对象，
# 字节码 4 字节（就是一句 return None），名字表 0 项、字面量表 0 项、连模块文档串都没有，
# 整个 .pyc 才 140 字节。它的全部作用就是让
#     from app.ui.components.monitor_parts.monitor_panel import ...
# 这类写法成立。
#
# 所以复刻的这个文件也**只有注释**：注释不进字节码，编译出来跟原文一样是空模块
# （0 个名字、0 个字面量），不多一句、不少一句。监控面板真正的代码在
# app/panels.py、app/monitortoken.py、app/monitoritems.py 这三个文件里，对应原文
# monitor_panel.py / monitor_slot_widget.py / monitor_controller.py /
# monitor_variable_dialog.py / monitor_variable_management.py 五支。
#
# 调用点在 app/panels.py 顶部：那里 import 一次，代表这一包真的被用上了。
