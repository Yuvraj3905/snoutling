# Snoutling

Realistic pets that live on your Windows or Linux desktop. They wander about, climb onto your windows, play with each other, nap, and react when you pet, drag or throw them.

![Pets walking along the screen and on top of windows](docs/demo.gif)

- **Eight animals:** Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter and Maine Coon. Have one, or several at once.
- **Three characters:** Vesper, a star-forged guardian who commands fire, lightning and ice, Grumbo, a bog ogre with no manners, and Yuvraj, who sees things in his smart glasses.
- **They use your windows:** they leap onto title bars, ride along when you move a window, and fall when you close it.
- **They have moods:** they get tired and nap more at night, warm up to you the more you pet them, greet you when you come back, and sulk if you bother them too much.
- **Light:** one small native program, no browser or Electron. About 45 MB of memory and 3% of one CPU core per pet on the author's laptop.
- **Private:** no network access, no accounts, no tracking.

![All eight animals](docs/pets.png)
![Vesper's powers](docs/vesper.png)
![Grumbo and Yuvraj](docs/characters.png)

## Install

Get the file for your system from the [latest release](https://github.com/Yuvraj3905/snoutling/releases/latest).

**Windows 10 and 11:** unpack `snoutling-windows-x64.zip` and run `snoutling.exe`, keeping the `pets` folder next to it. The program is not signed, so Windows may say
"Windows protected your PC"; click **More info**, then **Run anyway**. A paw appears in the system tray: click it to show or hide the pet, tick the pets you want,
or start it with Windows. Windows 11 may tuck the paw behind the **^** arrow; drag it out to keep it in view. Needs a graphics driver with OpenGL 3.3.

**Ubuntu 22.04+ and Debian 12+:** `sudo apt install ./snoutling_*_amd64.deb`, then start Snoutling from your applications.

**Other Linux (64-bit Intel or AMD):** unpack `snoutling-linux-x64.tar.gz` and run `./install.sh` in it; `./install.sh --uninstall` removes it.
Needs libX11, libXext, libXrandr, libXft, and Mesa or another driver with EGL and OpenGL ES 3.

On GNOME, log out and in after installing, then run `gnome-extensions enable rottie@desktop-pet` for a [paw in the top bar](#quick-settings-toggle-gnome-46-to-51).

## Build it yourself

On Linux:

    sudo apt install build-essential pkg-config libx11-dev libxext-dev libxrandr-dev libxft-dev libegl-dev libgles-dev
    git clone https://github.com/Yuvraj3905/snoutling.git && cd snoutling
    make
    ./rottie                    # the Rottweiler
    ./rottie --pet maine-coon   # any name from the table under Pets; starting one pet replaces the others,
                                # unless you add --join

On Windows, with [MinGW-w64](https://www.mingw-w64.org/) (for example from MSYS2) in your PATH: `mingw32-make windows`.

`make package-docker` builds the Linux downloads into `dist/`, `mingw32-make package-windows` the Windows folder.

## Playing with it

| You do | It does |
|---|---|
| Tap the head | Enjoys being petted |
| Tap the body | A random trick. Dogs: jump, paw (not the dachshund), bow, spin, shake, sit. Cat: jump, stretch, groom, sit, stand up and paw the air. Wolf: jump, bow, shake, sit, howl. Snow leopard: jump, stretch, sit, pounce. Jaguar: jump, stretch, sit, roll over. Otter: jump, stretch, spin, sit, roll onto its back. Grumbo and Yuvraj: one of their gags. Vesper: a power |
| Double-tap | Dogs and jaguar: roll over for a belly rub. Otter: lies on its back with its paws on its chest. Cat: stands up and paws the air. Wolf: howls. Snow leopard: pounces. Grumbo, Yuvraj and Vesper: the big show |
| Drag, then let go | Gets picked up, then falls or is thrown. Drop it on a window and it stays there. Grumbo lands on his face, Yuvraj and Vesper like superheroes |
| Right-click | Menu: follow cursor, stay, sleep, a trick, and quit (Linux) or hide (Windows) |

Two pets that meet may sniff each other, play tag or nap side by side.

Gags for `--do`: Grumbo has `show drum dance guitar flex burp toot scratch sneeze trip pick`, Yuvraj has `show swipe dodge type dance guitar glitch tangle chai`, Vesper has `show fire storm frost warp echo shield meteor spear fly`; all three also have `wake` and `land`.

Options: `--join` (run next to the other pets), `--size 300` (height in pixels, default 230), `--do sleep` (start with an activity).

`make check` runs the self-test: two simulated hours per pet. Every push is also tested on real Linux and Windows desktops with a real pointer.

**Wayland:** windows and the pointer are hidden from programs there, so climbing, following and hiding behind full-screen apps need GNOME and the switch below. Everything else works without it.

## Pets

Everything specific to one animal is in `pets/NAME.pet`: model, skeleton, walk and run, postures, coat, speeds and habits.
The program looks for `pets/` next to itself and loads only the chosen file.

`pets/categories.txt` sorts them into the groups shown in the menus; a pet it does not mention appears under More.

The finished pet files are included. `make pets` downloads the source models into `assets/` and rebuilds them with `bake.py` (needs `uv`). To add a four-legged pet,
add its rigged model to `assets:` in the Makefile, then in `bake.py` write a table of traits and postures like `WOLF` and add an entry to `RIGS` that matches its joints to the common skeleton.

| Pet | `--pet` | Source, CC0 1.0 unless noted |
|---|---|---|
| Rottweiler | `rottweiler` | Model from mint.gg; skeleton motion from the [grab3d.com Labrador](https://grab3d.com/models/animals/labrador-retriever/) |
| Golden retriever | `golden-retriever` | [grab3d.com](https://grab3d.com/models/animals/golden-retriever/) |
| Dachshund | `dachshund` | [grab3d.com](https://grab3d.com/models/animals/dachshund/) |
| Arctic wolf | `arctic-wolf` | [grab3d.com](https://grab3d.com/models/animals/arctic-wolf/) |
| Snow leopard | `snow-leopard` | [grab3d.com](https://grab3d.com/models/animals/snow-leopard/) |
| Jaguar | `jaguar` | [grab3d.com](https://grab3d.com/models/animals/jaguar/) |
| River otter | `river-otter` | [grab3d.com](https://grab3d.com/models/animals/river-otter/) |
| Maine Coon | `maine-coon` | [grab3d.com](https://grab3d.com/models/animals/maine-coon-cat/) |
| Grumbo | `grumbo` | Original character, sculpted and animated by `grumbo()` in `bake.py`; part of the code |
| Yuvraj | `yuvraj` | Cartoon of a real person, sculpted and animated by `yuvraj.py`; not CC0 |
| Vesper | `vesper` | Original character, sculpted and animated by `vesper.py`; part of the code |

## Quick Settings toggle (GNOME 46 to 51)

    make install
    # log out and in (on X11, Alt+F2, r, Enter is enough)
    gnome-extensions enable rottie@desktop-pet

The switch is called **Desktop Pet**. Its arrow shows the categories (Pets, Wild Animals, Heroes and Fantasy, Custom Avatars); open one and tick as many as you like. It remembers its state: left on, your pets start at login.
A paw in the top bar shows whether they are out; it is dimmed while they are off. Remove with `gnome-extensions uninstall rottie@desktop-pet`.

On Wayland, start pets with this switch: it tells them where the pointer and your windows are, which Wayland hides from them.

Tested on every version from 46 to 51 with `tests/extension.py` (needs Docker).

## License

Code: [MIT](LICENSE). The animal models are CC0 1.0. Grumbo and Vesper are part of the code. Yuvraj is a real person's likeness: ask before using it elsewhere.
