import tempfile, unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
try:
    from preferences import Preferences
except ImportError:Preferences=None

class PreferencesTests(unittest.TestCase):
    def test_default_direct_and_saved_selection_not_activation(self):
        self.assertIsNotNone(Preferences,'Preferences are missing')
        with tempfile.TemporaryDirectory() as tmp:
            p=Preferences(Path(tmp)/'preferences.json')
            row={'key':'codex','name':'Codex','paths':['C:\\Codex.exe']}
            self.assertFalse(p.enabled(row['key']))
            p.set(row,True)
            reopened=Preferences(p.path)
            self.assertTrue(reopened.enabled('codex'))
            self.assertEqual(reopened.proxy_paths([row]),row['paths'])
            reopened.set(row,False)
            self.assertEqual(reopened.proxy_paths([row]),[])

if __name__=='__main__':unittest.main()
