extends Camera3D
## Desktop viewer for the test corner. Phase 2 replaces it with real touch controls.
## Drag to look, WASD to walk, 1 fire, 2 lamp, 3 sky, Esc to quit.

const SPEED := 1.1
const FADE_TIME := 2.5
const ROOM := AABB(Vector3(0.35, 0.0, 1.15), Vector3(2.95, 2.0, 2.2))

var _velocity := Vector3.ZERO


func _ready() -> void:
	fov = 58.0
	near = 0.05
	look_at_from_position(Vector3(2.9, 1.6, 3.2), Vector3(1.1, 1.0, 0.35))


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		rotation.y -= event.relative.x * 0.003
		rotation.x = clampf(rotation.x - event.relative.y * 0.003, -1.2, 1.2)
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_1: _fade("fire", 1.0)
			KEY_2: _fade("lamp", 0.45)
			KEY_3: _fade("sky", 0.6)
			KEY_ESCAPE: get_tree().quit()


func _process(delta: float) -> void:
	var side := float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
	var ahead := float(Input.is_physical_key_pressed(KEY_W)) - float(Input.is_physical_key_pressed(KEY_S))
	var wish := (Basis(Vector3.UP, rotation.y) * Vector3(side, 0.0, -ahead)).limit_length() * SPEED
	_velocity = _velocity.lerp(wish, 1.0 - exp(-delta * 5.0))
	position = (position + _velocity * delta).clamp(ROOM.position, ROOM.end)
	position.y = 1.6


## Turns a light off, or back on to its usual level.
func _fade(source: String, level: float) -> void:
	var target := 0.0 if float(Atmosphere.get(source)) > level * 0.5 else level
	create_tween().set_trans(Tween.TRANS_SINE).tween_property(Atmosphere, source, target, FADE_TIME)
