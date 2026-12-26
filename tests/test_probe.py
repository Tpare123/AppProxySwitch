import unittest
from urllib.parse import unquote
from probe import probe_app

PATH=r'C:\Apps\sample.exe'
def conn(chain,path=PATH,kind='TUN'):
    return {'metadata':{'processPath':path,'type':kind},'chains':chain}

class API:
    def __init__(self,connections):self.connections=connections;self.calls=[]
    def request(self,method,route):
        self.calls.append((method,route))
        if route=='/connections':return {'connections':self.connections}
        if route=='/proxies':return {'proxies':{'DIRECT':{'type':'Direct'},'节点 A':{'type':'Vless'},'本地':{'type':'Direct'},'REJECT':{'type':'Reject'}}}
        if '/delay?' in route:return {'delay':42}
        raise AssertionError(route)

class ProbeTests(unittest.TestCase):
    def test_no_evidence_does_not_assume_direct(self):
        api=API([conn(['DIRECT'],r'C:\other.exe'),conn(['DIRECT'],kind='Inner')])
        r=probe_app(api,[PATH]);self.assertEqual(r['status'],'unknown');self.assertEqual(len(api.calls),1)
    def test_mixed_real_connections_and_encoded_leaf_probe(self):
        api=API([conn(['节点 A','代理组']),conn(['本地','直连组'])])
        r=probe_app(api,[PATH]);self.assertEqual(r['status'],'mixed')
        self.assertEqual({x['kind'] for x in r['routes']},{'proxy','direct'})
        self.assertTrue(all(x['delay']==42 for x in r['routes']))
        self.assertTrue(all(m=='GET' for m,_ in api.calls))
        self.assertTrue(any('/proxies/节点 A/delay?' in unquote(p) for _,p in api.calls))
    def test_reject_and_missing_chain_are_not_proxy(self):
        r=probe_app(API([conn(['REJECT']),conn([])]),[PATH])
        self.assertEqual(r['status'],'mixed');self.assertEqual(r['routes'],[])
    def test_delay_failure_keeps_observed_proxy_status(self):
        class Failed(API):
            def request(self,m,p):
                if '/delay?' in p:raise TimeoutError()
                return super().request(m,p)
        r=probe_app(Failed([conn(['节点 A'])]),[PATH])
        self.assertEqual(r['status'],'proxy');self.assertIsNone(r['routes'][0]['delay'])

if __name__=='__main__':unittest.main()
