"""Discovery and read-only preflight for Clash Verge Rev on Windows."""
import os, time, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import psutil

def discover(candidates):
    hits=list(dict.fromkeys(p.resolve() for p in candidates if p.is_file()))
    if len(hits)>1:raise RuntimeError('发现多个配置，请在环境检查中指定当前的 clash-verge.yaml。')
    return hits[0] if hits else candidates[0]

def candidates():
    names=('io.github.clash-verge-rev.clash-verge-rev','clash-verge','io.github.zzzgydi.clash-verge')
    files=[Path(os.environ[root])/n/'clash-verge.yaml' for root in ('APPDATA','LOCALAPPDATA') for n in names]
    for p in psutil.process_iter(['name','exe']):
        if (p.info['name'] or '').lower()=='clash-verge.exe' and p.info['exe']:
            root=Path(p.info['exe']).parent
            files.extend(root/sub/'clash-verge.yaml' for sub in ('data','resources/data','portable',''))
    return files

def pick_pipe(names):
    choices=[n for n in names if n.lower().startswith(('verge-mihomo-production-','verge-mihomo-sidecar-','clash-verge-mihomo-')) or n.lower() in ('verge-mihomo','verge-mihomo-production','clash-verge-mihomo')]
    if len(choices)!=1:raise RuntimeError('未找到唯一的 Clash Verge 内核，请启动 Clash Verge 并只保留一个实例。')
    return choices[0]

def service_running():
    try:return any('verge' in s.name().lower() and s.status()=='running' for s in psutil.win_service_iter())
    except (psutil.Error,OSError):return False

def inspect_env(base,live,service):
    if 'find-process-mode' not in live or not isinstance(live.get('tun'),dict):
        raise RuntimeError('内核未提供 TUN 或进程识别状态，请检查 Mihomo 版本。')
    if base.get('mixed-port') and base['mixed-port']!=live.get('mixed-port'):
        raise RuntimeError('配置端口和当前内核不一致，请确认配置路径。')
    if not live['tun'].get('enable') and not service:
        raise RuntimeError('未检测到运行中的 Clash Verge 服务，请在 Clash 中安装并启动服务模式。')
    if base.get('tun',{}).get('auto-route',True) is False:
        raise RuntimeError('请先在 Clash 的虚拟网卡设置中开启自动路由。')

def preflight(controller,info=None):
    api=controller.api
    version=api.request('GET','/version')
    live=api.request('GET','/configs')
    service=service_running()
    base=controller.base()
    inspect_env(base,live,service)
    if not version.get('meta'):raise RuntimeError('请使用 Mihomo 内核。')
    if info is None:info=controller.route_info()
    if not info['group']:raise RuntimeError('请选择共用代理组。')
    if info['route'][-1].upper() in ('DIRECT','REJECT','REJECT-DROP'):
        raise RuntimeError('当前代理组指向直连或拦截，请在 Clash 中选择可用节点。')
    if not base.get('tun',{}).get('auto-route',False) and not live['tun'].get('auto-route'):
        raise RuntimeError('未检测到 TUN 自动路由，请先在 Clash 中开启。')
    return 'Mihomo '+str(version['version'])+' · '+('服务运行中' if service else 'TUN 已运行')+' · '+('TUN 已启用' if live['tun']['enable'] else 'TUN 待启用')

class Health:
    def __init__(self):self.since=None;self.failures=0
    def record(self,ok,now=None):
        now=time.monotonic() if now is None else now
        if ok:self.since=None;self.failures=0;return False
        if self.since is None:self.since=now
        self.failures+=1
        return self.failures>=3 and now-self.since>=20

def _reachable(url):
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url,timeout=3) as r:return 200<=r.status<400
    except Exception:return False

def connectivity():
    with ThreadPoolExecutor(max_workers=2) as pool:
        return any(list(pool.map(_reachable,('https://www.baidu.com/','https://www.microsoft.com/'))))
