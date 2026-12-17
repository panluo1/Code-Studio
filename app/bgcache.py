# -*- coding: utf-8 -*-
"""编辑器背景图片的缓存副本（原程序 app/core/background_image_cache.py）。

原程序选中的图不留在原地：它把图**复制**进自己的缓存目录，配置里（
`Editor/BackgroundImage`）记的是那份副本的路径，见原程序
`BackgroundImageSettingCard.chooseImage`（setting_interface.py 第 108 行，那里先
`cache_background_image` 再 `_setPath`，最后 `remove_cached_background` 删旧副本）。
带来三个看得见的结果：

* 原图被移走或删掉，编辑器里的背景照旧在；
* 点「清除」删的是缓存里那一份，绝不删使用者自己挑的文件（`is_cached_background`
  先把关）；
* Qt 读不出来的图当场拒掉，不会留下画不出来的缓存。

缓存目录照原文的形状 ``<根>/.cache/editor_background``。原文的根是程序当前目录，
复刻把使用者数据放在 %LOCALAPPDATA% 那边（``config.config_dir()``），根就用那个。
"""

import os
import shutil
import uuid
from pathlib import Path

from PyQt5.QtGui import QImageReader

import applog
import config

#: 原文只收这几个扩展名之外的图一律按「Qt 读不出来」处理（module constant）
HEIC_EXTENSIONS = (".heic", ".heif")

#: 缓存根名字与子目录名字（原文 LEGACY_CACHE_DIR_NAME / background_cache_dir）
CACHE_DIR_NAME = ".cache"
BACKGROUND_DIR_NAME = "editor_background"

# 原文三条提示，逐字照抄
MISSING_PREFIX = "图片文件不存在: "
HEIC_MESSAGE = "暂不支持 HEIC/HEIF 图片，请先转换为 PNG、JPG 或 WebP 后再选择。"
UNREADABLE_PREFIX = "不支持的图片格式: "

# 原文删除副本时写进日志的两句
REMOVED_LOG = "已删除编辑器背景缓存图: {}"
REMOVE_FAILED_LOG = "删除编辑器背景缓存图失败: {}, 错误: {}"


def background_cache_dir():
    """缓存目录（原文 background_cache_dir）：``<使用者数据>/.cache/editor_background``。"""
    return os.path.join(config.config_dir(), CACHE_DIR_NAME, BACKGROUND_DIR_NAME)


def _can_qt_read(path):
    """Qt 能不能读出这张图（原文 _can_qt_read，用 QImageReader.canRead）。"""
    try:
        return bool(QImageReader(str(path)).canRead())
    except Exception:                                  # 读不了就当读不出来
        return False


def _unique_cache_path(source, suffix):
    """缓存文件名：能认出来的原文件名 + 12 位随机尾巴（原文 _unique_cache_path）。

    原文把原文件名里不是字母数字的字符换成下划线、截到 40 个字，全空就用
    ``background``，再拼 ``uuid4().hex[:12]``，这样同名两次也不会互相覆盖。
    """
    stem = os.path.splitext(os.path.basename(str(source)))[0]
    safe = "".join(char if char.isalnum() else "_" for char in stem)[:40].lower()
    if not safe:
        safe = "background"
    return os.path.join(background_cache_dir(),
                        "%s_%s%s" % (safe, uuid.uuid4().hex[:12], suffix))


def cache_background_image(source_path):
    """把选中的图复制进缓存目录，返回副本路径（原文 cache_background_image）。

    照原文的三道关：文件得在（否则 ``FileNotFoundError``）、不能是 HEIC/HEIF
    （否则 ``ValueError``，提示要人先转格式）、Qt 得读得出来（否则 ``ValueError``）。
    """
    source = str(source_path or "")
    if not os.path.isfile(source):
        raise FileNotFoundError(MISSING_PREFIX + source)
    suffix = os.path.splitext(source)[1].lower() or ".img"   # 原文 suffix or '.img'
    if suffix in HEIC_EXTENSIONS:
        raise ValueError(HEIC_MESSAGE)
    if not _can_qt_read(source):
        raise ValueError(UNREADABLE_PREFIX + os.path.basename(source))
    folder = background_cache_dir()
    os.makedirs(folder, exist_ok=True)
    target = _unique_cache_path(source, suffix)
    shutil.copy2(source, target)
    return target


def is_cached_background(path):
    """这条路径是不是缓存目录里的（原文 is_cached_background，第 20 行）。

    原文用 `Path(...).resolve()` 再比 `parents`，复刻同样这么写：这样符号链接、大小写
    之类的写法差异不会让「缓存里的」被认错。
    """
    if not path:
        return False
    try:
        root = Path(background_cache_dir()).resolve()
        target = Path(str(path)).resolve()
    except OSError:
        return False
    return target == root or root in target.parents


def remove_cached_background(path):
    """删掉一份缓存副本；不是缓存里的（人自己挑的原图）就什么也不做。

    返回删没删，方便自测；原文没有返回值，只是顺手写一行日志。
    """
    if not is_cached_background(path):
        return False
    try:
        if os.path.isfile(path):
            os.remove(path)
            applog.write(REMOVED_LOG.format(path))
        return True
    except OSError as error:
        applog.write(REMOVE_FAILED_LOG.format(path, error), "WARNING")
        return False
