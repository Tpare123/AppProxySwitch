import os
import sys
import time
import subprocess
from pathlib import Path
import psutil
import storage
import win32event
import win32api
from clash_api import ClashAPI
from controller import Controller

MUTEX='Local\\CodexAppProxySwitch.Main.v1'

def paths():
    source=Path(os.environ['APPDATA'])/'io.github.clash-verge-rev.clash-verge-rev'/'clash-verge.yaml'
    state=storage.current()
    from safety import candidates,discover
    import json
    override=state/'source.json'
    journal=storage.anchor()/'recovery.json'
    if journal.exists():
        recorded=json.loads(journal.read_text(encoding='utf8')).get('source')
        if recorded:return Path(recorded),state
    if override.exists():
        source=Path(json.loads(override.read_text(encoding='utf8'))['path'])
    else:
        try:source=discover(candidates())
        except RuntimeError:source=state/'请选择当前配置'/'clash-verge.yaml'
    return source,state

class RecoveryGuard:
    """Monitor only our own child. No service or persistent startup entry."""
    def __init__(self,cmd,controller):
        self.cmd=cmd
        self.controller=controller
        self.child=None
        self.started=None

    def ensure(self):
        if self.child is not None and self.child.poll() is None:return True
        now=time.monotonic()
        if self.started is not None:
            if now-self.started<3:return False
            self.controller.log_status('guardian-restart')
        self.started=now
        try:
            self.child=subprocess.Popen(self.cmd,creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.controller.log_status('guardian-unavailable')
            return False
        return True

def guardian(pid,created,source_override=None,state_override=None,pipe_name=None):
    while True:
        try:
            if psutil.Process(pid).create_time()!=created:break
        except psutil.NoSuchProcess:break
        time.sleep(1)
    handle=win32event.CreateMutex(None,False,MUTEX)
    if win32event.WaitForSingleObject(handle,3000) not in (0,128):return
    try:
        root=Path(state_override) if state_override else storage.anchor()
        if not (root/'recovery.json').is_file():return
        try:state=root if state_override else storage.current()
        except (OSError,ValueError):state=root
        import json
        source=Path(source_override or json.loads((root/'recovery.json').read_text(encoding='utf8')).get('source') or paths()[0])
        c=Controller(source,state,ClashAPI(pipe_name),recovery_only=True,journal_dir=root)
        c.log_status('guardian-recovery')
        while c.active:
            try:c.restore()
            except Exception:time.sleep(5)
    finally:
        win32event.ReleaseMutex(handle);handle.Close()

def main():
    if len(sys.argv)>1 and sys.argv[1]=='--guardian':
        guardian(int(sys.argv[2]),float(sys.argv[3]));return
    import ctypes
    from updates import APP_ID, VERSION
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    from PySide6.QtWidgets import QApplication,QMessageBox
    from preferences import Preferences
    from ui import MainWindow
    app=QApplication(sys.argv);app.setApplicationVersion(VERSION);app.setQuitOnLastWindowClosed(False)
    handle=win32event.CreateMutex(None,False,MUTEX)
    if win32event.WaitForSingleObject(handle,0) not in (0,128):
        QMessageBox.information(None,'应用代理开关','程序已在运行或正在恢复，请从系统托盘打开。');return
    try:source,state=paths()
    except (ValueError,OSError) as exc:
        QMessageBox.critical(None,'设置读取失败',f'请检查数据目录和恢复记录。当前网络未修改。\n{exc}');return
    smoke=len(sys.argv)>2 and sys.argv[1]=='--smoke-test'
    if smoke and (storage.anchor()/'recovery.json').exists():
        raise RuntimeError('Smoke test requires no active takeover')
    cmd=[sys.executable]
    if not getattr(sys,'frozen',False):cmd.append(str(Path(__file__).resolve()))
    cmd+=['--guardian',str(os.getpid()),str(psutil.Process().create_time())]
    # Recovery must still run if unrelated panel preferences fail to load.
    guard=RecoveryGuard(cmd,Controller(source,state,None,recovery_only=True,journal_dir=storage.anchor()))
    guard.ensure()
    try:
        prefs=Preferences(state/'preferences.json')
    except Exception:
        QMessageBox.critical(None,'无法读取设置','偏好设置文件无法读取，请保留备份后检查：'+str(state));return
    try:
        controller=Controller(source,state,ClashAPI(),journal_dir=storage.anchor())
        window=MainWindow(controller,prefs,guard_check=guard.ensure)
    except Exception:
        QMessageBox.critical(None,'启动失败','请检查本地设置和恢复记录：'+str(state));return
    window.show()
    if smoke:
        from PySide6.QtCore import QTimer
        from controller import save_json
        import hashlib
        before=hashlib.sha256(source.read_bytes()).hexdigest()
        def finish_smoke():
            target=Path(sys.argv[2]);target.parent.mkdir(parents=True,exist_ok=True)
            window.grab().save(str(target.with_suffix('.png')))
            visible=len([r for r in window.rows if not r['background']])
            window.github.click()
            app.processEvents()
            about_ok=window.about.isVisible() and window.about.check.isEnabled() and not window.github.icon().isNull()
            window.about.reject()
            window.close();hidden=not window.isVisible()
            save_json(target,{'about_ok':about_ok,'preview_only':not window.controller.active,'clash_readable':window.online,'visible_apps':visible,'codex_detected':any(r['name']=='Codex' for r in window.rows),'edge_detected':any(r['name']=='Microsoft Edge' for r in window.rows),'close_hides_window':hidden,'source_unchanged':hashlib.sha256(source.read_bytes()).hexdigest()==before})
            window.dispose();app.quit()
        QTimer.singleShot(12000,finish_smoke)
    app.exec()
    win32event.ReleaseMutex(handle);handle.Close()

if __name__=='__main__':main()
