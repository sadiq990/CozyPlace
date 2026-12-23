"""Builds the test corner from separate stones, boards, beams, and props.
Everything is still a BLOCKOUT: shapes and light are real, materials are not scans yet."""
import bpy
import numpy as np
from mathutils import Vector, noise

from corner_scene import WINDOW

rng = np.random.default_rng(11)
parts = {}  # material -> lists of vertices, faces, UVs and tints
cores = []  # Solid blocks that only stop light. They are never exported.


def to_blender(p):
    """Godot is Y up, Blender is Z up."""
    return (float(p[0]), -float(p[2]), float(p[1]))


def turn(yaw=0, pitch=0, roll=0):
    y, p, r = np.radians([yaw, pitch, roll])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    rz = np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
    return ry @ rx @ rz


def add(mat, verts, faces, uvs, tint):
    part = parts.setdefault(mat, dict(v=[], f=[], uv=[], t=[]))
    base = len(part["v"])
    part["v"] += [to_blender(v) for v in verts]
    part["f"] += [[i + base for i in f] for f in faces]
    part["uv"] += uvs
    part["t"] += [tint] * len(verts)


def tone(spread=0.18, warm=0.05):
    """A slightly different colour for every piece."""
    k, w = 1 + rng.uniform(-spread, spread), rng.uniform(-warm, warm)
    return (k * (1 + w), k, k * (1 - w), 1.0)


def rough(p, seed, scale, amount):
    q = Vector((p[0] * scale + seed, p[1] * scale - seed, p[2] * scale + seed * .5))
    return np.array(noise.noise_vector(q)) * amount


def block(mat, lo, hi, faces="xXyYzZ", bevel=0.006, step=0.25, rotation=None, warp=(0, 1), chip=(0, 1), tint=None, grain=None, skew=0):
    """Rounded box. warp and chip are (metres, frequency) of large and small unevenness."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    c, h, seed = (lo + hi) / 2, (hi - lo) / 2, rng.uniform(-50, 50)
    b = min(bevel, h.min() * .95)
    grain = int(h.argmax()) if grain is None else grain
    shift, index, verts, quads, uvs = rng.random(2) * 4, {}, [], [], []
    lean = rng.uniform(-skew, skew, (3, 3)) * (1 - np.eye(3))

    def cuts(half):
        inner = np.linspace(-half + b, half - b, max(1, int(round((half - b) * 2 / step))) + 1)
        return np.unique(np.round(np.concatenate([[-half, -half + b * .35], inner, [half - b * .35, half]]), 6))

    def vertex(p):
        key = tuple(np.round(p, 5))
        if key not in index:
            core = np.clip(p, -(h - b), h - b)
            d = p - core
            q = core + b * d / max(np.linalg.norm(d), 1e-9)
            q = q + lean @ q
            q = q + rough(q + c, seed, warp[1], warp[0]) + rough(q + c, seed + 9, chip[1], chip[0])
            index[key] = len(verts)
            verts.append((rotation @ q if rotation is not None else q) + c)
        return index[key]

    for face in faces:
        a = "xyz".index(face.lower())
        sign = 1 if face.isupper() else -1
        others = [k for k in range(3) if k != a]
        ua = grain if grain in others else max(others, key=lambda k: h[k])
        va = [k for k in others if k != ua][0]
        us, vs = cuts(h[ua]), cuts(h[va])
        flip = np.cross(np.eye(3)[ua], np.eye(3)[va])[a] * sign < 0
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                quad, tex = [], []
                for u, v in ((us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1])):
                    p = np.zeros(3)
                    p[a], p[ua], p[va] = sign * h[a], u, v
                    quad.append(vertex(p))
                    tex.append((u + shift[0] + a * .37, v + shift[1] + a * .61))
                quads.append(quad[::-1] if flip else quad)
                uvs.append(tex[::-1] if flip else tex)
    add(mat, verts, quads, uvs, tint or tone())


def lathe(mat, centre, profile, segments=28, rotation=None, warp=(0, 1), tint=None, along=False, squash=1.0):
    """Turns (radius, height) points around Y. along: wood grain follows the axis."""
    centre, seed, shift = np.array(centre, float), rng.uniform(-50, 50), rng.random(2) * 4
    girth = max(r for r, _ in profile) * 2 * np.pi
    run = np.concatenate([[0], np.cumsum([np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(profile, profile[1:])])])
    verts, quads, uvs = [], [], []
    for r, y in profile:
        for s in range(segments):
            angle = 2 * np.pi * s / segments
            p = np.array([np.cos(angle) * r, y, np.sin(angle) * r * squash])
            if warp[0] and r > 1e-4:
                p += rough(p, seed, warp[1], warp[0])
            verts.append((rotation @ p if rotation is not None else p) + centre)
    for k in range(len(profile) - 1):
        for s in range(segments):
            n = (s + 1) % segments
            quads.append([k * segments + s, (k + 1) * segments + s, (k + 1) * segments + n, k * segments + n])
            tex = [(s / segments * girth, run[k]), (s / segments * girth, run[k + 1]), ((s + 1) / segments * girth, run[k + 1]), ((s + 1) / segments * girth, run[k])]
            uvs.append([(b + shift[0], a + shift[1]) if along else (a + shift[0], b + shift[1]) for a, b in tex])
    add(mat, verts, quads, uvs, tint or tone(.1))


def sheet(mat, surface, nu, nv, size, tint=None):
    verts = [np.array(surface(i / nu, j / nv), float) for j in range(nv + 1) for i in range(nu + 1)]
    quads, uvs = [], []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            quads.append([a, a + 1, a + nu + 2, a + nu + 1])
            uvs.append([(x / nu * size[0], y / nv * size[1]) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))])
    add(mat, verts, quads, uvs, tint or tone(.05))


def spans(start, end, low, high):
    """Cuts a length into random pieces."""
    marks = [start]
    while end - marks[-1] > high * 1.25:
        marks.append(marks[-1] + rng.uniform(low, high))
    if len(marks) > 1 and end - marks[-1] < low:
        marks.pop()
    return list(zip(marks, marks[1:] + [end]))


def log(centre, radius, length, yaw, pitch=0):
    half, r = length / 2, radius
    profile = [(0, -half), (r * .5, -half - .002), (r * .93, -half), (r, -half + .008)]
    profile += [(r, y) for y in np.linspace(-half, half, 12)[1:-1]] + [(r, half - .008), (r * .93, half), (r * .5, half + .002), (0, half)]
    lathe("log", centre, profile, 26, turn(yaw, pitch + 90), (radius * .30, 9), tone(.2), True, rng.uniform(.86, 1))


def shell():
    w, (y0, y1), (z0, z1) = WINDOW, WINDOW["y"], WINDOW["z"]
    cores.extend([((-.3, -.2, -.3), (3.9, -.02, 3.9)), ((-.3, 2.53, -.3), (3.9, 2.7, 3.9)), ((-.3, -.1, -.3), (3.9, 2.6, -.02)),
                  ((3.62, -.1, -.1), (3.9, 2.6, 3.9)), ((-.3, -.1, 3.62), (3.9, 2.6, 3.9)), ((-.2, -.1, -.1), (-.02, y0 - .002, 3.7)),
                  ((-.2, y1 + .002, -.1), (-.02, 2.6, 3.7)), ((-.2, .5, -.1), (-.02, 2.2, z0 - .002)), ((-.2, .5, z1 + .002), (-.02, 2.2, 3.7))])
    bend = (.0035, 1.7)
    for a, b in spans(0, 3.6, .13, .19):  # Floor planks.
        offset = rng.uniform(.3, 2.2)
        for lo, hi in ((0, offset), (offset, min(offset + 1.9, 3.6)), (offset + 1.9, 3.6)):
            if hi - lo > .05:
                drop = rng.uniform(0, .003)
                block("floor", (a + .0015, -.02 - drop, lo + .001), (b - .0015, -drop, hi - .001), "xXYzZ", .004, .3, warp=(.0015, 2))
    rows = spans(0, 2.5, .15, .21)
    for a, b in rows:  # Wall boards, each a little proud of the next.
        def board(lo, hi, faces):
            block("wall", lo, hi, faces, .007, .4, warp=bend)
        d = rng.uniform(0, .006, 4)
        board((-.02, a + .002, -.02), (3.62, b - .002, d[0]), "yYZ")
        board((3.6 - d[1], a + .002, 0), (3.62, b - .002, 3.6), "xyY")
        board((0, a + .002, 3.6 - d[2]), (3.6, b - .002, 3.62), "yYz")
        pieces = [(0, 3.6)] if b <= y0 or a >= y1 else [(0, z0), (z1, 3.6)]
        for lo, hi in pieces:
            board((-.02, a + .002, lo), (d[3], b - .002, hi), "XyYzZ")
    for a, b in spans(0, 3.6, .14, .2):
        block("wall", (0, 2.5 - rng.uniform(0, .005), a + .002), (3.6, 2.52, b - .002), "yzZ", .006, .4, warp=bend)
    hewn = dict(bevel=.026, step=.09, warp=(.012, 2.3), chip=(.005, 11))
    for x in (.42, 1.52, 2.62):
        block("beam", (x, 2.285, -.01), (x + .18, 2.52, 3.61), "xXy", rotation=turn(rng.uniform(-.4, .4)), **hewn)
    block("beam", (-.02, 0, -.02), (.17, 2.5, .17), "XZ", **hewn)


def window():
    (y0, y1), (z0, z1) = WINDOW["y"], WINDOW["z"]
    trim = dict(bevel=.006, step=.3, warp=(.002, 2))
    for lo, hi, f in (((-.2, y0 - .02, z0), (.0, y0, z1), "Y"), ((-.2, y1, z0), (0, y1 + .02, z1), "y"),
                      ((-.2, y0, z0 - .02), (0, y1, z0), "Z"), ((-.2, y0, z1), (0, y1, z1 + .02), "z")):
        block("beam", lo, hi, f, 0.001, .3)
    block("beam", (-.02, y0 - .045, z0 - .15), (.13, y0, z1 + .15), "XyYzZ", **{**trim, "bevel": .012})
    block("beam", (0, y0 - .13, z0 - .11), (.026, y0 - .045, z1 + .11), "XyzZ", **trim)
    block("beam", (0, y1, z0 - .14), (.034, y1 + .13, z1 + .14), "XyYzZ", **trim)
    for lo, hi in ((z0 - .115, z0), (z1, z1 + .115)):
        block("beam", (0, y0, lo), (.028, y1, hi), "XzZ", **trim)
    middle, bar = (z0 + z1) / 2, y0 + .60
    for lo, hi in (((-.15, y0, z0), (-.10, y0 + .055, z1)), ((-.15, y1 - .05, z0), (-.10, y1, z1)), ((-.15, y0, z0), (-.10, y1, z0 + .05)),
                   ((-.15, y0, z1 - .05), (-.10, y1, z1)), ((-.155, y0, middle - .035), (-.095, y1, middle + .035)),
                   ((-.14, bar - .012, z0), (-.105, bar + .012, middle)), ((-.14, bar - .012, middle), (-.105, bar + .012, z1))):
        block("beam", lo, hi, bevel=.006, step=.4)
    rod = .115
    lathe("iron", (rod, y1 + .21, (z0 + z1) / 2), [(0, -.92), (.02, -.91), (.02, -.88), (.009, -.875), (.009, .875), (.02, .88), (.02, .91), (0, .92)], 12, turn(0, 90))
    for start, width in ((z0 - .20, .30), (z1 - .08, .32)):  # Curtains in soft folds.
        phase = rng.uniform(0, 6)
        def cloth(u, v, start=start, width=width, phase=phase):
            fold = np.sin(u * 2 * np.pi * 4.2 + phase + np.sin(v * 3 + phase) * .5) + .35 * np.sin(u * 2 * np.pi * 11 + phase * 2)
            gather = 1 - .16 * np.sin(np.pi * min(v * 1.25, 1))
            return (rod + fold * (.014 + .012 * v), y1 + .22 - v * 1.52, start + width / 2 + (u - .5) * width * gather)
        sheet("linen", cloth, 72, 26, (.9, 1.5))


def fireplace():
    x0, x1, ox0, ox1, front, lintel = .62, 2.08, .95, 1.75, .52, .98
    cores.extend([((x0 + .06, 0, 0), (ox0 - .05, 2.52, front - .07)), ((ox1 + .05, 0, 0), (x1 - .06, 2.52, front - .07)),
                  ((x0 + .06, lintel + .05, 0), (x1 - .06, 2.52, front - .07)), ((ox0, 0, 0), (ox1, .16, front)), ((.60, 0, .5), (2.1, .09, .90))])
    bed = dict(bevel=0, step=.12, warp=(.004, 6))
    block("mortar", (x0 + .03, 0, .0), (ox0 - .012, 2.5, front - .035), "xXZ", **bed)
    block("mortar", (ox1 + .012, 0, .0), (x1 - .03, 2.5, front - .035), "xXZ", **bed)
    block("mortar", (ox0 - .02, lintel + .02, 0), (ox1 + .02, 2.5, front - .035), "yZ", **bed)

    def stone(lo, hi, faces):
        size = np.array(hi) - lo
        block("stone", lo, hi, faces, min(.020, size[1] * .25), .04, warp=(.017, 6.5), chip=(.007, 21), tint=tone(.34, .08), skew=.08)
    gap, rows = .007, spans(.0, 2.5, .10, .19)
    block("stone", (ox0 - .14, lintel, .30), (ox1 + .14, lintel + .17, front + .012), "xXyYZ", .02, .05, warp=(.012, 3.5), chip=(.004, 22), tint=tone(.05))
    for a, b in rows:
        for lo, hi in ((x0, x1),) if a >= lintel + .10 else ((x0, ox0), (ox1, x1)):
            lifted = max(a, lintel + .17) if (a < lintel + .17 and lo == x0 and hi == x1) else a
            for s, e in spans(lo, hi, .10, .27):
                if b - lifted < .05:
                    continue
                if b > lintel and lifted < lintel + .17:  # Do not run into the lintel.
                    s, e = (s, min(e, ox0 - .15)) if s < ox0 else (max(s, ox1 + .15), e)
                    if e - s < .05:
                        continue
                stone((s + gap, lifted + gap, front - .12 + rng.uniform(-.01, 0)), (e - gap, b - gap, front + rng.uniform(-.006, .016)), "xXyYZ")
        for s, e in spans(0, front - .12, .14, .28):
            stone((x0 - rng.uniform(-.006, .012), a + gap, s + gap), (x0 + .12, b - gap, e - gap), "xyYzZ")
            stone((x1 - .12, a + gap, s + gap), (x1 + rng.uniform(-.006, .012), b - gap, e - gap), "XyYzZ")
    # Firebox in sooty brick.
    course = np.arange(.2, lintel, .071)
    for k, y in enumerate(course):
        top = min(y + .064, lintel + .01)
        for i in range(-1, 5):
            s = ox0 + (i + (k % 2) * .5) * .213
            lo, hi = max(s, ox0), min(s + .206, ox1)
            if hi - lo > .02:
                block("soot", (lo, y, .02), (hi, top, .055 + rng.uniform(0, .005)), "xXyYZ", .006, .07, warp=(.003, 14))
        for i in range(-1, 3):
            s = .05 + (i + (k % 2) * .5) * .213
            lo, hi = max(s, .05), min(s + .206, front - .03)
            if hi - lo > .02:
                block("soot", (ox0 - .03, y, lo), (ox0 + rng.uniform(.0, .005), top, hi), "XyYzZ", .006, .07, warp=(.003, 14))
                block("soot", (ox1 - rng.uniform(.0, .005), y, lo), (ox1 + .03, top, hi), "xyYzZ", .006, .07, warp=(.003, 14))
    block("mortar", (ox0 - .03, .1, .02), (ox1 + .03, lintel, .046), "Z", **bed)
    block("mortar", (ox0 - .03, .1, .02), (ox0 - .009, lintel, front - .04), "X", **bed)
    block("mortar", (ox1 + .009, .1, .02), (ox1 + .03, lintel, front - .04), "x", **bed)
    block("soot", (ox0, lintel, .0), (ox1, lintel + .02, .32), "y", 0, .1)
    for i in range(4):
        for j in range(3):
            block("soot", (ox0 + i * .2 + .003, .14, .04 + j * .165), (ox0 + i * .2 + .197, .2 + rng.uniform(-.003, .003), .2 + j * .165), "xXYzZ", .007, .07, warp=(.003, 12))
    # Raised hearth: a course of stones under thick slabs.
    block("mortar", (.56, 0, .5), (2.14, .125, .93), "xXZ", **bed)
    for s, e in spans(.52, 2.18, .18, .36):
        stone((s + gap, .004, .84), (e - gap, .115, .965 + rng.uniform(-.008, .008)), "xXyYZ")
    for lo, hi in ((.505, .72), (.72, .93)):
        stone((.525, .004, lo), (.62, .115, hi - gap), "xyYzZ")
        stone((2.08, .004, lo), (2.175, .115, hi - gap), "XyYzZ")
    for lo, hi in ((.525, .745), (.745, .995)):
        for s, e in spans(.495, 2.205, .30, .52):
            block("stone", (s + .004, .112, lo + .004), (e - .004, .172 + rng.uniform(-.004, .003), hi - .004), "xXyYzZ", .013, .06, warp=(.006, 4), chip=(.003, 20), tint=tone(.18, .05), skew=.01)
    block("beam", (.42, 1.25, .40), (2.28, 1.42, .75), rotation=turn(.4, 0, -.25), bevel=.024, step=.07, warp=(.013, 2.2), chip=(.005, 10))
    for x in (1.16, 1.36, 1.56):  # Iron grate.
        block("iron", (x - .009, .245, .16), (x + .009, .263, .47), bevel=.004)
        for z in (.18, .45):
            block("iron", (x - .008, .19, z - .008), (x + .008, .25, z + .008), "xXzZ", bevel=.003)
    log((1.33, .316, .24), .056, .54, 86)
    log((1.38, .312, .38), .050, .50, 98)
    log((1.35, .408, .31), .048, .47, 70, 5)
    log((1.42, .398, .40), .026, .36, 118, -7)


def props():
    for row, (count, y) in enumerate(((5, .066), (4, .178), (3, .288))):  # Firewood.
        for i in range(count):
            log((2.32 + row * .062 + i * .127 + rng.uniform(-.006, .006), y, .245 + rng.uniform(-.03, .03)), rng.uniform(.054, .066), rng.uniform(.34, .40), rng.uniform(-5, 5))
    r, c = turn(-3), np.array([2.86, 0, .64])
    for i in range(3):  # Table.
        p = r @ np.array([0, 0, (i - 1) * .188])
        block("beam", c + p + [-.41, .665, -.092], c + p + [.41, .698 + rng.uniform(-.0015, .0015), .092], bevel=.007, step=.12, rotation=r, warp=(.0025, 3), tint=tone(.10))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = r @ np.array([sx * .35, .335, sz * .23])
            block("beam", c + p - [.024, .335, .024], c + p + [.024, .335, .024], "xXyzZ", .008, .2, rotation=r @ turn(0, sz * 1.0, -sx * 1.0), warp=(.002, 4), tint=tone(.08))
        p = r @ np.array([sx * .35, .615, 0])
        block("beam", c + p - [.011, .045, .22], c + p + [.011, .045, .22], "xXy", .004, .2, rotation=r, tint=tone(.08))
    for sz in (-1, 1):
        p = r @ np.array([0, .615, sz * .23])
        block("beam", c + p - [.34, .045, .011], c + p + [.34, .045, .011], "yzZ", .004, .2, rotation=r, tint=tone(.08))
    top = .70
    glaze = (.62, .66, .62, 1)
    lathe("ceramic", (2.72, top, .62), [(0, .001), (.058, .001), (.064, .008), (.066, .02), (.082, .06), (.088, .095), (.080, .13), (.056, .162), (.030, .182), (.021, .196), (.021, .212), (0, .213)], 40, tint=glaze)
    lathe("iron", (2.72, top + .21, .62), [(.012, 0), (.012, .05), (.018, .055), (.018, .085), (0, .086)], 16)
    lathe("shade", (2.72, .93, .62), [(.163, 0), (.165, .003), (.160, .02), (.105, .215), (.105, .22), (.101, .22), (.101, .214), (.156, .02), (.160, .003), (.163, 0)], 48, tint=(1, 1, 1, 1))
    cup = (3.04, top, .78)
    lathe("ceramic", cup, [(0, .002), (.030, .002), (.036, .006), (.040, .02), (.0415, .05), (.0405, .088), (.0415, .092), (.040, .095), (.0375, .092), (.037, .05), (.035, .014), (0, .010)], 36, tint=(1.05, .95, .82, 1))
    lathe("log", cup, [(.0372, .074), (0, .074)], 24, tint=(.35, .28, .22, 1))
    def handle(u, v):
        a, t = np.pi * (u - .5) * 1.08, v * 2 * np.pi
        ring = .025 + .0052 * np.cos(t)
        return np.array(cup) + turn(-40) @ np.array([.038 + ring * np.cos(a), .049 + ring * np.sin(a) * 1.12, .0062 * np.sin(t)])
    sheet("ceramic", handle, 18, 10, (.1, .03), (1.05, .95, .82, 1))
    y = top
    for size, yaw, tint in (((.125, .030, .180), 14, (.42, .23, .18, 1)), ((.115, .022, .165), 5, (.23, .30, .27, 1))):  # Books.
        q, m = turn(yaw), np.array([3.02, y + size[1] / 2, .56])
        half = np.array(size) / 2
        block("linen", m - half * [.96, .80, .97], m + half * [.96, .80, .97], bevel=.001, rotation=q, tint=(1.25, 1.2, 1.1, 1))
        for s in (-1, 1):
            cover = np.array([0, s * (half[1] - .0015), 0])
            block("linen", m + cover - [half[0], .0015, half[2]], m + cover + [half[0], .0015, half[2]], bevel=.0014, rotation=q, tint=tint)
        spine = q @ np.array([-half[0], 0, 0])
        block("linen", m + spine - [.003, half[1], half[2]], m + spine + [.003, half[1], half[2]], bevel=.0028, rotation=q, tint=tint)
        y += size[1]
    lathe("beam", (.42, .40, 1.05), [(0, 0), (.15, 0), (.168, .006), (.174, .018), (.172, .032), (.160, .040), (.08, .036), (0, .034)], 40, warp=(.004, 7))  # Stool.
    for k in range(3):
        a = 2.1 * k + .5
        q = np.array([np.cos(a), 0, np.sin(a)])
        lean = turn(0, np.degrees(-q[2] * -.16), np.degrees(q[0] * .16))
        lathe("beam", (.42 + q[0] * .128, .205, 1.05 + q[2] * .128), [(0, -.205), (.013, -.205), (.016, -.19), (.021, -.02), (.018, .2)], 14, lean, (.002, 9), along=True)
    base = turn(-4)
    def rug(u, v):  # Woven rug with a lazy ripple and one lifted corner.
        p = np.array([(u - .5) * 1.6, 0, (v - .5) * 1.15])
        edge = min(u, 1 - u, v, 1 - v)
        p[0] += .008 * np.sin(v * 13)
        p[2] += .007 * np.sin(u * 11 + 1)
        lift = .012 + .004 * np.sin(u * 9 + v * 4) + .003 * np.sin(v * 17) + .035 * max(0, u + v - 1.86)
        p[1] = lift if edge > .012 else .001
        return np.array([1.52, 0, 1.85]) + base @ p
    sheet("rug", lambda u, v: rug(u, 1 - v), 60, 46, (1.6, 1.15), (1, 1, 1, 1))


def make_meshes():
    """Returns the joined room and the list of light blockers."""
    shell(), window(), fireplace(), props()
    pieces = []
    for mat, part in parts.items():
        mesh = bpy.data.meshes.new(mat)
        mesh.from_pydata(part["v"], [], part["f"])
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([c for f in part["uv"] for c in f]).ravel())
        mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array(part["t"]).ravel())
        mesh.materials.append(bpy.data.materials.new(mat))
        mesh.shade_smooth()
        obj = bpy.data.objects.new(mat, mesh)
        bpy.context.collection.objects.link(obj)
        pieces.append(obj)
    for obj in pieces:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    room = bpy.context.view_layer.objects.active
    room.name = room.data.name = "BLOCKOUT_corner"
    blockers = []
    for lo, hi in cores:
        points = [to_blender([(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]]) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        mesh = bpy.data.meshes.new("core")
        mesh.from_pydata(points, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        obj = bpy.data.objects.new("core", mesh)
        bpy.context.collection.objects.link(obj)
        blockers.append(obj)
    return room, blockers
