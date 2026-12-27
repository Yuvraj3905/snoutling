#!/usr/bin/env python3
"""Makes pets/NAME.wav, what each pet says: cuts them out of free recordings, or computes them. Needs numpy, soundfile and 7z:
uv run --with numpy,soundfile python sounds.py"""
import io, os, subprocess, sys, tempfile, urllib.request
import numpy as np, soundfile as sf
RATE = 22050
DOG = "https://opengameart.org/sites/default/files/dog_barking_mono.wav"  # CC0, opengameart.org/content/dog-barking-mono
DOGS = "https://opengameart.org/sites/default/files/dog.7z"  # CC0, opengameart.org/content/dog-sounds
WOLF = "https://upload.wikimedia.org/wikipedia/commons/8/87/Wolf_howls.ogg"  # public domain, commons.wikimedia.org/wiki/File:Wolf_howls.ogg
CAT = "https://upload.wikimedia.org/wikipedia/commons/8/81/Meow_of_a_Siamese_cat_-_freemaster2.wav"  # CC0, commons.wikimedia.org/wiki/File:Meow_of_a_Siamese_cat_-_freemaster2.wav
DANE = "https://cdn.freesound.org/previews/729/729597_15845711-hq.mp3"  # CC0, freesound.org/people/minniemighty/sounds/729597
TIGER = "https://cdn.freesound.org/previews/437/437978_2524442-hq.mp3"  # CC0, freesound.org/people/craigsmith/sounds/437978
OTTER = "https://www.nps.gov/nps-audiovideo/audiovideo/99323aab-cdd5-432a-bd33-08e8826b41de.mp3"  # public domain, National Park Service, nps.gov/subjects/sound/sounds-otter.htm
CLIPS = {  # source, pieces in seconds, speed (higher is a smaller animal), lowest frequency kept
    "rottweiler": (DANE, [(3.75, 5.35)], .86, 50), "dachshund": (DOG, [(0, .32), (.5, .82), (1.66, 2.04)], 1.45, 150), "golden-retriever": (DOGS, [(8.72, 9.6)], 1, 90),
    "arctic-wolf": (WOLF, [(8.3, 12.2)], 1, 250), "maine-coon": (CAT, [(.12, 1.12)], .92, 150), "snow-leopard": (TIGER, [(28.3, 29.75)], 1.12, 70), "jaguar": (TIGER, [(46.2, 49.0)], .9, 60),
    "river-otter": (OTTER, [(2.15, 2.5), (4.85, 5.2), (6.9, 7.25)], 1, 700)}

def load(url, cache={}):
    if url not in cache:
        b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "snoutling-sounds/1.0"}), timeout=120).read()
        if url.endswith("7z"):
            with tempfile.TemporaryDirectory() as t: open(t + "/a.7z", "wb").write(b); b = subprocess.run(["7z", "e", "-so", t + "/a.7z", "Dog/Dog 2.wav"], capture_output=True, check=True).stdout
        x, r = sf.read(io.BytesIO(b), always_2d=True); cache[url] = x.mean(1), r
    return cache[url]
def resample(x, n): f = np.fft.rfft(x); g = np.zeros(n // 2 + 1, complex); k = min(len(f), len(g)); g[:k] = f[:k]; return np.fft.irfft(g, n) * n / len(x)
def highpass(x, r, hz): f = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / r); return np.fft.irfft(f / (1 + (hz / np.maximum(q, 1e-3)) ** 6), len(x))
def fade(x, r, a=.008, b=.06): a, b = int(a * r), min(int(b * r), len(x) // 2); x = x.copy(); x[:a] *= np.linspace(0, 1, a); x[-b:] *= np.linspace(1, 0, b) ** 2; return x
def cut(url, parts, speed, low):
    x, r = load(url); y = np.concatenate([fade(highpass(x, r, low)[int(a * r):int(b * r)], r, b=.06 if b - a < 2 else .5) for a, b in parts]); return resample(y, int(len(y) / r / speed * RATE))
def t(s): return np.arange(int(s * RATE)) / RATE
def mix(n, *at): y = np.zeros(int(n * RATE)); [y.__setitem__(slice(int(s * RATE), int(s * RATE) + len(x)), y[int(s * RATE):int(s * RATE) + len(x)] + x[:len(y) - int(s * RATE)]) for s, x in at]; return y
def bell(hz, s=1.4): return fade(sum(np.sin(2 * np.pi * hz * m * t(s)) * np.exp(-t(s) * d) * a for m, d, a in ((1, 3, 1), (2.76, 5, .4), (5.4, 9, .2))), RATE, .002, .4)
def string(hz, s=1.6):  # a plucked string
    n = int(RATE / hz); b = np.random.default_rng(int(hz)).uniform(-1, 1, n); y = np.empty(int(s * RATE))
    for i in range(len(y)): y[i] = b[i % n]; b[i % n] = .497 * (b[i % n] + b[(i + 1) % n])
    return fade(y, RATE, .002, .3)
def drum(hz, s=.35): return np.sin(2 * np.pi * (hz * t(s) + hz * .06 * (1 - np.exp(-t(s) * 40)))) * np.exp(-t(s) * 11)
def snare(s=.25): return np.random.default_rng(1).normal(0, .35, len(t(s))) * np.exp(-t(s) * 22)
MADE = {"vesper": lambda: mix(1.9, *[(.09 * i, bell(h)) for i, h in enumerate((659, 831, 988, 1319, 1661))]), "yuvraj": lambda: mix(1.9, *[(.045 * i, string(h)) for i, h in enumerate((110, 164.8, 220, 277.2, 329.6, 440))]),
        "grumbo": lambda: mix(1.2, (0, drum(150)), (.16, drum(110)), (.34, drum(75, .5)), (.34, snare()), (.34, snare(.8) * .5))}

for name in sys.argv[1:] or [*CLIPS, *MADE]:
    y = fade(cut(*CLIPS[name]) if name in CLIPS else MADE[name](), RATE); bold = 1.6 if name == "rottweiler" else 1; y *= bold * min(.5 / abs(y).max(), .09 / np.sqrt((y ** 2).mean())); out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pets", name + ".wav")
    sf.write(out, y, RATE, subtype="PCM_16"); print(f"{name}: {len(y) / RATE:.2f} s, {os.path.getsize(out)} bytes, loudness {np.sqrt((y ** 2).mean()):.3f}")
