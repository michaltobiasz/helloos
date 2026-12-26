"""Check the installed package in a throwaway HOME and D-Bus session."""
import sys
import subprocess
import json
from pathlib import Path
import shutil
import time

sys.path.insert(0, '/usr/share/helloos-update')
from update import Update, QApplication, QMessageBox, BACKUP, STATE, ROOT

home = Path.home()
auto = home / '.config/autostart/helloos-start.desktop'
auto.parent.mkdir(parents=True, exist_ok=True)
original = ROOT / 'config/helloos-start.desktop'
shutil.copyfile(original, auto)
profile = home / '.config/helloos/profile'
profile.parent.mkdir(parents=True, exist_ok=True)
profile.write_text('senior')
def xf(*args):
    return subprocess.check_output(["xfconf-query", "-c", "xfce4-panel", "-p", "/plugins/plugin-12" + args[0], *args[1:]], text=True).strip()


xf("", "-n", "-t", "string", "-s", "whiskermenu")
xf("/menu-height", "-n", "-t", "int", "-s", "500")
xf("/favorites", "-n", "-a", "-t", "string", "-s", "firefox.desktop", "-t", "string", "-s", "custom.desktop")
apps = home / ".local/share/applications"
apps.mkdir(parents=True, exist_ok=True)
(apps / "google-chrome.desktop").touch()
style = home / ".config/gtk-3.0/gtk.css"
style.parent.mkdir(parents=True, exist_ok=True)
style.write_text("/* custom */")
app = QApplication([])
w = Update()
w.show()
errors = []
QMessageBox.warning = lambda *args: errors.append(args[-1])
QMessageBox.question = lambda *args: QMessageBox.Yes


def click(button):
    assert button.isEnabled()
    button.click()
    deadline = time.monotonic() + 30
    while not w.isEnabled() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.02)
    assert not errors, errors
    assert w.isEnabled()
    assert profile.read_text() == 'senior'


click(w.apply)
assert BACKUP.is_file() and (STATE / 'waves.png').is_file()
assert str(STATE / 'helloos_start.py') in auto.read_text()
assert (STATE / 'helloos_start.py').read_bytes() == (ROOT / 'start-screen/helloos_start.py').read_bytes()
assert xf("/menu-height") == "760"
assert xf("/position-commands-alternate") == "true"
assert xf("/show-command-shutdown") == "true"
assert "#whiskermenu-window" in style.read_text()
assert xf("/button-title") == "Start"
assert "google-chrome.desktop" in xf("/favorites")
assert "firefox.desktop" not in xf("/favorites")
assert (STATE / "power.png").is_file()
click(w.undo)
assert xf("/menu-height") == "500"
assert style.read_text() == "/* custom */"
assert "firefox.desktop" in xf("/favorites") and "custom.desktop" in xf("/favorites")
# Simulate a 2.0 account with its original backup.
BACKUP.write_text(json.dumps({"files": {}, "settings": []}))
w.reset()
click(w.apply)
assert not w.apply.isEnabled() and xf("/menu-height") == "760"
click(w.undo)
assert xf("/menu-height") == "500"
assert not BACKUP.exists() and auto.read_bytes() == original.read_bytes()
print("Installed package: GUI apply and restore OK")
