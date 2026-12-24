# Snoutling

A realistic pet that lives on your Windows or Linux (X11) desktop: a Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter or Maine Coon cat. Or a cartoon character: Grumbo, a bog ogre with no manners, or Yuvraj, who sees things in his smart glasses. One native program, no browser or Electron.

![Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter and Maine Coon](docs/pets.png)
![Grumbo and Yuvraj](docs/characters.png)

## Linux

    sudo apt install build-essential pkg-config libx11-dev libxext-dev libxrandr-dev libxft-dev libegl-dev libgles-dev
    git clone https://github.com/Yuvraj3905/snoutling.git && cd snoutling
    make
    ./rottie                    # the Rottweiler
    ./rottie --pet maine-coon   # any name from the table under Pets; starting one pet replaces the other

GNOME 46 users can add a paw to the top bar, see [Quick Settings toggle](#quick-settings-toggle-gnome-46).

## Windows 10 and 11

With [MinGW-w64](https://www.mingw-w64.org/) (for example from MSYS2) in your PATH:

    mingw32-make windows

Then run `snoutling.exe`, keeping the `pets` folder next to it. A paw appears in the system tray: click it to show or hide the pet, choose another one,
or start it with Windows. Windows 11 may tuck the paw behind the **^** arrow; drag it out to keep it in view. Needs a graphics driver with OpenGL 3.3.

## Playing with it

| You do | It does |
|---|---|
| Tap the head | Enjoys being petted |
| Tap the body | A random trick. Dogs: jump, paw (not the dachshund), bow, spin, shake, sit. Cat: jump, stretch, groom, sit, stand up and paw the air. Wolf: jump, bow, shake, sit, howl. Snow leopard: jump, stretch, sit, pounce. Jaguar: jump, stretch, sit, roll over. Otter: jump, stretch, spin, sit, roll onto its back. Grumbo and Yuvraj: one of their gags |
| Double-tap | Dogs and jaguar: roll over for a belly rub. Otter: lies on its back with its paws on its chest. Cat: stands up and paws the air. Wolf: howls. Snow leopard: pounces. Grumbo and Yuvraj: the big show |
| Drag, then let go | Gets picked up, then falls or is thrown. Grumbo lands on his face, Yuvraj like a superhero |
| Right-click | Menu: follow cursor, stay, sleep, a trick, and quit (Linux) or hide (Windows) |

Options: `--size 300` (height in pixels, default 230), `--do sleep` (start with an activity), `--together` (Linux: keep other pets on screen instead of replacing them).
Gags for `--do`: Grumbo has `show drum dance guitar flex burp toot scratch sneeze trip pick`, Yuvraj has `show swipe dodge type dance guitar glitch tangle chai`; both also have `wake` and `land`.

`make check` runs the self-test; every push is also tested on a real Windows desktop.

## Pets

Everything specific to one animal is in `pets/NAME.pet`: model, skeleton, walk and run, postures, coat, speeds and habits.
The program looks for `pets/` next to itself and loads only the chosen file.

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

## Quick Settings toggle (GNOME 46)

    make install
    # press Alt+F2, type r, Enter (X11), or log out and in
    gnome-extensions enable rottie@desktop-pet

The switch is called **Desktop Pet**; its arrow lists the installed pets. It remembers its state: left on, the pet starts at login. Remove with `gnome-extensions uninstall rottie@desktop-pet`.

## License

Code: [MIT](LICENSE). The animal models are CC0 1.0. Grumbo is part of the code. Yuvraj is a real person's likeness: ask before using it elsewhere.
