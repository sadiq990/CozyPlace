shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Placeholder flame. Phase 3 replaces it with rendered flipbooks.
global uniform float fire_level;
global uniform float atmosphere_time;
uniform float seed = 0.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	float y = 1.0 - UV.y;
	float x = UV.x * 2.0 - 1.0;
	float t = atmosphere_time + seed * 13.0;
	x += (value_noise(vec2(seed * 7.0 + UV.x * 2.0, y * 3.0 - t * 2.1)) - 0.5) * 0.9 * y;
	float tongues = value_noise(vec2(x * 3.2 + seed * 5.0, y * 1.6 - t * 1.7)) * 0.65 + value_noise(vec2(x * 7.5 - seed, y * 4.0 - t * 3.4)) * 0.35;
	float reach = (1.0 - x * x) * (0.35 + 0.95 * tongues) * mix(0.25, 1.0, clamp(fire_level, 0.0, 1.2));
	float body = smoothstep(0.0, 0.42, reach - y) * smoothstep(1.0, 0.7, abs(UV.x * 2.0 - 1.0)) * smoothstep(0.0, 0.12, y);
	vec3 color = mix(vec3(0.75, 0.10, 0.01), vec3(1.0, 0.52, 0.14), smoothstep(0.15, 0.85, body));
	ALBEDO = color * body * 2.1 * smoothstep(0.0, 0.1, fire_level);
}
