import json
import os
import threading
import copy
import hashlib
import time
from pathlib import Path
from urllib.parse import quote
import yaml
from core import build_config, restore_config, connection_matches

def save_json(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    with temp.open('w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2); f.flush(); os.fsync(f.fileno())
    os.replace(temp,path)

def fingerprint(rules):
    return hashlib.sha256(json.dumps(rules,separators=(',',':')).encode()).hexdigest()

def rule_layout_matches(configured,actual):
    """Check subscription order and targets without parsing logical rule payloads."""
    if len(configured)!=len(actual):return False
    for line,(kind,payload,target) in zip(configured,actual):
        parts=[item.strip() for item in line.split(',')]
        name=parts[0].upper()
        if name in ('MATCH','FINAL'):
            if kind!='Match' or parts[1]!=target:return False
        elif name=='PROCESS-PATH':
            if kind!='ProcessPath' or parts[1].casefold()!=payload.casefold() or parts[2]!=target:return False
        elif kind in ('Match','ProcessPath'):
            return False
    return True

class Controller:
    def __init__(self, source, state_dir, api, *, recovery_only=False, journal_dir=None):
        self.source=Path(source);self.state_dir=Path(state_dir);self.api=api
        self.journal=(journal_dir or self.state_dir)/'recovery.json'
        self._restoring=False
        self.paths=[];self.expected=None;self.group=None;self.lock=threading.RLock()
        self.routing_file=self.state_dir/'routing.json'
        self.preferred_group=None
        if not recovery_only and self.routing_file.exists():
            self.preferred_group=json.loads(self.routing_file.read_text(encoding='utf-8')).get('group')

    @property
    def active(self):return self.journal.exists()

    @property
    def recovering(self):
        return self.active and (self._restoring or json.loads(self.journal.read_text(encoding='utf-8')).get('intent')=='restore')

    def log_status(self,event):
        # No process paths, destinations, subscription contents or exception text.
        try:
            path=self.state_dir/'recovery.log'
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.stat().st_size>65536:
                os.replace(path,path.with_suffix('.previous.log'))
            with path.open('a',encoding='utf8') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S ')+event+'\n')
        except OSError:pass

    def base(self):
        if not self.source.is_file():raise RuntimeError('未找到有效配置，请点击“环境检查”指定 clash-verge.yaml。')
        try:cfg=yaml.safe_load(self.source.read_text(encoding='utf-8'))
        except (yaml.YAMLError,UnicodeError):raise RuntimeError('Clash 配置格式错误，请在 Clash 中重新生成配置。') from None
        if not isinstance(cfg,dict):raise RuntimeError('配置为空，请检查订阅。')
        return cfg

    def retry_recovery(self):
        if self.recovering:self.restore()

    def configure_source(self,path):
        with self.lock:
            if self.active:raise RuntimeError('请先完成恢复。')
            old=self.source
            try:
                self.source=Path(path)
                if self.source.name.lower()!='clash-verge.yaml':raise RuntimeError('请指定 clash-verge.yaml。')
                self.base()
                save_json(self.state_dir/'source.json',{'path':str(self.source)})
            except Exception:
                self.source=old
                raise

    def choose_group(self,proxies):
        groups={k:v for k,v in proxies.items() if v.get('type') in ('Selector','URLTest','Fallback','LoadBalance','Relay') and k!='GLOBAL'}
        if self.preferred_group and self.preferred_group in groups:return self.preferred_group
        # The final MATCH rule is the subscription's default route.
        for rule in reversed(self.base().get('rules',[])):
            parts=rule.split(',')
            if parts[0]=='MATCH' and len(parts)>1 and parts[1] in groups:return parts[1]
        selectors={k:v for k,v in groups.items() if v.get('type')=='Selector'}
        if len(selectors)==1:return next(iter(selectors))
        if len(groups)==1:return next(iter(groups))
        raise RuntimeError('当前订阅有多个代理组，请在面板的“共用代理组”中选择。')

    def current_group(self):return self.choose_group(self.api.request('GET','/proxies')['proxies'])

    def route_info(self):
        proxies=self.api.request('GET','/proxies')['proxies']
        groups=sorted(k for k,v in proxies.items() if k!='GLOBAL' and v.get('type') in ('Selector','URLTest','Fallback','LoadBalance','Relay'))
        try:group=self.choose_group(proxies)
        except RuntimeError:return {'groups':groups,'route':[],'group':None}
        route=[];name=group
        while name and name not in route and len(route)<20:
            route.append(name);name=proxies.get(name,{}).get('now')
        return {'groups':groups,'route':route,'group':group}

    def select_group(self,group,paths):
        with self.lock:
            old=self.preferred_group;self.preferred_group=group or None
            try:
                if self.active and not self.recovering:
                    self.apply(paths);self.disconnect(paths)
                save_json(self.routing_file,{'group':self.preferred_group})
            except Exception:
                self.preferred_group=old
                raise

    def load(self, cfg):
        cfg=copy.deepcopy(cfg)
        # Let Mihomo's native selected-node cache preserve the latest choices.
        # Never PUT captured node selections back after reload (that races the user).
        if cfg.get('profile',{}).get('store-selected') is False:
            proxies=self.api.request('GET','/proxies')['proxies']
            for group in cfg.get('proxy-groups',[]):
                selected=proxies.get(group['name'],{}).get('now')
                members=group.get('proxies',[])
                if group.get('type')=='select' and selected in members:
                    group['proxies']=[selected]+[n for n in members if n!=selected]
        self.api.request('PUT','/configs?force=true',{'payload':yaml.safe_dump(cfg,allow_unicode=True,sort_keys=False)})

    def signature(self):
        return [(r['type'],r.get('payload',''),r['proxy']) for r in self.api.request('GET','/rules')['rules']]

    def start(self, paths):
        with self.lock:
            if self.active:raise RuntimeError('上一次接管尚未恢复，请先点击“一键恢复原状”。')
            self.group=self.current_group()
            live=self.api.request('GET','/configs')
            # The generated file remains the authoritative subscription; never edit it.
            baseline={'mode':live['mode'],'tun_enabled':live.get('tun',{}).get('enable',False),'find_process_mode':live.get('find-process-mode','strict')}
            # Validate paths and YAML before creating a journal or touching the core.
            base=self.base()
            build_config(base,paths,self.group)
            baseline['source']=str(self.source)
            baseline['digest']=hashlib.sha256(self.source.read_bytes()).hexdigest()
            original=self.signature()
            if rule_layout_matches(base.get('rules',[]),original):
                baseline['rules_digest']=fingerprint(original)
            baseline['runtime']={k:live[k] for k in ('log-level','ipv6','allow-lan','interface-name','unified-delay','tcp-concurrent','mixed-port','port','socks-port','bind-address','keep-alive-interval','keep-alive-idle','disable-keep-alive') if k in live and isinstance(live[k],(str,int,bool))}
            save_json(self.journal,baseline)
            self._restoring=False
            self.log_status('takeover-start mode='+baseline['mode']+' tun='+str(baseline['tun_enabled']))
            try:self.apply(paths)
            except Exception:
                self.restore()
                raise

    def apply(self, paths):
        with self.lock:
            if not self.active:raise RuntimeError('尚未开始接管')
            if self.recovering:raise RuntimeError('正在等待恢复原状，请先完成恢复。')
            self.group=self.current_group()
            cfg=build_config(self.base(),paths,self.group)
            saved=json.loads(self.journal.read_text(encoding='utf-8'))
            if saved.get('digest')==hashlib.sha256(self.source.read_bytes()).hexdigest():
                cfg.update(saved.get('runtime',{}))
            self.load(cfg)
            expected=[('ProcessPath',p,self.group) for p in sorted(set(paths),key=str.lower)]+[('Match','','DIRECT')]
            if self.signature()!=expected:raise RuntimeError('Clash 返回的规则与期望不一致，请恢复原状后重试。')
            live=self.api.request('GET','/configs')
            if live['mode']!='rule' or not live.get('tun',{}).get('enable') or live.get('find-process-mode')!='always':
                raise RuntimeError('Clash 接管状态校验失败，请恢复原状。')
            self.paths=list(paths);self.expected=expected

    def maintain(self, paths):
        with self.lock:
            if not self.active or self.recovering:return False
            live=self.api.request('GET','/configs')
            if self.current_group()!=self.group or set(paths)!=set(self.paths) or self.signature()!=self.expected or live.get('mode')!='rule' or not live.get('tun',{}).get('enable') or live.get('find-process-mode')!='always':
                self.apply(paths);return True
            return False

    def disconnect(self, paths=None):
        """Only listed app paths; None is for a global takeover/restore transition."""
        with self.lock:
            connections=self.api.request('GET','/connections')['connections']
            count=0
            for conn in connections:
                if conn.get('metadata',{}).get('type')=='Inner':continue
                if paths is None or connection_matches(conn,paths):
                    self.api.request('DELETE','/connections/'+quote(conn['id'],safe=''));count+=1
            return count

    def restore(self):
        with self.lock:
            if not self.active:return
            self._restoring=True
            try:
                self._restore()
            except Exception as exc:
                self.log_status('restore-pending '+type(exc).__name__)
                raise
            self._restoring=False
            self.log_status('restore-verified')

    def _restore(self):
        with self.lock:
            baseline=json.loads(self.journal.read_text(encoding='utf-8'))
            baseline['intent']='restore'
            save_json(self.journal,baseline)
            if baseline.get('source'):self.source=Path(baseline['source'])
            cfg=restore_config(self.base(),baseline)
            unchanged=baseline.get('digest')==hashlib.sha256(self.source.read_bytes()).hexdigest()
            if unchanged:
                cfg.update(baseline.get('runtime',{}))
            self.load(cfg)
            expected=baseline.get('rules_digest') if unchanged else None
            def verify():
                live=self.api.request('GET','/configs')
                if any(live.get(k)!=v for k,v in baseline.get('runtime',{}).items() if k in live and cfg.get(k)==v):
                    raise RuntimeError('附加运行参数未恢复，保留记录供重试。')
                if live.get('mode')!=baseline['mode'] or live.get('tun',{}).get('enable')!=baseline['tun_enabled'] or live.get('find-process-mode')!=baseline['find_process_mode']:
                    raise RuntimeError('恢复状态校验失败，保留恢复记录以便重试。')
                rules=self.signature()
                digest=fingerprint(rules)
                if not rule_layout_matches(cfg.get('rules',[]),rules) or (expected and digest!=expected):
                    self.log_status('restore-rule-mismatch count='+str(len(rules)))
                    raise RuntimeError('Clash 实际规则未恢复，已保留恢复记录，将自动重试。')
                return digest
            # In-flight requests may land after an interrupted owner exits.
            expected=verify()
            self.disconnect()
            time.sleep(0.35)
            verify()
            self.journal.unlink();self.paths=[];self.expected=None
