"""User-invoked diagnostics. Never change system settings or routing."""
from collections import Counter
from ipaddress import ip_address
import ntpath
import winreg
from urllib.parse import quote
import psutil
from apps import enumerate_apps
from core import normalize

def proxy_settings():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Internet Settings') as key:
        def read(name):
            try:return winreg.QueryValueEx(key,name)[0]
            except FileNotFoundError:return None
        return read('ProxyEnable'),read('ProxyServer') or '',bool(read('AutoConfigURL'))

def system_mode(port,settings):
    enabled,server,pac=settings
    if pac:return 'pac'
    if not enabled:return 'off'
    if port and server.strip().lower() in (f'localhost:{port}',f'127.0.0.1:{port}',f'[::1]:{port}'):return 'clash'
    return 'other'

def edge_processes():
    found={}
    for p in psutil.process_iter(['name']):
        if (p.info['name'] or '').casefold()!='msedge.exe':continue
        try:
            path=p.exe()
            if ntpath.basename(path).casefold()=='msedge.exe':found[p.pid]=path
        except (OSError,psutil.Error):continue
    return found

def socket_key(meta):
    if meta.get('network')!='tcp' or meta.get('type') not in ('HTTP','HTTPS','Socks4','Socks5'):return None
    try:
        return meta['sourceIP'],int(meta['sourcePort']),meta['inboundIP'],int(meta['inboundPort'])
    except (TypeError,KeyError,ValueError):return None

def resolve_target(target):
    # Re-read the group on each check. Never follow a stale PID or a display name.
    if target is None:
        return edge_processes(),set()
    rows=enumerate_apps()
    row=next((r for r in rows if r['key']==target['key'] and
              normalize(r['exe'])==normalize(target['exe'])),None)
    if not row:return {},set()
    shared={normalize(p) for r in rows if r is not row for p in r['paths']}
    allowed={normalize(p) for p in row['paths']}
    owners={}
    for pid in row['pids']:
        try:path=psutil.Process(pid).exe()
        except (psutil.Error,OSError):continue
        if path and normalize(path) in allowed:owners[pid]=path
    return owners,shared

def snapshot(controller,target=None):
    api=controller.api
    owners,shared=resolve_target(target)
    cfg=api.request('GET','/configs')
    port=cfg.get('mixed-port',0)
    ports={port,cfg.get('port'),cfg.get('socks-port')}-{None,0}
    system=system_mode(port,proxy_settings())
    tun=bool(cfg.get('tun',{}).get('enable'))
    connections=api.request('GET','/connections').get('connections') or []
    sockets={}
    external=0
    for s in psutil.net_connections('tcp'):
        if s.pid not in owners or not s.raddr or s.status!='ESTABLISHED':continue
        address=ip_address(s.raddr.ip)
        if address.is_loopback and s.raddr.port in ports:
            sockets[s.laddr.ip,s.laddr.port,s.raddr.ip,s.raddr.port]=normalize(owners[s.pid])
        elif address.is_global:external+=1
    targets={normalize(path) for path in owners.values()}
    proxies=api.request('GET','/proxies')['proxies']
    counts=Counter()
    ids=set()
    for con in connections:
        meta=con.get('metadata') or {}
        path=normalize(meta.get('processPath'))
        owner=sockets.get(socket_key(meta))
        if tun and (meta.get('type') or '').casefold()=='tun':
            # TUN has no local proxy socket. A shared helper path is ambiguous.
            if path not in targets or path in shared:continue
            owner=path
        if not owner or (path and path!=owner):continue
        if (meta.get('process') or '').casefold() not in ('',ntpath.basename(owner).casefold()):continue
        chain=con.get('chains') or []
        kind=proxies.get(chain[0],{}).get('type','').lower() if chain else ''
        if kind=='direct':counts['direct']+=1
        elif kind in ('','reject','rejectdrop','selector','fallback','loadbalance','urltest','pass','compatible'):
            counts['unknown']+=1
        else:counts['proxy']+=1
        if con.get('id'):ids.add(con['id'])
    result=dict(system=system,mode=cfg.get('mode','unknown'),tun=tun,running=bool(owners),
                proxy=counts['proxy'],direct=counts['direct'],unknown=counts['unknown'],
                external=external,managed=bool(controller.active))
    event='app-check ' if target is not None else 'edge-check '
    controller.log_status(event+' '.join(f'{k}={v}' for k,v in result.items()))
    return dict(result,ids=ids,target=target)

def reconnect(controller,prior):
    current=snapshot(controller,prior['target'])
    if any(current[k]!=prior[k] for k in ('system','mode','tun','managed')):
        raise RuntimeError('网络模式已变化，请重新诊断。')
    targets=current['ids'] & prior['ids']
    count=0
    for key in sorted(targets):
        controller.api.request('DELETE','/connections/'+quote(key,safe=''))
        count+=1
    controller.log_status('app-reconnect closed='+str(count))
    return count

def summary(s):
    name=s['target']['name'] if s['target'] is not None else 'Microsoft Edge'
    system={'clash':'指向 Clash','off':'已关闭','other':'未确认指向 Clash','pac':'已设置自动配置脚本'}[s['system']]
    mode={'global':'全局','rule':'规则','direct':'直连'}.get(s['mode'],'未知')
    lines=[f"系统代理{system}，TUN {'已开启' if s['tun'] else '已关闭'}，Clash {mode}模式。",
           f"{name} 在 Clash 中有 {s['proxy']} 条代理、{s['direct']} 条直连、{s['unknown']} 条未确认连接。"]
    if s['external']:
        lines.append(f"系统检测到 {s['external']} 条公网 TCP 连接，可能与 TUN 记录重叠，不能据此判断直连。")
    if not s['running']:hint='应用已退出或无法读取进程。请确认应用仍在运行后重新选择。'
    elif not s['ids']:
        hint='未匹配到可重连的 Clash 连接，不能据此判断直连。请在应用内发起网络请求后重新诊断。'
        if not s['tun'] and s['system']!='clash':hint+='请同时检查系统代理和应用自身的代理设置。'
    elif s['mode']=='direct':hint='Clash 处于直连模式。需要代理时，请检查 Clash 模式。'
    elif s['managed'] and s['direct']:hint='检测到直连。若希望使用代理，请检查该应用的代理开关。'
    else:hint='仅统计本次能确认归属的连接。连接数量不能证明具体网站或服务可用。'
    return '\n'.join(lines)+'\n\n'+hint
