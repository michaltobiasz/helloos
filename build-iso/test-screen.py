"""Render the start screen in CI or from the installed copy in a Mint chroot."""
import os
import sys

from PyQt5.QtWidgets import QApplication

sys.path.insert(0, sys.argv[1])
import helloos_start as screen

if screen.LANG != os.environ["HELLOOS_LANG"]:
    raise SystemExit("Unexpected screen language")

app = QApplication(sys.argv[:1])
window = screen.StartScreen()
window.resize(1366, 768)
window.show()
app.processEvents()
image = window.grab()
if image.isNull() or not window.isVisible():
    raise SystemExit("Start screen failed to render")
if len(sys.argv) > 2 and not image.save(sys.argv[2]):
    raise SystemExit("Failed to save screenshot")
print("OK", screen.LANG)
