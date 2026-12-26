#!/bin/bash
set -eu
PYTHONPATH="$(python3 -m site --user-site)${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH HOME
HOME="$(mktemp -d)"
trap 'sleep 1; rm -rf "$HOME"' EXIT
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share" QT_QPA_PLATFORM=offscreen
mkdir -p "$HOME/.config/autostart" "$HOME/.config/helloos"
cp config/helloos-start.desktop "$HOME/.config/autostart/"
echo senior > "$HOME/.config/helloos/profile"
dbus-run-session -- bash -eu <<'TEST'
xfconf-query -c xsettings -p /Gtk/FontName -n -t string -s "Noto Sans 14"
xfconf-query -c xfce4-panel -p /panels/panel-1/size -n -t uint -s 56
xfconf-query -c xfce4-desktop -p /backdrop/screen0/monitor0/workspace0/last-image -n -t string -s /old.png
python3 config/appearance.py
test "$(xfconf-query -c xsettings -p /Gtk/FontName)" = "Noto Sans 12"
test "$(xfconf-query -c xfce4-panel -p /panels/panel-1/size)" = 48
grep -q 'v2/helloos_start.py' "$HOME/.config/autostart/helloos-start.desktop"
python3 "$HOME/.local/share/helloos/v2/appearance.py" --undo
cmp config/helloos-start.desktop "$HOME/.config/autostart/helloos-start.desktop"
test "$(xfconf-query -c xsettings -p /Gtk/FontName)" = "Noto Sans 14"
test "$(xfconf-query -c xfce4-panel -p /panels/panel-1/size)" = 56
test "$(xfconf-query -c xfce4-desktop -p /backdrop/screen0/monitor0/workspace0/last-image)" = /old.png
test "$(cat "$HOME/.config/helloos/profile")" = senior
python3 config/appearance.py --first-login
test "$(xfconf-query -c xfce4-panel -p /panels/panel-1/size)" = 48
cmp config/helloos-start.desktop "$HOME/.config/autostart/helloos-start.desktop"
TEST
