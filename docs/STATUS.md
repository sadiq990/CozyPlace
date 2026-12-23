# Status

**Phase 0: setup and proof. Waiting for approval.** (23 December 2026)

## Done
- Godot 4.8 and Blender 5.3.1 installed. Capture tool works on Windows with the Mobile renderer.
- `tools/blender/build_corner.py` models the test corner from separate stones, boards, beams, and props. `bake_corner.py` bakes sky, fire, and lamp in Cycles and exports the GLB. A full bake takes about 8 minutes on this PC.
- One Godot shader mixes the three layers live. See `docs/shots/p0_layers.png` and `p0_before_after.png`.
- Bounced fire flickers on walls, ceiling, and rug together. Over 10 frames (1.35 s) those regions swing by 30 to 35 percent and follow `fire_level` with a correlation of 1.000.
- An earlier Python path tracer gave the same light distribution as Cycles.

## Not proven yet
- Nothing has run on an iPhone. HDR lightmap format, banding, memory, and shader cost are unknown there.
- Export templates and ffmpeg are not installed. They are not needed on this PC before Phase 4.

## Last scores (dusk)
| Shot | Light | Materials | Scale | Depth | Colour | Photo | Worst problem |
|---|---|---|---|---|---|---|---|
| room_wide | 7 | 5 | 7 | 7 | 6 | 5 | Flat placeholder view in the window |
| fireplace | 8 | 6 | 7 | 7 | 7 | 6 | Generated stone and wood textures, not scans |
| table | 7 | 5 | 7 | 6 | 6 | 5 | Wood grain looks blurred up close |

No shot passes at 8 overall. Models, flames, and window view are BLOCKOUT.

## Numbers
Test corner: 215,000 triangles, one 1024 lightmap atlas per light. The budget is 300,000 per view for the whole room, so back sides and small stones must get cheaper in Phase 2.

## Next
1. Approval of the texture list in `docs/ASSETS.md`, then replace the generated textures.
2. Phase 1: iPhone pipeline with this corner.

## Known problems
- Wall boards have open gaps, hidden by black panels in `test_corner.gd`. Phase 2 needs a real backing in the model.
- No real cabin photos in `refs/` yet, so the shots were not compared with references.
- Curtain folds look stiff and striped.
