import os, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from preferences import Preferences
from ui import MainWindow
from updates import Result, WEB, AUTHOR


class AboutTest(unittest.TestCase):
    def test_manual_check_and_result_states(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            window=MainWindow(Mock(active=False,recovering=False),Preferences(Path(d)/'settings.json'),False)
            self.addCleanup(window.dispose)
            with patch('about.Checker.check',return_value=Result('new','2.0.1','f'*64)) as check:
                window.github.click()
                dialog=window.about
                self.assertTrue(dialog.isVisible())
                self.assertIn(AUTHOR,dialog.byline.text())
                check.assert_not_called()
                dialog.check.click()
                dialog.check_now()
                for _ in range(60):
                    if dialog.check.isEnabled():break
                    QTest.qWait(10)
                check.assert_called_once()
                self.assertTrue(dialog.download.isVisible())
                self.assertEqual(dialog.download.toolTip(),WEB+'/releases/tag/v2.0.1')
                self.assertEqual(dialog.hash.text(),'f'*64)
                with patch('about.QDesktopServices.openUrl',return_value=True) as opened:
                    dialog.download.click()
                    self.assertEqual(opened.call_args.args[0].toString(),dialog.download.toolTip())
                for status in ('current','ahead','limited','offline','invalid','missing'):
                    dialog.show_result(Result(status,'1.0.0'))
                    self.assertFalse(dialog.download.isVisible())
                    self.assertTrue(dialog.check.isEnabled())
                window.controller.start.assert_not_called()
                dialog.reject()
