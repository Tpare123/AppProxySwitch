from presets import Presets,PresetManager,new_preset,record
from PySide6.QtWidgets import QInputDialog,QTabBar,QDialog,QListWidget,QListWidgetItem
import sys
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QTimer, QObject, Signal, QFileInfo, QSize, QRectF
from PySide6.QtGui import QIcon,QPixmap,QPainter,QColor,QFont,QAction,QPen,QPainterPath
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,QCheckBox,QScrollArea,QFrame,QSystemTrayIcon,QMenu,QFileIconProvider,QComboBox)
from apps import enumerate_apps,app_labels,installation_dirs,codex_window_open
from safety import preflight,Health,connectivity
from PySide6.QtWidgets import QFileDialog,QMessageBox,QSizePolicy
from pathlib import Path
from probe import delay_for
from core import connection_matches
from clash_api import ClashAPI
from probe import probe_app,presentation
import app_check
from about import About, github_icon
from updates import VERSION

STYLE='''
QMainWindow, QWidget#root {background:#f3f6fa;color:#233348;font-family:"Microsoft YaHei UI";font-size:13px;}
QLabel {color:#233348;background:transparent;}
QLabel#title {font-size:27px;font-weight:700;}
QLabel#sub, QLabel#detail {color:#64748b;font-size:12px;}
QFrame#banner {background:#e6eef9;border:1px solid #ccdaed;border-radius:10px;}
QLabel#status {font-size:17px;font-weight:600;color:#204d86;}
QPushButton {background:white;border:1px solid #cbd5e1;border-radius:7px;padding:9px 17px;color:#28405a;}
QPushButton:hover {border-color:#2563b8;background:#edf4fe;}
QPushButton:focus {border:2px solid #2563b8;}
QPushButton:disabled {color:#94a3b8;background:#e8edf3;}
QPushButton#start {background:#2464ac;color:white;border:0;font-weight:600;}
QPushButton#start:disabled {background:#a7bdd5;}
QPushButton#restore {color:#8a4427;border-color:#d5b4a4;}
QPushButton[role="switch"] {min-width:85px;border-radius:15px;padding:6px 10px;background:#e8edf3;border:0;color:#536174;}
QPushButton[role="switch"]:checked {background:#2464ac;color:white;}
QLineEdit {color:#233348;background:white;border:1px solid #cbd5e1;border-radius:7px;padding:9px;}
QComboBox {color:#233348;background:white;border:1px solid #cbd5e1;border-radius:6px;padding:6px 12px;min-width:180px;}
QScrollArea {background:white;border:1px solid #dbe3ed;border-radius:8px;}
QWidget#list {background:white;}
QFrame#row {background:white;border-bottom:1px solid #eef1f5;}
QCheckBox {color:#465b74;spacing:7px;}
'''

def app_icon():
    icon=QIcon()
    for size in (16,20,24,32,40,48,64,128,256):
        pix=QPixmap(size,size);pix.fill(Qt.GlobalColor.transparent)
        p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(size/64,size/64)
        p.setBrush(QColor('#25284c'));p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(2,2,60,60,15,15)
        # One application, two distinct routes: proxy above, direct below.
        p.setBrush(Qt.BrushStyle.NoBrush)
        pen=QPen(QColor('#f4b35b'),5);pen.setCapStyle(Qt.PenCapStyle.RoundCap);pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin);p.setPen(pen)
        lower=QPainterPath();lower.moveTo(23,32);lower.cubicTo(36,32,30,46,42,46);lower.lineTo(49,46);p.drawPath(lower)
        pen.setColor(QColor('#50e3c2'));p.setPen(pen)
        upper=QPainterPath();upper.moveTo(23,32);upper.cubicTo(36,32,30,18,42,18);upper.lineTo(51,18);p.drawPath(upper)
        arrow=QPainterPath();arrow.moveTo(46,13);arrow.lineTo(51,18);arrow.lineTo(46,23);p.drawPath(arrow)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#f4b35b'));p.drawEllipse(45,42,8,8)
        p.setBrush(QColor('#ffffff'));p.drawRoundedRect(10,26,13,13,4,4)
        p.setBrush(QColor('#25284c'));p.drawRoundedRect(14,30,5,5,1.5,1.5)
        p.end();icon.addPixmap(pix)
    return icon

class Bridge(QObject):done=Signal(str,object,object)

def speed_icon():
    icon=QIcon()
    for size in (24,48,72):
        pix=QPixmap(size,size);pix.fill(Qt.GlobalColor.transparent)
        p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(size/24,size/24)
        pen=QPen(QColor('#64748b'),2.3);pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen)
        p.drawArc(QRectF(3,5,18,18),30*16,120*16)
        p.drawLine(5,12,7,13);p.drawLine(9,7,10,10);p.drawLine(18,12,20,11)
        p.setBrush(QColor('#64748b'));p.setPen(Qt.PenStyle.NoPen)
        needle=QPainterPath();needle.moveTo(17,5);needle.lineTo(13,18);needle.cubicTo(12,21,8,19,10,16);needle.closeSubpath();p.drawPath(needle)
        p.end();icon.addPixmap(pix)
    return icon

class Toggle(QPushButton):
    def __init__(self,parent=None):
        super().__init__(parent);self.setCheckable(True);self.setFixedSize(104,34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,event):
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():painter.setOpacity(.45)
        checked=self.isChecked()
        painter.setPen(QColor('#2464ac' if checked else '#64748b'))
        painter.drawText(0,0,42,34,Qt.AlignmentFlag.AlignVCenter,'代理' if checked else '直连')
        painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor('#2464ac' if checked else '#cbd5e1'))
        painter.drawRoundedRect(48,5,52,24,12,12)
        painter.setBrush(QColor('white'));painter.drawEllipse(77 if checked else 51,8,18,18)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush);painter.setPen(QColor('#2464ac'));painter.drawRoundedRect(1,1,102,32,7,7)
        painter.end()

class AppPicker(QDialog):
    def __init__(self,parent,rows):
        super().__init__(parent)
        self.setWindowTitle('应用诊断')
        self.resize(560,min(530,self.screen().availableGeometry().height()-60))
        self.setMinimumSize(380,310)
        self.setStyleSheet("""
            QDialog {background:#f3f6fa;}
            QListWidget {background:white; color:#233348; border:1px solid #dbe3ed;
                         border-radius:8px; padding:4px; outline:none;}
            QListWidget::item {padding:7px 6px; border-radius:5px;}
            QListWidget::item:hover {background:#f0f5fc;}
            QListWidget::item:selected {background:#deecff; color:#174f95;}
        """)
        box=QVBoxLayout(self);box.setContentsMargins(20,18,20,18);box.setSpacing(10)
        title=QLabel('选择要诊断的应用');title.setObjectName('status');box.addWidget(title)
        hint=QLabel('诊断只读取当前连接，无需接管。')
        hint.setObjectName('detail');box.addWidget(hint)
        self.search=QLineEdit()
        self.search.setPlaceholderText('搜索应用名称、程序路径或进程号 (PID)')
        self.search.setClearButtonEnabled(True)
        self.background=QCheckBox('显示后台进程')
        controls=QHBoxLayout()
        controls.addWidget(self.search,1);controls.addWidget(self.background);box.addLayout(controls)
        self.apps=QListWidget();self.apps.setIconSize(QSize(22,22))
        self.apps.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.apps.setTextElideMode(Qt.ElideMiddle)
        self.apps.setAccessibleName('运行中的应用')
        box.addWidget(self.apps,1)
        self.detail=QLabel();self.detail.setObjectName('detail');self.detail.setTextFormat(Qt.PlainText)
        self.detail.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);box.addWidget(self.detail)
        buttons=QHBoxLayout();self.count=QLabel();self.count.setObjectName('detail')
        buttons.addWidget(self.count,1)
        cancel=QPushButton('取消');cancel.clicked.connect(self.reject);buttons.addWidget(cancel)
        self.start=QPushButton('开始诊断');self.start.setObjectName('start')
        self.start.setDefault(True);self.start.clicked.connect(self.accept);buttons.addWidget(self.start)
        box.addLayout(buttons)
        self.rows={};self.terms={};self.match_count=0
        self.apps.currentItemChanged.connect(self.show_selection)
        self.apps.itemDoubleClicked.connect(lambda item:self.accept() if self.selected() else None)
        self.search.textChanged.connect(self.filter_apps)
        self.background.toggled.connect(lambda show:self.filter_apps(auto_select=show))
        self.refresh(rows)
        self.search.setFocus()

    def selected(self):
        item=self.apps.currentItem()
        if item is not None and not item.isHidden():return self.rows[item.data(Qt.UserRole)]

    def refresh(self,rows):
        old=self.selected()
        previous=bool(self.rows)
        scroll=self.apps.verticalScrollBar().value()
        self.apps.clear()
        self.rows={r['key']:r for r in rows}
        labels=app_labels(self.rows)
        self.terms={}
        parent=self.parent()
        for key,r in self.rows.items():
            pids=', '.join(map(str,r['pids']))
            self.terms[key]=' '.join([r['name'],*r['paths'],pids]).casefold()
            item=QListWidgetItem(labels[key]+('  ·  后台' if r['background'] else ''))
            item.setData(Qt.UserRole,key)
            item.setToolTip(r['exe']+'\nPID '+pids)
            if parent is not None:
                item.setIcon(parent.program_icon(r['exe']))
            self.apps.addItem(item)
            if old and old['key']==key:self.apps.setCurrentItem(item)
        self.filter_apps(auto_select=not previous)
        self.apps.verticalScrollBar().setValue(scroll)

    def filter_apps(self,*,auto_select=True):
        query=self.search.text().strip().casefold()
        show_background=self.background.isChecked()
        matches=[]
        for i in range(self.apps.count()):
            item=self.apps.item(i)
            key=item.data(Qt.UserRole)
            item.setHidden((self.rows[key]['background'] and not show_background) or query not in self.terms[key])
            if not item.isHidden():matches.append(item)
        if not self.selected():self.apps.setCurrentItem(matches[0] if auto_select and matches else None)
        self.match_count=len(matches)
        self.count.setText(f'{self.match_count} 个应用')
        self.show_selection()

    def show_selection(self):
        row=self.selected()
        self.start.setEnabled(bool(row))
        if row:
            text=f"{len(row['pids'])} 个进程  ·  {row['exe']}"
            self.detail.setToolTip(text)
            text=self.detail.fontMetrics().elidedText(text,Qt.ElideMiddle,max(300,self.width()-44))
        else:
            text='没有匹配的应用，请更换关键词。' if self.rows else '正在等待运行中的应用…'
            if self.rows and not self.background.isChecked():text='未找到应用，试试清空搜索或显示后台进程。'
            if self.rows and self.match_count:text='请选择要诊断的应用。'
            self.detail.setToolTip('')
        self.detail.setText(text)

class MainWindow(QMainWindow):
    applications_updated=Signal(object)
    def __init__(self,controller,prefs,autopoll=True,guard_check=None):
        super().__init__();self.controller=controller;self.prefs=prefs
        self.guard_check=guard_check
        self.guard_ok=True
        self.rows=[];self.connections=[];self.busy=False;self.polling=False;self.quitting=False;self.fault=False
        self.test_results={};self.testing=set();self.test_generation=0;self.route_snapshot=None
        self.test_executor=ThreadPoolExecutor(max_workers=2);self.test_icon=speed_icon()
        self.executor=ThreadPoolExecutor(max_workers=1);self.bridge=Bridge();self.bridge.done.connect(self.finished)
        self.icons=QFileIconProvider();self.icon_cache={};self.online=False
        self.setWindowTitle('应用代理开关 · v'+VERSION);self.setWindowIcon(app_icon())
        area=self.screen().availableGeometry()
        compact=area.height()<720 or area.width()<860
        self.resize(min(840,area.width()-24),min(775,area.height()-48));self.setMinimumSize(580,360)
        self.ready=not autopoll;self.health=Health();self.checking=False;self.epoch=0
        self.health_worker=ThreadPoolExecutor(max_workers=1)
        self.health_timer=QTimer(self);self.health_timer.setInterval(10000);self.health_timer.timeout.connect(self.watch)
        self.health_timer.start()
        self.env_text='正在检查本机环境…'
        self.setStyleSheet(STYLE)
        root=QWidget();root.setObjectName('root');self.setCentralWidget(root)
        layout=QVBoxLayout(root);layout.setContentsMargins(28,24,28,22);layout.setSpacing(11)
        if compact:layout.setContentsMargins(12,6,12,6);layout.setSpacing(4)
        heading=QHBoxLayout();title=QLabel('应用代理开关');title.setObjectName('title');heading.addWidget(title)
        version=QLabel('v'+VERSION);version.setStyleSheet('color:#2464ac;background:#e1edfc;border-radius:6px;padding:4px 9px;');heading.addWidget(version);heading.addStretch()
        self.diagnose_pending=False
        self.diagnose_button=QPushButton('应用诊断')
        self.diagnose_button.setToolTip('选择运行中的应用或后台进程，检查当前代理和直连情况。')
        self.diagnose_button.clicked.connect(self.choose_app)
        heading.addWidget(self.diagnose_button)
        self.environment=QPushButton('环境检查');self.environment.clicked.connect(self.show_environment);heading.addWidget(self.environment)
        self.about=None
        self.github=QPushButton()
        self.github.setIcon(github_icon())
        self.github.setIconSize(QSize(22,22))
        self.github.setFixedSize(36,36)
        self.github.setStyleSheet('QPushButton {padding:0;background:white;border:1px solid #cbd5e1;border-radius:8px;} QPushButton:hover,QPushButton:focus {background:#e6efff;border-color:#2464ac;}')
        self.github.setAccessibleName('GitHub 项目与检查更新')
        self.github.setToolTip('GitHub · 关于与检查更新')
        self.github.setCursor(Qt.PointingHandCursor)
        self.github.clicked.connect(self.show_about)
        heading.addWidget(self.github)
        layout.addLayout(heading)
        self.env_label=QLabel(self.env_text);self.env_label.setObjectName('sub');layout.addWidget(self.env_label)
        banner=QFrame();banner.setObjectName('banner');bl=QVBoxLayout(banner);bl.setContentsMargins(18,15,18,15)
        if compact:bl.setContentsMargins(10,5,10,5);bl.setSpacing(3)
        self.status=QLabel('尚未接管 · 当前网络不变');self.status.setObjectName('status');bl.addWidget(self.status)
        self.node=QLabel('共用 Clash 当前订阅的主代理组 · 正在读取');self.node.setObjectName('detail');self.node.setWordWrap(True);self.node.setMaximumHeight(38);self.node.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);bl.addWidget(self.node)
        group_line=QHBoxLayout();group_line.addWidget(QLabel('共用代理组'))
        self.group_picker=QComboBox();self.group_picker.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed);self.group_picker.addItem('自动识别（跟随当前订阅）','');self.group_picker.currentIndexChanged.connect(self.change_group)
        group_line.addWidget(self.group_picker,1);bl.addLayout(group_line)
        layout.addWidget(banner)
        actions=QHBoxLayout();self.start_button=QPushButton('开始接管');self.start_button.setObjectName('start');self.start_button.clicked.connect(self.start)
        self.restore_button=QPushButton('一键恢复原状');self.restore_button.setObjectName('restore');self.restore_button.clicked.connect(self.restore)
        self.exit_button=QPushButton('恢复并退出');self.exit_button.setObjectName('restoreExit');self.exit_button.setToolTip('恢复接管前的设置，核验成功后退出程序');self.exit_button.clicked.connect(self.exit_app)
        actions.addWidget(self.start_button);actions.addWidget(self.restore_button);actions.addStretch();actions.addWidget(self.exit_button);layout.addLayout(actions)
        self.presets=Presets(prefs.path.parent/'presets.json')
        self.preset_id=None
        self.pending_preset=None
        preset_line=QHBoxLayout();preset_line.setSpacing(8)
        preset_line.addWidget(QLabel('预设'))
        self.tabs=QTabBar();self.tabs.setExpanding(False);self.tabs.setUsesScrollButtons(True)
        self.tabs.setDrawBase(False);self.tabs.setElideMode(Qt.ElideRight)
        self.tabs.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.tabs.setStyleSheet('QTabBar::tab {padding:6px 12px;margin-right:4px;border-radius:6px;color:#425a74;background:#e6edf5;} QTabBar::tab:selected {background:#2464ac;color:white;} QTabBar::tab:hover:!selected {background:#d9e8fb;}')
        self.tabs.currentChanged.connect(self.pick_tab)
        preset_line.addWidget(self.tabs,1)
        self.save_button=QPushButton('保存当前');self.save_button.setToolTip('保存当前开关组合。输入已有名称可确认更新该预设。')
        self.overwrite_button=QPushButton('覆盖当前预设')
        self.manage_button=QPushButton('管理预设')
        for b,fn in ((self.save_button,self.save_current),(self.overwrite_button,self.overwrite_current),(self.manage_button,self.manage_presets)):
            b.setStyleSheet('padding:6px 12px;');b.clicked.connect(fn);preset_line.addWidget(b)
        layout.addLayout(preset_line);self.rebuild_tabs()
        controls=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('搜索应用名称或程序路径');self.search.textChanged.connect(self.render)
        self.background=QCheckBox('显示后台进程');self.background.toggled.connect(self.render)
        controls.addWidget(self.search,1);controls.addWidget(self.background);layout.addLayout(controls)
        self.summary=QLabel('正在读取运行中的应用…');self.summary.setObjectName('detail');summary_line=QHBoxLayout();summary_line.addWidget(self.summary,1)
        self.all_on=QPushButton('全部代理');self.all_off=QPushButton('全部直连')
        for b,enabled in ((self.all_on,True),(self.all_off,False)):
            b.setFixedSize(82,30)
            b.setStyleSheet('QPushButton{padding:2px 6px;} QPushButton:enabled{color:#205fa7;background:#e8f1fd;border:1px solid #c2d8f2;} QPushButton:hover:enabled{background:#daeafd;border-color:#6191c9;}' if enabled else 'padding:2px 6px;');b.setEnabled(False)
            b.setToolTip('将当前列表中的所有应用设为'+('代理' if enabled else '直连')+'，不影响筛选范围外的应用。')
            b.clicked.connect(lambda checked=False,on=enabled:self.bulk(on));summary_line.addWidget(b)
        summary_line.addSpacing(22);layout.addLayout(summary_line)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setMinimumHeight(65);layout.addWidget(self.scroll,1)
        self.message=QLabel('开关仅保存选择。点击“开始接管”后，未开启代理的应用默认直连。');self.message.setWordWrap(True);self.message.setMaximumHeight(48);self.message.setObjectName('detail');layout.addWidget(self.message)
        footer=QLabel('关闭窗口会缩到托盘；托盘“退出程序”会先恢复原状。');footer.setObjectName('detail');layout.addWidget(footer)
        if compact:footer.hide();self.setStyleSheet(STYLE+'QPushButton {padding:5px 9px;} QLabel#title {font-size:20px;} QLineEdit {padding:5px;}')
        self.tray=QSystemTrayIcon(app_icon(),self);self.tray.setToolTip('应用代理开关 · 尚未接管')
        self.tray_menu=menu=QMenu(self)
        menu.addAction('打开面板',self.reveal)
        menu.addSeparator()
        self.preset_heading=menu.addAction('切换预设')
        self.preset_heading.setEnabled(False)
        self.preset_end=menu.addSeparator()
        self.tray_items=[]
        menu.aboutToShow.connect(self.refresh_tray_presets)
        self.restore_action=menu.addAction('一键恢复原状',self.restore)
        menu.addSeparator()
        menu.addAction('退出程序（先恢复原状）',self.exit_app)
        self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.reveal() if reason in (QSystemTrayIcon.ActivationReason.Trigger,QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        if QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.check_guard)
        self.timer.timeout.connect(self.poll)
        if autopoll:
            self.timer.start(4000)
            if controller.active:self.run('recover',controller.restore)
            else:QTimer.singleShot(0,self.poll)
            self.check_guard()
        self.update_buttons()

    def show_about(self):
        if self.about is None:
            self.about=About(self)
        self.about.open()

    def program_icon(self,exe):
        if exe not in self.icon_cache:self.icon_cache[exe]=self.icons.icon(QFileInfo(exe))
        return self.icon_cache[exe]

    def choose_app(self):
        picker=AppPicker(self,self.rows)
        self.applications_updated.connect(picker.refresh)
        accepted=picker.exec()
        self.applications_updated.disconnect(picker.refresh)
        row=picker.selected()
        picker.deleteLater()
        if accepted and row:self.inspect_app(row)

    def inspect_app(self,row,prior=None):
        if self.busy or self.diagnose_pending or self.quitting or getattr(self.controller,'recovering',False):return
        self.diagnose_pending=True
        self.diagnose_button.setEnabled(False)
        self.diagnose_button.setText('检查中…' if prior is None else '重连中…')
        epoch=self.epoch
        def work():
            kind='app-check' if prior is None else 'app-reconnect'
            try:
                result=app_check.snapshot(self.controller,row) if prior is None else app_check.reconnect(self.controller,prior)
                self.bridge.done.emit(kind,(epoch,row,result),None)
            except Exception as exc:self.bridge.done.emit(kind,(epoch,row,None),exc)
        self.executor.submit(work)

    def diagnosis_finished(self,kind,value,error):
        epoch,row,result=value
        name=row['name']
        self.diagnose_pending=False
        self.diagnose_button.setText('应用诊断')
        self.update_buttons()
        if epoch!=self.epoch or self.quitting:return
        if error:
            self.message.setText(f'{name} 操作未完成，请检查 Clash 和应用运行状态后重新诊断。')
            return
        if kind=='app-reconnect':
            self.message.setText(f'已断开 {name} 的 {result} 条旧连接。请在应用中重试。' if result else '原连接已变化，未断开任何连接。请重新诊断。')
            self.poll()
            return
        dialog=QMessageBox(self)
        dialog.setWindowTitle('应用诊断 · '+name)
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(app_check.summary(result))
        dialog.setInformativeText(row['exe'])
        close=dialog.addButton('关闭',QMessageBox.RejectRole)
        again=dialog.addButton('重新诊断',QMessageBox.ActionRole)
        retry=None
        if result['ids']:
            retry=dialog.addButton('重连此应用',QMessageBox.ActionRole)
        dialog.setDefaultButton(close)
        dialog.exec()
        clicked=dialog.clickedButton()
        dialog.deleteLater()
        if epoch!=self.epoch or self.quitting:return
        if clicked==again:self.inspect_app(row)
        elif retry is not None and clicked==retry:
            msg=(f"要断开 {name} 已识别的 {len(result['ids'])} 条旧连接吗？\n{row['exe']}\n\n"
                 "可能中断下载、通话或正在进行的任务。应用需要自行重新建立连接。")
            if QMessageBox.question(self,'确认重连',msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes and epoch==self.epoch:
                self.inspect_app(row,result)

    def show_environment(self):
        dialog=QMessageBox(self);dialog.setWindowTitle('环境检查 · v'+VERSION)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(self.env_text)
        dialog.setInformativeText('配置文件：'+str(self.controller.source)+'\n\n接管后每 10 秒检查国内外连通性。持续失败将尝试恢复。\n\n本程序使用 Qt / PySide6（LGPLv3），许可与隐私说明见程序目录。')
        location=dialog.addButton('数据位置',QMessageBox.ButtonRole.ActionRole)
        choose=dialog.addButton('选择配置',QMessageBox.ButtonRole.ActionRole)
        choose.setEnabled(not self.controller.active and not self.busy)
        refresh=dialog.addButton('重新检查',QMessageBox.ButtonRole.AcceptRole)
        dialog.addButton('关闭',QMessageBox.ButtonRole.RejectRole);dialog.exec()
        if dialog.clickedButton()==location:self.show_storage()
        if dialog.clickedButton()==choose and not self.controller.active:
            file,_=QFileDialog.getOpenFileName(self,'选择 Clash 生成的配置文件',str(self.controller.source.parent),'Clash 配置 (clash-verge.yaml)')
            if not file:return
            try:self.controller.configure_source(file)
            except Exception as exc:self.message.setText(str(exc));return
            self.ready=False;self.update_buttons()
        if dialog.clickedButton() in (choose,refresh):self.poll()

    def show_storage(self):
        import storage
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        old=self.controller.state_dir
        box=QMessageBox(self)
        box.setWindowTitle('数据位置')
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(f'当前目录\n{old}')
        box.setInformativeText('偏好、预设和诊断日志保存在此。更改位置会复制数据并退出，原件保留。请先结束接管。')
        show=box.addButton('打开目录',QMessageBox.ButtonRole.ActionRole)
        change=box.addButton('更改位置…',QMessageBox.ButtonRole.ActionRole)
        reset=box.addButton('恢复默认位置',QMessageBox.ButtonRole.ActionRole)
        for button in (change,reset):button.setEnabled(not self.busy and not self.controller.active)
        box.addButton('关闭',QMessageBox.ButtonRole.RejectRole)
        box.exec()
        action=box.clickedButton()
        if action==show:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(old)))
            return
        if action not in (change,reset):return
        base=None
        if action==change:
            folder=QFileDialog.getExistingDirectory(self,'选择存放“用户数据”的文件夹',str(old.parent))
            if not folder:return
            base=Path(folder).resolve()
            if base==old or old in base.parents:
                QMessageBox.warning(self,'无法迁移','请选择当前数据目录以外的位置。')
                return
        if QMessageBox.question(self,'确认迁移',f'复制到 {base or "默认位置（优先程序目录）"} 下的新“用户数据”文件夹并退出？\n下次启动使用新位置，原目录保留。',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        if self.busy or self.controller.active or self.quitting:return
        try:
            if base:storage.migrate(old,base)
            else:storage.use_default(old)
        except OSError as exc:
            QMessageBox.warning(self,'迁移失败',f'仍使用原目录。\n{exc}')
            return
        self.quitting=True
        self.dispose()
        QApplication.instance().quit()

    def check_guard(self):
        if not self.guard_check or self.quitting:return
        was_ok=self.guard_ok
        self.guard_ok=self.guard_check()
        if not self.guard_ok:
            self.message.setText('恢复守护进程不可用，已暂停接管。')
            if self.controller.active and not self.busy:
                self.run('recover',self.controller.restore)
        elif not was_ok:
            self.message.setText('恢复守护进程已就绪。')
        if self.guard_ok!=was_ok:self.update_buttons()

    def watch(self):
        if self.busy or self.checking or not self.controller.active:return
        if getattr(self.controller,'recovering',False):
            self.run('recover',self.controller.retry_recovery);return
        epoch=self.epoch;self.checking=True
        def check():
            try:ok=connectivity()
            except Exception:ok=False
            self.bridge.done.emit('health',(epoch,ok),None)
        self.health_worker.submit(check)

    def reveal(self):self.showNormal();self.raise_();self.activateWindow()

    def run(self,kind,func):
        if self.busy:return
        self.invalidate_tests()
        self.epoch+=1;self.health=Health()
        self.busy=True;self.update_buttons();self.render()
        self.message.setText({'start':'正在保存基线并接管…','switch':'正在切换并断开该应用的旧连接…','restore':'正在恢复接管前的设置…','recover':'检测到上次未正常退出，正在恢复原状…','quit':'正在恢复原状，完成后退出…'}.get(kind,'处理中…'))
        def work():
            try:self.bridge.done.emit(kind,func(),None)
            except Exception as e:self.bridge.done.emit(kind,None,e)
        self.executor.submit(work)

    def poll(self):
        if self.busy or self.polling or getattr(self.controller,'recovering',False):return
        self.polling=True
        def work():
            rows=self.rows
            info={'groups':[],'route':[],'group':None}
            try:
                rows=enumerate_apps()
                info=self.controller.route_info()
                info['env']=preflight(self.controller,info)
                if self.controller.active:
                    if not info['group']:raise RuntimeError('请选择当前订阅的共用代理组。')
                    self.controller.maintain(self.prefs.proxy_paths(rows))
                connections=self.controller.api.request('GET','/connections')['connections'] or []
                self.bridge.done.emit('poll',(rows,info,connections),None)
            except Exception as e:self.bridge.done.emit('poll',(rows,info,[]),e)
        self.executor.submit(work)

    def finished(self,kind,value,error):
        if kind in ('app-check','app-reconnect'):
            self.diagnosis_finished(kind,value,error)
            return
        if kind=='health':
            self.checking=False
            epoch,ok=value
            if epoch!=self.epoch or self.busy or not self.controller.active:return
            if self.health.record(ok):
                self.run('outage',self.controller.restore)
            elif not ok:self.message.setText('网络检查未通过，正在复查。持续失败将自动恢复原状。')
            elif self.message.text().startswith('网络检查未通过'):self.message.setText('网络检查已恢复正常。')
            return
        if kind.startswith('test:'):
            key=kind[5:];self.testing.discard(key)
            generation,result=value
            if generation==self.test_generation:
                text,color,tip=presentation(result if error is None else {'error':True})
                self.test_results[key]={'text':text,'color':color,'tip':tip}
            self.render();return
        if kind=='poll':
            self.polling=False
            if value:
                rows,info,self.connections=value
                if rows!=self.rows:self.applications_updated.emit(rows)
                self.rows=rows
                snapshot=tuple(info['route'])
                if self.route_snapshot is not None and snapshot!=self.route_snapshot:self.invalidate_tests()
                self.route_snapshot=snapshot
                self.node.setText('当前路线：'+' → '.join(info['route']) if info['route'] else '请检查 Clash，或选择共用代理组')
                self.group_picker.blockSignals(True);self.group_picker.clear()
                self.group_picker.addItem('自动识别（跟随当前订阅）','')
                for group in info['groups']:self.group_picker.addItem(group,group)
                preferred=getattr(self.controller,'preferred_group',None)
                index=self.group_picker.findData(preferred or '')
                self.group_picker.setCurrentIndex(max(index,0));self.group_picker.blockSignals(False)
            self.online=error is None;self.ready=self.online and bool(self.rows)
            self.env_text=str(error) if error else info.get('env','环境已就绪')
            self.env_label.setText('环境待检查 · 点击右上角查看' if error else self.env_text)
            if not error and self.message.text().startswith('Clash 连接或接管校验失败'):self.message.setText('环境已就绪。接管后启用自动断网保护。')
            if error:
                self.fault=True
                self.message.setText('Clash 连接或接管校验失败：'+str(error))
            elif not getattr(self.controller,'recovering',False):self.fault=False
        else:
            self.busy=False
            if error:
                self.fault=True
                self.message.setText('操作未完成：'+str(error)+(' 恢复记录已保留。' if self.controller.active else ''))
                self.quitting=False
            else:
                self.fault=False
                if kind in ('restore','recover','quit'):self.message.setText('已恢复原状。开关选择已保留，当前未接管。')
                elif kind=='outage':self.message.setText('网络持续不可用，已自动恢复接管前的设置。')
                elif kind=='start':self.message.setText('已接管：开启的应用走代理，其余直连。切换开关会断开该应用旧连接。')
                elif kind=='group':self.message.setText('共用代理组已更新。节点选择仍由 Clash 管理。')
                else:self.message.setText(f'规则已生效，已断开 {value or 0} 条该应用旧连接。')
                if kind=='quit':self.dispose();QApplication.instance().quit();return
            if kind=='switch' and self.pending_preset:
                target,self.pending_preset=self.pending_preset,None
                self.selection_finished(*target,error=error)
        self.update_buttons();self.render()

    def update_buttons(self):
        active=self.controller.active
        self.start_button.setEnabled(self.ready and self.guard_ok and not self.busy and not active)
        self.environment.setEnabled(not self.busy)
        self.diagnose_button.setEnabled(not self.busy and not self.diagnose_pending and not getattr(self.controller,'recovering',False))
        for b in (self.tabs,self.manage_button,self.save_button):b.setEnabled(not self.busy and not getattr(self.controller,'recovering',False))
        self.overwrite_button.setEnabled(self.can_overwrite())
        self.restore_button.setEnabled(not self.busy and active)
        self.exit_button.setEnabled(not self.busy)
        self.restore_action.setEnabled(not self.busy and active)
        self.group_picker.setEnabled(not self.busy)
        text='已接管 · 未开启代理的应用直连' if active else '尚未接管 · 当前网络不变'
        if active and (self.fault or getattr(self.controller,'recovering',False)):text='设置待确认 · 可点击一键恢复原状'
        if self.busy:text='正在应用设置…'
        self.status.setText(text);self.tray.setToolTip('应用代理开关 · '+text)

    def render(self,*args):
        position=self.scroll.verticalScrollBar().value()
        widget=QWidget();widget.setObjectName('list');box=QVBoxLayout(widget);box.setContentsMargins(0,0,0,0);box.setSpacing(0)
        query=self.search.text().strip().lower()
        rows=[r for r in self.rows if (self.background.isChecked() or not r['background']) and (not query or query in (r['name']+' '+r['exe']).lower())]
        self.listed=rows
        catalog={k:v for p in self.presets.items for k,v in p['apps'].items()}
        catalog.update(self.prefs.data)
        catalog.update({r['key']:r for r in self.rows})
        locations=installation_dirs(catalog)
        editable=not self.busy and not getattr(self.controller,'recovering',False)
        self.all_on.setEnabled(editable and any(not self.prefs.enabled(r['key']) for r in rows))
        self.all_off.setEnabled(editable and any(self.prefs.enabled(r['key']) for r in rows))
        self.sync_tabs()
        self.summary.setText(f'运行中 {len(rows)} 个应用   /   已选择代理 {sum(self.prefs.enabled(r["key"]) for r in self.rows)} 个')
        for row in rows:
            frame=QFrame();frame.setObjectName('row');line=QHBoxLayout(frame);line.setContentsMargins(16,12,16,12);line.setSpacing(12)
            icon=QLabel();icon.setFixedSize(32,32)
            icon.setPixmap(self.program_icon(row['exe']).pixmap(28,28));line.addWidget(icon)
            labels=QVBoxLayout();labels.setSpacing(3)
            name=QLabel(row['name']);name.setStyleSheet('font-weight:600;font-size:14px;');labels.addWidget(name)
            matched=[c for c in self.connections if connection_matches(c,row['paths'])]
            if not self.controller.active:detail=f'{len(row["pids"])} 个进程 · 待接管'
            elif matched:
                proxied=sum('DIRECT' not in c.get('chains',[]) for c in matched)
                detail=f'已观察到 {proxied} 条代理 / {len(matched)-proxied} 条直连'
            else:detail=f'{len(row["pids"])} 个进程 · 等待新连接验证'
            if row['key'] in locations:detail+=' · '+locations[row['key']]
            small=QLabel(detail);small.setObjectName('detail');small.setMinimumWidth(0)
            small.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            labels.addWidget(small);line.addLayout(labels,1)
            result=self.test_results.get(row['key'])
            test_info=QVBoxLayout();test_info.setSpacing(1)
            result_label=QLabel('测试中…' if row['key'] in self.testing else result['text'] if result else '')
            result_label.setStyleSheet('font-size:12px;color:'+ (result['color'] if result else '#64748b')+';')
            test_info.addWidget(result_label)
            if result:
                hint=QLabel('连接快照 · 路线延迟');hint.setStyleSheet('font-size:10px;color:#94a3b8;');test_info.addWidget(hint)
                result_label.setToolTip(result['tip']);hint.setToolTip(result['tip'])
            line.addLayout(test_info)
            test=QPushButton();test.setObjectName('test:'+row['key']);test.setIcon(self.test_icon);test.setIconSize(QSize(24,24));test.setFixedSize(36,36)
            test.setStyleSheet('QPushButton {padding:4px;border:0;background:transparent;border-radius:7px;} QPushButton:hover {background:#eaf2fc;} QPushButton:focus {border:1px solid #2563b8;}')
            test.setCursor(Qt.CursorShape.PointingHandCursor);test.setAccessibleName('测试'+row['name']+'的连接与路线延迟')
            test.setToolTip('测试实际连接与路线延迟\n不会修改代理、切换节点或断开连接。')
            test.setEnabled(not self.busy and row['key'] not in self.testing and len(self.testing)<2)
            test.clicked.connect(lambda checked=False,r=row:self.test_app(r));line.addWidget(test)
            switch=Toggle();switch.setObjectName('switch:'+row['key']);switch.setProperty('role','switch')
            enabled=self.prefs.enabled(row['key']);switch.setChecked(enabled);switch.setText('●  代理' if enabled else '○  直连');switch.setAccessibleName(row['name']+'使用代理');switch.setEnabled(not self.busy and not getattr(self.controller,'recovering',False))
            switch.clicked.connect(lambda checked,r=row:self.toggle(r,checked));line.addWidget(switch)
            frame.setToolTip('\n'.join(row['paths']));box.addWidget(frame)
        if not rows:
            empty=QLabel('没有符合条件的应用。试试清空搜索或显示后台进程。');empty.setWordWrap(True);empty.setMargin(25);box.addWidget(empty)
        box.addStretch();self.scroll.setWidget(widget);self.scroll.verticalScrollBar().setValue(position)

    def rebuild_tabs(self):
        self.tabs.blockSignals(True)
        while self.tabs.count():self.tabs.removeTab(0)
        self.tabs.addTab('自定义')
        self.tabs.setTabToolTip(0,'当前开关组合。点击“保存当前”可创建预设。')
        for p in self.presets.items:
            i=self.tabs.addTab(p['name'].replace('&','&&'))
            self.tabs.setTabToolTip(i,p['name']+' · '+str(len(p['apps']))+' 个代理应用')
        self.tabs.blockSignals(False)
        self.sync_tabs()

    def current_preset(self):
        return next((p for p in self.presets.items if p['id']==self.preset_id),None)

    def can_overwrite(self):
        return bool(self.current_preset() and not self.presets.error and not self.busy
                    and not self.quitting and not getattr(self.controller,'recovering',False))

    def sync_tabs(self):
        # Changing a switch can match a different preset. Keep the editing target
        # until the user successfully applies or saves another one.
        current=set(self.prefs.selected())
        target=self.current_preset()
        if target is None:
            target=next((p for p in self.presets.items if set(p['apps'])==current),None)
            self.preset_id=target['id'] if target else None
        dirty=target is not None and set(target['apps'])!=current
        index=self.presets.items.index(target)+1 if target and not dirty else 0
        self.tabs.blockSignals(True)
        self.tabs.setTabText(0,('已修改 · '+target['name'].replace('&','&&')) if dirty else '自定义')
        self.tabs.setTabToolTip(0,('修改基于「'+target['name']+'」。点击原预设可重新载入。') if dirty else '点击“保存当前”可创建预设。')
        self.tabs.setCurrentIndex(index)
        self.tabs.blockSignals(False)
        self.overwrite_button.setEnabled(self.can_overwrite())
        self.overwrite_button.setToolTip(('用当前开关组合覆盖「'+target['name']+'」') if target else '请先选择一个预设，或点击“保存当前”新建预设。')

    def can_pick_preset(self):
        return not (self.busy or self.quitting or getattr(self.controller,'recovering',False)
                    or QApplication.activeModalWidget() or self.presets.error)

    def refresh_tray_presets(self):
        for action in self.tray_items:
            self.tray_menu.removeAction(action)
            action.deleteLater()
        self.tray_items.clear()
        self.sync_tabs()
        mode='已接管，立即生效' if self.controller.active else '未接管，仅保存选择'
        self.preset_heading.setText('切换预设 · '+mode)
        if not self.presets.items:
            hint='无法读取预设' if self.presets.error else '暂无预设，请先在面板保存'
            self.preset_heading.setText(hint)
            return
        enabled=self.can_pick_preset()
        for index,p in enumerate(self.presets.items,1):
            action=QAction(p['name'].replace('&','&&'),self.tray_menu)
            action.setCheckable(True)
            action.setChecked(index==self.tabs.currentIndex())
            action.setEnabled(enabled)
            action.triggered.connect(lambda checked=False,key=p['id']:self.pick_tray_preset(key))
            self.tray_menu.insertAction(self.preset_end,action)
            self.tray_items.append(action)

    def pick_tray_preset(self,key):
        if not self.can_pick_preset():return
        p=next((item for item in self.presets.items if item['id']==key),None)
        if p is None:return
        self.apply_preset(p,from_tray=True)

    def selection_finished(self,p,from_tray,error=None):
        if not error:
            self.preset_id=p.get('id')
        self.sync_tabs()
        if not from_tray:return
        if error:
            self.tray.showMessage('预设切换失败','请打开面板检查设置。',QSystemTrayIcon.Warning)
            return
        status='已应用' if self.controller.active else '已选择，接管后生效'
        self.tray.showMessage('应用代理开关',f'「{p["name"]}」{status}',QSystemTrayIcon.Information,2000)

    def pick_tab(self,i):
        # Defer the change until Qt has finished processing mouse or keyboard input.
        if i>0:
            p=self.presets.items[i-1]
            QTimer.singleShot(0,lambda:self.apply_preset(p))
        else:QTimer.singleShot(0,self.sync_tabs)

    def save_current(self):
        if self.presets.error:QMessageBox.warning(self,'无法保存',self.presets.error);return
        selected=self.prefs.selected()
        name,ok=QInputDialog.getText(self,'保存当前预设',f'预设名称（{len(selected)} 个代理应用）\n输入已有名称可更新该预设。')
        if not ok:return
        index=next((i for i,p in enumerate(self.presets.items) if p['name'].strip().casefold()==name.strip().casefold()),len(self.presets.items))
        self.save_selection(selected,index,name)

    def overwrite_current(self):
        if not self.can_overwrite():return
        self.save_selection(self.prefs.selected(),self.presets.items.index(self.current_preset()))

    def save_selection(self,selected,index,name=None):
        items=list(self.presets.items)
        if index<len(items):
            old=items[index]
            labels=app_labels({**old['apps'],**selected})
            changes=[]
            for title,keys in [('新增',selected.keys()-old['apps'].keys()),('移除',old['apps'].keys()-selected.keys())]:
                if keys:changes.append(title+'  '+'、'.join(sorted(labels[k] for k in keys)))
            summary='\n'.join(changes) or '应用选择相同，将刷新保存的路径。'
            if QMessageBox.question(self,'覆盖预设',f'用当前选择覆盖「{old["name"]}」？\n\n{summary}',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            items[index]=dict(old,apps=selected)
        else:
            items.append(new_preset(name,selected))
        try:self.presets.commit(items)
        except Exception as exc:QMessageBox.warning(self,'无法保存',str(exc));return
        self.preset_id=items[index]['id']
        self.rebuild_tabs()
        self.refresh_tray_presets()
        self.message.setText('已保存预设「'+items[index]['name']+'」。')

    def manage_presets(self):
        if self.presets.error:QMessageBox.warning(self,'无法打开',self.presets.error);return
        dialog=PresetManager(self)
        if dialog.exec():
            self.rebuild_tabs()
            self.message.setText('预设已保存。可在面板或托盘右键菜单中切换。')
        dialog.deleteLater()

    def bulk(self,on):
        selected=self.prefs.selected()
        for r in self.listed:
            if on:selected[r['key']]=record(r)
            else:selected.pop(r['key'],None)
        self.change_selection(selected)

    def apply_preset(self,p,*,from_tray=False):
        chosen=dict(p['apps'])
        for r in self.rows:
            if r['key'] in chosen:chosen[r['key']]=record(r)
        self.change_selection(chosen,preset=(p,from_tray))

    def change_selection(self,chosen,*,preset=None):
        if self.busy or getattr(self.controller,'recovering',False):self.sync_tabs();return
        before=self.prefs.data;after=self.prefs.with_selection(chosen)
        old=self.prefs.selected()
        if set(old)==set(chosen):
            self.sync_tabs()
            if preset:self.selection_finished(*preset)
            return
        if self.controller.active and codex_window_open(self.rows,old.keys()-chosen.keys()):
            if QMessageBox.question(self if self.isVisible() else None,'确认关闭 Codex 代理','此次操作会让 Codex 直连，可能导致当前会话断网。继续吗？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                self.sync_tabs();return
            # Health recovery can start while the confirmation dialog is open.
            if self.busy or not self.controller.active or getattr(self.controller,'recovering',False):
                self.sync_tabs();return
        self.invalidate_tests()
        if not self.controller.active:
            try:
                self.prefs.replace(after)
                self.message.setText(f'已选择 {len(chosen)} 个代理应用。点击“开始接管”后生效。')
            except Exception as exc:
                self.message.setText('无法保存选择：'+str(exc))
                if preset:self.selection_finished(*preset,error=exc)
            else:
                if preset:self.selection_finished(*preset)
            self.render();return
        rows=list(self.rows)
        previous=self.prefs.proxy_paths(rows,before);paths=self.prefs.proxy_paths(rows,after)
        changed=sorted(set(previous)^set(paths))
        def apply():
            try:
                if changed:self.controller.apply(paths)
                count=self.controller.disconnect(changed) if changed else 0
                self.prefs.replace(after)
                return count
            except Exception:
                if changed:
                    self.controller.apply(previous)
                    self.controller.disconnect(changed)
                raise
        self.pending_preset=preset
        self.run('switch',apply)

    def toggle(self,row,checked):
        self.invalidate_tests()
        previous=self.prefs.enabled(row['key'])
        try:self.prefs.set(row,checked)
        except Exception as e:self.message.setText('无法保存选择：'+str(e));self.render();return
        if not self.controller.active:self.render();return
        paths=self.prefs.proxy_paths(self.rows)
        def apply():
            try:
                self.controller.apply(paths)
                return self.controller.disconnect(row['paths'])
            except Exception:
                self.prefs.set(row,previous)
                # Reapply the prior selection if possible; keep journal on any failure.
                self.controller.apply(self.prefs.proxy_paths(self.rows))
                raise
        self.run('switch',apply)

    def start(self):
        self.check_guard()
        if not self.guard_ok or self.busy or self.controller.active:return
        unselected={r['key'] for r in self.rows if not self.prefs.enabled(r['key'])}
        if codex_window_open(self.rows,unselected):
            if QMessageBox.question(self,'确认接管','检测到打开的 Codex 窗口。当前选择会让它直连，可能中断会话。继续接管吗？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        paths=self.prefs.proxy_paths(self.rows)
        edge_running=any(r['name']=='Microsoft Edge' for r in self.rows)
        def operation():
            preflight(self.controller)
            if edge_running:
                try:app_check.snapshot(self.controller)
                except Exception as exc:self.controller.log_status('edge-check-unavailable '+type(exc).__name__)
            if not connectivity():raise RuntimeError('接管前网络检测未通过，已取消接管。')
            if paths:
                group=self.controller.current_group()
                if delay_for(ClashAPI(),group,'proxy')[0] is None:raise RuntimeError('当前代理路线无法访问测试站点，请检查节点后重试。')
            self.controller.start(paths)
            return self.controller.disconnect()
        self.run('start',operation)

    def restore(self):self.run('restore',self.controller.restore)
    def change_group(self,index):
        group=self.group_picker.currentData()
        paths=self.prefs.proxy_paths(self.rows)
        self.run('group',lambda:self.controller.select_group(group,paths))
    def exit_app(self):
        if self.busy:return
        self.quitting=True;self.run('quit',self.controller.restore)
    def closeEvent(self,event):event.ignore();self.hide()
    def invalidate_tests(self):
        self.test_generation+=1;self.test_results.clear()

    def test_app(self,row):
        key=row['key']
        if self.busy or key in self.testing or len(self.testing)>=2:return
        generation=self.test_generation;self.testing.add(key);self.render()
        paths=list(row['paths'])
        def work():
            try:
                result=probe_app(ClashAPI(),paths)
                self.bridge.done.emit('test:'+key,(generation,result),None)
            except Exception as e:self.bridge.done.emit('test:'+key,(generation,None),e)
        self.test_executor.submit(work)

    def dispose(self):
        self.timer.stop();self.health_timer.stop();self.health_worker.shutdown(wait=False,cancel_futures=True);self.tray.hide();self.executor.shutdown(wait=False)
        self.test_executor.shutdown(wait=False,cancel_futures=True)
