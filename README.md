# Snoutling

A realistic pet that lives on your Windows or Linux (X11) desktop: a Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter or Maine Coon cat. One native program, no browser or Electron.

![Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter and Maine Coon](docs/pets.png)

## Linux

    sudo apt install build-essential pkg-config libx11-dev libxext-dev libxrandr-dev libxft-dev libegl-dev libgles-dev
    git clone https://github.com/Yuvraj3905/snoutling.git && cd snoutling
    make
    ./rottie                    # the Rottweiler
    ./rottie --pet maine-coon   # any name from the table under Pets; starting one pet replaces the other

GNOME users can add a paw to the top bar, see [Quick Settings toggle](#quick-settings-toggle-gnome-46-to-51).

## Windows 10 and 11

With [MinGW-w64](https://www.mingw-w64.org/) (for example from MSYS2) in your PATH:

    mingw32-make windows

Then run `snoutling.exe`, keeping the `pets` folder next to it. A paw appears in the system tray: click it to show or hide the pet, choose another one,
or start it with Windows. Windows 11 may tuck the paw behind the **^** arrow; drag it out to keep it in view. Needs a graphics driver with OpenGL 3.3.

## Playing with it

| You do | It does |
|---|---|
| Tap the head | Enjoys being petted |
| Tap the body | A random trick. Dogs: jump, paw (not the dachshund), bow, spin, shake, sit. Cat: jump, stretch, groom, sit, stand up and paw the air. Wolf: jump, bow, shake, sit, howl. Snow leopard: jump, stretch, sit, pounce. Jaguar: jump, stretch, sit, roll over. Otter: jump, stretch, spin, sit, roll onto its back |
| Double-tap | Dogs and jaguar: roll over for a belly rub. Otter: lies on its back with its paws on its chest. Cat: stands up and paws the air. Wolf: howls. Snow leopard: pounces |
| Drag, then let go | Gets picked up, then falls or is thrown |
| Right-click | Menu: follow cursor, stay, sleep, a trick, and quit (Linux) or hide (Windows) |

Options: `--size 300` (height in pixels, default 230), `--do sleep` (start with an activity).

`make check` runs the self-test; every push is also tested on a real Windows desktop.

## Pets

Everything specific to one animal is in `pets/NAME.pet`: model, skeleton, walk and run, postures, coat, speeds and habits.
The program looks for `pets/` next to itself and loads only the chosen file.

The finished pet files are included. `make pets` downloads the source models into `assets/` and rebuilds them with `bake.py` (needs `uv`). To add a four-legged pet,
add its rigged model to `assets:` in the Makefile, then in `bake.py` write a table of traits and postures like `WOLF` and add an entry to `RIGS` that matches its joints to the common skeleton.

| Pet | `--pet` | Source, all CC0 1.0 |
|---|---|---|
| Rottweiler | `rottweiler` | Model from mint.gg; skeleton motion from the [grab3d.com Labrador](https://grab3d.com/models/animals/labrador-retriever/) |
| Golden retriever | `golden-retriever` | [grab3d.com](https://grab3d.com/models/animals/golden-retriever/) |
| Dachshund | `dachshund` | [grab3d.com](https://grab3d.com/models/animals/dachshund/) |
| Arctic wolf | `arctic-wolf` | [grab3d.com](https://grab3d.com/models/animals/arctic-wolf/) |
| Snow leopard | `snow-leopard` | [grab3d.com](https://grab3d.com/models/animals/snow-leopard/) |
| Jaguar | `jaguar` | [grab3d.com](https://grab3d.com/models/animals/jaguar/) |
| River otter | `river-otter` | [grab3d.com](https://grab3d.com/models/animals/river-otter/) |
| Maine Coon | `maine-coon` | [grab3d.com](https://grab3d.com/models/animals/maine-coon-cat/) |

## Quick Settings toggle (GNOME 46 to 51)

    make install
    # log out and in (on X11, Alt+F2, r, Enter is enough)
    gnome-extensions enable rottie@desktop-pet

The switch is called **Desktop Pet**. Its arrow lists the installed pets: tick as many as you like. It remembers its state: left on, your pets start at login.
A paw in the top bar shows whether they are out; it is dimmed while they are off. Remove with `gnome-extensions uninstall rottie@desktop-pet`.

Tested on every version from 46 to 51 with `tests/extension.py` (needs Docker).

## License

Code: [MIT](LICENSE). The pet models are CC0 1.0.
