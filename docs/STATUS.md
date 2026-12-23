# Status

**Phase 0: setup and proof. Waiting for approval.** (23 December 2026)

## Done
- Project skeleton, rules, plan, and capture tool (`tools/capture.sh`), run on Windows with the Mobile renderer.
- Additive light layers work in one shader: sky, fire, lamp. See `docs/shots/p0_layers.png`.
- Bounced fire flickers on walls, ceiling, and rug together. Over 10 frames (1.35 s) those regions swing by 30 to 35 percent and follow `fire_level` with a correlation of 1.000.

## Not proven yet
- The layers were baked by a small Python path tracer (`tools/bake/`), because Blender is not installed. Blender Cycles must replace it, with the same file layout.
- Nothing has run on an iPhone. HDR lightmap format, banding, memory, and shader cost are unknown there.
- Ran on Godot 4.7.2, not 4.8. No export templates are installed.

## Last scores (dusk)
| Shot | Light | Materials | Scale | Depth | Colour | Photo | Worst problem |
|---|---|---|---|---|---|---|---|
| room_wide | 7 | 4 | 6 | 6 | 6 | 4 | Procedural wood looks painted |
| fireplace | 7 | 4 | 6 | 6 | 6 | 4 | Stone relief looks flat, embers are blotchy |

No shot passes at 8. This is a test corner with BLOCKOUT models, flames, and window view.

## Next
1. Install Blender, Godot 4.8 with export templates, and ffmpeg (needs approval).
2. Move to 4.8, repeat the captures, bake the same corner in Cycles, and compare.
3. Phase 1: iPhone pipeline.

## Known problems
- Too much orange when fire and lamp are both on. Needs a cooler lamp or stronger sky at dusk.
- No real cabin photos in `refs/` yet, so the shots were not compared with references.
- AgX is the current tone mapper. ACES gives more contrast but pushes dark walls toward red.
