import os,sys,tempfile,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication,QPushButton
from PySide6.QtCore import QElapsedTimer
from PySide6.QtTest import QTest
from preferences import Preferences
try:
    from ui import MainWindow
except ImportError:MainWindow=None

class UI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_picker_search_and_refresh(self):
        from ui import AppPicker
        a=dict(name='Player',exe=r'C:\Player.exe',key='a',paths=[r'C:\Player.exe'],pids=[78],background=False)
        b=dict(a,exe=r'D:\Player.exe',key='b',paths=[r'D:\Player.exe',r'D:\net.exe'],pids=[45,123],background=True)
        d=AppPicker(None,[a,b])
        self.addCleanup(d.deleteLater)
        self.assertEqual(d.match_count,1)
        self.assertFalse(d.background.isChecked())
        self.assertEqual(d.selected()['key'],'a')
        d.search.setText('NET.EXE')
        self.assertIsNone(d.selected())
        self.assertFalse(d.start.isEnabled())
        self.assertEqual(d.match_count,0)
        d.background.click()
        self.assertEqual(d.selected()['key'],'b')
        self.assertNotEqual(d.apps.item(0).text(),d.apps.item(1).text())
        for query in ('123','NET.EXE','d:'):
            d.search.setText(query)
            self.assertEqual(d.selected()['key'],'b')
        d.search.setText('no match')
        self.assertIsNone(d.selected())
        self.assertFalse(d.start.isEnabled())
        d.search.setText('player')
        d.apps.setCurrentRow(1)
        d.refresh([b,a])
        self.assertEqual(d.selected()['key'],'b')
        d.refresh([a])
        self.assertIsNone(d.selected())
        self.assertFalse(d.start.isEnabled())
        d.refresh([])
        self.assertFalse(d.start.isEnabled())

    def test_picker_hidden_selection_cannot_be_diagnosed(self):
        from ui import AppPicker
        a=dict(name='Editor',exe='editor.exe',key='a',paths=['editor.exe'],pids=[1],background=False)
        b=dict(name='Helper',exe='helper.exe',key='b',paths=['helper.exe'],pids=[2],background=True)
        d=AppPicker(None,[a,b])
        self.addCleanup(d.deleteLater)
        d.background.click()
        self.assertEqual(d.match_count,2)
        d.apps.setCurrentRow(1)
        d.background.click()
        self.assertIsNone(d.selected())
        self.assertFalse(d.start.isEnabled())
        self.assertEqual(d.match_count,1)
        d.apps.setCurrentRow(0)
        d.refresh([dict(a,background=True),b])
        self.assertIsNone(d.selected())
        self.assertFalse(d.start.isEnabled())
        self.assertEqual(d.match_count,0)

    def test_reconnect_requires_explicit_approval_and_current_epoch(self):
        from unittest.mock import Mock,patch
        from PySide6.QtWidgets import QMessageBox
        with tempfile.TemporaryDirectory() as tmp:
            w=MainWindow(Mock(active=False,recovering=False),Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.addCleanup(w.dispose)
            row=dict(name='Player',key='player',exe='player.exe')
            snap=dict(system='clash',tun=False,mode='global',proxy=1,direct=0,unknown=0,
                      running=True,managed=False,external=0,ids={'example'},target=row)
            def retry(box):return next(b for b in box.buttons() if b.text()=='重连此应用')
            with patch.object(w,'inspect_app') as inspect,patch.object(QMessageBox,'exec',return_value=0),patch.object(QMessageBox,'clickedButton',retry),patch.object(QMessageBox,'question',side_effect=[QMessageBox.No,QMessageBox.Yes]) as ask:
                w.diagnosis_finished('app-check',(w.epoch-1,row,snap),None)
                ask.assert_not_called()
                w.diagnosis_finished('app-check',(w.epoch,row,snap),None)
                inspect.assert_not_called()
                self.assertEqual(ask.call_args.args[-1],QMessageBox.No)
                w.diagnosis_finished('app-check',(w.epoch,row,snap),None)
                inspect.assert_called_once_with(row,snap)

    def test_app_diagnosis_without_takeover(self):
        from unittest.mock import Mock,patch
        from PySide6.QtWidgets import QMessageBox
        with tempfile.TemporaryDirectory() as tmp:
            c=Mock(active=False,recovering=False)
            w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.addCleanup(w.dispose)
            snap=dict(system='clash',tun=False,mode='global',proxy=1,direct=0,unknown=0,
                      running=True,managed=False,external=0,ids={'example'})
            row=dict(name='Player',key='player',pids=[23],exe='player.exe',paths=['player.exe'],background=False)
            w.rows=[row]
            snap.update(target=row)
            self.assertEqual(w.diagnose_button.text(),'应用诊断')
            with patch('app_check.snapshot',return_value=snap) as check,patch('app_check.reconnect') as reconnect,patch.object(QMessageBox,'exec',return_value=0),patch('ui.AppPicker.exec',side_effect=[0,1]):
                w.diagnose_button.click()
                check.assert_not_called()
                w.diagnose_button.click()
                timer=QElapsedTimer();timer.start()
                while not w.diagnose_button.isEnabled() and timer.elapsed()<3000:QTest.qWait(10)
                self.assertTrue(w.diagnose_button.isEnabled())
                check.assert_called_once_with(c,row)
                reconnect.assert_not_called()
                c.start.assert_not_called()
                self.assertFalse(w.busy)

    def test_start_without_any_codex_process(self):
        from unittest.mock import Mock,patch
        from PySide6.QtWidgets import QMessageBox
        with tempfile.TemporaryDirectory() as tmp:
            c=Mock(active=False,recovering=False)
            c.disconnect.return_value=0
            w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.addCleanup(w.dispose)
            w.rows=[dict(name='Microsoft Edge',key='edge',pids=[23],exe='msedge.exe',paths=['msedge.exe'],background=False)]
            with patch.object(QMessageBox,'question') as question,patch('app_check.snapshot'),patch('ui.preflight'),patch('ui.connectivity',return_value=True):
                w.start_button.click()
                timer=QElapsedTimer();timer.start()
                while w.busy and timer.elapsed()<3000:QTest.qWait(10)
                c.start.assert_called_once_with([])
                question.assert_not_called()

    def test_edge_snapshot_taken_before_takeover_and_optional(self):
        from unittest.mock import Mock,patch
        with tempfile.TemporaryDirectory() as tmp:
            c=Mock(active=False,recovering=False)
            c.disconnect.return_value=0
            w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.addCleanup(w.dispose)
            w.rows=[dict(name='Microsoft Edge',key='edge',pids=[23],exe='msedge.exe',paths=['msedge.exe'],background=False)]
            calls=[]
            def check(_):
                calls.append('check')
                raise OSError()
            c.start.side_effect=lambda paths:calls.append('start')
            with patch('app_check.snapshot',side_effect=check),patch('ui.preflight'),patch('ui.connectivity',return_value=True):
                w.start_button.click()
                timer=QElapsedTimer();timer.start()
                while w.busy and timer.elapsed()<3000:QTest.qWait(10)
            self.assertEqual(calls,['check','start'])
    def test_outage_recovery_and_stale_probe(self):
        class Controller:
            active=True
            calls=0
            def restore(self):self.calls+=1;self.active=False
        with tempfile.TemporaryDirectory() as tmp:
            c=Controller();w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            w.finished('health',(w.epoch-1,False),None)
            self.assertEqual(w.health.failures,0)
            w.health.record(False,0);w.health.record(False,10)
            w.finished('health',(w.epoch,False),None)
            t=QElapsedTimer();t.start()
            while w.busy and t.elapsed()<3000:QTest.qWait(10)
            self.assertEqual(c.calls,1);self.assertIn('自动恢复',w.message.text());w.dispose()

    def test_preflight_error_disables_takeover(self):
        class Controller:active=False
        with tempfile.TemporaryDirectory() as tmp:
            w=MainWindow(Controller(),Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            w.finished('poll',([],{'route':[],'groups':[]},[]),RuntimeError('offline'))
            self.assertFalse(w.start_button.isEnabled());self.assertTrue(w.exit_button.isEnabled());w.dispose()

    def test_row_probe_is_read_only_and_survives_render(self):
        from unittest.mock import patch
        class Controller:active=False
        with tempfile.TemporaryDirectory() as tmp:
            prefs=Preferences(Path(tmp)/'prefs.json');w=MainWindow(Controller(),prefs,autopoll=False)
            row={'key':'test','name':'Test','exe':r'C:\test.exe','paths':[r'C:\test.exe'],'pids':[1],'background':False}
            w.rows=[row];w.render()
            button=w.findChild(QPushButton,'test:test');self.assertIsNotNone(button)
            result={'status':'direct','count':1,'routes':[{'kind':'direct','name':'DIRECT','delay':80}],'time':'12:00:00','url':'https://example.com'}
            with patch('ui.probe_app',return_value=result):
                button.click();timer=QElapsedTimer();timer.start()
                while w.testing and timer.elapsed()<3000:QTest.qWait(10)
            self.assertFalse(w.controller.active);self.assertFalse(prefs.enabled('test'))
            w.render();self.assertIn('80 ms',w.test_results['test']['text'])
            w.dispose()
    def test_preview_switch_does_not_start_network_and_close_hides(self):
        self.assertIsNotNone(MainWindow,'Desktop panel missing')
        class Controller:
            active=False
        with tempfile.TemporaryDirectory() as tmp:
            prefs=Preferences(Path(tmp)/'prefs.json')
            w=MainWindow(Controller(),prefs,autopoll=False)
            w.rows=[{'key':'codex','name':'Codex','exe':'C:\\Codex.exe','paths':['C:\\Codex.exe'],'pids':[42],'background':False,'title':'Codex'}]
            w.render()
            switch=w.findChild(QPushButton,'switch:codex');self.assertIsNotNone(switch)
            switch.click()
            self.assertTrue(prefs.enabled('codex'))
            self.assertFalse(w.controller.active)
            self.assertTrue(w.start_button.isEnabled())
            w.show();w.close();self.assertFalse(w.isVisible())
            w.dispose()

    def test_guard_loss_blocks_takeover_and_triggers_recovery(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            c=Mock(active=False,recovering=False)
            w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.addCleanup(w.dispose)
            w.guard_check=Mock(return_value=False)
            w.start()
            self.assertFalse(w.start_button.isEnabled())
            c.start.assert_not_called()
            c.active=True
            w.check_guard()
            clock=QElapsedTimer();clock.start()
            while w.busy and clock.elapsed()<3000:QTest.qWait(10)
            c.restore.assert_called_once()

    def test_restore_button_runs_restore_and_preserves_preferences(self):
        self.assertIsNotNone(MainWindow)
        class Controller:
            active=True
            calls=0
            def restore(self):self.calls+=1;self.active=False
        with tempfile.TemporaryDirectory() as tmp:
            prefs=Preferences(Path(tmp)/'prefs.json')
            prefs.set({'key':'codex','name':'Codex','paths':['C:\\Codex.exe']},True)
            c=Controller();w=MainWindow(c,prefs,autopoll=False)
            w.restore_button.click()
            clock=QElapsedTimer();clock.start()
            while w.busy and clock.elapsed()<3000:QTest.qWait(10)
            self.assertEqual(c.calls,1);self.assertFalse(c.active)
            self.assertTrue(prefs.enabled('codex'));self.assertTrue(w.start_button.isEnabled())
            w.dispose()

    def test_failed_restore_does_not_claim_success(self):
        self.assertIsNotNone(MainWindow)
        class Controller:
            active=True
            def restore(self):raise RuntimeError('offline')
        with tempfile.TemporaryDirectory() as tmp:
            w=MainWindow(Controller(),Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            w.restore_button.click();clock=QElapsedTimer();clock.start()
            while w.busy and clock.elapsed()<3000:QTest.qWait(10)
            self.assertTrue(w.controller.active)
            self.assertIn('操作未完成',w.message.text())
            self.assertNotIn('已接管',w.status.text())
            self.assertTrue(w.restore_button.isEnabled());w.dispose()

    def test_tray_exit_restores_before_quit(self):
        self.assertIsNotNone(MainWindow)
        class Controller:
            active=True
            restored=False
            def restore(self):self.restored=True;self.active=False
        with tempfile.TemporaryDirectory() as tmp:
            c=Controller();w=MainWindow(c,Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.assertIsNotNone(getattr(w,'exit_button',None),'Visible restore-and-exit button is missing')
            w.exit_button.click();clock=QElapsedTimer();clock.start()
            while w.busy and clock.elapsed()<3000:QTest.qWait(10)
            self.assertTrue(c.restored);self.assertFalse(c.active);self.assertFalse(w.tray.isVisible())
            w.dispose()

    def test_failed_restore_and_exit_keeps_window_open(self):
        class Controller:
            active=True
            def restore(self):raise RuntimeError('offline')
        with tempfile.TemporaryDirectory() as tmp:
            w=MainWindow(Controller(),Preferences(Path(tmp)/'prefs.json'),autopoll=False)
            self.assertIsNotNone(getattr(w,'exit_button',None),'Visible restore-and-exit button is missing')
            w.show();w.exit_button.click();clock=QElapsedTimer();clock.start()
            while w.busy and clock.elapsed()<3000:QTest.qWait(10)
            self.assertTrue(w.isVisible());self.assertTrue(w.controller.active)
            self.assertFalse(w.quitting);self.assertIn('操作未完成',w.message.text())
            w.hide();w.dispose()

if __name__=='__main__':unittest.main()
