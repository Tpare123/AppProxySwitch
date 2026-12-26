"""Read-only app connection evidence, followed by explicit route latency probes."""
from datetime import datetime
from urllib.parse import quote, urlencode
from core import connection_matches

TEST_URL='https://www.gstatic.com/generate_204'
BACKUP_URL='https://www.microsoft.com/'
DOMESTIC_URL='https://www.baidu.com/'
LABELS={'proxy':'代理','direct':'直连','mixed':'混合路线','blocked':'被拦截','unknown':'未确认'}

def delay_for(api,name,kind):
    urls=(DOMESTIC_URL,BACKUP_URL) if kind=='direct' else (TEST_URL,BACKUP_URL,DOMESTIC_URL)
    for url in urls:
        try:
            reply=api.request('GET','/proxies/'+quote(name,safe='')+'/delay?'+urlencode({'url':url,'timeout':3000}))
            delay=reply.get('delay')
            if type(delay) in (int,float) and delay>0:return delay,url
        except Exception:continue
    return None,None

def probe_app(api,paths):
    connections=api.request('GET','/connections')['connections']
    matched=[c for c in connections if c.get('metadata',{}).get('type')!='Inner' and connection_matches(c,paths)]
    result={'status':'unknown','count':len(matched),'routes':[],'time':datetime.now().strftime('%H:%M:%S'),'url':TEST_URL}
    if not matched:return result
    proxies=api.request('GET','/proxies')['proxies']
    kinds=set();routes={}
    for c in matched:
        chains=c.get('chains') or []
        leaf=chains[0] if chains else None
        typ=proxies.get(leaf,{}).get('type','').lower()
        if typ=='direct':kind='direct'
        elif typ in ('reject','rejectdrop'):kind='blocked'
        elif not typ or typ in ('selector','urltest','fallback','loadbalance','relay','pass','compatible'):kind='unknown'
        else:kind='proxy'
        kinds.add(kind)
        if kind in ('proxy','direct'):routes[leaf]={'name':leaf,'kind':kind,'delay':None}
    result['status']=next(iter(kinds)) if len(kinds)==1 else 'mixed'
    # Bound the work for an application with many different destinations/routes.
    result['route_count']=len(routes)
    for name,route in list(routes.items())[:3]:
        route['delay'],route['url']=delay_for(api,name,route['kind'])
        result['routes'].append(route)
    return result

def presentation(result):
    if result.get('error'):return '测试失败','#b45309','无法读取 Clash 连接，请检查 Clash 后重试。'
    status=result['status'];routes=result['routes']
    tip=f"检测时间：{result['time']}\n已匹配 {result['count']} 条应用连接。\n"
    if not result['count']:
        return '未观察到连接','#64748b',tip+'请让该应用访问网页或刷新内容后重测。未经过 Clash 或缺少进程信息的连接无法确认；不会按开关猜测。'
    tip+='这是检测时的连接快照，不代表该应用所有流量。\n路线延迟由 Clash 访问测试地址测得，不是应用自身请求耗时。'
    for r in routes:tip+='\n'+LABELS[r['kind']]+' · '+r['name']+'：'+(str(r['delay'])+' ms' if r['delay'] is not None else '超时或不可达')+' '+(r.get('url') or '')
    if result.get('route_count',0)>len(routes):tip+='\n路线较多，仅测试前三条。'
    if len(routes)==1 and status in ('direct','proxy'):
        delay=routes[0]['delay']
        text=LABELS[status]+' · '+(f'{delay} ms' if delay is not None else '测速失败')
        color='#16a34a' if delay is not None and delay<300 else '#d97706' if delay is not None else '#b45309'
    else:text=LABELS[status];color='#64748b'
    return text,color,tip
