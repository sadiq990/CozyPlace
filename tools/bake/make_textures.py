"""Temporary tileable textures for the test corner. Real scans replace them in Phase 2.
Writes <name>_albedo.png (alpha = roughness) and <name>_normal.png. U runs along the grain."""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from bake_corner import ALBEDO, OUT

N = 1024
rng = np.random.default_rng(3)
yy, xx = np.mgrid[0:N, 0:N] / N


def noise(beta, along=1.0, across=1.0, low=0):
    """Tileable noise in 0..1. along/across stretch the features on U and V."""
    fy, fx = np.fft.fftfreq(N)[:, None] * N / across, np.fft.fftfreq(N)[None] * N / along
    f = np.hypot(fx, fy)
    amp = np.where(f > low, np.maximum(f, 1e-3) ** -beta, 0)
    a = np.fft.ifft2(np.fft.fft2(rng.normal(size=(N, N))) * amp).real
    return np.clip((a - a.mean()) / a.std() * 0.2 + 0.5, 0, 1)


def save(name, tone, tint, rough, height, depth, material=None):
    mean = np.array(ALBEDO[material or name])
    color = tone[..., None] * (1 + (tint[..., None] - .5) * np.array([0.10, 0.0, -0.22]))
    color = np.clip(color / color.mean((0, 1)) * mean, 0.004, 0.9)
    srgb = np.where(color < .0031308, color * 12.92, 1.055 * color ** (1 / 2.4) - .055)
    rgba = np.dstack([srgb, np.clip(rough, .05, 1)])
    Image.fromarray((rgba * 255 + .5).astype(np.uint8)).save(OUT / f"{name}_albedo.png")
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * depth
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * depth
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * .5 + .5) * 255 + .5).astype(np.uint8)).save(OUT / f"{name}_normal.png")


def grain():
    warp = noise(2.2, 6, 1)
    rings = .5 + .5 * np.sin(2 * np.pi * (yy * 17 + (warp - .5) * 5))
    fine = noise(.7, 50, 1)
    return .58 * fine + .07 * rings + .35 * noise(1.6, 9, 1), fine


def boards(name, count, gap, shine, joints):
    g, fine = grain()
    row = (yy * count).astype(int)
    v = yy * count - row
    shift, joint = rng.random(count), np.ones((N, N))
    tone, tint = rng.uniform(.72, 1.25, (count, 2)), rng.random((count, 2))
    half = ((xx + shift[row]) % 1 > .5).astype(int) if joints else np.zeros((N, N), int)
    if joints:
        u = (xx + shift[row]) % .5
        joint = np.clip(np.minimum(u, .5 - u) * N / 2.5, 0, 1)
    rolled = np.empty_like(g)
    for r in range(count):  # Slide the grain so neighbouring boards differ.
        rolled[row == r] = np.roll(g, int(rng.integers(N)), 1)[row == r]
    edge = np.clip(np.minimum(v, 1 - v) * N / count / gap, 0, 1) * joint
    wear = noise(1.8, 2, 1)
    save(name, (.5 + rolled) * tone[row, half] * (.22 + .78 * edge) * (.85 + .3 * wear), tint[row, half],
         shine + .28 * wear + .16 * (1 - fine) + .3 * (1 - edge), edge * .7 + rolled * .22, 3.2)


def beam():
    g, fine = grain()
    hewn = gaussian_filter(noise(1.3, 1.6, 1, 5), 5, mode="wrap")
    cracks = np.clip((noise(1.1, 40, 1) - .74) * 9, 0, 1)
    save("beam", (.5 + g) * (1 - .75 * cracks) * (.7 + .6 * hewn), noise(1.6), .62 + .25 * fine, g * .25 + hewn * 1.3 - cracks * .8, 3.5)
    bark = np.abs(noise(1.25, 5, 1, 3) - .5) * 5
    save("log", .35 + bark * .7, noise(1.5), .8 + .15 * fine, np.clip(bark, 0, 1), 6)


def stone():
    cells, aspect = 7, 1.7
    pts = np.stack(np.meshgrid(np.arange(cells), np.arange(int(cells * aspect)), indexing="ij"), -1).reshape(-1, 2).astype(float)
    pts[:, 0] += (pts[:, 1] % 2) * .5
    pts = (pts + rng.uniform(-.27, .27, pts.shape)) / [cells, int(cells * aspect)]
    wx, wy = xx + (noise(1.9) - .5) * .07, yy + (noise(1.9) - .5) * .07
    d1, d2, owner = np.full((N, N), 9.), np.full((N, N), 9.), np.zeros((N, N), int)
    for i, (px, py) in enumerate(pts):
        dx, dy = (wx - px + .5) % 1 - .5, ((wy - py + .5) % 1 - .5) * aspect
        d = np.hypot(dx, dy)
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        owner, d1 = np.where(near, i, owner), np.where(near, d, d1)
    face = np.clip((d2 - d1) * 26, 0, 1) ** .6
    rough = noise(1.15)
    tone = rng.uniform(.62, 1.3, len(pts))[owner] * (.55 + .9 * rough)
    save("stone", np.where(face > .35, tone, .55 + .4 * rough) * (.5 + .5 * face), rng.random(len(pts))[owner],
         .74 + .22 * rough, face * 2.6 + rough * .9, 4)
    save("soot", .5 + rough, noise(1.5), .92 + 0 * rough, rough, 4)


def cloth():
    weave = .5 + .25 * np.sin(2 * np.pi * xx * 128) * np.sign(np.sin(2 * np.pi * yy * 64)) + .25 * np.sin(2 * np.pi * yy * 128)
    stripe = 1 - .45 * ((yy * 5 % 1) < .16)
    save("rug", (.5 + weave * .7) * stripe * (.7 + .6 * noise(1.4)), noise(1.8), .93 + 0 * weave, weave + noise(.8) * .5, 1.6)
    save("shade", .8 + .3 * weave, noise(1.8), .9 + 0 * weave, weave, .8)
    glaze = noise(1.9)
    save("ceramic", .85 + .3 * glaze + .2 * (noise(.4) > .86), glaze, .22 + .25 * glaze, glaze, 1)


boards("floor", 7, 3.5, .30, True)
boards("wall", 6, 5, .52, False)
beam()
stone()
cloth()
print("textures written")
