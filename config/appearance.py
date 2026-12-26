"""Install HelloOS 2 per user. Run under the logged-in XFCE account, never sudo."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HOME = Path.home()
ROOT = Path(__file__).resolve().parents[1]
STATE = HOME / ".local/share/helloos/v2"
BACKUP = STATE / "undo.json"
SOURCE = ROOT / "start-screen/helloos_start.py"


def query(channel, *args):
    return subprocess.run(["xfconf-query", "-c", channel, *args],
                          capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))


def properties(channel):
    result = query(channel, "-l")
    if result.returncode and "does not exist" not in result.stderr:
        raise RuntimeError(result.stderr or channel)
    return result.stdout.splitlines()


def settings():
    yield "xsettings", "/Gtk/FontName", "string", "Noto Sans 12"
    yield "xsettings", "/Gtk/MonospaceFontName", "string", "Noto Sans Mono 12"
    yield "xsettings", "/Gtk/CursorThemeSize", "int", "32"
    yield "xsettings", "/Xft/DPI", "int", "96"
    yield "xfwm4", "/general/title_font", "string", "Noto Sans Bold 11"
    yield "thunar", "/last-icon-view-zoom-level", "string", "THUNAR_ZOOM_LEVEL_150_PERCENT"
    for channel, prop, folder, marker, names in [
        ("xsettings", "/Net/ThemeName", "themes", "gtk-3.0/gtk.css",
         ["Mint-Y-Aqua", "Mint-Y-Blue", "Mint-Y"]),
        ("xsettings", "/Net/IconThemeName", "icons", "index.theme",
         ["Mint-Y-Sand", "Mint-Y-Yellow", "Mint-Y-Aqua", "Mint-Y"]),
        ("xfwm4", "/general/theme", "themes", "xfwm4/themerc",
         ["Default-hdpi", "Mint-Y-Aqua", "Mint-Y"]),
    ]:
        for name in names:
            if (Path("/usr/share") / folder / name / marker).is_file():
                yield channel, prop, "string", name
                break
    yield "xfce4-panel", "/panels/dark-mode", "bool", "false"
    yield from large_controls()
    for p in properties("xfce4-desktop"):
        if p.startswith("/backdrop/") and p.endswith("/last-image"):
            yield "xfce4-desktop", p, "string", str(STATE / "waves.png")


STYLE = ".config/gtk-3.0/gtk.css"
CSS = """
/* HelloOS 2.1 start */
#whiskermenu-window, #whiskermenu-window * { font-size: 15pt; }
#whiskermenu-window .commands-area button { min-width: 46px; min-height: 46px; }
#whiskermenu-window .commands-area image { -gtk-icon-transform: scale(1.3); }
.xfce4-panel button, .xfce4-panel label { font-size: 13pt; }
/* HelloOS 2.1 end */
"""


def large_controls():
    yield "xfce4-desktop", "/desktop-icons/icon-size", "uint", "96"
    yield "xfce4-desktop", "/desktop-icons/use-custom-font-size", "bool", "true"
    yield "xfce4-desktop", "/desktop-icons/font-size", "double", "14"
    channel = "xfce4-panel"
    panels = properties(channel)
    for panel in sorted({m[0] for p in panels if (m := re.match(r"/panels/panel-\d+", p))}):
        yield channel, panel + "/size", "uint", "64"
        yield channel, panel + "/icon-size", "uint", "48"
    for plugin in sorted({m[0] for p in panels if (m := re.match(r"/plugins/plugin-\d+", p))}):
        if query(channel, "-p", plugin).stdout.strip() != "whiskermenu":
            continue
        for key, size in (("menu-width", 1060), ("menu-height", 760),
                          ("launcher-icon-size", 3), ("category-icon-size", 2)):
            yield channel, plugin + "/" + key, "int", str(size)
        for key, enabled in (("position-categories-horizontal", False),
                             ("position-categories-alternate", True),
                             ("position-commands-alternate", True),
                             ("position-search-alternate", True),
                             ("position-profile-alternate", False),
                             ("show-command-shutdown", True),
                             ("confirm-session-command", True)):
            yield channel, plugin + "/" + key, "bool", str(enabled).lower()


def write(channel, prop, kind, value):
    if value is None:
        if prop not in properties(channel):
            return
        result = query(channel, "-p", prop, "-r")
    else:
        result = query(channel, "-p", prop, "-s", value)
        if result.returncode and prop not in properties(channel):
            result = query(channel, "-p", prop, "-n", "-t", kind, "-s", value)
    if result.returncode:
        raise RuntimeError(f"{channel} {prop}: {result.stderr}")


def restore():
    data = json.loads(BACKUP.read_text())
    for item in reversed(data["settings"]):
        write(*item)
    for name, old in data["files"].items():
        target = HOME / name
        if name == STYLE and target.is_file():
            # Preserve later edits to the user's GTK stylesheet.
            current = target.read_bytes()
            if CSS.encode() in current:
                remaining = current.replace(CSS.encode(), b"", 1)
                if remaining or old is not None:
                    target.write_bytes(remaining)
                else:
                    target.unlink()
            continue
        if old is None:
            target.unlink(missing_ok=True)
        else:
            target.write_bytes(bytes.fromhex(old))
    BACKUP.unlink()
    print("Przywrócono ustawienia. Wyloguj się i zaloguj ponownie.")


def artwork():
    sys.path.insert(0, str(SOURCE.parent))
    import helloos_start as ui
    app = ui.QApplication([])
    wallpaper = ui.QPixmap(1920, 1080)
    painter = ui.QPainter(wallpaper)
    ui.landscape(painter, 1920, 1080)
    painter.end()
    if not wallpaper.save(str(STATE / "waves.png")) or not ui.illustration("logo", 192).save(str(STATE / "logo.png")):
        raise RuntimeError("Nie udało się zapisać grafiki. Sprawdź obsługę Qt SVG.")
    app.quit()


def install(first_login):
    previous = json.loads(BACKUP.read_text()) if BACKUP.exists() else None
    if previous and (first_login or previous.get("version") == "2.1.0"):
        print("HelloOS 2.1 jest już skonfigurowany.")
        return
    if any(c in str(HOME) for c in ('%', '"', '\\', '$', chr(96), chr(10))):
        raise RuntimeError("Nietypowa ścieżka katalogu domowego")
    STATE.mkdir(parents=True, exist_ok=True)
    if not previous:
        artwork()
    style = HOME / STYLE
    if style.is_symlink():
        raise RuntimeError("Plik gtk.css jest dowiązaniem. Pozostawiono bez zmian.")
    targets = {STYLE: (style.read_bytes().decode() if style.exists() else "") + CSS}
    if not first_login and not previous:
        shutil.copyfile(SOURCE, STATE / "helloos_start.py")
        shutil.copyfile(__file__, STATE / "appearance.py")
        entry = (ROOT / "config/helloos-start.desktop").read_text()
        entry = entry.replace("Exec=/usr/local/bin/helloos-start",
                              'Exec=/usr/bin/python3 "' + str(STATE / "helloos_start.py") + '"')
        entry = entry.replace("Icon=go-home", "Icon=" + str(STATE / "logo.png"))
        targets[".local/share/applications/helloos-start.desktop"] = entry
        if shutil.which("xdg-user-dir"):
            desktop = Path(subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip())
            shortcut = desktop / "helloos-start.desktop"
            if shortcut.is_file() and shortcut.resolve().is_relative_to(HOME) and "Exec=/usr/local/bin/helloos-start" in shortcut.read_text():
                targets[str(shortcut.relative_to(HOME))] = entry
        auto = ".config/autostart/helloos-start.desktop"
        if (HOME / auto).is_file():
            original = (HOME / auto).read_text()
            targets[auto] = original.replace("Exec=/usr/local/bin/helloos-start",
                                            next(l for l in entry.splitlines() if l.startswith("Exec=")))
    saved = {"files": {}, "settings": []}
    for path in targets:
        target = HOME / path
        if target.is_symlink():
            raise RuntimeError(f"Dowiązanie symboliczne: {target}")
        saved["files"][path] = target.read_bytes().hex() if target.exists() else None
    changes = list(large_controls() if previous else settings())
    for channel, prop, kind, value in changes:
        current = query(channel, "-p", prop)
        if current.returncode and prop in properties(channel):
            raise RuntimeError(current.stderr)
        saved["settings"].append([channel, prop, kind, None if current.returncode else current.stdout.rstrip("\n")])
    if previous:
        # Keep the original pre-2.0 values, including the user's old shortcuts.
        known = {(c, p) for c, p, *_ in previous["settings"]}
        saved["settings"] = previous["settings"] + [x for x in saved["settings"] if tuple(x[:2]) not in known]
        saved["files"].update(previous["files"])
    saved["version"] = "2.1.0"
    with tempfile.NamedTemporaryFile("w", dir=STATE, delete=False) as out:
        json.dump(saved, out)
    os.replace(out.name, BACKUP)
    try:
        for path, entry in targets.items():
            dest = HOME / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(entry)
            if dest.name == "helloos-start.desktop" and dest.stat().st_mode & 0o100 and shutil.which("gio"):
                import hashlib
                subprocess.run(["gio", "set", str(dest), "metadata::xfce-exe-checksum",
                                hashlib.sha256(dest.read_bytes()).hexdigest()], check=False)
        for change in changes:
            write(*change)
    except BaseException:
        restore()
        raise
    print("HelloOS 2 OK. Wyloguj się i zaloguj ponownie.")


if __name__ == "__main__":
    if os.geteuid() == 0:
        sys.exit("Uruchom bez sudo na koncie użytkownika.")
    if sys.argv[1:] == ["--undo"]:
        if not BACKUP.exists():
            sys.exit("Brak kopii ustawień.")
        restore()
    elif sys.argv[1:] in ([], ["--first-login"]):
        if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            sys.exit("Uruchom w sesji XFCE.")
        install(bool(sys.argv[1:]))
    else:
        sys.exit("appearance.py [--undo | --first-login]")
