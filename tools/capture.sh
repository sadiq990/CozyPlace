#!/usr/bin/env bash
# Renders fixed cameras in a real window with the Mobile renderer (Git Bash).
# Example: bash tools/capture.sh --cams=fireplace --look=dusk,night_fire
# GODOT selects another engine binary.
root="$(cd "$(dirname "$0")/.." && pwd)"
godot="${GODOT:-$(ls "$root"/tools/godot/*_console.exe 2>/dev/null | sort -V | tail -1)}"
[ -n "$godot" ] || { echo "Put the pinned Godot build in tools/godot/"; exit 1; }
mkdir -p "$root/captures" && touch "$root/captures/.gdignore"
if [ -z "$SKIP_IMPORT" ]; then
	timeout 100 "$godot" --headless --path "$root" --import 2>&1 | grep -E "ERROR|WARNING"
fi
timeout 80 "$godot" --path "$root" --rendering-method mobile --resolution 1280x590 res://tools/capture.tscn -- "$@"
