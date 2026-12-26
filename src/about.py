"""Project links and an opt-in stable-channel check."""
import sys
from pathlib import Path
from threading import Thread

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from updates import AUTHOR, Checker, Result, SITE, VERSION, WEB


def github_icon():
    root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
    renderer = QSvgRenderer(str(root/'assets/github.svg'))
    if not renderer.isValid():
        return QIcon()
    icon = QIcon()
    for size in (22, 32, 44, 66):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class About(QDialog):
    finished_check = Signal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('关于应用代理开关')
        self.setMinimumWidth(394)
        self.resize(456, 318)
        self.setStyleSheet("""
            QDialog {background:#f4f7fb;}
            QLabel {color:#233348; font-size:13px;}
            QLabel#name {font-size:20px; font-weight:650;}
            QLabel#muted {color:#556980; font-size:12px;}
            QFrame#panel {border:1px solid #d7e1f0; background:white; border-radius:10px;}
            QPushButton {padding:7px 11px;}
            QPushButton#link {color:#205b9e; background:transparent; border:1px solid transparent; padding:4px;}
            QPushButton#link:hover, QPushButton#link:focus {background:#e2ecfb; border-color:#8baad1;}
            QPushButton#start:hover {background:#195697;}
            QLineEdit {color:#243b55; padding:5px;}
        """)
        self.checker = Checker()
        box = QVBoxLayout(self)
        box.setContentsMargins(22,20,22,18)
        box.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(parent.windowIcon().pixmap(48,48))
        head.addWidget(logo)
        names = QVBoxLayout()
        title = QLabel('应用代理开关')
        title.setObjectName('name')
        names.addWidget(title)
        names.setSpacing(2)
        self.byline = QLabel(f'AppProxySwitch  ·  制作人 {AUTHOR}')
        self.byline.setObjectName('muted')
        names.addWidget(self.byline)
        head.addLayout(names,1)
        version = QLabel('v'+VERSION)
        version.setStyleSheet('background:#dfedff;color:#205391;padding:1px 8px;border-radius:5px;font-size:12px;font-weight:600')
        head.addWidget(version,0,Qt.AlignVCenter)
        box.addLayout(head)
        project = self.link(AUTHOR+'/AppProxySwitch  ↗',WEB)
        project.setIcon(github_icon())
        project.setAccessibleName('在 GitHub 打开项目主页和 Star 入口')
        links=QHBoxLayout()
        links.addWidget(project)
        links.addStretch()
        links.addWidget(self.link('发布记录 ↗',WEB+'/releases'))
        box.addLayout(links)
        panel=QFrame()
        panel.setObjectName('panel')
        details=QVBoxLayout(panel)
        details.setContentsMargins(16,15,16,15)
        details.setSpacing(9)
        row=QHBoxLayout()
        self.status=QLabel('检查正式版更新')
        self.status.setWordWrap(True)
        self.status.setStyleSheet('font-size:15px;font-weight:600')
        row.addWidget(self.status,1)
        self.check=QPushButton('检查更新')
        self.check.setObjectName('start')
        self.check.setDefault(True)
        self.check.clicked.connect(self.check_now)
        row.addWidget(self.check)
        details.addLayout(row)
        self.note=QLabel('点击后才会查询 GitHub，不上传应用列表或代理配置。')
        self.note.setWordWrap(True)
        self.note.setObjectName('muted')
        details.addWidget(self.note)
        self.hash=QLineEdit()
        self.hash.setReadOnly(True)
        self.hash.setAccessibleName('Windows 安装包 SHA-256')
        self.hash.hide()
        details.addWidget(self.hash)
        self.download=self.link('在 GitHub 查看并下载 ↗',WEB+'/releases/latest')
        self.download.hide()
        details.addWidget(self.download)
        box.addWidget(panel,1)
        foot=QHBoxLayout()
        for label, url in [('问题反馈',WEB+'/issues'),('个人网站',SITE),('MIT 许可',WEB+'/blob/main/LICENSE')]:
            foot.addWidget(self.link(label,url))
        foot.addStretch()
        close=QPushButton('关闭')
        close.clicked.connect(self.reject)
        foot.addWidget(close)
        box.addLayout(foot)
        self.finished_check.connect(self.show_result)
        self.check.setFocus()

    def link(self, label, url):
        button=QPushButton(label)
        button.setObjectName('link')
        button.setAutoDefault(False)
        button.setToolTip(url)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(button.toolTip())))
        return button

    def check_now(self):
        if not self.check.isEnabled():
            return
        self.check.setEnabled(False)
        self.hash.hide()
        self.download.hide()
        self.status.setText('正在检查…')
        self.note.setText('正在查询 GitHub Releases。可随时关闭此窗口。')

        def run():
            try:
                result=self.checker.check()
            except Exception:
                result=Result('offline')
            try:
                self.finished_check.emit(result)
            except RuntimeError:
                pass  # The application closed during the request.

        Thread(target=run,daemon=True).start()

    def show_result(self, result):
        self.check.setEnabled(True)
        title,note={
            'new':('发现新版本 v'+result.version,'请先恢复并退出，再运行新安装包。可复制下方 SHA-256 核对文件。'),
            'current':('已是最新正式版','GitHub 当前版本为 v'+result.version+'。下方为安装包的 SHA-256。'),
            'ahead':('本机版本较新','当前公开正式版为 v'+result.version+'，无需降级。'),
            'limited':('GitHub 暂时限制请求','请稍后再试，或直接查看发布记录。'),
            'offline':('暂时无法连接 GitHub','请检查网络或代理，也可点击“发布记录”手动查看。'),
            'invalid':('无法核实更新信息','版本或 Windows 安装包信息不完整，请查看发布记录。'),
            'missing':('没有可用的正式版','请稍后重试，或查看发布记录。')
        }[result.status]
        self.status.setText(title)
        self.note.setText(note)
        self.hash.setText(result.digest)
        self.hash.setCursorPosition(0)
        self.hash.setVisible(result.status in ('current','new'))
        self.download.setToolTip(WEB+'/releases/tag/v'+result.version)
        self.download.setVisible(result.status=='new')
