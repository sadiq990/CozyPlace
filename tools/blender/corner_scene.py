"""Constants of the test corner shared by the Blender build and the textures.
Positions are in metres in Godot axes: X right, Y up, Z toward the viewer."""
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[2] / "scenes" / "test_corner"

# Mean linear albedo. The bake bounces it and the textures are normalised to it.
ALBEDO = {
    "floor": (0.21, 0.12, 0.065),
    "wall": (0.33, 0.225, 0.14),
    "beam": (0.16, 0.10, 0.06),
    "stone": (0.27, 0.25, 0.225),
    "mortar": (0.19, 0.175, 0.155),
    "soot": (0.055, 0.048, 0.043),
    "log": (0.17, 0.115, 0.075),
    "rug": (0.25, 0.09, 0.065),
    "ceramic": (0.52, 0.47, 0.40),
    "shade": (0.62, 0.52, 0.38),
    "linen": (0.50, 0.45, 0.37),
    "iron": (0.045, 0.043, 0.042),
}
FIRE_POS = np.array([1.35, 0.56, 0.34])
LAMP_POS, LAMP_RADIUS = np.array([2.72, 1.03, 0.62]), 0.03
WINDOW = dict(x=-0.2, y=(0.95, 1.95), z=(1.25, 2.55))


def write_hdr(path, rgb):
    """Radiance RGBE, which Godot imports as a lossless HDR texture."""
    peak = rgb.max(-1)
    m, e = np.frexp(peak)
    scale = np.where(peak > 1e-9, m * 256 / np.maximum(peak, 1e-9), 0)
    rgbe = np.zeros(rgb.shape[:2] + (4,), np.uint8)
    rgbe[..., :3] = np.clip(rgb * scale[..., None], 0, 255)
    rgbe[..., 3] = np.where(peak > 1e-9, e + 128, 0)
    head = f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {rgb.shape[0]} +X {rgb.shape[1]}\n"
    path.write_bytes(head.encode() + rgbe.tobytes())
