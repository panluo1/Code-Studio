# -*- coding: utf-8 -*-
"""参考图有多大、哪几张其实是同一张 —— 只在这里写一次（第 124 轮）。

`reference/` 里那五张图的这些数，是从 PNG 头里量出来的（不是猜的）：宽高、位深、
颜色类型（2 = 不带透明的 RGB）、是否交错、文件字节数、sha256 的前 16 位。

量下来有五件事值得记住：

1. `picture-1.png` 与 `picture-2.png` 字节完全相同（sha256 一样），所以五个文件其实
   是四张画面 —— 数「我核了几张图」的时候别数成五张。
2. 只有两种尺寸：1799×1199（三张）与 2560×1528（两张），都不带透明、都不交错。
3. 这两种都比复查用的那张截图（1400×880）大，宽高比也不同（1.500 与 1.675，
   截图是 1.591），所以「跟参考图逐像素比」比不了 —— 能核的是「按它们的尺寸各开一次
   窗口，布局别崩」。
4. 开窗尺寸由 `main.py` 的 `--size 宽x高` 决定，默认还是窗口自己那 1400×880。
5. 这份数一变，`_study/tools/_v854.py` 那条自检就红 —— 它拿文件头现量来对。

    python main.py --screenshot shots/x.png --size 1799x1199
"""

#: 五张图一个文件一条；`same_as` 指向字节完全相同的那一张，没有重复就是 None。
PICTURES = (
    {"name": "picture-1.png", "width": 1799, "height": 1199, "bytes": 102327,
     "depth": 8, "colour_type": 2, "interlaced": False,
     "digest16": "fa5c3874c416b663", "same_as": None},
    {"name": "picture-2.png", "width": 1799, "height": 1199, "bytes": 102327,
     "depth": 8, "colour_type": 2, "interlaced": False,
     "digest16": "fa5c3874c416b663", "same_as": "picture-1.png"},
    {"name": "picture-3.png", "width": 1799, "height": 1199, "bytes": 100242,
     "depth": 8, "colour_type": 2, "interlaced": False,
     "digest16": "2de34175ed1bec72", "same_as": None},
    {"name": "picture-4.png", "width": 2560, "height": 1528, "bytes": 171263,
     "depth": 8, "colour_type": 2, "interlaced": False,
     "digest16": "9d2db2fde2d5a489", "same_as": None},
    {"name": "picture-5.png", "width": 2560, "height": 1528, "bytes": 227614,
     "depth": 8, "colour_type": 2, "interlaced": False,
     "digest16": "ad808656223b289b", "same_as": None},
)

#: 去掉重复那一张之后的两种尺寸 —— 从上面现取，不再另写一遍。
SIZES = tuple(sorted(set((item["width"], item["height"]) for item in PICTURES
                         if item["same_as"] is None)))

#: 复查用的那张截图的尺寸（门禁要求的那张），跟参考图无关，单独写着好对。
SCREENSHOT = (1400, 880)


def distinct():
    """去掉字节重复的那几张，剩下的就是真正要看的那几张。"""
    return tuple(item for item in PICTURES if item["same_as"] is None)


def names():
    return tuple(item["name"] for item in PICTURES)


def by_name(text):
    """按名字认一张参考图，认不出就 None。

    三种写法都认：`picture-4.png`、`ref4`、`4`（大小写、`.png` 后缀都随意）。
    第 125 轮加它，是为了 `main.py --size ref4` 这种写法能把两张参考图各自的
    尺寸直接对上，不用记住 1799x1199 与 2560x1528 这两串数字。
    """
    key = (text or "").strip().lower()
    if not key:
        return None
    if key.endswith(".png"):
        key = key[:-4]
    if key.startswith("picture-"):
        key = key[len("picture-"):]
    elif key.startswith("ref"):
        key = key[len("ref"):]
    for item in PICTURES:
        if item["name"][:-4].split("-")[-1] == key:
            return item
    return None


def size_by_name(text):
    """名字 → (宽, 高)；认不出就是 None。"""
    item = by_name(text)
    return None if item is None else (item["width"], item["height"])


def size_text(size):
    return "%dx%d" % (size[0], size[1])


def size_of(name):
    for item in PICTURES:
        if item["name"] == name:
            return (item["width"], item["height"])
    return None


def ratio(size):
    return size[0] / float(size[1])
