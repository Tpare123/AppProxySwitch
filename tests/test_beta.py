import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from tests.test_controller import FakeAPI
from controller import Controller
from safety import discover, pick_pipe, Health, inspect_env
from probe import probe_app
from tests.test_probe import API,conn,PATH

class Beta(unittest.TestCase):
    def test_portable_and_ambiguous(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'data'/'clash-verge.yaml';a.parent.mkdir();a.touch()
            self.assertEqual(discover([a]),a)
            b=Path(d)/'other.yaml';b.touch()
            with self.assertRaises(RuntimeError):discover([a,b])
    def test_pipe(self):
        self.assertEqual(pick_pipe(['random','verge-mihomo-sidecar-release-123']),'verge-mihomo-sidecar-release-123')
        with self.assertRaises(RuntimeError):pick_pipe(['verge-mihomo-production-a','verge-mihomo-production-b'])
    def test_sustained_outage(self):
        h=Health()
        self.assertFalse(h.record(False,0));self.assertFalse(h.record(False,10))
        self.assertFalse(h.record(True,12))
        self.assertFalse(h.record(False,20));self.assertFalse(h.record(False,30))
        self.assertTrue(h.record(False,41))
    def test_fallback(self):
        class Backup(API):
            def request(self,m,p):
                if 'gstatic' in p:raise TimeoutError()
                return super().request(m,p)
        r=probe_app(Backup([conn(['节点 A'])]),[PATH])
        self.assertEqual(r['routes'][0]['delay'],42)
        self.assertNotIn('gstatic',r['routes'][0]['url'])
    def test_ports_and_service(self):
        cfg={'mode':'rule','mixed-port':7890,'tun':{'enable':False},'find-process-mode':'strict'}
        with self.assertRaises(RuntimeError):inspect_env({'mixed-port':7891},cfg,True)
        with self.assertRaises(RuntimeError):inspect_env({},cfg,False)
        with self.assertRaises(RuntimeError):inspect_env({'tun':{'auto-route':False}},cfg,True)
    def test_restore_extra_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'config.yaml';f.write_text('mode: rule\nlog-level: info\nrules: ["MATCH,DIRECT"]\n')
            a=FakeAPI();a.cfg['log-level']='warning'
            c=Controller(f,Path(d),a);c.start([]);c.restore()
            self.assertEqual(a.cfg['log-level'],'warning')
    def test_recovering_no_reapply(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'config.yaml';f.write_text('mode: rule\nrules: ["MATCH,DIRECT"]\n')
            a=FakeAPI();c=Controller(f,Path(d),a);c.start([])
            a.fail=True
            with self.assertRaises(RuntimeError):c.restore()
            a.fail=False;c.retry_recovery()
            self.assertFalse(c.active)
