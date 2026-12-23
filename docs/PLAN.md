# Plan

## Architecture
`Atmosphere` holds weather, time, fire, and lamp as smooth values and publishes them as global shader parameters. Shaders, particles, and audio only read them, so picture and sound stay in step.

| Part | Job |
|---|---|
| `Atmosphere` | State, transitions, the fire signal (`fire_level`) |
| `AudioDirector` (Phase 4) | Layered beds, one-shots, outside filter |
| `AppState` (Phase 5) | Outside, inside, seated, Rest mode |
| `SaveStore` (Phase 5) | Versioned JSON, atomic write, recovery |
| `shaders/layered_light.gdshader` | `sky_layer * sky + fire_layer * fire + lamp_layer * lamp` |
| `tools/capture` | Screenshots from fixed cameras, Mobile renderer |
| `tools/blender` | Scripts that rebuild the architecture and bake the layers |

## Engine
Pinned: Godot 4.8-stable (6b1d9928d, 10 December 2026, the newest 4.8 release found on 23 December) and Blender 5.3.1. The portable Godot build lives in `tools/godot/` with an empty `_sc_` file next to it. Captures from 4.7.2 and 4.8 were identical pixel for pixel.

Checked in the 4.8 documentation, Mobile renderer: SSAO is not supported. Depth of field, decals (8 per surface), glow, MSAA, depth and height fog, and reflection probes (8 per mesh) are supported. So contact shadows must come from the bake.

## Budget per view (starting point, to be corrected on the phone)
150 draw calls, 300k triangles, 400 MB memory, app under 300 MB, 30 fps in Rest mode, 60 fps while moving. 30 minutes without heat throttling.

## Risks
| Risk | Answer |
|---|---|
| iOS signing and export without a Mac | Phase 1, before any content |
| Heat over a full night | Low frame rate in Rest mode, render scale, long phone test |
| HDR lightmap format on the phone (banding, memory) | Compare RGBE9995, ASTC HDR, and an 8-bit encoding on the phone in Phase 1 |
| Overdraw from rain, snow, flames, glass | Few small transparent layers, measured |
| Three lightmap reads plus noise per pixel | Measure on the phone. Merge layers or drop the relief term if needed |
| Baked light has no directional detail | The shader adds relief and highlights from known source positions |
| The development PC has a GeForce GT 730 (2 GB) | Captures work. Its frame rate means nothing. Bake on the CPU |
| Free assets below the quality bar | Report it with at most two priced options |

## VERIFY before Phase 1
- Xcode versions on Codemagic and the iOS 27 SDK.
- Minimum iOS version for Godot's Metal renderer. The iOS export page does not state it.
- Audio behaviour when the screen locks (before Phase 4).

## Repository
Binary files are stored in plain Git, not Git LFS, because the GitHub LFS budget is used up. Every bake adds about 20 MB to the history, so commit final bakes only. GitHub rejects files over 100 MB.
