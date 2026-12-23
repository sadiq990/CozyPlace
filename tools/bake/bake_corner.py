"""Bakes the Phase 0 test corner: one GLB with a lightmap UV set, one HDR
lightmap per light source, and tileable textures.

This is a stand-in for Blender Cycles, which is not installed yet. It writes the
same kind of files, so the Godot side does not change when Blender replaces it.
Every surface is a BLOCKOUT. Usage: python tools/bake/bake_corner.py [samples]
"""
import json
import struct
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[2] / "scenes" / "test_corner"
ATLAS_WIDTH = 512
BOUNCES = 4
F = np.float32

# Mean linear albedo. The bake bounces it and the textures are normalised to it.
ALBEDO = {
    "floor": (0.23, 0.125, 0.065),
    "wall": (0.36, 0.235, 0.14),
    "beam": (0.17, 0.10, 0.057),
    "stone": (0.27, 0.245, 0.215),
    "soot": (0.045, 0.04, 0.037),
    "log": (0.15, 0.095, 0.06),
    "rug": (0.27, 0.085, 0.06),
    "ceramic": (0.52, 0.47, 0.40),
    "shade": (0.62, 0.52, 0.38),
}
FIRE_POS, FIRE_RADII = np.array([1.35, 0.50, 0.34], F), np.array([0.20, 0.17, 0.10], F)
LAMP_POS, LAMP_RADIUS = np.array([2.72, 1.03, 0.62], F), 0.04
WINDOW = dict(x=-0.2, y=(0.95, 1.95), z=(1.25, 2.55))

boxes, cylinders = [], []


def rotation(yaw, pitch):
    y, p = np.radians([yaw, pitch])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    return (ry @ rx).astype(F)


def box(mat, lo, hi, faces="xXyYzZ", bevel=0.012, density=36, yaw=0, pitch=0, mesh=True, grain=None):
    """faces: lower case is the negative side of an axis. grain: axis of the wood grain."""
    lo, hi = np.array(lo, F), np.array(hi, F)
    boxes.append(dict(mat=mat, c=(lo + hi) / 2, h=(hi - lo) / 2, r=rotation(yaw, pitch), faces=faces,
                      bevel=bevel, density=density, mesh=mesh, grain=grain))


def cylinder(mat, c, radius, length, yaw=0, pitch=0, density=45, solid=True, top=None):
    """Axis along local z. top: radius at the +z end, for cones."""
    c = np.array(c, F)
    r = rotation(yaw, pitch)
    cylinders.append(dict(mat=mat, c=c, radius=radius, top=top or radius, half=length / 2, r=r, density=density, caps=solid))
    if solid:  # Rays see a box that fits inside the cylinder.
        k = min(radius, top or radius) * 0.7
        boxes.append(dict(mat=mat, c=c, h=np.array([k, k, length / 2 * 0.98], F), r=r, faces="", bevel=0,
                          density=0, mesh=False, grain=None))


def build_scene():
    w = WINDOW
    # Shell. Only the faces that look into the room become geometry.
    box("floor", (-0.2, -0.1, -0.2), (3.8, 0, 3.8), "Y", 0, 42, grain=2)
    box("wall", (-0.2, 2.5, -0.2), (3.8, 2.6, 3.8), "y", 0, 18, grain=0)
    box("wall", (0, 0, -0.2), (3.6, 2.5, 0), "Z", 0, 26, grain=0)
    box("wall", (3.6, 0, 0), (3.8, 2.5, 3.6), "x", 0, 16, grain=2)
    box("wall", (0, 0, 3.6), (3.6, 2.5, 3.8), "z", 0, 14, grain=0)
    # Window wall in four parts around the opening.
    box("wall", (-0.2, 0, 0), (0, w["y"][0], 3.6), "XY", 0, 26, grain=2)
    box("wall", (-0.2, w["y"][1], 0), (0, 2.5, 3.6), "Xy", 0, 26, grain=2)
    box("wall", (-0.2, w["y"][0], 0), (0, w["y"][1], w["z"][0]), "XZ", 0, 26, grain=2)
    box("wall", (-0.2, w["y"][0], w["z"][1]), (0, w["y"][1], 3.6), "Xz", 0, 26, grain=2)
    # Window casing, sill and glazing bars.
    y0, y1, z0, z1 = *w["y"], *w["z"]
    box("beam", (-0.02, y0 - 0.05, z0 - 0.14), (0.10, y0, z1 + 0.14), density=50)
    box("beam", (0, y1, z0 - 0.12), (0.03, y1 + 0.11, z1 + 0.12), "XyYzZ")
    box("beam", (0, y0, z0 - 0.10), (0.03, y1, z0), "XzZ")
    box("beam", (0, y0, z1), (0.03, y1, z1 + 0.10), "XzZ")
    zm, ym = (z0 + z1) / 2, y0 + 0.62
    box("beam", (-0.14, y0, zm - 0.025), (-0.09, y1, zm + 0.025), "xXzZ", 0.008, 50)
    box("beam", (-0.135, ym - 0.018, z0), (-0.095, ym + 0.018, z1), "xXyY", 0.008, 50)
    # Ceiling beams and a corner post.
    for i, x in enumerate((0.42, 1.52, 2.62)):
        box("beam", (x, 2.29, 0), (x + 0.17, 2.5, 3.6), "xXy", 0.022, 26, yaw=(0.35, -0.3, 0.2)[i])
    box("beam", (0, 0, 0), (0.16, 2.5, 0.16), "XZ", 0.02, 26)
    # Fireplace.
    box("stone", (0.62, 0, 0), (0.95, 2.5, 0.52), "xXZ", 0.03, 36)
    box("stone", (1.75, 0, 0), (2.08, 2.5, 0.52), "xXZ", 0.03, 36)
    box("stone", (0.95, 0.98, 0), (1.75, 2.5, 0.52), "yZ", 0.02, 36)
    box("stone", (0.95, 0, 0), (1.75, 0.2, 0.515), "YZ", 0.012, 40)
    box("soot", (0.95, 0.2, 0), (1.75, 0.98, 0.05), "Z", 0, 36)
    box("stone", (0.52, 0, 0.52), (2.18, 0.17, 0.98), "xXYZ", 0.025, 46)
    box("beam", (0.44, 1.24, 0.44), (2.26, 1.40, 0.74), "xXyYZ", 0.025, 46, yaw=0.4)
    # Fire logs, stacked firewood, table, lamp, mug, books, stool, rug.
    cylinder("log", (1.33, 0.262, 0.22), 0.058, 0.52, 86)
    cylinder("log", (1.37, 0.258, 0.37), 0.052, 0.48, 97)
    cylinder("log", (1.36, 0.362, 0.29), 0.050, 0.46, 72, 4)
    for x, y, r, yaw in ((2.30, 0.075, .072, 3), (2.45, 0.07, .068, -4), (2.60, 0.078, .075, 2), (2.375, 0.20, .07, -2),
                         (2.53, 0.202, .066, 5), (2.45, 0.325, .069, 1)):
        cylinder("log", (x, y, 0.25), r, 0.40, yaw)
    box("beam", (2.46, 0.66, 0.36), (3.26, 0.70, 0.92), "xXyYzZ", 0.012, 55, yaw=-3)
    for x in (2.52, 3.16):
        for z in (0.42, 0.82):
            box("beam", (x, 0, z), (x + 0.05, 0.66, z + 0.05), "xXzZ", 0.01, 50, yaw=-3)
    cylinder("ceramic", (2.72, 0.79, 0.62), 0.065, 0.18, 0, -90, 60, top=0.03)
    cylinder("shade", (2.72, 1.03, 0.62), 0.16, 0.22, 0, -90, 50, solid=False, top=0.10)
    cylinder("ceramic", (3.02, 0.75, 0.76), 0.042, 0.10, 0, -90, 90)
    box("rug", (2.94, 0.70, 0.46), (3.12, 0.735, 0.70), "xXYzZ", 0.006, 60, yaw=12)
    box("wall", (2.95, 0.735, 0.47), (3.11, 0.765, 0.69), "xXYzZ", 0.006, 60, yaw=4)
    box("rug", (0.72, 0, 1.25), (2.32, 0.014, 2.45), "xXYzZ", 0.006, 42, yaw=-4)
    cylinder("beam", (0.42, 0.40, 1.02), 0.17, 0.05, 0, -90, 60)
    for dx, dz in ((-.09, -.09), (.09, -.07), (0, .10)):
        box("beam", (0.40 + dx, 0, 1.0 + dz), (0.44 + dx, 0.375, 1.04 + dz), "xXzZ", 0.008, 50)


# --- charts: a grid of positions and normals that owns a rectangle of the atlas

def box_chart(b, face, rng):
    axis = "xyz".index(face.lower())
    sign = 1 if face.isupper() else -1
    h, bev = b["h"], min(b["bevel"], b["h"].min() * 0.9)
    others = [a for a in range(3) if a != axis]
    grain = b["grain"] if b["grain"] in others else max(others, key=lambda a: h[a])
    ua, va = grain, [a for a in others if a != grain][0]
    size = np.array([h[ua], h[va]]) * 2

    def surface(u, v):
        flat = np.zeros(u.shape + (3,), F)
        flat[..., axis], flat[..., ua], flat[..., va] = sign * h[axis], u * size[0] - h[ua], v * size[1] - h[va]
        if bev > 0:
            core = np.clip(flat, -(h - bev), h - bev)
            n = flat - core
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            p = core + bev * n
        else:
            n = np.zeros_like(flat)
            n[..., axis] = sign
            p = flat
        return p @ b["r"].T + b["c"], n @ b["r"].T, flat @ b["r"].T + b["c"]

    def cuts(length):
        t = bev / length
        return np.array([0, t * .4, t, 1 - t, 1 - t * .4, 1]) if bev > 0 else np.array([0, 1.0])

    return dict(mat=b["mat"], surface=surface, us=cuts(size[0]), vs=cuts(size[1]), size=size,
                density=b["density"], offset=rng.random(2) * 3, tangent=b["r"][:, ua])


def cylinder_charts(c, rng):
    def side(u, v):
        a = u * 2 * np.pi
        rad = c["radius"] + (c["top"] - c["radius"]) * v
        d = np.stack([np.cos(a), np.sin(a), np.zeros_like(a)], -1).astype(F)
        p = d * rad[..., None]
        p[..., 2] = (v * 2 - 1) * c["half"]
        p, n = p @ c["r"].T + c["c"], d @ c["r"].T
        return p, n, p

    def cap(sign):
        def f(u, v):
            a, rad = u * 2 * np.pi, (c["top"] if sign > 0 else c["radius"]) * v
            p = np.stack([np.cos(a) * rad, np.sin(a) * rad, np.full_like(a, sign * c["half"])], -1).astype(F)
            n = np.zeros_like(p)
            n[..., 2] = sign
            p, n = p @ c["r"].T + c["c"], n @ c["r"].T
            return p, n, p
        return f

    ring = np.linspace(0, 1, 21)
    girth = 2 * np.pi * c["radius"]
    common = dict(mat=c["mat"], us=ring, density=c["density"], tangent=c["r"][:, 2])
    charts = [dict(common, surface=side, vs=np.array([0, 1.0]), size=np.array([girth, c["half"] * 2]),
                   offset=rng.random(2) * 3, swap=True)]
    if c["caps"]:
        for s in (-1, 1):
            charts.append(dict(common, surface=cap(s), vs=np.array([0, 1.0]), size=np.array([girth, c["radius"]]),
                               offset=rng.random(2) * 3))
    return charts


def pack(charts):
    for c in charts:
        c["w"], c["h"] = (max(3, int(round(s * c["density"])) + 1) for s in c["size"])
        c["flip"] = c["w"] < c["h"]
    x = y = shelf = 0
    for c in sorted(charts, key=lambda c: -min(c["w"], c["h"])):
        w, h = max(c["w"], c["h"]), min(c["w"], c["h"])
        if x + w > ATLAS_WIDTH:
            x, y, shelf = 0, y + shelf, 0
        c["x"], c["y"] = x, y
        x, shelf = x + w, max(shelf, h)
    return (y + shelf + 3) // 4 * 4


# --- path tracing

def trace(o, d, tmax, any_hit):
    """Nearest hit distance and box index, or a blocked mask when any_hit is set."""
    best, idx = tmax.copy(), np.full(len(o), -1, np.int32)
    with np.errstate(divide="ignore", invalid="ignore"):
        for i, b in enumerate(boxes):
            lo, ld = o - b["c"], d
            if b["rotated"]:
                lo, ld = lo @ b["r"], d @ b["r"]
            inv = 1 / np.where(np.abs(ld) < 1e-7, F(1e-7), ld)
            mid, ext = -lo * inv, np.abs(inv) * b["h"]
            near, far = (mid - ext).max(1), (mid + ext).min(1)
            hit = (near < far) & (near > 1e-4) & (near < best)
            best[hit], idx[hit] = near[hit], i
    return idx >= 0 if any_hit else (best, idx)


def hit_normal(p, idx):
    n = np.zeros_like(p)
    for i in np.unique(idx):
        b, m = boxes[i], idx == i
        q = (p[m] - b["c"]) @ b["r"] / b["h"]
        a = np.abs(q).argmax(1)
        local = np.zeros_like(q)
        local[np.arange(len(q)), a] = np.sign(q[np.arange(len(q)), a])
        n[m] = local @ b["r"].T
    return n


def cosine_dir(n, rng):
    v = rng.normal(size=n.shape).astype(F)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    d = n * 1.0001 + v
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def direct(p, n, rng):
    """Unshadowed light at p from one random point on each source, times visibility."""
    k, out = len(p), []
    ball = rng.normal(size=(k, 3)).astype(F)
    ball *= (rng.random((k, 1)) ** (1 / 3) / np.linalg.norm(ball, axis=1, keepdims=True)).astype(F)
    sky = np.stack([np.full(k, WINDOW["x"]), rng.uniform(*WINDOW["y"], k), rng.uniform(*WINDOW["z"], k)], 1).astype(F)
    area = (WINDOW["y"][1] - WINDOW["y"][0]) * (WINDOW["z"][1] - WINDOW["z"][0])
    for source, target in (("sky", sky), ("fire", FIRE_POS + ball * FIRE_RADII), ("lamp", LAMP_POS + ball * LAMP_RADIUS)):
        to = target - p
        dist2 = (to ** 2).sum(1)
        dist = np.sqrt(dist2)
        to /= dist[:, None]
        e = np.maximum((to * n).sum(1), 0) / np.maximum(dist2, 0.05)
        if source == "sky":  # Brighter overhead, darker toward the forest floor.
            e *= np.maximum(-to[:, 0], 0) * area * np.clip(0.55 + 1.3 * to[:, 1], 0.18, 1.6)
        elif source == "lamp":  # Open at the top and bottom, dim through the shade.
            e *= 0.16 + np.clip((np.abs(to[:, 1]) - 0.62) * 5, 0, 1)
        lit = e > 1e-6
        if lit.any():
            e[lit] *= ~trace(p[lit], to[lit], dist[lit] - 1e-3, True)
        out.append(e / np.pi)
    return np.stack(out, 1)  # (k, 3 sources)


def bake_chunk(job):
    p0, n0, samples, seed = job
    rng = np.random.default_rng(seed)
    total = np.zeros((len(p0), 3, 3), F)  # texel, source, rgb
    for _ in range(samples):
        alive, p, n = np.arange(len(p0)), p0, n0
        through = np.ones((len(p0), 3), F)
        for bounce in range(BOUNCES):
            total[alive] += direct(p, n, rng)[:, :, None] * through[:, None, :]
            if bounce == BOUNCES - 1:
                break
            d = cosine_dir(n, rng)
            t, idx = trace(p, d, np.full(len(p), 50, F), False)
            ok = idx >= 0
            alive, idx = alive[ok], idx[ok]
            q = p[ok] + d[ok] * t[ok, None]
            n = hit_normal(q, idx)
            p = q + n * 0.002
            through = through[ok] * ALBEDOS[idx]
    return total / samples


def init_worker():
    global ALBEDOS
    if not boxes:
        build_scene()
    for b in boxes:
        b["rotated"] = not np.allclose(b["r"], np.eye(3))
    ALBEDOS = np.array([ALBEDO[b["mat"]] for b in boxes], F)


def inside_any(p):
    bad = np.zeros(len(p), bool)
    for b in boxes:
        bad |= (np.abs((p - b["c"]) @ b["r"]) < b["h"] - 5e-4).all(1)
    return bad


def smooth_and_fill(img, valid):
    """Small blur inside one chart that ignores hidden texels, then fills them."""
    def blur(a):
        for ax in (0, 1):
            pad = np.pad(a, [(1, 1) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge")
            s = [slice(None)] * a.ndim
            def cut(i):
                s2 = list(s); s2[ax] = slice(i, i + a.shape[ax]); return pad[tuple(s2)]
            a = cut(0) * .2 + cut(1) * .6 + cut(2) * .2
        return a
    weight = valid[..., None].astype(F)
    img = img * weight
    soft_i, soft_w = blur(img), blur(weight)
    out, done = np.where(soft_w > 1e-4, soft_i / np.maximum(soft_w, 1e-4), 0), soft_w > 1e-4
    out, done = np.where(weight > 0, out, 0), weight > 0
    while not done.all():
        i, w = blur(out * done), blur(done.astype(F))
        new = (w > 1e-5) & ~done
        if not new.any():
            break
        out = np.where(new, i / np.maximum(w, 1e-5), out)
        done = done | new
    return out


# --- files

def write_hdr(path, rgb):
    peak = rgb.max(-1)
    m, e = np.frexp(peak)
    scale = np.where(peak > 1e-9, m * 256 / np.maximum(peak, 1e-9), 0)
    rgbe = np.zeros(rgb.shape[:2] + (4,), np.uint8)
    rgbe[..., :3] = np.clip(rgb * scale[..., None], 0, 255)
    rgbe[..., 3] = np.where(peak > 1e-9, e + 128, 0)
    head = f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {rgb.shape[0]} +X {rgb.shape[1]}\n"
    path.write_bytes(head.encode() + rgbe.tobytes())


def write_glb(path, charts, height):
    groups = {}
    for c in charts:
        g = groups.setdefault(c["mat"], dict(p=[], n=[], t=[], a=[], b=[], i=[], count=0))
        u, v = np.meshgrid(c["us"], c["vs"])
        p, n, _ = c["surface"](u.astype(F), v.astype(F))
        tan = c["tangent"] - n * (n @ c["tangent"])[..., None]
        tan /= np.maximum(np.linalg.norm(tan, axis=-1, keepdims=True), 1e-5)
        metres = np.stack([u * c["size"][0], v * c["size"][1]], -1)
        if c.get("swap"):
            metres = metres[..., ::-1]
        lx, ly = u * (c["w"] - 1) + .5, v * (c["h"] - 1) + .5
        if c["flip"]:
            lx, ly = ly, lx
        light = np.stack([(c["x"] + lx) / ATLAS_WIDTH, (c["y"] + ly) / height], -1)
        rows, cols = u.shape
        for r in range(rows - 1):
            for k in range(cols - 1):
                a = r * cols + k
                quad = [a, a + 1, a + cols + 1, a + cols]
                flat = p.reshape(-1, 3)
                for tri in ([quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]):
                    face = np.cross(flat[tri[1]] - flat[tri[0]], flat[tri[2]] - flat[tri[0]])
                    if np.linalg.norm(face) < 1e-10:
                        continue
                    if face @ n.reshape(-1, 3)[tri].sum(0) < 0:
                        tri = [tri[0], tri[2], tri[1]]
                    g["i"] += [t + g["count"] for t in tri]
        g["count"] += rows * cols
        for key, value in (("p", p), ("n", n), ("t", np.concatenate([tan, np.ones_like(tan[..., :1])], -1)),
                           ("a", metres + c["offset"]), ("b", light)):
            g[key].append(value.reshape(-1, value.shape[-1]))
    blob, views, accessors, primitives, materials = b"", [], [], [], []

    def add(array, kind, component, bounds=False):
        nonlocal blob
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=array.nbytes))
        entry = dict(bufferView=len(views) - 1, componentType=component, count=len(array), type=kind)
        if bounds:
            entry.update(min=array.min(0).tolist(), max=array.max(0).tolist())
        accessors.append(entry)
        blob += array.tobytes()
        return len(accessors) - 1

    for mat, g in groups.items():
        data = {k: np.concatenate(g[k]).astype("<f4") for k in "pntab"}
        materials.append(dict(name=mat))
        primitives.append(dict(material=len(materials) - 1, indices=add(np.array(g["i"], "<u4"), "SCALAR", 5125), attributes=dict(
            POSITION=add(data["p"], "VEC3", 5126, True), NORMAL=add(data["n"], "VEC3", 5126), TANGENT=add(data["t"], "VEC4", 5126),
            TEXCOORD_0=add(data["a"], "VEC2", 5126), TEXCOORD_1=add(data["b"], "VEC2", 5126))))
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0, name="BLOCKOUT_corner")],
               meshes=[dict(name="BLOCKOUT_corner", primitives=primitives)], materials=materials, accessors=accessors,
               bufferViews=views, buffers=[dict(byteLength=len(blob))])
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text
                     + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
    return sum(len(g["i"]) for g in groups.values()) // 3


def main():
    samples = int(sys.argv[1]) if len(sys.argv) > 1 else 256
    build_scene()
    init_worker()
    rng = np.random.default_rng(7)
    charts = [box_chart(b, f, rng) for b in boxes if b["mesh"] for f in b["faces"]]
    for c in cylinders:
        charts += cylinder_charts(c, rng)
    height = pack(charts)
    points, normals = [], []
    for c in charts:
        u, v = np.meshgrid(np.linspace(0, 1, c["w"], dtype=F), np.linspace(0, 1, c["h"], dtype=F))
        _, n, flat = c["surface"](u, v)
        points.append((flat + n * 0.004).reshape(-1, 3).astype(F))
        normals.append(n.reshape(-1, 3).astype(F))
    p, n = np.concatenate(points), np.concatenate(normals)
    valid = ~inside_any(p)
    keep = np.flatnonzero(valid)
    print(f"{len(charts)} charts, atlas {ATLAS_WIDTH}x{height}, {len(keep)} texels, {len(boxes)} boxes", flush=True)
    order = np.array_split(keep, max(1, len(keep) // 1500))
    result = np.zeros((len(p), 3, 3), F)
    with Pool(6, init_worker) as pool:
        for ids, part in zip(order, pool.map(bake_chunk, [(p[i], n[i], samples, s) for s, i in enumerate(order)], 1)):
            result[ids] = part
    atlas, at = np.zeros((3, height, ATLAS_WIDTH, 3), F), 0
    for c in charts:
        count = c["w"] * c["h"]
        block = result[at:at + count].reshape(c["h"], c["w"], 9)
        block = smooth_and_fill(block, valid[at:at + count].reshape(c["h"], c["w"])).reshape(c["h"], c["w"], 3, 3)
        if c["flip"]:
            block = block.transpose(1, 0, 2, 3)
        atlas[:, c["y"]:c["y"] + block.shape[0], c["x"]:c["x"] + block.shape[1]] = block.transpose(2, 0, 1, 3)
        at += count
    for name, layer in zip(("sky", "fire", "lamp"), atlas):
        write_hdr(OUT / f"light_{name}.hdr", layer)
        print(f"{name}: mean {layer.mean():.4f} max {layer.max():.2f}")
    print("triangles", write_glb(OUT / "BLOCKOUT_corner.glb", charts, height))


if __name__ == "__main__":
    main()
