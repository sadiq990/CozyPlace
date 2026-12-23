extends Node
## Single source of truth for light and, later, sound. Holds smooth values from
## 0 to 1 and publishes them as global shader parameters every frame.

## Steady strength of each source, before flicker.
var sky := 0.0
var fire := 0.0
var lamp := 0.0
var sky_color := Color(0.60, 0.73, 1.0)

## Final fire strength. Light, flames, embers and crackle must all read this.
var fire_level := 0.0
var time := 0.0
## Capture tools stop the clock to get repeatable frames.
var paused := false

const FIRE_COOL := Vector3(1.0, 0.30, 0.065)
const FIRE_HOT := Vector3(1.0, 0.43, 0.13)
const LAMP_COLOR := Vector3(1.0, 0.66, 0.36)
const SKY_STRENGTH := 4.5
const FIRE_STRENGTH := 4.5
const LAMP_STRENGTH := 2.2

var _noise := FastNoiseLite.new()


func _ready() -> void:
	_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_noise.fractal_type = FastNoiseLite.FRACTAL_NONE
	_noise.frequency = 1.0
	publish()


func _process(delta: float) -> void:
	if not paused:
		time += delta
		publish()


func publish() -> void:
	fire_level = fire * flicker(time)
	var heat := clampf((fire_level - 0.55) / 0.6, 0.0, 1.0)
	var sky_linear := sky_color.srgb_to_linear()
	RenderingServer.global_shader_parameter_set("sky_light", Vector3(sky_linear.r, sky_linear.g, sky_linear.b) * sky * SKY_STRENGTH)
	RenderingServer.global_shader_parameter_set("fire_light", FIRE_COOL.lerp(FIRE_HOT, heat) * fire_level * FIRE_STRENGTH)
	RenderingServer.global_shader_parameter_set("lamp_light", LAMP_COLOR * lamp * LAMP_STRENGTH)
	RenderingServer.global_shader_parameter_set("fire_level", fire_level)
	RenderingServer.global_shader_parameter_set("atmosphere_time", time)


## Three speeds of smooth noise: slow breathing, lazy sway, quick flutter.
func flicker(t: float) -> float:
	var breathing := _noise.get_noise_1d(t * 0.35)
	var sway := _noise.get_noise_1d(t * 1.6 + 100.0)
	var flutter := _noise.get_noise_1d(t * 6.5 + 200.0)
	return clampf(0.86 + breathing * 0.16 + sway * 0.10 + flutter * 0.06, 0.45, 1.2)
