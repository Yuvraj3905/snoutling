#!/bin/sh
# Builds dist/snoutling_VERSION_amd64.deb and dist/snoutling-linux-x64.tar.gz from ./rottie: linux.sh VERSION
set -eu
version=$1 tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; umask 022; mkdir -p dist
owner="--owner=0 --group=0 --numeric-owner"

# any distribution: one folder with an install script
t=$tmp/snoutling; mkdir -p "$t/extension" "$t/pets"
install -m755 rottie packaging/install.sh "$t"
install -m644 LICENSE packaging/snoutling.svg packaging/snoutling.desktop "$t"
install -m644 pets/*.pet pets/*.wav pets/categories.txt "$t/pets"
install -m644 extension/* "$t/extension"
tar -C "$tmp" $owner -czf dist/snoutling-linux-x64.tar.gz snoutling

# Debian and Ubuntu
d=$tmp/deb; ext=$d/usr/share/gnome-shell/extensions/rottie@desktop-pet
install -Dm755 -t "$d/usr/lib/snoutling" rottie
install -Dm644 -t "$d/usr/lib/snoutling/pets" pets/*.pet pets/*.wav pets/categories.txt
install -Dm644 -t "$ext" extension/*
install -Dm644 -t "$d/usr/share/applications" packaging/snoutling.desktop
install -Dm644 -t "$d/usr/share/icons/hicolor/scalable/apps" packaging/snoutling.svg
mkdir -p "$d/usr/bin" "$d/usr/share/doc/snoutling" "$d/DEBIAN" "$tmp/debian"
ln -s ../lib/snoutling/rottie "$d/usr/bin/snoutling"
ln -s ../../../../lib/snoutling/rottie ../../../../lib/snoutling/pets "$ext/"
{
    printf 'Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\nUpstream-Name: Snoutling\nSource: https://github.com/Yuvraj3905/snoutling\n\n'
    printf 'Files: *\nCopyright: 2026 Yuvraj Singh\nLicense: Expat\n\nFiles: usr/lib/snoutling/pets/*\nCopyright: none; models from mint.gg and grab3d.com, public domain sound recordings, sources listed in the README\nLicense: CC0-1.0\n\nFiles: usr/lib/snoutling/pets/grumbo.pet usr/lib/snoutling/pets/yuvraj.pet usr/lib/snoutling/pets/vesper.pet\nCopyright: 2026 Maninder Singh\nLicense: Expat\n\nFiles: usr/lib/snoutling/pets/grumbo.wav usr/lib/snoutling/pets/yuvraj.wav usr/lib/snoutling/pets/vesper.wav\nCopyright: 2026 Yuvraj Singh\nLicense: Expat\n\nLicense: Expat\n'
    sed -n '/^Permission/,$p' LICENSE | sed 's/^$/./; s/^/ /'
    printf '\nLicense: CC0-1.0\n On Debian systems the full text is in /usr/share/common-licenses/CC0-1.0.\n'
} > "$d/usr/share/doc/snoutling/copyright"
printf 'Source: snoutling\n\nPackage: snoutling\nArchitecture: amd64\n' > "$tmp/debian/control"
depends=$(cd "$tmp" && dpkg-shlibdeps -O deb/usr/lib/snoutling/rottie | sed 's/^shlibs:Depends=//')
cat > "$d/DEBIAN/control" <<C
Package: snoutling
Version: $version
Architecture: amd64
Maintainer: Yuvraj Singh <74104618+Yuvraj3905@users.noreply.github.com>
Installed-Size: $(du -sk "$d/usr" | cut -f1)
Depends: $depends
Suggests: gnome-shell
Section: games
Priority: optional
Homepage: https://github.com/Yuvraj3905/snoutling
Description: realistic pet that lives on your desktop
 A dog, cat, otter or other animal wanders along the bottom of the screen,
 naps, does tricks and reacts to taps. Includes a GNOME Quick Settings switch.
C
dpkg-deb --root-owner-group -Zxz --build "$d" "dist/snoutling_${version}_amd64.deb"
