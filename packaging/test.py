"""Check the installed package in a throwaway HOME and D-Bus session."""
import sys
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
click(w.undo)
assert not BACKUP.exists() and auto.read_bytes() == original.read_bytes()
print("Installed package: GUI apply and restore OK")
