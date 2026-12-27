"""Shared rig math for SK_Hero (numpy only; imported by Blender scripts and by tools/check).

Conventions (Data/rig/skeleton.json): cm, Z up, character faces +X, left = +Y.
A bone's rest orientation is a 3x3 matrix whose columns are its local X, Y, Z axes in armature space;
Y points from head to tail (Blender convention), Z is the world forward/up reference orthogonalised.

Motion arrays: positions (F, J, 3). "Hero positions" are (F, 25, 3) heads of SK_Hero bones in skeleton order.
"""
import json
import os

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SKELETON = os.path.join(ROOT, "Data", "rig", "skeleton.json")


def norm(v, axis=-1):
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-9)


class Skeleton:
    def __init__(self, path=SKELETON):
        d = json.load(open(path))
        self.data = d
        self.names = [b["name"] for b in d["bones"]]
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parents = np.array([self.idx[b["parent"]] if b["parent"] else -1 for b in d["bones"]], np.int32)
        self.heads = np.array([b["head"] for b in d["bones"]], np.float64)
        self.tails = np.array([b["tail"] for b in d["bones"]], np.float64)
        self.limits = d.get("limits", {})
        self.sources = d.get("sources", {})
        self.rest = np.stack([rest_matrix(h, t) for h, t in zip(self.heads, self.tails)])

    def children(self, i):
        return [j for j, p in enumerate(self.parents) if p == i]

    def primary_child(self, i):
        """Child whose head sits at this bone's tail (defines the aim), or None."""
        for j in self.children(i):
            if np.allclose(self.heads[j], self.tails[i], atol=0.05):
                return j
        return None

    def leg_length(self):
        i = self.idx
        return (np.linalg.norm(self.heads[i["calf_l"]] - self.heads[i["thigh_l"]])
                + np.linalg.norm(self.heads[i["foot_l"]] - self.heads[i["calf_l"]]))

    def with_joints(self, heads, tails):
        """Copy of the skeleton with new rest joints (used by fit_rig for the hero mesh)."""
        s = Skeleton.__new__(Skeleton)
        s.__dict__.update(self.__dict__)
        s.heads, s.tails = np.asarray(heads, float), np.asarray(tails, float)
        s.rest = np.stack([rest_matrix(h, t) for h, t in zip(s.heads, s.tails)])
        return s


def rest_matrix(head, tail):
    y = norm(np.asarray(tail, float) - np.asarray(head, float))
    ref = np.array([1.0, 0, 0]) if abs(y[0]) < 0.9 else np.array([0, 0, 1.0])
    z = norm(ref - y * np.dot(ref, y))
    x = np.cross(y, z)
    return np.stack([x, y, z], 1)


def frame_from(aim, side):
    """Rotation whose Y = aim and X = side orthogonalised (batched over leading dims)."""
    y = norm(aim)
    x = norm(side - y * np.sum(side * y, -1, keepdims=True))
    z = np.cross(x, y)
    return np.stack([x, y, z], -1)


def rot_between(a, b):
    """Minimal rotation taking unit vectors a -> b (batched, (..., 3) -> (..., 3, 3))."""
    a, b = norm(a), norm(b)
    v = np.cross(a, b)
    c = np.sum(a * b, -1)[..., None, None]
    vx = np.zeros(v.shape[:-1] + (3, 3))
    vx[..., 0, 1], vx[..., 0, 2], vx[..., 1, 0] = -v[..., 2], v[..., 1], v[..., 2]
    vx[..., 1, 2], vx[..., 2, 0], vx[..., 2, 1] = -v[..., 0], -v[..., 1], v[..., 0]
    eye = np.broadcast_to(np.eye(3), vx.shape)
    k = 1.0 / np.maximum(1.0 + c, 1e-6)
    return eye + vx + vx @ vx * k


# ---------------------------------------------------------------- source motion -> hero joint targets

def load_motion(path):
    d = np.load(path, allow_pickle=False)
    return {k: d[k] for k in d.files}


def source_targets(motion, sk, source="soma77", forward="hips"):
    """Map a source npz (positions in metres, Z up) to targets for SK_Hero, in cm, normalised so frame 0 has the
    pelvis above the origin and the character faces +X. Returns dict name -> (F, 3) incl. '<bone>.tail', 'head.side'."""
    names = [str(n) for n in motion["names"]]
    pos = motion["positions"].astype(np.float64) * 100.0
    m = dict(sk.sources[source])
    get = lambda n: pos[:, names.index(n)]
    t = {k: get(v) for k, v in m.items()}
    if "LeftEye" in names:
        t["head.side"] = get("LeftEye") - get("RightEye")
    # scale to hero leg length
    src_leg = np.linalg.norm(t["calf_l"][0] - t["thigh_l"][0]) + np.linalg.norm(t["foot_l"][0] - t["calf_l"][0])
    src_leg = 0.5 * (src_leg + np.linalg.norm(t["calf_r"][0] - t["thigh_r"][0]) + np.linalg.norm(t["foot_r"][0] - t["calf_r"][0]))
    s = sk.leg_length() / max(src_leg, 1e-6)
    # facing (+X after normalisation): "hips" = hip-axis forward averaged over the clip; "feet" = rear -> front foot
    # at frame 0; "strike:<bone>" = horizontal direction pelvis -> bone at the frame where the bone is farthest away.
    left = t["thigh_l"] - t["thigh_r"]
    hip_fwd = np.cross(left, [0, 0, 1.0]).mean(0); hip_fwd[2] = 0
    fwd = hip_fwd
    if forward == "feet":
        feet = t["foot_l"][0] - t["foot_r"][0]; feet[2] = 0
        fwd = feet if np.dot(feet, hip_fwd) >= 0 else -feet
    elif forward.startswith("strike:"):
        rel = t[forward.split(":", 1)[1]] - t["pelvis"]; rel[:, 2] = 0
        fwd = rel[np.argmax(np.linalg.norm(rel, axis=1))]
    yaw = np.arctan2(fwd[1], fwd[0])
    c, sn = np.cos(-yaw), np.sin(-yaw)
    R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]])
    origin = t["pelvis"][0].copy(); origin[2] = 0
    low = min(t[k][0, 2] for k in ("ball_l", "ball_r", "foot_l", "foot_r"))
    out = {}
    for k, v in t.items():
        if k == "head.side":
            out[k] = (v @ R.T)
            continue
        w = (v - origin) @ R.T * s
        w[:, 2] -= low * s - sk.heads[sk.idx["ball_l"], 2]
        out[k] = w
    out["_meta"] = {"scale": s, "yaw_deg": float(np.degrees(yaw)), "fps": float(motion.get("fps", 30.0))}
    return out


def targets_to_positions(t, sk):
    """Hero-ordered joint positions (F, 25, 3) straight from targets (root = pelvis on the ground)."""
    F = t["pelvis"].shape[0]
    P = np.zeros((F, len(sk.names), 3))
    for i, n in enumerate(sk.names):
        if n == "root":
            P[:, i] = t["pelvis"] * [1, 1, 0]
        else:
            P[:, i] = t[n]
    return P


# ---------------------------------------------------------------- retarget (position-based aim + twist)

SPINE_W = {"pelvis": 0.0, "spine_01": 0.33, "spine_02": 0.66, "spine_03": 1.0, "neck_01": 1.0}


def retarget(t, sk):
    """Global bone rotations G (F, 25, 3, 3) and hero joint positions (F, 25, 3) that keep SK_Hero bone lengths.
    Aim = direction to the mapped tail target; twist from hip/shoulder axes for the trunk, eyes for the head,
    inherited from the parent for limbs. Root stays unrotated under the pelvis on the ground."""
    F = t["pelvis"].shape[0]
    J = len(sk.names)
    G = np.zeros((F, J, 3, 3))
    P = np.zeros((F, J, 3))
    hip = t["thigh_l"] - t["thigh_r"]
    sho = t["upperarm_l"] - t["upperarm_r"]
    rest_hip = sk.heads[sk.idx["thigh_l"]] - sk.heads[sk.idx["thigh_r"]]
    rest_sho = sk.heads[sk.idx["upperarm_l"]] - sk.heads[sk.idx["upperarm_r"]]
    for i, n in enumerate(sk.names):
        p = sk.parents[i]
        if n == "root":
            G[:, i] = np.eye(3)
            P[:, i] = t["pelvis"] * [1, 1, 0]
            continue
        # head position: pelvis free, others by FK
        if n == "pelvis":
            P[:, i] = t["pelvis"]
        else:
            off = sk.heads[i] - sk.heads[p]
            P[:, i] = P[:, p] + np.einsum("fij,j->fi", G[:, p] @ sk.rest[p].T, off)
        c = sk.primary_child(i)
        tail = t.get(n + ".tail")
        if tail is None:
            tail = t[sk.names[c]] if c is not None else None
        src_head = t[n]
        aim = tail - src_head if tail is not None else None
        rest_aim = sk.rest[i][:, 1]
        if n in SPINE_W or n == "head":
            if n == "head" and "head.side" in t:
                side = t["head.side"]
                rest_side = np.array([0, 1.0, 0])
            else:
                w = SPINE_W.get(n, 1.0)
                side = (1 - w) * norm(hip) + w * norm(sho)
                rest_side = (1 - w) * norm(rest_hip) + w * norm(rest_sho)
            Fc = frame_from(aim, side)
            Fr = frame_from(rest_aim[None], rest_side[None])[0]
            G[:, i] = Fc @ Fr.T @ sk.rest[i]
        else:
            O = G[:, p] @ sk.rest[p].T @ sk.rest[i]
            G[:, i] = rot_between(O[..., 1], aim) @ O if aim is not None else O
    return G, P


def local_rotations(G, sk):
    """Rotations relative to rest in the parent's frame (what Blender's pose matrix_basis rotation holds):
    L_b = (Gp Rp^T Rb)^T Gb, i.e. rest-local delta of each bone."""
    F, J = G.shape[:2]
    L = np.zeros_like(G)
    for i in range(J):
        p = sk.parents[i]
        base = sk.rest[i][None] if p < 0 else G[:, p] @ sk.rest[p].T @ sk.rest[i]
        L[:, i] = np.swapaxes(base, -1, -2) @ G[:, i]
    return L


def fk(L, root_pos, pelvis_pos, sk):
    """Inverse of local_rotations: hero joint positions and global rotations from local deltas."""
    F, J = L.shape[:2]
    G = np.zeros_like(L)
    P = np.zeros((F, J, 3))
    for i in range(J):
        p = sk.parents[i]
        if p < 0:
            G[:, i] = sk.rest[i] @ L[:, i]
            P[:, i] = root_pos
            continue
        G[:, i] = G[:, p] @ sk.rest[p].T @ sk.rest[i] @ L[:, i]
        if sk.names[i] == "pelvis":
            P[:, i] = pelvis_pos
        else:
            P[:, i] = P[:, p] + np.einsum("fij,j->fi", G[:, p] @ sk.rest[p].T, sk.heads[i] - sk.heads[p])
    return G, P


def tails_of(G, P, sk):
    """End points of each bone (F, J, 3)."""
    length = np.linalg.norm(sk.tails - sk.heads, axis=1)
    return P + G[..., :, 1] * length[None, :, None]


# ---------------------------------------------------------------- joint limits

def _ang(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(norm(a) * norm(b), -1), -1, 1)))


def joint_angles(P, sk, T=None):
    """Measured angles for every limited bone. P: hero joint positions (F, 25, 3); T: optional bone tails
    (needed for bones whose direction is not given by a child head: hand, foot, head)."""
    i = sk.idx
    if T is None:
        T = np.zeros_like(P)
        for b in range(len(sk.names)):
            c = sk.primary_child(b)
            T[:, b] = P[:, c] if c is not None else P[:, b] + (sk.tails[b] - sk.heads[b])
    d = T - P  # bone directions
    rest_d = sk.tails - sk.heads
    left = norm(P[:, i["thigh_l"]] - P[:, i["thigh_r"]])
    up = d[:, i["pelvis"]]
    up = norm(up - left * np.sum(up * left, -1, keepdims=True))
    fwd = np.cross(left, up)
    out = {}
    for n, lim in sk.limits.items():
        b = i[n]
        p = sk.parents[b]
        m = lim["measure"]
        if m == "bend":
            out[n] = np.abs(_ang(d[:, b], d[:, p]) - _ang(rest_d[b][None], rest_d[p][None]))
        elif m == "hinge":
            out[n] = _ang(d[:, b], d[:, p])  # absolute: 0 = straight, independent of the (fitted) rest bend
        elif m == "cone":
            out[n] = _ang(d[:, b], -up)
        elif m == "knee":
            a = _ang(d[:, b], d[:, p])
            sgn = np.sign(np.sum(np.cross(d[:, p], d[:, b]) * left, -1))
            out[n] = a * np.where(sgn == 0, 1, sgn)
        elif m == "hip":
            v = norm(d[:, b])
            f, l, u = np.sum(v * fwd, -1), np.sum(v * left, -1), np.sum(v * up, -1)
            out_s = 1 if n.endswith("_l") else -1
            out[n] = np.stack([np.degrees(np.arctan2(f, -u)), np.degrees(np.arcsin(np.clip(l * out_s, -1, 1)))], -1)
    return out


def limit_violations(angles, sk, tol=0.0):
    """List of (bone, frame, value, allowed) for every frame outside the limits."""
    bad = []
    for n, a in angles.items():
        lim = sk.limits[n]
        if lim["measure"] == "hip":
            for k, key in enumerate(("flex", "abduct")):
                lo, hi = lim[key]
                for f in np.nonzero((a[:, k] < lo - tol) | (a[:, k] > hi + tol))[0]:
                    bad.append((f"{n}.{key}", int(f), float(a[f, k]), (lo, hi)))
            continue
        lo, hi = lim.get("min", 0.0), lim["max"]
        for f in np.nonzero((a < lo - tol) | (a > hi + tol))[0]:
            bad.append((n, int(f), float(a[f]), (lo, hi)))
    return bad


def save_hero_npz(path, P, G, fps, sk, **extra):
    np.savez(path, positions=(P / 100.0).astype(np.float32), rotations=G.astype(np.float32),
             parents=sk.parents, names=np.array(sk.names), fps=float(fps), units="m", **extra)


# ---------------------------------------------------------------- hero motion files (generated/work/<move>/*.npz)

HERO_FIT = os.path.join(ROOT, "generated", "work", "hero", "hero_fit.json")


def hero_skeleton(path=HERO_FIT):
    """SK_Hero with the rest joints fitted to the hero mesh (fit_rig.py) if present, else skeleton.json."""
    sk = Skeleton()
    if os.path.exists(path):
        d = {b["name"]: b for b in json.load(open(path))["bones"]}
        sk = sk.with_joints([d[n]["head"] for n in sk.names], [d[n]["tail"] for n in sk.names])
        sk.fitted = True
    else:
        sk.fitted = False
    return sk


def save_motion(path, L, root, pelvis, fps, sk, **meta):
    """Hero motion: local rotations L (F,J,3,3), root/pelvis positions (F,3) cm, rest joints of the rig used.
    Also stores positions (m) / parents / names so import_motion.py and joints.py read it like a source npz."""
    G, P = fk(L, root, pelvis, sk)
    np.savez(path, L=L.astype(np.float32), root=root.astype(np.float32), pelvis=pelvis.astype(np.float32),
             heads=sk.heads.astype(np.float32), tails=sk.tails.astype(np.float32), fps=float(fps),
             positions=(P / 100.0).astype(np.float32), parents=sk.parents, names=np.array(sk.names),
             meta=json.dumps(meta))
    return G, P


def load_hero_motion(path):
    d = np.load(path, allow_pickle=False)
    sk = Skeleton().with_joints(d["heads"], d["tails"])
    meta = json.loads(str(d["meta"])) if "meta" in d.files else {}
    return dict(L=d["L"].astype(np.float64), root=d["root"].astype(np.float64), pelvis=d["pelvis"].astype(np.float64),
                fps=float(d["fps"]), meta=meta), sk


def is_hero_npz(path):
    return "L" in np.load(path, allow_pickle=False).files


def motion_positions(path, forward="hips"):
    """Hero-ordered joint heads and tails (F, 25, 3) in cm for any npz (hero motion or source take) + skeleton."""
    if is_hero_npz(path):
        m, sk = load_hero_motion(path)
        G, P = fk(m["L"], m["root"], m["pelvis"], sk)
        return P, tails_of(G, P, sk), sk, m["fps"]
    sk = Skeleton()
    t = source_targets(load_motion(path), sk, forward=forward)
    P = targets_to_positions(t, sk)
    T = np.zeros_like(P)
    for b, n in enumerate(sk.names):
        c = sk.primary_child(b)
        T[:, b] = t[n + ".tail"] if n + ".tail" in t else (P[:, c] if c is not None else P[:, b] + (sk.tails[b] - sk.heads[b]))
    return P, T, sk, t["_meta"]["fps"]


# ---------------------------------------------------------------- quaternions (w, x, y, z) for blending

def mat_to_quat(M):
    M = np.asarray(M)
    sh = M.shape[:-2]
    M = M.reshape(-1, 3, 3)
    q = np.zeros((len(M), 4))
    for k, m in enumerate(M):
        tr = m[0, 0] + m[1, 1] + m[2, 2]
        if tr > 0:
            s = np.sqrt(tr + 1.0) * 2
            q[k] = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
            q[k] = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
        elif m[1, 1] > m[2, 2]:
            s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
            q[k] = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
        else:
            s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
            q[k] = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]
    return norm(q).reshape(sh + (4,))


def quat_to_mat(q):
    q = norm(np.asarray(q, float))
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def slerp(qa, qb, t):
    """Normalised lerp with hemisphere fix (good enough for neighbouring frames and blends); t broadcasts."""
    t = np.asarray(t, float)[..., None]
    qb = np.where(np.sum(qa * qb, -1, keepdims=True) < 0, -qb, qb)
    return norm(qa * (1 - t) + qb * t)


def continuous(q):
    """Flip signs along the time axis (axis 0) so neighbouring quaternions share a hemisphere."""
    q = q.copy()
    for f in range(1, len(q)):
        flip = np.sum(q[f] * q[f - 1], -1) < 0
        q[f][flip] *= -1
    return q


def extension_frame(P, sk, bone):
    """Impact guess: frame where the strike limb is longest (limb root -> strike_bone) while strike_bone is in front of
    the pelvis; limb root = thigh for feet, upper arm for hands."""
    side = bone[-1]
    top = sk.idx[("thigh_" if bone.startswith(("foot", "ball", "calf")) else "upperarm_") + side]
    ext = np.linalg.norm(P[:, sk.idx[bone]] - P[:, top], axis=1)
    fwd = P[:, sk.idx[bone], 0] - P[:, sk.idx["pelvis"], 0]
    ext = np.where(fwd > 0, ext + 0.01 * fwd, -np.inf)
    return int(np.argmax(ext))
