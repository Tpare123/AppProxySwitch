import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
try:
    from apps import group_processes
except ImportError:group_processes=None

class AppsTests(unittest.TestCase):
    def test_hidden_desktop_keeps_helpers_under_the_same_key(self):
        desktop=r'C:\Program Files\WindowsApps\OpenAI.Codex_1.2.3.4_x64__abc\app\ChatGPT.exe'
        helper=r'C:\Demo\AppData\Local\OpenAI\Codex\bin\new\codex.exe'
        service=r'C:\Program Files\WindowsApps\OpenAI.Codex_1.2.3.4_x64__abc\app\codex-windows-sandbox-service.exe'
        procs=[dict(pid=i,ppid=0,exe=x,name=x.split('\\')[-1]) for i,x in enumerate([service,desktop,helper],1)]
        visible=group_processes(procs,{2:'Codex'})
        hidden=group_processes(procs,{})
        self.assertEqual(len(hidden),1)
        self.assertEqual(hidden[0]['key'],visible[0]['key'])
        self.assertTrue(hidden[0]['background'])
        self.assertEqual(hidden[0]['paths'],visible[0]['paths'])

    def test_children_grouped_without_swallowing_other_windowed_apps(self):
        self.assertIsNotNone(group_processes,'Application grouping is missing')
        processes=[{'pid':1,'ppid':0,'exe':r'C:\Codex\Codex.exe','name':'Codex.exe'}, {'pid':2,'ppid':1,'exe':r'C:\Codex\bin\codex.exe','name':'codex.exe'}, {'pid':3,'ppid':1,'exe':r'C:\Edge\msedge.exe','name':'msedge.exe'}, {'pid':4,'ppid':0,'exe':r'C:\Service\svc.exe','name':'svc.exe'}]
        rows=group_processes(processes,{1:'Codex',3:'Edge'})
        codex=next(r for r in rows if r['name']=='Codex')
        self.assertEqual(set(codex['pids']),{1,2})
        self.assertEqual(len(codex['paths']),2)
        self.assertTrue(next(r for r in rows if r['name']=='svc')['background'])

    def test_generic_shell_is_not_shared_between_app_switches(self):
        self.assertIsNotNone(group_processes)
        processes=[{'pid':1,'ppid':0,'exe':r'C:\Codex\Codex.exe','name':'Codex.exe'}, {'pid':2,'ppid':1,'exe':r'C:\Windows\System32\cmd.exe','name':'cmd.exe'}]
        rows=group_processes(processes,{1:'Codex'})
        self.assertEqual(next(r for r in rows if r['name']=='Codex')['paths'],[r'C:\Codex\Codex.exe'])

if __name__=='__main__':unittest.main()
