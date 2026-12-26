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
assert xf("/show-command-shutdown") == "false"
assert xf("/show-command-logout") == "true"
assert xf("/show-command-logoutuser") == "false"
assert xf("/confirm-session-command") == "true"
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

# Upgrade an existing 2.2 account, preserving custom tiles and panel order.
ids = ['xfconf-query','-c','xfce4-panel','-p','/panels/panel-1/plugin-ids']
subprocess.check_call(ids+['-n','-a','-t','int','-s','12','-t','int','-s','13'])
custom = profile.with_name('tiles.json')
custom.write_text('{"columns":3,"items":[{"kind":"web","name":"Onet","target":"https://www.onet.pl"}]}')
old = custom.read_bytes()
(STATE/'helloos_start.py').write_text('# 2.2')
BACKUP.write_text(json.dumps({"version":"2.2.0","files":{},"settings":[]}))
w.reset()
click(w.apply)
assert custom.read_bytes() == old
assert (STATE/'helloos_start.py').read_bytes() == (ROOT/'start-screen/helloos_start.py').read_bytes()
assert subprocess.check_output(ids,text=True).split()[-3:] == ['12','14','13']
data=json.loads(BACKUP.read_text())
data["version"]="2.3.1"
clock = ["xfconf-query","-c","xfce4-panel","-p","/plugins/plugin-10"]
subprocess.check_call(clock+["-n","-t","string","-s","clock"])
font = clock[:-1]+[clock[-1]+"/digital-time-font"]
subprocess.check_call(font+["-n","-t","string","-s","Sans 9"])
BACKUP.write_text(json.dumps(data))
w.reset()
click(w.apply)
assert subprocess.check_output(font,text=True).strip()=="Sans Bold 18"
assert style.read_text().count("/* HelloOS return */")==1
assert subprocess.check_output(ids,text=True).split()[-3:] == ["12","14","13"]
assert custom.read_bytes()==old
click(w.undo)
assert subprocess.check_output(font,text=True).strip()=="Sans 9"
assert subprocess.check_output(ids,text=True).split()[-2:] == ['12','13']
assert custom.read_bytes() == old
custom.unlink()
sys.path.insert(0,str(ROOT/'start-screen'))
import helloos_start as ui
win = ui.StartScreen()
editor = ui.Editor(win)
form = ui.TileForm(editor,dict(kind='web',name='Onet'))
form.target.setText('www.onet.pl')
form.finish()
assert form.item['target']=='https://www.onet.pl'
assert ui.command(form.item)[-1]=='https://www.onet.pl'
assert not ui.web_url('file:///etc/passwd')
editor.put(form.item,editor.list.item(0))
editor.cols.setCurrentIndex(2)
editor.save()
assert ui.load_tiles()['items'][0]['name']=='Onet'
assert ui.load_tiles()['columns']==4
editor.toggle()
editor.save()
assert ui.load_tiles()['items'][0]['hidden']
custom.unlink()

google = dict(kind='web',name='Internet',target='https://www.google.com',icon='')
url, cache = ui.site_cache(google['target'])
cache.parent.mkdir(parents=True,exist_ok=True)
small = ui.QPixmap(16,16)
small.fill(ui.Qt.red)
assert small.save(str(cache))
assert ui.selected_icon(google)=='internet'
assert ui.picture(google).pixmap(160).width()==160
assert ui.picture(dict(google,icon=ui.SITE)).pixmap(160).toImage()==ui.picture(google).pixmap(160).toImage()
form = ui.TileForm(editor,dict(kind='internet',name='Internet'))
form.kind.setCurrentIndex(form.kind.findData('web'))
form.target.setText(google['target'])
form.name.setText('Internet')
form.finish()
assert form.item['icon']=='internet'
for key in ui.GALLERY:
    assert not ui.illustration(key,160).isNull()
form.gallery.setCurrentIndex(form.gallery.findData('bank'))
form.select_icon(form.gallery.currentIndex())
form.finish()
assert form.item['icon']=='bank'
assert ui.picture(form.item).pixmap(160).width()==160
cache.unlink()

win.showFullScreen()
app.processEvents()
win.desktop.click()
app.processEvents()
assert not win.isVisible()
win.bring_to_front()
app.processEvents()
assert win.isVisible() and win.isFullScreen()


# Test a 2.3.4 upgrade with an isolated XApp settings backend.
import os
schemas = home / 'test-schemas'
schemas.mkdir()
(schemas/'xapp.gschema.xml').write_text('''<schemalist>
<schema id="org.x.apps.xfce4-status-plugin" path="/org/x/apps/xfce4-status-plugin/">
<key name="symbolic-icon-size" type="i"><default>20</default></key>
<key name="color-icon-size" type="i"><default>-1</default></key>
</schema></schemalist>''')
subprocess.check_call(['glib-compile-schemas',str(schemas)])
os.environ.update(GSETTINGS_SCHEMA_DIR=str(schemas), GSETTINGS_BACKEND='keyfile')
def size(key='symbolic-icon-size'):
    return subprocess.check_output(['gsettings','get','org.x.apps.xfce4-status-plugin',key],text=True).strip()
assert size() == '20'
BACKUP.write_text(json.dumps(dict(version='2.3.4',files={},settings=[])))
w.reset()
click(w.apply)
assert size() == '44' and size('color-icon-size') == '-1'
click(w.undo)
assert size() == '20'
print('XApp symbolic icons 20 -> 44 -> 20 OK')
