"""Bakes pets/yuvraj.pet: a cartoon of one real person, made from a photo that is not included.
  uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas --with scikit-image yuvraj.py
Add `motion` to refresh only the animations, which takes seconds."""
import numpy as np
import bake as B
from bake import ell, cap, ease, keys, during, wave, cues, every, HOLO, POW, GLINT, COFFEE, CABLE, NOTE, HEART, DROP, DUST, ZED, STAR, NB

GLASSES, JAW, HAIR, BROW = 8, 9, 10, 27
PARENT = list(B.PARENT); PARENT[GLASSES] = PARENT[JAW] = PARENT[HAIR] = PARENT[BROW] = 5
J = [(0, -.16, 0), (0, -.02, 0), (0, .12, 0), (0, .27, -.01), (0, .31, 0), (0, .35, .01), (.185, .56, 0), (-.185, .56, 0), (0, .62, .0), (0, .50, .02), (0, .73, .0)]
for s in (1, -1): J += [(.20 * s, .21, -.01), (.36 * s, .02, -.02), (.50 * s, -.15, 0), (.56 * s, -.225, .01)]
for s in (1, -1): J += [(.09 * s, -.20, 0), (.10 * s, -.49, .015), (.11 * s, -.775, -.01), (.12 * s, -.825, .10)]
J = np.array(J + [(0, .685, .17)])
HANG = np.array([.30, -.225, .05])
B.OJ, B.OPARENT, B.HANG = J, PARENT, HANG  # the ogre's posing code, on this skeleton
EYE = np.array([.064, .574, .148])
HEAD = .88  # the head is sculpted large, for detail, and shrunk about the neck at the end
def shrink(p, k=1.): return np.asarray(p, float) + (np.asarray(p, float) - J[5]) * (HEAD - 1) * k

# ---------------------------------------------------------------- body
def mouth(p):  # signed angle below the smile line, degrees, hinged at the jaw joint
    return np.degrees(np.arctan2(J[JAW][1] + 3.8 * p[:, 0] ** 2 - p[:, 1], np.maximum(p[:, 2] - .02, .02))) - 13
def lock(pts, r0, r1, k=.042):  # a wavy strand of hair through these points, thinner towards the end
    pts = np.array(pts, float); u = np.linspace(0, len(pts) - 1, 3 * len(pts)); C = np.stack([np.interp(u, range(len(pts)), pts[:, i]) for i in range(3)], 1); C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4; rad = np.linspace(r0, r1, len(C))
    return [(HAIR if a[2] > 0 and a[1] > .70 else 5, "hair", cap(a, b, ra, rb), k) for a, b, ra, rb in zip(C, C[1:], rad, rad[1:])]
def parts():
    P = [(0, "cargo", ell((0, -.20, -.005), (.155, .10, .115)), .03), (0, "jacket", ell((0, -.125, 0), (.180, .062, .130)), .02), (1, "jacket", ell((0, -.02, 0), (.162, .16, .114)), .05), (2, "jacket", ell((0, .135, -.01), (.210, .155, .122)), .05),
         (3, "skin", cap((0, .20, -.01), (0, .40, .01), .074, .076), .02),
         (5, "skin", ell((0, .565, .015), (.166, .215, .182)), .03), (5, "skin", ell((0, .462, .045), (.126, .128, .146)), .04),
         (5, "skin", ell((0, .531, .202), (.026, .027, .038)), .018), (5, "skin", cap((0, .612, .176), (0, .540, .208), .015, .020), .02), (5, "skin", ell((.024, .524, .192), (.018, .016, .022)), .012), (5, "skin", ell((-.024, .524, .192), (.018, .016, .022)), .012),
         (5, "beard", cap((.0, .497, .194), (.070, .478, .162), .019, .013), .012), (5, "beard", cap((.0, .497, .194), (-.070, .478, .162), .019, .013), .012), (JAW, "beard", ell((0, .392, .112), (.080, .066, .090)), .04),
         (5, "teeth", ell((0, .478, .136), (.078, .024, .052)), .002),
         (5, "hair", ell((0, .645, -.055), (.186, .178, .172)), .02), (5, "hair", ell((0, .53, -.10), (.140, .14, .095)), .03)]
    for s, a, l, e in ((1, 11, 19, 6), (-1, 15, 23, 7)):
        m = lambda x, y, z: (x * s, y, z)
        P += [(5, "eye", ell(EYE * (s, 1, 1), (.041, .033, .049)), .004), (BROW, "hair", ell(m(.066, .690, .166), (.054, .0145, .020), (0, 16 * s, -4 * s)), .006), (e, "skin", ell(m(.176, .555, -.005), (.022, .048, .034), (0, 20 * s, 0)), .012),
              (l, "cargo", ell(m(.176, -.425, -.005), (.024, .068, .056), (0, 0, 3 * s)), .008),
              (a, "jacket", cap(J[a], J[a + 1], .066, .054), .035), (a + 1, "jacket", cap(J[a + 1], J[a + 2] * (.98, 1, 1), .054, .048), .02), (a + 1, "jacket", ell(J[a + 2] * (.97, .9, 1), (.054, .030, .052), (0, 0, 39 * s)), .008),
              (a + 2, "skin", ell(m(.532, -.190, .005), (.054, .046, .030), (0, 0, -50 * s)), .015), (a + 2, "skin", cap(m(.505, -.165, .022), m(.500, -.220, .062), .018, .015), .012),
              (l, "cargo", cap(J[l], J[l + 1], .090, .073), .03), (l + 1, "cargo", cap(J[l + 1], J[l + 2], .073, .067), .02), (l + 1, "cargo", ell(m(.110, -.745, -.005), (.074, .028, .074)), .01),
              (l + 2, "shoe", ell(m(.117, -.815, .025), (.060, .047, .098)), .02), (l + 3, "shoe", ell(m(.122, -.826, .105), (.057, .036, .062)), .03)]
        for z, x, y in ((-.026, .600, -.285), (-.004, .612, -.292), (.018, .610, -.288), (.038, .596, -.276)): P.append((a + 3, "skin", cap(m(.548, -.212, .005 + (z - .005) * .8), m(x, y, z), .0165, .0135), .005))
        # long waves from the parting, over the ears and behind them down to the collar, where they turn out
        P += lock([m(.02, .800, .118), m(.090, .842, .122), m(.158, .795, .098), m(.186, .722, .040), m(.194, .650, -.045), m(.200, .560, -.075), m(.176, .475, -.080), m(.200, .400, -.070), m(.222, .385, -.062)], .042, .012)
        P += lock([m(.02, .835, .050), m(.100, .852, .040), m(.168, .790, .000), m(.194, .700, -.060), m(.196, .600, -.115), m(.166, .500, -.128), m(.176, .400, -.128), m(.200, .362, -.126)], .048, .014)
        P += lock([m(.02, .840, -.040), m(.095, .832, -.075), m(.150, .755, -.130), m(.158, .650, -.172), m(.138, .545, -.178), m(.108, .450, -.166), m(.112, .370, -.166), m(.130, .340, -.176)], .050, .015)
    P += lock([(0, .800, -.130), (0, .700, -.195), (.01, .580, -.205), (-.01, .460, -.180), (.015, .365, -.178), (.03, .335, -.190)], .056, .018)
    P += [(5, "hair", ell((0, .470, -.120), (.165, .105, .058)), .05)]
    P += lock([(.03, .812, .120), (-.035, .822, .150), (-.095, .785, .152), (-.140, .725, .118), (-.160, .690, .075)], .025, .010, .03)  # the wave that falls over the forehead
    a = np.radians(np.linspace(38, 322, 15)); rim = lambda y, k: np.stack([k * .104 * np.sin(a), y - .045 * np.maximum(np.cos(a), 0) ** 2, -.004 + k * .100 * np.cos(a)], 1)  # stand-up collar, open in front
    for y, k in ((.268, 1.02), (.292, 1.0), (.316, 1.02)): C = rim(y, k); P += [(2, "collar", cap(u, v, .0165), .010) for u, v in zip(C, C[1:])]
    arc_ = lambda y, x: np.array((x, y, .232 - 1.9 * x * x)); xs = np.linspace(-.165, .165, 9); G = []
    for a, b in zip(xs, xs[1:]): G += [(GLASSES, "silver" if abs(a + b) > .07 else "black", cap(arc_(.648, a), arc_(.648, b), .021), .003), (GLASSES, "silver", cap(arc_(.628, a), arc_(.628, b), .015), .003)]
    for a, b in zip(xs[1:-1], xs[2:-1]): G.append((GLASSES, "black", cap(arc_(.520 + 2 * max(0, abs(a) - .10), a), arc_(.520 + 2 * max(0, abs(b) - .10), b), .0068), .003))
    for s in (1, -1):
        G += [(GLASSES, "black", cap(arc_(.63, .128 * s), arc_(.53, .122 * s), .0068), .004)]
        for y in (.650, .625): G += [(GLASSES, "silver", cap((.165 * s, y, .180), (.206 * s, y - .006, .080), .020), .012), (GLASSES, "silver", cap((.206 * s, y - .006, .080), (.212 * s, y - .025, -.04), .019, .012), .012)]
    return P, G
def sculpt(ps, p, body):
    d = None
    for _, c, f, k in ps:
        if c == "teeth": continue
        e = f(p)
        if d is None: d = e; continue
        h = np.maximum(k - abs(d - e), 0) / k; d = np.minimum(d, e) - h * h * k * .25
    if body:
        gap = (abs(mouth(p)) - B.JAW_REST / 2) * np.pi / 180 * np.maximum(p[:, 2] - .02, .02); cut = np.maximum.reduce([gap, abs(p[:, 0]) - .086, .09 - p[:, 2], .30 - p[:, 1], p[:, 1] - .56])
        d = np.minimum(np.maximum(d, -cut), np.maximum(next(f for _, c, f, _ in ps if c == "teeth")(p), np.radians(mouth(p)) * np.maximum(p[:, 2] - .02, .02)))  # upper row only, clear of the lower lip
    return d
def cable():
    """A thin tube from the left temple down into the jacket; each ring is weighted from head to chest."""
    k = np.array([(.212, .60, -.03), (.222, .52, -.02), (.215, .43, .03), (.190, .34, .085), (.165, .26, .125), (.150, .17, .135), (.135, .08, .125), (.12, .02, .10)])
    u = np.linspace(0, len(k) - 1, 40); C = np.stack([np.interp(u, range(len(k)), k[:, i]) for i in range(3)], 1)
    for _ in range(6): C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); X = np.cross(T, (0, 0, 1)); X /= np.linalg.norm(X, axis=1, keepdims=True); Y = np.cross(T, X); n = 6
    a = np.arange(n) / n * 2 * np.pi; N = (X[:, None] * np.cos(a)[None, :, None] + Y[:, None] * np.sin(a)[None, :, None]).reshape(-1, 3); V = np.repeat(C, n, 0) + N * .0075
    F = np.array([t for i in range(len(C) - 1) for j in range(n) for q in [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + j, (i + 1) * n + (j + 1) % n)] for t in ((q[0], q[2], q[1]), (q[1], q[2], q[3]))])
    if (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F].sum(1)).sum() < 0: F = F[:, ::-1]
    w = np.zeros((len(V), NB)); w[:, 5] = ease((V[:, 1] - .24) / .28); w[:, 2] = 1 - w[:, 5]; return V, F, N, w

def kada(s, n=40, m=8):
    """A steel bangle, loose on the wrist."""
    ax = np.array((.64 * s, -.77, .09)); ax /= np.linalg.norm(ax); X = np.cross(ax, (0, 0, 1)); X /= np.linalg.norm(X); Y = np.cross(ax, X); c = np.array((.513 * s, -.168, .006))
    a, b = np.meshgrid(np.arange(n) / n * 2 * np.pi, np.arange(m) / m * 2 * np.pi, indexing="ij"); a, b = a.ravel()[:, None], b.ravel()[:, None]; out = X * np.cos(a) + Y * np.sin(a)
    N = out * np.cos(b) + ax * np.sin(b); V = c + out * .055 + N * .0068; at = lambda i, k: i % n * m + k % m
    F = np.array([t for i in range(n) for k in range(m) for t in ((at(i, k), at(i + 1, k), at(i, k + 1)), (at(i, k + 1), at(i + 1, k), at(i + 1, k + 1)))])
    if (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F].sum(1)).sum() < 0: F = F[:, ::-1]
    w = np.zeros((len(V), NB)); w[:, 13 if s > 0 else 17] = 1; return V, F, N, w

# ---------------------------------------------------------------- his motorcycle: an old-school cruiser of no particular make
RIM, FRONTHUB, REARHUB = .255, np.array((0, -.609, .74)), np.array((0, -.609, -.60))  # rottie.c rolls and lifts it, and knows these numbers
def torus(c, R, r, flat=1.):  # around the axle
    c = np.array(c); return lambda p: np.hypot(np.hypot(p[:, 1] - c[1], p[:, 2] - c[2]) - R, (p[:, 0] - c[0]) * flat) - r
def wheel():
    P = [(0, "rubber", torus((0, 0, 0), RIM - .046, .046, .85), .004), (0, "chrome", torus((0, 0, 0), RIM - .094, .013, .45), .004), (0, "chrome", cap((-.055, 0, 0), (.055, 0, 0), .026), .004)]
    for i in range(12): a, s = i * np.pi / 6, .035 * (-1) ** i; P.append((0, "chrome", cap((s, .02 * np.cos(a), .02 * np.sin(a)), (0, (RIM - .094) * np.cos(a), (RIM - .094) * np.sin(a)), .0075), .003))
    return P
def motorcycle():
    rim = lambda hub, a, R: hub + R * np.array((0, np.sin(np.radians(a)), np.cos(np.radians(a))))
    P = [(0, "paint", ell((0, -.335, .20), (.112, .080, .215), (9, 0, 0)), .02), (0, "paint", ell((0, -.375, .02), (.075, .055, .13), (4, 0, 0)), .03), (0, "chrome", ell((0, -.262, .20), (.030, .012, .030)), .004),
         (0, "leather", ell((0, -.452, -.17), (.118, .042, .165), (-4, 0, 0)), .02), (0, "leather", ell((0, -.405, -.335), (.095, .050, .045), (20, 0, 0)), .03), (0, "leather", ell((0, -.372, -.46), (.080, .030, .120)), .01),
         (0, "engine", ell((0, -.655, .05), (.090, .095, .165)), .02), (0, "chrome", ell((.075, -.650, .06), (.035, .065, .085)), .008), (0, "chrome", ell((-.075, -.650, -.02), (.030, .060, .105)), .008),
         (0, "fins", cap((0, -.61, .08), (0, -.445, .165), .066, .062), .008), (0, "fins", cap((0, -.61, .02), (0, -.445, -.065), .066, .062), .008), (0, "chrome", ell((0, -.425, .172), (.062, .026, .058), (27, 0, 0)), .006), (0, "chrome", ell((0, -.425, -.072), (.062, .026, .058), (-27, 0, 0)), .006),
         (0, "chrome", ell((.085, -.52, .045), (.030, .050, .050)), .006),
         (0, "frame", cap((0, -.235, .40), (0, -.70, .27), .020), .012), (0, "frame", cap((0, -.70, .27), (0, -.72, -.15), .020), .012), (0, "frame", cap((0, -.255, .37), (0, -.46, -.12), .020), .012), (0, "frame", cap((0, -.46, -.12), (0, -.70, -.18), .020), .012),
         (0, "frame", cap((0, -.215, .435), (0, -.265, .405), .036), .010), (0, "chrome", ell((0, -.245, .555), (.068, .068, .062)), .010), (0, "lamp", ell((0, -.245, .590), (.058, .058, .038)), .002), (0, "tail", ell((0, -.395, -.800), (.040, .024, .020)), .004), (0, "chrome", cap((0, -.215, .435), (0, -.140, .400), .017), .010)]
    for a in range(48, 128, 4): P.append((0, "paint", cap(rim(FRONTHUB, a, RIM + .030), rim(FRONTHUB, a + 4, RIM + .030), .030), .004))
    for a in range(38, 168, 4): P.append((0, "paint", cap(rim(REARHUB, a, RIM + .034), rim(REARHUB, a + 4, RIM + .034), .038), .004))
    for s in (1, -1):
        m = lambda x, y, z: (x * s, y, z)
        P += [(0, "chrome", cap(m(.076, -.200, .440), m(.076, -.609, .74), .0195), .006), (0, "frame", cap(m(.050, -.67, -.16), m(.084, -.609, -.60), .017), .010), (0, "frame", cap(m(.055, -.45, -.13), m(.082, -.40, -.58), .014), .010), (0, "chrome", cap(m(.086, -.42, -.42), m(.086, -.60, -.57), .018), .006),
              (0, "chrome", cap((0, -.140, .400), m(.12, -.020, .36), .0135), .008), (0, "chrome", cap(m(.12, -.020, .36), m(.23, .035, .27), .0135), .010), (0, "rubber", cap(m(.23, .035, .27), m(.335, .030, .205), .0185), .004), (0, "chrome", cap(m(.18, .02, .31), m(.215, .115, .30), .007), .003), (0, "chrome", ell(m(.225, .135, .295), (.040, .026, .012)), .004),
              (0, "frame", cap(m(.04, -.735, .20), m(.21, -.785, .22), .012), .006), (0, "rubber", ell(m(.180, -.792, .235), (.052, .011, .110)), .004), (0, "bag", ell(m(.150, -.505, -.560), (.050, .105, .140)), .012), (0, "strap", ell(m(.198, -.505, -.560), (.010, .070, .016)), .003)]
    P += [(0, "chrome", cap((-.060, -.50, .19), (-.135, -.700, .16), .021), .008), (0, "chrome", cap((-.135, -.700, .16), (-.140, -.735, -.10), .022), .008), (0, "chrome", cap((-.140, -.735, -.10), (-.142, -.725, -.80), .031, .036), .008), (0, "engine", ell((-.142, -.7245, -.832), (.024, .024, .012)), .002)]
    return P

# ---------------------------------------------------------------- motion
def hand(*k):  # hand(amount, place, amount, place, ...): each pulls the hand further from hanging
    h = HANG.copy()
    for a, p in zip(k[::2], k[1::2]): h = h + a * (np.asarray(p, float) - h)
    return h
OUT, SIDE = (1, -.4, -.2), (.7, -.7, -.3)
def pose(**o): o.setdefault("jaw", .42); o.setdefault("curlL", 22); o.setdefault("curlR", 22); return o  # smiling is the default
def idle(t):
    s = wave(t, .25); return pose(root=(.010 * s, -.014 + .004 * wave(t, .5), 0), rot=(0, 0, -1.2 * s), chest=(1.2 * wave(t, .5), 0, 1.2 * s), head=(1.5 * wave(t, .5, .2), 0, 1.5 * s), handL=HANG + (0, 0, .012 * s), handR=HANG + (0, 0, -.012 * s))
STRIDE, STANCE, PACE, HIPS, BOB = .265, .62, 1.06, -.018, .016  # half a step, the part of the cycle a foot is down, seconds for two steps, how high the hips are and how much they rise and fall
def tread(p):  # one foot: lands on the heel, rolls flat, pushes off with the toes, swings through. Offset and angles of foot and toes
    p %= 1; k = max(0, (p - STANCE) / (1 - STANCE)); a = keys(p, 0, -20, .11, 0, .34, 0, STANCE, 36, .80, 14, .93, -20, 1, -20); r = np.radians(a)
    y, z = (-.075, .10) if a > 0 else (-.075, -.05)  # turns about the ball of the foot or the heel, which stays where it is
    dy, dz = y - (y * np.cos(r) - z * np.sin(r)), z - (y * np.sin(r) + z * np.cos(r))
    return (0, dy + .035 * np.sin(np.pi * k), dz + (STRIDE * (1 - 2 * p / STANCE) if k == 0 else STRIDE * (2 * ease(k) - 1))), a, -max(a, 0) * (1 - ease(k * 3))
def walk(p):  # hips and shoulders turn against each other, the weight goes over the standing leg
    (fl, al, tl), (fr, ar, tr) = tread(p), tread(p + .5); c, s, b = wave(p, 1, .20), wave(p, 1, -.06), -wave(p, 2, .13)
    arm = lambda c: HANG + (-.03, .015 + .035 * max(0, c) + .015 * c * c, .03 + .16 * c)
    return pose(root=(.020 * s, HIPS + BOB * b, 0), rot=(2, -7 * c, 2.5 * s), spine=(1, 3 * c, -1.5 * s), chest=(-1, 11 * c, -2.5 * s), head=(-1 - 1.2 * b, -6 * c, 1 * s), footL=fl, fpL=al, toeL=tl, footR=fr, fpR=ar, toeR=tr, handL=arm(-c), handR=arm(c), curlL=28, curlR=28, gut=(3 * b, 0, 0))
JOG, AIR, BEAT, LOW, HOP = .277, .30, .535, -.080, .034  # the same for running: a foot is down for less than half the time, so he flies between steps
def bound(p):  # one foot: lands flat, pushes off, the heel kicks up behind, the knee drives through
    p %= 1; k = max(0, (p - AIR) / (1 - AIR)); a = keys(p, 0, -6, .06, 0, .15, 0, AIR, 44, AIR + .22, 78, AIR + .42, 34, .90, -8, 1, -6); r = np.radians(a) * (1 - ease(k * 2.5) if a > 0 else 1)
    y, z = (-.075, .10) if a > 0 else (-.075, -.05); dy, dz = y - (y * np.cos(r) - z * np.sin(r)), z - (y * np.sin(r) + z * np.cos(r))
    return (0, dy + keys(k, 0, 0, .36, .27, .68, .13, 1, 0), dz + (JOG * (1 - 2 * p / AIR) if k == 0 else JOG * (2 * ease(k) - 1))), a, -max(a, 0) * (1 - ease(k * 4))
def run(p):  # leans in, elbows bent, arms against the legs, both feet off the ground between steps
    (fl, al, tl), (fr, ar, tr) = bound(p), bound(p + .5); c, s, b = wave(p, 1, .28), wave(p, 1, .10), -np.cos(4 * np.pi * (p - .15))
    arm = lambda c: np.array((.27, -.01, -.13)) + (.5 + .5 * c) * np.array((-.09, .17, .42))
    return pose(root=(.010 * s, LOW + HOP * b, 0), rot=(9, -9 * c, 2 * s), spine=(2, 4 * c, -s), chest=(1, 15 * c, -s), head=(-9 - 1.5 * b, -10 * c, 0), footL=fl, fpL=al, toeL=tl, footR=fr, fpR=ar, toeR=tr, handL=arm(-c), handR=arm(c), elbowL=(.45, -.45, -1), elbowR=(.45, -.45, -1), curlL=80, curlR=80, gut=(5 * b, 0, 0), jaw=.45)
def seat(k): return dict(root=(0, -.565 * k, -.10 * k), rot=(-8 * k, 0, 0), footL=(.05 * k, .015 * k, .36 * k), footR=(.05 * k, .015 * k, .36 * k), fpL=-22 * k, fpR=-22 * k)
def sit(t):
    a = wave(t, .5); return pose(**seat(1), chest=(8, 0, 0), head=(2, 0, 3 * a), handL=(.20, -.05, .32), handR=(.20, -.05, .32), toeL=9 * a, toeR=-9 * a)
def sleep(t):  # nods off on his feet, almost topples, catches himself
    d = keys(t, 0, 0, 3.6, 1, 3.8, .55, 4.1, .25, 5, 0); s = wave(t, .2); return pose(root=(.02 * s, -.03 - .02 * d, 0), rot=(5 * d, 0, 4 * s + 7 * d), spine=(5 * d, 0, 0), chest=(5 + 5 * d, 0, 2 * s), head=(16 + 20 * d, 0, 12 * d + 3), eye=1, jaw=.12 + .22 * d, hat=(0, -.012 * d, .012 * d), hatr=(5 * d, 0, 0))
def held(t):  # breaststroke, very serious about it
    p = t / 1.6; a = np.array([keys(p % 1, 0, (.14, .34, .32), .35, (.44, .24, .12), .6, (.30, .02, .20), .75, (.12, .12, .30), 1, (.14, .34, .32))]).ravel(); k = keys(p % 1, 0, 0, .3, 0, .6, 1, .8, 0, 1, 0)
    return pose(root=(0, .06 + .03 * wave(p, 1), 0), rot=(52, 0, 4 * wave(p, 1, .2)), air=1, chest=(-8, 0, 0), head=(-34 + 8 * k, 0, 0), handL=a, handR=a, elbowL=(1, -.2, -.3), elbowR=(1, -.2, -.3), footL=(.03 + .12 * k, .17 * k, -.02 * k), footR=(.03 + .12 * k, .17 * k, -.02 * k), fpL=45, fpR=45, brow=.012, jaw=.25 + .6 * k, curlL=5, curlR=5, gut=(-8, 0, 0))
def fall(t):
    a, b = 2 * np.pi * 2 * t, 2 * np.pi * 2 * t + np.pi; return pose(rot=(14, 0, 5 * wave(t, 2)), air=1, head=(-14, 0, 0), jaw=1.25, brow=.03, handL=(.42 + .04 * np.cos(a), .24 + .22 * np.sin(a), .04 + .20 * np.cos(a)), handR=(.42 + .04 * np.cos(b), .24 + .22 * np.sin(b), .04 + .20 * np.cos(b)), elbowL=OUT, elbowR=OUT, footL=(.03, .07, .13 * np.sin(a)), footR=(.03, .07, -.13 * np.sin(a)), fpL=25, fpR=25, hat=(0, .035, 0), gut=(-22, 0, 0), curlL=0, curlR=0)
def land(t):  # superhero landing, then up again as if it was nothing
    k = keys(t, 0, 1, .75, 1, 1.55, 0); up = keys(t, .3, 0, .6, 1, .9, 1, 1.5, 0); n = during(t, 1.5, 2.3, .25)
    return pose(root=(0, -.40 * k - .014 * (1 - k), -.02 * k), rot=(24 * k, 0, 0), spine=(18 * k, 0, 0), chest=(10 * k - 3 * n, -16 * k, 0), head=(18 * k - 58 * up * k - 4 * n, 0, 0), footL=(.05 * k, 0, .17 * k), footR=(.06 * k, .085 * k, -.26 * k), fpR=62 * k ** 2, fpL=0, handL=hand(k, (.26, -.19, .27)), handR=hand(k, (.40, .16, -.24)), curlL=22 + 60 * k, curlR=22 + 60 * k, elbowL=(1, -.1, 0), elbowR=(1, .2, -.4),
        jaw=.05 * k + .42 * (1 - k) + .12 * n, brow=-.008 * k + .008 * n, hat=(0, .03 * during(t, 0, .22, .08), 0), gut=(14 * wave(t, 4) * during(t, 0, .6, .1), 0, 0))
def pet(t):  # fixes the hair, then thumbs up
    h = during(t, .1, 1.7, .3); u = during(t, 1.55, 3, .28); sw = keys(t, .4, 0, .85, 1, .95, 0, 1.4, 1)
    return pose(root=(0, -.014, 0), rot=(0, 0, 2 * h), chest=(0, -8 * u, 0), head=(5 * h - 2 * u, 14 * h, 9 * h - 7 * u), handR=hand(h, (.13, .62 + .03 * np.sin(np.pi * sw), .20 - .20 * sw)), elbowR=(1, .1, .1), handL=hand(u, (.22, .20, .35)), elbowL=(.8, -1, 0), curlL=22 + 65 * u, wristL=(0, 0, 70 * u), gut=(-10 * h * np.sin(np.pi * sw), 0, 6 * h * sw), jaw=.42 + .3 * u, eye=.55 * h * (t < 1.6), brow=.010 * u)
def wake(t):
    j = keys(t, 0, 0, .12, 1, .5, .3, .9, 0); s = wave(t, 4) * during(t, .9, 1.7, .15); r = during(t, 1.7, 2.7, .25)
    return pose(root=(0, .06 * np.sin(np.pi * min(t / .3, 1)) - .014, 0), head=(-10 * j, 22 * s, 0), jaw=.42 + .8 * j, brow=.03 * j, eye=.6 * during(t, .9, 1.7, .1), handL=hand(j, (.44, .20, .16), r, (.27, .42, .20)), handR=hand(j, (.44, .20, .16), r, (.27, .42, .20)), elbowL=OUT, elbowR=OUT, hat=(0, .03 * j + .022 * r, 0), gut=(-14 * j, 0, 10 * s))

def swipe(t):  # sorting windows only he can see
    k = during(t, .1, 5.4, .3); a = keys(t, .7, 0, 1.0, 1, 1.5, 1, 1.8, 0, 2.3, 0, 2.6, 1, 3.0, 1, 3.3, .5); z = during(t, 3.3, 5.3, .25); o = keys(t, 3.6, 0, 4.4, 1); tap = during(t, 4.75, 5.05, .1)
    return pose(root=(0, -.014, 0), chest=(0, 14 * (a - .5) * k * (1 - z), 0), head=(-4 * k, 26 * (a - .5) * k * (1 - z), 0), handR=hand(k, (.02 + .36 * (1 - a), .27, .36), z, (.07 + .23 * o, .22 + .10 * o, .37 + .04 * tap)), handL=hand(.8 * k, (.24, .02, .28), z, (.07 + .23 * o, .22 - .10 * o, .37)), elbowL=SIDE, elbowR=SIDE, wristL=(-50 * z, 0, 0), wristR=(-50 * k, 0, 0), curlL=10, curlR=10, brow=.014 * k, jaw=.42 + .35 * z * o)
def dodge(t):  # bullet time
    b = keys(t, .5, 0, .85, 1, 2.5, 1, 3.0, 0); d = during(t, 3.2, 3.9, .15); e = during(t, 4.2, 5.4, .25); a = 2 * np.pi * 1.1 * t
    return pose(root=(0, -.17 * b - .22 * d - .014, .16 * b), rot=(-34 * b + 12 * d, 0, 0), spine=(-16 * b + 14 * d, 0, 0), chest=(-10 * b, 16 * b * wave(t, .8), 0), head=(22 * b + 8 * d, 30 * during(t, .1, .5, .1) - 18 * e, -8 * e), footL=(.10 * b + .05 * d, 0, .04 * b), footR=(.10 * b + .05 * d, 0, .04 * b), handL=hand(b, (.40 + .05 * np.cos(a), .20 + .15 * np.sin(a), .02), d, (.12, .50, .20)), handR=hand(b, (.40 + .05 * np.cos(a), .20 - .15 * np.sin(a), .02), d, (.12, .50, .20), e, (.10, .50, .24 + .02 * wave(t, 2))), elbowL=OUT, elbowR=OUT, jaw=.42 + .6 * b, brow=.022 * b, gut=(-26 * b, 0, 0), curlL=5, curlR=5, eye=.8 * d)
def typing(t):  # deploys on a Friday
    k = during(t, .1, 4.3, .3); f = keys(t, .4, .5, 3.6, 1); a, b = wave(t, 5) * f, wave(t, 5.7, .3) * f; hit = keys(t, 3.7, 0, 3.95, 1, 4.1, -.4, 4.3, 0); y = during(t, 4.35, 5.6, .2)
    return pose(root=(0, -.02 * k + .025 * y * abs(wave(t, 1.6)), 0), spine=(7 * k, 0, 0), head=(6 * k + 3 * a * k - 10 * y, 9 * k * wave(t, .8), 0), handL=hand(k, (.11, .02 + .028 * a, .33), y, (.41, .56, .06)), handR=hand(k, (.11, .02 + .028 * b + .22 * hit, .33), y, (.41, .56, .06)), elbowL=SIDE, elbowR=SIDE, wristL=(-28 * k, 0, 0), wristR=(-28 * k, 0, 0), curlL=30 + 25 * a + 40 * y, curlR=30 + 25 * b + 40 * y, eye=.35 * k * (1 - y), brow=-.008 * k + .018 * y, jaw=.1 * k + .42 * (1 - k) + .6 * y, gut=(5 * a, 0, 0))
def dance(t):  # shoulders first, arms up, one spin
    k = during(t, 0, 5.7, .3); a, b = wave(t, 1), wave(t, 2); n = abs(wave(t, 1)); up = .5 + .5 * np.tanh(5 * wave(t, .25, .02))
    lo = (.24, .04, .26); hi = (.41, .53 + .05 * b, .06)
    return pose(root=(.05 * k * a, -.05 * k + .055 * k * n, 0), rot=(0, 12 * k * a, -4 * k * a), chest=(-3 * k, -14 * k * a, 9 * k * b), head=(5 * k * b, 0, -9 * k * a), handL=hand(k, np.array(lo) + up * (np.array(hi) - lo) + (0, .05 * b, 0)), handR=hand(k, np.array(lo) + up * (np.array(hi) - lo) - (0, .05 * b, 0)), elbowL=OUT, elbowR=OUT, wristL=(0, 0, 45 * k * a), wristR=(0, 0, 45 * k * a), yaw=keys(t, 3.0, 0, 3.9, 360), footL=(.02 * k, .13 * k * max(0, a), .04 * k * max(0, a)), footR=(.02 * k, .13 * k * max(0, -a), .04 * k * max(0, -a)), fpL=16 * k * max(0, a), fpR=16 * k * max(0, -a), jaw=.42 + .35 * k * n, brow=.012 * k * n, gut=(9 * k * b, 0, 8 * k * a), eye=.35 * k)
def guitar(t):
    k = during(t, 0, 5.4, .3); st, bang = wave(t, 4), wave(t, 2); m = during(t, 2.4, 3.5, .15); th = -4 * np.pi * (t - 2.4) / 1.1; kn = during(t, 3.6, 5.2, .25); r = np.array((.06 + .03 * st, -.03 + .07 * st, .27)); r = r + m * (np.array((.32 + .08 * np.cos(th), .20 + .32 * np.sin(th), .16)) - r)
    return pose(root=(0, -.05 * k - .29 * kn, .06 * kn), rot=(-20 * kn, 0, 0), chest=(-4 * k, -14 * k, 5 * k), spine=(-5 * k, 0, 0), head=(17 * k * bang * (1 - kn) - 20 * kn, 0, 5 * st * kn), handL=hand(k, (.38, .20 + .03 * wave(t, 1.5), .24)), handR=hand(k, r), elbowL=(.6, -1, 0), elbowR=(1, -.2, -.2), curlL=22 + 45 * k, footL=(.08 * k, 0, .07 * k + .06 * kn), footR=(.08 * k, .06 * kn, -.06 * k - .20 * kn), fpR=55 * kn, jaw=(.6 + .5 * kn) * k + .42 * (1 - k), eye=.8 * k, brow=-.006 * k + .016 * kn, gut=(16 * k * bang, 0, 0))
def glitch(t):  # the glasses freeze; percussive maintenance
    g = during(t, .4, 2.9, .1); f = np.sign(wave(t, 7)) * g; p1 = during(t, 1.5, 1.8, .1) + during(t, 2.0, 2.3, .1) + during(t, 2.55, 2.85, .08); r = during(t, 1.1, 3.1, .3); ok = during(t, 3.2, 4.6, .25)
    return pose(root=(0, -.014, 0), head=(4 * g + 3 * f, 12 * f * (t < 1.1), 9 * r - 13 * p1 * r - 5 * ok), handR=hand(r, (.29 - .075 * p1, .43, .12), .0, HANG), elbowR=(1, -.2, 0), handL=hand(ok, (.22, .20, .35)), elbowL=(.8, -1, 0), curlL=22 + 65 * ok, wristL=(0, 0, 70 * ok), curlR=8, hat=(.006 * f, .006 * f + .010 * p1, 0), hatr=(0, 0, 3.5 * f), eye=.5 * r + .4 * p1, jaw=.42 - .32 * g + .3 * ok, brow=-.006 * g + .012 * ok, gut=(-6 * p1, 0, 0))
def tangle(t):  # versus the cable
    k = during(t, .3, 3.9, .25); a, b = wave(t, 1.7), wave(t, 2.3, .2); pop = during(t, 3.75, 4.3, .12); e = during(t, 4.3, 5.4, .2)
    return pose(root=(.03 * k * a, -.03 * k + .10 * pop, 0), rot=(0, 26 * k * a, 7 * k * b), chest=(7 * k * b, -20 * k * a, 0), head=(12 * k, 16 * k * b, -11 * k * a), handL=hand(k, (.13 + .05 * a, .04 + .06 * b, .23), pop, (.43, .26, .14), .0, HANG), handR=hand(k, (.13 - .05 * b, .10 + .06 * a, .22), pop, (.43, .26, .14), e, (.13, .60, -.02)), elbowL=OUT, elbowR=OUT, footL=(0, .09 * k * max(0, b), 0), footR=(0, .09 * k * max(0, -b), 0), jaw=.42 + .5 * k * abs(a) + .5 * pop, brow=.014 * k + .02 * pop, eye=.45 * k * (a > 0) + .3 * e, gut=(8 * b * k, 0, 8 * a * k), curlL=45, curlR=45)
def coffee(t):  # worth waiting for
    k = during(t, .1, 4.5, .35); s = during(t, 1.2, 2.2, .3) + during(t, 3.0, 3.9, .3); ah = during(t, 2.25, 2.95, .2) + during(t, 3.95, 4.7, .2)
    return pose(root=(0, -.014, 0), rot=(0, 0, 1.5 * k), chest=(-2 * s, 0, 0), head=(-9 * s - 5 * ah, 4 * k, 6 * ah), handR=hand(k, (.17, .13, .29), s, (.10, .335, .265)), elbowR=(1, -.6, 0), curlR=22 + 35 * k, handL=hand(.8 * k, (.19, -.10, .12)), eye=1.0 * s + .75 * ah, brow=.014 * s + .010 * ah, jaw=.42 - .30 * s + .25 * ah)
def cross(t):  # fists crossed on his chest, chin up
    k = during(t, .05, 3.7, .28); n = during(t, 1.6, 2.1, .18); s = wave(t, .5) * k
    return pose(root=(0, -.014, 0), rot=(-2 * k, 0, 0), chest=(-4 * k, 0, 0), head=(-5 * k + 12 * n, 0, 3 * s), handL=hand(k, (-.085, .150, .235)), handR=hand(k, (-.085, .125, .275)), elbowL=(1, -.75, .1), elbowR=(1, -.75, .1), curlL=22 + 125 * k, curlR=22 + 125 * k, footL=(.035 * k, 0, 0), footR=(.035 * k, 0, 0), jaw=.42 + .12 * k, brow=.010 * n, gut=(4 * s, 0, 0))
def grip(o, world, side):  # the hand target that puts a hand there, whatever the body does
    D, P = np.eye(3), J[0] + np.array(o["root"])
    for b, k in enumerate(("rot", "spine", "chest")): P = P + D @ (J[b] - J[b - 1]) if b else P; D = D @ B.eul(*o.get(k, (0, 0, 0)))
    t = D.T @ (np.array(world, float) * (side, 1, 1) - P) + J[2]; return t * (side, 1, 1)
def ride(t):  # hops on, wheelie, off along the screen and back, hops off. For this clip belly = how much of the motorcycle is there, yaw = how far its front is up
    on = keys(t, .12, 0, .75, 1, 7.15, 1, 7.75, 0); up = np.sin(np.pi * keys(t, .12, 0, .80, 1)) + np.sin(np.pi * keys(t, 7.1, 0, 7.8, 1)); there = keys(t, .28, 0, .55, 1, 7.35, 1, 7.60, 0)
    go = during(t, 1.1, 6.9, .5); buzz = .004 * wave(t, 7) * during(t, .8, 7.0, .2); lift = 17 * keys(t, 1.25, 0, 1.60, 1, 2.1, .9, 2.6, 0) - 3.0 * keys(t, 6.3, 0, 6.6, 1, 6.95, 0); wind = wave(t, 3.1) * go; cheer = during(t, 3.6, 5.0, .3)
    q = np.radians(-lift); turn = lambda p: REARHUB + np.array(((1, 0, 0), (0, np.cos(q), -np.sin(q)), (0, np.sin(q), np.cos(q)))) @ (np.array(p, float) - REARHUB)  # all of him tips with it
    root = turn(J[0] + (0, -.150 + buzz, -.165)) - J[0]; root = root * on + np.array((0, .30 * up - .014 * (1 - on), 0)); air = min(1, max(0, 1.6 * up))
    o = dict(root=tuple(root), rot=((-7 - lift) * on, 0, 0), spine=(5 * on, 0, 0), chest=(5 * on + 3 * go, 0, 1.5 * wind), head=((-1 + .6 * lift) * on + 1.2 * wind, 12 * cheer * wave(t, .6), 0))
    foot = turn((.180, -.703, .165)) - J[21]; foot = foot * on + np.array((.05, .02, 0)) * up; hl, hr = grip(o, turn((.285, .055, .235)), 1), grip(o, turn((.285, .055, .235)), -1)
    return pose(**o, air=air * (1 - on * (1 - up)), footL=foot, footR=foot, fpL=-14 * on - lift * on, fpR=-14 * on - lift * on, handL=hand(on, hl, cheer, (.40, .52 + .03 * wave(t, 2), .06)), handR=hand(on, hr), elbowL=(1, -.5, -.3), elbowR=(1, -.5, -.3), curlL=22 + 55 * on, curlR=22 + 55 * on, wristL=(-25 * on * (1 - cheer), 0, 0), wristR=(-25 * on, 0, 0), jaw=.42 + .35 * max(lift / 17, cheer), brow=.012 * lift / 17, belly=there, yaw=lift, gut=(9 * wind - 12 * go, 0, 0))
def show(t):  # boss fight nobody else can see
    g = during(t, .1, 5.0, .25); j1 = during(t, .8, 1.1, .1); j2 = during(t, 1.25, 1.55, .1); u = during(t, 2.0, 2.5, .13); dk = during(t, 2.7, 3.3, .15); ch = during(t, 3.4, 4.6, .3); bl = during(t, 4.55, 5.6, .12); v = during(t, 6.0, 8.6, .3); b = wave(t, 2.5) * g * (1 - ch); tr = wave(t, 11) * ch; hop = abs(wave(t, .8)) * v
    gl, gr = (.12, .30, .24), (.13, .24, .20); fist = 60 * g * (1 - ch)
    return pose(root=(.006 * tr, -.06 * g - .24 * dk - .06 * ch - .05 * bl + .012 * b + .20 * u + .10 * hop, .05 * bl - .03 * ch), rot=(4 * g + 8 * bl, 14 * j1 - 16 * j2 + 24 * ch + 14 * bl, 0), chest=(4 * g - 14 * u, 22 * j1 - 24 * j2 + 18 * ch + 6 * bl, 0), head=(-4 * g + 10 * dk - 8 * v, -18 * j1 + 20 * j2 - 34 * ch - 14 * bl, 6 * v * wave(t, .8)),
        handL=hand(g, gl, j2, (.06, .24, .45), ch, (.10, .02, .22), bl, (.09, .22, .44), v, (.41, .56, .04)), handR=hand(g, gr, j1, (.06, .24, .45), u, (.10, .62, .16), ch, (.13, .07, .10), bl, (.09, .16, .44), v, (.41, .56 - .5 * during(t, 7.2, 8.6, .3), .04 + .06 * during(t, 7.2, 8.6, .3))), elbowL=SIDE, elbowR=SIDE, wristL=(-70 * bl, 0, 0), wristR=(-70 * bl, 0, 0), curlL=22 + fist - 20 * bl + 50 * v, curlR=22 + fist - 20 * bl + 50 * v,
        air=u, footL=(.04 * g + .03 * bl, 0, .13 * g * (1 - u) + .04 * bl), footR=(.04 * g + .03 * bl, 0, -.12 * g * (1 - u) - .04 * bl), fpR=16 * g, fpL=20 * u, jaw=.10 * g + .42 * (1 - g) + .9 * (j1 + j2 + u) * .7 + .95 * bl + .4 * v, brow=-.010 * g * (1 - bl) + .015 * v, eye=.30 * ch, gut=(12 * b - 24 * bl + 12 * wave(t, 1.6) * v, 0, 0), hat=(0, .012 * u, 0))

CROWN, LENS, FRONT, HANDR, FEET = (5, tuple(shrink((0, .90, .02)))), (GLASSES, tuple(shrink((.13, .655, .235)))), lambda x, y, z=.52: (2, (x, y, z)), (17, (-.555, -.21, .06)), (0, (0, -.84, .05))
GAGS = dict(
    idle=(idle, 4, 1, 26, 0, 0, []), sit=(sit, 4, 1, 34, 0, 0, []), sleep=(sleep, 5, 1, 34, 0, 0, cues(ZED, CROWN, .6, 1.5, 2.4, 3.3)), held=(held, 1.6, 1, 58, 0, 0, cues(DROP, CROWN, .5, .6)), fall=(fall, 1, 1, 34, 0, 0, []),
    land=(land, 2.4, 0, 44, 0, 0, cues(DUST, (0, (0, -.42, .05)), *every(.02, .16, .02)) + cues(GLINT, LENS, .7)),
    pet=(pet, 3.2, 0, 18, 0, 0, cues(GLINT, LENS, 1.9) + cues(HEART, CROWN, 2.0, 2.4)), wake=(wake, 3, 0, 24, 0, 0, cues(DROP, CROWN, .1, .15, .2)),
    show=(show, 9, 0, 44, .3, 0, cues(HOLO, FRONT(.42, .50, .30), .2) + cues(POW, FRONT(0, .26, .66), .95, 1.4) + cues(POW, FRONT(-.05, .72, .40), 2.2) + cues(GLINT, (17, (-.55, -.24, .03)), 3.6, 3.9, 4.2) + cues(POW, FRONT(0, .20, .62), 4.7, 4.85, 5.0, 5.15) + cues(DUST, FEET, 4.6, 4.65, 4.7) + cues(STAR, CROWN, *every(6.1, 7.6, .25)) + cues(NOTE, CROWN, 6.4, 6.9, 7.4) + cues(GLINT, LENS, 7.9)),
    swipe=(swipe, 5.8, 0, 28, 1.2, 1.2, cues(HOLO, FRONT(-.34, .30, .42), .5, 2.1) + cues(HOLO, FRONT(.34, .34, .42), 1.0, 2.6) + cues(HOLO, FRONT(0, .22, .52), 3.5) + cues(HOLO, FRONT(-.40, .10, .40), 4.0) + cues(HOLO, FRONT(.40, .12, .40), 4.1) + cues(GLINT, LENS, 5.0)),
    dodge=(dodge, 5.8, 0, 66, 1, 1, cues(POW, (0, (0, .36, .55)), .55) + cues(GLINT, (0, (0, .62, .1)), 1.0) + cues(GLINT, (0, (0, .75, -.05)), 1.5) + cues(GLINT, (0, (0, .60, .2)), 2.0) + cues(DROP, CROWN, 4.4, 4.7)),
    type=(typing, 6, 0, 28, 1.2, 1.2, cues(HOLO, FRONT(0, .06, .46), .4, 1.8) + cues(HOLO, FRONT(.40, .30, .36), 1.0, 2.4) + cues(HOLO, FRONT(-.40, .30, .36), 1.5) + cues(HOLO, FRONT(0, .06, .46), 3.0) + cues(POW, FRONT(0, .06, .5), 4.1) + cues(STAR, CROWN, 4.4, 4.6, 4.8)),
    dance=(dance, 6, 0, 14, 1, 1, cues(NOTE, CROWN, *every(.3, 5.4, .45))), guitar=(guitar, 5.8, 0, 26, 1, 1, cues(NOTE, FRONT(.1, .05, .3), *every(.3, 5.2, .3))),
    glitch=(glitch, 5, 0, 18, 1.2, .8, cues(HOLO, FRONT(-.30, .62, .30), .4) + cues(HOLO, FRONT(.36, .42, .30), .7) + cues(POW, (GLASSES, tuple(shrink((-.23, .64, .08)))), 1.62, 2.12, 2.65) + cues(GLINT, LENS, 3.3)),
    tangle=(tangle, 5.8, 0, 18, 1.1, .6, cues(CABLE, (2, (0, .03, .16)), .65) + cues(DROP, CROWN, 1.5, 2.2, 2.9, 3.4) + cues(DUST, CROWN, 3.8, 3.83)),
    cross=(cross, 4, 0, 20, 1.1, 1.1, cues(GLINT, LENS, 1.2, 2.3)),
    ride=(ride, 8, 0, 78, .25, 0, cues(DUST, FEET, .30, .34, .38, 7.40, 7.44, 7.48) + cues(DUST, (0, (0, -.80, -.80)), *every(1.2, 2.2, .07)) + cues(DUST, (0, (0, -.80, -.80)), 6.4, 6.5, 6.6) + cues(GLINT, LENS, 4.2)),
    coffee=(coffee, 5, 0, 24, 1.3, .8, cues(COFFEE, HANDR, .35) + cues(HEART, CROWN, 2.4, 4.1)))

# ---------------------------------------------------------------- bake
PERSON = dict(traits=dict(B.OGRE["traits"], walk_speed=2 * STRIDE / (STANCE * PACE), run_speed=2 * JOG / (AIR * BEAT), head_height=1.45, head_radius=.31, click_radius=.85, breath_y=.12, breath_z=.13, eye1_x=shrink(EYE)[0], eye1_y=shrink(EYE)[1], eye2_x=-shrink(EYE)[0], eye2_y=shrink(EYE)[1], eye_rx=.035 * HEAD, eye_ry=.027 * HEAD, eye_z=shrink((0, 0, .165))[2], nose_z=9, nose_y=9, lid_r=.36, lid_g=.185, lid_b=.115, strand=.10, sheen=.5),
              wander=dict(walk=.34, run=.04, idle=.16, sit=.08, sleep=.05, cute=.33), tricks=dict(cute=1), postures={})
COLOUR = dict(skin=(213, 158, 124), jacket=(36, 37, 45), collar=(36, 37, 45), cargo=(98, 93, 77), shoe=(34, 40, 60), hair=(30, 24, 24), beard=(36, 28, 27), paint=(146, 50, 34), chrome=(196, 199, 206), rubber=(34, 34, 37), leather=(58, 38, 28), engine=(52, 53, 58), fins=(120, 122, 128), frame=(30, 31, 35), lamp=(250, 240, 205), tail=(200, 30, 26), bag=(74, 48, 33), strap=(40, 27, 20), teeth=(244, 240, 230), eye=(196, 192, 186), silver=(176, 180, 188), black=(26, 27, 31))
def cycles(nf=32):
    def cycle(fn, dur, speed): q, r, _ = zip(*(B.ogre_pose(fn(i / nf)) for i in range(nf))); return dur, speed, np.array(q), np.array(r)
    return dict(walk=cycle(walk, PACE, PERSON["traits"]["walk_speed"]), run=cycle(run, BEAT, PERSON["traits"]["run_speed"]))
def main():
    body, glasses = parts(); Vs, Fs, Ns, ws, n = [], [], [], [], 0
    for ps, lo, hi, h, target in ((body, (-.68, -.90, -.30), (.68, .92, .32), .0085, 27500), (glasses, (-.26, .48, -.08), (.26, .70, .28), .0045, 7000)):
        v, t, nrm = B.surface(lambda p: sculpt(ps, p, ps is body), lo, hi, h, target); D = np.full((len(v), NB), 9.0)
        for b, _, f, _ in ps: D[:, b] = np.minimum(D[:, b], f(v))
        w = np.exp(-(D - D.min(1, keepdims=True)) / .016); w[w < .02] = 0
        if ps is body:
            near = lambda c: np.minimum.reduce([f(v) for _, k, f, _ in ps if k == c]) < .003
            soft = np.where(abs(v[:, 0]) < .084, .5, 10.); m = mouth(v); j = ease((m + soft) / (2 * soft)) * ease((v[:, 2] - .0) / .09) * ease((v[:, 1] - .30) / .06); keep = D[:, BROW] > .003; move = w[:, 5] + w[:, JAW]
            w[:, JAW] = np.where(keep, move * j, 0); w[:, 5] = np.where(keep, move * (1 - j), w[:, 5])
            for c in ("eye", "teeth"): on = near(c) & ((c == "eye") | (m < 2)); w[on] = 0; w[on, 5] = 1
        Vs.append(v); Fs.append(t + n); Ns.append(nrm); ws.append(w / w.sum(1, keepdims=True)); n += len(v)
    starts = [0, len(Vs[0]), n]
    wires = (cable(), kada(1), kada(-1)); tag = [0.] * starts[1] + [1.] * (n - starts[1] + sum(len(v) for v, *_ in wires))
    for v, t, nrm, w in wires: Vs.append(v); Fs.append(t + n); Ns.append(nrm); ws.append(w); n += len(v)
    starts.append(n); bike, one = motorcycle(), wheel(); v, t, nrm = B.surface(lambda p: sculpt(bike, p, False), (-.36, -.84, -.88), (.36, .19, .82), .0080, 11000); vw, tw, nw = B.surface(lambda p: sculpt(one, p, False), (-.075, -.27, -.27), (.075, .27, .27), .0060, 3400)
    for v, t, nrm, mark in ((v, t, nrm, -.5), (vw + FRONTHUB, tw, nw, -.75), (vw + REARHUB, tw, nw, -1.)): w = np.zeros((len(v), NB)); w[:, 0] = 1; Vs.append(v); Fs.append(t + n); Ns.append(nrm); ws.append(w); n += len(v); tag += [mark] * len(v); starts.append(n)
    at = lambda hub: [(b, c, lambda p, f=f: f(p - hub), k) for b, c, f, k in one]
    V, F, N, w = map(np.concatenate, (Vs, Fs, Ns, ws)); S = 1536; vm, F2, uv = B.unwrap(V, F, S); first = vm[F2[:, 0]]
    col, done = np.zeros((S, S, 3), "u1"), np.zeros((S, S), bool)
    for ps, sel in ((body, first < starts[1]), (glasses, (first >= starts[1]) & (first < starts[2])), (None, (first >= starts[2]) & (first < starts[3])), (bike, (first >= starts[3]) & (first < starts[4])), (at(FRONTHUB), (first >= starts[4]) & (first < starts[5])), (at(REARHUB), first >= starts[5])):
        p, dst = B.texels(V[vm][F2[sel]], uv[F2[sel]] * S, S); x, y, z = p.T; ax = abs(x)
        if ps is None: c = np.where((ax > .4)[:, None], (196., 199, 205), (30., 31, 35))
        else:
            dist = np.stack([f(p) for _, _, f, _ in ps], 1); tone = np.array([COLOUR[c] for _, c, _, _ in ps], float); i = dist.argmin(1); kind = np.array([c for _, c, _, _ in ps])[i]; bone = np.array([b for b, *_ in ps])[i]
            k = np.exp(-(dist - dist.min(1, keepdims=True)) / .0018); c = (k @ tone) / k.sum(1, keepdims=True)
        if ps is body:
            face = (kind == "skin") & np.isin(bone, [5, JAW]); warm = np.exp(-((ax - .098) ** 2 + (y - .515) ** 2) / .0011) * (z > .05); c[face] = (c * (1 - .16 * warm[:, None]) + np.array((214, 104, 84)) * .16 * warm[:, None])[face]
            line = .484 + 3.0 * x * x + .004 * np.sin(x * 160); rag = .006 * np.sin(z * 260 + y * 190); b = ease((line - y) / .016) * ease((z - .012 + rag) / .020) * (y > .345); b = np.maximum(b, ease((ax - .138) / .010) * (y < .63) * ease((z - .012 + rag) / .016) * ease((.066 + rag - z) / .016)); b = np.where(np.isin(bone, [6, 7]) | (z > .186) & (y > .505), 0, b)[:, None]
            grain = (1 + .10 * np.sin(x * 420 + y * 160) * np.sin(y * 330))[:, None]; hairy = (np.array(COLOUR["beard"]) * grain); c = np.where((face | (kind == "beard"))[:, None], c * (1 - b) + hairy * b, c)
            h_ = kind == "hair"; c[h_] *= (1 + .38 * np.sin(x * 150 + 22 * np.sin(z * 14 + y * 9)) * (.5 + .5 * np.sin(z * 40 + x * 30)))[h_][:, None]
            m = mouth(p); inside = (ax < .085) & (abs(m) < B.JAW_REST / 2 + .8) & (z > .08) & (y > .38) & (y < .56) & (dist.min(1) < -.004); c[inside] = (92, 26, 32); c[inside & (m > 4.5) & (ax < .05)] = (150, 62, 66)
            lip = (ax < .070) & (z > .12) & (m > B.JAW_REST / 2 + .3) & (m < B.JAW_REST / 2 + 2.6) & (y > .38) & ~inside; c[lip] = (140, 78, 68)
            white = (dist[:, [q for q, d in enumerate(ps) if d[1] == "teeth"][0]] < .004) & (z > .10) & (ax < .080) & (m < 1.5) & (m > -B.JAW_REST / 2 - .8); c[white] = COLOUR["teeth"]; c[white & (abs(np.sin(x * 230)) < .07)] = (206, 198, 186)
            for s in (1, -1): e = (kind == "eye") & (x * s > 0); r = np.hypot(x - (EYE[0] - .004) * s, y - EYE[1]); c[e & (r < .0205)] = (58, 32, 20); c[e & (r < .011)] = (10, 8, 8)
            coat = kind == "jacket"; vee = coat & np.isin(bone, [2, 3]) & (z > .03) & (ax < .012 + .30 * np.maximum(y - .10, 0)); c[vee] = (22, 22, 26); c[vee & (ax < .006) & (np.abs(np.sin(y * 48)) > .96)] = (150, 150, 156)
            zipper = coat & np.isin(bone, [0, 1, 2]) & (z > .05) & (y < .10); c[zipper & (ax < .0055)] = (150, 154, 162); c[zipper & (ax >= .0055) & (ax < .012)] = (26, 27, 33)
            pocket = coat & np.isin(bone, [0, 1]) & (z > .03) & (abs(y + .06 + .5 * (ax - .10)) < .004) & (ax > .07) & (ax < .135); c[pocket] = (120, 124, 132)
            pants = kind == "cargo"; c[pants] *= (1 + .05 * np.sin(x * 420) * np.sin(y * 420) + .07 * np.sin(y * 60 + 9 * np.sin(x * 25 + z * 20)))[pants][:, None]; side = pants & (ax > .172)
            c[side & (abs(y + .388) < .0045)] = (58, 55, 45); c[side & (y > -.384) & (y < -.362)] = (108, 103, 86); c[side & (abs(y + .374) < .005) & (abs(z + .005) < .006)] = (40, 38, 32); c[pants & (y < -.756)] = (74, 70, 58)
            shoe = kind == "shoe"; c[shoe & (y < -.834)] = (236, 236, 232); c[shoe & (abs(y + .831) < .003)] = (18, 20, 30); c[shoe & (z > .03) & (z < .085) & (np.abs(np.sin(z * 170)) > .8) & (y > -.80) & (abs(ax - .118) < .025)] = (120, 128, 150)
        if ps is bike:
            tank = (kind == "paint"); c[tank & (abs(y + .335 - .16 * (z - .2)) < .010) & (z > -.02) & (z < .40)] = (232, 214, 176); c[(kind == "fins") & (np.sin((y + .35 * abs(z - .05)) * 300) > .1)] = (44, 45, 50)
            c[(kind == "leather") & (abs(np.sin(z * 95)) < .10) & (y > -.45)] = (38, 25, 19); c[(kind == "strap") & (abs(y + .47) < .010)] = (190, 170, 110)
        col[dst[:, 0], dst[:, 1]] = c.clip(0, 255); done[dst[:, 0], dst[:, 1]] = True
    col, = B.spread(~done, col)
    top = [5, 6, 7, GLASSES, JAW, HAIR, BROW]; V = shrink(V, w[:, top].sum(1, keepdims=True)); K = J.copy(); K[top] = shrink(J[top])
    B.write("yuvraj", PERSON, V[vm], N[vm], uv, F2, w[vm], K, cycles(), col, np.array([[[128, 128, 175]]], "u1"), PARENT, B.ogre_gags(GAGS), np.array(tag)[vm])
def motion():  # swap the clips in the finished file, keeping the model
    f = B.HERE / "pets" / "yuvraj.pet"; b = f.read_bytes(); b = b[:b.rindex(b"GAGS")] + B.ogre_gags(GAGS)
    t = np.array([PERSON["traits"].get(k, 0) for k in B.TRAITS], "<f4").tobytes(); b = b[:48] + t + b[48 + len(t):]
    at = 48 + 4 * (len(B.TRAITS) + 2 * len(B.STATES) + len(B.POSTURES) * len(B.NUMBERS)) + 16 * NB
    for c in B.CLIPS[:2]:
        dur, speed, q, r = cycles()[c]; new = B.struct.pack("<i2f", len(q), dur, speed) + q.astype("<f4").tobytes() + r.astype("<f4").tobytes(); assert b[at:at + 4] == new[:4]
        b = b[:at] + new + b[at + len(new):]; at += len(new)
    f.write_bytes(b[:8] + len(b).to_bytes(4, "little") + b[12:])
if __name__ == "__main__": motion() if "motion" in B.sys.argv else main()
