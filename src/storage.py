"""Per-user storage. Call under the main instance mutex, outside takeover."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

import win32api
import win32security as security

from controller import save_json

FILES = ('preferences.json', 'presets.json', 'routing.json', 'source.json',
         'recovery.log', 'recovery.previous.log')
GUIDE = """应用代理开关 · 用户数据
preferences.json、presets.json：应用选择和预设，请备份。
routing.json、source.json：自选代理组和 Clash 配置位置，建议备份。
recovery.log、recovery.previous.log：轮换诊断日志，完全退出后可清理。
部分文件按需生成。不要公开分享此目录。通过“环境检查 → 数据位置”迁移。
旧目录保留为副本。当前目录以程序内显示为准。
%LOCALAPPDATA%\\AppProxySwitch 下的 location.json 用于定位本目录，
recovery.json 用于接管恢复，切勿删除。旧版文件仅用于回退。
"""


def anchor():
    return Path(os.environ['LOCALAPPDATA']) / 'AppProxySwitch'


def install_dir():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[1]


def defaults():
    app = install_dir()
    system = os.environ.get('SystemDrive', 'C:').lower()
    if app.drive.lower() != system and fixed(app):
        yield app
    for drive in win32api.GetLogicalDriveStrings().split('\0'):
        if drive and Path(drive).drive.lower() != system and fixed(Path(drive)):
            yield Path(drive) / 'AppProxySwitch'
    yield anchor()


def fixed(path):
    return ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) == 3


def private_dir(base):
    # Apply a protected DACL before copying anything into a shared install.
    base.mkdir(parents=True, exist_ok=True)
    if not fixed(base.resolve()):
        raise OSError('请选择本地固定磁盘。')
    token = security.OpenProcessToken(win32api.GetCurrentProcess(), 8)
    sid = security.GetTokenInformation(token, security.TokenUser)[0]
    acl = security.ACL()
    acl.AddAccessAllowedAceEx(security.ACL_REVISION, 3, 0x1F01FF, sid)
    dest = base / '用户数据'
    try:
        dest.mkdir()
    except FileExistsError:
        dest = Path(tempfile.mkdtemp(prefix='用户数据-', dir=base))
    try:
        security.SetNamedSecurityInfo(str(dest), security.SE_FILE_OBJECT,
            security.DACL_SECURITY_INFORMATION | security.PROTECTED_DACL_SECURITY_INFORMATION,
            None, None, acl, None)
    except Exception as exc:
        dest.rmdir()
        raise OSError('无法保护此目录，请选择可写的 NTFS 文件夹。') from exc
    return dest


def migrate(old, base):
    if (anchor() / 'recovery.json').exists():
        raise OSError('请先恢复原状。')
    if not old.is_dir():
        raise OSError(f'原目录不可用：{old}')
    data = {name: (old / name).read_bytes() for name in FILES if (old / name).exists()}
    dest = private_dir(base.resolve(strict=False))
    try:
        if shutil.disk_usage(dest).free < sum(map(len, data.values())) + 65536:
            raise OSError('可用空间不足。')
        for name, content in {**data, '目录说明.txt': GUIDE.encode('utf-8-sig')}.items():
            path = dest / name
            with path.open('xb') as out:
                out.write(content)
                out.flush()
                os.fsync(out.fileno())
            if path.read_bytes() != content:
                raise OSError('复制校验失败。')
        save_json(anchor() / 'location.json', {'path': str(dest)})
    except Exception:
        # Never remove a pre-existing directory or unrelated files.
        for name in (*data, '目录说明.txt'):
            (dest / name).unlink(missing_ok=True)
        dest.rmdir()
        raise
    return dest


def use_default(old):
    for base in defaults():
        try:
            return migrate(old, base)
        except OSError as exc:
            error = exc
    raise error


def current():
    root = anchor()
    root.mkdir(parents=True, exist_ok=True)
    marker = root / 'location.json'
    if not marker.exists():
        if (root / 'recovery.json').exists():
            return root
        return use_default(root)
    info = json.loads(marker.read_text(encoding='utf8'))
    if not isinstance(info, dict) or not isinstance(info.get('path'), str):
        raise ValueError('位置记录损坏')
    path = Path(info['path'])
    if not path.is_absolute() or not path.is_dir():
        raise OSError(f'数据目录不可用，请恢复原位置：{path}')
    return path
