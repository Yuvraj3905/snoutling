# Snoutling

Realistic pets that live on your Windows or Linux desktop. They wander about, climb onto your windows, play with each other, nap, and react when you pet, drag or throw them.

![Vesper using powers, pets standing on a window, a cat suggesting a break, and a dog sweating while the processor is busy](docs/demo.gif)

- **Eight animals:** Rottweiler, golden retriever, dachshund, arctic wolf, snow leopard, jaguar, river otter and Maine Coon. Have one, or several at once.
- **Three characters:** Vesper, a star-forged guardian who commands fire, lightning and ice, Grumbo, a bog ogre with no manners, and Yuvraj, who sees things in his smart glasses.
- **They use your windows:** they leap onto title bars, ride along when you move a window, and fall when you close it.
- **They have moods:** they get tired and nap more at night, warm up to you the more you pet them, greet you when you come back, and sulk if you bother them too much.
- **They feel what your computer feels:** they pant and sweat when the processor is busy, get sleepy when the battery is low, and perk up when you plug it in.
- **They look after you:** if you like, your pet comes over and stretches when it is time for a break.
- **They remind you:** "Call mom at 5 pm", and at 5 your pet runs over and tells you.
- **They keep you focused:** start the timer and your pet naps for 25 minutes, then wakes you for a break.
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

Work computers and PCs with Smart App Control may block Snoutling because it is not signed. Please use a personal computer, and don't turn off security features to run it.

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
| Tap the body | A random trick. Dogs: jump, paw (not the dachshund), bow, spin, shake, sit. Cat: jump, stretch, groom, sit, stand up and paw the air. Wolf: jump, bow, shake, sit, howl. Snow leopard: jump, stretch, sit, pounce. Jaguar: jump, stretch, sit, roll over. Otter: jump, stretch, spin, sit, roll onto its back. Grumbo: one of his gags. Yuvraj: a ride on his motorcycle, and a gag if you tap him again on the way. Vesper: a power |
| Double-tap | Dogs and jaguar: roll over for a belly rub. Otter: lies on its back with its paws on its chest. Cat: stands up and paws the air. Wolf: howls. Snow leopard: pounces. Grumbo, Yuvraj and Vesper: the big show |
| Drag, then let go | Gets picked up, then falls or is thrown. Drop it on a window and it stays there. Grumbo lands on his face, Yuvraj and Vesper like superheroes |
| Right-click | Menu: follow cursor, stay, sleep, a trick, break reminders, your reminders, focus timer, sound, and quit (Linux) or hide (Windows) |

Two pets that meet may sniff each other, play tag or nap side by side.

**Break reminders** are off until you pick "Remind me of breaks" in a pet's menu. After 50 minutes of work that pet comes to your pointer and stretches, with a cup in a thought bubble.
Five minutes without moving the pointer count as a break. It goes by the pointer only, so long stretches of pure typing look like a break too.

**Focus timer:** pick "Focus for 25 minutes" and the pet takes a nap while you work. When the time is up it comes to you: **Take 5 min** starts a break, after which it asks whether you are ready for another round. The menu shows how long is left.

**Sound** is off until you pick "Turn sound on". Then the pet barks, meows, howls or plays a few notes when it brings a reminder, a break or the end of a focus round, and stays quiet otherwise.

**Reminders:** pick "Reminders..." in a pet's menu and type what and when, in English: `Call mom at 5 pm`, `Tea in 20 min`, `Gym tomorrow at 7`, `Dentist on Friday at 3:30 pm`, `Rent on Jan 5`, `Drink water every hour`, `Gym every Monday at 7`, `Bins every 2 weeks`. Without a time it means 9 am. The line below shows how it was understood before you add it.
When it is time, a pet comes over with the text in a bubble. Click **Done**, or **In 10 min** to hear it again later. If you do nothing, it tries again in about 10 minutes. Whatever came due while the pets were off, or behind a full-screen app, is told once they are back.
From a terminal: `./rottie --remind Tea in 20 min` (Windows: `snoutling.exe --remind Tea in 20 min`). Up to 100 reminders are kept, as plain text, only on your computer: `~/.config/snoutling-reminders`, or `%APPDATA%\Snoutling\reminders.txt`.
It needs a pet on the screen, so use a real alarm for medicine and anything else you must not miss.

Gags for `--do`: Grumbo has `show drum dance guitar flex burp toot scratch sneeze trip pick`, Yuvraj has `show swipe dodge type dance guitar glitch tangle cross ride coffee`, Vesper has `show fire storm frost warp echo shield meteor spear fly`; all three also have `wake` and `land`.

Options: `--join` (run next to the other pets), `--size 300` (height in pixels, default 230), `--do sleep` (start with an activity).

`make check` runs the self-test: two simulated hours per pet. Every push is also tested on real Linux and Windows desktops with a real pointer.

**Wayland:** windows and the pointer are hidden from programs there, so climbing, following, break reminders and hiding behind full-screen apps need GNOME and the switch below. Everything else works without it.

## Pets

Everything specific to one animal is in `pets/NAME.pet`: model, skeleton, walk and run, postures, coat, speeds and habits.
The program looks for `pets/` next to itself and loads only the chosen file.

`pets/categories.txt` sorts the pets into the groups shown in the menus; a pet it does not mention appears under More.

The finished pet files are included. `make pets` downloads the source models into `assets/` and rebuilds them with `bake.py` (needs `uv`). You can also [add your own](#add-your-own-pet).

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
| Grumbo | `grumbo` | Original character, sculpted and animated by `grumbo()` in `bake.py`; MIT |
| Yuvraj | `yuvraj` | Cartoon of a real person, sculpted and animated by `yuvraj.py`; MIT |
| Vesper | `vesper` | Original character, sculpted and animated by `vesper.py`; MIT |

## Add your own pet

**If you have a `.pet` file,** copy it into the `pets` folder and start Snoutling again; it appears in the list of pets, under More unless you add it to a group in `pets/categories.txt`. Name it in lower case with hyphens, such as `my-cat.pet`.
The folder is next to `snoutling.exe` on Windows, `/usr/lib/snoutling/pets` with the `.deb`, and `pets/` here in the source.

**To make one,** you need the source on Linux, [`uv`](https://docs.astral.sh/uv/), some Python, and a four-legged 3D model that:

- is a `.glb` file with one mesh, a color texture and **a skeleton (rigged)**, with animations named `walk` and `run`
- has a license that lets you use it, and share it if you plan to

The rigged animals on [grab3d.com](https://grab3d.com/models/animals/) are CC0 and fit; not every animal there has a rigged version. This example makes a Labrador:

1. **Get the model.** Run `make assets` once. It downloads the models of the included pets, and the Labrador is among them. For another animal, save its model as `assets/NAME-rigged.glb`.

2. **List its joints and animations:**

       python3 - assets/labrador-retriever-rigged.glb <<'END'
       import json, struct, sys
       b = open(sys.argv[1], "rb").read(); j = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
       print(*[j["nodes"][i]["name"] for i in j["skins"][0]["joints"]], sep="\n")
       print("animations:", *[a["name"] for a in j["animations"]])
       END

3. **Describe its character** in `bake.py`, below the table of the most similar pet (`DOG`, `GOLDEN`, `WOLF`, `CAT`, `JAGUAR`, ...), changing only what differs:

       LABRADOR = GOLDEN | dict(
           traits=GOLDEN["traits"] | dict(eye1_x=.088, eye1_y=.70, eye2_x=-.088, eye2_y=.70, lid_r=.085, lid_g=.035, lid_b=.02),
           postures=GOLDEN["postures"] | dict(sit=GOLDEN["postures"]["sit"] | dict(y=-.74)))

   `eye1_*` and `eye2_*` say where the eyes are, so the eyelids close in the right place: `x` is sideways, `y` is up, and the ground is at -.864. `lid_*` is the color of the eyelids.
   `postures` lowers it a little more when it sits, because its legs are shorter.

4. **Match its joints** in `RIGS`, further down. `src` lists 28 joints in this order: hips, spine, chest, two for the neck, head, left ear, right ear, three for the tail, then four for each leg
   (front left, front right, rear left, rear right, each from the top down), and the tip of the tail. Use `None` for ears the skeleton does not have.

       "labrador-retriever": dict(
           out="labrador", pet=LABRADOR, scale=2.35,
           src=["hips", "spine2", "chest", "neck1", "neck2", "head", None, None, "tail1", "tail2", "tail4",
                *limbs("clavicle.{0} frontLwr.{0} frontHorselink.{0} frontToe.{0}", "rearUpr.{0} rearLwr.{0} rearHorselink.{0} rearToe.{0}"), "tail_04"]),

   `{0}` stands for `L` and `R`. `scale` sets the size. `out` is the pet's name; without it, the name of the model is used.

5. **Build, look and test:**

       uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas bake.py labrador
       make
       ./rottie --pet labrador --do sit     # also try: walk run lie sleep bow belly
       ./rottie --selftest --pet labrador

If something looks wrong:

| You see | Try |
|---|---|
| `KeyError` with a joint's name | That name is not in the list from step 2 |
| Eyelids on the nose or forehead | Change `eye1_y` and `eye2_y` |
| Floats or sinks when sitting or lying, or the self-test says `posture ... misses` | Change `y` of that posture; posture 0 is sit, 1 lie, 2 sleep, 3 bow |
| Skin tears or stretches | A joint is matched to the wrong place; compare with a similar animal in `RIGS` |

Made one you like? Open a pull request with the model's source and license.

## Quick Settings toggle (GNOME 46 to 51)

    make install
    # log out and in (on X11, Alt+F2, r, Enter is enough)
    gnome-extensions enable rottie@desktop-pet

The switch is called **Desktop Pet**. Its arrow shows the categories (Pets, Wild Animals, Heroes and Fantasy, Custom Avatars); open one and tick as many as you like. It remembers its state: left on, your pets start at login.
A paw in the top bar shows whether they are out; it is dimmed while they are off. Remove with `gnome-extensions uninstall rottie@desktop-pet`.

On Wayland, start pets with this switch: it tells them where the pointer and your windows are, which Wayland hides from them.

Tested on every version from 46 to 51 with `tests/extension.py` (needs Docker).

## Sounds

`pets/NAME.wav` is what a pet says; put a WAV file there for your own pet. `sounds.py` makes the included ones from free recordings:

| Pets | Recording |
|---|---|
| Rottweiler | [Great Dane on duty](https://freesound.org/people/minniemighty/sounds/729597/), CC0 |
| Dachshund | [Dog barking](https://opengameart.org/content/dog-barking-mono), CC0 |
| Golden retriever | [Dog sounds](https://opengameart.org/content/dog-sounds), CC0 |
| Maine Coon | [Meow of a Siamese cat](https://commons.wikimedia.org/wiki/File:Meow_of_a_Siamese_cat_-_freemaster2.wav), CC0 |
| Arctic wolf | [Wolf howls](https://commons.wikimedia.org/wiki/File:Wolf_howls.ogg), public domain |
| Snow leopard, jaguar | [Tiger](https://freesound.org/people/craigsmith/sounds/437978/), CC0 |
| River otter | [National Park Service](https://www.nps.gov/subjects/sound/sounds-otter.htm), public domain |
| Vesper, Grumbo, Yuvraj | Computed by `sounds.py` |

## License

Code: [MIT](LICENSE). The animal models are CC0 1.0. Grumbo, Yuvraj and Vesper, models and animations: MIT, copyright 2026 Maninder Singh.
