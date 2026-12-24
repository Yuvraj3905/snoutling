"""Bakes pets/vesper.pet: Vesper, an original star-forged guardian with a cape of night sky and powers to show off.
  uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas --with scikit-image vesper.py
Add `motion` to refresh only the animations, which takes seconds. The walk and run cycles need the full bake."""
import numpy as np
import bake as B
from bake import ell, cap, ease, keys, during, wave, cues, every, STAR, HEART, DUST, ZED, POW, GLINT, NB

FLAME, BOLT, FROST, RING, ORB, SPEAR, SHIELD, METEOR, WARP, ECHO, SPARK = range(13, 24)
HALO, CAPE1, CAPE2, FACE = 8, 9, 10, 27
PARENT = list(B.PARENT); PARENT[6] = PARENT[7] = 2; PARENT[HALO] = PARENT[FACE] = 5; PARENT[CAPE1] = 2; PARENT[CAPE2] = CAPE1
J = [(0, -.10, 0), (0, .04, 0), (0, .18, 0), (0, .34, -.01), (0, .38, 0), (0, .42, .01), (.19, .32, 0), (-.19, .32, 0), (0, .60, -.20), (0, .31, -.11), (0, -.10, -.18)]
for s in (1, -1): J += [(.20 * s, .28, -.01), (.34 * s, .08, -.02), (.47 * s, -.10, 0), (.525 * s, -.175, .01)]
for s in (1, -1): J += [(.085 * s, -.14, 0), (.10 * s, -.46, .015), (.11 * s, -.775, -.01), (.12 * s, -.825, .10)]
J = np.array(J + [(0, .60, .12)]); HANG = np.array([.29, -.155, .04])
B.OJ, B.OPARENT, B.HANG = J, PARENT, HANG  # the ogre's posing code, on this skeleton
EYE = np.array([.054, .588])

# ---------------------------------------------------------------- body
def parts():
    P = [(0, "suit", ell((0, -.13, 0), (.122, .090, .098)), .03), (1, "suit", ell((0, .01, 0), (.108, .150, .086)), .05), (2, "suit", ell((0, .19, -.005), (.176, .140, .112)), .05), (3, "suit", cap((0, .28, -.01), (0, .45, .0), .058, .054), .02),
         (2, "plate", ell((0, .222, .022), (.166, .096, .098)), .003), (2, "plate", cap((0, .20, .075), (0, .125, .070), .050, .030), .02), (2, "gold", ell((0, .212, .116), (.040, .052, .018)), .003), (2, "core", ell((0, .212, .126), (.025, .036, .016)), .002),
         (2, "plate", cap((0, .315, -.012), (0, .385, -.004), .096, .078), .012), (2, "gold", ell((0, .398, -.002), (.083, .013, .081)), .003),
         (1, "plate", ell((0, .075, .070), (.062, .030, .026)), .003), (1, "plate", ell((0, .015, .068), (.052, .026, .024)), .003),
         (0, "gold", ell((0, -.082, .002), (.128, .022, .104)), .004), (0, "core", ell((0, -.082, .104), (.020, .018, .012)), .002),
         (5, "suit", ell((0, .600, -.012), (.136, .165, .156)), .01), (5, "plate", ell((0, .590, .022), (.116, .150, .140)), .003), (5, "plate", cap((0, .505, .078), (0, .455, .092), .052, .030), .03),
         (5, "gold", ell((0, .705, -.055), (.011, .105, .185), (20, 0, 0)), .004)]
    for s, a, l, e in ((1, 11, 19, 6), (-1, 15, 23, 7)):
        m = lambda x, y, z: (x * s, y, z)
        P += [(5, "plate", cap(m(.122, .600, .005), m(.180, .745, -.200), .030, .004), .008), (5, "plate", cap(m(.124, .565, -.005), m(.172, .620, -.185), .022, .003), .008), (5, "gold", ell(m(.128, .595, .005), (.018, .038, .038)), .004),
              (a, "suit", cap(J[a], J[a + 1], .060, .046), .035), (a + 1, "suit", cap(J[a + 1], J[a + 2], .046, .036), .02), (a + 1, "plate", cap(J[a + 1] * .72 + J[a + 2] * .28, J[a + 1] * .14 + J[a + 2] * .86, .055, .045), .003), (a + 1, "gold", ell(J[a + 1] * .12 + J[a + 2] * .88, (.052, .012, .050), (0, 0, 36 * s)), .003),
              (a + 1, "gold", cap(J[a + 1] * .8 + J[a + 2] * .2 + (.03 * s, 0, -.03), J[a + 1] * 1.1 - J[a + 2] * .1 + (.06 * s, .05, -.07), .018, .003), .004),
              (a + 2, "suit", ell(m(.502, -.140, .005), (.050, .043, .029), (0, 0, -50 * s)), .015), (a + 2, "suit", cap(m(.475, -.115, .022), m(.470, -.168, .060), .0175, .0145), .012),
              (l, "suit", cap(J[l], J[l + 1], .080, .058), .03), (l + 1, "suit", cap(J[l + 1], J[l + 2], .056, .044), .02), (l + 1, "plate", cap(m(.103, -.535, .022), m(.109, -.735, .008), .056, .044), .003), (l + 1, "gold", ell(m(.100, -.462, .056), (.036, .046, .024)), .003),
              (0, "plate", ell(m(.128, -.185, .004), (.040, .095, .082), (0, 0, 9 * s)), .003),
              (l + 2, "plate", ell(m(.113, -.812, .012), (.050, .046, .080)), .012), (l + 3, "plate", ell(m(.120, -.831, .104), (.044, .031, .064)), .02), (l + 2, "gold", ell(m(.110, -.765, .000), (.052, .013, .054)), .003)]
        for z, x, y in ((-.026, .570, -.235), (-.004, .582, -.242), (.018, .580, -.238), (.038, .566, -.226)): P.append((a + 3, "suit", cap(m(.518, -.162, .005 + (z - .005) * .8), m(x, y, z), .016, .012), .005))
        big = 1 if s > 0 else .82  # one shoulder outranks the other
        P += [(e, "plate", ell(m(.222, .325, -.004), (.092 * big, .058 * big, .092 * big), (0, 0, -26 * s)), .003), (e, "gold", ell(m(.246, .292, -.004), (.086 * big, .016, .086 * big), (0, 0, -26 * s)), .003)]
        if s > 0: P += [(e, "plate", cap((.245, .350, 0), (.385, .475, -.05), .040, .004), .02), (e, "gold", cap((.275, .325, 0), (.420, .390, -.05), .028, .003), .012)]
        else: P += [(e, "gold", cap((-.235, .350, 0), (-.320, .410, -.03), .026, .003), .012)]
    return P
def sculpt(ps, p):
    d = None
    for _, _, f, k in ps:
        e = f(p)
        if d is None: d = e; continue
        h = np.maximum(k - abs(d - e), 0) / k; d = np.minimum(d, e) - h * h * k * .25
    return d
def halo(p):  # a broken ring with six points, floating behind the head
    x, y, z = (p - J[HALO]).T; r, a = np.hypot(x, y), np.arctan2(y, x); k = np.pi / 3; b = abs((a + k / 2) % k - k / 2)
    ring = np.maximum(np.hypot(r - .265, z) - .0125, (.10 - b) * .26); tip = (abs(r * np.cos(b) - .285) * .62 + r * np.sin(b) * 1.9 + abs(z) * 1.9) * .5 - .024
    return np.minimum(ring, tip)
def cape(nu=30, nv=34):
    """Two skins of cloth with folds that deepen towards a pointed hem, hung from the shoulders."""
    u, v = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv)); drop = .86 + .09 * np.cos(u * np.pi * 3) - .10 * abs(u) + .05 * u
    x = u * (.150 + .20 * v ** .8); y = .335 - .02 * u * u - v * drop; z = -.108 - .115 * v ** .7 + .10 * u * u * (1 - .55 * v) + .026 * v * np.cos(u * np.pi * 3.5 + .5)
    P = np.stack([x, y, z], -1); N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); N /= np.linalg.norm(N, axis=-1, keepdims=True); N *= np.sign(-N[..., 2:].mean())
    V = np.concatenate([(P + N * .005).reshape(-1, 3), (P - N * .005).reshape(-1, 3)]); n = nu * nv; i = np.arange(n).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 4)
    F = np.concatenate([q[:, [0, 1, 2]], q[:, [1, 3, 2]]]); Nn = np.concatenate([N.reshape(-1, 3), -N.reshape(-1, 3)])
    if (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * Nn[F].sum(1)).sum() < 0: F = F[:, ::-1]
    edge = np.concatenate([i[0], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]]); a, b = edge, np.roll(edge, -1); F = np.concatenate([F, F[:, ::-1] + n, np.stack([a, b, a + n], 1), np.stack([b, b + n, a + n], 1), np.stack([a, a + n, b], 1), np.stack([b, a + n, b + n], 1)])
    w = np.zeros((2 * n, NB)); lo = ease((.20 - V[:, 1]) / .50); top = ease((.345 - V[:, 1]) / .10); w[:, 2] = 1 - top; w[:, CAPE1] = top * (1 - lo); w[:, CAPE2] = top * lo
    return V, F, Nn, w, np.tile(np.stack([u, v], -1).reshape(-1, 2), (2, 1))

# ---------------------------------------------------------------- motion
def hand(*k):  # hand(amount, place, amount, place, ...): each pulls the hand further from hanging
    h = HANG.copy()
    for a, p in zip(k[::2], k[1::2]): h = h + a * (np.asarray(p, float) - h)
    return h
def mix(k, a, b): return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k
OUT, SIDE = (1, -.4, -.2), (.7, -.7, -.3)
def pose(cape=5, hem=4, sway=0, **o):  # cape and hem: degrees the cloth swings back from the body
    o["jaw"] = (B.JAW_REST + cape) / 26; o["gut"] = (hem, 0, sway); o.setdefault("curlL", 28); o.setdefault("curlR", 28); return o
def idle(t):
    s, b = wave(t, .25), wave(t, .5); return pose(6 + 3 * s, 5 + 5 * wave(t, .25, -.15), 4 * wave(t, .25, .1), root=(.008 * s, -.016 + .004 * b, 0), rot=(0, 0, -s), chest=(-2 + 1.2 * b, 0, s), head=(1.2 * wave(t, .5, .2), 0, s), handL=HANG + (.03, .012 * b, 0), handR=HANG + (.03, .012 * b, 0), footL=(.02, 0, .02), footR=(.02, 0, -.02), ears=2 * b, hat=(0, .012 * wave(t, .5, .3), 0))
STRIDE, DOWN, BEAT, DASH = .25, .58, 1.12, 3.6
def tread(p):  # heel first, roll, push off from the toes
    p %= 1
    if p < DOWN: s = p / DOWN; r = ease((s - .62) / .38); return STRIDE * (1 - 2 * s), .052 * r + .008 * (1 - ease(s / .16)), 30 * r - 13 * (1 - ease(s / .16))
    k = (p - DOWN) / (1 - DOWN); return STRIDE * (2 * ease(k) - 1), .052 * (1 - k) + .008 * k + .055 * np.sin(np.pi * k), 30 - 43 * ease(k) + 14 * np.sin(np.pi * k)
def walk(p):  # unhurried: long steps, still head, hands low and open, the cape does the talking
    zl, yl, al = tread(p); zr, yr, ar = tread(p + .5); c, b = wave(p, 1, .22), wave(p, 2, -.25)
    return pose(30 + 5 * wave(p, 2, .1), 15 + 9 * wave(p, 2, -.12), 7 * wave(p, 1, .05), root=(.012 * wave(p, 1, -.04), -.036 + .022 * b, 0), rot=(3, 10 * c, -2 * wave(p, 1)), spine=(-2, -4 * c, 0), chest=(-6, -15 * c, 2.5 * wave(p, 1)), head=(4 - b, 9 * c, 0), footL=(-.035, yl, zl), fpL=al, footR=(-.035, yr, zr), fpR=ar, fyL=5, fyR=5,
        handL=(.34, -.10 + .03 * abs(c), .03 - .17 * c), handR=(.34, -.10 + .03 * abs(c), .03 + .17 * c), elbowL=(.7, -.3, -.8), elbowR=(.7, -.3, -.8), wristL=(-14 - 8 * c, 0, 0), wristR=(-14 + 8 * c, 0, 0), curlL=12, curlR=12, ears=2 * b, hat=(0, .012 * b, 0))
def run(p):  # does not run: skims the floor
    s, b = wave(p, 1), wave(p, 2, .1)
    return pose(52 + 4 * b, 14 + 9 * wave(p, 2, -.15), 6 * s, root=(0, .07 + .012 * s, .02), rot=(40, 0, 2 * s), spine=(-6, 0, 0), chest=(-10, 0, 0), head=(-26, 0, 0), air=1, footL=(-.03, .10, -.05 + .01 * s), fpL=52, footR=(-.03, .24 + .01 * s, -.10), fpR=62, handL=(.40, -.08 + .01 * b, -.16), handR=(.40, -.08 - .01 * b, -.16), elbowL=(1, 0, -.4), elbowR=(1, 0, -.4), wristL=(-30, 0, 0), wristR=(-30, 0, 0), curlL=8, curlR=8, ears=14, hat=(0, 0, -.02))
def lotus(k, y=0): return dict(root=(0, (-.31 + y) * k, 0), air=k, footL=(-.160 * k, .49 * k, .20 * k), footR=(-.160 * k, .47 * k, .27 * k), fpL=35 * k, fpR=35 * k, fyL=-30 * k + 12 * (1 - k), fyR=-30 * k + 12 * (1 - k))
KNEE = (.26, -.08, .20)
def sit(t):  # meditates, a hand's breadth above the floor
    b = wave(t, .25); return pose(10 + 2 * b, 12 + 4 * b, 0, **lotus(1, .025 * b), chest=(-2 + b, 0, 0), head=(3 + b, 0, 0), handL=KNEE, handR=KNEE, wristL=(-60, 0, 0), wristR=(-60, 0, 0), elbowL=OUT, elbowR=OUT, curlL=12, curlR=12, hat=(0, .02 * b, 0))
def sleep(t):
    b = wave(t, .2); return pose(8 + 2 * b, 10 + 3 * b, 0, **lotus(1, -.03 + .018 * b), rot=(5, 0, 4 * b), chest=(8 + 2 * b, 0, 0), head=(24 + 3 * b, 0, 7), handL=KNEE, handR=KNEE, elbowL=OUT, elbowR=OUT, eye=1, hat=(0, -.03, 0))
CROSS = (.02, .10, .20)
def held(t):  # arms folded: carried, but on own terms
    s, b = wave(t, .5), wave(t, 1); return pose(12 + 12 * s, 16 + 14 * wave(t, .5, -.15), 8 * s, root=(0, .05, 0), rot=(4 + 4 * s, 0, 5 * s), air=1, chest=(-4, 0, 0), head=(4, 14 * s, -4 * s), handL=CROSS, handR=(.03, .055, .225), elbowL=OUT, elbowR=OUT, footL=(0, .02, .05 * s), footR=(-.03, .10, -.12 + .05 * s), fpL=28, fpR=50)
def fall(t):  # one knee up, one fist down
    a, b = wave(t, 3), wave(t, 4, .2); return pose(122 + 6 * a, 26 + 12 * b, 5 * b, rot=(16, 0, 2 * a), air=1, chest=(4, -14, 0), head=(12, 10, 0), handR=(.24, -.10, .22), handL=(.48, .50, -.10), elbowR=SIDE, elbowL=OUT, curlR=80, curlL=10, footL=(.02, .26, .20), fpL=30, footR=(.02, .08, -.16), fpR=55)
def land(t):  # the ground gets the worst of it
    k = keys(t, 0, 1, .9, 1, 1.7, 0); f = during(t, 1.8, 2.7, .25)
    return pose(keys(t, 0, 95, .5, 30, 1.7, 8), keys(t, 0, 40, .7, 6, 1.7, 5), 0, root=(0, -.36 * k - .016 * (1 - k), 0), rot=(20 * k, 0, 0), spine=(12 * k, 0, 0), chest=(6 * k, -14 * k, 0), head=(-26 * k * ease((t - .4) / .4) + 10 * k, 0, 0), footL=(.05 * k, 0, .17 * k), footR=(.07 * k, .06 * k, -.24 * k), fpR=52 * k, handR=hand(k, (.20, -.20, .28)), handL=hand(k, (.42, .34, -.20), f, (.24, .02, .10)), elbowR=(1, -.1, 0), elbowL=OUT, curlR=28 + 55 * k, curlL=28, hat=(0, .06 * during(t, 0, .4, .1), 0))
def pet(t):  # hand on heart, a small bow
    k = during(t, .1, 3.0, .35); b = during(t, .6, 2.3, .4); return pose(6 + 10 * b, 5 + 8 * b, 0, root=(0, -.016, -.02 * b), rot=(9 * b, 0, 0), spine=(8 * b, 0, 0), head=(12 * b, 0, 7 * k), handR=hand(k, (.02, .17, .17)), elbowR=OUT, handL=hand(k, (.38, -.06, -.02)), elbowL=OUT, curlR=8, curlL=8, eye=1. * during(t, .9, 2.0, .2))
def wake(t):  # unfolds, then every light comes on at once
    k = keys(t, 0, 1, .9, 0); r = during(t, .8, 2.7, .35); o = lotus(k); o["root"] = (0, o["root"][1] - .016 * (1 - k), 0)
    return pose(8 + 30 * r, 6 + 16 * r + 5 * wave(t, 2) * r, 0, **o, chest=(8 * k - 12 * r, 0, 0), head=(20 * k - 16 * r, 0, 0), eye=keys(t, .7, 1, 1.0, 0), handL=hand(k, KNEE, r, (.46, .16, .06)), handR=hand(k, KNEE, r, (.46, .16, .06)), elbowL=OUT, elbowR=OUT, wristL=(-40 * r, 0, 0), wristR=(-40 * r, 0, 0), curlL=28 - 24 * r, curlR=28 - 24 * r, ears=12 * r, hat=(0, .05 * r, 0))

def fire(t):  # gathers it, then lets the street have it
    g = during(t, .15, 1.7, .3); a = during(t, 1.6, 3.9, .15); s = keys(t, 1.7, -1, 3.7, 1); e = during(t, 4.1, 5.2, .25); q = wave(t, 13) * .004 * a
    return pose(8 + 10 * g + 28 * a + 4 * wave(t, 5) * a, 8 + 14 * a + 5 * wave(t, 4) * a, 0, root=(q, -.016 - .07 * g - .09 * a, -.04 * a), rot=(5 * a, 0, 0), chest=(4 * g, 14 * s * a, 0), head=(6 * g - 4 * a, 8 * s * a, 8 * e), handL=hand(g, (.09, .04, .26), a, (.05, .20, .42), e, (.22, .22, .30)), handR=hand(g, (.09, .10, .26), a, (.05, .26, .42)), elbowL=SIDE, elbowR=SIDE, wristL=(-70 * a, 0, 0), wristR=(-70 * a, 0, 0), curlL=28 - 22 * (g + a) + 60 * e, curlR=28 - 22 * (g + a), footL=(.05 * (g + a), 0, .13 * max(g, a)), footR=(.05 * (g + a), 0, -.13 * max(g, a)), fpR=12 * a, ears=8 * a, hat=(0, .03 * a, 0))
def storm(t):  # calls it down, holds it, puts it in the floor
    u = during(t, .3, 2.7, .3); sh = wave(t, 14) * during(t, 1.0, 2.6, .1); d = keys(t, 2.6, 0, 2.85, 1, 3.7, 1, 4.6, 0)
    return pose(8 + 26 * u + 40 * during(t, 2.8, 3.8, .2) + 5 * wave(t, 5) * u, 6 + 14 * u, 0, root=(.005 * sh, -.016 + .13 * keys(t, 2.4, 0, 2.62, 1, 2.8, 0) - .34 * d, 0), rot=(18 * d, 0, 0), spine=(12 * d, 0, 0), chest=(-9 * u, -16 * u + 14 * d, 0), head=(-20 * u + 4 * d, 0, 0), handR=hand(u, (.23, .73, .04), d, (.12, -.18, .28)), elbowR=(1, .1, -.2), handL=hand(u, (.40, .02, -.06), d, (.44, .26, -.14)), elbowL=OUT, curlR=28 - 20 * u + 60 * d, curlL=10, footL=(.05 * u + .05 * d, 0, .16 * d), footR=(.05 * u + .06 * d, .05 * d, -.22 * d), fpR=48 * d, ears=14 * u + 6 * d, hat=(0, .06 * u, 0))
def frost(t):  # one stomp, one winter
    l = during(t, .5, 1.05, .22); s = during(t, 1.0, 3.6, .15); r = keys(t, 1.0, 0, 1.9, 1, 3.4, 1, 4.1, 0); e = during(t, 3.9, 4.6, .2)
    return pose(7 + 22 * s, 6 + 12 * s + 3 * wave(t, 2) * s, 0, root=(0, -.016 + .02 * l - .09 * s, 0), rot=(-5 * l + 4 * s, 0, 0), chest=(-4 * r, 0, 0), head=(6 * l - 8 * r, 0, 0), footL=(.03 * s, .22 * l, .10 * l + .08 * s), fpL=-8 * l, footR=(.05 * s, 0, -.07 * s), handL=hand(l, (.34, .22, .10), s, mix(r, (.36, -.10, .20), (.42, .32, .16))), handR=hand(l, (.34, .22, .10), s, mix(r, (.36, -.10, .20), (.42, .32, .16)), e, (.16, .30, .30)), elbowL=OUT, elbowR=OUT, wristL=(-60 * s, 0, 0), wristR=(-60 * s, 0, 0), curlL=20, curlR=20 + 50 * e, ears=10 * r, hat=(0, .04 * r, 0))
JUMPS = ((.9, 0), (1.9, .62), (2.9, -.62), (4.1, 0))  # when, and where to
def warp(t):  # over here. no, over here.
    x = [v for a, v in ((0, 0), *JUMPS) if t >= a][-1]; i = sum(t >= a for a, _ in JUMPS); c = during(t, .2, .9, .2); up = .42 * (i == 2) * (1 - .5 * ease((t - 1.9) / 1.0)); p1, p2, p3 = i == 1, i == 2, i == 3; e = during(t, 4.15, 5.2, .25)
    return pose(8 + 8 * c + 46 * p2 + 20 * p3, 6 + 20 * p2 + 10 * p3, 0, root=(x, -.016 - .10 * c + up - .10 * p3, 0), rot=(6 * c, 0, 0), yaw=(-60 * p1 + 0 * p2 - 70 * p3), chest=(4 * c, 0, 0), head=(6 * c - 6 * e, 0, 9 * e), air=float(p2), footL=(.05 * p3, .20 * p2, .12 * p2 + .14 * p3), footR=(.05 * p3, .06 * p2, -.12 * p2 - .14 * p3), fpL=25 * p2, fpR=45 * p2 + 14 * p3,
        handL=hand(c, (.06, .18, .24), p1, (.02, .10, .20), p2, (.46, .34, -.05), p3, (.07, .20, .42), e, (.44, .02, .05)), handR=hand(c, (.06, .14, .26), p1, (.03, .055, .225), p2, (.46, .34, -.05), p3, (.34, .20, -.16), e, (.44, .02, .05)), elbowL=OUT, elbowR=OUT, wristL=(-60 * p3 - 40 * e, 0, 0), curlL=20, curlR=20 + 50 * p3)
def echo(t):  # a kata for three, and all three are Vesper
    k = during(t, .7, 4.9, .25); a, b, c, d = during(t, .9, 1.7, .14), during(t, 1.75, 2.5, .14), during(t, 2.55, 3.45, .16), during(t, 3.55, 4.8, .2); z = during(t, .1, .8, .18)
    return pose(8 + 16 * k + 10 * wave(t, 1.2) * k, 6 + 12 * k, 8 * wave(t, 1.2) * k, root=(0, -.016 - .08 * k - .06 * d, 0), yaw=keys(t, 2.5, 0, 3.4, 360), chest=(3 * k, 26 * a - 26 * b, 0), head=(-3 * k, -20 * a + 20 * b, 0), handL=hand(z, (.03, .20, .22), k, (.15, .20, .22), a, (.04, .24, .47), c, (.46, .28, .0), d, (.46, .26, .04)), handR=hand(z, (.03, .16, .24), k, (.15, .16, .20), b, (.04, .24, .47), c, (.46, .28, .0), d, (.12, .52, .14)), elbowL=SIDE, elbowR=SIDE, curlL=70 - 60 * d, curlR=70 - 60 * d, footL=(.06 * k, .26 * c * (1 - ease((t - 3.0) / .4)), .12 * k), fpL=20 * c, footR=(.06 * k, 0, -.12 * k), fpR=10 * k, ears=8 * k)
HITS = (1.5, 2.1, 2.6, 3.0, 3.3)
def shield(t):  # let them try
    k = during(t, .4, 4.3, .25); h = sum(during(t, a - .02, a + .24, .1) for a in HITS); p = during(t, 3.9, 4.6, .15); y = during(t, 2.3, 3.6, .25)
    return pose(8 + 16 * k + 20 * p, 6 + 10 * k + 3 * wave(t, 3) * k, 0, root=(0, -.016 - .07 * k - .02 * h, -.02 * h), rot=(-2 * h, 0, 0), chest=(-6 * p, -8 * k, 0), head=(2 * k, 0, 9 * y), handL=hand(k, (.12, .22, .38), p, (.46, .22, .12)), handR=hand(k, (.34, -.02, -.04), y, (.12, .50, .13), p, (.46, .22, .12)), elbowL=SIDE, elbowR=OUT, wristL=(-70 * k, 0, 0), curlL=8, curlR=28, footL=(.05 * k, 0, .11 * k), footR=(.05 * k, 0, -.11 * k), fpR=10 * k, eye=.55 * y, ears=9 * k)
def meteor(t):  # points at the sky; the sky answers; catches it
    c = during(t, .2, 1.5, .25); r = during(t, 1.5, 2.3, .18); h = during(t, 2.2, 2.75, .06); q = during(t, 3.3, 4.7, .3); d = during(t, 3.0, 3.6, .1) * wave(t, 5)
    return pose(8 + 14 * c + 60 * h + 14 * q, 6 + 10 * c + 24 * h, 0, root=(0, -.016 - .06 * r - .17 * h, -.05 * h), rot=(-3 * r + 7 * h, 0, 0), chest=(-8 * c, 24 * r - 28 * h, 0), head=(-16 * c - 10 * r + 4 * h, 8 * q, 8 * q), handR=hand(c, (.20, .74, .08), r, (.32, .10, -.18), h, (.05, .42, .43), .0, HANG), handL=hand(r, (.18, .16, .24), h, (.32, .04, -.10), q, (.26, .20 + .05 * d, .26)), elbowR=(1, -.1, -.3), elbowL=OUT, curlR=10 + 75 * max(r, h), curlL=28 + 40 * r, footL=(.05 * max(r, h), 0, .15 * max(r, h)), footR=(.06 * max(r, h), 0, -.16 * max(r, h)), fpR=15 * max(r, h), ears=10 * h, hat=(0, .05 * h, 0))
def spear(t):  # draws it out of the air, spins it, salutes
    k = during(t, .4, 5.3, .25); sp = during(t, 1.1, 2.5, .2); s1 = during(t, 2.5, 3.1, .15); s2 = during(t, 3.05, 3.7, .15); th = during(t, 3.7, 4.4, .12); f = during(t, 4.4, 5.3, .25)
    return pose(8 + 16 * k + 26 * (s1 + s2) + 14 * th, 6 + 12 * k, 10 * (s1 - s2), root=(0, -.016 - .07 * k - .08 * th + .07 * f, .05 * th), rot=(6 * th, 0, 0), yaw=keys(t, 2.5, 0, 3.6, 360), chest=(-3 * k, -20 * s1 + 24 * s2 - 24 * th, 0), head=(-3 * k, 10 * th, 0), handR=hand(k, (.28, .16, .30), sp, (.10, .30, .38), s1, (.44, .36, .12), s2, (.40, .02, .18), th, (.04, .24, .46), f, (.40, .12, .18)), elbowR=(1, -.5, 0), handL=hand(k, (.36, .06, -.08), th, (.40, .20, -.16), f, (.03, .17, .17)), elbowL=OUT, curlR=70, curlL=20, footL=(.05 * k, 0, .11 * k + .06 * th), footR=(.05 * k, 0, -.12 * k - .05 * th), fpR=12 * k, ears=6 * k)
def fly(t):  # no wings, no problem
    u = keys(t, .5, 0, 1.4, 1, 4.4, 1, 5.4, 0); b = wave(t, .5) * u; q = during(t, .1, .6, .15); r = keys(t, 1.9, 0, 2.9, 360)
    return pose(8 + 24 * u + 5 * wave(t, 1.3) * u, 8 + 22 * u + 8 * wave(t, 1.3, -.2) * u, 6 * b, root=(.22 * wave(t, .25, -.35) * u, -.016 - .12 * q + .62 * u + .03 * b, 0), air=u, yaw=r, rot=(-4 * u + 3 * b, 0, 3 * b), chest=(-8 * u, 0, 0), head=(-6 * u, 0, 4 * b), handL=hand(u, (.46, .10 + .03 * b, .08)), handR=hand(u, (.46, .10 - .03 * b, .08)), elbowL=OUT, elbowR=OUT, wristL=(-40 * u, 0, 0), wristR=(-40 * u, 0, 0), curlL=12, curlR=12, footL=(-.02 * u, .03 * u, .02 * u), footR=(-.02 * u, .16 * u, -.10 * u), fpL=45 * u, fpR=60 * u, ears=16 * u, hat=(0, .05 * u, 0))
def show(t):  # fire in one hand, frost in the other, then everything
    f = during(t, .3, 2.9, .3); i = during(t, 1.4, 2.9, .3); j = during(t, 2.8, 4.2, .2); u = keys(t, 4.1, 0, 5.0, 1, 7.0, 1, 7.35, 0); ch = during(t, 5.0, 6.6, .3); bl = during(t, 6.55, 7.2, .1); d = keys(t, 7.05, 0, 7.35, 1, 8.0, 1, 8.8, 0); w = during(t, 8.8, 10.2, .3); tr = wave(t, 13) * ch
    return pose(8 + 10 * f + 30 * u + 40 * bl + 26 * d + 5 * wave(t, 2), 6 + 20 * u + 18 * bl, 5 * wave(t, .5), root=(.006 * tr, -.016 - .05 * f - .06 * j + .60 * u - .32 * d, 0), air=u, yaw=keys(t, 5.1, 0, 6.5, 360), rot=(16 * d, 0, 0), spine=(8 * d + 10 * ch, 0, 0), chest=(8 * ch - 18 * bl - 6 * w, 0, 0), head=(-4 * f + 10 * ch - 14 * bl - 10 * d, 16 * i - 16 * f * (1 - i), 0),
        handL=hand(f, (.38, .22, .24), j, (.05, .20, .34), u, (.42, .12, .10), ch, (.08, .12, .26), bl, (.46, .42, .0), d, (.42, .30, -.16), w, (.44, .06, .08)), handR=hand(f, mix(i, HANG, (.38, .22, .24)), j, (.05, .24, .34), u, (.42, .12, .10), ch, (.08, .16, .26), bl, (.46, .42, .0), d, (.16, -.18, .28), w, (.23, .73, .04)), elbowL=OUT, elbowR=OUT, wristL=(-60 * f * (1 - j) - 50 * bl, 0, 0), wristR=(-60 * i * (1 - j) - 50 * bl, 0, 0), curlL=14, curlR=14 + 60 * d + 50 * w,
        footL=(.04 * f * (1 - u) + .05 * d, .10 * ch, .06 * f * (1 - u) + .14 * d + .08 * ch), footR=(.04 * f * (1 - u) + .06 * d, .12 * u * (1 - ch) + .05 * d, -.06 * f * (1 - u) - .22 * d), fpL=30 * u, fpR=50 * u + 46 * d * (1 - u), ears=8 * f + 16 * u, hat=(0, .05 * u + .05 * bl, 0))

ROOT = lambda x, y, z=0: (0, (x, y, z)); PALML, PALMR = (13, (.52, -.17, .03)), (17, (-.52, -.17, .03)); FEET, HEADTOP, HEART_ = ROOT(0, -.84, .04), (5, (0, .84, 0)), (2, (0, .21, .15))
def ring_of(kind, r, y, *ts): return [c for n, t in enumerate(ts) for c in cues(kind, ROOT(r * np.cos(n * 2.4), y, .4 * r * np.sin(n * 2.4)), t)]
GAGS = dict(
    idle=(idle, 4, 1, 30, 0, 0, ring_of(SPARK, .30, -.5, .5, 1.6, 2.7, 3.5)), sit=(sit, 4, 1, 34, 0, 0, ring_of(SPARK, .35, -.5, *every(.2, 3.9, .5))), sleep=(sleep, 5, 1, 34, 0, 0, cues(ZED, HEADTOP, .6, 1.7, 2.8)), held=(held, 2, 1, 34, 0, 0, []), fall=(fall, 1, 1, 48, 0, 0, ring_of(SPARK, .2, -.1, .1, .4, .7)),
    land=(land, 2.9, 0, 44, 0, 0, cues(RING, FEET, .03, .2) + cues(DUST, FEET, *every(.02, .16, .02)) + ring_of(SPARK, .45, -.75, *every(.05, .5, .05))),
    pet=(pet, 3.2, 0, 22, 0, 0, cues(HEART, HEADTOP, .9, 1.4, 1.9) + ring_of(SPARK, .3, -.2, *every(.7, 2.2, .25))), wake=(wake, 3, 0, 28, 0, 0, cues(RING, FEET, .95) + cues(GLINT, HEART_, 1.0) + ring_of(SPARK, .4, -.6, *every(.9, 2.2, .12))),
    show=(show, 10.6, 0, 26, .35, 0, cues(FLAME, (13, (.52, -.15, .06)), *every(.6, 2.7, .06)) + cues(ORB, PALMR, 1.6) + cues(FROST, ROOT(-.62, -.86), 1.8) + cues(FROST, ROOT(-.95, -.86, .1), 2.1) + cues(POW, (2, (0, .22, .42)), 3.0) + cues(ORB, (2, (0, .22, .40)), 3.05) + cues(RING, FEET, 4.2, 4.4) + ring_of(SPARK, .5, -.3, *every(4.2, 6.5, .07)) + cues(SHIELD, ROOT(0, .10), 3.2)
          + cues(BOLT, ROOT(-.45, .10), 5.1, 5.7, 6.2) + cues(BOLT, ROOT(.45, .10), 5.4, 5.95, 6.35) + cues(ORB, (2, (0, .14, .32)), 5.2, 6.0) + cues(GLINT, HEART_, 6.55, 6.6) + cues(POW, HEART_, 6.6) + cues(ECHO, FEET, 6.6) + cues(RING, FEET, 7.3, 7.4, 7.55) + cues(DUST, FEET, *every(7.3, 7.5, .03)) + [c for k, x in enumerate((.42, -.42, .72, -.72, 1.0, -1.0)) for c in cues(FROST, ROOT(x, -.86, .02), 7.35 + .07 * (k // 2))] + cues(BOLT, ROOT(-.25, .86), 9.05, 9.3) + cues(STAR, HEADTOP, 9.2, 9.4, 9.6)),
    fire=(fire, 5.6, 0, 52, 1, 1, cues(ORB, (2, (0, .07, .30)), .5) + cues(FLAME, ROOT(0, -.05, .30), *every(.5, 1.5, .10)) + cues(FLAME, (17, (-.53, -.19, .04)), *every(1.72, 3.75, .035)) + cues(RING, FEET, 1.7) + cues(FLAME, ROOT(.22, -.80, .1), *every(1.8, 3.6, .22)) + cues(FLAME, ROOT(-.24, -.80, .05), *every(1.9, 3.6, .22)) + cues(DUST, (13, (.55, -.22, .03)), 4.4, 4.6, 4.8)),
    storm=(storm, 5.4, 0, 30, 1, 1, cues(BOLT, (0, (-.24, .92, .0)), .95, 1.35, 1.75, 2.1, 2.35) + cues(ORB, PALMR, 1.0) + cues(GLINT, PALMR, 1.0, 1.8) + cues(RING, FEET, 2.82, 2.95, 3.1) + cues(BOLT, ROOT(.60, -.30), 2.84, 3.2) + cues(BOLT, ROOT(-.60, -.30), 2.9, 3.3) + cues(DUST, FEET, *every(2.82, 3.0, .025)) + ring_of(SPARK, .6, -.7, *every(2.85, 3.8, .07))),
    frost=(frost, 5, 0, 26, 1, 1, cues(RING, FEET, 1.06, 1.25) + [c for k, x in enumerate((.34, -.34, .62, -.62, .92, -.92, .48, -.48, .78, -.78)) for c in cues(FROST, ROOT(x, -.86, .05 - .02 * k), 1.1 + .10 * (k // 2))] + ring_of(SPARK, .6, -.4, *every(1.3, 3.4, .10)) + cues(GLINT, ROOT(.62, -.45), 2.3) + cues(GLINT, ROOT(-.5, -.5), 2.7)),
    warp=(warp, 5.6, 0, 30, 1, 1, [c for a, _ in JUMPS for c in cues(WARP, ROOT(0, 0), a - .30) + ring_of(SPARK, .25, -.3, *every(a + .02, a + .3, .04))]),
    echo=(echo, 5.6, 0, 40, 1, 1, cues(ECHO, FEET, .55) + cues(RING, FEET, .6, 4.7) + cues(POW, (2, (.02, .24, .60)), 1.05) + cues(POW, (2, (-.02, .24, .60)), 1.9) + ring_of(SPARK, .7, -.6, *every(.6, 4.6, .16))),
    shield=(shield, 5.2, 0, 34, 1, 1, cues(SHIELD, ROOT(0, 0), .65) + [c for a, (x, y) in zip(HITS, ((.62, .40), (.75, -.10), (.45, .62), (.80, .20), (.55, .50))) for c in cues(POW, ROOT(x * .4, y, x), a)] + cues(RING, FEET, 4.0, 4.12) + ring_of(SPARK, .8, 0, *every(3.95, 4.4, .035))),
    meteor=(meteor, 5.4, 0, 46, 1, 1, cues(GLINT, PALMR, .7) + cues(METEOR, (2, (0, .45, .55)), 1.55) + cues(POW, (2, (0, .44, .50)), 2.25, 2.3, 2.38) + cues(RING, FEET, 2.26, 2.4) + ring_of(FLAME, .5, .1, *every(2.26, 2.6, .035)) + cues(DUST, FEET, *every(2.3, 2.6, .03)) + cues(DUST, (17, (-.56, -.21, .03)), 3.3, 3.6)),
    spear=(spear, 5.8, 0, 38, 1, 1, cues(SPEAR, PALMR, .6) + cues(GLINT, PALMR, .6) + cues(RING, FEET, 2.6, 3.8) + ring_of(SPARK, .6, -.1, *every(1.1, 3.7, .11)) + cues(POW, (2, (0, .24, .72)), 3.85)),
    fly=(fly, 5.8, 0, 26, 1, .8, cues(RING, FEET, .58, .75) + cues(DUST, FEET, .56, .60, .64, .68) + ring_of(SPARK, .30, -.9, *every(.7, 4.8, .06)) + cues(RING, FEET, 5.2)))
def spinning(fn, dur):  # the halo turns all the time and is back where it began when the clip ends
    n = max(1, round(dur / 5)); return lambda t: (lambda o: o | dict(hatr=(0, 0, 360 * n * t / dur)))(fn(t))
GAGS = {k: (spinning(g[0], g[1]), *g[1:]) for k, g in GAGS.items()}

# ---------------------------------------------------------------- bake
HERO = dict(traits=dict(B.OGRE["traits"], walk_speed=2 * STRIDE / (DOWN * BEAT), run_speed=DASH, head_height=1.45, head_radius=.29, click_radius=.85, breath_y=.20, breath_z=.10, eye1_x=EYE[0], eye1_y=EYE[1], eye2_x=-EYE[0], eye2_y=EYE[1], eye_rx=.055, eye_ry=.040, eye_z=.08, nose_z=9, nose_y=9, lid_r=.012, lid_g=.013, lid_b=.026, strand=0, sheen=.9),
            wander=dict(walk=.34, run=.04, idle=.16, sit=.08, sleep=.05, cute=.33), tricks=dict(cute=1), postures={})
COLOUR = dict(suit=(40, 43, 66), plate=(222, 218, 210), gold=(214, 158, 66), core=(230, 250, 255)); ROUGH = dict(suit=135, plate=92, gold=66, core=255)
SEAMS = [[(.030, .150, .2), (.058, .115, .2), (.060, .02, .2), (.035, -.05, .2)], [(.085, -.24, .2), (.098, -.42, .2)], [(.20, .22, .12), (.31, .10, .12)], [(.170, -.25, 0), (.170, -.44, 0)], [(.050, .245, .2), (.135, .285, .2)], [(.050, .185, .2), (.120, .165, .2)], [(.108, -.56, .2), (.112, -.72, .2)], [(.37, .055, .15), (.45, -.06, .15)]]
def main():
    ps = parts(); f = lambda p: sculpt(ps, p); v, t, nrm = B.surface(f, (-.64, -.90, -.24), (.64, .90, .28), .0080, 30000)
    D = np.full((len(v), NB), 9.0)
    for b, _, g, _ in ps: D[:, b] = np.minimum(D[:, b], g(v))
    w = np.exp(-(D - D.min(1, keepdims=True)) / .012); w[w < .02] = 0; w /= w.sum(1, keepdims=True)
    hv, ht, hn = B.surface(halo, (-.34, .24, -.25), (.34, .96, -.15), .0055, 3000); hw = np.zeros((len(hv), NB)); hw[:, HALO] = 1; cv, ct, cn, cw, cu = cape()
    starts = [0, len(v), len(v) + len(hv)]; V, N, W = np.concatenate([v, hv, cv]), np.concatenate([nrm, hn, cn]), np.concatenate([w, hw, cw]); F = np.concatenate([t, ht + starts[1], ct + starts[2]])
    S = 1024; vm, F2, uv = B.unwrap(V, F, S); first = vm[F2[:, 0]]; col, rgh, done = np.zeros((S, S, 3), "u1"), np.zeros((S, S), "u1"), np.zeros((S, S), bool); seams = []
    for line in SEAMS:  # laid onto the surface, then painted as light
        k = np.array(line); u = np.linspace(0, len(k) - 1, 60); q = np.stack([np.interp(u, range(len(k)), k[:, i]) for i in range(3)], 1); toward = np.array((0, 0, -1.)) if k[0, 2] else np.array((-1., 0, 0)); q -= toward * (.12 if not k[0, 2] else 0)
        for _ in range(60): q += toward * np.clip(f(q), -.02, .02)[:, None]
        seams += [q, q * (-1, 1, 1)]
    from scipy.spatial import cKDTree
    light = cKDTree(np.concatenate(seams)); rng = np.random.default_rng(5); sky = np.c_[rng.uniform(-1, 1, 70), rng.uniform(.08, .97, 70), rng.uniform(.004, .0105, 70)]
    for n, sel in enumerate((first < starts[1], (first >= starts[1]) & (first < starts[2]), first >= starts[2])):
        p, dst = B.texels(V[vm][F2[sel]], uv[F2[sel]] * S, S); x, y, z = p.T; ax = abs(x)
        if n == 1: c = np.tile(np.array(COLOUR["core"], float), (len(p), 1)); r = np.full(len(p), 255.); g = np.hypot(x, y - J[HALO][1]) > .315; c[g] = COLOUR["gold"]; r[g] = ROUGH["gold"]
        elif n == 2:
            uv3 = np.zeros((len(V), 3)); uv3[starts[2]:, :2] = cu; a, b, _ = B.texels(uv3[vm][F2[sel]], uv[F2[sel]] * S, S)[0].T; b = b.clip(0, 1); mist = .5 + .25 * np.sin(a * 5 + b * 7) + .25 * np.sin(a * 9 - b * 5 + 2)
            c = np.array((24, 20, 62.)) * (1 - b[:, None]) + np.array((92, 34, 128.)) * b[:, None] + np.array((70, 50, 110.)) * (mist ** 3 * b)[:, None]; r = np.full(len(p), 170.); width = .150 + .20 * b ** .8
            near = np.zeros(len(p), bool)
            for sa, sb, sr in sky: near |= np.hypot((a - sa) * width, (b - sb) * .90) < sr
            near |= (b > .982) | (abs(a) > .975) & (b > .06); c[near] = COLOUR["core"]; r[near] = 255
        else:
            dist = np.stack([g(p) for _, _, g, _ in ps], 1); i = dist.argmin(1); kind = np.array([k for _, k, _, _ in ps])[i]; bone = np.array([b for b, *_ in ps])[i]; c = np.array([COLOUR[k] for k in kind], float); r = np.array([ROUGH[k] for k in kind], float)
            two = np.sort(dist, 1); crease = (two[:, 1] - two[:, 0] < .0035) & (kind == "plate") & (bone != 5); c[crease] *= .45  # dark joints between plates
            on = (light.query(p)[0] < .0062) & (kind != "gold"); face = (bone == 5) & (z > .05)
            visor = face & (abs(y - .592 - .22 * (ax - .05)) < .040 - .10 * np.maximum(ax - .075, 0)) & (ax < .112) & (kind != "gold"); c[visor] = (14, 15, 26); r[visor] = 60; on &= ~visor
            u = (ax - EYE[0]) / .042; eye = visor & (abs(y - EYE[1] - .42 * (ax - EYE[0])) < .0200 * np.sqrt(np.maximum(1 - u * u, 0))) & (y < EYE[1] + .42 * (ax - EYE[0]) + .006); on |= eye
            c[on] = COLOUR["core"]; r[on] = 255
        col[dst[:, 0], dst[:, 1]] = c.clip(0, 255); rgh[dst[:, 0], dst[:, 1]] = r; done[dst[:, 0], dst[:, 1]] = True
    col, rgh = B.spread(~done, col, rgh); bump = np.dstack([np.full((S, S), 128, "u1")] * 2 + [rgh])  # the third channel is roughness; 255 means it glows
    def cycle(fn, dur, speed, nf=32): q, r, _ = zip(*(B.ogre_pose(fn(i / nf)) for i in range(nf))); return dur, speed, np.array(q), np.array(r)
    clips = dict(walk=cycle(walk, BEAT, 2 * STRIDE / (DOWN * BEAT), 40), run=cycle(run, .9, DASH))
    B.write("vesper", HERO, V[vm], N[vm], uv, F2, W[vm], J, clips, col, bump, PARENT, B.ogre_gags(GAGS))
def motion():  # swap the clips in the finished file, keeping the model
    f = B.HERE / "pets" / "vesper.pet"; b = f.read_bytes(); b = b[:b.rindex(b"GAGS")] + B.ogre_gags(GAGS); f.write_bytes(b[:8] + len(b).to_bytes(4, "little") + b[12:])
if __name__ == "__main__": motion() if "motion" in B.sys.argv else main()
