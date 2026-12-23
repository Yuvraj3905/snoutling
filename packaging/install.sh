#!/bin/sh
# Installs Snoutling for the current user, or removes it: ./install.sh [--uninstall]
set -eu
cd "$(dirname "$0")"
data=${XDG_DATA_HOME:-$HOME/.local/share} bin=$HOME/.local/bin
app=$data/snoutling ext=$data/gnome-shell/extensions/rottie@desktop-pet
rm -rf "$app" "$ext"
rm -f "$bin/snoutling" "$data/applications/snoutling.desktop" "$data/icons/hicolor/scalable/apps/snoutling.svg"
if [ "${1:-}" = --uninstall ]; then echo "Snoutling is removed."; exit; fi

mkdir -p "$app" "$bin" "$data/applications" "$data/icons/hicolor/scalable/apps"
cp -r rottie pets LICENSE "$app/"
ln -s "$app/rottie" "$bin/snoutling"
sed "s|^Exec=.*|Exec=\"$app/rottie\"|" snoutling.desktop > "$data/applications/snoutling.desktop"
cp snoutling.svg "$data/icons/hicolor/scalable/apps/"
echo "Installed. Start Snoutling from your applications, or run: $bin/snoutling"
if command -v gnome-shell > /dev/null; then
    mkdir -p "$ext"
    cp extension/* "$ext/"
    ln -s "$app/rottie" "$app/pets" "$ext/"
    echo "For the paw in the top bar: log out and in, then run: gnome-extensions enable rottie@desktop-pet"
fi
