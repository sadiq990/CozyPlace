"""Builds the test corner, bakes it in Cycles with one lightmap per light source,
bounces included, and exports it for Godot.
Usage: blender -b --factory-startup --python-exit-code 1 -P tools/blender/bake_corner.py -- [samples] [layers]"""
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corner_scene as corner
from build_corner import make_meshes, to_blender

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
# The shade scatters the lamp light, so that layer needs more samples.
SAMPLES = dict(sky=160, fire=160, lamp=256)
# Limits for single bounced samples, close to the brightest bounced light of each layer.
CLAMP = dict(sky=0.6, fire=1.5, lamp=0.8)
if args:
    SAMPLES = dict.fromkeys(SAMPLES, int(args[0]))
LAYERS = args[1].split(",") if len(args) > 1 else ["sky", "fire", "lamp"]
# Watts. The live strength of each source is set in atmosphere.gd.
SIZE = 1024
FIRE_WATTS, LAMP_WATTS = 14.0, 11.0


def diffuse_material(name, image):
    material = bpy.data.materials.get(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    diffuse = tree.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (*corner.ALBEDO[name], 1)
    result = diffuse.outputs[0]
    if name == "shade":  # Cloth: light also passes through.
        through, mix = tree.nodes.new("ShaderNodeBsdfTranslucent"), tree.nodes.new("ShaderNodeMixShader")
        through.inputs["Color"].default_value = (*corner.ALBEDO[name], 1)
        tree.links.new(result, mix.inputs[1])
        tree.links.new(through.outputs[0], mix.inputs[2])
        # Some light goes straight through, which Cycles can sample without noise.
        clear, weave = tree.nodes.new("ShaderNodeBsdfTransparent"), tree.nodes.new("ShaderNodeMixShader")
        clear.inputs["Color"].default_value = (1.0, 0.86, 0.68, 1)
        weave.inputs[0].default_value = 0.42
        tree.links.new(mix.outputs[0], weave.inputs[1])
        tree.links.new(clear.outputs[0], weave.inputs[2])
        result = weave.outputs[0]
    tree.links.new(result, output.inputs["Surface"])
    target = tree.nodes.new("ShaderNodeTexImage")
    target.image = image
    tree.nodes.active = target


def point_light(name, position, watts, radius):
    data = bpy.data.lights.new(name, "POINT")
    data.energy, data.shadow_soft_size = watts, radius
    light = bpy.data.objects.new(name, data)
    light.location = to_blender(position)
    bpy.context.collection.objects.link(light)
    return light


def make_lights():
    fire = [point_light("fire", corner.FIRE_POS + np.array(o), FIRE_WATTS * share, r)
            for o, share, r in (((-.09, -.02, 0), .35, .07), ((.09, 0, .02), .35, .07), ((0, .13, 0), .3, .06))]
    lamp = [point_light("lamp", corner.LAMP_POS, LAMP_WATTS, corner.LAMP_RADIUS)]
    # The sky is the world, seen through the window. The portal only guides samples.
    window = corner.WINDOW
    data = bpy.data.lights.new("portal", "AREA")
    data.shape, data.size, data.size_y = "RECTANGLE", window["y"][1] - window["y"][0], window["z"][1] - window["z"][0]
    data.cycles.is_portal = True
    portal = bpy.data.objects.new("portal", data)
    portal.location = to_blender((window["x"], sum(window["y"]) / 2, sum(window["z"]) / 2))
    portal.rotation_euler = (0, -np.pi / 2, 0)  # Shines along +X.
    bpy.context.collection.objects.link(portal)
    return dict(fire=fire, lamp=lamp, sky=[portal])


def unwrap(room):
    """Second UV set with one shared texel density. Godot reads it as UV2."""
    layer = room.data.uv_layers.new(name="Lightmap")
    room.data.uv_layers.active = layer
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=np.radians(60), island_margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="ADD", margin=1.5 / SIZE)
    bpy.ops.object.mode_set(mode="OBJECT")
    room.data.uv_layers.active = room.data.uv_layers[0]


def read(image):
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(SIZE, SIZE, 4)[::-1, :, :3].copy()


def denoise(light, position, normal, covered):
    """Averages neighbours that lie on the same surface, in three widening passes."""
    valid = covered & (light.sum(-1) > 1e-6)
    # Rare paths leave single bright texels. No texel may outshine its second brightest neighbour by much.
    level = light.sum(-1)
    around = np.sort([np.roll(level, (dy, dx), (0, 1)) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy], axis=0)
    light = light * np.minimum(1, (around[5] * 1.3 + 1e-6) / np.maximum(level, 1e-6))[..., None]
    for reach in (1, 2, 4):
        total, weights = np.zeros_like(light), np.zeros(light.shape[:2], np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                move = lambda a: np.roll(a, (dy * reach, dx * reach), (0, 1))
                near = ((move(position) - position) ** 2).sum(-1)
                facing = np.clip((move(normal) * normal).sum(-1), 0, 1)
                other = move(light)
                a, b = light.sum(-1), other.sum(-1)
                alike = np.exp(-((a - b) / (0.25 * np.maximum(a, b) + 0.004)) ** 2)
                w = np.exp(-near / (0.02 * reach) ** 2) * facing ** 24 * alike * (move(valid) & valid) * (1 if dx or dy else 1.5)
                total += other * w[..., None]
                weights += w
        light = np.where(valid[..., None], total / np.maximum(weights, 1e-6)[..., None], 0)
    for _ in range(6):  # Grow into the gaps between charts and into hidden texels.
        total, count = np.zeros_like(light), np.zeros(light.shape[:2], np.float32)
        for shift in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            # Gaps take any neighbour. A dark texel on a model only takes light from its own surface.
            near = ((np.roll(position, shift, (0, 1)) - position) ** 2).sum(-1) < 0.03 ** 2
            has = np.roll(valid, shift, (0, 1)) & (~covered | near)
            total += np.roll(light, shift, (0, 1)) * has[..., None]
            count += has
        grow = ~valid & (count > 0)
        light[grow] = (total / np.maximum(count, 1)[..., None])[grow]
        valid = valid | grow
    return light


def make_world():
    """Bright overhead, dark toward the forest floor. Returns the strength socket."""
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    output, back = tree.nodes.new("ShaderNodeOutputWorld"), tree.nodes.new("ShaderNodeBackground")
    coords, split, ramp = (tree.nodes.new(n) for n in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange"))
    for key, value in zip(("From Min", "From Max", "To Min", "To Max"), (-0.285, 0.808, 0.18, 1.6)):
        ramp.inputs[key].default_value = value
    tree.links.new(coords.outputs["Generated"], split.inputs[0])
    tree.links.new(split.outputs["Z"], ramp.inputs["Value"])
    tree.links.new(ramp.outputs[0], back.inputs["Color"])
    tree.links.new(back.outputs[0], output.inputs["Surface"])
    return back.inputs["Strength"]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    room, blockers = make_meshes()
    unwrap(room)
    image = bpy.data.images.new("light", SIZE, SIZE, float_buffer=True)
    for slot in room.material_slots:
        diffuse_material(slot.material.name, image)
    room.data.calc_loop_triangles()
    print(f"{len(room.data.loop_triangles)} triangles", flush=True)
    lights, sky_strength = make_lights(), make_world()
    bpy.ops.object.select_all(action="DESELECT")
    room.select_set(True)
    bpy.context.view_layer.objects.active = room
    bpy.ops.export_scene.gltf(filepath=str(corner.OUT / "BLOCKOUT_corner.glb"), use_selection=True, export_tangents=True,
                              export_vertex_color="ACTIVE", export_image_format="NONE")

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.threads_mode, scene.render.threads = "FIXED", 7
    cycles = scene.cycles
    cycles.device, cycles.use_adaptive_sampling = "CPU", False
    cycles.max_bounces = cycles.diffuse_bounces = cycles.transmission_bounces = 6

    def bake(kind, samples, **options):
        cycles.samples = samples
        bpy.ops.object.bake(type=kind, margin=0, use_clear=True, uv_layer="Lightmap", **options)
        return read(image)

    position = bake("POSITION", 1)
    normal = bake("NORMAL", 1, normal_space="OBJECT")
    covered = normal.sum(-1) > 0.05
    normal = normal * 2 - 1
    print(f"atlas {SIZE}, {covered.mean() * 100:.0f} percent used", flush=True)
    for layer in LAYERS:
        start = time.time()
        for name, group in lights.items():
            for light in group:
                light.hide_render = name != layer
        sky_strength.default_value = 1.5 if layer == "sky" else 0.0
        cycles.sample_clamp_indirect = CLAMP[layer]
        light = denoise(bake("DIFFUSE", SAMPLES[layer], pass_filter={"DIRECT", "INDIRECT"}), position, normal, covered)
        corner.write_hdr(corner.OUT / f"light_{layer}.hdr", light)
        print(f"{layer}: mean {light[covered].mean():.4f} max {light.max():.2f} in {time.time() - start:.0f} s", flush=True)


main()
