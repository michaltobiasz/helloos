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
        "desktop": "Pulpit komputera", "opening": "Otwieram…", "title": "Ekran główny",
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
    "senior": ["internet", "documents", "notepad", "paint", "calculator", "videos", "pictures", "calendar", "shutdown"],
    "child": ["internet", "documents", "notepad", "paint", "scratch", "shutdown"],
    "all": ["internet", "documents", "notepad", "paint", "calculator",
            "videos", "pictures", "calendar", "shutdown"],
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


def fitted(p, rect, text, pixels, bold=True, ink="#10294b"):
    font = QFont("Noto Sans")
    font.setBold(bold)
    font.setPixelSize(max(1, pixels))
    metrics = QFontMetrics(font)
    ratio = min(1, rect.width()/max(1, metrics.horizontalAdvance(text)),
                rect.height()/max(1, metrics.height()))
    font.setPixelSize(max(1, int(pixels * ratio)))
    p.setFont(font)
    p.setPen(QColor(ink))
    p.drawText(rect, Qt.AlignCenter, text)


import json
from pathlib import Path
from PyQt5.QtCore import QUrl, QSettings, QSaveFile, QIODevice
from PyQt5.QtWidgets import (QListWidget, QListWidgetItem, QComboBox, QLineEdit,
    QFileDialog, QFormLayout, QMessageBox, QCheckBox, QAbstractItemView, QColorDialog)
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest

CONFIG = Path(CONFIG_DIR) / 'tiles.json'
T.update(calculator='Kalkulator' if LANG == 'pl' else 'Calculator',
         calendar='Kalendarz' if LANG == 'pl' else 'Calendar')
TILES.update(calculator=('accessories-calculator', '', lambda: first_available(
    ['gnome-calculator'], ['mate-calc'], ['galculator'], ['xcalc'],
    ['qalculate-gtk'])),
    calendar=('x-office-calendar', '', lambda: first_available(
        ['gnome-calendar'], ['orage'], ['zenity', '--calendar', '--title=Kalendarz'])))
ART['calculator'] = ('#4589ff','#2042a7','<rect x="14" y="4" width="72" height="92" rx="11"/><rect x="23" y="14" width="54" height="21" rx="4" fill="white"/>' + ''.join(f'<circle cx="{x}" cy="{y}" r="6" fill="white"/>' for x in (31,50,69) for y in (48,66,84)))
ART['calendar'] = ('#ff8368','#cf1951','<rect x="6" y="14" width="88" height="78" rx="12"/><rect x="12" y="36" width="76" height="50" rx="7" fill="white"/><path d="M30 7V20M70 7V20" stroke="#264278" stroke-width="8"/>' + ''.join(f'<circle cx="{x}" cy="{y}" r="6" fill="#264278"/>' for x in (30,50,70) for y in (52,71)))
PASTELS.update(calculator='#e2edff', calendar='#ffe7dd')


def defaults():
    return dict(columns=3, items=[dict(kind=k, name=T[k]) for k in ACTIVE])


def web_url(value):
    value = value.strip()
    if '://' not in value:
        value = 'https://' + value
    url = QUrl(value)
    if (url.isValid() and url.scheme() in ('https', 'http') and url.host()
            and not url.userInfo() and not url.host().startswith('-')):
        return bytes(url.toEncoded()).decode()
    return ''


def load_tiles():
    try:
        data = json.loads(CONFIG.read_text())
        items = data['items']
        if (data['columns'] in (2, 3, 4) and isinstance(items, list)
                and all(isinstance(i, dict) and isinstance(i.get('name'), str)
                        and i.get('kind') in (*TILES, 'web', 'app', 'file', 'folder')
                        and all(isinstance(i.get(k, ''), str) for k in ('target','icon','color'))
                        for i in items) and any(not i.get('hidden') for i in items)):
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return defaults()


def save_tiles(data):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode()
    file = QSaveFile(str(CONFIG))
    if not file.open(QIODevice.WriteOnly) or file.write(raw) != len(raw) or not file.commit():
        raise OSError(file.errorString())


def applications():
    found = {}
    for folder in ['/usr/share', '/usr/local/share', '/var/lib/flatpak/exports/share',
                   str(Path.home()/'.local/share'), str(Path.home()/'.local/share/flatpak/exports/share')]:
        for path in (Path(folder)/'applications').glob('*.desktop'):
            entry = QSettings(str(path), QSettings.IniFormat)
            entry.setIniCodec('UTF-8')
            entry.beginGroup('Desktop Entry')
            name = entry.value('Name[pl]') or entry.value('Name')
            if (isinstance(name, str) and entry.value('Type') == 'Application'
                    and str(entry.value('NoDisplay')).lower() != 'true'
                    and str(entry.value('Hidden')).lower() != 'true'):
                found[str(path)] = (name, str(entry.value('Icon', '')))
    return found


def command(item):
    kind, target = item['kind'], item.get('target', '')
    if kind == 'web':
        url = web_url(target)
        if url:
            return (browser() or ['xdg-open']) + [url]
    elif kind == 'app':
        if target in applications():
            return ['gio', 'launch', target]
    elif kind in ('file','folder'):
        path = Path(target)
        if path.is_absolute() and (path.is_dir() if kind == 'folder' else path.is_file()):
            return ['xdg-open', str(path)]
    elif kind in TILES and kind != 'shutdown':
        return TILES[kind][2]()


def icon_key(item):
    return {'web':'internet','folder':'documents','file':'notepad','app':'logo'}.get(item['kind'], item['kind'])


ART.update({
    'bank': ('#4d98ef','#173878','<path d="M5 31L50 5L95 31V36H5ZM12 41H25V79H12ZM43 41H57V79H43ZM75 41H88V79H75ZM6 83H94V94H6Z"/><circle cx="50" cy="24" r="6" fill="white"/>'),
    'mail': ('#359fff','#134eb3','<rect x="4" y="16" width="92" height="68" rx="12"/><path d="M9 24L50 56L91 24" fill="none" stroke="white" stroke-width="6"/>'),
    'weather': ('#ffd748','#fc8a12','<circle cx="37" cy="37" r="29"/><path d="M24 86A17 17 0 0 1 24 52A26 26 0 0 1 74 52A17 17 0 0 1 76 86Z" fill="#68caff" stroke="#2478bf" stroke-width="4"/>'),
    'news': ('#487595','#133956','<rect x="5" y="10" width="90" height="80" rx="10"/><path d="M19 26H81M19 73H81M57 44H81M57 58H81" stroke="white" stroke-width="6"/><rect x="16" y="40" width="31" height="22" fill="#ffc34c"/>'),
    'shopping': ('#ff9542','#d22453','<path d="M12 30H88L94 91H6Z"/><path d="M32 43V26A18 18 0 0 1 68 26V43" fill="none" stroke="#512a76" stroke-width="7"/>')
})
GALLERY = dict(internet='Internet',bank='Bank',mail='Poczta',weather='Pogoda',
               news='Wiadomości',shopping='Zakupy',documents='Dokumenty',pictures='Zdjęcia',
               videos='Filmy',notepad='Notatnik',calendar='Kalendarz',calculator='Kalkulator',
               paint='Paint',help='Pomoc',logo='HelloOS',scratch='Scratch',shutdown='Zasilanie')

SITE = '@site'


def selected_icon(item):
    if item.get('icon'):
        return item['icon']
    if item['kind'] == 'web' and item['name'].strip().casefold() not in ('internet','google'):
        return SITE
    return icon_key(item)


def scaled_icon(pix, site=False):
    if pix.isNull() or (site and min(pix.width(),pix.height()) < 64):
        return QIcon(illustration('internet',256))
    return QIcon(pix.scaled(256,256,Qt.KeepAspectRatio,Qt.SmoothTransformation))


def site_cache(target):
    import hashlib
    url = QUrl(web_url(target))
    url.setPath('/favicon.ico')
    url.setQuery('')
    url.setFragment('')
    cache = Path(CONFIG_DIR)/'icons'/(hashlib.sha256(bytes(url.toEncoded())).hexdigest()+'.png')
    return url, cache


def picture(item):
    icon = selected_icon(item)
    if icon == SITE:
        _, cache = site_cache(item.get('target',''))
        return scaled_icon(QPixmap(str(cache)), True)
    if icon in ART:
        return QIcon(illustration(icon, 256))
    result = QIcon(icon) if os.path.isabs(icon) else QIcon.fromTheme(icon)
    pix = result.pixmap(256)
    if not pix.isNull():
        return scaled_icon(pix)
    return QIcon(illustration(icon_key(item), 256))


class TileForm(QDialog):
    def __init__(self, parent, item):
        super().__init__(parent)
        self.setWindowTitle('Ustawienia kafelka')
        self.resize(600, 390)
        form = QFormLayout(self)
        self.kind = QComboBox()
        for key, label in [('web','Strona internetowa'),('app','Aplikacja'),('folder','Folder'),('file','Plik')]:
            self.kind.addItem(label, key)
        for key in TILES:
            self.kind.addItem(T[key], key)
        self.kind.setCurrentIndex(self.kind.findData(item['kind']))
        form.addRow('Rodzaj', self.kind)
        self.name = QLineEdit(item['name'])
        self.name.setMaxLength(40)
        form.addRow('Podpis', self.name)
        self.target = QLineEdit(item.get('target',''))
        self.target.setPlaceholderText('np. https://www.onet.pl')
        self.browse = QPushButton('Wybierz…')
        self.browse.clicked.connect(self.pick)
        row = QHBoxLayout()
        row.addWidget(self.target)
        row.addWidget(self.browse)
        self.address = QLabel()
        form.addRow(self.address, row)
        self.apps = QComboBox()
        self.installed = applications()
        for path, (name, icon) in sorted(self.installed.items(), key=lambda pair: pair[1][0].lower()):
            self.apps.addItem(QIcon.fromTheme(icon), name, path)
        self.apps.setCurrentIndex(self.apps.findData(self.target.text()))
        self.apps.activated.connect(lambda: self.name.setText(self.apps.currentText()))
        form.addRow(self.apps)
        self.original = selected_icon(item)
        self.original_target = item.get('target','')
        self.icon = self.original
        self.color = item.get('color','')
        self.gallery = QComboBox()
        self.gallery.setIconSize(QSize(36,36))
        self.gallery.setMaxVisibleItems(7)
        self.gallery.setStyleSheet("QComboBox {combobox-popup: 0;}")
        self.gallery.addItem(picture(item),'Zachowaj dotychczasową ikonę', 'keep')
        self.gallery.addItem('Pobierz logo strony', SITE)
        self.gallery.addItem('Wybierz obraz z dysku…','disk')
        self.gallery.insertSeparator(3)
        for key,label in GALLERY.items():
            self.gallery.addItem(QIcon(illustration(key,80)), label, key)
        self.gallery.activated.connect(self.select_icon)
        form.addRow('Ikona',self.gallery)
        self.bg = QPushButton('Kolor tła')
        self.bg.clicked.connect(self.pick_bg)
        form.addRow('Wygląd',self.bg)
        self.hidden = QCheckBox('Ukryj ten kafelek')
        self.hidden.setChecked(bool(item.get('hidden')))
        form.addRow(self.hidden)
        self.tip = QLabel('Jeśli logo strony jest za małe lub niedostępne, pojawi się globus.')
        self.tip.setWordWrap(True)
        form.addRow(self.tip)
        row = QHBoxLayout()
        for label, fn in [('Anuluj', self.reject), ('Gotowe', self.finish)]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            row.addWidget(button)
        form.addRow(row)
        self.kind.currentIndexChanged.connect(self.changed)
        self.changed(initial=True)

    def changed(self, index=None, initial=False):
        k = self.kind.currentData()
        if not initial:
            self.target.clear()
            self.apps.setCurrentIndex(-1)
            self.name.setText(T.get(k,''))
            self.color = ''
        self.address.setText('Adres' if k == 'web' else 'Ścieżka' if k in ('file','folder') else '')
        self.target.setVisible(k in ('web','file','folder'))
        self.browse.setVisible(k in ('file','folder'))
        self.apps.setVisible(k == 'app')
        self.gallery.model().item(1).setEnabled(k == 'web')
        self.bg.setStyleSheet('background:'+ (self.color or PASTELS.get(k,'#e5f4ff')))
        self.select_icon(self.gallery.currentIndex(), initial=True)

    def select_icon(self, index, initial=False):
        choice = self.gallery.itemData(index)
        if choice == 'disk':
            if not initial:
                path = QFileDialog.getOpenFileName(self,'Ikona', '', 'Obrazy (*.png *.jpg *.jpeg *.ico *.webp *.svg)')[0]
                if not path or QIcon(path).pixmap(128).isNull():
                    self.gallery.setCurrentIndex(self.last_index)
                    return
                self.icon = path
                self.gallery.setItemIcon(index,QIcon(path))
                self.gallery.setItemText(index,Path(path).name)
        else:
            self.icon = self.original if choice == 'keep' else choice
            if self.icon == SITE and (self.kind.currentData() != 'web' or (choice == 'keep' and self.original_target != self.target.text())):
                _, cache = site_cache(self.original_target)
                pix = QPixmap(str(cache))
                self.icon = str(cache) if min(pix.width(),pix.height()) >= 64 else 'internet'
                self.gallery.setCurrentIndex(0)
        self.last_index = self.gallery.currentIndex()
        self.tip.setVisible(self.icon == SITE)

    def pick(self):
        path = (QFileDialog.getExistingDirectory(self,'Folder') if self.kind.currentData() == 'folder'
                else QFileDialog.getOpenFileName(self,'Plik')[0])
        if path:
            self.target.setText(path)
            self.name.setText(Path(path).name)

    def pick_bg(self):
        color = QColorDialog.getColor(QColor(self.color or '#e5f4ff'), self)
        if color.isValid():
            self.color = color.name()
            self.bg.setStyleSheet('background:'+self.color+';color:'+('white' if color.lightness()<135 else 'black'))

    def finish(self):
        k = self.kind.currentData()
        target = self.apps.currentData() if k == 'app' else self.target.text().strip()
        if k == 'web':
            target = web_url(target)
        if k in ('web','app','file','folder') and not target:
            QMessageBox.warning(self,'Kafelek','Podaj poprawny adres lub wybierz element.')
            return
        name = self.name.text().strip() or QUrl(target).host()
        if not name:
            QMessageBox.warning(self,'Kafelek','Wpisz podpis.')
            return
        if self.gallery.currentData() == 'keep' and self.icon == SITE and target != self.original_target:
            _, old_cache = site_cache(self.original_target)
            pix = QPixmap(str(old_cache))
            self.icon = str(old_cache) if min(pix.width(),pix.height()) >= 64 else 'internet'
        self.item = dict(kind=k, name=name, target=target, color=self.color,
                         icon=self.icon, hidden=self.hidden.isChecked())
        if k == 'app' and self.icon == 'logo' and self.gallery.currentData() == 'keep':
            self.item['icon'] = self.installed[target][1]
        self.accept()


class Editor(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Dostosuj ekran główny')
        self.setStyleSheet('QDialog{background:#edf7ff} QPushButton,QComboBox,QLineEdit{padding:6px} QListWidget::item{padding:5px}')
        self.setFont(QFont('Noto Sans', 12))
        self.resize(740, min(740, parent.height()-60))
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel('Układ • kolumny × wiersze'))
        self.cols = QComboBox()
        self.cols.addItems(['2 × 3','3 × 3','4 × 3'])
        top.addWidget(self.cols)
        layout.addLayout(top)
        layout.addWidget(QLabel('Przeciągnij, aby zmienić kolejność. Kliknij dwukrotnie, aby edytować.'))
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.list = QListWidget()
        self.list.setIconSize(QSize(34,34))
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.itemDoubleClicked.connect(lambda: self.edit(False))
        body.addWidget(self.list, 1)
        side = QVBoxLayout()
        body.addLayout(side)
        bottom = QHBoxLayout()
        layout.addLayout(bottom)
        for where, title, action in [
                (side,'+ Dodaj kafelek',lambda: self.edit(True)),
                (side,'Edytuj',lambda: self.edit(False)),
                (side,'Ukryj / pokaż',self.toggle),
                (side,'Usuń',lambda: (self.list.takeItem(self.list.currentRow()), self.refresh())),
                (bottom,'Przywróć domyślne',lambda: self.fill(defaults())),
                (bottom,'Anuluj',self.reject),(bottom,'Zapisz',self.save)]:
            button = QPushButton(title)
            button.clicked.connect(action)
            where.addWidget(button)
        side.addStretch()
        self.count = QLabel()
        side.addWidget(self.count)
        self.cols.currentIndexChanged.connect(self.refresh)
        self.fill(load_tiles())

    def refresh(self):
        count = sum(not it.get('hidden') for it in self.items())
        self.count.setText(f'Widoczne  {count} / {3*(2+self.cols.currentIndex())}')

    def items(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def fill(self, data):
        self.list.clear()
        self.cols.setCurrentIndex(data['columns']-2)
        for item in data['items']:
            self.put(item)
        self.list.setCurrentRow(0)
        self.refresh()

    def put(self, item, row=None):
        if row is None:
            row = QListWidgetItem(self.list)
        row.setData(Qt.UserRole, item)
        row.setText(item['name'] + ('   (ukryty)' if item.get('hidden') else ''))
        row.setIcon(picture(item))
        self.list.setCurrentItem(row)
        self.refresh()

    def toggle(self):
        row = self.list.currentItem()
        if row:
            item = row.data(Qt.UserRole)
            item['hidden'] = not item.get('hidden')
            self.put(item,row)

    def edit(self, new):
        row = None if new else self.list.currentItem()
        if not new and not row:
            return
        dialog = TileForm(self, dict(kind='web',name='') if new else row.data(Qt.UserRole))
        if dialog.exec_():
            self.put(dialog.item,row)

    def save(self):
        data = dict(columns=self.cols.currentIndex()+2, items=self.items())
        if not 1 <= sum(not i.get('hidden') for i in data['items']) <= data['columns']*3:
            QMessageBox.warning(self,'Układ','Zostaw co najmniej jeden kafelek. Jeśli brakuje miejsca, ukryj część kafelków lub wybierz większy układ.')
            return
        try:
            save_tiles(data)
        except OSError as error:
            QMessageBox.warning(self,'Zapis',str(error))
            return
        self.accept()


class Tile(QPushButton):
    def __init__(self, key, icon):
        super().__init__(T[key])
        self.color = PASTELS[key]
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
        bg = QColor(self.color if self.isEnabled() else "#dce6ee")
        p.setBrush(bg.darker(110) if self.isDown() else bg)
        p.drawRoundedRect(box, radius, radius)
        size = min(int(h*.57), w//2, 184)
        self.picture.paint(p, (w-size)//2, h//12, size, size)
        fitted(p, QRect(14, int(h*.64), w-28, int(h*.27)), self.text(), min(44, h//6), ink="white" if bg.lightness()<135 else "#10294b")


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
            "QPushButton{background:#075ca9;color:white;border:2px solid #064885;border-radius:14px;}"
            "QPushButton:hover,QPushButton:focus{background:#003e79;border:4px solid #fff;}")
        self.edit = QPushButton('⚙  Ustawienia' if LANG == 'pl' else '⚙  Settings', self)
        self.edit.setStyleSheet("QPushButton{background:#edf7ff;color:#163f61;border:1px solid #7396b5;border-radius:10px;} QPushButton:hover,QPushButton:focus{background:white;border:2px solid #075ca9}")
        self.edit.setCursor(Qt.PointingHandCursor)
        self.edit.clicked.connect(self.settings)
        self.network = QNetworkAccessManager(self)
        self.grid = QGridLayout(self)
        self.grid.setSpacing(12)
        self.rebuild()
        self.update_clock()
        timer = QTimer(self)
        timer.timeout.connect(self.update_clock)
        timer.start(1000)

    def settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.edit.text())
        dialog.setFont(QFont("Noto Sans", 14))
        layout = QVBoxLayout(dialog)
        for label, fn in [("Dostosuj ekran główny" if LANG == "pl" else "Customize home", dialog.accept),
                          ("Wróć" if LANG == "pl" else "Back", dialog.reject)]:
            button = QPushButton(label)
            button.setMinimumSize(320,56)
            button.clicked.connect(fn)
            layout.addWidget(button)
        if dialog.exec_():
            self.customize()

    def customize(self):
        if Editor(self).exec_():
            self.rebuild()

    def rebuild(self):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        data = load_tiles()
        cols = data['columns']
        visible = [i for i in data['items'] if not i.get('hidden')][:cols*3]
        for col in range(4):
            self.grid.setColumnStretch(col, int(col < cols))
        for row in range(3):
            self.grid.setRowStretch(row, int(row*cols < len(visible)))
        for i, item in enumerate(visible):
            key = item['kind']
            tile = Tile(icon_key(item), '')
            tile.picture = picture(item)
            tile.setText(item['name'])
            tile.color = item.get('color') or PASTELS.get(key,'#e1f1ff')
            if key == 'shutdown':
                tile.clicked.connect(self.shut_down)
            else:
                tile.clicked.connect(lambda _, t=tile, it=item: self.launch(t, lambda: command(it), it['name']))
            self.grid.addWidget(tile, i//cols, i%cols)
            if key == 'web' and selected_icon(item) == SITE and web_url(item.get('target','')):
                self.favicon(tile, item['target'])

    def favicon(self, tile, target):
        url, cache = site_cache(target)
        if cache.is_file():
            return
        req = QNetworkRequest(url)
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.ManualRedirectPolicy)
        reply = self.network.get(req)
        reply.setReadBufferSize(524289)
        reply.readyRead.connect(lambda: reply.abort() if reply.bytesAvailable()>524288 else None)
        timer = QTimer(reply)
        timer.setSingleShot(True)
        timer.timeout.connect(reply.abort)
        timer.start(5000)

        def done():
            reply.deleteLater()
            if reply.error() or reply.attribute(QNetworkRequest.HttpStatusCodeAttribute) != 200:
                return
            raw = bytes(reply.readAll())
            pix = QPixmap()
            if not (pix.loadFromData(raw,'ICO') or pix.loadFromData(raw,'PNG')):
                return
            try:
                cache.parent.mkdir(parents=True,exist_ok=True)
                pix.save(str(cache),'PNG')
            except OSError:
                pass
            if tile in self.findChildren(Tile):
                tile.picture = scaled_icon(pix, True)
                tile.update()
        reply.finished.connect(done)

    def resizeEvent(self, event):
        w, h = self.width(), self.height()
        pad = max(10, w//30)
        self.header = h//5
        self.grid.setContentsMargins(pad, self.header, pad, h//32)
        self.desktop.setGeometry(w-pad-w*27//100, h//55, w*27//100, h//12)
        font = QFont("Noto Sans", -1, QFont.Bold)
        font.setPixelSize(max(12, min(w//50, h//32)))
        self.desktop.setFont(font)
        self.desktop.setIconSize(QSize(h//26, h//26))
        self.edit.setGeometry(w-pad-w*15//100, h//9, w*15//100, h//17)
        font.setPixelSize(max(11,min(w//65,h//40)))
        self.edit.setFont(font)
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
            if tile not in self.findChildren(Tile):
                return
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
