# Quiet Haven

A real-feeling cabin in a forest for iPhone, used to rest and fall asleep. Not a game: no goals, scores, ads, accounts, or notifications.
The test for every decision: would someone lying in bed in the dark forget that this is an app?
Priorities: lighting, sound, materials and window view, smooth performance, everything else.

## Rules
- Reply to the user in Azerbaijani, briefly. Code, comments, and documents are in English.
- One phase per session. End with a commit, an updated `docs/STATUS.md`, and a stop for approval. Read `docs/STATUS.md` first.
- GDScript only. Mobile renderer only, also on Windows. Never judge the look in Forward+ or headless.
- Never claim something was tested, built, or measured unless it ran. iPhone numbers come only from an iPhone.
- Ask before: installs, downloads, new dependencies, paid services, deleting files, pushing, Codemagic builds.
- Record every external file in `docs/ASSETS.md`. No secrets in the repository.
- Temporary models are named `BLOCKOUT_*`.
- After a visual change: capture, look at the image, score it from 1 to 10, name the worst problem, fix it. A shot passes at 8. Stop after five rounds without improvement.

## Commands (Git Bash)
- Capture: `bash tools/capture.sh --cams=fireplace --look=dusk` (options are listed in `tools/capture.gd`). `SKIP_IMPORT=1` skips the import.
- Motion check: add `--frames=8 --step=0.12`.
- Bake the test corner: `"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P tools/blender/bake_corner.py -- 192` (samples; leave out `-- 192` for final quality). Textures: `python tools/blender/make_textures.py`.
- Run: `tools/godot/<engine>.exe --path .`

## Conventions
- `Atmosphere` is the only source of light and sound state. It publishes smooth values as global shader parameters.
- Autoloads only: `AppState`, `Atmosphere`, `AudioDirector`, `SaveStore`.
- Lightmaps: one HDR file per light source, on UV2. Real-world scale: 1 unit is 1 metre.
- The motorcycle game in `../moto` is a separate project. Do not touch it from here.
