import os,unittest,tempfile
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from unittest.mock import patch,Mock
from PySide6.QtWidgets import QApplication,QMessageBox,QInputDialog,QPushButton
from apps import app_key
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt,QModelIndex,QPoint
from preferences import Preferences
from ui import MainWindow
from presets import PresetManager, Presets, new_preset, record

class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Preferences(Path(self.tmp.name)/'preferences.json')
        self.c=Mock(active=False,recovering=False)
        self.w=MainWindow(self.c,self.p,False);self.addCleanup(self.w.dispose)
        self.w.rows=[dict(key=k,name=k,paths=[k+'.exe'],exe=k+'.exe',background=k=='D',pids=[1]) for k in 'ABCD']
        self.w.render()
    def test_list_scope(self):
        self.w.all_on.click();self.assertEqual(set(self.p.selected()),set('ABC'))
        self.w.search.setText('B');self.w.all_off.click()
        self.assertEqual(set(Preferences(self.p.path).selected()),set('AC'))
        self.c.apply.assert_not_called()
    def test_exact_selection_with_closed_app_and_no_alias(self):
        self.w.all_on.click();snap=self.p.selected()
        self.w.rows=self.w.rows[1:];self.w.render();self.w.all_off.click()
        self.w.apply_preset(dict(name='first',apps=snap))
        self.assertEqual(set(self.p.selected()),set('ABC'))
        self.w.apply_preset(dict(name='second',apps={'B':snap['B']}))
        self.assertEqual(set(self.p.selected()),{'B'})
        self.assertEqual(self.p.proxy_paths(self.w.rows),['B.exe'])
    def test_apply_once_and_rollback(self):
        self.c.active=True;self.c.disconnect.return_value=2
        self.w.all_on.click();self.wait()
        self.c.apply.assert_called_once();self.c.disconnect.assert_called_once()
        self.c.apply.side_effect=[RuntimeError('fail'),None]
        self.w.all_off.click();self.wait()
        self.assertEqual(set(Preferences(self.p.path).selected()),set('ABC'))
    def wait(self):
        for i in range(300):
            if not self.w.busy:return
            QTest.qWait(10)
        self.fail('timeout')
    def test_manage(self):
        w=self.w;w.all_on.click();m=PresetManager(w)
        m.create();m.name.setText('工作');m.apps.item(0).setCheckState(Qt.Unchecked)
        m.create();m.name.setText('游戏')
        self.assertTrue(m.order.model().moveRow(QModelIndex(),1,QModelIndex(),0))
        m.save()
        data=Presets(self.p.path.parent/'presets.json').items
        self.assertEqual([x['name'] for x in data],['游戏','工作'])
        self.assertEqual(set(data[1]['apps']),{'B','C'})
        self.assertEqual(set(self.p.selected()),set('ABC'))
        m=PresetManager(w)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):m.remove()
        m.save();self.assertEqual([x['name'] for x in w.presets.items],['工作'])
    def test_delete_commits_only_saved_id_even_if_cancelled(self):
        self.save_presets('A','B','C')
        first,second,third=self.w.presets.items
        self.p.set(self.w.rows[1],True)
        self.c.active=True
        self.w.rebuild_tabs()
        self.tray_items()
        m=PresetManager(self.w)
        m.name.setText('')
        m.capture()
        m.shift(1)
        m.create()
        m.order.setCurrentRow(0)
        self.assertEqual(m.current()['id'],second['id'])
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            m.findChild(QPushButton,'danger').click()
        self.assertEqual(Presets(self.w.presets.path).items,[first,third])
        self.assertEqual(self.w.tabs.count(),3)
        self.assertEqual(self.w.tabs.currentIndex(),0)
        self.assertEqual([a.text() for a in self.w.tray_items],['P&&0','P&&2'])
        self.assertEqual(len(m.drafts),3)
        self.assertEqual(m.drafts[first['id']]['name'],'')
        m.reject()
        self.assertEqual(Presets(self.w.presets.path).items,[first,third])
        self.assertEqual(set(self.p.selected()),{'B'})
        self.c.apply.assert_not_called()
        self.c.disconnect.assert_not_called()

    def test_delete_decline_or_write_error_preserves_list(self):
        self.save_presets('A')
        m=PresetManager(self.w)
        original=m.current()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.No):
            m.remove()
        self.assertEqual(m.current(),original)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes),patch.object(QMessageBox,'warning') as warn,patch('presets.save_json',side_effect=OSError('full')):
            m.remove()
            warn.assert_called_once()
        self.assertEqual(m.current(),original)
        self.assertEqual(self.w.presets.items,[original])
        self.assertEqual(Presets(self.w.presets.path).items,[original])
        self.assertEqual(self.w.tabs.count(),2)

    def test_delete_draft_and_last_saved_preset(self):
        self.save_presets('A')
        m=PresetManager(self.w)
        m.create()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            with patch('presets.save_json') as write:
                m.remove()
                write.assert_not_called()
            m.remove()
        self.assertTrue(self.w.presets.path.exists())
        self.assertEqual(Presets(self.w.presets.path).items,[])
        self.assertFalse(m.editor.isEnabled())
        self.assertEqual(self.w.tabs.count(),1)
        self.assertFalse(self.tray_items())
        m.create()
        m.name.setText('After')
        m.save()
        self.assertEqual([p['name'] for p in Presets(self.w.presets.path).items],['After'])

    def test_overwrite_follows_original_even_if_other_preset_matches(self):
        self.save_presets('A','AB')
        w=self.w
        self.assertFalse(w.overwrite_button.isEnabled())
        w.tabs.setCurrentIndex(1)
        self.app.processEvents()
        w.toggle(w.rows[1],True)
        w.sync_tabs()
        self.assertIn('已修改',w.tabs.tabText(0))
        self.assertEqual(w.tabs.currentIndex(),0)
        original,other=w.presets.items
        w.presets.commit([other,dict(original,name='Target')])
        w.rebuild_tabs()
        self.assertIn('Target',w.overwrite_button.toolTip())
        with patch.object(QInputDialog,'getText') as ask,patch.object(QMessageBox,'question',return_value=QMessageBox.Yes) as confirm:
            w.overwrite_button.click()
        ask.assert_not_called()
        self.assertIn('Target',confirm.call_args.args[2])
        items=Presets(w.presets.path).items
        self.assertEqual(items,[other,dict(original,name='Target',apps=self.p.selected())])
        self.assertEqual(w.tabs.currentIndex(),2)
        self.assertEqual([a.isChecked() for a in self.tray_items()],[False,True])
        self.c.apply.assert_not_called()
        self.c.disconnect.assert_not_called()

    def test_overwrite_from_tray_decline_failure_and_deleted_target(self):
        self.save_presets('A','A')
        w=self.w
        self.tray_items()[1].trigger()
        w.all_off.click()
        original=w.presets.items
        with patch.object(QMessageBox,'question',return_value=QMessageBox.No) as confirm:
            w.overwrite_button.click()
            self.assertIn(original[1]['name'],confirm.call_args.args[2])
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes),patch('presets.save_json',side_effect=OSError()),patch.object(QMessageBox,'warning') as warning:
            w.overwrite_button.click()
            warning.assert_called_once()
        self.assertEqual(Presets(w.presets.path).items,original)
        w.presets.commit(original[:1])
        w.rebuild_tabs()
        self.assertFalse(w.overwrite_button.isEnabled())

    def test_overwrite_real_confirmation_defaults_to_no(self):
        from PySide6.QtCore import QTimer
        self.save_presets('A')
        w=self.w
        self.tray_items()[0].trigger()
        w.toggle(w.rows[0],False)
        w.toggle(w.rows[1],True)
        saved=w.presets.path.read_bytes()
        seen=[]
        def dismiss():
            box=self.app.activeModalWidget()
            seen.append((box.text(),box.standardButton(box.defaultButton())))
            box.reject()
        QTimer.singleShot(0,dismiss)
        w.overwrite_button.click()
        self.assertEqual(len(seen),1)
        self.assertEqual(seen[0][1],QMessageBox.No)
        for text in ('P&0','新增  B','移除  A'):self.assertIn(text,seen[0][0])
        self.assertEqual(saved,w.presets.path.read_bytes())

    def test_overwrite_after_failed_live_switch_keeps_last_success(self):
        self.save_presets('A','B')
        w=self.w
        self.tray_items()[0].trigger()
        self.c.active=True
        self.c.apply.side_effect=[RuntimeError('fail'),None]
        w.tabs.setCurrentIndex(2)
        self.app.processEvents();self.wait()
        self.assertIn(w.presets.items[0]['name'],w.overwrite_button.toolTip())
        self.c.apply.side_effect=None
        w.all_off.click()
        self.assertFalse(w.overwrite_button.isEnabled())
        self.wait()
        self.c.reset_mock()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            w.overwrite_button.click()
        self.assertEqual(Presets(w.presets.path).items[0]['apps'],{})
        self.c.apply.assert_not_called()
        self.c.disconnect.assert_not_called()

    def test_no_partial_writes(self):
        with patch('preferences.save_json',side_effect=OSError('full')):self.w.all_on.click()
        self.assertFalse(self.p.selected())

    def installation_rows(self):
        paths=[r'D:\Tools\AppProxySwitch.exe',r'D:\Example Player\example-player.exe',
               r'C:\Demo\Example Player\example-player.exe']
        return [dict(key=app_key(path),name=Path(path).stem,paths=[path],exe=path,
                     background=False,pids=[n]) for n,path in enumerate(paths)]

    def test_same_names_show_locations_and_label_click_persists(self):
        own,d,c=self.installation_rows()
        w=self.w
        w.rows=[own]
        w.presets.commit([new_preset('Demo',{r['key']:record(r) for r in (c,d)})])
        m=PresetManager(w);m.show();self.app.processEvents()
        items={m.apps.item(i).data(Qt.UserRole):m.apps.item(i) for i in range(m.apps.count())}
        for row in (c,d):
            self.assertIn(str(Path(row['exe']).parent),items[row['key']].text())
        for row in (own,c):
            rect=m.apps.visualItemRect(items[row['key']])
            QTest.mouseClick(m.apps.viewport(),Qt.LeftButton,pos=rect.center())
        m.save()
        saved=Presets(w.presets.path).items[0]
        self.assertEqual(set(saved['apps']),{own['key'],d['key']})
        w.rebuild_tabs();self.tray_items()[0].trigger()
        w.rows=[own,d,c];w.render()
        for r,expected in [(own,True),(d,True),(c,False)]:
            self.assertEqual(w.findChild(QPushButton,'switch:'+r['key']).isChecked(),expected)
        self.assertEqual(set(Preferences(self.p.path).proxy_paths(w.rows)),{own['exe'],d['exe']})

    def test_update_existing_preset_only_with_confirmation(self):
        own,d,c=self.installation_rows()
        w=self.w;w.rows=[own,d,c]
        before=new_preset('Demo',{c['key']:record(c)})
        w.presets.commit([before,new_preset('other',{})])
        w.rebuild_tabs()
        for r in (own,d):self.p.set(r,True)
        w.render()
        with patch.object(QInputDialog,'getText',return_value=('Demo',True)),patch.object(QMessageBox,'warning'),patch.object(QMessageBox,'question',side_effect=[QMessageBox.No,QMessageBox.Yes]):
            w.save_current()
            self.assertEqual(w.presets.items[0],before)
            w.save_current()
        self.app.processEvents()
        items=Presets(w.presets.path).items
        self.assertEqual([p['name'] for p in items],['Demo','other'])
        self.assertEqual(items[0]['id'],before['id'])
        self.assertEqual(set(items[0]['apps']),{own['key'],d['key']})
        self.assertEqual(w.tabs.currentIndex(),1)
        self.c.apply.assert_not_called()

    def test_equivalent_install_paths_collapse_without_merging_other_drives(self):
        own,d,c=self.installation_rows()
        apps={r['key']:record(r) for r in (own,d,c)}
        apps[own['exe'].replace('\\','/')]=record(own)
        apps[d['exe']]=record(d)
        from controller import save_json
        save_json(self.w.presets.path,[new_preset('Demo',apps)])
        save_json(self.p.path,{k:dict(r,enabled=True) for k,r in apps.items()})
        expected={own['key'],d['key'],c['key']}
        self.assertEqual(set(Presets(self.w.presets.path).items[0]['apps']),expected)
        self.assertEqual(set(Preferences(self.p.path).selected()),expected)

    def test_live_self_and_player_after_restart_and_tray_switch(self):
        own,d,c=self.installation_rows()
        w=self.w;w.rows=[own,d,c];w.render()
        w.presets.commit([new_preset('Demo',{r['key']:record(r) for r in (own,d)}),new_preset('off',{})])
        w.rebuild_tabs()
        self.c.active=True
        w.tabs.setCurrentIndex(1);self.app.processEvents();self.wait()
        self.c.apply.assert_called_once_with(sorted([own['exe'],d['exe']]))
        self.tray_items()[1].trigger();self.wait()
        self.assertFalse(self.p.selected())
        self.tray_items()[0].trigger();self.wait()
        self.assertEqual(set(Preferences(self.p.path).selected()),{own['key'],d['key']})
        self.assertEqual(self.c.apply.call_args.args[0],sorted([own['exe'],d['exe']]))

    def test_moved_packaged_app_uses_current_executable_only_for_itself(self):
        own,d,c=self.installation_rows()
        from controller import save_json
        import sys
        old={r['key']:record(r) for r in (own,d)}
        save_json(self.w.presets.path,[new_preset('Demo',old)])
        save_json(self.p.path,{k:dict(v,enabled=True) for k,v in old.items()})
        target=str(Path(self.tmp.name)/'AppProxySwitch.exe')
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable',target):
            selected=Presets(self.w.presets.path).items[0]['apps']
            self.assertEqual(set(selected),{app_key(target),d['key']})
            self.assertEqual(selected[app_key(target)]['paths'],[target])
            self.assertEqual(set(Preferences(self.p.path).proxy_paths([c])),{target,d['exe']})

    def test_check_indicator_and_keyboard_toggle_exactly_once(self):
        w=self.w
        self.save_presets('A')
        m=PresetManager(w);m.show();self.app.processEvents()
        item=m.apps.item(0)
        rect=m.apps.visualItemRect(item)
        QTest.mouseClick(m.apps.viewport(),Qt.LeftButton,pos=QPoint(12,rect.center().y()))
        self.assertFalse(m.current()['apps'])
        m.apps.setCurrentItem(item)
        QTest.keyClick(m.apps,Qt.Key_Space)
        self.assertEqual(set(m.current()['apps']),{'A'})
        m.reject()

    def tray_items(self):
        menu=self.w.tray.contextMenu()
        menu.aboutToShow.emit()
        return [a for a in menu.actions() if a.isCheckable()]

    def save_presets(self,*keys):
        rows={r['key']:record(r) for r in self.w.rows}
        self.w.presets.commit([new_preset('P&'+str(i),{k:rows[k] for k in group})
                               for i,group in enumerate(keys)])
        self.w.rebuild_tabs()

    def test_tray_preview_and_order(self):
        self.save_presets('A','BD')
        items=self.tray_items()
        self.assertEqual([a.text() for a in items],['P&&0','P&&1'])
        self.assertFalse(any(a.isChecked() for a in items))
        items[1].trigger()
        self.assertEqual(set(Preferences(self.p.path).selected()),set('BD'))
        self.assertFalse(self.w.isVisible())
        self.c.apply.assert_not_called()
        self.c.start.assert_not_called()
        self.assertEqual(self.w.tabs.currentIndex(),2)
        old=self.w.presets.items
        self.w.presets.commit([dict(old[1],name='新版'),old[0]])
        self.w.rebuild_tabs()
        self.assertEqual([(a.text(),a.isChecked()) for a in self.tray_items()],[('新版',True),('P&&0',False)])
        self.save_presets()
        self.assertFalse(self.tray_items())
        self.assertTrue(any('暂无预设' in a.text() and not a.isEnabled() for a in self.w.tray.contextMenu().actions()))

    def test_tray_apply_and_rollback(self):
        self.save_presets('A','B')
        self.c.active=True
        self.tray_items()[0].trigger()
        self.wait()
        self.c.apply.assert_called_once_with(['A.exe'])
        self.c.disconnect.assert_called_once_with(['A.exe'])
        self.c.apply.side_effect=[RuntimeError('fail'),None]
        self.tray_items()[1].trigger()
        self.wait()
        self.assertEqual(self.c.apply.call_args.args,(['A.exe'],))
        self.assertEqual([a.isChecked() for a in self.tray_items()],[True,False])
        self.assertFalse(self.w.isVisible())

    def test_tray_protects_codex(self):
        self.w.rows[0]['name']='Codex'
        self.save_presets('A','B')
        self.tray_items()[0].trigger()
        self.c.active=True
        with patch('apps.visible_windows',return_value={1:'Codex'},create=True),patch.object(QMessageBox,'question',return_value=QMessageBox.No) as q:
            self.tray_items()[1].trigger()
        self.assertEqual(q.call_args.args[-1],QMessageBox.No)
        self.c.apply.assert_not_called()
        self.assertTrue(self.tray_items()[0].isChecked())
        self.assertFalse(self.w.isVisible())

    def test_tray_busy_and_recovery(self):
        self.save_presets('A')
        previous=self.tray_items()[0]
        self.w.busy=True
        previous.trigger()
        self.assertFalse(self.p.selected())
        self.assertFalse(self.tray_items()[0].isEnabled())
        self.w.busy=False
        self.c.recovering=True
        self.assertFalse(self.tray_items()[0].isEnabled())

    def test_tray_same_combination(self):
        self.save_presets('AB','AB')
        self.tray_items()[1].trigger()
        self.assertEqual([a.isChecked() for a in self.tray_items()],[False,True])
        self.tray_items()[0].trigger()
        self.assertEqual([a.isChecked() for a in self.tray_items()],[True,False])

    def test_tray_popup_click(self):
        self.save_presets('A','C')
        menu=self.w.tray.contextMenu()
        menu.popup(QPoint(10,10))
        self.app.processEvents()
        action=[a for a in menu.actions() if a.isCheckable()][1]
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(action).center())
        self.app.processEvents()
        self.assertFalse(menu.isVisible())
        self.assertFalse(self.w.isVisible())
        self.assertEqual(set(self.p.selected()),{'C'})
        self.assertEqual(self.w.tabs.currentIndex(),2)

    def test_tray_save_failure(self):
        self.save_presets('A')
        with patch('preferences.save_json',side_effect=OSError('full')),patch.object(self.w.tray,'showMessage') as notice:
            self.tray_items()[0].trigger()
        self.assertIn('失败',notice.call_args.args[0])
        self.assertFalse(self.tray_items()[0].isChecked())
        self.assertFalse(self.p.selected())
    def test_codex_warning(self):
        w=self.w;w.rows[0]['name']='Codex';w.all_on.click();self.c.active=True
        with patch('apps.visible_windows',return_value={1:'Codex'},create=True),patch.object(QMessageBox,'question',return_value=QMessageBox.No) as q:w.all_off.click()
        q.assert_called_once();self.c.apply.assert_not_called();self.assertTrue(self.p.enabled('A'))

    def test_background_only_or_closed_codex_never_prompts(self):
        for background in (True,False):
            self.w.rows[0].update(name='Codex',background=background)
            with patch('apps.visible_windows',return_value={},create=True),patch.object(QMessageBox,'question',return_value=QMessageBox.No) as q,patch.object(self.w,'run') as run:
                self.w.start()
                q.assert_not_called()
                self.assertEqual(run.call_args.args[0],'start')

    def test_visible_unselected_codex_safely_cancels_start(self):
        self.w.rows[0].update(name='Codex',background=False)
        with patch('apps.visible_windows',return_value={1:'Codex'},create=True),patch.object(QMessageBox,'question',return_value=QMessageBox.No) as q,patch.object(self.w,'run') as run:
            self.w.start()
            self.assertEqual(q.call_args.args[-1],QMessageBox.No)
            run.assert_not_called()

    def test_saved_codex_when_absent_does_not_block_tray(self):
        w=self.w
        w.rows[0]['name']='Codex'
        self.save_presets('A','B')
        self.tray_items()[0].trigger()
        self.c.active=True
        w.rows=w.rows[1:]
        with patch.object(QMessageBox,'question',return_value=QMessageBox.No) as q:
            self.tray_items()[1].trigger()
            self.wait()
            q.assert_not_called()
        self.assertEqual(set(self.p.selected()),{'B'})
