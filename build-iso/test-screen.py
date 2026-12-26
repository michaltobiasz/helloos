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

if window.logo.isNull():
    raise SystemExit("Missing SVG support")
for profile in screen.PROFILES.values():
    screen.ACTIVE = profile
    preview = screen.StartScreen()
    for width, height in ((1024, 600), (1366, 768), (1920, 1080)):
        preview.resize(width, height)
        preview.show()
        app.processEvents()
        tiles = preview.findChildren(screen.Tile)
        assert len(tiles) == len(profile)
        assert preview.width() == width and preview.height() == height
        for tile in tiles:
            assert not tile.picture.isNull()
            assert preview.rect().contains(tile.geometry())
            assert not tile.geometry().intersects(preview.desktop.geometry())
        assert not preview.grab().isNull()
        if len(sys.argv) > 2 and width == 1920 and profile == screen.PROFILES["all"]:
            assert preview.grab().save(sys.argv[2] + "-full.png")
    preview.close()
