import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace as NS
from app_check import snapshot,reconnect,summary,system_mode

def socket(pid,src,host='127.0.0.1',port=7897):
    return NS(pid=pid,laddr=NS(ip='127.0.0.1',port=src),raddr=NS(ip=host,port=port),status='ESTABLISHED')

def conn(i,port,**extra):
    meta=dict(network='tcp',type='HTTPS',sourceIP='127.0.0.1',sourcePort=str(port),
              inboundIP='127.0.0.1',inboundPort='7897',processPath='',process='')
    meta.update(extra)
    return {'id':i,'metadata':meta,'chains':['Node','GLOBAL']}

class EdgeCheck(unittest.TestCase):
    def setUp(self):
        self.ctl=Mock(active=False)
        self.rows=[conn('edge',1001),conn('codex',1002),conn('other',1001,inboundPort='7898'),
                   conn('inner',1001,type='Inner'),conn('conflict',1001,process='codex.exe'),
                   conn('foreign',1001,sourceIP='10.0.0.2'),conn('udp',1001,network='udp')]
        self.sockets=[socket(12,1001),socket(14,1002),socket(12,1003,'8.8.8.8',443)]
        self.calls=[]
        def request(method,route):
            self.calls.append((method,route))
            if route=='/connections':return {'connections':self.rows}
            if route=='/configs':return {'mode':'global','mixed-port':7897,'tun':{'enable':False}}
            if route=='/proxies':return {'proxies':{'Node':{'type':'Vless'},'DIRECT':{'type':'Direct'}}}
            if method!='DELETE':raise AssertionError(route)
        self.ctl.api.request.side_effect=request
        for obj in [patch('app_check.edge_processes',return_value={12:r'C:\Edge\msedge.exe'}),
                    patch('app_check.psutil.net_connections',return_value=self.sockets),
                    patch('app_check.proxy_settings',return_value=(1,'127.0.0.1:7897',False))]:
            obj.start();self.addCleanup(obj.stop)

    def test_read_only_and_redacted(self):
        snap=snapshot(self.ctl)
        self.assertEqual(set(snap['ids']),{'edge'})
        self.assertEqual(snap['proxy'],1)
        self.assertEqual(snap['external'],1)
        self.assertTrue(all(m=='GET' for m,_ in self.calls))
        self.assertNotIn('8.8.8.8',summary(snap))
        self.assertNotIn('Node',str(self.ctl.log_status.call_args))

    def test_reconnect_only_matching_ids_after_recheck(self):
        snap=snapshot(self.ctl)
        self.sockets.append(socket(12,1004))
        self.rows.append(conn('new',1004))
        self.assertEqual(reconnect(self.ctl,snap),1)
        self.assertEqual([r for m,r in self.calls if m=='DELETE'],['/connections/edge'])

    def test_no_longer_owned_or_no_longer_same_mode(self):
        snap=snapshot(self.ctl)
        self.sockets.clear()
        self.assertEqual(reconnect(self.ctl,snap),0)
        self.assertFalse(any(m=='DELETE' for m,r in self.calls))

    def test_system_proxy_off_or_different(self):
        self.assertEqual(system_mode(7897,(0,'127.0.0.1:7897',False)),'off')
        self.assertEqual(system_mode(7897,(1,'127.0.0.1:7999',False)),'other')
        self.assertEqual(system_mode(7897,(1,'127.0.0.1:7897',True)),'pac')
        self.assertEqual(system_mode(7897,(1,'127.0.0.1:7897',False)),'clash')
        with patch('app_check.proxy_settings',return_value=(0,'',False)):
            self.assertIn('系统代理',summary(snapshot(self.ctl)))

    def test_selected_app_child_wrong_directory_and_pid_reuse(self):
        target=dict(name='Player',key='player',exe=r'D:\Media\play.exe',
                    paths=[r'D:\Media\play.exe',r'D:\Media\net.exe'],pids=[12,14])
        other=dict(target,key='other',exe=r'C:\Media\play.exe',paths=[r'C:\Media\play.exe'],pids=[15])
        self.sockets.append(socket(15,1005))
        self.rows.extend([conn('other-copy',1005),conn('wrong-path',1002,processPath=other['exe']),
                          conn('helper',1002,process='net.exe'),conn('wrong-helper',1001,process='net.exe')])
        self.rows[1]['chains']=['DIRECT']
        live={12:target['exe'],14:target['paths'][1],15:other['exe']}
        with patch('app_check.enumerate_apps',return_value=[target,other]),patch('app_check.psutil.Process',side_effect=lambda pid:Mock(exe=lambda:live[pid])):
            s=snapshot(self.ctl,target)
            self.assertEqual(s['ids'],{'edge','codex','helper'})
            self.assertEqual((s['proxy'],s['direct']),(2,1))
            self.assertIn('Player',summary(s))
            self.assertNotIn('Edge',summary(s))
            self.assertNotIn('Player',str(self.ctl.log_status.call_args))
            self.assertNotIn('Media',str(self.ctl.log_status.call_args))
            live[14]=other['exe']
            self.assertEqual(reconnect(self.ctl,s),1)
            self.assertEqual([r for m,r in self.calls if m=='DELETE'],['/connections/edge'])

    def test_tun_path_only_requires_unambiguous_app(self):
        target=dict(name='Player',key='player',exe=r'D:\Media\play.exe',
                    paths=[r'D:\Media\play.exe',r'D:\Media\net.exe'],pids=[12,14])
        other=dict(target,key='other',paths=[r'D:\Media\net.exe'],pids=[15])
        self.sockets.clear()
        self.rows[:]=[conn('own',0,type='TUN',network='udp',processPath=target['exe']),
                      conn('shared',0,type='Tun',processPath=other['paths'][0]),
                      conn('no-proof',0,type='Tun',process='play.exe')]
        self.rows[0]['chains']=[]
        request=self.ctl.api.request.side_effect
        self.ctl.api.request.side_effect=lambda m,r: {'tun':{'enable':True}} if r=='/configs' else request(m,r)
        with patch('app_check.enumerate_apps',return_value=[target,other]) as enum,patch('app_check.psutil.Process',side_effect=lambda pid:Mock(exe=lambda:target['paths'][pid==14])):
            s=snapshot(self.ctl,target)
            self.assertEqual(s['ids'],{'own'})
            self.assertEqual(s['unknown'],1)
            enum.return_value=[other]
            self.assertFalse(snapshot(self.ctl,target)['running'])
            self.assertEqual(reconnect(self.ctl,s),0)
            self.assertFalse(any(m=='DELETE' for m,r in self.calls))

    def test_empty_connections_and_changed_mode(self):
        s=snapshot(self.ctl)
        self.ctl.active=True
        with self.assertRaises(RuntimeError):reconnect(self.ctl,s)
        self.assertFalse(any(m=='DELETE' for m,r in self.calls))
        self.rows=None
        self.assertIn('未匹配',summary(snapshot(self.ctl)))
