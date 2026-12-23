# Snoutling

A realistic pet that lives on your Linux desktop (X11): a Rottweiler or a Maine Coon cat. One native program, no browser or Electron.

![Rottweiler and Maine Coon](docs/pets.png)

    sudo apt install build-essential pkg-config libx11-dev libxext-dev libxrandr-dev libxft-dev libegl-dev libgles-dev
    git clone https://github.com/Yuvraj3905/snoutling.git && cd snoutling
    make
    ./rottie                    # the dog
    ./rottie --pet maine-coon   # the cat; starting one pet replaces the other

| You do | It does |
|---|---|
| Tap the head | Enjoys being petted |
| Tap the body | A random trick. Dog: jump, paw, bow, spin, shake, sit. Cat: jump, stretch, groom, sit, stand up and paw the air |
| Double-tap | Dog: rolls over for a belly rub. Cat: stands up and paws the air |
| Drag, then let go | Gets picked up, then falls or is thrown |
| Right-click | Menu: follow cursor, stay, sleep, a trick, quit |

Options: `--size 300` (height in pixels, default 230), `--do sleep` (start with an activity).

`make check` runs the self-test.

## Pets

Everything specific to one animal is in `pets/NAME.pet`: model, skeleton, walk and run, postures, coat, speeds and habits.
The program looks for `pets/` next to itself and loads only the chosen file.

The finished pet files are included. `make pets` downloads the source models into `assets/` and rebuilds them with `bake.py` (needs `uv`). To add a four-legged pet,
put its model in `assets/`, write a function like `maine_coon()` with its traits and postures, add it to `PETS` and to `pets:` in the Makefile.

| Pet | Source, all CC0 1.0 |
|---|---|
| Rottweiler | Model from mint.gg; skeleton motion from the grab3d.com Labrador |
| Maine Coon | Model, skeleton and motion from grab3d.com |

## Quick Settings toggle (GNOME 46)

    make install
    # press Alt+F2, type r, Enter (X11), or log out and in
    gnome-extensions enable rottie@desktop-pet

The switch is called **Desktop Pet**; its arrow lists the installed pets. It remembers its state: left on, the pet starts at login. Remove with `gnome-extensions uninstall rottie@desktop-pet`.

## License

Code: [MIT](LICENSE). The pet models are CC0 1.0.
