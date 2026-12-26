import copy
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
try:
    from controller import Controller
except ImportError:
    Controller = None

class FakeAPI:
    def __init__(self):
        self.cfg={'mode':'rule','tun':{'enable':True},'find-process-mode':'strict'}
        self.rules=[{'type':'Match','payload':'','proxy':'Original'}]
        self.puts=[]
        self.node_writes=[]
        self.fail=False
    def request(self,method,route,data=None):
        import yaml
        if method=='GET':
            if route=='/configs': return copy.deepcopy(self.cfg)
            if route=='/proxies': return {'proxies':{'示例组 Demo':{'type':'Selector','now':'node-a'}}}
            if route=='/connections':return {'connections':[]}
            if route=='/rules':return {'rules':self.rules}
        if method=='PUT' and route.startswith('/configs'):
            if self.fail:raise RuntimeError('offline')
            cfg=yaml.safe_load(data['payload']);self.puts.append(cfg);self.cfg=cfg
            self.rules=[{'type': 'Match' if r.startswith('MATCH,') else 'ProcessPath','payload':'' if r.startswith('MATCH,') else r.split(',')[1],'proxy':r.split(',')[-1]} for r in cfg['rules']]
        if method=='PUT' and route.startswith('/proxies/'):
            self.node_writes.append((route,data))
        return None

class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(Controller,'Transactional controller missing')
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/'clash-verge.yaml'
        self.source.write_text('mode: rule\ntun:\n  enable: true\nrules: ["MATCH,Original"]\n',encoding='utf8')
        self.api=FakeAPI(); self.c=Controller(self.source,self.root/'state',self.api)
    def test_opening_does_not_change_clash(self):
        self.assertEqual(self.api.puts,[])
        self.assertFalse(self.c.active)
    def test_takeover_restore_preserves_original_file_and_new_subscription(self):
        before=self.source.read_bytes();self.c.start([r'C:\Codex.exe'])
        self.assertTrue(self.c.active);self.assertEqual(before,self.source.read_bytes())
        self.assertTrue(self.c.journal.exists())
        self.source.write_text('mode: rule\nrules: ["MATCH,Updated"]\n',encoding='utf8')
        self.c.restore()
        self.assertFalse(self.c.active);self.assertFalse(self.c.journal.exists())
        self.assertEqual(self.api.puts[-1]['rules'],['MATCH,Updated'])
        self.assertEqual(self.api.puts[-1]['find-process-mode'],'strict')
    def test_restore_failure_keeps_recovery_journal(self):
        self.c.start([]);self.api.fail=True
        with self.assertRaises(RuntimeError):self.c.restore()
        self.assertTrue(self.c.journal.exists())
        self.assertTrue(self.c.active)

    def test_failed_restore_never_auto_reactivates_takeover(self):
        self.c.start([]);self.api.fail=True
        with self.assertRaises(RuntimeError):self.c.restore()
        self.api.fail=False
        count=len(self.api.puts)
        self.c.maintain([r'C:\Different.exe'])
        self.assertEqual(len(self.api.puts),count)
    def test_crash_recovery_does_not_restart_takeover(self):
        self.c.start([])
        other=Controller(self.source,self.root/'state',self.api)
        other.restore()
        self.assertFalse(other.active)
        self.assertEqual(self.api.puts[-1]['rules'],['MATCH,Original'])

    def test_subscription_change_detects_current_main_group(self):
        original=self.api.request
        def request(method,route,data=None):
            if method=='GET' and route=='/proxies':return {'proxies':{'NewMain':{'type':'Selector','now':'node-b'}}}
            return original(method,route,data)
        self.api.request=request
        self.c.start([r'C:\Codex.exe'])
        self.assertEqual(self.api.puts[-1]['rules'][0],r'PROCESS-PATH,C:\Codex.exe,NewMain')

    def test_never_writes_old_node_choice_back_to_clash(self):
        self.c.start([]);self.c.restore()
        self.assertEqual(self.api.node_writes,[])

    def test_explicit_group_and_nested_route_track_live_selection(self):
        original=self.api.request
        proxies={'Main':{'type':'Selector','now':'Auto','all':['Auto']},'Auto':{'type':'URLTest','now':'NodeA','all':['NodeA','NodeB']}}
        def request(method,route,data=None):
            if method=='GET' and route=='/proxies':return {'proxies':proxies}
            return original(method,route,data)
        self.api.request=request
        self.c.preferred_group='Main'
        self.assertEqual(self.c.route_info()['route'],['Main','Auto','NodeA'])
        proxies['Auto']['now']='NodeB'
        self.assertEqual(self.c.route_info()['route'],['Main','Auto','NodeB'])

    def test_main_group_changes_while_takeover_is_active(self):
        original=self.api.request
        name=['Old']
        def request(method,route,data=None):
            if method=='GET' and route=='/proxies':return {'proxies':{name[0]:{'type':'Selector','now':'node'}}}
            return original(method,route,data)
        self.api.request=request
        self.c.start([r'C:\Codex.exe'])
        name[0]='New'
        self.c.maintain([r'C:\Codex.exe'])
        self.assertEqual(self.api.puts[-1]['rules'][0],r'PROCESS-PATH,C:\Codex.exe,New')

    def test_transition_does_not_disconnect_kernel_internal_connections(self):
        original=self.api.request;deleted=[]
        def request(method,route,data=None):
            if method=='GET' and route=='/connections':return {'connections':[{'id':'internal','metadata':{'type':'Inner'}},{'id':'application','metadata':{'type':'HTTP'}}]}
            if method=='DELETE':deleted.append(route)
            return original(method,route,data)
        self.api.request=request
        self.c.disconnect()
        self.assertEqual(deleted,['/connections/application'])

    def test_abrupt_exit_stale_direct_rules_do_not_clear_recovery(self):
        self.c.start([r'C:\Codex.exe'])
        stale=copy.deepcopy(self.api.rules)
        other=Controller(self.source,self.root/'state',self.api)
        original=self.api.request
        def partial(method,route,data=None):
            result=original(method,route,data)
            if method=='PUT':self.api.rules=stale
            return result
        with patch.object(self.api,'request',side_effect=partial):
            with self.assertRaisesRegex(RuntimeError,'规则'):other.restore()
        self.assertTrue(other.recovering)
        self.assertEqual(self.api.rules[-1]['proxy'],'DIRECT')
        other.retry_recovery()
        self.assertFalse(other.active)
        self.assertEqual(self.api.rules[-1]['proxy'],'Original')

    def test_delayed_takeover_after_restore_keeps_journal(self):
        self.c.start([r'C:\Codex.exe'])
        stale=copy.deepcopy(self.api.rules)
        with patch.object(self.c,'disconnect',side_effect=lambda:setattr(self.api,'rules',stale)):
            with self.assertRaisesRegex(RuntimeError,'规则'):self.c.restore()
        self.assertTrue(self.c.recovering)

    def test_no_reactivation_after_journal_write_failure(self):
        self.c.start([])
        with patch('controller.save_json',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.c.restore()
        self.assertTrue(self.c.recovering)
        self.c.maintain([r'C:\Codex.exe'])
        self.assertEqual(len(self.api.puts),1)
        self.c.retry_recovery()
        self.assertFalse(self.c.active)

    def test_guardian_respawns_once_after_unexpected_loss(self):
        import main
        with patch('main.subprocess.Popen') as launch,patch('main.time.monotonic',side_effect=[0,4,8]):
            guard=main.RecoveryGuard(['test'],self.c)
            self.assertTrue(guard.ensure())
            launch.return_value.poll.return_value=None
            self.assertTrue(guard.ensure())
            self.assertEqual(launch.call_count,1)
            launch.return_value.poll.return_value=1
            self.assertTrue(guard.ensure())
            self.assertEqual(launch.call_count,2)
            launch.side_effect=OSError('launch failure')
            self.assertFalse(guard.ensure())
            self.assertEqual(launch.call_count,3)

    def test_recovery_log_contains_no_application_paths(self):
        self.c.start([r'C:\ExamplePrivateName.exe'])
        self.c.restore()
        history=(self.c.state_dir/'recovery.log').read_text(encoding='utf8')
        self.assertIn('restore-verified',history)
        self.assertNotIn('ExamplePrivateName',history)

    def test_guardian_ignores_damaged_group_preferences(self):
        self.c.start([])
        self.c.routing_file.write_text('{broken',encoding='utf8')
        import main
        with patch.object(main,'ClashAPI',return_value=self.api),patch.object(main,'MUTEX',r'Local\AppProxySwitch.TestOnly.Guard'):
            main.guardian(99999999,0,self.source,self.c.state_dir,'isolated')
        self.assertFalse(self.c.active)
        self.assertEqual(self.api.rules[-1]['proxy'],'Original')

    def test_wrong_destination_with_same_rule_count(self):
        self.c.start([])
        with patch.object(self.c,'signature',return_value=[('Match','','DIRECT')]):
            with self.assertRaisesRegex(RuntimeError,'规则'):self.c.restore()
        self.assertTrue(self.c.recovering)

    def test_updated_subscription_rejects_leftover_direct_rules(self):
        self.c.start([])
        self.source.write_text('mode: rule\nrules: ["MATCH,Updated"]\n',encoding='utf8')
        with patch.object(self.c,'signature',return_value=[('Match','','DIRECT')]):
            with self.assertRaisesRegex(RuntimeError,'规则'):self.c.restore()
        self.c.retry_recovery()
        self.assertFalse(self.c.active)

    def test_failed_restore_cannot_be_overwritten_by_application_toggle(self):
        self.c.start([]);self.api.fail=True
        with self.assertRaises(RuntimeError):self.c.restore()
        self.api.fail=False
        with self.assertRaises(RuntimeError):self.c.apply([r'C:\Codex.exe'])

if __name__=='__main__':unittest.main()
