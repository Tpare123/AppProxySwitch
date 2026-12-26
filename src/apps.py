import ntpath
import os
import re
import sys
from collections import Counter
from core import normalize

def app_key(path):
    # Windows Store version folders change at each app update.
    return re.sub(r'(?i)(\\windowsapps\\[^\\]+?)_\d+(?:\.\d+){3}_[^\\]+',r'\1',normalize(path))

def saved_apps(entries):
    """Use the same path identity for the catalogue, settings and running rows."""
    result={}
    for raw,entry in entries.items():
        key=app_key(raw) if ntpath.isabs(raw) else raw
        # A moved portable copy can recognize itself without guessing other apps.
        if (getattr(sys,'frozen',False) and ntpath.basename(sys.executable).casefold()=='appproxyswitch.exe'
                and ntpath.basename(key)=='appproxyswitch.exe' and ntpath.isabs(key)
                and entry.get('name','').casefold()=='appproxyswitch'
                and any(app_key(p)==key for p in entry.get('paths',[]))
                and (key==app_key(sys.executable) or (not key.startswith('\\\\') and not os.path.exists(key)))):
            key=app_key(sys.executable)
            entry=dict(entry,paths=[sys.executable])
        # Never merge different installations just because display names match.
        # A canonical key takes precedence over legacy spellings of that key.
        if key not in result or raw==key:
            result[key]=entry
    return result

def installation_dirs(catalog):
    counts=Counter(r['name'].casefold() for r in catalog.values())
    labels={}
    for key,row in catalog.items():
        name=row['name']
        if counts[name.casefold()]>1:
            path=row.get('exe') or next((p for p in row['paths'] if app_key(p)==key),key)
            labels[key]=ntpath.dirname(path)
    return labels

def app_labels(catalog):
    dirs=installation_dirs(catalog)
    return {key:r['name']+('  ·  '+dirs[key] if key in dirs else '') for key,r in catalog.items()}

def group_processes(processes, windows):
    by_pid={p['pid']:p for p in processes if p.get('exe')}
    visible_paths={normalize(by_pid[pid]['exe']):pid for pid in windows if pid in by_pid}
    # Keep the desktop identity while minimized to the tray. A sandbox service
    # or CLI on its own must not become a visible desktop owner.
    desktops=[pid for pid,p in by_pid.items() if '\\openai.codex_' in normalize(p['exe'])
              and ntpath.basename(p['exe']).casefold() in ('chatgpt.exe','codex.exe')]
    codex_owner=next((pid for pid in desktops if pid in windows),desktops[0] if desktops else None)
    rows={}
    for pid,p in by_pid.items():
        owner=visible_paths.get(normalize(p['exe']))
        normalized=normalize(p['exe'])
        codex_helper=any(part in normalized for part in ('\\openai\\codex\\','\\codex-runtimes\\','\\openai.codex_'))
        if codex_owner is not None and codex_helper:owner=codex_owner
        if owner is None:
            parent=p.get('ppid');seen={pid}
            while parent in by_pid and parent not in seen:
                seen.add(parent);ancestor=by_pid[parent]
                if ancestor['name'].lower() in ('explorer.exe','services.exe','svchost.exe'):break
                owner=visible_paths.get(normalize(ancestor['exe']))
                if owner is not None:
                    root_dir=normalize(ntpath.dirname(by_pid[owner]['exe']))+'\\'
                    if not normalized.startswith(root_dir):owner=None
                    break
                parent=ancestor.get('ppid')
        root=by_pid[owner] if owner is not None else p
        key=app_key(root['exe'])
        name=ntpath.splitext(root['name'])[0]
        if '\\openai.codex_' in normalize(root['exe']):name='Codex'
        name={'msedge':'Microsoft Edge','codex':'Codex','clash-verge':'Clash Verge','explorer':'文件资源管理器','wechat':'微信','weixin':'微信'}.get(name.lower(),name)
        row=rows.setdefault(key,{'key':key,'name':name,'exe':root['exe'],'paths':set(),'pids':[],'background':owner not in windows,'title':windows.get(owner,'')})
        row['paths'].add(p['exe']);row['pids'].append(pid)
    for r in rows.values():r['paths']=sorted(r['paths'])
    return sorted(rows.values(),key=lambda r:(r['background'],r['name'].lower()))

def visible_windows():
    import win32gui
    import win32process
    windows={}
    def visit(hwnd,_):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
            _,pid=win32process.GetWindowThreadProcessId(hwnd)
            windows.setdefault(pid,win32gui.GetWindowText(hwnd))
    win32gui.EnumWindows(visit,None)
    return windows

def codex_window_open(rows,keys):
    candidates={pid for r in rows if r['key'] in keys and r['name'].casefold()=='codex'
                and not r['background'] for pid in r['pids']}
    return bool(candidates and candidates.intersection(visible_windows()))

def enumerate_apps():
    import psutil
    windows=visible_windows()
    processes=[]
    for proc in psutil.process_iter(['pid','ppid','exe','name']):
        try:
            if proc.info.get('exe'):processes.append(proc.info)
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    return group_processes(processes,windows)
