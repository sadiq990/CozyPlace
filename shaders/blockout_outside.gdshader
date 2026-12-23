shader_type spatial;
render_mode unshaded, cull_disabled;
// Placeholder view: sky gradient and a dark tree line. Phase 3 replaces it.
global uniform vec3 sky_light;

float ridge(float x, float scale, float seed) {
	float cell = floor(x * scale);
	float height = fract(sin(cell * 91.7 + seed) * 4375.5);
	return (1.0 - abs(fract(x * scale) * 2.0 - 1.0)) * (0.25 + 0.3 * height) + 0.12 * height;
}

void fragment() {
	float y = 1.0 - UV.y;
	vec3 color = sky_light * mix(0.55, 0.95, y) * 0.24;
	color = mix(color, sky_light * 0.07, smoothstep(0.012, 0.0, y - 0.34 - ridge(UV.x, 9.0, 1.0)));
	color = mix(color, sky_light * 0.02, smoothstep(0.012, 0.0, y - 0.18 - ridge(UV.x, 5.0, 4.0)));
	ALBEDO = color;
}
