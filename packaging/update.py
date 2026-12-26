"""Per-user HelloOS installer. Package installation is handled by Mint."""
import json
import os
from pathlib import Path
import re
import sys
import subprocess

from PyQt5.QtCore import QProcess, QUrl, QTimer, QLockFile, QStandardPaths
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / 'version').read_text().strip()
STATE = Path.home() / '.local/share/helloos/v2'
BACKUP = STATE / 'undo.json'
REPO = 'michaltobiasz/helloos'


class Update(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Aktualizacja HelloOS')
        self.setMinimumWidth(495)
        self.setStyleSheet("""
            QWidget {background:#eff7ff; color:#10294b; font:16px 'Noto Sans'}
            QPushButton {background:white; border:1px solid #90b4d2;
                         padding:12px; border-radius:10px;}
            QPushButton#main {background:#085da8;color:white;font-weight:bold}
            QPushButton:hover, QPushButton:focus {border:2px solid #008980;}
            QPushButton:disabled {color:#738599;background:#dce7ef}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 26)
        layout.setSpacing(12)
        title = QLabel('HelloOS  ' + VERSION)
        title.setStyleSheet("font:bold 30px 'Noto Sans'")
        layout.addWidget(title)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(72)
        layout.addWidget(self.status)
        self.apply = QPushButton('Zastosuj HelloOS ' + VERSION)
        self.apply.setObjectName('main')
        self.undo = QPushButton('Przywróć poprzedni wygląd')
        self.check = QPushButton('Sprawdź aktualizacje')
        self.apply.clicked.connect(lambda: self.run(False))
        self.undo.clicked.connect(lambda: self.run(True))
        self.check.clicked.connect(self.latest)
        for button in (self.apply, self.undo, self.check):
            layout.addWidget(button)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        self.net = QNetworkAccessManager(self)
        self.net.finished.connect(self.checked)
        self.reset()

    def reset(self):
        installed = BACKUP.exists()
        upgrade = installed and json.loads(BACKUP.read_text()).get("version") != VERSION
        self.apply.setEnabled(not installed or upgrade)
        self.undo.setEnabled(installed)
        self.status.setText('Kopia poprzednich ustawień jest dostępna.' if installed else
                            'Nowy ekran startowy, tapeta i ustawienia XFCE tylko dla tego konta. Zamknij okna menedżera plików. Zachowamy kopię ustawień.')

        if upgrade:
            self.status.setText('Większa godzina i data w prawym dolnym rogu. Jeden czerwony przycisk otwierający wybór akcji. Twoje kafelki pozostaną bez zmian. Zachowamy pierwotną kopię ustawień.')

    def run(self, undo):
        if undo and QMessageBox.question(self, 'HelloOS', 'Przywrócić ustawienia zapisane przed aktualizacją?', QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.setEnabled(False)
        self.status.setText('Trwa przywracanie…' if undo else 'Trwa aktualizacja…')
        self.process.start(sys.executable, ['-I', str(ROOT / 'config/appearance.py')] + (['--undo'] if undo else []))

    def error(self, code):
        if code == QProcess.FailedToStart:
            self.setEnabled(True)
            self.status.setText('Nie udało się uruchomić instalatora.')

    def finished(self, code, exit_status):
        self.setEnabled(True)
        self.reset()
        output = bytes(self.process.readAllStandardOutput()).decode(errors='replace')
        if code or exit_status != QProcess.NormalExit:
            QMessageBox.warning(self, 'HelloOS', 'Nie ukończono operacji.\n' + output[-600:])
        else:
            self.status.setText('Gotowe. Wyloguj się i zaloguj ponownie, aby zobaczyć zmiany.')

    def closeEvent(self, event):
        if self.process.state() != QProcess.NotRunning:
            event.ignore()
        else:
            event.accept()

    def latest(self):
        self.check.setEnabled(False)
        self.status.setText('Sprawdzam wydania na GitHubie…')
        request = QNetworkRequest(QUrl('https://api.github.com/repos/' + REPO + '/releases/latest'))
        request.setRawHeader(b'User-Agent', b'HelloOS-Updater')
        reply = self.net.get(request)
        QTimer.singleShot(15000, reply.abort)

    def checked(self, reply):
        self.check.setEnabled(True)
        reply.deleteLater()
        try:
            tag = json.loads(bytes(reply.readAll()))['tag_name']
            if not re.fullmatch(r'helloos-\d+\.\d+\.\d+', tag):
                raise ValueError
            newer = subprocess.run(['dpkg','--compare-versions',tag[8:],'gt',VERSION]).returncode == 0
        except (ValueError, KeyError, TypeError):
            self.status.setText('Nie udało się sprawdzić wersji. Spróbuj ponownie później.')
            return
        if not newer:
            self.status.setText('Masz najnowszy pakiet HelloOS.')
            return
        self.status.setText('Dostępna wersja ' + tag[8:] + '. Zainstaluj nowy pakiet .deb, następnie zastosuj nową wersję.')
        if QMessageBox.question(self, 'HelloOS', 'Otworzyć opis zmian i pobieranie pakietu na GitHubie?') == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl('https://github.com/' + REPO + '/releases/tag/' + tag))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    lock = QLockFile(QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation) + '/helloos-update.lock')
    if os.geteuid() == 0 or not lock.tryLock(0):
        sys.exit('Uruchom jedną kopię jako zwykły użytkownik.')
    window = Update()
    window.show()
    sys.exit(app.exec_())
