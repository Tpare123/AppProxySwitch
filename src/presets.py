"""Local preset snapshots. Editing a draft never changes active routing."""
import json
from copy import deepcopy
from uuid import uuid4
from PySide6.QtCore import Qt,QSize,QModelIndex,QPointF,QEvent
from PySide6.QtGui import QIcon,QPixmap,QPainter,QColor,QPen
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QListWidget,QLabel,
    QListWidgetItem,QPushButton,QLineEdit,QMessageBox,QAbstractItemView,QCheckBox,QFrame,QStyledItemDelegate,QStyle,QStyleOptionViewItem)
from controller import save_json
from apps import app_labels,saved_apps

def record(row):
    return {'name':row['name'],'paths':list(row['paths'])}

def new_preset(name,apps):
    return {'id':uuid4().hex,'name':name.strip(),'apps':deepcopy(apps)}

class Presets:
    def __init__(self,path):
        self.path=path;self.items=[];self.error=None
        try:
            if path.exists():
                items=json.loads(path.read_text(encoding='utf8'))
                self.validate(items)
                self.items=[dict(p,apps=saved_apps(p['apps'])) for p in items]
        except Exception:
            self.error='预设文件无法读取，已保护原文件。请检查 '+str(path)

    @staticmethod
    def validate(items):
        if not isinstance(items,list):raise ValueError('预设格式不正确')
        names=set();ids=set()
        for p in items:
            name=p['name'].strip().casefold()
            if not name or len(name)>32:raise ValueError('请输入 1 到 32 个字符的预设名称。')
            if name in names:raise ValueError('预设名称重复，请换一个名称。')
            if not p['id'] or p['id'] in ids:raise ValueError('预设编号重复')
            names.add(name);ids.add(p['id'])
            for k,v in p['apps'].items():
                if not k or not isinstance(v['name'],str) or not isinstance(v['paths'],list) or not v['paths'] or not all(isinstance(x,str) and x for x in v['paths']):
                    raise ValueError('预设应用信息不完整。')

    def commit(self,items):
        if self.error:raise ValueError(self.error)
        self.validate(items)
        items=[dict(p,apps=saved_apps(p['apps'])) for p in items]
        save_json(self.path,items)
        self.items=deepcopy(items)

def grip():
    image=QPixmap(36,44);image.fill(Qt.transparent)
    p=QPainter(image);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen);p.setBrush(QColor('#758ba4'))
    for x in (10,22):
        for y in (7,19,31):p.drawEllipse(x,y,6,6)
    p.end();image.setDevicePixelRatio(2)
    return QIcon(image)

class CheckDelegate(QStyledItemDelegate):
    def editorEvent(self,event,model,option,index):
        # Treat the whole row like its checkbox, including the text and padding.
        if event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease,QEvent.MouseButtonDblClick):
            if event.button()!=Qt.LeftButton or not index.flags() & Qt.ItemIsEnabled:return False
            if event.type()!=QEvent.MouseButtonRelease:return True
            checked=index.data(Qt.CheckStateRole)==Qt.Checked.value
            return model.setData(index,Qt.Unchecked if checked else Qt.Checked,Qt.CheckStateRole)
        return super().editorEvent(event,model,option,index)

    def paint(self,painter,option,index):
        super().paint(painter,option,index)
        if index.data(Qt.CheckStateRole)!=Qt.Checked.value:return
        opt=QStyleOptionViewItem(option)
        self.initStyleOption(opt,index)
        rect=opt.widget.style().subElementRect(QStyle.SE_ItemViewItemCheckIndicator,opt,opt.widget)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(rect.center())
        painter.setPen(Qt.NoPen);painter.setBrush(QColor('#2464ac'))
        painter.drawRoundedRect(-8,-8,16,16,4,4)
        painter.setPen(QPen(QColor('white'),1.9,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        painter.drawPolyline([QPointF(-4,0),QPointF(-1,3),QPointF(4,-3)])
        painter.restore()

class OrderList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropOverwriteMode(False)
        self.setMouseTracking(True)
        self.grabbed=False
    def mousePressEvent(self,e):
        self.grabbed=e.position().x()<38
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        self.viewport().setCursor(Qt.OpenHandCursor if e.position().x()<38 else Qt.ArrowCursor)
        super().mouseMoveEvent(e)
    def startDrag(self,actions):
        if self.grabbed:super().startDrag(Qt.MoveAction)

class PresetManager(QDialog):
    def __init__(self,window):
        super().__init__(window)
        self.window=window;self.store=window.presets
        self.drafts={p['id']:deepcopy(p) for p in self.store.items}
        self.catalog={}
        for p in self.drafts.values():self.catalog.update(p['apps'])
        self.catalog.update({k:record(v) for k,v in window.prefs.data.items()})
        self.live={r['key']:r for r in window.rows}
        self.catalog.update({k:record(v) for k,v in self.live.items()})
        self.labels=app_labels(self.catalog)
        self.setWindowTitle('管理预设');area=self.screen().availableGeometry()
        self.resize(min(790,area.width()-30),min(590,area.height()-56))
        self.setStyleSheet('''
        QDialog {background:#f4f7fb;font:13px "Microsoft YaHei UI";}
        QFrame#editor,QListWidget {background:white;border:1px solid #d6e1ef;border-radius:9px;}
        QListWidget {outline:0;padding:4px;}
        QListWidget::item {padding:6px;border-radius:5px;color:#263d57;}
        QListWidget::item:selected {background:#e5effe;color:#185aab;}
        QListWidget::item:hover:!selected {background:#f1f6fd;}
        QPushButton {padding:7px 11px;}
        QPushButton#danger {color:#b33e3e;}
        ''')
        root=QVBoxLayout(self);root.setContentsMargins(18,16,18,16);root.setSpacing(10)
        title=QLabel('管理预设');title.setStyleSheet('font-size:21px;font-weight:600;');root.addWidget(title)
        note=QLabel('拖动左侧手柄调整顺序。删除确认后立即生效，其他更改请点击“保存更改”。');note.setObjectName('detail');note.setWordWrap(True);root.addWidget(note)
        body=QHBoxLayout();root.addLayout(body,1);left=QVBoxLayout();body.addLayout(left,2)
        self.order=OrderList();self.order.setIconSize(QSize(18,22));left.addWidget(self.order)
        self.order.currentItemChanged.connect(self.load)
        actions=QHBoxLayout();left.addLayout(actions)
        def button(layout,text,fn):
            b=QPushButton(text);b.setAutoDefault(False);b.clicked.connect(fn);layout.addWidget(b);return b
        button(actions,'＋ 新建',self.create)
        button(actions,'↑',lambda:self.shift(-1)).setAccessibleName('上移预设')
        button(actions,'↓',lambda:self.shift(1)).setAccessibleName('下移预设')
        editor=QFrame();editor.setObjectName('editor');body.addWidget(editor,4);self.editor=editor
        right=QVBoxLayout(editor);right.setContentsMargins(14,12,14,12)
        head=QHBoxLayout();right.addLayout(head);head.addWidget(QLabel('预设名称'));head.addStretch()
        button(head,'删除预设',self.remove).setObjectName('danger')
        self.name=QLineEdit();self.name.setMaxLength(32);self.name.textChanged.connect(self.rename);right.addWidget(self.name)
        tools=QHBoxLayout();right.addLayout(tools);self.count=QLabel();tools.addWidget(self.count);tools.addStretch()
        self.background=QCheckBox('显示后台');self.background.toggled.connect(self.filter);tools.addWidget(self.background)
        button(tools,'载入当前选择',self.capture)
        self.search=QLineEdit();self.search.setPlaceholderText('搜索应用名称或路径');self.search.textChanged.connect(self.filter);right.addWidget(self.search)
        self.apps=QListWidget();self.apps.setItemDelegate(CheckDelegate(self.apps));self.apps.itemChanged.connect(self.changed);right.addWidget(self.apps,1)
        bottom=QHBoxLayout();root.addLayout(bottom)
        hint=QLabel('只有勾选的应用走代理，其余应用直连。');hint.setObjectName('detail');bottom.addWidget(hint);bottom.addStretch()
        button(bottom,'取消',self.reject);button(bottom,'保存更改',self.save).setObjectName('start')
        self.handle=grip()
        for p in self.drafts.values():self.append(p)
        if self.order.count():self.order.setCurrentRow(0)
        else:self.load()

    def append(self,p):
        item=QListWidgetItem(self.handle,p['name']);item.setData(Qt.UserRole,p['id'])
        item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)
        item.setSizeHint(QSize(110,38));item.setToolTip('拖动六点手柄排序 · '+p['name'])
        self.order.addItem(item)

    def current(self):
        item=self.order.currentItem()
        return self.drafts[item.data(Qt.UserRole)] if item else None

    def load(self,*args):
        p=self.current();self.editor.setEnabled(bool(p))
        self.name.blockSignals(True);self.name.setText(p['name'] if p else '');self.name.blockSignals(False)
        self.search.clear();self.apps.blockSignals(True);self.apps.clear()
        if p:
            keys=sorted(self.catalog,key=lambda k:(k not in p['apps'],self.catalog[k]['name'].casefold(),k))
            for key in keys:
                r=self.catalog[key]
                item=QListWidgetItem(self.labels[key]+('  ·  未运行' if key not in self.live else ''))
                item.setData(Qt.UserRole,key);item.setToolTip('\n'.join(r['paths']))
                item.setCheckState(Qt.Checked if key in p['apps'] else Qt.Unchecked)
                self.apps.addItem(item)
        self.apps.blockSignals(False);self.filter()

    def filter(self,*args):
        q=self.search.text().strip().casefold();p=self.current()
        for i in range(self.apps.count()):
            item=self.apps.item(i);k=item.data(Qt.UserRole)
            hide=self.live.get(k,{}).get('background') and not self.background.isChecked() and k not in p['apps'] and not q
            item.setHidden(bool(hide or q not in (item.text()+' '+item.toolTip()).casefold()))
        self.count.setText(f"代理应用 · {len(p['apps']) if p else 0} 个")

    def changed(self,item):
        p=self.current();k=item.data(Qt.UserRole)
        if item.checkState()==Qt.Checked:p['apps'][k]=record(self.catalog[k])
        else:p['apps'].pop(k,None)
        self.count.setText(f"代理应用 · {len(p['apps'])} 个")

    def capture(self):
        self.current()['apps']=self.window.prefs.selected();self.load()

    def rename(self,text):
        p=self.current()
        if p:
            p['name']=text.strip()
            self.order.currentItem().setText(p['name'] or '未命名')
            self.order.currentItem().setToolTip('拖动六点手柄排序 · '+p['name'])

    def shift(self,step):
        i=self.order.currentRow();j=i+step
        if i>=0 and 0<=j<self.order.count():
            self.order.model().moveRow(QModelIndex(),i,QModelIndex(),j+(step>0))

    def create(self):
        n=1
        while any(p['name']==f'预设 {n}' for p in self.drafts.values()):n+=1
        p=new_preset(f'预设 {n}',self.window.prefs.selected())
        self.drafts[p['id']]=p;self.append(p);self.order.setCurrentRow(self.order.count()-1)
        self.name.setFocus();self.name.selectAll()

    def remove(self):
        p=self.current()
        if not p:return
        saved=next((item for item in self.store.items if item['id']==p['id']),None)
        name=saved['name'] if saved else p['name'] or '未命名'
        prompt=f'确定删除预设“{name}”吗？\n删除后立即生效，无法通过“取消”恢复。'
        if QMessageBox.question(self,'删除预设',prompt,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        if saved:
            # Delete by ID from the committed list, never from the other drafts.
            try:
                self.store.commit([item for item in self.store.items if item['id']!=p['id']])
            except Exception as exc:
                QMessageBox.warning(self,'无法删除',f'预设已保留。请检查文件写入权限和磁盘空间。\n{exc}')
                return
            self.window.rebuild_tabs()
            self.window.refresh_tray_presets()
        self.order.takeItem(self.order.currentRow())
        del self.drafts[p['id']]
        self.load()

    def save(self):
        try:self.store.commit([self.drafts[self.order.item(i).data(Qt.UserRole)] for i in range(self.order.count())])
        except Exception as exc:QMessageBox.warning(self,'无法保存',str(exc));return
        self.accept()
