#!/bin/bash
set -eu
export HELLOOS_LANG=pl
panel() { xfconf-query -c xfce4-panel "$@"; }
panel -n -p /configver -t int -s 2
panel -n -a -p /panels -t int -s 1
panel -n -p /panels/panel-1/position -t string -s 'p=10;x=960;y=1040'
panel -n -p /panels/panel-1/length -t uint -s 100
panel -n -p /panels/panel-1/plugin-ids -a -t int -s 12 -t int -s 13 -t int -s 9 -t int -s 10
panel -n -p /plugins/plugin-12 -t string -s whiskermenu
panel -n -p /plugins/plugin-13 -t string -s tasklist
panel -n -p /plugins/plugin-11 -t string -s systray
panel -n -p /plugins/plugin-10 -t string -s clock
panel -n -p /plugins/plugin-9 -t string -s separator
panel -n -p /plugins/plugin-9/expand -t bool -s true
/usr/bin/python3 -I /usr/share/helloos-update/config/appearance.py
test "$(panel -p /plugins/plugin-11/single-row)" = true
test "$(panel -p /plugins/plugin-11/icon-size)" = 36
xfce4-panel --disable-wm-check &
sleep 5
xfce4-popup-whiskermenu
sleep 3
import -window root panel.png
/usr/bin/python3 - <<'PY'
from PIL import Image
im=Image.open('panel.png').convert('RGB')
rows=[]
for y in range(im.height):
    n=sum(1 for r,g,b in im.crop((0,y,650,y+1)).getdata() if r>130 and g<50 and b<65)
    if n>140: rows.append(y)
print('Power button rows:', len(rows), rows[:2])
assert len(rows)>20, 'Expected a wide red power button in Whisker'
assert sum(1 for r,g,b in im.crop((0,1016,600,1080)).getdata() if r<10 and 110<g<125 and 95<b<110)>3500, "Missing green return button"
PY
