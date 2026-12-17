# -*- coding: utf-8 -*-
"""主程序和独立更新器共用的更新包校验，不依赖 Qt。

对应原文 ``app/core/update_package.py``（4,916 字节、6 个代码对象）：模块壳一个、
四个模块级函数各一个；第六个代码对象是 ``verify_update_package`` 里那个推导式（推断：
名字表里那组 ``set`` / ``parts`` / ``add`` 就在这个函数里），没有类。

模块 docstring 逐字就是上面第一行；常量池只有一条模块级常量
``PENDING_UPDATE_NAME = 'pending-update.json'``，其余全是函数里的字面量。

四个函数的原名、行号与体积（都是摊代码对象读出来的，不许用 dis：本机 3.11 解不了
3.12 的字节码）：

    validate_manifest        第 13 行   610 字节   1 个入参
    update_package_path      第 29 行    66 字节   2 个入参
    file_sha256              第 35 行   296 字节   2 个入参
    verify_update_package    第 48 行   978 字节   4 个入参

这个模块在原文里是「主程序」和「独立更新器」两边共用的那一段：主程序下载完包调它
校验，更新器装之前再调一次。所以它不引 Qt、不引配置，只有 hashlib / re / zipfile /
pathlib / urllib.parse 五个标准库。

**与原文的五处差别**（都在下面函数里就地写清）：

1. ``validate_manifest`` 末尾返回什么，字节能看到的只有一个三元组常量
   ``('version', 'download_url', 'sha256')`` 和三个已算好的局部变量，解不开是
   「字典」还是「元组」，复刻按字典（调用方按名字取），标 estimated。
2. ``validate_manifest`` 只认 ``http`` / ``https`` 两种协议（原文常量池就是这个
   二元组，且 ``urlsplit`` 之后还查 ``netloc``）。复刻的本地更新源用的是磁盘路径，
   所以另加一个 ``validate_local_manifest``：那是复刻自己的，原文没有。
3. ``file_sha256`` 收到取消回调时返回什么，常量池里没有对应文案，复刻返回空串，
   标 estimated。
4. ``verify_update_package`` 里 ``roots`` / ``prefix`` 这两个局部变量怎么用，字节
   顺序解不开（只看到 ``len`` / ``next`` / ``iter`` / ``split``），复刻按「所有成员
   都在同一个顶层目录下时，主程序名要带上这个前缀」来用，标 estimated。
5. 原文失败时抛普通 ValueError；复刻抛它的子类 ``PackageError``，多带一个 ``digest``
   字段，好让调用方在失败时也拿到实际摘要留档（文字一字不改）。
"""

import hashlib
import re
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

# 原文模块里唯一的常量。
PENDING_UPDATE_NAME = "pending-update.json"

# verify_update_package 常量池里的判据，逐个对得上：
#   '[vV]?\\d+(?:\\.\\d+)+'  → VERSION_PATTERN（validate_manifest）
#   '[0-9a-f]{64}'           → SHA256_PATTERN（validate_manifest）
#   ('http', 'https')        → ALLOWED_SCHEMES
#   '\\'  '/'  '..'  ':'     → ZIP 内路径的四个脏东西
#   16 / 61440 / 40960       → external_attr >> 16，再 & 0xF000，等于 0xA000 就是符号链接
#   1048576                  → HASH_CHUNK，读文件与读成员都按 1 MiB 一口
VERSION_PATTERN = r"[vV]?\d+(?:\.\d+)+"
SHA256_PATTERN = r"[0-9a-f]{64}"
ALLOWED_SCHEMES = ("http", "https")
HASH_CHUNK = 1048576
FILE_TYPE_MASK = 61440
SYMLINK_TYPE = 40960

BAD_FORMAT = u"更新信息格式无效。"
BAD_VERSION = u"更新版本号格式无效。"
BAD_URL = u"更新包下载地址无效。"
BAD_SHA256 = u"更新包校验信息无效。"
BAD_DIGEST = u"更新包校验失败，请重新下载。"
BAD_PATH = u"更新包包含不安全的文件路径。"
NO_MAIN = u"更新包结构异常，未找到主程序。"
NO_UPDATER = u"更新包结构异常，缺少主程序或更新器。"
UPDATER_EXE = u"Updater.exe"


class PackageError(ValueError):
    """复刻补充：带上实际摘要的 ValueError。

    原文抛的是普通 ValueError，``verify_update_package`` 的调用方（主程序那边）要
    在失败时仍拿到实际摘要留档，所以复刻把摘要挂在异常上；文字与原文逐字一致。
    """

    def __init__(self, message, digest=None):
        ValueError.__init__(self, message)
        self.digest = digest


def validate_manifest(data):
    """校验更新清单，返回清洗后的字典；不合格就抛 ValueError（文字逐字）。"""
    if not isinstance(data, dict):
        raise ValueError(BAD_FORMAT)
    version = str(data.get("version") or "").strip()
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError(BAD_VERSION)
    url = str(data.get("download_url") or "").strip()
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES or not parsed.netloc:
        raise ValueError(BAD_URL)
    sha256 = str(data.get("sha256") or "").strip().lower()
    if not re.fullmatch(SHA256_PATTERN, sha256):
        raise ValueError(BAD_SHA256)
    # 原文的三元组常量就是这个顺序；去掉版本号前那个可选的 v。
    return {
        "version": version,
        "download_url": url,
        "sha256": sha256,
    }


def validate_local_manifest(data):
    """复刻补充：本地更新源用磁盘路径而不是网址。

    原文只认 http / https，因为它的清单永远从自己的服务器拿；复刻没有服务器，
    允许 ``download_url`` 写成本机的一个 .zip 路径。其余三条规则照旧。
    """
    if not isinstance(data, dict):
        raise ValueError(BAD_FORMAT)
    version = str(data.get("version") or "").strip()
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError(BAD_VERSION)
    url = str(data.get("download_url") or "").strip()
    if not url:
        raise ValueError(BAD_URL)
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if not scheme:
        # 没协议：要么是路径（含斜杠），要么就是一句废话。
        if "/" not in url and "\\" not in url:
            raise ValueError(BAD_URL)
    elif len(scheme) == 1 or scheme == "file":
        pass                        # D:/x.zip 这种单字母 scheme 是 Windows 盘符
    elif scheme in ALLOWED_SCHEMES:
        if not parsed.netloc:
            raise ValueError(BAD_URL)
    else:
        raise ValueError(BAD_URL)
    sha256 = str(data.get("sha256") or "").strip().lower()
    if not re.fullmatch(SHA256_PATTERN, sha256):
        raise ValueError(BAD_SHA256)
    return {
        "version": version,
        "download_url": url,
        "sha256": sha256,
    }


def update_package_path(update_dir, manifest):
    """包放在更新目录下，名字是 package-<版本号>.zip（先校验清单）。"""
    version = str(validate_manifest(manifest)["version"])
    return Path(update_dir) / ("package-" + version + ".zip")


def file_sha256(path, check_cancelled=None):
    """算一个文件的 SHA-256，1 MiB 一口；回调说停就返回空串。"""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while True:
            if check_cancelled is not None and check_cancelled():
                return ""
            chunk = stream.read(HASH_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _member_problem(info):
    """一个 ZIP 成员的三条路径判据，返回该报的那句错，没问题返回 ''。"""
    relative = info.filename.replace("\\", "/")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts or ":" in relative:
        return BAD_PATH
    mode = info.external_attr >> 16
    if (mode & FILE_TYPE_MASK) == SYMLINK_TYPE:
        return BAD_PATH
    return ""


def verify_update_package(path, manifest, main_exe, check_cancelled=None):
    """校验摘要、ZIP 完整性及安装结构，返回实际摘要供稍后安装复核。"""
    actual = file_sha256(path, check_cancelled)
    expected = str((manifest or {}).get("sha256") or "").strip().lower()
    if expected and actual != expected:
        raise PackageError(BAD_DIGEST, actual)
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise PackageError(BAD_DIGEST, actual)
    with archive:
        names = set()
        for info in archive.infolist():
            problem = _member_problem(info)
            if problem:
                raise PackageError(problem, actual)
            if info.is_dir():
                continue
            # 每一口都读一遍，坏包在这里就炸，不必等到安装。
            with archive.open(info) as stream:
                while True:
                    chunk = stream.read(HASH_CHUNK)
                    if not chunk:
                        break
            names.add(info.filename.replace("\\", "/"))
        if not names:
            raise PackageError(NO_MAIN, actual)
        # 所有成员都缩在同一个顶层目录下时，主程序名要带上这个前缀一起比。
        roots = set()
        for name in names:
            parts = name.split("/")
            if len(parts) > 1:
                roots.add(parts[0])
        prefix = ""
        if len(roots) == 1:
            prefix = next(iter(roots)) + "/"
        if prefix + main_exe not in names:
            raise PackageError(NO_MAIN, actual)
        if prefix + UPDATER_EXE not in names:
            raise PackageError(NO_UPDATER, actual)
    return actual
