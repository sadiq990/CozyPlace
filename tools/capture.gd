extends Node
## Saves screenshots from the fixed cameras of a scene. Run it with tools/capture.sh.
## Options: --scene=res://... --cams=a,b --look=dusk --out=dir --frames=N --step=S --tonemap=agx|aces

## sky, fire, lamp
const LOOKS := {
	"dusk": [0.35, 1.0, 0.6],
	"night_fire": [0.03, 1.0, 0.0],
	"day": [1.6, 0.0, 0.0],
	"only_sky": [1.0, 0.0, 0.0],
	"only_fire": [0.0, 1.0, 0.0],
	"only_lamp": [0.0, 0.0, 1.0],
}

var _options := {
	"scene": "res://scenes/test_corner/test_corner.tscn", "cams": "", "look": "dusk", "out": "res://captures",
	"frames": "1", "step": "0.1", "tonemap": "", "start": "4.0",
}


func _ready() -> void:
	if DisplayServer.get_name() == "headless":
		push_error("Headless mode does not render. Run in a window.")
		get_tree().quit(1)
		return
	for argument in OS.get_cmdline_user_args():
		var parts := argument.trim_prefix("--").split("=", true, 1)
		if parts.size() != 2 or not _options.has(parts[0]):
			push_error("Unknown option: " + argument)
			get_tree().quit(1)
			return
		_options[parts[0]] = parts[1]
	Atmosphere.paused = true
	var scene := (load(_options.scene) as PackedScene).instantiate()
	add_child(scene)
	if _options.tonemap != "":
		for node in scene.find_children("*", "WorldEnvironment", true, false):
			(node as WorldEnvironment).environment.tonemap_mode = Environment.TONE_MAPPER_ACES if _options.tonemap == "aces" else Environment.TONE_MAPPER_AGX
	var out := ProjectSettings.globalize_path(_options.out)
	DirAccess.make_dir_recursive_absolute(out)
	var wanted: PackedStringArray = _options.cams.split(",", false)
	var saved := 0
	for look: String in _options.look.split(","):
		Atmosphere.sky = LOOKS[look][0]
		Atmosphere.fire = LOOKS[look][1]
		Atmosphere.lamp = LOOKS[look][2]
		for node in get_tree().get_nodes_in_group("capture"):
			if not wanted.is_empty() and not wanted.has(String(node.name)):
				continue
			(node as Camera3D).make_current()
			for frame in int(_options.frames):
				Atmosphere.time = float(_options.start) + frame * float(_options.step)
				Atmosphere.publish()
				for i in 4:
					await RenderingServer.frame_post_draw
				var suffix := "_%02d" % frame if int(_options.frames) > 1 else ""
				var file := "%s/%s_%s%s.png" % [out, node.name, look, suffix]
				if get_viewport().get_texture().get_image().save_png(file) == OK:
					saved += 1
					print("saved %s fire_level=%.3f" % [file, Atmosphere.fire_level])
	print("renderer: %s, %s, %s" % [RenderingServer.get_current_rendering_method(), RenderingServer.get_current_rendering_driver_name(), RenderingServer.get_video_adapter_name()])
	get_tree().quit(0 if saved > 0 else 1)
