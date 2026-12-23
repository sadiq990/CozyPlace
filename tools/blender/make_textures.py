"""Temporary tileable textures for the test corner. Real scans replace them in Phase 2.
Writes <name>_albedo.png (alpha = roughness) and <name>_normal.png. U runs along the grain."""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from corner_scene import ALBEDO, OUT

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


def planed(name, shine):
    """Sawn board without seams. The boards themselves are separate models."""
    g, fine = grain()
    knots = np.zeros((N, N))
    for _ in range(5):
        kx, ky, size = rng.random(), rng.random(), rng.uniform(.008, .016)
        d = np.hypot(((xx - kx + .5) % 1 - .5) / 1.7, (yy - ky + .5) % 1 - .5) / size
        knots = np.maximum(knots, np.exp(-d ** 2) * .9 + .3 * np.exp(-(d - 1.6) ** 2 * 6))
    wear, dirt = noise(1.8, 2, 1), noise(1.4, 3, 1)
    save(name, (.45 + g) * (1 - .62 * knots) * (.72 + .55 * wear) * (.8 + .4 * dirt), noise(1.7, 4, 1),
         shine + .30 * wear + .16 * (1 - fine), g * .5 + wear * .3 - knots * .2, 2.2)


def beam():
    g, fine = grain()
    hewn = gaussian_filter(noise(1.3, 1.6, 1, 5), 5, mode="wrap")
    cracks = np.clip((noise(1.1, 40, 1) - .74) * 9, 0, 1)
    save("beam", (.5 + g) * (1 - .75 * cracks) * (.7 + .6 * hewn), noise(1.6), .62 + .25 * fine, g * .25 + hewn * 1.3 - cracks * .8, 3.5)
    bark = np.abs(noise(1.25, 5, 1, 3) - .5) * 5
    save("log", .35 + bark * .7, noise(1.5), .8 + .15 * fine, np.clip(bark, 0, 1), 6)


def stone():
    coarse, medium, fine = noise(1.7), noise(1.05), noise(.45)
    pits = np.clip((noise(.9, 1, 1, 12) - .66) * 6, 0, 1)
    lichen = np.clip((noise(1.5, 1, 1, 3) - .62) * 6, 0, 1)
    tone = (.45 + .6 * coarse + .5 * medium + .25 * fine) * (1 - .5 * pits) * (1 + .35 * lichen)
    save("stone", tone, noise(1.6), .70 + .25 * medium, medium * 2.2 + fine * .7 - pits * 1.2, 4)
    save("mortar", .7 + .6 * fine, noise(1.5), .95 + 0 * fine, fine * 1.4 + medium, 4)
    save("soot", .4 + 1.1 * medium, noise(1.5), .88 + .1 * fine, medium * 1.5 + fine * .5, 4)
    save("iron", .7 + .6 * medium, noise(1.5), .45 + .3 * medium, fine, 2)


def cloth():
    weave = .5 + .25 * np.sin(2 * np.pi * xx * 128) * np.sign(np.sin(2 * np.pi * yy * 64)) + .25 * np.sin(2 * np.pi * yy * 128)
    stripe = 1 - .45 * ((yy * 5 % 1) < .16)
    save("rug", (.5 + weave * .7) * stripe * (.7 + .6 * noise(1.4)), noise(1.8), .93 + 0 * weave, weave + noise(.8) * .5, 1.6)
    save("shade", .8 + .3 * weave, noise(1.8), .9 + 0 * weave, weave, .8)
    slub = noise(.8, 8, 1) + noise(.8, 1, 8)
    save("linen", .5 + .3 * weave + .35 * slub, noise(1.8), .93 + 0 * weave, weave * .8 + slub * .5, 1.3)
    glaze = noise(1.9)
    save("ceramic", .85 + .3 * glaze + .2 * (noise(.4) > .86), glaze, .22 + .25 * glaze, glaze, 1)


planed("floor", .30)
planed("wall", .52)
beam()
stone()
cloth()
print("textures written")
