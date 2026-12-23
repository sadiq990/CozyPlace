extends Node3D
## Phase 0 proof of additive light layers. All geometry here is BLOCKOUT.

const DIR := "res://scenes/test_corner/"
const LIT := preload("res://shaders/layered_light.gdshader")
const FLAME := preload("res://shaders/blockout_flame.gdshader")
const OUTSIDE := preload("res://shaders/blockout_outside.gdshader")
const TILE_SIZE := {"floor": 1.05, "wall": 1.02, "beam": 0.9, "stone": 1.35, "soot": 1.0, "log": 0.5, "rug": 0.7, "ceramic": 0.4, "shade": 0.4}
## Position, target, vertical field of view.
const CAMERAS := {
	"room_wide": [Vector3(3.35, 1.55, 3.4), Vector3(1.05, 0.95, 0.35), 58.0],
	"fireplace": [Vector3(1.75, 0.95, 2.35), Vector3(1.35, 0.62, 0.3), 46.0],
	"ceiling": [Vector3(2.3, 1.1, 2.9), Vector3(1.2, 2.2, 0.4), 55.0],
	"table": [Vector3(2.0, 0.75, 1.95), Vector3(2.85, 0.55, 0.5), 48.0],
}


func _ready() -> void:
	_light_the_room()
	_add_flames()
	_add_outside()
	for key: String in CAMERAS:
		var camera := Camera3D.new()
		camera.name = key
		camera.fov = CAMERAS[key][2]
		camera.near = 0.05
		add_child(camera)
		camera.look_at_from_position(CAMERAS[key][0], CAMERAS[key][1])
		camera.add_to_group("capture")
	(get_node("room_wide") as Camera3D).make_current()
	Atmosphere.sky = 0.35
	Atmosphere.fire = 1.0
	Atmosphere.lamp = 0.6


func _light_the_room() -> void:
	var corner := (load(DIR + "BLOCKOUT_corner.glb") as PackedScene).instantiate()
	add_child(corner)
	for node in corner.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for i in instance.mesh.get_surface_count():
			var key := instance.mesh.surface_get_material(i).resource_name
			var material := ShaderMaterial.new()
			material.shader = LIT
			material.set_shader_parameter("albedo_map", load(DIR + key + "_albedo.png"))
			material.set_shader_parameter("normal_map", load(DIR + key + "_normal.png"))
			for layer in ["sky", "fire", "lamp"]:
				material.set_shader_parameter(layer + "_map", load(DIR + "light_" + layer + ".hdr"))
			material.set_shader_parameter("tile_size", TILE_SIZE[key])
			if key == "log":
				material.set_shader_parameter("ember_strength", 1.5)
			if key == "shade":
				material.set_shader_parameter("shade_glow", 0.55)
			instance.set_surface_override_material(i, material)


func _add_flames() -> void:
	for i in 3:
		var quad := QuadMesh.new()
		quad.size = Vector2([0.52, 0.44, 0.36][i], [0.50, 0.42, 0.30][i])
		var material := ShaderMaterial.new()
		material.shader = FLAME
		material.set_shader_parameter("seed", float(i) + 0.37)
		quad.material = material
		var card := MeshInstance3D.new()
		card.name = "BLOCKOUT_flame_%d" % i
		card.mesh = quad
		card.position = Vector3([1.33, 1.42, 1.27][i], 0.27 + quad.size.y / 2.0, [0.25, 0.32, 0.38][i])
		add_child(card)


func _add_outside() -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(9.0, 5.0)
	var material := ShaderMaterial.new()
	material.shader = OUTSIDE
	quad.material = material
	var view := MeshInstance3D.new()
	view.name = "BLOCKOUT_outside"
	view.mesh = quad
	view.position = Vector3(-3.0, 1.9, 1.2)
	view.rotation.y = PI / 2.0
	add_child(view)
