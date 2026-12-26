#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
base=$work/usr/share/helloos-update
version=$(cat packaging/version)
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
chmod 755 "$work"
mkdir -p "$work/DEBIAN" "$base/config" "$base/start-screen" "$work/usr/share/applications"
cat > "$work/DEBIAN/control" <<CONTROL
Package: helloos-update
Version: $version
Section: x11
Priority: optional
Architecture: all
Maintainer: HelloOS <michaltobiasz@users.noreply.github.com>
Homepage: https://github.com/michaltobiasz/helloos
Depends: python3 (>= 3.9), python3-pyqt5, libqt5svg5 | libqt5svg5t64, xfconf, zenity, gnome-calculator | mate-calc | galculator | qalculate-gtk
Description: HelloOS desktop update for Linux Mint XFCE
 Graphical per-user launcher and appearance update with rollback.
CONTROL
install -m 644 packaging/version packaging/update.py "$base/"
install -m 644 config/appearance.py config/helloos-start.desktop "$base/config/"
install -m 644 start-screen/helloos_start.py "$base/start-screen/"
install -m 644 packaging/HelloOS-Update.desktop "$work/usr/share/applications/"
export SOURCE_DATE_EPOCH=1798243200
find "$work" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$work" HelloOS-Update.deb
sha256sum HelloOS-Update.deb > HelloOS-Update.deb.sha256
