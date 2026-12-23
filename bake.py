#!/usr/bin/env python3
"""Turn the CC0 source models into pets/*.pet files. Usage: bake.py [PET ...], all pets by default.
Rerun only when a model, skeleton, posture or trait changes.

  uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas bake.py

meshoptimizer (decimation) and xatlas (new texture layout) are not needed for the Rottweiler."""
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

def write(name, pet, V, N, U, F, w, J, clips, col, nrm):
    top, qw = pack_weights(w); assert len(V) < 65536
    vert = np.zeros(len(V), [("p", "<f4", 3), ("n", "i1", 4), ("uv", "<f4", 2), ("j", "u1", 4), ("w", "u1", 4)])
    vert["p"], vert["uv"], vert["j"], vert["w"] = V, U, top, qw
    vert["n"][:, :3] = np.round(N / np.linalg.norm(N, axis=1, keepdims=True) * 127)
    table = lambda names, d: np.array([d.get(k, 0) for k in names], "<f4").tobytes()
    assert not set(pet["traits"]) ^ set(TRAITS) and not set(pet["wander"]) - set(STATES) and not set(pet["tricks"]) - set(STATES)
    body = table(TRAITS, pet["traits"]) + table(STATES, pet["wander"]) + table(STATES, pet["tricks"])
    for p in POSTURES:
        d = pet["postures"].get(p, {}); assert not set(d) - set(NUMBERS), set(d) - set(NUMBERS)
        body += table(NUMBERS, d)
    body += np.array(PARENT, "<i4").tobytes() + J.astype("<f4").tobytes()
    for c in CLIPS:
        dur, speed, q, r = clips.get(c, (1, 1, np.zeros((0, NB, 4)), np.zeros((0, 3))))
        body += struct.pack("<i2f", len(q), dur, speed) + q.astype("<f4").tobytes() + r.astype("<f4").tobytes()
    body += vert.tobytes() + F.astype("<u2").tobytes() + bytes(-(F.size * 2) % 4) + col.tobytes() + nrm.tobytes()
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
    S = 1280; pts, dst = [], []
    for tri3, tri2 in zip(V[vm][F2], uv[F2] * S):
        lo, hi = np.floor(tri2.min(0) - .5).astype(int).clip(0), np.ceil(tri2.max(0) + .5).astype(int).clip(0, S)
        yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]; e1, e2 = tri2[1] - tri2[0], tri2[2] - tri2[0]; det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9: continue
        dx, dy = xx + .5 - tri2[0, 0], yy + .5 - tri2[0, 1]
        u, v = (dx * e2[1] - dy * e2[0]) / det, (dy * e1[0] - dx * e1[1]) / det; ok = (u > -.05) & (v > -.05) & (u + v < 1.05)
        pts.append(tri3[0] + u[ok][:, None] * (tri3[1] - tri3[0]) + v[ok][:, None] * (tri3[2] - tri3[0])); dst.append(np.c_[yy[ok], xx[ok]])
    pts, dst = np.concatenate(pts), np.concatenate(dst); _, near = tree.query(pts, k=3, workers=4)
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
PETS = {"rottweiler": rottweiler} | {r.get("out", k): (lambda k=k, r=r: rigged(k, **r)) for k, r in RIGS.items()}
for name in sys.argv[1:] or PETS:
    print(name); PETS[name]()
