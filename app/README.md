# Code Studio

发那科机器人 LS/TP 程序编辑器。可以编辑程序、检查语法、连接控制器、上传程序，并查看寄存器和 I/O。

## 运行

```
cd app
pip install PyQt5 PyQt-Fluent-Widgets
python main.py
```

## 打包

在 `app` 目录执行 `build_exe.ps1`，生成 `dist\CodeStudio\CodeStudio.exe`。
