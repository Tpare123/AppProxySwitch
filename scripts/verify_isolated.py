"""Real Mihomo + local TCP/SOCKS servers. Never changes the user's core or TUN."""
import json,os,socket,socketserver,struct,subprocess,sys,tempfile,threading,time,uuid
from pathlib import Path
import yaml
import psutil
import app_check
from apps import enumerate_apps
from clash_api import ClashAPI
from core import build_config
from controller import save_json,Controller
from urllib.parse import quote
from probe import probe_app

class DirectHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            self.request.recv(1024);self.request.sendall(b'VIA_DIRECT\n')
            self.request.recv(1024)
        except OSError:pass

class ProxyHandler(socketserver.BaseRequestHandler):
    marker=b'VIA_PROXY\n'
    def handle(self):
        s=self.request;s.settimeout(5)
        def read(n):
            data=b''
            while len(data)<n:
                d=s.recv(n-len(data))
                if not d:raise OSError('EOF')
                data+=d
            return data
        try:
            ver,n=read(2);read(n);s.sendall(b'\x05\x00')
            ver,cmd,_,kind=read(4)
            if kind==1:read(4)
            elif kind==3:read(read(1)[0])
            else:read(16)
            read(2);s.sendall(b'\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00')
            read(4);s.sendall(self.marker);s.recv(1024)
        except OSError:pass

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

class AlternativeProxyHandler(ProxyHandler):marker=b'VIA_PROXY_B\n'

def unused_port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]

def main():
    report={};sockets=[]
    direct=Server(('127.0.0.1',0),DirectHandler);proxy=Server(('127.0.0.1',0),ProxyHandler)
    proxy_b=Server(('127.0.0.1',0),AlternativeProxyHandler)
    for srv in (direct,proxy,proxy_b):threading.Thread(target=srv.serve_forever,daemon=True).start()
    with tempfile.TemporaryDirectory(prefix='app-proxy-test-') as tmp:
        root=Path(tmp);port=unused_port();pipe='app-proxy-isolated-'+uuid.uuid4().hex
        cfg={'mixed-port':port,'allow-lan':False,'bind-address':'127.0.0.1','mode':'rule','log-level':'debug','find-process-mode':'always','external-controller-pipe':'\\\\.\\pipe\\'+pipe,'tun':{'enable':False},'dns':{'enable':False},'proxies':[{'name':'LocalProxy','type':'socks5','server':'127.0.0.1','port':proxy.server_address[1]}],'proxy-groups':[{'name':'示例组 Demo','type':'select','proxies':['LocalProxy']}],'rules':['MATCH,DIRECT']}
        cfg['profile']={'store-selected':True}
        cfg['proxies'].append({'name':'LocalProxyB','type':'socks5','server':'127.0.0.1','port':proxy_b.server_address[1]})
        cfg['proxy-groups'][0]['proxies'].append('LocalProxyB')
        cfg['proxy-groups'].append({'name':'AlternateMain','type':'select','proxies':['LocalProxy']})
        source=root/'config.yaml';source.write_text(yaml.safe_dump(cfg,allow_unicode=True),encoding='utf8')
        log=(root/'core.log').open('w',encoding='utf8')
        process=subprocess.Popen([os.environ['MIHOMO_EXE'],'-d',str(root),'-f',str(source)],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        api=ClashAPI(pipe)
        try:
            for _ in range(50):
                try:api.request('GET','/version');break
                except Exception:time.sleep(.1)
            else:raise RuntimeError('Isolated kernel not ready')
            report['isolated_tun_disabled']=not api.request('GET','/configs')['tun']['enable']
            def apply(paths,group='示例组 Demo'):
                config=build_config(cfg,paths,group);config['tun']['enable']=False
                api.request('PUT','/configs?force=true',{'payload':yaml.safe_dump(config,allow_unicode=True)})
            def connect():
                s=socket.create_connection(('127.0.0.1',port),timeout=4)
                s.sendall(f'CONNECT 127.0.0.1:{direct.server_address[1]} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n'.encode())
                data=b''
                while b'\r\n\r\n' not in data:data+=s.recv(1)
                assert b'200' in data
                s.sendall(b'PING');result=s.recv(1024).strip().decode();sockets.append(s)
                return s,result
            apply([sys.executable]);s,result=connect();report['selected_application_uses_proxy']=result=='VIA_PROXY'
            connections=api.request('GET','/connections')['connections']
            own=[c for c in connections if str(c['metadata']['sourcePort'])==str(s.getsockname()[1])]
            report['process_identified']=any(c['metadata'].get('processPath','').lower()==sys.executable.lower() for c in own)
            observed=probe_app(api,[sys.executable])
            report['test_button_identifies_real_proxy']=observed['status']=='proxy' and observed['routes'][0]['name']=='LocalProxy'
            target=next(r for r in enumerate_apps() if os.getpid() in r['pids'])
            tester=Controller(source,root/'state',api)
            checked=app_check.snapshot(tester,target)
            report['diagnosis_proxy']=checked['proxy']>0 and checked['direct']==0
            if not report['selected_application_uses_proxy']:
                report['diagnostic']=[{'process':c['metadata'].get('process'),'processPath':c['metadata'].get('processPath'),'rule':c.get('rule')} for c in own]
            apply([])
            for c in own:api.request('DELETE','/connections/'+c['id'])
            report['old_connection_closed']=s.recv(1024)==b''
            _,result=connect();report['disabled_application_uses_direct']=result=='VIA_DIRECT'
            observed=probe_app(api,[sys.executable])
            report['test_button_identifies_real_direct']=observed['status']=='direct'
            checked=app_check.snapshot(tester,target)
            report['diagnosis_direct']=checked['direct']>0 and checked['proxy']==0
            apply([sys.executable]);_,result=connect();report['reenabled_application_uses_proxy']=result=='VIA_PROXY'
            api.request('PUT','/proxies/'+quote('示例组 Demo',safe=''),{'name':'LocalProxyB'})
            _,result=connect();report['live_node_switch_followed']=result=='VIA_PROXY_B'
            apply([sys.executable]);_,result=connect();report['new_node_survives_rule_reload']=result=='VIA_PROXY_B'
            apply([sys.executable],'AlternateMain');_,result=connect();report['different_main_group_routes']=result=='VIA_PROXY'
            # Browser stand-in: direct during takeover, proxied again after a crash.
            cfg['rules']=['MATCH,AlternateMain']
            source.write_text(yaml.safe_dump(cfg,allow_unicode=True),encoding='utf8')
            apply([str(root/'OtherApp.exe')])
            _,result=connect();report['direct_before_owner_crash']=result=='VIA_DIRECT'
            state=root/'state'
            save_json(state/'recovery.json',{'mode':'rule','tun_enabled':False,'find_process_mode':'always'})
            parent=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'],creationflags=subprocess.CREATE_NO_WINDOW)
            created=psutil.Process(parent.pid).create_time()
            helper_code='from main import guardian; import sys; guardian(int(sys.argv[1]),float(sys.argv[2]),sys.argv[3],sys.argv[4],sys.argv[5])'
            helper=subprocess.Popen([sys.executable,'-c',helper_code,str(parent.pid),str(created),str(source),str(state),pipe],creationflags=subprocess.CREATE_NO_WINDOW)
            parent.terminate();parent.wait(timeout=5)
            helper.wait(timeout=20)
            report['crash_guardian_restored']=helper.returncode==0 and not (state/'recovery.json').exists() and [(r['type'],r['proxy']) for r in api.request('GET','/rules')['rules']]==[('Match','AlternateMain')]
            _,result=connect();report['proxy_after_owner_crash']=result=='VIA_PROXY'
            report['guardian_verified_rules']='restore-verified' in (state/'recovery.log').read_text(encoding='utf8')
            report['restore_preserves_latest_node']=api.request('GET','/proxies')['proxies']['示例组 Demo']['now']=='LocalProxyB'
            # With process lookup off, only local socket endpoints identify the client.
            cfg['find-process-mode']='off'
            api.request('PUT','/configs?force=true',{'payload':yaml.safe_dump(cfg,allow_unicode=True)})
            tester=Controller(source,state,api)
            old,_=connect()
            before=app_check.snapshot(tester,target)
            keep,_=connect()
            report['isolated_app_matched']=before['proxy']>0
            report['isolated_app_reset']=app_check.reconnect(tester,before)>0 and old.recv(1024)==b''
            now=api.request('GET','/connections')['connections']
            report['new_connection_preserved']=any(str(c['metadata']['sourcePort'])==str(keep.getsockname()[1]) for c in now)
            _,result=connect()
            report['proxy_after_app_reset']=result=='VIA_PROXY'
        finally:
            for s in sockets:s.close()
            process.terminate();process.wait(timeout=10);log.close()
            Path('evidence').mkdir(exist_ok=True)
            # Isolated logs contain only loopback test addresses, no subscription data.
            Path('evidence/isolated-core.log').write_text((root/'core.log').read_text(encoding='utf8'),encoding='utf8')
            save_json(Path('evidence/isolated-test.json'),report)
            print(json.dumps(report,ensure_ascii=True))
    for srv in (direct,proxy,proxy_b):srv.shutdown();srv.server_close()
    assert all(report.values()),'Isolated routing verification failed'

if __name__=='__main__':main()
