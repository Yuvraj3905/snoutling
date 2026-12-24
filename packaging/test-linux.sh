#!/bin/sh
# Installs, runs and removes the packages inside a throwaway container: test-linux.sh DIST_FOLDER. Never run it on a real computer.
set -eu
dist=$1; [ -f /.dockerenv ] || { echo "only for containers"; exit 1; }
ok() { echo "PASS  $1"; }
draw() {  # draws one picture on a private screen
    Xvfb :9 -screen 0 800x600x24 > /dev/null 2>&1 & x=$!; sleep 2
    DISPLAY=:9 "$1" --pet jaguar --do sit --at 1 --shot /tmp/a.ppm || { kill $x; exit 1; }; kill $x
    [ "$(tail -c +16 /tmp/a.ppm | od -An -v -tx1 -w3 | sort -u | head -500 | wc -l)" -gt 400 ]; ok "draws a pet"
}
if command -v dpkg > /dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q > /dev/null
    apt-get install -yq --no-install-recommends "$dist"/snoutling_*_amd64.deb > /dev/null 2>&1; ok "installs with its dependencies"
    cd /; if ldd /usr/lib/snoutling/rottie | grep 'not found'; then exit 1; fi; ok "finds its libraries"
    snoutling --selftest | tail -1 | grep -qx ok; ok "self-test"
    e=/usr/share/gnome-shell/extensions/rottie@desktop-pet
    "$e/rottie" --help > /dev/null; [ "$(ls "$e/pets" | wc -l)" -ge 8 ]; ok "extension reaches the program and the pets"
    apt-get install -yq xvfb desktop-file-utils libgl1-mesa-dri > /dev/null 2>&1; desktop-file-validate /usr/share/applications/snoutling.desktop; ok "launcher is valid"
    draw snoutling
    apt-get purge -yq snoutling > /dev/null 2>&1
    for f in /usr/bin/snoutling /usr/lib/snoutling "$e" /usr/share/applications/snoutling.desktop; do if [ -e "$f" ] || [ -L "$f" ]; then echo "left: $f"; exit 1; fi; done; ok "leaves nothing behind"
    exit
fi
if command -v dnf > /dev/null; then dnf install -yq tar gzip libX11 libXext libXrandr libXft libglvnd-egl libglvnd-gles mesa-libEGL mesa-dri-drivers xorg-x11-server-Xvfb > /dev/null 2>&1
else pacman -Syu --noconfirm --needed libx11 libxext libxrandr libxft libglvnd mesa xorg-server-xvfb > /dev/null 2>&1; fi
printf '#!/bin/sh\n' > /usr/local/bin/gnome-shell; chmod +x /usr/local/bin/gnome-shell  # stands in, so the extension is installed too
useradd -m -d /tester tester; cat > /tmp/user.sh <<'U'
set -eu; cd; tar xzf "$1"/snoutling-linux-x64.tar.gz; mkdir "a folder"; mv snoutling "a folder/"; "a folder/snoutling/install.sh"; "a folder/snoutling/install.sh" > /dev/null; rm -r "a folder"
cd /; ~/.local/bin/snoutling --selftest | tail -1 | grep -qx ok
e=~/.local/share/gnome-shell/extensions/rottie@desktop-pet; "$e/rottie" --help > /dev/null; [ "$(ls "$e/pets" | wc -l)" -ge 8 ]
U
su tester -c "sh /tmp/user.sh $dist"; ok "installs twice for one user, self-test, extension reaches the program and the pets"
draw /tester/.local/bin/snoutling
su tester -c "cd; tar xzf $dist/snoutling-linux-x64.tar.gz; snoutling/install.sh --uninstall; rm -r snoutling"
[ -z "$(find /tester -name '*nout*' -o -name 'rottie*')" ]; ok "leaves nothing behind"
