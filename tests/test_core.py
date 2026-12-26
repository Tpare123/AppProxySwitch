import copy
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from core import build_config, connection_matches, restore_config
except ImportError:
    build_config = connection_matches = restore_config = None

class RuleTests(unittest.TestCase):
    def test_only_selected_paths_proxy_everything_else_direct(self):
        self.assertIsNotNone(build_config, 'Rule compiler is not implemented')
        base = {'rules': ['MATCH,Original'], 'mode': 'global', 'tun': {'enable': False}, 'proxies': [{'name':'x'}]}
        original = copy.deepcopy(base)
        cfg = build_config(base, [r'C:\Apps\Codex.exe'], 'Shared')
        self.assertEqual(cfg['rules'], [r'PROCESS-PATH,C:\Apps\Codex.exe,Shared', 'MATCH,DIRECT'])
        self.assertEqual(cfg['mode'], 'rule')
        self.assertTrue(cfg['tun']['enable'])
        self.assertEqual(cfg['find-process-mode'], 'always')
        self.assertEqual(base, original)

    def test_restore_keeps_new_subscription_but_restores_owned_settings(self):
        self.assertIsNotNone(restore_config, 'Recovery is not implemented')
        latest = {'rules':['MATCH,NewSubscription'], 'mode':'rule', 'tun':{'enable':True, 'mtu':1400},'proxies':[{'name':'new'}]}
        baseline = {'mode':'global','tun_enabled':False,'find_process_mode':'strict'}
        cfg = restore_config(latest, baseline)
        self.assertEqual(cfg['rules'], latest['rules'])
        self.assertEqual(cfg['proxies'], latest['proxies'])
        self.assertEqual(cfg['mode'], 'global')
        self.assertFalse(cfg['tun']['enable'])
        self.assertEqual(cfg['tun']['mtu'],1400)

    def test_close_only_application_connections_case_insensitive(self):
        self.assertIsNotNone(connection_matches, 'Connection matching is not implemented')
        paths = [r'C:\Apps\Codex.exe']
        self.assertTrue(connection_matches({'metadata':{'processPath':r'c:\apps\CODEX.EXE'}},paths))
        self.assertFalse(connection_matches({'metadata':{'processPath':r'D:\Other\Codex.exe'}},paths))
        self.assertFalse(connection_matches({'metadata':{}},paths))

if __name__ == '__main__': unittest.main()
