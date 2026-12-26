#!/usr/bin/env python3
"""HelloOS start screen: big buttons, a clock, nothing else.

For seniors and for children learning to use a computer. The set of buttons
depends on the profile chosen by install.sh (see PROFILES below). The language
follows the system language (Polish or English); set HELLOOS_LANG=pl|en to
force one.

Runs full screen after login. When a program (e.g. the browser) is closed,
the user lands back on this screen.
"""

import os
import shutil
import subprocess
import sys

from PyQt5.QtCore import QSize, QDate, QLocale, QRect, Qt, QTime, QTimer
from PyQt5.QtGui import QFont, QIcon, QPainter, QPainterPath, QColor, QPen, QLinearGradient, QFontMetrics, QPixmap
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

SOCKET_NAME = "helloos-start-" + str(os.getuid())
LOCK_MS = 4000  # after a click the tile waits, so five windows don't open at once
CONFIG_DIR = os.path.expanduser("~/.config/helloos")

BACKGROUND = "#edf7ff"
TEXT = "#10294b"

# --- Language ---------------------------------------------------------------

TEXTS = {
    "pl": {
        "internet": "Internet", "documents": "Dokumenty", "notepad": "Notatnik",
        "paint": "Paint", "scratch": "Scratch", "videos": "Filmy",
        "pictures": "Zdjęcia", "help": "Pomoc zdalna", "shutdown": "Wyłącz komputer",
        "desktop": "Zwykły pulpit", "opening": "Otwieram…", "title": "Ekran startowy",
        "yes": "Tak", "no": "Nie", "turn_off": "Wyłącz",
        "confirm_shutdown": "Czy na pewno wyłączyć komputer?",
        "not_installed": "Program „{}” nie jest zainstalowany.\nPoproś kogoś o pomoc.",
        "failed": "Nie udało się otworzyć: {}.",
    },
    "en": {
        "internet": "Internet", "documents": "Documents", "notepad": "Notepad",
        "paint": "Paint", "scratch": "Scratch", "videos": "Videos",
        "pictures": "Pictures", "help": "Remote help", "shutdown": "Shut down",
        "desktop": "Desktop", "opening": "Opening…", "title": "Start screen",
        "yes": "Yes", "no": "No", "turn_off": "Shut down",
        "confirm_shutdown": "Do you really want to shut down the computer?",
        "not_installed": "“{}” is not installed.\nAsk someone for help.",
        "failed": "Could not open: {}.",
    },
}


def detect_language():
    forced = os.environ.get("HELLOOS_LANG", "")
    if forced in TEXTS:
        return forced
    return "pl" if QLocale.system().name().startswith("pl") else "en"


LANG = detect_language()
T = TEXTS[LANG]
LOCALE = QLocale(QLocale.Polish, QLocale.Poland) if LANG == "pl" else QLocale(QLocale.English)

# --- Actions ----------------------------------------------------------------


def xdg_folder(kind, fallback):
    """The user's folder (Documents, Pictures…) in the system language."""
    try:
        result = subprocess.run(
            ["xdg-user-dir", kind], capture_output=True, text=True, timeout=3
        ).stdout.strip()
        if result and result != os.path.expanduser("~"):
            return result
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.expanduser(fallback)


def first_available(*commands):
    """The first command whose program is installed."""
    for command in commands:
        if shutil.which(command[0]):
            return command
    return None


def browser():
    return first_available(
        ["google-chrome-stable", "--force-device-scale-factor=1.25"],
        ["google-chrome", "--force-device-scale-factor=1.25"],
        ["chromium", "--force-device-scale-factor=1.25"],
        ["chromium-browser", "--force-device-scale-factor=1.25"],
        ["firefox"],
    )


def open_folder(kind, fallback):
    path = xdg_folder(kind, fallback)
    os.makedirs(path, exist_ok=True)
    return first_available(["thunar", path], ["nemo", path], ["xdg-open", path])


def remote_help():
    return first_available(["rustdesk"])


def notepad():
    return first_available(["xed"], ["mousepad"], ["gedit"])


def flatpak_installed(app_id):
    return bool(shutil.which("flatpak")) and subprocess.run(
        ["flatpak", "info", app_id], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode == 0


def paint():
    if shutil.which("pinta"):
        return ["pinta"]
    if flatpak_installed("com.github.PintaProject.Pinta"):
        return ["flatpak", "run", "com.github.PintaProject.Pinta"]
    return first_available(["drawing"], ["tuxpaint"], ["kolourpaint"])


def scratch():
    # TurboWarp is Scratch that works offline; otherwise Scratch in the browser.
    if flatpak_installed("org.turbowarp.TurboWarp"):
        return ["flatpak", "run", "org.turbowarp.TurboWarp"]
    command = browser()
    return command + ["https://scratch.mit.edu/projects/editor/"] if command else None


# key: (theme icon, colour, action) — None as action means "shut down"
TILES = {
    "internet": ("web-browser", "#1565C0", browser),
    "documents": ("folder-documents", "#2E7D32", lambda: open_folder("DOCUMENTS", "~/Documents")),
    "notepad": ("accessories-text-editor", "#455A64", notepad),
    "paint": ("applications-graphics", "#C2185B", paint),
    "scratch": ("applications-development", "#EF6C00", scratch),
    "videos": ("folder-videos", "#6A1B9A", lambda: open_folder("VIDEOS", "~/Videos")),
    "pictures": ("folder-pictures", "#AD1457", lambda: open_folder("PICTURES", "~/Pictures")),
    "help": ("preferences-desktop-remote-desktop", "#00838F", remote_help),
    "shutdown": ("system-shutdown", "#B71C1C", None),
}

# The profile is chosen by install.sh (--profile) and stored in ~/.config/helloos/profile
PROFILES = {
    "senior": ["internet", "documents", "videos", "pictures", "help", "shutdown"],
    "child": ["internet", "documents", "notepad", "paint", "scratch", "shutdown"],
    "all": ["internet", "documents", "notepad", "paint", "scratch",
            "videos", "pictures", "help", "shutdown"],
}
PROFILE_ALIASES = {"dziecko": "child", "wszystko": "all"}


def load_profile():
    try:
        with open(os.path.join(CONFIG_DIR, "profile"), encoding="utf-8") as f:
            name = f.read().strip()
    except OSError:
        name = ""
    name = PROFILE_ALIASES.get(name, name)
    return PROFILES.get(name, PROFILES["all"])


ACTIVE = load_profile()


# --- Interface --------------------------------------------------------------


class BigQuestion(QDialog):
    """A dialog with a big question and two big buttons."""

    def __init__(self, parent, question, yes=None, no=None, ok_only=False):
        super().__init__(parent)
        self.setWindowTitle(" ")
        self.setModal(True)
        self.setStyleSheet(f"background:{BACKGROUND}; color:{TEXT};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(32)

        label = QLabel(question)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignCenter)
        label.setFont(QFont("Sans", 26, QFont.Bold))
        layout.addWidget(label)

        buttons = QHBoxLayout()
        buttons.setSpacing(32)
        if ok_only:
            buttons.addWidget(self._button("OK", "#1565C0", self.accept))
        else:
            # "No" comes first and has focus, so Enter never shuts down by accident.
            buttons.addWidget(self._button(no or T["no"], "#546E7A", self.reject))
            buttons.addWidget(self._button(yes or T["yes"], "#B71C1C", self.accept))
        layout.addLayout(buttons)
        self.setMinimumWidth(640)

    @staticmethod
    def _button(text, colour, action):
        b = QPushButton(text)
        b.setFont(QFont("Sans", 24, QFont.Bold))
        b.setMinimumSize(220, 100)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(
            f"QPushButton{{background:{colour}; color:white; border-radius:16px;}}"
            "QPushButton:focus{border:5px solid #FFD600;}"
        )
        b.clicked.connect(action)
        return b


# Small vector illustrations, rendered locally even without an icon theme.
ART = {
    "logo": ("#16c5da", "#0066a1", '<rect x="7" y="7" width="86" height="86" rx="23"/><path d="M22 46L50 22L78 46V73Q78 79 72 79H28Q22 79 22 73Z M39 60Q50 72 61 60" fill="none" stroke="white" stroke-width="5"/><circle cx="40" cy="49" r="3" fill="white"/><circle cx="60" cy="49" r="3" fill="white"/>'),
    "internet": ("#47caff", "#1354ca", '<circle cx="50" cy="50" r="44"/><g stroke="white" stroke-width="3" fill="none"><ellipse cx="50" cy="50" rx="21" ry="43"/><path d="M50 7V93M7 50H93M15 25Q50 36 85 25M15 75Q50 64 85 75"/></g>'),
    "documents": ("#ffde53", "#ff9300", '<path fill="#ed880e" d="M5 84V23Q5 13 14 13H40L50 23H87Q95 23 95 33V84Z"/><rect x="12" y="30" width="76" height="40" rx="4" fill="white"/><rect x="4" y="37" width="92" height="49" rx="9"/>'),
    "notepad": ("#56afff", "#2654bf", '<rect x="14" y="12" width="73" height="82" rx="12"/><rect x="20" y="17" width="60" height="69" rx="7" fill="white"/><path d="M32 39H68M32 52H68M32 65H57" stroke="#52a7ed" stroke-width="4"/><path d="M32 8V23M50 8V23M68 8V23" stroke="#16468d" stroke-width="6"/>'),
    "paint": ("#ffffff", "#ccb9f2", '<path d="M74 72Q68 57 84 54C110 49 90 2 47 10C-16 20 1 101 59 90Q84 88 74 72" stroke="#9e89cf" stroke-width="2"/>' + ''.join(f'<circle cx="{x}" cy="{y}" r="9" fill="#{c}"/>' for x,y,c in [(48,26,"ff4758"),(26,41,"ffb510"),(29,66,"26b082"),(70,30,"2199ff")]) + '<path d="M55 68L90 12" stroke="#1966c3" stroke-width="10"/><path d="M58 60Q43 56 41 83Q70 79 58 60" fill="#a15224"/>'),
    "scratch": ("#ffc138", "#f87509", ''.join(f'<rect x="{x}" y="{y}" width="69" height="26" rx="7"/>' for x,y in [(9,7),(23,37),(9,67)])+'<path d="M37 13L51 20L37 27ZM37 73L51 80L37 87Z" fill="white"/><path d="M63 45A8 8 0 1 0 64 54M64 40V47H57" fill="none" stroke="white" stroke-width="3"/>'),
    "videos": ("#b58aff", "#5720d6", '<rect x="5" y="17" width="90" height="66" rx="17"/><path d="M40 31L70 50L40 69Z" fill="white"/>'),
    "pictures": ("#5ccaff", "#207ade", '<rect x="6" y="13" width="88" height="74" rx="12" stroke="white" stroke-width="5"/><circle cx="69" cy="34" r="11" fill="#ffdc41"/><path d="M9 65L33 41L58 65L74 52L91 68V79H9" fill="#38b971"/>'),
    "help": ("#16cfbf", "#007779", '<rect x="5" y="9" width="90" height="72" rx="12"/><path d="M50 81V91M31 91H69" stroke="#265573" stroke-width="7"/><path d="M27 51V44A23 23 0 0 1 73 44V55Q73 68 53 68" fill="none" stroke="white" stroke-width="5"/><path d="M30 43V55M70 43V55" stroke="white" stroke-width="10"/>'),
    "shutdown": ("#ff656a", "#c8112e", '<circle cx="50" cy="50" r="44"/><path d="M50 21V49M33 31A26 26 0 1 0 67 31" fill="none" stroke="white" stroke-width="8"/>'),
}
PASTELS = dict(zip(TILES, ["#d9efff","#fff0ca","#d9f7ed","#eae6ff","#ffe6cd",
                           "#ede5ff","#d6f5ff","#cff5ef","#ffe0e4"]))


def illustration(key, size):
    a, b, body = ART[key]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 100 100">'
           f'<defs><linearGradient id="g" x2="0%" y2="100%"><stop stop-color="{a}"/>'
           f'<stop offset="1" stop-color="{b}"/></linearGradient></defs>'
           f'<g stroke-linecap="round" fill="url(#g)">{body}</g></svg>')
    pix = QPixmap()
    pix.loadFromData(svg.encode(), "SVG")
    return pix


def landscape(p, width, height):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(width / 1600, height / 900)
    sky = QLinearGradient(0, 0, 0, 900)
    sky.setColorAt(0, QColor("#e6f6ff"))
    sky.setColorAt(1, QColor("#97dfff"))
    p.fillRect(0, 0, 1600, 900, sky)
    for i, colour in enumerate(("#73ceef", "#40cacc", "#119fae", "#147fc0", "#145599")):
        y = 540 + i * 71
        path = QPainterPath()
        path.moveTo(0, y)
        path.cubicTo(420, y-180, 770, y+330, 1600, y-105+i*14)
        path.lineTo(1600, 900)
        path.lineTo(0, 900)
        p.fillPath(path, QColor(colour))
    p.restore()


def fitted(p, rect, text, pixels, bold=True):
    font = QFont("Noto Sans")
    font.setBold(bold)
    font.setPixelSize(max(1, pixels))
    metrics = QFontMetrics(font)
    ratio = min(1, rect.width()/max(1, metrics.horizontalAdvance(text)),
                rect.height()/max(1, metrics.height()))
    font.setPixelSize(max(1, int(pixels * ratio)))
    p.setFont(font)
    p.setPen(QColor("#10294b"))
    p.drawText(rect, Qt.AlignCenter, text)


class Tile(QPushButton):
    def __init__(self, key, icon):
        super().__init__(T[key])
        self.key = key
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setCursor(Qt.PointingHandCursor)
        pic = illustration(key, 320)
        self.picture = QIcon(pic) if not pic.isNull() else QIcon.fromTheme(icon)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        box = self.rect().adjusted(4, 4, -4, -8)
        radius = min(26, h // 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(19, 62, 100, 40))
        p.drawRoundedRect(box.translated(0, 5), radius, radius)
        active = self.hasFocus() or self.underMouse()
        p.setPen(QPen(QColor("#005ea8" if active else "#ffffff"), 4 if active else 2))
        bg = QColor(PASTELS[self.key] if self.isEnabled() else "#dce6ee")
        p.setBrush(bg.darker(110) if self.isDown() else bg)
        p.drawRoundedRect(box, radius, radius)
        size = min(int(h*.57), w//2, 184)
        self.picture.paint(p, (w-size)//2, h//12, size, size)
        fitted(p, QRect(14, int(h*.64), w-28, int(h*.27)), self.text(), min(44, h//6))


class StartScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(T["title"])
        self.logo = illustration("logo", 256)
        self.setWindowIcon(QIcon(self.logo))
        self.desktop = QPushButton(T["desktop"], self)
        self.desktop.setCursor(Qt.PointingHandCursor)
        self.desktop.clicked.connect(self.showMinimized)
        self.desktop.setIcon(QIcon.fromTheme("computer"))
        self.desktop.setStyleSheet(
            "QPushButton{background:white;color:#10294b;border:2px solid #2279ba;border-radius:14px;}"
            "QPushButton:hover,QPushButton:focus{background:#d6edff;border:4px solid #005ea8;}")
        self.grid = QGridLayout(self)
        self.grid.setSpacing(12)
        for i, key in enumerate(ACTIVE):
            icon, _, action = TILES[key]
            tile = Tile(key, icon)
            if action is None:
                tile.clicked.connect(self.shut_down)
            else:
                tile.clicked.connect(
                    lambda _=False, t=tile, a=action, n=T[key]: self.launch(t, a, n))
            self.grid.addWidget(tile, i // 3, i % 3)
        self.update_clock()
        timer = QTimer(self)
        timer.timeout.connect(self.update_clock)
        timer.start(1000)

    def resizeEvent(self, event):
        w, h = self.width(), self.height()
        pad = max(10, w//30)
        self.header = h//5
        self.grid.setContentsMargins(pad, self.header, pad, h//32)
        self.desktop.setGeometry(w-pad-w//4, h//19, w//4, h//11)
        font = QFont("Noto Sans", -1, QFont.Bold)
        font.setPixelSize(max(12, min(w//42, h//27)))
        self.desktop.setFont(font)
        self.desktop.setIconSize(QSize(h//26, h//26))
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        landscape(p, w, h)
        size = min(w//14, h//8)
        x = max(10, w//30)
        p.drawPixmap(x, (self.header-size)//2, size, size, self.logo)
        fitted(p, QRect(x+size, 0, w//6, self.header), "HelloOS", min(w//27, h//14))
        fitted(p, QRect(w//3, 0, w//3, h//8), self.clock, h//10)
        fitted(p, QRect(w*3//10, h//8, w*4//10, h//16), self.date, h//26)

    def update_clock(self):
        self.clock = QTime.currentTime().toString("HH:mm")
        text = LOCALE.toString(QDate.currentDate(),
                               "dddd, d MMMM yyyy" if LANG == "pl" else "dddd, MMMM d, yyyy")
        self.date = text[:1].upper() + text[1:]
        self.update()

    def launch(self, tile, action, name):
        command = action()
        if not command:
            BigQuestion(self, T["not_installed"].format(name), ok_only=True).exec_()
            return
        try:
            subprocess.Popen(command, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            BigQuestion(self, T["failed"].format(name), ok_only=True).exec_()
            return
        tile.setEnabled(False)
        tile.setText(T["opening"])

        def restore():
            tile.setEnabled(True)
            tile.setText(name)

        QTimer.singleShot(LOCK_MS, restore)

    def shut_down(self):
        if BigQuestion(self, T["confirm_shutdown"],
                       yes=T["turn_off"]).exec_() == QDialog.Accepted:
            subprocess.Popen(["systemctl", "poweroff"])

    def bring_to_front(self):
        self.showFullScreen()
        self.raise_()
        self.activateWindow()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("HelloOS")

    # Single instance: a second launch only brings the first one to the front.
    socket = QLocalSocket()
    socket.connectToServer(SOCKET_NAME)
    if socket.waitForConnected(300):
        socket.write(b"show")
        socket.waitForBytesWritten(300)
        return 0

    QLocalServer.removeServer(SOCKET_NAME)
    server = QLocalServer()
    server.listen(SOCKET_NAME)

    window = StartScreen()
    server.newConnection.connect(
        lambda: (server.nextPendingConnection(), window.bring_to_front()))

    if "--window" in sys.argv or "--okno" in sys.argv:  # for testing
        window.resize(1280, 800)
        window.show()
    else:
        window.showFullScreen()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
