#!/usr/bin/env python3
"""Turn the CC0 source models into pets/*.pet files. Usage: bake.py [rottweiler] [maine-coon]
Rerun only when a model, skeleton, posture or trait changes.

  uv run --with numpy --with scipy --with pillow --with meshoptimizer --with xatlas bake.py

meshoptimizer (decimation) and xatlas (new texture layout) are only needed for the cat."""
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

def retarget(j, acc, src, J, clip, nf, scale):
    """Each bone's world rotation relative to its bind pose carries over. src: source joint name per bone."""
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
    return dur, q, root, delta

def positions(J, delta, root):
    pos = [None] * NB
    for b in range(NB):
        pos[b] = J[b] + root if PARENT[b] < 0 else pos[PARENT[b]] + delta[PARENT[b]].apply(J[b] - J[PARENT[b]])
    return pos

def gait(j, acc, src, J, clip, scale):
    dur, q, root, delta = retarget(j, acc, src, J, clip, 32, scale); root = root - root.mean(0)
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
    near = distance_transform_edt(np.asarray(mask) == 0, return_distances=False, return_indices=True)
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

# ---------------------------------------------------------------- Maine Coon: already rigged, but 300k triangles
def maine_coon():
    import meshoptimizer as mo, xatlas
    SCALE, GROUND = 2.0, -.864
    j, acc, tex = load("maine-coon-cat-rigged.glb"); p = j["meshes"][0]["primitives"][0]; at = p["attributes"]
    P, U = acc(at["POSITION"]), acc(at["TEXCOORD_0"]); I = acc(p["indices"]).reshape(-1, 3).astype(int)
    names = [j["nodes"][i]["name"] for i in j["skins"][0]["joints"]]; bind = {j["nodes"][i]["name"]: m[:3, 3] for i, m in binds(j, acc).items()}
    put = lambda x: np.asarray(x, float) * SCALE + (0, GROUND, 0)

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
    col, = pad(uv[F2], S, col); nrm = np.array([[[128, 128, 200]]], "u1")  # coat detail is in the colour

    # skeleton: its own joints, folded onto the common bone list
    src = ["hips", "spine2", "chest", None, "neck2", "head", "ear.L_01", "ear.R_01", "tail1", "tail2", "tail3"]
    for s in "LR": src += [f"frontUpr.{s}", f"frontLwr.{s}", f"frontHorselink.{s}", f"frontFoot.{s}"]
    for s in "LR": src += [f"rearUpr.{s}", f"rearLwr.{s}", f"rearHorselink.{s}", f"rearFoot.{s}"]
    src.append("tail4")
    J = np.array([put(bind[s] if s else (0, .46, .33)) for s in src])
    fold = {"root": 0, "spine_03": 1, "spine_07": 1, "spine_08": 1, "spine_04": 2, "tail_05": 27, "jaw": 5}
    for s, o in (("L", 0), ("R", 4)): fold |= {f"clavicle.{s}": 2, f"frontToe.{s}": 14 + o, f"rearToe.{s}": 22 + o, f"ear.{s}": 6 + o // 4, f"ear.{s}_02": 6 + o // 4}
    to = [src.index(x) if x in src else fold.get(x, 5 if x.startswith(("head", "jaw")) else None) for x in names]; assert None not in to
    jn, wt = acc(at["JOINTS_0"])[first[used]].astype(int), acc(at["WEIGHTS_0"])[first[used]].astype(float)
    w = np.zeros((m, NB))
    for c in range(4): np.add.at(w, (np.arange(m), np.array(to)[jn[:, c]]), wt[:, c])
    w /= w.sum(1, keepdims=True)
    s = ((V[:, 1] - .40) / .14).clip(0, 1); s = s * s * (3 - 2 * s) * ((V[:, 2] - .20) / .08).clip(0, 1)  # the ruff follows the extra neck bone
    w[:, 3] += w[:, 2] * s; w[:, 2] *= 1 - s

    clips = {c: gait(j, acc, src, J, c, SCALE) for c in ("walk", "run")}
    Vs = put(V)
    for out, clip, nf in (("sleep", "sleep", 32), ("cute", "act-cute", 160)):
        dur, q, root, delta = retarget(j, acc, src, J, clip, nf, SCALE); pos = positions(J, delta, root)
        low = np.full(nf, 9.0)  # rest the lowest point of the body on the ground
        for f in range(nf):
            y = sum(w[:, b] * (delta[b][f].apply(Vs - J[b])[:, 1] + pos[b][f, 1]) for b in range(NB)); low[f] = np.quantile(y, .002)
        root[:, 1] += GROUND - low; print(" ", clip, "dur %.2f" % dur, "ground shift", np.round([low.min() - GROUND, low.max() - GROUND], 2))
        clips[out] = dur, 1, q, root
    write("maine-coon", CAT, Vs[vm], N[vm], uv, F2.astype(int), w[vm], J, clips, col, nrm)

PETS = {"rottweiler": rottweiler, "maine-coon": maine_coon}
for name in sys.argv[1:] or PETS:
    print(name); PETS[name]()
