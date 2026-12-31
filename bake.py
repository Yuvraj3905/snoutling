#!/usr/bin/env python3
"""Turn the CC0 source models into pets/*.pet files. Usage: bake.py [PET ...], all pets by default.
Rerun only when a model, skeleton, posture or trait changes.

  uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas --with scikit-image bake.py

meshoptimizer (decimation) and xatlas (new texture layout) are not needed for the Rottweiler;
scikit-image (surface extraction) is only needed for the ogre, who is sculpted here and has no source model."""
import io, json, struct, sys
from pathlib import Path
import numpy as np
import scipy.sparse as sp
from scipy.ndimage import distance_transform_edt
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R, Slerp
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
GROUND = -.864

# ---- these lists mirror the enums and the Traits struct in rottie.c; bump VERSION in both when they change
VERSION = 1
BONES = ["root", "spine", "chest", "neck1", "neck2", "head", "earL", "earR", "tail1", "tail2", "tail3",
         "fshL", "felL", "fwrL", "ftoL", "fshR", "felR", "fwrR", "ftoR", "rhiL", "rknL", "rhoL", "rtoL", "rhiR", "rknR", "rhoR", "rtoR", "tail4"]
PARENT = [-1, 0, 1, 2, 3, 4, 5, 5, 0, 8, 9, 2, 11, 12, 13, 2, 15, 16, 17, 0, 19, 20, 21, 0, 23, 24, 25, 10]
STATES = "idle walk run sit lie sleep bow paw shake sniff jump spin belly pet held groom cute".split()
POSTURES = "sit lie sleep bow sniff crouch air held belly groom".split()
NUMBERS = "y z pitch spine chest neck1 neck2 head tilt nyaw roll sink tail".split() + [f"{l}_{k}" for l in ("fl", "fr", "rl", "rr") for k in ("up", "fwd", "foot", "toe")] + ["eye"]
TRAITS = ("walk_speed run_speed jump_speed head_height head_radius click_radius breath_y breath_z lazy "
          "eye1_x eye1_y eye2_x eye2_y eye_rx eye_ry eye_z nose_z nose_y lid_r lid_g lid_b plain strand sheen max_mip "
          "sit_to_lie lie_to_sleep nap_min nap_max double_tap").split()
CLIPS = ["walk", "run", "sleep", "cute"]
NB = len(BONES)

def legs(f=(0, 0, 0), r=(0, 0, 0), df=0.0):
    """Both fore and both hind legs: (up, forward, foot pitch); df sets the right forepaw slightly back."""
    out = {}
    for s in "lr":
        for k, v in zip(("up", "fwd", "foot"), f): out[f"f{s}_{k}"] = v - (df if s == "r" and k == "fwd" else 0)
        for k, v in zip(("up", "fwd", "foot"), r): out[f"r{s}_{k}"] = v
    return out

DOG = dict(
    traits=dict(walk_speed=1.35, run_speed=5.6, jump_speed=2.2, head_height=1.5, head_radius=.42, click_radius=1, breath_y=-.03, breath_z=.12, lazy=0,
                eye1_x=.097, eye1_y=.702, eye2_x=-.097, eye2_y=.702, eye_rx=.034, eye_ry=.026, eye_z=.55, nose_z=.885, nose_y=.56,
                lid_r=.012, lid_g=.010, lid_b=.009, plain=0, strand=1, sheen=1, max_mip=1000,
                sit_to_lie=.25, lie_to_sleep=.5, nap_min=25, nap_max=70, double_tap=STATES.index("belly")),
    wander=dict(walk=.40, run=.07, idle=.13, sit=.14, sniff=.08, shake=.06, bow=.05, lie=.04, spin=.03),
    tricks=dict(jump=1, paw=1, bow=1, spin=1, shake=1, sit=1),
    postures=dict(
        sit=dict(legs(r=(0, .52, -68)), y=-.59, z=.17, pitch=-40, chest=4, neck1=14, neck2=10, head=12, tail=84, fl_fwd=.02, fr_fwd=-.02, rr_fwd=.50),
        lie=dict(legs((0, .56, -80), (0, .42, -72), .06), y=-.65, z=.02, pitch=-7, neck1=6, head=4, tail=52),
        sleep=dict(legs((0, .58, -80), (0, .42, -72), .06), y=-.62, z=.02, pitch=-8, chest=14, neck1=50, neck2=48, head=-98, tilt=6, nyaw=16, tail=48, eye=1),
        bow=dict(legs((0, .30, -70), df=.06), y=-.02, z=-.10, pitch=27, chest=4, neck1=-22, neck2=-14, head=2, tail=95),
        sniff=dict(y=-.06, pitch=10, chest=8, neck1=48, neck2=34, head=-28, tail=20),
        crouch=dict(y=-.22, z=-.04, pitch=-4, neck1=6, tail=30),
        air=dict(pitch=-10, neck1=6, tail=70, fl_up=.26, fl_fwd=.16, fl_foot=40, fr_up=.22, fr_fwd=.10, fr_foot=40, rl_up=.06, rl_fwd=-.18, rl_foot=28, rr_up=.06, rr_fwd=-.14, rr_foot=28),
        held=dict(pitch=-14, neck1=8, head=4, tail=12, fl_up=.05, fl_fwd=.06, fl_foot=34, fr_up=.03, fr_fwd=.02, fr_foot=38, rl_up=-.02, rl_fwd=.02, rl_foot=22, rr_up=-.02, rr_fwd=-.03, rr_foot=24),
        belly=dict(roll=158, sink=-.45, chest=6, neck1=42, neck2=22, head=-22, tail=50, fl_up=.40, fl_fwd=.06, fl_foot=75, fr_up=.34, fr_fwd=.10, fr_foot=70,
                   rl_up=.30, rl_fwd=.12, rl_foot=30, rr_up=.24, rr_fwd=.08, rr_foot=24)))

CAT = dict(
    traits=dict(walk_speed=1.0, run_speed=4.6, jump_speed=2.9, head_height=1.05, head_radius=.34, click_radius=.8, breath_y=-.2, breath_z=.2, lazy=1,
                eye1_x=.096, eye1_y=.214, eye2_x=-.020, eye2_y=.214, eye_rx=.030, eye_ry=.022, eye_z=.80, nose_z=9, nose_y=9,
                lid_r=.30, lid_g=.185, lid_b=.10, plain=1, strand=.25, sheen=.6, max_mip=3,
                sit_to_lie=.35, lie_to_sleep=.75, nap_min=40, nap_max=120, double_tap=STATES.index("cute")),
    wander=dict(walk=.30, run=.05, idle=.12, sit=.18, groom=.12, sniff=.04, bow=.06, lie=.10, cute=.03),
    tricks=dict(jump=1, bow=1, groom=1, cute=1.5, sit=.7),
    postures=dict(
        sit=dict(legs(r=(0, .32, -52)), y=-.42, z=.08, pitch=-34, neck1=6, neck2=10, head=16),
        lie=dict(legs((0, .30, -78), (0, .26, -60), .03), y=-.39, z=.02, pitch=-3, neck1=3, tail=-20),
        sleep=dict(legs((0, .30, -78), (0, .26, -60), .03), y=-.42, z=.02, pitch=-3, neck1=3, tail=-20, eye=1),
        bow=dict(legs((0, .26, -60), df=.04), y=.0, z=-.08, pitch=24, chest=4, neck1=-20, neck2=-12, head=4, tail=10),
        sniff=dict(legs((0, .10, -20)), y=-.06, pitch=16, chest=10, neck1=24, neck2=20, head=-14),
        crouch=dict(y=-.20, z=-.05, pitch=2, neck1=-2, tail=-10),
        air=dict(pitch=-12, neck1=6, tail=-20, fl_up=.18, fl_fwd=.14, fl_foot=30, fr_up=.15, fr_fwd=.09, fr_foot=30, rl_up=.04, rl_fwd=-.14, rl_foot=26, rr_up=.04, rr_fwd=-.11, rr_foot=26),
        held=dict(pitch=-16, neck1=8, head=4, tail=-50, fl_up=.03, fl_fwd=.05, fl_foot=30, fr_up=.02, fr_fwd=.02, fr_foot=34, rl_up=-.01, rl_fwd=.03, rl_foot=20, rr_up=-.01, rr_fwd=0, rr_foot=22),
        belly=dict(),
        groom=dict(legs(r=(0, .32, -52)), y=-.42, z=.08, pitch=-34, neck1=12, neck2=14, head=36, fl_up=.74, fl_fwd=.32, fl_foot=-125)))

WOLF = dict(
    traits=DOG["traits"] | dict(walk_speed=1.45, run_speed=5.8, head_height=1.5, head_radius=.42, breath_y=.05, breath_z=.1,
                eye1_x=.089, eye1_y=.607, eye2_x=-.089, eye2_y=.607, eye_rx=.031, eye_ry=.022, eye_z=.93, nose_z=9, nose_y=9,
                lid_r=.44, lid_g=.35, lid_b=.24, plain=1, strand=.25, sheen=.5, max_mip=3, nap_min=30, nap_max=90, double_tap=STATES.index("cute")),
    wander=dict(walk=.42, run=.09, idle=.13, sit=.12, sniff=.08, shake=.05, bow=.04, lie=.05, cute=.03),
    tricks=dict(jump=1, bow=1, shake=1, sit=.8, cute=1.5),
    postures=DOG["postures"] | dict(
        sit=dict(legs(r=(0, .52, -68)), y=-.72, z=.19, pitch=-40, chest=4, neck1=14, neck2=10, head=12, tail=60),
        lie=dict(legs((0, .50, 0), (0, .36, -68), .06), y=-.63, pitch=-3, neck1=4, tail=30),
        sleep=dict(legs((0, .50, 0), (0, .36, -68), .06), y=-.65, pitch=-1, chest=4, neck1=26, neck2=22, head=-26, nyaw=14, tail=30, eye=1),
        bow=dict(legs((0, .34, 0), df=.06), y=-.02, z=-.12, pitch=25, chest=3, neck1=-18, neck2=-12, head=2, tail=15),
        sniff=dict(y=-.08, z=-.03, pitch=9, chest=7, neck1=34, neck2=28, head=-16),
        belly={}))

GOLDEN = dict(
    traits=DOG["traits"] | dict(walk_speed=1.25, run_speed=5.2, head_height=1.4, head_radius=.4, breath_y=-.1, breath_z=.15,
                eye1_x=.0975, eye1_y=.582, eye2_x=-.0635, eye2_y=.582, eye_rx=.030, eye_ry=.018, eye_z=.93, nose_z=9, nose_y=9,
                lid_r=.36, lid_g=.13, lid_b=.015, plain=1, strand=.25, sheen=.6, max_mip=3),
    wander=DOG["wander"], tricks=DOG["tricks"],
    postures=DOG["postures"] | dict(
        lie=DOG["postures"]["lie"] | dict(rl_fwd=.39, rr_fwd=.39),
        sleep=dict(legs((0, .58, -80), (0, .39, -72), .06), y=-.64, z=.02, pitch=-2, chest=14, neck1=34, neck2=32, head=-58, nyaw=16, tail=20, eye=1),
        sniff=dict(y=-.08, pitch=13, chest=10, neck1=24, neck2=24, head=-8, tail=10),
        belly=DOG["postures"]["belly"] | dict(pitch=6, sink=-.51, neck1=30, neck2=20, head=-16, tail=15)))

LEOPARD = dict(
    traits=CAT["traits"] | dict(walk_speed=1.15, run_speed=5.4, jump_speed=3.2, head_height=1.3, head_radius=.4, click_radius=1, breath_y=0, breath_z=.2,
                eye1_x=.0385, eye1_y=.331, eye2_x=-.111, eye2_y=.331, eye_rx=.030, eye_ry=.017, eye_z=.95,
                lid_r=.17, lid_g=.15, lid_b=.13),
    wander=dict(walk=.34, run=.08, idle=.13, sit=.19, sniff=.05, bow=.06, lie=.11, cute=.04), tricks=dict(jump=1, bow=1, cute=1.5, sit=.8),
    postures=CAT["postures"] | dict(
        sit=dict(legs(r=(0, .46, -72)), y=-.60, z=.18, pitch=-33, neck1=6, neck2=10, head=14, tail=42),
        lie=dict(legs((0, .34, -78), (0, .34, -76), .04), y=-.50, z=.02, pitch=-3, neck1=3, tail=-10),
        sleep=dict(legs((0, .34, -78), (0, .34, -76), .04), y=-.52, z=.02, pitch=0, chest=8, neck1=36, neck2=28, head=-40, nyaw=14, tail=-10, eye=1),
        bow=dict(legs((0, .30, -70), df=.04), y=.02, z=-.10, pitch=19, chest=3, neck1=-16, neck2=-10, head=4, tail=65),
        sniff=dict(y=-.05, pitch=9, chest=6, neck1=30, neck2=28, head=-10),
        groom={}))  # lifting a paw that high tears the skin at the shoulder

JAGUAR = dict(
    traits=CAT["traits"] | dict(double_tap=STATES.index("belly"), walk_speed=1.1, run_speed=5.2, jump_speed=2.7, head_height=1.25, head_radius=.4, click_radius=1, breath_y=0, breath_z=.4,
                eye1_x=.092, eye1_y=.342, eye2_x=-.092, eye2_y=.342, eye_rx=.031, eye_ry=.018, eye_z=.98,
                lid_r=.32, lid_g=.13, lid_b=.02),
    wander=dict(walk=.33, run=.05, idle=.14, sit=.18, sniff=.06, bow=.06, lie=.14, belly=.03), tricks=dict(jump=1, bow=1, belly=1, sit=.8),
    postures=dict(
        sit=dict(legs(r=(0, .50, -72)), y=-.62, z=.19, pitch=-33, neck1=6, neck2=10, head=14, tail=42),
        lie=dict(legs((0, .38, -78), (0, .36, -76), .04), y=-.50, z=.02, pitch=-2, neck1=3),
        sleep=dict(legs((0, .38, -78), (0, .36, -76), .04), y=-.52, z=.02, chest=4, neck1=26, neck2=22, head=-26, nyaw=14, eye=1),
        bow=dict(legs((0, .32, -70), df=.04), y=.02, z=-.10, pitch=19, chest=2, neck1=-14, neck2=-10, head=4, tail=10),
        sniff=dict(y=-.05, pitch=9, chest=6, neck1=26, neck2=22, head=-8),
        crouch=dict(y=-.20, z=-.05, pitch=2, neck1=-2, tail=-10),
        air=CAT["postures"]["air"], held=CAT["postures"]["held"],
        belly=dict(legs((.30, .06, 60), (.26, .08, 30)), roll=158, sink=-.61, pitch=2, chest=4, neck1=24, neck2=16, head=-6)))

OTTER = dict(
    traits=CAT["traits"] | dict(double_tap=STATES.index("belly"), walk_speed=.85, run_speed=3.8, jump_speed=1.9, head_height=.95, head_radius=.34, click_radius=.8, breath_y=-.26, breath_z=.4,
                eye1_x=.0975, eye1_y=.065, eye2_x=-.0975, eye2_y=.065, eye_rx=.021, eye_ry=.020, eye_z=.95,
                lid_r=.035, lid_g=.016, lid_b=.008, sit_to_lie=.3, lie_to_sleep=.6),
    wander=dict(walk=.36, run=.10, idle=.10, sit=.12, sniff=.12, bow=.04, lie=.08, belly=.05), tricks=dict(jump=1, bow=.7, belly=1.5, spin=.7, sit=.8),
    postures=dict(
        sit=dict(legs(r=(0, .20, -60)), y=-.34, z=.08, pitch=-24, neck1=8, neck2=6, head=6, tail=22),
        lie=dict(legs((0, .20, -76), (0, .18, -64), .03), y=-.33, neck1=2, tail=2),
        sleep=dict(legs((0, .20, -76), (0, .18, -64), .03), y=-.35, pitch=2, neck1=34, neck2=24, head=-26, nyaw=20, tail=2, eye=1),
        bow=dict(legs((0, .16, -60), df=.03), z=-.05, pitch=14, neck1=-10, neck2=-8, tail=10),
        sniff=dict(y=-.04, pitch=8, chest=4, neck1=20, neck2=16, head=-4),
        crouch=dict(y=-.13, z=-.03, tail=4),
        air=dict(legs((.10, .10, 25), (.03, -.10, 22)), pitch=-12, neck1=6, tail=-6),
        held=dict(legs((.02, .03, 24), (0, .02, 18)), pitch=-14, neck1=6, tail=-16),
        belly=dict(legs((.16, .02, 60), (.10, .04, 30)), roll=172, sink=-.93, pitch=10, chest=6, neck1=30, neck2=22, head=-6, tail=-14)))

DACHSHUND = dict(
    traits=DOG["traits"] | dict(walk_speed=.95, run_speed=3.8, jump_speed=1.5, head_height=1.0, head_radius=.36, click_radius=.8, breath_y=-.37, breath_z=.3,
                eye1_x=.096, eye1_y=.118, eye2_x=-.086, eye2_y=.118, eye_rx=.022, eye_ry=.018, eye_z=.72, nose_z=9, nose_y=9,
                lid_r=.19, lid_g=.045, lid_b=.006, plain=1, strand=.25, sheen=.8, max_mip=3),
    wander=DOG["wander"], tricks=dict(jump=1, bow=1, spin=1, shake=1, sit=1),
    postures=dict(
        sit=dict(legs(r=(0, .20, -60)), y=-.27, z=.05, pitch=-18, neck1=6, neck2=6, head=6, tail=20),
        lie=dict(legs((0, .20, 0), (0, .18, -60), .03), y=-.245, neck1=2, tail=4),
        sleep=dict(legs((0, .20, 0), (0, .18, -60), .03), y=-.25, neck1=44, neck2=34, head=-48, tail=4, nyaw=14, eye=1),
        bow=dict(legs((0, .18, 0), df=.03), y=.02, z=-.05, pitch=12, neck1=-8, neck2=-6, tail=35),
        sniff=dict(y=-.03, pitch=5, chest=4, neck1=34, neck2=28, head=-14, tail=10),
        crouch=dict(y=-.09, z=-.02, neck1=4, tail=15),
        air=dict(legs((.09, .10, 25), (.03, -.08, 22)), pitch=-10, neck1=6, tail=30),
        held=dict(legs((.02, .03, 24), (0, .02, 18)), pitch=-12, neck1=6, tail=-10),
        belly=dict(legs((.12, .04, 50), (.10, .06, 30)), roll=158, sink=-1.06, pitch=12, chest=6, neck1=38, neck2=28, head=-14, tail=-40)))

# ---------------------------------------------------------------- helpers
def load(name):
    b = (HERE / "assets" / name).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j, d = json.loads(b[20:20 + n]), b[28 + n:]
    types = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]
        t = np.dtype(types[a["componentType"]]); c = comps[a["type"]]
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray((a["count"], c), t, d, o, (v.get("byteStride", 0) or c * t.itemsize, t.itemsize)).copy()
    def tex(t):
        v = j["bufferViews"][j["images"][j["textures"][t["index"]]["source"]]["bufferView"]]; o = v.get("byteOffset", 0)
        return Image.open(io.BytesIO(d[o:o + v["byteLength"]])).convert("RGB")
    return j, acc, tex

def binds(j, acc):
    ibm = acc(j["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    return {i: np.linalg.inv(m) for i, m in zip(j["skins"][0]["joints"], ibm)}

def retarget(j, acc, src, J, clip, nf, scale, arm=None):
    """Each bone's world rotation relative to its bind pose carries over. src: source joint name per bone.
    arm: where our root sits relative to its source joint, if elsewhere."""
    nodes = j["nodes"]; par = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    idx = {n["name"]: i for i, n in enumerate(nodes)}; bind = binds(j, acc)
    an = next(a for a in j["animations"] if a["name"] == clip)
    ch = {(c["target"]["node"], c["target"]["path"]): an["samplers"][c["sampler"]] for c in an["channels"]}
    dur = max(float(acc(s["input"]).max()) for s in an["samplers"]); ts = np.arange(nf) / nf * dur
    def track(i, path):
        rot = path == "rotation"; s = ch.get((i, path)); rest = nodes[i].get(path, [0, 0, 0, 1] if rot else [0, 0, 0])
        if s is None: v = np.tile(rest, (nf, 1)); return R.from_quat(v) if rot else v
        t, v = acc(s["input"]).ravel(), acc(s["output"])
        if len(t) == 1: v = np.repeat(v, nf, 0); return R.from_quat(v) if rot else v
        tt = ts.clip(t[0], t[-1])
        return Slerp(t, R.from_quat(v))(tt) if rot else np.stack([np.interp(tt, t, v[:, k]) for k in range(3)], 1)
    memo = {}
    def world(i):
        if i not in memo:
            r, x = track(i, "rotation"), track(i, "translation")
            if i in par: pr, pxx = world(par[i]); r, x = pr * r, pxx + pr.apply(x)
            memo[i] = r, x
        return memo[i]
    delta = []
    for b in range(NB):
        delta.append(world(idx[src[b]])[0] * R.from_matrix(bind[idx[src[b]]][:3, :3]).inv() if src[b] else delta[PARENT[b]])
    q = np.zeros((nf, NB, 4))
    for b in range(NB):
        q[:, b] = (delta[PARENT[b]].inv() * delta[b] if PARENT[b] >= 0 else delta[b]).as_quat()
    hip = world(idx[src[0]])[1]
    root = (hip - bind[idx[src[0]]][:3, 3]) * scale
    if arm is not None: root = root + (delta[0].apply(arm) - arm) * scale
    return dur, q, root, delta

def positions(J, delta, root):
    pos = [None] * NB
    for b in range(NB):
        pos[b] = J[b] + root if PARENT[b] < 0 else pos[PARENT[b]] + delta[PARENT[b]].apply(J[b] - J[PARENT[b]])
    return pos

def gait(j, acc, src, J, clip, scale, arm=None):
    dur, q, root, delta = retarget(j, acc, src, J, clip, 32, scale, arm); root = root - root.mean(0)
    # stride: the backwards speed of a planted paw is the ground speed of the gait
    pos, speeds = positions(J, delta, root), []
    for b in (14, 18, 22, 26):
        vz = (np.roll(pos[b][:, 2], -1) - pos[b][:, 2]) * 32 / dur
        low = pos[b][:, 1] < np.quantile(pos[b][:, 1], .4); speeds.append(-np.median(vz[low]))
    print(" ", clip, "dur %.3f" % dur, "paw speeds", np.round(speeds, 2))
    return dur, float(np.mean(speeds)), q, root

def pack_weights(w):
    top = np.argsort(-w, axis=1)[:, :4]; tw = np.take_along_axis(w, top, 1).clip(0); tw /= tw.sum(1, keepdims=True)
    qw = np.floor(tw * 255).astype(int); qw[:, 0] += 255 - qw.sum(1)
    assert (qw >= 0).all() and (qw.sum(1) == 255).all()
    return top, qw

def pad(uv_tris, S, *imgs):
    """Grow the UV islands outwards so the atlas background never bleeds in at small sizes."""
    mask = Image.new("L", (S, S)); pen = ImageDraw.Draw(mask)
    for tri in uv_tris * S: pen.polygon([tuple(q) for q in tri], fill=1)
    return spread(np.asarray(mask) == 0, *imgs)

def spread(empty, *imgs):
    near = distance_transform_edt(empty, return_distances=False, return_indices=True)
    return [i[tuple(near)] for i in imgs]

def texels(tris3, tris2, S):
    """The 3D point and (row, column) of every texel the triangles cover."""
    pts, dst = [], []
    for tri3, tri2 in zip(tris3, tris2):
        lo, hi = np.floor(tri2.min(0) - .5).astype(int).clip(0), np.ceil(tri2.max(0) + .5).astype(int).clip(0, S)
        yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]; e1, e2 = tri2[1] - tri2[0], tri2[2] - tri2[0]; det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9: continue
        dx, dy = xx + .5 - tri2[0, 0], yy + .5 - tri2[0, 1]
        u, v = (dx * e2[1] - dy * e2[0]) / det, (dy * e1[0] - dx * e1[1]) / det; ok = (u > -.05) & (v > -.05) & (u + v < 1.05)
        pts.append(tri3[0] + u[ok][:, None] * (tri3[1] - tri3[0]) + v[ok][:, None] * (tri3[2] - tri3[0])); dst.append(np.c_[yy[ok], xx[ok]])
    return np.concatenate(pts), np.concatenate(dst)

def write(name, pet, V, N, U, F, w, J, clips, col, nrm, parent=PARENT, extra=b"", tag=None):
    top, qw = pack_weights(w); assert len(V) < 65536
    vert = np.zeros(len(V), [("p", "<f4", 3), ("n", "i1", 4), ("uv", "<f4", 2), ("j", "u1", 4), ("w", "u1", 4)])
    vert["p"], vert["uv"], vert["j"], vert["w"] = V, U, top, qw
    vert["n"][:, :3] = np.round(N / np.linalg.norm(N, axis=1, keepdims=True) * 127)
    if tag is not None: vert["n"][:, 3] = np.round(127 * tag)  # 1: wires and frames, which do not swell with the breath. Below 0: a motorcycle, see VS_DOG
    table = lambda names, d: np.array([d.get(k, 0) for k in names], "<f4").tobytes()
    assert not set(pet["traits"]) ^ set(TRAITS) and not set(pet["wander"]) - set(STATES) and not set(pet["tricks"]) - set(STATES)
    body = table(TRAITS, pet["traits"]) + table(STATES, pet["wander"]) + table(STATES, pet["tricks"])
    for p in POSTURES:
        d = pet["postures"].get(p, {}); assert not set(d) - set(NUMBERS), set(d) - set(NUMBERS)
        body += table(NUMBERS, d)
    body += np.array(parent, "<i4").tobytes() + J.astype("<f4").tobytes()
    for c in CLIPS:
        dur, speed, q, r = clips.get(c, (1, 1, np.zeros((0, NB, 4)), np.zeros((0, 3))))
        body += struct.pack("<i2f", len(q), dur, speed) + q.astype("<f4").tobytes() + r.astype("<f4").tobytes()
    body += vert.tobytes() + F.astype("<u2").tobytes() + bytes(-(F.size * 2) % 4) + col.tobytes() + nrm.tobytes()
    if extra: body += bytes(-len(body) % 4) + extra
    head = struct.pack("<4s11i", b"PET1", VERSION, 48 + len(body), len(V), F.size, NB, len(TRAITS), len(STATES), len(POSTURES), len(NUMBERS), col.shape[0], nrm.shape[0])
    (HERE / "pets").mkdir(exist_ok=True); (HERE / "pets" / f"{name}.pet").write_bytes(head + body)
    print(" ", name, "verts", len(V), "tris", len(F), "bytes", 48 + len(body))

# ---------------------------------------------------------------- Rottweiler: static mesh, Labrador gaits
def rottweiler():
    px = lambda x, u, v: (x, (250 - v) / 236.2 + .003, (u - 250) / 236.2 + .003)  # read off a 236.2 px/unit side render
    B = [px(0, 108, 215), px(0, 180, 208), px(0, 268, 210), px(0, 318, 180), px(0, 350, 135), px(0, 385, 100),
         (.15, .82, .57), (-.15, .82, .57), px(0, 76, 200), px(0, 50, 232), px(0, 40, 285)]
    for s in (1, -1): B += [px(.20 * s, 345, 245), px(.225 * s, 322, 318), px(.235 * s, 340, 408), px(.235 * s, 352, 440)]
    for s in (1, -1): B += [px(.16 * s, 108, 228), px(.215 * s, 142, 305), px(.22 * s, 78, 378), px(.23 * s, 92, 440)]
    B.append(px(0, 34, 340)); J = np.array(B)
    tips = {5: px(0, 462, 100), 6: (.27, .69, .62), 7: (-.27, .69, .62), 10: px(0, 34, 340)}
    segs = [(2, J[2], J[3]), (0, J[0], J[1]), (0, J[0], J[8])]
    for i in range(1, 27):
        kids = [k for k in range(27) if PARENT[k] == i and k not in (6, 7, 11, 15, 19, 23)]
        if i != 2: segs.append((i, J[i], np.array(J[kids[0]] if kids else tips.get(i, J[i] + (0, -.02, .09)))))

    # bone-heat skin weights
    j, acc, tex = load("rottweiler-dog.glb")
    p = j["meshes"][0]["primitives"][0]; at = p["attributes"]
    V, N, U = (acc(at[k]).astype(float) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    F = acc(p["indices"]).reshape(-1, 3).astype(int)
    _, weld = np.unique(np.round(V, 5), axis=0, return_inverse=True); weld = weld.ravel()
    M = weld.max() + 1; W = np.zeros((M, 3)); W[weld] = V; f = weld[F]
    L = sp.csr_matrix((M, M))
    for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        u, v = W[f[:, a]] - W[f[:, c]], W[f[:, b]] - W[f[:, c]]
        cot = np.clip((u * v).sum(1) / (np.linalg.norm(np.cross(u, v), axis=1) + 1e-12), .02, 10) / 2
        e = sp.csr_matrix((cot, (f[:, a], f[:, b])), (M, M)); L = L + e + e.T
    L = sp.diags(np.asarray(L.sum(1)).ravel()) - L
    area = np.zeros(M); fa = np.linalg.norm(np.cross(W[f[:, 1]] - W[f[:, 0]], W[f[:, 2]] - W[f[:, 0]]), axis=1) / 6
    for k in range(3): np.add.at(area, f[:, k], fa)
    D = np.full((M, NB), 1e9)
    for i, a, b in segs:
        a, b = np.array(a), np.array(b); t = np.clip(((W - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
        D[:, i] = np.minimum(D[:, i], np.linalg.norm(W - a - t[:, None] * (b - a), axis=1))
    H = area / np.maximum(D.min(1), .02) ** 2 + 1e-9
    rhs = np.zeros((M, NB)); rhs[np.arange(M), D.argmin(1)] = H
    w = splu((L + sp.diags(H)).tocsc()).solve(rhs)[weld]

    j2, acc2, _ = load("labrador-retriever-rigged.glb")
    src = ["hips", "spine2", "chest", "neck1", "neck2", "head", None, None, "tail1", "tail2", "tail4"]
    for s in "LR": src += [f"clavicle.{s}", f"frontLwr.{s}", f"frontHorselink.{s}", f"frontToe.{s}"]
    for s in "LR": src += [f"rearUpr.{s}", f"rearLwr.{s}", f"rearHorselink.{s}", f"rearToe.{s}"]
    src.append(None)
    clips = {c: gait(j2, acc2, src, J, c, 2.35) for c in ("walk", "run")}

    S = 1024; m = j["materials"][0]; get = lambda t: np.asarray(tex(t).resize((S, S), Image.LANCZOS)).copy()
    col, nrm = get(m["pbrMetallicRoughness"]["baseColorTexture"]), get(m["normalTexture"])
    nrm[..., 2] = get(m["pbrMetallicRoughness"]["metallicRoughnessTexture"])[..., 1]
    col, nrm = pad(U[F] % 1.0000001, S, col, nrm)
    write("rottweiler", DOG, V, N, U, F, w, J, clips, col, nrm)

# ---------------------------------------------------------------- animals that come rigged, but with 300k triangles
def limbs(front, rear):
    return [n.format(s) for part in (front, rear) for s in "LR" for n in part.split()]

def rigged(name, pet, scale, src, out=None, place={}, fold={}, center=0, ruff=False, armpit=None, tail={}, clips={}):
    """src: source joint per bone, None where it has none. place: bone -> position in the source model, for bones without
    a joint or better put elsewhere. fold: joint -> bone, where the nearest listed parent joint is not the right one.
    center: sideways shift. armpit: (back, front) depth over which the shoulders take hold of the
    skin, for a model whose forelegs would drag the belly along. tail: degrees to raise the tail, per gait. clips: our clip -> (source clip, frames, slowdown,
    ground: "body" lowest point rests on it, "level" also all four paws, "jump" may leave it)."""
    import meshoptimizer as mo, xatlas
    j, acc, tex = load(f"{name}-rigged.glb"); p = j["meshes"][0]["primitives"][0]; at = p["attributes"]
    P, U = acc(at["POSITION"]), acc(at["TEXCOORD_0"]); I = acc(p["indices"]).reshape(-1, 3).astype(int)
    names = [j["nodes"][i]["name"] for i in j["skins"][0]["joints"]]; bind = {j["nodes"][i]["name"]: m[:3, 3] for i, m in binds(j, acc).items()}
    put = lambda x: np.asarray(x, float) * scale + (center * scale, GROUND, 0)

    # decimate on the seamless surface; the result keeps a subset of the original points
    C, inv = np.unique(P, axis=0, return_inverse=True); inv = inv.ravel(); first = np.zeros(len(C), int); first[inv[::-1]] = np.arange(len(P))[::-1]
    k = inv[I].astype("u4"); k = k[(k[:, 0] != k[:, 1]) & (k[:, 1] != k[:, 2]) & (k[:, 0] != k[:, 2])].ravel().copy()
    C = C.astype("f4").copy(order="C"); d = np.zeros_like(k)
    n = mo.simplify(d, k, C, target_index_count=24000 * 3, target_error=1.0)
    used, F = np.unique(d[:n], return_inverse=True); F = F.reshape(-1, 3); V = C[used].astype(float); m = len(V)

    # unwrap a smoothed copy: without the fur spikes the texture falls into far fewer pieces
    g = sp.coo_matrix((np.ones(F.size), (F.ravel(), np.roll(F, -1, 1).ravel())), (m, m)).tocsr(); g = ((g + g.T) > 0).astype(float)
    g = sp.diags(1 / np.asarray(g.sum(1)).ravel()) @ g; X = V.copy()
    for _ in range(10): X = .4 * X + .6 * (g @ X)
    a = xatlas.Atlas(); a.add_mesh(X.astype("f4"), F.astype("u4")); po = xatlas.PackOptions(); po.resolution = 1024; po.padding = 4; a.generate(xatlas.ChartOptions(), po)
    vm, F2, uv = a[0]; uv = uv * (a.width, a.height) / max(a.width, a.height)
    def normals(x):
        fn = np.cross(x[F[:, 1]] - x[F[:, 0]], x[F[:, 2]] - x[F[:, 0]]); r = np.zeros_like(x)
        for c in range(3): np.add.at(r, F[:, c], fn)
        return r / (np.linalg.norm(r, axis=1, keepdims=True) + 1e-12)
    N = normals(V) + 1.2 * normals(X) + 1e-6  # half fur, half body, so the coat shades softly

    # repaint: every texel takes the colour of the nearest point on the original surface
    im = tex(j["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]); im = np.asarray(im.resize((1024, 1024), Image.LANCZOS))
    rng = np.random.default_rng(0); T = P[I]; ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    t = rng.choice(len(I), 3000000, p=ar / ar.sum()); bc = rng.dirichlet([1, 1, 1], len(t))
    q = (U[I][t] * bc[..., None]).sum(1); src_col = im[(q[:, 1] % 1 * 1024).astype(int), (q[:, 0] % 1 * 1024).astype(int)]
    tree = cKDTree((T[t] * bc[..., None]).sum(1))
    S = 1280; pts, dst = texels(V[vm][F2], uv[F2] * S, S)
    _, near = tree.query(pts, k=3, workers=4)
    col = np.zeros((S, S, 3), "u1"); col[dst[:, 0], dst[:, 1]] = src_col[near].mean(1)
    empty = np.ones((S, S), bool); empty[dst[:, 0], dst[:, 1]] = False; col, = spread(empty, col)
    nrm = np.array([[[128, 128, 200]]], "u1")  # coat detail is in the colour

    # skeleton: its own joints, folded onto the common bone list
    at_ = []
    for b in range(NB): at_.append(place.get(b, bind[src[b]] if src[b] else at_[PARENT[b]] if b else None))
    J = np.array([put(x) for x in at_]); arm = np.array(place[0]) - bind[src[0]] if 0 in place else None
    up = {j["nodes"][c]["name"]: n["name"] for n in j["nodes"] for c in n.get("children", []) if "name" in n}
    def bone(x): return fold[x] if x in fold else src.index(x) if x in src else bone(up[x]) if x in up else 0
    to = [bone(x) for x in names]
    jn, wt = acc(at["JOINTS_0"])[first[used]].astype(int), acc(at["WEIGHTS_0"])[first[used]].astype(float)
    w = np.zeros((m, NB))
    for c in range(4): np.add.at(w, (np.arange(m), np.array(to)[jn[:, c]]), wt[:, c])
    w /= w.sum(1, keepdims=True)
    if ruff:  # the cat's ruff follows the extra neck bone
        s = ((V[:, 1] - .40) / .14).clip(0, 1); s = s * s * (3 - 2 * s) * ((V[:, 2] - .20) / .08).clip(0, 1)
        w[:, 3] += w[:, 2] * s; w[:, 2] *= 1 - s

    if armpit:
        s = ((V[:, 2] - armpit[0]) / (armpit[1] - armpit[0])).clip(0, 1); s = s * s * (3 - 2 * s)
        for b in (11, 15): w[:, 2] += w[:, b] * (1 - s); w[:, b] *= s

    done = {c: gait(j, acc, src, J, c, scale, arm) for c in ("walk", "run")}
    for c, a in tail.items(): q = done[c][2]; q[:, 8] = (R.from_euler("x", a, degrees=True) * R.from_quat(q[:, 8])).as_quat()
    Vs = put(V)
    for c, (clip, nf, slow, ground) in clips.items():
        dur, q, root, delta = retarget(j, acc, src, J, clip, nf, scale, arm); pos = positions(J, delta, root)
        height = lambda f: sum(w[:, b] * (delta[b][f].apply(Vs - J[b])[:, 1] + pos[b][f, 1]) for b in range(NB))
        if ground == "level":  # tip the whole body until fore and hind paws stand equally high
            fore, hind = (w[:, i] + w[:, i + 1] + w[:, i + 4] + w[:, i + 5] > .6 for i in (13, 21)); a = []
            for f in range(nf): y = height(f); a.append(np.arctan2(y[fore].min() - y[hind].min(), J[14, 2] - J[22, 2]))
            tip = R.from_rotvec(np.outer(a, (1, 0, 0))); q[:, 0] = (tip * delta[0]).as_quat(); delta = [tip * d for d in delta]; pos = positions(J, delta, root)
        low = np.array([np.quantile(height(f), .002) for f in range(nf)])  # rest the lowest point of the body on the ground
        root[:, 1] += GROUND - (low.min() if ground == "jump" else low); print(" ", clip, "dur %.2f" % dur, "ground shift", np.round([low.min() - GROUND, low.max() - GROUND], 2))
        done[c] = dur * slow, 1, q, root
    write(out or name, pet, Vs[vm], N[vm], uv, F2.astype(int), w[vm], J, done, col, nrm)

# ---------------------------------------------------------------- Grumbo the bog ogre: sculpted, painted and animated right here
# Two legs on the common bone list: front legs are arms, and the tail bones are hat, jaw, belly and brow.
HAT, JAW, BELLY, BROW = 8, 9, 10, 27
OPARENT = list(PARENT); OPARENT[HAT] = OPARENT[JAW] = OPARENT[BROW] = 5; OPARENT[BELLY] = 1
OJ = [(0, -.30, 0), (0, -.12, 0), (0, .10, 0), (0, .28, .02), (0, .33, .03), (0, .38, .04), (.21, .56, 0), (-.21, .56, 0), (0, .775, .02), (0, .445, 0), (0, -.12, .10)]
for s in (1, -1): OJ += [(.30 * s, .20, 0), (.50 * s, 0, -.01), (.68 * s, -.18, .01), (.76 * s, -.26, .02)]
for s in (1, -1): OJ += [(.15 * s, -.38, 0), (.17 * s, -.58, .03), (.17 * s, -.78, 0), (.17 * s, -.83, .12)]
OJ = np.array(OJ + [(0, .66, .20)])
JAW_REST = 13  # sculpted open by this angle, so that closing it is a rotation

OGRE = dict(
    traits=dict(walk_speed=.62, run_speed=3.7, jump_speed=2, head_height=1.45, head_radius=.36, click_radius=1.15, breath_y=-.22, breath_z=.26, lazy=1,
                eye1_x=.088, eye1_y=.635, eye2_x=-.088, eye2_y=.635, eye_rx=.057, eye_ry=.060, eye_z=.18, nose_z=.36, nose_y=.47,
                lid_r=.13, lid_g=.105, lid_b=.27, plain=1, strand=.12, sheen=.7, max_mip=4,
                sit_to_lie=0, lie_to_sleep=0, nap_min=25, nap_max=60, double_tap=STATES.index("cute")),
    wander=dict(walk=.34, run=.05, idle=.16, sit=.08, sleep=.05, cute=.32),  # cute: any gag that has a wander weight
    tricks=dict(cute=1), postures={})

def ease(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def keys(t, *k):
    """keys(t, t0, v0, t1, v1, ...): eased between keys, held outside them."""
    ts, vs = k[::2], [np.asarray(v, float) for v in k[1::2]]
    if t <= ts[0]: return vs[0]
    for i in range(1, len(ts)):
        if t < ts[i]: return vs[i - 1] + (vs[i] - vs[i - 1]) * ease((t - ts[i - 1]) / (ts[i] - ts[i - 1]))
    return vs[-1]
def during(t, a, b, f=.2): return float(ease((t - a) / f) * ease((b - t) / f))
def wave(t, hz, ph=0): return float(np.sin(2 * np.pi * (hz * t + ph)))
def eul(p, y=0, r=0): return R.from_euler("YXZ", [y, p, r], degrees=True).as_matrix()
def arc(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + k + k @ k / max(1 + c, 1e-3)

HANG = np.array([.45, -.25, .08])
def flip(v): return np.asarray(v, float) * (-1, 1, 1)
def ogre_pose(o):
    """Hands (l, r) are wrist targets in rest-pose coordinates that move with the chest; both are written for the left
    side, x pointing outwards. Feet are offsets from standing: in the world, or with the body where air = 1."""
    g = lambda k, d=0: o.get(k, d)
    v3 = lambda k: np.asarray(g(k, (0, 0, 0)), float)
    q = [np.eye(3)] * NB; D, P = [None] * NB, [None] * NB
    q[0], q[1], q[2], q[3], q[5] = (eul(*v3(k)) for k in ("rot", "spine", "chest", "neck", "head"))
    q[JAW] = eul(-JAW_REST + 26 * float(g("jaw"))); q[BELLY] = eul(*v3("gut")); q[HAT] = eul(*v3("hatr")); q[BROW] = eul(0, 0, float(g("browr")))
    q[6], q[7] = eul(0, 0, float(g("ears"))), eul(0, 0, -float(g("ears")))
    root = v3("root")
    def put(b):
        k = OPARENT[b]; D[b] = q[b] if k < 0 else D[k] @ q[b]; P[b] = OJ[b] + root if k < 0 else P[k] + D[k] @ (OJ[b] - OJ[k])
    for b in range(11): put(b)
    def limb(b, target, pole, end):
        a, c = OJ[b + 1] - OJ[b], OJ[b + 2] - OJ[b + 1]; k = OPARENT[b]; P[b] = P[k] + D[k] @ (OJ[b] - OJ[k])
        d = target - P[b]; la, lc = np.linalg.norm(a), np.linalg.norm(c); r = np.clip(np.linalg.norm(d), .10, (la + lc) * .998); u = d / np.linalg.norm(d)
        h = pole - u * (pole @ u); h /= np.linalg.norm(h) + 1e-9; m = (la * la - lc * lc + r * r) / (2 * r)
        knee = u * m + h * np.sqrt(max(la * la - m * m, 0)); A, C = arc(a, knee), arc(c, u * r - knee)
        D[b], D[b + 1] = A, C; q[b], q[b + 1] = D[k].T @ A, A.T @ C
        E = end(C); D[b + 2] = E; q[b + 2] = C.T @ E
    for s, b, n in ((1, 11, "L"), (-1, 15, "R")):
        t = np.asarray(g("hand" + n, HANG), float); pole = np.asarray(g("elbow" + n, (.55, -.45, -.75)), float); wr = v3("wrist" + n)
        if s < 0: t, pole = flip(t), flip(pole)
        limb(b, P[2] + D[2] @ (t - OJ[2]), D[2] @ pole, lambda C: C @ eul(wr[0], wr[1] * s, wr[2] * s))
        q[b + 3] = eul(0, 0, -s * float(g("curl" + n, 25)))
    air = float(g("air"))
    for s, b, n in ((1, 19, "L"), (-1, 23, "R")):
        f = v3("foot" + n) * (s, 1, 1); fp = eul(float(g("fp" + n)), s * float(g("fy" + n, 12))); at = OJ[b + 2] + f
        t = (1 - air) * at + air * (P[0] + D[0] @ (at - OJ[0])); E = R.from_matrix(fp)
        if air > 0: E = Slerp([0, 1], R.from_matrix([fp, D[0] @ fp]))(air)
        kn = np.array([.35 * s, .0, 1.0]); limb(b, t, (1 - air) * kn + air * (D[0] @ kn), lambda C: E.as_matrix())
        q[b + 3] = eul(float(g("toe" + n)))
    return R.from_matrix(np.array(q)).as_quat(), root, [*v3("hat"), float(g("eye")), float(g("yaw")), float(g("brow")), float(g("belly"))]

# effect cues: (time, kind, bone, point in rest coordinates)
STAR, PUFF, BUBBLE, NOTE, HEART, DROP, DUST, ZED, HOLO, POW, GLINT, COFFEE, CABLE = range(13)
CROWN, NOSE, MOUTH, REAR, TOES, GUT = (5, (0, .86, .02)), (5, (0, .51, .40)), (JAW, (0, .40, .30)), (0, (0, -.40, -.26)), (0, (0, -.84, .05)), (1, (.1, .05, .42))
def cues(kind, where, *ts): return [(t, kind, *where) for t in ts]
def every(a, b, step): return np.arange(a, b, step)

def o_idle(t):
    s = wave(t, .25); return dict(root=(.012 * s, -.012 + .006 * wave(t, .5), 0), rot=(0, 0, -1.5 * s), chest=(1.5 * wave(t, .5), 0, 1.5 * s), head=(2 * wave(t, .5, .2), 0, 2 * s),
        handL=HANG + (.01 * s, .008 * wave(t, .5), .02 * wave(t, .25, .2)), handR=HANG + (-.01 * s, .008 * wave(t, .5), -.02 * wave(t, .25, .2)), ears=2 * wave(t, .5))
def step(p, A, stance, up):
    p %= 1
    if p < stance: return A * (1 - 2 * p / stance), 0, 0
    k = (p - stance) / (1 - stance); return A * (2 * ease(k) - 1), up * np.sin(np.pi * k), 30 * np.sin(2 * np.pi * k) * (1 - .4 * k)
def o_walk(p):  # a proud waddle, belly first
    zl, yl, al = step(p, .165, .58, .07); zr, yr, ar = step(p + .5, .165, .58, .07); s = wave(p, 1, -.04); b = wave(p, 2, .1)
    return dict(root=(.045 * s, -.055 + .012 * b, 0), rot=(-3, 8 * wave(p, 1, .25), -6 * s), chest=(-4, -12 * wave(p, 1, .25), 7 * s), head=(3, 5 * wave(p, 1, .25), -3 * s), gut=(3 * b, 0, 6 * wave(p, 1, -.15)),
        footL=(0, yl, zl), fpL=al, footR=(0, yr, zr), fpR=ar, handL=HANG + (.02, .02, -.20 * wave(p, 1, .25)), handR=HANG + (.02, .02, .20 * wave(p, 1, .25)), ears=8 * b, hatr=(3 * b, 0, 4 * s))
def o_run(p):  # tiny panicked scuttle, arms in the air
    zl, yl, al = step(p, .20, .36, .13); zr, yr, ar = step(p + .5, .20, .36, .13); b = wave(p, 2, .1)
    return dict(root=(0, -.045 + .02 * b, 0), rot=(10, 10 * wave(p, 1, .25), -5 * wave(p, 1)), chest=(2, -14 * wave(p, 1, .25), 0), head=(-10, 0, 6 * wave(p, 1)), gut=(9 * b, 0, 0), jaw=.6 + .2 * b, brow=.03,
        footL=(0, yl, zl), fpL=al, footR=(0, yr, zr), fpR=ar, handL=(.50, .52 + .06 * wave(p, 1), .05), handR=(.50, .52 - .06 * wave(p, 1), .05), elbowL=(1, -.5, 0), elbowR=(1, -.5, 0), wristL=(0, 0, 30 * b), wristR=(0, 0, -30 * b), ears=16 * b, hatr=(8 * b, 0, 0), hat=(0, .03 + .03 * b, 0))
def seated(t, k=1.):  # k: how far down he is
    return dict(root=(0, -.375 * k, -.05 * k), rot=(-10 * k, 0, 0), footL=(.06 * k, .02 * k, .33 * k), footR=(.06 * k, .02 * k, .33 * k), fpL=-55 * k, fpR=-55 * k)
def o_sit(t):
    a = wave(t, .5); return dict(seated(t), chest=(8, 0, 0), head=(4, 0, 3 * a), handL=(.27, -.20, .33), handR=(.27, -.20, .33), fpL=-55 + 9 * a, fpR=-55 - 9 * a, fyL=16, fyR=16, ears=3 * a)
def o_sleep(t):  # flat on his back, belly to the sky
    b = wave(t, .25, -.25); return dict(root=(0, -.33, .15), rot=(-86, 0, 0), air=1, footL=(.07, .05, .03), footR=(.07, .05, .03), fpL=8, fpR=-4, fyL=28, fyR=28, head=(12, 14, 0), jaw=.35 + .35 * b, eye=1, brow=.01,
        belly=.03 + .055 * b, handL=(.24, -.14, .34 + .03 * b), handR=(.52, .12, -.10), elbowR=(1, 0, .2), hat=(0, -.12, .20), hatr=(45, 0, 0), ears=6 * b)
def o_held(t):  # tantrum
    a, b = wave(t, 2), wave(t, 2, .5); c = wave(t, 1)
    return dict(root=(0, .03 * wave(t, 4), 0), rot=(6, 0, 7 * c), chest=(0, 12 * c, 0), head=(-8, 0, -14 * a), jaw=.75 + .25 * wave(t, 4), browr=0, brow=-.02, eye=.25, air=1,
        handL=(.52, .30 + .24 * a, .14), handR=(.52, .30 + .24 * b, .14), elbowL=(1, -.4, 0), elbowR=(1, -.4, 0), footL=(.04, .10 + .07 * a, .13 * a), footR=(.04, .10 + .07 * b, .13 * b), fpL=25, fpR=25, gut=(6 * wave(t, 4), 0, 8 * a), ears=18 * a, hat=(0, .03 + .03 * wave(t, 4), 0))
def o_fall(t):
    a, b = wave(t, 3), wave(t, 3, .25); return dict(rot=(25, 0, 6 * a), head=(-22, 0, 0), jaw=1, brow=.045, air=1, handL=(.52, .42 + .13 * a, .05 + .1 * b), handR=(.52, .42 - .13 * a, .05 - .1 * b), elbowL=(1, -.4, 0), elbowR=(1, -.4, 0),
        footL=(.05, .08, .12 * a), footR=(.05, .08, -.12 * a), fpL=30, fpR=30, hat=(0, .20 + .03 * b, 0), hatr=(0, 0, 9 * a), ears=26, gut=(-8, 0, 5 * a))
PRONE = dict(root=(0, -.27, -.25), rot=(88, 0, 0))
def splat(t, down, up):
    """Face down from `down`, back on his feet after `up`."""
    k = keys(t, down - .28, 0, down, 1, up, 1, up + .45, .45, up + 1.0, 0); bounce = .10 * np.sin(np.pi * np.clip((t - down) / .22, 0, 1)); tw = during(t, down + .3, up, .1)
    kick = max(0, wave(t, 1.4)) * tw; air = float(ease(k * 1.6))
    return dict(root=np.array(PRONE["root"]) * k + (0, bounce, 0), rot=(88 * k, 0, 0), air=air, head=(-14 * k, 12 * tw * wave(t, .5), 0), footL=(.05 * k, .02 * k + .10 * kick, -.06 * k - .10 * kick), footR=(.05 * k, .02 * k, -.06 * k), fpL=50 * k ** 3, fpR=50 * k ** 3,
        handL=HANG + (np.array((.55, .40, .10)) - HANG) * min(1, k * 1.4), handR=HANG + (np.array((.55, .40, .10)) - HANG) * min(1, k * 1.4), elbowL=(1, -.2, 0), elbowR=(1, -.2, 0), eye=keys(t, down - .1, 0, down, 1, up - .1, 1, up + .5, .45, up + 1, 0),
        hat=(0, keys(t, down - .1, 0, down + .15, .26, down + .5, .02, up, .02, up + .6, 0), 0), gut=(10 * wave(t, 5) * during(t, down, down + .5, .1), 0, 0), curlL=0, curlR=0)
def o_land(t):  # splat, twitch, dizzy, dignity
    o = splat(max(t, .01), 0, 1.7); z = during(t, 2.6, 4.3, .3)
    return dict(o, head=np.array(o["head"]) + (8 * z * wave(t, .9, .25), 0, 14 * z * wave(t, .9)), chest=(0, 0, 7 * z * wave(t, .9, .1)), root=np.array(o["root"]) + (.04 * z * wave(t, .9), -.01, 0), eye=max(float(o["eye"]), .5 * z), jaw=.3 * z)
def o_pet(t):  # bashful giggle, one toe drawing circles
    k = during(t, 0, 3, .4); a = wave(t, .7); g = wave(t, 6) * during(t, .9, 2.5)
    return dict(root=(-.05 * k, -.02 + .008 * g, 0), rot=(0, 10 * k * a, 3 * k), chest=(6 * k, 10 * k * a, 0), head=(12 * k + 2 * g, -8 * k, 13 * k * a), jaw=.22 * k + .1 * abs(g), eye=.62 * k, brow=.028 * k, ears=9 * g - 8 * k,
        handL=HANG + (np.array((.10, -.17, .41)) - HANG) * k, handR=HANG + (np.array((.10, -.14, .44)) - HANG) * k, footL=(.03 * k, .035 * k, (.09 + .05 * wave(t, 1)) * k), fpL=38 * k, fyL=12 + 28 * k * wave(t, 1, .25), gut=(3 * g, 0, 0))
def o_wake(t):  # sits up, monster yawn, stretch
    k = keys(t, 0, 1, .3, 1, 1.1, 0); y = during(t, 1.2, 2.9, .5); d = seated(t, k); return dict(d, chest=(-14 * y, 0, 5 * y * wave(t, 1.5)), head=(-16 * y, 0, 0), jaw=1.1 * y, eye=keys(t, 0, 1, .4, .3, 1.2, .3, 1.7, 1, 2.6, 1, 3.1, 0), brow=.03 * y, belly=.05 * y,
        handL=HANG + (np.array((.42, .66, -.02)) - HANG) * y, handR=HANG + (np.array((.36, .68, .02)) - HANG) * y, elbowL=(1, -.3, -.3), elbowR=(1, -.3, -.3), hat=(0, .03 * y, 0), curlL=25 + 40 * y, curlR=25 + 40 * y, ears=-12 * y)

def o_show(t):  # the big number: sidestep, disco, spin, hat toss, bow
    k = during(t, 0, 7.2, .3); b = abs(wave(t, 1)); s = wave(t, .5); A = during(t, 0, 2.2, .25); B = during(t, 2.0, 4.2, .25); C = during(t, 4.0, 6.2, .25); bow = during(t, 7.0, 8.6, .4)
    side = wave(t, 1); l = HANG + A * (np.array((.50, .22 + .18 * side, .20)) - HANG) + B * (np.array((.50, .56, .08) if s > 0 else (.26, -.16, .34)) - HANG) + C * (np.array((.40, .60, .12)) - HANG)
    r = HANG + A * (np.array((.50, .22 - .18 * side, .20)) - HANG) + B * (np.array((.26, -.16, .34) if s > 0 else (.50, .56, .08)) - HANG) + C * (np.array((.40, .60, .12)) - HANG) + bow * (np.array((.14, -.10, .40)) - HANG)
    if B > 0:  # ease the disco arm over instead of snapping
        m = .5 + .5 * np.tanh(4 * s); up, dn = np.array((.50, .56, .08)), np.array((.26, -.16, .34)); l += B * ((dn + (up - dn) * m) - (up if s > 0 else dn)); r += B * ((up + (dn - up) * m) - (dn if s > 0 else up))
    h = np.clip((t - 4.7) / 1.5, 0, 1); toss = 4 * h * (1 - h); hop = .16 * np.sin(np.pi * np.clip((t - 4.35) / .5, 0, 1))
    return dict(root=(.09 * k * side * (1 - C), -.045 * k - .035 * k * b + hop, 0), rot=(0, 0, -7 * k * side * (1 - C)), chest=(-10 * C, 14 * B * s, 10 * k * side * (1 - C)), spine=(46 * bow, 0, 0), head=(-30 * C * (1 - h * .4) + 10 * bow, 0, 11 * (A + B) * side), handL=l, handR=r, elbowL=(1, -.4, -.1), elbowR=(1, -.4, -.1),
        yaw=keys(t, 4.15, 0, 4.95, 360), footL=(0, max(0, .07 * side) * k * (1 - C), 0), footR=(0, max(0, -.07 * side) * k * (1 - C), 0), gut=(8 * k * wave(t, 2), 0, 14 * k * wave(t, 1, -.12)), jaw=(.45 + .3 * b) * k, brow=.03 * k, eye=.9 * bow, ears=14 * k * wave(t, 2), hat=(0, .62 * toss, 0), hatr=(720 * h, 0, 0))
def o_drum(t):  # belly solo, faster and faster, then ta-da
    ph = 1.6 * t + .42 * t * t; k = during(t, .1, 4.0, .3); a, b = np.sin(2 * np.pi * ph), -np.sin(2 * np.pi * ph); hit = abs(np.cos(2 * np.pi * ph)); f = during(t, 4.0, 5.5, .22)
    hand = lambda x: np.array((.17, -.10 + .10 * max(0, x), .44 + .13 * max(0, x)))
    return dict(root=(0, -.03 * k - .02 * k * hit, 0), chest=(-8 * k - 10 * f, 7 * k * a, 0), head=(9 * k * (hit - .4) - 10 * f, 0, 9 * k * a), handL=HANG + k * (hand(a) - HANG) + f * (np.array((.50, .52, .12)) - HANG), handR=HANG + k * (hand(b) - HANG) + f * (np.array((.50, .52, .12)) - HANG), elbowL=(1, -.3, -.2), elbowR=(1, -.3, -.2),
        belly=.035 * k * hit, gut=(9 * k * wave(ph, 2), 0, 9 * k * a), jaw=.3 * k + 1.0 * f, eye=.55 * k, brow=.04 * f, ears=12 * k * a, hat=(0, .03 * k * hit + .10 * f * abs(wave(t, 1.5)), 0), footR=(0, .03 * k * max(0, a), 0), fpR=-14 * k * max(0, a))
def o_dance(t):  # noodle arms and hips
    k = during(t, 0, 5.6, .35); a, c = wave(t, 1), wave(t, 1, .25); b = wave(t, 2)
    arm = lambda p: np.array((.48, .18 + .26 * wave(t, 1, p), .16 + .12 * wave(t, 1, p + .25)))
    return dict(root=(.08 * k * a, -.06 * k + .025 * k * b, 0), rot=(0, 18 * k * c, -9 * k * a), spine=(0, 0, 9 * k * a), chest=(0, -20 * k * c, 8 * k * a), head=(6 * k * b, 0, -14 * k * a), handL=HANG + k * (arm(0) - HANG), handR=HANG + k * (arm(.5) - HANG), wristL=(0, 0, 40 * k * c), wristR=(0, 0, -40 * k * c), elbowL=(1, -.3, 0), elbowR=(1, -.3, 0),
        yaw=keys(t, 2.4, 0, 3.4, 360), footL=(.02 * k, .06 * k * max(0, a), 0), footR=(.02 * k, .06 * k * max(0, -a), 0), gut=(9 * k * b, 0, 16 * k * wave(t, 1, -.15)), jaw=.35 * k, eye=.7 * k, brow=.02 * k + .015 * k * b, ears=15 * k * b, hatr=(0, 0, 9 * k * a))
def o_guitar(t):  # air guitar, windmill, knee drop
    k = during(t, 0, 5.4, .35); st = wave(t, 4); bang = wave(t, 2); m = during(t, 2.6, 3.7, .15); th = -2 * np.pi * 2 * (t - 2.6) / 1.1; kn = during(t, 3.8, 5.2, .25)
    r = np.array((.17 + .04 * st, -.10 + .08 * st, .43)); r = r + m * (np.array((.42 + .1 * np.cos(th), .20 + .38 * np.sin(th), .22 + .12 * np.cos(th))) - r)
    return dict(root=(0, -.05 * k - .20 * kn, .06 * kn), rot=(-20 * kn, 0, 0), spine=(-6 * k, 0, 0), chest=(-4 * k, -14 * k, 6 * k), head=(17 * k * bang * (1 - kn) - 22 * kn, 0, 6 * k * st * kn), handL=HANG + k * (np.array((.50, .16 + .03 * wave(t, 1.5), .26)) - HANG), handR=HANG + k * (r - HANG), curlL=25 + 45 * k, elbowR=(1, -.2, -.2), elbowL=(.6, -1, 0),
        footL=(.08 * k, 0, .05 * k), footR=(.08 * k, .045 * kn, -.05 * k - .10 * kn), fpR=45 * kn, gut=(7 * k * bang, 0, 5 * k * st), jaw=(.5 + .4 * kn) * k, eye=.85 * k, brow=-.012 * k, ears=14 * k * bang, hat=(0, .035 * k * abs(bang), 0), hatr=(6 * k * bang, 0, 0))
def o_flex(t):  # behold! ... ow, my back
    a = during(t, .1, 2.7, .3); p = wave(t, 1.3) * a; c = keys(t, 2.75, 0, 2.9, 1, 5.2, 1, 5.9, 0); tr = wave(t, 11) * during(t, 2.9, 4.0, .1); sh = wave(t, 1.4) * during(t, 4.1, 5.3)
    up = np.array((.52, .40 + .02 * p, .06)); back = np.array((.20, -.22, -.24))
    return dict(root=(.01 * tr + .02 * sh, -.02 * a - .07 * c, 0), rot=(12 * c, 0, 3 * sh), spine=(34 * c, 0, 0), chest=(-12 * a + 10 * c, 12 * p, 0), head=(-6 * a - 42 * c, 22 * p, 0), handL=HANG + a * (up - HANG) + c * (np.array((.24, -.32, .30)) - HANG), handR=HANG + a * (up - HANG) + c * (back - HANG), elbowL=(1, -.25 - .5 * c, -.1), elbowR=(1, -.25, -.3), curlL=25 + 50 * a, curlR=25 + 50 * a,
        belly=-.05 * a, jaw=.25 * a + (.8 + .2 * tr) * c, eye=.45 * a, brow=(.022 * abs(p)) + .045 * c, ears=6 * p - 18 * c, footL=(.04 * a, .03 * max(0, sh), 0), footR=(.04 * a, .03 * max(0, -sh), 0), hat=(0, .10 * during(t, 2.78, 3.05, .12), 0))
def o_burp(t):  # inflates, lets go, ends up on his bottom
    f = keys(t, .2, 0, 1.5, 1, 1.62, 1, 1.8, 0); q_ = wave(t, 7) * f; j = during(t, 1.6, 2.5, .1); s = keys(t, 1.65, 0, 2.05, 1, 3.8, 1, 4.6, 0); o = seated(t, s); hop = .20 * np.sin(np.pi * np.clip((t - 1.65) / .4, 0, 1)); g = wave(t, 5) * during(t, 2.7, 3.8)
    return dict(o, root=np.array(o["root"]) + (.006 * q_, hop, -.12 * s), air=.8 * during(t, 1.65, 2.05, .1), chest=(-9 * f - 12 * j + 9 * s, 0, 0), head=(-6 * f - 14 * j + 3 * g, 0, 6 * during(t, 2.6, 3.8) * wave(t, .8)), belly=.12 * f + .012 * g, gut=(6 * q_ + 5 * g, 0, 12 * j * wave(t, 6)), jaw=1.25 * j + .3 * abs(g), eye=.4 * f + .9 * j * (t < 2.4) + .6 * during(t, 2.7, 3.8), brow=.035 * f,
        handL=HANG + f * (np.array((.30, -.16, .36)) - HANG) + s * (np.array((.36, -.24, .10)) - HANG) * (1 - f), handR=HANG + f * (np.array((.30, -.16, .36)) - HANG) + s * (np.array((.13, .26, .40)) - HANG) * during(t, 2.5, 3.8), hat=(0, .14 * during(t, 1.62, 2.1, .15), 0), ears=20 * j + 4 * g)
def o_toot(t):  # squat, strain, LAUNCH, innocence
    c = during(t, .15, 1.45, .3); tr = wave(t, 12) * c; h = np.clip((t - 1.4) / 1.0, 0, 1); y = .62 * 4 * h * (1 - h); fl = during(t, 1.4, 2.4, .1); la = during(t, 2.35, 2.75, .13); w = during(t, 3.0, 4.6, .25)
    return dict(root=(.006 * tr, -.13 * c - .12 * la + y, -.05 * c), rot=(14 * c + 10 * fl, 0, 8 * fl * wave(t, 2)), chest=(10 * c, 0, 0), head=(-18 * c - 14 * fl, keys(t, 2.8, 0, 3.0, 48, 3.5, 48, 3.75, -20, 4.4, -20, 4.8, 0), 0), air=fl, footL=(.05, .05 * fl, .10 * fl * wave(t, 3)), footR=(.05, .05 * fl, -.10 * fl * wave(t, 3)), fpL=30 * fl, fpR=30 * fl,
        handL=HANG + c * (np.array((.27, -.22, .30)) - HANG) + fl * (np.array((.52, .40 + .12 * wave(t, 3), .06)) - HANG) + w * (np.array((.40, -.14, -.20 + .09 * wave(t, 3))) - HANG), handR=HANG + c * (np.array((.27, -.22, .30)) - HANG) + fl * (np.array((.52, .40 - .12 * wave(t, 3), .06)) - HANG), elbowL=(1, -.3, -.4), elbowR=(1, -.3, -.4), wristL=(40 * w * wave(t, 3), 0, 0),
        eye=.9 * c * (t < 1.4) + .5 * w, brow=-.02 * c + .05 * fl + .03 * w, jaw=.12 * c + 1.1 * fl + .08 * w, belly=.04 * c, gut=(5 * tr, 0, 0), ears=-14 * c + 22 * fl, hat=(0, .16 * during(t, 1.95, 2.5, .25), 0))
def o_scratch(t):  # the itch, the sniff, the regret
    a = during(t, .1, 2.3, .3); r = wave(t, 5) * a; n = during(t, 2.4, 3.5, .3); ew = during(t, 3.45, 5.0, .15); s = wave(t, 5) * ew
    nose = np.array((.10, .36, .42)); away = np.array((.52, .10, .30))
    return dict(root=(.02 * a, -.02 * a, .04 * a), rot=(8 * a, 0, 0), yaw=85 * a, spine=(4 * a, 0, 0), chest=(0, -10 * a, 0), head=(-6 * a + 10 * n - 14 * ew, 26 * ew + 10 * s, 8 * a), handR=HANG + a * (np.array((.21, -.36 + .035 * r, -.27)) - HANG) + n * (nose - HANG) + ew * (away + (.03 * s, .05 * s, 0) - HANG), elbowR=(1, -.1, -.3), curlR=25 + 25 * r,
        eye=.6 * a + .35 * n + 1.0 * ew * (t < 4.2), jaw=.25 * a + 1.1 * ew, brow=.02 * a + .035 * n - .015 * ew, gut=(5 * r, 0, 5 * r), footL=(0, .02 * a * max(0, r), 0), ears=5 * r + 20 * ew, belly=.03 * n * abs(wave(t, 2)))
def o_sneeze(t):  # ah... ah... CHOO, and the hat comes back by itself
    i = keys(t, .2, 0, .7, .5, .9, .3, 1.4, .8, 1.55, .6, 2.0, 1, 2.15, 1, 2.25, 0); c = keys(t, 2.15, 0, 2.27, 1, 2.6, .9, 3.2, 0); h = np.clip((t - 2.2) / 1.5, 0, 1); y = .78 * 4 * h * (1 - h); lk = during(t, 2.75, 3.75, .3)
    land = during(t, 3.68, 3.95, .12)
    return dict(root=(0, -.08 * c - .03 * land, -.02 * i), rot=(-5 * i + 10 * c, 0, 0), spine=(-6 * i + 24 * c, 0, 0), chest=(-10 * i + 16 * c, 0, 0), head=(-20 * i + 24 * c - 30 * lk + 8 * land, 0, 0), jaw=.9 * i + .5 * c + .4 * lk, eye=.75 * i + 1.0 * c * (t < 2.7), brow=.04 * i - .015 * c + .04 * lk, belly=.07 * i,
        handL=HANG + i * (np.array((.42, -.02, .22)) - HANG) + c * (np.array((.48, -.05, -.22)) - HANG), handR=HANG + i * (np.array((.42, -.02, .22)) - HANG) + c * (np.array((.48, -.05, -.22)) - HANG), hat=(0, y, 0), hatr=(360 * h, 0, 0), ears=-10 * i + 28 * c, gut=(10 * wave(t, 5) * during(t, 2.2, 2.9, .1), 0, 0))
def o_trip(t):  # strolling, whistling, floor
    w = during(t, 0, 1.1, .2); o = splat(t, 1.45, 2.9); fl = during(t, .95, 1.5, .12); lk = during(t, 3.9, 5.2, .25)
    return dict(o, root=np.array(o["root"]) + (0, -.03 * w + .012 * w * wave(t, 3), 0), footL=np.array(o["footL"]) + (0, .06 * w * max(0, wave(t, 1.5)), 0), footR=np.array(o["footR"]) + (0, .06 * w * max(0, -wave(t, 1.5)), 0), head=np.array(o["head"]) + (-10 * w, keys(t, 3.9, 0, 4.1, 40, 4.5, 40, 4.75, -40, 5.1, -40, 5.4, 0), 0),
        handL=np.array(o["handL"]) + (0, .12 * fl + .03 * w, .12 * w * wave(t, 1.5) + .15 * fl), handR=np.array(o["handR"]) + (0, .12 * fl + .03 * w, -.12 * w * wave(t, 1.5) + .15 * fl), jaw=.9 * fl + .12 * w, brow=.045 * fl + .03 * lk + .02 * w)
def o_pick(t):  # digging for treasure
    n = during(t, .1, 2.5, .35); r = wave(t, 2.5) * n; e = during(t, 2.55, 3.7, .3); f = during(t, 3.75, 4.15, .1)
    return dict(head=(-8 * n + 8 * e, -4 * n + 12 * e, 9 * r), handL=HANG + n * (np.array((.13, .33 + .012 * r, .43)) - HANG) + e * (np.array((.26, .26, .46)) - HANG) + f * (np.array((.50, .16, .40)) - HANG), wristL=(0, 20 * r, 0), curlL=25 - 25 * n, elbowL=(1, -.3, 0), eye=.5 * n * (r > -.9), jaw=.2 * n + .35 * during(t, 2.9, 3.7), brow=.02 * n + .035 * e,
        chest=(0, 0, 3 * r), ears=6 * r - 6 * e, gut=(3 * r, 0, 0), root=(0, -.015 * n, 0))

# name: (motion, seconds, loops, side to face, chance when left alone, chance when tapped, cues); the first nine have fixed jobs in rottie.c
GAGS = dict(
    idle=(o_idle, 4, 1, 26, 0, 0, []),
    sit=(o_sit, 4, 1, 34, 0, 0, []),
    sleep=(o_sleep, 4, 1, 68, 0, 0, cues(BUBBLE, NOSE, .9) + cues(ZED, CROWN, 1.6, 2.4, 3.2)),
    held=(o_held, 1, 1, 24, 0, 0, cues(DROP, CROWN, .2, .7)),
    fall=(o_fall, 1, 1, 40, 0, 0, []),
    land=(o_land, 4.6, 0, 58, 0, 0, cues(DUST, TOES, .02, .04, .06, .08) + cues(STAR, CROWN, *every(.4, 4.0, .28))),
    pet=(o_pet, 3, 0, 20, 0, 0, cues(HEART, CROWN, .7, 1.2, 1.7, 2.2)),
    wake=(o_wake, 3.4, 0, 30, 0, 0, []),
    show=(o_show, 9, 0, 14, .3, 0, cues(NOTE, CROWN, *every(.3, 6.5, .55)) + cues(STAR, CROWN, *every(6.2, 7.0, .15))),
    drum=(o_drum, 5.8, 0, 22, 1, 1, cues(NOTE, GUT, *every(.4, 4, .32)) + cues(STAR, CROWN, 4.1, 4.2, 4.3, 4.4)),
    dance=(o_dance, 6, 0, 16, 1, 1, cues(NOTE, CROWN, *every(.3, 5.3, .5))),
    guitar=(o_guitar, 5.8, 0, 26, 1, 1, cues(NOTE, GUT, *every(.3, 5.2, .3))),
    flex=(o_flex, 6.2, 0, 16, .8, 1, cues(STAR, CROWN, *every(3.0, 4.6, .3)) + cues(DROP, CROWN, 4.3, 4.7, 5.1)),
    burp=(o_burp, 5, 0, 42, .9, 1, cues(PUFF, MOUTH, *every(1.62, 2.4, .07)) + cues(DUST, TOES, 2.05, 2.08, 2.11)),
    toot=(o_toot, 5.2, 0, 56, .9, 1, cues(PUFF, REAR, *every(1.36, 1.95, .05)) + cues(PUFF, REAR, 2.9, 3.1) + cues(DROP, CROWN, .6, .9, 1.2) + cues(DUST, TOES, 2.4, 2.43, 2.46)),
    scratch=(o_scratch, 5.4, 0, 60, 1.2, 0, cues(PUFF, (18, (-.80, -.34, .03)), 2.8, 3.1, 3.4, 3.8)),
    sneeze=(o_sneeze, 4.4, 0, 40, 1.2, 0, cues(DROP, MOUTH, *every(2.17, 2.36, .012)) + cues(PUFF, MOUTH, 2.2, 2.24, 2.28)),
    trip=(o_trip, 5.8, 0, 62, 1, 0, cues(NOTE, MOUTH, .2, .6) + cues(DUST, TOES, 1.45, 1.47, 1.49, 1.51) + cues(STAR, CROWN, *every(1.8, 4.0, .28))),
    pick=(o_pick, 4.6, 0, 26, .8, .5, cues(DROP, (14, (.80, -.32, .03)), 3.85)))

def ogre_gags(gags=GAGS):
    head, events, frames = b"", b"", b""; n = 0
    for name, (fn, dur, loop, yaw, wander, trick, cue) in gags.items():
        nf = int(dur * 30); q, r, x = map(np.array, zip(*(ogre_pose(fn(i * dur / (nf if loop else nf - 1))) for i in range(nf)))); cue = sorted(cue)
        head += struct.pack("<16si4f3i", name.encode(), nf, dur, yaw, wander, trick, loop, n, len(cue)); n += len(cue)
        for t, kind, bone, at in cue: events += struct.pack("<f2i3f", t, kind, bone, *at)
        frames += q.astype("<f4").tobytes() + r.astype("<f4").tobytes() + x.astype("<f4").tobytes()
    return struct.pack("<4s2i", b"GAGS", len(gags), n) + head + events + frames

def surface(f, lo, hi, h, target):
    """Mesh the zero level of f, reduced to about `target` triangles, with normals from its gradient."""
    import meshoptimizer as mo
    from skimage.measure import marching_cubes
    ax = [np.arange(a, b, h) for a, b in zip(lo, hi)]; g = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    val = np.concatenate([f(c) for c in np.array_split(g, 40)]).reshape([len(a) for a in ax])
    v, t, _, _ = marching_cubes(val, 0, spacing=(h,) * 3); v = (v + lo).astype("f4").copy(order="C"); t = t.astype("u4").ravel().copy(); d = np.zeros_like(t)
    n = mo.simplify(d, t, v, target_index_count=target * 3, target_error=1.0); used, t = np.unique(d[:n], return_inverse=True); v = v[used].astype(float); t = t.reshape(-1, 3)
    nrm = np.stack([f(v + e) - f(v - e) for e in np.eye(3) * .004], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    return v, t[:, ::-1] if (fn * nrm[t].sum(1)).sum() < 0 else t, nrm

def unwrap(V, F, S):
    import xatlas
    a = xatlas.Atlas(); a.add_mesh(V.astype("f4"), F.astype("u4")); po = xatlas.PackOptions(); po.resolution = S; po.padding = 4; a.generate(xatlas.ChartOptions(), po)
    vm, F2, uv = a[0]; return vm, F2.astype(int), uv * (a.width, a.height) / max(a.width, a.height)

def ell(c, r, rot=(0, 0, 0)):
    M, c, r = eul(*rot), np.array(c), np.array(r)
    def f(p): u = (p - c) @ M; a = np.linalg.norm(u / r, axis=1); return a * (a - 1) / (np.linalg.norm(u / r ** 2, axis=1) + 1e-9)
    return f
def cap(a, b, ra, rb=None):
    a, b = np.array(a), np.array(b); rb = ra if rb is None else rb
    def f(p): t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) - ra - (rb - ra) * t
    return f

def ogre_parts():
    """(bone, colour name, distance function, blend radius) for every lump of him."""
    B = [(0, "skin", ell((0, -.33, -.01), (.235, .17, .20)), .05), (1, "skin", ell((0, -.10, -.01), (.27, .25, .21)), .06), (BELLY, "belly", ell((0, -.13, .10), (.295, .265, .275)), .06),
         (2, "skin", ell((0, .13, -.01), (.285, .18, .185)), .07), (3, "skin", cap((0, .20, 0), (0, .36, .02), .16, .14), .06),
         (5, "skin", ell((0, .56, .02), (.225, .235, .205)), .05), (5, "skin", ell((0, .455, .07), (.235, .125, .195)), .05), (BROW, "hair", ell((.092, .722, .195), (.070, .016, .026), (0, 14, -13)), .008), (BROW, "hair", ell((-.092, .722, .195), (.070, .016, .026), (0, -14, 13)), .008),
         (5, "eye", ell((.088, .635, .178), (.064, .066, .060)), .008), (5, "eye", ell((-.088, .635, .178), (.064, .066, .060)), .008),
         (5, "nose", ell((0, .553, .285), (.076, .062, .110), (12, 0, 0)), .025), (5, "nose", ell((.052, .535, .255), (.045, .040, .055)), .02), (5, "nose", ell((-.052, .535, .255), (.045, .040, .055)), .02),
         (JAW, "tusk", cap((-.105, .375, .235), (-.118, .455, .262), .021, .007), .004), (JAW, "tusk", cap((.07, .375, .245), (.07, .408, .248), .016, .011), .004),
         (5, "hair", cap((0, .77, .0), (.03, .85, .02), .022, .012), .02), (5, "hair", cap((.03, .85, .02), (.0, .885, .05), .012, .005), .01),
         (2, "stalk", cap((.20, .28, -.06), (.23, .40, -.07), .022), .02), (2, "shroom", ell((.235, .41, -.07), (.075, .042, .075), (0, 0, -14)), .004), (2, "stalk", cap((.28, .25, -.02), (.33, .325, -.02), .015), .02), (2, "shroom", ell((.333, .335, -.02), (.047, .029, .047), (0, 0, -25)), .004),
         (2, "stalk", cap((-.23, .27, -.08), (-.26, .36, -.09), .017), .02), (2, "shroom", ell((-.263, .37, -.09), (.055, .034, .055), (0, 0, 16)), .004)]
    for s, a, l, e in ((1, 11, 19, 6), (-1, 15, 23, 7)):
        m = lambda x, y, z: (x * s, y, z)
        B += [(e, "skin", ell(m(.325, .515, -.01), (.145, .050, .024), (0, 0, -20 * s)), .025), (e, "earhole", ell(m(.31, .522, .012), (.090, .026, .012), (0, 0, -20 * s)), .004),
              (a, "skin", cap(OJ[a], OJ[a + 1], .098, .076), .05), (a + 1, "skin", cap(OJ[a + 1], OJ[a + 2], .076, .078), .03), (a + 2, "skin", ell(m(.725, -.225, .015), (.082, .072, .050), (0, 0, -45 * s)), .03)]
        for z, x, y in ((-.045, .815, -.335), (.012, .835, -.345), (.066, .815, -.325)): B.append((a + 3, "skin", cap(m(.745, -.245, .012 + (z - .012) * .7), m(x, y, z), .030, .026), .012))
        B += [(a + 2, "skin", cap(m(.69, -.20, .045), m(.685, -.275, .098), .028, .024), .018), (l, "skin", cap(OJ[l], OJ[l + 1], .118, .092), .05), (l + 1, "skin", cap(OJ[l + 1], OJ[l + 2], .088, .072), .03),
              (l + 2, "skin", ell(m(.175, -.808, .045), (.092, .056, .125)), .03)]
        for x, z, r in ((.115, .155, .040), (.182, .172, .043), (.242, .145, .036)): B.append((l + 3, "skin", ell(m(x, -.822, z), (r, .042, .050)), .012))
    H = [(HAT, "hat", ell((0, .845, .02), (.118, .105, .118)), .01), (HAT, "hat", ell((0, .785, .02), (.185, .016, .185)), .01), (HAT, "band", ell((0, .808, .02), (.125, .024, .125)), .004)]
    return B, H

def mouth(p):  # signed angle below the smile line, in degrees; it hinges at the jaw joint
    return np.degrees(np.arctan2(OJ[JAW][1] + 1.3 * p[:, 0] ** 2 - p[:, 1], np.maximum(p[:, 2], .02))) - 11
def sculpt(parts, p, body):
    d = None
    for _, _, f, k in parts:
        e = f(p)
        if d is None: d = e; continue
        h = np.maximum(k - abs(d - e), 0) / k; d = np.minimum(d, e) - h * h * k * .25
    if body:
        gap = (abs(mouth(p)) - JAW_REST / 2) * np.pi / 180 * np.maximum(p[:, 2], .02); cut = np.maximum.reduce([gap, abs(p[:, 0]) - .165, .10 - p[:, 2], .27 - p[:, 1]])
        teeth = np.minimum.reduce([f(p) for _, c, f, _ in parts if c in ("tusk", "nose")]); d = np.minimum(np.maximum(d, -cut), teeth)
        for s in (1, -1): d = np.maximum(d, .017 - np.linalg.norm((p - (.038 * s, .500, .335)) * (1, 1, .8), axis=1))
        d = np.maximum(d, .020 - np.linalg.norm((p - (0, -.15, .378)) * (1, .8, .7), axis=1))
    return d

def grumbo():
    body, hat = ogre_parts(); Vs, Ns, Fs, ws, count = [], [], [], [], 0
    for parts, lo, hi, h, target in ((body, (-.92, -.90, -.36), (.92, .92, .50), .0095, 27000), (hat, (-.22, .74, -.20), (.22, .98, .24), .008, 3000)):
        v, t, nrm = surface(lambda p: sculpt(parts, p, parts is body), lo, hi, h, target)
        # weights: every lump pulls on the skin near it, so joints blend by themselves
        D = np.full((len(v), NB), 9.0)
        for b, _, fd, _ in parts: D[:, b] = np.minimum(D[:, b], fd(v))
        w = np.exp(-(D - D.min(1, keepdims=True)) / .022); w[w < .02] = 0
        if parts is body:
            rigid = np.minimum(D[:, BROW], np.minimum.reduce([fd(v) for _, c, fd, _ in parts if c == "tusk"]))
            m = mouth(v); soft = np.where(abs(v[:, 0]) < .16, .5, 9.0); j = ease((m + soft) / (2 * soft)) * ease((v[:, 2] + .01) / .10) * ease((v[:, 1] - .25) / .08); keep = rigid > .004
            move = w[:, 5] + w[:, JAW]; w[:, JAW] = np.where(keep, move * j, w[:, JAW]); w[:, 5] = np.where(keep, move * (1 - j), w[:, 5])
            for c, b in (("tusk", JAW), ("eye", 5)):
                on = np.minimum.reduce([fd(v) for _, k, fd, _ in parts if k == c]) < .003; w[on] = 0; w[on, b] = 1
        w /= w.sum(1, keepdims=True); Vs.append(v); Ns.append(nrm); Fs.append(t + count); ws.append(w); count += len(v)
    V, N, F, w = np.concatenate(Vs), np.concatenate(Ns), np.concatenate(Fs), np.concatenate(ws); first_hat = len(Vs[0])
    S = 1280; vm, F2, uv = unwrap(V, F, S)

    # paint
    col = np.zeros((S, S, 3), "u1"); done = np.zeros((S, S), bool); rng = np.random.default_rng(3); on_hat = vm[F2[:, 0]] >= first_hat
    P = dict(skin=(112, 100, 158), belly=(158, 146, 190), nose=(158, 104, 158), eye=(200, 198, 186), hair=(52, 36, 48), tusk=(236, 222, 180), stalk=(222, 208, 176), shroom=(214, 122, 44), earhole=(150, 92, 140), hat=(58, 54, 62), band=(196, 150, 48))
    for parts, sel in ((body, ~on_hat), (hat, on_hat)):
        p, dst = texels(V[vm][F2[sel]], uv[F2[sel]] * S, S); dist = np.stack([f(p) for _, _, f, _ in parts], 1); tone = np.array([P[c] for _, c, _, _ in parts], float)
        k = np.exp(-(dist - dist.min(1, keepdims=True)) / .002); c = (k @ tone) / k.sum(1, keepdims=True)
        if parts is body:
            kind = np.array([c_ for _, c_, _, _ in parts])[dist.argmin(1)]; bone = np.array([b for b, *_ in parts])[dist.argmin(1)]; flesh = np.isin(kind, ["skin", "belly", "nose"]); x, y, z = p.T
            t = (ease((.27 - np.hypot(x, (y + .12) * 1.05)) / .12) * (z > .05) * np.isin(bone, [0, 1, 2, BELLY]))[:, None]; base = np.isin(bone, [0, 1, 2, BELLY]) & flesh  # pale belly
            c = np.where(base[:, None], np.array(P["skin"]) * (1 - t) + np.array(P["belly"]) * t, c)
            for q, r in zip(p[rng.choice(np.flatnonzero(flesh & (z < .12)), 70)], rng.uniform(.008, .022, 70)): c[flesh & (np.linalg.norm(p - q, axis=1) < r)] *= .84  # blotches
            c[(np.linalg.norm(p - (0, -.15, .378), axis=1) < .03) & flesh] *= .55; c[flesh & (z > .30) & (np.minimum(*(np.linalg.norm(p - (.038 * s, .500, .335), axis=1) for s in (1, -1))) < .024)] *= .4
            wear = np.isin(bone, [0, 1, BELLY, 19, 20, 23, 24]) & (y < -.27 - .10 * ease(z / .3)) & (y > -.60 + .012 * np.sin(np.arctan2(z, abs(x) - .16) * 7))  # tattered striped shorts
            c[wear] = np.where((np.floor(x[wear] / .045) % 2 == 0)[:, None], (206, 176, 96), (150, 62, 52)); c[wear & (y > -.305 - .10 * ease(z / .3))] = (92, 56, 38)
            m = mouth(p); inside = (abs(x) < .162) & (abs(m) < JAW_REST / 2 + .6) & (z > .085) & (y > .27) & (kind != "tusk") & (kind != "nose") & (dist.min(1) < -.004); c[inside] = (84, 22, 34); c[inside & (m > 4) & (abs(x) < .09)] = (186, 82, 92)
            for s in (1, -1):  # slightly cross-eyed
                e = (kind == "eye") & (x * s > 0); r = np.hypot(x - .080 * s, y - .628); c[e & (r < .034)] = (176, 122, 26); c[e & (r < .017)] = (14, 10, 12)
            cap_ = kind == "shroom"; dots = (np.sin(x * 95) * np.sin(z * 95 + 1) > .62); c[cap_ & dots] = (244, 226, 190)
            nail = np.isin(bone, [22, 26]) & (z > .185) & (y > -.835); c[nail] = (206, 190, 150)
        col[dst[:, 0], dst[:, 1]] = c.clip(0, 255); done[dst[:, 0], dst[:, 1]] = True
    col, = spread(~done, col); nrm = np.array([[[128, 128, 170]]], "u1")

    def cycle(fn, dur, speed, nf=32):
        q, r, _ = zip(*(ogre_pose(fn(i / nf)) for i in range(nf))); return dur, speed, np.array(q), np.array(r)
    clips = dict(walk=cycle(o_walk, .92, 2 * .165 / (.58 * .92)), run=cycle(o_run, .30, 2 * .20 / (.36 * .30)))
    write("grumbo", OGRE, V[vm], N[vm], uv, F2, w[vm], OJ, clips, col, nrm, OPARENT, ogre_gags())

FRONT, REAR = "frontUpr.{0} frontLwr.{0} frontHorselink.{0} frontFoot.{0}", "rearUpr.{0} rearLwr.{0} rearHorselink.{0} rearFoot.{0}"
RIGS = {
    "maine-coon-cat": dict(
        out="maine-coon", pet=CAT, scale=2.0, ruff=True, place={3: (0, .46, .33)}, fold=dict(spine_03=1, spine_07=1, spine_08=1, spine_04=2),
        src=["hips", "spine2", "chest", None, "neck2", "head", "ear.L_01", "ear.R_01", "tail1", "tail2", "tail3", *limbs(FRONT, REAR), "tail4"],
        clips=dict(sleep=("sleep", 32, 1, "body"), cute=("act-cute", 160, 1, "body"))),
    "arctic-wolf": dict(
        pet=WOLF, scale=1.5, center=.05, tail=dict(walk=-45, run=-75), place={0: (-.02, .77, -.37), 5: (-.05, .97, .57)},  # its hips joint is in mid-body
        src=["hips", "spine2", "chest", "neck_01", "neck1", "head", None, None, "tail1", "tail2", "tail3",
             *limbs("frontUpr.{0} frontLwr.{0} frontHorselink.{0} frontToe.{0}", REAR), "tail4"],
        clips=dict(cute=("howl", 120, 1, "level"))),
    "snow-leopard": dict(
        pet=LEOPARD, scale=1.1, armpit=(.33, .52), center=.19, fold=dict(spine_07=0),
        src=["hips", "spine_06", "spine_03", "neck1", "neck2", "head", "head_04", "head_02", "tail_01", "tail1", "tail2",
             "clavicle.L", "frontLwr.L", "frontHorselink.L", "frontFoot.L", "clavicle.R", "frontUpr.R", "frontHorselink.R", "frontFoot.R", *limbs("", REAR), "tail4"],
        clips=dict(cute=("pounce", 60, 1.7, "jump"))),
    "golden-retriever": dict(
        pet=GOLDEN, scale=2.35, place={0: (0, .41, -.13)},
        src=["hips", "spine1", "spine_04", "chest", "neck1", "head", "ear.L_01", "ear.R_01", "tail2", "tail3", "tail4",
             *limbs(FRONT, "rearLeg.{0}_01 rearLwr.{0} rearHorselink.{0} rearFoot.{0}"), "tail_04"]),
    "jaguar": dict(
        pet=JAGUAR, scale=1.25,
        src=["hips", "spine2", "spine_05", "neck_01", "neck_03", "neck2", None, None, "tail_01", "tail2", "tail4",
             "frontUpr.L", "frontLwr.L", "frontHorselink.L", "frontFoot.L", "frontUpr.R", "frontLwr.R", "frontHorselink.R", "frontLeg.R_05",
             *limbs("", "rearUpr.{0} rearLwr.{0} rearHorselink.{0} rearLeg.{0}_04"), "tail_06"]),
    "river-otter": dict(
        pet=OTTER, scale=2.0,
        src=["spine_06", "spine_07", "spine2", "spine_03", "chest", "neck1", None, None, "tail2", "tail3", "tail4",
             *limbs(FRONT, "rearLwr.{0} rearHorselink.{0} rearLeg.{0}_03 rearFoot.{0}"), "tail_05"]),
    "dachshund": dict(
        pet=DACHSHUND, scale=2.9, center=.005, place={0: (.01, .18, -.16), 5: (-.01, .31, .23)},
        src=["hips", "spine_02", "spine_04", "neck_01", "neck_03", "head", "ear.L_01", "ear.R_01", "tail1", "tail2", "tail3",
             *limbs("frontUpr.{0} frontLwr.{0} frontHorselink.{0} frontLeg.{0}_05", "rearLeg.{0}_01 rearLwr.{0} rearHorselink.{0} rearLeg.{0}_04"), "tail4"]),
}
PETS = {"rottweiler": rottweiler} | {r.get("out", k): (lambda k=k, r=r: rigged(k, **r)) for k, r in RIGS.items()} | {"grumbo": grumbo}
if __name__ == "__main__":
    for name in sys.argv[1:] or PETS: print(name); PETS[name]()
